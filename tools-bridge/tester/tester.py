r"""
tools-bridge/tester/tester.py — o tester: um programa (não gasta modelo) que roda os testes do projeto
numa cópia, a cada commit, enquanto o desenvolvedor (o Claude Code) segue com o lote.

Os campos do bridge.yaml (as mesmas regras do campo autonomia: ausente vale desligado, sem aviso;
inválido vale desligado, com aviso; nunca derruba o lote):
  - tester (primeiro nível): true, o tester roda; false ou ausente, o desenvolvedor roda os testes;
  - execucao.comando_testes: o comando da suíte (a parte única, quando não há partes);
  - execucao.partes_testes: lista de comandos, um por parte; vazia ou ausente, o comando_testes;
  - execucao.partes_juntas: quantas partes rodam ao mesmo tempo (1 de fábrica; inválido vale 1, com aviso);
  - execucao.preparo_testes: null, ou um comando rodado uma vez em cada cópia antes dos testes;
  - execucao.timeout_testes_s: o tempo limite de cada parte (e o do --esperar).
Os limites valem do começo da execução: o tester lê o bridge.yaml uma vez, ao subir. Um commit do lote
que muda as partes (execucao.partes_testes, ou o comando_testes quando não há partes) não muda o lote: o
tester segue com as partes do começo e avisa (partes_mudadas no tester.json, no --esperar e no recado ao
desenvolvedor) quais entraram e quais saíram, que valem no próximo lote. O aviso traz o commit que mudou de
fato e fica como está enquanto as partes forem as mesmas (os commits seguintes não o regravam); outra
mudança, aviso novo; de volta às do começo, o aviso sai. O bridge.yaml é lido do commit (git show), nunca
do disco, que o desenvolvedor pode estar gravando.

A cópia: `git worktree add --detach` do commit pedido, numa pasta temporária fora do projeto
(<temp>\ab-tester-<execução>-<n>), com o ambiente sem as variáveis da ponte (PONTE_*, OTEL_* do contador
e VIRTUAL_ENV, que apontaria para o .venv do projeto e faria os testes importarem o código de lá).
Arquivos fora do git (.venv, dados, segredos) não vão para a cópia: o preparo_testes cria o que os
testes usarem. Ao terminar (fim, Parar, erro ou o executor morto), as cópias saem; o que não sair fica
dito no tester.json (copias_que_ficaram), e o doctor avisa. Ao subir, o tester tira as cópias que
sobraram de execuções que já não rodam.

Cada parte roda com o tempo limite, a saída inteira num arquivo (tester_saidas\<commit>-parte<k>.txt, na
pasta da execução) e o resultado pelo código de saída: 0 passou; o comando que não existe ou não roda
(o shell diz 9009, 127 ou 126; o pytest diz 4, argumento errado, ou 5, nenhum teste) é "não rodou",
nunca "falhou" nem "passou"; o que passa do tempo é "tempo esgotado" e conta como falha no veredicto.
A contagem dos testes só sai quando a saída a traz (a linha final do pytest).

Commit novo no meio: as partes em curso terminam no commit delas; as que não começaram passam para o
commit novo, e as que falharam por último vão primeiro. O veredicto de um commit só existe com todas as
partes nele; o commit que ficou sem todas tem veredicto null e o motivo. O commit que só mexe nas
notas do método (bridge-notes\) não se testa: o código dele é o do último commit de código.

O estado vai em <pasta da execução>\tester.json, gravado inteiro de uma vez (arquivo temporário e troca).

Linha de comando (na raiz do projeto, com o Python do auto-bridge):
  python tools-bridge/tester/tester.py testar [<commit>] [--partes-juntas N] [--pasta <dir>]
      testa um commit à mão (de fábrica, o HEAD) e mostra cada parte, o tempo e o veredicto;
  python tools-bridge/tester/tester.py --esperar [<pasta da execução>]
      volta com o veredicto do último commit de código; perto do tempo limite, diz que ainda está
      testando (código 0 passou, 1 falhou, 2 ainda testando, 3 não rodou ou sem veredicto);
  python tools-bridge/tester/tester.py vigiar <pasta da execução> [--pid-pai N] [--continuacao] [--desde <commit>]
      o modo do lote (o executor sobe e encerra).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

PASTA_PONTE = Path(__file__).resolve().parents[1] / "ponte"
if str(PASTA_PONTE) not in sys.path:
    sys.path.insert(0, str(PASTA_PONTE))

import configuracao  # noqa: E402
import yaml  # noqa: E402

CAMPO = "tester"
ARQUIVO_ESTADO = "tester.json"
ARQUIVO_ESPERAS = "tester_esperas.jsonl"  # cada --esperar acrescenta uma linha: quanto o desenvolvedor esperou
ARQUIVO_PARAR = "tester_parar"  # o executor grava para encerrar o tester
PASTA_SAIDAS = "tester_saidas"
PREFIXO_COPIA = "ab-tester-"
TIMEOUT_PADRAO_S = 590
MARGEM_ESPERAR_S = 30  # o --esperar volta antes do tempo limite do comando
INTERVALO_S = 0.5
ESPERA_MORRER_S = 10  # quanto se espera um processo encerrado sumir
CODIGOS_NAO_RODOU = {9009: "o comando não existe (o cmd.exe disse 9009)", 127: "o comando não existe (127)",
                     126: "o comando não pode ser executado (126)"}  # fmt: skip
CODIGOS_PYTEST_NAO_RODOU = {4: "o pytest recusou os argumentos (código 4: arquivo ou opção que não existe)",
                            5: "o pytest não achou nenhum teste (código 5)"}  # fmt: skip
SEM_VEREDICTO = "não testado"

# situações (o observa mostra a faixa conforme a situação)
DESLIGADO, ESPERANDO_COMMIT, TESTANDO, PASSOU, FALHOU = "desligado", "esperando_commit", "testando", "passou", "falhou"
SEM_TESTES, PREPARO_FALHOU, NAO_RODOU, ERRO, ENCERRADO = "sem_testes", "preparo_falhou", "nao_rodou", "erro", "encerrado"
# estado de uma parte
NA_FILA, RODANDO, P_PASSOU, P_FALHOU, P_TEMPO, P_NAO_RODOU = "na_fila", "rodando", "passou", "falhou", "tempo", "nao_rodou"
P_MOVIDA = "movida"  # não começou: passou para o commit mais novo
P_INTERROMPIDA = "interrompida"  # o tester foi encerrado (fim do lote, Parar, executor morto) com a parte rodando


def agora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def gravar_json(caminho: Path, dados: dict) -> None:
    """Grava inteiro de uma vez: arquivo temporário e troca (o observa nunca lê pela metade)."""
    tmp = caminho.with_name(caminho.name + ".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    for tentativa in range(20):  # no Windows, o leitor pode estar com o arquivo aberto naquele instante
        try:
            os.replace(tmp, caminho)
            return
        except PermissionError:
            if tentativa == 19:
                raise
            time.sleep(0.05)


def ler_json(caminho: Path) -> dict:
    for tentativa in range(20):
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
            return dados if isinstance(dados, dict) else {}
        except FileNotFoundError:
            return {}
        except PermissionError:
            if tentativa == 19:
                raise
            time.sleep(0.05)
        except (ValueError, OSError):
            return {}
    return {}


# ── A configuração ──────────────────────────────────────────────────────────


@dataclass
class Config:
    ligado: bool = False
    partes: list[str] = field(default_factory=list)
    partes_juntas: int = 1
    preparo: str | None = None
    timeout_s: int = TIMEOUT_PADRAO_S
    avisos: list[str] = field(default_factory=list)
    sem_testes: str | None = None  # o motivo, quando o projeto não tem comando de testes
    invalido: str | None = None  # o motivo, quando um campo inválido desliga o tester

    def como_dict(self) -> dict:
        return {"ligado": self.ligado, "partes": self.partes, "partes_juntas": self.partes_juntas,
                "preparo": self.preparo, "timeout_s": self.timeout_s, "avisos": self.avisos,
                "sem_testes": self.sem_testes, "invalido": self.invalido}  # fmt: skip


def _pendente(texto: str) -> bool:
    """Valor-modelo do templates\\bridge.yaml (<…>) ainda não trocado."""
    return bool(re.fullmatch(r"\s*<[^<>]*>\s*", texto))


def _aviso(campo: str, valor, motivo: str, vale: str) -> str:
    return f"{campo} inválido no bridge.yaml: {valor!r} ({motivo}). {vale}"


def motivo_tester_invalido(valor) -> str | None:
    """A mesma regra do campo autonomia: true ou false valem; o resto devolve o motivo."""
    return configuracao.motivo_autonomia_invalida(valor)


def config_do_projeto(dados: dict, forcar: bool = False) -> Config:
    """Os campos do tester, pela regra: ausente desligado sem aviso; inválido desligado com aviso.
    Com forcar (o testar à mão), ausente ou false valem ligado. Nunca levanta."""
    cfg = Config()
    if not isinstance(dados, dict):
        return cfg
    execucao = dados.get("execucao") if isinstance(dados.get("execucao"), dict) else {}
    # o tempo limite de cada parte
    t = execucao.get("timeout_testes_s")
    if isinstance(t, int) and not isinstance(t, bool) and t > 0:
        cfg.timeout_s = t
    elif t is not None:
        cfg.avisos.append(_aviso("execucao.timeout_testes_s", t, "não é um número inteiro maior que zero",
                                 f"Cada parte usa {TIMEOUT_PADRAO_S} s."))  # fmt: skip
    if CAMPO not in dados and not forcar:
        return cfg
    valor = dados.get(CAMPO, True)
    motivo = motivo_tester_invalido(valor)
    if motivo is not None:
        cfg.invalido = _aviso(CAMPO, valor, motivo, "Vale false até corrigir: escreva tester: true ou tester: false.")
        cfg.avisos.append(cfg.invalido)
        return cfg
    if valor is not True and not forcar:
        return cfg
    cfg.ligado = True
    # partes juntas
    j = execucao.get("partes_juntas")
    if isinstance(j, int) and not isinstance(j, bool) and j >= 1:
        cfg.partes_juntas = j
    elif j is not None:
        cfg.avisos.append(_aviso("execucao.partes_juntas", j, "não é um número inteiro maior que zero", "Vale 1."))
    # preparo
    p = execucao.get("preparo_testes")
    if isinstance(p, str) and p.strip() and not _pendente(p):
        cfg.preparo = p.strip()
    elif p not in (None, "") and not (isinstance(p, str) and (not p.strip() or _pendente(p))):
        cfg.invalido = _aviso("execucao.preparo_testes", p, "não é um comando (texto)",
                              "O tester não roda até corrigir: escreva o comando, ou null.")  # fmt: skip
        cfg.avisos.append(cfg.invalido)
        cfg.ligado = False
        return cfg
    # as partes
    partes = execucao.get("partes_testes")
    if partes not in (None, []):
        if not isinstance(partes, list) or not all(isinstance(x, str) and x.strip() for x in partes):
            cfg.invalido = _aviso("execucao.partes_testes", partes, "não é uma lista de comandos (textos)",
                                  "O tester não roda até corrigir: uma lista de comandos, ou [].")  # fmt: skip
            cfg.avisos.append(cfg.invalido)
            cfg.ligado = False
            return cfg
        cfg.partes = [x.strip() for x in partes]
        return cfg
    c = execucao.get("comando_testes")
    if isinstance(c, str) and c.strip() and not _pendente(c):
        cfg.partes = [c.strip()]
    else:
        cfg.sem_testes = "este projeto não tem comando de testes no bridge.yaml (execucao.comando_testes)"
    return cfg


def ler_config(arquivo: Path | None = None, forcar: bool = False) -> Config:
    """A configuração do tester no bridge.yaml (de fábrica, o do auto-bridge em uso). bridge.yaml que não
    se lê: desligado, com o aviso. Nunca levanta."""
    arquivo = Path(arquivo or configuracao.arquivo_padrao())
    try:
        dados = configuracao.ler_dados(arquivo)
    except configuracao.ErroConfiguracao as e:
        cfg = Config()
        cfg.invalido = f"tester vale false: o bridge.yaml não se lê agora ({str(e).rstrip('.')})."
        cfg.avisos.append(cfg.invalido)
        return cfg
    return config_do_projeto(dados, forcar)


def partes_no_commit(raiz: Path, commit: str, rel: str) -> list[str] | None:
    """As partes que o bridge.yaml daquele commit daria, lido do commit (git show), nunca do disco. None:
    o arquivo não está no commit, não se lê ou tem campo inválido (o doctor avisa disso). Nunca levanta."""
    try:
        r = _git(raiz, "show", f"{commit}:{rel}", timeout=30)
        if r.returncode != 0:
            return None
        c = config_do_projeto(yaml.safe_load(r.stdout), forcar=True)
    except Exception:  # noqa: BLE001 (o aviso das partes nunca derruba o tester)
        return None
    return None if c.invalido else c.partes


def texto_partes_mudadas(curto: str, entraram: list[str], sairam: list[str], n_inicio: int) -> str:
    lados = ([f"entraram {len(entraram)}: " + "; ".join(entraram)] if entraram else []) + (
        [f"saíram {len(sairam)}: " + "; ".join(sairam)] if sairam else [])
    return (f"o commit {curto} mudou as partes do tester no bridge.yaml ({' · '.join(lados)}): esta Sprint segue com "
            f"as {n_inicio} parte{'s' if n_inicio != 1 else ''} do começo; as novas valem na próxima Sprint")  # fmt: skip


# ── git ─────────────────────────────────────────────────────────────────────


def _git(raiz: Path, *args: str, timeout: float = 120) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-c", "core.quotepath=off", "-C", str(raiz), *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, check=False, env=ambiente_limpo())  # fmt: skip


def head(raiz: Path) -> str | None:
    try:
        r = _git(raiz, "rev-parse", "--verify", "-q", "HEAD", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() or None if r.returncode == 0 else None


def resolver(raiz: Path, ref: str) -> str | None:
    try:
        r = _git(raiz, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() or None if r.returncode == 0 else None


def assunto(raiz: Path, commit: str) -> str:
    try:
        r = _git(raiz, "log", "-1", "--format=%s", commit, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip()


_RX_ITEM = re.compile(r"\bitem\s+(\d+\s*/\s*\d+)", re.IGNORECASE)


def item_do_assunto(texto: str) -> str | None:
    m = _RX_ITEM.search(texto or "")
    return m.group(1).replace(" ", "") if m else None


def pasta_das_notas(raiz: Path) -> str:
    """O caminho das notas do método a partir da raiz do projeto, com barra normal (bridge-notes, no
    modelo; auto-bridge/bridge-notes, num projeto)."""
    notas = configuracao.arquivo_padrao().resolve().parent / configuracao.NOTAS
    try:
        return Path(os.path.relpath(notas, raiz)).as_posix().strip("/")
    except ValueError:
        return configuracao.NOTAS


def so_notas(raiz: Path, de: str | None, para: str, notas: str) -> bool:
    """O commit `para` só mexe nas notas do método, desde `de`? Sem `de` (nada testado ainda), não."""
    if not de:
        return False
    try:
        r = _git(raiz, "diff", "--name-only", de, para, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    if r.returncode != 0:
        return False
    nomes = [x.strip().strip('"') for x in r.stdout.splitlines() if x.strip()]
    prefixo = notas.rstrip("/") + "/"
    return bool(nomes) and all(n.startswith(prefixo) for n in nomes)


# ── O ambiente e os processos ───────────────────────────────────────────────


def ambiente_limpo(base: dict | None = None) -> dict:
    """O ambiente da cópia, sem as variáveis da ponte (PONTE_*), sem as do contador (OTEL_*) e sem o
    VIRTUAL_ENV do projeto."""
    base = dict(os.environ if base is None else base)
    fora = [n for n in base if n.upper().startswith(("PONTE_", "OTEL_")) or n.upper() == "VIRTUAL_ENV"]
    for n in fora:
        base.pop(n, None)
    return base


def _flags() -> int:
    if sys.platform != "win32":
        return 0
    return subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW


def iniciar_processo(comando: str, cwd: Path, saida: Path) -> subprocess.Popen:
    """Sobe o comando pelo shell do sistema, com a saída inteira no arquivo. OSError: o comando não subiu."""
    saida.parent.mkdir(parents=True, exist_ok=True)
    arq = open(saida, "wb")  # noqa: SIM115 (fechado em fechar_saida)
    try:
        kw = {"start_new_session": True} if sys.platform != "win32" else {"creationflags": _flags()}
        proc = subprocess.Popen(comando, shell=True, cwd=str(cwd), stdout=arq, stderr=subprocess.STDOUT,  # noqa: S602
                                stdin=subprocess.DEVNULL, env=ambiente_limpo(), **kw)  # fmt: skip
    except OSError:
        arq.close()
        raise
    proc._arquivo_saida = arq  # type: ignore[attr-defined]
    return proc


def fechar_saida(proc: subprocess.Popen) -> None:
    arq = getattr(proc, "_arquivo_saida", None)
    if arq is not None:
        try:
            arq.close()
        except OSError:
            pass


def encerrar_arvore(pid: int, espera_s: float = ESPERA_MORRER_S) -> list[int]:
    """Encerra o processo e os filhos dele (só os que o tester subiu: a árvore começa num pid nosso).
    Devolve os pids que não morreram no tempo."""
    try:
        import psutil
    except ImportError:  # sem psutil: taskkill no Windows, kill no resto
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, check=False)
        else:
            try:
                os.killpg(pid, 9)
            except OSError:
                pass
        return []
    try:
        pai = psutil.Process(pid)
        todos = [pai, *pai.children(recursive=True)]
    except psutil.Error:
        return []
    for p in todos:
        try:
            p.kill()
        except psutil.Error:
            pass
    _, vivos = psutil.wait_procs(todos, timeout=espera_s)
    if vivos and sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, check=False)
        _, vivos = psutil.wait_procs(vivos, timeout=espera_s)
    return [p.pid for p in vivos]


def processo_vivo(pid: int | None, inicio: float | None = None) -> bool:
    """O processo existe; com `inicio` (a hora de início, segundos desde 1970), só se for o mesmo: um pid
    reaproveitado por outro programa não conta (a mesma regra do grupo.vivo da ponte)."""
    if not pid:
        return False
    try:
        import psutil

        p = psutil.Process(pid)
        if not p.is_running() or p.status() == psutil.STATUS_ZOMBIE:
            return False
        return inicio is None or abs(p.create_time() - float(inicio)) <= 0.5
    except Exception:  # noqa: BLE001 (sem processo = morto)
        return False


def inicio_do_processo(pid: int | None) -> float | None:
    try:
        import psutil

        return psutil.Process(int(pid)).create_time() if pid else None
    except Exception:  # noqa: BLE001
        return None


# ── O resultado de uma parte ────────────────────────────────────────────────

_RX_CONTA = re.compile(r"(\d+) (passed|failed|errors?|skipped|deselected|xfailed|xpassed)\b")
_RX_FALHO = re.compile(r"^(?:FAILED|ERROR) (\S+)", re.MULTILINE)


def contagem(texto: str) -> dict:
    """A contagem do pytest, só quando a saída traz a linha final (senão, os campos ficam null)."""
    finais = [x for x in texto.splitlines()[-40:] if re.search(r"\d+ (passed|failed|errors?)\b", x) or "no tests ran" in x]
    if not finais:
        return {"passaram": None, "falharam": None, "pulados": None}
    numeros: dict[str, int] = {}
    for n, tipo in _RX_CONTA.findall(finais[-1]):
        tipo = "error" if tipo.startswith("error") else tipo
        numeros[tipo] = numeros.get(tipo, 0) + int(n)
    return {"passaram": numeros.get("passed", 0), "falharam": numeros.get("failed", 0) + numeros.get("error", 0),
            "pulados": numeros.get("skipped", 0)}  # fmt: skip


def testes_falhos(texto: str, limite: int = 20) -> list[str]:
    vistos: list[str] = []
    for nome in _RX_FALHO.findall(texto):
        if nome not in vistos:
            vistos.append(nome)
    return vistos[:limite]


def classificar(comando: str, codigo: int | None, texto: str) -> tuple[str, str | None]:
    """(estado da parte, motivo) pelo código de saída."""
    if codigo == 0:
        return P_PASSOU, None
    if codigo in CODIGOS_NAO_RODOU:
        return P_NAO_RODOU, CODIGOS_NAO_RODOU[codigo]
    if "reconhecido como um comando" in texto or "is not recognized as an internal or external command" in texto:
        return P_NAO_RODOU, "o comando não existe (o shell não o reconheceu)"
    if "pytest" in comando and codigo in CODIGOS_PYTEST_NAO_RODOU:
        return P_NAO_RODOU, CODIGOS_PYTEST_NAO_RODOU[codigo]
    return P_FALHOU, f"o comando terminou com o código {codigo}"


def ler_saida(arquivo: Path) -> str:
    try:
        return arquivo.read_bytes().decode("utf-8", errors="replace")
    except OSError:
        return ""


# ── O tester ────────────────────────────────────────────────────────────────


class Tester:
    """Um tester por execução. `rodar()` vigia o HEAD do projeto e testa cada commit de código; `testar()`
    testa um commit só e volta com o veredicto."""

    def __init__(self, raiz: Path, pasta: Path, cfg: Config, *, ident: str = "manual", pid_pai: int | None = None,
                 notas: str | None = None, base_copias: Path | None = None, arquivo_config: Path | None = None) -> None:  # fmt: skip
        self.raiz = Path(raiz)
        self.pasta = Path(pasta)
        self.cfg = cfg
        self.ident = re.sub(r"[^0-9A-Za-z_-]", "_", ident)[:40]
        self.pid_pai = pid_pai
        self.pid_pai_inicio = inicio_do_processo(pid_pai)  # o executor de agora: se o pid for reaproveitado, não é ele
        self.notas = notas if notas is not None else pasta_das_notas(self.raiz)
        self.base_copias = Path(base_copias or tempfile.gettempdir())
        self.arquivo_config = Path(arquivo_config) if arquivo_config else None  # o bridge.yaml (o aviso das partes); None: sem aviso
        self.copias: list[dict] = []  # {"caminho", "commit", "rodando", "preparo": None|"rodando"|"ok"|"falhou", "proc"}
        self.processos: list[tuple[subprocess.Popen, dict, dict]] = []  # (proc, parte, commit)
        self.alvo: dict | None = None
        self.base_codigo: str | None = None  # o último commit de código visto
        self.ultimo_resultado: dict[int, str] = {}  # índice da parte → estado do último resultado
        self.n_copia = 0
        self.estado: dict = {
            "versao": 1, "execucao": self.ident, "pid": os.getpid(), "inicio": agora(), "fim": None,
            "config": cfg.como_dict(), "situacao": DESLIGADO, "texto": "", "motivo": None,
            "commits": [], "ultimo_commit_codigo": None, "veredicto": None,
            "copias": [], "copias_que_ficaram": [], "processos_que_ficaram": [], "arquivos_fora_do_git": None,
            "partes_mudadas": None,
        }  # fmt: skip

    # o estado
    def gravar(self) -> None:
        self.estado["copias"] = [{"caminho": c["caminho"], "commit": c["commit"], "preparo": c["preparo"]} for c in self.copias]
        try:
            self.pasta.mkdir(parents=True, exist_ok=True)
            gravar_json(self.pasta / ARQUIVO_ESTADO, self.estado)
        except OSError:
            pass  # o tester nunca cai por não gravar; a próxima gravação tenta de novo

    def situacao(self, s: str, texto: str, motivo: str | None = None) -> None:
        self.estado.update(situacao=s, texto=texto, motivo=motivo)
        self.gravar()

    # as cópias
    def _nova_copia(self, commit: str) -> dict | None:
        self.n_copia += 1
        caminho = self.base_copias / f"{PREFIXO_COPIA}{self.ident}-{self.n_copia}"
        if caminho.exists():
            shutil.rmtree(caminho, ignore_errors=True)
        try:
            r = _git(self.raiz, "worktree", "add", "--detach", str(caminho), commit, timeout=600)
        except (OSError, subprocess.SubprocessError) as e:
            self.situacao(ERRO, "não consegui criar a cópia: nada foi testado", f"git worktree add: {e}")
            return None
        if r.returncode != 0:
            self.situacao(ERRO, "não consegui criar a cópia: nada foi testado",
                          f"git worktree add: {(r.stderr or r.stdout).strip()[:500]}")  # fmt: skip
            return None
        copia = {"caminho": str(caminho), "commit": commit, "rodando": 0, "preparo": None, "proc": None}
        self.copias.append(copia)
        if self.cfg.preparo:
            saida = self.pasta / PASTA_SAIDAS / f"preparo-{self.n_copia}.txt"
            try:
                copia["proc"] = iniciar_processo(self.cfg.preparo, caminho, saida)
                copia["preparo"], copia["preparo_inicio"], copia["preparo_saida"] = "rodando", time.monotonic(), str(saida)
            except OSError as e:
                copia["preparo"] = "falhou"
                self._preparo_falhou(f"o comando de preparo não subiu: {e}", str(saida))
        else:
            copia["preparo"] = "ok"
        self.gravar()
        return copia

    def _preparo_falhou(self, motivo: str, saida: str | None) -> None:
        self.estado["preparo_saida"] = saida
        self.situacao(PREPARO_FALHOU, f"o comando de preparo falhou às {datetime.now():%H:%M}; o desenvolvedor roda os "
                      "testes nesta Sprint; nada foi testado por aqui", motivo)  # fmt: skip

    def _checkout(self, copia: dict, commit: str) -> bool:
        try:
            r = _git(Path(copia["caminho"]), "checkout", "--detach", "--force", commit, timeout=600)
        except (OSError, subprocess.SubprocessError):
            return False
        if r.returncode == 0:
            copia["commit"] = commit
            return True
        return False

    def copia_para(self, commit: str) -> dict | None:
        """Uma cópia no commit: a que já está nele, uma livre trocada para ele, ou uma nova."""
        for c in self.copias:
            if c["commit"] == commit:
                return c
        for c in self.copias:
            if c["rodando"] == 0 and c["preparo"] == "ok" and self._checkout(c, commit):
                return c
        return self._nova_copia(commit)

    def remover_copia(self, copia: dict) -> str | None:
        """Tira a cópia (git worktree remove, depois a pasta). Devolve o motivo se ela ficou."""
        caminho = Path(copia["caminho"])
        motivo = None
        try:
            r = _git(self.raiz, "worktree", "remove", "--force", str(caminho), timeout=300)
            if r.returncode != 0:
                motivo = (r.stderr or r.stdout).strip()[:300]
        except (OSError, subprocess.SubprocessError) as e:
            motivo = str(e)
        for _ in range(10):
            if not caminho.exists():
                break
            shutil.rmtree(caminho, ignore_errors=True)
            if caminho.exists():
                time.sleep(0.5)
        try:
            _git(self.raiz, "worktree", "prune", timeout=60)
        except (OSError, subprocess.SubprocessError):
            pass
        if copia in self.copias:
            self.copias.remove(copia)
        if caminho.exists():
            return f"a pasta {caminho} não saiu ({motivo or 'arquivo preso por outro processo'})"
        return None

    def limpar_sobras(self) -> list[str]:
        """Tira as cópias do tester (ab-tester-*) que sobraram de execuções que já não rodam. Devolve as
        que foram tiradas."""
        tiradas = []
        for caminho in copias_registradas(self.raiz):
            nome = Path(caminho).name
            dono = nome[len(PREFIXO_COPIA):].rsplit("-", 1)[0]
            if dono == self.ident or dono.startswith("manual") or execucao_rodando(self.pasta.parent / dono):
                continue
            if self.remover_copia({"caminho": caminho, "commit": None}) is None:
                tiradas.append(caminho)
        return tiradas

    # os commits
    def _entrada(self, commit: str) -> dict:
        texto = assunto(self.raiz, commit)
        return {"commit": commit, "curto": commit[:7], "assunto": texto, "item": item_do_assunto(texto),
                "visto": agora(), "inicio": None, "fim": None, "veredicto": None, "motivo": None,
                "partes": [{"indice": i + 1, "comando": c, "estado": NA_FILA, "inicio": None, "fim": None,
                            "duracao_s": None, "codigo": None, "saida": None, "passaram": None, "falharam": None,
                            "pulados": None, "testes_falhos": [], "motivo": None} for i, c in enumerate(self.cfg.partes)],
                "ordem": []}  # fmt: skip

    def novo_alvo(self, commit: str) -> None:
        """Commit novo: as partes em curso terminam no commit delas; as que não começaram passam para o novo,
        e as que falharam por último vão primeiro."""
        entrada = self._entrada(commit)
        anterior = self.alvo
        if anterior is not None:
            for p in anterior["partes"]:
                if p["estado"] == NA_FILA:
                    p["estado"], p["motivo"] = P_MOVIDA, f"não começou: passou para o commit {commit[:7]}"
            if anterior["veredicto"] is None:
                anterior["motivo"] = f"{SEM_VEREDICTO}: nem todas as partes rodaram neste commit (veio o {commit[:7]})"
        falhas = [i for i, s in self.ultimo_resultado.items() if s in (P_FALHOU, P_TEMPO)]
        ordem = [i for i in range(1, len(self.cfg.partes) + 1) if i in falhas]
        ordem += [i for i in range(1, len(self.cfg.partes) + 1) if i not in falhas]
        entrada["ordem"] = ordem
        self.estado["commits"].append(entrada)
        self.alvo = entrada
        self.base_codigo = commit
        self.estado["ultimo_commit_codigo"] = commit
        self.estado["veredicto"] = None
        self.situacao(TESTANDO, self._texto_testando())

    def _diferenca(self, partes: list[str]) -> tuple[list[str], list[str]]:
        """As que entraram e as que saíram, em relação às partes do começo (a ordem não conta)."""
        return [x for x in partes if x not in self.cfg.partes], [x for x in self.cfg.partes if x not in partes]

    def _commit_que_mudou(self, commit: str, desde: str | None, rel: str, entraram: list[str], sairam: list[str]) -> str:
        """O commit que deixou as partes como estão em `commit`: entre `desde` (o último visto) e ele, o mais
        antigo da sequência final de commits que tocam no bridge.yaml com as mesmas partes. Sem `desde`, ou sem
        nada a ler no git, o próprio commit."""
        if not desde:
            return commit
        try:
            r = _git(self.raiz, "log", "--format=%H", f"{desde}..{commit}", "--", rel, timeout=30)
        except (OSError, subprocess.SubprocessError):
            return commit
        if r.returncode != 0:
            return commit
        origem = commit
        alvo = (set(entraram), set(sairam))
        for c in r.stdout.split():  # do mais novo ao mais antigo
            p = partes_no_commit(self.raiz, c, rel)
            if p is None:
                break
            e, s = self._diferenca(p)
            if (set(e), set(s)) != alvo:
                break
            origem = c
        return origem

    def conferir_partes(self, commit: str, desde: str | None = None) -> None:
        """O commit mudou as partes no bridge.yaml? Grava partes_mudadas (as que entraram e as que saíram),
        sem mudar as deste lote; voltou às do começo: tira o aviso. As mesmas que entraram e saíram no aviso já
        gravado: o aviso fica como está, com o commit que mudou de fato (um recado por mudança). `desde`: o
        último commit visto; com dois ou mais commits entre duas voltas, o aviso traz o que mudou as partes, não
        o último. Nunca levanta."""
        if self.arquivo_config is None or not self.cfg.partes:
            return
        try:
            rel = self.arquivo_config.resolve().relative_to(self.raiz.resolve()).as_posix()
        except (OSError, ValueError):
            return  # o bridge.yaml fora do repositório: nada a ler do commit
        novas = partes_no_commit(self.raiz, commit, rel)
        if novas is None:
            return
        entraram, sairam = self._diferenca(novas)
        if not entraram and not sairam:
            if self.estado.get("partes_mudadas"):
                self.estado["partes_mudadas"] = None
                self.gravar()
            return
        atual = self.estado.get("partes_mudadas")
        if isinstance(atual, dict) and (set(atual.get("entraram") or []), set(atual.get("sairam") or [])) == (set(entraram), set(sairam)):
            return  # as mesmas partes: o aviso segue com o commit que as mudou
        origem = self._commit_que_mudou(commit, desde, rel, entraram, sairam)
        self.estado["partes_mudadas"] = {"commit": origem, "curto": origem[:7], "entraram": entraram, "sairam": sairam,
                                         "texto": texto_partes_mudadas(origem[:7], entraram, sairam, len(self.cfg.partes))}  # fmt: skip
        self.gravar()

    def _texto_testando(self) -> str:
        a = self.alvo
        if a is None:
            return ""
        item = f", da tarefa {a['item']}" if a.get("item") else ""
        return f"Testando o commit {a['curto']}{item}"

    def _proxima_parte(self) -> dict | None:
        if self.alvo is None:
            return None
        partes = {p["indice"]: p for p in self.alvo["partes"]}
        for i in self.alvo["ordem"]:
            if partes[i]["estado"] == NA_FILA:
                return partes[i]
        return None

    def agendar(self) -> None:
        """Sobe partes do alvo enquanto houver vaga (partes_juntas)."""
        while self.alvo is not None and len(self.processos) < self.cfg.partes_juntas:
            parte = self._proxima_parte()
            if parte is None:
                return
            copia = self.copia_para(self.alvo["commit"])
            if copia is None or copia["preparo"] == "falhou":
                return
            if copia["preparo"] != "ok":
                return  # o preparo ainda roda
            alvo = self.alvo
            saida = self.pasta / PASTA_SAIDAS / f"{alvo['curto']}-parte{parte['indice']}.txt"
            parte.update(estado=RODANDO, inicio=agora(), saida=str(saida), _t0=time.monotonic(), _copia=copia["caminho"])
            alvo["inicio"] = alvo["inicio"] or parte["inicio"]
            try:
                proc = iniciar_processo(parte["comando"], Path(copia["caminho"]), saida)
            except OSError as e:
                self._fim_da_parte(parte, alvo, P_NAO_RODOU, None, f"o comando não subiu: {e}")
                continue
            copia["rodando"] += 1
            self.processos.append((proc, parte, alvo))
            self.gravar()

    def _fim_da_parte(self, parte: dict, commit: dict, estado: str, codigo: int | None, motivo: str | None) -> None:
        t0 = parte.pop("_t0", None)
        parte.pop("_copia", None)
        texto = ler_saida(Path(parte["saida"])) if parte.get("saida") else ""
        parte.update(estado=estado, fim=agora(), codigo=codigo, motivo=motivo,
                     duracao_s=round(time.monotonic() - t0, 1) if t0 else None, **contagem(texto))  # fmt: skip
        parte["testes_falhos"] = testes_falhos(texto) if estado in (P_FALHOU, P_TEMPO) else []
        self.ultimo_resultado[parte["indice"]] = estado
        self._veredicto(commit)

    def _veredicto(self, commit: dict) -> None:
        """O veredicto só existe com todas as partes no commit; parte movida deixa o commit sem veredicto."""
        estados = [p["estado"] for p in commit["partes"]]
        if any(s in (NA_FILA, RODANDO) for s in estados):
            return
        commit["fim"] = commit["fim"] or agora()
        if any(s in (P_MOVIDA, P_INTERROMPIDA) for s in estados):
            commit["veredicto"] = None
            commit["motivo"] = commit.get("motivo") or f"{SEM_VEREDICTO}: nem todas as partes rodaram neste commit"
        elif any(s in (P_FALHOU, P_TEMPO) for s in estados):
            commit["veredicto"], commit["motivo"] = FALHOU, None
        elif any(s == P_NAO_RODOU for s in estados):
            commit["veredicto"] = NAO_RODOU
            commit["motivo"] = "; ".join(f"parte {p['indice']}: {p['motivo']}" for p in commit["partes"] if p["estado"] == P_NAO_RODOU)
        else:
            commit["veredicto"], commit["motivo"] = PASSOU, None
        if commit is self.alvo:
            self.estado["veredicto"] = commit["veredicto"]
            if commit["veredicto"] == PASSOU:
                self.situacao(PASSOU, f"Commit {commit['curto']}" + (f", da tarefa {commit['item']}" if commit.get("item") else ""))
            elif commit["veredicto"] == FALHOU:
                self.situacao(FALHOU, f"Commit {commit['curto']}" + (f", da tarefa {commit['item']}" if commit.get("item") else ""))
            elif commit["veredicto"] == NAO_RODOU:
                self.situacao(NAO_RODOU, "os testes não rodaram: nada foi testado, isto não quer dizer que passou",
                              commit["motivo"])  # fmt: skip
            else:
                self.gravar()
        else:
            self.gravar()

    def colher(self) -> None:
        """Confere as partes em curso: terminadas, tempo esgotado; e o preparo das cópias."""
        for copia in list(self.copias):
            proc = copia.get("proc")
            if copia["preparo"] == "rodando" and proc is not None:
                codigo = proc.poll()
                passou_tempo = time.monotonic() - copia["preparo_inicio"] > self.cfg.timeout_s
                if codigo is None and not passou_tempo:
                    continue
                if codigo is None:
                    self._anotar_vivos(encerrar_arvore(proc.pid))
                fechar_saida(proc)
                copia["proc"] = None
                if codigo == 0:
                    copia["preparo"] = "ok"
                else:
                    copia["preparo"] = "falhou"
                    motivo = (f"o preparo passou de {self.cfg.timeout_s} s" if codigo is None else
                              f"o comando de preparo terminou com o código {codigo}")  # fmt: skip
                    ultimas = ler_saida(Path(copia["preparo_saida"])).strip().splitlines()[-1:] or [""]
                    self._preparo_falhou(f"{motivo}: {ultimas[0][:300]}", copia["preparo_saida"])
                self.gravar()
        for item in list(self.processos):
            proc, parte, commit = item
            codigo = proc.poll()
            decorrido = time.monotonic() - parte.get("_t0", time.monotonic())
            if codigo is None and decorrido <= self.cfg.timeout_s:
                continue
            copia = next((c for c in self.copias if c["caminho"] == parte.get("_copia")), None)
            if codigo is None:
                self._anotar_vivos(encerrar_arvore(proc.pid))
                fechar_saida(proc)
                self._fim_da_parte(parte, commit, P_TEMPO, None, f"passou do tempo limite de {self.cfg.timeout_s} s")
            else:
                fechar_saida(proc)
                estado, motivo = classificar(parte["comando"], codigo, ler_saida(Path(parte["saida"])))
                self._fim_da_parte(parte, commit, estado, codigo, motivo)
            self.processos.remove(item)
            if copia is not None:
                copia["rodando"] -= 1
        self._sobras_de_copias()

    def _anotar_vivos(self, pids: list[int]) -> None:
        if pids:
            self.estado["processos_que_ficaram"] = sorted(set(self.estado["processos_que_ficaram"]) | set(pids))

    def _sobras_de_copias(self) -> None:
        """A cópia ociosa de um commit que já não é o alvo sai (fica uma só por commit em teste)."""
        if self.alvo is None:
            return
        for c in list(self.copias):
            if c["rodando"] == 0 and c["commit"] != self.alvo["commit"] and c["preparo"] != "rodando" and len(self.copias) > 1:
                motivo = self.remover_copia(c)
                if motivo:
                    self.estado["copias_que_ficaram"].append(motivo)

    def ocupado(self) -> bool:
        return bool(self.processos) or any(c["preparo"] == "rodando" for c in self.copias)

    def encerrar(self, situacao_final: str | None = None, motivo: str | None = None) -> None:
        """Encerra só os processos que o tester subiu e tira as cópias. O que não sair fica dito."""
        for proc, parte, commit in list(self.processos):
            self._anotar_vivos(encerrar_arvore(proc.pid))
            fechar_saida(proc)
            self._fim_da_parte(parte, commit, P_INTERROMPIDA, None, f"interrompida: o tester foi encerrado ({motivo or 'fim'})")
        self.processos.clear()
        for c in list(self.copias):
            if c.get("proc") is not None:
                self._anotar_vivos(encerrar_arvore(c["proc"].pid))
                fechar_saida(c["proc"])
                c["proc"] = None
        for c in list(self.copias):
            falha = self.remover_copia(c)
            if falha:
                self.estado["copias_que_ficaram"].append(falha)
        if self.alvo is not None and self.alvo["veredicto"] is None:
            for p in self.alvo["partes"]:
                if p["estado"] == NA_FILA:
                    p["estado"], p["motivo"] = P_INTERROMPIDA, f"não começou: o tester foi encerrado ({motivo or 'fim'})"
            self.alvo["motivo"] = self.alvo.get("motivo") or f"{SEM_VEREDICTO}: o tester foi encerrado antes do fim ({motivo or 'fim'})"
        self.estado["fim"] = agora()
        if situacao_final:
            self.estado["situacao"] = situacao_final
            if motivo:
                self.estado["motivo"] = motivo
        self.gravar()

    def arquivos_fora_do_git(self) -> int | None:
        """Quantos arquivos o projeto tem fora do git (não vão para a cópia)."""
        try:
            r = _git(self.raiz, "status", "--porcelain", "--ignored", "--untracked-files=normal", timeout=120)
        except (OSError, subprocess.SubprocessError):
            return None
        if r.returncode != 0:
            return None
        return sum(1 for x in r.stdout.splitlines() if x.startswith(("??", "!!")))

    def _pode_rodar(self) -> bool:
        """Confere o que impede o tester de rodar e grava a situação. True: pode."""
        if not self.cfg.ligado:
            motivo = self.cfg.invalido
            self.situacao(DESLIGADO, "o tester está desligado: o desenvolvedor roda os testes", motivo)
            return False
        if self.cfg.sem_testes:
            self.situacao(SEM_TESTES, "nada foi testado: isto não quer dizer que passou", self.cfg.sem_testes)
            return False
        if head(self.raiz) is None:
            self.situacao(NAO_RODOU, "nada foi testado: o projeto não tem git (ou nenhum commit)",
                          "o tester testa commits, numa cópia pelo git worktree")  # fmt: skip
            return False
        return True

    # os modos
    def parar_pedido(self) -> str | None:
        """O motivo para encerrar: o pedido do executor, o Parar do operador ou o executor morto."""
        if (self.pasta / ARQUIVO_PARAR).exists():
            return "fim do lote"
        if (self.pasta / "parar").exists():
            return "Parar"
        if self.pid_pai and not processo_vivo(self.pid_pai, self.pid_pai_inicio):
            return "o executor não existe mais"
        return None

    def rodar(self, continuacao: bool = False, desde: str | None = None) -> dict:
        """O modo do lote: vigia o HEAD e testa cada commit de código, até o pedido de encerrar. `desde`: o
        commit do começo do lote (o executor passa): o que mudou desde ele, antes de o tester subir, já se testa."""
        if not self._pode_rodar():
            self.estado["fim"] = agora()
            self.gravar()
            return self.estado
        self.estado["sobras_tiradas"] = self.limpar_sobras()
        self.estado["arquivos_fora_do_git"] = self.arquivos_fora_do_git()
        agora_ = head(self.raiz)
        inicio = desde or agora_
        self.estado["commit_inicio"] = inicio
        visto = agora_
        if continuacao and agora_:
            self.novo_alvo(agora_)
        elif agora_ and agora_ != inicio and not so_notas(self.raiz, inicio, agora_, self.notas):
            self.base_codigo = inicio
            self.novo_alvo(agora_)  # commit de código feito antes de o tester subir
        else:
            self.base_codigo = inicio
            self.situacao(ESPERANDO_COMMIT, "Começa sozinho no primeiro commit com código")
        if agora_ and agora_ != inicio:
            self.conferir_partes(agora_, inicio)  # depois da primeira gravação: o executor conta com o tester.json logo ao subir
        motivo = None
        try:
            while True:
                motivo = self.parar_pedido()
                if motivo:
                    break
                h = head(self.raiz)
                if h and h != visto:
                    anterior, visto = visto, h
                    self.conferir_partes(h, anterior)
                    if not so_notas(self.raiz, self.base_codigo, h, self.notas):
                        self.novo_alvo(h)
                    else:
                        self.estado.setdefault("so_notas", []).append(h)
                        self.gravar()
                if self.estado["situacao"] in (PREPARO_FALHOU, ERRO):
                    time.sleep(INTERVALO_S)
                    continue
                self.colher()
                self.agendar()
                time.sleep(INTERVALO_S)
        except Exception as e:  # noqa: BLE001 (erro do tester nunca derruba o lote; o motivo fica no estado)
            self.estado["erro"] = f"{type(e).__name__}: {e}"
            self.encerrar(ERRO, f"erro do tester: {type(e).__name__}: {e}")
            return self.estado
        self.estado["encerrado_por"] = motivo
        sit = self.estado["situacao"]
        if sit == TESTANDO:  # encerrado sem veredicto do último commit: nunca parece "passou"
            self.encerrar(ENCERRADO, f"{SEM_VEREDICTO}: o tester foi encerrado ({motivo}) com o commit "
                          f"{self.alvo['curto'] if self.alvo else '?'} sem todas as partes")  # fmt: skip
        elif sit == ESPERANDO_COMMIT:
            self.encerrar(ENCERRADO, f"nenhum commit de código nesta execução: nada foi testado ({motivo})")
        else:
            self.encerrar()
        return self.estado

    def testar(self, commit: str) -> dict:
        """Testa um commit só, com todas as partes, e volta com o veredicto."""
        if not self._pode_rodar():
            return self.estado
        self.estado["arquivos_fora_do_git"] = self.arquivos_fora_do_git()
        self.novo_alvo(commit)
        try:
            while self.alvo["veredicto"] is None and self.estado["situacao"] not in (PREPARO_FALHOU, ERRO):
                if self.parar_pedido():
                    break
                self.colher()
                if self.alvo["veredicto"] is not None:
                    break
                self.agendar()
                if not self.ocupado() and self._proxima_parte() is None:
                    break
                time.sleep(INTERVALO_S)
        finally:
            self.encerrar()
        return self.estado


# ── Leitura de fora (executor, observa, doctor, --esperar) ──────────────────


def copias_registradas(raiz: Path) -> list[str]:
    """As cópias do tester que o git do projeto conhece (git worktree list), pelo nome da pasta."""
    try:
        r = _git(raiz, "worktree", "list", "--porcelain", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return []
    if r.returncode != 0:
        return []
    caminhos = [x[len("worktree "):].strip() for x in r.stdout.splitlines() if x.startswith("worktree ")]
    return [c for c in caminhos if Path(c).name.startswith(PREFIXO_COPIA)]


def execucao_rodando(pasta: Path) -> bool:
    est = ler_json(pasta / "estado.json")
    inicio = est.get("pid_inicio")
    return est.get("estado") == "rodando" and processo_vivo(est.get("pid"), inicio if isinstance(inicio, int | float) else None)


def sobras(raiz: Path, execucoes: Path) -> list[dict]:
    """As cópias que sobraram de execuções que já não rodam: [{"caminho", "execucao"}]."""
    achadas = []
    for caminho in copias_registradas(raiz):
        dono = Path(caminho).name[len(PREFIXO_COPIA):].rsplit("-", 1)[0]
        if not execucao_rodando(execucoes / dono):
            achadas.append({"caminho": caminho, "execucao": dono})
    return achadas


def ultimo_commit_testado(estado: dict) -> dict | None:
    commits = estado.get("commits") or []
    return commits[-1] if commits else None


def falhas_novas(estado: dict, avisadas: set[str]) -> list[dict]:
    """As partes que falharam (ou passaram do tempo) e ainda não foram avisadas: [{"chave", "commit", "parte"}]."""
    novas = []
    for c in estado.get("commits") or []:
        for p in c.get("partes") or []:
            if p.get("estado") in (P_FALHOU, P_TEMPO):
                chave = f"{c.get('commit')}:{p.get('indice')}"
                if chave not in avisadas:
                    novas.append({"chave": chave, "commit": c, "parte": p})
    return novas


def esperar(pasta: Path, raiz: Path, limite_s: float, intervalo_s: float = 2.0, saida=print, notas: str | None = None) -> int:
    """O --esperar: volta com o veredicto do último commit de código (o HEAD, ou o último commit de código
    antes dele, quando o HEAD só mexe nas notas). Perto do limite, diz que ainda está testando.
    Código: 0 passou, 1 falhou, 2 ainda testando, 3 não rodou ou sem veredicto."""
    t0 = time.monotonic()
    inicio = agora()
    notas = notas if notas is not None else pasta_das_notas(raiz)
    resultado, codigo, texto = "sem veredicto", 3, ""
    while True:
        est = ler_json(pasta / ARQUIVO_ESTADO)
        sit = est.get("situacao")
        h = head(raiz)
        alvo = est.get("ultimo_commit_codigo")
        ultimo = ultimo_commit_testado(est)
        if not est:
            resultado, codigo, texto = "sem tester", 3, "o tester não está rodando nesta execução (sem tester.json): rode os testes como antes"
            break
        if sit in (DESLIGADO, SEM_TESTES, PREPARO_FALHOU, NAO_RODOU, ERRO):
            resultado, codigo = "não rodou", 3
            texto = f"o tester não testou ({sit}: {est.get('motivo') or est.get('texto')}): nada foi testado; rode os testes como antes"
            break
        inicio_exec = est.get("commit_inicio")
        sem_codigo = sit == ESPERANDO_COMMIT and h is not None and (h == inicio_exec or so_notas(raiz, inicio_exec, h, notas))
        if sem_codigo and time.monotonic() - t0 >= 5:  # 5 s: o tempo de o tester ver um commit recém-feito
            resultado, codigo = "nada a testar", 3
            texto = "nenhum commit de código nesta execução ainda: nada foi testado (isto não quer dizer que passou)"
            break
        em_dia = h is not None and (h == alvo or (alvo and so_notas(raiz, alvo, h, notas)))
        if em_dia and ultimo and ultimo.get("commit") == alvo and ultimo.get("veredicto"):
            v = ultimo["veredicto"]
            resultado = v
            codigo = {PASSOU: 0, FALHOU: 1}.get(v, 3)
            texto = resumo_do_commit(ultimo)
            break
        if est.get("fim"):
            resultado, codigo = "sem veredicto", 3
            texto = f"o tester terminou sem veredicto do commit {str(h)[:7]}: {ultimo.get('motivo') if ultimo else 'nenhum commit testado'}"
            break
        if time.monotonic() - t0 >= limite_s:
            resultado, codigo = "ainda testando", 2
            feitas = sum(1 for p in (ultimo or {}).get("partes", []) if p.get("estado") not in (NA_FILA, RODANDO))
            total = len((ultimo or {}).get("partes", []))
            texto = (f"ainda testando o commit {str(alvo or h)[:7]} ({feitas} de {total} partes): rode --esperar de novo; "
                     "isto não quer dizer que passou")  # fmt: skip
            break
        time.sleep(intervalo_s)
    pm = est.get("partes_mudadas") if isinstance(est, dict) else None
    if isinstance(pm, dict) and pm.get("texto"):
        texto += f" · aviso: {pm['texto']}"
    espera = round(time.monotonic() - t0, 1)
    try:
        with (pasta / ARQUIVO_ESPERAS).open("a", encoding="utf-8") as f:
            f.write(json.dumps({"inicio": inicio, "fim": agora(), "segundos": espera, "resultado": resultado}, ensure_ascii=False) + "\n")
    except OSError:
        pass
    saida(f"tester: {resultado} · esperou {espera:.0f} s · {texto}")
    return codigo


def resumo_do_commit(c: dict) -> str:
    partes = c.get("partes") or []
    passaram = [p.get("passaram") for p in partes]
    soma = sum(x for x in passaram if isinstance(x, int)) if any(isinstance(x, int) for x in passaram) else None
    linhas = [f"commit {c.get('curto')}: {len(partes)} partes, veredicto {c.get('veredicto') or SEM_VEREDICTO}"
              + (f", {soma} testes passaram" if soma is not None else "")]
    for p in partes:
        if p.get("estado") in (P_FALHOU, P_TEMPO, P_NAO_RODOU):
            falhos = ", ".join(p.get("testes_falhos") or []) or "—"
            linhas.append(f"parte {p['indice']} ({p['comando']}): {p['estado']} · {p.get('motivo') or ''} · testes: {falhos} · saída: {p.get('saida')}")
    return " | ".join(linhas)


def esperas(pasta: Path) -> list[dict]:
    arq = pasta / ARQUIVO_ESPERAS
    if not arq.exists():
        return []
    linhas = []
    for x in arq.read_text(encoding="utf-8").splitlines():
        try:
            linhas.append(json.loads(x))
        except ValueError:
            continue
    return linhas


# ── Linha de comando ────────────────────────────────────────────────────────


def _raiz_do_projeto() -> Path:
    try:
        return configuracao.carregar().raiz_projeto
    except configuracao.ErroConfiguracao:
        return Path.cwd()


def _pasta_em_curso() -> Path | None:
    try:
        import ponte

        return ponte.em_curso()
    except Exception:  # noqa: BLE001
        return None


def _tabela(estado: dict) -> str:
    c = ultimo_commit_testado(estado)
    if not c:
        return f"tester: {estado.get('situacao')} · {estado.get('texto')} · {estado.get('motivo') or ''}"
    linhas = [f"commit {c['commit']} · {c.get('assunto') or ''}",
              f"partes juntas: {estado['config']['partes_juntas']} · cópia(s) fora do projeto, já tiradas"]  # fmt: skip
    for p in c["partes"]:
        conta = "" if p.get("passaram") is None else f" · {p['passaram']} passaram, {p['falharam']} falharam, {p['pulados']} pulados"
        linhas.append(f"  parte {p['indice']}: {p['estado']} · {p.get('duracao_s')} s{conta} · {p['comando']}"
                      + (f" · {p['motivo']}" if p.get("motivo") else ""))  # fmt: skip
    ini, fim = c.get("inicio"), c.get("fim")
    if ini and fim:
        dur = (datetime.fromisoformat(fim) - datetime.fromisoformat(ini)).total_seconds()
        linhas.append(f"tempo do commit: {dur:.0f} s")
    linhas.append(f"veredicto: {c.get('veredicto') or SEM_VEREDICTO}" + (f" · {c['motivo']}" if c.get("motivo") else ""))
    if estado.get("copias_que_ficaram"):
        linhas.append("cópias que ficaram: " + "; ".join(estado["copias_que_ficaram"]))
    if estado.get("processos_que_ficaram"):
        linhas.append("processos que não morreram: " + ", ".join(map(str, estado["processos_que_ficaram"])))
    return "\n".join(linhas)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="tester.py", description="o tester do auto-bridge (um programa, sem modelo)")
    ap.add_argument("--esperar", nargs="?", const="", default=None, metavar="PASTA",
                    help="volta com o veredicto do último commit de código da execução em curso")  # fmt: skip
    sub = ap.add_subparsers(dest="modo")
    t = sub.add_parser("testar", help="testa um commit à mão (de fábrica, o HEAD)")
    t.add_argument("commit", nargs="?", default="HEAD")
    t.add_argument("--partes-juntas", type=int, default=None)
    t.add_argument("--pasta", default=None, help="onde gravar o tester.json e as saídas (de fábrica, uma pasta temporária)")
    v = sub.add_parser("vigiar", help="o modo da Sprint (o executor sobe e encerra)")
    v.add_argument("pasta")
    v.add_argument("--pid-pai", type=int, default=None)
    v.add_argument("--continuacao", action="store_true")
    v.add_argument("--desde", default=None, help="o commit do começo da Sprint")
    a = ap.parse_args(argv)
    if a.esperar is not None:
        pasta = Path(a.esperar) if a.esperar else _pasta_em_curso()
        if pasta is None:
            print("tester: sem execução em curso: nada a esperar; rode os testes como antes")
            return 3
        cfg = ler_config()
        return esperar(pasta, _raiz_do_projeto(), max(5.0, cfg.timeout_s - MARGEM_ESPERAR_S))
    if a.modo == "testar":
        raiz = _raiz_do_projeto()
        cfg = ler_config(forcar=True)  # à mão: testar vale também com o tester desligado no bridge.yaml
        if a.partes_juntas:
            cfg.partes_juntas = max(1, a.partes_juntas)
        commit = resolver(raiz, a.commit)
        if commit is None:
            print(f"tester: o commit {a.commit!r} não existe neste repositório ({raiz})")
            return 3
        pasta = Path(a.pasta) if a.pasta else Path(tempfile.mkdtemp(prefix="ab-tester-manual-estado-"))
        estado = Tester(raiz, pasta, cfg, ident="manual" + datetime.now().strftime("%H%M%S")).testar(commit)
        print(_tabela(estado))
        print(f"estado: {pasta / ARQUIVO_ESTADO}")
        v_ = (ultimo_commit_testado(estado) or {}).get("veredicto")
        return {PASSOU: 0, FALHOU: 1}.get(v_, 3)
    if a.modo == "vigiar":
        pasta = Path(a.pasta).resolve()
        raiz = _raiz_do_projeto()
        # o executor só sobe o vigiar com o tester ligado no começo da Sprint: o campo não se relê aqui (a aba
        # Configurações pode tê-lo desligado nos segundos entre o executor ler e este processo subir; vale na próxima)
        estado = Tester(raiz, pasta, ler_config(forcar=True), ident=pasta.name, pid_pai=a.pid_pai,
                        arquivo_config=configuracao.arquivo_padrao()).rodar(a.continuacao, a.desde)  # fmt: skip
        return 0 if estado.get("situacao") != ERRO else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
