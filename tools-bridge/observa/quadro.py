r"""
tools-bridge/observa/quadro.py — a rota GET /api/backlog do observa. Só lê.

O quadro do Backlog.md é o de kanban.pasta do bridge.yaml (null: <raiz do auto-bridge>\bridge-notes\backlog).
Devolve o projeto, a pasta, as colunas na ordem do quadro (statuses da configuração dele) e os cards (id,
título, coluna, prioridade, responsável e descrição). Por card, cada bilhete do ponte.md que o cita (linha
"Card:" do cabeçalho ou "card:" num item): a especificação (a linha DET do bilhete), o bilhete (etapa, lote e
itens), o custo e os testes, a partir dos placares. Nada é estimado:
  - custo do card: a soma do custo dos itens que o citam (custo_usd de cada commit do item, nos placares do
    lote); sem citação por item no bilhete e com um card só na linha Card, o custo do lote (o custo próprio
    de cada execução do lote, o mesmo da aba Placar); senão, null com o motivo;
  - testes: a última rodada do lote (o último registro de testes do placar mais recente do lote que tem
    testes), com ok (✓) ou não (✗).

Card ilegível aparece com o erro, e os outros seguem. Card numa coluna que o quadro não tem: a coluna vai
para o fim, com o nome dela (conhecida: false). Sem quadro: quadro false e o motivo.

O que é aberto: só arquivos dentro da pasta do quadro (a configuração dele e os .md de tasks\, completed\ e
archive\tasks\), conferidos depois de resolver o caminho (atalho do sistema que leva para fora fica de fora);
a única exceção é o backlog.config.yml da raiz do projeto, quando o backlog_directory dele é esta pasta (o
formato em que a configuração do quadro fica na raiz). O ponte.md e os placares chegam lidos pelo observa.
"""

from __future__ import annotations

import glob
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ponte"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checagens"))

import configuracao  # noqa: E402
import molde  # noqa: E402

_RX_DESCRICAO = re.compile(r"<!-- SECTION:DESCRIPTION:BEGIN -->\s*(.*?)\s*<!-- SECTION:DESCRIPTION:END -->", re.S)
_RX_SECAO_DESCRICAO = re.compile(r"^## Description\s*\n(.*?)(?=^## |\Z)", re.S | re.M)
_RX_FALHA = re.compile(r"\b([1-9]\d*) (failed|errors?)\b")
_RX_DET = re.compile(r"^\s*DET:\s*(.+?)\s*$")
_RX_NUMERO = re.compile(r"(\d+)$")


# ── O quadro ─────────────────────────────────────────────────────────────────


def _descricao(corpo: str) -> str:
    m = _RX_DESCRICAO.search(corpo)
    if m:
        return m.group(1).strip()
    m = _RX_SECAO_DESCRICAO.search(corpo)
    return (m.group(1) if m else corpo).strip()


def _lista(valor) -> list[str]:
    if valor in (None, ""):
        return []
    return [str(v) for v in valor] if isinstance(valor, list) else [str(valor)]


def _chave_id(id_: str | None) -> tuple:
    m = _RX_NUMERO.search(id_ or "")
    return (int(m.group(1)) if m else 10**9, id_ or "")


def ler_card(arquivo: Path) -> dict:
    """Um card: id (do campo id, nunca do nome do arquivo), título, coluna, prioridade, responsável,
    descrição e ordinal; ilegível → {"arquivo", "erro"} (e os campos vazios)."""
    base = {"arquivo": arquivo.name, "id": None, "titulo": None, "coluna": None, "prioridade": None,
            "responsavel": [], "descricao": "", "ordinal": None, "erro": None}  # fmt: skip
    try:
        cabecalho, corpo = configuracao.ler_card(arquivo.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, configuracao.ErroConfiguracao) as e:
        return {**base, "erro": f"item ilegível: {e}"}
    id_ = cabecalho.get("id")
    if id_ in (None, ""):
        return {**base, "titulo": cabecalho.get("title"), "erro": "item sem o campo id"}
    ordinal = cabecalho.get("ordinal")
    return {
        **base,
        "id": str(id_).strip().upper(),
        "titulo": None if cabecalho.get("title") is None else str(cabecalho.get("title")),
        "coluna": None if cabecalho.get("status") is None else str(cabecalho.get("status")),
        "prioridade": None if cabecalho.get("priority") in (None, "") else str(cabecalho.get("priority")),
        "responsavel": _lista(cabecalho.get("assignee")),
        "descricao": _descricao(corpo),
        "ordinal": ordinal if isinstance(ordinal, int | float) and not isinstance(ordinal, bool) else None,
    }


