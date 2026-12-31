r"""
tools-bridge/observa/terminal.py — o cálculo da aba Terminal do observa (a rota GET /api/terminal).

Só cálculo: recebe o pedaço do eventos.jsonl que o observa.py já leu (a partir de uma posição) e devolve as
linhas de um agente, na ordem: o pedido, as falas, as ações (comando, leitura, edição, busca, commit,
subagente e as outras ferramentas), com o resumo do resultado junto da ação que o gerou, os avisos e o fim.

Agentes: "desenvolvedor" (os eventos sem o campo agente e os dos subagentes que ele abriu) e "revisor" (os
eventos com agente "revisor").

O que a aba mostra é o que o executor já grava: a fala inteira (campo inteiro, com teto; execução antiga, só o
texto resumido) e o resumo do comando e do resultado. Conteúdo de arquivo não está nos eventos e não aparece.

Leitura aos pedaços: a posição é o número de bytes já lidos. Só as linhas completas (terminadas em quebra de
linha) entram; a última, pela metade enquanto o executor grava, fica para a próxima leitura. Linha completa que
não é JSON fica de fora e é contada em ilegiveis.

O resultado de um comando casa com a ação pelo cmd (execução antiga, sem cmd: o comando sem resultado mais
antigo). Quando o resultado chega numa leitura e a ação veio numa anterior, ele vem como uma linha
"resultado", com o cmd, e a página o junta à ação que já mostra.
"""

from __future__ import annotations

import json

AGENTES = ("desenvolvedor", "revisor")
AGENTE_REVISOR = "revisor"  # o campo agente dos eventos do revisor

def ponte_pid(estado: dict) -> tuple:
    """(pid,) ou (pid, pid_inicio): a mesma regra do ponte.pid_do_estado (este módulo não importa a ponte). Com a hora
    de início guardada, um pid reaproveitado por outro programa não conta como a execução viva."""
    inicio = estado.get("pid_inicio")
    return (estado.get("pid"),) if not isinstance(inicio, int | float) else (estado.get("pid"), float(inicio))


MAX_EVENTOS = 2000  # eventos por resposta: um lote longo vem em algumas respostas seguidas (campo mais)
TETO_TEXTO = 20000  # caracteres de uma linha na resposta (a fala inteira já vem com teto do executor)

# tipo do evento → (tipo da ação, rótulo na tela)
ACOES = {
    "comando": ("comando", "Comando"),
    "leitura": ("leitura", "Leitura"),
    "edicao": ("edicao", "Edição"),
    "commit": ("commit", "Commit"),
    "subagente": ("subagente", "Subagente"),
    "ferramenta": ("ferramenta", "Ferramenta"),
}
BUSCAS = ("Grep", "Glob", "WebSearch", "ToolSearch")  # ferramentas que viram "Busca"
AVISOS = ("aviso", "erro", "parar", "recado_entregue", "recado_tester")
FINS = ("fim",)
FALAS = ("texto",)


def do_agente(ev: dict, agente: str) -> bool:
    eh_revisor = ev.get("agente") == AGENTE_REVISOR
    return eh_revisor if agente == AGENTE_REVISOR else not eh_revisor


def _texto(ev: dict) -> str:
    bruto = ev.get("inteiro") if isinstance(ev.get("inteiro"), str) and ev.get("inteiro") else ev.get("texto")
    t = str(bruto or "")
    return t if len(t) <= TETO_TEXTO else t[: TETO_TEXTO - 1] + "…"


def _acao(ev: dict) -> dict:
    tipo = str(ev.get("tipo"))
    acao, rotulo = ACOES[tipo]
    texto = _texto(ev)
    if tipo == "ferramenta":
        nome, sep, resto = texto.partition(": ")
        if nome in BUSCAS:
            acao, rotulo, texto = "busca", "Busca", resto if sep else texto
        elif sep and nome and " " not in nome:
            rotulo, texto = nome, resto
    elif tipo == "subagente":
        texto = str(ev.get("nome") or texto)
    linha = {"tipo": "acao", "acao": acao, "rotulo": rotulo, "texto": texto, "hora": ev.get("hora"),
             "resultado": None, "erro": False}  # fmt: skip
    if tipo == "comando" and ev.get("cmd"):
        linha["cmd"] = str(ev["cmd"])
    if tipo == "subagente" and ev.get("id"):
        linha["cmd"] = str(ev["id"])  # o subagente_fim casa pelo id da chamada
    if ev.get("agente") and ev.get("agente") != AGENTE_REVISOR:
        linha["subagente"] = True
    return linha


def eventos_do_pedaco(texto: str) -> tuple[list[dict], int]:
    """(eventos, linhas ilegíveis) das linhas completas do pedaço."""
    eventos, ilegiveis = [], 0
    for linha in texto.splitlines():
        if not linha.strip():
            continue
        try:
            ev = json.loads(linha)
        except json.JSONDecodeError:
            ilegiveis += 1
            continue
        if isinstance(ev, dict):
            eventos.append(ev)
        else:
            ilegiveis += 1
    return eventos, ilegiveis


