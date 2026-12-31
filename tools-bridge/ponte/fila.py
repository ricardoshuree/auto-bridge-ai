r"""
tools-bridge/ponte/fila.py — a fila de bilhetes: até 3 lotes aprovados rodam um depois do outro.

O primeiro lote é entregue pelo chat, como sempre. Os outros esperam em <bridge-notes>\fila\, um arquivo .md
por bilhete (o texto inteiro, do cabeçalho "🟪 BILHETE · Claude do chat → Claude Code" ao "FIM DO BILHETE"), em
ordem pelo nome (1-…, 2-…). No máximo 2 esperando: com o primeiro, 3 lotes.

Quem decide: o executor, no fim de cada lote, depois do estado final e do placar gravados (decidir). A fila só
segue com tudo isto:
  - o campo fila do bridge.yaml ligado (pela regra do autonomia: ausente vale desligado; inválido, desligado
    com aviso), lido na hora da decisão;
  - o lote "terminado", numa execução que não é continuação (responder): lote que parou e foi continuado
    não anda a fila;
  - todos os itens do bilhete de volta do lote DONE (nenhum DONE_WITH_CONCERNS, NEEDS_CONTEXT ou BLOCKED) e o
    andamento sem item aberto;
  - a checagem cruzada sem achado (aviso também conta);
  - o tester ligado e com o veredicto "passou"; o revisor ligado e com "sem correção", conferido no parecer.json
    pela validação do próprio revisor;
  - nenhum Parar pedido (os arquivos parar e parar_no_item da execução);
  - o bridge.yaml que carrega;
  - o próximo bilhete no molde (nenhum achado, aviso também conta), com o mesmo branch e o mesmo primeiro card
    do bilhete atual e com outro número de lote; o git no branch do bilhete;
  - o git sem mudança fora do que o próprio método deixa (placares, revisoes e fila, em bridge-notes);
  - no máximo 3 lotes na fila, contando o primeiro.

Seguindo (passar): o texto entra no fim do ponte.md (CRLF, conferido depois de gravar), o arquivo vai para
fila\entregues\<id da execução que passou>-<nome> (nada se apaga) e o lote começa pela mesma função de entregar
(ponte.entregar). O lançador grava fila.json na pasta da execução nova antes de lançar o executor: a posição
(k de n), os ids dos lotes que já rodaram na fila e o arquivo do bilhete. Parando: o motivo vai em estado.json
(campo fila) e nos eventos (tipo "fila"); os bilhetes ficam onde estão.

Falha no meio da passagem: o arquivo sai da fila logo depois de o texto entrar no ponte.md, antes de o lote
começar. Assim, um bilhete nunca se perde (está no ponte.md e em entregues) nem se repete (não está mais na
fila); o campo fila diz onde ficou. Cair o programa no meio: o campo fila fica "passando", com o passo; nada
recomeça sozinho, quem decide é o chat ou o dono.

Nada chega à main pela fila: o pedido de cada lote da fila diz que não há junção nem card em Entregue; o chat
revisa todos os lotes da fila no fim, um arquivo de revisão por lote.

O Parar no intervalo entre dois lotes: o pedido (pela ferramenta parar ou pelo botão da página) feito com a fila
decidindo ou passando fica na pasta da execução que terminou (decidindo diz qual é). A fila confere os pedidos na
decisão, de novo antes de gravar o bilhete no ponte.md e logo antes de começar o lote; parando depois de o bilhete
entrar no ponte.md, o motivo diz onde ele ficou. Pedido que chega com o lote novo já começando vai para ele
(repassar_parada: o mesmo arquivo na pasta nova, antes do executor e depois da entrega); o executor que nasce com o
Parar não roda nada. Um pedido só é lido pela decisão da própria execução e repassado só ao lote que ela começou:
nunca por outro lote, mais tarde.

O placar do lote que passa é gravado de novo com o bloco fila ("seguiu") antes de o próximo lote começar (o
gancho placar do decidir); o id da execução nova, que só se sabe depois, fica no campo fila e no placar do lote
seguinte (anterior), sem regravar.

A fila que ainda não começou (situacao): bilhete esperando com a última execução já encerrada é "aguardando"
("N bilhete(s) esperando; a fila começa quando a primeira Sprint for entregue"), sem mudar o próximo passo do chat,
a não ser que essa execução tenha passado pela fila. Passou pela fila a execução que tem fila.json (veio da fila),
a decisão gravada (campo fila) ou o campo fila_vista: o executor grava fila_vista (a hora e os nomes) na primeira
vez que vê bilhete esperando durante o lote (no começo, a cada volta da vigia do Parar e no fim, antes do placar).
Com fila_vista e sem decisão, o executor caiu antes de decidir: "parou". Sem nenhuma das três marcas, ou com
fila_decidida_em (a decisão rodou sem bilhete esperando), os bilhetes chegaram depois do lote: "aguardando". A
regra não olha a data dos arquivos. É uma só: o andamento (para_o_andamento), a aba Ao vivo e o doctor a usam.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import configuracao
import linha_fixa
import ponte

CAMPO = "fila"  # bridge.yaml, primeiro nível, depois do revisor
PASTA = "fila"  # <bridge-notes>\fila\
ENTREGUES = "entregues"  # <bridge-notes>\fila\entregues\
ARQUIVO_ELO = "fila.json"  # na pasta da execução que veio da fila: a posição e os lotes anteriores
MAXIMO_ESPERANDO = 2
MAXIMO_LOTES = 3
PASTAS_DO_METODO = ("placares", "revisoes", PASTA)  # o que o método deixa fora do git entre um lote e outro
CAMPO_VISTA = "fila_vista"  # estado.json: o executor viu bilhete esperando durante o lote (hora e nomes)
CAMPO_DECIDIDA = "fila_decidida_em"  # estado.json: a decisão rodou e não havia bilhete esperando nem fila
PEDIDOS_DE_PARAR = ((ponte.ARQUIVO_PARAR, "Parar (agora)", "agora"),
                    (ponte.ARQUIVO_PARAR_NO_ITEM, "Parar no fim da tarefa", "item"))  # fmt: skip

SEGUIU = "seguiu"
PAROU = "parou"
TERMINOU = "terminou"
PASSANDO = "passando"

STATUS_OK = "DONE"


# ── O campo ─────────────────────────────────────────────────────────────────


@dataclass
class Config:
    ligado: bool = False
    avisos: list[str] = field(default_factory=list)


def config_do_projeto(dados: dict) -> Config:
    """fila no primeiro nível: ausente → desligada, sem aviso; true ou false → o valor; outro valor → desligada,
    com o aviso (a regra do autonomia)."""
    if not isinstance(dados, dict) or CAMPO not in dados:
        return Config()
    valor = dados[CAMPO]
    motivo = configuracao.motivo_autonomia_invalida(valor)
    if motivo is None:
        return Config(valor)
    return Config(False, [f"{CAMPO} inválido no {configuracao.ARQUIVO}: {json.dumps(valor, ensure_ascii=False, default=str)} "
                          f"({motivo}). Vale false até corrigir: escreva {CAMPO}: true ou {CAMPO}: false."])  # fmt: skip


def ler_config(arquivo: Path | None = None) -> Config:
    """Lida do disco a cada chamada. Nunca levanta."""
    try:
        return config_do_projeto(configuracao.ler_dados(Path(arquivo or configuracao.arquivo_padrao())))
    except configuracao.ErroConfiguracao as e:
        return Config(False, [f"{CAMPO} vale false: o {configuracao.ARQUIVO} não se lê agora ({str(e).rstrip('.')})."])


# ── Os bilhetes que esperam ─────────────────────────────────────────────────


def pasta_da_fila(notas: Path) -> Path:
    return Path(notas) / PASTA


def esperando(notas: Path) -> list[Path]:
    """Os bilhetes que esperam, em ordem pelo nome (só os .md da pasta; entregues\\ fica de fora)."""
    pasta = pasta_da_fila(notas)
    if not pasta.is_dir():
        return []
    return sorted((p for p in pasta.iterdir() if p.is_file() and p.suffix.lower() == ".md"), key=lambda p: p.name)


def marcar_vista(pasta: Path) -> bool:
    """O executor viu bilhete esperando durante o lote: grava fila_vista (hora e nomes) no estado.json, uma vez só.
    Devolve True se a marca já existe ou foi gravada agora; False sem bilhete esperando."""
    if ponte.ler_json(Path(pasta) / "estado.json").get(CAMPO_VISTA):
        return True
    arquivos = esperando(ponte.config().notas)
    if not arquivos:
        return False
    ponte.atualizar_estado(pasta, **{CAMPO_VISTA: {"hora": ponte.agora(), "bilhetes": [a.name for a in arquivos]}})
    return True


def ler_texto(arquivo: Path) -> str:
    """O texto do bilhete, sem BOM, com as linhas em \\n e sem linhas em branco no fim."""
    texto = Path(arquivo).read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    return texto.strip("\n").rstrip() + "\n"


_RX_ASSUNTO = re.compile(r"^\s*Assunto:\s*(.+?)\s*$")


def _checagens():
    return ponte._checagens()


def descrever_bilhete(texto: str) -> dict:
    """Etapa, lote, assunto, branch e primeiro card do bilhete do chat do texto (o que faltar sai None)."""
    molde, _, _ = _checagens()
    b = molde.bilhete_do_texto(texto)
    el = b.etapa_lote()
    cards = molde.cards_do_cabecalho(b)
    branch = molde.branch_do_cabecalho(b)
    assunto = next((m.group(1) for x in b.linhas[1:15] if (m := _RX_ASSUNTO.match(x))), None)
    return {"etapa": el[0] if el else None, "lote": el[1] if el else None, "assunto": assunto,
            "branch": nome_do_branch(branch[0]) if branch else None, "card": cards[0][0] if cards and cards[0] else None}  # fmt: skip


def nome_do_branch(texto: str) -> str:
    """"task-41-fila (sai de main)" → "task-41-fila"."""
    return texto.split("(")[0].strip()


def conferir_proximo(texto: str, atual: dict) -> list[str]:
    """Os motivos para o próximo bilhete não seguir: fora do molde (aviso também conta), outro branch, outro
    primeiro card ou o mesmo número de lote do atual."""
    molde, _, _ = _checagens()
    motivos = []
    linhas = texto.split("\n")
    if not linhas[0].startswith(ponte.CABECALHO_IDA):
        motivos.append(f'o arquivo não começa pelo cabeçalho "{ponte.CABECALHO_IDA}"')
    if sum(1 for x in linhas if x.startswith(ponte.CABECALHO_BILHETE)) > 1:
        motivos.append("o arquivo tem mais de um bilhete")
    achados = molde.conferir(molde.bilhete_do_texto(texto))
    if achados:
        motivos.append("fora do molde: " + "; ".join(str(a) for a in achados[:5]) + (" …" if len(achados) > 5 else ""))
    d = descrever_bilhete(texto)
    if d["branch"] != atual.get("branch"):
        motivos.append(f"branch {d['branch'] or '(sem linha Branch)'}, e a Sprint atual é do {atual.get('branch') or '(sem linha Branch)'}")
    if d["card"] != atual.get("card"):
        motivos.append(f"primeiro Item do Backlog {d['card'] or '(sem linha Card)'}, e o da Sprint atual é {atual.get('card') or '(sem linha Card)'}")
    if d["lote"] is not None and d["lote"] == atual.get("lote"):
        motivos.append(f"o mesmo número de Sprint da atual ({d['lote']})")
    return motivos


# ── O lote que terminou ─────────────────────────────────────────────────────


def status_da_volta(texto_ponte: str) -> list[str]:
    """Os motivos do bilhete de volta do lote atual: sem bilhete de volta, sem a linha de um item ou item que não
    é DONE (DONE_WITH_CONCERNS conta como ressalva)."""
    molde, cruzada, _ = _checagens()
    chat = molde.ultimo_do_chat(texto_ponte)
    if chat is None:
        return ["não há bilhete do chat no ponte.md"]
    volta = cruzada.volta_do_lote(molde.bilhetes(texto_ponte), chat)
    if volta is None:
        return ["não há bilhete de volta desta Sprint no ponte.md"]
    m = len(molde.itens(chat))
    trecho = molde.trecho_da_secao(volta, "STATUS POR ITEM")
    if trecho is None:
        return ["o bilhete de volta não tem a seção STATUS POR ITEM"]
    vistos: dict[int, str] = {}
    for i in range(*trecho):
        linha = cruzada._RX_LINHA_STATUS.match(volta.linhas[i].strip())
        if linha:
            vistos.setdefault(int(linha.group(1)), linha.group(3).strip())
    motivos = []
    for k in range(1, m + 1):
        s = vistos.get(k)
        if s is None:
            motivos.append(f"o item {k}/{m} não está no STATUS POR ITEM")
        elif s != STATUS_OK:
            motivos.append(f"o item {k}/{m} voltou {s}" + (" (com ressalva)" if s == "DONE_WITH_CONCERNS" else ""))
    return motivos


def _git(raiz: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-c", "core.quotepath=off", "-C", str(raiz), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=60, check=False)  # fmt: skip


def branch_atual(raiz: Path) -> str | None:
    r = _git(raiz, "branch", "--show-current")
    return r.stdout.strip() or None if r.returncode == 0 else None


def mudancas_fora_do_metodo(raiz: Path, notas: Path) -> list[str] | None:
    """Os caminhos com mudança no git (também os novos) fora de placares, revisoes e fila; None se o git falhou."""
    r = _git(raiz, "status", "--porcelain", "-uall")
    if r.returncode != 0:
        return None
    try:
        base = Path(os.path.relpath(Path(notas).resolve(), Path(raiz).resolve())).as_posix()
    except ValueError:  # outra unidade: nada do método está no git deste projeto
        base = None
    permitidos = tuple(f"{base}/{p}/" for p in PASTAS_DO_METODO) if base and not base.startswith("..") else ()
    fora = []
    for linha in r.stdout.splitlines():
        caminhos = linha[3:].split(" -> ")
        for c in caminhos:
            c = c.strip().strip('"')
            if c and not c.startswith(permitidos):
                fora.append(c)
    return fora


def conferir_lote(pasta: Path, est: dict, elo: dict) -> list[str]:
    """Os motivos para a fila não seguir, olhando o lote que terminou. Lista vazia: o lote está certo."""
    cfg = ponte.config()
    motivos = []
    if est.get("estado") != ponte.TERMINADO:
        motivos.append(f"a Sprint terminou em \"{est.get('estado')}\"" + (f" ({est.get('motivo') or est.get('erro')})" if est.get("motivo") or est.get("erro") else ""))
    pedido = ponte.ler_json(pasta / "pedido.json")
    if pedido.get("resume"):
        motivos.append("a execução é uma continuação (responder): a fila só anda de uma Sprint que terminou sem parar")
    for arquivo, quem, _ in PEDIDOS_DE_PARAR:
        if (pasta / arquivo).exists():
            motivos.append(f"{quem} foi pedido nesta Sprint")
    try:
        texto = cfg.ponte_md.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return [*motivos, f"o ponte.md não se lê: {type(e).__name__}: {e}"]
    motivos += status_da_volta(texto)
    pendente = ponte.itens_marcados()["primeiro_pendente"]
    if pendente:
        motivos.append(f"o andamento tem tarefa aberta: {pendente}")
    try:
        _, cruzada, _ = _checagens()
        achados = cruzada.conferir_texto(texto, cfg.raiz_projeto, cfg.kanban_pasta)["achados"]
        if achados:
            motivos.append("a checagem cruzada achou: " + "; ".join(str(a) for a in achados[:5]))
    except Exception as e:  # noqa: BLE001 (checagem que quebra é motivo para parar, nunca para seguir)
        motivos.append(f"a checagem cruzada não rodou: {type(e).__name__}: {e}")
    t = est.get("tester") if isinstance(est.get("tester"), dict) else {}
    if not t.get("ligado"):
        motivos.append("o tester está desligado: a fila não anda sem o veredicto dele")
    elif est.get("tester_veredicto") != "passou":
        motivos.append(f"o tester não deu \"passou\" (veredicto: {est.get('tester_veredicto') or 'nenhum'})")
    motivos += conferir_revisor(pasta, est)
    return motivos


def _modulo_revisor():
    pasta = str(Path(__file__).resolve().parents[1] / "revisor")
    if pasta not in sys.path:
        sys.path.insert(0, pasta)
    import revisor

    return revisor


def conferir_revisor(pasta: Path, est: dict) -> list[str]:
    """O revisor ligado e "sem correção", conferido no parecer.json pela validação do próprio revisor."""
    r = est.get("revisor") if isinstance(est.get("revisor"), dict) else {}
    if not r.get("ligado"):
        return ["o revisor está desligado: a fila não anda sem o parecer dele"]
    if r.get("situacao") != "sem_correcao":
        return [f"o revisor não deu \"sem correção\" ({r.get('resumo') or r.get('situacao') or 'sem parecer'})"]
    try:
        rv = _modulo_revisor()
        d = ponte.ler_json(pasta / rv.PASTA / rv.ARQUIVO_PARECER)
        p = rv.validar(d.get("parecer"))
        if d.get("situacao") != rv.SEM_CORRECAO or rv.situacao_do_parecer(p) != rv.SEM_CORRECAO:
            return ["o parecer.json do revisor não confirma \"sem correção\""]
    except Exception as e:  # noqa: BLE001
        return [f"o parecer.json do revisor não passa na validação: {type(e).__name__}: {e}"]
    return []


# ── A decisão ───────────────────────────────────────────────────────────────


MENSAGEM = (
    'Leia o último bilhete no fim de {ponte_md} ({linha}, termina com "FIM DO BILHETE") e execute a Sprint. Confirme '
    "que recebeu a linha FIM DO BILHETE antes de começar.\n\n"
    "Esta Sprint veio da fila de bilhetes: é a Sprint {k} de {n}, entregue pela ponte logo depois da Sprint anterior "
    "(execução {anterior}), sem o chat no meio. Na tarefa 1, grave no git o que a Sprint anterior deixou (as Métricas "
    "dela e o bilhete que a fila pôs no fim do ponte.md), no mesmo branch ({branch}). Não há junção à main nesta "
    "Sprint, e nenhum Item do Backlog vai a Entregue: o chat revisa todas as Sprints da fila no fim."
)


def mensagem_da_fila(d: dict, k: int, n: int, anterior: str) -> str:
    cfg = ponte.config()
    numero = (d.get("etapa") or "?").split(" ", 1)
    linha = f"{numero[0]}: {numero[1] if len(numero) > 1 else '?'} · Lote: {d.get('lote') or '?'}"
    return MENSAGEM.format(ponte_md=cfg.relativo(cfg.ponte_md).replace("\\", "/"), linha=linha, k=k, n=n,
                           anterior=anterior, branch=d.get("branch") or "?")  # fmt: skip


def _gravar(pasta: Path, dados: dict) -> dict:
    dados = {**dados, "hora": ponte.agora()}
    ponte.atualizar_estado(pasta, **{CAMPO: dados})
    return dados


def _placar(placar, pasta: Path) -> None:
    """O gancho do placar (o executor regrava o placar com o bloco fila); nunca derruba a fila."""
    if placar is None:
        return
    try:
        placar(pasta)
    except Exception as e:  # noqa: BLE001
        ponte.registrar_evento(pasta, "aviso", f"Métricas não regravadas pela fila: {type(e).__name__}: {e}")


def _parar(pasta: Path, base: dict, motivos: list[str], placar=None) -> dict:
    motivo = "; ".join(motivos)
    ponte.registrar_evento(pasta, "fila", f"a fila parou: {motivo}", situacao=PAROU, esperando=base.get("esperando"))
    dados = _gravar(pasta, {**base, "situacao": PAROU, "motivo": motivo})
    _placar(placar, pasta)
    return dados


def decidir(pasta: Path, *, lancador=None, placar=None) -> dict | None:
    """A fila no fim do lote: segue com o próximo bilhete, para com o motivo ou termina. Sem bilhete esperando e
    sem fila em curso: None, nada muda. Nunca levanta (o motivo de qualquer falha vai no campo fila). `placar`
    (pasta → None): chamado com a decisão já gravada no campo fila, e, seguindo, antes de o próximo lote começar."""
    try:
        return _decidir(pasta, lancador, placar)
    except Exception as e:  # noqa: BLE001 (a fila nunca derruba o fim do lote)
        try:
            return _parar(pasta, {}, [f"erro da fila: {type(e).__name__}: {e}"], placar)
        except Exception:  # noqa: BLE001
            return None


def _decidir(pasta: Path, lancador, placar=None) -> dict | None:
    cfg = ponte.config()
    est = ponte.ler_json(pasta / "estado.json")
    elo = ponte.ler_json(pasta / ARQUIVO_ELO)
    k = int(elo.get("posicao") or 1)
    ids = [*(elo.get("ids") or []), pasta.name]
    arquivos = esperando(cfg.notas)
    base = {"posicao": k, "total": k + len(arquivos), "ids": ids, "esperando": len(arquivos)}
    if not arquivos:
        if not elo:
            ponte.atualizar_estado(pasta, **{CAMPO_DECIDIDA: ponte.agora()})  # bilhete que chegar depois: aguardando
            return None
        ponte.registrar_evento(pasta, "fila", f"a fila terminou: {k} lote(s), nenhum bilhete esperando", situacao=TERMINOU)
        dados = _gravar(pasta, {**base, "total": k, "situacao": TERMINOU, "motivo": None})
        _placar(placar, pasta)
        return dados
    try:
        texto = ler_texto(arquivos[0])
        proximo = {"arquivo": arquivos[0].name, **descrever_bilhete(texto)}
    except (OSError, UnicodeDecodeError) as e:
        return _parar(pasta, base, [f"o bilhete {arquivos[0].name} não se lê: {type(e).__name__}: {e}"], placar)
    base["proximo"] = proximo
    c = ler_config(cfg.arquivo)
    if not c.ligado:
        return _parar(pasta, base, [c.avisos[0] if c.avisos else f"o campo {CAMPO} do bridge.yaml está desligado"], placar)
    motivos = []
    if len(arquivos) > MAXIMO_ESPERANDO and k == 1:
        motivos.append(f"{len(arquivos)} bilhetes esperando: o máximo é {MAXIMO_ESPERANDO} (com a primeira, {MAXIMO_LOTES} Sprints)")
    if k >= MAXIMO_LOTES:
        motivos.append(f"a fila já rodou {k} Sprints, o máximo")
    elif k + len(arquivos) > MAXIMO_LOTES and k > 1:
        motivos.append(f"com {len(arquivos)} bilhete(s) esperando, a fila passaria de {MAXIMO_LOTES} Sprints")
    try:
        configuracao.carregar(cfg.arquivo)
    except configuracao.ErroConfiguracao as e:
        motivos.append(f"o bridge.yaml não carrega: {e}")
    motivos += conferir_lote(pasta, est, elo)
    try:
        atual = descrever_bilhete(cfg.ponte_md.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as e:
        atual = {}
        motivos.append(f"o ponte.md não se lê: {e}")
    motivos += [f"o bilhete {arquivos[0].name}: {m}" for m in conferir_proximo(texto, atual)]
    agora_no = branch_atual(cfg.raiz_projeto)
    if atual.get("branch") and agora_no != atual.get("branch"):
        motivos.append(f"o git está no branch {agora_no or '?'}, e o bilhete é do {atual.get('branch')}")
    fora = mudancas_fora_do_metodo(cfg.raiz_projeto, cfg.notas)
    if fora is None:
        motivos.append("o git status falhou")
    elif fora:
        motivos.append("o git tem mudança fora do que o método deixa: " + ", ".join(fora[:5]) + (" …" if len(fora) > 5 else ""))
    if motivos:
        return _parar(pasta, base, motivos, placar)
    return passar(pasta, arquivos[0], texto, proximo, base, lancador, placar)


# ── A passagem ──────────────────────────────────────────────────────────────


def anexar_ao_ponte(ponte_md: Path, texto: str) -> None:
    """O bilhete no fim do ponte.md, depois de uma linha "---", tudo em CRLF; conferido depois de gravar (o último
    bilhete do chat é este, e o trecho novo não tem fim de linha sem CR). Falha: OSError ou ValueError."""
    molde, _, _ = _checagens()
    antes = ponte_md.read_bytes()
    corpo = texto.rstrip("\n").replace("\n", "\r\n")
    juntar = b"" if antes.endswith(b"\n") or not antes else b"\r\n"
    trecho = juntar + ("\r\n---\r\n\r\n" + corpo + "\r\n").encode("utf-8")
    with ponte_md.open("ab") as f:
        f.write(trecho)
    depois = ponte_md.read_bytes()
    if not depois.startswith(antes) or depois[len(antes):] != trecho:
        raise ValueError("o ponte.md mudou durante a gravação")
    if re.search(rb"(?<!\r)\n", trecho):
        raise ValueError("o trecho gravado tem fim de linha sem CR")
    b = molde.ultimo_do_chat(depois.decode("utf-8"))
    if b is None or "\n".join(b.linhas) != texto.rstrip("\n"):
        raise ValueError("o último bilhete do chat no ponte.md não é o da fila")


def _destino(entregues: Path, nome: str) -> Path:
    alvo = entregues / nome
    n = 2
    while alvo.exists():
        alvo = entregues / f"{Path(nome).stem}-{n}{Path(nome).suffix}"
        n += 1
    return alvo


def mover(arquivo: Path, destino: Path) -> None:
    """O bilhete da fila para entregues\\ (nada se apaga)."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    os.replace(arquivo, destino)


