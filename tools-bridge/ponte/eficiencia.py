r"""
tools-bridge/ponte/eficiencia.py — o modo de eficiência do Windows 11 (EcoQoS) desligado em quem a ponte faz rodar.

Por quê: num outro computador com Windows 11, o que nasce pela ponte rodava até 3 vezes mais lento que o mesmo
comando no PowerShell da pessoa. A suspeita é o Windows pôr no modo de eficiência um programa sem janela. O que
foi medido aqui (31/12/2026, Windows 11, na tomada): os dois caminhos (Popen e Win32_Process.Create) deram o
mesmo tempo, com o estado "o Windows decide" (ControlMask 0); desligado à mão, uns 4% mais rápido nos dois; e a
escolha NÃO passa para os filhos (o filho volta a "o Windows decide"). Não provado neste computador: por isso o
conserto desliga o modo no próprio processo e, de tempos em tempos, em cada descendente novo.

Funções:
  ler(pid=None)              o estado: {"lido", "controle", "estado", "desligado"} (só leitura; a leitura pode
                             vir zerada mesmo com o Windows reduzindo por conta própria: quem decide é o tempo)
  desligar(pid=None)         ControlMask = EXECUTION_SPEED, StateMask = 0; (ok, motivo)
  Vigia                      de tempos em tempos, desliga nos descendentes deste processo que ainda não viu; o
                             intervalo é o menor em que o custo da volta fica abaixo de CUSTO_MAXIMO de um núcleo,
                             entre INTERVALO_MINIMO_S e INTERVALO_MAXIMO_S (medido em 01/01/2027: a volta custa de
                             11 a 13 ms de processador com 470 a 530 processos no computador, quase tudo na leitura da
                             tabela de processos do Windows, e quase nada nos descendentes; a 0,5 s passaria de 2%)
  ao_comecar()               desliga em si, sobe a Vigia e devolve o que registrar na execução

Só no Windows; fora dele, nada muda. Nunca derruba quem chama: falhou, devolve o motivo.
"""

from __future__ import annotations

import os
import sys
import threading
import time

PROCESS_POWER_THROTTLING = 4  # PROCESS_INFORMATION_CLASS.ProcessPowerThrottling
EXECUTION_SPEED = 0x1  # PROCESS_POWER_THROTTLING_EXECUTION_SPEED
PROCESS_SET_INFORMATION = 0x0200
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
INTERVALO_MINIMO_S = 0.5  # o mais curto entre duas voltas (o programa que vive menos que isso pode escapar)
INTERVALO_MAXIMO_S = 2.0  # o mais longo (o de antes): com o computador muito cheio, a Vigia não passa disso
CUSTO_MAXIMO = 0.02  # fração de um núcleo que a Vigia pode gastar
INTERVALO_S = INTERVALO_MINIMO_S  # o de partida, antes da primeira volta medida


def no_windows() -> bool:
    return sys.platform == "win32"


def _kernel32():
    import ctypes
    from ctypes import wintypes as w

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = w.HANDLE
    k.GetCurrentProcess.restype = w.HANDLE
    return k


def _estrutura():
    import ctypes
    from ctypes import wintypes as w

    class Estado(ctypes.Structure):
        _fields_ = [("Version", w.ULONG), ("ControlMask", w.ULONG), ("StateMask", w.ULONG)]

    return Estado


def _abrir(k, pid: int | None, acesso: int):
    """(handle, fechar?): o próprio processo pela pseudo-handle; outro, pelo OpenProcess (None se negado)."""
    if not pid or pid == os.getpid():
        return k.GetCurrentProcess(), False
    return k.OpenProcess(acesso, False, int(pid)), True


def ler(pid: int | None = None) -> dict:
    """O estado do modo de eficiência do processo (de fábrica, este). desligado: o controle tem EXECUTION_SPEED e o
    estado não. controle 0: o Windows decide sozinho (pode reduzir um programa sem janela)."""
    if not no_windows():
        return {"lido": False, "motivo": "fora do Windows"}
    import ctypes
    from ctypes import wintypes as w

    try:
        k = _kernel32()
        h, fechar = _abrir(k, pid, PROCESS_QUERY_LIMITED_INFORMATION)
        if not h:
            return {"lido": False, "motivo": f"não abri o processo (erro {ctypes.get_last_error()})"}
        try:
            e = _estrutura()(1, 0, 0)
            if not k.GetProcessInformation(w.HANDLE(h), PROCESS_POWER_THROTTLING, ctypes.byref(e), ctypes.sizeof(e)):
                return {"lido": False, "motivo": f"o Windows não respondeu (erro {ctypes.get_last_error()})"}
            desligado = bool(e.ControlMask & EXECUTION_SPEED) and not (e.StateMask & EXECUTION_SPEED)
            return {"lido": True, "controle": int(e.ControlMask), "estado": int(e.StateMask), "desligado": desligado}
        finally:
            if fechar:
                k.CloseHandle(w.HANDLE(h))
    except Exception as e:  # noqa: BLE001 (nunca derruba quem chama)
        return {"lido": False, "motivo": f"{type(e).__name__}: {e}"}


def desligar(pid: int | None = None) -> tuple[bool, str]:
    """Desliga o modo de eficiência no processo (de fábrica, este): (ok, motivo)."""
    if not no_windows():
        return False, "fora do Windows: nada a desligar"
    import ctypes
    from ctypes import wintypes as w

    try:
        k = _kernel32()
        h, fechar = _abrir(k, pid, PROCESS_SET_INFORMATION | PROCESS_QUERY_LIMITED_INFORMATION)
        if not h:
            return False, f"não abri o processo (erro {ctypes.get_last_error()})"
        try:
            e = _estrutura()(1, EXECUTION_SPEED, 0)
            if not k.SetProcessInformation(w.HANDLE(h), PROCESS_POWER_THROTTLING, ctypes.byref(e), ctypes.sizeof(e)):
                return False, f"o Windows recusou (erro {ctypes.get_last_error()})"
            return True, "desligado"
        finally:
            if fechar:
                k.CloseHandle(w.HANDLE(h))
    except Exception as e:  # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"


