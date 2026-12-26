"""
tools-bridge/ponte/ponte.py — núcleo da ponte entre o Claude do chat e o Claude Code.

Usado pelo servidor MCP (servidor.py) e pelo executor destacado (executor.py). Nada aqui chama
o modelo: só registra execuções, lê o andamento.md e o ponte.md e dispara ou para o executor.
Raiz do projeto, pasta de notas e nomes vêm do bridge.yaml (configuracao.py).

Registro de cada execução em <bridge-notes>/execucoes/<id>/ (fora do git):
  pedido.json    mensagem, sessão a continuar (resume), execução de origem, o que foi liberado
                 (liberar: "web" e/ou "navegador"; padrão: nada) e a etapa e o lote do bilhete
  estado.json    estado, início, fim, pid, sessão do SDK, custo, turnos, tokens, duration_ms,
                 duration_api_ms, subtype, modelo, commit_inicio e commit_fim, erro e a hora da
                 parada (parado_em); parou (hora, último evento e primeiro item sem [x], quando
                 o processo morreu com o estado "rodando")
  eventos.jsonl  eventos resumidos (texto, ferramenta, resultado, erro), um por linha
  saida.md       texto final da execução
  stderr.log     saída de erro do Claude Code (CLI)
  parar          sinal para o executor interromper (criado pela ação parar ou por
                 pedir_parada_agora, a hora dentro)
  parar_no_item  pedido do operador para parar no fim do item em curso (pedir_parada_no_item, a
                 hora dentro): o executor entrega o recado ao agente principal
                 no retorno da ferramenta seguinte, uma vez, e o estado fica "parado" no fim
  custo.json     o custo correndo (contador.py)

Placar de cada execução em <bridge-notes>/placares/<id>.json (versionado; gravado pelo executor
com tools-bridge/placar/placar.py; a ação placar só lê).

Checagens (tools-bridge/checagens/, só leem): o entregar roda a do molde no último bilhete do chat
e devolve os achados em "avisos_molde", sem nunca bloquear a entrega; a ação checar roda molde,
cruzada e atalhos no último par de bilhetes e devolve o relatório.

Estados: rodando · esperando resposta · terminado · parado · erro.
Uma execução por vez: com uma "rodando" (e o processo vivo), outra entrega é recusada.
Com ANTHROPIC_API_KEY no ambiente, entregar, responder e o executor recusam.
Entregar e responder conferem o bridge.yaml do disco antes de criar a execução (conferir_configuracao):
arquivo que não carrega ou parada automática inválida recusa; aviso de custo inválido só avisa.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import configuracao

PASTA = Path(__file__).resolve().parent
EXECUTOR = PASTA / "executor.py"
ACOMPANHAR = PASTA / "acompanhar.ps1"
START = PASTA.parents[1] / "start.ps1"  # na raiz do auto-bridge: sobe o observa e abre a página Ao vivo
ESPERA_PAGINA_S = 15  # o start.ps1 nunca atrasa a entrega mais que isto

RODANDO = "rodando"
ESPERANDO = "esperando resposta"
TERMINADO = "terminado"
PARADO = "parado"
ERRO = "erro"
ESTADOS_FINAIS = (ESPERANDO, TERMINADO, PARADO, ERRO)

CABECALHO_VOLTA = "🟪 BILHETE · Claude Code → Claude do chat"
CABECALHO_IDA = "🟪 BILHETE · Claude do chat → Claude Code"
CABECALHO_BILHETE = "🟪 BILHETE ·"
ULTIMOS_EVENTOS = 15
ESPERA_PARAR_S = 20  # quanto a ação parar espera o executor parar sozinho antes de encerrar


# O que a entrega pode liberar além do padrão (tudo bloqueado)
LIBERAVEIS = {
    "web": "WebSearch e WebFetch saem das ferramentas bloqueadas",
    "navegador": "Claude in Chrome ligado (--chrome) na sessão do Claude Code",
}


class ErroPonte(RuntimeError):
    """Erro com motivo para o Claude do chat (vira erro visível na ferramenta)."""


# ── Configuração (bridge.yaml) ───────────────────────────────────────────────

_config: configuracao.Configuracao | None = None


def config() -> configuracao.Configuracao:
    """A configuração do bridge.yaml, lida no primeiro uso (os testes trocam _config)."""
    global _config
    if _config is None:
        try:
            _config = configuracao.carregar()
        except configuracao.ErroConfiguracao as e:
            raise ErroPonte(str(e)) from e
    return _config


def conferir_configuracao() -> list[str]:
    """Confere o bridge.yaml que está no disco agora (o mesmo arquivo que o servidor leu ao subir),
    antes de criar a execução: carregar e a regra única dos limites (configuracao.py). Arquivo que
    não carrega ou parada automática inválida → ErroPonte com o campo, o valor, o motivo e o que fazer
    (nada é criado nem lançado). Aviso de custo inválido não recusa: volta na lista, para o chat
    contar ao dono. Só lê: o prefixo e as pastas do servidor que já subiu não mudam."""
    arquivo = config().arquivo
    de_novo = "entregue de novo; o Claude Desktop não precisa reiniciar."
    nada = "Entrega recusada, nada foi criado nem lançado:"
    try:
        configuracao.carregar(arquivo)
        dados = configuracao.ler_dados(arquivo)
        configuracao.parada_do_lote(dados, arquivo)
    except configuracao.LimiteInvalido as e:
        raise ErroPonte(f"{nada} {e} Depois, {de_novo}") from e
    except configuracao.ErroConfiguracao as e:
        raise ErroPonte(
            f"{nada} o {configuracao.ARQUIVO} ({arquivo}) não carrega: {str(e).rstrip('.')}. Corrija o "
            f"{configuracao.ARQUIVO} (o doctor.ps1 mostra o mesmo motivo) e {de_novo}"
        ) from e
    try:
        configuracao.teto_do_lote(dados, arquivo)
    except configuracao.LimiteInvalido as e:
        return [f"{e} O lote segue sem o aviso de custo."]
    return []


def _notas(raiz: Path | None = None) -> Path:
    """Pasta de notas; com `raiz` explícita (testes antigos), <raiz>/bridge-notes."""
    return raiz / configuracao.NOTAS if raiz else config().notas


def _execucoes(base: Path | None = None) -> Path:
    return base or config().execucoes


def agora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


# ── Registro ─────────────────────────────────────────────────────────────────


TENTATIVAS_ARQUIVO = 10  # no Windows, um arquivo aberto por outro processo não pode ser trocado nem lido
ESPERA_TENTATIVA_S = 0.05  # na hora da troca: o estado.json é lido pelo observa e gravado pelo executor


def _de_novo(funcao):
    """Roda `funcao`, tentando de novo por até ~0,5 s se o Windows recusar o acesso (PermissionError:
    o outro processo está com o arquivo aberto naquele instante)."""
    for tentativa in range(TENTATIVAS_ARQUIVO):
        try:
            return funcao()
        except PermissionError:
            if tentativa == TENTATIVAS_ARQUIVO - 1:
                raise
            time.sleep(ESPERA_TENTATIVA_S)
    return None


def ler_json(caminho: Path) -> dict:
    try:
        return json.loads(_de_novo(lambda: caminho.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return {}


def gravar_json(caminho: Path, dados: dict) -> None:
    tmp = caminho.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    _de_novo(lambda: os.replace(tmp, caminho))


def atualizar_estado(pasta: Path, **campos) -> dict:
    estado = ler_json(pasta / "estado.json")
    estado.update(campos)
    gravar_json(pasta / "estado.json", estado)
    return estado


def registrar_evento(pasta: Path, tipo: str, texto: str = "", **extra) -> None:
    ev = {"hora": agora(), "tipo": tipo, "texto": texto, **extra}
    with (pasta / "eventos.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")


def ler_eventos(pasta: Path, ultimos: int = ULTIMOS_EVENTOS) -> list[dict]:
    arq = pasta / "eventos.jsonl"
    if not arq.exists():
        return []
    linhas = arq.read_text(encoding="utf-8").splitlines()
    eventos = []
    for linha in linhas[-ultimos:]:
        try:
            eventos.append(json.loads(linha))
        except json.JSONDecodeError:
            eventos.append({"tipo": "ilegível", "texto": linha[:200]})
    return eventos


def execucoes(base: Path | None = None) -> list[Path]:
    """Pastas de execução, da mais antiga para a mais nova (o id começa pela data e hora)."""
    base = _execucoes(base)
    if not base.is_dir():
        return []
    return sorted(p for p in base.iterdir() if p.is_dir())


def ultima_execucao(base: Path | None = None) -> Path | None:
    todas = execucoes(base)
    return todas[-1] if todas else None


def processo_vivo(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        import psutil

        p = psutil.Process(pid)
        return p.is_running() and p.status() != psutil.STATUS_ZOMBIE
    except Exception:  # noqa: BLE001 (sem processo = morto)
        return False


def _hora_curta(iso: str | None) -> str | None:
    try:
        return datetime.fromisoformat(str(iso)).astimezone().strftime("%H:%M:%S")
    except (TypeError, ValueError):
        return None


def conferir_estado(pasta: Path, raiz: Path | None = None) -> dict:
    """Lê o estado; "rodando" com o executor morto é PAROU: vira erro, com o motivo, o último
    evento e o primeiro item sem [x] do andamento.md, gravados no estado (campo parou)."""
    estado = ler_json(pasta / "estado.json")
    if estado.get("estado") == RODANDO and estado.get("pid") and not processo_vivo(estado["pid"]):
        anteriores = ler_eventos(pasta, ultimos=1)
        ultimo = _hora_curta(anteriores[-1].get("hora")) if anteriores else None
        pendente = itens_marcados(raiz)["primeiro_pendente"]
        parou = {"hora": agora(), "ultimo_evento": ultimo, "primeiro_pendente": pendente}
        motivo = (
            "PAROU: o processo não existe mais (encerrado por fora?) · último evento "
            f"{ultimo or '?'} · "
            + (f"{pendente} sem [x]" if pendente else "nenhum item sem [x] no andamento")
        )
        estado = atualizar_estado(pasta, estado=ERRO, fim=agora(), erro=motivo, parou=parou)
        registrar_evento(pasta, "erro", motivo)
    return estado


def em_curso(base: Path | None = None) -> Path | None:
    for pasta in reversed(execucoes(base)):
        if conferir_estado(pasta).get("estado") == RODANDO:
            return pasta
    return None


# ── Disparo do executor ──────────────────────────────────────────────────────


def novo_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]


def flags_destacado() -> int:
    """Processo que sobrevive ao fechamento do Claude Desktop: grupo novo, sem console e
    fora do job do Desktop (CREATE_BREAKAWAY_FROM_JOB)."""
    if sys.platform != "win32":
        return 0
    return (
        subprocess.CREATE_NEW_PROCESS_GROUP
        | subprocess.DETACHED_PROCESS
        | subprocess.CREATE_BREAKAWAY_FROM_JOB
    )


def lancar_executor(pasta: Path) -> int:
    """Inicia executor.py destacado, com o mesmo Python do servidor e o mesmo bridge.yaml.
    Devolve o pid."""
    cfg = config()
    cmd = [sys.executable, str(EXECUTOR), str(pasta)]
    comum = {
        "cwd": str(cfg.raiz_projeto),
        "env": {**os.environ, configuracao.VARIAVEL: str(cfg.arquivo)},
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,  # nunca herdar o stdout do MCP (é o canal do protocolo)
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if sys.platform != "win32":
        return subprocess.Popen(cmd, start_new_session=True, **comum).pid
    try:
        return subprocess.Popen(cmd, creationflags=flags_destacado(), **comum).pid
    except OSError:
        # o job do Desktop pode não permitir sair dele: sem o BREAKAWAY, segue destacado
        flags = flags_destacado() & ~subprocess.CREATE_BREAKAWAY_FROM_JOB
        return subprocess.Popen(cmd, creationflags=flags, **comum).pid


def normalizar_liberar(liberar) -> list[str]:
    """`liberar` da entrega → lista ordenada sem repetição. Aceita None, "web",
    "web,navegador" ou ["web", "navegador"]. Valor fora de LIBERAVEIS é recusado com motivo."""
    if liberar is None:
        return []
    if isinstance(liberar, str):
        itens = [x for x in re.split(r"[\s,;]+", liberar) if x]
    elif isinstance(liberar, list | tuple | set):
        itens = [str(x).strip() for x in liberar if str(x).strip()]
    else:
        raise ErroPonte(f"liberar deve ser texto ou lista, não {type(liberar).__name__}.")
    itens = [x.lower() for x in itens]
    fora = sorted(set(itens) - set(LIBERAVEIS))
    if fora:
        raise ErroPonte(
            f"liberar aceita só {', '.join(sorted(LIBERAVEIS))}; recebi {', '.join(fora)}."
        )
    return sorted(set(itens))


CHAVE_API = "ANTHROPIC_API_KEY"


def recusar_chave_api(ambiente=None) -> None:
    """Com ANTHROPIC_API_KEY no ambiente, o Claude Code cobraria pela API em vez da assinatura
    do dono. Recusa com o motivo; nunca apaga a variável."""
    ambiente = os.environ if ambiente is None else ambiente
    if CHAVE_API in ambiente:
        raise ErroPonte(
            f"{CHAVE_API} está definida no ambiente: o Claude Code cobraria pela API em vez da "
            "assinatura (login do dono). A ponte recusa e não apaga nada. Tire a variável "
            "(Configurações do Windows > Variáveis de ambiente) e reinicie o Claude Desktop."
        )


def comando_janela(id_execucao: str) -> list[str]:
    """Os argumentos do acompanhar.ps1 para uma execução, com as pastas do bridge.yaml."""
    cfg = config()
    return ["-File", str(ACOMPANHAR), "-Id", id_execucao,
            "-Execucoes", str(cfg.execucoes), "-Andamento", str(cfg.andamento_md)]  # fmt: skip


def abrir_janela(id_execucao: str) -> None:
    """Abre o acompanhar.ps1 numa janela nova do PowerShell, já na execução certa.
    A janela é independente: fechá-la não para nada."""
    if sys.platform != "win32":
        raise ErroPonte("a janela de acompanhamento só existe no Windows")
    ps = shutil.which("powershell") or shutil.which("pwsh")
    if not ps:
        raise ErroPonte("PowerShell não encontrado no PATH")
    cmd = [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", *comando_janela(id_execucao)]
    flags = subprocess.CREATE_NEW_CONSOLE | subprocess.CREATE_NEW_PROCESS_GROUP
    # sem stdin/stdout/stderr: a janela usa o console novo dela. Herdar o stdout do servidor
    # MCP misturaria as linhas da janela ao canal do protocolo do Claude Desktop.
    comum = {"cwd": str(config().raiz_projeto), "close_fds": True}
    try:
        subprocess.Popen(cmd, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **comum)
    except OSError:
        subprocess.Popen(cmd, creationflags=flags, **comum)


def abrir_pagina(start: Path | None = None, espera_s: float = ESPERA_PAGINA_S) -> str:
    """Roda o start.ps1 da raiz (sobe o observa se preciso; ele decide se abre o
    navegador) e devolve o texto do campo "pagina": o endereço quando deu certo, ou o motivo. Nunca
    levanta e nunca passa de `espera_s`. Sem herdar o stdout do servidor MCP (canal do protocolo):
    a saída do start vem por pipe; fora do job do Claude Desktop quando ele deixa (o observa que o
    start sobe fica no ar com o Desktop fechado)."""
    start = Path(start) if start else START
    if sys.platform != "win32":
        return "não abriu: o start.ps1 só existe no Windows"
    if not start.is_file():
        return f"não abriu: start.ps1 não encontrado em {start}"
    ps = shutil.which("powershell") or shutil.which("pwsh")
    if not ps:
        return "não abriu: PowerShell não encontrado no PATH"
    cmd = [ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(start), "start"]
    comum = {"cwd": str(start.parent), "stdin": subprocess.DEVNULL, "stdout": subprocess.PIPE,
             "stderr": subprocess.STDOUT, "close_fds": True}  # fmt: skip
    flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        try:
            proc = subprocess.Popen(cmd, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **comum)
        except OSError:  # o job do Desktop pode não permitir sair dele
            proc = subprocess.Popen(cmd, creationflags=flags, **comum)
    except OSError as e:
        return f"não abriu ({type(e).__name__}: {e})"
    try:
        bruto, _ = proc.communicate(timeout=espera_s)
    except subprocess.TimeoutExpired:
        proc.kill()  # só o PowerShell do start; o observa que ele já subiu é outro processo
        try:
            proc.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            pass
        return f"não abriu: o start.ps1 passou de {espera_s:g} s; confira com {start} status"
    linhas = [x.strip() for x in bruto.decode("utf-8", errors="replace").splitlines() if x.strip()]
    if proc.returncode != 0:
        motivo = next((x for x in linhas if x.startswith("ERRO")), linhas[0] if linhas else "sem saída")
        return f"não abriu (start.ps1 saiu com {proc.returncode}): {motivo}; rode {start} para ver"
    endereco = next((m.group(0) for x in linhas if (m := re.search(r"http://127\.0\.0\.1:\d+/", x))), None)
    navegador = next((x for x in linhas if x.startswith("navegador:")), None)
    if not endereco:
        return f"não abriu: o start.ps1 não mostrou o endereço ({linhas[-1] if linhas else 'sem saída'})"
    return endereco + (f" · {navegador}" if navegador else "")


def _pagina(r: dict, paginador) -> dict:
    try:
        r["pagina"] = (paginador or abrir_pagina)()
    except Exception as e:  # noqa: BLE001 (a entrega segue; o motivo vai na resposta)
        r["pagina"] = f"não abriu ({type(e).__name__}: {e})"
    return r


def _abrir(r: dict, janela: bool, abridor) -> dict:
    if not janela:
        r["janela"] = "não aberta (janela=False)"
        return r
    try:
        (abridor or abrir_janela)(r["id"])
        r["janela"] = "aberta"
    except Exception as e:  # noqa: BLE001 (a entrega segue; o motivo vai na resposta)
        r["janela"] = f"não abriu ({type(e).__name__}: {e}); abra à mão: {ACOMPANHAR} -Id {r['id']}"
    return r


def entregar(
    mensagem: str,
    *,
    liberar=None,
    resume: str | None = None,
    origem: str | None = None,
    base: Path | None = None,
    lancador=lancar_executor,
    janela: bool = False,
    abridor=None,
    checar_molde: bool = True,
    paginador=None,
    avisos_configuracao: list[str] | None = None,
) -> dict:
    """Cria a execução e dispara o executor. Recusa se já houver uma em curso, se a
    ANTHROPIC_API_KEY estiver definida ou se o bridge.yaml do disco não passar na conferência
    (conferir_configuracao; o aviso de custo inválido volta em "avisos_configuracao"; o responder
    confere antes e passa a lista pronta). Depois chama o start.ps1 (abrir_pagina): a página Ao vivo
    do observa; o resultado vai em "pagina" e nunca derruba a entrega. Com janela=True (opção;
    padrão False: a tela padrão é a página Ao vivo), abre também o acompanhar.ps1. Com
    checar_molde=True, confere o último bilhete do chat contra o molde e devolve os achados em
    "avisos_molde" (só avisa; nunca bloqueia)."""
    base = _execucoes(base)
    if not mensagem or not mensagem.strip():
        raise ErroPonte("Mensagem vazia: diga ao Claude Code o que fazer (ex.: o pedido do lote).")
    recusar_chave_api()
    liberado = normalizar_liberar(liberar)
    if avisos_configuracao is None:
        avisos_configuracao = conferir_configuracao()
    atual = em_curso(base)
    if atual is not None:
        est = ler_json(atual / "estado.json")
        raise ErroPonte(
            f"Já há uma execução em curso ({atual.name}, desde {est.get('inicio', '?')}). "
            f"Uma por vez: acompanhe com {_nome('andamento')} ou interrompa com {_nome('parar')}."
        )
    etapa_lote = etapa_e_lote_do_pedido()  # a janela mostra a etapa e o lote desta execução
    base.mkdir(parents=True, exist_ok=True)
    pasta = base / novo_id()
    pasta.mkdir()
    gravar_json(
        pasta / "pedido.json",
        {
            "mensagem": mensagem.strip(),
            "resume": resume,
            "origem": origem,
            "criado": agora(),
            "liberar": liberado,
            **etapa_lote,
        },
    )
    atualizar_estado(
        pasta,
        id=pasta.name,
        estado=RODANDO,
        inicio=agora(),
        origem=origem,
        liberar=liberado,
        **etapa_lote,
    )
    registrar_evento(pasta, "entregue", mensagem.strip()[:300], liberar=liberado)
    avisos = avisos_do_molde() if checar_molde else None
    try:
        pid = lancador(pasta)
    except Exception as e:
        motivo = f"não consegui iniciar o executor: {type(e).__name__}: {e}"
        atualizar_estado(pasta, estado=ERRO, fim=agora(), erro=motivo)
        registrar_evento(pasta, "erro", motivo)
        raise ErroPonte(motivo) from e
    atualizar_estado(pasta, pid=pid)
    r = {"id": pasta.name, "estado": RODANDO, "pid": pid, "liberar": liberado}
    if avisos is not None:
        r["avisos_molde"] = avisos
    if avisos_configuracao:
        r["avisos_configuracao"] = avisos_configuracao
    return _abrir(_pagina(r, paginador), janela, abridor)


def _nome(acao: str) -> str:
    """Nome da tool de uma ação; sem configuração legível, o nome da ação."""
    try:
        return config().tool(acao)
    except ErroPonte:
        return acao


def responder(
    mensagem: str,
    *,
    liberar=None,
    base: Path | None = None,
    lancador=lancar_executor,
    janela: bool = False,
    abridor=None,
    paginador=None,
) -> dict:
    """Continua a mesma sessão do Claude Code (resume) da última execução. Sem `liberar`, vale
    o que a execução de origem tinha liberado. Não roda a checagem do molde: a resposta não é
    bilhete novo, e o bilhete do lote já foi conferido no entregar. Confere o bridge.yaml do disco
    antes de tudo (conferir_configuracao): com recusa, a execução de origem não é tocada."""
    base = _execucoes(base)
    avisos_configuracao = conferir_configuracao()
    ultima = ultima_execucao(base)
    if ultima is None:
        raise ErroPonte(f"Nenhuma execução para responder: comece com {_nome('entregar')}.")
    est = conferir_estado(ultima)
    if est.get("estado") == RODANDO:
        raise ErroPonte(
            f"A execução {ultima.name} ainda está rodando: espere ela parar "
            f"({_nome('andamento')}) ou interrompa com {_nome('parar')} antes de responder."
        )
    sessao = est.get("sessao")
    if not sessao:
        raise ErroPonte(
            f"A execução {ultima.name} não tem sessão do Claude Code registrada "
            f"(estado: {est.get('estado')}; erro: {est.get('erro') or '—'}). "
            f"Não dá para continuar: faça uma entrega nova com {_nome('entregar')}."
        )
    if liberar is None:
        liberar = ler_json(ultima / "pedido.json").get("liberar") or []
    return entregar(
        mensagem,
        liberar=liberar,
        resume=sessao,
        origem=ultima.name,
        base=base,
        lancador=lancador,
        janela=janela,
        abridor=abridor,
        checar_molde=False,
        paginador=paginador,
        avisos_configuracao=avisos_configuracao,
    )


def parar(
    *, base: Path | None = None, raiz: Path | None = None, espera_s: float = ESPERA_PARAR_S
) -> dict:
    """Pede ao executor que interrompa; se ele não parar a tempo, encerra o processo. Devolve a
    hora da parada (relógio da máquina), o último item feito e o primeiro sem [x] do
    andamento.md e se a trava (uma execução por vez) ficou livre."""
    base = _execucoes(base)
    pasta = em_curso(base)
    if pasta is None:
        raise ErroPonte("Não há execução em curso para parar.")
    (pasta / "parar").write_text(agora(), encoding="utf-8")
    registrar_evento(pasta, "parar", "interrupção pedida pela ação parar")
    limite = time.monotonic() + espera_s
    while time.monotonic() < limite:
        if conferir_estado(pasta).get("estado") != RODANDO:
            break
        time.sleep(0.5)
    est = ler_json(pasta / "estado.json")
    if est.get("estado") == RODANDO:
        encerrar_arvore(est.get("pid"))
        est = atualizar_estado(
            pasta,
            estado=PARADO,
            fim=agora(),
            erro=f"o executor não parou em {espera_s:.0f} s; processo encerrado pela ação parar",
        )
        registrar_evento(pasta, "parado", est["erro"])
    hora = est.get("parado_em") or est.get("fim") or agora()
    if est.get("estado") == PARADO and not est.get("parado_em"):
        est = atualizar_estado(pasta, parado_em=hora)
    itens = itens_marcados(raiz)
    return {
        "id": pasta.name,
        "estado": est.get("estado"),
        "sessao": est.get("sessao"),
        "hora_parada": hora,
        "ultimo_feito": itens["ultimo_feito"],
        "primeiro_pendente": itens["primeiro_pendente"],
        "trava_livre": em_curso(base) is None,
    }


# ── Parada pedida pelo operador ──────────────────────────────────────────────

ARQUIVO_PARAR = "parar"
ARQUIVO_PARAR_NO_ITEM = "parar_no_item"


def rodando_agora(pasta: Path) -> bool:
    """A execução está rodando (estado "rodando" e o processo vivo, ou ainda sem pid)? Só lê: não
    regrava o estado.json (o observa também usa)."""
    est = ler_json(pasta / "estado.json")
    return est.get("estado") == RODANDO and (not est.get("pid") or processo_vivo(est["pid"]))


def _pasta_da_execucao(execucao: str, base: Path | None = None) -> Path:
    if not isinstance(execucao, str) or not _RX_ID_EXECUCAO.match(execucao):
        raise ErroPonte(f"id de execução inválido: {execucao!r} (letras, números, '-' e '_')")
    pasta = _execucoes(base) / execucao
    if not pasta.is_dir():
        raise ErroPonte(f"execução {execucao} não encontrada")
    return pasta


def gravar_pedido(pasta: Path, arquivo: str) -> tuple[str | None, bool]:
    """Grava o pedido de parada (a hora) com criação exclusiva: dois pedidos juntos (o operador e a
    parada automática) gravam um só. Devolve (hora gravada, True) ou, se o arquivo já existia,
    (hora do primeiro, False)."""
    alvo = pasta / arquivo
    hora = agora()
    try:
        with alvo.open("x", encoding="utf-8") as f:
            f.write(hora)
    except FileExistsError:
        try:
            antes = alvo.read_text(encoding="utf-8").strip() or None
        except OSError:
            antes = None
        return antes, False
    return hora, True


def _pedir_parada(execucao: str, arquivo: str, texto: str, modo: str, base: Path | None) -> dict:
    pasta = _pasta_da_execucao(execucao, base)
    if not rodando_agora(pasta):
        raise ErroPonte(f"A execução {execucao} não está rodando: não há o que parar.")
    hora, criado = gravar_pedido(pasta, arquivo)
    if not criado:
        return {"id": pasta.name, "modo": modo, "pedido_em": hora, "repetido": True}
    registrar_evento(pasta, "parar", texto, modo=modo, origem="operador")
    return {"id": pasta.name, "modo": modo, "pedido_em": hora, "repetido": False}


def pedir_parada_no_item(execucao: str, *, base: Path | None = None) -> dict:
    """O operador pede para parar no fim do item em curso: grava parar_no_item (com a hora) na
    pasta da execução e um evento "parar". Só com a execução rodando (senão ErroPonte, sem gravar
    nada); repetido não muda nada (devolve a hora do primeiro). Não espera o lote parar. A ação parar
    (interromper agora) segue valendo depois deste pedido."""
    return _pedir_parada(execucao, ARQUIVO_PARAR_NO_ITEM, "parada pedida pelo operador: no fim do item em curso", "item", base)


def pedir_parada_agora(execucao: str, *, base: Path | None = None) -> dict:
    """O operador pede para interromper agora: grava o sinal parar (o mesmo da ação parar) e um evento
    "parar", sem esperar o executor parar (o observa responde na hora). Mesmas regras do
    pedir_parada_no_item."""
    return _pedir_parada(execucao, ARQUIVO_PARAR, "interrupção pedida pelo operador: agora", "agora", base)


def encerrar_arvore(pid: int | None) -> None:
    if not pid:
        return
    try:
        import psutil

        pai = psutil.Process(pid)
        for filho in pai.children(recursive=True):
            filho.kill()
        pai.kill()
    except Exception:  # noqa: BLE001, S110 (já terminou)
        pass


# ── Leitura das notas (bridge-notes) ─────────────────────────────────────────


def ultimo_bilhete_de_volta(raiz: Path | None = None) -> str | None:
    """O último bilhete Claude Code → Claude do chat do ponte.md, inteiro."""
    return _ultimo_bilhete(CABECALHO_VOLTA, raiz)


def ultimo_bilhete_do_chat(raiz: Path | None = None) -> str | None:
    """O último bilhete Claude do chat → Claude Code do ponte.md, inteiro."""
    return _ultimo_bilhete(CABECALHO_IDA, raiz)


_RX_ETAPA_LOTE = re.compile(r"^\s*(Fase|Onda):\s*(\S+)\s*·\s*Lote:\s*(\S+)\s*$")


def etapa_e_lote(bilhete: str | None) -> dict:
    """{"etapa", "lote"} da linha fixa `Fase: N · Lote: M` ou `Onda: N · Lote: M` logo abaixo do
    cabeçalho do bilhete (procurada nas primeiras linhas). "etapa" é "Fase N" ou "Onda N". Sem a
    linha: "?" nos dois, nunca adivinhar."""
    for linha in (bilhete or "").splitlines()[1:6]:
        m = _RX_ETAPA_LOTE.match(linha)
        if m:
            return {"etapa": f"{m.group(1)} {m.group(2)}", "lote": m.group(3)}
    return {"etapa": "?", "lote": "?"}


def etapa_e_lote_do_pedido(raiz: Path | None = None) -> dict:
    """Etapa e lote do último bilhete do chat no momento da entrega; ponte.md ilegível: "?"."""
    try:
        return etapa_e_lote(ultimo_bilhete_do_chat(raiz))
    except (OSError, UnicodeDecodeError):
        return etapa_e_lote(None)


def _ultimo_bilhete(cabecalho: str, raiz: Path | None = None) -> str | None:
    texto = (_notas(raiz) / "ponte.md").read_text(encoding="utf-8")
    linhas = texto.splitlines()
    inicios = [i for i, linha in enumerate(linhas) if linha.startswith(cabecalho)]
    if not inicios:
        return None
    ini = inicios[-1]
    fim = len(linhas)
    for j in range(ini + 1, len(linhas)):
        if linhas[j].strip() == "---" or linhas[j].startswith(CABECALHO_BILHETE):
            fim = j
            break
    return "\n".join(linhas[ini:fim]).strip()


def hora_do_bilhete(bilhete: str | None) -> str | None:
    if not bilhete:
        return None
    m = re.search(r"(\d{2}/\d{2}/\d{4} \d{2}:\d{2})", bilhete.splitlines()[0])
    return m.group(1) if m else None


def itens_do_andamento(raiz: Path | None = None) -> str:
    """A seção "Itens do lote atual" do andamento.md."""
    arq = _notas(raiz) / "andamento.md"
    if not arq.exists():
        return f"({arq} não encontrado)"
    texto = arq.read_text(encoding="utf-8")
    m = re.search(r"^## Itens do lote atual.*?(?=^## |\Z)", texto, flags=re.MULTILINE | re.DOTALL)
    return m.group(0).strip() if m else '(seção "Itens do lote atual" não encontrada)'


def itens_marcados(raiz: Path | None = None) -> dict:
    """Do "Itens do lote atual": o último item com [x] e o primeiro sem [x] (None se não há)."""
    secao = itens_do_andamento(raiz)
    feitos, pendentes = [], []
    for linha in secao.splitlines():
        m = re.match(r"^\s*[-*]\s*\[( |x|X)\]\s*(.+)$", linha)
        if m:
            (pendentes if m.group(1) == " " else feitos).append(m.group(2).strip())
    return {
        "ultimo_feito": feitos[-1] if feitos else None,
        "primeiro_pendente": pendentes[0] if pendentes else None,
    }


def resumo_andamento(base: Path | None = None, raiz: Path | None = None) -> dict:
    base = _execucoes(base)
    ultima = ultima_execucao(base)
    resp: dict = {"andamento": itens_do_andamento(raiz)}
    if ultima is None:
        resp["execucao"] = None
        resp["aviso"] = "Nenhuma execução da ponte registrada ainda."
        return resp
    est = conferir_estado(ultima, raiz)
    pedido = ler_json(ultima / "pedido.json")
    resp["execucao"] = {
        "id": ultima.name,
        "estado": est.get("estado"),
        "inicio": est.get("inicio"),
        "fim": est.get("fim"),
        "continua": pedido.get("origem"),
        "pedido": (pedido.get("mensagem") or "")[:300],
        "turnos": est.get("turnos"),
        "custo_usd": est.get("custo_usd"),
        "erro": est.get("erro"),
        "motivo": est.get("motivo"),
        "liberar": pedido.get("liberar") or [],
        "parado_em": est.get("parado_em"),
        "parou": est.get("parou"),
    }
    if est.get("parou"):
        resp["PAROU"] = est.get("erro")
    resp["ultimos_eventos"] = ler_eventos(ultima)
    return resp


# ── Placar (bridge-notes/placares; gravado pelo executor ao fim de cada execução) ──

_RX_ID_EXECUCAO = re.compile(r"^[0-9A-Za-z][0-9A-Za-z_-]*$")
COMANDO_PLACAR = (
    "na raiz do auto-bridge: uv run --project tools-bridge python tools-bridge/placar/placar.py"
)


def _placares() -> Path:
    return config().notas / "placares"


def placar(execucao: str | None = None) -> dict:
    """O placar gravado da execução indicada ou, sem ela, o mais recente. Só lê. Sem placar
    gravado: diz isso e o comando que gera. A execução mais nova ainda sem placar vai no aviso."""
    if execucao is not None and not _RX_ID_EXECUCAO.match(execucao):
        raise ErroPonte(f"id de execução inválido: {execucao!r} (letras, números, '-' e '_')")
    pasta = _placares()
    if execucao is None:
        gravados = sorted(pasta.glob("*.json")) if pasta.is_dir() else []
        if not gravados:
            return {"aviso": "Nenhum placar gravado ainda.", "comando": COMANDO_PLACAR}
        arq = gravados[-1]
    else:
        arq = pasta / f"{execucao}.json"
        if not arq.is_file():
            return {
                "aviso": f"A execução {execucao} não tem placar gravado.",
                "comando": f"{COMANDO_PLACAR} --execucao {execucao}",
            }
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ErroPonte(f"placar ilegível em {arq}: {e}") from e
    r = {"execucao": arq.stem, "arquivo": config().relativo(arq), "placar": dados}
    ultima = ultima_execucao()
    if execucao is None and ultima is not None and ultima.name > arq.stem:
        r["aviso"] = (
            f"A execução mais nova ({ultima.name}) ainda não tem placar; este é o de {arq.stem}."
        )
    return r


# ── Checagens (tools-bridge/checagens; só leem) ──────────────────────────────


def _checagens():
    """Os módulos molde, cruzada e atalhos, importados só no uso (os testes trocam esta função)."""
    pasta = str(Path(__file__).resolve().parents[1] / "checagens")
    if pasta not in sys.path:
        sys.path.insert(0, pasta)
    import atalhos
    import cruzada
    import molde

    return molde, cruzada, atalhos


def _falha(e: Exception) -> str:
    return f"{type(e).__name__}: {e}"


def avisos_do_molde(raiz: Path | None = None) -> list[str]:
    """Os achados do molde no último bilhete do chat do ponte.md, um texto por achado ("linha N ·
    tipo: o quê"). Sem bilhete do chat ou com a checagem quebrada, o motivo vira aviso: nunca
    levanta erro (a entrega não pode cair pela checagem)."""
    try:
        molde, _, _ = _checagens()
        texto = (_notas(raiz) / "ponte.md").read_text(encoding="utf-8")
        b = molde.ultimo_do_chat(texto)
        if b is None:
            return [f'não há bilhete do chat ("{CABECALHO_IDA}") no ponte.md para conferir']
        return [str(a) for a in molde.conferir(b)]
    except Exception as e:  # noqa: BLE001 (falha da checagem vira aviso visível, nunca bloqueio)
        return [f"a checagem do molde não rodou: {_falha(e)}"]


def checar() -> dict:
    """Roda as três checagens no último par de bilhetes do ponte.md e nos arquivos versionados da
    raiz do projeto e devolve o relatório. Só lê. Uma checagem que quebra vira "erro" na parte
    dela; as outras seguem."""
    cfg = config()
    ponte_md = cfg.ponte_md
    raiz_projeto = cfg.raiz_projeto
    r: dict = {"ponte_md": cfg.relativo(ponte_md), "so_le": True}
    try:
        molde, cruzada, atalhos = _checagens()
    except Exception as e:  # noqa: BLE001
        raise ErroPonte(f"checagens indisponíveis: {_falha(e)}") from e
    texto = None
    try:
        texto = ponte_md.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        r["molde"] = r["cruzada"] = {"erro": f"ponte.md não lido: {_falha(e)}"}
    if texto is not None:
        try:
            b, achados = molde.conferir_texto(texto)
            r["molde"] = {"bilhete": molde.descrever(b), "achados": [str(a) for a in achados]}
        except Exception as e:  # noqa: BLE001
            r["molde"] = {"erro": _falha(e)}
        try:
            c = cruzada.conferir_texto(texto, raiz_projeto, cfg.kanban_pasta)
            r["cruzada"] = {**c, "achados": [str(a) for a in c["achados"]]}
        except Exception as e:  # noqa: BLE001
            r["cruzada"] = {"erro": _falha(e)}
    try:
        r["atalhos"] = atalhos.relatorio(raiz_projeto)
    except Exception as e:  # noqa: BLE001
        r["atalhos"] = {"erro": _falha(e)}

    def _n(parte: str) -> str:
        p = r[parte]
        return "erro" if "erro" in p else f"{len(p['achados'])} achado(s)"

    a = r["atalhos"]
    r["resumo"] = (
        f"molde: {_n('molde')} · cruzada: {_n('cruzada')} · atalhos: "
        + ("erro" if "erro" in a else f"{a['total']} ({a['fora_do_formato']} fora do formato)")
    )
    return r


def ha_execucao_em_curso(base: Path | None = None) -> dict | None:
    """Para outras ferramentas (doctor, lançadores): a execução rodando, se houver."""
    pasta = em_curso(base)
    if pasta is None:
        return None
    est = ler_json(pasta / "estado.json")
    return {"id": pasta.name, "inicio": est.get("inicio"), "pid": est.get("pid")}