def pedido_de_parar(pasta: Path) -> str | None:
    """Os pedidos de parar na pasta da execução (Parar agora, Parar no fim do item), num texto; None sem pedido."""
    quem = [q for arq, q, _ in PEDIDOS_DE_PARAR if (Path(pasta) / arq).exists()]
    return " e ".join(quem) + " foi pedido com a fila decidindo" if quem else None


def repassar_parada(pasta: Path, nova: Path) -> list[str]:
    """O lote novo da fila já começou: os pedidos de parar da execução que passou vão para ele (o mesmo arquivo na
    pasta nova, criação exclusiva, e um evento "parar"). Devolve os arquivos repassados agora."""
    feitos = []
    for arq, quem, modo in PEDIDOS_DE_PARAR:
        if not (Path(pasta) / arq).exists() or not Path(nova).is_dir():
            continue
        _, criado = ponte.gravar_pedido(Path(nova), arq)
        if criado:
            ponte.registrar_evento(Path(nova), "parar", f"{quem} pedido durante a passagem da fila, na execução {Path(pasta).name}: "
                                   "vale para esta Sprint", modo=modo, origem="operador")  # fmt: skip
            feitos.append(arq)
    return feitos


def repassar_se_seguiu(pasta: Path) -> Path | None:
    """Se a fila desta execução já começou o lote seguinte (campo fila "seguiu" com o id), repassa a ele os pedidos
    de parar desta pasta e devolve a pasta nova; senão, None."""
    dec = ponte.ler_json(Path(pasta) / "estado.json").get(CAMPO)
    if not isinstance(dec, dict) or dec.get("situacao") != SEGUIU or not dec.get("proxima_execucao"):
        return None
    nova = Path(pasta).parent / str(dec["proxima_execucao"])
    if not nova.is_dir():
        return None
    repassar_parada(pasta, nova)
    return nova


