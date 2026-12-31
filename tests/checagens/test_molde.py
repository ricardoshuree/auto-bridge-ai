"""Checagem do molde do bilhete (tools-bridge/checagens/molde.py): os três bilhetes do chat da amostra
(inventados, no formato real da ponte) passam; bilhetes quebrados dão achados com a linha. Só lê."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "checagens"))

import molde  # noqa: E402

AMOSTRA = Path(__file__).resolve().parent / "dados" / "ponte_amostra.md"


def _sem_card(achados):
    """Os bilhetes da amostra não têm as linhas Card e Branch: os avisos delas ficam de fora nas
    conferências do resto do molde."""
    return [a for a in achados if not (a.tipo == molde.AVISO and ("Card:" in a.texto or "Branch:" in a.texto))]


def _texto() -> str:
    return AMOSTRA.read_text(encoding="utf-8")


def _do_chat(etapa: str, lote: str) -> molde.Bilhete:
    for b in molde.bilhetes(_texto()):
        el = b.etapa_lote()
        if b.ida and el and el[:2] == (etapa, lote):
            return b
    raise AssertionError(f"amostra sem o bilhete do chat {etapa} lote {lote}")


def _sem(b: molde.Bilhete, inicio: str, ate: str | None) -> str:
    """O texto do bilhete sem as linhas da que começa com `inicio` até antes da que começa com
    `ate` (None: até o fim)."""
    linhas = list(b.linhas)
    i = next(k for k, t in enumerate(linhas) if t.startswith(inicio))
    j = next(k for k, t in enumerate(linhas) if k > i and t.startswith(ate)) if ate else len(linhas)
    return "\n".join(linhas[:i] + linhas[j:]) + "\n"


@pytest.mark.parametrize(("etapa", "lote"), [("Fase 21", "3"), ("Fase 22", "1"), ("Fase 22", "2")])
def test_bilhetes_da_amostra_passam(etapa, lote):
    assert _sem_card(molde.conferir(_do_chat(etapa, lote))) == []


def test_ultimo_do_chat_e_o_do_lote_2_com_a_linha_do_arquivo():
    b, achados = molde.conferir_texto(_texto())
    assert b.etapa_lote()[:2] == ("Fase 22", "2")
    assert _texto().replace("\r\n", "\n").split("\n")[b.inicio - 1] == molde.CABECALHO_IDA
    assert _sem_card(achados) == []


def test_bilhete_cortado_sem_fim():
    b = _do_chat("Fase 22", "2")
    _, achados = molde.conferir_texto(_sem(b, "REGRA DE PARADA", None))
    textos = [str(a) for a in achados]
    assert any(a.tipo == molde.FALTA and "FIM DO BILHETE" in a.texto for a in achados), textos
    assert any("seção REGRA DE PARADA" in a.texto for a in achados), textos
    assert any("seção BILHETE DE VOLTA" in a.texto for a in achados), textos


def test_bilhete_sem_checagem_cruzada():
    b = _do_chat("Fase 22", "1")
    _, achados = molde.conferir_texto(_sem(b, "CHECAGEM CRUZADA", "REGRAS DO LOTE"))
    achados = _sem_card(achados)
    assert [(a.tipo, a.texto) for a in achados] == [(molde.FALTA, "seção CHECAGEM CRUZADA")]
    assert achados[0].linha is not None


def test_cabecalho_antigo_do_modelo_e_fora_do_molde():
    b = _do_chat("Fase 22", "2")
    texto = "\n".join(["🟪 Bilhete · Fase 22 · Lote 2 · conferências", *b.linhas[1:]])
    _, achados = molde.conferir_texto(texto)
    assert [(a.tipo, a.linha) for a in achados] == [(molde.FORA, 1)]


def test_arquivo_sem_cabecalho_e_sem_fase():
    _, achados = molde.conferir_texto("LEITURA\n- x\n")
    tipos = {(a.tipo, a.texto.split(" ")[0]) for a in achados}
    assert (molde.FALTA, "cabeçalho") in tipos
    assert any("Fase: F" in a.texto for a in achados)


def test_m_do_padrao_diferente_do_numero_de_itens():
    b = _do_chat("Fase 22", "2")
    texto = "\n".join(b.linhas).replace("item k/8", "item k/7")
    _, achados = molde.conferir_texto(texto)
    achados = _sem_card(achados)
    assert len(achados) == 1
    assert achados[0].tipo == molde.FORA and "M=7" in achados[0].texto and "8 itens" in achados[0].texto


def test_item_fora_da_sequencia():
    b = _do_chat("Fase 22", "2")
    texto = "\n".join(b.linhas).replace("\n3. app", "\n4. app", 1)
    _, achados = molde.conferir_texto(texto)
    assert any(a.tipo == molde.FORA and "item 4" in a.texto for a in achados)


def test_secao_a_mais_repetida_e_texto_depois_do_fim():
    b = _do_chat("Fase 22", "2")
    linhas = list(b.linhas)
    i = linhas.index("TETO DE CUSTO")
    linhas[i:i] = ["EXTRA", "- algo", "", "LEITURA", "- de novo", ""]
    linhas += ["depois do fim"]
    _, achados = molde.conferir_texto("\n".join(linhas))
    textos = [(a.tipo, a.texto) for a in achados]
    assert (molde.SOBRA, "seção EXTRA fora do molde") in textos
    assert any(t == molde.SOBRA and "LEITURA repetida" in x for t, x in textos)
    assert any(t == molde.SOBRA and "depois de" in x for t, x in textos)


def test_secoes_fora_da_ordem():
    b = _do_chat("Fase 22", "1")
    linhas = list(b.linhas)
    i, j = linhas.index("TETO DE CUSTO"), linhas.index("CHECAGEM CRUZADA")
    bloco = linhas[i:j]
    del linhas[i:j]
    k = linhas.index("REGRA DE PARADA")
    linhas[k:k] = bloco
    _, achados = molde.conferir_texto("\n".join(linhas))
    assert [a.tipo for a in _sem_card(achados)] == [molde.FORA]


def test_modelo_do_bilhete_usa_o_cabecalho_da_ponte():
    modelo = (RAIZ / "knowledge-bridge" / "modelos" / "bilhete.md").read_text(encoding="utf-8")
    bloco = modelo.split("```markdown", 1)[1].replace("\r\n", "\n").split("\n")
    assert bloco[1] == molde.CABECALHO_IDA
    assert bloco[2].startswith("<Fase: F | Release: N> · Sprint:")
    assert any(t.startswith("Assunto:") for t in bloco[3:7])  # Card e Branch vêm antes
    assert bloco[3].startswith("Card:") and bloco[4].startswith("Branch:") and "(sai de " in bloco[4]
    nomes = [n for n, _ in molde.secoes(molde.Bilhete(tuple(bloco[1:]), 1))]
    assert nomes == list(molde.SECOES)


def test_modelo_do_bilhete_preenchido_passa_no_molde_sem_achado():
    """O modelo com os nomes novos (Fase: F · Sprint: S, REGRAS DA SPRINT, a mensagem de commit com Sprint), com cada
    <campo> trocado por um valor e a tarefa <k> repetida para 2 tarefas, passa no molde sem nenhum achado."""
    modelo = (RAIZ / "knowledge-bridge" / "modelos" / "bilhete.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    bloco = modelo.split("```markdown\n", 1)[1].split("\n```", 1)[0]
    assert "REGRAS DA SPRINT" in bloco and "· Sprint <S> · item k/M:" in bloco
    linhas = bloco.split("\n")
    i = next(n for n, x in enumerate(linhas) if x.startswith("<k>. "))
    j = linhas.index("ONDE PODE QUEBRAR")
    tarefa = [x for x in linhas[i:j] if x.strip()]
    linhas[i:j] = [x.replace("<k>.", "2.", 1) for x in tarefa] + [""]
    texto = "\n".join(linhas)
    for a, b in (("<Fase: F | Release: N> · Sprint: <S>", "Fase: 3 · Sprint: 2"), ("<TASK-N[, TASK-M]>", "TASK-7"),
                 ("<task-N-tema> (sai de <branch de partida>)", "task-7-nomes-novos (sai de main)"),
                 ("<Fase F ou Release N> · Sprint <S> · item k/M", "Fase 3 · Sprint 2 · item k/2"),
                 ("| <R-N> | <k> |", "| R-1 | 1 |\n| R-2 | 2 |"), ("<M>", "2")):
        assert a in texto, a
        texto = texto.replace(a, b)
    _, achados = molde.conferir_texto(texto)
    assert achados == [], [str(a) for a in achados]


def test_linha_de_comando_so_le(tmp_path, capsys):
    arq = tmp_path / "ponte.md"
    arq.write_bytes(AMOSTRA.read_bytes())
    antes = hashlib.sha256(arq.read_bytes()).hexdigest()
    assert molde.main(["--arquivo", str(arq)]) == 0  # só o aviso da linha Card: saída 0
    assert "AVISO  linha" in capsys.readouterr().out
    cortado = tmp_path / "cortado.md"
    cortado.write_text(_sem(_do_chat("Fase 22", "2"), "FIM DO BILHETE", None), encoding="utf-8")
    assert molde.main(["--arquivo", str(cortado)]) == 1
    assert "FIM DO BILHETE" in capsys.readouterr().out
    assert molde.main(["--arquivo", str(tmp_path / "nao-existe.md")]) == 2
    assert hashlib.sha256(arq.read_bytes()).hexdigest() == antes


def test_linhas_dentro_de_bloco_de_codigo_nao_sao_secao():
    """Uma saída colada num bloco de código (```) não vira seção: "OK    nenhum achado" não é a
    seção OK, e um título do molde dentro do bloco não conta como a seção."""
    b = _do_chat("Fase 22", "2")
    linhas = list(b.linhas)
    i = linhas.index("TETO DE CUSTO")
    linhas[i:i] = ["```", "OK    nenhum achado", "LEITURA", "ACHADO linha 3 · falta: x", "```", ""]
    _, achados = molde.conferir_texto("\n".join(linhas))
    assert _sem_card(achados) == [], [str(a) for a in achados]
    sem_secao = _sem(b, "REGRA DE PARADA", "BILHETE DE VOLTA").split("\n")
    k = next(i for i, x in enumerate(sem_secao) if x.startswith("BILHETE DE VOLTA"))
    sem_secao[k:k] = ["```", "REGRA DE PARADA", "```", ""]
    textos = [a.texto for a in molde.conferir_texto("\n".join(sem_secao))[1]]
    assert "seção REGRA DE PARADA" in textos


# ── A linha Branch (um branch por card) ──────────────────────────────────────


def _com_branch(branch: str | None, card: str | None = "Card: TASK-26", item_extra: str = "") -> molde.Bilhete:
    """O bilhete da Fase 22 · Lote 1 da amostra com as linhas Card e Branch pedidas (None: sem a linha)
    logo abaixo da linha Fase/Lote e, se pedido, um texto a mais no título do item 1."""
    linhas = list(_do_chat("Fase 22", "1").linhas)
    linhas[2:2] = [x for x in (card, branch) if x is not None]
    if item_extra:
        i = next(k for k, t in enumerate(linhas) if t.startswith("1. "))
        linhas[i] += item_extra
    return molde.bilhete_do_texto("\n".join(linhas) + "\n")


def test_sem_a_linha_branch_e_aviso_que_nao_impede(tmp_path, capsys):
    """Falhava antes: o bilhete com Card e sem Branch passava sem nenhum aviso."""
    b = _com_branch(None)
    achados = molde.conferir(b)
    assert [a.tipo for a in achados] == [molde.AVISO], [str(a) for a in achados]
    assert "Branch: task-N-tema (sai de <branch>)" in achados[0].texto and achados[0].linha is not None
    arq = tmp_path / "b.md"
    arq.write_text("\n".join(b.linhas) + "\n", encoding="utf-8")
    assert molde.main(["--arquivo", str(arq)]) == 0  # só aviso: saída 0
    assert "AVISO  linha" in capsys.readouterr().out


@pytest.mark.parametrize("linha", [
    "Branch: task-26-olho-animado (sai de main)",
    "Branch: task-26-olho-na-aba-animado (sai de master).",
    "  Branch:   task-26-olho-animado   (sai de trabalho/cupom)  ",
    "Branch: task-26-olho-v2 (sai de develop)",
])  # fmt: skip
def test_linha_branch_certa_sem_achado(linha):
    b = _com_branch(linha)
    assert molde.branch_do_cabecalho(b)[1] == 3
    assert molde.conferir(b) == [], [str(a) for a in molde.conferir(b)]


def test_numero_de_outro_card_e_fora_do_molde():
    achados = molde.conferir(_com_branch("Branch: task-25-olho-animado (sai de main)"))
    assert [a.tipo for a in achados] == [molde.FORA]
    assert "task-25-olho-animado não é de um Item do Backlog citado (TASK-26)" in achados[0].texto and achados[0].linha


def test_numero_de_um_card_citado_num_item_vale():
    b = _com_branch("Branch: task-9-tela-de-login (sai de main)", "Card: TASK-7", " · card: TASK-9")
    assert molde.conferir(b) == [], [str(a) for a in molde.conferir(b)]


@pytest.mark.parametrize("nome", [
    "task-26-olho-animação",   # acento
    "task-26 olho animado",    # espaço
    "Task-26-Olho-Animado",    # maiúsculas
    "task-26-olho",            # uma palavra só
    "task-26-a-b-c-d-e",       # cinco palavras
    "task-olho-animado",       # sem o número
    "task-26-olho_animado",    # sublinhado
])  # fmt: skip
def test_nome_fora_do_formato_e_um_achado(nome):
    achados = molde.conferir(_com_branch(f"Branch: {nome} (sai de main)"))
    assert [a.tipo for a in achados] == [molde.FORA], [str(a) for a in achados]
    assert f'o nome "{nome}" não segue task-N-tema' in achados[0].texto


@pytest.mark.parametrize("linha", [
    "Branch: task-26-olho-animado",
    "Branch: task-26-olho-animado (de main)",
    "Branch: task-26-olho-animado (sai de minha main)",
    "Branch: task-26-olho-animado (sai de )",
])  # fmt: skip
def test_sem_o_sai_de_e_um_achado(linha):
    achados = molde.conferir(_com_branch(linha))
    assert [a.tipo for a in achados] == [molde.FORA], [str(a) for a in achados]
    assert 'sem "(sai de <branch>)"' in achados[0].texto


def test_linha_branch_vazia_da_os_dois_achados():
    achados = molde.conferir(_com_branch("Branch:"))
    assert sorted(a.texto.split(":")[0] for a in achados) == ["linha Branch", "linha Branch sem \"(sai de <branch>)\""]


def test_bilhete_antigo_sem_card_nem_branch_so_avisa(tmp_path):
    b = _com_branch(None, None)
    achados = molde.conferir(b)
    assert [a.tipo for a in achados] == [molde.AVISO, molde.AVISO]
    assert any("Card: TASK-N" in a.texto for a in achados) and any("Branch: task-N" in a.texto for a in achados)
    arq = tmp_path / "b.md"
    arq.write_text("\n".join(b.linhas) + "\n", encoding="utf-8")
    assert molde.main(["--arquivo", str(arq)]) == 0


def test_branch_sem_card_citado_nao_confere_o_numero():
    achados = molde.conferir(_com_branch("Branch: task-26-olho-animado (sai de main)", None))
    assert [(a.tipo, "Card: TASK-N" in a.texto) for a in achados] == [(molde.AVISO, True)]


def test_linha_branch_dentro_de_uma_secao_nao_vale_como_cabecalho():
    b = _com_branch(None)
    linhas = list(b.linhas)
    k = linhas.index("TETO DE CUSTO")
    linhas.insert(k + 1, "Branch: task-26-olho-animado (sai de main)")
    b2 = molde.bilhete_do_texto("\n".join(linhas))
    assert molde.branch_do_cabecalho(b2) is None
    assert [a.tipo for a in molde.conferir(b2)] == [molde.AVISO]


def test_bilhete_de_volta_nao_e_conferido_pela_linha_branch():
    volta = "\n".join([molde.CABECALHO_VOLTA, "Fase: 22 · Lote: 1 · completo", "", "texto", "", molde.FIM])
    assert not [a for a in molde.conferir(molde.Bilhete(tuple(volta.split("\n")), 1)) if "Branch" in a.texto]


def test_regras_da_sprint_vale_como_regras_do_lote():
    """O título da seção com o nome da tela (REGRAS DA SPRINT) passa como REGRAS DO LOTE; o bilhete
    antigo, com REGRAS DO LOTE, segue passando."""
    b = _do_chat("Fase 22", "2")
    assert "REGRAS DO LOTE" in b.linhas and _sem_card(molde.conferir(b)) == []
    linhas = ["REGRAS DA SPRINT" if t == "REGRAS DO LOTE" else t for t in b.linhas]
    _, achados = molde.conferir_texto("\n".join(linhas))
    assert _sem_card(achados) == []


def test_os_dois_nomes_da_secao_juntos_sao_a_mesma_secao_repetida():
    b = _do_chat("Fase 22", "2")
    linhas = list(b.linhas)
    k = linhas.index("REGRA DE PARADA")
    linhas[k:k] = ["REGRAS DA SPRINT", "- de novo", ""]
    _, achados = molde.conferir_texto("\n".join(linhas))
    assert [(a.tipo, "REGRAS DO LOTE repetida" in a.texto) for a in _sem_card(achados)] == [(molde.SOBRA, True)]
