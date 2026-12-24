"""
tools-bridge/ponte/executor.py — executor destacado da ponte.

Iniciado pelo servidor da ponte (ponte.lancar_executor) como processo à parte, que sobrevive ao
fechamento do Claude Desktop. Roda o Claude Code pelo Agent SDK, com o login do dono (assinatura,
nunca a API), cwd na raiz do projeto (projeto.pasta do bridge.yaml) e a mensagem do pedido.json
como pedido; registra tudo na pasta da execução (ver ponte.py). No estado.json, além do estado,
guarda os números do resultado do SDK (custo, tokens, turnos, duração, subtype, modelo) e os
commits do início e do fim; em todo final, grava o placar (tools-bridge/placar/placar.py) em
<bridge-notes>/placares/<id>.json (falha do placar vira evento "aviso", nunca derruba o lote).

Uso (normalmente só pelo servidor):  python tools-bridge/ponte/executor.py <pasta da execução>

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

Ambiente: o executor recebe PONTE_BRIDGE_YAML do servidor (o bridge.yaml em uso), mas o Claude
Code nasce sem ela (sem_variavel_da_ponte): um comando dele que importe a ponte de outra cópia leria
o bridge.yaml errado.

Com PONTE_SDK_FALSO=1 no ambiente, usa um cliente falso (testes; não chama o modelo). Com
PONTE_FALSO_BILHETE=1, o cliente falso também grava um bilhete de volta no ponte.md da
configuração em uso (ensaio sem custo até "terminado"; nunca no ponte.md real de um projeto).
"""

from __future__ import annotations

import asyncio
import contextlib
import difflib
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import configuracao
import contador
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
Claude do chat, a mando do dono. Siga o CLAUDE.md e o método como sempre (andamento em
{andamento}, cartões, commit e push por item, bilhete no fim do {ponte_md}). Não há como
perguntar no meio: se precisar do dono (rodada real, decisão), grave um bilhete parcial
("lote N parcial: esperando …") e termine a resposta. A resposta dele chega nesta mesma sessão.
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


def mensagem_do_pedido(mensagem: str) -> str:
    """O pedido que vai ao Claude Code, com o lembrete do português no fim (uma vez só)."""
    texto = (mensagem or "").rstrip()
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
    teto = _limite_do_inicio(pasta, configuracao.teto_do_lote, dados, cfg.arquivo, "lote sem aviso de custo")
    parada = _limite_do_inicio(pasta, configuracao.parada_do_lote, dados, cfg.arquivo, "lote sem parada automática")
    aposentado = configuracao.freio_aposentado(dados or {}, cfg.arquivo)
    if aposentado and pasta is not None:
        ponte.registrar_evento(pasta, "aviso", aposentado, campo=f"custo.{configuracao.CAMPO_APOSENTADO}")
    return {"teto_lote_usd": teto, configuracao.CAMPO_PARADA: parada}


def limites_gravados(pasta: Path) -> dict | None:
    """limites_lote do estado.json; None em execução antiga (sem o campo)."""
    limites = ponte.ler_json(pasta / "estado.json").get(CAMPO_LIMITES)
    return limites if isinstance(limites, dict) else None


