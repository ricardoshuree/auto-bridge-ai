r"""
tools-bridge/ponte/velocidade.py — a velocidade da ponte neste computador, medida no começo de cada Sprint.

Por quê: num outro computador com Windows 11, o que nascia pela ponte rodava perto de 8 vezes mais lento (0,70 s
no PowerShell da pessoa; 5,45 s pela ponte; 0,72 s pela ponte com o modo de eficiência desligado no próprio
programa). Aqui os caminhos dão o mesmo tempo. A medida diz, a cada Sprint e por computador, se a lentidão voltou.

Os três caminhos, o mesmo trabalho curto só de processador (VOLTAS voltas de conta; uns 0,05 s aqui):
  ponte     um filho do executor, nascido como os programas da Sprint nascem, sem mexer no modo de eficiência
            (o executor já nasce pela ponte: no outro computador, um filho dele sem o modo desligado é lento);
  direto    um filho do executor que desliga o modo em si mesmo ao começar: a referência. No outro computador, esse
            caminho deu 0,72 s, o mesmo do PowerShell da pessoa (0,70 s); não depende de outro programa;
  explorer  um filho do explorer.exe da sessão (grupo.iniciar_pelo_explorer), sem mexer no modo: o caminho
            candidato, só medido.
A razão é ponte sobre direto (perto de 7,8 lá, perto de 1 aqui); razao_explorer, explorer sobre direto.

Como mede: RODADAS rodadas, a ordem alternada a cada rodada, guarda a mediana de cada caminho (a máquina ocupada
dá número errado num só). O tempo é o do trabalho, medido dentro do filho. Tudo junto em até LIMITE_S: passou
disso, ou falhou, devolve o que deu e o motivo (a Sprint segue). Lê também se o computador está na tomada e o plano
de energia. Só no Windows; fora dele, {"medido": False, "motivo"}. Nunca derruba quem chama.

Funções:
  medir(...)                 a medida inteira: {"medido", "ponte_s", "direto_s", "explorer_s", "razao",
                             "razao_explorer", "tempos", "computador", "hora", "na_tomada", "bateria",
                             "plano_energia", "total_s", "motivo"?}
  energia()                  {"na_tomada", "bateria", "plano_energia"} (None no que não deu para ler)
  precisa_de_aviso(r)        a razão é RAZAO_AVISO ou mais
  texto(r) e texto_aviso(r)  as linhas do log
"""

from __future__ import annotations

import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import grupo  # noqa: E402

VOLTAS = 400_000
RODADAS = 3
LIMITE_S = 5.0
RAZAO_AVISO = 1.5
CAMINHOS = ("ponte", "direto", "explorer")
COMANDO_AJUSTE = "powershell -NoProfile -ExecutionPolicy Bypass -File .\\desempenho.ps1 ajustar"

# O filho: com "1", desliga o modo de eficiência em si (ControlMask = EXECUTION_SPEED, StateMask = 0) e faz o
# trabalho; grava os segundos do trabalho num arquivo (troca atômica). Só a biblioteca padrão (-I -S).
TRABALHO = r"""
import sys, time
if sys.argv[2] == "1":
    import ctypes
    from ctypes import wintypes as w
    class E(ctypes.Structure):
        _fields_ = [("V", w.ULONG), ("C", w.ULONG), ("S", w.ULONG)]
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = w.HANDLE
    e = E(1, 1, 0)
    k.SetProcessInformation(w.HANDLE(k.GetCurrentProcess()), 4, ctypes.byref(e), ctypes.sizeof(e))
n = int(sys.argv[3])
t0 = time.perf_counter(); x = 0
for i in range(n):
    x += i * i % 7
s = time.perf_counter() - t0
open(sys.argv[1] + ".tmp", "w").write(repr(s))
import os; os.replace(sys.argv[1] + ".tmp", sys.argv[1])
"""


class Estourou(RuntimeError):
    """A medida passou do limite de tempo."""


def no_windows() -> bool:
    return sys.platform == "win32"


def computador() -> str | None:
    return os.environ.get("COMPUTERNAME") or None


def energia() -> dict:
    """Se está na tomada (True, False ou None sem leitura), se tem bateria e o nome do plano de energia ativo."""
    r: dict = {"na_tomada": None, "bateria": None, "plano_energia": None}
    if not no_windows():
        return r
    import ctypes
    from ctypes import wintypes as w

    try:
        class Status(ctypes.Structure):
            _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                        ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                        ("BatteryLifeTime", w.DWORD), ("BatteryFullLifeTime", w.DWORD)]  # fmt: skip

        s = Status()
        if ctypes.WinDLL("kernel32").GetSystemPowerStatus(ctypes.byref(s)):
            r["na_tomada"] = {0: False, 1: True}.get(s.ACLineStatus)
            r["bateria"] = None if s.BatteryFlag == 255 else not bool(s.BatteryFlag & 128)
    except Exception:  # noqa: BLE001, S110 (só leitura)
        pass
    try:
        p = ctypes.WinDLL("powrprof")
        guid = ctypes.c_void_p()
        if p.PowerGetActiveScheme(None, ctypes.byref(guid)) == 0:
            try:
                tamanho = w.DWORD(0)
                p.PowerReadFriendlyName(None, guid, None, None, None, ctypes.byref(tamanho))
                if tamanho.value:
                    buf = ctypes.create_string_buffer(tamanho.value)
                    if p.PowerReadFriendlyName(None, guid, None, None, buf, ctypes.byref(tamanho)) == 0:
                        r["plano_energia"] = buf.raw.decode("utf-16-le", errors="replace").split("\x00", 1)[0] or None
            finally:
                ctypes.WinDLL("kernel32").LocalFree(guid)
    except Exception:  # noqa: BLE001, S110
        pass
    return r


