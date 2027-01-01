r"""
tools-bridge/observa/ao_vivo.py — o cálculo dos dados da aba "Ao vivo" do observa.

Só cálculo: recebe o que o observa.py já leu (estado.json e eventos.jsonl da execução mais recente, o
andamento.md e as execuções medidas) e devolve o dicionário da rota /api/ao-vivo. Não abre arquivo,
não grava nada e não estima nada: todo número vem de uma hora gravada pela ponte (relógio da máquina).

O que a rota devolve:
  execucao  id, etapa, lote, estado (o do estado.json), parou (rodando com o processo morto), início,
            fim, agora (relógio da ponte), decorrido_s (fim, ou agora, − início) e motivo (o do fim, do
            estado.json; o painel diz por que parou);
  itens     os itens de "Itens do lote atual" do andamento.md: n, total, texto, feito, hora (a hora
            HH:MM escrita no item feito) e estado (feito, em curso, esperando, parou ou pendente);
  faixa     as durações medidas dos lotes anteriores (execuções terminadas com início e fim, sem a
            atual): mínimo, mediana, máximo e quantos; com menos de 2, null;
  agentes   um por agente (o principal primeiro; depois cada subagente, na ordem em que foi chamado):
            nome, papel, modelo, início, fim, atividade de agora (tipo, alvo, desde), última fala,
            trechos de atividade (tipo, início, fim, duracao_s, resultado, texto) e passos (cada fala
            com os eventos que vieram depois dela);
  alerta    esperando (você), parou, erro ou freio (só execução antiga, de quando havia o freio
            automático, que saiu), com o texto; nada a avisar → null;
  custo_usd o custo do estado.json só com a execução terminada (qualquer estado final); rodando, null.
  custo     o custo correndo (do custo.json do contador): custo_usd, chamadas,
            ultima_em, motivo (custo_usd null), aviso (custo.teto_lote_usd gravado no início do lote,
            limites_lote do estado.json; sem ele, null) e passou (custo_usd ≥ aviso; sem um dos dois,
            false), parada (custo.parada_lote_usd gravado no início do lote; desligada, null) e chegou
            (custo_usd ≥ parada; sem um dos dois, false) e comparacao (gravada pelo executor no fim: contador_usd, custo_sdk_usd,
            custo_sdk_proprio_usd, diferenca_usd, continuacao e motivo; antes do fim, null).
            Execução sem custo.json: custo null e custo_motivo com o motivo.
  parada    o pedido de parada: estado (nenhuma, pedida, recado entregue ou parado),
            modo (item ou agora), pedida_em, recado_em, parado_em, origem (operador ou limite, do
            estado.json), limite (a parada automática do início do lote; desligada, null),
            limite_atingido_em e inativa_motivo (parada ligada que não vai funcionar neste lote:
            contador sem número, com o motivo gravado pelo executor).
  pode_parar a execução roda (ou a fila decide ou passa ao lote seguinte) e a página foi pedida deste computador
             (o botão Parar).
  onde      o bloco "Onde estamos" (bloco_onde, montado pelo observa.py com a função ciclo() da aba Ciclo,
            a regra única do "agora" e dos portões): lote, cards, situacao, destaque, as 7 etapas (nome,
            com quem, estado, cor, texto curto), os 3 portões, o "agora" e os textos agora, com quem está e
            depois; motivo (ponte.md ilegível agora: sem as etapas) e aviso (ponte.md não encontrado).

Regras das atividades (as do rascunho): pensar, ler, escrever, comando, testar, git e, para o principal
com subagente rodando, esperar. Um comando vai da hora do evento "comando" à do "retorno" com o mesmo
"cmd" (sem "cmd", execuções antigas: o comando pendente mais antigo). Tipo do comando: testar (roda
pytest ou ruff, o mesmo critério do executor, ou o retorno traz "N passed/failed"), git (git add,
commit ou push), ler (sed -n, cat, grep, ls, head, tail, wc, find, git log/status/diff/show, sem
redirecionamento) ou comando. Teste com resultado: passou, falhou (erro, "N failed" com N > 0, ou
"error"/"errors" fora de "0 errors" e "no errors") ou sem resultado. Leitura e edição (Read, Edit, Write) não têm retorno gravado: são trechos de duração zero
na hora do evento. "Pensar" é o tempo entre um retorno (ou a ação anterior) e a ação seguinte do mesmo
agente. Execução antiga, sem o campo "agente" nos eventos: tudo no principal.

eventos.jsonl lido enquanto o executor grava: linha que não é JSON (a última pode vir pela metade)
fica de fora e é contada em linhas_ilegiveis.
"""

from __future__ import annotations

import json
import re
import statistics
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ponte"))

import executor  # noqa: E402  (roda_testes: o mesmo critério de teste do executor e do placar)
import fila  # noqa: E402  (situacao_da_fila: a mesma regra do andamento e do doctor, sem cópia aqui)
import linha_fixa  # noqa: E402  (a seção do andamento com Lote ou Sprint)
import previsao as previsao_mod  # noqa: E402  (a previsão de cada tarefa e a faixa central)
from ponte import pid_do_estado as ponte_pid  # noqa: E402  (o pid e, quando há, a hora de início: pid reaproveitado não conta)

PRINCIPAL = "Desenvolvedor"  # o agente principal (o bloco Desenvolvedor da aba); ao lado, PAPEL_PRINCIPAL
PAPEL_PRINCIPAL = "Claude Code · agente principal"
FINAIS = ("esperando resposta", "terminado", "parado", "erro")
TIPOS = ("pensar", "ler", "escrever", "comando", "testar", "git", "esperar")

_RX_GIT = re.compile(r"\bgit\s+(?:-\S+\s+)*(?:add|commit|push)\b")
_RX_REDIRECIONA = re.compile(r"<<|>>|cat\s*>|\s>\s*\S")
_RX_LER = re.compile(
    r"^(?:cd\s+[^;&]+[;&]+\s*)?(?:sed\s+-n|cat\s|grep|rg\s|ls\b|head|tail|wc|find|file\s|sha256sum|"
    r"git\s+(?:log|status|diff|show))"
)
_RX_PASSOU_FALHOU = re.compile(r"\d+ (?:passed|failed)")
# "N failed" com N > 0, ou "error(s)" que não venha depois de "0 " ou "no " ("Found 0 errors", "no errors": não é falha)
_RX_FALHOU = re.compile(r"\b[1-9]\d* failed|(?<!\b0 )(?<!\bno )\berrors?\b", re.IGNORECASE)
_RX_PASSOU = re.compile(r"\bpassed\b|All checks passed", re.IGNORECASE)
_RX_ITEM = re.compile(r"^\s*[-*]\s*\[( |x|X)\]\s*(.+?)\s*$")
_RX_K_M = re.compile(r"^(\d+)/(\d+)$")
_RX_HORA = re.compile(r"^\d{1,2}:\d{2}$")


# ── Leitura do texto já lido ─────────────────────────────────────────────────


def eventos_do_texto(texto: str | None) -> tuple[list[dict], int]:
    """(eventos com hora legível, quantas linhas ficaram de fora). A última linha pode estar pela
    metade (o executor grava enquanto o observa lê): sem JSON válido, fica de fora."""
    eventos, ilegiveis = [], 0
    for linha in (texto or "").splitlines():
        if not linha.strip():
            continue
        try:
            ev = json.loads(linha)
        except json.JSONDecodeError:
            ilegiveis += 1
            continue
        if not isinstance(ev, dict) or _data(ev.get("hora")) is None:
            ilegiveis += 1
            continue
        eventos.append(ev)
    return eventos, ilegiveis


def _data(iso) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo is not None else None  # sem fuso, a conta de horas não é segura


def _iso(d: datetime | None) -> str | None:
    return d.isoformat(timespec="seconds") if d else None


def _seg(a: datetime, b: datetime) -> int:
    return max(0, round((b - a).total_seconds()))


