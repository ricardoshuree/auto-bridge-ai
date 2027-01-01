r"""
tools-bridge/observa/computador.py — o cartão "Este computador" da aba Ciclo: a velocidade da ponte, o botão Ajustar e a
solução de problemas (desenho aprovado: docs\planejamento\desempenho_rascunho.html).

  a medida     a última medida gravada no começo de uma Sprint (campo velocidade do estado.json) ou a medida curta
               que o botão "Medir de novo" roda aqui (velocidade.medir, a mesma do executor; guardada só em memória);
               vale a mais nova. Razão de 1,5 ou mais: "lenta".
  Ajustar e    o desempenho.ps1 da raiz do auto-bridge, pela janela de administrador do Windows (Start-Process -Verb
  Desfazer     RunAs), com o comando fixo: nada da página entra nele. O script grava o resultado em
               %LOCALAPPDATA%\auto-bridge\desempenho-resultado.json (programas e falhas), lido depois que a janela
               fecha. Recusado na janela (código 1223): nada mudou. Depois do ajuste, mede de novo sozinho.
  solução de   só lê e explica: os programas ajustados (a lista do ajustar), a tomada, o plano de energia, o uso do
  problemas    processador e o espaço no disco; o antivírus aparece como "não conferido".

Os testes trocam o lançador (lancar_admin) e a medida (medir): nenhum teste abre a janela de administrador nem muda o
Windows de verdade.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ponte"))

import velocidade  # noqa: E402  (a medida curta e a leitura da tomada e do plano de energia)

RAZAO_AVISO = velocidade.RAZAO_AVISO
RECUSADO = 1223  # ERROR_CANCELLED: a pessoa disse não na janela do Windows
ACOES_ADMIN = ("ajustar", "desfazer")
ACOES = ("medir", "conferir", *ACOES_ADMIN)
LIMITE_ADMIN_S = 600  # a janela de administrador e o ajuste; passou disso, a tela diz que não soube o resultado
PROCESSADOR_OCUPADO = 60  # % de uso de outro programa que já atrapalha a medida
DISCO_POUCO_GB = 10


def arquivo_da_lista() -> Path:
    return Path(os.environ.get("AUTO_BRIDGE_DESEMPENHO_LISTA") or Path(os.environ.get("LOCALAPPDATA", "")) / "auto-bridge" / "desempenho-ajustados.txt")


def arquivo_do_resultado() -> Path:
    return Path(os.environ.get("AUTO_BRIDGE_DESEMPENHO_RESULTADO") or Path(os.environ.get("LOCALAPPDATA", "")) / "auto-bridge" / "desempenho-resultado.json")


def ajustados() -> list[str]:
    """Os programas da lista do ajustar neste computador (vazia sem a lista)."""
    try:
        return [x.strip().lstrip("\ufeff") for x in arquivo_da_lista().read_text(encoding="utf-8-sig").splitlines() if x.strip()]
    except OSError:
        return []


def ler_resultado() -> dict | None:
    try:
        d = json.loads(arquivo_do_resultado().read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def medida_do_estado(estados: list) -> dict | None:
    """A última medida gravada no começo de uma Sprint: [(id, estado.json)] na ordem do id → a mais nova com o campo
    velocidade, com a Sprint de onde veio."""
    for id_, est in reversed(estados):
        if isinstance(est, dict) and isinstance(est.get("velocidade"), dict):
            v = est["velocidade"]
            return {**_campos(v), "origem": "sprint", "sprint": (str(est.get("etapa") or ""), str(est.get("lote") or "")), "execucao": id_}
    return None


def _campos(v: dict) -> dict:
    return {"medido": bool(v.get("medido")), "ponte_s": v.get("ponte_s"), "direto_s": v.get("direto_s"), "razao": v.get("razao"),
            "hora": v.get("hora"), "na_tomada": v.get("na_tomada"), "plano_energia": v.get("plano_energia"),
            "motivo": v.get("motivo")}  # fmt: skip


def _data(iso) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else None


def mais_nova(a: dict | None, b: dict | None) -> dict | None:
    if not a or not b:
        return a or b
    da, db = _data(a.get("hora")), _data(b.get("hora"))
    if da and db:
        return a if da >= db else b
    return a if da else b


def _inteiro(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else 0


def lenta(m: dict | None) -> bool:
    return bool(m and m.get("medido") and isinstance(m.get("razao"), int | float) and m["razao"] >= RAZAO_AVISO)


def comando_admin(raiz: Path, acao: str) -> list[str]:
    """O comando que abre a janela de administrador do Windows e espera: o desempenho.ps1 da raiz com a ação fixa. O
    código de saída é o do script; recusado na janela, RECUSADO."""
    if acao not in ACOES_ADMIN:
        raise ValueError(acao)
    script = str(Path(raiz) / "desempenho.ps1").replace("'", "''")
    ps = ("$ErrorActionPreference='Stop';try{$p=Start-Process -FilePath 'powershell.exe' -Verb RunAs -PassThru -Wait "
          "-WindowStyle Hidden -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',"
          f"'\"{script}\"','{acao}');exit $p.ExitCode}}catch{{exit {RECUSADO}}}")  # fmt: skip
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps]


def lancar_admin(raiz: Path, acao: str) -> int:
    """Roda o comando_admin e devolve o código (o do script, ou RECUSADO). Nunca levanta."""
    try:
        r = subprocess.run(comando_admin(raiz, acao), capture_output=True, timeout=LIMITE_ADMIN_S,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))  # fmt: skip
        return r.returncode
    except (OSError, subprocess.SubprocessError):
        return -1


def uso_do_processador() -> float | None:
    try:
        import psutil

        return round(psutil.cpu_percent(interval=0.5))
    except Exception:  # noqa: BLE001 (só leitura)
        return None


def espaco_livre_gb(pasta: Path) -> float | None:
    try:
        return round(shutil.disk_usage(pasta).free / 1024**3)
    except OSError:
        return None


def conferir(raiz: Path, energia=None, processador=None, disco=None) -> list[dict]:
    """A solução de problemas: cada item {nome, estado (ok, atencao ou nao_conferido), valor, dica}. Só lê."""
    e = (energia or velocidade.energia)()
    n = len(ajustados())
    itens = [{"nome": "Programas da ponte sem o freio", "estado": "ok" if n else "atencao",
              "valor": f"{n} na lista do ajuste" if n else "nenhum ajustado",
              "dica": None if n else "Use o botão Ajustar: sem ele, o Windows segue freando os programas que a ponte inicia."}]  # fmt: skip
    tomada = e.get("na_tomada")
    itens.append({"nome": "Energia", "estado": "ok" if tomada in (True, None) or e.get("bateria") is False else "atencao",
                  "valor": "na tomada" if tomada else "na bateria" if tomada is False else "não lida",
                  "dica": "Ligue o computador na tomada e confira de novo." if tomada is False else None})  # fmt: skip
    plano = e.get("plano_energia")
    economia = bool(plano) and any(p in plano.lower() for p in ("economia", "power saver", "economizador"))
    itens.append({"nome": "Plano de energia", "estado": "atencao" if economia else "ok" if plano else "nao_conferido",
                  "valor": plano or "não lido",
                  "dica": "O plano de economia deixa o processador mais lento: troque para Equilibrado nas Configurações do Windows." if economia else None})  # fmt: skip
    cpu = (processador or uso_do_processador)()
    itens.append({"nome": "Processador ocupado por outro programa", "estado": "nao_conferido" if cpu is None else "atencao" if cpu >= PROCESSADOR_OCUPADO else "ok",
                  "valor": "não lido" if cpu is None else f"{cpu}% em uso",
                  "dica": "Veja no Gerenciador de Tarefas qual programa está usando mais, antes de começar outra Sprint." if cpu is not None and cpu >= PROCESSADOR_OCUPADO else None})  # fmt: skip
    livre = (disco or espaco_livre_gb)(raiz)
    itens.append({"nome": "Espaço livre no disco", "estado": "nao_conferido" if livre is None else "atencao" if livre < DISCO_POUCO_GB else "ok",
                  "valor": "não lido" if livre is None else f"{livre} GB",
                  "dica": "Pouco espaço deixa tudo mais lento: libere espaço no disco." if livre is not None and livre < DISCO_POUCO_GB else None})  # fmt: skip
    itens.append({"nome": "Antivírus", "estado": "nao_conferido", "valor": "não conferido",
                  "dica": "O observa não consegue medir o efeito do antivírus, e não mexe nele."})
    return itens


class Estado:
    """A operação em curso ou a última (só em memória) e a medida curta feita aqui. Uma operação por vez."""

    def __init__(self, raiz: Path | None, lancar=lancar_admin, medir=None, conferir_=conferir):
        self.raiz = Path(raiz) if raiz else None
        self.lancar = lancar
        self.medir = medir or (lambda: velocidade.medir(limite_s=30.0))
        self.conferir = conferir_
        self.trava = threading.Lock()
        self.op: dict | None = None  # {acao, etapa, antes, depois, programas, falhas, motivo, hora, problemas}
        self.medida_local: dict | None = None
        self.problemas: list | None = None
        self._linha: threading.Thread | None = None
        self._rodando = None

    def ocupado(self) -> bool:
        op = self.op
        return bool(op) and op.get("etapa") in ("esperando_windows", "medindo")

    def _medir(self) -> dict:
        try:
            m = self.medir()
        except Exception as e:  # noqa: BLE001 (a tela mostra o motivo)
            m = {"medido": False, "motivo": f"{type(e).__name__}: {e}"}
        m = {**_campos(m), "origem": "observa"}
        if not m.get("hora"):
            m["hora"] = datetime.now().astimezone().isoformat(timespec="seconds")
        self.medida_local = m
        return m

    def iniciar(self, acao: str, antes: dict | None, rodando=None) -> dict:
        """Começa a ação numa linha de fundo e devolve a operação. Outra em curso → ValueError. rodando: função que dá o
        nome da Sprint rodando (ou None), conferida de novo logo antes de abrir a janela do Windows."""
        with self.trava:
            if self.ocupado():
                raise ValueError("já há uma medida ou um ajuste em curso")
            hora = datetime.now().astimezone().isoformat(timespec="seconds")
            self.op = {"acao": acao, "etapa": "medindo" if acao == "medir" else "esperando_windows", "antes": antes,
                       "depois": None, "programas": None, "falhas": None, "mudaram": None, "motivo": None, "hora": hora}  # fmt: skip
            op = self.op
        self._rodando = rodando
        alvo = self._medir_so if acao == "medir" else self._ajustar
        self._linha = threading.Thread(target=alvo, args=(op,), name=f"desempenho-{acao}", daemon=True)
        self._linha.start()
        return dict(op)

    def _medir_so(self, op: dict) -> None:
        m = self._medir()
        op.update(depois=m, etapa="feito" if m.get("medido") else "falhou", motivo=None if m.get("medido") else m.get("motivo"))

    def _ajustar(self, op: dict) -> None:
        arq = arquivo_do_resultado()
        try:
            antes_mtime = arq.stat().st_mtime_ns
        except OSError:
            antes_mtime = None
        try:
            roda = self._rodando() if self._rodando else None
        except Exception:  # noqa: BLE001 (sem saber, não abre a janela)
            roda = "não consegui conferir"
        if roda:
            op.update(etapa="falhou", motivo=f"há uma Sprint rodando ({roda}): o ajuste muda os programas que ela usa; a janela do Windows não foi aberta e nada mudou")  # fmt: skip
            return
        codigo = self.lancar(self.raiz, op["acao"])
        if codigo == RECUSADO:
            op.update(etapa="recusado", motivo="recusado na janela do Windows: nada mudou")
            return
        r = ler_resultado()
        try:
            novo = arq.stat().st_mtime_ns != antes_mtime
        except OSError:
            novo = False
        if not r or not novo or r.get("acao") != op["acao"]:
            op.update(etapa="falhou", motivo=f"não li o resultado do desempenho.ps1 (código {codigo}): não sei o que mudou")
            return
        total, falhas = _inteiro(r.get("programas")), _inteiro(r.get("falhas"))
        # O desempenho.ps1 grava o total também quando diz "nada foi mudado" (sem powercfg, sem administrador): com o
        # motivo, nenhum mudou; sem ele, mudaram os que não falharam.
        mudaram = 0 if r.get("motivo") else max(total - falhas, 0)
        op.update(programas=total, falhas=falhas, mudaram=mudaram, motivo=r.get("motivo"))
        # nada mudou: falha com o motivo, também com o código 0 ("nada a desfazer": a lista sumiu entre a tela e o clique)
        if not mudaram and (codigo != 0 or r.get("motivo")):
            motivo = r.get("motivo") or (f"{'o programa falhou' if falhas == 1 else f'os {falhas} programas falharam'}: nada mudou"
                                         if falhas else f"o desempenho.ps1 terminou com o código {codigo}: nada mudou")  # fmt: skip
            op.update(etapa="falhou", motivo=motivo)
            return
        op["etapa"] = "medindo"
        depois = self._medir()
        op.update(depois=depois, etapa="feito")
        if op["acao"] == "ajustar" and lenta(depois):
            self.problemas = self.conferir(self.raiz)
            op["problemas"] = self.problemas

    def conferir_agora(self) -> list[dict]:
        self.problemas = self.conferir(self.raiz)
        return self.problemas