def _uma(caminho: str, pasta: Path, n: int, fim: float, python: str, voltas: int, iniciar_explorer) -> float:
    """Roda o trabalho por um caminho e devolve os segundos dele; passou de `fim` (monotonic): Estourou."""
    saida = pasta / f"{caminho}-{n}.txt"
    desligar = "1" if caminho == "direto" else "0"
    cmd = [python, "-I", "-S", "-c", TRABALHO, str(saida), desligar, str(voltas)]
    if caminho == "explorer":
        iniciar_explorer(subprocess.list2cmdline(cmd), pasta, dict(os.environ))
    else:
        restante = fim - time.monotonic()
        if restante <= 0:
            raise Estourou
        try:
            subprocess.run(cmd, cwd=pasta, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=restante, creationflags=subprocess.CREATE_NO_WINDOW)  # fmt: skip
        except subprocess.TimeoutExpired as e:
            raise Estourou from e
    while not saida.exists():
        if time.monotonic() > fim:
            raise Estourou
        time.sleep(0.01)
    return float(saida.read_text(encoding="utf-8"))


def _mediana(xs: list[float]) -> float | None:
    return round(statistics.median(xs), 4) if xs else None


def medir(*, limite_s: float = LIMITE_S, rodadas: int = RODADAS, voltas: int = VOLTAS, iniciar_explorer=None,
          agora=None) -> dict:  # fmt: skip
    """A medida dos três caminhos (ver o topo). Nunca levanta: falhou ou estourou, devolve o que deu e o motivo."""
    hora = (agora or (lambda: datetime.now().astimezone().isoformat(timespec="seconds")))()
    base = {"computador": computador(), "hora": hora, **energia()}
    if not no_windows():
        return {"medido": False, "motivo": "só no Windows", **base}
    if iniciar_explorer is None:  # o pai achado uma vez, antes do relógio
        pai = grupo.explorer_da_sessao()

        def iniciar_explorer(cmd, pasta_, amb):
            if not pai:
                raise grupo.FalhaCim("não achei o explorer.exe desta sessão e deste usuário")
            return grupo.iniciar_pelo_explorer(cmd, pasta_, amb, pai=pai)
    tempos: dict[str, list[float]] = {c: [] for c in CAMINHOS}
    motivo = None
    explorer_motivo = None
    pasta = Path(tempfile.mkdtemp(prefix="auto-bridge-velocidade-"))
    t0 = time.monotonic()
    fim = t0 + limite_s
    try:
        python = grupo.python_de_base()
        for n in range(rodadas):
            ordem = CAMINHOS if n % 2 == 0 else tuple(reversed(CAMINHOS))
            for c in ordem:
                if c == "explorer" and explorer_motivo:
                    continue
                try:
                    tempos[c].append(_uma(c, pasta, n, fim, python, voltas, iniciar_explorer))
                except grupo.FalhaCim as e:
                    explorer_motivo = str(e)  # o candidato falhou: os outros dois seguem
    except Estourou:
        motivo = f"a medida passou de {limite_s:g} s e parou no meio"
    except Exception as e:  # noqa: BLE001 (a medida nunca derruba a Sprint)
        motivo = f"a medida falhou ({type(e).__name__}: {e})"
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
    total = round(time.monotonic() - t0, 2)
    med = {c: _mediana(tempos[c]) for c in CAMINHOS}
    razao = round(med["ponte"] / med["direto"], 2) if med["ponte"] and med["direto"] else None
    razao_exp = round(med["explorer"] / med["direto"], 2) if med["explorer"] and med["direto"] else None
    r = {"medido": razao is not None, "ponte_s": med["ponte"], "direto_s": med["direto"], "explorer_s": med["explorer"],
         "razao": razao, "razao_explorer": razao_exp, "tempos": {c: [round(x, 4) for x in tempos[c]] for c in CAMINHOS},
         "total_s": total, **base}  # fmt: skip
    if motivo or razao is None:
        r["motivo"] = motivo or "sem os dois tempos para a razão"
    if explorer_motivo:
        r["explorer_motivo"] = explorer_motivo
    return r


def precisa_de_aviso(r: dict) -> bool:
    return isinstance(r.get("razao"), int | float) and r["razao"] >= RAZAO_AVISO


def _n(x) -> str:
    return str(x).replace(".", ",") if x is not None else "?"


def texto(r: dict) -> str:
    if not r.get("medido"):
        return f"velocidade da ponte: não medida ({r.get('motivo')})"
    partes = [f"velocidade da ponte neste computador: pela ponte {_n(r['ponte_s'])} s, direto {_n(r['direto_s'])} s "
              f"(razão {_n(r['razao'])})"]  # fmt: skip
    if r.get("explorer_s") is not None:
        partes.append(f"pelo explorer {_n(r['explorer_s'])} s (razão {_n(r['razao_explorer'])})")
    partes.append(f"em {_n(r['total_s'])} s")
    return "; ".join(partes)


def texto_aviso(r: dict) -> str:
    return (f"a ponte está {_n(r['razao'])} vezes mais lenta que o direto neste computador (o Windows reduz o que nasce "
            f"por ela). Para ajustar, num PowerShell de administrador, na raiz do auto-bridge: {COMANDO_AJUSTE}")


def main(argv: list[str]) -> int:
    """Pela linha de comando: imprime a medida em JSON (o desempenho.ps1 medir usa)."""
    print(json.dumps(medir(limite_s=float(argv[0]) if argv else 60.0), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