def itens_do_andamento(andamento: str | None) -> tuple[str | None, list[dict]]:
    """(título da seção, itens) de "## Itens do lote atual" (ou "## Itens da Sprint atual") do andamento.md, pela
    regra do linha_fixa.py; o título com as palavras gravadas ("Fase 10 · Sprint 43" → "Fase 10 · Lote 43"). Item no
    formato "- [x] k/M · texto · HH:MM · resultado": n e total de k/M; a hora só se o terceiro pedaço for HH:MM."""
    secao = linha_fixa.secao_do_andamento(andamento)
    if not secao:
        return None, []
    titulo = linha_fixa.nome_do_lote(secao[1].strip().strip("()").strip() or None)
    itens = []
    for linha in secao[2].splitlines():
        mi = _RX_ITEM.match(linha)
        if not mi:
            continue
        partes = [p.strip() for p in mi.group(2).split(" · ")]
        km = _RX_K_M.match(partes[0])
        n, total = (int(km.group(1)), int(km.group(2))) if km else (len(itens) + 1, None)
        resto = partes[1:] if km else partes
        texto = resto[0] if resto else ""
        hora = resto[1] if len(resto) > 1 and _RX_HORA.match(resto[1]) else None
        itens.append({"n": n, "total": total, "texto": texto, "feito": mi.group(1) != " ",
                      "hora": hora if mi.group(1) != " " else None})  # fmt: skip
    return titulo, itens


# ── Faixa medida ─────────────────────────────────────────────────────────────


def faixa(execs: list[dict], atual: str | None) -> dict | None:
    """A faixa das durações (fim − início, relógio da ponte) das execuções terminadas, sem a atual e sem as
    encadeadas (continuacao: a que continua outra e a continuada não são uma Sprint inteira): a metade central (p25_s
    a p75_s, do 25º ao 75º percentil) com a mediana; min_s e max_s seguem junto. O mesmo para o custo próprio (custo:
    p25, mediana e p75, ou None). Menos de 2 durações: None. Com o histórico do observa (faixa_do_historico), vale
    a dele, a mesma da aba Ciclo."""
    duracoes, custos = [], []
    for x in execs:
        if x.get("id") == atual or x.get("estado") != "terminado" or x.get("continuacao"):
            continue
        ini, fim = _data(x.get("inicio")), _data(x.get("fim"))
        if ini and fim and fim >= ini:
            duracoes.append(round((fim - ini).total_seconds()))
            if _numero(x.get("custo_proprio")) is not None:
                custos.append(float(x["custo_proprio"]))
    fd = previsao_mod.faixa_central(duracoes)
    if fd is None:
        return None
    fc = previsao_mod.faixa_central(custos)
    return {"p25_s": round(fd["p25"]), "mediana_s": round(fd["mediana"]), "p75_s": round(fd["p75"]),
            "min_s": min(duracoes), "max_s": max(duracoes), "n": fd["n"],
            "custo": fc and {"p25": round(fc["p25"], 2), "mediana": round(fc["mediana"], 2), "p75": round(fc["p75"], 2), "n": fc["n"]},
            "fonte": "execuções terminadas antes desta (Métricas gravadas e estado.json); duração = fim − início; a metade central (25% a 75%)"}  # fmt: skip


def faixa_do_historico(h: dict, atual: str | None = None) -> dict | None:
    """A faixa da aba Ao vivo a partir do histórico das Sprints do observa (a mesma regra da aba Ciclo). A Sprint
    `atual`, já terminada, não conta na própria faixa: sai do histórico e entra a anterior às 20 últimas."""
    if not isinstance(h, dict):
        return None
    sprints = h.get("sprints") if isinstance(h.get("sprints"), list) else None
    if atual and sprints and any(isinstance(s, dict) and s.get("id") == atual for s in sprints):
        janela = [s for s in sprints if isinstance(s, dict) and s.get("id") != atual][-previsao_mod.JANELA_FAIXA:]
        d = previsao_mod.faixa_central([s["duracao_s"] for s in janela if _numero(s.get("duracao_s")) is not None])
        c = previsao_mod.faixa_central([s["custo_usd"] for s in janela if _numero(s.get("custo_usd")) is not None])
        fd = d and {"p25_s": round(d["p25"]), "mediana_s": round(d["mediana"]), "p75_s": round(d["p75"]), "n": d["n"]}
        fcu = c and {"p25": round(c["p25"], 2), "mediana": round(c["mediana"], 2), "p75": round(c["p75"], 2), "n": c["n"]}
    else:
        fd, fcu = h.get("faixa_duracao"), h.get("faixa_custo")
    if not fd:
        return None
    return {**fd, "custo": fcu,
            "fonte": "Sprints terminadas antes desta, inteiras (Métricas gravadas); duração = fim − início; a metade central (25% a 75%)"}


# ── Atividades de um agente ──────────────────────────────────────────────────


def tipo_do_comando(comando: str, retorno: str | None = None) -> str:
    """testar, git, ler ou comando (as regras do rascunho, com o critério de teste do executor)."""
    c = str(comando or "").removesuffix(" …").strip()
    if executor.roda_testes(c) or (retorno and _RX_PASSOU_FALHOU.search(retorno)):
        return "testar"
    if _RX_GIT.search(c):
        return "git"
    if not _RX_REDIRECIONA.search(c) and _RX_LER.match(c):
        return "ler"
    return "comando"


def resultado_do_teste(retorno: dict) -> str:
    texto = str(retorno.get("texto") or "")
    if retorno.get("erro") or _RX_FALHOU.search(texto):
        return "falhou"
    if _RX_PASSOU.search(texto):
        return "passou"
    return "sem resultado"


def _trecho(tipo: str, inicio: datetime, fim: datetime, texto: str = "", **extra) -> dict:
    return {"tipo": tipo, "inicio": _iso(inicio), "fim": _iso(fim), "duracao_s": _seg(inicio, fim),
            "texto": texto, **extra}  # fmt: skip


def trechos(eventos: list[dict], t0: datetime, ate: datetime, vivo: bool, filhos: dict[str, dict]) -> list[dict]:
    """Os trechos de atividade de um agente, na ordem. `filhos`: {id da chamada: {inicio, fim}} dos
    subagentes que este agente abriu (o principal espera enquanto um deles roda). `vivo`: a execução
    roda, e o que está aberto vai até `ate` com "vivo": true."""
    lista: list[dict] = []
    livre = t0
    abertos: dict[str, dict] = {}  # cmd → trecho aberto
    fila: list[dict] = []  # comandos sem cmd, na ordem

    def _pensar_ate(h: datetime) -> None:
        nonlocal livre
        if not abertos and not fila and h > livre:
            lista.append(_trecho("pensar", livre, h))
        livre = max(livre, h)

    for ev in eventos:
        h = _data(ev.get("hora"))
        tipo = ev.get("tipo")
        if tipo == "comando":
            _pensar_ate(h)
            t = {"tipo": tipo_do_comando(ev.get("texto")), "_ini": h, "texto": str(ev.get("texto") or "")}
            if ev.get("cmd"):
                abertos[str(ev["cmd"])] = t
            else:
                fila.append(t)
        elif tipo == "retorno":
            t = abertos.pop(str(ev["cmd"]), None) if ev.get("cmd") else (fila.pop(0) if fila else None)
            if t is None:
                continue
            k = tipo_do_comando(t["texto"], str(ev.get("texto") or ""))
            extra = {"retorno": str(ev.get("texto") or "")}
            if k == "testar":
                extra["resultado"] = resultado_do_teste(ev)
            lista.append(_trecho(k, t["_ini"], h, t["texto"], **extra))
            livre = max(livre, h)
        elif tipo in ("leitura", "edicao"):
            _pensar_ate(h)
            lista.append(_trecho("ler" if tipo == "leitura" else "escrever", h, h, str(ev.get("texto") or "")))
        elif tipo == "subagente":
            _pensar_ate(h)
            filho = filhos.get(str(ev.get("id"))) or {}
            fim = filho.get("fim")
            if fim is None:  # o subagente ainda roda (ou a execução acabou sem o retorno dele)
                abertos["agente:" + str(ev.get("id"))] = {"tipo": "esperar", "_ini": h, "texto": str(ev.get("nome") or "")}
            else:
                lista.append(_trecho("esperar", h, fim, str(ev.get("nome") or "")))
                livre = max(livre, fim)
    for t in [*abertos.values(), *fila]:
        lista.append(_trecho(t["tipo"], t["_ini"], max(ate, t["_ini"]), t["texto"], **({"vivo": True} if vivo else {})))
    if not abertos and not fila and ate > livre:
        lista.append(_trecho("pensar", livre, ate, **({"vivo": True} if vivo else {})))
    lista.sort(key=lambda t: (_data(t["inicio"]), _data(t["fim"])))
    return lista


