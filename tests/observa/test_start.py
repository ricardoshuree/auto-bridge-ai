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
import tempfile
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
        # todos os .py do observa (um arquivo novo que ele importa entra sozinho) e a página
        for arq in [*(RAIZ / "tools-bridge" / "observa").glob("*.py"), RAIZ / "tools-bridge" / "observa" / "observa.html"]:
            shutil.copy2(arq, tb / "observa" / arq.name)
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


# ── A rede guardada no bridge.yaml (execucao.rede_observa) ───────────────────


@pytest.mark.parametrize(("linha", "mostrado", "aviso"), [
    (None, "desligada", False), ("  rede_observa: false", "desligada", False), ("  rede_observa: true", "ligada", False),
    ("  rede_observa: null", "desligada", False), ("  rede_observa: sim", "desligada", True),
])  # fmt: skip
def test_status_mostra_a_rede_guardada(raizes, linha, mostrado, aviso):
    """Só o status (lê; nada sobe)."""
    porta = porta_livre()
    r = raizes("teste-rede-status", None, linha_porta=f"  porta_observa: {porta}" + (f"\n{linha}" if linha else ""))
    codigo, saida = r.rodar("status")
    assert codigo == 0 and f"rede guardada no bridge.yaml (execucao.rede_observa): {mostrado}" in saida, saida
    assert ("AVISO  execucao.rede_observa do bridge.yaml é 'sim'" in saida) is aviso


def test_rede_ligada_no_arquivo_com_o_observa_no_ar_sem_rede_avisa_e_segue(raizes):
    """O campo é lido no start: com o observa já no ar sem a rede (salvou e não reiniciou), nada muda, a saída avisa
    que falta reiniciar e segue como "já está no ar", com 0 e a página. Com --rede no comando, recusa com 1.
    Nenhuma subida com a rede: nada abre 0.0.0.0."""
    r = raizes("teste-rede-campo", porta_livre())
    codigo, saida = r.rodar("start", "--sem-navegador")
    assert codigo == 0 and saude(r.porta)["rede"] is False, saida
    arq = r.pasta / "bridge.yaml"
    arq.write_text(arq.read_text(encoding="utf-8") + "  rede_observa: true\n", encoding="utf-8")
    codigo, saida = r.rodar("start", "--sem-navegador")
    assert codigo == 0, saida
    assert "AVISO  a rede está ligada no bridge.yaml (execucao.rede_observa), mas o observa está no ar sem ela" in saida
    assert "falta reiniciar. Vale ao reiniciar: .\\start.ps1 restart" in saida and "já está no ar" in saida
    assert f"neste computador: http://127.0.0.1:{r.porta}/" in saida and "navegador: não abri (--sem-navegador)" in saida
    assert "restart --rede" not in saida and saude(r.porta)["rede"] is False
    codigo, saida = r.rodar("start", "--rede", "--sem-navegador")  # o --rede segue valendo, só para aquela subida
    assert codigo == 1 and "restart --rede" in saida


def test_rede_salva_sem_reiniciar_a_entrega_devolve_a_pagina(raizes):
    """O efeito na ponte: ela roda o start.ps1 desta raiz em toda entrega (abrir_pagina, sem --sem-navegador). Com a
    rede salva e o observa no ar sem ela, a entrega devolve o endereço da página, com o aviso, e não "não abriu".
    A página é marcada como vista antes (o /api/ao-vivo desta máquina): o start não abre o navegador."""
    sys.path.insert(0, str(RAIZ / "tools-bridge" / "ponte"))
    import ponte

    r = raizes("teste-rede-ponte", porta_livre())
    codigo, saida = r.rodar("start", "--sem-navegador")
    assert codigo == 0, saida
    arq = r.pasta / "bridge.yaml"
    arq.write_text(arq.read_text(encoding="utf-8") + "  rede_observa: true\n", encoding="utf-8")
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{r.porta}/api/ao-vivo", timeout=10) as resp:
        resp.read()
    pagina = ponte.abrir_pagina(r.pasta / "start.ps1", espera_s=60)
    assert pagina.startswith(f"http://127.0.0.1:{r.porta}/ · navegador: não abri"), pagina
    assert "AVISO  a rede está ligada no bridge.yaml" in pagina and "não abriu" not in pagina


