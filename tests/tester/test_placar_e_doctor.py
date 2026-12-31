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


# ── doctor: os testes que nenhuma parte cobre ───────────────────────────────


def _testes(raiz: Path, *rels: str) -> None:
    for rel in rels:
        (raiz / rel).parent.mkdir(parents=True, exist_ok=True)
        (raiz / rel).write_text("def test_x():\n    pass\n", encoding="utf-8")


def _partes(*cmds: str) -> str:
    return "tester: true\nexecucao:\n  partes_testes:\n" + "".join(f"    - '{c}'\n" for c in cmds)


def _esquecidos(linhas: list[str]) -> list[str]:
    return [x for x in linhas if "não está em nenhuma parte" in x]


def test_doctor_avisa_o_arquivo_novo_fora_das_partes(ab):
    _testes(ab.raiz, "tests/a/test_um.py", "tests/b/test_novo.py", "tests/c/test_tres.py", "tests/c/test_quatro.py")
    l = _linhas(diagnostico.conferir_tester(ab(_partes("pytest tests/a -q", "pytest tests\\c\\test_tres.py -k x"))))
    assert l[0].startswith("✅ bridge.yaml: tester ligado")
    assert _esquecidos(l) == [
        "⚠️ tester: tests\\b\\test_novo.py não está em nenhuma parte (execucao.partes_testes): o tester não roda este arquivo de teste",
        "⚠️ tester: tests\\c\\test_quatro.py não está em nenhuma parte (execucao.partes_testes): o tester não roda este arquivo de teste",
    ]  # fmt: skip
    i = l.index(_esquecidos(l)[0])
    assert l[i + 1] == ("   → acrescente o arquivo (ou a pasta dele) a uma parte de execucao.partes_testes no bridge.yaml, "
                        "ou uma parte nova com ele: vale na Sprint seguinte")  # fmt: skip


def test_doctor_pasta_inteira_coberta_nao_avisa(ab):
    _testes(ab.raiz, "tests/a/test_um.py", "tests/a/sub/fundo/test_fundo.py", "tests/b/test_dois.py")
    assert _esquecidos(_linhas(diagnostico.conferir_tester(ab(_partes("pytest tests/a", "pytest tests/b/test_dois.py::test_x"))))) == []


def test_doctor_sem_partes_nao_avisa(ab):
    _testes(ab.raiz, "tests/a/test_um.py", "tests/b/test_dois.py")
    assert _esquecidos(_linhas(diagnostico.conferir_tester(ab("tester: true\nexecucao:\n  comando_testes: 'pytest tests/a'\n")))) == []
    assert _esquecidos(_linhas(diagnostico.conferir_tester(ab("tester: false\nexecucao:\n  partes_testes: ['pytest tests/a', 'pytest tests/c']\n")))) == []


def test_doctor_parte_sem_caminho_de_teste_nao_avisa(ab):
    """npm test ou pytest sozinho podem rodar qualquer arquivo: na dúvida, não avisar."""
    _testes(ab.raiz, "tests/a/test_um.py", "tests/b/test_dois.py", "tests/c/test_tres.py")
    for partes in (["npm test"], ["npm test", "pytest tests/a"], ["pytest", "pytest tests/a", "pytest tests/c"]):
        assert _esquecidos(_linhas(diagnostico.conferir_tester(ab(_partes(*partes))))) == [], partes


def test_doctor_so_olha_as_pastas_citadas_e_nunca_as_copias(ab):
    """Partes em pastas de cima diferentes: só essas pastas; x_backup, .venv e o que está fora nunca contam."""
    _testes(ab.raiz, "tests/test_raiz.py", "app/test_app.py", "app/test_esquecido.py", "x_backup/tests/test_velho.py",
            ".venv/lib/test_pacote.py", "outra/test_fora.py")  # fmt: skip
    l = _esquecidos(_linhas(diagnostico.conferir_tester(ab(_partes("pytest tests --ignore=outra", "pytest app/test_app.py")))))
    assert len(l) == 1 and "app\\test_esquecido.py" in l[0]


# ── doctor: o valor de uma opção não é pasta de testes ──────────────────────


def _rel(raiz: Path, caminhos: list[Path]) -> list[str]:
    return [c.relative_to(raiz.resolve()).as_posix() for c in caminhos]