def passar(pasta: Path, arquivo: Path, texto: str, proximo: dict, base: dict, lancador=None, placar=None) -> dict:
    """O texto no fim do ponte.md, o arquivo em entregues\\ e o lote pela ponte.entregar. Cada passo fica no campo
    fila antes de acontecer: caindo no meio, ele diz onde parou. O Parar é conferido de novo antes de gravar no
    ponte.md e logo antes de começar o lote; o placar é regravado ("seguiu") antes de o lote começar."""
    cfg = ponte.config()
    k, n = base["posicao"] + 1, base["total"]
    passo = {**base, "situacao": PASSANDO, "motivo": None}
    pedido = pedido_de_parar(pasta)
    if pedido:
        return _parar(pasta, base, [f"{pedido}; o bilhete {arquivo.name} segue na fila, e o ponte.md não mudou"], placar)
    _gravar(pasta, {**passo, "passo": "gravando o bilhete no fim do ponte.md"})
    try:
        anexar_ao_ponte(cfg.ponte_md, texto)
    except (OSError, ValueError, UnicodeDecodeError) as e:
        return _parar(pasta, base, [f"o bilhete {arquivo.name} não entrou no ponte.md ({type(e).__name__}: {e}); ele segue "
                                    "na fila; confira o fim do ponte.md antes de entregar de novo"], placar)  # fmt: skip
    entregues = pasta_da_fila(cfg.notas) / ENTREGUES
    destino = _destino(entregues, f"{pasta.name}-{arquivo.name}")
    _gravar(pasta, {**passo, "passo": f"o bilhete está no fim do ponte.md; movendo para {ENTREGUES}\\{destino.name}"})
    try:
        mover(arquivo, destino)
    except OSError as e:
        return _parar(pasta, base, [f"o bilhete {arquivo.name} já está no fim do ponte.md, mas não saiu da fila "
                                    f"({type(e).__name__}: {e}); a Sprint não começou; tire o arquivo da fila antes de "
                                    "seguir, para ele não entrar duas vezes"], placar)  # fmt: skip
    restam = {**base, "esperando": base["esperando"] - 1}
    onde = (f"o bilhete {arquivo.name} está no fim do ponte.md e em {ENTREGUES}\\{destino.name}, e não volta para a fila; "
            f"a Sprint {proximo.get('lote')} não começou; o chat ou o Product Owner decide se entrega (com a mensagem de sempre)")  # fmt: skip
    pedido = pedido_de_parar(pasta)
    if pedido:
        return _parar(pasta, restam, [f"{pedido}; {onde}"], placar)
    elo = {"posicao": k, "total": n, "ids": base["ids"], "primeira": base["ids"][0], "anterior": pasta.name,
           "bilhete": f"{PASTA}/{ENTREGUES}/{destino.name}", "etapa": proximo.get("etapa"), "lote": proximo.get("lote"),
           "assunto": proximo.get("assunto"), "branch": proximo.get("branch"), "hora": ponte.agora()}  # fmt: skip
    lancar = lancador or ponte.lancar_executor
    seguiu = {**restam, "situacao": SEGUIU, "motivo": None, "proxima_execucao": None, "bilhete": elo["bilhete"],
              "passo": f"o bilhete está no fim do ponte.md e em {ENTREGUES}\\{destino.name}; começando a Sprint"}  # fmt: skip
    _gravar(pasta, seguiu)
    _placar(placar, pasta)  # o placar deste lote, com o bloco fila, antes de o próximo começar

    def lancador_com_elo(nova: Path) -> int:
        ponte.gravar_json(nova / ARQUIVO_ELO, elo)  # antes do executor: ele já nasce sabendo a posição
        ponte.registrar_evento(nova, "fila", f"Sprint {k} de {n} da fila, entregue pela execução {pasta.name}",
                               posicao=k, total=n, anterior=pasta.name)  # fmt: skip
        repassar_parada(pasta, nova)  # o Parar pedido até aqui: o executor já nasce com ele e não roda nada
        return lancar(nova)

    try:
        r = ponte.entregar(mensagem_da_fila(proximo, k, n, pasta.name), lancador=lancador_com_elo,
                           paginador=lambda: "não aberta: Sprint da fila (a página Ao vivo segue a execução nova)")  # fmt: skip
    except Exception as e:  # noqa: BLE001
        return _parar(pasta, restam, [f"a Sprint {proximo.get('lote')} não começou ({type(e).__name__}: {e}); o bilhete está no fim do "
                                      f"ponte.md e em {ENTREGUES}\\{destino.name}, e não volta para a fila; o chat ou o Product Owner decide se "
                                      "entrega (com a mensagem de sempre)"], placar)  # fmt: skip
    ponte.registrar_evento(pasta, "fila", f"a fila seguiu: Sprint {k} de {n} ({linha_fixa.nome_na_tela(proximo.get('etapa'), proximo.get('lote'))}) "
                           f"na execução {r['id']}", situacao=SEGUIU, proxima_execucao=r["id"])  # fmt: skip
    dados = _gravar(pasta, {**seguiu, "passo": None, "proxima_execucao": r["id"]})
    nova = cfg.execucoes / r["id"]
    if repassar_parada(pasta, nova):  # o Parar que chegou com o lote começando (depois do id gravado, quem pede repassa)
        dados = _gravar(pasta, {**dados, "parada_repassada": True})
    return dados


