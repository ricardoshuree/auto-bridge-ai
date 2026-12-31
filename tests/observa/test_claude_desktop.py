"""claude_desktop.py: reconhecer, fechar, abrir e esperar a ponte (Sprint 50). Tudo com um sistema de mentira: nenhum
teste fecha nem abre o Claude Desktop de verdade. Só a lista do que fecharia lê o Windows de verdade (só leitura)."""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))

import claude_desktop as cdm  # noqa: E402

PACOTE = r"C:\Program Files\WindowsApps\Claude_1.0.0.0_x64__abc"
SDK = r"C:\p\auto-bridge\tools-bridge\.venv\Lib\site-packages\claude_agent_sdk\_bundled\claude.exe"
COPIA = Path(r"C:\p\auto-bridge")


def _p(pid, ppid, nome, exe, cmd=None, inicio=100.0):
    return {"pid": pid, "ppid": ppid, "nome": nome, "exe": exe, "cmdline": cmd or [exe], "inicio": inicio}


class Sis(cdm.Sistema):
    def __init__(self, procs, pacotes=None):
        self.procs = procs
        self.pac = [{"tipo": "pacote", "pasta": PACOTE, "abrir": ["explorer.exe", "shell:AppsFolder\\Claude_abc!Claude"]}] if pacotes is None else pacotes
        self.encerrados, self.iniciados, self.t = [], [], 1000.0
        self.ao_iniciar = []  # os processos que aparecem quando abre
        self.teimosos = set()  # pids que não fecham

    def processos(self):
        return list(self.procs)

    def pacotes(self):
        return self.pac

    def encerrar(self, pid):
        self.encerrados.append(pid)
        if pid not in self.teimosos:
            self.procs = [p for p in self.procs if p["pid"] != pid]

    def iniciar(self, comando):
        self.iniciados.append(comando)
        self.procs = self.procs + self.ao_iniciar

    def agora(self):
        return self.t

    def dormir(self, s):
        self.t += s

    def eu(self):
        return 50


def _mundo():
    return [
        _p(1, 0, "services.exe", r"C:\Windows\System32\services.exe"),
        _p(2, 1, "cowork-svc.exe", PACOTE + r"\app\resources\cowork-svc.exe"),  # serviço do pacote: fica
        _p(10, 5, "Claude.exe", PACOTE + r"\app\Claude.exe"),
        _p(11, 10, "Claude.exe", PACOTE + r"\app\Claude.exe"),
        _p(12, 10, "python.exe", r"C:\p\auto-bridge\tools-bridge\.venv\Scripts\python.exe", ["python.exe", str(COPIA / "tools-bridge" / "ponte" / "servidor.py")]),
        _p(20, 12, "python.exe", r"C:\Python311\python.exe", ["python.exe", r"C:\p\auto-bridge\tools-bridge\ponte\executor.py"]),
        _p(21, 20, "claude.exe", SDK),  # o Claude Code da Sprint
        _p(22, 21, "Claude.exe", PACOTE + r"\app\Claude.exe"),  # mesmo na pasta: descendente do executor, fica
        _p(30, 3, "claude.exe", r"D:\outra\ferramenta\claude.exe"),  # mesmo nome, outra pasta: fica
        _p(50, 40, "python.exe", r"C:\Python311\python.exe"),  # o próprio processo
    ]


def test_reconhece_pela_pasta_e_deixa_de_fora_claude_code_executor_servicos_e_o_proprio():
    cd = cdm.ClaudeDesktop(Sis(_mundo()))
    assert [p["pid"] for p in cd.lista()] == [10, 11]


def test_nenhum_claude_code_entra_mesmo_dentro_da_pasta():
    procs = _mundo() + [_p(60, 10, "claude.exe", PACOTE + r"\claude_agent_sdk\_bundled\claude.exe")]
    assert 60 not in [p["pid"] for p in cdm.ClaudeDesktop(Sis(procs)).lista()]


