"""
tools-bridge/ponte/executor.py — executor destacado da ponte.

Iniciado pelo servidor da ponte (ponte.lancar_executor) como processo à parte. No Windows, pelo caminho
novo (grupo.py), nasce fora do grupo de processos do Claude Desktop; pela reserva (o jeito antigo), fica nele
e cai numa atualização do Claude Desktop (medido em 30/12/2026). Roda o Claude Code pelo Agent SDK, com o login do dono (assinatura,
nunca a API), cwd na raiz do projeto (projeto.pasta do bridge.yaml) e a mensagem do pedido.json
como pedido; registra tudo na pasta da execução (ver ponte.py). No estado.json, além do estado,
guarda os números do resultado do SDK (custo, tokens, turnos, duração, subtype, modelo) e os
commits do início e do fim; em todo final, grava o placar (tools-bridge/placar/placar.py) em
<bridge-notes>/placares/<id>.json (falha do placar vira evento "aviso", nunca derruba o lote).
Execução que volta vazia (zero turnos no resultado do SDK, sem erro e sem bilhete de volta novo): segue
"esperando resposta", com vazia=true no estado.json e o motivo dizendo que nada foi feito e que a mesma
mensagem pode ser reenviada (MOTIVO_VAZIA_CONTINUACAO ou MOTIVO_VAZIA_ENTREGA); turnos ausentes não contam.

Uso (normalmente só pelo servidor):  python tools-bridge/ponte/executor.py <pasta da execução>
  (pelo caminho novo, a ponte acrescenta --caminho-novo: se a pasta tiver o caminho_novo_cancelado, a ponte já
  desistiu dele e iniciou outro executor como antes, e este sai na hora, sem tocar em nada)

Permissões — equivalentes ao terminal de hoje (Claude Code em modo automático, Shift+Tab):
  - permission_mode="auto": um classificador confere comandos e acessos à rede, como no terminal;
  - setting_sources user, project e local: CLAUDE.md, memória e permissões do projeto valem;
  - allowed_tools só pré-aprova, então o que o lote não usa vai em disallowed_tools
    (BLOQUEADAS; liberar="web" tira WebSearch e WebFetch), e os conectores da conta (Gmail,
    Drive, Chrome…) ficam de fora com strict_mcp_config=True e ENABLE_CLAUDEAI_MCP_SERVERS=false;
  - navegador: --no-chrome por padrão; liberar="navegador" passa --chrome e o evento "inicio"
    confere se o Claude in Chrome apareceu (senão, aviso nos eventos e navegador_disponivel=false).

Nenhuma opção do Agent SDK leva limite de custo (nunca max_budget_usd): o lote nunca é cortado no meio.
O campo custo.freio_lote_usd foi aposentado: com valor no bridge.yaml, o
lote registra um evento "aviso" no começo (configuracao.freio_aposentado) e segue igual; valor inválido
nele não derruba nada.

Parada automática, opcional: com custo.parada_lote_usd ligado (número maior
que zero; nasce desligado), uma vigia confere o custo próprio do contador a cada INTERVALO_PARAR_S (e a
cada commit). Ao chegar no limite (≥), o executor grava o pedido de parar no fim do item no mesmo
arquivo do botão (parar_no_item, criação exclusiva) e o mesmo gancho entrega o recado, uma vez só, com
o limite no texto. Evento "parar" com origem "limite"; no estado.json, parada_origem, limite_atingido_em
e limite_custo_usd; no fim, o motivo "parado pelo limite de US$ X no fim do item k". Pedido do operador
já feito: vale o dele. A ação parar segue valendo depois. Valor inválido, lote sem contador, commit
sem número ou nenhum envio do Claude Code em ESPERA_SEM_NUMERO_S: evento "aviso" ("a parada automática
não vai funcionar neste lote", com o motivo; parada_inativa_motivo no estado.json) e o lote segue sem
parada automática. Numa continuação, o contador é novo: a conta recomeça.

Limites do início do lote: ao começar, o executor lê o aviso (custo.teto_lote_usd)
e a parada (custo.parada_lote_usd) uma vez e grava no estado.json (campo limites_lote,
{"teto_lote_usd": …, "parada_lote_usd": …}). O painel, o placar e a vigia usam o gravado: mudar o
bridge.yaml (pela aba Configurações do observa, por exemplo) com um lote rodando vale só para o
próximo. Execução antiga, sem o campo: teto relido no fim.

bridge.yaml que não carrega: ilegível, campo faltando… a execução termina logo
como "erro", com fim e o motivo inteiro no estado.json e num evento "erro", sem criar o cliente do
modelo. Aviso (custo.teto_lote_usd) inválido não derruba o lote: vira um evento "aviso" com o campo, o
valor e o motivo, e o lote segue sem aviso no placar.

Contador de custo correndo (contador.py): antes de abrir o Claude
Code, o executor abre um receptor em 127.0.0.1 (porta livre, segredo no caminho) e passa o endereço
ao Claude Code por variáveis de ambiente (só no ambiente dele). O custo de cada chamada ao modelo
(evento api_request, subagentes incluídos) vai para custo.json, na pasta da execução. No fim, espera
o último envio, compara com o custo final do SDK (numa continuação, com o custo próprio) e grava a
comparação no custo.json; o placar a lê dali. Receptor que não abre, nenhum evento ou qualquer falha
do contador: aviso com o motivo, e o lote segue igual. Cada evento "commit" leva custo_usd, o acumulado
do contador naquele momento (sem número, null e custo_motivo): o placar tira dele o custo de
cada item e o do fechamento.

Parar no fim do item: ganchos PostToolUse e PostToolUseFailure do Agent
SDK. Com o pedido na pasta (parar_no_item, gravado por ponte.pedir_parada_no_item ou pela parada
automática), o
recado (RECADO_PARADA) vai uma vez, só ao agente principal (gancho sem agent_id), por
additionalContext, e o evento "recado_entregue" é gravado. Fim com o recado entregue: "parado", com
parado_em e o motivo "parado pelo operador no fim do item k" (k: o último [x] do andamento.md); lote
que terminou inteiro (bilhete de volta completo e nenhum item sem [x]): "terminado". O responder
continua a sessão, como depois de qualquer parada. A ação parar (sinal parar) segue igual e vale
também depois do pedido.

O tester (tools-bridge/tester/tester.py, um programa que não gasta modelo): com tester: true no bridge.yaml
(lido uma vez, no começo; campo tester no estado.json), o executor sobe o tester no começo do lote
(vigiar, com o pid do executor e, numa continuação, --continuacao: começa pelo commit atual) e o encerra
no fim (arquivo tester_parar; Parar também vale para ele). O pedido ganha o TEXTO_TESTER_LIGADO (testes
só do que tocou, nada de suíte inteira, --esperar no fim). Falha de teste: o mesmo gancho da parada
entrega o recado (RECADO_TESTER_FALHA) uma vez por parte e commit, com a parte, os testes e o arquivo
da saída; tester que não testou (sem comando, preparo que falhou, erro): RECADO_TESTER_NAO_RODOU, uma vez.
Commit que muda as partes no bridge.yaml: RECADO_TESTER_PARTES, uma vez por mudança (a chave é o commit que mudou
de fato, que o tester guarda enquanto as partes forem as mesmas; o lote segue com as do começo).
Fechar: com o tester ligado, "terminado" só com o último commit de código passando; o executor espera o
veredicto (tester_fechando no estado.json). Falhou, ou ficou sem veredicto: "esperando resposta", com o
motivo. O tester não rodou, ou nenhum commit de código: fecha como antes, com isso dito em
tester_fechamento.

A fila de bilhetes (fila.py): no fim de todo lote, depois do estado final e do placar gravados, a fila decide se
o próximo bilhete de <bridge-notes>\\fila\\ começa (pela ponte.entregar, num executor novo) ou para, com o motivo no
campo fila do estado.json. Sem bilhete esperando, nada muda.

Os resumos do contexto: logo depois de conectar, o executor lê o limite do resumo automático em vigor na sessão, sem
pedido (sem gastar modelo; até LIMITE_LEITURA_RESUMO_S), e grava no estado.json (resumo_limite: janela, limite e ligado;
os três None e o motivo quando não deu para ler). Cada resumo (SystemMessage compact_boundary) vira um evento "resumo",
com o motivo (automático ou pedido), os tokens de antes e de depois e a duração; o estado.json conta quantos houve
(resumos). Só lê: nenhum limite é fixado. O limite do get_context_usage é o da janela inteira do modelo; no
evento de início (com o modelo), conferir_janela_do_resumo acha a janela do resumo em vigor (a variável, o
autoCompactWindow do modelo ou, com "auto", a configuração em cache) e, menor que a lida, grava janela_do_resumo, a
origem e limite_confirmado false, com o motivo.

O modo de eficiência do Windows (eficiencia.py): o main desliga o modo neste processo e sobe a Vigia dos
descendentes. A conta dela (quantos desligou, quantas falhas, a última falha, o intervalo e o custo de uma volta) vai
para o campo vigia do estado.json e para um evento "eficiencia" na primeira falha e no fim. Quem grava é o laço do
executor, nunca a linha da Vigia.

A velocidade da ponte (velocidade.py): no main, antes da Vigia e do Claude Code, o executor compara o mesmo trabalho
curto de processador por três caminhos (um filho dele sem mexer no modo, um filho que desliga o modo em si, a
referência, e um filho do explorer.exe), em até 5 s, e grava os tempos, a razão (ponte sobre direto), o computador, a
hora, a tomada e o plano de energia no campo velocidade do estado.json e num evento "velocidade". Razão de 1,5 ou mais:
um evento "aviso" com o comando que ajusta (desempenho.ps1 ajustar). Com o cliente falso, só com
PONTE_FALSO_VELOCIDADE=1.

Ambiente: o executor recebe PONTE_BRIDGE_YAML do servidor (o bridge.yaml em uso), mas o Claude
Code nasce sem ela (sem_variavel_da_ponte): um comando dele que importe a ponte de outra cópia leria
o bridge.yaml errado.

Com PONTE_SDK_FALSO=1 no ambiente, usa um cliente falso (testes; não chama o modelo). Com
PONTE_FALSO_BILHETE=1, o cliente falso também grava um bilhete de volta no ponte.md da
configuração em uso (ensaio sem custo até "terminado"; nunca no ponte.md real de um projeto).
Com PONTE_FALSO_RESUMO=1, ele também manda um resumo automático de ensaio.
"""

from __future__ import annotations

import asyncio
import contextlib
import difflib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import configuracao
import contador
import eficiencia
import velocidade
import linha_fixa
import ponte

# Ferramentas nativas que um lote não usa: perguntas na tela (não há ninguém no
# terminal: dúvida vai no bilhete), planos, agendamentos, notificações, busca na web e worktrees.
BLOQUEADAS = (
    "AskUserQuestion",
    "EnterPlanMode",
    "ExitPlanMode",
    "EnterWorktree",
    "ExitWorktree",
    "CronCreate",
    "CronDelete",
    "CronList",
    "ScheduleWakeup",
    "RemoteTrigger",
    "PushNotification",
    "SendFeedback",
    "Workflow",
    "NotebookEdit",
    "DesignSync",
    "ReportFindings",
    "WebSearch",
    "WebFetch",
)
WEB = ("WebSearch", "WebFetch")  # liberadas com liberar="web"

APENDICE = """\
Você está rodando pela ponte {servidor}: ninguém acompanha este terminal. O pedido veio do
Claude do chat, a mando do Product Owner. Siga o CLAUDE.md e o método como sempre (andamento em
{andamento}, Itens do Backlog, commit e push por tarefa, bilhete no fim do {ponte_md}). Não há como
perguntar no meio: se precisar do Product Owner (rodada real, decisão), grave um bilhete parcial
("Sprint N parcial: esperando …") e termine a resposta. A resposta dele chega nesta mesma sessão.
Hora real: toda hora no andamento.md e nos bilhetes vem do relógio da máquina (`date +%H:%M`),
lida na hora de escrever; nunca estimada nem copiada de outra linha.
Idioma: escreva sempre em português, também nas mensagens curtas entre um comando e outro
("Agora o andamento e o cartão.", nunca "Now the andamento items and the card.").
Imagem: antes de ler uma imagem (captura de tela, foto), confira o tamanho do arquivo; acima de
500 KB, reduza antes (ou confira a tela pelos testes e pelo HTML). Imagem grande derruba a execução."""



def apendice() -> str:
    """O APENDICE com o servidor e os caminhos do bridge.yaml (relativos à raiz do projeto)."""
    cfg = ponte.config()
    return APENDICE.format(
        servidor=cfg.servidor,
        andamento=cfg.relativo(cfg.andamento_md),
        ponte_md=cfg.relativo(cfg.ponte_md),
    )


# Lembrete no fim do próprio pedido (além do APENDICE, no prompt de sistema)
LEMBRETE_PORTUGUES = "Escreva sempre em português, também nas mensagens curtas entre comandos."


def mensagem_do_pedido(mensagem: str, texto_tester: str | None = None) -> str:
    """O pedido que vai ao Claude Code, com o texto do tester (ligado) e o lembrete do português no fim
    (cada um uma vez só)."""
    texto = (mensagem or "").rstrip()
    if texto_tester and texto_tester not in texto:
        texto = f"{texto}\n\n{texto_tester}"
    if LEMBRETE_PORTUGUES in texto:
        return texto
    return f"{texto}\n\n{LEMBRETE_PORTUGUES}"


INTERVALO_PARAR_S = 1.0

# O SDK derruba a execução se uma mensagem do CLI passa do buffer (padrão 1 MB; já aconteceu
# lendo uma captura de tela). 20 MB cobrem imagem grande; acima disso, erro com dica.
BUFFER_MAXIMO = 20 * 1024 * 1024
DICA_BUFFER = (
    "a mensagem do Claude Code passou do buffer do SDK ({mb} MB), quase sempre por ler uma imagem "
    "grande. Retome a execução (ação responder da ponte) pedindo para reduzir a imagem antes de ler "
    "(acima de 500 KB) ou conferir a tela pelos testes e pelo HTML"
)