# ── O que se mostra (andamento, doctor) ─────────────────────────────────────

RODANDO = "rodando"  # a execução é um lote da fila e está rodando
AGUARDANDO = "aguardando"  # há bilhete esperando e o lote em curso ainda não terminou: a fila decide no fim dele
DECIDINDO = "decidindo"  # o lote terminou e o executor ainda está vivo: a fila está decidindo
CAIU = "caiu"  # a passagem ficou no meio e o executor não existe mais
EM_CURSO = (RODANDO, AGUARDANDO, DECIDINDO, PASSANDO, SEGUIU)
NO_FIM = (TERMINOU, PAROU, CAIU)


def _proximo_para_mostrar(arquivos: list[Path]) -> dict | None:
    if not arquivos:
        return None
    try:
        return {"arquivo": arquivos[0].name, **descrever_bilhete(ler_texto(arquivos[0]))}
    except Exception as e:  # noqa: BLE001 (mostrar nunca quebra)
        return {"arquivo": arquivos[0].name, "erro": f"{type(e).__name__}: {e}"}


AGUARDANDO_TEXTO = "{n} bilhete(s) esperando; a fila começa quando a primeira Sprint for entregue"


def situacao_da_fila(est: dict, elo: dict, rodando: bool, vivo: bool, n_esperando: int) -> tuple[str, str | None, bool]:
    """A regra única da situação da fila (o andamento, a aba Ao vivo e o doctor): (situacao, motivo, comecou).
    `est`: o estado.json da última execução ({} sem execução); `elo`: o fila.json dela ({} sem ele); `rodando`: o
    lote está rodando; `vivo`: o executor existe. comecou False: a fila ainda não começou (aguardando, com o texto
    AGUARDANDO_TEXTO no motivo, e o próximo passo do chat fica como sem fila). Só calcula; nada lê."""
    est = est if isinstance(est, dict) else {}
    elo = elo if isinstance(elo, dict) else {}
    dec = est.get(CAMPO) if isinstance(est.get(CAMPO), dict) else None
    if dec:
        situacao = dec.get("situacao")
        motivo = dec.get("motivo") if isinstance(dec.get("motivo"), str) else None
        if situacao == SEGUIU and not dec.get("proxima_execucao"):  # o lote seguinte ainda está começando
            situacao = PASSANDO
        if situacao == PASSANDO and not vivo:
            return CAIU, f"a passagem caiu no meio ({dec.get('passo')}); nada recomeça sozinho", True
        return situacao, motivo, True
    if rodando:
        return (RODANDO, None, True) if elo else (AGUARDANDO, None, True)
    if est.get(CAMPO_DECIDIDA) and not elo:  # a decisão já rodou, sem bilhete: quem chegou depois espera (como decidindo)
        return AGUARDANDO, AGUARDANDO_TEXTO.format(n=n_esperando), False
    if vivo:
        return DECIDINDO, None, True
    viu = bool(est.get(CAMPO_VISTA)) and not est.get(CAMPO_DECIDIDA)
    if elo or viu:
        caiu = bool(est.get("parou")) or est.get("estado") == ponte.RODANDO
        quem = "a Sprint da fila" if elo else "a Sprint, com bilhete já esperando durante ela,"
        return PAROU, f"{quem} terminou em \"{est.get('estado')}\" sem a decisão da fila" + (" (o processo caiu)" if caiu else ""), True
    return AGUARDANDO, AGUARDANDO_TEXTO.format(n=n_esperando), False


