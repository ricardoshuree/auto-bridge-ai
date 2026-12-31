r"""
tools-bridge/ponte/grupo.py — iniciar um programa fora do grupo de processos do Claude Desktop (Windows).

O que foi medido (30/12/2026, num Windows 11 com o Claude Desktop da loja):
  - o Claude Desktop, a ponte, o executor, o claude.exe do Agent SDK e o tester estão no mesmo grupo de
    processos do Windows (um job), que não deixa sair (limites 0x0: sem BREAKAWAY_OK);
  - o CREATE_BREAKAWAY_FROM_JOB que a ponte pedia não dá erro nem efeito: o programa sai só do job do
    lançador do .venv (que deixa sair em silêncio) e continua no grupo do Claude Desktop;
  - o Win32_Process.Create (CIM) inicia o programa como filho do WmiPrvSE.exe, fora desse grupo, no mesmo
    usuário e na mesma sessão, sem janela e sem administrador, em menos de 1 s. Ele troca o ambiente
    inteiro: passando o ambiente de hoje inteiro, fica igual;
  - o programa iniciado assim cai num job da sessão que também contém o Claude Desktop (ele é o de fora):
    "o Claude Desktop está no meu job" não diferencia nada. O que diferencia é estar ou não na lista do
    job de dentro, o do Claude Desktop, lida por um Python de base que a ponte inicia (ele sai sozinho do
    job do lançador do .venv e cai no do Claude Desktop).
  Falta provar que a atualização do Claude Desktop encerra o grupo dele: só a prova real confirma.

Funções (a ponte e o doctor usam):
  iniciar(comando, pasta, ambiente)  Win32_Process.Create por um PowerShell curto; o ambiente vai pela
                                     entrada padrão (nunca na linha de comando: pode ter segredo)
  grupo_do_desktop()                 os pids do grupo do Claude Desktop em que este processo está; ou não há
                                     grupo a deixar (fora do Windows, sem o Claude Desktop acima); ou não
                                     consegui ler o grupo (a lista não veio, ou não tem o Claude Desktop)
  conferir(pid, grupo)               fora · dentro · acabou (o processo já tinha terminado) · sem grupo ·
                                     não conferido (não consegui ler o grupo)
  testar_caminho_novo()              o teste do doctor: inicia um programa inofensivo e confere o grupo dele
  encerrar_marcados(marcas)          encerra só os processos cuja linha de comando tem todas as marcas

Pela linha de comando (o Python de base roda este arquivo; só a biblioteca padrão no topo):
  python grupo.py lista              imprime em JSON os pids do job de dentro deste processo
  python grupo.py sonda <arquivo>    o programa inofensivo do doctor: grava o pid, a pasta, o número de
                                     variáveis e a lista do job dele, e sai
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ARQUIVO = Path(__file__).resolve()
LIMITE_CIM_S = 10.0  # o PowerShell do CIM; passou disto, o caminho novo falhou (a entrega não espera mais)
LIMITE_LISTA_S = 5.0
PACOTE_DESKTOP = ("Claude_", "_pzs8sxrjxfjjc")  # começo e fim do nome completo do pacote do Claude Desktop

# Win32_ProcessStartup.CreateFlags: sem janela (o console escondido, herdado por quem o executor abre) e grupo novo
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
FLAGS_CIM = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP

FORA, DENTRO, ACABOU, SEM_GRUPO, NAO_CONFERIDO = "fora", "dentro", "acabou", "sem grupo", "não conferido"

RETORNOS = {
    2: "acesso negado",
    3: "privilégio insuficiente",
    8: "falha desconhecida do Windows",
    9: "caminho não encontrado",
    21: "parâmetro inválido",
}

# O PowerShell do CIM: lê o pedido (JSON só com ASCII) da entrada padrão e devolve uma linha "retorno=N pid=M"
SCRIPT_CIM = r"""
$ErrorActionPreference = 'Stop'
try {
    $d = [Console]::In.ReadToEnd() | ConvertFrom-Json
    $amb = [string[]]@($d.ambiente | ForEach-Object { [string]$_ })
    $si = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{
        ShowWindow = [uint16]0; CreateFlags = [uint32]$d.flags; EnvironmentVariables = $amb }
    $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
        CommandLine = [string]$d.comando; CurrentDirectory = [string]$d.pasta; ProcessStartupInformation = $si }
    [Console]::Out.WriteLine("retorno=$($r.ReturnValue) pid=$($r.ProcessId)")
} catch {
    $m = "$($_.Exception.Message)" -replace '[^\x20-\x7E]', '?'
    [Console]::Out.WriteLine("falha=$m")
    exit 1
}
"""


class FalhaCim(RuntimeError):
    """O caminho novo não deu: o motivo, em português simples."""


@dataclass(frozen=True)
class Inicio:
    pid: int
    inicio: float | None  # a hora de início do processo (psutil create_time); None se já acabou
    segundos: float  # quanto o CIM levou


def no_windows() -> bool:
    return sys.platform == "win32"


def _powershell() -> str | None:
    import shutil

    return shutil.which("powershell") or shutil.which("pwsh")


def linhas_do_ambiente(ambiente: dict[str, str]) -> list[str]:
    """O ambiente como o Win32_ProcessStartup pede ("NOME=valor"). Nome vazio ou com "=" (as variáveis
    escondidas de pasta por disco) não vai: o CreateProcess de hoje também não as recebe pelo env do Popen."""
    return [f"{k}={v}" for k, v in ambiente.items() if k and "=" not in k]


def iniciar(comando: str, pasta: str | Path, ambiente: dict[str, str], *, limite_s: float = LIMITE_CIM_S,
            powershell: str | None = None) -> Inicio:  # fmt: skip
    """Inicia `comando` (linha de comando pronta) na `pasta`, com o `ambiente` inteiro, pelo Win32_Process.Create.
    Devolve o pid, a hora de início do processo e o tempo. Falhou, demorou além de `limite_s` ou o Windows
    recusou: FalhaCim com o motivo (o processo pode ter nascido mesmo assim, se demorou: quem chama confere)."""
    if not no_windows():
        raise FalhaCim("o caminho novo só existe no Windows")
    ps = powershell or _powershell()
    if not ps:
        raise FalhaCim("o PowerShell não está no PATH")
    pedido = {"comando": comando, "pasta": str(pasta), "flags": FLAGS_CIM, "ambiente": linhas_do_ambiente(ambiente)}
    entrada = json.dumps(pedido, ensure_ascii=True).encode("ascii")
    cmd = [ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", SCRIPT_CIM]
    t0 = time.monotonic()
    try:
        r = subprocess.run(cmd, input=entrada, capture_output=True, timeout=limite_s,
                           creationflags=subprocess.CREATE_NO_WINDOW)  # fmt: skip
    except subprocess.TimeoutExpired as e:
        raise FalhaCim(f"o Windows não respondeu em {limite_s:g} s") from e
    except OSError as e:
        raise FalhaCim(f"o PowerShell não abriu ({type(e).__name__}: {e})") from e
    segundos = round(time.monotonic() - t0, 2)
    saida = r.stdout.decode("utf-8", errors="replace").strip().splitlines()
    linha = next((x for x in reversed(saida) if x.startswith(("retorno=", "falha="))), "")
    if linha.startswith("falha="):
        raise FalhaCim(f"o Windows recusou o pedido ({linha[6:].strip()[:200]})")
    try:
        partes = dict(p.split("=", 1) for p in linha.split())
        retorno, pid = int(partes["retorno"]), int(partes.get("pid") or 0)
    except (ValueError, KeyError) as e:
        erro = r.stderr.decode("utf-8", errors="replace").strip().splitlines()
        raise FalhaCim(f"o PowerShell não devolveu o pid ({(erro[-1] if erro else 'sem saída')[:200]})") from e
    if retorno != 0 or pid <= 0:
        raise FalhaCim(f"o Windows recusou iniciar o programa (código {retorno}: {RETORNOS.get(retorno, 'sem descrição')})")
    return Inicio(pid=pid, inicio=inicio_do_processo(pid), segundos=segundos)


def inicio_do_processo(pid: int | None) -> float | None:
    """A hora de início do processo (segundos desde 1970), para não confundir com outro que pegue o mesmo pid."""
    if not pid:
        return None
    try:
        import psutil

        return psutil.Process(int(pid)).create_time()
    except Exception:  # noqa: BLE001 (sem processo ou sem psutil)
        return None


# ── O job (só a biblioteca padrão: roda no Python de base) ──────────────────


def lista_do_meu_job() -> list[int] | None:
    """Os pids do job de dentro deste processo; None fora do Windows ou fora de job."""
    if not no_windows():
        return None
    import ctypes
    from ctypes import wintypes as w

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetCurrentProcess.restype = w.HANDLE
    em_job = w.BOOL()
    if not k.IsProcessInJob(w.HANDLE(k.GetCurrentProcess()), None, ctypes.byref(em_job)) or not em_job.value:
        return None
    n = 4096
    while n <= 1 << 20:

        class Lista(ctypes.Structure):
            _fields_ = [("atribuidos", w.DWORD), ("na_lista", w.DWORD), ("ids", ctypes.c_size_t * n)]

        x = Lista()
        if k.QueryInformationJobObject(None, 3, ctypes.byref(x), ctypes.sizeof(x), None):
            return [int(x.ids[i]) for i in range(x.na_lista)]
        if ctypes.get_last_error() != 234:  # ERROR_MORE_DATA: a lista não coube
            return None
        n *= 4
    return None


def pacote(pid: int) -> str | None:
    """O nome completo do pacote do Windows do processo (só os aplicativos empacotados têm); None sem pacote."""
    if not no_windows():
        return None
    import ctypes
    from ctypes import wintypes as w

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = w.HANDLE
    h = k.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        tamanho = w.UINT(0)
        k.GetPackageFullName(w.HANDLE(h), ctypes.byref(tamanho), None)
        if not tamanho.value:
            return None
        buf = ctypes.create_unicode_buffer(tamanho.value)
        return buf.value if k.GetPackageFullName(w.HANDLE(h), ctypes.byref(tamanho), buf) == 0 else None
    finally:
        k.CloseHandle(w.HANDLE(h))


def e_do_desktop(pid: int) -> bool:
    nome = pacote(pid) or ""
    return nome.startswith(PACOTE_DESKTOP[0]) and nome.endswith(PACOTE_DESKTOP[1])


def descende_do_desktop(pid: int | None = None) -> bool:
    """Algum processo acima deste (pai, avô…) é do pacote do Claude Desktop?"""
    try:
        import psutil

        return any(e_do_desktop(p.pid) for p in psutil.Process(pid or os.getpid()).parents())
    except Exception:  # noqa: BLE001
        return False


def python_de_base() -> str:
    """O Python de verdade por trás do .venv: o filho dele sai sozinho do job do lançador do .venv."""
    return getattr(sys, "_base_executable", None) or sys.executable


@dataclass(frozen=True)
class Grupo:
    pids: frozenset[int] | None  # None: não há grupo a deixar (lido) ou não consegui ler o grupo (não lido)
    motivo: str
    lido: bool = True  # False: o Claude Desktop está acima, mas a lista do grupo não veio ou não o tem


def grupo_do_desktop(*, limite_s: float = LIMITE_LISTA_S) -> Grupo:
    """Os pids do grupo do Claude Desktop em que este processo está. Lidos por um filho com o Python de base
    (ele cai no job de dentro, o do Claude Desktop). Dois jeitos de não haver lista, que não se confundem: não há
    grupo a deixar (pids None, lido) e não consegui ler o grupo (pids None, não lido), com o motivo."""
    if not no_windows():
        return Grupo(None, "fora do Windows")
    if not descende_do_desktop():
        return Grupo(None, "quem inicia não está abaixo do Claude Desktop: não há grupo dele a deixar")
    try:
        r = subprocess.run([python_de_base(), str(ARQUIVO), "lista"], capture_output=True, timeout=limite_s,
                           stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)  # fmt: skip
        dados = json.loads(r.stdout.decode("utf-8", errors="replace").strip().splitlines()[-1])
    except (OSError, subprocess.TimeoutExpired, ValueError, IndexError) as e:
        return Grupo(None, f"o Claude Desktop está acima, mas a lista do grupo não veio ({type(e).__name__})", lido=False)
    pids = dados.get("pids") if isinstance(dados, dict) else None
    if not isinstance(pids, list):
        return Grupo(None, "o Claude Desktop está acima, mas a lista diz que este processo não está em grupo nenhum",
                     lido=False)  # fmt: skip
    if not any(e_do_desktop(p) for p in pids):
        return Grupo(None, "o Claude Desktop está acima, mas a lista do grupo não tem o Claude Desktop", lido=False)
    return Grupo(frozenset(int(p) for p in pids), f"o grupo do Claude Desktop tem {len(pids)} processos")


def conferir(pid: int, inicio: float | None = None, *, lista=None) -> tuple[str, str]:
    """(resultado, motivo): fora · dentro · acabou · sem grupo · não conferido. Lê a lista do grupo do Claude
    Desktop depois de o processo nascer e confere se o pid está nela; o processo que já terminou não se confere.
    Sem a lista: "sem grupo" só quando não há grupo a deixar; quando não consegui ler, "não conferido"."""
    grupo = (lista or grupo_do_desktop)()
    if not vivo(pid, inicio):
        return ACABOU, "o processo já tinha terminado na conferência"
    if not grupo.lido:
        return NAO_CONFERIDO, grupo.motivo
    if grupo.pids is None:
        return SEM_GRUPO, grupo.motivo
    if pid in grupo.pids:
        return DENTRO, f"o processo ficou no grupo do Claude Desktop ({grupo.motivo})"
    return FORA, f"o processo não está no grupo do Claude Desktop ({grupo.motivo})"


def vivo(pid: int | None, inicio: float | None = None, tolerancia_s: float = 0.5) -> bool:
    """O processo existe e, com `inicio`, é o mesmo (a hora de início bate): pid reaproveitado não conta."""
    if not pid:
        return False
    try:
        import psutil

        p = psutil.Process(int(pid))
        if not p.is_running() or p.status() == psutil.STATUS_ZOMBIE:
            return False
        return inicio is None or abs(p.create_time() - float(inicio)) <= tolerancia_s
    except Exception:  # noqa: BLE001 (sem processo = morto)
        return False


def encerrar_marcados(marcas: list[str]) -> list[int]:
    """Encerra só os processos que têm cada uma das `marcas` como um argumento inteiro da linha de comando (e os
    filhos deles). Nunca um pedaço de texto: um shell cujo comando cita a marca não é encerrado. Devolve os pids."""
    try:
        import psutil
    except ImportError:
        return []
    marcas = [m for m in marcas if m]
    if not marcas:
        return []
    achados = []
    for p in psutil.process_iter(["pid", "cmdline"]):
        try:
            argumentos = list(p.info.get("cmdline") or [])
        except Exception:  # noqa: BLE001
            continue
        if p.pid != os.getpid() and all(m in argumentos for m in marcas):
            achados.append(p)
    encerrados = []
    for p in sorted(achados, key=_nascimento):  # o lançador do .venv antes do filho (ele sai sozinho sem o filho)
        try:
            for f in p.children(recursive=True):
                f.kill()
            p.kill()
            encerrados.append(p.pid)
        except Exception:  # noqa: BLE001, S112 (já terminou)
            continue
    return encerrados


def _nascimento(p) -> float:
    try:
        return p.create_time()
    except Exception:  # noqa: BLE001
        return 0.0


def _sonda(arquivo: str) -> None:
    """O programa inofensivo do doctor: grava os dados dele e espera o doctor ler (o arquivo .fim) por até
    ESPERA_SONDA_S; depois sai sozinho. Não lê nem grava mais nada."""
    dados = {"pid": os.getpid(), "pasta": os.getcwd(), "variaveis": len(os.environ),
             "marca": os.environ.get(VARIAVEL_SONDA), "job": lista_do_meu_job()}  # fmt: skip
    Path(arquivo).write_text(json.dumps(dados), encoding="utf-8")
    fim = time.monotonic() + ESPERA_SONDA_S
    while time.monotonic() < fim and not Path(arquivo + ".fim").exists():
        time.sleep(0.1)


VARIAVEL_SONDA = "AUTO_BRIDGE_SONDA"
ESPERA_SONDA_S = 15.0


PAI_DO_CIM = "wmiprvse.exe"  # quem o Win32_Process.Create põe como pai do programa iniciado (medido em 30/12/2026)


def conferir_sonda(pid: int, pai: str | None, job: list[int] | None, lista: Grupo) -> tuple[str | None, str]:
    """Se o programa de teste do doctor ficou fora do grupo do Claude Desktop: (FORA, como), (DENTRO, motivo) ou
    (None, por que não deu para conferir). Nunca conclui "fora" só porque o programa nasceu.

    1. O pai tem de ser o WmiPrvSE.exe (o caminho novo de fato).
    2. Com a lista do grupo do Claude Desktop lida agora (o doctor roda abaixo dele, como a ponte): o pid fora dela.
    3. Sem ela (o doctor pelo PowerShell da pessoa, fora do grupo), pela lista do grupo da própria sonda: em grupo
       nenhum; ou num grupo sem processo do Claude Desktop; ou num grupo com processos mais antigos que todos os
       do Claude Desktop nele (o grupo do Claude Desktop nasce com ele: medido em 30/12/2026, o da sessão, onde o
       caminho novo cai, tinha 119 processos mais antigos, e o do Claude Desktop, nenhum)."""
    if (pai or "").casefold() != PAI_DO_CIM:
        return None, f"o programa de teste é filho do {pai or 'processo que não consegui ler'}, não do WmiPrvSE.exe"
    if lista.pids is not None:
        if pid in lista.pids:
            return DENTRO, f"o programa de teste ficou no grupo do Claude Desktop ({lista.motivo})"
        return FORA, "fora da lista do grupo do Claude Desktop, lida depois de ele nascer"
    if job is None:
        return FORA, "o programa de teste não está em grupo nenhum"
    do_desktop = [p for p in job if p != pid and e_do_desktop(p)]
    if not do_desktop:
        return FORA, "o grupo do programa de teste não tem processo do Claude Desktop"
    horas = [h for h in (inicio_do_processo(p) for p in do_desktop) if h is not None]
    if horas:
        primeiro = min(horas)
        mais_antigos = [p for p in job if p != pid and p not in do_desktop and (inicio_do_processo(p) or primeiro) < primeiro]
        if mais_antigos:
            return FORA, "o grupo do programa de teste tem processos mais antigos que o Claude Desktop: não é o dele"
    return None, ("o grupo do programa de teste tem o Claude Desktop e não deu para separar do grupo dele"
                  + (f"; {lista.motivo}" if not lista.lido else ""))


def testar_caminho_novo(*, iniciar_=None, lista=None, espera_s: float = 10.0) -> dict:
    """O teste do doctor, sem mudar nada no computador: inicia pelo caminho novo um programa inofensivo (este
    arquivo, modo sonda, no Python de base, numa pasta temporária), confere de quem ele é filho, se recebeu o
    ambiente inteiro (com uma marca) e se ficou fora do grupo do Claude Desktop (conferir_sonda), e o encerra.
    {"ok": False, "motivo"} não deu (inclusive: ficou no grupo); {"ok": True, "conferido": bool, "como", os números}.
    `lista` troca o grupo_do_desktop nos testes."""
    import shutil
    import tempfile

    if not no_windows():
        return {"ok": True, "fora_do_windows": True}
    pasta = Path(tempfile.mkdtemp(prefix="auto-bridge-sonda-"))
    arq = pasta / "sonda.json"
    marca = f"{os.getpid()}-{time.time_ns()}"
    amb = {**os.environ, VARIAVEL_SONDA: marca}
    ini = None
    try:
        try:
            ini = (iniciar_ or iniciar)(subprocess.list2cmdline([python_de_base(), "-I", str(ARQUIVO), "sonda", str(arq)]),
                                        pasta, amb)  # fmt: skip
        except FalhaCim as e:
            return {"ok": False, "motivo": str(e)}
        pai = _nome_do_pai(ini.pid)
        fim = time.monotonic() + espera_s
        dados = None
        while time.monotonic() < fim and dados is None:
            try:
                dados = json.loads(arq.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                time.sleep(0.1)
        if dados is None:
            return {"ok": False, "motivo": f"o programa de teste não respondeu em {espera_s:g} s"}
        esperadas = len(linhas_do_ambiente(amb))
        if dados.get("marca") != marca or dados.get("variaveis") != esperadas:
            return {"ok": False, "motivo": f"o ambiente não chegou inteiro ({dados.get('variaveis')} de {esperadas} variáveis)"}
        resultado, como = conferir_sonda(int(dados.get("pid") or ini.pid), pai, dados.get("job"), (lista or grupo_do_desktop)())
        if resultado == DENTRO:
            return {"ok": False, "motivo": como}
        return {"ok": True, "conferido": resultado == FORA, "como": como, "segundos": ini.segundos, "pai": pai,
                "variaveis": esperadas}  # fmt: skip
    finally:
        try:
            (pasta / "sonda.json.fim").write_text("", encoding="utf-8")
        except OSError:
            pass
        if ini is not None and vivo(ini.pid, ini.inicio):
            time.sleep(0.5)
            if vivo(ini.pid, ini.inicio):
                encerrar_marcados([str(arq), "sonda"])
        shutil.rmtree(pasta, ignore_errors=True)


def _nome_do_pai(pid: int) -> str | None:
    try:
        import psutil

        pai = psutil.Process(pid).parent()
        return pai.name() if pai else None
    except Exception:  # noqa: BLE001
        return None


def main(argv: list[str]) -> int:
    if argv[:1] == ["lista"]:
        print(json.dumps({"pid": os.getpid(), "pids": lista_do_meu_job()}))
        return 0
    if len(argv) == 2 and argv[0] == "sonda":
        _sonda(argv[1])
        return 0
    print("uso: python grupo.py lista | sonda <arquivo>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