def motivo_do_erro(e: BaseException) -> str:
    """Motivo do erro da execução, com a dica quando o buffer do SDK estourou."""
    motivo = f"{type(e).__name__}: {e}"
    original = getattr(e, "original_error", None)
    textos = f"{e} {original or ''}".lower()
    if "buffer size" in textos or "buffer_size" in textos:
        if original is not None:
            motivo += f" ({type(original).__name__}: {original})"
        motivo += " · " + DICA_BUFFER.format(mb=BUFFER_MAXIMO // (1024 * 1024))
    return motivo


# Ambiente acrescentado ao do executor para o Claude Code (o SDK soma este ao os.environ).
AMBIENTE_CLAUDE_CODE = {"ENABLE_CLAUDEAI_MCP_SERVERS": "false"}


@contextlib.contextmanager
def sem_variavel_da_ponte(sem_conteudo: bool = False):
    """Tira PONTE_BRIDGE_YAML do ambiente do executor enquanto o Claude Code nasce (o SDK herda o
    os.environ ao abrir o processo) e devolve a variável depois. A configuração do executor já
    está lida (ponte.config() guarda a primeira leitura). Com sem_conteudo (contador ligado), tira
    também as OTEL_LOG_* herdadas (pedem texto de prompt ou de ferramenta na telemetria)."""
    nomes = [configuracao.VARIAVEL]
    if sem_conteudo:
        nomes += [n for n in os.environ if n.upper().startswith(contador.VARIAVEIS_DE_CONTEUDO)]
    antes = {n: os.environ.pop(n) for n in nomes if n in os.environ}
    try:
        yield
    finally:
        os.environ.update(antes)


def _limite_do_inicio(pasta: Path | None, ler, dados: dict | None, arquivo: Path, sem: str) -> float | None:
    """Um limite do começo do lote pela regra da configuração; inválido (ou bridge.yaml ilegível) → None,
    e com a pasta da execução um evento "aviso" com o campo, o valor e o motivo."""
    try:
        if dados is None:
            dados = configuracao.ler_dados(arquivo)
        return ler(dados, arquivo)
    except configuracao.ErroConfiguracao as e:
        if pasta is not None:
            extra = {}
            if isinstance(e, configuracao.LimiteInvalido):
                extra = {"campo": e.campo, "valor": str(e.valor), "motivo": e.motivo}
            ponte.registrar_evento(pasta, "aviso", f"{sem}: {e}", **extra)
        return None


def limites_do_inicio(pasta: Path | None = None) -> dict:
    """O aviso e a parada automática do bridge.yaml no começo do lote, com a regra da
    configuração (configuracao.teto_do_lote e configuracao.parada_do_lote). Valor inválido → None, e com
    a pasta da execução um evento "aviso" com o campo, o valor e o motivo (o lote segue,
    mas nunca em silêncio). Com o campo aposentado custo.freio_lote_usd com valor, outro evento
    "aviso" dizendo que ele não tem efeito."""
    cfg = ponte.config()
    try:
        dados = configuracao.ler_dados(cfg.arquivo)
    except configuracao.ErroConfiguracao:
        dados = None  # cada limite registra o próprio aviso com o motivo
    teto = _limite_do_inicio(pasta, configuracao.teto_do_lote, dados, cfg.arquivo, "Sprint sem aviso de custo")
    parada = _limite_do_inicio(pasta, configuracao.parada_do_lote, dados, cfg.arquivo, "Sprint sem parada automática")
    aposentado = configuracao.freio_aposentado(dados or {}, cfg.arquivo)
    if aposentado and pasta is not None:
        ponte.registrar_evento(pasta, "aviso", aposentado, campo=f"custo.{configuracao.CAMPO_APOSENTADO}")
    return {"teto_lote_usd": teto, configuracao.CAMPO_PARADA: parada}


def limites_gravados(pasta: Path) -> dict | None:
    """limites_lote do estado.json; None em execução antiga (sem o campo)."""
    limites = ponte.ler_json(pasta / "estado.json").get(CAMPO_LIMITES)
    return limites if isinstance(limites, dict) else None


RECADO_PARADA = (
    "Recado da ponte: o operador pediu para parar esta Sprint. Termine só a tarefa em curso, com testes, "
    "andamento, commit e push. Não comece outra tarefa. Depois escreva o bilhete de volta parcial "
    "(\"Sprint N parcial: parado pelo operador no fim da tarefa k\"), com o que falta, e encerre o turno."
)
RECADO_LIMITE = (
    "Recado da ponte: a Sprint chegou ao limite de {limite} da parada automática (ligada pelo operador na "
    "aba Configurações). Termine só a tarefa em curso, com testes, andamento, commit e push. Não comece "
    "outra tarefa. Depois escreva o bilhete de volta parcial (\"Sprint N parcial: parado pelo limite de "
    "{limite} no fim da tarefa k\"), com o que falta, e encerre o turno. Se a tarefa em curso for a última, "
    "termine a Sprint e escreva o bilhete de volta completo, como sempre."
)
EVENTOS_DO_GANCHO = ("PostToolUse", "PostToolUseFailure")
ORIGEM_OPERADOR, ORIGEM_LIMITE = "operador", "limite"


def recado_da_parada(sinal: dict) -> str:
    """O recado conforme quem pediu: o limite da parada automática ou o operador."""
    if sinal.get("origem") == ORIGEM_LIMITE and sinal.get("limite") is not None:
        return RECADO_LIMITE.format(limite=configuracao.dinheiro(sinal["limite"]))
    return RECADO_PARADA


def gancho_da_parada(pasta: Path, sinal: dict):
    """O gancho PostToolUse e PostToolUseFailure: com parar_no_item na pasta (do operador ou da
    parada automática), entrega o recado uma vez, só ao agente principal (sem agent_id), e grava
    recado_entregue_em, a origem (parada_origem) e o evento. Fora disso, {} (nenhuma opinião). Falha do
    gancho vira aviso e nunca bloqueia a ferramenta."""

    async def gancho(entrada, tool_use_id=None, contexto=None) -> dict:
        try:
            if not isinstance(entrada, dict) or entrada.get("agent_id"):
                return {}
            textos = recados_do_tester(pasta, sinal)
            evento = entrada.get("hook_event_name")
            if sinal.get("recado_em") or not (pasta / ponte.ARQUIVO_PARAR_NO_ITEM).exists():
                if not textos:
                    return {}
                return {"hookSpecificOutput": {"hookEventName": evento if evento in EVENTOS_DO_GANCHO else "PostToolUse",
                                               "additionalContext": "\n\n".join(textos)}}  # fmt: skip
            hora = ponte.agora()
            sinal["recado_em"] = hora
            if sinal.get("origem") is None:
                sinal["origem"] = ORIGEM_OPERADOR
            ponte.atualizar_estado(pasta, recado_entregue_em=hora, parada_origem=sinal["origem"])
            ponte.registrar_evento(pasta, "recado_entregue", "recado de parada entregue ao agente principal",
                                   ferramenta=str(entrada.get("tool_name") or ""), origem=sinal["origem"])  # fmt: skip
            return {"hookSpecificOutput": {"hookEventName": evento if evento in EVENTOS_DO_GANCHO else "PostToolUse",
                                           "additionalContext": "\n\n".join([*textos, recado_da_parada(sinal)])}}  # fmt: skip
        except Exception as e:  # noqa: BLE001 (o gancho nunca derruba a ferramenta; o motivo vai no aviso)
            try:
                ponte.registrar_evento(pasta, "aviso", f"gancho da parada falhou: {type(e).__name__}: {e}")
            except OSError:
                pass
            return {}

    return gancho


# ── O tester ─────────────────────────────────────────────────────────────────

TESTER = Path(__file__).resolve().parents[1] / "tester" / "tester.py"
ESPERA_ENCERRAR_TESTER_S = 60  # quanto o executor espera o tester tirar as cópias e sair
INTERVALO_TESTER_S = 1.0
ESPERA_TESTER_JSON_S = 20  # no fechamento, quanto se espera o tester (vivo) gravar o primeiro tester.json antes de "não rodou"
CAMPO_TESTER = "tester"  # estado.json: a configuração do tester no começo do lote
_TESTERS: dict[str, subprocess.Popen] = {}  # pasta da execução → processo do tester

TEXTO_TESTER_LIGADO = (
    "O tester está ligado nesta Sprint: um programa (não gasta modelo) roda os testes do projeto numa cópia, a "
    "cada commit, enquanto você segue. Em cada tarefa, rode só os testes do que tocou; não rode a suíte inteira. "
    "Se a ponte avisar que um teste falhou, corrija antes de começar outra tarefa. No fim, antes do bilhete de "
    "volta, rode `{esperar}` e só feche a Sprint com o veredicto \"passou\" (se ele disser que ainda está "
    "testando, rode de novo). Se a ponte avisar que o tester não rodou, rode os testes como antes e diga isso "
    "no bilhete de volta."
)
TEXTO_TESTER_PEDIR = "Para testar de novo o mesmo commit com a suíte inteira (o commit vazio não serve), rode `{suite}`."
TEXTO_TESTER_NO_FIM = (
    "Modo desta Sprint (suite_completa: no_fim): a cada commit, o tester roda só as {n} partes rápidas, e o recado "
    "de falha é o mesmo. A suíte inteira roda quando você pedir, com `{suite}`, e sempre no último commit de código "
    "antes de a Sprint fechar: o `--esperar` do fim a pede sozinho, se você não pediu. Só a suíte inteira dá o "
    "\"passou\" que fecha a Sprint; \"as partes rápidas passaram\" não é \"passou\"."
)
TEXTO_TESTER_NO_FIM_SEM_RAPIDAS = (
    "Modo desta Sprint (suite_completa: no_fim, sem partes rápidas): os commits do meio não são testados, e isso não "
    "quer dizer que passaram. A suíte inteira roda quando você pedir, com `{suite}`, e sempre no último commit de "
    "código antes de a Sprint fechar: o `--esperar` do fim a pede sozinho, se você não pediu. Só ela dá o "
    "\"passou\" que fecha a Sprint."
)
RECADO_TESTER_FALHA = (
    "Recado da ponte: o tester (o programa que roda os testes numa cópia) achou falha no commit {curto}{item}: "
    "parte {indice} ({comando}), {estado}. Testes que falharam: {testes}. Saída inteira: {saida}. Corrija "
    "antes de começar outra tarefa: rode esses testes, corrija e faça o commit; o tester testa o commit novo "
    "sozinho."
)
RECADO_TESTER_PARTES = (
    "Recado da ponte: {texto}. Nada muda nesta Sprint; se a mudança foi de propósito, diga no bilhete de volta."
)
RECADO_TESTER_NAO_RODOU = (
    "Recado da ponte: o tester não testou nesta Sprint ({motivo}). Nada foi testado por ele, e isto não quer "
    "dizer que passou. Rode os testes como antes (o comando_testes do bridge.yaml, em primeiro plano) e diga "
    "no bilhete de volta que o tester não rodou."
)


def _modulo_tester():
    """tools-bridge/tester/tester.py, importado no uso (os testes trocam esta função)."""
    pasta = str(TESTER.parent)
    if pasta not in sys.path:
        sys.path.insert(0, pasta)
    import tester

    return tester


def comando_esperar() -> str:
    """O comando do --esperar como o Claude Code o roda, a partir da raiz do projeto."""
    cfg = ponte.config()
    ferramentas = cfg.raiz_auto_bridge / "tools-bridge"
    return (f"uv run --project {cfg.relativo(ferramentas)} python "
            f"{cfg.relativo(ferramentas / 'tester' / 'tester.py')} --esperar")  # fmt: skip


def comando_suite() -> str:
    """O comando que pede a suíte inteira ao tester da Sprint em curso, a partir da raiz do projeto."""
    cfg = ponte.config()
    ferramentas = cfg.raiz_auto_bridge / "tools-bridge"
    return (f"uv run --project {cfg.relativo(ferramentas)} python "
            f"{cfg.relativo(ferramentas / 'tester' / 'tester.py')} suite")  # fmt: skip


def texto_do_tester(cfg_tester) -> str | None:
    """O texto que o desenvolvedor recebe no começo: com o tester ligado, o TEXTO_TESTER_LIGADO, o modo em uso
    (no_fim) e como pedir a suíte inteira; desligado, nada muda."""
    if cfg_tester is None or not cfg_tester.ligado:
        return None
    texto = TEXTO_TESTER_LIGADO.format(esperar=comando_esperar())
    suite = comando_suite()
    if getattr(cfg_tester, "no_fim", False):
        rapidas = len(getattr(cfg_tester, "partes_rapidas", []) or [])
        modo = TEXTO_TESTER_NO_FIM.format(n=rapidas, suite=suite) if rapidas else TEXTO_TESTER_NO_FIM_SEM_RAPIDAS.format(suite=suite)
        return f"{texto} {modo}"
    return f"{texto} {TEXTO_TESTER_PEDIR.format(suite=suite)}"


def config_do_tester(pasta: Path):
    """A configuração do tester, lida uma vez no começo do lote (campo tester no estado.json). Avisos
    viram eventos "aviso"; falha ao ler: None, com o aviso. Nunca levanta."""
    try:
        cfg = _modulo_tester().ler_config(ponte.config().arquivo)
    except Exception as e:  # noqa: BLE001 (o tester nunca derruba o lote)
        ponte.registrar_evento(pasta, "aviso", f"tester não lido: {type(e).__name__}: {e}; a Sprint segue sem tester")
        return None
    for aviso in cfg.avisos:
        ponte.registrar_evento(pasta, "aviso", aviso, campo="tester")
    ponte.atualizar_estado(pasta, **{CAMPO_TESTER: {
        "ligado": cfg.ligado, "partes": len(cfg.partes), "partes_juntas": cfg.partes_juntas,
        "preparo": cfg.preparo, "timeout_s": cfg.timeout_s, "sem_testes": cfg.sem_testes, "invalido": cfg.invalido,
        "suite_completa": getattr(cfg, "suite_completa", "a_cada_commit"),
        "partes_rapidas": len(getattr(cfg, "partes_rapidas", []) or [])}})  # fmt: skip
    return cfg


def subir_tester(pasta: Path, pedido: dict, cfg_tester) -> subprocess.Popen | None:
    """Sobe o tester (vigiar) com o pid do executor; numa continuação, --continuacao. Desligado: None.
    Falha ao subir: tester.json com a situação erro (o recado diz que não rodou) e o aviso."""
    if cfg_tester is None or not cfg_tester.ligado:
        return None
    cmd = [sys.executable, str(TESTER), "vigiar", str(pasta), "--pid-pai", str(os.getpid())]
    if pedido.get("resume"):
        cmd.append("--continuacao")
    inicio = ponte.ler_json(pasta / "estado.json").get("commit_inicio")
    if inicio:
        cmd += ["--desde", str(inicio)]
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        with (pasta / "tester.log").open("ab") as log:
            proc = subprocess.Popen(cmd, cwd=str(ponte.config().raiz_projeto), stdin=subprocess.DEVNULL, stdout=log,
                                    stderr=subprocess.STDOUT, creationflags=flags)  # fmt: skip
    except OSError as e:
        motivo = f"o tester não subiu: {type(e).__name__}: {e}"
        ponte.registrar_evento(pasta, "aviso", motivo)
        try:
            _modulo_tester().gravar_json(pasta / "tester.json", {"situacao": "erro", "texto": "nada foi testado", "motivo": motivo,
                                                                  "commits": [], "fim": ponte.agora()})  # fmt: skip
        except Exception:  # noqa: BLE001, S110
            pass
        return None
    _TESTERS[str(pasta)] = proc
    ponte.registrar_evento(pasta, "tester", "tester subiu", pid=proc.pid, partes=len(cfg_tester.partes),
                           partes_juntas=cfg_tester.partes_juntas)  # fmt: skip
    return proc


def encerrar_tester(pasta: Path) -> None:
    """Pede ao tester que encerre (tester_parar) e espera ele tirar as cópias; se não sair a tempo,
    encerra a árvore dele (as cópias que ficarem saem no próximo lote, e o doctor avisa). Sem tester: nada."""
    proc = _TESTERS.pop(str(pasta), None)
    if proc is None:
        return
    try:
        (pasta / _modulo_tester().ARQUIVO_PARAR).write_text(ponte.agora(), encoding="utf-8")
        proc.wait(ESPERA_ENCERRAR_TESTER_S)
        ponte.registrar_evento(pasta, "tester", "tester encerrado")
    except subprocess.TimeoutExpired:
        ponte.encerrar_arvore(proc.pid)
        ponte.registrar_evento(pasta, "aviso", f"o tester não encerrou em {ESPERA_ENCERRAR_TESTER_S} s: processo encerrado; "
                               "a cópia que ficar sai na próxima Sprint, e o doctor avisa")  # fmt: skip
    except Exception as e:  # noqa: BLE001 (encerrar o tester nunca derruba o lote)
        ponte.registrar_evento(pasta, "aviso", f"encerrar o tester falhou: {type(e).__name__}: {e}")


def recados_do_tester(pasta: Path, sinal: dict) -> list[str]:
    """Os recados novos do tester para o desenvolvedor: uma vez por falha (parte e commit) e uma vez se o
    tester não testou. Grava o evento recado_tester. Nunca levanta."""
    try:
        arq = pasta / "tester.json"
        if not arq.exists():
            return []
        t = _modulo_tester()
        est = t.ler_json(arq)
        avisadas = sinal.setdefault("tester_avisadas", set())
        textos = []
        sit = est.get("situacao")
        if sit in (t.SEM_TESTES, t.PREPARO_FALHOU, t.ERRO, t.NAO_RODOU) and "nao_rodou" not in avisadas:
            avisadas.add("nao_rodou")
            textos.append(RECADO_TESTER_NAO_RODOU.format(motivo=est.get("motivo") or est.get("texto") or sit))
            ponte.registrar_evento(pasta, "recado_tester", "o tester não testou: recado entregue", situacao=sit)
        pm = est.get("partes_mudadas")
        if isinstance(pm, dict) and pm.get("texto") and f"partes:{pm.get('commit')}" not in avisadas:
            avisadas.add(f"partes:{pm.get('commit')}")
            textos.append(RECADO_TESTER_PARTES.format(texto=pm["texto"]))
            ponte.registrar_evento(pasta, "recado_tester", f"partes mudadas no commit {pm.get('curto')}: recado entregue",
                                   commit=pm.get("commit"))  # fmt: skip
        for f in t.falhas_novas(est, avisadas):
            avisadas.add(f["chave"])
            c, p = f["commit"], f["parte"]
            textos.append(RECADO_TESTER_FALHA.format(
                curto=c.get("curto") or str(c.get("commit"))[:7], item=f", da tarefa {c['item']}" if c.get("item") else "",
                indice=p.get("indice"), comando=p.get("comando"),
                estado=("passou do tempo limite duas vezes, a segunda sozinha e com o dobro do tempo (falha por tempo, não um "
                        "teste falhando: veja se a parte trava ou se a máquina está lenta)") if p.get("estado") == t.P_TEMPO and p.get("tentativa") == 2
                else "passou do tempo limite" if p.get("estado") == t.P_TEMPO else "falhou",
                testes=", ".join(p.get("testes_falhos") or []) or "a saída não traz os nomes",
                saida=p.get("saida")))  # fmt: skip
            ponte.registrar_evento(pasta, "recado_tester", f"falha no commit {c.get('curto')}, parte {p.get('indice')}: recado entregue",
                                   commit=c.get("commit"), parte=p.get("indice"))  # fmt: skip
        return textos
    except Exception as e:  # noqa: BLE001 (o recado nunca derruba a ferramenta)
        try:
            ponte.registrar_evento(pasta, "aviso", f"recado do tester falhou: {type(e).__name__}: {e}")
        except OSError:
            pass
        return []


def veredicto_no_fim(pasta: Path, cfg_tester, espera_max_s: float | None = None) -> dict:
    """Espera o veredicto do último commit de código. Devolve {"tipo": passou | falhou | nao_rodou |
    sem_codigo | sem_veredicto | parado, "commit": {...} | None, "motivo": str | None, "espera_s": s}."""
    import math

    t = _modulo_tester()
    raiz = ponte.config().raiz_projeto
    notas = t.pasta_das_notas(raiz)
    no_fim = bool(getattr(cfg_tester, "no_fim", False))
    if espera_max_s is None:
        voltas = math.ceil(max(1, len(cfg_tester.partes)) / max(1, cfg_tester.partes_juntas)) + 1
        if no_fim:  # as partes rápidas do último commit antes da suíte pedida, e uma segunda vez (o dobro do limite)
            voltas += math.ceil(len(getattr(cfg_tester, "partes_rapidas", []) or []) / max(1, cfg_tester.partes_juntas)) + 2
        espera_max_s = voltas * cfg_tester.timeout_s
    t0 = time.monotonic()
    ponte.atualizar_estado(pasta, tester_fechando=ponte.agora())
    pediu = False

    def fim(tipo, commit=None, motivo=None):
        return {"tipo": tipo, "commit": commit, "motivo": motivo, "espera_s": round(time.monotonic() - t0, 1)}

    while True:
        est = t.ler_json(pasta / "tester.json")
        sit = est.get("situacao")
        h = commit_atual(raiz)
        if (pasta / ponte.ARQUIVO_PARAR).exists():
            return fim("parado", motivo="Parar com a Sprint esperando o veredicto do tester")
        proc = _TESTERS.get(str(pasta))
        vivo = proc is not None and proc.poll() is None
        if not est and vivo and time.monotonic() - t0 < ESPERA_TESTER_JSON_S:
            time.sleep(INTERVALO_TESTER_S)  # o tester acabou de subir e ainda não gravou: espera um pouco
            continue
        if est and proc is not None and not vivo and not est.get("fim"):
            return fim("sem_veredicto", t.ultimo_commit_testado(est), f"o tester parou no meio (código {proc.poll()}) sem veredicto")
        if sit in (t.SEM_TESTES, t.PREPARO_FALHOU, t.NAO_RODOU, t.ERRO, t.DESLIGADO) or not est:  # não rodou (ex.: pasta sem git): fecha como antes
            return fim("nao_rodou", motivo=est.get("motivo") or est.get("texto") or "o tester não gravou o tester.json")
        alvo = est.get("ultimo_commit_codigo")
        inicio = est.get("commit_inicio")
        registro = t.registro_do_estado(est, notas) if hasattr(t, "registro_do_estado") else notas
        if not alvo and h and (h == inicio or t.so_notas(raiz, inicio, h, registro)) and time.monotonic() - t0 >= 3:
            return fim("sem_codigo")
        ultimo = t.ultimo_commit_testado(est)
        em_dia = bool(alvo) and h is not None and (h == alvo or t.so_notas(raiz, alvo, h, registro))
        if no_fim and em_dia and ultimo and ultimo.get("commit") == alvo and ultimo.get("veredicto") not in (t.FALHOU, t.NAO_RODOU):
            # no_fim: a suíte inteira no último commit de código, pedida aqui se ninguém pediu; só ela fecha
            if t.suite_do_commit(est, alvo) is None and not pediu and not t.pedido_pendente(pasta, est):
                try:
                    t.pedir_suite(pasta, t.ORIGEM_FECHAMENTO, alvo)
                    ponte.registrar_evento(pasta, "tester", f"fechamento: a suíte inteira pedida no commit {alvo[:7]}", commit=alvo)
                except OSError as e:
                    ponte.registrar_evento(pasta, "aviso", f"o pedido da suíte inteira não se gravou: {e}")
                pediu = True
            ultimo = t.suite_do_commit(est, alvo) or ultimo
        if em_dia and ultimo and ultimo.get("commit") == alvo and ultimo.get("veredicto"):
            v = ultimo["veredicto"]
            if v == t.NAO_RODOU:
                return fim("nao_rodou", ultimo, ultimo.get("motivo"))
            return fim(v, ultimo, ultimo.get("motivo"))
        if est.get("fim"):
            return fim("sem_veredicto", ultimo, est.get("motivo") or "o tester terminou antes do veredicto")
        if time.monotonic() - t0 >= espera_max_s:
            return fim("sem_veredicto", ultimo, f"o veredicto não veio em {espera_max_s:.0f} s")
        marcar_fila_vista(pasta)  # esta espera prende o laço do asyncio: a vigia da fila não roda, então a marca é aqui
        time.sleep(INTERVALO_TESTER_S)


def fechar_com_tester(pasta: Path, cfg_tester, final: dict, espera_max_s: float | None = None) -> dict:
    """Com o tester ligado, "terminado" só com o último commit de código passando. Falhou ou sem veredicto:
    esperando resposta, com o motivo. Não rodou, ou nenhum commit de código: fecha como antes, com isso
    dito em tester_fechamento. Encerra o tester em todos os casos."""
    if cfg_tester is None or not cfg_tester.ligado or str(pasta) not in _TESTERS:
        encerrar_tester(pasta)
        return final
    if final.get("estado") != ponte.TERMINADO:
        encerrar_tester(pasta)
        ponte.atualizar_estado(pasta, tester_fechamento=f"a Sprint terminou em \"{final.get('estado')}\": o tester foi encerrado sem esperar veredicto")
        return final
    r = veredicto_no_fim(pasta, cfg_tester, espera_max_s)
    encerrar_tester(pasta)
    c = r.get("commit") or {}
    curto = c.get("curto") or "?"
    if r["tipo"] == "passou":
        nota = f"o último commit de código ({curto}) passou no tester, com as {len(c.get('partes') or [])} partes"
        if getattr(cfg_tester, "no_fim", False):
            nota += " da suíte inteira"
        segundas = [str(p.get("indice")) for p in c.get("partes") or [] if p.get("segunda_vez")]
        if segundas:
            varias = len(segundas) > 1
            nota += (f" (parte{'s' if varias else ''} {', '.join(segundas)}: {'passaram' if varias else 'passou'} na segunda vez, "
                     "sozinha, depois de passar do tempo limite na primeira)")  # fmt: skip
        if isinstance(c.get("aproveitado"), dict):
            a = c["aproveitado"]
            nota += (f" (resultado aproveitado do commit {a.get('curto')}, que passou às {_modulo_tester().hora_curta(a.get('hora'))} "
                     f"na execução {a.get('execucao')}: o código é o mesmo, nada rodou de novo)")  # fmt: skip
    elif r["tipo"] == "falhou":
        falhas = "; ".join(f"parte {p['indice']} ({p['comando']})" + (" por tempo, duas vezes" if p.get("tentativa") == 2 and p.get("estado") == "tempo" else "")
                           for p in c.get("partes") or [] if p.get("estado") in ("falhou", "tempo"))
        nota = f"o último commit de código ({curto}) falhou no tester: {falhas}"
        final = {"estado": ponte.ESPERANDO, "motivo": f"o tester: {nota}; a Sprint não fecha com teste falhando"}
    elif r["tipo"] == "sem_veredicto":
        nota = f"o tester não deu o veredicto do último commit de código ({curto}): {r.get('motivo')}; não testado não é passou"
        final = {"estado": ponte.ESPERANDO, "motivo": f"o tester: {nota}"}
    elif r["tipo"] == "parado":
        nota = "parado com a Sprint esperando o veredicto do tester"
        final = {"estado": ponte.PARADO, "motivo": f"interrompido pela ação parar ({nota})", "parado_em": ponte.agora()}
    elif r["tipo"] == "sem_codigo":
        nota = "nenhum commit de código nesta Sprint: nada para o tester testar"
    else:
        nota = f"o tester não rodou ({r.get('motivo')}): o desenvolvedor rodou os testes como antes"
    ponte.atualizar_estado(pasta, tester_fechamento=nota, tester_espera_fim_s=r["espera_s"], tester_veredicto=r["tipo"])
    ponte.registrar_evento(pasta, "tester", f"fechamento: {nota}", veredicto=r["tipo"], espera_s=r["espera_s"])
    return final


# ── O revisor ────────────────────────────────────────────────────────────────

REVISOR = Path(__file__).resolve().parents[1] / "revisor" / "revisor.py"
CAMPO_REVISOR = "revisor"  # estado.json: ligado no começo e, no fim, a situação, o resumo e o caminho do parecer


def _modulo_revisor():
    """tools-bridge/revisor/revisor.py, importado no uso (os testes trocam esta função)."""
    pasta = str(REVISOR.parent)
    if pasta not in sys.path:
        sys.path.insert(0, pasta)
    import revisor

    return revisor


def config_do_revisor(pasta: Path):
    """A configuração do revisor, lida uma vez no começo do lote (campo revisor no estado.json). Avisos
    viram eventos "aviso"; falha ao ler: None, com o aviso. Nunca levanta."""
    try:
        cfg = _modulo_revisor().ler_config(ponte.config().arquivo)
    except Exception as e:  # noqa: BLE001 (o revisor nunca derruba o lote)
        ponte.registrar_evento(pasta, "aviso", f"revisor não lido: {type(e).__name__}: {e}; a Sprint segue sem revisor")
        return None
    for aviso in cfg.avisos:
        ponte.registrar_evento(pasta, "aviso", aviso, campo="revisor")
    ponte.atualizar_estado(pasta, **{CAMPO_REVISOR: {"ligado": cfg.ligado}})
    return cfg


def abrir_contador_do_revisor(pasta_revisor: Path) -> contador.Contador | None:
    """O contador do revisor, com o custo.json dele em revisor\\custo.json: o custo.json do lote não muda.
    Falha: None, com o aviso nos eventos do lote (o revisor segue com o custo da sessão)."""
    pasta = pasta_revisor.parent
    try:
        pasta_revisor.mkdir(parents=True, exist_ok=True)
        receptor = contador.Contador(pasta_revisor)
        receptor.abrir()
    except Exception as e:  # noqa: BLE001 (o contador nunca para o revisor)
        motivo = f"o receptor do contador do revisor não abriu: {type(e).__name__}: {e}"
        try:
            contador.gravar_sem_contador(pasta_revisor, motivo)
        except OSError:
            pass
        ponte.registrar_evento(pasta, "aviso", f"revisor sem contador de custo: {motivo}", agente=CAMPO_REVISOR)
        return None
    ponte.registrar_evento(pasta, "contador", f"contador de custo do revisor aberto em 127.0.0.1:{receptor.porta}",
                           agente=CAMPO_REVISOR)  # fmt: skip
    return receptor


def fechar_contador_do_revisor(pasta_revisor: Path, receptor: contador.Contador | None) -> None:
    """Fecha o custo.json do revisor, comparado com o custo que a sessão dele devolveu, e põe o número do
    contador e a diferença no parecer.json. O custo do lote não muda. Nunca levanta."""
    if receptor is None:
        return
    pasta = pasta_revisor.parent
    try:
        r = _modulo_revisor()
        resumo = receptor.fechar()
        arq = pasta_revisor / r.ARQUIVO_PARECER
        custo_sessao = ponte.ler_json(arq).get("custo_usd") if arq.exists() else None
        comparacao = contador.comparar(resumo.get("custo_usd"), custo_sessao, None, False)
        final = receptor.concluir(comparacao)
        r.gravar(pasta, custo_contador_usd=final.get("custo_usd"), custo_diferenca_usd=comparacao.get("diferenca_usd"),
                 custo_comparacao_motivo=comparacao.get("motivo"))  # fmt: skip
        ponte.registrar_evento(pasta, "contador", "contador de custo do revisor fechado", agente=CAMPO_REVISOR,
                               custo_usd=final.get("custo_usd"), diferenca_usd=comparacao.get("diferenca_usd"))  # fmt: skip
    except Exception as e:  # noqa: BLE001
        ponte.registrar_evento(pasta, "aviso", f"contador do revisor não fechou: {type(e).__name__}: {e}", agente=CAMPO_REVISOR)


def estado_do_revisor(r, d: dict, pasta: Path) -> dict:
    """O campo revisor do estado.json a partir do parecer (lido ou devolvido)."""
    arq = pasta / r.PASTA / r.ARQUIVO_PARECER
    return {"ligado": True, "situacao": d.get("situacao"), "motivo": d.get("motivo"), "resumo": r.resumo(d),
            "custo_usd": d.get("custo_usd"), "custo_contador_usd": d.get("custo_contador_usd"),
            "parecer": str(arq) if arq.exists() else None, "inicio": d.get("inicio"), "fim": d.get("fim")}  # fmt: skip


async def revisar_o_lote(pasta: Path, cfg_revisor, final: dict, fabrica) -> None:
    """Com o revisor ligado e o lote "terminado", roda a revisão antes de o estado final ser gravado: o lote
    segue "rodando" na tela e na trava enquanto o revisor lê. Não muda o estado do lote: o parecer aponta,
    e quem decide é o chat ou o dono. Lote em outro estado: "não revisou", com o motivo, sem chamar o modelo."""
    if cfg_revisor is None or not cfg_revisor.ligado:
        return
    try:
        r = _modulo_revisor()
    except Exception as e:  # noqa: BLE001 (o revisor nunca derruba o lote)
        ponte.registrar_evento(pasta, "aviso", f"revisor não carregou: {type(e).__name__}: {e}", agente=CAMPO_REVISOR)
        return
    if final.get("estado") != ponte.TERMINADO:
        motivo = f"a Sprint terminou em \"{final.get('estado')}\""
        ponte.atualizar_estado(pasta, **{CAMPO_REVISOR: estado_do_revisor(r, {"situacao": r.NAO_REVISOU, "motivo": motivo}, pasta)})
        return
    ponte.atualizar_estado(pasta, **{CAMPO_REVISOR: {"ligado": True, "situacao": r.REVISANDO, "inicio": ponte.agora(),
                                                     "resumo": r.resumo({"situacao": r.REVISANDO})}})  # fmt: skip
    try:
        cfg = ponte.config()
        notas = Path(os.path.relpath(cfg.ponte_md.parent, cfg.raiz_projeto)).as_posix()
        with sem_variavel_da_ponte(sem_conteudo=True):
            d = await r.revisar(pasta, cfg.raiz_projeto, notas, fabrica, Tradutor(cfg.raiz_projeto, None), numeros_do_resultado,
                                abrir_contador_do_revisor, fechar_contador_do_revisor,
                                {k: v for k, v in AMBIENTE_CLAUDE_CODE.items() if k != configuracao.VARIAVEL}, BUFFER_MAXIMO,
                                ponte.ultimo_bilhete_do_chat(), ponte.ultimo_bilhete_de_volta())  # fmt: skip
    except Exception as e:  # noqa: BLE001 (o revisor nunca derruba o lote)
        d = {"situacao": r.NAO_REVISOU, "motivo": f"erro do revisor: {type(e).__name__}: {e}"}
    ponte.atualizar_estado(pasta, **{CAMPO_REVISOR: estado_do_revisor(r, d, pasta)})


def montar_opcoes(pedido: dict, pasta: Path, receptor: contador.Contador | None = None,
                  sinal: dict | None = None) -> dict:  # fmt: skip
    """As opções do Agent SDK. Com o contador aberto, o env do Claude Code leva as variáveis da
    telemetria apontadas para ele (só o Claude Code; o executor não muda de ambiente). Com o sinal
    da execução, os ganchos da parada no fim do item ({evento: [funções]}; a fábrica do SDK monta os
    HookMatcher)."""
    stderr_log = pasta / "stderr.log"
    liberar = ponte.normalizar_liberar(pedido.get("liberar"))

    def _stderr(linha: str) -> None:
        with stderr_log.open("a", encoding="utf-8") as f:
            f.write(linha.rstrip("\n") + "\n")

    return {
        "cwd": str(ponte.config().raiz_projeto),
        "permission_mode": "auto",
        "setting_sources": ["user", "project", "local"],
        "system_prompt": {"type": "preset", "preset": "claude_code", "append": apendice()},
        "disallowed_tools": bloqueadas(liberar),
        "strict_mcp_config": True,
        "mcp_servers": {},
        "env": {k: v for k, v in {**AMBIENTE_CLAUDE_CODE, **(receptor.ambiente() if receptor else {})}.items()
                if k != configuracao.VARIAVEL},  # fmt: skip
        "extra_args": {"chrome" if "navegador" in liberar else "no-chrome": None},
        "resume": pedido.get("resume"),
        "stderr": _stderr,
        "max_buffer_size": BUFFER_MAXIMO,  # nenhum limite de custo no SDK: a parada é sempre no fim do item
        **({"hooks": {ev: [gancho_da_parada(pasta, sinal)] for ev in EVENTOS_DO_GANCHO}} if sinal is not None else {}),
    }


def bloqueadas(liberar: list[str]) -> list[str]:
    """BLOQUEADAS menos o que o pedido liberou ("web" tira WebSearch e WebFetch)."""
    soltas = set(WEB) if "web" in liberar else set()
    return [f for f in BLOQUEADAS if f not in soltas]


def navegador_na_sessao(evento_inicio: dict) -> bool:
    """O Claude in Chrome apareceu na sessão (servidor MCP ou ferramenta com "chrome")?"""
    nomes = [*(evento_inicio.get("mcp") or []), *(evento_inicio.get("ferramentas") or [])]
    return any("chrome" in str(n).lower() for n in nomes)


def fabrica_sdk(opcoes: dict):
    try:
        from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient, HookMatcher
    except ImportError as e:
        raise ponte.ErroPonte(
            "O Agent SDK (claude_agent_sdk) não está no .venv. Rode, na raiz do auto-bridge: "
            "uv sync --project tools-bridge"
        ) from e
    if opcoes.get("hooks"):
        opcoes = {**opcoes, "hooks": {ev: [HookMatcher(matcher=None, hooks=list(fs))] for ev, fs in opcoes["hooks"].items()}}
    return ClaudeSDKClient(options=ClaudeAgentOptions(**opcoes))


# ── Tradução das mensagens do SDK em eventos curtos ──────────────────────────


def _curto(texto, n: int = 300) -> str:
    texto = " ".join(str(texto or "").split())
    return texto if len(texto) <= n else texto[: n - 1] + "…"


TETO_FALA = 20000  # caracteres da fala inteira (campo inteiro), para a aba Terminal do observa


def com_inteiro(ev: dict, bruto) -> dict:
    """Põe no evento o campo inteiro (o texto com as quebras de linha, sem segredo, até TETO_FALA caracteres)
    quando ele difere do texto resumido. O texto resumido fica como sempre: as outras telas e o status da ponte
    seguem iguais; só a aba Terminal lê o inteiro."""
    inteiro = sem_segredo(str(bruto or "").strip())
    if len(inteiro) > TETO_FALA:
        inteiro = inteiro[: TETO_FALA - 1] + "…"
    if inteiro and inteiro != ev.get("texto"):
        ev["inteiro"] = inteiro
    return ev


def evento_do_pedido(texto: str) -> dict:
    """O evento "pedido": a mensagem que vai ao Claude Code (resumida no texto, inteira no inteiro)."""
    return com_inteiro({"tipo": "pedido", "texto": sem_segredo(_curto(texto))}, texto)


# Nada de segredo no log: chaves, senhas e tokens viram ***.
_SEGREDOS = (
    re.compile(r"sk-ant-[A-Za-z0-9_\-]+"),
    re.compile(
        r"(?i)((?:api[_-]?key|token|secret|senha|password|passwd|pwd)[\w-]*\s*[=:]\s*)"
        r"(\"[^\"]*\"|'[^']*'|\S+)"
    ),
    re.compile(r"(?i)(--(?:senha|password|token|api-key)[\s=]+)(\"[^\"]*\"|'[^']*'|\S+)"),
    re.compile(r"(?i)(authorization:\s*(?:bearer\s+)?)(\S+)"),
)


def sem_segredo(texto: str) -> str:
    texto = _SEGREDOS[0].sub("***", texto)
    for rx in _SEGREDOS[1:]:
        texto = rx.sub(lambda m: m.group(1) + "***", texto)
    return texto


def primeira_linha(texto, n: int = 100) -> str:
    """Comando de várias linhas: só a primeira, cortada em cerca de n caracteres."""
    linhas = [x for x in str(texto or "").splitlines() if x.strip()]
    linha = linhas[0].strip() if linhas else ""
    if len(linhas) > 1:
        linha += " …"
    return sem_segredo(_curto(linha, n))


def resumo_ferramenta(nome: str, entrada: dict) -> str:
    for chave in ("description", "command", "file_path", "pattern", "path", "prompt", "url"):
        if entrada.get(chave):
            return sem_segredo(f"{nome}: {_curto(entrada[chave], 200)}")
    return nome


def contar_linhas(antes: str, depois: str) -> tuple[int, int]:
    """+N −M entre dois textos (linhas acrescentadas e tiradas)."""
    mais = menos = 0
    for linha in difflib.ndiff(antes.splitlines(), depois.splitlines()):
        if linha.startswith("+ "):
            mais += 1
        elif linha.startswith("- "):
            menos += 1
    return mais, menos


def _relativo(caminho: str) -> str:
    try:
        raiz = ponte.config().raiz_projeto.resolve()
        return Path(caminho).resolve().relative_to(raiz).as_posix()
    except (ValueError, OSError, ponte.ErroPonte):
        return str(caminho)


def _texto_do_retorno(conteudo) -> str:
    if isinstance(conteudo, str):
        return conteudo
    partes = []
    for item in conteudo or []:
        if isinstance(item, dict):
            partes.append(str(item.get("text") or ""))
        else:
            partes.append(str(getattr(item, "text", "") or ""))
    return "\n".join(partes)


_RX_RESUMO = (
    # ruff: "All checks passed!" ou "Found 3 errors."
    re.compile(
        r"All checks passed!?|Found \d+ errors?.*|\d+ files? (?:already formatted|reformatted).*"
    ),
    # pytest: "===== 12 passed, 1 failed in 3.2s =====" ou "12 passed in 0.5s"
    re.compile(
        r"\d+ (?:passed|failed|errors?|skipped|deselected|xfailed|xpassed)\b.*", re.IGNORECASE
    ),
)


# pytest ou ruff na posição de programa de um trecho do comando (depois de ; && || | ( ou do
# começo), com ou sem "poetry run" ou "uv run" (com opções, ex.: --project tools-bridge),
# "python -m", "time", "timeout N" (com opções, ex.: timeout -k 5 590), variáveis de ambiente ou
# caminho.
_RX_SEPARA_TRECHOS = re.compile(r"&&|\|\||[;|\n(]|\$\(")
_RX_RODA_TESTES = re.compile(
    r"^&?\s*(?:time\s+)?(?:timeout\s+(?:-\S+\s+(?:[^-\s]\S*\s+)?)*\d+(?:\.\d+)?[smhd]?\s+)?"
    r"(?:[A-Za-z_]\w*=\S*\s+)*(?:(?:poetry|uv)\s+run\s+(?:-\S+\s+(?:[^-\s]\S*\s+)?)*)?"
    r"(?:python[\d.]*(?:\.exe)?\s+-m\s+)?(?:\S*[\\/])?(?:pytest|ruff)(?:\.exe)?(?:\s|$)"
)


def roda_testes(comando: str | None) -> bool:
    """O comando roda pytest ou ruff (e não só lê ou procura essas palavras)?"""
    trechos = _RX_SEPARA_TRECHOS.split(str(comando or ""))
    return any(_RX_RODA_TESTES.match(t.strip()) for t in trechos)


def resumo_retorno(texto: str, erro: bool = False, comando: str | None = None) -> str:
    """Resumo curto do que um comando devolveu: a linha do pytest ou do ruff, se houver e se o
    comando rodou pytest ou ruff (um `cat` que mostra "585 passed" não vira resumo de
    teste); senão a última linha (ou a primeira, se deu erro). Sem o comando: procura sempre."""
    linhas = [x.strip() for x in str(texto or "").splitlines() if x.strip()]
    if not linhas:
        return "erro (sem saída)" if erro else "(sem saída)"
    for rx in _RX_RESUMO if comando is None or roda_testes(comando) else ():
        for linha in reversed(linhas):
            m = rx.search(linha)
            if m:
                achado = m.group(0).strip(" =")
                return sem_segredo(_curto(("erro: " if erro else "") + achado, 120))
    escolhida = linhas[0] if erro else linhas[-1]
    return sem_segredo(_curto(("erro: " if erro else "") + escolhida, 120))


_RX_COMMIT = re.compile(r"^\[[^\]\s]+(?: \([^)]*\))? ([0-9a-f]{7,40})\] (.+)$", re.MULTILINE)


def commit_no_retorno(texto: str) -> tuple[str, str] | None:
    """A linha "[main a1b2c3d] mensagem" do git commit, se houver."""
    m = _RX_COMMIT.search(texto or "")
    return (m.group(1)[:7], m.group(2).strip()) if m else None


def ultimo_commit(raiz: Path | None = None) -> tuple[str, str] | None:
    """(hash curto, mensagem) do HEAD; None se não houver Git ou commit."""
    try:
        r = subprocess.run(
            ["git", "log", "-1", "--format=%h%x00%s"],
            check=False,
            cwd=str(raiz or ponte.config().raiz_projeto),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0 or "\x00" not in r.stdout:
        return None
    h, msg = r.stdout.strip().split("\x00", 1)
    return h, msg


FERRAMENTAS_DE_SUBAGENTE = ("Agent", "Task")  # a chamada que abre um subagente


class Tradutor:
    """Mensagem do SDK → eventos {tipo, texto, ...}. Usa o nome da classe (o cliente falso dos
    testes imita as mesmas classes). Guarda os comandos pedidos para casar cada um com o seu
    Resultado e, depois de um git commit, registrar a linha Commit.

    Tipos: inicio · resumo (o resumo do contexto) · texto (Claude) · leitura · edicao (+N −M) · comando · retorno (Resultado
    do comando) · commit · subagente (chamada da ferramenta Agent ou Task) · subagente_fim (o
    retorno dela: o subagente terminou) · ferramenta (as outras) · resultado (fim do turno).

    Agente de cada evento: evento de mensagem de subagente leva "agente" com o
    parent_tool_use_id da mensagem do SDK (o id da chamada Agent que o abriu); do agente principal,
    sem o campo. Comando, retorno e commit levam "cmd" com o id da chamada da ferramenta, para o
    retorno casar com o seu comando mesmo com agentes intercalados. A mensagem de um subagente pode
    chegar depois do retorno da Agent: o agente vem de cada mensagem, nunca de uma ordem esperada."""

    def __init__(self, raiz: Path | None = None, commit_inicial=None):
        self.raiz = raiz
        self.pendentes: dict[str, dict] = {}
        self.subagentes: dict[str, str] = {}  # id da chamada Agent → nome dado ao subagente
        self.commit = commit_inicial

    def __call__(self, msg) -> list[dict]:
        eventos = self._traduzir(msg)
        agente = getattr(msg, "parent_tool_use_id", None)
        if agente and type(msg).__name__ in ("AssistantMessage", "UserMessage"):
            for ev in eventos:
                ev["agente"] = str(agente)
        return eventos

    def _traduzir(self, msg) -> list[dict]:
        tipo = type(msg).__name__
        if tipo == "SystemMessage":
            return self._sistema(msg)
        if tipo == "AssistantMessage":
            eventos = []
            for bloco in getattr(msg, "content", []) or []:
                b = type(bloco).__name__
                if b == "TextBlock" and getattr(bloco, "text", "").strip():
                    eventos.append(com_inteiro({"tipo": "texto", "texto": sem_segredo(_curto(bloco.text))}, bloco.text))
                elif b == "ToolUseBlock":
                    eventos.append(self._uso(bloco))
            return eventos
        if tipo == "UserMessage":
            eventos = []
            conteudo = getattr(msg, "content", None)
            for bloco in conteudo if isinstance(conteudo, list) else []:
                if type(bloco).__name__ == "ToolResultBlock":
                    eventos += self._retorno(bloco)
            return eventos
        if tipo == "ResultMessage":
            return [
                {
                    "tipo": "resultado",
                    "texto": _curto(getattr(msg, "result", "") or getattr(msg, "subtype", "")),
                    "subtipo": getattr(msg, "subtype", None),
                    "erro": bool(getattr(msg, "is_error", False)),
                }
            ]
        return []

    @staticmethod
    def _sistema(msg) -> list[dict]:
        dados = getattr(msg, "data", {}) or {}
        if getattr(msg, "subtype", "") == SUBTIPO_RESUMO:
            return [evento_do_resumo(dados)]
        if getattr(msg, "subtype", "") != "init":
            return []
        servidores = [s.get("name") for s in dados.get("mcp_servers") or []]
        return [
            {
                "tipo": "inicio",
                "texto": f"sessão {dados.get('session_id')}",
                "sessao": dados.get("session_id"),
                "modelo": dados.get("model"),
                "permissao": dados.get("permissionMode"),
                "ferramentas": list(dados.get("tools") or []),
                "mcp": servidores,
            }
        ]

    def _uso(self, bloco) -> dict:
        nome = getattr(bloco, "name", "") or ""
        entrada = getattr(bloco, "input", None) or {}
        ident = getattr(bloco, "id", None)
        if nome in ("Bash", "PowerShell") and entrada.get("command"):
            ev = {"tipo": "comando", "texto": primeira_linha(entrada["command"])}
            if ident:
                ev["cmd"] = str(ident)
                self.pendentes[ident] = {
                    "comando": str(entrada["command"]),
                    "commit": "git commit" in str(entrada["command"]),
                }
            return ev
        if nome in FERRAMENTAS_DE_SUBAGENTE:
            return self._subagente(nome, entrada, ident)
        if nome == "Read" and entrada.get("file_path"):
            return {"tipo": "leitura", "texto": _relativo(entrada["file_path"])}
        if nome in ("Edit", "Write", "MultiEdit") and entrada.get("file_path"):
            return self._edicao(nome, entrada)
        return {"tipo": "ferramenta", "texto": resumo_ferramenta(nome, entrada)}

    def _edicao(self, nome: str, entrada: dict) -> dict:
        arquivo = _relativo(entrada["file_path"])
        if nome == "Write":
            try:
                antes = Path(entrada["file_path"]).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                antes = ""
            mais, menos = contar_linhas(antes, str(entrada.get("content") or ""))
        else:
            trocas = entrada.get("edits") or [entrada]
            mais = menos = 0
            for t in trocas:
                a, b = contar_linhas(str(t.get("old_string") or ""), str(t.get("new_string") or ""))
                mais, menos = mais + a, menos + b
        return {
            "tipo": "edicao",
            "texto": f"{arquivo} (+{mais} -{menos})",
            "arquivo": arquivo,
            "mais": mais,
            "menos": menos,
        }

    def _subagente(self, nome: str, entrada: dict, ident) -> dict:
        """A chamada da Agent (ou Task): o id dela (o parent_tool_use_id das mensagens do
        subagente) e o nome dado ao subagente (name; sem ele, a description)."""
        dado = entrada.get("name") or entrada.get("description") or entrada.get("subagent_type")
        apelido = sem_segredo(_curto(dado or nome, 80))
        ev = {"tipo": "subagente", "texto": resumo_ferramenta(nome, entrada), "nome": apelido}
        if entrada.get("subagent_type"):
            ev["papel"] = sem_segredo(_curto(entrada["subagent_type"], 80))
        if entrada.get("model"):
            ev["modelo"] = sem_segredo(_curto(entrada["model"], 80))
        if ident:
            ev["id"] = str(ident)
            self.subagentes[str(ident)] = apelido
        return ev

    def _retorno(self, bloco) -> list[dict]:
        ident = getattr(bloco, "tool_use_id", None)
        if ident is not None and str(ident) in self.subagentes:
            return [self._fim_do_subagente(bloco, str(ident))]
        pedido = self.pendentes.pop(ident, None)
        if not pedido:
            return []
        erro = bool(getattr(bloco, "is_error", False))
        texto = _texto_do_retorno(getattr(bloco, "content", None))
        resumo = resumo_retorno(texto, erro, comando=pedido.get("comando") or "")
        eventos = [{"tipo": "retorno", "texto": resumo, "erro": erro, "cmd": str(ident)}]
        if pedido.get("commit"):
            achado = commit_no_retorno(texto) or ultimo_commit(self.raiz)
            if achado and achado[0] != (self.commit[0] if self.commit else None):
                self.commit = achado
                eventos.append(
                    {
                        "tipo": "commit",
                        "texto": sem_segredo(_curto(f"{achado[0]} {achado[1]}", 200)),
                        "hash": achado[0],
                        "cmd": str(ident),
                    }
                )
        return eventos

    def _fim_do_subagente(self, bloco, ident: str) -> dict:
        """O retorno da Agent: o subagente terminou (o nome fica para os eventos que chegarem
        depois, que seguem com o agente da própria mensagem)."""
        erro = bool(getattr(bloco, "is_error", False))
        texto = _texto_do_retorno(getattr(bloco, "content", None))
        return {
            "tipo": "subagente_fim",
            "texto": resumo_retorno(texto, erro, comando=""),
            "id": ident,
            "nome": self.subagentes[ident],
            "erro": erro,
        }


SUBTIPO_RESUMO = "compact_boundary"  # o aviso do resumo automático do Claude Code (SystemMessage)
MOTIVOS_DO_RESUMO = {"auto": "automático", "manual": "pedido"}
LIMITE_LEITURA_RESUMO_S = 5.0  # a leitura do limite em vigor no começo: passou disto, segue sem o número


def _milhar(n) -> str:
    return f"{n:,}".replace(",", ".") if isinstance(n, int) else "?"


def evento_do_resumo(dados: dict) -> dict:
    """O evento "resumo" de um SystemMessage compact_boundary: o motivo (automático ou pedido), os tokens de antes e
    de depois e a duração. Campo que não veio sai None (nunca 0)."""
    meta = dados.get("compact_metadata") if isinstance(dados.get("compact_metadata"), dict) else {}
    gatilho = meta.get("trigger")
    motivo = MOTIVOS_DO_RESUMO.get(gatilho, gatilho if isinstance(gatilho, str) else None)
    antes, depois = _inteiro(meta.get("pre_tokens")), _inteiro(meta.get("post_tokens"))
    ms = _numero(meta.get("duration_ms"))
    duracao = round(ms / 1000, 1) if ms is not None else None
    texto = (f"resumo {motivo or 'sem motivo lido'} do contexto: {_milhar(antes)} → {_milhar(depois)} tokens"
             + (f" em {str(duracao).replace('.', ',')} s" if duracao is not None else ""))  # fmt: skip
    return {"tipo": "resumo", "texto": texto, "motivo": motivo, "tokens_antes": antes, "tokens_depois": depois,
            "duracao_s": duracao}  # fmt: skip


def _inteiro(valor):
    return valor if isinstance(valor, int) and not isinstance(valor, bool) else None


async def ler_limite_do_resumo(cliente, limite_s: float = LIMITE_LEITURA_RESUMO_S) -> dict:
    """O limite do resumo automático em vigor na sessão, lido logo depois de conectar, sem pedido (sem gastar
    modelo): {"janela", "limite", "ligado"}. Não deu (cliente sem a leitura, demora além de `limite_s`, erro):
    os três None e o motivo. Nunca derruba nem atrasa a Sprint além de `limite_s`. Só lê: não fixa limite."""
    vazio = {"janela": None, "limite": None, "ligado": None}
    ler = getattr(cliente, "get_context_usage", None)
    if ler is None:
        return {**vazio, "motivo": "o cliente do Agent SDK não tem a leitura do contexto (get_context_usage)"}
    try:
        uso = await asyncio.wait_for(ler(), timeout=limite_s)
    except TimeoutError:
        return {**vazio, "motivo": f"a leitura do contexto não respondeu em {limite_s:g} s"}
    except Exception as e:  # noqa: BLE001 (a leitura nunca derruba a Sprint)
        return {**vazio, "motivo": f"a leitura do contexto falhou ({type(e).__name__}: {_curto(str(e), 150)})"}
    if not isinstance(uso, dict):
        return {**vazio, "motivo": "a leitura do contexto não devolveu os números"}
    ligado = uso.get("isAutoCompactEnabled")
    r = {"janela": _inteiro(uso.get("maxTokens")), "limite": _inteiro(uso.get("autoCompactThreshold")),
         "ligado": ligado if isinstance(ligado, bool) else None}  # fmt: skip
    if r["limite"] is None:
        r["motivo"] = "a leitura do contexto veio sem o limite do resumo (autoCompactThreshold)"
    return r


VARIAVEL_JANELA_DO_RESUMO = "CLAUDE_CODE_AUTO_COMPACT_WINDOW"  # a variável que fixa a janela (vale sobre a configuração)
BANDEIRA_JANELA_AUTO = "tengu_glimmering_blanket"  # a configuração remota, em cache no ~/.claude.json, com a janela "auto" por modelo


def _janela_em_texto(v) -> int | str | None:
    """200000, "200k", "1m" ou "auto" → o número (ou "auto"); o que não se lê, None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if not isinstance(v, str):
        return None
    t = v.strip().lower().replace("_", "")
    if t == "auto":
        return "auto"
    mult = {"k": 1000, "m": 1000000}.get(t[-1:], 1)
    try:
        n = int(float(t[:-1] if mult > 1 else t) * mult)
    except ValueError:
        return None
    return n if n > 0 else None


def _ler_json_local(caminho: Path) -> dict:
    try:
        d = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def conferir_janela_do_resumo(lim: dict | None, modelo: str | None, casa: Path | None = None, ambiente=None) -> dict | None:
    """A janela do resumo em vigor de verdade, sem pedido ao modelo. O get_context_usage do Agent SDK dá o limite da
    janela inteira do modelo (1.000.000 → 967.000), mas o resumo segue a janela do resumo: a variável
    CLAUDE_CODE_AUTO_COMPACT_WINDOW, se houver; senão, o autoCompactWindow do modelo no settings.json do usuário; com
    "auto", a janela do modelo na configuração remota em cache (~/.claude.json). Achada uma janela menor que a lida,
    grava janela_do_resumo e a origem, e o limite fica "não confirmado" (o ponto exato dentro da janela não se lê
    daqui). Nunca levanta; sem o que conferir, devolve `lim` como veio."""
    if not isinstance(lim, dict) or not modelo:
        return lim
    casa = casa or Path.home()
    ambiente = os.environ if ambiente is None else ambiente
    try:
        janela, origem = None, None
        var = _janela_em_texto(ambiente.get(VARIAVEL_JANELA_DO_RESUMO))
        if var is not None:
            janela, origem = var, f"variável {VARIAVEL_JANELA_DO_RESUMO}"
        else:
            cfg = _ler_json_local(casa / ".claude" / "settings.json")
            por_modelo = cfg.get("modelSettings") if isinstance(cfg.get("modelSettings"), dict) else {}
            do_modelo = por_modelo.get(modelo) if isinstance(por_modelo.get(modelo), dict) else {}
            v = _janela_em_texto(do_modelo.get("autoCompactWindow", cfg.get("autoCompactWindow")))
            if v is not None:
                janela, origem = v, f"autoCompactWindow de {modelo} no settings.json do usuário"
        if janela == "auto":
            feats = _ler_json_local(casa / ".claude.json").get("cachedGrowthBookFeatures")
            band = feats.get(BANDEIRA_JANELA_AUTO) if isinstance(feats, dict) else None
            jan = band.get("windows") if isinstance(band, dict) else None
            n = _inteiro(jan.get(modelo)) if isinstance(jan, dict) else None
            if n is None:
                return {**lim, "janela_do_resumo": None, "limite_confirmado": False, "janela_origem": origem + ' ("auto")',
                        "motivo": "não confirmado: o modelo está no autoCompactWindow \"auto\" e a janela dele não está na "
                                  "configuração em cache (~/.claude.json); o limite lido do Agent SDK é o da janela inteira"}  # fmt: skip
            janela, origem = n, origem + f' ("auto": {BANDEIRA_JANELA_AUTO} em cache no ~/.claude.json)'
        if not isinstance(janela, int):
            return lim
        lida = lim.get("janela")
        if isinstance(lida, int) and janela >= lida:
            return {**lim, "janela_do_resumo": lida, "janela_origem": origem, "limite_confirmado": True}
        return {**lim, "janela_do_resumo": janela, "janela_origem": origem, "limite_confirmado": False,
                "motivo": f"não confirmado: o resumo segue a janela de {_milhar(janela)} tokens ({origem}), não a de "
                          f"{_milhar(lida)} que o Agent SDK informa; o ponto exato dentro dela não se lê daqui"}  # fmt: skip
    except Exception as e:  # noqa: BLE001 (a conferência nunca derruba a Sprint)
        return {**lim, "limite_confirmado": False, "motivo": f"não confirmado: a conferência da janela falhou ({type(e).__name__})"}


def traduzir(msg) -> list[dict]:
    """Tradução sem memória (uma mensagem só); a execução usa um Tradutor."""
    return Tradutor()(msg)


# ── Números do resultado do SDK (estado.json) ────────────────────────────────

# usage do SDK → nomes do estado.json (entrada, saída, cache criado, cache lido)
CHAVES_TOKENS = {
    "entrada": "input_tokens",
    "saida": "output_tokens",
    "cache_criado": "cache_creation_input_tokens",
    "cache_lido": "cache_read_input_tokens",
}


def _numero(valor):
    """O número como veio; o que não for número vira None (nunca 0, nunca estimado)."""
    return valor if isinstance(valor, int | float) and not isinstance(valor, bool) else None


def tokens_do_uso(uso) -> dict | None:
    """Os tokens do `usage` do ResultMessage, como vieram. Sem usage (ou usage que não é
    dicionário): None. Chave ausente no usage: None naquela chave."""
    if not isinstance(uso, dict):
        return None
    return {nome: _numero(uso.get(chave)) for nome, chave in CHAVES_TOKENS.items()}


def numeros_do_resultado(msg) -> dict:
    """Os campos do ResultMessage que vão para o estado.json. O que o SDK não trouxer fica None:
    nada é calculado nem estimado."""
    subtipo = getattr(msg, "subtype", None)
    return {
        "sessao": getattr(msg, "session_id", None),
        "turnos": _numero(getattr(msg, "num_turns", None)),
        "custo_usd": _numero(getattr(msg, "total_cost_usd", None)),
        "tokens": tokens_do_uso(getattr(msg, "usage", None)),
        "duration_ms": _numero(getattr(msg, "duration_ms", None)),
        "duration_api_ms": _numero(getattr(msg, "duration_api_ms", None)),
        "subtype": subtipo if isinstance(subtipo, str) else None,
    }


# ── Execução ─────────────────────────────────────────────────────────────────


async def _vigiar_parada(pasta: Path, cliente, sinal: dict) -> None:
    while True:
        await asyncio.sleep(INTERVALO_PARAR_S)
        if (pasta / "parar").exists():
            sinal["parado"] = True
            ponte.registrar_evento(pasta, "parar", "interrompendo o Claude Code")
            await cliente.interrupt()
            return
        if not sinal.get("fila_vista"):  # bilhete que chega à fila durante o lote: a marca fica (fila.situacao_da_fila)
            sinal["fila_vista"] = marcar_fila_vista(pasta)


async def _vigiar_fila(pasta: Path) -> None:
    """A marca fila_vista do começo ao fim do lote: com o Claude Code, na leitura do revisor e no resto, até o fim do
    executar. A espera do veredicto do tester prende o laço do asyncio, e a marca de lá vem do próprio laço dela
    (veredicto_no_fim). Sai quando a marca está gravada."""
    while not marcar_fila_vista(pasta):
        await asyncio.sleep(INTERVALO_PARAR_S)


ESPERA_SEM_NUMERO_S = 180.0  # parada ligada e nenhum envio do Claude Code nesse tempo: a telemetria não vem


def parada_inativa(pasta: Path, sinal: dict, motivo: str) -> None:
    """Parada automática ligada, mas sem número do contador: um evento "aviso" com o motivo, uma
    vez só, parada_inativa_motivo no estado.json, e o lote segue sem parada automática."""
    if sinal.get("limite_encerrado"):
        return
    sinal["limite_encerrado"] = True
    texto = f"a parada automática não vai funcionar nesta Sprint: {motivo}"
    ponte.atualizar_estado(pasta, parada_inativa_motivo=motivo)
    ponte.registrar_evento(pasta, "aviso", texto, campo=f"custo.{configuracao.CAMPO_PARADA}")


def pedir_parada_pelo_limite(pasta: Path, sinal: dict, custo: float) -> bool:
    """O custo próprio chegou ao limite: grava o pedido de parar no fim do item no mesmo arquivo
    do botão (ponte.gravar_pedido, criação exclusiva), o evento "parar" com a origem e, no estado.json,
    limite_atingido_em, limite_custo_usd e parada_origem. Uma vez só. Pedido do operador já na pasta:
    vale o dele (nenhum evento novo, nenhum segundo recado). Devolve True se o pedido foi do limite."""
    if sinal.get("limite_encerrado"):
        return False
    sinal["limite_encerrado"] = True
    limite = sinal["limite"]
    hora, criado = ponte.gravar_pedido(pasta, ponte.ARQUIVO_PARAR_NO_ITEM)
    if not criado:
        if sinal.get("origem") is None:
            sinal["origem"] = ORIGEM_OPERADOR
        return False
    sinal["origem"] = ORIGEM_LIMITE
    ponte.atualizar_estado(pasta, parada_origem=ORIGEM_LIMITE, limite_atingido_em=hora,
                           limite_custo_usd=round(float(custo), 6))  # fmt: skip
    ponte.registrar_evento(
        pasta, "parar", f"limite de {configuracao.dinheiro(limite)} alcançado: parada pedida no fim da tarefa em curso",
        modo="item", origem=ORIGEM_LIMITE, limite_usd=limite, custo_usd=round(float(custo), 6),
    )  # fmt: skip
    return True


def conferir_limite(pasta: Path, receptor: contador.Contador | None, sinal: dict, decorrido_s: float) -> None:
    """Uma volta da vigia do limite: com a parada ligada (sinal["limite"]), compara o custo próprio do
    contador (≥) e pede a parada no fim do item. Sem número: espera; nenhum envio do Claude Code depois
    de ESPERA_SEM_NUMERO_S → parada_inativa. Nunca levanta: falha do contador vira parada_inativa."""
    if sinal.get("limite") is None or sinal.get("limite_encerrado"):
        return
    if receptor is None:
        parada_inativa(pasta, sinal, SEM_CONTADOR_NO_COMMIT)
        return
    try:
        resumo = receptor.resumo()
    except Exception as e:  # noqa: BLE001 (o contador nunca derruba o lote)
        parada_inativa(pasta, sinal, f"contador sem resposta: {type(e).__name__}: {e}")
        return
    custo = _numero(resumo.get("custo_usd"))
    if custo is None:
        if not resumo.get("envios") and decorrido_s >= ESPERA_SEM_NUMERO_S:
            parada_inativa(pasta, sinal, resumo.get("motivo") or "contador sem número")
        return
    if custo >= sinal["limite"]:
        pedir_parada_pelo_limite(pasta, sinal, custo)


async def _vigiar_limite(pasta: Path, receptor: contador.Contador | None, sinal: dict) -> None:
    inicio = asyncio.get_running_loop().time()
    while not sinal.get("limite_encerrado"):
        await asyncio.sleep(INTERVALO_PARAR_S)
        conferir_limite(pasta, receptor, sinal, asyncio.get_running_loop().time() - inicio)


CAMPO_LIMITES = "limites_lote"  # estado.json: o aviso e a parada automática do início do lote


_RX_K = re.compile(r"^\s*(\d+)\s*/\s*\d+")


def motivo_da_parada(origem: str | None, limite: float | None, k: str | None) -> str:
    """"parado pelo operador no fim da tarefa k" ou "parado pelo limite de US$ X no fim da tarefa k"
    (até o lote 43, "no fim do item k"; o observa lê os dois)."""
    quem = (f"pelo limite de {configuracao.dinheiro(limite)}" if origem == ORIGEM_LIMITE and limite is not None
            else "pelo operador")  # fmt: skip
    return f"parado {quem} no fim da tarefa" + (f" {k}" if k else "")


def estado_da_parada_no_item(raiz: Path | None = None, origem: str | None = None, limite: float | None = None) -> dict:
    """O fim com o recado entregue: "parado", com o motivo (quem pediu: o operador ou o
    limite) e o item (k do último [x] do andamento.md; sem ele, sem o número), o último feito e o
    primeiro sem [x]."""
    itens = ponte.itens_marcados(raiz)
    k = _RX_K.match(itens["ultimo_feito"] or "")
    return {
        "estado": ponte.PARADO,
        "motivo": motivo_da_parada(origem, limite, k.group(1) if k else None),
        "parada_origem": origem or ORIGEM_OPERADOR,
        "parado_em": ponte.agora(),
        "ultimo_feito": itens["ultimo_feito"],
        "primeiro_pendente": itens["primeiro_pendente"],
    }


MOTIVO_VAZIA_CONTINUACAO = (
    "a continuação voltou vazia: o Claude Code terminou com zero turnos, sem erro e sem bilhete de volta novo; "
    "nada foi feito e a mesma mensagem pode ser reenviada"
)
MOTIVO_VAZIA_ENTREGA = (
    "a entrega voltou vazia: o Claude Code terminou com zero turnos, sem erro e sem bilhete de volta; "
    "a Sprint não começou, nada foi feito e a mesma mensagem pode ser reenviada"
)


def _vazia(pasta: Path) -> dict:
    """O estado da execução que voltou vazia: segue esperando resposta (o responder continua aceito), com o
    campo vazia e o motivo da continuação ou da primeira entrega do lote (pedido.json com resume ou não)."""
    try:
        continuacao = bool(ponte.ler_json(pasta / "pedido.json").get("resume"))
    except (OSError, ValueError):
        continuacao = False
    motivo = MOTIVO_VAZIA_CONTINUACAO if continuacao else MOTIVO_VAZIA_ENTREGA
    return {"estado": ponte.ESPERANDO, "motivo": motivo, "vazia": True}


def estado_final(pasta: Path, bilhete_antes: str | None, resultado: dict) -> dict:
    """Decide o estado ao fim do turno: terminado (bilhete de volta novo e não parcial) ou
    esperando resposta (bilhete parcial, ou terminou sem bilhete novo). Sem bilhete novo e com zero
    turnos no resultado do SDK (0, não ausente), a execução voltou vazia: nada foi feito (_vazia)."""
    if resultado.get("erro"):
        return {
            "estado": ponte.ERRO,
            "erro": resultado.get("texto") or "o Claude Code terminou com erro",
        }
    try:
        depois = ponte.ultimo_bilhete_de_volta()
    except OSError as e:
        return {"estado": ponte.ERRO, "erro": f"não consegui ler o ponte.md: {e}"}
    if not depois or depois == bilhete_antes:
        if resultado.get("turnos") == 0:  # 0 do SDK; None (ausente) fica como antes
            return _vazia(pasta)
        return {
            "estado": ponte.ESPERANDO,
            "motivo": "o turno terminou sem bilhete de volta novo no ponte.md; leia o fim em saida.md",
        }
    if bilhete_parcial(depois):
        return {"estado": ponte.ESPERANDO, "motivo": "bilhete parcial: a Sprint espera uma resposta"}
    return {"estado": ponte.TERMINADO}


def bilhete_parcial(bilhete: str) -> bool:
    """"parcial" só conta na primeira linha do bilhete de volta (o cabeçalho) e na linha
    "Fase: … · Lote: …" (ou "Onda: …", "Release: …", "… · Sprint: …"; ou "Lote: …", do formato antigo, a regra
    do linha_fixa.py), procurada logo abaixo dele. Citar "o bilhete parcial" no texto não faz um lote completo
    esperar resposta. Conta também uma linha própria no começo da volta, antes da primeira seção (STATUS POR ITEM),
    com o formato que a ponte pede ao Claude Code: "Sprint N parcial: …" (ou "lote N parcial: …", o de antes),
    sempre com os dois-pontos: "Sprint 44 parcial foi aprovada", numa linha própria, não conta."""
    linhas = bilhete.splitlines()
    vistas = linhas[:1] + [next((x for x in linhas[1:6] if linha_fixa.RX_COMECO_DA_LINHA.match(x)), "")]
    if any("parcial" in x.lower() for x in vistas):
        return True
    for x in linhas[1:9]:
        if _RX_SECAO_DA_VOLTA.match(x):
            break
        if _RX_SPRINT_PARCIAL.match(x):
            return True
    return False


_RX_SPRINT_PARCIAL = re.compile(r"^\s*(?:sprint|lote)\s+\d+\s+parcial\s*:", re.IGNORECASE)  # com dois-pontos
_RX_SECAO_DA_VOLTA = re.compile(r"^[A-ZÀ-Ú][A-ZÀ-Ú ]{3,}$")  # um título de seção: STATUS POR ITEM, TESTES E ...


def commit_atual(raiz: Path) -> str | None:
    """O hash completo do HEAD; None sem git ou sem commit."""
    try:
        r = subprocess.run(
            ["git", "rev-parse", "--verify", "-q", "HEAD"],
            check=False,
            cwd=str(raiz),
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return r.stdout.strip() or None


def _modulo_placar():
    """tools-bridge/placar/placar.py, importado só no fim (os testes trocam esta função)."""
    pasta = str(Path(__file__).resolve().parents[1] / "placar")
    if pasta not in sys.path:
        sys.path.insert(0, pasta)
    import placar

    return placar


def gravar_o_placar(pasta: Path, regravar: bool = False) -> None:
    """Grava o placar da execução (bridge-notes/placares/<id>.json). Se falhar, registra um
    evento "aviso" com o motivo e segue: o lote nunca cai pelo placar, e o erro nunca fica em
    silêncio. Com regravar (só a fila, depois da decisão), troca o placar que o fim do lote gravou."""
    try:
        _modulo_placar().gravar_placar(pasta, ponte.config(), regravar=regravar)
    except Exception as e:  # noqa: BLE001 (o placar não derruba o lote; o motivo vai no aviso)
        ponte.registrar_evento(pasta, "aviso", f"Métricas não gravadas: {type(e).__name__}: {e}")


async def executar(pasta: Path, fabrica=fabrica_sdk) -> dict:
    """Roda o lote e, em todos os finais (terminado, esperando, parado e erro), guarda o commit
    do fim no estado.json e grava o placar. Devolve o estado final."""
    try:
        raiz = ponte.config().raiz_projeto
    except ponte.ErroPonte as e:
        return erro_de_configuracao(pasta, e)
    campos = {"commit_inicio": commit_atual(raiz)}
    campos[CAMPO_LIMITES] = limites_do_inicio(pasta)
    ponte.atualizar_estado(pasta, **campos)
    vigia_fila = asyncio.create_task(_vigiar_fila(pasta))
    conta_da_vigia = asyncio.create_task(_vigiar_a_vigia(pasta))
    try:
        await _executar_lote(pasta, fabrica)
    except ponte.ErroPonte as e:  # erro com motivo fora do trecho do modelo: nunca "rodando" para sempre
        motivo = str(e)
        ponte.registrar_evento(pasta, "erro", motivo)
        ponte.atualizar_estado(pasta, estado=ponte.ERRO, fim=ponte.agora(), erro=motivo)
    finally:
        vigia_fila.cancel()
        conta_da_vigia.cancel()
        registrar_a_vigia(pasta, NO_FIM)
        encerrar_tester(pasta)  # em todo final (sem tester, nada)
        marcar_fila_vista(pasta)  # antes do placar e da decisão: caindo entre os dois, a marca já está gravada
        ponte.atualizar_estado(pasta, commit_fim=commit_atual(raiz) if raiz else None)
        gravar_o_placar(pasta)
    seguir_a_fila(pasta)  # depois do estado final e do placar gravados
    return ponte.ler_json(pasta / "estado.json")


def _modulo_fila():
    """tools-bridge/ponte/fila.py, importado no uso (os testes trocam esta função)."""
    import fila

    return fila


def marcar_fila_vista(pasta: Path) -> bool:
    """Bilhete esperando em bridge-notes\\fila\\ durante o lote: o campo fila_vista no estado.json (fila.marcar_vista),
    uma vez só. É ele que separa o executor que caiu antes de decidir (a fila parou) dos bilhetes gravados depois do
    lote (a fila ainda não começou). Nunca derruba o lote."""
    try:
        return bool(_modulo_fila().marcar_vista(pasta))
    except Exception:  # noqa: BLE001 (a marca é só para mostrar; falhando, o lote segue)
        return False


def seguir_a_fila(pasta: Path) -> None:
    """A fila de bilhetes decide no fim do lote (fila.decidir): segue com o próximo bilhete, para com o motivo no
    campo fila do estado.json ou, sem bilhete esperando, não muda nada. Com decisão, o placar é gravado de novo,
    com o bloco fila, pelo gancho placar: parando ou terminando, logo depois de gravar a decisão; seguindo, antes
    de o próximo lote começar. Nunca derruba o fim do lote."""
    try:
        _modulo_fila().decidir(pasta, placar=lambda p: gravar_o_placar(p, regravar=True))
    except Exception as e:  # noqa: BLE001 (a fila nunca derruba o lote; o motivo vai no aviso)
        ponte.registrar_evento(pasta, "aviso", f"a fila não decidiu: {type(e).__name__}: {e}")


def _meu_pid() -> dict:
    """O pid deste processo e a hora de início dele (pid_inicio): quem confere se a execução está viva, o Parar e a
    recusa de duas Sprints usam os dois, e um pid reaproveitado por outro programa não conta."""
    return {"pid": os.getpid(), "pid_inicio": ponte.grupo.inicio_do_processo(os.getpid())}


def erro_de_configuracao(pasta: Path, e: BaseException) -> dict:
    """bridge.yaml que não carrega: a execução termina como "erro", com fim e o motivo
    inteiro no estado.json e nos eventos, sem chamar o modelo. Grava só com a pasta da execução
    (sem configuração, ponte.config() falha em todo lugar); o placar tenta e, sem configuração,
    deixa o próprio aviso."""
    motivo = f"bridge.yaml não carrega, a Sprint não começou: {e}"
    ponte.registrar_evento(pasta, "erro", motivo)
    estado = ponte.atualizar_estado(
        pasta, **_meu_pid(), estado=ponte.ERRO, fim=ponte.agora(), erro=motivo, commit_inicio=None
    )
    ponte.registrar_evento(pasta, "fim", motivo)
    gravar_o_placar(pasta)
    return ponte.ler_json(pasta / "estado.json") or estado


def abrir_contador(pasta: Path) -> contador.Contador | None:
    """Abre o contador de custo. Falha → custo.json com o motivo, evento "aviso" e None: o lote
    segue sem contador, nunca para por ele."""
    try:
        receptor = contador.Contador(pasta)
        receptor.abrir()
    except Exception as e:  # noqa: BLE001 (falha do contador nunca para o lote; o motivo vai no aviso)
        motivo = f"o receptor do contador não abriu: {type(e).__name__}: {e}"
        try:
            contador.gravar_sem_contador(pasta, motivo)
        except OSError:
            pass
        ponte.registrar_evento(pasta, "aviso", f"Sprint sem contador de custo: {motivo}")
        return None
    ponte.registrar_evento(pasta, "contador", f"contador de custo aberto em 127.0.0.1:{receptor.porta}")
    return receptor


SEM_CONTADOR_NO_COMMIT = "Sprint sem contador de custo"


def custo_no_commit(receptor: contador.Contador | None) -> tuple[float | None, str | None]:
    """(custo acumulado do contador agora, motivo quando não há número) para o evento "commit".
    O placar faz a diferença entre dois commits; nada é estimado aqui."""
    if receptor is None:
        return None, SEM_CONTADOR_NO_COMMIT
    try:
        resumo = receptor.resumo()
    except Exception as e:  # noqa: BLE001 (o custo do commit nunca para o lote)
        return None, f"contador sem resposta: {type(e).__name__}: {e}"
    valor = _numero(resumo.get("custo_usd"))
    return valor, None if valor is not None else (resumo.get("motivo") or "contador sem número")


def custo_da_origem(pasta: Path) -> tuple[bool, float | None]:
    """(é continuação, custo final da execução de origem) pelo pedido.json e pelo estado.json da origem."""
    origem = ponte.ler_json(pasta / "pedido.json").get("origem")
    if not origem:
        return False, None
    try:
        custo = ponte.ler_json(pasta.parent / str(origem) / "estado.json").get("custo_usd")
    except (OSError, ValueError):
        custo = None
    return True, _numero(custo)


def fechar_contador(pasta: Path, receptor: contador.Contador | None) -> None:
    """Espera o último envio, compara com o custo final do SDK e grava no custo.json. Falha →
    aviso com o motivo; o estado do lote não muda."""
    if receptor is None:
        return
    try:
        resumo = receptor.fechar()
        continuacao, origem = custo_da_origem(pasta)
        custo_sdk = ponte.ler_json(pasta / "estado.json").get("custo_usd")
        comparacao = contador.comparar(resumo.get("custo_usd"), custo_sdk, origem, continuacao)
        final = receptor.concluir(comparacao)
        if final.get("custo_usd") is None:
            ponte.registrar_evento(pasta, "aviso", f"contador de custo sem número: {final.get('motivo')}")
        elif final.get("avisos"):
            ponte.registrar_evento(pasta, "aviso", f"contador de custo com {len(final['avisos'])} aviso(s) no custo.json")
        ponte.registrar_evento(
            pasta, "contador", "contador de custo fechado",
            custo_usd=final.get("custo_usd"), chamadas=final.get("chamadas"),
            diferenca_usd=comparacao.get("diferenca_usd"),
        )  # fmt: skip
    except Exception as e:  # noqa: BLE001 (falha do contador nunca muda o lote)
        ponte.registrar_evento(pasta, "aviso", f"contador de custo não fechou: {type(e).__name__}: {e}")


async def _executar_lote(pasta: Path, fabrica=fabrica_sdk) -> dict:
    pedido = ponte.ler_json(pasta / "pedido.json")
    liberar = ponte.normalizar_liberar(pedido.get("liberar"))
    ponte.atualizar_estado(pasta, **_meu_pid(), estado=ponte.RODANDO)
    try:
        ponte.recusar_chave_api()  # nunca cobrar pela API em vez da assinatura
    except ponte.ErroPonte as e:
        ponte.registrar_evento(pasta, "erro", str(e))
        return ponte.atualizar_estado(pasta, estado=ponte.ERRO, fim=ponte.agora(), erro=str(e))
    if (pasta / ponte.ARQUIVO_PARAR).exists():  # a fila repassou o Parar pedido entre dois lotes: nada roda
        texto = "o Parar chegou antes de a Sprint começar (pedido no intervalo da fila): nada rodou"
        ponte.registrar_evento(pasta, "parar", texto)
        ponte.registrar_evento(pasta, "fim", texto)
        return ponte.atualizar_estado(pasta, estado=ponte.PARADO, motivo=texto, parado_em=ponte.agora(), fim=ponte.agora())
    try:
        bilhete_antes = ponte.ultimo_bilhete_de_volta()
    except OSError:
        bilhete_antes = None
    limite = (limites_gravados(pasta) or {}).get(configuracao.CAMPO_PARADA)
    sinal = {"parado": False, "recado_em": None, "origem": None, "limite": _numero(limite)}
    sinal["fila_vista"] = marcar_fila_vista(pasta)
    resultado: dict = {}
    textos: list[str] = []
    cliente = None
    raiz = ponte.config().raiz_projeto
    tradutor = Tradutor(raiz, ultimo_commit(raiz))
    receptor = abrir_contador(pasta)
    if receptor is None:
        conferir_limite(pasta, receptor, sinal, 0.0)  # parada ligada sem contador: o aviso sai já
    cfg_tester = config_do_tester(pasta)
    cfg_revisor = config_do_revisor(pasta)
    subir_tester(pasta, pedido, cfg_tester)
    vigia_limite = None
    try:
        # o Claude Code nasce sem PONTE_BRIDGE_YAML (e, com o contador, sem OTEL_LOG_*)
        with sem_variavel_da_ponte(sem_conteudo=receptor is not None):
            cliente = fabrica(montar_opcoes(pedido, pasta, receptor, sinal))
            await cliente.connect()
        resumos = 0
        ponte.atualizar_estado(pasta, resumo_limite=await ler_limite_do_resumo(cliente), resumos=resumos)
        vigia = asyncio.create_task(_vigiar_parada(pasta, cliente, sinal))
        if sinal["limite"] is not None and not sinal.get("limite_encerrado"):
            vigia_limite = asyncio.create_task(_vigiar_limite(pasta, receptor, sinal))
        try:
            mensagem = mensagem_do_pedido(pedido["mensagem"], texto_do_tester(cfg_tester))
            ponte.registrar_evento(pasta, **evento_do_pedido(mensagem))
            await cliente.query(mensagem)
            async for msg in cliente.receive_response():
                for ev in tradutor(msg):
                    if ev["tipo"] == "inicio":
                        ev["liberado"] = liberar
                    if ev["tipo"] == "commit":  # custo acumulado naquele momento
                        ev["custo_usd"], motivo_custo = custo_no_commit(receptor)
                        if motivo_custo:
                            ev["custo_motivo"] = motivo_custo
                    ponte.registrar_evento(pasta, **ev)
                    if ev["tipo"] == "resumo":
                        resumos += 1
                        ponte.atualizar_estado(pasta, resumos=resumos)
                    if ev["tipo"] == "commit" and sinal["limite"] is not None:
                        if ev.get("custo_usd") is None:  # um item gravado sem número: a parada não tem base
                            parada_inativa(pasta, sinal, ev.get("custo_motivo") or "contador sem número")
                        else:  # o número do commit também confere o limite, sem esperar a vigia
                            conferir_limite(pasta, receptor, sinal, 0.0)
                    if ev["tipo"] == "inicio":  # modelo do evento inicio (None se não veio)
                        campos = {"modelo": ev.get("modelo")}
                        if ev.get("sessao"):
                            campos["sessao"] = ev["sessao"]
                        lim = conferir_janela_do_resumo((ponte.ler_json(pasta / "estado.json") or {}).get("resumo_limite"),
                                                        ev.get("modelo"))  # fmt: skip
                        if lim is not None:
                            campos["resumo_limite"] = lim
                        ponte.atualizar_estado(pasta, **campos)
                    if ev["tipo"] == "inicio" and "navegador" in liberar:
                        ok = navegador_na_sessao(ev)
                        ponte.atualizar_estado(pasta, navegador_disponivel=ok)
                        if not ok:
                            ponte.registrar_evento(
                                pasta,
                                "aviso",
                                "navegador liberado, mas o Claude in Chrome não apareceu na "
                                "sessão (strict_mcp_config ou extensão desligada): a Sprint segue "
                                "sem navegador",
                            )
                    if ev["tipo"] == "texto":
                        textos.append(ev["texto"])
                if type(msg).__name__ == "ResultMessage":
                    resultado = {
                        "erro": bool(getattr(msg, "is_error", False)),
                        "texto": getattr(msg, "result", None) or "",
                        "subtipo": getattr(msg, "subtype", None),
                        "turnos": _numero(getattr(msg, "num_turns", None)),
                    }
                    ponte.atualizar_estado(pasta, **numeros_do_resultado(msg))
        finally:
            vigia.cancel()
            if vigia_limite is not None:
                vigia_limite.cancel()
    except Exception as e:  # noqa: BLE001 (erro nunca em silêncio)
        motivo = motivo_do_erro(e)
        ponte.registrar_evento(pasta, "erro", motivo)
        encerrar_tester(pasta)
        return ponte.atualizar_estado(pasta, estado=ponte.ERRO, fim=ponte.agora(), erro=motivo)
    finally:
        if cliente is not None:
            try:
                await cliente.disconnect()
            except Exception:  # noqa: BLE001, S110 (já desligado)
                pass
        await asyncio.to_thread(fechar_contador, pasta, receptor)  # depois do disconnect: o último envio

    saida = resultado.get("texto") or "\n\n".join(textos)
    (pasta / "saida.md").write_text(saida, encoding="utf-8")
    if sinal["parado"]:
        encerrar_tester(pasta)
        final = {
            "estado": ponte.PARADO,
            "motivo": "interrompido pela ação parar",
            "parado_em": ponte.agora(),
        }
    else:
        final = estado_final(pasta, bilhete_antes, resultado)
        if sinal["recado_em"] and final["estado"] != ponte.ERRO:
            inteiro = final["estado"] == ponte.TERMINADO and ponte.itens_marcados()["primeiro_pendente"] is None
            if not inteiro:
                final = estado_da_parada_no_item(origem=sinal.get("origem"), limite=sinal.get("limite"))
        final = fechar_com_tester(pasta, cfg_tester, final)
        await revisar_o_lote(pasta, cfg_revisor, final, fabrica)
    ponte.registrar_evento(
        pasta, "fim", final.get("motivo") or final.get("erro") or final["estado"]
    )
    return ponte.atualizar_estado(pasta, fim=ponte.agora(), **final)


# ── Cliente falso (PONTE_SDK_FALSO=1, só testes) ─────────────────────────────


class SystemMessage:
    def __init__(self, data, subtype="init"):
        self.subtype, self.data = subtype, data


class TextBlock:
    def __init__(self, text):
        self.text = text


class AssistantMessage:
    def __init__(self, content):
        self.content = content


class ResultMessage:
    """Os mesmos campos que o ResultMessage do claude-agent-sdk 0.2.200 traz e a ponte lê."""

    def __init__(self, result, session_id):
        self.result, self.session_id, self.is_error = result, session_id, False
        self.num_turns, self.total_cost_usd, self.subtype = 1, 0.0, "success"
        self.duration_ms, self.duration_api_ms = 1200, 900
        self.usage = {
            "input_tokens": 10,
            "output_tokens": 5,
            "cache_creation_input_tokens": 2,
            "cache_read_input_tokens": 3,
        }


class ClienteFalso:
    """Imita o ClaudeSDKClient: responde com o texto do pedido, devagar (PONTE_FALSO_S); com
    PONTE_FALSO_BILHETE=1, grava antes um bilhete de volta de ensaio no ponte.md."""

    def __init__(self, opcoes: dict):
        self.opcoes = opcoes
        self.pedido = ""
        self.interrompido = False

    async def connect(self):
        return None

    async def query(self, texto):
        self.pedido = texto

    async def interrupt(self):
        self.interrompido = True

    async def get_context_usage(self):
        return {"maxTokens": 1000000, "autoCompactThreshold": 967000, "isAutoCompactEnabled": True}

    async def receive_response(self):
        sessao = self.opcoes.get("resume") or "sessao-falsa"
        yield SystemMessage(
            {"session_id": sessao, "model": "modelo-falso", "tools": [], "mcp_servers": []}
        )
        if os.environ.get("PONTE_FALSO_RESUMO") == "1":  # um resumo automático de ensaio
            yield SystemMessage({"type": "system", "subtype": SUBTIPO_RESUMO, "compact_metadata": {
                "trigger": "auto", "pre_tokens": 167434, "post_tokens": 11303, "duration_ms": 65470}}, SUBTIPO_RESUMO)
        espera = float(os.environ.get("PONTE_FALSO_S", "0"))
        fim = asyncio.get_running_loop().time() + espera
        while asyncio.get_running_loop().time() < fim and not self.interrompido:
            await asyncio.sleep(0.1)
        if os.environ.get("PONTE_FALSO_BILHETE") == "1" and not self.interrompido:
            with ponte.config().ponte_md.open("a", encoding="utf-8") as f:
                f.write(f"\n---\n\n{ponte.CABECALHO_VOLTA}\nEnsaio sem custo: recebi o pedido.\n")
        yield AssistantMessage([TextBlock(f"recebi: {self.pedido}")])
        yield ResultMessage(f"recebi: {self.pedido}", sessao)

    async def disconnect(self):
        return None


def texto_eficiencia(ef: dict) -> str:
    """A linha do log sobre o modo de eficiência do Windows (eficiencia.ao_comecar)."""
    if ef.get("fora_do_windows"):
        return "modo de eficiência: fora do Windows, nada a desligar"
    antes = ef.get("antes") or {}
    era = (f"controle {antes.get('controle')}, estado {antes.get('estado')}" if antes.get("lido")
           else f"não lido: {antes.get('motivo')}")  # fmt: skip
    if ef.get("desligou"):
        return (f"modo de eficiência desligado neste processo (antes: {era}); os descendentes novos, a cada "
                f"{ef.get('vigia'):g} s no começo, ajustado ao custo de cada volta")  # fmt: skip
    return f"modo de eficiência: não consegui desligar ({ef.get('motivo')}; antes: {era}); a execução segue"


VIGIA_DA_EXECUCAO: eficiencia.Vigia | None = None  # a Vigia que o main deste executor subiu (None nos testes)
NA_FALHA, NO_FIM = "primeira falha", "fim"
INTERVALO_CONTA_VIGIA_S = 1.0


def texto_da_vigia(r: dict, quando: str) -> str:
    base = (f"a Vigia ({quando}): {r.get('descendentes_desligados')} descendentes com o modo de eficiência desligado, "
            f"{r.get('falhas')} falhas")  # fmt: skip
    if r.get("ultima_falha"):
        base += f" (a última: {r['ultima_falha']})"
    if r.get("acabaram_antes"):
        base += f"; {r['acabaram_antes']} acabaram antes de ela abrir (não contam como falha)"
    if r.get("custo_volta_ms") is not None:
        base += f"; volta a cada {str(r.get('intervalo_s')).replace('.', ',')} s, {str(r['custo_volta_ms']).replace('.', ',')} ms de processador"
    return base


def registrar_a_vigia(pasta: Path, quando: str, vigia: eficiencia.Vigia | None = None) -> dict | None:
    """A conta da Vigia (quantos desligou, quantas falhas, a última falha, o intervalo e o custo) num evento
    "eficiencia" e no campo vigia do estado.json. Sem Vigia neste executor (fora do Windows, testes): nada."""
    v = vigia or VIGIA_DA_EXECUCAO
    if v is None:
        return None
    try:
        r = {**v.resumo(), "quando": quando}
        ponte.registrar_evento(pasta, "eficiencia", texto_da_vigia(r, quando), vigia=r)
        ponte.atualizar_estado(pasta, vigia=r)
        return r
    except Exception:  # noqa: BLE001 (o registro é só para mostrar; nunca derruba a Sprint)
        return None


async def _vigiar_a_vigia(pasta: Path, vigia: eficiencia.Vigia | None = None) -> None:
    """Na primeira falha da Vigia, grava a conta na hora (evento e estado.json), uma vez só. Roda no laço do executor,
    que é quem grava o estado.json: a linha da Vigia nunca grava nada (sem duas gravações ao mesmo tempo)."""
    v = vigia or VIGIA_DA_EXECUCAO
    if v is None:
        return
    while not v.falhas:
        await asyncio.sleep(INTERVALO_CONTA_VIGIA_S)
    registrar_a_vigia(pasta, NA_FALHA, v)


def desligar_eficiencia(pasta: Path) -> dict:
    """Desliga o modo de eficiência do Windows 11 neste processo e nos que ele iniciar (eficiencia.ao_comecar) e
    registra o estado lido na execução (evento "eficiencia" e o campo eficiencia do estado.json). Nunca derruba o lote."""
    global VIGIA_DA_EXECUCAO
    try:
        ef = eficiencia.ao_comecar()
        VIGIA_DA_EXECUCAO = eficiencia.vigia()
    except Exception as e:  # noqa: BLE001
        ef = {"desligou": False, "motivo": f"{type(e).__name__}: {e}"}
    try:
        ponte.registrar_evento(pasta, "eficiencia", texto_eficiencia(ef), **ef)
        ponte.atualizar_estado(pasta, eficiencia=ef)
    except Exception:  # noqa: BLE001, S110 (o registro é só para mostrar)
        pass
    return ef


def medir_velocidade(pasta: Path, medir=None) -> dict | None:
    """No começo da Sprint, antes de abrir o Claude Code e antes da Vigia (que mexeria nos filhos medidos): a
    velocidade da ponte neste computador (velocidade.medir, até 5 s). Grava no campo velocidade do estado.json e num
    evento "velocidade"; razão de 1,5 ou mais vira um evento "aviso" com o comando que ajusta. Com o cliente falso
    (testes e ensaio), só mede com PONTE_FALSO_VELOCIDADE=1. Nunca derruba nem para a Sprint."""
    if os.environ.get("PONTE_SDK_FALSO") == "1" and os.environ.get("PONTE_FALSO_VELOCIDADE") != "1":
        return None
    try:
        r = (medir or velocidade.medir)()
    except Exception as e:  # noqa: BLE001
        r = {"medido": False, "motivo": f"{type(e).__name__}: {e}"}
    try:
        ponte.registrar_evento(pasta, "velocidade", velocidade.texto(r), velocidade=r)
        ponte.atualizar_estado(pasta, velocidade=r)
        if velocidade.precisa_de_aviso(r):
            ponte.registrar_evento(pasta, "aviso", velocidade.texto_aviso(r), comando=velocidade.COMANDO_AJUSTE)
    except Exception:  # noqa: BLE001, S110 (o registro é só para mostrar)
        pass
    return r


def main(argv: list[str]) -> int:
    caminho_novo = argv[1:] == [ponte.MARCA_CIM]
    if len(argv) != 1 and not caminho_novo:
        print("uso: python tools-bridge/ponte/executor.py <pasta da execução>", file=sys.stderr)
        return 2
    pasta = Path(argv[0]).resolve()
    if caminho_novo and (pasta / ponte.CIM_CANCELADO).exists():
        return 0  # a ponte desistiu do caminho novo e iniciou outro executor como antes: este sai sem tocar em nada
    fabrica = ClienteFalso if os.environ.get("PONTE_SDK_FALSO") == "1" else fabrica_sdk
    medir_velocidade(pasta)  # antes da Vigia e do Claude Code
    desligar_eficiencia(pasta)
    estado = asyncio.run(executar(pasta, fabrica))
    return 0 if estado.get("estado") != ponte.ERRO else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