def passos(eventos: list[dict]) -> list[dict]:
    """Cada fala (evento texto) com os eventos que vieram depois dela, até a fala seguinte, na ordem.
    Eventos antes da primeira fala ficam num passo sem texto."""
    lista: list[dict] = []
    for ev in eventos:
        curto = {k: ev[k] for k in ("hora", "tipo", "texto", "erro", "cmd") if k in ev}
        if ev.get("tipo") == "texto":
            lista.append({"hora": ev.get("hora"), "texto": ev.get("texto"), "eventos": []})
        elif ev.get("tipo") in ("entregue", "inicio", "resultado", "fim", "pedido"):  # o pedido é da aba Terminal
            continue
        else:
            if not lista:
                lista.append({"hora": ev.get("hora"), "texto": None, "eventos": []})
            lista[-1]["eventos"].append(curto)
    return lista


def _atividade(lista: list[dict], estado: str | None, parou: bool, terminou: datetime | None,
               ate: datetime) -> dict:  # fmt: skip
    """A atividade de agora: com a execução rodando, o último trecho aberto; senão, o fim."""
    if parou or estado in ("erro", "parado"):
        return {"tipo": "parar", "alvo": "a execução parou", "desde": _iso(terminou or ate)}
    if estado == "esperando resposta":
        return {"tipo": "esperar", "alvo": "a sua resposta", "desde": _iso(terminou or ate)}
    if estado != "rodando" or terminou is not None:
        return {"tipo": "terminado", "alvo": estado or "sem estado", "desde": _iso(terminou or ate)}
    vivos = [t for t in lista if t.get("vivo")]
    if not vivos:
        return {"tipo": "pensar", "alvo": "decidindo o próximo passo", "desde": _iso(ate)}
    t = next((x for x in vivos if x["tipo"] == "esperar"), vivos[-1])
    alvo = t["texto"] or ("decidindo o próximo passo" if t["tipo"] == "pensar" else "")
    if t["tipo"] == "esperar":
        alvo = f"o subagente {t['texto']}".strip()
    return {"tipo": t["tipo"], "alvo": alvo, "desde": t["inicio"]}


# ── O cálculo da rota ────────────────────────────────────────────────────────


def _alerta(estado: dict, parou: bool, itens: list[dict], ultimo: str | None) -> dict | None:
    pendente = next((f"{i['n']}. {i['texto']}" for i in itens if not i["feito"]), None)
    feito = next((f"{i['n']}. {i['texto']}" for i in reversed(itens) if i["feito"]), None)
    onde = (f" · última tarefa feita: {feito}" if feito else "") + (f" · primeira sem [x]: {pendente}" if pendente else "")
    est = estado.get("estado")
    if parou or (est == "erro" and estado.get("parou")):
        return {"tipo": "parou", "texto": f"A execução parou: o processo não existe mais · último evento {ultimo or '?'}{onde}"}
    if est == "esperando resposta" and estado.get("vazia") is True:  # zero turnos: nada feito, sem pergunta
        return {"tipo": "esperando", "texto": "Precisa de você: a execução voltou vazia, nada foi feito; "
                "a mesma mensagem pode ser reenviada pelo chat"}  # fmt: skip
    if est == "esperando resposta":
        return {"tipo": "esperando", "texto": f"Precisa de você: {estado.get('motivo') or 'a execução espera uma resposta'}"}
    if est == "parado" and str(estado.get("motivo") or "").startswith("freio de custo"):
        return {"tipo": "freio", "texto": f"{estado['motivo'][:1].upper()}{estado['motivo'][1:]}{onde}"}
    if est == "parado":
        return {"tipo": "parou", "texto": f"A execução foi parada: {estado.get('motivo') or estado.get('erro') or 'sem motivo gravado'}{onde}"}
    if est == "erro":
        return {"tipo": "erro", "texto": f"A execução terminou com erro: {estado.get('erro') or 'sem motivo gravado'}{onde}"}
    return None


def _numero(valor) -> float | None:
    return valor if isinstance(valor, int | float) and not isinstance(valor, bool) else None


def bloco_do_custo(custo, estado: dict, rodando: bool) -> tuple[dict | None, str | None]:
    """(custo, custo_motivo) da rota. `custo`: o custo.json lido (dict), o motivo de não ter lido
    (str) ou None (não existe)."""
    if not isinstance(custo, dict):
        if isinstance(custo, str):
            return None, custo
        if rodando:
            return None, "o contador ainda não gravou o custo.json desta execução"
        return None, "execução sem custo.json (de antes do contador de custo)"
    limites = estado.get("limites_lote") if isinstance(estado.get("limites_lote"), dict) else {}
    valor, aviso = _numero(custo.get("custo_usd")), _numero(limites.get("teto_lote_usd"))
    parada = _numero(limites.get("parada_lote_usd"))
    return {
        "custo_usd": valor,
        "chamadas": _numero(custo.get("chamadas")),
        "ultima_em": custo.get("ultima_em") if isinstance(custo.get("ultima_em"), str) else None,
        "motivo": None if valor is not None else (str(custo.get("motivo") or "sem custo no custo.json")),
        "aviso": aviso,
        "passou": valor is not None and aviso is not None and valor >= aviso,
        "parada": parada,
        "chegou": valor is not None and parada is not None and valor >= parada,
        "comparacao": _comparacao(custo.get("comparacao")),
    }, None


def _comparacao(comp) -> dict | None:
    """A comparação do fim (contador × custo final do SDK), só com os campos conhecidos; sem ela, None."""
    if not isinstance(comp, dict):
        return None
    return {
        "contador_usd": _numero(comp.get("contador_usd")),
        "custo_sdk_usd": _numero(comp.get("custo_sdk_usd")),
        "custo_sdk_proprio_usd": _numero(comp.get("custo_sdk_proprio_usd")),
        "diferenca_usd": _numero(comp.get("diferenca_usd")),
        "continuacao": bool(comp.get("continuacao")),
        "motivo": str(comp["motivo"]) if comp.get("motivo") else None,
    }


def bloco_da_parada(estado: dict, pedidos: dict | None) -> dict:
    """O estado do pedido de parada: parado (estado.json "parado"), recado entregue (recado_entregue_em
    gravado pelo executor), pedida (parar_no_item ou parar na pasta) ou nenhuma. `pedidos`: {"item": hora
    ou None, "agora": hora ou None} dos arquivos que existem."""
    pedidos = pedidos or {}
    modo = "agora" if "agora" in pedidos else "item" if "item" in pedidos else None
    limites = estado.get("limites_lote") if isinstance(estado.get("limites_lote"), dict) else {}
    limite = _numero(limites.get("parada_lote_usd"))
    origem = estado.get("parada_origem") if estado.get("parada_origem") in ("operador", "limite") else None
    r = {"estado": "nenhuma", "modo": modo, "pedida_em": pedidos.get(modo) if modo else None,
         "recado_em": estado.get("recado_entregue_em"), "parado_em": estado.get("parado_em"),
         "origem": origem, "limite": limite,
         "limite_atingido_em": estado.get("limite_atingido_em") if isinstance(estado.get("limite_atingido_em"), str) else None,
         "inativa_motivo": (str(estado["parada_inativa_motivo"]) if limite is not None and estado.get("parada_inativa_motivo")
                            else None)}  # fmt: skip
    if estado.get("estado") == "parado":
        r["estado"] = "parado"
    elif r["recado_em"]:
        r["estado"] = "recado entregue"
    elif modo:
        r["estado"] = "pedida"
    return r


# ── O bloco "Onde estamos" (chave onde) ──────────────────────────────────────

COM_QUEM = ("Quadro", "Chat", "Chat", "Desenvolvedor", "Desenvolvedor", "Chat", "Chat")  # o do desenho aprovado; 3 e 4: o Claude Code
_RX_ITEM_DO_COMMIT = re.compile(r"\bitem (\d+)/(\d+)\b")


def commits_do_texto(texto: str | None) -> list[dict]:
    """Os eventos "commit" do eventos.jsonl (hora e texto), na ordem; só as linhas com "commit" são lidas
    como JSON, e a que não é JSON fica de fora (a última pode vir pela metade)."""
    lista = []
    for linha in (texto or "").splitlines():
        if '"commit"' not in linha:
            continue
        try:
            ev = json.loads(linha)
        except json.JSONDecodeError:
            continue
        if isinstance(ev, dict) and ev.get("tipo") == "commit" and _data(ev.get("hora")):
            lista.append({"hora": ev["hora"], "texto": str(ev.get("texto") or "")})
    return lista


