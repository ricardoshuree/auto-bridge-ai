r"""
tools-bridge/ponte/linha_fixa.py — a regra única das duas palavras: Lote ou Sprint, Fase, Onda ou Release.

Os nomes do Scrum chegam aos bilhetes aos poucos: os pedidos novos usam "Sprint", e os
antigos, com "Lote", seguem valendo. Todo leitor em Python da linha fixa do bilhete e da seção de itens do
andamento.md passa por aqui, em vez de ter a sua expressão:
  - a linha fixa, logo abaixo do cabeçalho do bilhete: "Fase: N · Lote: M", "Onda: N · Lote: M",
    "Fase: N · Sprint: M" e "Release: N · Sprint: M", e as misturas ("Onda: N · Sprint: M",
    "Release: N · Lote: M");
  - a seção do andamento.md: "## Itens do lote atual" ou "## Itens da Sprint atual", e o título dela,
    "(Fase N · Lote M)" ou "(Fase N · Sprint M)".

O valor lido é o mesmo, qualquer que seja a palavra: o lote é o número M, e a etapa é "Fase N" ou "Onda N"
("Release N" vira "Onda N"). Assim os campos dos arquivos de dados (etapa, lote no estado, nos placares e nas
revisões) não mudam, e um bilhete com Sprint se liga ao placar e à revisão do mesmo jeito.

Só lê texto e dá o nome que a tela mostra (etapa_na_tela e nome_na_tela: "Onda 2" aparece como "Release 2", e o
lote como "Sprint N"); nada aqui grava arquivo.
"""

from __future__ import annotations

import re

# palavra da etapa → a etapa gravada (Release é o nome novo de Onda)
ETAPAS = {"Fase": "Fase", "Onda": "Onda", "Release": "Onda"}
LOTES = ("Lote", "Sprint")

_ETAPA = "|".join(ETAPAS)
_LOTE = "|".join(LOTES)

# A linha fixa: no começo da linha, a palavra da etapa e a do lote, cada uma com ":". Citar "Sprint:" no meio
# de uma frase não é linha fixa.
_RX_LINHA = re.compile(rf"^\s*({_ETAPA}):\s*(\S+)\s*·\s*(?:{_LOTE}):\s*([^\s·]+)")
# O começo de uma linha da etapa ou do lote, com ":" ("Lote: …" só é o formato antigo).
RX_COMECO_DA_LINHA = re.compile(rf"^\s*({_ETAPA}|{_LOTE})\s*:", re.IGNORECASE)
# O título da seção do andamento e o nome do lote nele, sem ":" ("Fase 10 · Lote 43").
_RX_SECAO = re.compile(r"^## Itens d(?:o lote|a Sprint) atual(.*?)$(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)
_RX_NOME = re.compile(rf"^\s*({_ETAPA})\s+(\S+)\s*·\s*(?:{_LOTE})\s+([^\s·]+)\s*$")
_RX_ETAPA = re.compile(rf"^\s*({_ETAPA})\s+(\S+)\s*$")


def etapa(palavra: str, numero: str) -> str:
    """"Fase 10", "Onda 2"; a palavra Release vira Onda."""
    return f"{ETAPAS.get(palavra, palavra)} {numero}"


def ler_linha(linha: str) -> tuple[str, str] | None:
    """(etapa, lote) da linha fixa do bilhete; ("Fase 10", "43") de "Fase: 10 · Sprint: 43". Outra linha: None."""
    m = _RX_LINHA.match(linha or "")
    return (etapa(m.group(1), m.group(2)), m.group(3)) if m else None


def etapa_gravada(texto) -> str:
    """A etapa como os dados a guardam: "Release 2" → "Onda 2". Outro texto volta igual."""
    m = _RX_ETAPA.match(str(texto or ""))
    return etapa(m.group(1), m.group(2)) if m else texto


def nome_do_lote(titulo: str | None) -> str | None:
    """O nome do lote do título da seção do andamento, com as palavras gravadas: "Fase 10 · Sprint 43" →
    "Fase 10 · Lote 43" (o nome que os leitores comparam). Título noutro formato volta igual."""
    m = _RX_NOME.match(titulo or "")
    return f"{etapa(m.group(1), m.group(2))} · Lote {m.group(3)}" if m else titulo


def secao_do_andamento(texto: str | None) -> tuple[str, str, str] | None:
    """(a seção inteira, o resto da linha do título, o corpo) de "## Itens do lote atual" ou "## Itens da Sprint
    atual" do andamento.md, até o próximo "## " ou o fim. Sem a seção: None."""
    m = _RX_SECAO.search(texto or "")
    return (m.group(0), m.group(1), m.group(2)) if m else None


def etapa_na_tela(texto) -> str:
    """A etapa como a pessoa lê: "Onda 2" (ou "Release 2") → "Release 2"; "Fase 10" fica. Outro texto volta igual."""
    m = _RX_ETAPA.match(str(texto or ""))
    if not m:
        return texto
    return f"Release {m.group(2)}" if ETAPAS.get(m.group(1)) == "Onda" else f"{m.group(1)} {m.group(2)}"


def nome_na_tela(etapa_: object, lote: object) -> str:
    """O nome de um lote na tela, com os nomes do Scrum: ("Fase 10", "43") → "Fase 10 · Sprint 43"; ("Onda 2", "5") →
    "Release 2 · Sprint 5". Sem etapa ou sem número, "?" no lugar. Só o texto: os dados seguem com etapa e lote."""
    return f"{etapa_na_tela(etapa_) if etapa_ else '?'} · Sprint {lote if lote is not None and lote != '' else '?'}"
