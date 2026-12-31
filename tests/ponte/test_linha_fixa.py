"""A regra única das duas palavras (tools-bridge/ponte/linha_fixa.py): a linha fixa do bilhete com Lote ou Sprint,
Fase, Onda ou Release, e a seção de itens do andamento.md com "lote" ou "Sprint". O valor lido é o mesmo,
qualquer que seja a palavra; citar "Sprint:" no meio de uma frase não é linha fixa. Os leitores em Python usam
esta regra, sem expressão própria."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from conftest import PASTA_PONTE

import executor
import linha_fixa
import ponte

TOOLS = PASTA_PONTE.parent


@pytest.mark.parametrize(("linha", "esperado"), [
    ("Fase: 10 · Lote: 43", ("Fase 10", "43")),
    ("Onda: 2 · Lote: 14.1", ("Onda 2", "14.1")),
    ("Fase: 10 · Sprint: 43", ("Fase 10", "43")),
    ("Release: 2 · Sprint: 14.1", ("Onda 2", "14.1")),
    ("Onda: 2 · Sprint: 7", ("Onda 2", "7")),
    ("Release: 2 · Lote: 7", ("Onda 2", "7")),
    ("  Fase: 1 · Sprint: 2 · completo", ("Fase 1", "2")),
])  # fmt: skip
def test_as_quatro_formas_e_as_misturas_dao_o_mesmo_valor(linha, esperado):
    assert linha_fixa.ler_linha(linha) == esperado


@pytest.mark.parametrize("linha", [
    "O próximo bilhete vai citar Sprint: 44 no meio de uma frase.",
    "Sprint: 44",
    "Lote: 16 · Janela",
    "Etapa: 2 · Sprint: 1",
    "fase: 2 · sprint: 1",
    "Fase: 2 Sprint: 1",
    "",
])  # fmt: skip
def test_o_que_nao_e_linha_fixa(linha):
    assert linha_fixa.ler_linha(linha) is None


def test_a_etapa_gravada_e_o_nome_do_lote():
    assert linha_fixa.etapa_gravada("Release 3") == "Onda 3"
    assert linha_fixa.etapa_gravada("Fase 10") == "Fase 10"
    assert linha_fixa.etapa_gravada("?") == "?"
    assert linha_fixa.nome_do_lote("Fase 10 · Sprint 43") == "Fase 10 · Lote 43"
    assert linha_fixa.nome_do_lote("Release 2 · Sprint 5") == "Onda 2 · Lote 5"
    assert linha_fixa.nome_do_lote("Fase 10 · Lote 43") == "Fase 10 · Lote 43"
    assert linha_fixa.nome_do_lote("14.1") == "14.1"


@pytest.mark.parametrize("cabeca", ["## Itens do lote atual (Fase 1 · Lote 2)", "## Itens da Sprint atual (Fase 1 · Sprint 2)"])
def test_a_secao_do_andamento_com_as_duas_palavras(cabeca):
    texto = f"# Andamento\n\n## Bilhetes\n\nx\n\n{cabeca}\n\n- [x] 1/2 · Um\n- [ ] 2/2 · Dois\n\n## Depois\n\nfora\n"
    inteira, titulo, corpo = linha_fixa.secao_do_andamento(texto)
    assert inteira.startswith(cabeca) and "fora" not in inteira
    assert linha_fixa.nome_do_lote(titulo.strip().strip("()")) == "Fase 1 · Lote 2"
    assert "- [ ] 2/2 · Dois" in corpo
    assert linha_fixa.secao_do_andamento("# Andamento\n\n## Itens da sprint atual\n") is None


# ── os leitores da ponte ──────────────────────────────────────────────────────


@pytest.mark.parametrize(("linha", "esperado"), [
    ("Fase: 10 · Sprint: 43", {"etapa": "Fase 10", "lote": "43"}),
    ("Release: 1 · Sprint: 3", {"etapa": "Onda 1", "lote": "3"}),
    ("Fase: 10 · Lote: 42", {"etapa": "Fase 10", "lote": "42"}),
])  # fmt: skip
def test_etapa_e_lote_do_bilhete_com_sprint(linha, esperado):
    assert ponte.etapa_e_lote(f"🟪 BILHETE · Claude do chat → Claude Code\n{linha}\nCard: TASK-1\n") == esperado
    citado = f"🟪 BILHETE · Claude do chat → Claude Code\nUm texto que cita {linha} no meio.\n"
    assert ponte.etapa_e_lote(citado) == {"etapa": "?", "lote": "?"}


@pytest.mark.parametrize(("bilhete", "parcial"), [
    ("🟪 BILHETE · Claude Code → Claude do chat\nRelease: 1 · Sprint: 2 · parcial: esperando\n", True),
    ("🟪 BILHETE · Claude Code → Claude do chat\nSprint: 2 · parcial\n", True),
    ("🟪 BILHETE · Claude Code → Claude do chat\nFase: 1 · Sprint: 2 · completo\nO bilhete parcial foi aprovado.\n", False),
])  # fmt: skip
def test_parcial_na_linha_com_sprint(bilhete, parcial):
    assert executor.bilhete_parcial(bilhete) is parcial


@pytest.mark.parametrize(("bilhete", "parcial"), [
    ("🟪 BILHETE · Claude Code → Claude do chat\nFase: 10 · Sprint: 45\n\nSprint 45 parcial: esperando a rodada real\n", True),
    ("🟪 BILHETE · Claude Code → Claude do chat\nFase: 10 · Lote: 45\n\nlote 45 parcial: esperando a decisão\n", True),
    ("🟪 BILHETE · Claude Code → Claude do chat\nFase: 10 · Sprint: 45\nLote 45 parcial: parado pelo operador no fim da tarefa 2\n", True),
    ("🟪 BILHETE · Claude Code → Claude do chat\nFase: 10 · Sprint: 45\n\nA Sprint 44 parcial foi aprovada.\n", False),
    ("🟪 BILHETE · Claude Code → Claude do chat\nFase: 10 · Sprint: 45\n\nSprint 44 parcial foi aprovada.\n", False),
    ("🟪 BILHETE · Claude Code → Claude do chat\nFase: 10 · Sprint: 45\n\nSprint 45 parcial : esperando\n", True),
    ("🟪 BILHETE · Claude Code → Claude do chat\nFase: 10 · Sprint: 45\n\nRecebi.\n\nSTATUS POR ITEM\n| 1/2 | DONE |\n"
     "Sprint 44 parcial: citada só no meio do texto\n", False),
])  # fmt: skip
def test_parcial_na_linha_sprint_n_parcial_ou_lote_n_parcial(bilhete, parcial):
    """O formato que a ponte pede ao Claude Code ("Sprint N parcial: …"; antes, "lote N parcial: …") conta também
    numa linha própria, logo abaixo da linha fixa; citado no meio do texto, não."""
    assert executor.bilhete_parcial(bilhete) is parcial


def test_itens_do_andamento_com_a_secao_da_sprint(tmp_path, monkeypatch):
    notas = tmp_path / "bridge-notes"
    notas.mkdir()
    (notas / "andamento.md").write_text(
        "# Andamento\n\n## Itens da Sprint atual (Fase 10 · Sprint 44)\n\n- [x] 1/2 · Um\n- [ ] 2/2 · Dois\n", encoding="utf-8"
    )
    monkeypatch.setattr(ponte, "_notas", lambda raiz=None: notas)
    assert ponte.itens_do_andamento().startswith("## Itens da Sprint atual")
    assert ponte.itens_marcados() == {"ultimo_feito": "1/2 · Um", "primeiro_pendente": "2/2 · Dois"}


# ── uma regra só, num lugar só ─────────────────────────────────────────────────

LEITORES = ("ponte/ponte.py", "ponte/executor.py", "checagens/molde.py", "checagens/cruzada.py",
            "observa/ao_vivo.py", "observa/observa.py", "ponte/fila.py")  # fmt: skip


@pytest.mark.parametrize("arquivo", LEITORES)
def test_nenhum_leitor_tem_expressao_propria_das_palavras(arquivo):
    """A expressão da linha fixa e a da seção do andamento só existem no linha_fixa.py."""
    texto = (TOOLS / arquivo).read_text(encoding="utf-8")
    assert not re.search(r"re\.(compile|match|search)\(r?[\"'][^\"']*Lote:", texto), arquivo
    assert not re.search(r"re\.(compile|match|search)\(r?[\"'][^\"']*Itens do lote atual", texto), arquivo


# As duas cópias fora do Python (o acompanhar.ps1 e o observa.html) não podem importar a regra: escrevem as
# palavras à mão. Este teste falha se uma delas se separar da lista do linha_fixa.py.
def _alternativas(trecho: str) -> set[str]:
    return set(trecho.split("|"))


def test_a_copia_do_acompanhar_tem_as_palavras_da_regra():
    texto = (TOOLS / "ponte/acompanhar.ps1").read_text(encoding="utf-8")
    m = re.search(r"\^## Itens d\(([^)]*)\) atual", texto)
    assert m, "a seção do andamento sumiu do acompanhar.ps1"
    secoes = {a.split(" ", 1)[1] for a in _alternativas(m.group(1))}  # "o lote" → "lote", "a Sprint" → "Sprint"
    assert {s.lower() for s in secoes} == {p.lower() for p in linha_fixa.LOTES}


def test_a_copia_do_observa_tem_as_palavras_da_regra():
    texto = (TOOLS / "observa/observa.html").read_text(encoding="utf-8")
    m = re.search(r"/\^\(([^)]*)\) \\d\+ · \(([^)]*)\) \\d\+ · /", texto)
    assert m, "o prefixo do commit sumiu do observa.html"
    assert _alternativas(m.group(1)) == set(linha_fixa.ETAPAS)
    assert _alternativas(m.group(2)) == set(linha_fixa.LOTES)


def test_o_arquivo_novo_esta_no_mapa_do_ajuda():
    ajuda = (Path(TOOLS).parent / "ajuda.py").read_text(encoding="utf-8")
    assert '"tools-bridge/ponte/linha_fixa.py"' in ajuda


def test_a_fila_descreve_o_bilhete_com_sprint():
    import fila

    texto = ("🟪 BILHETE · Claude do chat → Claude Code\nRelease: 2 · Sprint: 5\nCard: TASK-1\n"
             "Branch: task-1-um-tema-qualquer (sai de main)\n\nAssunto: o quinto.\n\nFIM DO BILHETE\n")  # fmt: skip
    d = fila.descrever_bilhete(texto)
    assert (d["etapa"], d["lote"], d["assunto"], d["card"]) == ("Onda 2", "5", "o quinto.", "TASK-1")