def _tempo(s: float | int | None) -> str | None:
    """Duração curta do bloco: "40 s", "21 min", "1 h 05 min"; sem número, None."""
    if not isinstance(s, int | float) or isinstance(s, bool):
        return None
    s = max(0, round(s))
    if s < 60:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min"
    return f"{s // 3600} h {s % 3600 // 60:02d} min"


def _hh(iso) -> str | None:
    d = _data(iso)
    return d.strftime("%H:%M") if d else None


def onde_vazio(motivo: str, lote: dict | None = None) -> dict:
    """O bloco sem as etapas: o motivo (ponte.md ilegível agora, por exemplo), para a aba não cair."""
    return {"lote": lote, "cards": [], "situacao": "sem dados", "destaque": None, "cor": "none", "etapas": [],
            "portoes": [], "agora": None, "textos": {"agora": "—", "com_quem": "—", "depois": "—"},
            "motivo": motivo, "aviso": None,
            "bilhete": {"etapa": None, "lote": None, "cards": [], "assunto": None, "itens": [], "linha": None,
                        "completo": False, "faltas": [], "motivo": motivo}}  # fmt: skip


def bloco_onde(c: dict, dados: dict, commits: list[dict], ponte_ausente: bool = False) -> dict:
    """A chave onde da rota /api/ao-vivo: o lote, os cards, as 7 etapas (nome, com quem, estado, cor e o texto
    curto), os 3 portões, o "agora", os textos agora, com quem está e depois, e o bilhete (o resumo do bilhete do
    chat do passo 2, o mesmo de c["bilhete"]; o texto inteiro só pela rota /api/bilhete). `c`: o resultado de
    observa.ciclo() (a regra única do "agora" e dos portões; nada dela é repetido aqui); `dados`: o resto da
    rota (itens do andamento.md e a execução mais recente, do estado.json); `commits`: os eventos commit da
    execução mais recente (o tempo no item vem do commit do item anterior). Só com fonte: itens só se o
    andamento.md é do lote mostrado, tempos só da mesma execução; sem fonte, "—" ou sem o tempo.
    situacao: rodando, esperando, parou, parado, terminado, revisado, correcao, aprovado, bilhete, nada ou sem
    regra. Em "parou" (erro, processo morto ou parado sem bilhete de volta) a etapa 3 fica em destaque, vermelha; a
    aba Ciclo segue sem marcador. Na etapa 5, o momento da revisão vem do ciclo() (c["revisao"]["momento"]): em
    revisão (terminado ou parado, azul), revisado sem correção obrigatória, à espera do dono (revisado, âmbar) ou
    com correção obrigatória (correcao, vermelho)."""
    lote, ag, ex = c.get("lote"), c.get("agora") or {}, c.get("execucao")
    rev = c.get("revisao") or {}
    fases, portoes, ap = c.get("fases") or [], c.get("portoes") or [], c.get("aprovado") or {}
    cards = [{"id": k.get("id"), "titulo": k.get("titulo"), "coluna": k.get("coluna")} for k in ap.get("cards") or []]
    n = ag.get("n")
    estado = ex.get("estado") if ex else None
    if lote is None:
        situacao = "nada"
    elif n is None and ex and (ex.get("parou") or estado in ("erro", "parado")):
        situacao = "parou"
    elif n is None:
        situacao = "sem regra"
    else:
        situacao = {2: "bilhete", 3: "rodando", 4: "esperando", 6: "aprovado"}.get(n) or (
            {"revisado": "revisado", "correção": "correcao"}.get(rev.get("momento"))
            or ("parado" if estado == "parado" else "terminado"))  # fmt: skip
    destaque = 3 if situacao == "parou" else n
    cor = {"rodando": "run", "esperando": "warn", "parou": "err", "aprovado": "ok", "revisado": "warn",
           "correcao": "err"}.get(situacao, "run" if destaque is not None else "none")  # fmt: skip
    corr = rev.get("correcoes_obrigatorias") if isinstance(rev.get("correcoes_obrigatorias"), int) else 0
    hora_rev = _hh(rev.get("hora"))
    n_corr = f"{corr} correção" if corr == 1 else f"{corr} correções"

    # itens do andamento.md e tempos do estado.json: só do lote e da execução mostrados (nome: o do título da seção,
    # com as palavras gravadas, só para comparar; a tela usa linha_fixa.nome_na_tela)
    nome = f"{lote['etapa']} · Lote {lote['lote']}" if lote else None
    x = dados.get("execucao") or {}
    mesma = bool(ex and x.get("id") == ex.get("id"))
    itens = dados.get("itens") if nome and dados.get("itens_titulo") == nome else []
    itens = itens or []
    total = next((i["total"] for i in itens if i.get("total")), None) or (len(itens) or None)
    feitos = sum(1 for i in itens if i.get("feito"))
    atual = next((i for i in itens if not i.get("feito")), None)
    k = atual["n"] if atual else None
    dur = _tempo(x.get("decorrido_s")) if mesma else None
    no_item = None
    if situacao == "rodando" and mesma and k is not None:
        if k == 1:
            desde = x.get("inicio")
        else:
            desde = next((cm["hora"] for cm in reversed(commits) if (m := _RX_ITEM_DO_COMMIT.search(cm["texto"])) and int(m.group(1)) == k - 1), None)  # fmt: skip
        if desde and _data(desde) and _data(x.get("agora")):
            no_item = _tempo((_data(x["agora"]) - _data(desde)).total_seconds())
    de_m = f" de {total}" if total else ""
    item_k = f"tarefa {k}{de_m}" if k is not None else None
    contagem = f"{feitos}{de_m} tarefas" if itens else None
    juntos = lambda *p: " · ".join(q for q in p if q) or "—"  # noqa: E731
    fim = _hh(x.get("fim")) if mesma else None
    vazia = mesma and x.get("vazia") is True  # voltou vazia: zero turnos, nada feito (não é pergunta)

    # o texto curto de cada etapa
    def texto(e: int) -> str:
        if situacao == "nada":
            return "—"
        if e == 0:
            return ", ".join(k_["id"] for k_ in cards) or "—"
        if destaque is None:
            return "feito" if fases and fases[e]["cor"] == "ok" else "—"
        if e > destaque:
            return "—" if situacao == "parou" else "a seguir"
        if e == 1:
            return "feito"
        if e == 2:
            return "bilhete no ponte.md, sem execução" if situacao == "bilhete" else "bilhete entregue"
        if e == 3:
            if situacao == "rodando":
                return juntos(item_k, dur)
            if situacao == "parou":
                return f"parou na {item_k}" if item_k else "parou"
            return juntos(contagem, dur)
        if e == 4:
            if situacao == "esperando" and vazia:
                return f"voltou vazia às {fim}, nada feito" if fim else "voltou vazia, nada feito"
            if situacao == "esperando":
                return f"bilhete parcial às {fim}" if fim else "bilhete parcial"
            return f"chegou às {fim}" if fim else "bilhete de volta no ponte.md"
        if e == 5:
            if situacao == "revisado":
                return f"revisado às {hora_rev}" if hora_rev else "revisado"
            if situacao == "correcao":
                return f"{n_corr}, às {hora_rev}" if hora_rev else n_corr
            return "aprovado" if situacao == "aprovado" else "em revisão"
        return "a próxima Sprint ou a Retrospectiva"

    etapas = []
    for e in range(7):
        f = fases[e] if e < len(fases) else {"nome": "", "cor": "none", "razao": ""}
        if destaque is None:
            est, cr = ("feito" if f["cor"] == "ok" else "sem dado"), f["cor"]
        elif e < destaque:
            est, cr = "feito", (f["cor"] if f["cor"] in ("warn", "err") else "ok")
        elif e == destaque:
            est, cr = "agora", cor
        else:
            est, cr = "a seguir", "none"
        etapas.append({"n": e, "nome": f.get("nome"), "com_quem": COM_QUEM[e], "estado": est, "cor": cr,
                       "texto": texto(e), "razao": f.get("razao")})  # fmt: skip
    if situacao == "rodando" and atual:
        etapas[3]["item"] = f"{atual['n']}. {atual.get('texto') or ''}".strip()

    # os três textos
    coluna = next((k_["coluna"] for k_ in cards if k_.get("coluna")), None)
    um = len(cards) == 1
    textos = {
        "rodando": (f"o Claude Code executa a {item_k}" + (f", há {no_item}" if no_item else "") if item_k else "o Claude Code executa a Sprint",
                    "Desenvolvedor (Claude Code)", "bilhete de volta"),
        "esperando": ((("a execução voltou vazia" + (f" na tarefa {k}" if k is not None else "") + "; nada foi feito") if vazia
                       else f"o Claude Code parou na tarefa {k} com uma pergunta" if k is not None else "o Claude Code parou com uma pergunta"),
                      "você, pelo chat",
                      "reenviar a mesma mensagem pelo chat" if vazia
                      else f"volta a executar a tarefa {k}" if k is not None else "volta a executar a Sprint"),
        "parou": ({"erro": "a execução terminou com erro", "parado": "a execução foi parada"}.get(estado, "a execução parou")
                  + (f" na tarefa {k}" if k is not None else ""), "você, pelo chat", "continuar a Sprint ou encerrar"),
        "terminado": ((f"a Sprint terminou às {fim}" if fim else "a Sprint terminou") + "; o chat está revisando", "chat",
                      "o resultado da revisão"),
        "revisado": ("o chat revisou e não achou correção obrigatória; falta o seu aprovado", "você", "fechar ou a próxima Sprint"),
        "correcao": (f"a revisão achou {n_corr} obrigatória" if corr == 1 else f"a revisão achou {n_corr} obrigatórias",
                     "chat, que propõe a correção", "uma Sprint de correção, com o seu sim"),
        "parado": ("a Sprint foi parada" + (f" com {contagem}" if contagem else "") + "; o chat revisa o bilhete de volta",
                   "chat e você", "continuar a Sprint ou a próxima"),
        "aprovado": (("o Item do Backlog está" if um else "os Itens do Backlog estão") + f" em {coluna or 'Entregue'}; nada rodando", "chat", "a próxima Sprint"),
        "bilhete": ("o bilhete está no ponte.md, ainda sem execução", "chat, que entrega pela ponte", "o Claude Code executa a Sprint"),
        "nada": ("nenhum bilhete no ponte.md nem execução", "—", "—"),
        "sem regra": (str(ag.get("razao") or "—"), "—", "—"),
    }[situacao]  # fmt: skip
    return {
        "lote": lote, "cards": cards, "situacao": situacao, "destaque": destaque, "cor": cor,
        "etapas": etapas, "portoes": portoes, "agora": ag,
        "textos": {"agora": textos[0], "com_quem": textos[1], "depois": textos[2]},
        "motivo": None, "aviso": "ponte.md não encontrado" if ponte_ausente else None,
        "bilhete": c.get("bilhete") or {"etapa": None, "lote": None, "cards": [], "assunto": None, "itens": [],
                                        "linha": None, "completo": False, "faltas": [], "motivo": "sem o resumo do bilhete"},
        "fonte": "a regra da aba Ciclo (ponte.md, Métricas, estado.json e o quadro); tarefas do andamento.md; tempos do estado.json e dos commits nos eventos",
    }  # fmt: skip


