r"""
tools-bridge/observa/observa.py — o observa: web local. Só lê, salvo em dois
pontos, só de quem abre a página neste computador: a aba Configurações grava o aviso de custo do
bridge.yaml; o pedido de parada (POST /api/parar) grava o pedido na pasta da execução que está rodando.

Servidor da biblioteca padrão (http.server) que ouve só em 127.0.0.1, na execucao.porta_observa do
bridge.yaml (ou na --porta). Porta ocupada: erro visível com o processo dono, sem tentar outra porta.

Rede: com --rede, ouve em 0.0.0.0 e imprime os endereços (neste computador,
pelo nome da máquina e pelo IP da rota padrão). Sem chave, senha nem token (decisão do dono); o firewall
do Windows não é tocado. Guarda em toda resposta (página, rotas, 404 e 405), nos dois modos, conferida a
cada pedido (nome e IPs mudam com a rede):
  - cabeçalho Host: um só, no formato <nome>:<porta da escuta>; aceita 127.0.0.1 e localhost e, só com
    --rede, o nome e os IPv4 da máquina. Ausente ou repetido → 400; desconhecido → 421 (DNS rebinding);
  - cliente: só de rede privada (127.0.0.0/8, 10/8, 172.16/12, 192.168/16, 169.254/16); fora → 403.

Rotas (GET; POST só em /api/configuracoes, /api/parar e /api/doctor; qualquer outro método, ou POST em outra
rota → 405):
  /                    a página (observa.html, carregada uma vez ao subir);
  /api/placares        a lista dos placares gravados: id, etapa, lote, início, fim, estado, custo,
                       turnos, duration_ms, origem e custo_proprio (com custo_proprio_motivo quando é
                       null), na ordem do id, que é a ordem das execuções. Custo próprio:
                       numa continuação, o custo dela menos o da execução que ela continua (o SDK grava o
                       acumulado da sessão); calculado na leitura, nenhum placar é regravado;
  /api/placar/<id>     o placar gravado, como está no arquivo;
  /api/etapas/<id>     os pontos das 7 etapas do lote daquele placar e o histórico do O2;
  /api/ciclo           a aba Ciclo: o lote mais recente com os 7 pontos, o "agora", os 3 portões e a
                       linha O de cada fase; lotes por etapa e status dos itens por lote;
  /api/trilha          a aba Trilha: uma linha por execução, as durações medidas, a projeção, a
                       execução rodando e o intervalo entre lotes;
  /api/saude           identidade do servidor (o lançador confere antes de parar): app ("observa"),
                       projeto, pid, iniciado_em, porta, rede (true ou false) e pagina_vista_ha_s: há
                       quantos segundos a página pediu /api/ao-vivo a partir desta máquina (127.x ou um
                       IPv4 da própria máquina), só em memória; null se nunca (o start.ps1 só abre o
                       navegador acima de 90 s ou com null);
  /api/ao-vivo         a aba Ao vivo (cálculo em ao_vivo.py): da execução mais
                       recente, lote, estado, início, fim e agora; itens do andamento.md com hora e estado;
                       faixa medida; por agente, atividade de agora, última fala, trechos e passos;
                       alerta; custo só com a execução terminada; o custo correndo (bloco custo, do
                       custo.json: custo_usd, chamadas, ultima_em, motivo, aviso do início do lote e
                       passou; sem custo.json, custo null e custo_motivo), o estado da parada (nenhuma,
                       pedida, recado entregue ou parado) e pode_parar (rodando e pedido deste computador).
  /api/configuracoes   GET: a aba Configurações (leitura e gravação em ajustes.py): o aviso
                       e a parada automática do bridge.yaml, os campos só de consulta, o sha256 do
                       arquivo, pode_salvar (cliente deste computador), o lote rodando (com os limites
                       do começo dele) e o custo de cada lote medido. bridge.yaml inválido → 500 com o motivo.
                       POST: corpo exatamente {"sha256", "aviso", "parada"}; grava só as duas linhas no
                       bridge.yaml, inserindo a que faltar na seção custo (backup em x_backup\observa\; a
                       do freio aposentado, se houver, fica). Depois da
                       guarda de Host e cliente, recusa sem gravar: cliente que não é deste computador → 403;
                       Origin ausente ou diferente de http://<Host pedido> → 403 (um site aberto no navegador
                       não grava); tipo que não é application/json → 415; corpo sem Content-Length ou acima
                       de 4 KB → 413; JSON, campo ou valor inválido → 400; sha256 diferente do atual → 409;
                       bridge.yaml em formato que não dá para trocar com segurança → 422.
  /api/parar           POST: corpo exatamente {"execucao": <id>, "modo": "item" ou
                       "agora"}. As mesmas portas, com o mesmo código, do POST de /api/configuracoes (403,
                       403, 415, 413, 400); execução que não é a que está rodando (ou que terminou entre a
                       tela e o clique) → 409. "item" grava parar_no_item, "agora" grava parar (ponte.py:
                       pedir_parada_no_item e pedir_parada_agora), com o evento "parar"; responde na hora,
                       sem esperar o lote parar. Recusa não grava nada na pasta da execução. Todo pedido,
                       aceito ou recusado, vai para o log. Outro método → 405 (Allow: POST).
  /api/backlog         a aba Backlog (cálculo em quadro.py), só leitura: projeto, pasta do
                       quadro (kanban.pasta), colunas na ordem do quadro e cards (id, título, coluna,
                       prioridade, responsável, descrição) e, por card, os bilhetes que o citam, com a
                       especificação, os itens, o custo (dos placares; nunca estimado) e a última rodada de
                       testes do lote. Card ilegível vem com o erro; sem quadro, quadro false e o motivo.
                       Só abre arquivos dentro da pasta do quadro (e o backlog.config.yml da raiz que aponta
                       para ela), nunca por atalho do sistema para fora.
  /api/doctor          POST: o bloco "Conferir instalação" da aba Configurações.
                       Corpo exatamente {}. As mesmas portas, com o mesmo código, do POST de /api/configuracoes
                       (403, 403, 415, 413, 400). Roda o doctor.ps1 deste auto-bridge (a pasta do bridge.yaml)
                       sem janela, com limite de 90 s; outra conferência em curso → 409. Responde hora,
                       duracao_s, contagem (certos, atencao, problema) e linhas (nivel ok, atencao ou problema,
                       texto, acao e comando: a parte da ação que é comando, para o botão Copiar; null se não
                       há). Sem resposta no limite → 504 (o doctor e os processos filhos dele são encerrados);
                       saída sem a linha "Resumo:" → 502; sem o doctor.ps1 → 404. Não grava nada; o doctor só
                       lê, e a consulta dele ao /api/saude deste observa é atendida por outra thread. GET → 405.
id fora de letras, números, '-' e '_' → 400; id sem placar → 404; outro caminho → 404.

Pontos das etapas (cores: ok verde feito; run azul em curso; warn âmbar feito com ressalva ou acima
do teto; err vermelho erro ou parado; none cinza sem dado), só com fonte:
  0 a 2  ok quando o ponte.md tem o bilhete do chat daquele lote (Fase/Onda e Lote iguais);
  3      Executar, pelo estado do placar: terminado ok (warn se acima do teto), rodando run,
         esperando resposta warn, erro ou parado err;
  4      Bilhete de volta: ok quando existe a volta do lote; warn se algum item de 1 a M não está
         DONE em STATUS POR ITEM (M = itens do bilhete do chat);
  5 e 6  Revisar e Fechar a onda: none (sem fonte gravada).
O leitor de bilhetes é o das checagens (molde.py e cruzada.py).

Histórico do O2 ("lotes anteriores"): quantos placares gravados vêm antes do mostrado (ordem do id)
e, com 2 ou mais, a mediana e o maior da duração (fim − início da execução, relógio da ponte) e do
custo equivalente; placar sem fim ou sem custo fica de fora daquela conta. Menos de 2: null ("—").
Nada de previsão de horário (é da aba Trilha).

"agora" da aba Ciclo, só com fonte: execução do lote rodando → 3; esperando resposta → 4; bilhete
de volta do lote existe (e é o último lote do chat) → 5; bilhete do chat sem execução → 2; fora
disso (e com PAROU), sem marcador, com a razão. Portões 1 e 2 verdes com o bilhete do chat do lote;
Portão 3 âmbar até existir fonte gravada do aprovado.

Trilha: duração = fim − início (relógio da ponte); entram nas durações medidas só as execuções
terminadas com início e fim. Projeção só com 2 ou mais durações (mediana, mínimo e máximo): com uma
execução rodando, o fim previsto em horário (início + mediana, faixa início + mínimo a início +
máximo); sem execução rodando, só a duração do próximo lote, sem horário. PAROU não é projetado. O
intervalo entre lotes (fim de um → início do seguinte) é medido e nunca projetado.

Execuções: o placar gravado ou, sem placar (ou com o estado.json dizendo "rodando"), o estado.json
da pasta da execução. "rodando" com o processo morto é PAROU, como a ponte mostra; o observa não
regrava o estado.json (a ponte regrava; o observa só lê).

Fora do POST /api/configuracoes (que grava só o bridge.yaml e o backup dele) e do POST /api/parar (que grava só
o pedido e o evento dele na pasta da execução rodando), nada é gravado (o POST /api/doctor só roda o doctor, que só lê), em lugar nenhum: nem placar, nem cache, nem log em arquivo (o registro dos pedidos vai para a saída de erro do
terminal; GET atendido com sucesso nas rotas /api/ não entra nele, para não crescer a cada 2 s com a
página aberta; erros, recusas, a página e toda gravação, com campo, de e para, seguem). As rotas só leem bridge-notes\placares\*.json,
bridge-notes\ponte.md, bridge-notes\andamento.md e, de cada bridge-notes\execucoes\<id>\ com id
válido, o estado.json, o eventos.jsonl, o custo.json e os pedidos parar e parar_no_item (estes quatro só na
rota /api/ao-vivo; pedido.json, saida.md e
stderr.log continuam recusados; a classe Fontes recusa qualquer outro arquivo); dos cartões do
Backlog.md, na aba Ciclo, só contam os nomes de bridge-notes\backlog\tasks\ (nenhum é aberto); a rota
/api/backlog lê os cards do quadro de kanban.pasta pelo quadro.py, com a conferência dele.

Uso, na raiz do auto-bridge (fica no ar até Ctrl+C):
    uv run --project tools-bridge python tools-bridge/observa/observa.py [--bridge-yaml <arquivo>] [--porta <n>] [--rede]
"""