def test_doctor_valor_de_opcao_do_lancador_nao_e_pasta_de_testes(ab):
    """uv run --project app pytest é pytest sozinho: pode rodar qualquer arquivo, então nada é avisado."""
    _testes(ab.raiz, "app/test_app.py", "tests/a/test_um.py", "tests/b/test_dois.py")
    assert diagnostico.caminhos_de_teste("uv run --project app pytest", ab.raiz) == []
    assert _rel(ab.raiz, diagnostico.caminhos_de_teste("uv run --project app pytest tests/a -q", ab.raiz)) == ["tests/a"]
    l = _linhas(diagnostico.conferir_tester(ab(_partes("uv run --project app pytest", "pytest tests/a"))))
    assert _esquecidos(l) == []


def test_doctor_valor_de_opcao_do_pytest_nao_e_pasta_de_testes(ab):
    _testes(ab.raiz, "tests/a/test_um.py", "nome/test_nome.py", "conf/test_conf.py", "lento/test_lento.py", "tests/b/test_dois.py")
    assert _rel(ab.raiz, diagnostico.caminhos_de_teste('pytest tests/a -k "nome"', ab.raiz)) == ["tests/a"]
    assert _rel(ab.raiz, diagnostico.caminhos_de_teste("pytest -c conf tests/a", ab.raiz)) == ["tests/a"]
    assert _rel(ab.raiz, diagnostico.caminhos_de_teste("pytest -p no:cacheprovider -kconf -qx tests/a -ra", ab.raiz)) == ["tests/a"]
    assert _rel(ab.raiz, diagnostico.caminhos_de_teste("python -m pytest tests/a", ab.raiz)) == ["tests/a"]
    assert _rel(ab.raiz, diagnostico.caminhos_de_teste("uv run --with pytest python -m pytest tests/a", ab.raiz)) == ["tests/a"]
    assert _rel(ab.raiz, diagnostico.caminhos_de_teste(".venv\\Scripts\\pytest.exe tests\\a --tb=short", ab.raiz)) == ["tests/a"]
    assert diagnostico.caminhos_de_teste("npm test", ab.raiz) == []
    assert diagnostico.caminhos_de_teste("node --test tests/a", ab.raiz) == []  # sem pytest: sem caminho
    # pytest -k lento sem caminho roda tudo: nada é avisado (antes, lento contava como pasta e tests/b era avisado)
    assert _esquecidos(_linhas(diagnostico.conferir_tester(ab(_partes('pytest -k "lento"', "pytest tests/a"))))) == []


def test_doctor_opcao_que_nao_se_conhece_vale_como_sem_caminho(ab):
    """Uma opção desconhecida pode levar valor: na dúvida, a parte vale como sem caminho, e nada é avisado."""
    _testes(ab.raiz, "tests/a/test_um.py", "tests/b/test_dois.py")
    assert diagnostico.caminhos_de_teste("pytest --opcao-nova tests/a", ab.raiz) == []
    assert diagnostico.caminhos_de_teste("pytest -Z tests/a", ab.raiz) == []
    assert diagnostico.caminhos_de_teste('pytest tests/a -k "sem par', ab.raiz) == []  # aspas sem par
    assert _rel(ab.raiz, diagnostico.caminhos_de_teste("pytest --opcao-nova=1 tests/a", ab.raiz)) == ["tests/a"]
    assert _esquecidos(_linhas(diagnostico.conferir_tester(ab(_partes("pytest --opcao-nova tests/a"))))) == []


def test_doctor_arquivo_de_fato_esquecido_ainda_e_avisado(ab):
    _testes(ab.raiz, "tests/a/test_um.py", "tests/b/test_novo.py", "tests/c/test_tres.py")
    l = _esquecidos(_linhas(diagnostico.conferir_tester(ab(_partes(
        "uv run --project tools-bridge pytest tests/a -q -p no:cacheprovider",
        'uv run --project tools-bridge pytest tests/c -k "not (lento or rede)" -q -p no:cacheprovider')))))
    assert l == ["⚠️ tester: tests\\b\\test_novo.py não está em nenhuma parte (execucao.partes_testes): o tester não roda este arquivo de teste"]


def test_doctor_as_partes_desta_oficina_tem_caminho_e_nenhum_aviso():
    import yaml

    partes = yaml.safe_load((RAIZ / "bridge.yaml").read_text(encoding="utf-8"))["execucao"]["partes_testes"]
    assert len(partes) >= 28
    na_vitrine = not (RAIZ / "tools-bridge" / "publicar").exists()  # a vitrine não leva o publicar nem os testes dele
    for p in partes:
        if na_vitrine and "tests/publicar" in p:
            continue
        assert diagnostico.caminhos_de_teste(p, RAIZ), p
    assert diagnostico.testes_fora_das_partes(partes, RAIZ) == []


