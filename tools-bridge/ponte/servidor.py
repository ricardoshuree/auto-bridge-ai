"""
tools-bridge/ponte/servidor.py — servidor MCP da ponte (stdio), ligado ao Claude Desktop.

O Claude do chat entrega o bilhete ao Claude Code, acompanha, lê o bilhete de volta, responde no
meio do lote e interrompe. O trabalho roda num executor destacado (executor.py), que sobrevive
ao fechamento do Claude Desktop; o registro fica em bridge-notes/execucoes/<id>/ (fora do git).

O nome do servidor (mcp.servidor) e os nomes das tools (mcp.prefixo_tools + entregar,
andamento, bilhete, responder, parar, placar, checar) vêm do bridge.yaml: dois projetos com auto-bridge no
mesmo Claude Desktop não colidem. Sem bridge.yaml, ou com campo faltando, o servidor não sobe
e diz o motivo (no log do MCP do Claude Desktop).

Registro no Claude Desktop: tools-bridge/ponte/registrar.py. Rodar à mão (teste), na raiz do
auto-bridge:
    tools-bridge\\.venv\\Scripts\\python.exe tools-bridge\\ponte\\servidor.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ponte
from mcp.server.fastmcp import FastMCP

try:
    CFG = ponte.config()
except ponte.ErroPonte as e:
    print(f"ponte: não subi. {e}", file=sys.stderr)
    raise SystemExit(2) from e

NOME = CFG.servidor
T = CFG.tools  # ação → nome da tool

# O Claude Code não consegue chamar o chat: quem volta para buscar o resultado é o chat. O
# texto nunca cita o nome de uma ferramenta de agendar (ele muda com a versão do Claude Desktop).
VOLTA = (
    f"Depois de entregar, agende na mesma resposta uma volta a esta conversa, diga a hora ao dono "
    f"e, na volta, acompanhe com {T['andamento']} até o fim, sem esperar a pergunta: a volta só confere "
    "e conta o resultado."
)

mcp = FastMCP(
    NOME,
    instructions=(
        f"Ponte entre o Claude do chat e o Claude Code no projeto {CFG.nome_projeto}. "
        f"Entregue o pedido com {T['entregar']}, acompanhe com {T['andamento']}, leia o bilhete "
        f"de volta com {T['bilhete']}, responda no meio "
        f"do lote com {T['responder']}, interrompa com {T['parar']}, veja os números de uma "
        f"execução com {T['placar']} e confira o último par de bilhetes com {T['checar']}. "
        f"{VOLTA} "
        "Uma execução por vez. "
        "Aprovações continuam com o dono, no chat."
    ),
)

PROXIMO_ENTREGA = (
    "Agende agora, nesta mesma resposta, uma volta a esta conversa para daqui a 10 minutos e diga "
    "a hora ao dono; a mensagem agendada pede só conferir e contar o resultado. Na volta, "
    f"{T['andamento']}; terminado, {T['bilhete']}, confira e responda sem esperar a pergunta. Na "
    "volta, o chat não entrega outro lote, não junta branch e não publica, mesmo com um sim dado "
    "antes: o que depende do dono fica preparado, à espera da resposta dele. Sem ferramenta de "
    "agendar, diga isso ao dono e peça a ele para "
    'escrever "terminou" quando o observa mostrar o fim.'
)

DECIDE = "e diga o que o dono decide"
PROXIMO_ANDAMENTO = {
    ponte.RODANDO: (
        "Ainda rodando: diga ao dono, em uma linha, em que item está, agende outra volta a esta "
        "conversa para daqui a 10 minutos e diga a hora ao dono."
    ),
    ponte.TERMINADO: (
        f"Terminado: leia o bilhete com {T['bilhete']}, confira os arquivos e o git e responda ao "
        "dono sem esperar a pergunta. Voltar não é aprovar: não entregue outro lote, não junte "
        "branch e não publique; o que depende do dono fica preparado, à espera da resposta dele."
    ),
    ponte.ESPERANDO: (
        f"Esperando o dono: leia o bilhete parcial com {T['bilhete']}, explique o que ele pede "
        f"{DECIDE}; a resposta dele vai com {T['responder']}."
    ),
    ponte.PARADO: (
        "Lote interrompido: explique ao dono onde parou (o último item feito e o primeiro sem [x]) "
        f"{DECIDE}; continuar é com {T['responder']}."
    ),
    ponte.ERRO: f"A execução terminou com erro: explique ao dono o motivo (campo erro) {DECIDE}.",
}
PROXIMO_PAROU = (
    "PAROU: o processo morreu no meio do lote. Explique ao dono o último evento e o primeiro item "
    f"sem [x] {DECIDE}."
)
PROXIMO_SEM_EXECUCAO = "Nenhuma execução para acompanhar."

PONTE_MD = CFG.relativo(CFG.ponte_md)
ANDAMENTO_MD = CFG.relativo(CFG.andamento_md)


def _json(dados) -> str:
    return json.dumps(dados, ensure_ascii=False, indent=2)


AVISO_CONFIGURACAO = (
    " O bridge.yaml tem um aviso (avisos_configuracao): conte ao dono o campo, o valor e o que corrigir; "
    "o lote segue."
)


def _proximo_da_entrega(r: dict) -> dict:
    r["proximo"] = PROXIMO_ENTREGA
    if r.get("avisos_configuracao"):
        r["proximo"] += AVISO_CONFIGURACAO
    return r


def entregar(mensagem: str, liberar: list[str] | None = None, janela: bool = False) -> str:
    r = _proximo_da_entrega(ponte.entregar(mensagem, liberar=liberar, janela=janela))
    if r.get("avisos_molde"):
        r["proximo"] += f" O bilhete tem avisos do molde (avisos_molde); o relatório completo sai em {T['checar']}."
    return _json(r)


def proximo_do_andamento(resumo: dict) -> str:
    """O que o chat faz depois de ler o andamento, conforme o estado da última execução."""
    execucao = resumo.get("execucao")
    if not execucao:
        return PROXIMO_SEM_EXECUCAO
    if resumo.get("PAROU"):
        return PROXIMO_PAROU
    return PROXIMO_ANDAMENTO.get(execucao.get("estado"), f"Estado desconhecido: explique ao dono {DECIDE}.")


def andamento() -> str:
    r = ponte.resumo_andamento()
    r["proximo"] = proximo_do_andamento(r)
    return _json(r)


def bilhete() -> str:
    texto = ponte.ultimo_bilhete_de_volta()
    if texto is None:
        raise ponte.ErroPonte(f"Não há bilhete do Claude Code para o chat no {PONTE_MD}.")
    return texto


def responder(mensagem: str, liberar: list[str] | None = None, janela: bool = False) -> str:
    return _json(_proximo_da_entrega(ponte.responder(mensagem, liberar=liberar, janela=janela)))


def parar() -> str:
    return _json(ponte.parar())


def placar(execucao: str | None = None) -> str:
    return _json(ponte.placar(execucao))


def checar() -> str:
    return _json(ponte.checar())


DESCRICOES = {
    "entregar": (
        f'Entrega um pedido ao Claude Code (ex.: "Leia o último bilhete no fim de {PONTE_MD} e '
        'execute o lote 3."). Inicia um executor que segue rodando mesmo com o Claude Desktop '
        "fechado e devolve na hora o id da execução. Recusa se já houver uma execução em curso.\n\n"
        "Antes de criar a execução, confere o bridge.yaml do disco: se ele não carrega ou a parada "
        "automática (custo.parada_lote_usd) é inválida, recusa com o campo, o valor, o motivo e o que "
        "fazer, sem criar nada. Aviso de custo (custo.teto_lote_usd) inválido não recusa: volta em "
        "avisos_configuracao, para contar ao dono.\n\n"
        f"{VOLTA} O passo a passo vem no campo proximo.\n\n"
        "liberar (opcional, por lote, com o aval do dono): \"web\" tira WebSearch e WebFetch dos "
        'bloqueados; "navegador" liga o Claude in Chrome. Padrão: tudo bloqueado.\n\n'
        "Confere o último bilhete do chat contra o molde e devolve os achados em avisos_molde "
        "(lista vazia: no molde); só avisa, nunca bloqueia a entrega.\n\n"
        "Depois da entrega, roda o start.ps1 da raiz do auto-bridge: sobe o observa se preciso e abre "
        "a página Ao vivo no navegador (se ela já estiver aberta, não abre outra: a própria aba se "
        "destaca). O resultado vem em pagina (o endereço, ou o motivo de não ter aberto); espera no "
        "máximo 15 s e nunca derruba a entrega.\n\n"
        "janela (padrão false): true abre também a janela do PowerShell com a execução ao vivo "
        "(tools-bridge/ponte/acompanhar.ps1). Fechar a página ou a janela não para nada. Recusa se a "
        "ANTHROPIC_API_KEY estiver definida (cobrança pela API)."
    ),
    "andamento": (
        "Estado da última execução (rodando, esperando resposta, terminado, parado ou erro), "
        f"início, fim, últimos eventos resumidos e os itens do lote atual no {ANDAMENTO_MD}. Se "
        'o processo morreu com o estado "rodando", acusa PAROU (último evento e primeiro item sem '
        "[x]) e grava no estado. O campo proximo diz o que fazer conforme o estado: rodando, "
        "outra volta agendada; terminado, ler o bilhete, conferir e responder; esperando, parado, "
        "PAROU ou erro, explicar e dizer o que o dono decide."
    ),
    "bilhete": f"O último bilhete Claude Code → Claude do chat do {PONTE_MD}, inteiro.",
    "responder": (
        "Continua a mesma sessão do Claude Code com uma resposta (quando o lote parou esperando o "
        "dono). Recusa se a execução ainda estiver rodando. Confere o bridge.yaml como o "
        f"{T['entregar']}, antes de tocar na execução de origem. Sem liberar, vale o da execução de "
        f"origem. pagina e janela: como no {T['entregar']} (roda o start.ps1; janela padrão false)."
    ),
    "parar": (
        "Interrompe a execução em curso (registrado nos eventos). Devolve a hora da parada, o "
        "último item feito e o primeiro sem [x] do andamento.md, e se a trava ficou livre. A "
        f"sessão continua disponível para {T['responder']}."
    ),
    "placar": (
        "O placar gravado de uma execução (bridge-notes/placares/<id>.json): custo equivalente, "
        "tokens, turnos, tempo e modelo do lote (Agent SDK); um item por commit, com arquivos e "
        "linhas +/- (git); testes vistos nos eventos. execucao (opcional): o id; sem ele, o placar "
        "mais recente. Sem placar gravado, diz isso e o comando que gera. Só lê."
    ),
    "checar": (
        f"Roda as três checagens no último par de bilhetes do {PONTE_MD} e no código versionado: "
        "molde (o bilhete do chat segue o molde), cruzada (itens contra a tabela CHECAGEM CRUZADA, "
        "requisitos contra o DET, STATUS POR ITEM e NÃO VERIFICADO do bilhete de volta) e atalhos "
        "(marcadores shortcut: com arquivo:linha, motivo e cartão). Devolve o relatório com cada "
        "achado e a linha. Só lê."
    ),
}

ACOES = {"entregar": entregar, "andamento": andamento, "bilhete": bilhete,
         "responder": responder, "parar": parar, "placar": placar, "checar": checar}  # fmt: skip

for _acao, _funcao in ACOES.items():
    mcp.tool(name=T[_acao], description=DESCRICOES[_acao])(_funcao)


if __name__ == "__main__":
    mcp.run()
