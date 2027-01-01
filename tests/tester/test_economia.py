"""O tester mais econômico (tools-bridge/tester/tester.py): suite_completa, partes_rapidas e o pedido da suíte
inteira. Repositórios git temporários; as partes são scripts pequenos. Nada toca no repositório real."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "ponte"))
sys.path.insert(0, str(RAIZ / "tools-bridge" / "tester"))

import configuracao  # noqa: E402
import tester  # noqa: E402

PY = f'"{sys.executable}"'

PARTE = """\
import sys, time, pathlib
nome = sys.argv[1]
estado = pathlib.Path("codigo.txt").read_text().strip()
time.sleep(float(sys.argv[2]) if len(sys.argv) > 2 else 0)
if estado == "ruim" and nome == "um":
    print("FAILED tests/test_um.py::test_soma - assert 1 == 2")
    print("1 failed, 3 passed in 0.10s")
    sys.exit(1)
print("4 passed in 0.10s")
"""


@pytest.fixture(autouse=True)
def _bridge_yaml_temporario(tmp_path_factory, monkeypatch):
    pasta = tmp_path_factory.mktemp("ab")
    (pasta / "bridge-notes").mkdir()
    arq = pasta / "bridge.yaml"
    arq.write_text('projeto:\n  nome: "t"\n  pasta: "."\nmcp:\n  servidor: "s"\n  prefixo_tools: "p_"\n', encoding="utf-8")
    monkeypatch.setenv(configuracao.VARIAVEL, str(arq))
    return arq


def _git(raiz: Path, *args: str) -> str:
    amb = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}  # fmt: skip
    return subprocess.run(["git", *args], cwd=raiz, env=amb, capture_output=True, text=True, check=True).stdout.strip()


def _repo(base: Path) -> Path:
    raiz = base / "projeto com espaço"
    raiz.mkdir(parents=True)
    _git(raiz, "init", "-q", "-b", "main")
    (raiz / "parte.py").write_text(PARTE, encoding="utf-8")
    (raiz / "codigo.txt").write_text("bom\n", encoding="utf-8")
    (raiz / "bridge-notes").mkdir()
    (raiz / "bridge-notes" / "ponte.md").write_text("notas\n", encoding="utf-8")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", "Fase 1 · Sprint 1 · item 1/3: começo")
    return raiz


def _commit(raiz: Path, arquivo: str, texto: str, msg: str) -> str:
    (raiz / arquivo).parent.mkdir(parents=True, exist_ok=True)
    (raiz / arquivo).write_text(texto, encoding="utf-8")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", msg)
    return _git(raiz, "rev-parse", "HEAD")


UM, DOIS, TRES = f"{PY} parte.py um", f"{PY} parte.py dois", f"{PY} parte.py tres"


def _cfg(partes, rapidas=(), modo=tester.NO_FIM, timeout=60, juntas=1) -> tester.Config:
    return tester.Config(ligado=True, partes=list(partes), partes_juntas=juntas, timeout_s=timeout, suite_completa=modo,
                         partes_rapidas=list(rapidas))  # fmt: skip


@pytest.fixture
def base_copias(tmp_path):
    p = tmp_path / "cópias"
    p.mkdir()
    return p


class _Vigia:
    def __init__(self, raiz, pasta, cfg, base_copias, continuacao=False):
        self.t = tester.Tester(raiz, pasta, cfg, ident="20270101-000000-000001", notas="bridge-notes", base_copias=base_copias)
        self.pasta = pasta
        self.th = threading.Thread(target=self.t.rodar, args=(continuacao,), daemon=True)
        self.th.start()

    def estado(self) -> dict:
        return tester.ler_json(self.pasta / "tester.json")

    def esperar(self, cond, limite=60.0):
        t0 = time.monotonic()
        while time.monotonic() - t0 < limite:
            e = self.estado()
            if e and cond(e):
                return e
            time.sleep(0.2)
        raise AssertionError(f"condição não chegou: {self.estado()}")

    def parar(self):
        (self.pasta / tester.ARQUIVO_PARAR).write_text("x")
        self.th.join(60)
        assert not self.th.is_alive()
        return self.estado()


# ── os campos ───────────────────────────────────────────────────────────────


def test_campos_ausentes_valem_o_de_hoje_sem_aviso():
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"partes_testes": ["a", "b"]}})
    assert cfg.suite_completa == tester.A_CADA_COMMIT and cfg.partes_rapidas == [] and cfg.avisos == []
    assert cfg.no_fim is False and cfg.como_dict()["suite_completa"] == tester.A_CADA_COMMIT


def test_no_fim_e_as_partes_rapidas_na_ordem_das_partes():
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"partes_testes": ["a", "b", "c"], "suite_completa": "no_fim",
                                                                 "partes_rapidas": ["c", "a"]}})  # fmt: skip
    assert cfg.no_fim and cfg.partes_rapidas == ["a", "c"] and cfg.avisos == []


@pytest.mark.parametrize("valor", ["no fim", True, 1, "sempre"])
def test_suite_completa_invalida_vale_a_cada_commit_com_aviso(valor):
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"partes_testes": ["a"], "suite_completa": valor}})
    assert cfg.suite_completa == tester.A_CADA_COMMIT and cfg.ligado
    assert any("execucao.suite_completa inválido" in a and repr(valor) in a for a in cfg.avisos)


def test_parte_rapida_que_nao_esta_nas_partes_nao_entra_com_aviso_e_as_outras_valem():
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"partes_testes": ["a", "b"], "suite_completa": "no_fim",
                                                                 "partes_rapidas": ["a", "a ", "x", 3]}})  # fmt: skip
    assert cfg.partes_rapidas == ["a"] and cfg.ligado
    assert sum("execucao.partes_rapidas inválido" in a for a in cfg.avisos) == 2
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"partes_testes": ["a"], "partes_rapidas": "a"}})
    assert cfg.partes_rapidas == [] and any("não é uma lista" in a for a in cfg.avisos)


def test_parte_rapida_vale_o_comando_testes_quando_nao_ha_partes():
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"comando_testes": "pytest -q", "suite_completa": "no_fim",
                                                                 "partes_rapidas": ["pytest -q"]}})  # fmt: skip
    assert cfg.partes == ["pytest -q"] and cfg.partes_rapidas == ["pytest -q"]


# ── o modo no_fim ───────────────────────────────────────────────────────────


def test_no_fim_cada_commit_roda_so_as_rapidas_e_nunca_parece_passou(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    v = _Vigia(raiz, pasta, _cfg([UM, DOIS, TRES], rapidas=[DOIS]), base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    a = _commit(raiz, "codigo.txt", "bom \n", "Fase 1 · Sprint 1 · item 1/3: a")
    e = v.esperar(lambda e: e["commits"] and e["commits"][-1].get("resultado"))
    c = e["commits"][-1]
    assert c["commit"] == a and c["tipo"] == tester.RAPIDAS and [p["indice"] for p in c["partes"]] == [2]
    assert c["veredicto"] is None and c["resultado"] == tester.PASSOU and "não testado pela suíte inteira" in c["motivo"]
    assert e["situacao"] == tester.RAPIDAS_PASSOU and e["veredicto"] is None and "a parte rápida passou;" in e["texto"]
    assert tester.texto_rapidas(3) == "as 3 partes rápidas passaram"
    final = v.parar()
    assert final["situacao"] == tester.ENCERRADO and "sem a suíte inteira" in final["motivo"]


def test_no_fim_falha_rapida_e_falha_e_o_esperar_nao_pede_a_suite(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    v = _Vigia(raiz, pasta, _cfg([UM, DOIS], rapidas=[UM]), base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    _commit(raiz, "codigo.txt", "ruim\n", "Fase 1 · Sprint 1 · item 1/3: quebra")
    v.esperar(lambda e: e["commits"] and e["commits"][-1]["veredicto"])
    linhas: list[str] = []
    assert tester.esperar(pasta, raiz, 30, intervalo_s=0.2, saida=linhas.append, notas="bridge-notes") == 1
    assert "falhou" in linhas[0] and "só as partes rápidas" in linhas[0]
    assert not (pasta / tester.ARQUIVO_PEDIDOS).exists() and tester.falhas_novas(v.estado(), set())
    v.parar()


def test_no_fim_o_esperar_pede_a_suite_uma_vez_e_so_ela_da_o_passou(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    v = _Vigia(raiz, pasta, _cfg([UM, DOIS], rapidas=[UM]), base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    a = _commit(raiz, "codigo.txt", "bom \n", "Fase 1 · Sprint 1 · item 3/3: fim")
    v.esperar(lambda e: e["commits"] and e["commits"][-1].get("resultado"))
    linhas: list[str] = []
    assert tester.esperar(pasta, raiz, 60, intervalo_s=0.2, saida=linhas.append, notas="bridge-notes") == 0
    assert linhas[0].startswith("tester: passou") and "suíte inteira, 2 partes" in linhas[0]
    e = v.estado()
    suite = tester.suite_do_commit(e, a)
    assert suite["veredicto"] == tester.PASSOU and suite["origem"] == tester.ORIGEM_ESPERAR and len(suite["partes"]) == 2
    assert [p["origem"] for p in e["pedidos"]] == [tester.ORIGEM_ESPERAR]
    # de novo: já tem a suíte, não pede outra
    assert tester.esperar(pasta, raiz, 60, intervalo_s=0.2, saida=linhas.append, notas="bridge-notes") == 0
    assert len(tester.ler_linhas(pasta / tester.ARQUIVO_PEDIDOS)) == 1
    assert v.parar()["situacao"] == tester.PASSOU


def test_no_fim_sem_partes_rapidas_os_commits_do_meio_ficam_nao_testados(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    v = _Vigia(raiz, pasta, _cfg([UM, DOIS]), base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    a = _commit(raiz, "codigo.txt", "ruim\n", "Fase 1 · Sprint 1 · item 1/3: a")
    e = v.esperar(lambda e: e["commits"] and e["commits"][-1]["commit"] == a)
    c = e["commits"][-1]
    assert c["partes"] == [] and c["veredicto"] is None and c["resultado"] == tester.NAO_TESTADO
    assert e["situacao"] == tester.NAO_TESTADO and "não quer dizer que passou" in e["texto"]
    assert tester.falhas_novas(e, set()) == []  # não testado nunca vira falha nem passou
    b = _commit(raiz, "codigo.txt", "bom\n", "Fase 1 · Sprint 1 · item 3/3: b")
    v.esperar(lambda e: e["commits"][-1]["commit"] == b)
    linhas: list[str] = []
    assert tester.esperar(pasta, raiz, 60, intervalo_s=0.2, saida=linhas.append, notas="bridge-notes") == 0
    assert tester.suite_do_commit(v.estado(), b)["veredicto"] == tester.PASSOU
    assert tester.suite_do_commit(v.estado(), a) is None
    v.parar()


def test_pedido_do_desenvolvedor_testa_de_novo_o_mesmo_commit_nos_dois_modos(tmp_path, base_copias):
    for modo in (tester.A_CADA_COMMIT, tester.NO_FIM):
        raiz = _repo(tmp_path / modo)
        pasta = tmp_path / modo / "exec"
        v = _Vigia(raiz, pasta, _cfg([UM], rapidas=[UM], modo=modo), base_copias)
        v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
        a = _commit(raiz, "codigo.txt", "bom \n", "Fase 1 · Sprint 1 · item 1/3: a")
        v.esperar(lambda e: e["commits"] and (e["commits"][-1]["veredicto"] or e["commits"][-1].get("resultado")))
        n = len(v.estado()["commits"])
        tester.pedir_suite(pasta, tester.ORIGEM_DESENVOLVEDOR, a)
        e = v.esperar(lambda e: len(e["commits"]) == n + 1 and e["commits"][-1]["veredicto"])
        assert e["commits"][-1]["commit"] == a and e["commits"][-1]["tipo"] == tester.SUITE
        assert e["commits"][-1]["origem"] == tester.ORIGEM_DESENVOLVEDOR and e["pedidos"][-1]["resultado"] == "a suíte inteira começou"
        tester.pedir_suite(pasta, tester.ORIGEM_DESENVOLVEDOR, a)  # de novo, já com a suíte: roda de novo, de verdade
        e = v.esperar(lambda e: len(e["commits"]) == n + 2 and e["commits"][-1]["veredicto"])
        assert e["commits"][-1]["veredicto"] == tester.PASSOU
        v.parar()


def test_pedido_do_fechamento_com_a_suite_ja_rodada_nao_roda_de_novo(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    v = _Vigia(raiz, pasta, _cfg([UM], rapidas=[UM]), base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    a = _commit(raiz, "codigo.txt", "bom \n", "Fase 1 · Sprint 1 · item 1/3: a")
    v.esperar(lambda e: e["commits"] and e["commits"][-1].get("resultado"))
    tester.pedir_suite(pasta, tester.ORIGEM_DESENVOLVEDOR, a)
    v.esperar(lambda e: tester.suite_do_commit(e, a) and tester.suite_do_commit(e, a)["veredicto"])
    n = len(v.estado()["commits"])
    tester.pedir_suite(pasta, tester.ORIGEM_FECHAMENTO, a)
    e = v.esperar(lambda e: len(e["pedidos"]) == 2)
    assert e["pedidos"][-1]["resultado"] == "a suíte inteira deste commit já rodou" and len(e["commits"]) == n
    v.parar()


def test_commit_novo_no_meio_da_suite_a_suite_passa_para_ele(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    v = _Vigia(raiz, pasta, _cfg([f"{PY} parte.py dois 3", f"{PY} parte.py tres 0"], rapidas=[f"{PY} parte.py tres 0"]),
               base_copias)  # fmt: skip
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    a = _commit(raiz, "codigo.txt", "bom \n", "Fase 1 · Sprint 1 · item 1/3: a")
    v.esperar(lambda e: e["commits"] and e["commits"][-1].get("resultado"))
    tester.pedir_suite(pasta, tester.ORIGEM_DESENVOLVEDOR, a)
    v.esperar(lambda e: tester.suite_do_commit(e, a) and any(p["estado"] == tester.RODANDO for p in tester.suite_do_commit(e, a)["partes"]))
    b = _commit(raiz, "codigo.txt", "bom  \n", "Fase 1 · Sprint 1 · item 2/3: b")
    e = v.esperar(lambda e: tester.suite_do_commit(e, b) and tester.suite_do_commit(e, b)["veredicto"])
    sa = tester.suite_do_commit(e, a)
    assert sa["veredicto"] is None and "não testado" in sa["motivo"]  # a que estava em curso não vale para o b
    assert tester.suite_do_commit(e, b)["veredicto"] == tester.PASSOU and len(tester.suite_do_commit(e, b)["partes"]) == 2
    v.parar()


def test_pedidos_de_antes_de_o_tester_subir_nao_valem(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    pasta.mkdir()
    tester.pedir_suite(pasta, tester.ORIGEM_DESENVOLVEDOR, None)  # de uma conexão anterior
    v = _Vigia(raiz, pasta, _cfg([UM], rapidas=[UM]), base_copias)
    e = v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    time.sleep(1.5)
    e = v.estado()
    assert e["pedidos"] == [] and e["commits"] == [] and e["pedidos_ignorados_ao_subir"] == 1
    assert not tester.pedido_pendente(pasta, e)
    v.parar()


def test_testar_a_mao_so_as_rapidas_e_a_linha_de_comando_suite_sem_execucao(tmp_path, base_copias, monkeypatch):
    raiz = _repo(tmp_path)
    est = tester.Tester(raiz, tmp_path / "e", _cfg([UM, DOIS], rapidas=[DOIS]), notas="bridge-notes",
                        base_copias=base_copias).testar(_git(raiz, "rev-parse", "HEAD"), rapidas=True)  # fmt: skip
    c = est["commits"][-1]
    assert c["tipo"] == tester.RAPIDAS and c["resultado"] == tester.PASSOU and c["veredicto"] is None and len(c["partes"]) == 1
    monkeypatch.setattr(tester, "_pasta_em_curso", lambda: None)
    assert tester.main(["suite"]) == 3
    pasta = tmp_path / "parada"
    pasta.mkdir()
    tester.gravar_json(pasta / "tester.json", {"situacao": "passou", "fim": "2027-01-01T00:00:00"})
    assert tester.main(["suite", str(pasta)]) == 3 and not (pasta / tester.ARQUIVO_PEDIDOS).exists()


# ── as pastas de registro ─────────────────────────────


def test_pastas_de_registro_validas_e_normalizadas_nos_dois_modos():
    for modo in (None, "no_fim"):
        ex = {"partes_testes": ["pytest tests -q"], "pastas_de_registro": ["docs\\planejamento\\", "./x_notas", "docs/planejamento"]}
        if modo:
            ex["suite_completa"] = modo
        cfg = tester.config_do_projeto({"tester": True, "execucao": ex})
        assert cfg.pastas_registro == ["docs/planejamento", "x_notas"] and cfg.avisos == []


@pytest.mark.parametrize("pasta, trecho", [(".", "raiz"), ("", "não é uma pasta"), ("/", "fora do projeto"),
                                           ("C:\\dados", "fora do projeto"), ("../outro", "fora do projeto"),
                                           ("tests", "cita esta pasta"), ("tests/unit", "roda a pasta tests, que contém esta"),
                                           ("ferramentas", "cita esta pasta"), (3, "não é uma pasta")])  # fmt: skip
def test_pastas_de_registro_recusadas_com_aviso_e_as_outras_valem(pasta, trecho):
    ex = {"partes_testes": ["pytest tests -q", "uv run --project ferramentas pytest"], "pastas_de_registro": [pasta, "docs"]}
    cfg = tester.config_do_projeto({"tester": True, "execucao": ex})
    assert cfg.pastas_registro == ["docs"] and cfg.ligado
    assert any("execucao.pastas_de_registro inválido" in a and trecho in a for a in cfg.avisos), cfg.avisos


@pytest.mark.parametrize("parte, pasta", [
    ("pytest tests -q", "tests/unit"),                      # a pasta citada contém a de registro
    ("pytest tests -q", "Tests\\Unit\\dados"),              # barra invertida e maiúsculas na pasta de registro
    ("pytest TESTS\\ -q", "tests/unit"),                      # barra invertida e maiúsculas no comando
    ('pytest "tests/meus testes" -q', "tests/meus testes/registro"),  # o caminho dentro de aspas, com espaço
    ("pytest '.\\tests' -q", "tests/unit"),                   # aspas simples e .\\ na frente
    ("pytest tests/unit/test_a.py::test_um", "tests/unit"),  # o arquivo de teste dentro da pasta
    ("pytest --rootdir=tests/x -q tests", "tests/x/y"),
])  # fmt: skip
def test_pasta_de_registro_dentro_da_pasta_que_os_testes_rodam_e_recusada(parte, pasta):
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"suite_completa": "no_fim", "partes_testes": [parte],
                                                                 "pastas_de_registro": [pasta, "notas_velhas"]}})  # fmt: skip
    assert cfg.pastas_registro == ["notas_velhas"], cfg.avisos
    assert any("execucao.pastas_de_registro inválido" in a for a in cfg.avisos), cfg.avisos


def test_o_ponto_roda_a_raiz_inteira_e_nenhuma_pasta_vale():
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"partes_testes": ["pytest . -q"],
                                                                 "pastas_de_registro": ["docs/planejamento", "notas"]}})  # fmt: skip
    assert cfg.pastas_registro == [] and sum("roda a pasta ., que contém esta" in a for a in cfg.avisos) == 2


@pytest.mark.parametrize("parte", ["pytest .\\", "pytest ./", "pytest .\\\\ -q", "pytest ./. -q", "pytest '.\\'",
                                   "go test ./...", "go test ...", "go test .\\...", "pytest *", "pytest ./*",
                                   "pytest **/test_*.py", "uv run --project ferramentas pytest ./ -q", "go test all",
                                   "go test -v all"])  # fmt: skip
def test_a_raiz_escrita_de_outro_jeito_e_o_go_roda_o_projeto_inteiro(parte):
    """A raiz com barras no fim (".\\", "./"), o "./..." e o "all" do Go e os coringas sozinhos no começo: o projeto inteiro,
    como "pytest .": nenhuma pasta vale (antes, ".\\" virava vazio e "./..." passava sem recusa nem aviso)."""
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"suite_completa": "no_fim", "partes_testes": [parte],
                                                                 "pastas_de_registro": ["docs/planejamento", "notas"]}})  # fmt: skip
    assert cfg.pastas_registro == [], cfg.avisos
    assert sum("roda a pasta ., que contém esta" in a for a in cfg.avisos) == 2, cfg.avisos


@pytest.mark.parametrize("parte, pasta, vale", [
    ("go test ./tests/...", "tests/unit", False),          # o Go com uma pasta: a pasta e tudo abaixo
    ("go test ./tests/...", "docs/planejamento", True),
    ("pytest tests/**/test_*.py", "tests/unit", False),    # coringa depois da pasta: fica a pasta
    ("pytest tests/test_*.py", "docs/planejamento", True),
    ("pytest --ignore-glob=**/tmp tests", "docs/planejamento", True),  # coringa em valor de opção não é a raiz
    ("pytest --ignore-glob *.tmp tests", "docs/planejamento", True),
    ("pytest --rootdir=. tests", "docs/planejamento", False),           # valor de opção ".": na dúvida, recusa
])  # fmt: skip
def test_o_go_e_os_coringas_com_pasta_ficam_com_a_pasta(parte, pasta, vale):
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"partes_testes": [parte], "pastas_de_registro": [pasta]}})
    assert cfg.pastas_registro == ([pasta] if vale else []), cfg.avisos
    assert vale == (not any("inválido" in a for a in cfg.avisos)), cfg.avisos


@pytest.mark.parametrize("parte", ["pytest $PWD", "pytest \"$(pwd)\" -q", "pytest %CD%", "pytest {toxinidir}",
                                   "pytest C:\\projeto", "pytest /home/x/projeto", "pytest ~/projeto", "pytest ..",
                                   "pytest ..\\projeto", "pytest tests $PWD", "pytest test_*.py", "pytest tests/..",
                                   "pytest ./..", "pytest .\\..", "pytest tests\\..\\docs", "pytest tests/x/../..",
                                   "pytest tests/..::test_a"])  # fmt: skip
def test_o_que_pode_ser_o_projeto_inteiro_sem_o_texto_dizer_sai_com_aviso(parte):
    """Variável, caminho absoluto, ".." (em qualquer pedaço: tests/.., ./..) e coringa sem pasta: não dá para saber
    pelo texto; a pasta vale, com o aviso."""
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"partes_testes": [parte], "pastas_de_registro": ["notas"]}})
    assert cfg.pastas_registro == ["notas"] and cfg.ligado, cfg.avisos
    avisos = [a for a in cfg.avisos if "não dá para saber" in a]
    assert len(avisos) == 1 and "inválido" not in avisos[0], cfg.avisos


def test_docs_planejamento_segue_valendo_sem_aviso_com_as_partes_do_bridge_yaml():
    """As partes de verdade do bridge.yaml do auto-bridge, com docs/planejamento como pasta de registro (o campo
    pode estar comentado, de fábrica): a pasta vale, sem aviso nenhum."""
    dados = configuracao.ler_dados(RAIZ / "bridge.yaml")
    dados["execucao"] = {**(dados.get("execucao") or {}), "pastas_de_registro": ["docs/planejamento"]}
    cfg = tester.config_do_projeto({**dados, "tester": True})
    assert len(cfg.partes) > 30 and cfg.pastas_registro == ["docs/planejamento"] and cfg.avisos == [], cfg.avisos


def test_o_doctor_mostra_a_recusa_da_raiz_e_o_aviso_da_variavel(tmp_path):
    """O caminho inteiro do doctor (diagnostico.conferir_tester com um bridge.yaml de verdade): a raiz ".\\" e o
    "./..." do Go recusam a pasta com ⚠️; o $PWD deixa a pasta valer com o ⚠️ do "não dá para saber"."""
    import diagnostico

    def linhas(partes: list[str]) -> list[str]:
        arq = tmp_path / "bridge.yaml"
        lista = "".join(f"    - '{p}'\n" for p in partes)
        arq.write_text('projeto:\n  nome: "t"\n  pasta: "."\nmcp:\n  servidor: "s"\n  prefixo_tools: "p_"\ntester: true\n'
                       f"execucao:\n  suite_completa: no_fim\n  partes_testes:\n{lista}  pastas_de_registro: ['notas']\n",
                       encoding="utf-8")  # fmt: skip
        return [x for c in diagnostico.conferir_tester(configuracao.carregar(arq)) for x in c.linhas()]

    for parte in ("pytest .\\", "go test ./..."):
        l = linhas([parte])
        assert any(x.startswith("⚠️") and "pastas_de_registro inválido" in x and "roda a pasta ., que contém esta" in x
                   for x in l), l  # fmt: skip
    l = linhas(["pytest tests -q", "pytest $PWD"])
    assert any(x.startswith("⚠️") and "não dá para saber" in x and "$PWD" in x for x in l), l
    assert not any("inválido" in x for x in l), l


@pytest.mark.parametrize("parte", ["pytest", "npm test", "rodar_testes.ps1", "uv run python -m pytest -k \"recusa or falha\"",
                                   "uv run --project ferramentas pytest -q"])  # fmt: skip
def test_parte_que_nao_cita_pasta_aceita_a_pasta_com_aviso(parte):
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"partes_testes": ["pytest tests -q", parte],
                                                                 "pastas_de_registro": ["docs/planejamento"]}})  # fmt: skip
    assert cfg.pastas_registro == ["docs/planejamento"] and cfg.ligado
    avisos = [a for a in cfg.avisos if "não dá para saber" in a]
    assert len(avisos) == 1 and parte in avisos[0] and "inválido" not in avisos[0], cfg.avisos


def test_pasta_de_registro_fora_das_pastas_citadas_vale_sem_aviso():
    partes = ["pytest tests/ponte/test_ponte.py -q", "pytest tests/ponte --ignore=tests/ponte/test_ponte.py -q",
              'pytest tests/install/test_update.py -q -k "recusa or falha or conferir"', "pytest TESTS\\observa -q"]
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"partes_testes": partes,
                                                                 "pastas_de_registro": ["docs/planejamento", "testes_velhos"]}})  # fmt: skip
    assert cfg.pastas_registro == ["docs/planejamento", "testes_velhos"] and cfg.avisos == []


def test_o_aviso_sai_no_doctor_e_no_comeco_da_sprint():
    """O aviso entra em cfg.avisos, que o doctor mostra como ⚠️ e o executor grava como evento no começo."""
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"comando_testes": "npm test", "pastas_de_registro": ["docs"]}})
    assert cfg.pastas_registro == ["docs"] and cfg.invalido is None
    assert len(cfg.avisos) == 1 and "npm test" in cfg.avisos[0] and "uma mudança só nela" in cfg.avisos[0]


def test_pastas_de_registro_que_nao_sao_lista_avisam():
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"partes_testes": ["a"], "pastas_de_registro": "docs"}})
    assert cfg.pastas_registro == [] and any("não é uma lista de pastas" in a for a in cfg.avisos)


def test_so_registro_com_renomeacao_modo_e_varias_pastas(tmp_path):
    raiz = _repo(tmp_path)
    base = _git(raiz, "rev-parse", "HEAD")
    doc = _commit(raiz, "docs/notas.md", "x\n", "doc")
    assert tester.so_notas(raiz, base, doc, ["bridge-notes", "docs"]) and not tester.so_notas(raiz, base, doc, "bridge-notes")
    _git(raiz, "mv", "codigo.txt", "docs/codigo.txt")  # de código para o registro: os dois nomes contam
    _git(raiz, "commit", "-q", "-m", "move")
    mv = _git(raiz, "rev-parse", "HEAD")
    assert not tester.so_notas(raiz, doc, mv, ["bridge-notes", "docs"])
    _git(raiz, "mv", "docs/codigo.txt", "codigo.txt")
    _git(raiz, "commit", "-q", "-m", "volta")
    volta = _git(raiz, "rev-parse", "HEAD")
    _git(raiz, "update-index", "--chmod=+x", "parte.py")  # só o modo de execução
    _git(raiz, "commit", "-q", "-m", "modo")
    modo = _git(raiz, "rev-parse", "HEAD")
    assert not tester.so_notas(raiz, volta, modo, ["bridge-notes", "docs"])
    reg = ["bridge-notes", "docs"]
    assert tester.assinatura_do_codigo(raiz, volta, reg) != tester.assinatura_do_codigo(raiz, modo, reg)
    assert tester.assinatura_do_codigo(raiz, base, reg) == tester.assinatura_do_codigo(raiz, doc, reg)
    assert tester.assinatura_do_codigo(raiz, base, reg) != tester.assinatura_do_codigo(raiz, mv, reg)


def test_fim_de_linha_mudado_no_git_e_diferenca(tmp_path):
    raiz = _repo(tmp_path)
    a = _commit(raiz, "dados.txt", "linha\n", "lf")
    (raiz / "crlf.tmp").write_bytes(b"linha\r\n")  # o mesmo texto com CRLF, gravado no git sem filtro nenhum
    objeto = _git(raiz, "hash-object", "-w", "--no-filters", "crlf.tmp")
    (raiz / "crlf.tmp").unlink()
    _git(raiz, "update-index", "--cacheinfo", f"100644,{objeto},dados.txt")
    _git(raiz, "commit", "-q", "-m", "crlf")
    b = _git(raiz, "rev-parse", "HEAD")
    assert _git(raiz, "rev-parse", f"{a}:dados.txt") != _git(raiz, "rev-parse", f"{b}:dados.txt")
    assert tester.assinatura_do_codigo(raiz, a, ["bridge-notes"]) != tester.assinatura_do_codigo(raiz, b, ["bridge-notes"])


def test_vigiar_nao_testa_commit_so_nas_pastas_de_registro(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    cfg = _cfg([UM], modo=tester.A_CADA_COMMIT)
    cfg.pastas_registro = ["docs"]
    v = _Vigia(raiz, pasta, cfg, base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    doc = _commit(raiz, "docs/x.md", "x\n", "Fase 1 · Sprint 1 · item 1/3: só registro")
    v.esperar(lambda e: doc in (e.get("so_notas") or []))
    assert v.estado()["commits"] == [] and v.estado()["config"]["pastas_registro"] == ["docs"]
    linhas: list[str] = []
    assert tester.esperar(pasta, raiz, 10, intervalo_s=0.2, saida=linhas.append, notas="bridge-notes") == 3
    assert "nada a testar" in linhas[0]
    v.parar()


# ── o aproveitamento ──────────────────────────────────


def _suite_que_passou(raiz, pasta, base_copias, cfg, commit_msg=("codigo.txt", "bom \n")):
    """Uma execução que testou um commit de código com a suíte inteira, que passou."""
    v = _Vigia(raiz, pasta, cfg, base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    a = _commit(raiz, *commit_msg, "Fase 1 · Sprint 1 · item 1/3: a")
    v.esperar(lambda e: e["commits"] and (e["commits"][-1]["veredicto"] or e["commits"][-1].get("resultado")))
    tester.pedir_suite(pasta, tester.ORIGEM_DESENVOLVEDOR, a)
    v.esperar(lambda e: tester.suite_do_commit(e, a) and tester.suite_do_commit(e, a)["veredicto"] == tester.PASSOU)
    v.parar()
    return a


def test_juncao_com_o_mesmo_codigo_aproveita_de_outra_execucao_e_diz_de_onde(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    execucoes = tmp_path / "execucoes"
    cfg = _cfg([UM, DOIS], rapidas=[UM])
    _git(raiz, "checkout", "-q", "-b", "task-1")
    a = _suite_que_passou(raiz, execucoes / "20270101-000000-000001", base_copias, cfg)
    _git(raiz, "checkout", "-q", "main")
    _commit(raiz, "bridge-notes/ponte.md", "outra nota\n", "nota na main")
    pasta = execucoes / "20270101-000000-000002"
    v = _Vigia(raiz, pasta, _cfg([UM, DOIS], rapidas=[UM]), base_copias)
    v.t.ident = "20270101-000000-000002"
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    _git(raiz, "merge", "--no-ff", "-q", "-m", "a junção", "task-1")
    m = _git(raiz, "rev-parse", "HEAD")
    e = v.esperar(lambda e: e["commits"] and e["commits"][-1]["commit"] == m and e["commits"][-1]["veredicto"])
    c = e["commits"][-1]
    assert c["veredicto"] == tester.PASSOU and c["tipo"] == tester.SUITE and c["aproveitado"]["commit"] == a
    assert c["aproveitado"]["execucao"] == "20270101-000000-000001" and all(p["aproveitada"] for p in c["partes"])
    assert "aproveitado" in e["texto"] and "nada rodou de novo" in e["texto"] and a[:7] in e["texto"]
    assert not (pasta / "tester_saidas").exists()  # nada rodou
    linhas: list[str] = []
    assert tester.esperar(pasta, raiz, 30, intervalo_s=0.2, saida=linhas.append, notas="bridge-notes") == 0
    assert "aproveitado" in linhas[0] and a[:7] in linhas[0]
    # o pedido explícito roda de verdade, mesmo com resultado para aproveitar
    tester.pedir_suite(pasta, tester.ORIGEM_DESENVOLVEDOR, m)
    e = v.esperar(lambda e: e["commits"][-1]["origem"] == tester.ORIGEM_DESENVOLVEDOR and e["commits"][-1]["veredicto"])
    assert "aproveitado" not in e["commits"][-1] and e["commits"][-1]["partes"][0].get("aproveitada") is None
    v.parar()


def test_nao_aproveita_parcial_falha_outras_partes_outro_preparo_nem_arquivo_cortado(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    execucoes = tmp_path / "execucoes"
    _git(raiz, "checkout", "-q", "-b", "task-1")
    a = _suite_que_passou(raiz, execucoes / "20270101-000000-000001", base_copias, _cfg([UM, DOIS], rapidas=[UM]))
    _git(raiz, "checkout", "-q", "main")
    _git(raiz, "merge", "--no-ff", "-q", "-m", "a junção", "task-1")
    m = _git(raiz, "rev-parse", "HEAD")
    fonte = execucoes / "20270101-000000-000001" / "tester.json"
    original = tester.ler_json(fonte)

    def tenta(cfg, est_fonte) -> bool:
        tester.gravar_json(fonte, est_fonte) if isinstance(est_fonte, dict) else fonte.write_text(est_fonte, encoding="utf-8")
        t = tester.Tester(raiz, execucoes / "20270101-000000-000009", cfg, notas="bridge-notes", base_copias=base_copias)
        entrada = t._entrada(m, tester.SUITE)
        return t.aproveitar(entrada)

    assert tenta(_cfg([UM, DOIS], rapidas=[UM]), original) is True
    parcial = json_copia(original)
    tester.suite_do_commit(parcial, a)["partes"][1]["estado"] = tester.P_MOVIDA
    assert tenta(_cfg([UM, DOIS], rapidas=[UM]), parcial) is False
    falhou = json_copia(original)
    tester.suite_do_commit(falhou, a)["veredicto"] = tester.FALHOU
    assert tenta(_cfg([UM, DOIS], rapidas=[UM]), falhou) is False
    assert tenta(_cfg([UM, DOIS, TRES], rapidas=[UM]), original) is False  # outras partes
    outro = _cfg([UM, DOIS], rapidas=[UM])
    outro.preparo = "uv sync"
    assert tenta(outro, original) is False  # outro preparo
    assert tenta(_cfg([UM, DOIS], rapidas=[UM]), json_texto(original)[:200]) is False  # cortado
    fonte.unlink()
    t = tester.Tester(raiz, execucoes / "20270101-000000-000009", _cfg([UM, DOIS], rapidas=[UM]), notas="bridge-notes",
                      base_copias=base_copias)  # fmt: skip
    assert t.aproveitar(t._entrada(m, tester.SUITE)) is False  # apagado


def test_de_fabrica_nao_aproveita_roda_de_verdade_como_hoje(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "execucoes" / "20270101-000000-000001"
    v = _Vigia(raiz, pasta, _cfg([UM], modo=tester.A_CADA_COMMIT), base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    a = _commit(raiz, "codigo.txt", "bom \n", "Fase 1 · Sprint 1 · item 1/3: a")
    v.esperar(lambda e: e["commits"] and e["commits"][-1]["veredicto"] == tester.PASSOU)
    _commit(raiz, "codigo.txt", "bom  \n", "Fase 1 · Sprint 1 · item 1/3: b")
    v.esperar(lambda e: len(e["commits"]) == 2 and e["commits"][-1]["veredicto"])
    c = _commit(raiz, "codigo.txt", "bom \n", "Fase 1 · Sprint 1 · item 1/3: volta ao código do a")
    e = v.esperar(lambda e: len(e["commits"]) == 3 and e["commits"][-1]["veredicto"])
    assert e["commits"][-1]["commit"] == c and "aproveitado" not in e["commits"][-1] and a != c
    v.parar()


def test_no_fim_volta_ao_codigo_que_passou_aproveita_na_mesma_execucao(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "execucoes" / "20270101-000000-000001"
    v = _Vigia(raiz, pasta, _cfg([UM, DOIS], rapidas=[UM]), base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    a = _commit(raiz, "codigo.txt", "bom \n", "Fase 1 · Sprint 1 · item 1/3: a")
    v.esperar(lambda e: e["commits"] and e["commits"][-1].get("resultado"))
    tester.pedir_suite(pasta, tester.ORIGEM_DESENVOLVEDOR, a)
    v.esperar(lambda e: tester.suite_do_commit(e, a) and tester.suite_do_commit(e, a)["veredicto"])
    _commit(raiz, "codigo.txt", "bom  \n", "Fase 1 · Sprint 1 · item 1/3: b")
    v.esperar(lambda e: e["commits"][-1]["commit"] != a and e["commits"][-1].get("resultado"))
    c = _commit(raiz, "codigo.txt", "bom \n", "Fase 1 · Sprint 1 · item 1/3: volta")
    e = v.esperar(lambda e: e["commits"][-1]["commit"] == c and e["commits"][-1]["veredicto"])
    assert e["commits"][-1]["aproveitado"]["commit"] == a and e["commits"][-1]["aproveitado"]["execucao"] == "20270101-000000-000001"
    v.parar()


def json_copia(d: dict) -> dict:
    import json

    return json.loads(json.dumps(d))


def json_texto(d: dict) -> str:
    import json

    return json.dumps(d, ensure_ascii=False, indent=2)


# ── a segunda vez por tempo ───────────────────────────


def test_parte_que_so_estoura_o_tempo_roda_de_novo_sozinha_com_o_dobro_e_passa(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    lenta, r1, r2 = f"{PY} parte.py dois 3", f"{PY} parte.py tres 0.5", f"{PY} parte.py quatro 0.5"
    est = tester.Tester(raiz, tmp_path / "e", _cfg([lenta, r1, r2], timeout=2, juntas=2), notas="bridge-notes",
                        base_copias=base_copias).testar(_git(raiz, "rev-parse", "HEAD"))  # fmt: skip
    c = est["commits"][-1]
    p1, p2, p3 = c["partes"]
    assert c["veredicto"] == tester.PASSOU
    assert p1["estado"] == tester.P_PASSOU and p1["segunda_vez"] is True and p1["tentativa"] == 2
    assert p1["primeira_s"] >= 2 and "segunda vez, sozinha, com 4 s" in p1["motivo"] and p1["saida"].endswith("-segunda.txt")
    assert p1["primeira_saida"].endswith("-parte1.txt")
    # sozinha e depois das outras: a segunda vez começa depois de as outras terminarem
    assert p1["inicio"] >= max(p2["fim"], p3["fim"])
    assert "passou na segunda vez" in tester.resumo_do_commit(c)
    assert est["processos_que_ficaram"] == []


def test_parte_que_estoura_de_novo_e_falha_por_tempo_dita_assim(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    est = tester.Tester(raiz, tmp_path / "e", _cfg([f"{PY} parte.py dois 30"], timeout=2), notas="bridge-notes",
                        base_copias=base_copias).testar(_git(raiz, "rev-parse", "HEAD"))  # fmt: skip
    c = est["commits"][-1]
    p = c["partes"][0]
    assert c["veredicto"] == tester.FALHOU and p["estado"] == tester.P_TEMPO and p["tentativa"] == 2
    assert "falha por tempo" in p["motivo"] and "duas vezes" in p["motivo"] and "não é um teste falhando" in p["motivo"]
    assert 3.5 <= p["duracao_s"] < 15  # a segunda com o dobro do limite


def test_teste_que_falha_de_verdade_nao_ganha_segunda_vez(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    _commit(raiz, "codigo.txt", "ruim\n", "quebra")
    est = tester.Tester(raiz, tmp_path / "e", _cfg([UM], timeout=2), notas="bridge-notes",
                        base_copias=base_copias).testar(_git(raiz, "rev-parse", "HEAD"))  # fmt: skip
    p = est["commits"][-1]["partes"][0]
    assert p["estado"] == tester.P_FALHOU and "tentativa" not in p and "segunda_vez" not in p


def test_de_fabrica_o_tempo_esgotado_e_falha_na_primeira_como_hoje(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    est = tester.Tester(raiz, tmp_path / "e", _cfg([f"{PY} parte.py dois 30"], timeout=2, modo=tester.A_CADA_COMMIT),
                        notas="bridge-notes", base_copias=base_copias).testar(_git(raiz, "rev-parse", "HEAD"))  # fmt: skip
    p = est["commits"][-1]["partes"][0]
    assert p["estado"] == tester.P_TEMPO and "tentativa" not in p and p["motivo"] == "passou do tempo limite de 2 s"


def test_a_segunda_vez_espera_e_nao_avisa_ate_o_fim(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    v = _Vigia(raiz, pasta, _cfg([f"{PY} parte.py dois 3"], rapidas=[f"{PY} parte.py dois 3"], timeout=2), base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    _commit(raiz, "codigo.txt", "bom \n", "Fase 1 · Sprint 1 · item 1/3: a")
    e = v.esperar(lambda e: e["commits"] and e["commits"][-1]["partes"][0]["estado"] in (tester.P_SEGUNDA, tester.RODANDO)
                  and e["commits"][-1]["partes"][0].get("primeira_s"))  # fmt: skip
    assert tester.falhas_novas(e, set()) == [] and e["commits"][-1]["veredicto"] is None
    e = v.esperar(lambda e: e["commits"][-1].get("resultado"))
    assert e["commits"][-1]["partes"][0]["segunda_vez"] is True and e["situacao"] == tester.RAPIDAS_PASSOU
    v.parar()


def test_parar_com_a_parte_esperando_a_segunda_vez_nao_parece_passou(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    lenta = f"{PY} parte.py dois 30"
    v = _Vigia(raiz, pasta, _cfg([lenta, f"{PY} parte.py tres 20"], rapidas=[lenta, f"{PY} parte.py tres 20"], timeout=2, juntas=2),
               base_copias)  # fmt: skip
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    _commit(raiz, "codigo.txt", "bom \n", "Fase 1 · Sprint 1 · item 1/3: a")
    v.esperar(lambda e: e["commits"] and any(p["estado"] == tester.P_SEGUNDA for p in e["commits"][-1]["partes"]))
    (pasta / "parar").write_text("x")
    v.th.join(60)
    e = v.estado()
    assert e["situacao"] == tester.ENCERRADO and e["commits"][-1]["veredicto"] is None
    assert all(p["estado"] == tester.P_INTERROMPIDA for p in e["commits"][-1]["partes"])


def test_o_recado_da_falha_por_tempo_duas_vezes_nao_diz_teste_falhando(tmp_path):
    import executor

    pasta = tmp_path / "exec"
    pasta.mkdir()
    parte = {"indice": 6, "comando": "pytest tests/ponte", "estado": tester.P_TEMPO, "tentativa": 2, "testes_falhos": [],
             "saida": "s.txt", "motivo": "falha por tempo"}  # fmt: skip
    tester.gravar_json(pasta / "tester.json", {"situacao": "falhou", "commits": [{"commit": "a" * 40, "curto": "aaaaaaa", "partes": [parte]}]})
    recados = executor.recados_do_tester(pasta, {})
    assert len(recados) == 1 and "duas vezes" in recados[0] and "falha por tempo, não um teste falhando" in recados[0]