# ── A faixa do tester (chave tester; desenho aprovado: docs\planejamento\tester_rascunho.html) ───────────

COR_TESTER = {"testando": "run", "final": "run", "passou": "ok", "falhou": "laranja", "fila": "none", "sem": "warn",
              "preparo": "err", "nao_rodou": "warn", "erro": "err", "encerrado": "none",
              "rapidas": "run", "nao_testado": "warn"}  # fmt: skip (suite_completa no_fim: nenhum desenho novo, as cores de sempre)
NAO_TESTADO = "nada foi testado: isto não quer dizer que passou"


def _dur_curta(s: float | None) -> str:
    if s is None:
        return ""
    s = int(round(s))
    return f"{s // 60} min {s % 60:02d} s" if s >= 60 else f"{s} s"


def _nome_da_parte(comando, indice) -> str:
    """O nome curto de uma parte, pelo comando: o último pedaço do caminho dos testes (sem .py), com o filtro -k."""
    texto = str(comando or "")
    alvo = next((x for x in re.split(r"\s+", texto) if "tests/" in x.replace("\\", "/") or x.endswith(".py")), "")
    nome = re.sub(r"\.py$", "", alvo.replace("\\", "/").rstrip("/").split("/")[-1].split("::")[0]) if alvo else ""
    return (nome or f"parte {indice}") + (" (com filtro)" if re.search(r"\s-k\s", texto) else "")


def _passos_do_tester(commits: list) -> list[dict]:
    """O passo a passo do bloco Tester: um passo por commit testado, o mais novo primeiro (até 8)."""
    passos = []
    for c in reversed([x for x in commits if isinstance(x, dict)][-8:]):
        partes = [p for p in c.get("partes", []) if isinstance(p, dict)]
        rotulo = f"Commit {c.get('curto') or str(c.get('commit') or '')[:7]}" + (f", da tarefa {c['item']}" if c.get("item") else "")
        passaram = sum(p["passaram"] for p in partes if isinstance(p.get("passaram"), int))
        falhos = [str(x) for p in partes for x in (p.get("testes_falhos") or [])]
        v = c.get("veredicto")
        a = c.get("aproveitado") if isinstance(c.get("aproveitado"), dict) else None
        if v == "passou" and a:
            texto = f"{rotulo}: resultado aproveitado do commit {a.get('curto')} (passou às {_hh(a.get('hora'))}); nada rodou de novo"
        elif v == "passou":
            texto = f"{rotulo}: {passaram} testes passaram" if passaram else f"{rotulo}: passou"
        elif v == "falhou":
            n_f = sum(1 for p in partes if p.get("estado") in ("falhou", "tempo"))
            texto = f"Falhou no {rotulo[0].lower() + rotulo[1:]}: " + (falhos[0] if falhos else f"{n_f} parte(s) falharam")
        elif c.get("motivo"):
            texto = f"{rotulo}: {c['motivo']}"
        else:
            texto = f"{rotulo}: testando"
        passos.append({"hora": c.get("fim") or c.get("inicio") or c.get("visto"), "texto": texto[:300], "falhou": v == "falhou"})
    return passos