def linhas(eventos: list[dict], agente: str) -> list[dict]:
    """As linhas da aba, na ordem dos eventos, só do agente pedido."""
    saida: list[dict] = []
    por_cmd: dict[str, dict] = {}
    sem_resultado: list[dict] = []  # comandos sem cmd (execução antiga), na ordem
    for ev in eventos:
        if not do_agente(ev, agente):
            continue
        tipo = ev.get("tipo")
        if tipo == "pedido":
            saida.append({"tipo": "pedido", "texto": _texto(ev), "hora": ev.get("hora")})
        elif tipo in FALAS:
            linha = {"tipo": "fala", "texto": _texto(ev), "hora": ev.get("hora")}
            if ev.get("agente"):
                linha["subagente"] = True
            saida.append(linha)
        elif tipo in ACOES:
            linha = _acao(ev)
            if tipo == "commit" and ev.get("cmd"):
                linha.pop("cmd", None)  # o commit é uma linha à parte, não espera resultado
            saida.append(linha)
            if linha.get("cmd"):
                por_cmd[linha["cmd"]] = linha
            elif tipo == "comando":
                sem_resultado.append(linha)
        elif tipo in ("retorno", "subagente_fim"):
            chave = str(ev.get("cmd") or ev.get("id") or "")
            alvo = por_cmd.pop(chave, None) if chave else (sem_resultado.pop(0) if sem_resultado else None)
            resumo, erro = _texto(ev), bool(ev.get("erro"))
            if alvo is not None and alvo["resultado"] is None:
                alvo["resultado"], alvo["erro"] = resumo, erro
            else:  # a ação veio numa leitura anterior: a página junta
                linha = {"tipo": "resultado", "texto": resumo, "erro": erro, "hora": ev.get("hora")}
                if chave:
                    linha["cmd"] = chave
                saida.append(linha)
        elif tipo in AVISOS:
            saida.append({"tipo": "aviso", "texto": _texto(ev), "hora": ev.get("hora"), "erro": tipo == "erro"})
        elif tipo in FINS or (tipo == AGENTE_REVISOR and agente == AGENTE_REVISOR):
            # o fim do lote; no revisor, o começo e o fim dele (evento "revisor")
            saida.append({"tipo": "fim" if ev.get("situacao") or tipo in FINS else "aviso", "texto": _texto(ev),
                          "hora": ev.get("hora"), "erro": False})  # fmt: skip
    return saida


def cortar_em_linhas_completas(dados: bytes, limite: int = MAX_EVENTOS) -> tuple[bytes, bool]:
    """(o pedaço até a última quebra de linha, dentro do limite de linhas; há mais depois?)."""
    fim = dados.rfind(b"\n")
    if fim < 0:
        return b"", False
    completo = dados[: fim + 1]
    pos, n = 0, 0
    while n < limite:
        q = completo.find(b"\n", pos)
        if q < 0:
            break
        pos, n = q + 1, n + 1
    return completo[:pos], pos < len(completo)


def calcular(id_: str | None, estado: dict | None, dados: bytes | None, desde: int, recomeco: bool, agente: str,
             vivo, agora_iso: str) -> dict:  # fmt: skip
    """A resposta da rota. dados: os bytes do eventos.jsonl a partir de desde (None: sem eventos.jsonl)."""
    base = {"execucao": id_, "agente": agente, "desde": desde, "posicao": desde, "recomeco": recomeco, "mais": False,
            "linhas": [], "ilegiveis": 0, "estado": None, "parou": False, "etapa": None, "lote": None, "inicio": None,
            "fim": None, "agora": agora_iso, "revisor": None}  # fmt: skip
    if not id_ or not isinstance(estado, dict):
        return base
    est = estado.get("estado")
    rev = estado.get("revisor") if isinstance(estado.get("revisor"), dict) else {}
    base.update(estado=est, parou=est == "rodando" and not vivo(*ponte_pid(estado)), etapa=estado.get("etapa"),
                lote=estado.get("lote"), inicio=estado.get("inicio"), fim=estado.get("fim"),
                revisor={"ligado": bool(rev.get("ligado")), "situacao": rev.get("situacao"), "inicio": rev.get("inicio"),
                         "fim": rev.get("fim")})  # fmt: skip
    if dados:
        pedaco, mais = cortar_em_linhas_completas(dados)
        eventos, ilegiveis = eventos_do_pedaco(pedaco.decode("utf-8", errors="replace"))
        base.update(posicao=desde + len(pedaco), mais=mais, linhas=linhas(eventos, agente), ilegiveis=ilegiveis)
    return base