def test_pela_ponte_o_observa_nasce_fora_do_grupo_pelo_caminho_novo(raizes, monkeypatch):
    """Com AUTO_BRIDGE_FORA_DO_GRUPO=1 (só no start que a entrega roda), o observa nasce pelo Win32_Process.Create:
    a árvore dele vem do WmiPrvSE.exe, não de quem rodou o start, e ele não está no grupo do Claude Desktop."""
    sys.path.insert(0, str(RAIZ / "tools-bridge" / "ponte"))
    import grupo
    import psutil

    monkeypatch.setenv("AUTO_BRIDGE_FORA_DO_GRUPO", "1")
    r = raizes("teste-fora-do-grupo", porta_livre())
    codigo, saida = r.rodar("start", "--sem-navegador")
    assert codigo == 0 and "Subiu o observa" in saida and "jeito antigo" not in saida, saida
    pid = saude(r.porta)["pid"]
    acima = [p.name().lower() for p in psutil.Process(pid).parents()]
    assert "wmiprvse.exe" in acima and psutil.Process().pid not in [p.pid for p in psutil.Process(pid).parents()], acima
    assert grupo.conferir(pid)[0] in (grupo.FORA, grupo.SEM_GRUPO)


def test_pela_ponte_com_o_cim_que_nao_responde_o_observa_sobe_do_jeito_antigo_com_o_aviso(raizes, monkeypatch):
    """A reserva do start.ps1: o Invoke-CimMethod trocado por uma função (ela ganha do cmdlet na busca do PowerShell)
    que confere o limite de tempo próprio e falha como o WMI que não responde. O observa sobe como antes, com o aviso."""
    monkeypatch.setenv("AUTO_BRIDGE_FORA_DO_GRUPO", "1")
    r = raizes("teste-cim-reserva", porta_livre())
    falso = ("function Invoke-CimMethod { param([Parameter(ValueFromRemainingArguments = $true)]$Resto, [int]$OperationTimeoutSec,"
             " [string]$ClassName, [string]$MethodName, $Arguments) "
             "throw \"o WMI nao respondeu (limite $OperationTimeoutSec s, teste)\" }; "
             f"& '{r.pasta / 'start.ps1'}' start --sem-navegador; exit $LASTEXITCODE")  # fmt: skip
    p = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", falso], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=90, check=False)  # fmt: skip
    saida = p.stdout + p.stderr
    assert p.returncode == 0 and "Subiu o observa" in saida, saida
    assert "AVISO  o observa sobe do jeito antigo" in saida and "limite 10 s, teste" in saida, saida
    assert saude(r.porta)["pid"]


@pytest.mark.parametrize("bridge", [
    'projeto:\n  nome: "t"\n  pasta: "."\n  rede_observa: true\nexecucao:\n  porta_observa: {porta}\n',
    'rede_observa: true\nprojeto:\n  nome: "t"\n  pasta: "."\nexecucao:\n  porta_observa: {porta}\n',
    'projeto:\n  nome: "t"\n  pasta: "."\nexecucao:\n  porta_observa: {porta}\noutra:\n  rede_observa: true\n',
])  # fmt: skip
def test_rede_observa_so_vale_dentro_de_execucao(raizes, bridge):
    """Como o ajustes.py (cfg["execucao"]["rede_observa"]): a chave em outra seção ou no primeiro nível não conta."""
    porta = porta_livre()
    r = raizes("teste-rede-secao", None)
    (r.pasta / "bridge.yaml").write_text(bridge.format(porta=porta), encoding="utf-8")
    codigo, saida = r.rodar("status")
    assert codigo == 0 and "rede guardada no bridge.yaml (execucao.rede_observa): desligada" in saida, saida


def test_rede_observa_dentro_de_execucao_depois_de_outras_secoes(raizes):
    porta = porta_livre()
    r = raizes("teste-rede-secao-ok", None)
    (r.pasta / "bridge.yaml").write_text(
        f'projeto:\n  nome: "t"\n  pasta: "."\n# comentário\nexecucao:\n  porta_observa: {porta}\n  # rede\n  rede_observa: true\n',
        encoding="utf-8")  # fmt: skip
    codigo, saida = r.rodar("status")
    assert codigo == 0 and "rede guardada no bridge.yaml (execucao.rede_observa): ligada" in saida, saida


# ── O firewall (Write-Firewall): só leitura, pelo objeto COM, como o observa ──
# O firewall de verdade nunca é lido: o New-Object é trocado por uma função que devolve regras de mentira.


def _write_firewall(regras_ps: str, porta: int = 8799) -> str:
    texto = (RAIZ / "start.ps1").read_text(encoding="utf-8-sig")
    inicio = texto.index("function Write-Firewall")
    funcao = texto[inicio:texto.index("\n}", inicio) + 2]
    script = (
        "$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.Encoding]::UTF8\n"
        "function Write-Linha([string]$Texto) { [Console]::Out.WriteLine($Texto) }\n"
        "$meu = (Get-Process -Id $PID).Path\n"
        f"function New-Object {{ param([string]$ComObject) if ($ComObject -ne 'HNetCfg.FwPolicy2') {{ throw 'outro' }}; {regras_ps} }}\n"
        f"{funcao}\nWrite-Firewall {porta} ([pscustomobject]@{{ pid = $PID }})\n"
    )  # fmt: skip
    with tempfile.TemporaryDirectory() as pasta:
        arq = Path(pasta) / "fw.ps1"
        arq.write_text(script, encoding="utf-8-sig")
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(arq)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, check=False)  # fmt: skip
    return r.stdout + r.stderr