def test_sem_pasta_conhecida_nada_entra_so_pelo_nome():
    assert cdm.ClaudeDesktop(Sis(_mundo(), pacotes=[])).lista() == []


def test_fechar_os_principais_primeiro_e_esperar_nenhum_sobrar():
    s = Sis(_mundo())
    r = cdm.ClaudeDesktop(s).fechar()
    assert r == {"estado": "fechado", "fechados": 2} and s.encerrados == [10, 11]
    assert {p["pid"] for p in s.procs} >= {2, 12, 20, 21, 22, 30, 50}


def test_fechar_sem_estar_aberto_e_sem_instalacao():
    assert cdm.ClaudeDesktop(Sis([_mundo()[0]])).fechar() == {"estado": "nao_estava_aberto", "fechados": 0}
    assert cdm.ClaudeDesktop(Sis(_mundo(), pacotes=[])).fechar()["estado"] == "sem_instalacao"


def test_fechar_que_nao_fecha_diz_quantos_sobraram():
    s = Sis(_mundo())
    s.teimosos = {11}
    r = cdm.ClaudeDesktop(s).fechar()
    assert r["estado"] == "nao_fechou" and "1 processos" in r["motivo"]


def test_abrir_pelo_que_esta_instalado_na_hora_e_esperar_aparecer():
    s = Sis([])
    s.ao_iniciar = [_p(70, 5, "Claude.exe", PACOTE + r"\app\Claude.exe")]
    assert cdm.ClaudeDesktop(s).abrir() == {"estado": "aberto"} and s.iniciados == [["explorer.exe", "shell:AppsFolder\\Claude_abc!Claude"]]
    s2 = Sis([])
    r = cdm.ClaudeDesktop(s2).abrir()
    assert r["estado"] == "nao_abriu" and f"{cdm.LIMITE_ABRIR_S} s" in r["motivo"]


def test_esperar_a_ponte_desta_copia_aberta_pelo_claude_desktop_depois_do_abrir():
    s = Sis([_p(10, 5, "Claude.exe", PACOTE + r"\app\Claude.exe"),
             _p(12, 10, "python.exe", "py", ["python.exe", str(COPIA / "tools-bridge" / "ponte" / "servidor.py")], inicio=1001.0)])  # fmt: skip
    r = cdm.ClaudeDesktop(s).esperar_ponte(COPIA, desde=1000.0)
    assert r["estado"] == "respondeu" and "pid 12" in r["nota"]


def test_ponte_velha_de_outro_projeto_ou_aberta_por_outro_nao_vale():
    velha = _p(12, 10, "python.exe", "py", ["python.exe", str(COPIA / "tools-bridge" / "ponte" / "servidor.py")], inicio=500.0)
    outra = _p(13, 10, "python.exe", "py", ["python.exe", r"C:\outro\auto-bridge\tools-bridge\ponte\servidor.py"], inicio=1001.0)
    por_fora = _p(14, 99, "python.exe", "py", ["python.exe", str(COPIA / "tools-bridge" / "ponte" / "servidor.py")], inicio=1001.0)
    s = Sis([_p(10, 5, "Claude.exe", PACOTE + r"\app\Claude.exe"), velha, outra, por_fora])
    r = cdm.ClaudeDesktop(s).esperar_ponte(COPIA, desde=1000.0)
    assert r["estado"] == "sem_resposta" and f"{cdm.LIMITE_PONTE_S} s" in r["motivo"]


def test_a_lista_de_verdade_so_le_e_nao_tem_claude_code(capsys):
    """Lê os processos de verdade desta máquina (sem fechar nada): nenhum processo do Claude Code na lista."""

    class SoLe(cdm.Sistema):
        def encerrar(self, pid):
            raise AssertionError("a lista não fecha nada")

        def iniciar(self, comando):
            raise AssertionError("a lista não abre nada")

    cd = cdm.ClaudeDesktop(SoLe())
    procs = cd.s.processos()
    codigo = {p["pid"] for p in procs if cdm._e_claude_code(p)}
    assert not codigo & {p["pid"] for p in cd.lista()}