def ler_cards_citados(pasta: Path | None, ids: list[str]) -> dict[str, dict | None]:
    """Só os cards dos `ids` (o aprovado das abas Ciclo e Ao vivo): {id: card de ler_card, ou None se não foi
    achado}. Abre só os arquivos cujo nome começa pelo id (o Backlog.md grava "task-35 - Título.md"), com as
    mesmas portas de configuracao.arquivos_de_cards (tasks\\, completed\\ e archive\\tasks\\, só dentro da pasta do
    quadro, sem atalho do sistema para fora); o id vale pelo campo do card, nunca pelo nome do arquivo. Um
    arquivo ilegível com o nome do id fica como o card, com o erro, se nenhum outro tiver o id."""
    achados: dict[str, dict | None] = {i: None for i in ids}
    if pasta is None:
        return achados
    pasta = Path(pasta).resolve()
    for sub in configuracao.PASTAS_DE_CARDS:
        d = pasta / sub
        if not d.is_dir() or not configuracao._dentro(d, pasta):  # noqa: SLF001 (a mesma conferência do configuracao)
            continue
        for id_ in ids:
            if achados[id_] is not None and not achados[id_]["erro"]:
                continue
            for arq in sorted(d.glob(glob.escape(id_.lower()) + "*.md")):
                if arq.name[len(id_):][:1].isdigit() or not arq.is_file() or not configuracao._dentro(arq, pasta):  # noqa: SLF001
                    continue  # task-350 não é task-35
                card = ler_card(arq)
                if card["id"] == id_:
                    achados[id_] = card
                    break
                if card["erro"] and achados[id_] is None:
                    achados[id_] = card
    return achados


def config_permitida(pasta: Path, raiz: Path | None) -> Path | None:
    """A configuração do quadro, só se fica dentro da pasta dele ou é o backlog.config.yml da raiz que
    aponta para ela (configuracao.config_do_quadro)."""
    config = configuracao.config_do_quadro(pasta, raiz or pasta)
    if config is None:
        return None
    config = config.resolve()
    if configuracao._dentro(config, pasta):  # noqa: SLF001 (a mesma conferência do configuracao)
        return config
    if raiz is not None and config == (Path(raiz).resolve() / configuracao.CONFIG_NA_RAIZ):
        return config
    return None


def ler_quadro(pasta: Path | None, raiz: Path | None = None) -> dict:
    """{"quadro", "pasta", "colunas", "cards", "motivo", "aviso"} do quadro da pasta (só lê)."""
    if pasta is None:
        return {"quadro": False, "pasta": None, "colunas": [], "cards": [],
                "motivo": "o bridge.yaml não diz o quadro (kanban.pasta)", "aviso": None}  # fmt: skip
    pasta = Path(pasta).resolve()
    if not pasta.is_dir():
        return {"quadro": False, "pasta": str(pasta), "colunas": [], "cards": [],
                "motivo": f"o quadro do Backlog.md não existe em {pasta}", "aviso": None}  # fmt: skip
    aviso = None
    config = config_permitida(pasta, raiz)
    nomes: list[str] = []
    if config is None:
        aviso = "quadro sem configuração (config.yml): as colunas vêm dos itens"
    else:
        try:
            nomes = configuracao.colunas_do_quadro(config)
        except configuracao.ErroConfiguracao as e:
            aviso = f"{e}: as colunas vêm dos itens"
    cards = [ler_card(a) for a in configuracao.arquivos_de_cards(pasta)]
    colunas = [{"nome": n, "conhecida": True} for n in nomes]
    vistas = {n for n in nomes}
    for c in cards:
        if c["coluna"] is not None and c["coluna"] not in vistas:
            vistas.add(c["coluna"])
            colunas.append({"nome": c["coluna"], "conhecida": False})
    ordem = {c["nome"]: k for k, c in enumerate(colunas)}
    cards.sort(key=lambda c: (ordem.get(c["coluna"], len(ordem)), c["ordinal"] if c["ordinal"] is not None else 10**12,
                              _chave_id(c["id"])))  # fmt: skip
    return {"quadro": True, "pasta": str(pasta), "colunas": colunas, "cards": cards, "motivo": None, "aviso": aviso}


# ── Os bilhetes que citam cada card ──────────────────────────────────────────


def _titulo_do_item(linha: str) -> str:
    return re.sub(r"^\d+\.\s+", "", linha).strip()


def bilhetes_por_card(ponte: str | None) -> dict[str, list[dict]]:
    """{card: [bilhete]} de todos os bilhetes do chat do ponte.md que citam o card, na ordem do arquivo.
    Bilhete: etapa, lote, linha, det, itens (k e título), itens_do_card, cards_do_cabecalho e
    cita_por_item (algum item do bilhete cita card)."""
    saida: dict[str, list[dict]] = {}
    if not ponte:
        return saida
    for b in molde.bilhetes(ponte):
        if not b.ida:
            continue
        cab = molde.cards_do_cabecalho(b)
        do_cabecalho = cab[0] if cab else []
        por_item: dict[str, list[int]] = {}
        for n, cards, _i in molde.cards_dos_itens(b):
            for c in cards:
                por_item.setdefault(c, [])
                if n not in por_item[c]:
                    por_item[c].append(n)
        citados = list(dict.fromkeys(do_cabecalho + list(por_item)))
        if not citados:
            continue
        el = b.etapa_lote()
        det = next((m.group(1) for t in b.linhas[1:] if (m := _RX_DET.match(t))), None)
        itens = [{"k": n, "titulo": _titulo_do_item(b.linhas[i])} for n, i in molde.itens(b)]
        for c in citados:
            saida.setdefault(c, []).append({
                "etapa": el[0] if el else None,
                "lote": el[1] if el else None,
                "linha": b.inicio,
                "det": det,
                "itens": itens,
                "itens_do_card": por_item.get(c, []),
                "cards_do_cabecalho": do_cabecalho,
                "cita_por_item": bool(por_item),
            })  # fmt: skip
    return saida


