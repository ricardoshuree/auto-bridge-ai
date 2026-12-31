r"""
tools-bridge/checagens/cruzada.py — checagem cruzada do bilhete do chat e do bilhete de volta.
Origem: GitHub Spec Kit (checagem cruzada).

Só lê: nunca altera bilhete, código nem DET. As seções são procuradas pelo molde.secoes, que ignora
as linhas dentro de blocos de código (```): uma saída colada num bloco não corta nem cria seção.

No último bilhete do chat do ponte.md (ou de um arquivo dado):
  - todo item de ITENS aparece na tabela CHECAGEM CRUZADA (última coluna) e todo item da tabela
    existe em ITENS;
  - cada "requisito:" citado no título de um item existe no DET da linha "DET:" (caminho visto da
    raiz do projeto): seção §N (ou §N.M) como título do DET ("## 15. …"), código (RQ-1, OP-5…) no
    texto do DET. "RQ-5 a RQ-8" confere RQ-5, RQ-6, RQ-7 e RQ-8. Requisito sem código nem §N para
    conferir é achado "fora do molde".
  - cada card citado (linha "Card:" do cabeçalho e "card:" dos itens) existe no
    quadro do Backlog.md (kanban.pasta do bridge.yaml; o id do cabeçalho do card, sem diferença de
    maiúscula): card que não existe, ou quadro que não existe, é achado do tipo aviso, que nunca
    impede a entrega. Só o último par de bilhetes é conferido: bilhete antigo não é acusado.
No bilhete de volta do mesmo lote (Fase/Lote iguais, depois do bilhete do chat), se existir:
  - STATUS POR ITEM cobre os itens 1..M (M = número de itens do bilhete do chat), um por linha
    "| k/M | <status> | …", com status DONE, DONE_WITH_CONCERNS, NEEDS_CONTEXT ou BLOCKED;
  - há a seção NÃO VERIFICADO.

Uso, na raiz do auto-bridge (sem --arquivo, o ponte.md do bridge.yaml; sem --raiz, a raiz do
projeto do bridge.yaml):
    uv run --project tools-bridge python tools-bridge\checagens\cruzada.py [--arquivo <ponte.md>] [--raiz <pasta>] [--quadro <pasta>]
Saída 0 sem achados (ou só com avisos); 1 com achados; 2 se não deu para ler.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import molde  # noqa: E402
from molde import AVISO, FALTA, FORA, SOBRA, Achado, Bilhete  # noqa: E402

STATUS = ("DONE", "DONE_WITH_CONCERNS", "NEEDS_CONTEXT", "BLOCKED")

_RX_REQUISITO = re.compile(r"·\s*requisito:\s*([^·]+)")  # até o próximo "·" (o "· card:" fica de fora)
_RX_SECAO_DET = re.compile(r"§\s?(\d+(?:\.\d+)*)")
_RX_CODIGO = re.compile(r"(?<![\w-])([A-Z][A-Z0-9]*-)(\d+)(?![\w-])")
_RX_FAIXA = re.compile(r"(?<![\w-])([A-Z][A-Z0-9]*-)(\d+)\s+a\s+\1(\d+)(?![\w-])")
_RX_DET = re.compile(r"^DET:\s*(\S+\.md)\b")
_RX_LINHA_STATUS = re.compile(r"^\|\s*(\d+)\s*/\s*(\d+)\s*\|\s*([^|]*?)\s*\|")


# ── Leitura do bilhete do chat ───────────────────────────────────────────────


def linhas_da_tabela(b: Bilhete, secao: str) -> list[tuple[list[str], int]]:
    """(células, índice) de cada linha de tabela da seção, sem o título e o separador."""
    trecho = molde.trecho_da_secao(b, secao)
    if trecho is None:
        return []
    linhas = []
    for i in range(*trecho):
        texto = b.linhas[i].strip()
        if not texto.startswith("|"):
            continue
        celulas = [c.strip() for c in texto.strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in celulas):
            continue
        linhas.append((celulas, i))
    return linhas[1:] if linhas else []  # a primeira é o título da tabela


def tabela_cruzada(b: Bilhete) -> list[tuple[str, list[int], int]]:
    """(requisito, itens, índice) de cada linha da tabela CHECAGEM CRUZADA."""
    return [
        (cel[0], [int(n) for n in re.findall(r"\d+", cel[-1])], i)
        for cel, i in linhas_da_tabela(b, "CHECAGEM CRUZADA")
        if len(cel) >= 2
    ]


def requisitos_dos_itens(b: Bilhete) -> list[tuple[int, str, int]]:
    """(item, texto depois de "requisito:", índice) dos itens que citam requisito."""
    achados = []
    for numero, i in molde.itens(b):
        m = _RX_REQUISITO.search(b.linhas[i])
        if m:
            achados.append((numero, m.group(1).strip(), i))
    return achados


def referencias(texto: str) -> tuple[list[str], list[str]]:
    """(seções §N, códigos) citados no texto de um requisito; "X-5 a X-8" vira X-5..X-8."""
    secoes = _RX_SECAO_DET.findall(texto)
    codigos: list[str] = []
    for m in _RX_FAIXA.finditer(texto):
        ini, fim = int(m.group(2)), int(m.group(3))
        if ini <= fim <= ini + 50:
            codigos += [f"{m.group(1)}{n}" for n in range(ini, fim + 1)]
    for m in _RX_CODIGO.finditer(_RX_SECAO_DET.sub(" ", texto)):
        codigo = m.group(1) + m.group(2)
        if codigo not in codigos:
            codigos.append(codigo)
    return secoes, codigos


def caminho_do_det(b: Bilhete) -> tuple[str, int] | None:
    """(caminho como escrito, índice) da linha "DET:" antes das seções."""
    primeira_secao = (molde.secoes(b) or [("", len(b.linhas))])[0][1]
    for i in range(1, primeira_secao):
        m = _RX_DET.match(b.linhas[i].strip())
        if m:
            return m.group(1), i
    return None


def no_det(det: str, secoes: list[str], codigos: list[str]) -> list[str]:
    """O que foi citado e não existe no texto do DET."""
    faltam = []
    for s in secoes:
        if not re.search(rf"^#+\s+{re.escape(s)}\.?(?:\s|$)", det, flags=re.MULTILINE):
            faltam.append(f"§{s}")
    for c in codigos:
        if not re.search(rf"(?<![\w-]){re.escape(c)}(?!\d)", det):
            faltam.append(c)
    return faltam


# ── Conferência ──────────────────────────────────────────────────────────────


def conferir_cards(b: Bilhete, quadro: Path | None) -> list[Achado]:
    """Os cards citados no bilhete que não existem no quadro (aviso); sem card citado, nada."""
    import configuracao

    citados: list[tuple[str, int, str]] = []
    cab = molde.cards_do_cabecalho(b)
    if cab is not None:
        citados += [(c, cab[1], "linha Card") for c in cab[0]]
    for n, cards, i in molde.cards_dos_itens(b):
        citados += [(c, i, f"item {n}") for c in cards]
    if not citados or quadro is None:
        return []
    ids = configuracao.ids_do_quadro(quadro)
    if ids is None:
        return [Achado(AVISO, b.linha(citados[0][1]), f"quadro {quadro} não existe: os Itens do Backlog citados não foram conferidos")]  # fmt: skip
    return [Achado(AVISO, b.linha(i), f"{onde}: Item do Backlog {c} não existe no quadro ({quadro})")
            for c, i, onde in citados if c not in ids]  # fmt: skip


def conferir_chat(b: Bilhete, raiz: Path, quadro: Path | None = None) -> list[Achado]:
    achados: list[Achado] = conferir_cards(b, quadro)
    itens = [n for n, _ in molde.itens(b)]
    tabela = tabela_cruzada(b)
    na_tabela: set[int] = set()
    for requisito, numeros, i in tabela:
        for n in numeros:
            na_tabela.add(n)
            if n not in itens:
                achados.append(Achado(SOBRA, b.linha(i), f"item {n} na tabela CHECAGEM CRUZADA ({requisito}) não existe em ITENS"))  # fmt: skip
    linha_tabela = molde.trecho_da_secao(b, "CHECAGEM CRUZADA")
    for n, i in molde.itens(b):
        if n not in na_tabela:
            onde = b.linha(linha_tabela[0] - 1) if linha_tabela else b.linha(i)
            achados.append(Achado(FALTA, onde, f"item {n} (linha {b.linha(i)}) na tabela CHECAGEM CRUZADA"))  # fmt: skip

    reqs = requisitos_dos_itens(b)
    if not reqs:
        return achados
    det = caminho_do_det(b)
    if det is None:
        achados.append(Achado(FALTA, b.linha(1), 'linha "DET:" com o caminho do DET (os itens citam requisito)'))  # fmt: skip
        return achados
    arq = Path(raiz) / det[0].replace("\\", "/")
    try:
        texto_det = arq.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        achados.append(Achado(FALTA, b.linha(det[1]), f"DET {det[0]} não lido em {arq} ({type(e).__name__})"))  # fmt: skip
        return achados
    for n, texto, i in reqs:
        secoes, codigos = referencias(texto)
        if not secoes and not codigos:
            achados.append(Achado(FORA, b.linha(i), f'item {n}: requisito "{texto}" sem código nem §N para conferir no DET'))  # fmt: skip
            continue
        for falta in no_det(texto_det, secoes, codigos):
            achados.append(Achado(FALTA, b.linha(i), f"item {n}: requisito {falta} não existe no DET {det[0]}"))  # fmt: skip
    return achados


def volta_do_lote(todos: list[Bilhete], chat: Bilhete) -> Bilhete | None:
    """O último bilhete de volta com a mesma Fase/Onda e Lote, depois do bilhete do chat."""
    el = chat.etapa_lote()
    if el is None:
        return None
    voltas = [
        b for b in todos
        if b.volta and b.inicio > chat.inicio and (b.etapa_lote() or ("", "", 0))[:2] == el[:2]
    ]  # fmt: skip
    return voltas[-1] if voltas else None


def conferir_volta(volta: Bilhete, m: int) -> list[Achado]:
    achados: list[Achado] = []
    nomes = {n: i for n, i in molde.secoes(volta)}
    fim = volta.linha(len(volta.linhas) - 1)
    if "STATUS POR ITEM" not in nomes:
        achados.append(Achado(FALTA, fim, "seção STATUS POR ITEM no bilhete de volta"))
    else:
        vistos: dict[int, int] = {}
        trecho = molde.trecho_da_secao(volta, "STATUS POR ITEM")
        for i in range(*trecho):
            linha = _RX_LINHA_STATUS.match(volta.linhas[i].strip())
            if not linha:
                continue
            k, m_linha, status = int(linha.group(1)), int(linha.group(2)), linha.group(3)
            if k in vistos:
                achados.append(Achado(SOBRA, volta.linha(i), f"item {k}/{m_linha} repetido em STATUS POR ITEM"))  # fmt: skip
                continue
            vistos[k] = i
            if k < 1 or k > m:
                achados.append(Achado(SOBRA, volta.linha(i), f"item {k}/{m_linha} em STATUS POR ITEM, mas o bilhete do chat tem {m} itens"))  # fmt: skip
            if m_linha != m:
                achados.append(Achado(FORA, volta.linha(i), f"item {k}/{m_linha}: o bilhete do chat tem {m} itens"))  # fmt: skip
            if status not in STATUS:
                achados.append(Achado(FORA, volta.linha(i), f"item {k}: status {status!r} fora de {', '.join(STATUS)}"))  # fmt: skip
        onde = volta.linha(nomes["STATUS POR ITEM"])
        for k in range(1, m + 1):
            if k not in vistos:
                achados.append(Achado(FALTA, onde, f"item {k}/{m} em STATUS POR ITEM"))
    if "NÃO VERIFICADO" not in nomes:
        achados.append(Achado(FALTA, fim, "seção NÃO VERIFICADO no bilhete de volta"))
    return achados


def conferir_texto(texto: str, raiz: Path, quadro: Path | None = None) -> dict:
    """{"bilhete", "volta", "achados"} do último bilhete do chat do texto e da volta do lote. Com o
    quadro (a pasta do Backlog.md), os cards citados são conferidos nele."""
    chat = molde.bilhete_do_texto(texto)
    achados = conferir_chat(chat, raiz, quadro)
    volta = volta_do_lote(molde.bilhetes(texto), chat)
    if volta is not None:
        achados += conferir_volta(volta, len(molde.itens(chat)))
    return {
        "bilhete": molde.descrever(chat),
        "volta": f"bilhete de volta (linha {volta.inicio})" if volta else None,
        "achados": sorted(achados, key=lambda a: a.linha or 0),
    }


def conferir_arquivo(arquivo: Path, raiz: Path, quadro: Path | None = None) -> dict:
    return conferir_texto(Path(arquivo).read_text(encoding="utf-8"), raiz, quadro)


# ── Linha de comando ─────────────────────────────────────────────────────────


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    p = argparse.ArgumentParser(prog="cruzada.py", description="Checagem cruzada do bilhete do chat e do bilhete de volta (só lê).")  # fmt: skip
    p.add_argument("--arquivo", help="ponte.md ou bilhete (padrão: o ponte.md do bridge.yaml)")
    p.add_argument("--raiz", help="raiz do projeto, de onde o caminho do DET é lido (padrão: a do bridge.yaml)")  # fmt: skip
    p.add_argument("--quadro", help="pasta do quadro do Backlog.md (padrão: kanban.pasta do bridge.yaml)")
    args = p.parse_args(argv)
    try:
        cfg = None
        if not (args.arquivo and args.raiz and args.quadro):
            import configuracao

            try:
                cfg = configuracao.carregar()
            except configuracao.ErroConfiguracao:
                if not (args.arquivo and args.raiz):
                    raise
        arquivo = Path(args.arquivo) if args.arquivo else cfg.ponte_md
        raiz = Path(args.raiz) if args.raiz else cfg.raiz_projeto
        quadro = Path(args.quadro) if args.quadro else (cfg.kanban_pasta if cfg else None)
        r = conferir_arquivo(arquivo, raiz, quadro)
    except Exception as e:  # noqa: BLE001 (checagem só de leitura: o motivo vai na saída)
        print(f"ERRO  não li o bilhete: {type(e).__name__}: {e}")
        return 2
    print(f"cruzada · {r['bilhete']} em {arquivo}")
    print(f"        {r['volta'] or 'sem bilhete de volta desta Sprint'}")
    if not r["achados"]:
        print("OK    nenhum achado")
        return 0
    for a in r["achados"]:
        print(f"{'AVISO ' if a.tipo == AVISO else 'ACHADO'} {a}")
    print(f"Resumo: {len(r['achados'])} achado(s)")
    return 0 if all(a.tipo == AVISO for a in r["achados"]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