def _regra(**kw) -> str:
    base = {"Direction": "1", "Enabled": "$true", "Action": "1", "Protocol": "6", "LocalPorts": "''", "ApplicationName": "$null"}
    base.update(kw)
    return "[pscustomobject]@{" + "; ".join(f"{k} = {v}" for k, v in base.items()) + "}"


def test_firewall_pelo_objeto_com_com_o_criterio_do_observa():
    texto = (RAIZ / "start.ps1").read_text(encoding="utf-8-sig")
    funcao = texto[texto.index("function Write-Firewall"):]
    funcao = funcao[:funcao.index("\n}") + 2]
    codigo = "\n".join(x for x in funcao.splitlines() if not x.strip().startswith("#"))
    assert "HNetCfg.FwPolicy2" in codigo and "Get-NetFirewall" not in codigo
    for trecho in ("$_.Direction -eq 1 -and $_.Enabled -and $_.Action -eq 1", "$_.Protocol -eq 6",
                   "-split ','", "$_.ApplicationName", "-ieq $exe"):  # fmt: skip
        assert trecho in funcao, trecho
    fonte_observa = (RAIZ / "tools-bridge" / "observa" / "observa.py").read_text(encoding="utf-8")
    for trecho in ("HNetCfg.FwPolicy2", "$_.Direction -eq 1 -and $_.Enabled -and $_.Action -eq 1", "$_.Protocol -eq 6",
                   "-split ','", "$_.ApplicationName"):  # fmt: skip  (o mesmo critério do bloco "Acesso pela rede")
        assert trecho in fonte_observa, trecho


@pytest.mark.parametrize(("regras", "esperado"), [
    ("@({r1}, {r2})".format(r1=_regra(LocalPorts="'80,8799'"), r2=_regra()), "há regra de entrada para a porta TCP 8799"),
    ("@({r})".format(r=_regra(Protocol="17", LocalPorts="'8799'")), "nenhuma regra de entrada libera a porta TCP 8799"),
    ("@({r})".format(r=_regra(LocalPorts="'87990'")), "nenhuma regra de entrada libera a porta TCP 8799"),
    ("@({r})".format(r=_regra(Direction="2", LocalPorts="'8799'")), "nenhuma regra de entrada libera"),
    ("@({r})".format(r=_regra(Enabled="$false", LocalPorts="'8799'")), "nenhuma regra de entrada libera"),
    ("@({r})".format(r=_regra(Action="0", LocalPorts="'8799'")), "nenhuma regra de entrada libera"),
    ("@({r})".format(r=_regra(ApplicationName="$meu.ToUpper()")), "há regra de entrada para o programa"),
])  # fmt: skip
def test_firewall_le_as_regras_de_mentira(regras, esperado):
    saida = _write_firewall(f"[pscustomobject]@{{ Rules = {regras} }}")
    assert esperado in saida, saida
    if "nenhuma" in esperado:
        assert "New-NetFirewallRule -DisplayName 'observa auto-bridge 8799'" in saida and "nunca altera o firewall" in saida


def test_firewall_que_nao_le_diz_o_motivo():
    saida = _write_firewall("throw 'acesso negado'")
    assert "firewall: não consegui ler as regras (acesso negado)" in saida, saida


def test_enderecos_pela_rede_mostram_o_ip_antes_do_nome():
    """O Write-Enderecos de verdade, com a rede ligada e um IP de documentação (o nome do computador fica de fora)."""
    texto = (RAIZ / "start.ps1").read_text(encoding="utf-8-sig")
    inicio = texto.index("function Write-Enderecos")
    funcao = texto[inicio:texto.index("\n}", inicio) + 2]
    script = (
        "$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.Encoding]::UTF8\n"
        "function Write-Linha([string]$Texto) { [Console]::Out.WriteLine($Texto) }\n"
        "function Get-IpDaRede { '192.0.2.10' }\n$env:COMPUTERNAME = 'NOME-DE-TESTE'\n"
        f"{funcao}\nWrite-Enderecos ([pscustomobject]@{{ rede = $true }}) 8799\n"
    )  # fmt: skip
    with tempfile.TemporaryDirectory() as pasta:
        arq = Path(pasta) / "end.ps1"
        arq.write_text(script, encoding="utf-8-sig")
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(arq)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, check=False)  # fmt: skip
    linhas = [x.strip() for x in r.stdout.splitlines()]
    ip = linhas.index("pelo IP:          http://192.0.2.10:8799/")
    nome = linhas.index("pelo nome:        http://NOME-DE-TESTE:8799/")
    assert linhas[0] == "neste computador: http://127.0.0.1:8799/" and 0 < ip < nome, r.stdout + r.stderr
