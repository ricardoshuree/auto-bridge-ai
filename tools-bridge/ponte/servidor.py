"""
tools-bridge/ponte/servidor.py — servidor MCP da ponte (stdio), ligado ao Claude Desktop.

O Claude do chat entrega o bilhete ao Claude Code, acompanha, lê o bilhete de volta, responde no
meio do lote e interrompe. O trabalho roda num executor destacado (executor.py), que no Windows nasce
fora do grupo de processos do Claude Desktop (grupo.py): segue rodando com o Claude Desktop fechado e quando
ele se atualiza; se o
caminho novo não der, nasce como antes e a entrega avisa (aviso_atualizacao). O
registro fica em bridge-notes/execucoes/<id>/ (fora do git).

O nome do servidor (mcp.servidor) e os nomes das tools (mcp.prefixo_tools + entregar,
andamento, bilhete, responder, parar, placar, checar) vêm do bridge.yaml: dois projetos com auto-bridge no
mesmo Claude Desktop não colidem. Sem bridge.yaml, ou com campo faltando, o servidor não sobe
e diz o motivo (no log do MCP do Claude Desktop).

Entregar, responder e andamento devolvem autonomia (true ou false: o campo autonomia do bridge.yaml,
lido do disco a cada chamada; ausente ou inválido, false), e o campo proximo muda com ele: com false, o
chat só confere e conta; com true, rodando pede a volta que confere, revisa e segue a fila, e terminado
pede a revisão pelos critérios do trabalho.md §9 e, passando em todos, o card em Entregue e o próximo
lote da fila aprovada. Esperando, parado, PAROU, erro e vazia esperam o dono com os dois valores.
A fila de bilhetes (fila.py): o andamento devolve o campo fila, e o proximo, com a fila em curso, diz para não
revisar agora; quando ela termina ou para, manda revisar todos os lotes dela, do primeiro ao último.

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
    f"Depois de entregar, agende na mesma resposta uma volta a esta conversa, diga a hora ao Product Owner "
    f"e, na volta, acompanhe com {T['andamento']} até o fim, sem esperar a pergunta. O que a volta faz "
    "depende do campo autonomia que a ponte devolve (o valor do bridge.yaml, lido a cada chamada): false, "
    "só confere e conta o resultado; true, revisa e, passando em todos os critérios, segue a fila que o "
    "Product Owner aprovou. O campo proximo diz o passo a passo."
)

mcp = FastMCP(
    NOME,
    instructions=(
        f"Ponte entre o Claude do chat e o Claude Code no projeto {CFG.nome_projeto}. "
        f"Entregue o pedido com {T['entregar']}, acompanhe com {T['andamento']}, leia o bilhete "
        f"de volta com {T['bilhete']}, responda no meio "
        f"da Sprint com {T['responder']}, interrompa com {T['parar']}, veja as Métricas de uma "
        f"execução com {T['placar']} e confira o último par de bilhetes com {T['checar']}. "
        f"{VOLTA} "
        "Uma execução por vez. "
        "Aprovações continuam com o Product Owner, no chat; com autonomia true, a revisão do chat vale como o "
        "Entregue dele, nos critérios do método."
    ),
)

PROXIMO_ENTREGA = (
    "Agende agora, nesta mesma resposta, uma volta a esta conversa para daqui a 10 minutos e diga "
    "a hora ao Product Owner; a mensagem agendada pede só conferir e contar o resultado. Na volta, "
    f"{T['andamento']}; terminado, {T['bilhete']}, confira e responda sem esperar a pergunta. Na "
    "volta, o chat não entrega outra Sprint, não junta branch e não publica, mesmo com um sim dado "
    "antes: o que depende do Product Owner fica preparado, à espera da resposta dele. Sem ferramenta de "
    "agendar, diga isso ao Product Owner e peça a ele para "
    'escrever "terminou" quando o observa mostrar o fim.'
)

REVISOES = CFG.relativo(CFG.notas / "revisoes")
NUNCA = (
    "Nunca, nem com a autonomia ligada: publicar no GitHub público, reiniciar programa, aprovar pedido de "
    "permissão, contornar passo barrado, seguir Sprint parada, com erro, vazia ou esperando."
)
SEGUIR_A_FILA = (
    "revise pelos critérios do trabalho.md §9 (autonomia true). Passando em todos, grave a revisão "
    f"({REVISOES}/<id da execução>.json), leve o Item do Backlog a Entregue e entregue a próxima Sprint da fila aprovada "
    "pelo Product Owner, com a junção na tarefa 1; conte ao Product Owner o que aprovou, por quê, e o que vale ele olhar. "
    "Falhando um, ou sem próxima Sprint na fila, pare e conte ao Product Owner."
)
AGENDADA_COM_AUTONOMIA = "a mensagem agendada pede conferir, revisar e, passando em todos os critérios, seguir a fila"
PROXIMO_ENTREGA_AUTONOMIA = (
    "Agende agora, nesta mesma resposta, uma volta a esta conversa para daqui a 10 minutos e diga "
    f"a hora ao Product Owner; {AGENDADA_COM_AUTONOMIA}. Na volta, {T['andamento']}; terminado, {T['bilhete']}, "
    f"confira e {SEGUIR_A_FILA} {NUNCA} Sem ferramenta de agendar, diga isso ao Product Owner e peça a ele para "
    'escrever "terminou" quando o observa mostrar o fim.'
)

DECIDE = "e diga o que o Product Owner decide"
PROXIMO_ANDAMENTO = {
    ponte.RODANDO: (
        "Ainda rodando: diga ao Product Owner, em uma linha, em que tarefa está, agende outra volta a esta "
        "conversa para daqui a 10 minutos e diga a hora ao Product Owner."
    ),
    ponte.TERMINADO: (
        f"Terminado: leia o bilhete com {T['bilhete']}, confira os arquivos e o git e responda ao "
        "Product Owner sem esperar a pergunta. Voltar não é aprovar: não entregue outra Sprint, não junte "
        "branch e não publique; o que depende do Product Owner fica preparado, à espera da resposta dele."
    ),
    ponte.ESPERANDO: (
        f"Esperando o Product Owner: leia o bilhete parcial com {T['bilhete']}, explique o que ele pede "
        f"{DECIDE}; a resposta dele vai com {T['responder']}."
    ),
    ponte.PARADO: (
        "Sprint interrompida: explique ao Product Owner onde parou (a última tarefa feita e a primeira sem [x]) "
        f"{DECIDE}; continuar é com {T['responder']}."
    ),
    ponte.ERRO: f"A execução terminou com erro: explique ao Product Owner o motivo (campo erro) {DECIDE}.",
}
PROXIMO_ANDAMENTO_AUTONOMIA = {  # com autonomia true; os outros estados seguem o PROXIMO_ANDAMENTO
    ponte.RODANDO: (
        "Ainda rodando: diga ao Product Owner, em uma linha, em que tarefa está, agende outra volta a esta "
        f"conversa para daqui a 10 minutos e diga a hora ao Product Owner; {AGENDADA_COM_AUTONOMIA}."
    ),
    ponte.TERMINADO: (
        f"Terminado: leia o bilhete com {T['bilhete']}, confira os arquivos e o git, responda ao Product Owner sem "
        f"esperar a pergunta e {SEGUIR_A_FILA} {NUNCA}"
    ),
}
PROXIMO_PAROU = (
    "PAROU: o processo morreu no meio da Sprint. Explique ao Product Owner o último evento e a primeira tarefa "
    f"sem [x] {DECIDE}."
)
PROXIMO_VAZIA = (
    "A execução voltou vazia (campo vazia): o Claude Code terminou com zero turnos, sem erro e sem bilhete de "
    "volta novo; nada foi feito. Conte ao Product Owner o que aconteceu: não é uma pergunta do Claude Code. Diga que a "
    f"mesma mensagem pode ser reenviada com {T['responder']}, só com o sim do Product Owner; a volta agendada só "
    "confere e conta, e nunca reenvia sozinha."
)
PROXIMO_SEM_EXECUCAO = "Nenhuma execução para acompanhar."
FILA_NO_FIM = (
    "A fila de bilhetes {como}{motivo}. Revise agora todas as Sprints dela, da primeira à última ({lotes}), cada uma "
    f"com o bilhete de volta, as Métricas e o seu arquivo de revisão ({REVISOES}/<id da execução>.json); nada da fila "
    "chega à main nem a Entregue sem essa revisão. Depois: "
)
FILA_COMO = {"terminou": "terminou", "parou": "parou", "caiu": "parou no meio da passagem de uma Sprint para a outra"}
FILA_EM_CURSO = (
    " Esta é a Sprint {k} de {n} da fila de bilhetes: não revise as Sprints da fila agora; a revisão de todas vem quando "
    "ela terminar ou parar."
)
FILA_PASSANDO = (
    "A fila de bilhetes está passando à próxima Sprint: não revise agora. Agende outra volta a esta conversa para "
    "daqui a 10 minutos e diga a hora ao Product Owner."
)

PONTE_MD = CFG.relativo(CFG.ponte_md)
ANDAMENTO_MD = CFG.relativo(CFG.andamento_md)


def _json(dados) -> str:
    return json.dumps(dados, ensure_ascii=False, indent=2)


AVISO_CONFIGURACAO = (
    " O bridge.yaml tem um aviso (avisos_configuracao): conte ao Product Owner o campo, o valor e o que corrigir; "
    "a Sprint segue."
)


def _proximo_da_entrega(r: dict) -> dict:
    """O campo autonomia (o valor em vigor, lido do disco agora) e o proximo que muda com ele."""
    r["autonomia"], _ = ponte.autonomia()
    r["proximo"] = PROXIMO_ENTREGA_AUTONOMIA if r["autonomia"] else PROXIMO_ENTREGA
    if r.get("avisos_configuracao"):
        r["proximo"] += AVISO_CONFIGURACAO
    return r


def entregar(mensagem: str, liberar: list[str] | None = None, janela: bool = False) -> str:
    r = _proximo_da_entrega(ponte.entregar(mensagem, liberar=liberar, janela=janela))
    if r.get("avisos_molde"):
        r["proximo"] += f" O bilhete tem avisos do molde (avisos_molde); o relatório completo sai em {T['checar']}."
    return _json(r)


AVISO_AUTONOMIA = (
    " O campo autonomia do bridge.yaml é inválido (aviso_autonomia): vale false; conte ao Product Owner o valor e o "
    "que corrigir."
)


def proximo_do_andamento(resumo: dict, autonomia: bool = False) -> str:
    """O que o chat faz depois de ler o andamento, conforme o estado da última execução e a autonomia.
    Com true, só rodando e terminado mudam; esperando, parado, PAROU, erro e vazia esperam o dono."""
    execucao = resumo.get("execucao")
    if not execucao:
        return PROXIMO_SEM_EXECUCAO
    if resumo.get("PAROU"):
        return PROXIMO_PAROU
    if execucao.get("vazia") and execucao.get("estado") == ponte.ESPERANDO:
        return PROXIMO_VAZIA
    if autonomia and execucao.get("estado") in PROXIMO_ANDAMENTO_AUTONOMIA:
        return PROXIMO_ANDAMENTO_AUTONOMIA[execucao["estado"]]
    return PROXIMO_ANDAMENTO.get(execucao.get("estado"), f"Estado desconhecido: explique ao Product Owner {DECIDE}.")


def proximo_com_a_fila(resumo: dict, proximo: str) -> str:
    """O proximo com a fila de bilhetes: no fim dela (terminou, parou ou caiu), revisar todos os lotes, do primeiro
    ao último, antes do resto; em curso, não revisar agora. Sem fila, o proximo de sempre."""
    f = resumo.get("fila")
    if not isinstance(f, dict):
        return proximo
    situacao = f.get("situacao")
    if situacao in FILA_COMO:
        lotes = ", ".join(f.get("lotes") or []) or "nenhuma Sprint rodou nela"
        motivo = f": {f['motivo']}" if f.get("motivo") else ""
        return FILA_NO_FIM.format(como=FILA_COMO[situacao], motivo=motivo, lotes=lotes) + proximo
    rodando = (resumo.get("execucao") or {}).get("estado") == ponte.RODANDO
    if situacao in ("decidindo", "passando", "seguiu") and not rodando:
        return FILA_PASSANDO
    if situacao in ("rodando", "aguardando") and rodando:
        return proximo + FILA_EM_CURSO.format(k=f.get("posicao") or 1, n=f.get("total") or "?")
    return proximo


def andamento() -> str:
    r = ponte.resumo_andamento()
    r["autonomia"], aviso = ponte.autonomia()
    r["proximo"] = proximo_com_a_fila(r, proximo_do_andamento(r, r["autonomia"]))
    if aviso:
        r["aviso_autonomia"] = aviso
        r["proximo"] += AVISO_AUTONOMIA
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
        'execute a Sprint 3."). Inicia um executor fora do grupo de processos do Claude Desktop: ele '
        "segue rodando com o Claude Desktop fechado e quando ele se atualiza. Devolve na hora o id da "
        "execução e o caminho usado (caminho). Se o computador não deixar iniciar assim, a Sprint nasce "
        "como antes e aviso_atualizacao diz, para contar ao Product Owner, que ela não sobrevive a uma "
        "atualização do Claude Desktop, e por quê. Se ela nasceu fora, mas não deu para conferir o grupo, "
        "aviso_atualizacao diz que não deu para confirmar, e por quê. Recusa se já houver uma execução em curso.\n\n"
        "Antes de criar a execução, confere o bridge.yaml do disco: se ele não carrega ou a parada "
        "automática (custo.parada_lote_usd) é inválida, recusa com o campo, o valor, o motivo e o que "
        "fazer, sem criar nada. Aviso de custo (custo.teto_lote_usd) inválido não recusa: volta em "
        "avisos_configuracao, para contar ao Product Owner.\n\n"
        f"{VOLTA}\n\n"
        "autonomia (na resposta): o valor em vigor do campo autonomia do bridge.yaml (true ou false; ausente "
        "ou inválido, false; inválido volta também em avisos_configuracao).\n\n"
        "liberar (opcional, por Sprint, com o aval do Product Owner): \"web\" tira WebSearch e WebFetch dos "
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
        f"início, fim, últimos eventos resumidos e as tarefas da Sprint atual no {ANDAMENTO_MD}. Se "
        'o processo morreu com o estado "rodando", acusa PAROU (último evento e primeira tarefa sem '
        "[x]) e grava no estado. O campo proximo diz o que fazer conforme o estado: rodando, "
        "outra volta agendada; terminado, ler o bilhete, conferir e responder; esperando, parado, "
        "PAROU ou erro, explicar e dizer o que o Product Owner decide. Com vazia true, a execução voltou "
        "vazia (zero turnos, nada feito): contar ao Product Owner, sem tratar como pergunta do Claude Code. "
        "autonomia: o valor em vigor do campo autonomia do bridge.yaml, lido a cada chamada (ausente ou "
        "inválido, false; inválido vem com aviso_autonomia); com true, terminado é revisar pelos critérios "
        "e, passando em todos, seguir a fila aprovada; esperando, parado, PAROU, erro e vazia esperam o Product Owner "
        "com os dois valores. fila: a fila de bilhetes (null sem bilhete esperando em bridge-notes\\fila\\ e sem "
        "fila nesta execução): ligada, quantos esperam, o próximo, as Sprints que já rodaram nela (ids), a posição "
        "(k de n), a situação e o motivo da parada; quando ela termina ou para, o proximo manda revisar todas as "
        "Sprints dela, da primeira à última. Com comecou false, a fila ainda não começou (aguardando: os bilhetes "
        "chegaram depois da última Sprint) e o proximo fica como sem fila."
    ),
    "bilhete": f"O último bilhete Claude Code → Claude do chat do {PONTE_MD}, inteiro.",
    "responder": (
        "Continua a mesma sessão do Claude Code com uma resposta (quando a Sprint parou esperando o "
        "Product Owner). Recusa se a execução ainda estiver rodando. Confere o bridge.yaml como o "
        f"{T['entregar']}, antes de tocar na execução de origem. Sem liberar, vale o da execução de "
        f"origem. pagina e janela: como no {T['entregar']} (roda o start.ps1; janela padrão false). "
        f"autonomia e proximo: como no {T['entregar']}."
    ),
    "parar": (
        "Interrompe a execução em curso (registrado nos eventos). Devolve a hora da parada, a "
        "última tarefa feita e a primeira sem [x] do andamento.md, e se a trava ficou livre. A "
        f"sessão continua disponível para {T['responder']}."
    ),
    "placar": (
        "As Métricas gravadas de uma execução (bridge-notes/placares/<id>.json): custo equivalente, "
        "tokens, turnos, tempo e modelo da Sprint (Agent SDK); uma tarefa por commit, com arquivos e "
        "linhas +/- (git); testes vistos nos eventos. execucao (opcional): o id; sem ele, as Métricas "
        "mais recentes. Sem Métricas gravadas, diz isso e o comando que gera. Só lê."
    ),
    "checar": (
        f"Roda as três checagens no último par de bilhetes do {PONTE_MD} e no código versionado: "
        "molde (o bilhete do chat segue o molde), cruzada (itens contra a tabela CHECAGEM CRUZADA, "
        "requisitos contra o DET, STATUS POR ITEM e NÃO VERIFICADO do bilhete de volta) e atalhos "
        "(marcadores shortcut: com arquivo:linha, motivo e Item do Backlog). Devolve o relatório com cada "
        "achado e a linha. Só lê."
    ),
}

ACOES = {"entregar": entregar, "andamento": andamento, "bilhete": bilhete,
         "responder": responder, "parar": parar, "placar": placar, "checar": checar}  # fmt: skip

for _acao, _funcao in ACOES.items():
    mcp.tool(name=T[_acao], description=DESCRICOES[_acao])(_funcao)


if __name__ == "__main__":
    mcp.run()
