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
    """Os bilhetes da amostra não têm a linha Card: o aviso dela fica de fora nas conferências do resto
    do molde."""
    return [a for a in achados if not (a.tipo == molde.AVISO and "Card:" in a.texto)]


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
    assert bloco[2].startswith("<Fase: F | Onda: N> · Lote:")
    assert any(t.startswith("Assunto:") for t in bloco[3:6])
    nomes = [n for n, _ in molde.secoes(molde.Bilhete(tuple(bloco[1:]), 1))]
    assert nomes == list(molde.SECOES)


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