# ── Custo e testes, dos placares ─────────────────────────────────────────────


def _do_lote(placares: list[tuple[str, dict]], etapa: str | None, lote: str | None) -> list[tuple[str, dict]]:
    if etapa is None or lote is None:
        return []
    saida = []
    for id_, p in placares:
        ex = p.get("execucao") if isinstance(p.get("execucao"), dict) else {}
        if str(ex.get("etapa")) == etapa and str(ex.get("lote")) == str(lote):
            saida.append((id_, p))
    return saida


def _numero(valor) -> bool:
    return isinstance(valor, int | float) and not isinstance(valor, bool)


def custo_do_card(card: str, bilhete: dict, do_lote: list[tuple[str, dict]],
                  proprios: dict[str, tuple[float | None, str | None]]) -> tuple[float | None, str | None]:  # fmt: skip
    """(custo, motivo) do card naquele bilhete, pela regra do módulo; sem dado, (None, o motivo)."""
    if not do_lote:
        return None, "a Sprint ainda não tem Métricas gravadas"
    itens = bilhete["itens_do_card"]
    if itens:
        soma = 0.0
        for k in itens:
            commits = [i for _id, p in do_lote for i in (p.get("itens") or []) if isinstance(i, dict) and i.get("item") == k]
            if not commits:
                return None, f"a tarefa {k} não tem commit nas Métricas"
            for i in commits:
                if not _numero(i.get("custo_usd")):
                    return None, f"a tarefa {k} sem custo nas Métricas ({i.get('custo_motivo') or 'sem motivo gravado'})"
                soma += i["custo_usd"]
        return round(soma, 6), None
    if bilhete["cita_por_item"]:
        return None, "o bilhete cita os Itens do Backlog por tarefa e nenhuma tarefa cita este"
    if bilhete["cards_do_cabecalho"] != [card]:
        return None, "o bilhete cita mais de um Item do Backlog e as tarefas não dizem qual é de cada"
    soma = 0.0
    for id_, _p in do_lote:
        custo, motivo = proprios.get(id_, (None, "execução sem custo gravado"))
        if not _numero(custo):
            return None, f"execução {id_}: {motivo or 'sem custo'}"
        soma += custo
    return round(soma, 6), None


def testes_ok(registro: dict) -> bool:
    """✓ quando a rodada não deu erro e o resumo não tem falha nem erro (0 failed e 0 errors contam ✓)."""
    return registro.get("erro") is False and not _RX_FALHA.search(str(registro.get("resumo") or ""))


def testes_do_lote(do_lote: list[tuple[str, dict]]) -> dict | None:
    """A última rodada de testes do lote: o último registro do placar mais recente (ordem do id) que tem testes."""
    for _id, p in reversed(do_lote):
        testes = [t for t in (p.get("testes") or []) if isinstance(t, dict)]
        if testes:
            t = testes[-1]
            return {"resumo": t.get("resumo"), "comando": t.get("comando"), "hora": t.get("hora"),
                    "erro": t.get("erro"), "ok": testes_ok(t)}  # fmt: skip
    return None


# ── A rota ───────────────────────────────────────────────────────────────────


def backlog(projeto: str | None, pasta: Path | None, raiz: Path | None, ponte: str | None,
            placares: list[tuple[str, dict]], proprios: dict[str, tuple[float | None, str | None]]) -> dict:  # fmt: skip
    """O corpo de GET /api/backlog."""
    q = ler_quadro(pasta, raiz)
    citacoes = bilhetes_por_card(ponte) if q["quadro"] else {}
    for c in q["cards"]:
        lotes = []
        for b in citacoes.get(c["id"], []) if c["id"] else []:
            do_lote = _do_lote(placares, b["etapa"], b["lote"])
            custo, motivo = custo_do_card(c["id"], b, do_lote, proprios)
            lotes.append({
                "etapa": b["etapa"], "lote": b["lote"], "linha": b["linha"], "especificacao": b["det"],
                "itens": b["itens"], "itens_do_card": b["itens_do_card"],
                "custo_usd": custo, "custo_motivo": motivo, "testes": testes_do_lote(do_lote),
                "placares": [i for i, _p in do_lote],
            })  # fmt: skip
        c["bilhetes"] = lotes
    return {"projeto": projeto, **q}
