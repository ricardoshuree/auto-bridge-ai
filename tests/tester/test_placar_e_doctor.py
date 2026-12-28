"""O tester no placar (bloco tester) e no doctor (a linha da configuração em vigor e as cópias que sobraram).
Pastas temporárias e repositório git temporário; nada toca no bridge-notes real."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "ponte"))
sys.path.insert(0, str(RAIZ / "tools-bridge" / "placar"))
sys.path.insert(0, str(RAIZ / "tools-bridge" / "tester"))

import configuracao  # noqa: E402
import diagnostico  # noqa: E402
import placar  # noqa: E402


def _git(raiz: Path, *args: str) -> str:
    amb = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}  # fmt: skip
    return subprocess.run(["git", *args], cwd=raiz, env=amb, capture_output=True, text=True, check=True).stdout.strip()


def _h(hms: str) -> str:
    return f"2027-01-05T{hms}-03:00"


# ── placar ──────────────────────────────────────────────────────────────────


def test_placar_com_o_bloco_do_tester(tmp_path):
    pasta = tmp_path / "20270105-140000-000001"
    pasta.mkdir()
    estado = {"tester": {"ligado": True, "partes": 2, "partes_juntas": 2}, "tester_veredicto": "passou",
              "tester_espera_fim_s": 12.5, "tester_fechamento": "o último commit de código (b) passou"}  # fmt: skip
    tj = {"situacao": "passou", "commits": [
        {"commit": "a", "veredicto": "falhou", "partes": [
            {"estado": "falhou", "inicio": _h("14:00:00"), "fim": _h("14:01:00")},
            {"estado": "passou", "inicio": _h("14:00:00"), "fim": _h("14:00:40")}]},
        {"commit": "x", "veredicto": None, "partes": [{"estado": "movida", "inicio": None}, {"estado": "movida", "inicio": None}]},
        {"commit": "b", "veredicto": "passou", "partes": [
            {"estado": "passou", "inicio": _h("14:05:00"), "fim": _h("14:06:30")},
            {"estado": "passou", "inicio": _h("14:05:00"), "fim": _h("14:06:00")}]}]}  # fmt: skip
    (pasta / "tester.json").write_text(json.dumps(tj), encoding="utf-8")
    (pasta / "tester_esperas.jsonl").write_text('{"segundos": 30.0}\n{"segundos": 4.5}\nlinha ruim\n', encoding="utf-8")
    b, fonte = placar.bloco_do_tester(pasta, estado)
    assert b == {"ligado": True, "situacao": "passou", "commits_testados": 2, "partes": 2, "partes_juntas": 2,
                 "tempo_s": 390.0, "partes_que_falharam": 1, "veredicto": "passou", "espera_desenvolvedor_s": 34.5,
                 "espera_fechamento_s": 12.5, "fechamento": "o último commit de código (b) passou"}  # fmt: skip
    assert fonte == placar.FONTE_TESTER


def test_placar_sem_tester_null_com_o_motivo(tmp_path):
    b, fonte = placar.bloco_do_tester(tmp_path, {})
    assert b is None and fonte == placar.SEM_TESTER
    b, _ = placar.bloco_do_tester(tmp_path, {"tester": {"ligado": False}})
    assert b is None


def test_montar_placar_leva_o_bloco_e_a_fonte(tmp_path):
    raiz = tmp_path / "r"
    raiz.mkdir()
    _git(raiz, "init", "-q")
    pasta = tmp_path / "20270105-140000-000002"
    pasta.mkdir()
    (pasta / "estado.json").write_text(json.dumps({"estado": "terminado"}), encoding="utf-8")
    p = placar.montar_placar(pasta, raiz)
    assert p["tester"] is None and p["fonte"]["tester"] == placar.SEM_TESTER


# ── doctor ──────────────────────────────────────────────────────────────────


@pytest.fixture()
def ab(tmp_path):
    raiz = tmp_path / "ab"
    (raiz / "bridge-notes" / "execucoes").mkdir(parents=True)
    (raiz / "x.txt").write_text("x", encoding="utf-8")
    _git(raiz, "init", "-q")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", "c")

    def cfg(extra: str = "") -> configuracao.Configuracao:
        arq = raiz / "bridge.yaml"
        arq.write_text('projeto:\n  nome: "t"\n  pasta: "."\nmcp:\n  servidor: "s"\n  prefixo_tools: "p_"\n' + extra, encoding="utf-8")
        return configuracao.carregar(arq)

    cfg.raiz = raiz
    return cfg


def _linhas(confs) -> list[str]:
    return [x for c in confs for x in c.linhas()]


def test_doctor_tester_ausente_false_e_true(ab):
    l = _linhas(diagnostico.conferir_tester(ab()))
    assert len(l) == 1 and l[0].startswith("✅") and "tester desligado (campo tester ausente" in l[0] and "tester: true" in l[0]
    l = _linhas(diagnostico.conferir_tester(ab("tester: false\n")))
    assert l == ["✅ bridge.yaml: tester desligado (false): o desenvolvedor roda os testes, como antes"]
    l = _linhas(diagnostico.conferir_tester(ab("tester: true\nexecucao:\n  partes_testes: ['pytest a', 'pytest b']\n  partes_juntas: 2\n")))
    assert l == ["✅ bridge.yaml: tester ligado (true): 2 partes (pytest a; pytest b), 2 juntas, preparo nenhum, "
                 "tempo limite de 590 s por parte"]  # fmt: skip


def test_doctor_tester_invalido_e_sem_comando(ab):
    l = _linhas(diagnostico.conferir_tester(ab("tester: talvez\n")))
    assert l[0].startswith("⚠️ bridge.yaml: tester inválido") and l[1].startswith("   → corrija")
    l = _linhas(diagnostico.conferir_tester(ab("tester: true\n")))
    assert l[0].startswith("⚠️") and "não tem comando de testes" in l[0] and "nada será testado" in l[0]
    l = _linhas(diagnostico.conferir_tester(ab("tester: true\nexecucao:\n  comando_testes: 'pytest'\n  partes_juntas: zero\n")))
    assert l[0].startswith("✅") and any(x.startswith("⚠️") and "partes_juntas inválido" in x for x in l)


def test_doctor_acusa_a_copia_que_sobrou_e_nao_tira(ab, tmp_path):
    cfg = ab("tester: true\nexecucao:\n  comando_testes: 'pytest'\n")
    (cfg.execucoes / "20270101-000000-000009").mkdir()
    sobra = tmp_path / "ab-tester-20270101-000000-000009-1"
    _git(ab.raiz, "worktree", "add", "--detach", str(sobra), "HEAD")
    l = _linhas(diagnostico.conferir_tester(cfg))
    assert any(x.startswith("⚠️ cópia do tester que sobrou da execução 20270101-000000-000009") for x in l)
    assert any("git worktree remove --force" in x and sobra.name in x for x in l)
    assert sobra.exists()  # o doctor só lê
    _git(ab.raiz, "worktree", "remove", "--force", str(sobra))
