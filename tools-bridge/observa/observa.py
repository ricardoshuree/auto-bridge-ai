r"""
tools-bridge/observa/observa.py — o observa: web local. Só lê, salvo em dois
pontos, só de quem abre a página neste computador: a aba Configurações grava o custo, os ajudantes e a rede no
bridge.yaml; o pedido de parada (POST /api/parar) grava o pedido na pasta da execução que está rodando.

Servidor da biblioteca padrão (http.server) que ouve só em 127.0.0.1, na execucao.porta_observa do
bridge.yaml (ou na --porta). Porta ocupada: erro visível com o processo dono, sem tentar outra porta.

Rede: com --rede, ouve em 0.0.0.0 e imprime os endereços (neste computador,
pelo nome da máquina e pelo IP da rota padrão). Sem chave, senha nem token (decisão do dono); o firewall
do Windows, pelo firewall.ps1 (bloco Acesso pela rede): pede a liberação ao salvar a rede ligada; ao salvar a rede,
ligada ou desligada, o observa reinicia sozinho (start.ps1 restart, pelo caminho da aba Upgrade). Guarda em toda resposta (página, rotas, 404 e 405), nos dois modos, conferida a
cada pedido (nome e IPs mudam com a rede):
  - cabeçalho Host: um só, no formato <nome>:<porta da escuta>; aceita 127.0.0.1 e localhost e, só com
    --rede, o nome e os IPv4 da máquina. Ausente ou repetido → 400; desconhecido → 421 (DNS rebinding);
  - cliente: só de rede privada (127.0.0.0/8, 10/8, 172.16/12, 192.168/16, 169.254/16); fora → 403.

Rotas (GET; POST só em /api/configuracoes, /api/parar, /api/doctor e /api/atualizacao; qualquer outro método, ou
POST em outra rota → 405):
  /                    a página (observa.html, carregada uma vez ao subir);
  /api/placares        a lista dos placares gravados: id, etapa, lote, início, fim, estado, custo,
                       turnos, duration_ms, origem e custo_proprio (com custo_proprio_motivo quando é
                       null), na ordem do id, que é a ordem das execuções. Custo próprio:
                       numa continuação, o custo dela menos o da execução que ela continua (o SDK grava o
                       acumulado da sessão); na execução vazia (zero turnos, custo 0 no SDK), o número
                       do contador, e a seguinte desconta o 0 do SDK dela; calculado na leitura, nenhum
                       placar é regravado;
  /api/placar/<id>     o placar gravado, como está no arquivo;
  /api/etapas/<id>     os pontos das 7 etapas do lote daquele placar, o histórico do O2, det (O1: a versão
                       da linha DET do bilhete do chat do lote, ou null com o motivo) e revisao (O5: o
                       resultado da revisão da execução mais recente do lote, ou o motivo de não valer);
  /api/ciclo           a aba Ciclo: o lote mais recente com os 7 pontos, o "agora", os 3 portões e a
                       linha O de cada fase; lotes por etapa e status dos itens por lote; bilhete: o resumo
                       do bilhete do chat do lote mostrado (etapa, lote, cards, assunto e o título de cada
                       item, sem o "requisito" e o "card"; sem o bilhete, vazio, com o motivo);
  /api/bilhete         só leitura, pedida só no clique no passo 2: o texto inteiro do bilhete do chat do
                       lote mostrado (o mesmo lote da função ciclo()), do cabeçalho até FIM DO BILHETE, como
                       está no ponte.md (fora do molde: até o próximo bilhete ou o fim do arquivo), com etapa,
                       lote, linha e completo. Não aceita caminho, lote nem número: consulta → 400. ponte.md
                       ausente ou sem o bilhete → 404; ilegível agora → 503; sempre com o motivo;
  /api/trilha         a aba Trilha: uma linha por execução, as durações medidas, a projeção, a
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
                       pedida, recado entregue ou parado) e pode_parar (rodando e pedido deste computador);
                       onde: o bloco "Onde estamos", com a mesma função ciclo() da aba Ciclo e os textos do
                       ao_vivo.bloco_onde (ponte.md relido só quando a data ou o tamanho mudam; ilegível
                       agora → o bloco sem as etapas, com o motivo, e a rota segue respondendo); dentro
                       dele, bilhete: o mesmo resumo da rota /api/ciclo (o texto inteiro, só na /api/bilhete).
  /api/terminal        a aba Terminal (cálculo em terminal.py), só leitura: da execução mais recente (a mesma da
                       aba Ao vivo), as linhas de um agente (consulta agente=desenvolvedor ou revisor) na
                       ordem: o pedido, as falas, as ações com o resumo do resultado, os avisos e o fim.
                       Só o que ainda não foi lido: desde=<bytes já lidos> com execucao=<id> (outra execução,
                       ou o arquivo menor que a posição: do começo, recomeco true); posicao diz até onde leu
                       (só linhas completas: a que está pela metade fica para o pedido seguinte); mais true
                       quando o lote é longo e falta ler. Consulta com outro campo ou valor inválido → 400.
  /api/configuracoes   GET: a aba Configurações (leitura e gravação em ajustes.py): o aviso
                       e a parada automática do bridge.yaml, os campos só de consulta, o sha256 do
                       arquivo, pode_salvar (cliente deste computador), o lote rodando (com os limites
                       do começo dele) e o custo de cada lote medido. bridge.yaml inválido → 500 com o motivo.
                       Também os ajudantes (tester, revisor, fila e autonomia: o valor de cada um, o erro do
                       bloco, o motivo de o tester não ligar e o comando dele) e o acesso pela rede guardado
                       (execucao.rede_observa), em ajustes.py.
                       POST: corpo exatamente {"sha256", "aviso", "parada"}; grava só as duas linhas no
                       bridge.yaml, inserindo a que faltar na seção custo (backup em x_backup\observa\; a
                       do freio aposentado, se houver, fica). Ou {"sha256", "tester", "revisor", "fila",
                       "autonomia"} (os quatro true ou false), ou {"sha256", "rede"}: grava só as linhas que
                       mudam, pelo mesmo caminho (ajustes.py); nada muda → nada gravado. Depois da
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
                       sem janela, com limite de 150 s; outra conferência em curso → 409. Responde hora,
                       duracao_s, contagem (certos, atencao, problema) e linhas (nivel ok, atencao ou problema,
                       texto, acao e comando: a parte da ação que é comando, para o botão Copiar; null se não
                       há). Sem resposta no limite → 504 (o doctor e os processos filhos dele são encerrados);
                       saída sem a linha "Resumo:" → 502; sem o doctor.ps1 → 404. Não grava nada; o doctor só
                       lê, e a consulta dele ao /api/saude deste observa é atendida por outra thread. GET → 405.
  /api/atualizacao     GET e POST: a aba Upgrade (atualizacao.py). Só numa cópia instalada num projeto (projeto.pasta
                       ".."); na oficina e no modelo, copia false e o motivo, e nenhuma consulta sai. GET: a versão
                       instalada, a consulta (a versão publicada no GitHub público, no máximo uma vez por dia, em
                       outra thread: a rota nunca espera a internet), o estado (nova, em_dia, publicada_menor,
                       desligada ou sem_conferir), ha_nova, pode_mexer e iniciado_em. POST, com as mesmas portas do
                       POST de /api/configuracoes, corpo exatamente {"acao": "conferir"} (consulta na hora, com um
                       minuto de intervalo mínimo → 429) ou {"acao": "consulta", "ligada": true|false} ("Conferir
                       sozinho"); um pedido por vez → 409. Grava só em x_backup\observa\ do auto-bridge.
id fora de letras, números, '-' e '_' → 400; id sem placar → 404; outro caminho → 404.

Pontos das etapas (cores: ok verde feito; run azul em curso; warn âmbar feito com ressalva ou acima
do teto; err vermelho erro ou parado; none cinza sem dado), só com fonte:
  0 a 2  ok quando o ponte.md tem o bilhete do chat daquele lote (Fase/Onda e Lote iguais);
  3      Executar, pelo estado do placar: terminado ok (warn se acima do teto), rodando run,
         esperando resposta warn, erro ou parado err;
  4      Bilhete de volta: ok quando existe a volta do lote; warn se algum item de 1 a M não está
         DONE em STATUS POR ITEM (M = itens do bilhete do chat);
  5      Revisar, pelo resultado da revisão do chat (bridge-notes\revisoes\<id>.json): sem correção
         obrigatória ok, com correção warn; sem revisão que valha none, com o motivo;
  6      Fechar a onda: none (sem fonte gravada).
O leitor de bilhetes é o das checagens (molde.py e cruzada.py).

Histórico do O2 ("lotes anteriores"): quantos placares gravados vêm antes do mostrado (ordem do id)
e, com 2 ou mais, a mediana e o maior da duração (fim − início da execução, relógio da ponte) e do
custo equivalente; placar sem fim ou sem custo fica de fora daquela conta. Menos de 2: null ("—").
Nada de previsão de horário (é da aba Trilha).

"agora" das abas Ciclo e Ao vivo (uma função só, ciclo()), só com fonte: execução do lote rodando → 3;
esperando resposta → 4; bilhete de volta do lote existe (e é o último lote do chat) → 5, ou 6 com o
aprovado; bilhete do chat sem execução → 2; fora disso (e com PAROU), sem marcador, com a razão. Portões
1 e 2 verdes com o bilhete do chat do lote. O aprovado tem fonte: bilhete de volta, nada rodando nem
esperando e todos os cards da linha Card do bilhete do chat na coluna de kanban.etapas.entregue (lidos
só os cards citados, no quadro de kanban.pasta, pelo quadro.py) → Portão 3 verde, ponto 5 verde e "agora"
6. Na etapa 5, o resultado da revisão do chat (bridge-notes\revisoes\<id>.json da execução mais recente do
lote; função revisao) separa três momentos: em revisão (sem revisão que valha: ausente ou com defeito), revisado
sem correção obrigatória (a vez é do dono: Portão 3 âmbar, ponto 5 âmbar) e com correção obrigatória (ponto 5
vermelho). Fora do revisado e do aprovado, o Portão 3 fica cinza, com o que falta na razão.

Trilha: duração = fim − início (relógio da ponte); entram nas durações medidas só as execuções
terminadas com início e fim. Projeção só com 2 ou mais durações (mediana, mínimo e máximo): com uma
execução rodando, o fim previsto em horário (início + mediana, faixa início + mínimo a início +
máximo); sem execução rodando, só a duração do próximo lote, sem horário. PAROU não é projetado. O
intervalo entre lotes (fim de um → início do seguinte) é medido e nunca projetado.

Execuções: o placar gravado ou, sem placar (ou com o estado.json dizendo "rodando"), o estado.json
da pasta da execução. "rodando" com o processo morto é PAROU, como a ponte mostra; o observa não
regrava o estado.json (a ponte regrava; o observa só lê).

Fora do POST /api/configuracoes (que grava só o bridge.yaml e o backup dele) e do POST /api/parar (que grava só
o pedido e o evento dele na pasta da execução rodando) e da aba Upgrade (que grava só em x_backup\observa\), nada é gravado (o POST /api/doctor só roda o doctor, que só lê), em lugar nenhum: nem placar, nem cache, nem log em arquivo (o registro dos pedidos vai para a saída de erro do
terminal; GET atendido com sucesso nas rotas /api/ não entra nele, para não crescer a cada 2 s com a
página aberta; erros, recusas, a página e toda gravação, com campo, de e para, seguem). As rotas só leem bridge-notes\placares\*.json,
bridge-notes\ponte.md, bridge-notes\andamento.md e, de cada bridge-notes\execucoes\<id>\ com id
válido, o estado.json, o eventos.jsonl, o custo.json e os pedidos parar e parar_no_item (estes quatro só na
rota /api/ao-vivo; o eventos.jsonl também na /api/terminal, a partir de uma posição; pedido.json, saida.md e
stderr.log continuam recusados; a classe Fontes recusa qualquer outro arquivo); de bridge-notes\revisoes\, só
o <id>.json da execução mais recente do lote mostrado (gravado pelo chat; o observa só lê, relê só quando a data
ou o tamanho mudam e nunca lista a pasta); dos cartões do
Backlog.md, na aba Ciclo, contam os nomes de bridge-notes\backlog\tasks\, e só os cards da linha Card do
último bilhete do chat são abertos (o aprovado, pelo quadro.ler_cards_citados, no quadro de kanban.pasta); a rota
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
from urllib.parse import parse_qs, urlsplit

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA.parent / "ponte"))
sys.path.insert(0, str(PASTA.parent / "checagens"))

import ajustes  # noqa: E402  (a aba Configurações: leitura e gravação do bridge.yaml)
import ao_vivo  # noqa: E402  (o cálculo da aba Ao vivo)
import atualizacao  # noqa: E402  (a aba Upgrade: a versão publicada e o que a tela mostra)
import atualizar  # noqa: E402  (a lista das etapas da atualização; o processo roda fora do observa)
import configuracao  # noqa: E402
import cruzada  # noqa: E402  (leitor de bilhetes das checagens)
import linha_fixa  # noqa: E402  (a regra única das duas palavras: Release vira Onda na etapa)
import molde  # noqa: E402
import quadro  # noqa: E402  (a aba Backlog: o quadro do Backlog.md, só leitura)
import terminal  # noqa: E402  (o cálculo da aba Terminal)
import yaml  # noqa: E402
import ponte  # noqa: E402  (o pedido de parada: pedir_parada_no_item e pedir_parada_agora)
import previsao  # noqa: E402  (as contas da previsão por tarefa e do histórico das Sprints)
import computador  # noqa: E402  (o cartão Este computador: a medida, o Ajustar e a solução de problemas)
import firewall as firewall_mod  # noqa: E402  (o acesso pela rede: ler e liberar o firewall, pelo firewall.ps1)
from ponte import pid_do_estado, processo_vivo  # noqa: E402  (o mesmo teste de processo vivo da ponte, só leitura)

HOST = "127.0.0.1"
HOST_REDE = "0.0.0.0"  # noqa: S104 (só com --rede, decisão do dono)
REDES_PRIVADAS = tuple(ipaddress.ip_network(r) for r in
                       ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16"))  # fmt: skip
PAGINA = PASTA / "observa.html"
MARCA_PROJETO = "__PROJETO__"
TIMEOUT_PROCESSO_S = 10

_RX_ID = re.compile(r"^[0-9A-Za-z][0-9A-Za-z_-]{0,99}$")

ETAPAS = (  # os nomes do Scrum; a ordem e o número de cada etapa não mudam
    "Backlog",
    "Refinamento",
    "Sprint Planning",
    "Sprint",
    "Incremento",
    "Sprint Review",
    "Retrospectiva",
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


LIDOS_DA_EXECUCAO = ("estado.json", "eventos.jsonl", "custo.json", "parar", "parar_no_item", "tester.json", "fila.json")
PEDIDOS_DE_PARADA = {"item": "parar_no_item", "agora": "parar"}
_RX_ASSUNTO = re.compile(r"^\s*Assunto:\s*(.+?)\s*$")  # a linha Assunto do bilhete da fila
PARECER_DO_REVISOR = ("revisor", "parecer.json")  # <execução>\\revisor\\parecer.json: o único arquivo lido da pasta do revisor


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
        self.revisoes = (self.notas / "revisoes").resolve()  # o resultado da revisão do chat, um arquivo por execução
        self.fila = (self.notas / "fila").resolve()  # os bilhetes da fila que esperam (só os .md da pasta, sem entregues\\)
        self._ponte: tuple[tuple[int, int], str] | None = None  # ((data, tamanho), texto) do último ponte.md lido
        self._revisoes: dict[str, tuple[tuple[int, int], dict | str]] = {}  # id → ((data, tamanho), leitura)

    def permitido(self, arq: Path) -> bool:
        arq = Path(arq).resolve()
        if arq in (self.ponte_md, self.andamento_md):
            return True
        if arq.name in LIDOS_DA_EXECUCAO and arq.parent.parent == self.execucoes:
            return bool(_RX_ID.match(arq.parent.name))
        if (arq.parent.name, arq.name) == PARECER_DO_REVISOR and arq.parent.parent.parent == self.execucoes:
            return bool(_RX_ID.match(arq.parent.parent.name))
        if arq.parent == self.revisoes:
            return arq.suffix == ".json" and bool(_RX_ID.match(arq.stem))
        if arq.parent == self.fila:
            return arq.suffix.lower() == ".md"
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
            raise ValueError(f"Métricas {id_} ilegíveis: {type(e).__name__}") from e
        if not isinstance(dados, dict):
            raise ValueError(f"Métricas {id_}: não é um objeto JSON")
        return dados

    def ponte(self) -> str | None:
        """O texto do ponte.md, relido só quando a data ou o tamanho do arquivo mudam (o mesmo objeto de texto
        enquanto não mudam: os bilhetes dele também não são processados de novo). Ausente → None; ilegível
        (no meio de uma gravação, por exemplo) → a exceção, para quem chama dizer o motivo."""
        try:
            st = self.ponte_md.stat()
        except FileNotFoundError:
            return None
        chave = (st.st_mtime_ns, st.st_size)
        guardado = self._ponte
        if guardado is not None and guardado[0] == chave:
            return guardado[1]
        try:
            texto = self.ler(self.ponte_md)
        except FileNotFoundError:
            return None
        self._ponte = (chave, texto)  # trocado inteiro: as threads do servidor leem sem trava
        return texto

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

    def eventos_desde(self, id_: str, desde: int) -> tuple[bytes | None, int, bool]:
        """(os bytes do eventos.jsonl a partir de desde, a posição de onde leu, recomeçou?) da execução (id já
        validado). Arquivo menor que a posição (trocado): lê do começo. Ausente → (None, 0, desde > 0). Só os
        bytes: quem chama fica com as linhas completas (a última pode vir pela metade)."""
        arq = self.execucoes / id_ / "eventos.jsonl"
        if not self.permitido(arq):
            raise PermissionError(f"o observa não lê {arq}")
        try:
            with arq.open("rb") as f:
                tamanho = f.seek(0, os.SEEK_END)
                recomeco = desde > tamanho
                inicio = 0 if recomeco else desde
                f.seek(inicio)
                return f.read(), inicio, recomeco
        except FileNotFoundError:
            return None, 0, desde > 0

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

    def tester(self, id_: str) -> dict | str | None:
        """O tester.json da execução (id já validado): o dicionário, o motivo de estar ilegível, ou None se não
        existe (tester desligado, ou execução de antes dele)."""
        arq = self.execucoes / id_ / "tester.json"
        try:
            dados = json.loads(self.ler(arq))
        except FileNotFoundError:
            return None
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
            return f"tester.json ilegível agora: {type(e).__name__}"
        return dados if isinstance(dados, dict) else "tester.json não é um objeto JSON"

    def bilhetes_da_fila(self, id_: str | None) -> dict:
        """A fila para a aba Ao vivo: o fila.json da execução (id já validado; None sem ele) e, de cada bilhete que
        espera em bridge-notes\\fila\\ (em ordem pelo nome), o arquivo, a etapa, o lote e o assunto. Só lê."""
        elo = None
        if id_:
            try:
                dados = json.loads(self.ler(self.execucoes / id_ / "fila.json"))
                elo = dados if isinstance(dados, dict) else None
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                elo = None
        esperando = []
        try:
            arquivos = sorted((p for p in self.fila.iterdir() if p.is_file() and p.suffix.lower() == ".md"), key=lambda p: p.name)
        except OSError:
            arquivos = []
        for arq in arquivos:
            item = {"arquivo": arq.name, "etapa": None, "lote": None, "assunto": None}
            try:
                b = molde.bilhete_do_texto(self.ler(arq).lstrip("\ufeff"))
                el = b.etapa_lote()
                if el:
                    item["etapa"], item["lote"] = el[0], el[1]
                item["assunto"] = next((m.group(1) for x in b.linhas[1:15] if (m := _RX_ASSUNTO.match(x))), None)
            except (OSError, UnicodeDecodeError):
                pass
            esperando.append(item)
        return {"elo": elo, "esperando": esperando}

    def parecer(self, id_: str) -> dict | str | None:
        """O revisor\\parecer.json da execução (id já validado): o dicionário, o motivo de estar ilegível, ou None
        se não existe (revisor desligado, ainda sem começar, ou execução de antes dele)."""
        arq = self.execucoes / id_ / PARECER_DO_REVISOR[0] / PARECER_DO_REVISOR[1]
        try:
            dados = json.loads(self.ler(arq))
        except FileNotFoundError:
            return None
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
            return f"parecer.json ilegível agora: {type(e).__name__}"
        return dados if isinstance(dados, dict) else "parecer.json não é um objeto JSON"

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

    def revisao(self, id_: str) -> dict | str | None:
        """O arquivo da revisão da execução `id_` (bridge-notes\\revisoes\\<id>.json, gravado pelo chat): o
        dicionário, o motivo de estar ilegível, ou None se não existe. Só o arquivo desse id é aberto (nunca a
        pasta inteira), e só de novo quando a data ou o tamanho mudam: a aba Ao vivo pede a cada 2 s."""
        if not _RX_ID.match(id_ or ""):
            return f"id de execução inválido: {id_!r}"
        arq = self.revisoes / f"{id_}.json"
        try:
            st = arq.stat()
        except FileNotFoundError:
            self._revisoes.pop(id_, None)
            return None
        except OSError as e:
            return f"arquivo da revisão ilegível agora: {type(e).__name__}"
        chave = (st.st_mtime_ns, st.st_size)
        guardado = self._revisoes.get(id_)
        if guardado is not None and guardado[0] == chave:
            return guardado[1]
        try:
            dados = json.loads(self.ler(arq))
        except FileNotFoundError:
            return None
        except PermissionError as e:
            return f"arquivo da revisão fora da pasta revisoes ({type(e).__name__})"
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
            return f"arquivo da revisão ilegível: {type(e).__name__}"
        leitura = dados if isinstance(dados, dict) else "o arquivo da revisão não é um objeto JSON"
        self._revisoes[id_] = (chave, leitura)  # trocado inteiro: as threads do servidor leem sem trava
        return leitura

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


_CACHE_BILHETES: tuple = (None, [])  # (o texto do ponte.md, os bilhetes dele): um só, o último processado


def _bilhetes(ponte: str | None) -> list:
    """Os bilhetes do ponte.md (molde.bilhetes), processados de novo só quando o texto muda: a classe Fontes
    devolve o mesmo texto enquanto a data e o tamanho do arquivo não mudam, e a aba Ao vivo pede a cada 2 s.
    A tupla do cache é trocada inteira (as threads do servidor leem sem trava)."""
    global _CACHE_BILHETES  # noqa: PLW0603 (o cache do processo)
    if ponte is None:
        return []
    texto, lista = _CACHE_BILHETES
    if texto is ponte or texto == ponte:
        return lista
    lista = molde.bilhetes(ponte)
    _CACHE_BILHETES = (ponte, lista)
    return lista


def _bilhetes_do_lote(ponte: str, etapa: str, lote: str):
    """(bilhete do chat, bilhete de volta) do lote no ponte.md; o que não existe é None."""
    todos = _bilhetes(ponte)
    idas = [b for b in todos if b.ida and (b.etapa_lote() or ("", "", 0))[:2] == (etapa, lote)]
    if not idas:
        return None, None
    return idas[-1], cruzada.volta_do_lote(todos, idas[-1])


def lote_e_bilhete(todos: list, execs: list[dict]) -> tuple[list, tuple | None, object | None]:
    """(bilhetes do chat com a linha Fase/Onda · Lote, o lote mostrado, o bilhete do chat dele): o lote do último
    bilhete do chat no ponte.md; sem bilhete, o da última execução (e aí sem bilhete do chat). A regra única do
    lote das abas Ciclo e Ao vivo: a função ciclo() e a rota /api/bilhete usam esta mesma."""
    idas = [b for b in todos if b.ida and b.etapa_lote()]
    if idas:
        lote = tuple(idas[-1].etapa_lote()[:2])
    else:
        lote = next((lt for x in reversed(execs) if (lt := _lote_de(x))), None)
    chat = next((b for b in reversed(idas) if tuple(b.etapa_lote()[:2]) == lote), None)
    return idas, lote, chat


_RX_ASSUNTO_DO_RESUMO = re.compile(r"^\s*Assunto:\s*(.*?)\s*$")  # a linha Assunto do resumo do bilhete (aceita vazia: a continuação vem abaixo)
_RX_CAMPO = re.compile(r"^\s*[A-ZÀ-Þ][\wÀ-ÿ/ ]{0,30}:(\s|$)")  # "Origem: …", "Modo: …", "DET: …" (outra linha do cabeçalho)
_RX_PARTE_DO_ITEM = re.compile(r"^\s*(requisito|card)\s*:", re.IGNORECASE)  # "· requisito: X · card: TASK-N"
_CACHE_INTEIRO: tuple = (None, None, None)  # (o texto do ponte.md, a linha do bilhete, (texto inteiro, completo))


def bilhete_inteiro(ponte: str, chat) -> tuple[str, bool]:
    """(texto, completo) do bilhete do chat `chat` como está no ponte.md: do cabeçalho até a linha FIM DO BILHETE,
    com ela (completo true). Fora do molde, sem essa linha: até o próximo bilhete ou o fim do arquivo, sem o "---"
    e as linhas em branco do fim (completo false). Calculado de novo só quando o texto do ponte.md ou o bilhete
    mudam (a classe Fontes devolve o mesmo texto enquanto o arquivo não muda; o arquivo tem perto de 1 MB)."""
    global _CACHE_INTEIRO  # noqa: PLW0603 (o cache do processo)
    texto, linha, pronto = _CACHE_INTEIRO
    if linha == chat.inicio and (texto is ponte or texto == ponte):
        return pronto
    linhas = ponte.replace("\r\n", "\n").split("\n")
    trecho: list[str] = []
    completo = False
    for t in linhas[chat.inicio - 1:]:
        if trecho and t.startswith(molde.INICIO_BILHETE):
            break
        trecho.append(t)
        if t.strip() == molde.FIM:
            completo = True
            break
    if not completo:
        while trecho and (not trecho[-1].strip() or trecho[-1].strip() == "---"):
            trecho.pop()
    pronto = ("\n".join(trecho), completo)
    _CACHE_INTEIRO = (ponte, chat.inicio, pronto)  # trocado inteiro: as threads do servidor leem sem trava
    return pronto


def resumo_do_bilhete(ponte: str | None, chat, lote: tuple | None) -> dict:
    """O resumo do bilhete do chat do lote mostrado, para o passo 2 das abas Ciclo e Ao vivo: etapa, lote, cards (da
    linha Card), assunto (da linha Assunto), o título de cada item numerado de ITENS (sem o "requisito" e o "card"
    da linha), a linha no ponte.md e completo (achou FIM DO BILHETE). Fora do molde, o que houver, com as faltas.
    Sem o bilhete, tudo vazio, com o motivo. O texto inteiro só vem pela rota /api/bilhete."""
    vazio = {"etapa": None, "lote": None, "cards": [], "assunto": None, "itens": [], "linha": None,
             "completo": False, "faltas": [], "motivo": None}  # fmt: skip
    if ponte is None:
        return {**vazio, "motivo": "ponte.md não encontrado"}
    if chat is None:
        if lote is None:
            return {**vazio, "motivo": "o ponte.md não tem bilhete do chat com a linha Fase · Sprint"}
        return {**vazio, "motivo": f"o ponte.md não tem o bilhete do chat de {linha_fixa.nome_na_tela(lote[0], lote[1])}"}
    texto, completo = bilhete_inteiro(ponte, chat)
    b = molde.Bilhete(tuple(texto.split("\n")), chat.inicio)
    el = b.etapa_lote()
    assunto, cards, itens = campos_do_bilhete(b)
    faltas = [f for f, falta in (("sem a linha Assunto", assunto is None), ("sem itens numerados", not itens),
                                 ("sem a linha FIM DO BILHETE", not completo)) if falta]  # fmt: skip
    return {**vazio, "etapa": el[0] if el else None, "lote": el[1] if el else None, "cards": cards,
            "assunto": assunto, "itens": itens, "linha": chat.inicio, "completo": completo, "faltas": faltas}  # fmt: skip


def campos_do_bilhete(b) -> tuple[str | None, list[str], list[dict]]:
    """(assunto, cards, itens) de um bilhete do chat: a linha Assunto (com a continuação), os cards da linha Card e o
    título de cada item numerado de ITENS, sem o "requisito" e o "card" da linha. O que falta: None ou vazio."""
    primeira = (molde.secoes(b) or [("", len(b.linhas))])[0][1]
    assunto = None
    for k in range(1, primeira):
        m = _RX_ASSUNTO_DO_RESUMO.match(b.linhas[k])
        if m and m.group(1):
            partes = [m.group(1)]
            for t in b.linhas[k + 1:primeira]:  # a continuação: até a linha em branco ou o próximo "Campo:"
                if not t.strip() or _RX_CAMPO.match(t):
                    break
                partes.append(t.strip())
            assunto = " ".join(partes)
            break
    cards = molde.cards_do_cabecalho(b)
    itens = []
    for n, i in molde.itens(b):
        titulo = re.sub(r"^\d+\.\s+", "", b.linhas[i]).strip()
        partes = [p.strip() for p in titulo.split("·") if not _RX_PARTE_DO_ITEM.match(p)]
        itens.append({"n": n, "titulo": " · ".join(p for p in partes if p) or titulo})
    return assunto, (cards[0] if cards else []), itens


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
            return _ponto(3, "warn", "execução terminada acima do teto de custo (Métricas)")
        return _ponto(3, "ok", "execução terminada (Métricas)")
    cores = {"rodando": "run", "esperando resposta": "warn", "erro": "err", "parado": "err"}
    if estado in cores:
        return _ponto(3, cores[estado], f"execução {estado} (Métricas)")
    return _ponto(3, "none", "Métricas sem o estado da execução")


def pontos(p: dict, ponte: str | None, rev: dict | None = None) -> list[dict]:
    """Os 7 pontos do lote do placar `p`, com o texto do ponte.md (None: arquivo ausente). Ponto 5, pelo resultado
    da revisão do chat (`rev`, da função revisao): gravada sem correção obrigatória → verde; com correção → âmbar
    (feito com ressalva); sem revisão que valha → cinza, com o motivo."""
    ex, lote = _dict(p.get("execucao")), _dict(p.get("lote"))
    etapa, n_lote = ex.get("etapa"), ex.get("lote")
    chat = volta = None
    if ponte is not None and etapa and n_lote is not None:
        chat, volta = _bilhetes_do_lote(ponte, str(etapa), str(n_lote))
    if ponte is None:
        sem_chat = "ponte.md não encontrado"
    else:
        sem_chat = f"o ponte.md não tem o bilhete do chat de {linha_fixa.nome_na_tela(etapa, n_lote)}"
    lista = [
        _ponto(k, "ok", f"bilhete do chat da Sprint no ponte.md (linha {chat.inicio})")
        if chat else _ponto(k, "none", sem_chat)
        for k in range(3)
    ]  # fmt: skip
    lista.append(_ponto_executar(ex, lote))
    if volta is None:
        lista.append(_ponto(4, "none", "o ponte.md não tem o bilhete de volta desta Sprint" if chat else sem_chat))  # fmt: skip
    else:
        m = len(molde.itens(chat))
        status = _status_da_volta(volta)
        pendentes = [f"{k}/{m} {status.get(k, 'sem status')}" for k in range(1, m + 1) if status.get(k) != "DONE"]  # fmt: skip
        if pendentes:
            lista.append(_ponto(4, "warn", f"bilhete de volta (linha {volta.inicio}) com tarefa fora de DONE: {', '.join(pendentes)}"))  # fmt: skip
        else:
            lista.append(_ponto(4, "ok", f"bilhete de volta da Sprint (linha {volta.inicio}), {m} tarefas DONE"))  # fmt: skip
    if rev is None:
        lista.append(_ponto(5, "none", "sem fonte gravada do veredicto da revisão da Sprint"))
    elif rev.get("valida"):
        cor = "ok" if rev["correcoes_obrigatorias"] == 0 else "warn"
        nota = f"; nota: {rev['nota']}" if rev.get("nota") else ""
        lista.append(_ponto(5, cor, f"revisão do chat: {resultado_da_revisao(rev)} (revisoes\\{rev['id']}.json){nota}"))
    else:
        lista.append(_ponto(5, "none", rev.get("motivo") or "revisão ainda não gravada"))
    lista.append(_ponto(6, "none", "sem fonte gravada da Retrospectiva"))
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
        "fonte": "Métricas gravadas antes destas (ordem do id); duração = fim − início da execução (relógio da ponte)",  # fmt: skip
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
    vazia_do_estado = {i for i, e in estados if isinstance(e, dict) and e.get("vazia") is True}
    for arq in fontes.arquivos_de_placar():
        try:
            p = fontes.placar(arq.stem)
        except (OSError, ValueError):
            continue  # placar ilegível: a aba Placar já mostra o erro
        r = resumo_do_placar(arq.stem, p)
        r.update(fonte="placar", acima_do_teto=_dict(p.get("lote")).get("acima_do_teto"), parou=False)
        r["custo_contador"] = _dict(p.get("contador")).get("custo_usd")  # o custo correndo (custo.json), no fim
        r["origem"] = _dict(p.get("execucao")).get("origem") or origem_do_estado.get(arq.stem)
        por_id[arq.stem] = r
    for id_, est in estados:
        if not isinstance(est, dict) or (id_ in por_id and est.get("estado") != "rodando"):
            continue
        parou = est.get("estado") == "rodando" and not vivo(*pid_do_estado(est))
        por_id[id_] = {
            "id": id_, "etapa": est.get("etapa"), "lote": est.get("lote"), "inicio": est.get("inicio"),
            "fim": est.get("fim"), "estado": est.get("estado"), "custo": est.get("custo_usd"),
            "turnos": est.get("turnos"), "duration_ms": est.get("duration_ms"), "fonte": "estado.json",
            "acima_do_teto": None, "parou": parou, "origem": est.get("origem"),
            "limites": est.get("limites_lote") if isinstance(est.get("limites_lote"), dict) else None,
        }  # fmt: skip
        if est.get("estado") != "rodando":
            custo_json = fontes.custo(id_)
            por_id[id_]["custo_contador"] = custo_json.get("custo_usd") if isinstance(custo_json, dict) else None
    for k, x in por_id.items():
        x["vazia"] = e_vazia(x, k in vazia_do_estado)
    fora = encadeadas(list(por_id.values()))
    for k, x in por_id.items():
        x["continuacao"] = k in fora
        x["custo_proprio"], x["custo_proprio_motivo"] = custo_proprio(x, por_id)
    return [por_id[k] for k in sorted(por_id)]


def e_vazia(x: dict, marcada: bool = False) -> bool:
    """A execução voltou vazia: marcada no estado.json (vazia: true) ou, nas de antes da marca, esperando
    resposta com zero turnos e custo 0 no SDK (nada foi feito), como a ponte marca hoje."""
    if marcada:
        return True
    turnos, custo = x.get("turnos"), x.get("custo")
    return _numero(turnos) and _numero(custo) and turnos == 0 and custo == 0 and x.get("estado") == "esperando resposta"


def custo_proprio(x: dict, por_id: dict[str, dict]) -> tuple[float | None, str | None]:
    """O custo próprio de uma execução, calculado na leitura (nenhum placar
    é regravado): numa continuação, o SDK grava o custo acumulado da sessão, então o próprio é o custo
    dela menos o da execução que ela continua. Sem origem: o próprio custo. Na execução vazia, o SDK
    devolve 0 (e a soma da sessão recomeça dali): vale o número do contador, e a continuação seguinte
    desconta o 0 do SDK dela, nunca o número do contador. Origem sem custo, origem desconhecida ou
    resultado negativo → (None, motivo)."""
    custo = x.get("custo")
    if x.get("vazia"):
        contador = x.get("custo_contador")
        if _numero(contador):
            return contador, None
        return None, "execução vazia (custo 0 no Agent SDK) sem o número do contador"
    if not _numero(custo):
        return None, "execução sem custo gravado"
    origem = x.get("origem")
    if not origem:
        return custo, None
    anterior = por_id.get(origem)
    if anterior is None:
        return None, f"continuação de {origem}, que não está nas Métricas gravadas nem nas execuções"
    if not _numero(anterior.get("custo")):
        return None, f"continuação de {origem}, que não tem custo gravado"
    proprio = custo - anterior["custo"]
    if proprio < 0:
        return None, f"custo menor que o da execução de origem {origem} (US$ {custo:.2f} contra US$ {anterior['custo']:.2f})"
    return proprio, None


def _chave_etapa(etapa: str) -> tuple:
    m = re.match(r"^(Fase|Onda) (\d+)$", linha_fixa.etapa_gravada(etapa) or "")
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
_RX_COLADO = re.compile(r"^\|\s*((?:Fase|Onda|Release) \S+)\s*\|\s*([^|\s]+)\s*\|.*\(colado\)")


def colados(andamento: str | None) -> set[tuple[str, str]]:
    """Os lotes marcados "(colado)" na tabela de bilhetes do andamento.md (Release vira Onda, linha_fixa.py)."""
    return {(linha_fixa.etapa_gravada(m.group(1)), m.group(2)) for li in (andamento or "").splitlines() if (m := _RX_COLADO.match(li.strip()))}  # fmt: skip


_RX_DET_CABECALHO = re.compile(r"^\s*DET:\s*(.*?)\s*$")
_RX_VERSAO = re.compile(r"(?<![\w.])v(\d+(?:\.\d+)+)(?![\w.]*\w)")


def det_do_lote(chat) -> dict:
    """A versão do plano do lote (O1): a da linha "DET:" do cabeçalho do bilhete do chat daquele lote (ex.: "v0.69"),
    antes da primeira seção. Sem bilhete, sem a linha DET ou sem versão nela: versao None e o motivo."""
    if chat is None:
        return {"versao": None, "linha": None, "motivo": "sem o bilhete do chat da Sprint no ponte.md"}
    primeira = (molde.secoes(chat) or [("", len(chat.linhas))])[0][1]
    for i in range(1, primeira):
        m = _RX_DET_CABECALHO.match(chat.linhas[i])
        if m:
            v = _RX_VERSAO.search(m.group(1))
            if v:
                return {"versao": f"v{v.group(1)}", "linha": chat.linha(i), "motivo": None}
            return {"versao": None, "linha": chat.linha(i),
                    "motivo": f"a linha DET do bilhete do chat (linha {chat.linha(i)} do ponte.md) não traz a versão"}  # fmt: skip
    return {"versao": None, "linha": None, "motivo": f"o bilhete do chat (linha {chat.inicio} do ponte.md) não tem a linha DET"}


CAMPOS_DA_REVISAO = ("etapa", "lote", "hora", "correcoes_obrigatorias", "sugestoes")  # "nota" é opcional


def _inteiro_valido(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _plural(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def defeito_da_revisao(dados, etapa, lote) -> str | None:
    """O defeito do arquivo da revisão (o primeiro achado), ou None se ele vale para `etapa` · Lote `lote`.
    Um arquivo com defeito nunca conta como revisado."""
    if isinstance(dados, str):
        return dados
    if not isinstance(dados, dict):
        return "o arquivo da revisão não é um objeto JSON"
    faltam = [c for c in CAMPOS_DA_REVISAO if c not in dados]
    if faltam:
        return "falta o campo " + ", ".join(faltam) if len(faltam) == 1 else "faltam os campos " + ", ".join(faltam)
    for campo in ("correcoes_obrigatorias", "sugestoes"):
        v = dados[campo]
        if not _inteiro_valido(v):
            tipo = "negativo" if _numero(v) and v < 0 else f"não é um número inteiro ({json.dumps(v, ensure_ascii=False)[:40]})"
            return f"{campo} {tipo}"
    if not isinstance(dados["etapa"], str) or not isinstance(dados["lote"], str | int) or isinstance(dados["lote"], bool):
        return "etapa ou Sprint ilegível"
    if (linha_fixa.etapa_gravada(dados["etapa"]), str(dados["lote"])) != (linha_fixa.etapa_gravada(str(etapa)), str(lote)):
        return f"a revisão é de {linha_fixa.nome_na_tela(dados['etapa'], dados['lote'])}, não de {linha_fixa.nome_na_tela(etapa, lote)}: não vale"
    if not isinstance(dados["hora"], str) or _data(dados["hora"]) is None:
        return "hora ilegível (data e hora com fuso, no formato ISO)"
    if dados.get("nota") is not None and not isinstance(dados["nota"], str):
        return "nota não é texto"
    return None


def revisao(ex: dict | None, execs: list[dict], ler_revisao) -> dict:
    """O resultado da revisão do chat para o lote da execução `ex` (a mais recente do lote mostrado): vale só o
    arquivo dessa execução (bridge-notes\\revisoes\\<id>.json), com etapa e lote iguais aos dela. `ler_revisao`:
    id → dicionário, motivo de ilegível ou None (Fontes.revisao); None quando o observa não lê as revisões.
    Devolve estado ("gravada", "ausente", "com defeito" ou "sem execução"), valida, o motivo quando não vale e,
    gravada, os números, a hora e a nota. Só "gravada" conta como revisado. "momento" (o ciclo() preenche, só com
    o bilhete de volta e nada rodando nem esperando): em revisão, revisado ou correção; fora disso, None."""
    vazio = {"id": ex and ex.get("id"), "estado": "sem execução", "valida": False, "motivo": None,
             "correcoes_obrigatorias": None, "sugestoes": None, "hora": None, "nota": None, "momento": None}  # fmt: skip
    if ex is None:
        return {**vazio, "motivo": "sem execução da ponte para esta Sprint: nada a revisar"}
    if ler_revisao is None:
        return {**vazio, "estado": "ausente", "motivo": "este observa não lê o resultado da revisão"}
    dados = ler_revisao(ex["id"])
    if dados is None:
        motivo = f"revisão ainda não gravada (revisoes\\{ex['id']}.json)"
        lote = _lote_de(ex)
        antigas = [x["id"] for x in execs if x["id"] != ex["id"] and lote and _lote_de(x) == lote and ler_revisao(x["id"]) is not None]
        if antigas:
            motivo += f"; a de {antigas[-1]} é de uma execução anterior da Sprint e não vale"
        return {**vazio, "estado": "ausente", "motivo": motivo}
    defeito = defeito_da_revisao(dados, ex.get("etapa"), ex.get("lote"))
    if defeito:
        return {**vazio, "estado": "com defeito", "motivo": f"revisoes\\{ex['id']}.json não conta como revisado: {defeito}"}
    return {**vazio, "estado": "gravada", "valida": True, "correcoes_obrigatorias": dados["correcoes_obrigatorias"],
            "sugestoes": dados["sugestoes"], "hora": dados["hora"], "nota": dados.get("nota")}  # fmt: skip


def resultado_da_revisao(rev: dict) -> str:
    """O resultado de uma revisão gravada em palavras: "sem correção obrigatória · 3 sugestões · às 18:49"."""
    c, s = rev["correcoes_obrigatorias"], rev["sugestoes"]
    d = _data(rev["hora"])
    hora = f" · às {d.strftime('%H:%M')}" if d else ""
    corr = "sem correção obrigatória" if c == 0 else _plural(c, "correção obrigatória", "correções obrigatórias")
    return f"{corr} · {_plural(s, 'sugestão', 'sugestões')}{hora}"


def momento_da_revisao(rev: dict) -> str:
    """Os três momentos da etapa 5 (só com o bilhete de volta e nada rodando nem esperando): "revisado" (revisão
    gravada sem correção obrigatória: a vez é do dono), "correção" (com correção obrigatória) ou "em revisão"
    (sem revisão que valha: ausente ou com defeito)."""
    if not rev.get("valida"):
        return "em revisão"
    return "revisado" if rev["correcoes_obrigatorias"] == 0 else "correção"


def _linha_o(n: int, placares: int, cartoes: int | None, det: dict | None = None, rev: dict | None = None) -> dict:
    """A linha O da fase n: tipo (medido, parcial ou "—") e de onde vem o número. O1: a versão da linha DET do
    bilhete do chat (`det`); O5: o resultado da revisão gravado pelo chat (`rev`)."""
    sem = ("—", "sem Métricas gravadas")
    o1 = (("medido", f"linha DET do bilhete do chat ({det['versao']})") if det and det.get("versao")
          else ("—", (det or {}).get("motivo") or "sem a linha DET do bilhete do chat"))  # fmt: skip
    o5 = (("medido", f"revisão gravada pelo chat ({resultado_da_revisao(rev)})") if rev and rev.get("valida")
          else ("—", (rev or {}).get("motivo") or "revisão ainda não gravada"))  # fmt: skip
    tipo, texto = {
        0: ("parcial", f"Backlog.md ({_plural(cartoes, 'item', 'itens')}), Métricas") if cartoes is not None and placares
        else ("parcial", "Métricas (Backlog.md não encontrado)") if placares
        else ("parcial", f"Backlog.md ({cartoes} cartões)") if cartoes is not None else sem,
        1: o1,
        2: ("medido", "teto + histórico das Métricas") if placares else sem,
        3: ("medido", "SDK, git, eventos") if placares else sem,
        4: ("medido", "Métricas + STATUS POR ITEM") if placares else sem,
        5: o5,
        6: ("parcial", "soma das Métricas") if placares else sem,
    }[n]  # fmt: skip
    return {"codigo": f"O{n}", "tipo": tipo, "texto": texto}


def _hora(iso) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m %H:%M")
    except (TypeError, ValueError):
        return "?"


def aprovado(chat, ler_cards, entregue: str | None) -> dict:
    """O aprovado com fonte: todos os cards da linha Card do bilhete do chat na coluna de
    kanban.etapas.entregue. {"ok", "razao", "cards"}: ok só com todos lá; a razão diz o card e a coluna, ou o
    que falta (bilhete sem card, etapa sem coluna, observa sem o quadro, card não achado ou fora da coluna).
    `ler_cards`: ids → {id: card ou None} (quadro.ler_cards_citados no quadro de kanban.pasta), ou None quando
    o observa não sabe o quadro. cards: id, título e coluna de cada card citado (o que foi lido)."""
    cab = molde.cards_do_cabecalho(chat) if chat is not None else None
    ids = cab[0] if cab else []
    if chat is None:
        return {"ok": False, "razao": "sem bilhete do chat da Sprint no ponte.md", "cards": []}
    if not ids:
        return {"ok": False, "razao": f"o bilhete do chat (linha {chat.inicio} do ponte.md) não tem a linha Card", "cards": []}
    cards = [{"id": i, "titulo": None, "coluna": None} for i in ids]
    if entregue is None:
        return {"ok": False, "razao": "a etapa entregue não tem coluna no quadro (kanban.etapas.entregue é null)", "cards": cards}
    if ler_cards is None:
        return {"ok": False, "razao": "o observa não sabe o quadro do Backlog.md (kanban.pasta)", "cards": cards}
    try:
        lidos = ler_cards(ids)
    except OSError as e:
        return {"ok": False, "razao": f"não li o quadro do Backlog.md ({type(e).__name__})", "cards": cards}
    faltas = []
    for c in cards:
        card = lidos.get(c["id"])
        if card is None:
            faltas.append(f"o item {c['id']} não foi achado no quadro")
        elif card.get("erro"):
            faltas.append(f"o item {c['id']} está ilegível ({card['erro']})")
        else:
            c.update(titulo=card.get("titulo"), coluna=card.get("coluna"))
            if c["coluna"] != entregue:
                faltas.append(f"o item {c['id']} está em \"{c['coluna']}\", não em \"{entregue}\"")
    if faltas:
        return {"ok": False, "razao": "; ".join(faltas), "cards": cards}
    nomes = ", ".join(c["id"] for c in cards)
    return {"ok": True, "razao": f"{nomes} em \"{entregue}\" (kanban.etapas.entregue)", "cards": cards}


def ciclo(ponte: str | None, andamento: str | None, execs: list[dict], cartoes: int | None,
          ler_cards=None, entregue: str | None = None, ler_revisao=None) -> dict:  # fmt: skip
    """A aba Ciclo: o lote mais recente (o do último bilhete do chat no ponte.md; sem bilhete, o da
    última execução), os 7 pontos, o "agora", os 3 portões, a linha O de cada fase, os lotes por etapa
    e o status dos itens por lote. Só com fonte; o que não tem regra fica sem marcador, com a razão.
    O aprovado (Portão 3 verde, ponto 5 verde e "agora" na etapa 6): bilhete de volta do lote, nada
    rodando nem esperando e todos os cards da linha Card na coluna `entregue` (função aprovado; `ler_cards`
    lê os cards citados). É a regra única do "agora" e dos portões: a aba Ao vivo usa esta mesma função."""
    todos = _bilhetes(ponte)
    idas, lote, chat = lote_e_bilhete(todos, execs)
    volta = cruzada.volta_do_lote(todos, chat) if chat else None
    ex = next((x for x in reversed(execs) if _lote_de(x) == lote), None)
    ap = aprovado(chat, ler_cards, entregue)
    rev = revisao(ex, execs, ler_revisao)

    # os 7 pontos (as regras da aba Placar), com a execução do placar ou do estado.json
    if lote is None:
        fases = [_ponto(k, "none", "nenhum bilhete no ponte.md nem execução") for k in range(7)]
    else:
        p = {"execucao": {"etapa": lote[0], "lote": lote[1], "estado": ex and ex["estado"]},
             "lote": {"acima_do_teto": ex and ex["acima_do_teto"]}}  # fmt: skip
        fases = pontos(p, ponte, rev)
        if ex is None:
            fases[3] = _ponto(3, "none", "sem execução da ponte para esta Sprint")
        elif ex["parou"]:
            fases[3] = _ponto(3, "err", "PAROU: estado.json \"rodando\" e o processo não existe mais")
        elif ex["fonte"] == "estado.json":
            fases[3]["razao"] = fases[3]["razao"].replace("(Métricas)", "(estado.json da execução)")
    det = det_do_lote(chat) if lote else None
    for f in fases:
        f["onde"] = ONDE[f["n"]]
        f["o"] = _linha_o(f["n"], sum(1 for x in execs if x["fonte"] == "placar"), cartoes, det, rev)

    nome = linha_fixa.nome_na_tela(lote[0], lote[1]) if lote else ""
    estado = ex and ex["estado"]
    if lote is None:
        agora = {"n": None, "razao": "nenhum bilhete no ponte.md nem execução"}
    elif ex and ex["parou"]:
        agora = {"n": None, "razao": f"a execução {ex['id']} parou (PAROU: processo morto com o estado rodando)"}
    elif estado == "rodando":
        agora = {"n": 3, "razao": f"a execução {ex['id']} de {nome} está rodando desde {_hora(ex['inicio'])} ({'Métricas' if ex['fonte'] == 'placar' else ex['fonte']})"}  # fmt: skip
    elif estado == "esperando resposta" and ex.get("vazia"):
        agora = {"n": 4, "razao": f"a execução {ex['id']} de {nome} voltou vazia: nada foi feito (zero turnos, sem bilhete novo)"}  # fmt: skip
    elif estado == "esperando resposta":
        agora = {"n": 4, "razao": f"a execução {ex['id']} de {nome} está esperando resposta (bilhete parcial)"}
    elif volta is not None and ap["ok"]:
        agora = {"n": 6, "razao": f"o bilhete de volta de {nome} existe (ponte.md, linha {volta.inicio}), nada roda nem espera e {ap['razao']}: aprovado"}  # fmt: skip
    elif volta is not None:
        agora = {"n": 5, "razao": f"o bilhete de volta de {nome} existe (ponte.md, linha {volta.inicio}) e o ponte.md não tem bilhete do chat mais novo"}  # fmt: skip
        rev["momento"] = momento_da_revisao(rev)
        agora["razao"] += {
            "revisado": f"; revisado ({resultado_da_revisao(rev)}, revisoes\\{rev['id']}.json): falta o aprovado do Product Owner",
            "correção": f"; a revisão achou {_plural(rev['correcoes_obrigatorias'] or 0, 'correção obrigatória', 'correções obrigatórias')} (revisoes\\{rev['id']}.json)",
            "em revisão": f"; em revisão: {rev['motivo']}",
        }[rev["momento"]]
    elif chat is not None and ex is None:
        agora = {"n": 2, "razao": f"o bilhete do chat de {nome} está no ponte.md (linha {chat.inicio}), sem execução"}  # fmt: skip
    else:
        agora = {"n": None, "razao": f"execução de {nome} {estado or 'sem estado'} e sem bilhete de volta: nenhuma regra do \"agora\" vale"}  # fmt: skip

    portoes = [
        {"n": n, "nome": nm, "depois": dep,
         "cor": "ok" if chat else "none",
         "razao": f"bilhete do chat de {nome} no ponte.md (linha {chat.inicio})" if chat else "sem bilhete do chat da Sprint no ponte.md"}  # fmt: skip
        for n, nm, dep in PORTOES[:2]
    ]  # fmt: skip
    momento = rev.get("momento")
    nota = f"; nota: {rev['nota']}" if rev.get("nota") else ""
    if agora["n"] == 6:
        portoes.append({"n": 3, "nome": "aprovado", "depois": 5, "cor": "ok", "razao": f"aprovado: {ap['razao']}"})
        fases[5] = {**fases[5], "cor": "ok", "razao": f"aprovado: {ap['razao']}"}
    else:
        # Gate 3: cinza até a revisão sem correção obrigatória; âmbar aí (a vez é do Product Owner); verde com o aprovado
        falta = ap["razao"] if not ap["ok"] else (
            f"{ap['razao']}, mas a Sprint ainda não tem o bilhete de volta com nada rodando nem esperando")  # fmt: skip
        if momento == "revisado":
            portoes.append({"n": 3, "nome": "aprovado", "depois": 5, "cor": "warn",
                            "razao": f"espera o aprovado do Product Owner: revisado, {resultado_da_revisao(rev)}; {falta}"})  # fmt: skip
        else:
            porque = {
                "correção": f"a revisão achou {_plural(rev['correcoes_obrigatorias'] or 0, 'correção obrigatória', 'correções obrigatórias')}",
                "em revisão": f"em revisão, {rev['motivo']}",
            }.get(momento, "a Sprint ainda não chegou à revisão")
            portoes.append({"n": 3, "nome": "aprovado", "depois": 5, "cor": "none",
                            "razao": f"cinza até a revisão do chat sem correção obrigatória: {porque}; {falta}"})  # fmt: skip
        if momento == "revisado":
            fases[5] = {**fases[5], "cor": "warn", "razao": f"revisado, {resultado_da_revisao(rev)}: falta o aprovado do Product Owner{nota}"}
        elif momento == "correção":
            fases[5] = {**fases[5], "cor": "err", "razao": f"revisão com correção: {resultado_da_revisao(rev)}{nota}"}
        elif momento == "em revisão":
            fases[5] = {**fases[5], "cor": "none", "razao": f"em revisão: {rev['motivo']}"}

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

    return {
        "lote": {"etapa": lote[0], "lote": lote[1]} if lote else None,
        "execucao": ex and {k: ex[k] for k in ("id", "estado", "fonte", "parou")},
        "fases": fases,
        "agora": agora,
        "portoes": portoes,
        "aprovado": ap,
        "revisao": rev,
        "det": det,
        "lotes_por_etapa": lotes_por_etapa,
        "status_por_lote": _status_por_lote(todos),
        "bilhete": resumo_do_bilhete(ponte, chat, lote),
        "fonte": "ponte.md (bilhetes), andamento.md (colados), Métricas gravadas e estado.json das execuções; o bilhete inteiro do passo 2, pela rota /api/bilhete",
    }


_CACHE_STATUS: tuple = (None, [])  # (a lista de bilhetes de _bilhetes, o status por lote dela)


def _status_por_lote(todos: list) -> list[dict]:
    """O status dos itens por lote (STATUS POR ITEM de cada bilhete de volta): todo lote com bilhete de
    volta, na ordem do ponte.md; sem a seção (ou sem linha "| k/M | status |" nela), None nas contagens
    e o motivo, nunca um número deduzido de outro texto. Lote sem bilhete de volta fica fora. Só depende
    do ponte.md: calculado de novo só quando a lista de bilhetes muda (a do cache de _bilhetes)."""
    global _CACHE_STATUS  # noqa: PLW0603 (o cache do processo)
    if _CACHE_STATUS[0] is todos:
        return _CACHE_STATUS[1]
    idas = [b for b in todos if b.ida and b.etapa_lote()]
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
    _CACHE_STATUS = (todos, status_por_lote)
    return status_por_lote


# ── O histórico das Sprints (aba Ciclo) e a previsão por tarefa (aba Ao vivo) ─


NAO_REGISTRADO = "não registrado"


def _numero_ou_none(v) -> float | None:
    return float(v) if _numero(v) else None


def historico_das_sprints(execs: list[dict], placares: dict[str, dict], todos: list, revisoes: dict[str, object],
                          horas: dict[str, str], velocidade_desde: tuple | None = None) -> dict:  # fmt: skip
    """O histórico das Sprints terminadas (uma entrada por Sprint com Métricas gravadas), a faixa do esperado (a
    metade central da duração e do custo das 20 últimas), a previsão por posição de tarefa e, por Sprint, o que o clique mostra: o
    card, o assunto e as tarefas do bilhete do chat, o status de cada uma no bilhete de volta, quantas correções a
    revisão pediu e a nota dela. Sprint com mais de uma execução, continuada, que não terminou ou parou fica fora
    da faixa e da previsão (em "fora", com o motivo). `horas`: hash → hora do commit, para as Métricas de antes da
    hora nos itens. Só o que está gravado; o que falta sai None (a tela diz "não registrado")."""
    por_lote: dict[tuple, list[dict]] = {}
    for x in execs:
        lt = _lote_de(x)
        if lt and not x.get("vazia") and x.get("estado") != "rodando":
            por_lote.setdefault(lt, []).append(x)
    sprints, fora, para_previsao = [], [], []
    for lt, lista in por_lote.items():
        nome = linha_fixa.nome_na_tela(lt[0], lt[1])
        if not any(x.get("fonte") == "placar" for x in lista):
            continue  # sem Métricas gravadas: ainda não é histórico
        x = lista[-1]
        if len(lista) > 1 or any(y.get("continuacao") for y in lista):
            fora.append({"nome": nome, "motivo": "continuada (mais de uma execução)", "inicio": lista[0].get("inicio")})
            continue
        if x.get("estado") != "terminado" or x.get("parou"):
            fora.append({"nome": nome, "motivo": f"parou no meio ({x.get('estado') or 'sem estado'})", "inicio": x.get("inicio")})
            continue
        p = placares.get(x["id"]) or {}
        commits = []
        for it in p.get("itens") or []:
            if isinstance(it, dict):
                hora = it.get("hora") or horas.get(str(it.get("hash") or ""))
                commits.append({"mensagem": it.get("mensagem"), "hora": hora})
        para_previsao.append({"inicio": x.get("inicio"), "commits": commits})
        chat = volta = None
        idas = [b for b in todos if b.ida and (b.etapa_lote() or ("", "", 0))[:2] == lt]
        if idas:
            chat = idas[-1]
            volta = cruzada.volta_do_lote(todos, chat)
        assunto, cards, tarefas = (None, [], [])
        if chat is not None:
            try:
                assunto, cards, tarefas = campos_do_bilhete(chat)
            except (IndexError, ValueError):
                pass
        status = _status_da_volta(volta) if volta is not None else {}
        rev = revisoes.get(x["id"])
        rev = rev if isinstance(rev, dict) else {}
        corr = rev.get("correcoes_obrigatorias")
        vel = _dict(p.get("velocidade"))
        sprints.append({
            "id": x["id"], "etapa": lt[0], "lote": lt[1], "nome": nome, "inicio": x.get("inicio"), "fim": x.get("fim"),
            "duracao_s": _segundos(x.get("inicio"), x.get("fim")),
            "custo_usd": _numero_ou_none(x.get("custo_proprio")),
            "velocidade": _numero_ou_none(vel.get("razao")) if vel.get("medido") else None,
            "cards": cards, "assunto": assunto,
            "tarefas": [{"n": t["n"], "titulo": t["titulo"], "status": status.get(t["n"])} for t in tarefas],
            "correcoes": corr if _inteiro_valido(corr) else None,
            "nota": rev.get("nota") if isinstance(rev.get("nota"), str) and rev.get("nota").strip() else None,
        })  # fmt: skip
    ordem = {x["id"]: i for i, x in enumerate(execs)}
    sprints.sort(key=lambda s: ordem.get(s["id"], 0))
    janela = sprints[-previsao.JANELA_FAIXA:]  # a faixa: as 20 últimas, as que o gráfico mostra primeiro
    fd = previsao.faixa_central([s["duracao_s"] for s in janela if s["duracao_s"] is not None])
    fc = previsao.faixa_central([s["custo_usd"] for s in janela if s["custo_usd"] is not None])
    return {
        "sprints": sprints,
        "fora": fora,
        "faixa_duracao": fd and {"p25_s": round(fd["p25"]), "mediana_s": round(fd["mediana"]), "p75_s": round(fd["p75"]), "n": fd["n"]},
        "faixa_custo": fc and {"p25": round(fc["p25"], 2), "mediana": round(fc["mediana"], 2), "p75": round(fc["p75"], 2), "n": fc["n"]},
        "previsao": previsao.previsao_por_posicao(para_previsao),
        "velocidade_desde": linha_fixa.nome_na_tela(*velocidade_desde) if velocidade_desde else None,
        "fonte": "Métricas gravadas (duração = fim − início; custo próprio, sem o revisor), a hora de cada commit (Métricas "
                 "ou git), os bilhetes do ponte.md e o resultado da revisão do chat (bridge-notes\\revisoes\\)",
    }  # fmt: skip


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
    return linha_fixa.nome_na_tela(x.get("etapa"), x.get("lote"))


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
    idas = [b for b in _bilhetes(ponte) if b.ida and b.etapa_lote()]
    ultimo = tuple(idas[-1].etapa_lote()[:2]) if idas else None
    if em_curso and not em_curso["parou"]:
        proximo = {"etapa": em_curso["etapa"], "lote": em_curso["lote"], "situacao": f"em execução desde {em_curso['hora_inicio']}"}  # fmt: skip
    elif ultimo and ultimo not in {_lote_de(x) for x in execs}:
        proximo = {"etapa": ultimo[0], "lote": ultimo[1], "situacao": "bilhete no ponte.md, ainda sem execução"}
    else:
        depois = f" (último: {_nome_lote(linhas[-1])})" if linhas else ""
        proximo = {"etapa": None, "lote": None, "situacao": f"ainda sem bilhete da próxima Sprint{depois}"}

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
        "fonte": "Métricas gravadas e estado.json das execuções; duração = fim − início (relógio da ponte)",
    }


# ── O observa (rotas) ────────────────────────────────────────────────────────


# ── Conferir instalação: o doctor por um botão ───────────────────────────────

LIMITE_DOCTOR_S = 150  # o doctor inteiro, com os 60 s da ponte pelo stdio dentro e folga para a máquina carregada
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


# ── O firewall do Windows (bloco "Acesso pela rede"): pelo firewall.ps1, o caminho único ─────────────

VALIDADE_FIREWALL_S = 60  # um resultado vale um minuto; com a aba aberta, a leitura seguinte vem sozinha
# o reinício ao salvar a rede: se o observa segue o mesmo depois deste prazo (o processo lançado não o derrubou), o
# reinício vira "falhou" (a tela diz que não reiniciou, com o comando) e o servidor deixa pedir outro. Menor que os
# 90 s da página: com a página aberta neste computador, o motivo do servidor chega antes do "não voltou".
PRAZO_REINICIO_S = 60


def ler_firewall(porta: int, pid: int) -> dict:
    """Só lê, pelo firewall.ps1 ler (o mesmo critério do start.ps1): {"situacao": liberado, fechado, python_bloqueado,
    rede_publica ou nao_li, ...}. Nunca altera o firewall."""
    return firewall_mod.ler(porta, pid)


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
                 raiz_projeto: Path | None = None, kanban_etapas: dict | None = None):  # fmt: skip
        self.fontes = Fontes(notas)
        self.quadro_pasta = Path(quadro_pasta) if quadro_pasta else None  # kanban.pasta resolvida (aba Backlog e o aprovado)
        # kanban.etapas (etapa do método → coluna); sem ele, as colunas do método. A de "entregue" diz o aprovado.
        self.kanban_etapas = dict(configuracao.COLUNAS_DO_METODO) if kanban_etapas is None else dict(kanban_etapas)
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
        self._firewall: dict | None = None  # o último resultado da leitura do firewall (só em memória)
        self._firewall_em = 0.0
        self._firewall_lendo = False
        self._firewall_trava = threading.Lock()
        # a liberação do firewall (firewall.ps1 pedir-liberar): só o observa de verdade pede sozinho ao salvar a rede
        # ligada (main liga pedir_firewall); nos testes, nunca, a não ser com o firewall de mentira
        self.pedir_firewall = False
        self.liberacao = firewall_mod.Liberacao(PASTA.parent.parent, porta=lambda: self.porta, processo=os.getpid,
                                                pedir_=lambda *a: firewall_mod.pedir(*a), ler_=lambda p, pid: ler_firewall(p, pid))  # fmt: skip
        # ao salvar a rede (ligada ou desligada), o observa reinicia sozinho, pelo caminho da aba Upgrade (start.ps1
        # restart, por um processo que nasce fora dele): só o observa de verdade (main liga); nos testes, o lançador de mentira
        self.reiniciar_ao_salvar = False
        self.lancar_reinicio = lancar_reinicio  # (pasta do auto-bridge, arquivo da saída) → pid (os testes trocam)
        self.reinicio: dict | None = None  # {etapa, rede, hora, motivo, pid}; conferindo_firewall, reiniciando ou falhou
        self._reinicio_trava = threading.Lock()
        self.prazo_reinicio_s = PRAZO_REINICIO_S  # os testes trocam
        self._reinicio_desde: float | None = None  # time.monotonic() de quando o processo do reinício foi lançado
        self._reinicio_log: Path | None = None
        self.vigia: atualizacao.Vigia | None = None  # a versão publicada (criado na primeira leitura; os testes trocam)
        self._update_trava = threading.Lock()  # um pedido da aba Upgrade por vez
        self.sprints_rodando = atualizacao.sprints_rodando  # (raiz) → as Sprints rodando neste computador (os testes trocam)
        self.lancar_processo = lancar_processo  # (comando, pasta) → (pid, inicio) fora do observa (os testes trocam)
        self.processo_vivo = atualizacao.processo_vivo  # (pid, inicio) → bool (os testes trocam)
        self._sprints: tuple[float, list] | None = None  # (time.monotonic(), lista): lida no máximo a cada 10 s
        self._historico: tuple[tuple, dict] | None = None  # (a chave das fontes, o histórico): refeito só quando muda
        self._horas: dict[str, str] = {}  # hash curto → hora do commit (uma hora de commit nunca muda)
        self._historico_trava = threading.Lock()
        # o cartão Este computador: o desempenho.ps1 é o da raiz do auto-bridge deste observa (os testes trocam o lançador e a medida)
        self.computador = computador.Estado(PASTA.parent.parent)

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
        dados["rede_agora"] = self.rede_agora()
        dados["firewall_op"] = self._op_do_firewall() if dados["pode_salvar"] else None  # antes: a leitura de depois vale
        dados["firewall"] = self.firewall() if dados["pode_salvar"] else None
        self._vencer_reinicio()
        dados["reinicio"] = dict(self.reinicio) if dados["pode_salvar"] and self.reinicio else None
        dados["iniciado_em"] = self.iniciado_em  # a página se recarrega quando muda (o observa reiniciou)
        dados["lote_rodando"] = lote_rodando(execs, self.fontes)
        dados["lotes"] = custos_dos_lotes(execs)
        return dados

    def rede_agora(self) -> dict:
        """A situação de agora: o observa aceita a rede (subiu com --rede ou com execucao.rede_observa)? Os
        endereços, pelo nome e pelo IP de agora, só com a rede ligada de verdade."""
        ligada = bool(self.rede)
        nome = nome_da_maquina() if ligada else None
        ip = ip_da_rota_padrao() if ligada else None
        return {"ligada": ligada, "porta": self.porta, "pelo_nome": f"http://{nome}:{self.porta}/" if nome else None,
                "pelo_ip": f"http://{ip}:{self.porta}/" if ip else None}  # fmt: skip

    def firewall(self) -> dict:
        """O firewall deste computador, só leitura. A leitura é lenta: roda em outra thread, pedida só com a aba
        aberta (esta função é chamada pela rota /api/configuracoes), e a rota responde na hora com o último
        resultado, ou {"situacao": "lendo"}. Um resultado vale VALIDADE_FIREWALL_S."""
        if not self.porta:
            return {"situacao": "nao_li", "motivo": "a porta deste observa não é conhecida"}
        with self._firewall_trava:
            velho = self._firewall is None or time.monotonic() - self._firewall_em > VALIDADE_FIREWALL_S
            if velho and not self._firewall_lendo:
                self._firewall_lendo = True
                threading.Thread(target=self._ler_firewall, daemon=True).start()
            return dict(self._firewall) if self._firewall is not None else {"situacao": "lendo"}

    def _op_do_firewall(self) -> dict | None:
        """A liberação em curso ou a última; terminada, a leitura de depois vale como a do firewall."""
        op = self.liberacao.op
        if not op:
            return None
        if op.get("depois") and not op.get("_lida"):
            with self._firewall_trava:
                self._firewall, self._firewall_em = dict(op["depois"]), time.monotonic()
            op["_lida"] = True
        r = {k: v for k, v in op.items() if not k.startswith("_")}
        r["recusado_antes"] = bool(self.porta) and firewall_mod.recusado(int(self.porta))
        return r

    def liberar_firewall(self, corpo: bytes, cliente: str) -> dict:
        """POST /api/firewall (as portas da gravação ficam no Pedido): corpo exatamente {"acao": "liberar"} ou
        {"acao": "liberar_e_marcar_privada"}. Pede a liberação pela janela de administrador do Windows, com o comando
        fixo; uma por vez; só no Windows."""
        try:
            dados = json.loads(corpo.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ErroRota(400, f"corpo não é JSON ({type(e).__name__})") from e
        if not isinstance(dados, dict) or set(dados) != {"acao"} or dados["acao"] not in ("liberar", "liberar_e_marcar_privada"):
            raise ErroRota(400, 'o corpo precisa ser exatamente {"acao": "liberar"} ou {"acao": "liberar_e_marcar_privada"}')
        if sys.platform != "win32":
            raise ErroRota(409, "só no Windows")
        if not self.porta:
            raise ErroRota(409, "a porta deste observa não é conhecida")
        try:
            self.liberacao.iniciar("botão", privada=dados["acao"] == "liberar_e_marcar_privada")
        except ValueError as e:
            raise ErroRota(409, str(e)) from e
        return {"firewall_op": self._op_do_firewall(), "firewall": self.firewall()}

    def _ler_firewall(self) -> None:
        try:
            r = ler_firewall(int(self.porta), os.getpid())
        except Exception as e:  # noqa: BLE001 (a tela diz o motivo)
            r = {"situacao": "nao_li", "motivo": f"{type(e).__name__}: {e}"}
        with self._firewall_trava:
            self._firewall, self._firewall_em, self._firewall_lendo = r, time.monotonic(), False

    def salvar(self, corpo: bytes) -> dict:
        """Grava o aviso e a parada (as portas de cliente, Origin, tipo e tamanho ficam no Pedido)."""
        if self.bridge_yaml is None:
            raise ErroRota(404, "este observa não tem bridge.yaml (aba Configurações indisponível)")
        try:
            feito = ajustes.gravar(self.bridge_yaml, ajustes.pedido_valido(corpo))
        except ajustes.ErroAjuste as e:
            raise ErroRota(e.status, e.motivo) from e
        rede = (feito.get("para") or {}).get("rede")
        if isinstance(rede, bool):
            feito["reinicio"] = self._reiniciar_pela_rede(rede)
        return feito

    def _reiniciar_pela_rede(self, rede: bool) -> dict | None:
        """A rede salva (só deste computador: a rota de gravação tem a guarda). Diferente da de agora: o observa
        reinicia sozinho para valer, pelo caminho da aba Upgrade. Ligada com a porta fechada: primeiro a janela do
        Windows (recusada antes, não pede), depois o reinício, aceita ou recusada. Sem o reinício (nos testes, ou sem o
        start.ps1): None, e a tela mostra o comando. Um reinício por vez."""
        pedir = self.pedir_firewall and sys.platform == "win32" and bool(self.porta) and rede
        if not self.reiniciar_ao_salvar or self.bridge_yaml is None or rede == self.rede:
            if pedir:  # sem reinício, a liberação ao salvar a rede ligada segue como antes
                try:
                    self.liberacao.iniciar("ao salvar", so_se_fechado=True)
                except ValueError:
                    pass
            return None
        raiz = self.bridge_yaml.resolve().parent
        self._vencer_reinicio()
        with self._reinicio_trava:
            op = self.reinicio
            if op and op.get("etapa") in ("conferindo_firewall", "reiniciando"):
                return dict(op)
            op = self.reinicio = {"etapa": "conferindo_firewall" if pedir else "reiniciando", "rede": rede,
                                  "hora": _agora_iso(), "motivo": None, "pid": None}  # fmt: skip
            self._reinicio_desde = None  # o prazo conta de quando este for lançado
        if not (raiz / "start.ps1").is_file():
            op.update(etapa="falhou", motivo=f"não achei o start.ps1 em {raiz}")
            return dict(op)
        threading.Thread(target=self._reiniciar, args=(op, raiz, pedir), name="observa-reiniciar", daemon=True).start()
        return dict(op)

    def _reiniciar(self, op: dict, raiz: Path, pedir: bool) -> None:
        if pedir:
            try:
                self.liberacao.iniciar("ao salvar", so_se_fechado=True)
            except ValueError:
                pass  # já havia uma em curso: espera ela
            self.liberacao.esperar(firewall_mod.LIMITE_PEDIDO_S + 30)
        op["etapa"] = "reiniciando"
        try:
            saida = raiz / ajustes.PASTA_BACKUP / "reinicio.log"
            saida.parent.mkdir(parents=True, exist_ok=True)
            with self._reinicio_trava:
                self._reinicio_desde, self._reinicio_log = time.monotonic(), saida
            op["pid"] = self.lancar_reinicio(raiz, saida)
        except Exception as e:  # noqa: BLE001 (a tela diz por que não reiniciou, com o comando)
            op.update(etapa="falhou", motivo=f"o reinício não começou ({type(e).__name__}: {e})")

    def _vencer_reinicio(self) -> None:
        """O reinício lançado que não derrubou este observa no prazo: vira "falhou", com o motivo, e libera o próximo."""
        with self._reinicio_trava:
            op, desde = self.reinicio, self._reinicio_desde
            if not op or op.get("etapa") != "reiniciando" or desde is None:
                return
            if time.monotonic() - desde <= self.prazo_reinicio_s:
                return
            log = f"; a saída está em {self._reinicio_log}" if self._reinicio_log else ""
            op.update(etapa="falhou", motivo=f"passaram {round(self.prazo_reinicio_s)} s e este observa seguiu no ar, o mesmo{log}")
            self._reinicio_desde = None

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

    # ── a aba Upgrade ──

    def _update_base(self) -> tuple[Path, Path, dict]:
        """(pasta do auto-bridge, x_backup\\observa dela, bridge.yaml lido)."""
        if self.bridge_yaml is None:
            raise ErroRota(404, "este observa não tem bridge.yaml (aba Upgrade indisponível)")
        try:
            dados = yaml.safe_load(self.bridge_yaml.read_bytes())
        except (OSError, yaml.YAMLError) as e:
            raise ErroRota(422, f"não consegui ler o bridge.yaml ({type(e).__name__})") from e
        raiz = self.bridge_yaml.resolve().parent
        pasta = raiz / ajustes.PASTA_BACKUP
        if self.vigia is None:
            self.vigia = atualizacao.Vigia(pasta)
        return raiz, pasta, _dict(dados)

    def update(self, cliente: str) -> dict:
        """GET /api/atualizacao. Só numa cópia instalada num projeto (projeto.pasta "..", a regra do update.ps1): na
        oficina e no modelo, diz que aqui não se atualiza por esse caminho, e nenhuma consulta sai. Sem bridge.yaml, o
        mesmo, com o motivo (a página pede esta rota ao abrir, pelo sino: um 404 viraria erro no console)."""
        if self.bridge_yaml is None:
            return {"versao": None, "pode_mexer": False, "iniciado_em": self.iniciado_em, "copia": False,
                    "motivo": "Este observa não tem bridge.yaml: aqui não se atualiza por esse caminho."}  # fmt: skip
        raiz, pasta, dados = self._update_base()
        versao = dados.get("versao_metodo")
        versao = None if versao is None else str(versao)
        base = {"versao": versao, "pode_mexer": cliente_deste_computador(cliente), "iniciado_em": self.iniciado_em}
        if _dict(dados.get("projeto")).get("pasta") != "..":
            return {**base, "copia": False,
                    "motivo": "Esta pasta é a do próprio auto-bridge (o modelo ou a oficina), e não a de um projeto: aqui não se atualiza por esse caminho. No modelo, a versão nova chega pelo git pull."}  # fmt: skip
        ligada = atualizacao.consulta_ligada(pasta)
        consulta = self.vigia.ver(ligada)
        sit = atualizacao.situacao(consulta, versao)
        consulta["novidades"] = atualizacao.novidades_desde(consulta.get("novidades"), versao)
        sprints = [{"projeto": s["projeto"], "execucao": s["execucao"]} for s in self._sprints_agora(raiz)]
        return {**base, "copia": True, "consulta": consulta, **sit, "sprints": sprints, "andamento": self._andamento(raiz, pasta)}

    def _andamento(self, raiz: Path, pasta: Path) -> dict | None:
        """O andamento do processo da atualização, com o "Falta só você" no pronto: o soul.md da cópia (só se o texto
        mudou) e o pedido de handoff (com as opções novas só se a versão instalada as traz)."""
        a = atualizacao.ler_andamento(pasta, vivo=self.processo_vivo)
        if a is None:
            return None
        if a.get("instalada"):
            f = a["fim"] = _dict(a.get("fim"))
            f["pedido"] = atualizacao.pedido_de_handoff(a.get("de"), a.get("para"), f.get("campos_novos"))
            f["soul"] = None
            if f.get("soul_mudou"):
                try:
                    f["soul"] = (raiz / "bridge-notes" / "soul.md").read_text(encoding="utf-8-sig")
                except (OSError, UnicodeDecodeError):
                    f["soul"] = None
        return a

    def _sprints_agora(self, raiz: Path, *, ja: bool = False) -> list[dict]:
        """As Sprints rodando neste computador, lidas no máximo a cada 10 s (a página pede a cada 2 s); ja=True lê
        agora (antes de atualizar). Sem conseguir ler, a lista vazia: quem atualiza confere de novo."""
        if not ja and self._sprints is not None and time.monotonic() - self._sprints[0] < 10:
            return self._sprints[1]
        try:
            lista = self.sprints_rodando(raiz)
        except Exception:  # noqa: BLE001 (o registro ilegível não derruba a aba)
            lista = []
        self._sprints = (time.monotonic(), lista)
        return lista

    def mexer_update(self, corpo: bytes) -> dict:
        """POST /api/atualizacao (as portas de cliente, Origin, tipo e tamanho ficam no Pedido). O corpo é exatamente
        um destes: {"acao": "conferir"}, {"acao": "consulta", "ligada": true|false}, {"acao": "atualizar"} ou
        {"acao": "reiniciar"}. Um pedido por vez; atualizar e reiniciar iniciam o processo da atualização (o
        atualizar.py, fora do observa) e nunca dois ao mesmo tempo."""
        try:
            d = json.loads(corpo.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ErroRota(400, f"corpo não é JSON ({type(e).__name__})") from e
        acao = d.get("acao") if isinstance(d, dict) else None
        campos = {"conferir": {"acao"}, "consulta": {"acao", "ligada"}, "atualizar": {"acao"}, "reiniciar": {"acao"}}
        if acao not in campos or set(d) != campos[acao]:
            raise ErroRota(400, "pedido que a aba Upgrade não conhece")
        if acao == "consulta" and not isinstance(d["ligada"], bool):
            raise ErroRota(400, "ligada precisa ser true ou false")
        raiz, pasta, dados = self._update_base()
        if _dict(dados.get("projeto")).get("pasta") != "..":
            raise ErroRota(409, "esta pasta é a do próprio auto-bridge: aqui não se atualiza por esse caminho")
        if not self._update_trava.acquire(blocking=False):
            raise ErroRota(409, "outro pedido da aba Upgrade está em curso: espere ele terminar")
        try:
            if acao == "consulta":
                atualizacao.gravar_estado(pasta, consulta=d["ligada"])
                return {"feito": acao, "ligada": d["ligada"]}
            if acao in ("atualizar", "reiniciar"):
                return {"feito": acao, "andamento": self._iniciar_atualizacao(raiz, pasta, acao, dados)}
            return {"feito": acao, "consulta": self.vigia.de_novo(atualizacao.consulta_ligada(pasta))}
        except atualizacao.ErroAtualizacao as e:
            raise ErroRota(e.status, e.motivo) from e
        except OSError as e:
            raise ErroRota(500, f"não consegui gravar em {ajustes.PASTA_BACKUP} ({type(e).__name__})") from e
        finally:
            self._update_trava.release()

    def _iniciar_atualizacao(self, raiz: Path, pasta: Path, acao: str, dados: dict) -> dict:
        """Inicia o atualizar.py fora do observa (com a trava da aba já pega). atualizar: a lista inteira; reiniciar:
        só as etapas do reinício, numa atualização já instalada, a partir da que parou."""
        a = atualizacao.ler_andamento(pasta, vivo=self.processo_vivo)
        if a is not None and a["estado"] in ("iniciando", "rodando"):
            raise ErroRota(409, "a atualização já está rodando: acompanhe por esta aba")
        desde = None
        if acao == "reiniciar":
            if a is None or not a.get("instalada") or a["estado"] == "pronto":
                raise ErroRota(409, "não há atualização instalada esperando o reinício")
            k = a.get("etapa") if isinstance(a.get("etapa"), int) else 0
            desde = atualizar.CHAVES[max(k, atualizar.PRIMEIRA_DO_REINICIO)] if k < len(atualizar.CHAVES) else "observa"
        sprints = self._sprints_agora(raiz, ja=True)
        if sprints and acao == "atualizar":
            nomes = ", ".join(sorted({s["projeto"] for s in sprints}))
            raise ErroRota(409, f"há uma Sprint rodando ({nomes}): espere ela terminar")
        para = _dict(self.vigia.resposta(atualizacao.ler_estado(pasta), True) if self.vigia else {}).get("publicada")
        id_ = datetime.now().strftime("%Y%m%d-%H%M%S")
        estado = pasta / atualizacao.PASTA_DO_ANDAMENTO
        try:
            codigo = copiar_o_processo(PASTA.parent, estado / "codigo")
            if desde is None:
                versao = dados.get("versao_metodo")
                inicial = {"versao": 1, "id": id_, "pid": None, "inicio": None, "comecou_em": _agora_iso(), "de": None if versao is None else str(versao),
                           "para": para or "?", "estado": "iniciando", "etapa": 0, "etapas": atualizar.etapas_novas(para or "?"), "motivo": None,
                           "acao": None, "voltou": False, "instalada": False, "commit": None, "fim": None, "fim_em": None}  # fmt: skip
            else:
                inicial = {**a, "id": id_, "estado": "iniciando", "motivo": None, "acao": None}
                inicial.pop("vale", None), inicial.pop("parou_em", None)
            inicial["atualizado_em"] = _agora_iso()
            atualizacao.gravar_json(estado / atualizacao.ARQ_ANDAMENTO, inicial)
        except OSError as e:
            raise ErroRota(500, f"não consegui preparar o processo em {ajustes.PASTA_BACKUP}\\{atualizacao.PASTA_DO_ANDAMENTO} ({type(e).__name__})") from e
        python = raiz / "tools-bridge" / ".venv" / "Scripts" / "python.exe"
        comando = [str(python if python.is_file() else Path(sys.executable)), str(codigo / "observa" / "atualizar.py"), "--copia", str(raiz), "--id", id_]
        comando += ["--desde", desde] if desde else (["--para", para] if para else [])
        try:
            pid, inicio = self.lancar_processo(comando, raiz, estado / atualizar.ARQ_SAIDA)
        except Exception as e:  # noqa: BLE001 (a tela diz por que não começou)
            falhou = {**inicial, "estado": "falha", "motivo": f"O processo da atualização não começou ({type(e).__name__}: {e}).",
                      "acao": "Tente de novo; se repetir, atualize pelo comando do guia 04.", "voltou": not inicial.get("instalada"), "fim_em": _agora_iso()}  # fmt: skip
            atualizacao.gravar_json(estado / atualizacao.ARQ_ANDAMENTO, falhou)
            raise ErroRota(500, falhou["motivo"]) from e
        atual = atualizacao.ler_andamento(pasta, vivo=self.processo_vivo) or inicial
        if atual.get("id") == id_ and atual.get("pid") is None:
            atual = {**atual, "pid": pid, "inicio": inicio, "atualizado_em": _agora_iso()}
            atual.pop("vale", None), atual.pop("parou_em", None)
            atualizacao.gravar_json(estado / atualizacao.ARQ_ANDAMENTO, atual)  # o "iniciando" com o processo, até ele gravar o dele
        return {"id": id_, "pid": pid, "desde": desde}

    def saude(self) -> dict:
        """A identidade deste servidor, para o lançador conferir antes de parar o processo."""
        vista = None if self._pagina_vista is None else max(0, int(time.monotonic() - self._pagina_vista))
        return {"app": "observa", "projeto": self.projeto, "pid": os.getpid(), "iniciado_em": self.iniciado_em,
                "porta": self.porta, "rede": self.rede, "pagina_vista_ha_s": vista}  # fmt: skip

    def _id(self, bruto: str) -> str:
        if not _RX_ID.match(bruto):
            raise ErroRota(400, "id inválido: só letras, números, '-' e '_'")
        if not (self.fontes.placares / f"{bruto}.json").is_file():
            raise ErroRota(404, f"nenhuma Métrica gravada com o id {bruto}")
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
        """Os pontos do lote do placar, o histórico do O2, a versão do plano (O1, da linha DET do bilhete do chat
        do lote) e o resultado da revisão (O5, da execução mais recente do lote, como nas abas Ciclo e Ao vivo)."""
        p = self._placar(id_)
        ex = _dict(p.get("execucao"))
        ponte_md = self.fontes.ponte()
        execs = execucoes(self.fontes, self.vivo)
        lote = (str(ex["etapa"]), str(ex["lote"])) if ex.get("etapa") and ex.get("lote") is not None else None
        chat = _bilhetes_do_lote(ponte_md, *lote)[0] if lote and ponte_md is not None else None
        ultima = next((x for x in reversed(execs) if lote and _lote_de(x) == lote), None)
        rev = revisao(ultima, execs, self.fontes.revisao)
        if rev.get("valida"):
            rev["resultado"] = resultado_da_revisao(rev)
        return {
            "id": id_,
            "etapa": ex.get("etapa"),
            "lote": ex.get("lote"),
            "etapas": pontos(p, ponte_md, rev),
            "historico": historico(id_, self.placares(), encadeadas(execs)),
            "det": det_do_lote(chat) if ponte_md is not None else {"versao": None, "linha": None, "motivo": "ponte.md não encontrado"},
            "revisao": rev,
        }

    def _chave_do_historico(self) -> tuple:
        """O que muda o histórico: a lista dos placares e das revisões (nome, data e tamanho), o ponte.md (data e
        tamanho) e os nomes das pastas de execução. Só stat e listagem: barato a cada 2 s."""
        f = self.fontes

        def lista(pasta: Path) -> tuple:
            try:
                return tuple((e.name, e.stat().st_mtime_ns, e.stat().st_size) for e in sorted(os.scandir(pasta), key=lambda e: e.name)
                             if e.is_file() and e.name.endswith(".json"))  # fmt: skip
            except OSError:
                return ()

        try:
            st = f.ponte_md.stat()
            ponte_md = (st.st_mtime_ns, st.st_size)
        except OSError:
            ponte_md = None
        try:
            nomes = tuple(sorted(e.name for e in os.scandir(f.execucoes) if e.is_dir()))
        except OSError:
            nomes = ()
        return (lista(f.placares), lista(f.revisoes), ponte_md, nomes)

    def _horas_dos_commits(self, hashes: set[str]) -> dict[str, str]:
        """hash curto → hora do commit, pelo git da pasta de notas, só para os hashes que ainda não conhece (um git
        log só). Git ausente ou com erro: os que faltam ficam sem hora (a Sprint não entra na previsão)."""
        faltam = {h for h in hashes if h and h not in self._horas}
        if faltam:
            try:
                r = subprocess.run(["git", "log", "--all", "--format=%H%x09%cI"], cwd=self.fontes.notas,
                                   capture_output=True, text=True, timeout=TIMEOUT_PROCESSO_S, encoding="utf-8",
                                   errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))  # fmt: skip
                por7: dict[str, list[tuple[str, str]]] = {}
                for linha in r.stdout.splitlines():
                    cheio, _, hora = linha.partition("\t")
                    por7.setdefault(cheio[:7], []).append((cheio, hora.strip()))
                novas = dict(self._horas)
                for h in faltam:
                    achado = next((hora for cheio, hora in por7.get(h[:7], []) if cheio.startswith(h)), None)
                    if achado:
                        novas[h] = achado
                self._horas = novas  # trocado inteiro: as threads do servidor leem sem trava
            except (OSError, subprocess.SubprocessError):
                pass
        return self._horas

    def historico(self, execs: list[dict] | None = None) -> dict:
        """O histórico das Sprints (historico_das_sprints), guardado e refeito só quando uma fonte muda (placares,
        revisões, ponte.md ou uma pasta de execução nova): a aba Ao vivo pede a cada 2 s."""
        chave = self._chave_do_historico()
        guardado = self._historico
        if guardado is not None and guardado[0] == chave:
            return guardado[1]
        with self._historico_trava:
            guardado = self._historico
            if guardado is not None and guardado[0] == chave:
                return guardado[1]
            f = self.fontes
            execs = execucoes(f, self.vivo) if execs is None else execs
            placares: dict[str, dict] = {}
            for arq in f.arquivos_de_placar():
                try:
                    placares[arq.stem] = f.placar(arq.stem)
                except (OSError, ValueError):
                    continue
            hashes = {str(it.get("hash")) for p in placares.values() for it in (p.get("itens") or [])
                      if isinstance(it, dict) and it.get("hash") and not it.get("hora")}  # fmt: skip
            revisoes = {x["id"]: f.revisao(x["id"]) for x in execs if x.get("fonte") == "placar"}
            desde = None
            for x in execs:
                vel = _dict(placares.get(x["id"], {}).get("velocidade"))
                if vel.get("medido") and _lote_de(x):
                    desde = _lote_de(x)
                    break
            if desde is None:  # a primeira execução com a medida no estado.json (a Sprint que roda, por exemplo)
                for id_, est in f.estados():
                    if isinstance(est, dict) and isinstance(est.get("velocidade"), dict) and est.get("etapa") and est.get("lote") is not None:
                        desde = (str(est["etapa"]), str(est["lote"]))
                        break
            try:
                todos = _bilhetes(f.ponte())
            except (OSError, UnicodeDecodeError):
                todos = []
            dados = historico_das_sprints(execs, placares, todos, revisoes, self._horas_dos_commits(hashes), desde)
            self._historico = (chave, dados)
            return dados

    def _sprint_rodando(self) -> dict | None:
        rodando = [x for x in execucoes(self.fontes, self.vivo) if x.get("estado") == "rodando" and not x.get("parou")]
        return rodando[-1] if rodando else None

    def _nome_da_sprint_rodando(self) -> str | None:
        roda = self._sprint_rodando()
        return linha_fixa.nome_na_tela(roda.get("etapa"), roda.get("lote")) if roda else None

    def desempenho(self, cliente: str) -> dict:
        """GET /api/desempenho: o cartão Este computador. A medida (a mais nova entre a gravada no começo de uma Sprint e
        a medida curta feita aqui), a situação (normal, lenta ou sem medida), a operação em curso ou a última (medir,
        ajustar, desfazer), quantos programas estão na lista do ajuste, se há Sprint rodando (o Ajustar espera) e a
        solução de problemas, quando conferida. Os botões só valem no computador onde o observa roda."""
        c = self.computador
        medida = computador.mais_nova(computador.medida_do_estado(self.fontes.estados()), c.medida_local)
        if medida and medida.get("sprint"):
            medida = {**medida, "sprint": linha_fixa.nome_na_tela(*medida["sprint"])}
        roda = self._sprint_rodando()
        situacao = "sem_medida" if not medida or not medida.get("medido") else "lenta" if computador.lenta(medida) else "normal"
        return {
            "windows": sys.platform == "win32",
            "pode_mexer": cliente_deste_computador(cliente),
            "medida": medida,
            "situacao": situacao,
            "razao_aviso": computador.RAZAO_AVISO,
            "operacao": dict(c.op) if c.op else None,
            "ajustados": len(computador.ajustados()),
            "sprint_rodando": linha_fixa.nome_na_tela(roda.get("etapa"), roda.get("lote")) if roda else None,
            "problemas": c.problemas,
            "fonte": "o campo velocidade do estado.json (medido no começo de cada Sprint) ou a medida curta feita aqui; a lista "
                     "e o resultado do desempenho.ps1 em %LOCALAPPDATA%\\auto-bridge\\",
        }  # fmt: skip

    def mexer_desempenho(self, corpo: bytes, cliente: str) -> dict:
        """POST /api/desempenho (as portas da gravação ficam no Pedido): corpo exatamente {"acao": medir, conferir, ajustar
        ou desfazer}. Ajustar e desfazer só sem Sprint rodando, no Windows, uma operação por vez."""
        try:
            dados = json.loads(corpo.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ErroRota(400, f"corpo não é JSON ({type(e).__name__})") from e
        if not isinstance(dados, dict) or set(dados) != {"acao"} or dados["acao"] not in computador.ACOES:
            raise ErroRota(400, 'o corpo precisa ser exatamente {"acao": "medir", "conferir", "ajustar" ou "desfazer"}')
        acao = dados["acao"]
        if sys.platform != "win32":
            raise ErroRota(409, "só no Windows")
        c = self.computador
        if acao == "conferir":
            c.conferir_agora()
            return self.desempenho(cliente)
        if acao in computador.ACOES_ADMIN:
            roda = self._sprint_rodando()
            if roda:
                raise ErroRota(409, f"há uma Sprint rodando ({linha_fixa.nome_na_tela(roda.get('etapa'), roda.get('lote'))}): o "
                                    "ajuste muda os programas que ela usa; espere ela terminar")  # fmt: skip
        antes = self.desempenho(cliente)["medida"]
        try:
            c.iniciar(acao, antes, rodando=self._nome_da_sprint_rodando)
        except ValueError as e:
            raise ErroRota(409, str(e)) from e
        return self.desempenho(cliente)

    def ler_cards(self):
        """ids → {id: card ou None}: só os cards citados, no quadro de kanban.pasta (quadro.ler_cards_citados);
        None quando este observa não sabe o quadro."""
        if self.quadro_pasta is None:
            return None
        return lambda ids: quadro.ler_cards_citados(self.quadro_pasta, ids)

    def ciclo(self, execs: list[dict] | None = None) -> dict:
        f = self.fontes
        execs = execucoes(f, self.vivo) if execs is None else execs
        return ciclo(f.ponte(), f.andamento(), execs, f.cartoes(), self.ler_cards(), self.kanban_etapas.get("entregue"),
                     f.revisao)

    def bilhete(self, consulta: str) -> dict:
        """GET /api/bilhete, só leitura, pedida só no clique: o texto inteiro do bilhete do chat do lote que as abas
        Ciclo e Ao vivo mostram (a regra de lote_e_bilhete, a mesma da função ciclo()), como está no ponte.md. Não
        aceita caminho, lote nem número: qualquer consulta → 400. ponte.md ausente, sem o bilhete ou ilegível agora
        → recusa com o motivo (404, 404 e 503), nunca erro interno."""
        if consulta:
            raise ErroRota(400, "a rota /api/bilhete não aceita consulta: é sempre o bilhete da Sprint mostrada")
        f = self.fontes
        try:
            ponte_md = f.ponte()
        except (OSError, UnicodeDecodeError) as e:
            raise ErroRota(503, f"não li o ponte.md agora ({type(e).__name__}); tente de novo em instantes") from e
        if ponte_md is None:
            raise ErroRota(404, "ponte.md não encontrado")
        _, lote, chat = lote_e_bilhete(_bilhetes(ponte_md), execucoes(f, self.vivo))
        if chat is None:
            raise ErroRota(404, resumo_do_bilhete(ponte_md, None, lote)["motivo"])
        texto, completo = bilhete_inteiro(ponte_md, chat)
        etapa, n_lote, _ = chat.etapa_lote()
        return {"etapa": etapa, "lote": n_lote, "linha": chat.inicio, "completo": completo, "texto": texto,
                "fonte": f"ponte.md, linha {chat.inicio}"}  # fmt: skip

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
        execs = execucoes(f, self.vivo)
        dados = ao_vivo.calcular(id_, estado, texto, f.andamento(), execs, agora, self.vivo,
                                 custo=f.custo(id_) if id_ else None, pedidos=f.pedidos_de_parada(id_) if id_ else None,
                                 deste_computador=cliente_deste_computador(cliente),
                                 tester=f.tester(id_) if id_ else None, parecer=f.parecer(id_) if id_ else None,
                                 fila=f.bilhetes_da_fila(id_), previsao=self.historico(execs))  # fmt: skip
        dados["onde"] = self.onde(execs, dados, texto)
        return dados

    def terminal(self, consulta: str) -> dict:
        """A aba Terminal (cálculo em terminal.py): as linhas de um agente da execução mais recente (a mesma da
        aba Ao vivo), a partir de uma posição. Consulta: agente (desenvolvedor ou revisor), execucao (a que a
        página já mostra) e desde (bytes já lidos dela). Execução nova, ou outra: do começo (recomeco true)."""
        try:
            q = parse_qs(consulta, keep_blank_values=True, strict_parsing=bool(consulta), max_num_fields=10)
        except ValueError as e:
            raise ErroRota(400, f"consulta inválida: {e}") from e
        if set(q) - {"agente", "execucao", "desde"} or any(len(v) != 1 for v in q.values()):
            raise ErroRota(400, "consulta aceita só agente, execucao e desde, uma vez cada")
        agente = q.get("agente", ["desenvolvedor"])[0]
        if agente not in terminal.AGENTES:
            raise ErroRota(400, "agente precisa ser desenvolvedor ou revisor")
        bruto = q.get("desde", ["0"])[0]
        if not (bruto.isascii() and bruto.isdigit()) or len(bruto) > 15:  # só de 0 a 9 (o ² também é isdigit)
            raise ErroRota(400, "desde precisa ser um número inteiro de 0 em diante")
        visto = q.get("execucao", [""])[0]
        if visto and not _RX_ID.match(visto):
            raise ErroRota(400, "execucao inválida: só letras, números, '-' e '_'")
        f = self.fontes
        agora = self.agora() if self.agora else datetime.now().astimezone()
        legiveis = [(i, e) for i, e in f.estados() if isinstance(e, dict)]
        id_, estado = legiveis[-1] if legiveis else (None, None)
        desde = int(bruto) if visto and visto == id_ else 0
        recomeco = bool(visto) and visto != id_
        dados = None
        if id_:
            dados, desde_lido, trocado = f.eventos_desde(id_, desde)
            recomeco, desde = recomeco or trocado, desde_lido
        return terminal.calcular(id_, estado, dados, desde, recomeco, agente, self.vivo,
                                 agora.isoformat(timespec="seconds"))

    def onde(self, execs: list[dict], dados: dict, texto_eventos: str | None) -> dict:
        """O bloco "Onde estamos" da aba Ao vivo: a mesma função ciclo() da aba Ciclo (nenhuma cópia da regra)
        e os textos do ao_vivo.bloco_onde. ponte.md ilegível agora (no meio de uma gravação, por exemplo):
        o bloco sem as etapas, com o motivo; a rota segue respondendo."""
        try:
            c = self.ciclo(execs)
            ausente = self.fontes.ponte() is None
        except (OSError, UnicodeDecodeError) as e:
            return ao_vivo.onde_vazio(f"não li o ponte.md agora ({type(e).__name__}); a tela tenta de novo em 2 s")
        return ao_vivo.bloco_onde(c, dados, ao_vivo.commits_do_texto(texto_eventos), ponte_ausente=ausente)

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
        pedir = ponte.pedir_parada_no_item if modo == "item" else ponte.pedir_parada_agora
        if execucao != atual:  # no intervalo da fila, a ponte aceita (o pedido fica para a fila ou vai ao lote seguinte)
            try:
                return pedir(execucao, base=self.fontes.execucoes)
            except ponte.ErroPonte as e:
                raise ErroRota(409, f"a execução {execucao} não está rodando" + (f" (a que roda é {atual})" if atual else " (nenhuma roda agora)")) from e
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

    def rota(self, caminho: str, cliente: str = "", consulta: str = "") -> tuple[str, bytes]:
        if caminho == "/api/terminal":
            return _json(self.terminal(consulta))
        if caminho == "/api/backlog":
            return _json(self.backlog())
        if caminho == "/api/configuracoes":
            return _json(self.configuracoes(cliente))
        if caminho == ROTA_UPDATE:
            return _json(self.update(cliente))
        if caminho == ROTA_DESEMPENHO:
            return _json(self.desempenho(cliente))
        if caminho == "/":
            return "text/html; charset=utf-8", self.pagina
        if caminho == "/api/placares":
            return _json(self.placares())
        if caminho == "/api/ciclo":
            execs = execucoes(self.fontes, self.vivo)
            dados = self.ciclo(execs)
            dados["historico"] = self.historico(execs)
            return _json(dados)
        if caminho == "/api/bilhete":
            return _json(self.bilhete(consulta))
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


def _agora_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def copiar_o_processo(tools: Path, destino: Path) -> Path:
    """Copia os .py de tools-bridge\\observa e tools-bridge\\ponte para `destino` (a mesma arrumação): o processo da
    atualização roda dessa cópia, e a troca dos arquivos da cópia instalada não mexe no código que está rodando."""
    import shutil

    for sub in ("observa", "ponte"):
        alvo = destino / sub
        if alvo.exists():
            shutil.rmtree(alvo)
        alvo.mkdir(parents=True)
        for arq in (tools / sub).glob("*.py"):
            shutil.copy2(arq, alvo / arq.name)
    return destino


def lancar_reinicio(raiz: Path, saida: Path) -> int:
    """O reinício do observa ao salvar a rede: o start.ps1 restart da pasta do auto-bridge, por um processo que nasce
    fora do observa e do grupo do Claude Desktop (grupo.iniciar, o caminho da aba Upgrade), sem janela e sem pedir a
    janela de administrador (o observa já pediu antes). A porta pode demorar a soltar: se o restart não subir o
    observa, tenta o start mais duas vezes, 3 s depois de cada falha. A saída fica em `saida`."""
    import grupo

    ps = f'powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{raiz / "start.ps1"}"'
    espera = "ping -n 4 127.0.0.1 >nul"
    de_novo = f'({espera} & {ps} start --sem-navegador >> "{saida}" 2>&1)'
    linha = f'{ps} restart --sem-navegador > "{saida}" 2>&1 || {de_novo} || {de_novo}'
    cmd = os.environ.get("ComSpec") or "cmd.exe"
    amb = {**os.environ, "AUTO_BRIDGE_FORA_DO_GRUPO": "1", "AUTO_BRIDGE_SEM_PEDIDO_ADMIN": "1", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    return grupo.iniciar(f'"{cmd}" /d /s /c "{linha}"', raiz, amb).pid


def lancar_processo(comando: list[str], pasta: Path, saida: Path) -> tuple[int, float | None]:
    """Inicia `comando` fora do observa e do grupo do Claude Desktop (grupo.iniciar: Win32_Process.Create), sem
    janela, com a saída num arquivo (pelo cmd /c, para o erro de antes do processo começar a gravar ficar
    guardado). Fechar a página ou reiniciar o observa não o para."""
    import grupo

    linha = subprocess.list2cmdline(comando) + f' > "{saida}" 2>&1'
    cmd = os.environ.get("ComSpec") or "cmd.exe"
    amb = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    r = grupo.iniciar(f'"{cmd}" /d /s /c "{linha}"', pasta, amb)
    return r.pid, r.inicio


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
    if not sep or not (p.isascii() and p.isdigit()) or int(p) != porta:  # só de 0 a 9 (o ² também é isdigit)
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
ROTA_UPDATE = "/api/atualizacao"  # GET e POST: a aba Upgrade
ROTA_DESEMPENHO = "/api/desempenho"  # GET e POST: o cartão Este computador (medir, conferir, ajustar e desfazer)
ROTA_FIREWALL = "/api/firewall"  # POST: o botão Liberar do bloco Acesso pela rede (a janela de administrador do Windows)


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
        partes = urlsplit(self.path)
        caminho = partes.path
        try:
            tipo, corpo = self.server.observa.rota(caminho, self.client_address[0], partes.query)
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
        if urlsplit(self.path).path == ROTA_FIREWALL:
            self._enviar(405, *_json({"erro": f"método {self.command} não permitido: só POST"}), {"Allow": "POST"})  # fmt: skip
            return
        if urlsplit(self.path).path in (ROTA_GRAVA, ROTA_UPDATE, ROTA_DESEMPENHO):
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
        tamanho = (self.headers.get("Content-Length") or "").strip()
        if not (tamanho.isascii() and tamanho.isdigit()):  # só de 0 a 9 (o ² também é isdigit)
            return 413, "corpo sem tamanho (Content-Length): recusado"
        if int(tamanho) > ajustes.CORPO_MAXIMO:
            return 413, f"corpo acima de {ajustes.CORPO_MAXIMO // 1024} KB: recusado"
        return None

    def _descartar_corpo(self, limite: int = 65536) -> None:
        """Lê e joga fora o corpo recusado de tamanho conhecido (até `limite`): fechar sem ler faz o
        Windows anular a conexão, e o navegador veria erro de rede em vez do motivo."""
        tamanho = (self.headers.get("Content-Length") or "").strip()
        if not (tamanho.isascii() and tamanho.isdigit()) or int(tamanho) > limite:  # só de 0 a 9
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
        if caminho == ROTA_UPDATE:
            self._pedido_da_aba_update()
            return
        if caminho == ROTA_DESEMPENHO:
            self._pedido_do_desempenho()
            return
        if caminho == ROTA_FIREWALL:
            self._pedido_do_firewall()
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
        for nome, campo in feito["campos"].items():
            if feito["backup"] is None:
                break
            if feito["de"][nome] != feito["para"][nome] or campo.startswith("custo."):
                self.log_message("gravado %s: de %s para %s", campo, json.dumps(feito["de"][nome]), json.dumps(feito["para"][nome]))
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

    def _pedido_da_aba_update(self) -> None:
        """POST /api/atualizacao: as mesmas portas da gravação. Todo pedido vai para o log, sem o corpo."""
        if not self._guarda():
            self.log_message("update recusado: guarda de Host e cliente")
            return
        r = self._recusa_da_gravacao()
        if r is not None:
            self.close_connection = True
            self._descartar_corpo()
            self.log_message("update recusado: %s %s", r[0], r[1])
            self._enviar(r[0], *_json({"erro": r[1]}))
            return
        corpo = self.rfile.read(int(self.headers["Content-Length"]))
        try:
            feito = self.server.observa.mexer_update(corpo)
        except ErroRota as e:
            self.log_message("update recusado: %s %s", e.status, e.motivo)
            self._enviar(e.status, *_json({"erro": e.motivo}))
            return
        except Exception as e:  # noqa: BLE001 (erro visível, servidor de pé)
            self.log_message("update com erro: %s: %s", type(e).__name__, e)
            self._enviar(500, *_json({"erro": f"{type(e).__name__}: {e}"}))
            return
        self.log_message("update: %s", feito["feito"])
        self._enviar(200, *_json(feito))

    def _pedido_do_firewall(self) -> None:
        """POST /api/firewall: as mesmas portas da gravação (só deste computador, Origin, tipo e tamanho), como o Parar.
        Todo pedido, aceito ou recusado, vai para o log."""
        if not self._guarda():
            self.log_message("firewall recusado: guarda de Host e cliente")
            return
        r = self._recusa_da_gravacao()
        if r is not None:
            self.close_connection = True
            self._descartar_corpo()
            self.log_message("firewall recusado: %s %s", r[0], r[1])
            self._enviar(r[0], *_json({"erro": r[1]}))
            return
        corpo = self.rfile.read(int(self.headers["Content-Length"]))
        try:
            feito = self.server.observa.liberar_firewall(corpo, self.client_address[0])
        except ErroRota as e:
            self.log_message("firewall recusado: %s %s", e.status, e.motivo)
            self._enviar(e.status, *_json({"erro": e.motivo}))
            return
        except Exception as e:  # noqa: BLE001 (erro visível, servidor de pé)
            self.log_message("firewall com erro: %s: %s", type(e).__name__, e)
            self._enviar(500, *_json({"erro": f"{type(e).__name__}: {e}"}))
            return
        self.log_message("firewall: liberar pedido (%s)", (feito.get("firewall_op") or {}).get("etapa"))
        self._enviar(200, *_json(feito))

    def _pedido_do_desempenho(self) -> None:
        """POST /api/desempenho: as mesmas portas da gravação (só deste computador, Origin, tipo e tamanho). Todo pedido,
        aceito ou recusado, vai para o log."""
        if not self._guarda():
            self.log_message("desempenho recusado: guarda de Host e cliente")
            return
        r = self._recusa_da_gravacao()
        if r is not None:
            self.close_connection = True
            self._descartar_corpo()
            self.log_message("desempenho recusado: %s %s", r[0], r[1])
            self._enviar(r[0], *_json({"erro": r[1]}))
            return
        corpo = self.rfile.read(int(self.headers["Content-Length"]))
        try:
            feito = self.server.observa.mexer_desempenho(corpo, self.client_address[0])
        except ErroRota as e:
            self.log_message("desempenho recusado: %s %s", e.status, e.motivo)
            self._enviar(e.status, *_json({"erro": e.motivo}))
            return
        except Exception as e:  # noqa: BLE001 (erro visível, servidor de pé)
            self.log_message("desempenho com erro: %s: %s", type(e).__name__, e)
            self._enviar(500, *_json({"erro": f"{type(e).__name__}: {e}"}))
            return
        op = feito.get("operacao") or {}
        self.log_message("desempenho: %s (%s)", op.get("acao") or "conferir", op.get("etapa") or "feito")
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
    if pid is None or not (pid.isascii() and pid.isdigit()):  # só de 0 a 9 (o ² também é isdigit)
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
                   quadro_pasta=cfg.kanban_pasta, raiz_projeto=cfg.raiz_projeto, kanban_etapas=cfg.kanban_etapas), cfg  # fmt: skip


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    p = argparse.ArgumentParser(prog="observa.py", description="O observa: web local (grava só o bridge.yaml: custo, ajudantes e rede, pela aba Configurações).")
    p.add_argument("--bridge-yaml", help="bridge.yaml (padrão: o da raiz do auto-bridge)")
    p.add_argument("--porta", type=int, help="porta (padrão: execucao.porta_observa do bridge.yaml)")
    p.add_argument("--rede", action="store_true", help="ouve em 0.0.0.0 para a rede local (de outro aparelho, só leitura)")
    args = p.parse_args(argv)
    try:
        observa, cfg = montar(Path(args.bridge_yaml) if args.bridge_yaml else None)
        porta = args.porta if args.porta is not None else porta_do_bridge_yaml(cfg)
        servidor = criar_servidor(observa, porta, rede=args.rede)
        observa.pedir_firewall = True  # o observa de verdade: ao salvar a rede ligada, pede a liberação do firewall
        observa.reiniciar_ao_salvar = True  # e, ao salvar a rede, reinicia sozinho para valer
    except (configuracao.ErroConfiguracao, ErroObserva, OSError) as e:
        print(f"ERRO  {e}", flush=True)
        return 1
    print(f"observa · {cfg.nome_projeto} · grava só o bridge.yaml (custo, ajudantes e rede), pela aba Configurações, neste computador", flush=True)
    print(f"http://{HOST}:{servidor.server_port}/   (Ctrl+C para parar)", flush=True)
    if args.rede:
        ip = ip_da_rota_padrao()
        print("rede local:", flush=True)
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
