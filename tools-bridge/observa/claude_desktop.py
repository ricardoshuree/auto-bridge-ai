r"""claude_desktop.py · fechar e abrir o Claude Desktop para a aba Upgrade.

Só depois do clique na aba Upgrade: o atualizar.py o chama nas etapas "Fechar", "Abrir" e "Esperar a ponte". O chat e
o Claude Code continuam sem poder reiniciar o Claude Desktop; a pessoa reinicia pelo botão ou à mão.

  Reconhece    o Claude Desktop pela pasta do executável: a do pacote do Windows (Get-AppxPackage, editora Anthropic)
               ou %LOCALAPPDATA%\AnthropicClaude. Nunca só pelo nome: o Claude Code também se chama claude.exe, em
               outra pasta. Ficam de fora, mesmo dentro dessas pastas, o próprio processo, os ancestrais dele e os
               descendentes de um executor de Sprint (o executor.py e o Claude Code que ele roda), e os serviços do
               Windows que o pacote instala (filhos do services.exe: não são o aplicativo, e o Windows os cuida).
  Fecha        os processos reconhecidos (os principais primeiro), e espera nenhum sobrar.
  Abre         pelo que está instalado na hora: o pacote pelo shell:AppsFolder (o explorer abre, e ele nasce fora
               deste processo), ou o Update.exe --processStart da instalação antiga.
  Espera       a ponte deste projeto: o servidor.py desta cópia aberto pelo Claude Desktop depois do abrir, de pé por
               alguns segundos (o código no disco já é o da versão nova).

Todo acesso ao sistema (a lista de processos, encerrar, abrir, os pacotes, o relógio) fica atrás do objeto Sistema:
os testes trocam por um de mentira. Nenhum teste fecha ou abre o Claude Desktop de verdade.

Só leitura, à mão:
    tools-bridge\.venv\Scripts\python.exe tools-bridge\observa\claude_desktop.py --lista
mostra o que fecharia (sem fechar nada) e confere que nenhum processo do Claude Code está na lista.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

LIMITE_FECHAR_S = 20
LIMITE_ABRIR_S = 60
LIMITE_PONTE_S = 120
DE_PE_S = 3  # a ponte precisa ficar de pé esse tempo para valer
EDITORA = "Anthropic"

_SCRIPT_PACOTES = (
    "$ErrorActionPreference='Stop'; $o=@(); "
    "foreach($p in @(Get-AppxPackage -Name 'Claude' -ErrorAction SilentlyContinue)){ "
    "$ids=@(); try{ $ids=@((Get-AppxPackageManifest $p).Package.Applications.Application | ForEach-Object { $_.Id }) }catch{}; "
    "$o+=[pscustomobject]@{pasta=$p.InstallLocation; familia=$p.PackageFamilyName; editora=$p.Publisher; apps=$ids} }; "
    "ConvertTo-Json -InputObject @($o) -Compress -Depth 4"
)


def _dentro(arquivo: str | None, pasta: str | None) -> bool:
    if not arquivo or not pasta:
        return False
    a, p = os.path.normcase(os.path.abspath(arquivo)), os.path.normcase(os.path.abspath(pasta)).rstrip("\\/")
    return a.startswith(p + os.sep)


class Sistema:
    """O acesso de verdade ao Windows."""

    def processos(self) -> list[dict]:
        import psutil

        saida = []
        for p in psutil.process_iter(["pid", "ppid", "name", "exe", "cmdline", "create_time"]):
            i = p.info
            saida.append({"pid": i["pid"], "ppid": i["ppid"], "nome": i["name"], "exe": i["exe"], "cmdline": i["cmdline"] or [],
                          "inicio": i["create_time"]})  # fmt: skip
        return saida

    def pacotes(self) -> list[dict]:
        """As instalações do Claude Desktop agora: [{pasta, abrir (comando), tipo}]."""
        saida = []
        try:
            r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT_PACOTES], capture_output=True,
                               timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))  # fmt: skip
            lista = json.loads(r.stdout.decode("utf-8", errors="replace") or "[]")
        except (OSError, subprocess.TimeoutExpired, ValueError):
            lista = []
        for p in lista if isinstance(lista, list) else []:
            if not isinstance(p, dict) or EDITORA not in str(p.get("editora") or "") or not p.get("pasta"):
                continue
            app = (p.get("apps") or ["Claude"])[0]
            saida.append({"tipo": "pacote", "pasta": str(p["pasta"]),
                          "abrir": ["explorer.exe", f"shell:AppsFolder\\{p['familia']}!{app}"]})  # fmt: skip
        antiga = Path(os.environ.get("LOCALAPPDATA") or "~") / "AnthropicClaude"
        if (antiga / "Update.exe").is_file():
            saida.append({"tipo": "antiga", "pasta": str(antiga), "abrir": [str(antiga / "Update.exe"), "--processStart", "claude.exe"]})
        return saida

    def encerrar(self, pid: int) -> None:
        import psutil

        try:
            psutil.Process(pid).kill()
        except psutil.Error:
            pass

    def iniciar(self, comando: list[str]) -> None:
        subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True,
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))  # fmt: skip

    def agora(self) -> float:
        return time.time()

    def dormir(self, s: float) -> None:
        time.sleep(s)

    def eu(self) -> int:
        return os.getpid()


def _e_executor(p: dict) -> bool:
    return any(Path(str(x)).name == "executor.py" for x in p.get("cmdline") or [])


def _e_claude_code(p: dict) -> bool:
    r"""O Claude Code: o claude.exe do SDK (claude_agent_sdk\_bundled) ou um claude fora das pastas do Claude Desktop."""
    exe = str(p.get("exe") or "")
    return Path(exe).name.lower() == "claude.exe" and ("claude_agent_sdk" in exe.replace("\\", "/").lower() or "_bundled" in exe.lower())


class ClaudeDesktop:
    def __init__(self, sistema: Sistema | None = None):
        self.s = sistema or Sistema()

    # o que é do Claude Desktop

    def _de_fora(self, procs: list[dict]) -> set[int]:
        """Os pids que nunca entram: o próprio processo e os ancestrais, e os descendentes de um executor."""
        por_pid = {p["pid"]: p for p in procs}
        fora, pid = set(), self.s.eu()
        while pid in por_pid and pid not in fora:
            fora.add(pid)
            pid = por_pid[pid].get("ppid")
        filhos: dict[int, list[int]] = {}
        for p in procs:
            filhos.setdefault(p.get("ppid"), []).append(p["pid"])
        pilha, vistos = [p["pid"] for p in procs if _e_executor(p) or _e_claude_code(p)], set()
        while pilha:
            k = pilha.pop()
            if k in vistos:
                continue
            vistos.add(k)
            fora.add(k)
            pilha.extend(filhos.get(k, []))
        return fora

    def lista(self, pacotes: list[dict] | None = None) -> list[dict]:
        """O que fecharia agora (só lê): os processos com o executável numa pasta do Claude Desktop."""
        pacotes = self.s.pacotes() if pacotes is None else pacotes
        procs = self.s.processos()
        fora = self._de_fora(procs)
        pastas = [p["pasta"] for p in pacotes]
        nomes = {p["pid"]: str(p.get("nome") or "").lower() for p in procs}
        return [p for p in procs if p["pid"] not in fora and not _e_claude_code(p) and nomes.get(p.get("ppid")) != "services.exe"
                and any(_dentro(p.get("exe"), x) for x in pastas)]  # fmt: skip

    def fechar(self) -> dict:
        pacotes = self.s.pacotes()
        if not pacotes:
            return {"estado": "sem_instalacao", "motivo": "não achei o Claude Desktop instalado (nem o pacote do Windows, nem a pasta AnthropicClaude)"}
        alvo = self.lista(pacotes)
        if not alvo:
            return {"estado": "nao_estava_aberto", "fechados": 0}
        pids = {p["pid"] for p in alvo}
        principais = [p for p in alvo if p.get("ppid") not in pids]
        for p in principais + [p for p in alvo if p not in principais]:
            self.s.encerrar(p["pid"])
        fim = self.s.agora() + LIMITE_FECHAR_S
        while True:
            sobra = [p for p in self.lista(pacotes) if p["pid"] in pids]
            if not sobra:
                return {"estado": "fechado", "fechados": len(alvo)}
            if self.s.agora() >= fim:
                return {"estado": "nao_fechou", "motivo": f"{len(sobra)} processos do Claude Desktop continuaram abertos depois de {LIMITE_FECHAR_S} s"}
            self.s.dormir(0.5)

    def abrir(self) -> dict:
        pacotes = self.s.pacotes()  # pelo que está instalado agora (a versão do Claude Desktop pode ter mudado)
        if not pacotes:
            return {"estado": "sem_instalacao", "motivo": "não achei o Claude Desktop instalado"}
        try:
            self.s.iniciar(pacotes[0]["abrir"])
        except OSError as e:
            return {"estado": "nao_abriu", "motivo": f"o Windows não abriu o Claude Desktop ({type(e).__name__}: {e})"}
        fim = self.s.agora() + LIMITE_ABRIR_S
        while self.s.agora() < fim:
            if self.lista(pacotes):
                return {"estado": "aberto"}
            self.s.dormir(1)
        return {"estado": "nao_abriu", "motivo": f"o Claude Desktop não apareceu em {LIMITE_ABRIR_S} s"}

    def esperar_ponte(self, copia: Path, desde: float) -> dict:
        servidor = Path(copia) / "tools-bridge" / "ponte" / "servidor.py"
        fim = self.s.agora() + LIMITE_PONTE_S
        visto: dict[int, float] = {}
        pastas = [p["pasta"] for p in self.s.pacotes()]
        while self.s.agora() < fim:
            procs = self.s.processos()
            por_pid = {p["pid"]: p for p in procs}
            for p in procs:
                if (p.get("inicio") or 0) + 1 < desde or not any(_dentro_igual(x, servidor) for x in p.get("cmdline") or []):
                    continue
                pai = por_pid.get(p.get("ppid")) or {}
                if not any(_dentro(pai.get("exe"), x) for x in pastas):
                    continue
                visto.setdefault(p["pid"], self.s.agora())
                if self.s.agora() - visto[p["pid"]] >= DE_PE_S:
                    return {"estado": "respondeu", "nota": f"a ponte subiu com o código novo (pid {p['pid']})"}
            self.s.dormir(1)
        return {"estado": "sem_resposta", "motivo": f"a ponte deste projeto não subiu em {LIMITE_PONTE_S} s depois de abrir o Claude Desktop"}


def _dentro_igual(arg: str, arquivo: Path) -> bool:
    try:
        return os.path.normcase(os.path.abspath(str(arg))) == os.path.normcase(os.path.abspath(arquivo))
    except (TypeError, ValueError):
        return False


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv != ["--lista"]:
        print("uso: claude_desktop.py --lista   (só mostra o que fecharia; não fecha nada)")
        return 1
    cd = ClaudeDesktop()
    procs = cd.s.processos()
    pacotes = cd.s.pacotes()
    lista = cd.lista(pacotes)
    codigo = [p for p in procs if _e_claude_code(p)]
    print("Instalações do Claude Desktop:", ", ".join(f"{p['tipo']}" for p in pacotes) or "nenhuma")
    print(f"Fecharia {len(lista)} processos:")
    for p in lista:
        print(f"  pid {p['pid']}  {p['nome']}  (pai {p['ppid']})")
    nos_dois = {p["pid"] for p in lista} & {p["pid"] for p in codigo}
    print(f"Processos do Claude Code agora: {len(codigo)}; na lista do que fecharia: {len(nos_dois)}")
    return 0 if not nos_dois else 2


if __name__ == "__main__":
    raise SystemExit(main())
