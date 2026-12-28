"""O lote não abre janela: o executor nasce com um console próprio e escondido, herdado por tudo o que ele abre.

Teste por risco, com processos de verdade no Windows: a ponte.lancar_executor de verdade, com uma sonda no lugar do
executor.py. A sonda pergunta ao Windows pelo próprio console (GetConsoleWindow, GetConsoleProcessList) e abre um
filho sem flag nenhuma, como o Agent SDK abre o claude.exe e o executor abre o git. Sem console (o jeito antigo), o
filho ganhava um console novo e visível, e o Windows Terminal abria uma janela na frente das outras. Também: o
executor segue vivo com o processo que o lançou já encerrado, e o Parar (encerrar_arvore) encerra a árvore toda.
Fora do Windows, os testes são pulados.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import configuracao
import pytest
from conftest import escrever_bridge_yaml

import ponte

SO_WINDOWS = pytest.mark.skipif(sys.platform != "win32", reason="o console e as janelas são do Windows")

# a sonda: grava em <pasta>/sonda.json o console dela e o do filho; com "esperar", fica viva até o arquivo "sair"
SONDA = r'''
import ctypes, json, os, subprocess, sys, time
from pathlib import Path
k, u = ctypes.windll.kernel32, ctypes.windll.user32
pasta = Path(sys.argv[1])
def console():
    a = (ctypes.c_uint32 * 64)()
    n = k.GetConsoleProcessList(a, 64)
    h = k.GetConsoleWindow()
    return {"janela": h, "visivel": bool(h and u.IsWindowVisible(h)), "processos": sorted(a[:n]) if n else []}
FILHO = ("import ctypes,json,sys;k,u=ctypes.windll.kernel32,ctypes.windll.user32;a=(ctypes.c_uint32*64)();n=k.GetConsoleProcessList(a,64);"
         "h=k.GetConsoleWindow();print(json.dumps({'janela':h,'visivel':bool(h and u.IsWindowVisible(h)),'processos':sorted(a[:n]) if n else []}))")
filho = subprocess.run([sys.executable, "-c", FILHO], capture_output=True, text=True)  # sem flag nenhuma, como o Agent SDK
dados = {"pid": os.getpid(), "pai": os.getppid(), "eu": console(), "filho": json.loads(filho.stdout or "null")}
neto = None
if (pasta / "esperar").exists():
    neto = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    dados["neto"] = neto.pid
(pasta / "sonda.json").write_text(json.dumps(dados), encoding="utf-8")
while (pasta / "esperar").exists() and not (pasta / "sair").exists():
    (pasta / "batida").write_text(str(time.time()), encoding="utf-8")
    time.sleep(0.2)
'''


@pytest.fixture()
def repo(tmp_path, monkeypatch):
    """Um auto-bridge temporário: a ponte (e quem ela lança, pelo ambiente) usa este bridge.yaml."""
    raiz = tmp_path / "ab"
    arq = escrever_bridge_yaml(raiz)
    monkeypatch.setenv(configuracao.VARIAVEL, str(arq))
    monkeypatch.setattr(ponte, "_config", configuracao.carregar(arq))
    return raiz


@pytest.fixture()
def sonda(repo, tmp_path, monkeypatch):
    """A ponte de verdade, com a sonda no lugar do executor.py; devolve a pasta onde ela grava."""
    arq = tmp_path / "sonda.py"
    arq.write_text(SONDA, encoding="utf-8")
    monkeypatch.setattr(ponte, "EXECUTOR", arq)
    pasta = tmp_path / "execucao"
    pasta.mkdir()
    return pasta


def _esperar_arquivo(arq: Path, prazo_s: float = 30) -> dict:
    fim = time.monotonic() + prazo_s
    while time.monotonic() < fim:
        try:
            return json.loads(arq.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            time.sleep(0.1)
    raise AssertionError(f"a sonda não gravou {arq.name} em {prazo_s:g} s")


def _vivo(pid: int) -> bool:
    import psutil

    try:
        return psutil.Process(pid).status() != psutil.STATUS_ZOMBIE
    except psutil.Error:
        return False


@SO_WINDOWS
def test_as_flags_pedem_console_escondido_e_nunca_sem_console():
    f = ponte.flags_destacado()
    assert f & subprocess.CREATE_NO_WINDOW and f & subprocess.CREATE_NEW_PROCESS_GROUP and f & subprocess.CREATE_BREAKAWAY_FROM_JOB
    assert not f & subprocess.DETACHED_PROCESS  # sem console, cada filho de console ganhava uma janela visível
    assert not f & subprocess.CREATE_NEW_CONSOLE


@SO_WINDOWS
def test_o_executor_e_o_filho_sem_flag_dividem_um_console_escondido(sonda):
    pid = ponte.lancar_executor(sonda)
    d = _esperar_arquivo(sonda / "sonda.json")
    eu, filho = d["eu"], d["filho"]
    assert eu["visivel"] is False and eu["processos"] and d["pid"] in eu["processos"], d  # tem console, e ele não aparece
    assert filho is not None and filho["visivel"] is False, d  # o filho aberto sem flag não aparece
    assert d["pid"] in filho["processos"], d  # e usa o mesmo console do executor (não ganhou um novo)
    assert pid in (d["pid"], d["pai"]), d  # o lançador do .venv abre o Python de verdade como filho


@SO_WINDOWS
def test_o_executor_segue_vivo_com_quem_o_lancou_encerrado_e_o_parar_encerra_tudo(sonda, repo):
    (sonda / "esperar").write_text("", encoding="utf-8")
    # quem lança é outro processo, que sai logo depois (como o servidor da ponte quando o Claude Desktop fecha)
    codigo = ("import os,sys;sys.path.insert(0,{p!r});import ponte,configuracao;from pathlib import Path;"
              "ponte.EXECUTOR=Path({e!r});print(ponte.lancar_executor(Path({s!r})))").format(
        p=str(Path(ponte.__file__).parent), e=str(ponte.EXECUTOR), s=str(sonda))  # fmt: skip
    r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, timeout=60, cwd=str(repo),
                       creationflags=subprocess.CREATE_NO_WINDOW)  # fmt: skip
    assert r.returncode == 0, r.stderr
    pid = int(r.stdout.strip().splitlines()[-1])
    d = _esperar_arquivo(sonda / "sonda.json")
    fim = time.monotonic() + 15  # a sonda grava o sonda.json antes da primeira batida: com a máquina carregada, o intervalo aparece
    while not (sonda / "batida").exists() and time.monotonic() < fim:
        time.sleep(0.05)
    b1 = (sonda / "batida").read_text(encoding="utf-8")
    time.sleep(1.0)
    assert _vivo(d["pid"]) and (sonda / "batida").read_text(encoding="utf-8") != b1, d  # o lançador saiu; o executor segue
    try:
        ponte.encerrar_arvore(pid)  # o Parar: o executor e tudo o que ele abriu
        fim = time.monotonic() + 15
        while time.monotonic() < fim and any(_vivo(x) for x in (pid, d["pid"], d["neto"])):
            time.sleep(0.1)
        assert not any(_vivo(x) for x in (pid, d["pid"], d["neto"])), d
    finally:
        (sonda / "sair").write_text("", encoding="utf-8")
        for x in (pid, d.get("pid"), d.get("neto")):
            if x and _vivo(x):
                ponte.encerrar_arvore(x)
