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
  pode_parar a execução roda e a página foi pedida deste computador (o botão Parar).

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

PRINCIPAL = "Claude Code"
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
    """(título da seção, itens) de "## Itens do lote atual" do andamento.md. Item no formato
    "- [x] k/M · texto · HH:MM · resultado": n e total de k/M; a hora só se o terceiro pedaço for HH:MM."""
    m = re.search(r"^## Itens do lote atual(.*?)$(.*?)(?=^## |\Z)", andamento or "", flags=re.MULTILINE | re.DOTALL)
    if not m:
        return None, []
    titulo = m.group(1).strip().strip("()").strip() or None
    itens = []
    for linha in m.group(2).splitlines():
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
    """Mínimo, mediana e máximo das durações (fim − início, relógio da ponte) das execuções
    terminadas, sem a atual e sem as encadeadas (continuacao: a que continua outra e a continuada
    não são um lote inteiro). Menos de 2 durações: None."""
    duracoes = []
    for x in execs:
        if x.get("id") == atual or x.get("estado") != "terminado" or x.get("continuacao"):
            continue
        ini, fim = _data(x.get("inicio")), _data(x.get("fim"))
        if ini and fim and fim >= ini:
            duracoes.append(round((fim - ini).total_seconds()))
    if len(duracoes) < 2:
        return None
    return {"min_s": min(duracoes), "mediana_s": round(statistics.median(duracoes)), "max_s": max(duracoes),
            "n": len(duracoes), "fonte": "execuções terminadas antes desta (placares e estado.json); duração = fim − início"}  # fmt: skip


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
        elif ev.get("tipo") in ("entregue", "inicio", "resultado", "fim"):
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
    onde = (f" · último item feito: {feito}" if feito else "") + (f" · primeiro sem [x]: {pendente}" if pendente else "")
    est = estado.get("estado")
    if parou or (est == "erro" and estado.get("parou")):
        return {"tipo": "parou", "texto": f"A execução parou: o processo não existe mais · último evento {ultimo or '?'}{onde}"}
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


def calcular(id_: str | None, estado: dict | None, texto_eventos: str | None, andamento: str | None,
             execs: list[dict], agora: datetime, vivo, custo=None, pedidos: dict | None = None,
             deste_computador: bool = False) -> dict:  # fmt: skip
    """Os dados da aba Ao vivo da execução `id_` (a mais recente). `vivo`: pid → processo vivo?
    `custo`: o custo.json lido (ou o motivo, ou None); `pedidos`: os pedidos de parada na pasta;
    `deste_computador`: a página foi pedida do computador onde o observa roda."""
    titulo, itens = itens_do_andamento(andamento)
    base = {"execucao": None, "itens_titulo": titulo, "itens": itens, "faixa": faixa(execs, id_),
            "agentes": [], "alerta": None, "custo_usd": None, "linhas_ilegiveis": 0, "agora": _iso(agora),
            "custo": None, "custo_motivo": "nenhuma execução", "parada": bloco_da_parada({}, None), "pode_parar": False,
            "fonte": "estado.json, eventos.jsonl e custo.json da execução mais recente, andamento.md, placares; relógio da ponte"}  # fmt: skip
    if not id_ or not isinstance(estado, dict):
        for i in itens:
            i["estado"] = "feito" if i["feito"] else "pendente"
        return base
    est = estado.get("estado")
    parou = est == "rodando" and not vivo(estado.get("pid"))
    eventos, ilegiveis = eventos_do_texto(texto_eventos)
    ini = _data(estado.get("inicio")) or (_data(eventos[0]["hora"]) if eventos else None) or agora
    fim = _data(estado.get("fim"))
    if est == "rodando" and not parou:
        ate = agora
    else:
        ate = fim or (_data(eventos[-1]["hora"]) if eventos else ini)
    ate = max(ate, ini)
    rodando = est == "rodando" and not parou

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
            meta = {"id": None, "nome": PRINCIPAL, "papel": "agente principal", "modelo": modelo, "inicio": ini, "fim": fim}
        else:
            s = subs[chave]
            meta = {"id": chave, "nome": s["nome"], "papel": "subagente" + (f" · {s['papel']}" if s["papel"] else ""),
                    "modelo": s["modelo"], "inicio": s["inicio"] or ini, "fim": s["fim"]}  # fmt: skip
        filhos = {k: v for k, v in subs.items() if v["pai"] == chave}
        agente_ate = meta["fim"] if chave is not None and meta["fim"] else ate
        lista = trechos(evs, meta["inicio"], max(agente_ate, meta["inicio"]), rodando and (chave is None or meta["fim"] is None), filhos)
        falas = [e for e in evs if e.get("tipo") == "texto"]
        terminou = meta["fim"] if chave is not None else (None if rodando else (fim or ate))
        agentes.append({
            "id": meta["id"], "nome": meta["nome"], "papel": meta["papel"], "modelo": meta["modelo"],
            "inicio": _iso(meta["inicio"]), "fim": _iso(meta["fim"]),
            "atividade": _atividade(lista, est if not (chave is not None and meta["fim"]) else "terminado", parou, terminou, ate),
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
        pode_parar=rodando and deste_computador,
        execucao={"id": id_, "etapa": estado.get("etapa"), "lote": estado.get("lote"), "estado": est, "parou": parou,
                  "inicio": _iso(ini), "fim": _iso(fim), "agora": _iso(agora), "decorrido_s": _seg(ini, ate),
                  "eventos": len(eventos), "motivo": estado.get("motivo") if isinstance(estado.get("motivo"), str) else None},  # fmt: skip
        agentes=agentes,
        alerta=_alerta(estado, parou, itens, ultimo.strftime("%H:%M:%S") if ultimo else None),
        custo_usd=estado.get("custo_usd") if est in FINAIS and not parou else None,
        linhas_ilegiveis=ilegiveis,
    )
    return base
