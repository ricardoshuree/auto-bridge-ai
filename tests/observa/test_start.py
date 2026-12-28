"""O start.ps1 da raiz, rodado de verdade no Windows PowerShell 5.1.

Teste por risco (encerra processo): outro programa na porta não é encerrado; observa de outra pasta não
é encerrado; start duas vezes não sobe dois; stop sem nada no ar; opção desconhecida não faz nada.
Cada teste monta uma raiz temporária: cópia do start.ps1 e de tools-bridge\\observa\\ (o log fica nela),
junções para tools-bridge\\ponte, checagens e .venv, e um bridge.yaml com uma porta livre (nunca a 8701).
Nenhum teste usa --rede (não abre 0.0.0.0 nem provoca o aviso do firewall) e todo start leva
--sem-navegador. No fim, o que subiu é parado e as junções são desfeitas (só o link, nunca o alvo)."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PYTHON_VENV = RAIZ / "tools-bridge" / ".venv" / "Scripts" / "python.exe"
pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or not PYTHON_VENV.is_file() or shutil.which("powershell") is None,
    reason="start.ps1 é do Windows e precisa do tools-bridge\\.venv",
)


def porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]
    assert porta != 8701
    return porta


def _junção(link: Path, alvo: Path) -> None:
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(alvo)], capture_output=True, text=True, errors="replace", check=False)
    assert r.returncode == 0, r.stdout + r.stderr


class Raiz:
    """Uma raiz de auto-bridge temporária com o start.ps1 e o observa."""

    def __init__(self, pasta: Path, porta: int | None, nome: str, linha_porta: str | None = None):
        self.pasta, self.porta, self.nome = pasta, porta, nome
        (pasta / "bridge-notes" / "placares").mkdir(parents=True)
        (pasta / "bridge-notes" / "ponte.md").write_text("# ponte\n", encoding="utf-8")
        (pasta / "bridge-notes" / "andamento.md").write_text("# andamento\n", encoding="utf-8")
        tb = pasta / "tools-bridge"
        (tb / "observa").mkdir(parents=True)
        for arq in ("observa.py", "ao_vivo.py", "ajustes.py", "quadro.py", "terminal.py", "observa.html"):
            shutil.copy2(RAIZ / "tools-bridge" / "observa" / arq, tb / "observa" / arq)
        self.juncoes = [tb / n for n in ("ponte", "checagens", ".venv")]
        for j in self.juncoes:
            _junção(j, RAIZ / "tools-bridge" / j.name)
        for arq in ("start.ps1", "doctor.ps1"):
            shutil.copy2(RAIZ / arq, pasta / arq)
        linha = linha_porta if linha_porta is not None else f"  porta_observa: {porta}"
        (pasta / "bridge.yaml").write_text(
            f'projeto:\n  nome: "{nome}"\n  pasta: "."\nmcp:\n  servidor: "ponte-t"\n  prefixo_tools: "ponte_t_"\n'
            f"execucao:\n{linha}\n",
            encoding="utf-8",
        )
        self.observa_py = str(tb / "observa" / "observa.py").lower()

    def rodar(self, *args: str) -> tuple[int, str]:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(self.pasta / "start.ps1"), *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90, check=False,
        )  # fmt: skip
        return r.returncode, r.stdout + r.stderr

    def doctor_porta_observa(self) -> str:
        """A linha do doctor.ps1 desta raiz sobre a porta_observa."""
        r = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(self.pasta / "doctor.ps1")],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, check=False,
        )  # fmt: skip
        return next((linha for linha in r.stdout.splitlines() if "porta_observa" in linha), "")

    def processos(self) -> int:
        """Quantos processos têm o observa.py desta raiz na linha de comando (cmd, lançador do .venv e python)."""
        cmd = ("@(Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -and "
               f"$_.CommandLine.ToLower().Contains('{self.observa_py}') }}).Count")  # fmt: skip
        r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, check=False)
        return int(r.stdout.strip() or 0)

    def desmontar(self) -> None:
        if saude(self.porta) and self.processos():
            self.rodar("stop")
        for j in self.juncoes:
            if j.exists() or os.path.lexists(j):
                os.rmdir(j)  # desfaz só a junção; o alvo fica intacto


def saude(porta: int | None) -> dict | None:
    if porta is None:
        return None
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
            f"http://127.0.0.1:{porta}/api/saude", timeout=2
        ) as r:
            return json.loads(r.read())
    except OSError:
        return None


def escutas(porta: int) -> int:
    r = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, errors="replace", check=False)
    return sum(1 for linha in r.stdout.splitlines()
               if len(p := linha.split()) >= 4 and p[1].endswith(f":{porta}") and p[3].upper() in ("LISTENING", "ESCUTANDO"))  # fmt: skip


@pytest.fixture()
def raizes(tmp_path):
    criadas: list[Raiz] = []

    def nova(nome: str, porta: int | None, **kw) -> Raiz:
        r = Raiz(tmp_path / nome, porta, nome, **kw)
        criadas.append(r)
        return r

    yield nova
    for r in criadas:
        r.desmontar()


# ── Uso ──────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("args", [["--xyz"], ["start", "--porta", "1"], ["-n"], ["-n", "0"], ["stop", "-Xyz"], ["iniciar"]])
def test_opcao_desconhecida_da_erro_com_o_uso_e_nao_faz_nada(raizes, args):
    r = raizes("teste-uso", porta_livre())
    codigo, saida = r.rodar(*args)
    assert codigo == 2 and "uso: .\\start.ps1 [start|stop|restart|status|logs]" in saida
    assert "opção desconhecida" in saida  # com acento: a codificação vem antes da leitura dos argumentos
    assert saude(r.porta) is None and not (r.pasta / "tools-bridge" / "observa" / ".observa.log").exists()


def test_stop_sem_nada_no_ar(raizes):
    r = raizes("teste-stop", porta_livre())
    codigo, saida = r.rodar("stop")
    assert codigo == 0 and f"Nada no ar na porta {r.porta}" in saida
    codigo, saida = r.rodar("status")
    assert codigo == 0 and "Parado" in saida


@pytest.mark.parametrize("linha", ["  porta_observa: null", "  porta_reservada: null"])
def test_porta_null_ou_ausente_e_a_8701(raizes, linha):
    """Só o status (lê; nada sobe na 8701)."""
    r = raizes("teste-8701", None, linha_porta=linha)
    codigo, saida = r.rodar("status")
    assert "porta 8701" in saida, saida


def test_porta_invalida_no_bridge_yaml(raizes):
    r = raizes("teste-porta", None, linha_porta="  porta_observa: oito")
    codigo, saida = r.rodar("start", "--sem-navegador")
    assert codigo == 1 and "execucao.porta_observa do bridge.yaml é 'oito'" in saida


# ── start, start de novo, status, logs e stop ────────────────────────────────


def test_start_duas_vezes_sobe_um_so_e_stop_para_so_ele(raizes):
    r = raizes("teste-a", porta_livre())
    codigo, saida = r.rodar("-SemNavegador")  # sem comando = start; -SemNavegador também vale
    assert codigo == 0 and "Subiu o observa · teste-a" in saida, saida
    assert f"http://127.0.0.1:{r.porta}/" in saida and "navegador: não abri (--sem-navegador)" in saida
    s1 = saude(r.porta)
    assert s1 and s1["app"] == "observa" and s1["projeto"] == "teste-a" and s1["pagina_vista_ha_s"] is None
    n1 = r.processos()
    codigo, saida = r.rodar("start", "--sem-navegador")
    assert codigo == 0 and "já está no ar" in saida and "não subi outro" in saida, saida
    assert saude(r.porta)["pid"] == s1["pid"] and escutas(r.porta) == 1 and r.processos() == n1
    codigo, saida = r.rodar("start", "--rede", "--sem-navegador")  # no ar sem rede: não muda nada
    assert codigo == 1 and "restart --rede" in saida and saude(r.porta)["rede"] is False
    codigo, saida = r.rodar("status")
    assert codigo == 0 and f"No ar: observa · teste-a (pid {s1['pid']}" in saida and "página vista nunca" in saida
    codigo, saida = r.rodar("logs", "-n", "200")
    assert codigo == 0 and "── start.ps1 ·" in saida and f"porta {r.porta}" in saida
    codigo, saida = r.rodar("restart", "--sem-navegador")
    s2 = saude(r.porta)
    assert codigo == 0 and f"Parei o observa (pid {s1['pid']}" in saida and s2 and s2["pid"] != s1["pid"], saida
    codigo, saida = r.rodar("stop")
    assert codigo == 0 and f"Parei o observa (pid {s2['pid']}" in saida
    assert saude(r.porta) is None and escutas(r.porta) == 0
    for _ in range(20):  # o lançador do .venv e o cmd saem logo depois do python
        if r.processos() == 0:
            break
        time.sleep(0.25)
    assert r.processos() == 0


# ── O que não é nosso nunca é encerrado ──────────────────────────────────────


def test_outro_programa_na_porta_nao_e_encerrado(raizes):
    r = raizes("teste-outro", porta_livre())
    base = getattr(sys, "_base_executable", sys.executable)  # o python de verdade (o do .venv é um lançador)
    ouvinte = subprocess.Popen(
        [base, "-c", f"import socket,time;s=socket.socket();s.bind(('127.0.0.1',{r.porta}));s.listen();time.sleep(120)"]
    )  # fmt: skip
    try:
        for _ in range(40):
            if escutas(r.porta):
                break
            time.sleep(0.1)
        for args in (["start", "--sem-navegador"], ["stop"], ["restart", "--sem-navegador"], ["status"]):
            codigo, saida = r.rodar(*args)
            assert codigo == 1 and f"porta {r.porta} ocupada por" in saida and f"pid {ouvinte.pid}" in saida, (args, saida)
            assert "Nada foi encerrado" in saida and ouvinte.poll() is None
        assert ouvinte.poll() is None and escutas(r.porta) == 1
    finally:
        ouvinte.kill()
        ouvinte.wait(10)


def test_observa_de_outra_pasta_nao_e_encerrado(raizes):
    porta = porta_livre()
    a, b = raizes("teste-a", porta), raizes("teste-b", porta)
    codigo, saida = a.rodar("start", "--sem-navegador")
    assert codigo == 0, saida
    pid = saude(porta)["pid"]
    for args in (["start", "--sem-navegador"], ["stop"], ["restart", "--sem-navegador"]):
        codigo, saida = b.rodar(*args)
        assert codigo == 1 and "observa do projeto 'teste-a'" in saida and "Nada foi encerrado" in saida, (args, saida)
        assert saude(porta)["pid"] == pid
    assert b.processos() == 0 and a.processos() >= 1
    # doctor: o observa desta pasta → ✅; o de outra pasta na mesma porta → ⚠️ com o dono
    assert a.doctor_porta_observa() == f"✅ porta_observa {porta} com o observa deste projeto no ar (pid {pid}; .\\start.ps1 status)"
    linha_b = b.doctor_porta_observa()
    assert linha_b.startswith(f"⚠️ porta_observa {porta} ocupada por python (pid {pid})"), linha_b
    codigo, saida = a.rodar("stop")
    assert codigo == 0 and saude(porta) is None
