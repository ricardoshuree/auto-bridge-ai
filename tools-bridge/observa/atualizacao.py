r"""atualizacao.py · a aba "Upgrade" do observa: a versão publicada e o que a tela mostra.

Sem nenhuma regra de atualização própria: quem confere e troca os arquivos é o update.ps1; quem corre a lista das
etapas é o atualizar.py, num processo fora do observa. Aqui fica só o que o observa lê e mostra.

  Vigia       a versão publicada no GitHub público: no máximo uma consulta por dia, em outra thread, e a resposta
              guardada em arquivo com a hora. O pedido é um GET de dois arquivos públicos (bridge.yaml e README.md),
              com um User-Agent fixo: não leva nome, caminho nem versão do projeto. Desligada pela tela ("Conferir
              sozinho", na aba Configurações), nenhuma consulta sai, nem a do botão.
  situacao    o que a tela diz da versão: nova, em dia, publicada menor, sem conferir (com o motivo e a hora da
              última conferência certa). Nunca "em dia" sem uma conferência certa.

Onde grava: só em x_backup\observa\ do auto-bridge, que toda cópia instalada já ignora no git (a linha x_backup/ que
o install.ps1 põe no .gitignore da raiz). Um arquivo em outra pasta viraria mudança por guardar, e o update.ps1
recusaria a atualização por causa da própria aba. Pelo mesmo motivo, a escolha de conferir sozinho fica aqui, e não
no bridge.yaml.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

# O repositório público (o mesmo endereço do $OrigemPublica do update.ps1), lido pelo endereço de arquivos crus
ORIGEM = "https://raw.githubusercontent.com/ricardoshuree/auto-bridge-ai/main/"
AGENTE = "auto-bridge"  # o User-Agent: sem versão, nome nem caminho
LIMITE_BAIXAR = 512 * 1024
ESPERA_REDE_S = 10
UM_DIA = timedelta(days=1)
MINIMO_DE_NOVO = timedelta(minutes=1)  # entre duas consultas pedidas pelo botão "conferir agora"

ARQ_ESTADO = "atualizacao.json"  # em x_backup\observa\: a consulta (ligada ou não) e a última resposta

_RX_VERSAO = re.compile(r"^\d+(\.\d+){0,3}$")
_RX_LINHA_VERSAO = re.compile(r"(?m)^versao_metodo:[ \t]*[\"']?([0-9][0-9.]*)[\"']?[ \t]*(?:#.*)?\r?$")


class ErroAtualizacao(Exception):
    """status HTTP e o motivo, em português simples."""

    def __init__(self, status: int, motivo: str):
        super().__init__(motivo)
        self.status, self.motivo = status, motivo


# ── Versões e novidades (funções puras) ─────────────────────────────────────


def numeros(versao) -> tuple[int, ...] | None:
    """(0, 10) de "0.10.0"; None se não é uma versão. Zeros do fim não contam (0.7 = 0.7.0), como no update.ps1."""
    t = str(versao if versao is not None else "").strip()
    if not t.isascii() or not _RX_VERSAO.match(t):
        return None
    n = [int(x) for x in t.split(".")]
    while len(n) > 1 and n[-1] == 0:
        n.pop()
    return tuple(n)


def comparar(a, b) -> int | None:
    """-1, 0 ou 1; None se uma das duas não se lê."""
    x, y = numeros(a), numeros(b)
    if x is None or y is None:
        return None
    return (x > y) - (x < y)


def maior(a, b) -> bool:
    """a é uma versão maior que b? Versão que não se lê nunca é maior."""
    return comparar(a, b) == 1


def versao_do_yaml(texto: str) -> str | None:
    """A versão da linha versao_metodo do primeiro nível; None sem ela ou com um valor que não é versão."""
    m = _RX_LINHA_VERSAO.search(texto or "")
    return m.group(1) if m and numeros(m.group(1)) else None


def novidades(readme: str) -> list[dict]:
    """As versões da seção Novidades do README, da mais nova para a mais antiga, com os itens em texto simples (sem
    negrito, crase nem o endereço dos links)."""
    m = re.search(r"(?ms)^## Novidades[ \t]*\r?$(.*?)(?=^## |\Z)", readme or "")
    saida = []
    for bloco in re.split(r"(?m)^### ", m.group(1) if m else "")[1:]:
        titulo, _, corpo = bloco.partition("\n")
        titulo = titulo.strip()
        if numeros(titulo) is None:
            continue
        itens = []
        for item in re.split(r"(?m)^- ", corpo)[1:]:
            t = " ".join(item.split())
            t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
            itens.append(re.sub(r"\*\*|`", "", t))
        saida.append({"versao": titulo, "itens": itens})
    return saida


def novidades_desde(lista, instalada) -> list[dict]:
    """Só as versões maiores que a instalada (sem a instalada lida, nenhuma)."""
    return [n for n in (lista if isinstance(lista, list) else []) if isinstance(n, dict) and maior(n.get("versao"), instalada)]


# ── O arquivo de estado ─────────────────────────────────────────────────────


TENTATIVAS, ENTRE_TENTATIVAS_S = 40, 0.05  # no Windows, o arquivo aberto por quem lê recusa a troca por um instante


def ler_json(arq: Path):
    """O JSON do arquivo; tenta de novo enquanto o Windows o recusa (a troca de quem grava, naquele instante)."""
    for _ in range(TENTATIVAS):
        try:
            return json.loads(Path(arq).read_text(encoding="utf-8"))
        except PermissionError:
            time.sleep(ENTRE_TENTATIVAS_S)
    return json.loads(Path(arq).read_text(encoding="utf-8"))


def ler_estado(pasta: Path) -> dict:
    """O estado guardado; ausente, cortado ou de outro formato → {} (a tela volta a conferir)."""
    try:
        d = ler_json(Path(pasta) / ARQ_ESTADO)
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def gravar_json(arq: Path, dados: dict) -> None:
    """Grava por um arquivo temporário trocado no fim: quem lê nunca vê um arquivo pela metade. No Windows, a troca é
    recusada enquanto outro processo está com o arquivo aberto (a página lendo, a cada 2 s): tenta de novo por até
    2 s (medido na prova do clique: sem isso, o processo da atualização morria no meio)."""
    arq = Path(arq)
    arq.parent.mkdir(parents=True, exist_ok=True)
    tmp = arq.with_name(f"{arq.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    for _ in range(TENTATIVAS):
        try:
            os.replace(tmp, arq)
            return
        except PermissionError:
            time.sleep(ENTRE_TENTATIVAS_S)
    try:
        os.replace(tmp, arq)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise


_TRAVA_ESTADO = threading.Lock()


def gravar_estado(pasta: Path, **campos) -> dict:
    """Junta os campos ao estado guardado."""
    with _TRAVA_ESTADO:
        novo = {**ler_estado(pasta), **campos}
        gravar_json(Path(pasta) / ARQ_ESTADO, novo)
    return novo


def consulta_ligada(pasta: Path) -> bool:
    """Ligada de fábrica; só um false guardado pela tela desliga."""
    return ler_estado(pasta).get("consulta") is not False


def data(texto) -> datetime | None:
    """A data ISO com fuso; None sem fuso ou se não se lê."""
    try:
        d = datetime.fromisoformat(str(texto))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else None


# ── A versão publicada ──────────────────────────────────────────────────────


def baixar(arquivo: str) -> str:
    """Um arquivo público do repositório: só o endereço fixo e o User-Agent fixo."""
    pedido = urllib.request.Request(ORIGEM + arquivo, headers={"User-Agent": AGENTE})  # noqa: S310 (https fixo)
    with urllib.request.urlopen(pedido, timeout=ESPERA_REDE_S) as r:  # noqa: S310
        dados = r.read(LIMITE_BAIXAR + 1)
    if len(dados) > LIMITE_BAIXAR:
        raise ValueError("a resposta é grande demais")
    return dados.decode("utf-8-sig")


def motivo_da_falha(e: BaseException) -> str:
    """O motivo da consulta que falhou, em português simples (sem o endereço)."""
    import urllib.error

    if isinstance(e, urllib.error.HTTPError):
        return f"o GitHub respondeu com o erro {e.code}"
    if isinstance(e, urllib.error.URLError) or isinstance(e, (TimeoutError, ConnectionError)):
        return "sem internet, ou sem acesso ao GitHub"
    if isinstance(e, (UnicodeDecodeError, ValueError)):
        return f"a resposta do GitHub veio estranha ({e})"[:200]
    return f"a consulta falhou ({type(e).__name__})"


class Vigia:
    """A versão publicada, com no máximo uma consulta automática por dia. A rota nunca espera a internet."""

    def __init__(self, pasta: Path, *, baixar_=None, agora=None):
        self.pasta = Path(pasta)
        self.baixar = baixar_ or (lambda arquivo: baixar(arquivo))  # lida na hora: os testes trocam atualizacao.baixar
        self.agora = agora or (lambda: datetime.now().astimezone())
        self._trava = threading.Lock()
        self._em_curso = False

    def _faz_menos(self, texto, prazo: timedelta) -> bool:
        """A hora `texto` foi há menos de `prazo`? Hora que não se lê ou no futuro não conta (consulta de novo)."""
        d = data(texto)
        return d is not None and timedelta(0) <= self.agora() - d < prazo

    def ver(self, ligada: bool) -> dict:
        """O que se sabe agora; ligada e na hora (nenhuma tentativa nas últimas 24 h), consulta em outra thread."""
        if ligada and not self._faz_menos(ler_estado(self.pasta).get("tentada_em"), UM_DIA):
            self._disparar()
        return self.resposta(ler_estado(self.pasta), ligada)

    def resposta(self, e: dict, ligada: bool) -> dict:
        """A última resposta certa (versão e hora) e a última tentativa que falhou, se houve. A hora no futuro não
        vale como conferência."""
        conferida = data(e.get("conferida_em"))
        futuro = conferida is not None and conferida - self.agora() > timedelta(minutes=5)
        certa = conferida is not None and not futuro and numeros(e.get("publicada")) is not None
        return {"ligada": ligada, "consultando": self._em_curso,
                "publicada": e.get("publicada") if certa else None,
                "conferida_em": e.get("conferida_em") if certa else None,
                "hora_no_futuro": futuro,
                "tentada_em": e.get("tentada_em") if data(e.get("tentada_em")) else None,
                "erro": e.get("erro_consulta") or None,
                "novidades": e.get("novidades") if certa and isinstance(e.get("novidades"), list) else []}  # fmt: skip

    def de_novo(self, ligada: bool) -> dict:
        """O botão "conferir agora": consulta na hora e espera a resposta (intervalo mínimo de um minuto)."""
        if not ligada:
            raise ErroAtualizacao(409, "conferir sozinho está desligado (aba Configurações): nenhuma consulta sai")
        if self._faz_menos(ler_estado(self.pasta).get("tentada_em"), MINIMO_DE_NOVO):
            raise ErroAtualizacao(429, "acabei de conferir: espere um minuto para conferir de novo")
        with self._trava:
            if self._em_curso:
                raise ErroAtualizacao(409, "já estou conferindo: espere a resposta")
            self._em_curso = True
        self._consultar()
        return self.resposta(ler_estado(self.pasta), ligada)

    def _disparar(self) -> None:
        with self._trava:
            if self._em_curso:
                return
            self._em_curso = True
        threading.Thread(target=self._consultar, daemon=True, name="vigia-da-versao").start()

    def _consultar(self) -> None:
        """Uma falha guarda o motivo e a hora da tentativa e mantém a última resposta certa, com a hora dela."""
        hora = self.agora().isoformat(timespec="seconds")
        try:
            try:
                versao = versao_do_yaml(self.baixar("bridge.yaml"))
                if versao is None:
                    raise ValueError("sem a linha versao_metodo")
                lista = novidades(self.baixar("README.md"))
            except Exception as e:  # noqa: BLE001 (a tela diz o motivo)
                gravar_estado(self.pasta, tentada_em=hora, erro_consulta=motivo_da_falha(e))
            else:
                gravar_estado(self.pasta, tentada_em=hora, conferida_em=hora, publicada=versao, erro_consulta=None,
                              novidades=lista)  # fmt: skip
        except OSError:
            pass  # sem onde gravar: a próxima leitura tenta de novo
        finally:
            self._em_curso = False


def situacao(consulta: dict, instalada) -> dict:
    """O que a tela diz da versão, a partir do Vigia.resposta e da versão instalada:
    nova · em_dia · publicada_menor · desligada · sem_conferir (nunca conferiu certo, ou a última certa se perdeu)."""
    pub = consulta.get("publicada")
    if not consulta.get("ligada"):
        estado = "desligada"
    elif pub is None:
        estado = "sem_conferir"
    else:
        c = comparar(pub, instalada)
        estado = "sem_conferir" if c is None else {1: "nova", 0: "em_dia", -1: "publicada_menor"}[c]
    return {"estado": estado, "ha_nova": estado == "nova"}


# ── As Sprints rodando neste computador ─────────────────────────────────────


def _nome_do_projeto(raiz: Path) -> str | None:
    import yaml

    try:
        dados = yaml.safe_load((Path(raiz) / "bridge.yaml").read_text(encoding="utf-8")) or {}
        nome = (dados.get("projeto") or {}).get("nome") if isinstance(dados, dict) else None
    except (OSError, UnicodeDecodeError, yaml.YAMLError, AttributeError):
        return None
    return str(nome) if nome else None


def sprints_rodando(propria: Path | None = None, *, outros=None) -> list[dict]:
    """As Sprints rodando em qualquer projeto com auto-bridge deste computador: os registrados no Claude Desktop
    (registrar.outros_projetos, só lê) e o da pasta `propria`, mesmo sem registro. Cada uma: projeto (o nome do
    bridge.yaml dele, ou o nome do servidor), execucao e raiz. `outros`: os testes trocam a leitura do registro."""
    import registrar  # tools-bridge\ponte (no sys.path do observa e do atualizar.py)

    lista = outros() if outros is not None else registrar.outros_projetos(registrar.config_do_desktop(), None)
    vistos, saida = set(), []
    for o in lista:
        raiz = Path(str(o.get("raiz") or ""))
        chave = os.path.normcase(os.path.abspath(raiz))
        vistos.add(chave)
        if o.get("rodando"):
            saida.append({"projeto": _nome_do_projeto(raiz) or str(o.get("servidor") or raiz.name), "execucao": str(o["rodando"]),
                          "raiz": str(raiz)})  # fmt: skip
    if propria is not None and os.path.normcase(os.path.abspath(propria)) not in vistos:
        rodando = registrar._lote_rodando(Path(propria))
        if rodando:
            saida.append({"projeto": _nome_do_projeto(Path(propria)) or Path(propria).name, "execucao": rodando, "raiz": str(propria)})
    return saida


# ── O andamento do processo que corre a lista (gravado pelo atualizar.py) ────

PASTA_DO_ANDAMENTO = "atualizacao"  # x_backup\observa\atualizacao\ (o atualizar.py grava; o observa só lê)
ARQ_ANDAMENTO = "andamento.json"
ESTADOS = ("iniciando", "rodando", "falha", "pronto", "falta_reiniciar", "parou")
SEM_RESPOSTA_S = 120  # "iniciando" sem o processo no ar depois disso: parou
VALE_DEPOIS_DO_FIM = UM_DIA  # o pronto e a falha ficam na tela por um dia; depois, a tela volta à versão


def processo_vivo(pid, inicio) -> bool:
    """O processo `pid` está no ar e é o mesmo que gravou (a hora de início confere: o Windows reaproveita pids)."""
    try:
        import psutil

        p = psutil.Process(int(pid))
        return inicio is None or abs(p.create_time() - float(inicio)) < 2
    except Exception:  # noqa: BLE001 (não existe, sem acesso, pid inválido)
        return False


def ler_andamento(pasta: Path, *, agora: datetime | None = None, vivo=None) -> dict | None:
    r"""O andamento.json de x_backup\observa\atualizacao\ com o que a tela precisa: vale (mostrar em vez da versão) e,
    se o processo terminou sem chegar ao fim (computador desligado, processo fechado), estado "parou" com a hora
    da última gravação. Faltando ou cortado: None (a tela mostra a versão)."""
    try:
        d = ler_json(Path(pasta) / PASTA_DO_ANDAMENTO / ARQ_ANDAMENTO)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or d.get("estado") not in ESTADOS or not isinstance(d.get("etapas"), list):
        return None
    agora = agora or datetime.now().astimezone()
    vivo = vivo or processo_vivo
    estado = d["estado"]
    if estado in ("iniciando", "rodando") and not vivo(d.get("pid"), d.get("inicio")):
        gravado = data(d.get("atualizado_em"))
        if estado == "rodando" or gravado is None or (agora - gravado).total_seconds() > SEM_RESPOSTA_S:
            d["estado"], d["parou_em"] = "parou", d.get("atualizado_em")
    fim = data(d.get("fim_em"))
    if d["estado"] in ("pronto", "falha"):
        d["vale"] = fim is not None and timedelta(0) <= agora - fim < VALE_DEPOIS_DO_FIM
    else:
        d["vale"] = True
    return d


def pedido_de_handoff(de, para, campos_novos=()) -> str:
    """O pedido que a pessoa cola na conversa de hoje para abrir a conversa nova. Cita as opções novas só quando a
    versão instalada as traz (os campos novos que o update.ps1 pôs no bridge.yaml)."""
    texto = f"O auto-bridge foi atualizado para a {para}. Escreva o handoff para um chat novo, no modelo do método."
    campos = [str(c) for c in (campos_novos or []) if str(c).strip()]
    if campos:
        lista = campos[0] if len(campos) == 1 else ", ".join(campos[:-1]) + " e " + campos[-1]
        texto += (f' Inclua a primeira tarefa dele: ler "Da {de} para a {para}" no guia 04 e propor os valores de {lista} '
                  "para este projeto, sem mudar nada antes do meu sim.")  # fmt: skip
    return texto