def para_o_andamento(pasta: Path | None, est: dict) -> dict | None:
    """A fila para o andamento da ponte (e o observa): o campo, quantos esperam, o próximo, os lotes que já rodaram
    nela (ids), a posição (k de n), a situação e o motivo da parada. Sem bilhete esperando e sem fila nesta
    execução: None (nada muda). Só lê; nunca levanta."""
    try:
        cfg = ponte.config()
        arquivos = esperando(cfg.notas)
        elo = ponte.ler_json(pasta / ARQUIVO_ELO) if pasta is not None else {}
        dec = est.get(CAMPO) if isinstance(est.get(CAMPO), dict) else None
        if not arquivos and not elo and not dec:
            return None
        c = ler_config(cfg.arquivo)
        k = int((dec or {}).get("posicao") or elo.get("posicao") or 1)
        if dec and dec.get("ids"):
            lotes = list(dec["ids"])
        elif elo:
            lotes = [*(elo.get("ids") or []), pasta.name]
        else:
            lotes = []
        vivo = ponte.vivo_do_estado(est)
        situacao, motivo, comecou = situacao_da_fila(est, elo, est.get("estado") == ponte.RODANDO, vivo, len(arquivos))
        total = (dec or {}).get("total") or elo.get("total") or k + len(arquivos)
        return {"ligada": c.ligado, "aviso": c.avisos[0] if c.avisos else None, "esperando": len(arquivos),
                "proximo": _proximo_para_mostrar(arquivos), "lotes": lotes, "posicao": k, "total": total,
                "situacao": situacao, "motivo": motivo, "comecou": comecou,
                "proxima_execucao": (dec or {}).get("proxima_execucao")}  # fmt: skip
    except Exception as e:  # noqa: BLE001
        return {"situacao": PAROU, "motivo": f"a fila não se lê: {type(e).__name__}: {e}"}


