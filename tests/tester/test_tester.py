"""O tester (tools-bridge/tester/tester.py): os campos do bridge.yaml, a cópia, as partes, o veredicto,
o commit novo no meio, o estado e o --esperar. Repositórios git temporários, um deles num caminho com
espaço e acento; as partes são scripts pequenos. Nada toca no repositório real nem no bridge-notes real."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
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


@pytest.fixture(autouse=True)
def _bridge_yaml_temporario(tmp_path_factory, monkeypatch):
    """Nunca o bridge.yaml real: um temporário pela variável da ponte."""
    pasta = tmp_path_factory.mktemp("ab")
    (pasta / "bridge-notes").mkdir()
    arq = pasta / "bridge.yaml"
    arq.write_text('projeto:\n  nome: "t"\n  pasta: "."\nmcp:\n  servidor: "s"\n  prefixo_tools: "p_"\n', encoding="utf-8")
    monkeypatch.setenv(configuracao.VARIAVEL, str(arq))
    return arq


def _git(raiz: Path, *args: str) -> str:
    amb = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}  # fmt: skip
    r = subprocess.run(["git", *args], cwd=raiz, env=amb, capture_output=True, text=True, check=True)
    return r.stdout.strip()


PARTE = """\
import sys, time, pathlib
nome = sys.argv[1]
estado = pathlib.Path("codigo.txt").read_text().strip()
time.sleep(float(sys.argv[2]) if len(sys.argv) > 2 else 0)
if estado == "ruim" and nome == "um":
    print("FAILED tests/test_um.py::test_soma - assert 1 == 2")
    print("1 failed, 3 passed in 0.10s")
    sys.exit(1)
