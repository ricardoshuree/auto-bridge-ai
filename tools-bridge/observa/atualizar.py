r"""atualizar.py · o processo que corre a lista das etapas da aba Upgrade.

Nasce de um clique na aba Upgrade, fora do observa e do grupo de processos do Claude Desktop (o observa o inicia pelo
Win32_Process.Create, o mesmo caminho da ponte: tools-bridge\ponte\grupo.py). Faz as etapas em ordem e grava cada uma
ao começar e ao terminar em x_backup\observa\atualizacao\andamento.json; a tela só lê. Fechar a página ou reiniciar o
observa não para nada.

As etapas (o desenho aprovado, docs\planejamento\update_prototipo.html):
  Conferir    nenhuma Sprint rodando neste computador; baixar a versão nova (a pasta do modelo: git clone ou git
              pull --ff-only); conferir a pasta e o git do projeto (update.ps1 -SoConferir); guardar a mudança do
              bridge.yaml (um commit só desse arquivo, se for a única recusa)
  Atualizar   as do próprio update.ps1, contadas na hora por ele (-Andamento): branch, cópia de segurança, troca da
              base, Instruções do Project, versao_metodo, ferramentas (uv sync), doctor e o commit, sem envio
  Reiniciar   o observa (start.ps1 restart) e o Claude Desktop (claude_desktop.py: fecha, abre e espera a ponte deste
              projeto), só depois de conferir de novo que não há Sprint rodando

Uso (o observa chama; à mão, só para conferir numa cópia de teste):
    tools-bridge\.venv\Scripts\python.exe tools-bridge\observa\atualizar.py --copia <pasta do auto-bridge> --id <id>
        [--desde observa|fechar|abrir|ponte]
--desde continua uma atualização já instalada a partir dessa etapa (o botão "Continuar de onde parou" e "Reiniciar o
Claude Desktop agora"); o resto do andamento fica como estava.

Já carregado: tudo o que ele usa é importado no início, e os arquivos que o update.ps1 troca (os da cópia) não são lidos
de novo no meio. O update.ps1 que roda é o da pasta do modelo, que a troca não toca.

Uma etapa só ganha "feito" quando aconteceu; a que não se aplica diz isso. Falhou: o motivo, o que fazer e se tudo voltou
como estava (o update.ps1 volta sozinho antes do commit; depois do commit, a versão nova fica instalada).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA.parent / "ponte"))

import atualizacao  # noqa: E402  (gravar_json, versões, as Sprints rodando)
import registrar  # noqa: E402, F401  (carregado já: o atualizacao.sprints_rodando o usa)

try:
    import psutil  # noqa: F401  (carregado já: o claude_desktop.py e o grupo.py usam)
except ImportError:  # pragma: no cover
    psutil = None

PREFIXO_DO_BRANCH = "auto-bridge-"  # o $PrefixoDoBranch do update.ps1
PASTA_DO_ESTADO = Path("x_backup") / "observa" / "atualizacao"  # dentro da pasta do auto-bridge (fora do git)
ARQ_ANDAMENTO, ARQ_SAIDA, ARQ_UPDATE = "andamento.json", "saida.log", "update.jsonl"
ARQ_ERRO = "erro.log"  # o erro inesperado (o saida.log fica aberto pelo cmd que iniciou o processo)
LIMITE_CONFERIR_S = 300  # o update.ps1 -SoConferir faz um git fetch
LIMITE_ATUALIZAR_S = 1800  # o uv sync pode baixar bibliotecas
LIMITE_GIT_S = 300  # git clone e git pull da pasta do modelo
LIMITE_START_S = 120
POWERSHELL = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File"]

# (chave, grupo, texto); {branch} vira o nome do branch novo. As chaves de "Atualizar" são as do update.ps1.
ETAPAS = (
    ("sprints", "Conferir", "Nenhuma Sprint rodando neste computador"),
    ("baixar", "Conferir", "Baixar a versão nova"),
    ("conferir", "Conferir", "Conferir a pasta e o git do projeto"),
    ("guardar", "Conferir", "Guardar a mudança do bridge.yaml"),
    ("branch", "Atualizar", "Criar o branch {branch}"),
    ("backup", "Atualizar", "Fazer a cópia de segurança"),
    ("troca", "Atualizar", "Trocar os arquivos do método"),
    ("regerar", "Atualizar", "Gerar as Instruções do Project"),
    ("versao_metodo", "Atualizar", "Registrar a versão no bridge.yaml"),
    ("uv", "Atualizar", "Atualizar as ferramentas"),
    ("doctor", "Atualizar", "Conferir a instalação"),
    ("commit", "Atualizar", "Gravar o commit, sem enviar nada"),
    ("observa", "Reiniciar", "Reiniciar o observa"),
    ("fechar", "Reiniciar", "Fechar o Claude Desktop"),
    ("abrir", "Reiniciar", "Abrir o Claude Desktop"),
    ("ponte", "Reiniciar", "Esperar a ponte deste projeto"),
)
CHAVES = tuple(e[0] for e in ETAPAS)
DO_UPDATE = CHAVES[CHAVES.index("branch"):CHAVES.index("commit") + 1]
PRIMEIRA_DO_REINICIO = CHAVES.index("observa")
DEPOIS_DO_COMMIT = CHAVES.index("commit") + 1
DESDE = ("observa", "fechar", "abrir", "ponte")


def nome_do_branch(versao: str) -> str:
    """auto-bridge-0-8-0 de "0.8.0": a regra do Get-NomeDoBranch do update.ps1."""
    return PREFIXO_DO_BRANCH + re.sub(r"[^0-9A-Za-z]+", "-", str(versao or "").strip())


def textos(versao: str) -> list[tuple[str, str]]:
    """(grupo, texto) das 16 etapas, com o nome do branch da versão."""
    return [(grupo, texto.format(branch=nome_do_branch(versao))) for _, grupo, texto in ETAPAS]


def etapas_novas(versao: str) -> list[dict]:
    return [{"chave": c, "grupo": g, "texto": t, "estado": "espera", "nota": None} for c, (g, t) in zip(CHAVES, textos(versao))]


def agora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def do_update_ps1(update_ps1: Path) -> tuple[str | None, str | None]:
    """A pasta do modelo e o endereço público, lidos do update.ps1 da cópia ($PastaPadraoDoModelo e $OrigemPublica): a
    regra é a dele, num lugar só."""
    try:
        texto = Path(update_ps1).read_text(encoding="utf-8-sig")
    except OSError:
        return None, None
    m = re.search(r"(?m)^\$PastaPadraoDoModelo\s*=\s*'([^']+)'", texto)
    o = re.search(r"(?m)^\$OrigemPublica\s*=\s*'([^']+)'", texto)
    return (m.group(1) if m else None), (o.group(1) if o else None)


def ultima_linha(texto: str) -> str:
    return next((x.strip() for x in reversed(texto.splitlines()) if x.strip()), "")


def ler_linhas_json(arq: Path) -> list[dict]:
    """As linhas do -Andamento do update.ps1 (as que não se leem ficam de fora: a última pode estar pela metade)."""
    try:
        texto = Path(arq).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []
    saida = []
    for x in texto.splitlines():
        try:
            d = json.loads(x)
        except ValueError:
            continue
        if isinstance(d, dict):
            saida.append(d)
    return saida


class Parar(Exception):
    """A lista para aqui: falha (com o motivo, o que fazer e se tudo voltou) ou falta reiniciar o Claude Desktop."""

    def __init__(self, motivo: str, acao: str = "", *, voltou: bool = False, estado: str = "falha"):
        super().__init__(motivo)
        self.motivo, self.acao, self.voltou, self.estado = motivo, acao, voltou, estado


# ── O sistema (os testes trocam por um de mentira) ──────────────────────────


class Sistema:
    """Tudo o que o atualizar.py faz fora dele: programas, git, as Sprints e o Claude Desktop."""

    def sprints(self, copia: Path) -> list[dict]:
        return atualizacao.sprints_rodando(copia)

    def existe(self, pasta: Path) -> bool:
        return Path(pasta).exists()

    def rodar(self, comando: list[str], pasta: Path, saida: Path, *, limite_s: float, ambiente: dict | None = None,
              a_cada=None) -> tuple[int | None, str]:  # fmt: skip
        """Roda o comando sem janela, com a saída num arquivo (nunca num cano: um processo que ele deixe no ar não prende
        a espera) e a entrada fechada. Devolve o código (None se passou do limite) e a saída lida em UTF-8."""
        saida.parent.mkdir(parents=True, exist_ok=True)
        amb = {**os.environ, **(ambiente or {}), "GIT_TERMINAL_PROMPT": "0", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
        with open(saida, "wb") as f:
            p = subprocess.Popen(comando, cwd=str(pasta), stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, env=amb,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))  # fmt: skip
            fim = time.monotonic() + limite_s
            codigo = None
            while time.monotonic() < fim:
                codigo = p.poll()
                if codigo is not None:
                    break
                if a_cada:
                    a_cada()
                time.sleep(0.5)
            if codigo is None:
                _encerrar_arvore(p.pid)
        texto = saida.read_bytes().decode("utf-8", errors="replace").replace("\ufeff", "")
        return codigo, texto

    def desktop(self):
        de_mentira = desktop_de_mentira()
        if de_mentira is not None:
            return de_mentira
        import claude_desktop  # carregado no início do main (ver abaixo)

        return claude_desktop.ClaudeDesktop()


DESKTOP_DE_MENTIRA = "AUTO_BRIDGE_DESKTOP_DE_MENTIRA"  # só para a prova em pasta temporária (com a configuração de mentira)


def desktop_de_mentira():
    """Na prova em pasta temporária: com AUTO_BRIDGE_DESKTOP_DE_MENTIRA (um arquivo) e a configuração de mentira do
    Claude Desktop (AUTO_BRIDGE_CONFIG_DESKTOP, a do ensaio), as três etapas do Claude Desktop só anotam no arquivo e
    respondem que deu certo. Só uma das duas: None (o de verdade; a de mentira sozinha não basta)."""
    arq, config = os.environ.get(DESKTOP_DE_MENTIRA), os.environ.get("AUTO_BRIDGE_CONFIG_DESKTOP")
    if not arq or not config:
        return None

    class DeMentira:
        def _anota(self, o: str, **extra) -> None:
            with open(arq, "a", encoding="utf-8") as f:
                f.write(json.dumps({"hora": agora(), "o": o, **extra}, ensure_ascii=False) + "\n")

        def fechar(self) -> dict:
            self._anota("fechar")
            return {"estado": "fechado", "fechados": 0}

        def abrir(self) -> dict:
            self._anota("abrir")
            return {"estado": "aberto"}

        def esperar_ponte(self, copia: Path, desde: float) -> dict:
            self._anota("esperar_ponte", copia=str(copia))
            return {"estado": "respondeu", "nota": "Claude Desktop de mentira (prova em pasta temporária)"}

    return DeMentira()


def _encerrar_arvore(pid: int) -> None:
    try:
        import psutil as ps

        pai = ps.Process(pid)
        for f in pai.children(recursive=True):
            f.kill()
        pai.kill()
    except Exception:  # noqa: BLE001 (já terminou)
        pass


# ── A corrida ───────────────────────────────────────────────────────────────


class Corrida:
    """Corre a lista para a cópia `copia` (a pasta do auto-bridge, dentro do projeto)."""

    def __init__(self, copia: Path, id_: str, *, sistema: Sistema | None = None, desde: str | None = None, para: str | None = None):
        self.copia = Path(copia).resolve()
        self.projeto = self.copia.parent
        self.id, self.sistema, self.desde = id_, sistema or Sistema(), desde
        self.pasta = self.copia / PASTA_DO_ESTADO
        self.arq = self.pasta / ARQ_ANDAMENTO
        self.de = self._versao_da_copia()
        self.para_pedida = para
        self.modelo: Path | None = None
        self.d: dict = {}

    # o andamento

    def _versao_da_copia(self) -> str | None:
        try:
            return atualizacao.versao_do_yaml((self.copia / "bridge.yaml").read_text(encoding="utf-8-sig"))
        except OSError:
            return None

    def gravar(self, **campos) -> None:
        self.d.update(campos, atualizado_em=agora())
        atualizacao.gravar_json(self.arq, self.d)

    def etapa(self, chave: str) -> dict:
        return self.d["etapas"][CHAVES.index(chave)]

    def marcar(self, chave: str, estado: str, nota: str | None = None) -> None:
        e = self.etapa(chave)
        e["estado"] = estado
        if nota is not None:
            e["nota"] = nota
        e["comecou_em" if estado == "rodando" else "terminou_em"] = agora()
        if estado in ("rodando", "falha"):
            self.d["etapa"] = CHAVES.index(chave)
        self.gravar()

    def _comecar(self) -> int:
        pid = os.getpid()
        try:
            inicio = psutil.Process(pid).create_time() if psutil else None
        except Exception:  # noqa: BLE001
            inicio = None
        if self.desde:
            try:
                velho = json.loads(self.arq.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                velho = None
            if not isinstance(velho, dict) or not velho.get("instalada"):
                raise SystemExit("não há atualização instalada para continuar")
            self.d = velho
            k = CHAVES.index(self.desde)
            for e in self.d["etapas"][k:]:
                e.update(estado="espera", nota=None)
            self.d.update(id=self.id, pid=pid, inicio=inicio, estado="rodando", etapa=k, motivo=None, acao=None, voltou=False)
            self.de = self.d.get("de")
            self.gravar()
            return k
        para = self.para_pedida or "?"
        self.d = {"versao": 1, "id": self.id, "pid": pid, "inicio": inicio, "comecou_em": agora(), "de": self.de, "para": para,
                  "estado": "rodando", "etapa": 0, "etapas": etapas_novas(para), "motivo": None, "acao": None, "voltou": False,
                  "instalada": False, "commit": None, "fim": None, "fim_em": None}  # fmt: skip
        self.gravar()
        return 0

    def correr(self) -> dict:
        k = self._comecar()
        try:
            for chave in CHAVES[k:]:
                if chave in DO_UPDATE:
                    if chave == DO_UPDATE[0]:
                        self.atualizar()
                    continue
                getattr(self, "e_" + chave)()
        except Parar as p:
            atual = CHAVES[self.d.get("etapa") or 0]
            if p.estado == "falha" and self.etapa(atual)["estado"] != "falha":
                self.marcar(atual, "falha")
            self.gravar(estado=p.estado, motivo=p.motivo, acao=p.acao, voltou=p.voltou, fim_em=agora())
            return self.d
        self.gravar(estado="pronto", fim_em=agora(), etapa=len(CHAVES))
        return self.d

    # Conferir

    def e_sprints(self) -> None:
        self.marcar("sprints", "rodando")
        lista = self.sistema.sprints(self.copia)
        if lista:
            nomes = ", ".join(sorted({s["projeto"] for s in lista}))
            raise Parar(f"{self.etapa('sprints')['texto']}: há uma Sprint rodando ({nomes}).",
                        "Espere ela terminar (ou pare pelo observa do projeto dela) e tente de novo.", voltou=True)  # fmt: skip
        self.marcar("sprints", "feito")

    def e_baixar(self) -> None:
        self.marcar("baixar", "rodando")
        modelo, origem = do_update_ps1(self.copia / "update.ps1")
        texto = self.etapa("baixar")["texto"]
        if not modelo:
            raise Parar(f"{texto}: o update.ps1 desta cópia não diz onde fica a pasta do modelo.", "Atualize pelo comando do guia 04.", voltou=True)
        self.modelo = Path(modelo)
        saida = self.pasta / "baixar.log"
        if not self.sistema.existe(self.modelo):
            codigo, txt = self.sistema.rodar(["git", "clone", "-q", origem or "", str(self.modelo)], self.copia, saida, limite_s=LIMITE_GIT_S)
            if codigo != 0:
                raise Parar(f"{texto}: não deu para baixar o modelo em {self.modelo} ({ultima_linha(txt) or 'sem resposta'}).",
                            "Confira a internet e tente de novo.", voltou=True)  # fmt: skip
            nota = f"baixada em {self.modelo}"
        elif self.sistema.existe(self.modelo / ".git"):
            codigo, txt = self.sistema.rodar(["git", "-C", str(self.modelo), "pull", "-q", "--ff-only"], self.copia, saida, limite_s=LIMITE_GIT_S)
            if codigo != 0:
                raise Parar(f"{texto}: o git pull da pasta do modelo ({self.modelo}) não deu ({ultima_linha(txt) or 'sem resposta'}).",
                            f"Confira a pasta do modelo (git -C '{self.modelo}' status) e a internet, e tente de novo.", voltou=True)  # fmt: skip
            nota = None
        else:
            nota = "a pasta do modelo não é um clone do git: uso a versão dela"
        try:
            versao = atualizacao.versao_do_yaml((self.modelo / "bridge.yaml").read_text(encoding="utf-8-sig"))
        except OSError:
            versao = None
        if not atualizacao.maior(versao, self.de):
            raise Parar(f"{texto}: a pasta do modelo está na {versao or '?'}, que não é mais nova que a deste projeto ({self.de or '?'}).",
                        "Nada a atualizar por agora: confira de novo mais tarde.", voltou=True)  # fmt: skip
        if versao != self.d.get("para"):
            self.d["para"] = versao
            for e, (_, t) in zip(self.d["etapas"], textos(versao)):
                e["texto"] = t
        self.marcar("baixar", "feito", nota or f"a {versao}, na pasta do modelo")

    def _update(self, *opcoes: str, a_cada=None, limite_s: float = LIMITE_CONFERIR_S) -> tuple[int | None, str, list[dict]]:
        upd = self.pasta / ARQ_UPDATE
        upd.unlink(missing_ok=True)
        comando = [*POWERSHELL, str(self.modelo / "update.ps1"), "-Projeto", str(self.projeto), *opcoes, "-Andamento", str(upd)]
        codigo, txt = self.sistema.rodar(comando, self.modelo, self.pasta / "update.log", limite_s=limite_s, a_cada=a_cada)
        return codigo, txt, ler_linhas_json(upd)

    def _so_conferir(self) -> tuple[str, list[dict]]:
        codigo, txt, linhas = self._update("-SoConferir")
        fim = next((x.get("situacao") for x in reversed(linhas) if x.get("chave") == "fim"), None) or ultima_linha(txt)
        if codigo is None:
            raise Parar(f"{self.etapa('conferir')['texto']}: o update.ps1 não respondeu em {LIMITE_CONFERIR_S} s.", "Tente de novo.", voltou=True)
        return fim, [x for x in linhas if x.get("chave") == "recusa"]

    def e_conferir(self) -> None:
        self.marcar("conferir", "rodando")
        fim, recusas = self._so_conferir()
        self.so_o_yaml = False
        if fim.startswith("SÓ CONFERI"):
            self.marcar("conferir", "feito")
            return
        texto = self.etapa("conferir")["texto"]
        if fim == "NADA A ATUALIZAR":
            raise Parar(f"{texto}: o update.ps1 diz que este projeto já está na versão mais nova.", "Nada a fazer.", voltou=True)
        if len(recusas) == 1 and recusas[0].get("pendentes") == ["auto-bridge/bridge.yaml"]:
            self.so_o_yaml = True
            self.marcar("conferir", "feito", "falta guardar o bridge.yaml")
            return
        if not recusas:
            raise Parar(f"{texto}: o update.ps1 terminou sem dizer o que falta ({fim or 'sem saída'}).",
                        f"Rode o comando do guia 04 para ver a conferência inteira: {self.modelo}\\update.ps1 -Projeto '{self.projeto}' -SoConferir", voltou=True)  # fmt: skip
        motivo = "; ".join(r.get("detalhe") or "?" for r in recusas)
        acao = " ".join(dict.fromkeys(f"{(r.get('acao') or '').rstrip('.')}." for r in recusas if r.get("acao")))
        raise Parar(f"{texto}: {motivo}.", acao, voltou=True)

    def e_guardar(self) -> None:
        if not getattr(self, "so_o_yaml", False):
            self.marcar("guardar", "nao_se_aplica", "não havia mudança por guardar")
            return
        self.marcar("guardar", "rodando")
        texto = self.etapa("guardar")["texto"]
        rel = "auto-bridge/bridge.yaml"
        _, dif = self.sistema.rodar(["git", "-C", str(self.projeto), "-c", "core.quotepath=off", "diff", "-U0", "--", rel], self.projeto,
                                    self.pasta / "git.log", limite_s=60)  # fmt: skip
        mudou = [x for x in dif.splitlines() if x[:1] in "+-" and not x.startswith(("+++", "---"))]
        codigo, txt = self.sistema.rodar(["git", "-C", str(self.projeto), "commit", "-q", "-m", "auto-bridge: bridge.yaml guardado antes de atualizar",
                                          "--only", "--", rel], self.projeto, self.pasta / "git.log", limite_s=60)  # fmt: skip
        if codigo != 0:
            raise Parar(f"{texto}: o git não guardou o bridge.yaml ({ultima_linha(txt) or 'sem resposta'}).",
                        "Guarde você mesmo num commit (git commit -- auto-bridge/bridge.yaml) e tente de novo.", voltou=True)  # fmt: skip
        _, h = self.sistema.rodar(["git", "-C", str(self.projeto), "rev-parse", "--short", "HEAD"], self.projeto, self.pasta / "git.log", limite_s=60)
        resumo = " · ".join(x[0].replace("-", "−") + " " + x[1:].strip() for x in mudou)[:160]
        self.marcar("guardar", "feito", f"commit {ultima_linha(h)}, só desse arquivo" + (f": {resumo}" if resumo else ""))
        fim, recusas = self._so_conferir()
        if not fim.startswith("SÓ CONFERI"):
            motivo = "; ".join(r.get("detalhe") or "?" for r in recusas) or fim
            raise Parar(f"{self.etapa('conferir')['texto']}: {motivo}.", "O bridge.yaml ficou guardado no commit; resolva o resto e tente de novo.")

    # Atualizar: o update.ps1 -Sim, contado na hora

    def atualizar(self) -> None:
        primeira = DO_UPDATE[0]
        self.marcar(primeira, "rodando")
        vistos = [0]

        def acompanhar() -> None:
            linhas = ler_linhas_json(self.pasta / ARQ_UPDATE)
            for x in linhas[vistos[0]:]:
                self._passo_do_update(x)
            vistos[0] = len(linhas)

        codigo, txt, linhas = self._update("-Sim", a_cada=acompanhar, limite_s=LIMITE_ATUALIZAR_S)
        for x in linhas[vistos[0]:]:
            self._passo_do_update(x)
        fim = next((x.get("situacao") for x in reversed(linhas) if x.get("chave") == "fim"), None) or ultima_linha(txt)
        if codigo is None:
            raise Parar(f"{self._texto_atual()}: o update.ps1 não terminou em {LIMITE_ATUALIZAR_S // 60} min e foi encerrado.",
                        "Confira o projeto com git status e o guia 05 (Atualização que parou no meio).")  # fmt: skip
        if fim == "ATUALIZAÇÃO PRONTA" and codigo == 0:
            inst = self._instalacao()
            mudou = bool(inst.get("instrucoes_mudaram"))
            self.etapa("regerar")["nota"] = "o texto mudou: cole no fim" if mudou else "o texto não mudou"
            self.gravar(instalada=True, commit=inst.get("commit"), para=inst.get("versao_depois") or self.d.get("para"),
                        fim={"soul_mudou": mudou, "campos_novos": list(inst.get("campos_novos") or [])})  # fmt: skip
            return
        recusas = [x for x in linhas if x.get("chave") == "recusa"]
        if recusas:
            motivo = "; ".join(r.get("detalhe") or "?" for r in recusas)
            acao = " ".join(dict.fromkeys(f"{(r.get('acao') or '').rstrip('.')}." for r in recusas if r.get("acao")))
            self.marcar(primeira, "falha")
            raise Parar(f"O update.ps1 recusou antes de mudar algo: {motivo}.", acao, voltou=True)
        falta = next((x for x in reversed(linhas) if x.get("situacao") == "falta" and x.get("chave") not in ("recusa", "fim")), None)
        detalhe = (falta or {}).get("detalhe") or fim or "o update.ps1 terminou com erro"
        voltou = "voltou ao que era" in (fim or "")
        acao = "Resolva o que a linha diz e tente de novo." if voltou else "Confira o projeto com git status e o guia 05 (Atualização que parou no meio)."
        raise Parar(f"{self._texto_atual()}: {detalhe}.", acao, voltou=voltou)

    def _texto_atual(self) -> str:
        return self.d["etapas"][self.d.get("etapa") or 0]["texto"]

    def _passo_do_update(self, x: dict) -> None:
        chave, situacao = x.get("chave"), x.get("situacao")
        if situacao == "falta" and chave in ("versao", "erro"):
            chave = CHAVES[self.d.get("etapa") or 0]  # a falha da linha versao_metodo vem com a chave "versao"
        if chave not in DO_UPDATE:
            return
        if situacao == "rodando":
            self.marcar(chave, "rodando")
        elif situacao == "feito":
            self.marcar(chave, "feito", self._nota(chave, x.get("detalhe") or ""))
        elif situacao == "falta":
            self.marcar(chave, "falha")

    def _nota(self, chave: str, detalhe: str) -> str | None:
        if chave == "backup":
            m = re.search(r"(x_backup\\update\\[^\\]+)\\?$", detalhe)
            return m.group(1) if m else None
        if chave == "commit":
            m = re.match(r"(\S+)", detalhe)
            return f"commit {m.group(1)}" if m else None
        return None

    def _instalacao(self) -> dict:
        try:
            d = json.loads((self.copia / "bridge-notes" / "instalacao.json").read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return {}
        return d if isinstance(d, dict) else {}

    # Reiniciar

    def e_observa(self) -> None:
        self.marcar("observa", "rodando")
        codigo, txt = self.sistema.rodar([*POWERSHELL, str(self.copia / "start.ps1"), "restart", "--sem-navegador"], self.copia,
                                         self.pasta / "start.log", limite_s=LIMITE_START_S, ambiente={"AUTO_BRIDGE_FORA_DO_GRUPO": "1", "AUTO_BRIDGE_SEM_PEDIDO_ADMIN": "1"})  # fmt: skip
        if codigo != 0:
            raise Parar(f"{self.etapa('observa')['texto']}: {ultima_linha(txt) or 'o start.ps1 não respondeu'}.",
                        f"Na pasta {self.copia}, rode: powershell -NoProfile -ExecutionPolicy Bypass -File .\\start.ps1 restart")  # fmt: skip
        self.marcar("observa", "feito", "a página volta sozinha")

    def e_fechar(self) -> None:
        self.marcar("fechar", "rodando")
        lista = self.sistema.sprints(self.copia)  # de novo, logo antes de fechar: em qualquer projeto deste computador
        if lista:
            nomes = ", ".join(sorted({s["projeto"] for s in lista}))
            self.marcar("fechar", "espera")
            raise Parar(f"Não fechei o Claude Desktop: há uma Sprint rodando ({nomes}). A versão nova já está instalada; a ponte "
                        "segue na de antes até o reinício.",
                        "Quando ela terminar, clique em Reiniciar o Claude Desktop agora (ou feche e abra o Claude Desktop você mesmo).",
                        estado="falta_reiniciar")  # fmt: skip
        self._desktop = self.sistema.desktop()
        r = self._desktop.fechar()
        if r.get("estado") == "nao_estava_aberto":
            self.marcar("fechar", "nao_se_aplica", "não estava aberto")
            return
        if r.get("estado") != "fechado":
            raise Parar(f"{self.etapa('fechar')['texto']}: {r.get('motivo') or 'ele não fechou'}.",
                        "Feche o Claude Desktop pela bandeja (Sair) e abra de novo pelo menu Iniciar.")  # fmt: skip
        self.marcar("fechar", "feito", f"{r.get('fechados', 0)} processos")

    def e_abrir(self) -> None:
        self.marcar("abrir", "rodando")
        self._desktop = getattr(self, "_desktop", None) or self.sistema.desktop()
        self._aberto_em = time.time()
        r = self._desktop.abrir()
        if r.get("estado") != "aberto":
            raise Parar(f"{self.etapa('abrir')['texto']}: {r.get('motivo') or 'o Windows não abriu o aplicativo'}.", "Abra o Claude Desktop pelo menu Iniciar.")
        self.marcar("abrir", "feito")

    def e_ponte(self) -> None:
        self.marcar("ponte", "rodando")
        self._desktop = getattr(self, "_desktop", None) or self.sistema.desktop()
        r = self._desktop.esperar_ponte(self.copia, desde=getattr(self, "_aberto_em", time.time() - 600))
        if r.get("estado") != "respondeu":
            raise Parar(f"{self.etapa('ponte')['texto']}: {r.get('motivo') or 'a ponte não subiu'}.",
                        "No Claude Desktop, confira em Configurações > Desenvolvedor se a ponte deste projeto está ligada; se não, "
                        "feche e abra o Claude Desktop pelo menu Iniciar.")  # fmt: skip
        self.marcar("ponte", "feito", r.get("nota"))


def main(argv: list[str] | None = None, *, sistema: Sistema | None = None) -> int:
    a = argparse.ArgumentParser(description="o processo que corre a lista da aba Upgrade")
    a.add_argument("--copia", required=True)
    a.add_argument("--id", required=True)
    a.add_argument("--para")
    a.add_argument("--desde", choices=DESDE)
    x = a.parse_args(argv)
    if sistema is None:
        import claude_desktop  # noqa: F401  (carregado já, antes de qualquer troca de arquivo)
    c = Corrida(Path(x.copia), x.id, sistema=sistema, desde=x.desde, para=x.para)
    try:
        d = c.correr()
    except Exception as e:  # noqa: BLE001 (o erro inesperado fica no andamento, e a tela diz)
        try:
            (c.pasta / ARQ_ERRO).write_text(traceback.format_exc(), encoding="utf-8")
            c.gravar(estado="falha", motivo=f"Erro inesperado no processo da atualização ({type(e).__name__}: {e}).",
                     acao=f"O detalhe ficou em {PASTA_DO_ESTADO}\\{ARQ_ERRO} desta cópia.", fim_em=agora())  # fmt: skip
        except Exception:  # noqa: BLE001
            pass
        return 1
    return 0 if d.get("estado") == "pronto" else 1


if __name__ == "__main__":
    raise SystemExit(main())