def decidindo(base: Path | None = None) -> Path | None:
    """A execução no intervalo entre dois lotes: a última, com o lote já encerrado e o executor ainda vivo, e a fila
    por decidir (bilhete esperando ou lote da fila) ou passando (o lote seguinte ainda sem id). É nela que o Parar
    pedido no intervalo fica. None fora do intervalo. Só lê."""
    ultima = ponte.ultima_execucao(base)
    if ultima is None:
        return None
    est = ponte.ler_json(ultima / "estado.json")
    if est.get("estado") == ponte.RODANDO or not ponte.vivo_do_estado(est):
        return None
    dec = est.get(CAMPO) if isinstance(est.get(CAMPO), dict) else None
    if dec:
        sit = dec.get("situacao")
        return ultima if sit == PASSANDO or (sit == SEGUIU and not dec.get("proxima_execucao")) else None
    if est.get(CAMPO_DECIDIDA) and not (ultima / ARQUIVO_ELO).is_file():  # a mesma regra do situacao_da_fila
        return None
    notas = Path(base).parent if base is not None else ponte.config().notas  # <bridge-notes>\\execucoes
    if (ultima / ARQUIVO_ELO).is_file() or esperando(notas):
        return ultima
    return None


def lote_seguinte(base: Path | None, execucao: str) -> Path | None:
    """O lote que a fila começou a partir da execução `execucao` (o fila.json dele aponta para ela), ou None."""
    for pasta in reversed(ponte.execucoes(base)):
        if pasta.name <= execucao:
            break
        if ponte.ler_json(pasta / ARQUIVO_ELO).get("anterior") == execucao:
            return pasta
    return None


