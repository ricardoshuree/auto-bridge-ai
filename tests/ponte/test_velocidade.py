"""A velocidade da ponte medida no começo de cada Sprint (tools-bridge/ponte/velocidade.py e o executor).

O mesmo trabalho curto por três caminhos (pela ponte, direto e pelo explorer), a razão ponte sobre direto, o
computador, a hora, a tomada e o plano de energia; até 5 s; razão de 1,5 ou mais vira aviso com o comando que ajusta.
Nos textos e testes que se publicam, o nome do computador é um exemplo."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PONTE = RAIZ / "tools-bridge" / "ponte"
sys.path.insert(0, str(PONTE))
sys.path.insert(0, str(RAIZ / "tools-bridge" / "placar"))

import executor  # noqa: E402
import grupo  # noqa: E402
import placar  # noqa: E402
import ponte  # noqa: E402
import velocidade  # noqa: E402

so_windows = pytest.mark.skipif(sys.platform != "win32", reason="a medida só existe no Windows")
EXEMPLO = "PC-EXEMPLO"


def _medida(razao=1.02, **extra) -> dict:
    return {"medido": True, "ponte_s": round(0.05 * razao, 4), "direto_s": 0.05, "explorer_s": 0.049, "razao": razao,
            "razao_explorer": 0.98, "tempos": {"ponte": [0.05], "direto": [0.05], "explorer": [0.049]}, "total_s": 1.4,
            "computador": EXEMPLO, "hora": "2027-01-01T09:30:00-03:00", "na_tomada": True, "bateria": True,
            "plano_energia": "Equilibrado", **extra}  # fmt: skip


@so_windows
def test_a_medida_de_verdade_tem_os_tres_caminhos_a_razao_e_cabe_no_limite():
    r = velocidade.medir(limite_s=10)
    assert r["medido"] and "motivo" not in r, r
    assert all(r[c] and r[c] > 0 for c in ("ponte_s", "direto_s")), r
    assert 0.2 < r["razao"] < 5, r  # aqui perto de 1 (no outro computador, perto de 7,8)
    assert len(r["tempos"]["ponte"]) == velocidade.RODADAS and r["total_s"] <= 10, r
    assert r["computador"] and r["hora"] and "na_tomada" in r and "plano_energia" in r
    if r["explorer_s"] is None:  # sem área de trabalho: o candidato falha e os outros dois seguem
        assert r["explorer_motivo"], r


@so_windows
def test_passou_do_limite_para_no_meio_com_o_motivo():
    r = velocidade.medir(limite_s=0.001)
    assert r["motivo"] == "a medida passou de 0.001 s e parou no meio", r
    assert r["total_s"] < 3, r


def test_o_explorer_que_falha_nao_para_os_outros(monkeypatch):
    if sys.platform != "win32":
        pytest.skip("a medida só existe no Windows")

    def falha(*a, **k):
        raise grupo.FalhaCim("sem explorer de teste")

    r = velocidade.medir(limite_s=10, rodadas=1, iniciar_explorer=falha)
    assert r["medido"] and r["explorer_s"] is None and r["explorer_motivo"] == "sem explorer de teste", r


def test_fora_do_windows_nao_mede(monkeypatch):
    monkeypatch.setattr(velocidade, "no_windows", lambda: False)
    r = velocidade.medir()
    assert r["medido"] is False and r["motivo"] == "só no Windows" and "hora" in r


def test_o_aviso_e_a_partir_de_1_5_e_traz_o_comando():
    assert not velocidade.precisa_de_aviso(_medida(1.49))
    assert velocidade.precisa_de_aviso(_medida(1.5)) and velocidade.precisa_de_aviso(_medida(7.8))
    assert not velocidade.precisa_de_aviso({"medido": False, "motivo": "x"})
    t = velocidade.texto_aviso(_medida(7.8))
    assert "7,8 vezes mais lenta" in t and "desempenho.ps1 ajustar" in t and "administrador" in t
    assert "razão 1,02" in velocidade.texto(_medida()) and "pelo explorer" in velocidade.texto(_medida())
    assert "não medida (só no Windows)" in velocidade.texto({"medido": False, "motivo": "só no Windows"})


def test_o_executor_grava_a_medida_e_avisa_com_razao_alta(tmp_path, monkeypatch):
    registros = []
    monkeypatch.setattr(ponte, "registrar_evento", lambda pasta, tipo, texto="", **x: registros.append((tipo, texto, x)))
    monkeypatch.setattr(ponte, "atualizar_estado", lambda pasta, **c: registros.append(("estado", "", c)))
    monkeypatch.delenv("PONTE_SDK_FALSO", raising=False)
    executor.medir_velocidade(tmp_path, medir=lambda: _medida(1.02))
    assert [r[0] for r in registros] == ["velocidade", "estado"] and registros[1][2]["velocidade"]["razao"] == 1.02
    registros.clear()
    executor.medir_velocidade(tmp_path, medir=lambda: _medida(7.8))
    assert [r[0] for r in registros] == ["velocidade", "estado", "aviso"]
    assert registros[2][2]["comando"] == velocidade.COMANDO_AJUSTE and "7,8 vezes" in registros[2][1]
    registros.clear()

    def quebra():
        raise RuntimeError("caiu")

    r = executor.medir_velocidade(tmp_path, medir=quebra)
    assert r == {"medido": False, "motivo": "RuntimeError: caiu"} and registros[0][0] == "velocidade"


def test_com_o_cliente_falso_so_mede_quando_pedido(tmp_path, monkeypatch):
    monkeypatch.setenv("PONTE_SDK_FALSO", "1")
    monkeypatch.delenv("PONTE_FALSO_VELOCIDADE", raising=False)
    chamou = []
    assert executor.medir_velocidade(tmp_path, medir=lambda: chamou.append(1) or _medida()) is None and chamou == []
    monkeypatch.setenv("PONTE_FALSO_VELOCIDADE", "1")
    monkeypatch.setattr(ponte, "registrar_evento", lambda *a, **k: None)
    monkeypatch.setattr(ponte, "atualizar_estado", lambda *a, **k: None)
    assert executor.medir_velocidade(tmp_path, medir=_medida)["razao"] == 1.02


def test_o_main_mede_antes_da_vigia_e_do_claude_code():
    exe = (PONTE / "executor.py").read_text(encoding="utf-8")
    corpo = exe.split("def main(argv: list[str]) -> int:", 1)[1]
    assert corpo.index("medir_velocidade(pasta)") < corpo.index("desligar_eficiencia(pasta)") < corpo.index("asyncio.run(")


def test_as_metricas_trazem_o_bloco_e_null_sem_a_medida(tmp_path):
    (tmp_path / "estado.json").write_text(json.dumps({"id": "x", "velocidade": _medida(7.8)}), encoding="utf-8")
    p = placar.montar_placar(tmp_path, tmp_path)
    assert p["velocidade"]["razao"] == 7.8 and p["velocidade"]["computador"] == EXEMPLO
    assert p["velocidade"]["plano_energia"] == "Equilibrado" and p["fonte"]["velocidade"] == placar.FONTE_VELOCIDADE
    (tmp_path / "estado.json").write_text(json.dumps({"id": "x"}), encoding="utf-8")
    p = placar.montar_placar(tmp_path, tmp_path)
    assert p["velocidade"] is None and p["fonte"]["velocidade"] == placar.SEM_VELOCIDADE