from __future__ import annotations

import argparse
import csv
import html
import ipaddress
import json
import os
import re
import socket
import math
import statistics
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA.parent / "ponte"))
sys.path.insert(0, str(PASTA.parent / "checagens"))

import ajustes  # noqa: E402  (a aba Configurações: leitura e gravação do bridge.yaml)
import ao_vivo  # noqa: E402  (o cálculo da aba Ao vivo)
import configuracao  # noqa: E402
import cruzada  # noqa: E402  (leitor de bilhetes das checagens)
import molde  # noqa: E402
import quadro  # noqa: E402  (a aba Backlog: o quadro do Backlog.md, só leitura)
import yaml  # noqa: E402
import ponte  # noqa: E402  (o pedido de parada: pedir_parada_no_item e pedir_parada_agora)
from ponte import processo_vivo  # noqa: E402  (o mesmo teste de processo vivo da ponte, só leitura)

HOST = "127.0.0.1"
HOST_REDE = "0.0.0.0"  # noqa: S104 (só com --rede, decisão do dono)
REDES_PRIVADAS = tuple(ipaddress.ip_network(r) for r in
                       ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16"))  # fmt: skip
PAGINA = PASTA / "observa.html"
MARCA_PROJETO = "__PROJETO__"
TIMEOUT_PROCESSO_S = 10

_RX_ID = re.compile(r"^[0-9A-Za-z][0-9A-Za-z_-]{0,99}$")

ETAPAS = (
    "Entrada",
    "Especificar",
    "Desenhar o lote",
    "Executar",
    "Bilhete de volta",
    "Revisar",
    "Fechar a onda",
)


class ErroObserva(RuntimeError):
    """O observa não pôde subir (bridge.yaml, porta), com o motivo."""


class ErroRota(Exception):
    """Pedido recusado: status HTTP e motivo."""

    def __init__(self, status: int, motivo: str):
        super().__init__(motivo)
        self.status = status
        self.motivo = motivo


def _dict(valor) -> dict:
    return valor if isinstance(valor, dict) else {}


def _numero(valor) -> bool:
    return isinstance(valor, int | float) and not isinstance(valor, bool)


# ── O que as rotas leem ──────────────────────────────────────────────────────


LIDOS_DA_EXECUCAO = ("estado.json", "eventos.jsonl", "custo.json", "parar", "parar_no_item")
PEDIDOS_DE_PARADA = {"item": "parar_no_item", "agora": "parar"}


class Fontes:
    """As únicas leituras das rotas: os placares, o ponte.md, o andamento.md e o estado.json e o
    eventos.jsonl de cada execução da pasta de notas (só lidos, nunca conferidos nem regravados como a
    ponte faz)."""

    def __init__(self, notas: Path):
        self.notas = Path(notas).resolve()
        self.placares = (self.notas / "placares").resolve()
        self.execucoes = (self.notas / "execucoes").resolve()
        self.tarefas = (self.notas / "backlog" / "tasks").resolve()
        self.ponte_md = (self.notas / "ponte.md").resolve()
        self.andamento_md = (self.notas / "andamento.md").resolve()

    def permitido(self, arq: Path) -> bool:
        arq = Path(arq).resolve()
        if arq in (self.ponte_md, self.andamento_md):
            return True
        if arq.name in LIDOS_DA_EXECUCAO and arq.parent.parent == self.execucoes:
            return bool(_RX_ID.match(arq.parent.name))
        return arq.parent == self.placares and arq.suffix == ".json"

    def ler(self, arq: Path) -> str:
        if not self.permitido(arq):
            raise PermissionError(f"o observa não lê {arq}")
        return Path(arq).read_text(encoding="utf-8")

    def arquivos_de_placar(self) -> list[Path]:
        """Os placares gravados com id válido, na ordem do id (a ordem das execuções)."""
        if not self.placares.is_dir():
            return []
        return sorted(a for a in self.placares.glob("*.json") if _RX_ID.match(a.stem))

    def placar(self, id_: str) -> dict:
        """O placar do id já validado; ilegível → ValueError com o motivo."""
        try:
            dados = json.loads(self.ler(self.placares / f"{id_}.json"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValueError(f"placar {id_} ilegível: {type(e).__name__}") from e
        if not isinstance(dados, dict):
            raise ValueError(f"placar {id_} não é um objeto JSON")
        return dados

    def ponte(self) -> str | None:
        try:
            return self.ler(self.ponte_md)
        except FileNotFoundError:
            return None

    def andamento(self) -> str | None:
        try:
            return self.ler(self.andamento_md)
        except FileNotFoundError:
            return None

    def estados(self) -> list[tuple[str, dict | str]]:
        """[(id, estado.json ou o motivo de estar ilegível)] das execuções com id válido, na ordem do id."""
        if not self.execucoes.is_dir():
            return []
        lista: list[tuple[str, dict | str]] = []
        for pasta in sorted(p for p in self.execucoes.iterdir() if p.is_dir() and _RX_ID.match(p.name)):
            arq = pasta / "estado.json"
            if not arq.is_file():
                continue
            try:
                dados = json.loads(self.ler(arq))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
                lista.append((pasta.name, f"estado.json ilegível: {type(e).__name__}"))
                continue
            lista.append((pasta.name, dados if isinstance(dados, dict) else "estado.json não é um objeto JSON"))
        return lista

    def eventos(self, id_: str) -> str | None:
        """O eventos.jsonl da execução (id já validado); ausente → None. Lido em bytes e decodificado
        com troca: a última linha pode vir pela metade, até no meio de um caractere."""
        arq = self.execucoes / id_ / "eventos.jsonl"
        if not self.permitido(arq):
            raise PermissionError(f"o observa não lê {arq}")
        try:
            return arq.read_bytes().decode("utf-8", errors="replace")
        except FileNotFoundError:
            return None

    def custo(self, id_: str) -> dict | str | None:
        """O custo.json da execução (id já validado): o dicionário, o motivo de estar ilegível, ou None
        se não existe."""
        arq = self.execucoes / id_ / "custo.json"
        try:
            dados = json.loads(self.ler(arq))
        except FileNotFoundError:
            return None
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
            return f"custo.json ilegível agora: {type(e).__name__}"
        return dados if isinstance(dados, dict) else "custo.json não é um objeto JSON"

    def pedidos_de_parada(self, id_: str) -> dict:
        """{modo: hora gravada} dos pedidos de parada que existem na pasta (parar_no_item e parar)."""
        achados = {}
        for modo, nome in PEDIDOS_DE_PARADA.items():
            try:
                achados[modo] = self.ler(self.execucoes / id_ / nome).strip()[:40] or None
            except FileNotFoundError:
                continue
            except (OSError, UnicodeDecodeError):
                achados[modo] = None
        return achados

    def cartoes(self) -> int | None:
        """Quantos cartões o Backlog.md tem (arquivos .md em backlog\\tasks; só a lista, nada é lido)."""
        return sum(1 for a in self.tarefas.glob("*.md") if a.is_file()) if self.tarefas.is_dir() else None


def resumo_do_placar(id_: str, p: dict) -> dict:
    ex, lote = _dict(p.get("execucao")), _dict(p.get("lote"))
    return {
        "id": id_,
        "etapa": ex.get("etapa"),
        "lote": ex.get("lote"),
        "inicio": ex.get("inicio"),
        "fim": ex.get("fim"),
        "estado": ex.get("estado"),
        "custo": lote.get("custo_usd_equivalente"),
        "turnos": lote.get("turnos"),
        "duration_ms": lote.get("duration_ms"),
    }


# ── Os pontos das 7 etapas e o histórico do O2 ───────────────────────────────


def _ponto(n: int, cor: str, razao: str) -> dict:
    return {"n": n, "nome": ETAPAS[n], "cor": cor, "razao": razao}


def _bilhetes_do_lote(ponte: str, etapa: str, lote: str):
    """(bilhete do chat, bilhete de volta) do lote no ponte.md; o que não existe é None."""
    todos = molde.bilhetes(ponte)
    idas = [b for b in todos if b.ida and (b.etapa_lote() or ("", "", 0))[:2] == (etapa, lote)]
    if not idas:
        return None, None
    return idas[-1], cruzada.volta_do_lote(todos, idas[-1])


def _status_da_volta(volta) -> dict[int, str]:
    """{k: status} das linhas "| k/M | status |" da seção STATUS POR ITEM do bilhete de volta."""
    trecho = molde.trecho_da_secao(volta, "STATUS POR ITEM")
    status: dict[int, str] = {}
    for i in range(*trecho) if trecho else ():
        m = cruzada._RX_LINHA_STATUS.match(volta.linhas[i].strip())  # noqa: SLF001 (o mesmo formato da cruzada)
        if m:
            status.setdefault(int(m.group(1)), m.group(3))
    return status


def _ponto_executar(ex: dict, lote: dict) -> dict:
    estado = ex.get("estado")
    if estado == "terminado":
        if lote.get("acima_do_teto") is True:
            return _ponto(3, "warn", "execução terminada acima do teto de custo (placar)")
        return _ponto(3, "ok", "execução terminada (placar)")
    cores = {"rodando": "run", "esperando resposta": "warn", "erro": "err", "parado": "err"}
    if estado in cores:
        return _ponto(3, cores[estado], f"execução {estado} (placar)")
    return _ponto(3, "none", "placar sem o estado da execução")


def pontos(p: dict, ponte: str | None) -> list[dict]:
    """Os 7 pontos do lote do placar `p`, com o texto do ponte.md (None: arquivo ausente)."""
    ex, lote = _dict(p.get("execucao")), _dict(p.get("lote"))
    etapa, n_lote = ex.get("etapa"), ex.get("lote")
    chat = volta = None
    if ponte is not None and etapa and n_lote is not None:
        chat, volta = _bilhetes_do_lote(ponte, str(etapa), str(n_lote))
    if ponte is None:
        sem_chat = "ponte.md não encontrado"
    else:
        sem_chat = f"o ponte.md não tem o bilhete do chat de {etapa} · Lote {n_lote}"
    lista = [
        _ponto(k, "ok", f"bilhete do chat do lote no ponte.md (linha {chat.inicio})")
        if chat else _ponto(k, "none", sem_chat)
        for k in range(3)
    ]  # fmt: skip
    lista.append(_ponto_executar(ex, lote))
    if volta is None:
        lista.append(_ponto(4, "none", "o ponte.md não tem o bilhete de volta deste lote" if chat else sem_chat))  # fmt: skip
    else:
        m = len(molde.itens(chat))
        status = _status_da_volta(volta)
        pendentes = [f"{k}/{m} {status.get(k, 'sem status')}" for k in range(1, m + 1) if status.get(k) != "DONE"]  # fmt: skip
        if pendentes:
            lista.append(_ponto(4, "warn", f"bilhete de volta (linha {volta.inicio}) com item fora de DONE: {', '.join(pendentes)}"))  # fmt: skip
        else:
            lista.append(_ponto(4, "ok", f"bilhete de volta do lote (linha {volta.inicio}), {m} itens DONE"))  # fmt: skip
    lista.append(_ponto(5, "none", "sem fonte gravada do veredicto da revisão do lote"))
    lista.append(_ponto(6, "none", "sem fonte gravada do fechamento da onda"))
    return lista


def _segundos(inicio, fim) -> float | None:
    """fim − início em segundos (relógio da ponte); sem um dos dois ou ilegível: None."""
    try:
        a, b = datetime.fromisoformat(inicio), datetime.fromisoformat(fim)
        d = (b - a).total_seconds()
    except (TypeError, ValueError):  # ausente, ilegível ou um com fuso e outro sem
        return None
    return d if d >= 0 else None


def _estatistica(valores: list[float]) -> dict | None:
    if len(valores) < 2:
        return None
    return {"mediana": statistics.median(valores), "maior": max(valores), "n": len(valores)}


def historico(id_: str, resumos: list[dict], encadeadas: set[str] = frozenset()) -> dict:
    """Os placares gravados antes do `id_` (ordem do id) e, com 2 ou mais, mediana e maior da
    duração e do custo equivalente. Só números gravados; nada de previsão. Uma continuação e a
    execução que ela continua (`encadeadas`) não são um lote inteiro: ficam fora."""
    anteriores = [r for r in resumos if r["id"] < id_ and "erro" not in r and r["id"] not in encadeadas]
    h = {
        "anteriores": len(anteriores),
        "duracao_s": None,
        "custo_usd": None,
        "fonte": "placares gravados antes deste (ordem do id); duração = fim − início da execução (relógio da ponte)",  # fmt: skip
    }
    if len(anteriores) >= 2:
        duracoes = [d for r in anteriores if (d := _segundos(r["inicio"], r["fim"])) is not None]
        h["duracao_s"] = _estatistica(duracoes)
        h["custo_usd"] = _estatistica([r["custo"] for r in anteriores if _numero(r["custo"])])
    return h


# ── As execuções (placares e estado.json) ────────────────────────────────────


def encadeadas(execs: list[dict]) -> set[str]:
    """As execuções que não são um lote inteiro: a que continua outra (origem gravada no estado.json
    ou no placar) e a que ela continua. Sem a origem gravada, nenhuma."""
    fora: set[str] = set()
    for x in execs:
        if x.get("origem"):
            fora.update((x["id"], str(x["origem"])))
    return fora


def execucoes(fontes: Fontes, vivo=processo_vivo) -> list[dict]:
    """Todas as execuções, na ordem do id: o placar gravado (versionado) ou, sem placar, o estado.json
    da pasta da execução; com o estado.json dizendo "rodando", ele vale (o placar seria de antes).
    "rodando" com o processo morto é PAROU (parou: true), como a ponte mostra; nada é regravado.
    "origem": a execução que esta continua (placar ou estado.json); "continuacao": true na que
    continua e na continuada, que ficam fora das durações medidas."""
    por_id: dict[str, dict] = {}
    estados = fontes.estados()
    origem_do_estado = {i: e.get("origem") for i, e in estados if isinstance(e, dict) and e.get("origem")}
    for arq in fontes.arquivos_de_placar():
        try:
            p = fontes.placar(arq.stem)
        except (OSError, ValueError):
            continue  # placar ilegível: a aba Placar já mostra o erro
        r = resumo_do_placar(arq.stem, p)
        r.update(fonte="placar", acima_do_teto=_dict(p.get("lote")).get("acima_do_teto"), parou=False)
        r["origem"] = _dict(p.get("execucao")).get("origem") or origem_do_estado.get(arq.stem)
        por_id[arq.stem] = r
    for id_, est in estados:
        if not isinstance(est, dict) or (id_ in por_id and est.get("estado") != "rodando"):
            continue
        parou = est.get("estado") == "rodando" and not vivo(est.get("pid"))
        por_id[id_] = {
            "id": id_, "etapa": est.get("etapa"), "lote": est.get("lote"), "inicio": est.get("inicio"),
            "fim": est.get("fim"), "estado": est.get("estado"), "custo": est.get("custo_usd"),
            "turnos": est.get("turnos"), "duration_ms": est.get("duration_ms"), "fonte": "estado.json",
            "acima_do_teto": None, "parou": parou, "origem": est.get("origem"),
            "limites": est.get("limites_lote") if isinstance(est.get("limites_lote"), dict) else None,
        }  # fmt: skip
    fora = encadeadas(list(por_id.values()))
    for k, x in por_id.items():
        x["continuacao"] = k in fora
        x["custo_proprio"], x["custo_proprio_motivo"] = custo_proprio(x, por_id)
    return [por_id[k] for k in sorted(por_id)]


def custo_proprio(x: dict, por_id: dict[str, dict]) -> tuple[float | None, str | None]:
    """O custo próprio de uma execução, calculado na leitura (nenhum placar
    é regravado): numa continuação, o SDK grava o custo acumulado da sessão, então o próprio é o custo
    dela menos o da execução que ela continua. Sem origem: o próprio custo. Origem sem custo, origem
    desconhecida ou resultado negativo → (None, motivo)."""
    custo = x.get("custo")
    if not _numero(custo):
        return None, "execução sem custo gravado"
    origem = x.get("origem")
    if not origem:
        return custo, None
    anterior = por_id.get(origem)
    if anterior is None:
        return None, f"continuação de {origem}, que não está nos placares nem nas execuções"
    if not _numero(anterior.get("custo")):
        return None, f"continuação de {origem}, que não tem custo gravado"
    proprio = custo - anterior["custo"]
    if proprio < 0:
        return None, f"custo menor que o da execução de origem {origem} (US$ {custo:.2f} contra US$ {anterior['custo']:.2f})"
    return proprio, None


def _chave_etapa(etapa: str) -> tuple:
    m = re.match(r"^(Fase|Onda) (\d+)$", etapa or "")
    return (0 if m.group(1) == "Fase" else 1, int(m.group(2)), "") if m else (2, 0, str(etapa))


def _chave_lote(par: tuple[str, str]) -> tuple:
    etapa, lote = par
    return (*_chave_etapa(etapa), int(lote) if str(lote).isdigit() else 10**9, str(lote))


def _lote_de(x: dict) -> tuple[str, str] | None:
    return (str(x["etapa"]), str(x["lote"])) if x.get("etapa") and x.get("lote") is not None else None


# ── A aba Ciclo ──────────────────────────────────────────────────────────────

ONDE = ("Kanban", "Chat · DET", "Chat · bilhete", "Claude Code · ponte", "Ponte", "Chat · repositório",
        "Chat · handoff")  # fmt: skip
PORTOES = ((1, "DET", 1), (2, "bilhete", 2), (3, "aprovado", 5))  # (n, nome, depois da fase n)
STATUS = ("DONE", "DONE_WITH_CONCERNS", "NEEDS_CONTEXT", "BLOCKED")
_RX_COLADO = re.compile(r"^\|\s*((?:Fase|Onda) \S+)\s*\|\s*([^|\s]+)\s*\|.*\(colado\)")


def colados(andamento: str | None) -> set[tuple[str, str]]:
    """Os lotes marcados "(colado)" na tabela de bilhetes do andamento.md."""
    return {(m.group(1), m.group(2)) for li in (andamento or "").splitlines() if (m := _RX_COLADO.match(li.strip()))}  # fmt: skip


def _linha_o(n: int, placares: int, cartoes: int | None) -> dict:
    """A linha O da fase n: tipo (medido, parcial ou "—") e de onde vem o número."""
    sem = ("—", "sem placar gravado")
    tipo, texto = {
        0: ("parcial", f"Backlog.md ({cartoes} cartões), placares") if cartoes is not None and placares
        else ("parcial", "placares (Backlog.md não encontrado)") if placares
        else ("parcial", f"Backlog.md ({cartoes} cartões)") if cartoes is not None else sem,
        1: ("—", "sem fonte numa cópia"),
        2: ("medido", "teto + histórico dos placares") if placares else sem,
        3: ("medido", "SDK, git, eventos") if placares else sem,
        4: ("medido", "placar + STATUS POR ITEM") if placares else sem,
        5: ("—", "sem fonte gravada"),
        6: ("parcial", "soma dos placares") if placares else sem,
    }[n]  # fmt: skip
    return {"codigo": f"O{n}", "tipo": tipo, "texto": texto}


def _hora(iso) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m %H:%M")
    except (TypeError, ValueError):
        return "?"


def ciclo(ponte: str | None, andamento: str | None, execs: list[dict], cartoes: int | None) -> dict:
    """A aba Ciclo: o lote mais recente (o do último bilhete do chat no ponte.md; sem bilhete, o da
    última execução), os 7 pontos, o "agora", os 3 portões, a linha O de cada fase, os lotes por etapa
    e o status dos itens por lote. Só com fonte; o que não tem regra fica sem marcador, com a razão."""
    todos = molde.bilhetes(ponte) if ponte is not None else []
    idas = [b for b in todos if b.ida and b.etapa_lote()]
    if idas:
        lote = tuple(idas[-1].etapa_lote()[:2])
    else:
        lote = next((lt for x in reversed(execs) if (lt := _lote_de(x))), None)
    chat = next((b for b in reversed(idas) if tuple(b.etapa_lote()[:2]) == lote), None)
    volta = cruzada.volta_do_lote(todos, chat) if chat else None
    ex = next((x for x in reversed(execs) if _lote_de(x) == lote), None)

    # os 7 pontos (as regras da aba Placar), com a execução do placar ou do estado.json
    if lote is None:
        fases = [_ponto(k, "none", "nenhum bilhete no ponte.md nem execução") for k in range(7)]
    else:
        p = {"execucao": {"etapa": lote[0], "lote": lote[1], "estado": ex and ex["estado"]},
             "lote": {"acima_do_teto": ex and ex["acima_do_teto"]}}  # fmt: skip
        fases = pontos(p, ponte)
        if ex is None:
            fases[3] = _ponto(3, "none", "sem execução da ponte para este lote")
        elif ex["parou"]:
            fases[3] = _ponto(3, "err", "PAROU: estado.json \"rodando\" e o processo não existe mais")
        elif ex["fonte"] == "estado.json":
            fases[3]["razao"] = fases[3]["razao"].replace("(placar)", "(estado.json da execução)")
    for f in fases:
        f["onde"] = ONDE[f["n"]]
        f["o"] = _linha_o(f["n"], sum(1 for x in execs if x["fonte"] == "placar"), cartoes)

    nome = f"{lote[0]} · Lote {lote[1]}" if lote else ""
    estado = ex and ex["estado"]
    if lote is None:
        agora = {"n": None, "razao": "nenhum bilhete no ponte.md nem execução"}
    elif ex and ex["parou"]:
        agora = {"n": None, "razao": f"a execução {ex['id']} parou (PAROU: processo morto com o estado rodando)"}
    elif estado == "rodando":
        agora = {"n": 3, "razao": f"a execução {ex['id']} de {nome} está rodando desde {_hora(ex['inicio'])} ({ex['fonte']})"}  # fmt: skip
    elif estado == "esperando resposta":
        agora = {"n": 4, "razao": f"a execução {ex['id']} de {nome} está esperando resposta (bilhete parcial)"}
    elif volta is not None:
        agora = {"n": 5, "razao": f"o bilhete de volta de {nome} existe (ponte.md, linha {volta.inicio}) e o ponte.md não tem bilhete do chat mais novo"}  # fmt: skip
    elif chat is not None and ex is None:
        agora = {"n": 2, "razao": f"o bilhete do chat de {nome} está no ponte.md (linha {chat.inicio}), sem execução"}  # fmt: skip
    else:
        agora = {"n": None, "razao": f"execução de {nome} {estado or 'sem estado'} e sem bilhete de volta: nenhuma regra do \"agora\" vale"}  # fmt: skip

    portoes = [
        {"n": n, "nome": nm, "depois": dep,
         "cor": "ok" if chat else "none",
         "razao": f"bilhete do chat de {nome} no ponte.md (linha {chat.inicio})" if chat else "sem bilhete do chat do lote no ponte.md"}  # fmt: skip
        for n, nm, dep in PORTOES[:2]
    ]  # fmt: skip
    portoes.append({"n": 3, "nome": "aprovado", "depois": 5, "cor": "warn",
                    "razao": "espera o aprovado do dono; sem fonte gravada do aprovado"})  # fmt: skip

    # lotes por etapa
    com_execucao = {lt for x in execs if (lt := _lote_de(x))}
    pela_ponte = {tuple(b.etapa_lote()[:2]) for b in idas} & com_execucao
    cola = colados(andamento)
    com_placar = {lt for x in execs if x["fonte"] == "placar" and (lt := _lote_de(x))}
    todos_lotes = pela_ponte | cola | com_placar
    lotes_por_etapa = [
        {"etapa": et, "lotes": sum(1 for x in todos_lotes if x[0] == et),
         "pela_ponte": sum(1 for x in pela_ponte if x[0] == et), "colados": sum(1 for x in cola if x[0] == et),
         "com_placar": sum(1 for x in com_placar if x[0] == et)}
        for et in sorted({x[0] for x in todos_lotes}, key=_chave_etapa)
    ]  # fmt: skip

    # status dos itens por lote (STATUS POR ITEM de cada bilhete de volta): todo lote com bilhete de
    # volta, na ordem do ponte.md; sem a seção (ou sem linha "| k/M | status |" nela), None nas contagens
    # e o motivo, nunca um número deduzido de outro texto. Lote sem bilhete de volta fica fora.
    status_por_lote = []
    for b in idas:
        v = cruzada.volta_do_lote(todos, b)
        if v is None:
            continue
        et, lt = b.etapa_lote()[:2]
        st = list(_status_da_volta(v).values())
        linha = {"etapa": et, "lote": lt, "linha": v.inicio}
        if st:
            linha.update({s: st.count(s) for s in STATUS})
            linha["outros"] = len(st) - sum(linha[s] for s in STATUS)
        else:
            sem = "sem a seção STATUS POR ITEM" if molde.trecho_da_secao(v, "STATUS POR ITEM") is None else (
                "com a seção STATUS POR ITEM sem nenhuma linha | k/M | status |")
            linha.update({s: None for s in STATUS}, outros=None,
                         motivo=f"bilhete de volta na linha {v.inicio} do ponte.md, {sem}: sem as contagens")  # fmt: skip
        status_por_lote.append(linha)
    return {
        "lote": {"etapa": lote[0], "lote": lote[1]} if lote else None,
        "execucao": ex and {k: ex[k] for k in ("id", "estado", "fonte", "parou")},
        "fases": fases,
        "agora": agora,
        "portoes": portoes,
        "lotes_por_etapa": lotes_por_etapa,
        "status_por_lote": status_por_lote,
        "fonte": "ponte.md (bilhetes), andamento.md (colados), placares e estado.json das execuções",
    }


# ── A aba Trilha ─────────────────────────────────────────────────────────────


def _data(iso) -> datetime | None:
    try:
        d = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo is not None else None  # sem fuso, a conta de horas não é segura


def _hh_mm(d: datetime, base: datetime) -> str:
    """'HH:MM', com '(dd/mm)' quando o dia não é o do início (o dia que vira)."""
    return d.strftime("%H:%M") + ("" if d.date() == base.date() else d.strftime(" (%d/%m)"))


def _nome_lote(x: dict) -> str:
    return f"{x.get('etapa') or '?'} · {x.get('lote') if x.get('lote') is not None else '?'}"


def trilha(execs: list[dict], ponte: str | None, agora: datetime) -> dict:
    """A aba Trilha: uma linha por execução (duração = fim − início, relógio da ponte), as durações
    medidas (execuções terminadas com fim), a projeção (só com 2 ou mais durações: mediana, mínimo e
    máximo), a execução rodando com o tempo decorrido e o fim previsto, e o intervalo entre lotes
    (medido, nunca projetado)."""
    linhas = []
    for x in sorted(execs, key=lambda e: ((d.timestamp() if (d := _data(e["inicio"])) else math.inf), e["id"])):
        ini, fim = _data(x["inicio"]), _data(x["fim"])
        dur = _segundos(x["inicio"], x["fim"]) if ini and fim else None
        linhas.append({
            "id": x["id"], "etapa": x["etapa"], "lote": x["lote"], "estado": x["estado"], "parou": x["parou"],
            "fonte": x["fonte"], "custo": x["custo"] if _numero(x["custo"]) else None,
            "turnos": x["turnos"] if _numero(x["turnos"]) else None,
            "inicio": x["inicio"], "fim": x["fim"], "dia": ini.strftime("%d/%m") if ini else None,
            "hora_inicio": ini.strftime("%H:%M") if ini else None,
            "hora_fim": _hh_mm(fim, ini) if ini and fim else None,
            "duracao_s": round(dur) if dur is not None else None,
            "continuacao": bool(x.get("continuacao")),
            "medida": x["estado"] == "terminado" and dur is not None and not x.get("continuacao"),
        })  # fmt: skip
    duracoes = [x["duracao_s"] for x in linhas if x["medida"]]
    n = len(duracoes)
    medidas = {"n": n, "mediana_s": None, "min_s": None, "max_s": None,
               "fonte": "execuções terminadas com início e fim (relógio da ponte)"}  # fmt: skip
    if n >= 2:
        medidas.update(mediana_s=round(statistics.median(duracoes)), min_s=min(duracoes), max_s=max(duracoes))

    rodando = next((x for x in reversed(linhas) if x["estado"] == "rodando"), None)
    em_curso = None
    if rodando:
        ini = _data(rodando["inicio"])
        decorrido = round((agora - ini).total_seconds()) if ini and not rodando["parou"] else None
        previsto = None
        if ini and n >= 2 and not rodando["parou"]:
            previsto = {k: _hh_mm(ini + timedelta(seconds=medidas[f"{k}_s"]), ini) for k in ("mediana", "min", "max")}
        em_curso = {"id": rodando["id"], "etapa": rodando["etapa"], "lote": rodando["lote"],
                    "hora_inicio": rodando["hora_inicio"], "parou": rodando["parou"],
                    "decorrido_s": decorrido, "fim_previsto": previsto}  # fmt: skip
    projecao = None
    if n >= 2:
        projecao = {"mediana_s": medidas["mediana_s"], "min_s": medidas["min_s"], "max_s": medidas["max_s"],
                    "horario": em_curso["fim_previsto"] if em_curso else None}  # fmt: skip

    # o próximo lote: o rodando; senão o do último bilhete do chat sem execução; senão nenhum
    idas = [b for b in (molde.bilhetes(ponte) if ponte is not None else []) if b.ida and b.etapa_lote()]
    ultimo = tuple(idas[-1].etapa_lote()[:2]) if idas else None
    if em_curso and not em_curso["parou"]:
        proximo = {"etapa": em_curso["etapa"], "lote": em_curso["lote"], "situacao": f"em execução desde {em_curso['hora_inicio']}"}  # fmt: skip
    elif ultimo and ultimo not in {_lote_de(x) for x in execs}:
        proximo = {"etapa": ultimo[0], "lote": ultimo[1], "situacao": "bilhete no ponte.md, ainda sem execução"}
    else:
        depois = f" (último: {_nome_lote(linhas[-1])})" if linhas else ""
        proximo = {"etapa": None, "lote": None, "situacao": f"ainda sem bilhete do próximo lote{depois}"}

    intervalos = []
    for a, b in zip(linhas, linhas[1:]):
        s = _segundos(a["fim"], b["inicio"])
        intervalos.append({"de": _nome_lote(a), "para": _nome_lote(b), "segundos": round(s) if s is not None else None})

    maior = max([*duracoes, *(x["duracao_s"] or 0 for x in linhas), (em_curso or {}).get("decorrido_s") or 0,
                 medidas["max_s"] or 0, 1])  # fmt: skip
    return {
        "execucoes": linhas,
        "medidas": medidas,
        "projecao": projecao,
        "em_curso": em_curso,
        "proximo": proximo,
        "intervalos": intervalos,
        "escala_s": max(300, math.ceil(maior * 1.2 / 300) * 300),
        "agora": agora.isoformat(timespec="seconds"),
        "fonte": "placares e estado.json das execuções; duração = fim − início (relógio da ponte)",
    }


# ── O observa (rotas) ────────────────────────────────────────────────────────


# ── Conferir instalação: o doctor por um botão ───────────────────────────────

LIMITE_DOCTOR_S = 90
NIVEIS_DOCTOR = {"✅": "ok", "⚠️": "atencao", "❌": "problema"}
_RX_RESUMO_DOCTOR = re.compile(r"^Resumo:\s*(\d+)\s*✅\s*·\s*(\d+)\s*⚠️\s*·\s*(\d+)\s*❌\s*$")
_RX_INICIO_COMANDO = re.compile(r"(?:^|(?<=[\s(:]))(?:winget|git|uv|npm|powershell|irm|Remove-Item|\[Environment\]::|\.\\[\w.-]+\.ps1)(?=[\s:]|$)")
_FIM_DO_COMANDO = (" e abra ", " ; depois", " e cole ", " ; abra ")


def comando_da_acao(acao: str) -> str | None:
    """A parte da ação que é um comando para colar no terminal (o botão Copiar), ou None. Começa num
    programa conhecido e vai até o fim da ação, até " e abra", " ; depois" ou " e cole", ou até o ")"
    que fecha o parêntese em que o comando está. Ação que começa por "funciona" diz que nada precisa ser
    rodado (o comando citado é só para máquina nova): sem Copiar."""
    if (acao or "").lstrip().lower().startswith("funciona"):
        return None
    m = _RX_INICIO_COMANDO.search(acao or "")
    if not m:
        return None
    resto = acao[m.start():]
    for fim in _FIM_DO_COMANDO:
        if fim in resto:
            resto = resto[: resto.index(fim)]
    nivel = 0
    for i, c in enumerate(resto):
        nivel += 1 if c == "(" else -1 if c == ")" else 0
        if nivel < 0:
            resto = resto[:i]
            break
    return resto.strip().rstrip(";").strip() or None


def ler_saida_do_doctor(texto: str) -> dict:
    """As linhas do doctor (nível, texto, ação e comando) e a contagem da linha "Resumo:". Sem ela, a
    saída é ilegível (ErroRota 502)."""
    linhas: list[dict] = []
    contagem = None
    for bruta in texto.replace("\r\n", "\n").split("\n"):
        linha = bruta.rstrip()
        achou = next((s for s in NIVEIS_DOCTOR if linha.startswith(s + " ")), None)
        if achou:
            linhas.append({"nivel": NIVEIS_DOCTOR[achou], "texto": linha[len(achou) + 1:].strip(), "acao": "", "comando": None})
        elif linha.lstrip().startswith("→ ") and linhas:
            acao = linha.lstrip()[2:].strip()
            linhas[-1]["acao"] = acao
            linhas[-1]["comando"] = comando_da_acao(acao)
        elif (m := _RX_RESUMO_DOCTOR.match(linha.strip())):
            contagem = {"certos": int(m.group(1)), "atencao": int(m.group(2)), "problema": int(m.group(3))}
    if contagem is None:
        fim = " | ".join(x.strip() for x in texto.strip().splitlines()[-3:] if x.strip())[:300]
        raise ErroRota(502, "a saída do doctor veio sem a linha \"Resumo:\" (ilegível)" + (f": {fim}" if fim else ": vazia"))
    return {"contagem": contagem, "linhas": linhas}


def _encerrar_arvore(proc: subprocess.Popen) -> None:
    """Encerra o processo e os filhos dele (o doctor chama o Python das conferências)."""
    try:
        import psutil

        pai = psutil.Process(proc.pid)
        for filho in pai.children(recursive=True):
            try:
                filho.kill()
            except psutil.Error:
                pass
    except Exception:  # noqa: BLE001 (sem psutil ou processo já fechado: fica o kill abaixo)
        pass
    try:
        proc.kill()
    except OSError:
        pass


def rodar_doctor(comando: list[str], pasta: Path, limite_s: float) -> dict:
    """Roda o doctor sem janela e devolve a resposta da rota (hora, duracao_s, contagem e linhas)."""
    inicio = time.monotonic()
    hora = datetime.now().astimezone().isoformat(timespec="seconds")
    sem_janela = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.Popen(comando, cwd=str(pasta), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, creationflags=sem_janela)  # fmt: skip
    except OSError as e:
        raise ErroRota(500, f"não deu para rodar o doctor ({type(e).__name__}: {e})") from e
    try:
        saida, _ = proc.communicate(timeout=limite_s)
    except subprocess.TimeoutExpired:
        _encerrar_arvore(proc)
        try:
            proc.communicate(timeout=10)
        except (subprocess.TimeoutExpired, OSError, ValueError):
            pass
        raise ErroRota(504, f"o doctor não respondeu em {limite_s:g} s e foi encerrado; rode no terminal, na pasta do auto-bridge: .\\doctor.ps1") from None
    lido = ler_saida_do_doctor(saida.decode("utf-8", "replace"))
    return {"hora": hora, "duracao_s": round(time.monotonic() - inicio, 1), "codigo": proc.returncode, **lido}


class Observa:
    """As rotas do servidor, sem rede: rota(caminho) → (tipo, corpo) ou ErroRota."""

    def __init__(self, notas: Path, pagina: bytes, vivo=processo_vivo, agora=None, projeto: str | None = None,
                 bridge_yaml: Path | None = None, quadro_pasta: Path | None = None,
                 raiz_projeto: Path | None = None):  # fmt: skip
        self.fontes = Fontes(notas)
        self.quadro_pasta = Path(quadro_pasta) if quadro_pasta else None  # kanban.pasta resolvida (aba Backlog)
        self.raiz_projeto = Path(raiz_projeto) if raiz_projeto else None
        self.bridge_yaml = Path(bridge_yaml) if bridge_yaml else None  # o da aba Configurações
        self.pagina = pagina
        self.vivo = vivo  # pid → processo vivo? (o da ponte; os testes trocam)
        self.agora = agora  # () → datetime com fuso (os testes trocam); None = relógio da máquina
        self.projeto = projeto
        self.iniciado_em = datetime.now().astimezone().isoformat(timespec="seconds")
        self.porta: int | None = None  # gravados pelo criar_servidor
        self.rede = False
        self._pagina_vista: float | None = None  # time.monotonic() do último /api/ao-vivo desta máquina
        self._doctor_em_curso = threading.Lock()  # uma conferência por vez
        self.limite_doctor_s = LIMITE_DOCTOR_S  # os testes trocam
        self.comando_doctor: list[str] | None = None  # None = o doctor.ps1 da pasta do bridge.yaml (os testes trocam)

    def pagina_vista(self, cliente: str) -> None:
        """Anota (só em memória) que a página pediu /api/ao-vivo, se o pedido veio desta máquina."""
        if cliente_deste_computador(cliente):
            self._pagina_vista = time.monotonic()

    def configuracoes(self, cliente: str) -> dict:
        """A aba Configurações: bridge.yaml (ajustes.ler), quem pode salvar, o lote rodando e os lotes."""
        if self.bridge_yaml is None:
            raise ErroRota(404, "este observa não tem bridge.yaml (aba Configurações indisponível)")
        try:
            dados = ajustes.ler(self.bridge_yaml)
        except ajustes.ErroAjuste as e:
            raise ErroRota(e.status, e.motivo) from e
        execs = execucoes(self.fontes, self.vivo)
        dados["pode_salvar"] = cliente_deste_computador(cliente)
        dados["lote_rodando"] = lote_rodando(execs, self.fontes)
        dados["lotes"] = custos_dos_lotes(execs)
        return dados

    def salvar(self, corpo: bytes) -> dict:
        """Grava o aviso e a parada (as portas de cliente, Origin, tipo e tamanho ficam no Pedido)."""
        if self.bridge_yaml is None:
            raise ErroRota(404, "este observa não tem bridge.yaml (aba Configurações indisponível)")
        try:
            return ajustes.gravar(self.bridge_yaml, ajustes.pedido_valido(corpo))
        except ajustes.ErroAjuste as e:
            raise ErroRota(e.status, e.motivo) from e

    def conferir_instalacao(self, corpo: bytes) -> dict:
        """POST /api/doctor (as portas de cliente, Origin, tipo e tamanho ficam no Pedido): corpo
        exatamente {}; roda o doctor deste auto-bridge; outra conferência em curso → 409."""
        try:
            dados = json.loads(corpo.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ErroRota(400, f"corpo não é JSON ({type(e).__name__})") from e
        if dados != {} or not isinstance(dados, dict):
            raise ErroRota(400, "o corpo precisa ser exatamente {}")
        comando = self.comando_doctor
        pasta = self.bridge_yaml.parent if self.bridge_yaml is not None else None
        if comando is None:
            doctor = pasta / "doctor.ps1" if pasta is not None else None
            if doctor is None or not doctor.is_file():
                raise ErroRota(404, "este observa não tem o doctor.ps1 ao lado do bridge.yaml (Conferir instalação indisponível)")
            comando = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(doctor)]
        if not self._doctor_em_curso.acquire(blocking=False):
            raise ErroRota(409, "outra conferência está em curso: espere ela terminar")
        try:
            return rodar_doctor(comando, pasta or Path.cwd(), self.limite_doctor_s)
        finally:
            self._doctor_em_curso.release()

    def saude(self) -> dict:
        """A identidade deste servidor, para o lançador conferir antes de parar o processo."""
        vista = None if self._pagina_vista is None else max(0, int(time.monotonic() - self._pagina_vista))
        return {"app": "observa", "projeto": self.projeto, "pid": os.getpid(), "iniciado_em": self.iniciado_em,
                "porta": self.porta, "rede": self.rede, "pagina_vista_ha_s": vista}  # fmt: skip

    def _id(self, bruto: str) -> str:
        if not _RX_ID.match(bruto):
            raise ErroRota(400, "id inválido: só letras, números, '-' e '_'")
        if not (self.fontes.placares / f"{bruto}.json").is_file():
            raise ErroRota(404, f"nenhum placar gravado com o id {bruto}")
        return bruto

    def _placar(self, id_: str) -> dict:
        try:
            return self.fontes.placar(id_)
        except ValueError as e:
            raise ErroRota(500, str(e)) from e

    def placares(self) -> list[dict]:
        """Os resumos dos placares, com o custo próprio e o motivo quando não há."""
        proprios = {x["id"]: x for x in execucoes(self.fontes, self.vivo)}
        lista = []
        for arq in self.fontes.arquivos_de_placar():
            try:
                r = resumo_do_placar(arq.stem, self.fontes.placar(arq.stem))
            except (OSError, ValueError) as e:
                lista.append({**resumo_do_placar(arq.stem, {}), "erro": str(e)})
                continue
            x = proprios.get(arq.stem, {})
            r["origem"] = x.get("origem")
            r["custo_proprio"] = x.get("custo_proprio")
            r["custo_proprio_motivo"] = x.get("custo_proprio_motivo", "execução sem custo gravado")
            lista.append(r)
        return lista

    def etapas(self, id_: str) -> dict:
        p = self._placar(id_)
        ex = _dict(p.get("execucao"))
        return {
            "id": id_,
            "etapa": ex.get("etapa"),
            "lote": ex.get("lote"),
            "etapas": pontos(p, self.fontes.ponte()),
            "historico": historico(id_, self.placares(), encadeadas(execucoes(self.fontes, self.vivo))),
        }

    def ciclo(self) -> dict:
        f = self.fontes
        return ciclo(f.ponte(), f.andamento(), execucoes(f, self.vivo), f.cartoes())

    def trilha(self) -> dict:
        agora = self.agora() if self.agora else datetime.now().astimezone()
        return trilha(execucoes(self.fontes, self.vivo), self.fontes.ponte(), agora)

    def ao_vivo(self, cliente: str = "") -> dict:
        """A aba Ao vivo: a execução mais recente (ordem do id) com estado.json legível, com o custo
        correndo, a parada e pode_parar (só deste computador)."""
        f = self.fontes
        agora = self.agora() if self.agora else datetime.now().astimezone()
        legiveis = [(i, e) for i, e in f.estados() if isinstance(e, dict)]
        id_, estado = legiveis[-1] if legiveis else (None, None)
        texto = f.eventos(id_) if id_ else None
        return ao_vivo.calcular(id_, estado, texto, f.andamento(), execucoes(f, self.vivo), agora, self.vivo,
                                custo=f.custo(id_) if id_ else None, pedidos=f.pedidos_de_parada(id_) if id_ else None,
                                deste_computador=cliente_deste_computador(cliente))  # fmt: skip

    def parar(self, corpo: bytes) -> dict:
        """O pedido de parada (as portas de cliente, Origin, tipo e tamanho ficam no Pedido): corpo
        exatamente {execucao, modo}; só a execução que está rodando (409 se não)."""
        try:
            dados = json.loads(corpo.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ErroRota(400, f"corpo não é JSON ({type(e).__name__})") from e
        if not isinstance(dados, dict) or set(dados) != {"execucao", "modo"}:
            raise ErroRota(400, 'o corpo precisa ser exatamente {"execucao": <id>, "modo": "item" ou "agora"}')
        execucao, modo = dados["execucao"], dados["modo"]
        if not isinstance(execucao, str) or not _RX_ID.match(execucao):
            raise ErroRota(400, "execucao inválida: só letras, números, '-' e '_'")
        if modo not in PEDIDOS_DE_PARADA:
            raise ErroRota(400, 'modo precisa ser "item" ou "agora"')
        rodando = [x for x in execucoes(self.fontes, self.vivo) if x.get("estado") == "rodando" and not x.get("parou")]
        atual = rodando[-1]["id"] if rodando else None
        if execucao != atual:
            raise ErroRota(409, f"a execução {execucao} não está rodando" + (f" (a que roda é {atual})" if atual else " (nenhuma roda agora)"))
        pedir = ponte.pedir_parada_no_item if modo == "item" else ponte.pedir_parada_agora
        try:
            return pedir(execucao, base=self.fontes.execucoes)
        except ponte.ErroPonte as e:  # terminou entre a conferência e o pedido
            raise ErroRota(409, str(e)) from e

    def backlog(self) -> dict:
        """A aba Backlog: o quadro do Backlog.md com os bilhetes, o custo e os testes de cada card."""
        execs = execucoes(self.fontes, self.vivo)
        proprios = {x["id"]: (x.get("custo_proprio"), x.get("custo_proprio_motivo")) for x in execs}
        placares = []
        for arq in self.fontes.arquivos_de_placar():
            try:
                placares.append((arq.stem, self.fontes.placar(arq.stem)))
            except (OSError, ValueError):
                continue
        return quadro.backlog(self.projeto, self.quadro_pasta, self.raiz_projeto, self.fontes.ponte(), placares, proprios)

    def rota(self, caminho: str, cliente: str = "") -> tuple[str, bytes]:
        if caminho == "/api/backlog":
            return _json(self.backlog())
        if caminho == "/api/configuracoes":
            return _json(self.configuracoes(cliente))
        if caminho == "/":
            return "text/html; charset=utf-8", self.pagina
        if caminho == "/api/placares":
            return _json(self.placares())
        if caminho == "/api/ciclo":
            return _json(self.ciclo())
        if caminho == "/api/trilha":
            return _json(self.trilha())
        if caminho == "/api/ao-vivo":
            return _json(self.ao_vivo(cliente))
        if caminho in (ROTA_PARAR, ROTA_DOCTOR):
            raise ErroRota(405, "método GET não permitido: só POST")
        if caminho == "/api/saude":
            return _json(self.saude())
        for prefixo, acao in (("/api/placar/", None), ("/api/etapas/", self.etapas)):
            if caminho.startswith(prefixo):
                id_ = self._id(caminho[len(prefixo):])
                return _json(self._placar(id_) if acao is None else acao(id_))
        raise ErroRota(404, f"rota inexistente: {caminho}")


def lote_rodando(execs: list[dict], fontes: Fontes) -> dict | None:
    """A execução rodando (processo vivo): id, etapa, lote e os limites lidos quando ela começou
    (limites_lote do estado.json: aviso e parada; limites_conhecidos false em execução sem o campo).
    A aba diz que a mudança vale para o próximo."""
    rodando = [x for x in execs if x.get("estado") == "rodando" and not x.get("parou")]
    if not rodando:
        return None
    x = rodando[-1]
    lim = x.get("limites") if isinstance(x.get("limites"), dict) else None
    return {"id": x["id"], "etapa": x.get("etapa"), "lote": x.get("lote"), "limites_conhecidos": lim is not None,
            "aviso": _valor(lim, "teto_lote_usd"), "parada": _valor(lim, "parada_lote_usd")}  # fmt: skip


def _valor(limites: dict | None, campo: str) -> float | int | None:
    """O número do campo, ou None (sem limites, sem o campo ou valor que não é número)."""
    v = (limites or {}).get(campo)
    return v if _numero(v) else None


def custos_dos_lotes(execs: list[dict]) -> list[dict]:
    """Uma linha por lote (etapa e lote) com custo gravado, na ordem da primeira execução. O custo do
    lote é a soma dos custos próprios das execuções dele; um lote com execução de custo gravado
    mas sem custo próprio (origem sem custo, resultado negativo) fica fora do gráfico."""
    lotes: dict[tuple[str, str], dict] = {}
    for x in execs:
        chave = _lote_de(x)
        if chave is None or not _numero(x.get("custo")):
            continue
        nome = f"{re.sub(r'[^0-9]', '', chave[0]) or chave[0]}.{chave[1]}"
        linha = lotes.setdefault(chave, {"etapa": chave[0], "lote": chave[1], "nome": nome, "custo": 0.0,
                                         "execucoes": 0, "sem_proprio": False})  # fmt: skip
        proprio = x.get("custo_proprio", x["custo"])
        if _numero(proprio):
            linha["custo"] += proprio
        else:
            linha["sem_proprio"] = True
        linha["execucoes"] += 1
    return [{k: v for k, v in {**v, "custo": round(v["custo"], 2)}.items() if k != "sem_proprio"}
            for v in lotes.values() if not v["sem_proprio"]]  # fmt: skip


def _json(dados) -> tuple[str, bytes]:
    return "application/json; charset=utf-8", json.dumps(dados, ensure_ascii=False).encode("utf-8")


# ── Guarda de Host e de cliente ──────────────────────────────────────────────


def ip_da_rota_padrao() -> str | None:
    """O IPv4 local da rota padrão (socket UDP sem enviar nada); sem rede, None."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # TEST-NET-1: só escolhe a rota, nenhum pacote sai
            return s.getsockname()[0]
    except OSError:
        return None


def nome_da_maquina() -> str:
    return socket.gethostname()


def ipv4_da_maquina() -> set[str]:
    """Os IPv4 da máquina agora (pelo nome e pela rota padrão); mudam com a rede."""
    ips: set[str] = set()
    try:
        ips.update(socket.gethostbyname_ex(nome_da_maquina())[2])
    except OSError:
        pass
    if (rota := ip_da_rota_padrao()) is not None:
        ips.add(rota)
    return {ip for ip in ips if ip and not ip.startswith("127.")}


def hosts_aceitos(rede: bool) -> set[str]:
    """Nomes aceitos no Host (sem a porta, em minúsculas). Sem --rede, só 127.0.0.1 e localhost."""
    nomes = {"127.0.0.1", "localhost"}
    if rede:
        nomes.add(nome_da_maquina().lower())
        nomes.update(ipv4_da_maquina())
    return nomes


def cliente_deste_computador(cliente: str) -> bool:
    """O pedido veio desta máquina: loopback ou um IPv4 da própria máquina."""
    try:
        ip = ipaddress.ip_address(cliente)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return isinstance(ip, ipaddress.IPv4Address) and (ip.is_loopback or str(ip) in ipv4_da_maquina())


def cliente_de_rede_privada(cliente: str) -> bool:
    try:
        ip = ipaddress.ip_address(cliente)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return isinstance(ip, ipaddress.IPv4Address) and any(ip in r for r in REDES_PRIVADAS)


def recusa(hosts: list[str], cliente: str, porta: int, aceitos: set[str]) -> tuple[int, str] | None:
    """(status, motivo) se o pedido deve ser recusado; None se passa. `hosts`: todos os cabeçalhos Host."""
    if not cliente_de_rede_privada(cliente):
        return 403, f"cliente {cliente} fora de rede privada: recusado"
    if len(hosts) != 1:
        return 400, "cabeçalho Host ausente ou repetido: recusado"
    nome, sep, p = hosts[0].strip().lower().rpartition(":")
    if not sep or not p.isdigit() or int(p) != porta:
        return 421, f"Host {hosts[0][:80]!r} sem a porta {porta}: recusado"
    if nome not in aceitos:
        return 421, f"Host {hosts[0][:80]!r} desconhecido: recusado (DNS rebinding)"
    return None


# ── Servidor ─────────────────────────────────────────────────────────────────

CABECALHOS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    # A página não carrega nada de fora: só o próprio servidor. worker-src data:: o relógio do olho da aba (um worker escrito na própria página).
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
        "connect-src 'self'; img-src 'self' data:; worker-src data:; base-uri 'none'; form-action 'none'"
    ),
}


ROTA_GRAVA = "/api/configuracoes"  # POST: os limites de custo do bridge.yaml
ROTA_PARAR = "/api/parar"  # POST: o pedido de parada do operador
ROTA_DOCTOR = "/api/doctor"  # POST: Conferir instalação, o doctor por um botão


class Pedido(BaseHTTPRequestHandler):
    server_version = "observa"
    sys_version = ""

    def _enviar(self, status: int, tipo: str, corpo: bytes, extra: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        for k, v in {**CABECALHOS, **(extra or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def log_request(self, code="-", size="-") -> None:
        """Registro dos pedidos (saída de erro; o start.ps1 a manda para o .observa.log). GET atendido
        com sucesso numa rota /api/ não entra: a página pede /api/ao-vivo a
        cada 2 s. Erros, recusas, a página e toda gravação (com campo, de e para) seguem no log."""
        try:
            status = int(code)
        except (TypeError, ValueError):
            status = 0
        if self.command == "GET" and 200 <= status < 300 and urlsplit(self.path).path.startswith("/api/"):
            return
        super().log_request(code, size)

    def _guarda(self) -> bool:
        """Confere Host e cliente a cada pedido (todas as rotas, 404 e 405); recusado → responde e False."""
        r = recusa(self.headers.get_all("Host") or [], self.client_address[0], self.server.server_port,
                   hosts_aceitos(self.server.rede))  # fmt: skip
        if r is None:
            return True
        self.close_connection = True
        self._descartar_corpo()
        self._enviar(r[0], *_json({"erro": r[1]}))
        return False

    def do_GET(self) -> None:  # noqa: N802 (nome do http.server)
        if not self._guarda():
            return
        caminho = urlsplit(self.path).path
        try:
            tipo, corpo = self.server.observa.rota(caminho, self.client_address[0])
        except ErroRota as e:
            self._enviar(e.status, *_json({"erro": e.motivo}), {"Allow": "POST"} if e.status == 405 else None)
            return
        except Exception as e:  # noqa: BLE001 (erro visível na resposta, nunca o servidor no chão)
            self._enviar(500, *_json({"erro": f"{type(e).__name__}: {e}"}))
            return
        if caminho == "/api/ao-vivo":
            self.server.observa.pagina_vista(self.client_address[0])
        self._enviar(200, tipo, corpo)

    def _nao_permitido(self) -> None:
        if not self._guarda():
            return
        self.close_connection = True
        self._descartar_corpo()
        if urlsplit(self.path).path == ROTA_GRAVA:
            self._enviar(405, *_json({"erro": f"método {self.command} não permitido: só GET e POST"}), {"Allow": "GET, POST"})  # fmt: skip
            return
        if urlsplit(self.path).path == ROTA_DOCTOR:
            self.log_message("conferência recusada: 405 método %s", self.command)
            self._enviar(405, *_json({"erro": f"método {self.command} não permitido: só POST"}), {"Allow": "POST"})  # fmt: skip
            return
        if urlsplit(self.path).path == ROTA_PARAR:
            self.log_message("parada recusada: 405 método %s", self.command)
            self._enviar(405, *_json({"erro": f"método {self.command} não permitido: só POST"}), {"Allow": "POST"})  # fmt: skip
            return
        self._enviar(405, *_json({"erro": f"método {self.command} não permitido: só GET"}), {"Allow": "GET"})  # fmt: skip

    def _recusa_da_gravacao(self) -> tuple[int, str] | None:
        """As portas da gravação, na ordem. Passou em todas → None."""
        if not cliente_deste_computador(self.client_address[0]):
            return 403, "só o computador onde o observa roda pode salvar"
        origem = self.headers.get_all("Origin") or []
        host = (self.headers.get("Host") or "").lower()
        if len(origem) != 1 or origem[0].strip().lower() != f"http://{host}":
            return 403, "Origin ausente ou diferente do endereço desta página: recusado"
        tipo = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if tipo != "application/json":
            return 415, "tipo do corpo precisa ser application/json"
        tamanho = self.headers.get("Content-Length")
        if tamanho is None or not tamanho.strip().isdigit():
            return 413, "corpo sem tamanho (Content-Length): recusado"
        if int(tamanho) > ajustes.CORPO_MAXIMO:
            return 413, f"corpo acima de {ajustes.CORPO_MAXIMO // 1024} KB: recusado"
        return None

    def _descartar_corpo(self, limite: int = 65536) -> None:
        """Lê e joga fora o corpo recusado de tamanho conhecido (até `limite`): fechar sem ler faz o
        Windows anular a conexão, e o navegador veria erro de rede em vez do motivo."""
        tamanho = (self.headers.get("Content-Length") or "").strip()
        if not tamanho.isdigit() or int(tamanho) > limite:
            return
        try:
            self.connection.settimeout(5)
            self.rfile.read(int(tamanho))
        except OSError:
            pass

    def do_POST(self) -> None:  # noqa: N802 (nome do http.server)
        caminho = urlsplit(self.path).path
        if caminho == ROTA_PARAR:
            self._pedido_de_parada()
            return
        if caminho == ROTA_DOCTOR:
            self._conferencia()
            return
        if caminho != ROTA_GRAVA:
            self._nao_permitido()
            return
        if not self._guarda():
            return
        r = self._recusa_da_gravacao()
        if r is not None:
            self.close_connection = True
            self._descartar_corpo()
            self.log_message("gravação recusada: %s %s", r[0], r[1])
            self._enviar(r[0], *_json({"erro": r[1]}))
            return
        corpo = self.rfile.read(int(self.headers["Content-Length"]))
        try:
            feito = self.server.observa.salvar(corpo)
        except ErroRota as e:
            self.log_message("gravação recusada: %s %s", e.status, e.motivo)
            self._enviar(e.status, *_json({"erro": e.motivo}))
            return
        except Exception as e:  # noqa: BLE001 (erro visível, servidor de pé)
            self.log_message("gravação com erro: %s: %s", type(e).__name__, e)
            self._enviar(500, *_json({"erro": f"{type(e).__name__}: {e}"}))
            return
        for nome, campo in ajustes.CAMPOS.items():
            self.log_message("gravado custo.%s: de %s para %s", campo, json.dumps(feito["de"][nome]), json.dumps(feito["para"][nome]))
        self._enviar(200, *_json(feito))

    def _pedido_de_parada(self) -> None:
        """POST /api/parar: as mesmas portas da gravação, o corpo exato e a execução rodando. Todo
        pedido, aceito ou recusado, vai para o log."""
        if not self._guarda():
            self.log_message("parada recusada: guarda de Host e cliente")
            return
        r = self._recusa_da_gravacao()
        if r is not None:
            self.close_connection = True
            self._descartar_corpo()
            self.log_message("parada recusada: %s %s", r[0], r[1])
            self._enviar(r[0], *_json({"erro": r[1]}))
            return
        corpo = self.rfile.read(int(self.headers["Content-Length"]))
        try:
            feito = self.server.observa.parar(corpo)
        except ErroRota as e:
            self.log_message("parada recusada: %s %s", e.status, e.motivo)
            self._enviar(e.status, *_json({"erro": e.motivo}))
            return
        except Exception as e:  # noqa: BLE001 (erro visível, servidor de pé)
            self.log_message("parada com erro: %s: %s", type(e).__name__, e)
            self._enviar(500, *_json({"erro": f"{type(e).__name__}: {e}"}))
            return
        self.log_message("parada pedida: execução %s, modo %s%s", feito["id"], feito["modo"], " (repetido)" if feito.get("repetido") else "")
        self._enviar(200, *_json(feito))

    def _conferencia(self) -> None:
        """POST /api/doctor: as mesmas portas da gravação, o corpo {} e uma conferência por vez."""
        if not self._guarda():
            self.log_message("conferência recusada: guarda de Host e cliente")
            return
        r = self._recusa_da_gravacao()
        if r is not None:
            self.close_connection = True
            self._descartar_corpo()
            self.log_message("conferência recusada: %s %s", r[0], r[1])
            self._enviar(r[0], *_json({"erro": r[1]}))
            return
        corpo = self.rfile.read(int(self.headers["Content-Length"]))
        try:
            feito = self.server.observa.conferir_instalacao(corpo)
        except ErroRota as e:
            self.log_message("conferência recusada: %s %s", e.status, e.motivo)
            self._enviar(e.status, *_json({"erro": e.motivo}))
            return
        except Exception as e:  # noqa: BLE001 (erro visível, servidor de pé)
            self.log_message("conferência com erro: %s: %s", type(e).__name__, e)
            self._enviar(500, *_json({"erro": f"{type(e).__name__}: {e}"}))
            return
        c = feito["contagem"]
        self.log_message("conferência da instalação: %s ✅ · %s ⚠️ · %s ❌ em %s s", c["certos"], c["atencao"], c["problema"], feito["duracao_s"])
        self._enviar(200, *_json(feito))

    def __getattr__(self, nome: str):
        # Qualquer método além do GET (POST, PUT, HEAD, OPTIONS, inventado...) → 405.
        if nome.startswith("do_"):
            return self._nao_permitido
        raise AttributeError(nome)


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = False  # nunca dividir a porta com outro programa
    daemon_threads = True

    def __init__(self, endereco, observa: Observa, rede: bool = False):
        self.observa = observa
        self.rede = rede
        super().__init__(endereco, Pedido)

    def server_bind(self) -> None:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):  # Windows: ninguém mais na mesma porta
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        self.socket.bind(self.server_address)
        self.server_address = self.socket.getsockname()
        self.server_name, self.server_port = HOST, self.server_address[1]  # sem getfqdn (lento)


def dono_da_porta(porta: int) -> str | None:
    """'nome (pid N)' do processo que ouve na porta (netstat e tasklist do Windows); sem achar, None."""
    try:
        r = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True,
                           errors="replace", timeout=TIMEOUT_PROCESSO_S, check=False)  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return None
    pid = None
    for linha in r.stdout.splitlines():
        partes = linha.split()
        # Proto, endereço local, endereço externo, estado, PID; ouvindo = externo 0.0.0.0:0 ou [::]:0
        if len(partes) >= 5 and partes[1].endswith(f":{porta}") and partes[2] in ("0.0.0.0:0", "[::]:0"):  # fmt: skip
            pid = partes[-1]
            break
    if pid is None or not pid.isdigit():
        return None
    try:
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True,
                           text=True, errors="replace", timeout=TIMEOUT_PROCESSO_S, check=False)  # fmt: skip
        linhas = list(csv.reader(r.stdout.splitlines()))
        nome = linhas[0][0] if linhas and linhas[0] and len(linhas[0]) > 1 else None
    except (OSError, subprocess.SubprocessError, csv.Error):
        nome = None
    return f"{nome} (pid {pid})" if nome else f"pid {pid}"


def criar_servidor(observa: Observa, porta: int, rede: bool = False, host: str | None = None) -> Servidor:
    """O servidor em 127.0.0.1:porta (com rede, 0.0.0.0:porta; `host` troca a escuta só nos testes, que
    não abrem 0.0.0.0). Porta ocupada → ErroObserva com o processo dono."""
    try:
        srv = Servidor((host or (HOST_REDE if rede else HOST), porta), observa, rede)
        observa.porta, observa.rede = srv.server_port, rede
        return srv
    except OSError as e:
        dono = dono_da_porta(porta)
        quem = f"ocupada por {dono}" if dono else f"recusada ({type(e).__name__}: {e})"
        raise ErroObserva(
            f"porta {porta} {quem}. O observa não tenta outra porta: encerre o processo ou troque "
            "execucao.porta_observa no bridge.yaml."
        ) from e


def porta_do_bridge_yaml(cfg: configuracao.Configuracao) -> int:
    try:
        dados = yaml.safe_load(cfg.arquivo.read_text(encoding="utf-8")) or {}
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as e:
        raise ErroObserva(f"{cfg.arquivo} ilegível: {e}") from e
    porta = _dict(_dict(dados).get("execucao")).get("porta_observa")
    if not isinstance(porta, int) or isinstance(porta, bool) or not 0 < porta < 65536:
        raise ErroObserva(
            f"execucao.porta_observa do {cfg.arquivo} é {porta!r}: ponha a porta do observa deste "
            "projeto (ex.: 8701) ou use --porta"
        )
    return porta


def montar(bridge_yaml: Path | None = None) -> tuple[Observa, configuracao.Configuracao]:
    """O observa do projeto do bridge.yaml, com a página carregada (uma vez, ao subir)."""
    cfg = configuracao.carregar(bridge_yaml)
    pagina = PAGINA.read_text(encoding="utf-8").replace(MARCA_PROJETO, html.escape(cfg.nome_projeto))
    return Observa(cfg.notas, pagina.encode("utf-8"), projeto=cfg.nome_projeto, bridge_yaml=cfg.arquivo,
                   quadro_pasta=cfg.kanban_pasta, raiz_projeto=cfg.raiz_projeto), cfg  # fmt: skip


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    p = argparse.ArgumentParser(prog="observa.py", description="O observa: web local (grava só o aviso de custo do bridge.yaml, pela aba Configurações).")
    p.add_argument("--bridge-yaml", help="bridge.yaml (padrão: o da raiz do auto-bridge)")
    p.add_argument("--porta", type=int, help="porta (padrão: execucao.porta_observa do bridge.yaml)")
    p.add_argument("--rede", action="store_true", help="ouve em 0.0.0.0 para a rede local (sem chave; de outro aparelho, só leitura)")
    args = p.parse_args(argv)
    try:
        observa, cfg = montar(Path(args.bridge_yaml) if args.bridge_yaml else None)
        porta = args.porta if args.porta is not None else porta_do_bridge_yaml(cfg)
        servidor = criar_servidor(observa, porta, rede=args.rede)
    except (configuracao.ErroConfiguracao, ErroObserva, OSError) as e:
        print(f"ERRO  {e}", flush=True)
        return 1
    print(f"observa · {cfg.nome_projeto} · grava só os limites de custo, pela aba Configurações, neste computador", flush=True)
    print(f"http://{HOST}:{servidor.server_port}/   (Ctrl+C para parar)", flush=True)
    if args.rede:
        ip = ip_da_rota_padrao()
        print(f"rede local (sem chave; quem estiver na mesma rede vê a tela):", flush=True)
        print(f"  neste computador: http://{HOST}:{servidor.server_port}/", flush=True)
        print(f"  pelo nome:        http://{nome_da_maquina()}:{servidor.server_port}/", flush=True)
        print(f"  pelo IP:          " + (f"http://{ip}:{servidor.server_port}/" if ip else "sem rota padrão agora"), flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    print("observa parado", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