RECADO_PARADA = (
    "Recado da ponte: o operador pediu para parar este lote. Termine só o item em curso, com testes, "
    "andamento, commit e push. Não comece outro item. Depois escreva o bilhete de volta parcial "
    "(\"lote N parcial: parado pelo operador no fim do item k\"), com o que falta, e encerre o turno."
)
RECADO_LIMITE = (
    "Recado da ponte: o lote chegou ao limite de {limite} da parada automática (ligada pelo operador na "
    "aba Configurações). Termine só o item em curso, com testes, andamento, commit e push. Não comece "
    "outro item. Depois escreva o bilhete de volta parcial (\"lote N parcial: parado pelo limite de "
    "{limite} no fim do item k\"), com o que falta, e encerre o turno. Se o item em curso for o último, "
    "termine o lote e escreva o bilhete de volta completo, como sempre."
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
            if sinal.get("recado_em") or not (pasta / ponte.ARQUIVO_PARAR_NO_ITEM).exists():
                return {}
            hora = ponte.agora()
            sinal["recado_em"] = hora
            if sinal.get("origem") is None:
                sinal["origem"] = ORIGEM_OPERADOR
            ponte.atualizar_estado(pasta, recado_entregue_em=hora, parada_origem=sinal["origem"])
            ponte.registrar_evento(pasta, "recado_entregue", "recado de parada entregue ao agente principal",
                                   ferramenta=str(entrada.get("tool_name") or ""), origem=sinal["origem"])  # fmt: skip
            evento = entrada.get("hook_event_name")
            return {"hookSpecificOutput": {"hookEventName": evento if evento in EVENTOS_DO_GANCHO else "PostToolUse",
                                           "additionalContext": recado_da_parada(sinal)}}  # fmt: skip
        except Exception as e:  # noqa: BLE001 (o gancho nunca derruba a ferramenta; o motivo vai no aviso)
            try:
                ponte.registrar_evento(pasta, "aviso", f"gancho da parada falhou: {type(e).__name__}: {e}")
            except OSError:
                pass
            return {}

    return gancho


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

    Tipos: inicio · texto (Claude) · leitura · edicao (+N −M) · comando · retorno (Resultado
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
                    eventos.append({"tipo": "texto", "texto": sem_segredo(_curto(bloco.text))})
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


ESPERA_SEM_NUMERO_S = 180.0  # parada ligada e nenhum envio do Claude Code nesse tempo: a telemetria não vem


def parada_inativa(pasta: Path, sinal: dict, motivo: str) -> None:
    """Parada automática ligada, mas sem número do contador: um evento "aviso" com o motivo, uma
    vez só, parada_inativa_motivo no estado.json, e o lote segue sem parada automática."""
    if sinal.get("limite_encerrado"):
        return
    sinal["limite_encerrado"] = True
    texto = f"a parada automática não vai funcionar neste lote: {motivo}"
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
        pasta, "parar", f"limite de {configuracao.dinheiro(limite)} alcançado: parada pedida no fim do item em curso",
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
    """"parado pelo operador no fim do item k" ou "parado pelo limite de US$ X no fim do item k"."""
    quem = (f"pelo limite de {configuracao.dinheiro(limite)}" if origem == ORIGEM_LIMITE and limite is not None
            else "pelo operador")  # fmt: skip
    return f"parado {quem} no fim do item" + (f" {k}" if k else "")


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


def estado_final(pasta: Path, bilhete_antes: str | None, resultado: dict) -> dict:
    """Decide o estado ao fim do turno: terminado (bilhete de volta novo e não parcial) ou
    esperando resposta (bilhete parcial, ou terminou sem bilhete novo)."""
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
        return {
            "estado": ponte.ESPERANDO,
            "motivo": "o turno terminou sem bilhete de volta novo no ponte.md; leia o fim em saida.md",
        }
    if bilhete_parcial(depois):
        return {"estado": ponte.ESPERANDO, "motivo": "bilhete parcial: o lote espera uma resposta"}
    return {"estado": ponte.TERMINADO}


_RX_LINHA_DO_LOTE = re.compile(r"^\s*(Fase|Onda|Lote)\s*:", re.IGNORECASE)  # "Lote: …" só: formato antigo


def bilhete_parcial(bilhete: str) -> bool:
    """"parcial" só conta na primeira linha do bilhete de volta (o cabeçalho) e na linha
    "Fase: … · Lote: …" (ou "Onda: …"; ou "Lote: …", do formato antigo), procurada logo abaixo
    dele. Citar "o bilhete parcial" no texto não faz um lote completo esperar resposta."""
    linhas = bilhete.splitlines()
    vistas = linhas[:1] + [next((x for x in linhas[1:6] if _RX_LINHA_DO_LOTE.match(x)), "")]
    return any("parcial" in x.lower() for x in vistas)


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


def gravar_o_placar(pasta: Path) -> None:
    """Grava o placar da execução (bridge-notes/placares/<id>.json). Se falhar, registra um
    evento "aviso" com o motivo e segue: o lote nunca cai pelo placar, e o erro nunca fica em
    silêncio."""
    try:
        _modulo_placar().gravar_placar(pasta, ponte.config())
    except Exception as e:  # noqa: BLE001 (o placar não derruba o lote; o motivo vai no aviso)
        ponte.registrar_evento(pasta, "aviso", f"placar não gravado: {type(e).__name__}: {e}")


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
    try:
        await _executar_lote(pasta, fabrica)
    except ponte.ErroPonte as e:  # erro com motivo fora do trecho do modelo: nunca "rodando" para sempre
        motivo = str(e)
        ponte.registrar_evento(pasta, "erro", motivo)
        ponte.atualizar_estado(pasta, estado=ponte.ERRO, fim=ponte.agora(), erro=motivo)
    finally:
        ponte.atualizar_estado(pasta, commit_fim=commit_atual(raiz) if raiz else None)
        gravar_o_placar(pasta)
    return ponte.ler_json(pasta / "estado.json")


def erro_de_configuracao(pasta: Path, e: BaseException) -> dict:
    """bridge.yaml que não carrega: a execução termina como "erro", com fim e o motivo
    inteiro no estado.json e nos eventos, sem chamar o modelo. Grava só com a pasta da execução
    (sem configuração, ponte.config() falha em todo lugar); o placar tenta e, sem configuração,
    deixa o próprio aviso."""
    motivo = f"bridge.yaml não carrega, o lote não começou: {e}"
    ponte.registrar_evento(pasta, "erro", motivo)
    estado = ponte.atualizar_estado(
        pasta, pid=os.getpid(), estado=ponte.ERRO, fim=ponte.agora(), erro=motivo, commit_inicio=None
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
        ponte.registrar_evento(pasta, "aviso", f"lote sem contador de custo: {motivo}")
        return None
    ponte.registrar_evento(pasta, "contador", f"contador de custo aberto em 127.0.0.1:{receptor.porta}")
    return receptor


SEM_CONTADOR_NO_COMMIT = "lote sem contador de custo"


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
    ponte.atualizar_estado(pasta, pid=os.getpid(), estado=ponte.RODANDO)
    try:
        ponte.recusar_chave_api()  # nunca cobrar pela API em vez da assinatura
    except ponte.ErroPonte as e:
        ponte.registrar_evento(pasta, "erro", str(e))
        return ponte.atualizar_estado(pasta, estado=ponte.ERRO, fim=ponte.agora(), erro=str(e))
    try:
        bilhete_antes = ponte.ultimo_bilhete_de_volta()
    except OSError:
        bilhete_antes = None
    limite = (limites_gravados(pasta) or {}).get(configuracao.CAMPO_PARADA)
    sinal = {"parado": False, "recado_em": None, "origem": None, "limite": _numero(limite)}
    resultado: dict = {}
    textos: list[str] = []
    cliente = None
    raiz = ponte.config().raiz_projeto
    tradutor = Tradutor(raiz, ultimo_commit(raiz))
    receptor = abrir_contador(pasta)
    if receptor is None:
        conferir_limite(pasta, receptor, sinal, 0.0)  # parada ligada sem contador: o aviso sai já
    vigia_limite = None
    try:
        # o Claude Code nasce sem PONTE_BRIDGE_YAML (e, com o contador, sem OTEL_LOG_*)
        with sem_variavel_da_ponte(sem_conteudo=receptor is not None):
            cliente = fabrica(montar_opcoes(pedido, pasta, receptor, sinal))
            await cliente.connect()
        vigia = asyncio.create_task(_vigiar_parada(pasta, cliente, sinal))
        if sinal["limite"] is not None and not sinal.get("limite_encerrado"):
            vigia_limite = asyncio.create_task(_vigiar_limite(pasta, receptor, sinal))
        try:
            await cliente.query(mensagem_do_pedido(pedido["mensagem"]))
            async for msg in cliente.receive_response():
                for ev in tradutor(msg):
                    if ev["tipo"] == "inicio":
                        ev["liberado"] = liberar
                    if ev["tipo"] == "commit":  # custo acumulado naquele momento
                        ev["custo_usd"], motivo_custo = custo_no_commit(receptor)
                        if motivo_custo:
                            ev["custo_motivo"] = motivo_custo
                    ponte.registrar_evento(pasta, **ev)
                    if ev["tipo"] == "commit" and sinal["limite"] is not None:
                        if ev.get("custo_usd") is None:  # um item gravado sem número: a parada não tem base
                            parada_inativa(pasta, sinal, ev.get("custo_motivo") or "contador sem número")
                        else:  # o número do commit também confere o limite, sem esperar a vigia
                            conferir_limite(pasta, receptor, sinal, 0.0)
                    if ev["tipo"] == "inicio":  # modelo do evento inicio (None se não veio)
                        campos = {"modelo": ev.get("modelo")}
                        if ev.get("sessao"):
                            campos["sessao"] = ev["sessao"]
                        ponte.atualizar_estado(pasta, **campos)
                    if ev["tipo"] == "inicio" and "navegador" in liberar:
                        ok = navegador_na_sessao(ev)
                        ponte.atualizar_estado(pasta, navegador_disponivel=ok)
                        if not ok:
                            ponte.registrar_evento(
                                pasta,
                                "aviso",
                                "navegador liberado, mas o Claude in Chrome não apareceu na "
                                "sessão (strict_mcp_config ou extensão desligada): o lote segue "
                                "sem navegador",
                            )
                    if ev["tipo"] == "texto":
                        textos.append(ev["texto"])
                if type(msg).__name__ == "ResultMessage":
                    resultado = {
                        "erro": bool(getattr(msg, "is_error", False)),
                        "texto": getattr(msg, "result", None) or "",
                        "subtipo": getattr(msg, "subtype", None),
                    }
                    ponte.atualizar_estado(pasta, **numeros_do_resultado(msg))
        finally:
            vigia.cancel()
            if vigia_limite is not None:
                vigia_limite.cancel()
    except Exception as e:  # noqa: BLE001 (erro nunca em silêncio)
        motivo = motivo_do_erro(e)
        ponte.registrar_evento(pasta, "erro", motivo)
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
    ponte.registrar_evento(
        pasta, "fim", final.get("motivo") or final.get("erro") or final["estado"]
    )
    return ponte.atualizar_estado(pasta, fim=ponte.agora(), **final)


# ── Cliente falso (PONTE_SDK_FALSO=1, só testes) ─────────────────────────────


class SystemMessage:
    def __init__(self, data):
        self.subtype, self.data = "init", data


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

    async def receive_response(self):
        sessao = self.opcoes.get("resume") or "sessao-falsa"
        yield SystemMessage(
            {"session_id": sessao, "model": "modelo-falso", "tools": [], "mcp_servers": []}
        )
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


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("uso: python tools-bridge/ponte/executor.py <pasta da execução>", file=sys.stderr)
        return 2
    pasta = Path(argv[0]).resolve()
    fabrica = ClienteFalso if os.environ.get("PONTE_SDK_FALSO") == "1" else fabrica_sdk
    estado = asyncio.run(executar(pasta, fabrica))
    return 0 if estado.get("estado") != ponte.ERRO else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