# ── o tester mais econômico ─────────────────────────────────────


def test_placar_conta_o_modo_as_rodadas_o_aproveitado_e_a_segunda_vez(tmp_path):
    pasta = tmp_path / "20270105-140000-000003"
    pasta.mkdir()
    p = lambda estado, ini, fim, dur, **x: {"estado": estado, "inicio": _h(ini), "fim": _h(fim), "duracao_s": dur, **x}  # noqa: E731
    tj = {"situacao": "passou", "suite_completa": "no_fim", "commits": [
        {"commit": "a", "curto": "a", "tipo": "rapidas", "veredicto": None, "resultado": "passou", "partes": [p("passou", "14:00:00", "14:00:10", 10.0)]},
        {"commit": "b", "curto": "b", "tipo": "rapidas", "veredicto": None, "resultado": "nao_testado", "partes": []},
        {"commit": "b", "curto": "b", "tipo": "suite", "veredicto": "passou", "partes": [
            p("passou", "14:01:00", "14:01:10", 10.0), p("passou", "14:02:00", "14:02:30", 30.0, segunda_vez=True, tentativa=2, primeira_s=20.0)]},
        {"commit": "c", "curto": "c", "tipo": "suite", "veredicto": "passou", "aproveitado": {"curto": "b", "execucao": "e1", "hora": _h("14:02:30")},
         "partes": [p("passou", "14:01:00", "14:01:10", 10.0, aproveitada=True)]}]}  # fmt: skip
    (pasta / "tester.json").write_text(json.dumps(tj), encoding="utf-8")
    b, _ = placar.bloco_do_tester(pasta, {"tester": {"ligado": True, "partes": 2, "partes_juntas": 2}})
    assert b["suite_completa"] == "no_fim" and b["rodadas_rapidas"] == 1 and b["suites_inteiras"] == 1 and b["nao_testados"] == 1
    assert b["aproveitados"] == [{"commit": "c", "de": "b", "execucao": "e1", "hora": _h("14:02:30")}]
    assert b["partes_na_segunda_vez"] == 1 and b["falhas_por_tempo_duas_vezes"] == 0
    assert b["tempo_de_maquina_s"] == 70.0  # 10 + 10 + 30 + 20 da primeira vez; o aproveitado não rodou


def test_doctor_diz_o_modo_no_fim_as_pastas_de_registro_e_avisa_rapidas_sem_no_fim(ab):
    l = _linhas(diagnostico.conferir_tester(ab("tester: true\nexecucao:\n  partes_testes: ['pytest a', 'pytest b']\n"
                                                "  suite_completa: no_fim\n  partes_rapidas: ['pytest a']\n  pastas_de_registro: ['docs']\n")))
    assert any(x.startswith("✅") and "suite_completa: no_fim" in x and "só 1 parte rápida;" in x for x in l), l
    assert any(x.startswith("✅") and "pastas de registro" in x and "docs" in x for x in l), l
    l = _linhas(diagnostico.conferir_tester(ab("tester: true\nexecucao:\n  partes_testes: ['pytest a']\n  suite_completa: no_fim\n")))
    assert any("nenhuma parte rápida: os commits do meio não se testam" in x for x in l), l
    l = _linhas(diagnostico.conferir_tester(ab("tester: true\nexecucao:\n  partes_testes: ['pytest a']\n  partes_rapidas: ['pytest a']\n")))
    assert any(x.startswith("⚠️") and "suite_completa vale a_cada_commit" in x for x in l), l
    l = _linhas(diagnostico.conferir_tester(ab("tester: true\nexecucao:\n  partes_testes: ['pytest a']\n  pastas_de_registro: ['.']\n"
                                                "  suite_completa: talvez\n")))
    assert any(x.startswith("⚠️") and "suite_completa inválido" in x for x in l), l
    assert any(x.startswith("⚠️") and "pastas_de_registro" in x for x in l), l
    assert not any("no_fim:" in x for x in l), l


def test_doctor_de_fabrica_nenhuma_linha_a_mais(ab):
    l = _linhas(diagnostico.conferir_tester(ab("tester: true\nexecucao:\n  partes_testes: ['pytest a', 'pytest b']\n")))
    assert len(l) == 1 and "no_fim" not in l[0] and "registro" not in l[0], l