def bloco_do_tester(t, estado: dict, eventos: list[dict], rodando: bool, agora: datetime) -> dict | None:
    """A faixa do tester no painel do desenvolvedor. None: tester desligado (a faixa não aparece). `t`: o
    tester.json lido (dict), o motivo de estar ilegível (str) ou None. Toda situação sem veredicto diz isso."""
    cfg = estado.get("tester") if isinstance(estado.get("tester"), dict) else {}
    if t is None:
        if not (cfg.get("ligado") and rodando):
            return None
        t = {"situacao": "esperando_commit", "commits": []}
    if isinstance(t, str):
        return {"situacao": "erro", "cor": "err", "titulo": "Não consegui ler o estado do tester", "linha": [t, "", ""],
                "progresso": "", "barras": None, "resumo": NAO_TESTADO, "falhos": [], "erro": None}  # fmt: skip
    sit = t.get("situacao")
    if sit == "desligado":
        return None
    commits = t.get("commits") if isinstance(t.get("commits"), list) else []
    c = commits[-1] if commits and isinstance(commits[-1], dict) else None
    partes = [p for p in (c or {}).get("partes", []) if isinstance(p, dict)]
    n_partes = len(partes) or int(cfg.get("partes") or 0)
    curto = str((c or {}).get("curto") or "")
    item = f", da tarefa {c['item']}" if c and c.get("item") else ""
    conta = {"o": 0, "r": 0, "f": 0, "x": 0}  # passou, rodando, falhou (ou tempo), o resto (na fila, movida…)
    for p in partes:
        e = p.get("estado")
        conta["o" if e == "passou" else "r" if e == "rodando" else "f" if e in ("falhou", "tempo") else "x"] += 1
    feitas = sum(1 for p in partes if p.get("estado") in ("passou", "falhou", "tempo", "nao_rodou"))
    ini, fim = _data((c or {}).get("inicio")), _data((c or {}).get("fim"))
    dur = _seg(ini, fim or agora) if ini else None
    progresso = f"{feitas} de {n_partes} partes" + (f" · {_dur_curta(dur)}" if dur is not None else "") if c else ""
    barras = {"n": n_partes, "o": conta["o"], "r": conta["r"], "f": conta["f"]} if n_partes else None
    passaram = [p.get("passaram") for p in partes if isinstance(p.get("passaram"), int)]
    falharam = sum(p.get("falharam") or 0 for p in partes if isinstance(p.get("falharam"), int))
    falhos = [str(x) for p in partes for x in (p.get("testes_falhos") or [])][:6]
    avisos = [e for e in eventos if e.get("tipo") == "recado_tester" and e.get("commit") == (c or {}).get("commit")]
    aviso = (f"o desenvolvedor foi avisado às {_hh(avisos[0].get('hora'))}" if avisos
             else "o aviso ao desenvolvedor sai na próxima ferramenta dele" if rodando else "o desenvolvedor não chegou a ser avisado")  # fmt: skip
    no_fim = t.get("suite_completa") == "no_fim"
    qual = ("Testando as partes rápidas do commit " if (c or {}).get("tipo") == "rapidas" else
            "Testando a suíte inteira do commit ") if no_fim else "Testando o commit "  # fmt: skip
    esperando2 = [p for p in partes if p.get("estado") == "segunda_vez"]
    segunda = (f" · {len(esperando2)} parte(s) passaram do tempo limite e rodam mais uma vez, sozinhas, no fim" if esperando2 else "")
    ok2 = [p for p in partes if p.get("segunda_vez")]
    b = {"progresso": progresso, "barras": barras, "falhos": [], "erro": None, "passos": _passos_do_tester(commits),
         "partes": [{"nome": _nome_da_parte(p.get("comando"), p.get("indice") or i + 1), "estado": str(p.get("estado") or ""),
                     "comando": str(p.get("comando") or "")[:300]} for i, p in enumerate(partes[:60])]}  # fmt: skip
    if sit in ("sem_testes",):
        b.update(situacao="sem", titulo="Sem testes", linha=["Este projeto não tem comando de testes no bridge.yaml", "", ""],
                 resumo=NAO_TESTADO, barras=None, progresso="", partes=[])  # fmt: skip
    elif sit == "preparo_falhou":
        b.update(situacao="preparo", titulo="Não consegui preparar a cópia", linha=[str(t.get("texto") or ""), "", ""],
                 resumo="nada foi testado por aqui", erro=str(t.get("motivo") or "")[:300], barras=None, progresso="")  # fmt: skip
    elif sit == "nao_rodou":
        b.update(situacao="nao_rodou", titulo="Os testes não rodaram", linha=[str(t.get("motivo") or "")[:300], "", ""],
                 resumo=NAO_TESTADO)  # fmt: skip
    elif sit == "erro":
        b.update(situacao="erro", titulo="O tester parou com erro", linha=[str(t.get("motivo") or "")[:300], "", ""],
                 resumo="nada foi testado por aqui", barras=None, progresso="")  # fmt: skip
    elif sit == "esperando_commit" or (c is None and sit not in ("encerrado",)):
        b.update(situacao="fila", titulo="Esperando um commit", linha=["Começa sozinho no primeiro commit com código", "", ""],
                 resumo="nada testado ainda nesta Sprint", barras={"n": n_partes, "o": 0, "r": 0, "f": 0} if n_partes else None,
                 progresso="")  # fmt: skip
    elif conta["f"] and sit in ("testando", "falhou"):
        resumo = (f"{sum(passaram)} testes passaram, {falharam} falhou" if passaram else f"{conta['f']} parte(s) falharam") + f" · {aviso}"
        por_tempo = [p for p in partes if p.get("estado") == "tempo" and p.get("tentativa") == 2]
        if por_tempo:
            resumo += f" · {len(por_tempo)} parte(s) por tempo, duas vezes: falha por tempo, não um teste falhando"
        b.update(situacao="falhou", titulo="Falhou", linha=["Commit ", curto, item], resumo=resumo, falhos=falhos)
    elif sit == "testando" and rodando and estado.get("tester_fechando"):
        b.update(situacao="final", titulo="Testando o último commit",
                 linha=[("O desenvolvedor terminou; a Sprint só fecha com a suíte inteira deste commit " if no_fim else
                         "O desenvolvedor terminou; a Sprint só fecha com este commit "), curto, " passando"],
                 resumo=f"{sum(passaram)} testes passaram até agora" if passaram else "nenhuma parte terminou ainda")  # fmt: skip
    elif sit == "testando":
        b.update(situacao="testando", titulo="Testando", linha=[qual, curto, item],
                 resumo=(f"{sum(passaram)} testes passaram até agora" if passaram else "nenhuma parte terminou ainda") + segunda)  # fmt: skip
    elif sit == "rapidas_passou":
        b.update(situacao="rapidas", titulo="As partes rápidas passaram", linha=["Commit ", curto, item],
                 resumo=(f"{sum(passaram)} testes passaram nas partes rápidas" if passaram else "as partes rápidas passaram")
                 + "; a suíte inteira roda a pedido e no fim: isto ainda não é o \"passou\" que fecha a Sprint")  # fmt: skip
    elif sit == "nao_testado":
        b.update(situacao="nao_testado", titulo="Não testado", linha=["Commit ", curto, item],
                 resumo="sem partes rápidas, os commits do meio não se testam; a suíte inteira roda a pedido e no fim: "
                        + NAO_TESTADO, barras=None, progresso="")  # fmt: skip
    elif sit == "passou" and isinstance((c or {}).get("aproveitado"), dict):
        a = c["aproveitado"]
        b.update(situacao="passou", titulo="Passou (resultado aproveitado)", linha=["Commit ", curto, item],
                 resumo=f"o código é o mesmo do commit {a.get('curto')}, que passou na suíte inteira às {_hh(a.get('hora'))} "
                        f"(execução {a.get('execucao')}): nada rodou de novo", progresso="")  # fmt: skip
    elif sit == "passou":
        b.update(situacao="passou", titulo="Passou", linha=["Commit ", curto, item],
                 resumo=(f"{sum(passaram)} testes passaram, 0 falhas" if passaram else "todas as partes passaram (a saída não traz a contagem)")
                 + (f" · {len(ok2)} parte(s) passaram na segunda vez, sozinhas, por tempo" if ok2 else ""))  # fmt: skip
    else:  # encerrado sem veredicto (fim, Parar, executor morto) ou sem commit de código
        b.update(situacao="encerrado", titulo="Encerrado sem veredicto", linha=[str(t.get("motivo") or "o tester foi encerrado"), "", ""],
                 resumo=NAO_TESTADO)  # fmt: skip
    b["cor"] = COR_TESTER[b["situacao"]]
    return b


# ── O revisor ────────────────────────────────────────────────────────────────

AGENTE_REVISOR = "revisor"  # o agente dos eventos do revisor: vão só para o bloco dele, nunca como subagente
PAPEL_REVISOR = "outro Claude · só lê"
NAO_REVISADO = "nada foi revisado: isto não quer dizer que está certo"
APOIO = "o parecer é apoio: a revisão do chat continua sendo a que vale"
# situação do bloco → título e cor (a cor só da lista da página: run, ok, laranja, none, warn, err)
SIT_REVISOR = {"esperando": ("Esperando a Sprint", "none"), "lendo": ("Lendo", "run"), "sem_correcao": ("Sem correção", "ok"),
               "com_correcao": ("Com correção", "laranja"), "nao_revisou": ("Não revisou", "warn")}  # fmt: skip
LISTA_REVISOR = 20  # quantos achados de cada lista vão para a tela


def _us(v) -> str:
    return f"US$ {v:.2f}".replace(".", ",")


def _achados(lista) -> list[dict]:
    """Os achados do parecer com os campos de texto (cada um curto); o que não é objeto fica de fora."""
    saida = []
    for x in (lista if isinstance(lista, list) else [])[:LISTA_REVISOR]:
        if isinstance(x, dict):
            linha = x.get("linha") if isinstance(x.get("linha"), int) and not isinstance(x.get("linha"), bool) else None
            saida.append({"titulo": str(x.get("titulo") or "")[:300], "arquivo": str(x.get("arquivo") or "")[:300], "linha": linha,
                          "motivo": str(x.get("motivo") or "")[:600]})  # fmt: skip
    return saida


def _modulo_revisor():
    """tools-bridge/revisor/revisor.py, importado no uso: a validação do parecer é a do próprio revisor."""
    pasta = str(Path(__file__).resolve().parents[1] / "revisor")
    if pasta not in sys.path:
        sys.path.insert(0, pasta)
    import revisor

    return revisor


def parecer_valido(bruto) -> tuple[dict | None, str | None]:
    """(o parecer conferido pela validar do revisor.py, None) ou (None, o motivo). Parecer {} (nenhum item), listas que
    não são lista e textos vazios não passam. Nunca levanta."""
    if bruto is None:
        return None, None
    try:
        return _modulo_revisor().validar(bruto), None
    except Exception as e:  # noqa: BLE001 (o que não passa vira "não revisou", nunca derruba a rota)
        return None, f"o parecer não passa na validação do revisor ({e})"


