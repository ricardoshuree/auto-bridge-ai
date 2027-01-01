r"""
tools-bridge/observa/firewall.py — o observa aberto nos outros aparelhos: a leitura do firewall do Windows e o pedido
de liberação, pelo caminho único tools-bridge\observa\firewall.ps1 (o mesmo do start.ps1 e do uninstall.ps1).

  ler        firewall.ps1 ler: liberado, fechado, python_bloqueado (uma regra bloqueia o Python exato do observa),
             rede_publica (o Windows marca a rede de agora como pública), rede_dominio (de empresa: a liberação do
             auto-bridge vale só na rede privada, e nada é pedido) ou nao_li, com o motivo. Sem administrador.
  liberar    firewall.ps1 pedir-liberar: a janela de administrador do Windows, uma só, com o comando fixo (a porta e o
             processo são os deste observa; nada vem da página). Recusado na janela (1223): não pede de novo sozinho
             (fica o botão Liberar). Depois, lê o firewall de novo. "privada": no mesmo clique, marca a rede de agora
             como privada (só pelo botão, nunca sozinho).
  quando     ao salvar a rede ligada na aba Configurações (se a porta está fechada e a recusa não está guardada) e no
             botão Liberar; nunca numa entrega da ponte (quem chama lá é o start.ps1, que não pede).

Os dados ficam em %LOCALAPPDATA%\auto-bridge (AUTO_BRIDGE_FIREWALL_PASTA nos testes): o registro do que foi feito
(firewall-<porta>.json, que o desinstalar desfaz), o resultado da última liberação e a recusa guardada. Nos testes,
AUTO_BRIDGE_FIREWALL_FALSO troca as funções do firewall.ps1 que tocam o Windows: nenhum teste muda o firewall.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "firewall.ps1"
RECUSADO = 1223
LIMITE_LER_S = 60
LIMITE_PEDIDO_S = 600  # a janela de administrador e a liberação
SITUACOES_QUE_PEDEM = ("fechado", "python_bloqueado")  # a rede pública só pelo botão (marcar a rede é escolha de quem clica); a de domínio, nunca


def pasta_local() -> Path:
    return Path(os.environ.get("AUTO_BRIDGE_FIREWALL_PASTA") or Path(os.environ.get("LOCALAPPDATA", "")) / "auto-bridge")


def comando(acao: str, porta: int, processo: int, raiz: Path | None = None, privada: bool = False) -> list[str]:
    """O comando fixo do firewall.ps1 (as ações e os números vêm do observa, nunca da página)."""
    if acao not in ("ler", "pedir-liberar"):
        raise ValueError(acao)
    cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT), acao,
           "-Porta", str(int(porta)), "-Processo", str(int(processo)), "-Pasta", str(pasta_local())]  # fmt: skip
    if raiz is not None:
        cmd += ["-Raiz", str(raiz)]
    if privada:
        cmd.append("-Privada")
    return cmd


def _rodar(cmd: list[str], limite_s: float) -> tuple[int, str, str]:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=limite_s,
                       check=False, creationflags=flags)  # fmt: skip
    return r.returncode, r.stdout or "", r.stderr or ""


def ler(porta: int, processo: int) -> dict:
    """firewall.ps1 ler → {"situacao", "por", "programa", "bloqueios", "rede", ...}; {"situacao": "nao_li", "motivo"}.
    Nunca levanta e nunca altera o firewall."""
    if sys.platform != "win32":
        return {"situacao": "nao_li", "motivo": "só no Windows"}
    try:
        _codigo, saida, erro = _rodar(comando("ler", porta, processo), LIMITE_LER_S)
    except subprocess.TimeoutExpired:
        return {"situacao": "nao_li", "motivo": f"a leitura das regras passou de {LIMITE_LER_S} s"}
    except OSError as e:
        return {"situacao": "nao_li", "motivo": f"o PowerShell não abriu ({type(e).__name__}: {e})"}
    linhas = [x.strip() for x in saida.splitlines() if x.strip()]
    try:
        d = json.loads(linhas[-1]) if linhas else None
    except json.JSONDecodeError:
        d = None
    if isinstance(d, dict) and isinstance(d.get("situacao"), str):
        return d
    motivo = next((x.strip() for x in erro.splitlines() if x.strip()), "") or f"resposta inesperada ({(linhas[-1] if linhas else 'vazia')[:80]})"
    return {"situacao": "nao_li", "motivo": motivo[:300]}


def pedir(porta: int, processo: int, raiz: Path, privada: bool = False) -> int:
    """firewall.ps1 pedir-liberar: abre a janela de administrador e espera. O código do liberar, ou RECUSADO."""
    try:
        return _rodar(comando("pedir-liberar", porta, processo, raiz, privada), LIMITE_PEDIDO_S)[0]
    except (OSError, subprocess.SubprocessError):
        return -1


def arquivo_do_resultado() -> Path:
    return pasta_local() / "firewall-resultado.json"


def recusado(porta: int) -> bool:
    """A recusa na janela do Windows guardada para esta porta (o botão Liberar a apaga ao liberar)."""
    return (pasta_local() / f"firewall-{int(porta)}-recusado.json").is_file()


def _ler_resultado() -> dict | None:
    try:
        d = json.loads(arquivo_do_resultado().read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


class Liberacao:
    """A liberação em curso ou a última (só em memória). Uma por vez. `porta` e `processo`: funções (o observa só sabe
    a porta depois de subir); `pedir_` e `ler_`: os testes trocam."""

    def __init__(self, raiz: Path, porta, processo=os.getpid, pedir_=None, ler_=None):
        self.raiz = Path(raiz)
        self.porta = porta
        self.processo = processo
        self.pedir = pedir_ or pedir
        self.ler = ler_ or ler
        self.trava = threading.Lock()
        self.op: dict | None = None  # {etapa, origem, privada, hora, motivo, depois}
        self._linha: threading.Thread | None = None

    def ocupado(self) -> bool:
        op = self.op
        return bool(op) and op.get("etapa") in ("conferindo", "esperando_windows")

    def iniciar(self, origem: str, privada: bool = False, so_se_fechado: bool = False) -> dict:
        """Começa numa linha de fundo. so_se_fechado (ao salvar): lê antes e só pede com a porta fechada ou o Python
        bloqueado, e sem a recusa guardada. Outra em curso → ValueError."""
        with self.trava:
            if self.ocupado():
                raise ValueError("já há uma liberação em curso")
            self.op = {"etapa": "conferindo" if so_se_fechado else "esperando_windows", "origem": origem, "privada": bool(privada),
                       "hora": datetime.now().astimezone().isoformat(timespec="seconds"), "motivo": None, "depois": None}  # fmt: skip
            op = self.op
        self._linha = threading.Thread(target=self._rodar, args=(op, so_se_fechado), name="firewall-liberar", daemon=True)
        self._linha.start()
        return dict(op)

    def esperar(self, limite_s: float | None = None) -> None:
        """Espera a liberação em curso terminar (a janela do Windows pode esperar até LIMITE_PEDIDO_S)."""
        linha = self._linha
        if linha is not None:
            linha.join(limite_s)

    def _rodar(self, op: dict, so_se_fechado: bool) -> None:
        porta, processo = int(self.porta()), int(self.processo())
        if so_se_fechado:
            antes = self.ler(porta, processo)
            if antes.get("situacao") not in SITUACOES_QUE_PEDEM or recusado(porta):
                op.update(etapa="sem_pedido", depois=antes,
                          motivo="recusado antes na janela do Windows: só pelo botão Liberar" if recusado(porta) else None)  # fmt: skip
                return
            op["etapa"] = "esperando_windows"
        arq = arquivo_do_resultado()
        try:
            antes_mtime = arq.stat().st_mtime_ns
        except OSError:
            antes_mtime = None
        codigo = self.pedir(porta, processo, self.raiz, op["privada"])
        if codigo == RECUSADO:
            op.update(etapa="recusado", motivo="recusado na janela do Windows: nada mudou", depois=self.ler(porta, processo))
            return
        r = _ler_resultado()
        try:
            novo = arq.stat().st_mtime_ns != antes_mtime
        except OSError:
            novo = False
        depois = self.ler(porta, processo)
        if not r or not novo or r.get("acao") != "liberar":
            op.update(etapa="falhou", depois=depois, motivo=f"não li o resultado do firewall.ps1 (código {codigo}): não sei o que mudou")
            return
        if r.get("codigo") != 0:
            op.update(etapa="falhou", depois=depois, motivo=r.get("motivo") or f"o firewall.ps1 terminou com o código {codigo}")
            return
        op.update(etapa="feito", depois=depois, criada=r.get("criada"), desligadas=r.get("desligadas"), marcou_privada=r.get("privada"))
