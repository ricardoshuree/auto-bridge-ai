r"""
tools-bridge/checagens/molde.py — confere se o bilhete do chat segue o molde.

Só lê: nunca altera o bilhete, o ponte.md nem nada do projeto.

Lê o último bilhete do chat do ponte.md (ou o de um arquivo dado; arquivo sem o cabeçalho da ponte
é lido inteiro como um bilhete) e confere:
  - o cabeçalho real da ponte, "🟪 BILHETE · Claude do chat → Claude Code", na primeira linha;
  - a linha "Fase: F · Lote: L" ou "Onda: N · Lote: L" logo abaixo (nas 5 primeiras linhas); "Sprint" vale no
    lugar de "Lote" e "Release" no de "Onda", também misturados (a regra do tools-bridge\ponte\linha_fixa.py);
  - as seções do molde, cada uma uma vez e na ordem: LEITURA, ITENS, ONDE PODE QUEBRAR, TETO DE
    CUSTO, CHECAGEM CRUZADA, REGRAS DO LOTE, REGRA DE PARADA, BILHETE DE VOLTA (seção fora da
    lista é sobra; linha dentro de bloco de código, entre ```, nunca é seção); "REGRAS DA SPRINT" vale
    como "REGRAS DO LOTE" (o nome que a tela usa desde o lote 44; os bilhetes antigos seguem passando);
  - ao menos um item numerado em ITENS ("1. ", "2. "… no começo da linha), em sequência, e o M do
    padrão de commit ("item k/M") igual ao número de itens;
  - "FIM DO BILHETE" como última linha (sem ela, o bilhete chegou cortado);
  - a linha "Card: TASK-7" (ou "Card: TASK-7, TASK-9") no cabeçalho, antes da primeira seção:
    sem ela, o achado é do tipo aviso, que nunca impede a entrega. Um item pode
    citar o seu card no título ("· card: TASK-9"; no corpo do item não vale: ali o texto pode só dar
    um exemplo); a cruzada.py confere se cada card citado existe no quadro;
  - a linha "Branch: task-N-tema (sai de <branch>)" no cabeçalho, antes da primeira seção (um
    branch por card, knowledge-bridge\regras\trabalho.md §3.1): sem ela, aviso, como a linha Card.
    Com ela, o nome tem de ser task-N seguido de um tema de 2 a 4 palavras em minúsculas, sem acento
    nem espaço, separadas por hífen; o "(sai de <branch>)" tem de estar lá, com um nome sem espaço; e
    o N tem de ser o número de um card citado (linha Card ou "card:" num item). Sem card citado, o
    número não é conferido (o aviso da linha Card já diz o que falta).

Cada achado tem o tipo (falta, sobra, fora do molde ou aviso), a linha (a do arquivo lido) e o texto.
Só o último bilhete do chat é conferido: bilhete antigo não é acusado.

O leitor de bilhetes (bilhetes, secoes, itens) também serve à cruzada.py.

Uso, na raiz do auto-bridge (sem --arquivo, o ponte.md do bridge.yaml):
    uv run --project tools-bridge python tools-bridge\checagens\molde.py [--arquivo <bilhete.md>]
Saída 0 sem achados (ou só com avisos); 1 com achados; 2 se não deu para ler.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ponte"))

import linha_fixa  # noqa: E402  (a regra única das duas palavras, Lote ou Sprint)

CABECALHO_IDA = "🟪 BILHETE · Claude do chat → Claude Code"
CABECALHO_VOLTA = "🟪 BILHETE · Claude Code → Claude do chat"
INICIO_BILHETE = "🟪 BILHETE ·"
FIM = "FIM DO BILHETE"
SECOES = (
    "LEITURA",
    "ITENS",
    "ONDE PODE QUEBRAR",
    "TETO DE CUSTO",
    "CHECAGEM CRUZADA",
    "REGRAS DO LOTE",
    "REGRA DE PARADA",
    "BILHETE DE VOLTA",
)
# O outro nome de uma seção: lido como o nome do molde (os dois valem; o achado cita o do molde).
SINONIMOS = {"REGRAS DA SPRINT": "REGRAS DO LOTE"}

FALTA = "falta"
SOBRA = "sobra"
FORA = "fora do molde"
AVISO = "aviso"  # o que falta e não impede nada (as linhas Card e Branch)

# Título de seção: no começo da linha, palavras só em maiúsculas (a primeira com 2 letras ou
# mais); depois, fim da linha, "(" ou texto comum. "DET:" e "Fase:" não são seção.
_MAIUSCULAS = "A-ZÀ-ÖØ-Þ"
_RX_SECAO = re.compile(
    rf"^([{_MAIUSCULAS}]{{2,}}(?: [{_MAIUSCULAS}]+(?=\s|$|\())*)(?=\s|$|\()"
)
_RX_ITEM = re.compile(r"^(\d+)\.\s+\S")
_RX_PADRAO_COMMIT = re.compile(r"\bitem k/(\d+)\b")
_ID_CARD = r"[A-Za-z][A-Za-z0-9]*-\d+"  # TASK-7, PROJ-12: o prefixo é o do quadro (task_prefix)
_RX_CARD_CABECALHO = re.compile(rf"^\s*Card:\s*({_ID_CARD}(?:\s*,\s*{_ID_CARD})*)\s*\.?\s*$")
_RX_CARD_ITEM = re.compile(rf"(?<![\w-])card:\s*({_ID_CARD}(?:\s*,\s*{_ID_CARD})*)", re.IGNORECASE)
_RX_BRANCH_CABECALHO = re.compile(r"^\s*Branch:\s*(.*?)\s*$")
_RX_BRANCH_PARTIDA = re.compile(r"^(.*?)\s*\(sai de\s+([^\s()]+)\)\s*\.?$")
_RX_BRANCH_NOME = re.compile(r"^task-(\d+)(?:-[a-z0-9]+){2,4}$")  # task-26-olho-animado
_FORMATO_BRANCH = "task-N-tema, com o tema de 2 a 4 palavras em minúsculas, sem acento nem espaço, separadas por hífen"


@dataclass(frozen=True)
class Achado:
    tipo: str  # falta · sobra · fora do molde
    linha: int | None  # linha no arquivo lido (1 = primeira)
    texto: str

    def __str__(self) -> str:
        onde = f"linha {self.linha}" if self.linha else "sem linha"
        return f"{onde} · {self.tipo}: {self.texto}"

    def como_dict(self) -> dict:
        return {"tipo": self.tipo, "linha": self.linha, "texto": self.texto}


@dataclass(frozen=True)
class Bilhete:
    linhas: tuple[str, ...]
    inicio: int  # número da primeira linha no arquivo (1 = primeira)

    def linha(self, i: int) -> int:
        """Número no arquivo da linha i do bilhete (i a partir de 0)."""
        return self.inicio + i

    @property
    def cabecalho(self) -> str:
        return self.linhas[0].strip() if self.linhas else ""

    @property
    def ida(self) -> bool:
        return self.cabecalho.startswith(CABECALHO_IDA)

    @property
    def volta(self) -> bool:
        return self.cabecalho.startswith(CABECALHO_VOLTA)

    def etapa_lote(self) -> tuple[str, str, int] | None:
        """("Fase 3", "2", i) da linha fixa nas 5 primeiras linhas (Fase, Onda ou Release · Lote ou Sprint, a regra
        do linha_fixa.py; Release vira Onda); sem ela, None."""
        for i, texto in enumerate(self.linhas[1:6], start=1):
            lido = linha_fixa.ler_linha(texto)
            if lido:
                return lido[0], lido[1], i
        return None


# ── Leitura ──────────────────────────────────────────────────────────────────


def bilhetes(texto: str) -> list[Bilhete]:
    """Os bilhetes de um ponte.md, na ordem. Cada um vai do cabeçalho até a linha "---" ou o
    próximo cabeçalho (como a ponte lê), sem as linhas em branco do fim."""
    linhas = texto.replace("\r\n", "\n").split("\n")
    inicios = [i for i, t in enumerate(linhas) if t.startswith(INICIO_BILHETE)]
    achados = []
    for ini in inicios:
        fim = len(linhas)
        for j in range(ini + 1, len(linhas)):
            if linhas[j].strip() == "---" or linhas[j].startswith(INICIO_BILHETE):
                fim = j
                break
        trecho = linhas[ini:fim]
        while trecho and not trecho[-1].strip():
            trecho.pop()
        achados.append(Bilhete(tuple(trecho), ini + 1))
    return achados


def ultimo_do_chat(texto: str) -> Bilhete | None:
    idas = [b for b in bilhetes(texto) if b.ida]
    return idas[-1] if idas else None


def bilhete_do_texto(texto: str) -> Bilhete:
    """O último bilhete do chat do texto; sem o cabeçalho da ponte, o texto inteiro."""
    b = ultimo_do_chat(texto)
    if b is not None:
        return b
    linhas = texto.replace("\r\n", "\n").split("\n")
    while linhas and not linhas[-1].strip():
        linhas.pop()
    return Bilhete(tuple(linhas), 1)


def secoes(b: Bilhete) -> list[tuple[str, int]]:
    """(nome, índice da linha) de cada título de seção, na ordem. FIM DO BILHETE fica de fora, e
    as linhas dentro de blocos de código (entre linhas que começam com ```) também: saída colada
    num bloco ("OK    nenhum achado") não é seção. A cruzada.py procura as seções por aqui."""
    achadas = []
    no_bloco = False
    for i, texto in enumerate(b.linhas[1:], start=1):
        if texto.lstrip().startswith("```"):
            no_bloco = not no_bloco
            continue
        if no_bloco:
            continue
        m = _RX_SECAO.match(texto)
        if m and m.group(1) != FIM:
            achadas.append((SINONIMOS.get(m.group(1), m.group(1)), i))
    return achadas


def trecho_da_secao(b: Bilhete, nome: str) -> tuple[int, int] | None:
    """(primeira, depois da última) linha do corpo da seção `nome`; sem a seção, None."""
    todas = secoes(b)
    for k, (n, i) in enumerate(todas):
        if n == nome:
            fim = todas[k + 1][1] if k + 1 < len(todas) else len(b.linhas)
            if FIM in (t.strip() for t in b.linhas[i:fim]):
                fim = i + [t.strip() for t in b.linhas[i:fim]].index(FIM)
            return i + 1, fim
    return None


def itens(b: Bilhete) -> list[tuple[int, int]]:
    """(número, índice da linha) de cada item numerado da seção ITENS."""
    trecho = trecho_da_secao(b, "ITENS")
    if trecho is None:
        return []
    achados = []
    for i in range(*trecho):
        m = _RX_ITEM.match(b.linhas[i])
        if m:
            achados.append((int(m.group(1)), i))
    return achados


_RX_TAMANHO = re.compile(r"^\s*[-*]?\s*Tamanho:\s*(pequena|pequeno|m[ée]dia|m[ée]dio|grande)\b", re.IGNORECASE)
_TAMANHOS = {"pequena": "pequena", "pequeno": "pequena", "média": "média", "media": "média", "médio": "média",
             "medio": "média", "grande": "grande"}  # fmt: skip


def tamanhos(b: Bilhete) -> dict[int, str]:
    """{número do item: "pequena", "média" ou "grande"} da linha "Tamanho:" de cada item de ITENS (entre a linha do
    item e a do próximo, ou o fim da seção). Item sem a linha fica de fora (bilhete de antes da regra, por exemplo)."""
    trecho = trecho_da_secao(b, "ITENS")
    lista = itens(b)
    achados: dict[int, str] = {}
    for k, (n, i) in enumerate(lista):
        fim = lista[k + 1][1] if k + 1 < len(lista) else (trecho[1] if trecho else len(b.linhas))
        for t in b.linhas[i + 1:fim]:
            m = _RX_TAMANHO.match(t)
            if m:
                achados[n] = _TAMANHOS[m.group(1).lower()]
                break
    return achados


def _ids(texto: str) -> list[str]:
    return [c.strip().upper() for c in texto.split(",") if c.strip()]


def cards_do_cabecalho(b: Bilhete) -> tuple[list[str], int] | None:
    """(cards, índice) da linha "Card: TASK-7[, TASK-9]" do cabeçalho, antes da primeira seção; sem
    ela, None. Os ids saem em maiúsculas (o Backlog.md grava "TASK-7")."""
    primeira = (secoes(b) or [("", len(b.linhas))])[0][1]
    for i in range(1, primeira):
        m = _RX_CARD_CABECALHO.match(b.linhas[i])
        if m:
            return _ids(m.group(1)), i
    return None


def cards_dos_itens(b: Bilhete) -> list[tuple[int, list[str], int]]:
    """(item, cards, índice) de cada "card: TASK-9" escrito no título de um item de ITENS (a linha
    "k. …"); o corpo do item não conta (pode trazer um exemplo entre aspas)."""
    achados = []
    for numero, i in itens(b):
        for m in _RX_CARD_ITEM.finditer(b.linhas[i]):
            achados.append((numero, _ids(m.group(1)), i))
    return achados


def branch_do_cabecalho(b: Bilhete) -> tuple[str, int] | None:
    """(o texto depois de "Branch:", índice) da linha Branch do cabeçalho, antes da primeira seção;
    sem ela, None."""
    primeira = (secoes(b) or [("", len(b.linhas))])[0][1]
    for i in range(1, primeira):
        m = _RX_BRANCH_CABECALHO.match(b.linhas[i])
        if m:
            return m.group(1), i
    return None


def conferir_branch(b: Bilhete) -> list[Achado]:
    """Os achados da linha Branch: aviso sem ela; fora do molde com o nome, o "(sai de …)" ou o número
    do card errados."""
    linha = branch_do_cabecalho(b)
    if linha is None:
        primeira = (secoes(b) or [("", 1)])[0][1]
        return [Achado(AVISO, b.linha(max(primeira - 1, 1)),
                       'linha "Branch: task-N-tema (sai de <branch>)" no cabeçalho (o branch do Item do Backlog deste bilhete; nunca impede a entrega)')]  # fmt: skip
    texto, i = linha
    achados = []
    m = _RX_BRANCH_PARTIDA.match(texto)
    nome = m.group(1).strip() if m else texto.split("(")[0].strip()
    if m is None:
        achados.append(Achado(FORA, b.linha(i), f'linha Branch sem "(sai de <branch>)": "{texto}"'))
    mn = _RX_BRANCH_NOME.match(nome)
    if mn is None:
        achados.append(Achado(FORA, b.linha(i), f'linha Branch: o nome "{nome}" não segue {_FORMATO_BRANCH}'))
        return achados
    citados = list((cards_do_cabecalho(b) or ([], 0))[0])
    for _, cards, _ in cards_dos_itens(b):
        citados += cards
    if citados and int(mn.group(1)) not in {int(c.rsplit("-", 1)[1]) for c in citados}:
        achados.append(Achado(FORA, b.linha(i),
                              f"linha Branch: {nome} não é de um Item do Backlog citado ({', '.join(dict.fromkeys(citados))})"))  # fmt: skip
    return achados


def m_do_padrao(b: Bilhete) -> tuple[int, int] | None:
    """(M, índice da linha) do padrão de commit "item k/M" do título ou do corpo de ITENS."""
    trecho = trecho_da_secao(b, "ITENS")
    if trecho is None:
        return None
    for i in range(trecho[0] - 1, trecho[1]):
        m = _RX_PADRAO_COMMIT.search(b.linhas[i])
        if m:
            return int(m.group(1)), i
    return None


# ── Conferência ──────────────────────────────────────────────────────────────


def conferir(b: Bilhete) -> list[Achado]:
    """Os achados do bilhete do chat contra o molde; lista vazia = no molde."""
    achados: list[Achado] = []
    if not b.linhas or not b.cabecalho:
        return [Achado(FALTA, None, "bilhete vazio")]

    if not b.ida:
        tipo = FORA if b.cabecalho.startswith("🟪") else FALTA
        achados.append(
            Achado(tipo, b.linha(0), f'cabeçalho da ponte "{CABECALHO_IDA}" na primeira linha')
        )
    if b.etapa_lote() is None:
        achados.append(Achado(FALTA, b.linha(1), 'linha "Fase: F · Lote: L" ou "Onda: N · Lote: L"'))

    vistas: dict[str, int] = {}
    ordem: list[str] = []
    for nome, i in secoes(b):
        if nome not in SECOES:
            achados.append(Achado(SOBRA, b.linha(i), f"seção {nome} fora do molde"))
        elif nome in vistas:
            achados.append(Achado(SOBRA, b.linha(i), f"seção {nome} repetida (a primeira na linha {b.linha(vistas[nome])})"))  # fmt: skip
        else:
            vistas[nome] = i
            ordem.append(nome)
    fim_do_corpo = b.linha(len(b.linhas) - 1)
    for nome in SECOES:
        if nome not in vistas:
            achados.append(Achado(FALTA, fim_do_corpo, f"seção {nome}"))
    na_ordem = [n for n in SECOES if n in vistas]
    if ordem != na_ordem:
        primeira_fora = next(n for n, esperado in zip(ordem, na_ordem, strict=True) if n != esperado)
        achados.append(Achado(FORA, b.linha(vistas[primeira_fora]), f"seções fora da ordem do molde ({', '.join(ordem)})"))  # fmt: skip

    if "ITENS" in vistas:
        lista = itens(b)
        if not lista:
            achados.append(Achado(FALTA, b.linha(vistas["ITENS"]), 'item numerado em ITENS ("1. <título>")'))  # fmt: skip
        else:
            for esperado, (numero, i) in enumerate(lista, start=1):
                if numero != esperado:
                    achados.append(Achado(FORA, b.linha(i), f"item {numero} onde se esperava o item {esperado}"))  # fmt: skip
                    break
        padrao = m_do_padrao(b)
        if padrao is None:
            achados.append(Achado(FALTA, b.linha(vistas["ITENS"]), 'padrão de commit "item k/M" em ITENS'))  # fmt: skip
        elif lista and padrao[0] != len(lista):
            achados.append(Achado(FORA, b.linha(padrao[1]), f"padrão de commit com M={padrao[0]}, mas ITENS tem {len(lista)} itens"))  # fmt: skip

    if b.ida and cards_do_cabecalho(b) is None:
        primeira = (secoes(b) or [("", 1)])[0][1]
        achados.append(Achado(AVISO, b.linha(max(primeira - 1, 1)),
                              'linha "Card: TASK-N" no cabeçalho (o Item do Backlog do quadro deste bilhete; nunca impede a entrega)'))  # fmt: skip
    if b.ida:
        achados += conferir_branch(b)

    finais = [i for i, t in enumerate(b.linhas) if t.strip() == FIM]
    if not finais:
        achados.append(Achado(FALTA, fim_do_corpo, f'linha "{FIM}" (o bilhete chegou cortado?)'))
    elif finais[-1] != len(b.linhas) - 1:
        achados.append(Achado(SOBRA, b.linha(finais[-1] + 1), f'texto depois de "{FIM}"'))
    return sorted(achados, key=lambda a: (a.linha or 0))


def conferir_texto(texto: str) -> tuple[Bilhete, list[Achado]]:
    b = bilhete_do_texto(texto)
    return b, conferir(b)


def conferir_arquivo(arquivo: Path) -> tuple[Bilhete, list[Achado]]:
    """O último bilhete do chat do arquivo (ou o arquivo inteiro) e os achados. Arquivo ilegível:
    OSError ou UnicodeDecodeError (quem chama decide como mostrar)."""
    return conferir_texto(Path(arquivo).read_text(encoding="utf-8"))


def descrever(b: Bilhete) -> str:
    el = b.etapa_lote()
    nome = linha_fixa.nome_na_tela(el[0], el[1]) if el else "sem Fase/Sprint"
    return f"bilhete do chat ({nome}, linha {b.inicio})"


# ── Linha de comando ─────────────────────────────────────────────────────────


def ponte_md_padrao() -> Path:
    import configuracao

    return configuracao.carregar().ponte_md


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    p = argparse.ArgumentParser(prog="molde.py", description="Confere o bilhete do chat contra o molde (só lê).")  # fmt: skip
    p.add_argument("--arquivo", help="bilhete ou ponte.md (padrão: o ponte.md do bridge.yaml)")
    args = p.parse_args(argv)
    try:
        arquivo = Path(args.arquivo) if args.arquivo else ponte_md_padrao()
        b, achados = conferir_arquivo(arquivo)
    except Exception as e:  # noqa: BLE001 (checagem só de leitura: o motivo vai na saída)
        print(f"ERRO  não li o bilhete: {type(e).__name__}: {e}")
        return 2
    print(f"molde · {descrever(b)} em {arquivo}")
    if not achados:
        print("OK    no molde: nenhum achado")
        return 0
    for a in achados:
        print(f"{'AVISO ' if a.tipo == AVISO else 'ACHADO'} {a}")
    print(f"Resumo: {len(achados)} achado(s)")
    return 0 if all(a.tipo == AVISO for a in achados) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