def situacao_da_ultima(execucoes: Path, n_esperando: int) -> tuple[str, str | None, bool]:
    """Para o doctor: a regra única (situacao_da_fila) com a última execução lida do disco (estado.json e fila.json),
    sem gravar nada; "rodando" com o executor morto conta como caído. Sem execução: a fila ainda não começou."""
    ultima = ponte.ultima_execucao(Path(execucoes))
    if ultima is None:
        return situacao_da_fila({}, {}, False, False, n_esperando)
    est = ponte.ler_json(ultima / "estado.json")
    vivo = ponte.vivo_do_estado(est)
    return situacao_da_fila(est, ponte.ler_json(ultima / ARQUIVO_ELO), est.get("estado") == ponte.RODANDO and vivo, vivo, n_esperando)


def conferir_esperando(notas: Path) -> list[tuple[str, list[str]]]:
    """Para o doctor: cada bilhete que espera e os achados do molde dele (aviso também). Só lê."""
    molde, _, _ = _checagens()
    saida = []
    for arq in esperando(notas):
        try:
            texto = ler_texto(arq)
            achados = [str(a) for a in molde.conferir(molde.bilhete_do_texto(texto))]
            if not texto.split("\n")[0].startswith(ponte.CABECALHO_IDA):
                achados.insert(0, f'o arquivo não começa pelo cabeçalho "{ponte.CABECALHO_IDA}"')
        except (OSError, UnicodeDecodeError) as e:
            achados = [f"não se lê: {type(e).__name__}: {e}"]
        saida.append((arq.name, achados))
    return saida