def bloco_do_revisor(estado: dict, eventos: list[dict], parecer, rodando: bool, parou: bool, agora: datetime) -> dict | None:
    """O bloco Revisor da aba (chave revisor da rota): None com o revisor desligado (o campo revisor do
    estado.json ausente, ou ligado false). Situações: esperando o lote, lendo, sem correção, com correção e não
    revisou; "não revisou" nunca parece "sem correção" (outro título, outra cor e o aviso). O parecer passa pela
    validação do revisor.py antes de mostrar: o que não passa é "não revisou"; "sem correção" com correção ou item
    não cumprido dentro vira "com correção". `eventos`: só os do
    revisor; `parecer`: o revisor\\parecer.json lido (ou o motivo, ou None). Os textos vão crus: a página
    escapa tudo."""
    cfg = estado.get("revisor") if isinstance(estado.get("revisor"), dict) else None
    if not cfg or not cfg.get("ligado"):
        return None
    p = parecer if isinstance(parecer, dict) else {}
    sit_arq = p.get("situacao") or cfg.get("situacao")
    motivo = p.get("motivo") or cfg.get("motivo")
    est = estado.get("estado")
    if sit_arq == "revisando":
        if rodando:
            sit = "lendo"
        else:  # o executor saiu no meio da revisão (PAROU, ou o estado final gravado sem o fim do revisor)
            sit, motivo = "nao_revisou", "a execução parou no meio da revisão"
    elif sit_arq in ("sem_correcao", "com_correcao", "nao_revisou"):
        sit = sit_arq
    elif rodando:
        sit = "esperando"
    else:
        sit, motivo = "nao_revisou", motivo or (f'a Sprint terminou em "{est}" sem revisão' if est else "a Sprint terminou sem revisão")
    par, invalido = parecer_valido(p.get("parecer"))  # conferido pela validação do revisor.py antes de mostrar
    if sit in ("sem_correcao", "com_correcao") and par is None:  # situação sem o parecer que a prova: não conta
        sit, motivo = "nao_revisou", invalido or ("o parecer.json não traz o parecer" if isinstance(parecer, dict) else str(parecer or "o parecer.json não se lê"))
    if sit == "sem_correcao" and _modulo_revisor().situacao_do_parecer(par) != "sem_correcao":  # correção ou item não cumprido dentro: nunca verde
        sit = "com_correcao"
    titulo, cor = SIT_REVISOR[sit]
    custo = p.get("custo_usd") if isinstance(p.get("custo_usd"), int | float) and not isinstance(p.get("custo_usd"), bool) else None
    papel = PAPEL_REVISOR + (f" · {_us(custo)}" if custo is not None else "")
    itens = [x for x in ((par or {}).get("itens") or []) if isinstance(x, dict)]
    correcoes, sugestoes = _achados((par or {}).get("correcoes_obrigatorias")), _achados((par or {}).get("sugestoes"))
    nao_cumpridos = [{"item": str(x.get("item") or "")[:300], "motivo": str(x.get("motivo") or "")[:600]} for x in itens if x.get("cumpriu") == "nao"]
    if sit == "esperando":
        resumo = "lê a entrega quando a Sprint terminar e o tester der o veredicto"
    elif sit == "lendo":
        resumo = "lendo o bilhete, a mudança e o resultado dos testes"
    elif sit == "nao_revisou":
        resumo = f"{NAO_REVISADO} ({motivo or 'sem motivo dito'})"
    else:
        c, g = len((par or {}).get("correcoes_obrigatorias") or []), len((par or {}).get("sugestoes") or [])
        partes = [f"{c} {'correção obrigatória' if c == 1 else 'correções obrigatórias'}" if c else "nenhuma correção obrigatória"]
        if nao_cumpridos:
            partes.append(f"{len(nao_cumpridos)} {'tarefa não cumprida' if len(nao_cumpridos) == 1 else 'tarefas não cumpridas'}")
        partes.append(f"{g} {'sugestão' if g == 1 else 'sugestões'}")
        resumo = ", ".join(partes)
    agente = None
    if eventos:
        ini = _data(p.get("inicio") or cfg.get("inicio")) or _data(eventos[0]["hora"]) or agora
        fim_r = _data(p.get("fim") or cfg.get("fim"))
        vivo = sit == "lendo"
        ate = agora if vivo else (fim_r or _data(eventos[-1]["hora"]) or ini)
        lista = trechos(eventos, ini, max(ate, ini), vivo, {})
        falas = [e for e in eventos if e.get("tipo") == "texto"]
        inicio_ev = next((e for e in eventos if e.get("tipo") == "inicio"), {})
        atividade = (_atividade(lista, "rodando", False, None, ate) if vivo
                     else {"tipo": "terminado", "alvo": titulo.lower(), "desde": _iso(fim_r or ate)})  # fmt: skip
        agente = {"id": AGENTE_REVISOR, "nome": "Revisor", "papel": papel, "modelo": inicio_ev.get("modelo") or p.get("modelo"),
                  "inicio": _iso(ini), "fim": _iso(fim_r), "atividade": atividade,
                  "ultima_fala": {"hora": falas[-1]["hora"], "texto": falas[-1].get("texto")} if falas else None,
                  "trechos": lista, "passos": passos(eventos)}  # fmt: skip
    return {"situacao": sit, "titulo": titulo, "cor": cor, "papel": papel, "resumo": resumo,
            "motivo": motivo if sit == "nao_revisou" else None, "aviso": NAO_REVISADO if sit == "nao_revisou" else APOIO if par else None,
            "resumo_do_revisor": str(par.get("resumo") or "")[:1200] if par else None,
            "correcoes": correcoes, "sugestoes": sugestoes, "nao_cumpridos": nao_cumpridos,
            "nao_verificado": [str(x)[:400] for x in ((par or {}).get("nao_verificado") or [])[:LISTA_REVISOR]],
            "custo_usd": custo, "inicio": p.get("inicio") or cfg.get("inicio"), "fim": p.get("fim") or cfg.get("fim"),
            "agente": agente}  # fmt: skip


# ── A fila de bilhetes ──────────────────────────────────────────────────────

FILA_PARADA = ("parou", "caiu")


def bloco_da_fila(estado: dict, lida, rodando: bool, vivo) -> dict | None:
    """A linha da fila no cartão do lote (chave fila da rota): None sem bilhete esperando e sem fila nesta execução
    (a tela fica como antes). `lida`: {"elo": o fila.json da execução ou None, "esperando": [{arquivo, etapa, lote,
    assunto}]}. A situação vem do fila.situacao_da_fila, a mesma regra do andamento e do doctor: a fila que ainda
    não começou mostra "N bilhete(s) esperando; a fila começa quando o primeiro lote for entregue", nunca "A fila
    parou". Os textos vão crus: a página escapa tudo."""
    lida = lida if isinstance(lida, dict) else {}
    elo = lida.get("elo") if isinstance(lida.get("elo"), dict) else {}
    esperando = [x for x in (lida.get("esperando") or []) if isinstance(x, dict)]
    dec = estado.get("fila") if isinstance(estado.get("fila"), dict) else {}
    if not esperando and not elo and not dec:
        return None
    k = int(_numero(dec.get("posicao")) or _numero(elo.get("posicao")) or 1)
    n = int(_numero(dec.get("total")) or _numero(elo.get("total")) or k + len(esperando))
    situacao, motivo, comecou = fila.situacao_da_fila(estado, elo, rodando, bool(vivo(*ponte_pid(estado))), len(esperando))
    quantos = f"{len(esperando)} bilhete(s) esperando"
    if not comecou:
        texto = motivo or quantos
    elif situacao in FILA_PARADA:
        texto = f"A fila parou: {motivo or 'sem motivo dito'} · {quantos}"
    elif situacao == "terminou":
        texto = f"A fila terminou: Sprint {k} de {k} · nenhum bilhete esperando"
    else:
        p = esperando[0] if esperando else None
        proximo = (f"próxima: Sprint {p.get('lote') or '?'}, {p.get('assunto') or p.get('arquivo') or 'sem assunto'}" if p
                   else "última da fila")  # fmt: skip
        texto = f"Fila: Sprint {k} de {n} · {proximo}"
    return {"situacao": situacao, "texto": texto[:600], "parada": situacao in FILA_PARADA, "esperando": len(esperando),
            "posicao": k, "total": n, "comecou": comecou}  # fmt: skip