print(f"4 passed in 0.10s")
"""

TEIMOSO = """\
import subprocess, sys, time, pathlib
filho = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
pathlib.Path(sys.argv[1]).write_text(str(filho.pid))
time.sleep(120)
"""


def _repo(base: Path, nome: str = "projeto") -> Path:
    raiz = base / nome
    raiz.mkdir(parents=True)
    _git(raiz, "init", "-q", "-b", "main")
    (raiz / "parte.py").write_text(PARTE, encoding="utf-8")
    (raiz / "teimoso.py").write_text(TEIMOSO, encoding="utf-8")
    (raiz / "codigo.txt").write_text("bom\n", encoding="utf-8")
    (raiz / "bridge-notes").mkdir()
    (raiz / "bridge-notes" / "ponte.md").write_text("notas\n", encoding="utf-8")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", "Fase 1 · Lote 1 · item 1/3: começo")
    return raiz


def _commit(raiz: Path, arquivo: str, texto: str, msg: str) -> str:
    (raiz / arquivo).parent.mkdir(parents=True, exist_ok=True)
    (raiz / arquivo).write_text(texto, encoding="utf-8")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", msg)
    return _git(raiz, "rev-parse", "HEAD")


def _cfg(partes, juntas=1, preparo=None, timeout=60) -> tester.Config:
    return tester.Config(ligado=True, partes=list(partes), partes_juntas=juntas, preparo=preparo, timeout_s=timeout)


def _copias(raiz: Path) -> list[str]:
    return tester.copias_registradas(raiz)


@pytest.fixture
def base_copias(tmp_path):
    p = tmp_path / "cópias temporárias"
    p.mkdir()
    return p


# ── os campos ───────────────────────────────────────────────────────────────


def test_campo_ausente_vale_desligado_sem_aviso():
    cfg = tester.config_do_projeto({"execucao": {"comando_testes": "pytest"}})
    assert cfg.ligado is False and cfg.avisos == [] and cfg.invalido is None


def test_campo_true_com_partes_vazias_usa_o_comando_de_testes_como_parte_unica():
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"comando_testes": "pytest -q", "partes_testes": []}})
    assert cfg.ligado is True and cfg.partes == ["pytest -q"] and cfg.partes_juntas == 1 and cfg.preparo is None


def test_campo_true_com_partes_partes_juntas_e_preparo():
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"comando_testes": "x", "partes_testes": ["a", "b"],
                                                                 "partes_juntas": 3, "preparo_testes": "uv sync",
                                                                 "timeout_testes_s": 100}})  # fmt: skip
    assert (cfg.partes, cfg.partes_juntas, cfg.preparo, cfg.timeout_s) == (["a", "b"], 3, "uv sync", 100)


def test_campo_false_desliga_sem_aviso():
    cfg = tester.config_do_projeto({"tester": False, "execucao": {"comando_testes": "pytest"}})
    assert cfg.ligado is False and cfg.avisos == []


@pytest.mark.parametrize("valor", ["sim", 1, None, ""])
def test_campo_invalido_vale_desligado_com_aviso(valor):
    cfg = tester.config_do_projeto({"tester": valor, "execucao": {"comando_testes": "pytest"}})
    assert cfg.ligado is False and cfg.invalido and "tester inválido" in cfg.invalido and repr(valor) in cfg.invalido


def test_partes_invalidas_desligam_com_aviso_e_partes_juntas_invalida_vale_1():
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"comando_testes": "x", "partes_testes": "a, b"}})
    assert cfg.ligado is False and "partes_testes inválido" in cfg.invalido
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"comando_testes": "x", "partes_juntas": 0}})
    assert cfg.ligado is True and cfg.partes_juntas == 1 and any("partes_juntas inválido" in a for a in cfg.avisos)


@pytest.mark.parametrize("comando", [None, "", "<comando de testes do projeto>"])
def test_projeto_sem_comando_de_testes(comando):
    cfg = tester.config_do_projeto({"tester": True, "execucao": {"comando_testes": comando}})
    assert cfg.ligado is True and cfg.partes == [] and "não tem comando de testes" in cfg.sem_testes


def test_forcar_liga_o_testar_a_mao_com_o_tester_desligado():
    cfg = tester.config_do_projeto({"tester": False, "execucao": {"comando_testes": "pytest"}}, forcar=True)
    assert cfg.ligado is True and cfg.partes == ["pytest"]


def test_bridge_yaml_que_nao_se_le_vale_desligado_com_aviso(tmp_path):
    arq = tmp_path / "bridge.yaml"
    arq.write_text("tester: [\n", encoding="utf-8")
    cfg = tester.ler_config(arq)
    assert cfg.ligado is False and "não se lê" in cfg.invalido


# ── o resultado de uma parte ────────────────────────────────────────────────


def test_classificar_pelo_codigo_de_saida():
    assert tester.classificar("pytest", 0, "")[0] == tester.P_PASSOU
    assert tester.classificar("pytest", 1, "")[0] == tester.P_FALHOU
    assert tester.classificar("x", 9009, "")[0] == tester.P_NAO_RODOU
    assert tester.classificar("x", 127, "")[0] == tester.P_NAO_RODOU
    assert tester.classificar("uv run pytest t", 4, "")[0] == tester.P_NAO_RODOU
    assert tester.classificar("uv run pytest t", 5, "")[0] == tester.P_NAO_RODOU
    assert tester.classificar("npm test", 4, "")[0] == tester.P_FALHOU  # o código 4 só é do pytest


def test_contagem_so_quando_a_saida_traz():
    assert tester.contagem("....\n1 failed, 122 passed, 1 skipped in 7.75s\n") == {"passaram": 122, "falharam": 1, "pulados": 1}
    assert tester.contagem("=== 2 passed, 1 error in 1s ===") == {"passaram": 2, "falharam": 1, "pulados": 0}
    assert tester.contagem("ok\n") == {"passaram": None, "falharam": None, "pulados": None}
    assert tester.testes_falhos("FAILED a.py::t1 - x\nERROR b.py::t2\nFAILED a.py::t1 - x\n") == ["a.py::t1", "b.py::t2"]


def test_ambiente_da_copia_sem_as_variaveis_da_ponte():
    amb = tester.ambiente_limpo({"PONTE_BRIDGE_YAML": "x", "OTEL_LOGS_EXPORTER": "y", "VIRTUAL_ENV": "z", "PATH": "p"})
    assert amb == {"PATH": "p"}


def test_item_do_assunto():
    assert tester.item_do_assunto("Fase 10 · Lote 24 · item 2/6: o programa") == "2/6"
    assert tester.item_do_assunto("sem item") is None


# ── testar um commit (à mão) ────────────────────────────────────────────────


def test_testar_passa_numa_copia_com_espaco_e_acento_e_a_copia_sai(tmp_path, base_copias):
    raiz = _repo(tmp_path / "pasta com espaço e ação")
    commit = _git(raiz, "rev-parse", "HEAD")
    est = tester.Tester(raiz, tmp_path / "estado", _cfg([f"{PY} parte.py um", f"{PY} parte.py dois"], juntas=2),
                        notas="bridge-notes", base_copias=base_copias).testar(commit)  # fmt: skip
    c = est["commits"][-1]
    assert c["veredicto"] == tester.PASSOU and est["situacao"] == tester.PASSOU
    assert [p["estado"] for p in c["partes"]] == [tester.P_PASSOU] * 2 and [p["passaram"] for p in c["partes"]] == [4, 4]
    assert all(Path(p["saida"]).read_text().strip().endswith("4 passed in 0.10s") for p in c["partes"])
    assert _copias(raiz) == [] and list(base_copias.iterdir()) == []  # a cópia saiu
    gravado = json.loads((tmp_path / "estado" / "tester.json").read_text(encoding="utf-8"))
    assert gravado["commits"][-1]["veredicto"] == tester.PASSOU


def test_testar_falha_com_a_parte_e_os_testes(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    commit = _commit(raiz, "codigo.txt", "ruim\n", "Fase 1 · Lote 1 · item 2/3: quebra")
    est = tester.Tester(raiz, tmp_path / "e", _cfg([f"{PY} parte.py um", f"{PY} parte.py dois"]),
                        notas="bridge-notes", base_copias=base_copias).testar(commit)  # fmt: skip
    c = est["commits"][-1]
    assert c["veredicto"] == tester.FALHOU and c["item"] == "2/3"
    um = c["partes"][0]
    assert um["estado"] == tester.P_FALHOU and um["codigo"] == 1 and um["falharam"] == 1
    assert um["testes_falhos"] == ["tests/test_um.py::test_soma"]


def test_comando_que_nao_existe_e_nao_rodou_nunca_passou_nem_falhou(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    est = tester.Tester(raiz, tmp_path / "e", _cfg(["comando-que-nao-existe-xyz --q"]), notas="bridge-notes",
                        base_copias=base_copias).testar(_git(raiz, "rev-parse", "HEAD"))  # fmt: skip
    c = est["commits"][-1]
    assert c["partes"][0]["estado"] == tester.P_NAO_RODOU and c["veredicto"] == tester.NAO_RODOU
    assert est["situacao"] == tester.NAO_RODOU and "não quer dizer que passou" in est["texto"]


def test_projeto_sem_comando_de_testes_diz_que_nada_foi_testado(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    cfg = tester.config_do_projeto({"tester": True, "execucao": {}})
    est = tester.Tester(raiz, tmp_path / "e", cfg, notas="bridge-notes", base_copias=base_copias).testar(
        _git(raiz, "rev-parse", "HEAD"))
    assert est["situacao"] == tester.SEM_TESTES and est["commits"] == [] and "não quer dizer que passou" in est["texto"]
    assert _copias(raiz) == []


def test_parte_que_estoura_o_tempo_e_o_filho_que_nao_morre_sao_encerrados(tmp_path, base_copias):
    import psutil

    raiz = _repo(tmp_path)
    arq_pid = tmp_path / "pid_do_filho.txt"
    est = tester.Tester(raiz, tmp_path / "e", _cfg([f'{PY} teimoso.py "{arq_pid}"'], timeout=4), notas="bridge-notes",
                        base_copias=base_copias).testar(_git(raiz, "rev-parse", "HEAD"))  # fmt: skip
    parte = est["commits"][-1]["partes"][0]
    assert parte["estado"] == tester.P_TEMPO and "tempo limite de 4 s" in parte["motivo"]
    assert est["commits"][-1]["veredicto"] == tester.FALHOU  # tempo esgotado conta como falha
    filho = int(arq_pid.read_text())
    assert not psutil.pid_exists(filho) or psutil.Process(filho).status() == psutil.STATUS_ZOMBIE
    assert est["processos_que_ficaram"] == [] and _copias(raiz) == []


def test_arquivo_fora_do_git_nao_vai_para_a_copia_e_o_preparo_cria(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    usa = "import pathlib, sys; sys.exit(0 if pathlib.Path('dados.txt').exists() else 1)"
    (raiz / "usa.py").write_text(usa, encoding="utf-8")
    commit = _commit(raiz, ".gitignore", "dados.txt\n", "Fase 1 · Lote 1 · item 2/3: ignora")
    (raiz / "dados.txt").write_text("fora do git", encoding="utf-8")
    sem = tester.Tester(raiz, tmp_path / "e1", _cfg([f"{PY} usa.py"]), notas="bridge-notes", base_copias=base_copias)
    est = sem.testar(commit)
    assert est["commits"][-1]["veredicto"] == tester.FALHOU and est["arquivos_fora_do_git"] >= 1
    preparo = f"{PY} -c \"open('dados.txt','w').write('x')\""
    com = tester.Tester(raiz, tmp_path / "e2", _cfg([f"{PY} usa.py"], preparo=preparo), notas="bridge-notes",
                        base_copias=base_copias)  # fmt: skip
    assert com.testar(commit)["commits"][-1]["veredicto"] == tester.PASSOU
    assert _copias(raiz) == []


def test_preparo_que_falha_nao_testa_e_diz(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    est = tester.Tester(raiz, tmp_path / "e", _cfg([f"{PY} parte.py um"], preparo=f"{PY} -c \"import sys; print('pacote x não achado'); sys.exit(3)\""),
                        notas="bridge-notes", base_copias=base_copias).testar(_git(raiz, "rev-parse", "HEAD"))  # fmt: skip
    assert est["situacao"] == tester.PREPARO_FALHOU and "código 3" in est["motivo"] and "pacote x" in est["motivo"]
    assert est["commits"][-1]["veredicto"] is None and _copias(raiz) == []
    assert "nada foi testado" in est["texto"]


# ── o modo do lote ──────────────────────────────────────────────────────────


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


def test_vigiar_espera_o_primeiro_commit_de_codigo_e_nao_testa_commit_so_de_notas(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    v = _Vigia(raiz, pasta, _cfg([f"{PY} parte.py um"]), base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    notas = _commit(raiz, "bridge-notes/andamento.md", "x\n", "Fase 1 · Lote 1 · item 1/3: andamento")
    v.esperar(lambda e: notas in (e.get("so_notas") or []))
    assert v.estado()["commits"] == []
    codigo = _commit(raiz, "codigo.txt", "ruim\n", "Fase 1 · Lote 1 · item 2/3: quebra")
    e = v.esperar(lambda e: e["commits"] and e["commits"][-1]["veredicto"])
    assert e["commits"][-1]["commit"] == codigo and e["situacao"] == tester.FALHOU
    fix = _commit(raiz, "codigo.txt", "bom\n", "Fase 1 · Lote 1 · item 2/3: corrige")
    # o tester vê só o último commit de cada olhada: o das notas sai depois de a correção ser vista
    v.esperar(lambda e: any(x["commit"] == fix for x in e["commits"]))
    so_notas = _commit(raiz, "bridge-notes/andamento.md", "y\n", "Fase 1 · Lote 1 · item 2/3: andamento")
    e = v.esperar(lambda e: e["commits"][-1]["commit"] == fix and e["commits"][-1]["veredicto"])
    assert e["situacao"] == tester.PASSOU and e["ultimo_commit_codigo"] == fix
    v.esperar(lambda e: so_notas in (e.get("so_notas") or []))
    final = v.parar()
    assert final["fim"] and final["situacao"] == tester.PASSOU and _copias(raiz) == []
    assert final["encerrado_por"] == "fim do lote"


def test_dois_commits_seguidos_o_primeiro_fica_sem_veredicto_e_a_falha_vai_primeiro(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    partes = [f"{PY} parte.py dois 2", f"{PY} parte.py um 0", f"{PY} parte.py tres 0"]
    v = _Vigia(raiz, pasta, _cfg(partes), base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    a = _commit(raiz, "codigo.txt", "ruim\n", "Fase 1 · Lote 1 · item 2/3: a")
    v.esperar(lambda e: e["commits"] and e["commits"][-1]["veredicto"] == tester.FALHOU)
    b = _commit(raiz, "codigo.txt", "ruim \n", "Fase 1 · Lote 1 · item 2/3: b")  # ainda ruim (strip)
    v.esperar(lambda e: e["commits"][-1]["commit"] == b and any(p["estado"] == tester.RODANDO for p in e["commits"][-1]["partes"]))
    c = _commit(raiz, "codigo.txt", "bom\n", "Fase 1 · Lote 1 · item 2/3: c")  # logo depois do b
    e = v.esperar(lambda e: e["commits"][-1]["commit"] == c and e["commits"][-1]["veredicto"])
    por_commit = {x["commit"]: x for x in e["commits"]}
    assert por_commit[b]["veredicto"] is None and "não testado" in por_commit[b]["motivo"]
    assert any(p["estado"] == tester.P_MOVIDA for p in por_commit[b]["partes"])
    assert por_commit[b]["ordem"][0] == 2  # a parte que falhou no a vai primeiro
    assert por_commit[c]["veredicto"] == tester.PASSOU and por_commit[a]["veredicto"] == tester.FALHOU
    v.parar()
    assert _copias(raiz) == []


def test_parar_no_meio_encerra_as_partes_tira_a_copia_e_nao_parece_passou(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    v = _Vigia(raiz, pasta, _cfg([f"{PY} parte.py um 60"]), base_copias, continuacao=True)
    v.esperar(lambda e: e["commits"] and e["commits"][-1]["partes"][0]["estado"] == tester.RODANDO)
    (pasta / "parar").write_text("x")  # o Parar do operador
    v.th.join(60)
    e = v.estado()
    assert e["situacao"] == tester.ENCERRADO and "não testado" in e["motivo"] and e["encerrado_por"] == "Parar"
    assert e["commits"][-1]["veredicto"] is None and e["commits"][-1]["partes"][0]["estado"] == tester.P_INTERROMPIDA
    assert _copias(raiz) == [] and list(base_copias.iterdir()) == []


def test_executor_morto_encerra_o_tester(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    morto = subprocess.Popen([sys.executable, "-c", "pass"])
    morto.wait()
    t = tester.Tester(raiz, tmp_path / "exec", _cfg([f"{PY} parte.py um"]), ident="x", pid_pai=morto.pid,
                      notas="bridge-notes", base_copias=base_copias)  # fmt: skip
    e = t.rodar()
    assert e["encerrado_por"] == "o executor não existe mais" and _copias(raiz) == []


def test_sobras_de_outra_execucao_sao_vistas_e_tiradas(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    execucoes = tmp_path / "execucoes"
    (execucoes / "20270101-000000-000009").mkdir(parents=True)
    sobra = base_copias / "ab-tester-20270101-000000-000009-1"
    _git(raiz, "worktree", "add", "--detach", str(sobra), "HEAD")
    achadas = tester.sobras(raiz, execucoes)
    assert [Path(x["caminho"]).name for x in achadas] == [sobra.name] and achadas[0]["execucao"] == "20270101-000000-000009"
    t = tester.Tester(raiz, execucoes / "20270101-000000-000010", _cfg(["x"]), ident="20270101-000000-000010",
                      notas="bridge-notes", base_copias=base_copias)  # fmt: skip
    assert [Path(x).name for x in t.limpar_sobras()] == [sobra.name]
    assert tester.sobras(raiz, execucoes) == [] and not sobra.exists()


# ── o --esperar ─────────────────────────────────────────────────────────────


def test_esperar_volta_com_o_veredicto_e_anota_quanto_esperou(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    v = _Vigia(raiz, pasta, _cfg([f"{PY} parte.py um 1"]), base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    _commit(raiz, "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 3/3: fim")
    linhas: list[str] = []
    assert tester.esperar(pasta, raiz, 60, intervalo_s=0.2, saida=linhas.append, notas="bridge-notes") == 0
    assert linhas[0].startswith("tester: passou")
    _commit(raiz, "bridge-notes/ponte.md", "bilhete\n", "Fase 1 · Lote 1 · item 3/3: bilhete")  # só notas: vale o anterior
    assert tester.esperar(pasta, raiz, 60, intervalo_s=0.2, saida=linhas.append, notas="bridge-notes") == 0
    assert len(tester.esperas(pasta)) == 2
    v.parar()


def test_esperar_perto_do_limite_diz_que_ainda_esta_testando(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    pasta = tmp_path / "exec"
    v = _Vigia(raiz, pasta, _cfg([f"{PY} parte.py um 30"]), base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    _commit(raiz, "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 3/3: fim")
    linhas: list[str] = []
    assert tester.esperar(pasta, raiz, 3, intervalo_s=0.2, saida=linhas.append, notas="bridge-notes") == 2
    assert "ainda testando" in linhas[0] and "não quer dizer que passou" in linhas[0]
    v.parar()


def test_esperar_sem_tester_e_sem_commit_de_codigo_nunca_diz_passou(tmp_path, base_copias):
    raiz = _repo(tmp_path)
    linhas: list[str] = []
    assert tester.esperar(tmp_path / "nada", raiz, 5, intervalo_s=0.2, saida=linhas.append, notas="bridge-notes") == 3
    assert "sem tester" in linhas[0]
    pasta = tmp_path / "exec"
    v = _Vigia(raiz, pasta, _cfg([f"{PY} parte.py um"]), base_copias)
    v.esperar(lambda e: e["situacao"] == tester.ESPERANDO_COMMIT)
    assert tester.esperar(pasta, raiz, 30, intervalo_s=0.2, saida=linhas.append, notas="bridge-notes") == 3
    assert "nada a testar" in linhas[1] and "não quer dizer que passou" in linhas[1]
    v.parar()


def test_linha_de_comando_testar_a_mao(tmp_path):
    raiz = _repo(tmp_path)
    ab = raiz / "auto-bridge"
    ab.mkdir()
    (ab / "bridge-notes").mkdir()
    (ab / "bridge.yaml").write_text(
        'projeto:\n  nome: "t"\n  pasta: ".."\nmcp:\n  servidor: "s"\n  prefixo_tools: "p_"\n'
        f"tester: false\nexecucao:\n  partes_testes: ['{PY} parte.py um', '{PY} parte.py dois']\n  partes_juntas: 2\n",
        encoding="utf-8")  # fmt: skip
    amb = {**os.environ, configuracao.VARIAVEL: str(ab / "bridge.yaml")}
    r = subprocess.run([sys.executable, str(RAIZ / "tools-bridge" / "tester" / "tester.py"), "testar", "--pasta", str(tmp_path / "e")],
                       cwd=raiz, env=amb, capture_output=True, text=True, encoding="utf-8", timeout=300)  # fmt: skip
    assert r.returncode == 0, r.stdout + r.stderr
    assert "veredicto: passou" in r.stdout and "partes juntas: 2" in r.stdout and _copias(raiz) == []


# ── as partes mudadas no meio do lote ───────────────────────────────────────


def _yaml_partes(*partes: str, comentario: str = "") -> str:
    return ("tester: true\nexecucao:\n" + (f"  # {comentario}\n" if comentario else "")
            + "  partes_testes:\n" + "".join(f"    - '{p}'\n" for p in partes))  # fmt: skip


def _com_bridge_yaml(tmp_path, *partes: str) -> tuple[Path, Path]:
    raiz = _repo(tmp_path)
    arq = raiz / "bridge.yaml"
    _commit(raiz, "bridge.yaml", _yaml_partes(*partes), "Fase 1 · Lote 1 · item 1/3: bridge.yaml")
    return raiz, arq


def test_partes_mudadas_no_commit_avisam_sem_mudar_as_do_lote(tmp_path):
    raiz, arq = _com_bridge_yaml(tmp_path, "pytest tests/a", "pytest tests/b")
    t = tester.Tester(raiz, tmp_path / "e", _cfg(["pytest tests/a", "pytest tests/b"]), notas="bridge-notes", arquivo_config=arq)
    c = _commit(raiz, "bridge.yaml", _yaml_partes("pytest tests/a", "pytest tests/c"), "Fase 1 · Lote 1 · item 2/3: partes")
    t.conferir_partes(c)
    pm = tester.ler_json(tmp_path / "e" / "tester.json")["partes_mudadas"]
    assert pm["commit"] == c and pm["entraram"] == ["pytest tests/c"] and pm["sairam"] == ["pytest tests/b"]
    assert pm["texto"] == (f"o commit {c[:7]} mudou as partes do tester no bridge.yaml (entraram 1: pytest tests/c · "
                           "saíram 1: pytest tests/b): esta Sprint segue com as 2 partes do começo; as novas valem na próxima Sprint")  # fmt: skip
    assert t.cfg.partes == ["pytest tests/a", "pytest tests/b"]
    volta = _commit(raiz, "bridge.yaml", _yaml_partes("pytest tests/a", "pytest tests/b"), "Fase 1 · Lote 1 · item 2/3: volta")
    t.conferir_partes(volta)
    assert tester.ler_json(tmp_path / "e" / "tester.json")["partes_mudadas"] is None


def test_bridge_yaml_mudado_so_no_comentario_nao_avisa(tmp_path):
    raiz, arq = _com_bridge_yaml(tmp_path, "pytest tests/a")
    t = tester.Tester(raiz, tmp_path / "e", _cfg(["pytest tests/a"]), notas="bridge-notes", arquivo_config=arq)
    c = _commit(raiz, "bridge.yaml", _yaml_partes("pytest tests/a", comentario="só um comentário"), "Fase 1 · Lote 1 · item 2/3: c")
    t.conferir_partes(c)
    assert t.estado["partes_mudadas"] is None


def test_commits_depois_do_que_mudou_as_partes_nao_regravam_o_aviso(tmp_path):
    raiz, arq = _com_bridge_yaml(tmp_path, "pytest tests/a", "pytest tests/b")
    t = tester.Tester(raiz, tmp_path / "e", _cfg(["pytest tests/a", "pytest tests/b"]), notas="bridge-notes", arquivo_config=arq)
    antes = _git(raiz, "rev-parse", "HEAD")
    x = _commit(raiz, "bridge.yaml", _yaml_partes("pytest tests/a", "pytest tests/c"), "Fase 1 · Lote 1 · item 2/3: partes")
    t.conferir_partes(x, antes)
    gravado = (tmp_path / "e" / "tester.json").read_bytes()
    y = _commit(raiz, "codigo.txt", "y\n", "Fase 1 · Lote 1 · item 2/3: y")
    t.conferir_partes(y, x)
    z = _commit(raiz, "codigo.txt", "z\n", "Fase 1 · Lote 1 · item 3/3: z")
    t.conferir_partes(z, y)
    t.conferir_partes(z)  # sem o último visto (o testar à mão): o mesmo
    pm = tester.ler_json(tmp_path / "e" / "tester.json")["partes_mudadas"]
    assert pm["commit"] == x and pm["curto"] == x[:7] and pm["texto"].startswith(f"o commit {x[:7]} mudou as partes")
    assert (tmp_path / "e" / "tester.json").read_bytes() == gravado  # nem regravado


def test_dois_commits_entre_duas_voltas_o_aviso_traz_o_que_mudou(tmp_path):
    raiz, arq = _com_bridge_yaml(tmp_path, "pytest tests/a", "pytest tests/b")
    t = tester.Tester(raiz, tmp_path / "e", _cfg(["pytest tests/a", "pytest tests/b"]), notas="bridge-notes", arquivo_config=arq)
    antes = _git(raiz, "rev-parse", "HEAD")
    x = _commit(raiz, "bridge.yaml", _yaml_partes("pytest tests/a", "pytest tests/c"), "Fase 1 · Lote 1 · item 2/3: partes")
    c = _commit(raiz, "bridge.yaml", _yaml_partes("pytest tests/c", "pytest tests/a", comentario="só a ordem e um comentário"),
                "Fase 1 · Lote 1 · item 2/3: ordem")  # fmt: skip
    y = _commit(raiz, "codigo.txt", "y\n", "Fase 1 · Lote 1 · item 2/3: y")
    t.conferir_partes(y, antes)
    pm = t.estado["partes_mudadas"]
    assert pm["commit"] == x and c != x and pm["entraram"] == ["pytest tests/c"] and pm["sairam"] == ["pytest tests/b"]


def test_outra_mudanca_nas_partes_da_aviso_novo_com_o_commit_dela(tmp_path):
    raiz, arq = _com_bridge_yaml(tmp_path, "pytest tests/a", "pytest tests/b")
    t = tester.Tester(raiz, tmp_path / "e", _cfg(["pytest tests/a", "pytest tests/b"]), notas="bridge-notes", arquivo_config=arq)
    x = _commit(raiz, "bridge.yaml", _yaml_partes("pytest tests/a", "pytest tests/c"), "Fase 1 · Lote 1 · item 2/3: partes")
    t.conferir_partes(x)
    y = _commit(raiz, "codigo.txt", "y\n", "Fase 1 · Lote 1 · item 2/3: y")
    t.conferir_partes(y, x)
    w = _commit(raiz, "bridge.yaml", _yaml_partes("pytest tests/a", "pytest tests/d"), "Fase 1 · Lote 1 · item 3/3: de novo")
    t.conferir_partes(w, y)
    pm = t.estado["partes_mudadas"]
    assert pm["commit"] == w and pm["entraram"] == ["pytest tests/d"] and pm["texto"].startswith(f"o commit {w[:7]} mudou")
    volta = _commit(raiz, "bridge.yaml", _yaml_partes("pytest tests/b", "pytest tests/a"), "Fase 1 · Lote 1 · item 3/3: volta")
    t.conferir_partes(volta, w)  # de volta às do começo, noutra ordem: o aviso sai
    assert t.estado["partes_mudadas"] is None


def test_partes_so_reordenadas_nao_avisam(tmp_path):
    raiz, arq = _com_bridge_yaml(tmp_path, "pytest tests/a", "pytest tests/b")
    t = tester.Tester(raiz, tmp_path / "e", _cfg(["pytest tests/a", "pytest tests/b"]), notas="bridge-notes", arquivo_config=arq)
    antes = _git(raiz, "rev-parse", "HEAD")
    r = _commit(raiz, "bridge.yaml", _yaml_partes("pytest tests/b", "pytest tests/a"), "Fase 1 · Lote 1 · item 2/3: ordem")
    t.conferir_partes(r, antes)
    assert t.estado["partes_mudadas"] is None and not (tmp_path / "e" / "tester.json").exists()


def test_comando_testes_mudado_sem_partes_avisa(tmp_path):
    raiz = _repo(tmp_path)
    arq = raiz / "bridge.yaml"
    _commit(raiz, "bridge.yaml", "tester: true\nexecucao:\n  comando_testes: 'pytest'\n", "Fase 1 · Lote 1 · item 1/3: y")
    t = tester.Tester(raiz, tmp_path / "e", _cfg(["pytest"]), notas="bridge-notes", arquivo_config=arq)
    c = _commit(raiz, "bridge.yaml", "tester: true\nexecucao:\n  comando_testes: 'pytest -x'\n", "Fase 1 · Lote 1 · item 2/3: y")
    t.conferir_partes(c)
    assert t.estado["partes_mudadas"]["entraram"] == ["pytest -x"] and t.estado["partes_mudadas"]["sairam"] == ["pytest"]


def test_partes_lidas_do_commit_nunca_do_disco(tmp_path):
    raiz, arq = _com_bridge_yaml(tmp_path, "pytest tests/a")
    t = tester.Tester(raiz, tmp_path / "e", _cfg(["pytest tests/a"]), notas="bridge-notes", arquivo_config=arq)
    arq.write_text(_yaml_partes("pytest tests/a", "pytest tests/z"), encoding="utf-8")  # gravando, sem commit
    t.conferir_partes(_git(raiz, "rev-parse", "HEAD"))
    assert t.estado["partes_mudadas"] is None
    sem_arquivo = tester.Tester(raiz, tmp_path / "e2", _cfg(["pytest tests/a"]), notas="bridge-notes")
    sem_arquivo.conferir_partes(_git(raiz, "rev-parse", "HEAD"))  # sem o bridge.yaml dito: nada a conferir
    assert sem_arquivo.estado["partes_mudadas"] is None


def test_vigiar_avisa_as_partes_mudadas_no_esperar(tmp_path, base_copias):
    raiz, arq = _com_bridge_yaml(tmp_path, f"{PY} parte.py um")
    pasta = tmp_path / "exec"
    t = tester.Tester(raiz, pasta, _cfg([f"{PY} parte.py um"]), ident="20270101-000000-000002", notas="bridge-notes",
                      base_copias=base_copias, arquivo_config=arq)  # fmt: skip
    th = threading.Thread(target=t.rodar, daemon=True)
    th.start()
    try:
        t0 = time.monotonic()
        while tester.ler_json(pasta / "tester.json").get("situacao") != tester.ESPERANDO_COMMIT:
            assert time.monotonic() - t0 < 60
            time.sleep(0.2)
        c = _commit(raiz, "bridge.yaml", _yaml_partes(f"{PY} parte.py um", f"{PY} parte.py dois"), "Fase 1 · Lote 1 · item 2/3: p")
        linhas: list[str] = []
        assert tester.esperar(pasta, raiz, 60, intervalo_s=0.2, saida=linhas.append, notas="bridge-notes") == 0
        assert linhas[0].startswith("tester: passou") and f"aviso: o commit {c[:7]} mudou as partes" in linhas[0]
        e = tester.ler_json(pasta / "tester.json")
        assert len(e["commits"][-1]["partes"]) == 1 and e["partes_mudadas"]["entraram"] == [f"{PY} parte.py dois"]
    finally:
        (pasta / tester.ARQUIVO_PARAR).write_text("x")
        th.join(60)
    assert _copias(raiz) == []


def test_execucao_rodando_e_o_executor_vivo_conferem_a_hora_de_inicio(tmp_path):
    """O pid vivo de outro programa (a hora de início não bate) não é o executor; sem a hora (execução antiga), só o pid."""
    import psutil

    pasta = tmp_path / "exec"
    pasta.mkdir()
    inicio = psutil.Process().create_time()
    (pasta / "estado.json").write_text(json.dumps({"estado": "rodando", "pid": os.getpid()}), encoding="utf-8")
    assert tester.execucao_rodando(pasta)
    (pasta / "estado.json").write_text(json.dumps({"estado": "rodando", "pid": os.getpid(), "pid_inicio": inicio - 100}),
                                       encoding="utf-8")  # fmt: skip
    assert not tester.execucao_rodando(pasta)
    (pasta / "estado.json").write_text(json.dumps({"estado": "rodando", "pid": os.getpid(), "pid_inicio": inicio}),
                                       encoding="utf-8")  # fmt: skip
    assert tester.execucao_rodando(pasta)
    assert tester.processo_vivo(os.getpid(), inicio) and not tester.processo_vivo(os.getpid(), inicio - 100)