ERRO_SEM_PROCESSO = 87  # ERROR_INVALID_PARAMETER: o OpenProcess de um pid que já acabou


def _acabou(p, motivo: str) -> bool:
    """O processo acabou antes de a Vigia abrir: o OpenProcess deu o erro 87 ou ele já não roda."""
    if f"não abri o processo (erro {ERRO_SEM_PROCESSO})" in motivo:
        return True
    try:
        return not p.is_running()
    except Exception:  # noqa: BLE001
        return False


def intervalo_pelo_custo(custo_volta_s: float) -> float:
    """O menor intervalo em que uma volta de `custo_volta_s` de processador fica abaixo de CUSTO_MAXIMO de um núcleo,
    entre INTERVALO_MINIMO_S e INTERVALO_MAXIMO_S."""
    return round(min(INTERVALO_MAXIMO_S, max(INTERVALO_MINIMO_S, custo_volta_s / CUSTO_MAXIMO)), 2)


class Vigia:
    """Uma linha de fundo (daemon) que, de tempos em tempos, desliga o modo nos descendentes deste processo que ainda
    não viu. Programa que nasce e acaba entre duas voltas escapa. Com `intervalo_s` None (de fábrica), o intervalo se
    ajusta ao custo medido de cada volta (intervalo_pelo_custo); com um número, fica fixo nele."""

    def __init__(self, intervalo_s: float | None = None) -> None:
        self.fixo = intervalo_s is not None
        self.intervalo_s = float(intervalo_s) if intervalo_s is not None else INTERVALO_S
        self.vistos: set[tuple[int, float]] = set()
        self.desligados = 0
        self.falhas = 0
        self.acabaram = 0  # os que acabaram antes de a Vigia abrir (não contam como falha)
        self.ultima_falha: str | None = None
        self.voltas = 0
        self.custo_total_s = 0.0
        self._parar = threading.Event()
        self._linha: threading.Thread | None = None

    def uma_volta(self) -> int:
        """Desliga nos descendentes novos; devolve quantos desligou nesta volta. Mede o processador gasto e, sem
        intervalo fixo, ajusta o intervalo até a próxima pela média das voltas."""
        c0 = time.thread_time()
        try:
            return self._volta()
        finally:
            custo = time.thread_time() - c0
            self.voltas += 1
            self.custo_total_s += custo
            if not self.fixo:  # pela média das voltas: uma volta cara sozinha não muda o ritmo
                self.intervalo_s = intervalo_pelo_custo(self.custo_total_s / self.voltas)

    def _volta(self) -> int:
        try:
            import psutil

            filhos = psutil.Process(os.getpid()).children(recursive=True)
        except Exception as e:  # noqa: BLE001 (sem psutil ou sem a lista de processos: conta como falha, à vista)
            self.falhas += 1
            self.ultima_falha = f"não consegui listar os processos: {type(e).__name__}: {e}"
            return 0
        n = 0
        for p in filhos:
            try:
                chave = (p.pid, p.create_time())
            except Exception:  # noqa: BLE001, S112 (já acabou)
                continue
            if chave in self.vistos:
                continue
            self.vistos.add(chave)
            ok, motivo = desligar(p.pid)
            if ok:
                n += 1
            elif _acabou(p, motivo):  # acabou antes de a Vigia abrir (erro 87): não há o que desligar, não é falha
                self.acabaram += 1
            else:
                self.falhas += 1
                self.ultima_falha = motivo
        self.desligados += n
        return n

    def _rodar(self) -> None:
        while not self._parar.wait(self.intervalo_s):
            try:
                self.uma_volta()
            except Exception as e:  # noqa: BLE001 (a Vigia nunca morre calada)
                self.falhas += 1
                self.ultima_falha = f"{type(e).__name__}: {e}"

    def iniciar(self) -> Vigia:
        if self._linha is None and no_windows():
            self._linha = threading.Thread(target=self._rodar, name="eficiencia", daemon=True)
            self._linha.start()
        return self

    def parar(self) -> None:
        self._parar.set()

    def resumo(self) -> dict:
        """A conta da Vigia: quantos desligou, quantas falhas (e a última), as voltas, o intervalo em uso e o custo
        médio de uma volta (ms de processador)."""
        r = {"descendentes_desligados": self.desligados, "falhas": self.falhas, "acabaram_antes": self.acabaram, "voltas": self.voltas,
             "intervalo_s": self.intervalo_s,
             "custo_volta_ms": round(self.custo_total_s / self.voltas * 1000, 2) if self.voltas else None}  # fmt: skip
        if self.ultima_falha:
            r["ultima_falha"] = self.ultima_falha
        return r


_VIGIA: Vigia | None = None


def ao_comecar(intervalo_s: float | None = None) -> dict:
    """Desliga o modo neste processo, sobe a Vigia dos descendentes (uma só por processo) e devolve o que registrar:
    {"antes", "desligou", "motivo", "depois", "vigia"}. Fora do Windows: {"fora_do_windows": True}."""
    global _VIGIA
    if not no_windows():
        return {"fora_do_windows": True}
    antes = ler()
    ok, motivo = desligar()
    if _VIGIA is None:
        _VIGIA = Vigia(intervalo_s).iniciar()
    return {"antes": antes, "desligou": ok, "motivo": motivo, "depois": ler(), "vigia": _VIGIA.intervalo_s}


def vigia() -> Vigia | None:
    return _VIGIA