def calcular(id_: str | None, estado: dict | None, texto_eventos: str | None, andamento: str | None,
             execs: list[dict], agora: datetime, vivo, custo=None, pedidos: dict | None = None,
             deste_computador: bool = False, tester=None, parecer=None, fila=None, previsao=None) -> dict:  # fmt: skip
    """Os dados da aba Ao vivo da execução `id_` (a mais recente). `vivo`: pid → processo vivo?
    `custo`: o custo.json lido (ou o motivo, ou None); `pedidos`: os pedidos de parada na pasta;
    `deste_computador`: a página foi pedida do computador onde o observa roda; `tester`: o tester.json lido
    (ou o motivo, ou None): a faixa do tester (chave tester; None com o tester desligado); `parecer`: o
    revisor\\parecer.json lido (ou o motivo, ou None): o bloco Revisor (chave revisor; None com ele desligado).
    Os eventos do revisor (agente "revisor") vão só para o bloco dele. `fila`: o fila.json da execução e os
    bilhetes que esperam (bloco_da_fila; chave fila, None sem fila). `previsao`: o histórico das Sprints do observa
    (observa.historico_das_sprints): a faixa da Sprint e a previsão de cada tarefa (a linha "est" de cada item)."""
    titulo, itens = itens_do_andamento(andamento)
    for i in itens:
        i["est"] = None
    fx = faixa_do_historico(previsao, id_) if isinstance(previsao, dict) else faixa(execs, id_)
    base = {"execucao": None, "itens_titulo": titulo, "itens": itens, "faixa": fx,
            "agentes": [], "alerta": None, "tester": None, "revisor": None, "fila": None, "custo_usd": None, "linhas_ilegiveis": 0, "agora": _iso(agora),
            "custo": None, "custo_motivo": "nenhuma execução", "parada": bloco_da_parada({}, None), "pode_parar": False,
            "fonte": "estado.json, eventos.jsonl e custo.json da execução mais recente, andamento.md, Métricas; relógio da ponte"}  # fmt: skip
    if not id_ or not isinstance(estado, dict):
        for i in itens:
            i["estado"] = "feito" if i["feito"] else "pendente"
        return base
    est = estado.get("estado")
    parou = est == "rodando" and not vivo(*ponte_pid(estado))
    eventos, ilegiveis = eventos_do_texto(texto_eventos)
    eventos_revisor = [e for e in eventos if e.get("agente") == AGENTE_REVISOR]
    eventos = [e for e in eventos if e.get("agente") != AGENTE_REVISOR]
    ini = _data(estado.get("inicio")) or (_data(eventos[0]["hora"]) if eventos else None) or agora
    fim = _data(estado.get("fim"))
    if est == "rodando" and not parou:
        ate = agora
    else:
        ate = fim or (_data(eventos[-1]["hora"]) if eventos else ini)
    ate = max(ate, ini)
    rodando = est == "rodando" and not parou
    revisor = bloco_do_revisor(estado, eventos_revisor, parecer, rodando, parou, agora)
    bloco_fila = bloco_da_fila(estado, fila, rodando, vivo)
    no_intervalo = bool(bloco_fila) and bloco_fila["situacao"] in ("decidindo", "passando")  # o Parar vale para a fila
    lendo = bool(revisor) and revisor["situacao"] == "lendo"  # o desenvolvedor já entregou: o lote segue rodando com o revisor
    dev_ate = max(min(ate, _data(revisor["inicio"]) or ate), ini) if lendo else ate

    # itens com o estado
    primeiro = True
    for i in itens:
        if i["feito"]:
            i["estado"] = "feito"
        elif primeiro:
            i["estado"] = ("em curso" if rodando else "esperando" if est == "esperando resposta"
                           else "parou" if parou or est in ("erro", "parado") else "pendente")  # fmt: skip
            primeiro = False
        else:
            i["estado"] = "pendente"
    por_posicao = previsao.get("previsao") if isinstance(previsao, dict) else None
    previsao_mod.previsoes_dos_itens(itens, por_posicao, commits_do_texto(texto_eventos), _iso(ini), agora, rodando)

    # agentes: o principal e um por subagente chamado (id da chamada → nome, papel, modelo, início, fim)
    inicio_ev = next((e for e in eventos if e.get("tipo") == "inicio"), {})
    modelo = inicio_ev.get("modelo") or estado.get("modelo")
    subs: dict[str, dict] = {}
    for e in eventos:
        if e.get("tipo") == "subagente" and e.get("id"):
            subs.setdefault(str(e["id"]), {"nome": e.get("nome") or "subagente", "papel": e.get("papel"),
                                            "modelo": e.get("modelo"), "inicio": _data(e["hora"]), "fim": None,
                                            "pai": e.get("agente")})  # fmt: skip
        elif e.get("tipo") == "subagente_fim" and str(e.get("id")) in subs:
            subs[str(e["id"])]["fim"] = _data(e["hora"])
    for e in eventos:  # agente que aparece nos eventos sem a chamada gravada (execução retomada, por ex.)
        if e.get("agente") and str(e["agente"]) not in subs:
            subs[str(e["agente"])] = {"nome": "subagente", "papel": None, "modelo": None,
                                      "inicio": _data(e["hora"]), "fim": None, "pai": None}  # fmt: skip
    por_agente: dict[str | None, list[dict]] = {None: []}
    for e in eventos:
        por_agente.setdefault(str(e["agente"]) if e.get("agente") else None, []).append(e)

    agentes = []
    for chave in [None, *subs]:
        evs = por_agente.get(chave, [])
        if chave is None:
            meta = {"id": None, "nome": PRINCIPAL, "papel": PAPEL_PRINCIPAL, "modelo": modelo, "inicio": ini, "fim": fim}
        else:
            s = subs[chave]
            meta = {"id": chave, "nome": s["nome"], "papel": "subagente" + (f" · {s['papel']}" if s["papel"] else ""),
                    "modelo": s["modelo"], "inicio": s["inicio"] or ini, "fim": s["fim"]}  # fmt: skip
        filhos = {k: v for k, v in subs.items() if v["pai"] == chave}
        agente_ate = meta["fim"] if chave is not None and meta["fim"] else dev_ate
        lista = trechos(evs, meta["inicio"], max(agente_ate, meta["inicio"]), rodando and not lendo and (chave is None or meta["fim"] is None), filhos)
        falas = [e for e in evs if e.get("tipo") == "texto"]
        terminou = meta["fim"] if chave is not None else (None if rodando else (fim or ate))
        atividade = _atividade(lista, est if not (chave is not None and meta["fim"]) else "terminado", parou, terminou, ate)
        if lendo and chave is None:
            atividade = {"tipo": "terminado", "alvo": "entregou; o Revisor está lendo", "desde": _iso(dev_ate)}
        agentes.append({
            "id": meta["id"], "nome": meta["nome"], "papel": meta["papel"], "modelo": meta["modelo"],
            "inicio": _iso(meta["inicio"]), "fim": _iso(meta["fim"]),
            "atividade": atividade,
            "ultima_fala": {"hora": falas[-1]["hora"], "texto": falas[-1].get("texto")} if falas else None,
            "trechos": lista,
            "passos": passos(evs),
        })  # fmt: skip

    ultimo = _data(eventos[-1]["hora"]) if eventos else None
    bloco_custo, custo_motivo = bloco_do_custo(custo, estado, rodando)
    base.update(
        custo=bloco_custo,
        custo_motivo=custo_motivo,
        parada=bloco_da_parada(estado, pedidos),
        pode_parar=(rodando or no_intervalo) and deste_computador,
        execucao={"id": id_, "etapa": estado.get("etapa"), "lote": estado.get("lote"), "estado": est, "parou": parou,
                  "inicio": _iso(ini), "fim": _iso(fim), "agora": _iso(agora), "decorrido_s": _seg(ini, ate),
                  "eventos": len(eventos), "motivo": estado.get("motivo") if isinstance(estado.get("motivo"), str) else None,
                  "vazia": estado.get("vazia") is True},  # fmt: skip
        agentes=agentes,
        tester=bloco_do_tester(tester, estado, eventos, rodando, agora),
        revisor=revisor,
        fila=bloco_fila,
        alerta=_alerta(estado, parou, itens, ultimo.strftime("%H:%M:%S") if ultimo else None),
        custo_usd=estado.get("custo_usd") if est in FINAIS and not parou else None,
        linhas_ilegiveis=ilegiveis,
    )
    return base
