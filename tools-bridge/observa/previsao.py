r"""
tools-bridge/observa/previsao.py — as contas da previsão e do histórico das Sprints (só leitura, sem rede).

A previsão de cada tarefa, pela posição dela na Sprint (a primeira, uma do meio ou a última): a duração das tarefas
já feitas é a hora do commit de cada uma menos a hora do commit da tarefa anterior (a primeira conta desde o começo
da Sprint). Ficam fora as Sprints que pararam no meio ou foram continuadas. Por posição: a mediana e a faixa do
décimo ao nonagésimo percentil; com menos de 8 tarefas naquela posição, não há previsão, e o motivo vai junto.

A faixa da Sprint inteira (duração e custo) é a metade central, do 25º ao 75º percentil, com a mediana, das 20 últimas
Sprints que valem (as mesmas que o gráfico da aba Ciclo mostra primeiro; as Sprints curtas do começo do projeto não puxam
o esperado para baixo).

Medido antes de adotar, em 220 tarefas de 54 Sprints: a faixa por posição acerta 73% das vezes; o
horário único erra 53%, na mediana. Por isso a tela mostra os dois.

Nada aqui lê arquivo: quem chama (observa.py) junta os dados e guarda o resultado até a fonte mudar.
"""

from __future__ import annotations

import re
from datetime import datetime

MINIMO_POR_POSICAO = 8  # com menos tarefas medidas numa posição, não há previsão
JANELA_FAIXA = 20  # a faixa da Sprint inteira: a metade central das 20 últimas Sprints (as que o gráfico da aba Ciclo mostra)
POSICOES = ("primeira", "meio", "ultima")
NOME_DA_POSICAO = {"primeira": "a primeira tarefa", "meio": "as tarefas do meio", "ultima": "a última tarefa"}
_RX_ITEM = re.compile(r"\bitem (\d+)/(\d+)\b")


def percentil(valores: list[float], p: float) -> float | None:
    """O percentil p (0 a 1) com interpolação linear entre os vizinhos (o mesmo do desenho aprovado); vazio → None."""
    if not valores:
        return None
    a = sorted(valores)
    i = (len(a) - 1) * p
    b = int(i)
    return a[b] + (a[min(b + 1, len(a) - 1)] - a[b]) * (i - b)


def faixa_central(valores: list[float]) -> dict | None:
    """{p25, mediana, p75, n}: a metade central; menos de 2 valores → None."""
    v = [float(x) for x in valores if isinstance(x, int | float) and not isinstance(x, bool)]
    if len(v) < 2:
        return None
    return {"p25": percentil(v, 0.25), "mediana": percentil(v, 0.5), "p75": percentil(v, 0.75), "n": len(v)}


def posicao(k: int, m: int | None) -> str:
    """A posição da tarefa k de m: a primeira (também numa Sprint de uma tarefa só), a última ou uma do meio."""
    if k <= 1:
        return "primeira"
    if m is not None and k >= m:
        return "ultima"
    return "meio"


def _data(iso) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo is not None else None


def item_da_mensagem(mensagem: str) -> tuple[int, int] | None:
    m = _RX_ITEM.search(mensagem or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def fim_de_cada_tarefa(commits: list[dict]) -> tuple[dict[int, datetime], int | None]:
    """({k: hora do último commit da tarefa k}, m) dos commits [{"mensagem" ou "texto", "hora"}] de uma Sprint. Commit
    sem "item k/M" (o bilhete de volta, por exemplo) fica de fora; sem hora legível, também."""
    fins: dict[int, datetime] = {}
    total = None
    for c in commits:
        km = item_da_mensagem(str(c.get("mensagem") or c.get("texto") or ""))
        hora = _data(c.get("hora"))
        if not km or hora is None:
            continue
        k, m = km
        total = m
        if k not in fins or hora > fins[k]:
            fins[k] = hora
    return fins, total


def duracoes_da_sprint(inicio: str | None, commits: list[dict]) -> list[tuple[int, int, float]]:
    """[(k, m, segundos)] das tarefas de uma Sprint inteira: fim da tarefa k menos o fim da anterior que tem commit (a
    primeira, menos o começo da Sprint). Sprint sem as tarefas 1..m todas com commit (parou no meio) → []."""
    ini = _data(inicio)
    fins, m = fim_de_cada_tarefa(commits)
    if ini is None or not m or set(fins) != set(range(1, m + 1)):
        return []
    lista = []
    antes = ini
    for k in range(1, m + 1):
        s = (fins[k] - antes).total_seconds()
        if s < 0:
            return []  # relógios trocados ou commit de antes da Sprint: a Sprint não entra
        lista.append((k, m, s))
        antes = fins[k]
    return lista


def previsao_por_posicao(sprints: list[dict]) -> dict:
    """{posição: {n, mediana_s, p10_s, p90_s} ou {n, motivo}} das Sprints [{"inicio", "commits"}] que valem (as que
    pararam no meio ou foram continuadas já ficaram de fora em quem chama)."""
    por: dict[str, list[float]] = {p: [] for p in POSICOES}
    for s in sprints:
        for k, m, seg in duracoes_da_sprint(s.get("inicio"), s.get("commits") or []):
            por[posicao(k, m)].append(seg)
    saida = {}
    for p, v in por.items():
        if len(v) < MINIMO_POR_POSICAO:
            saida[p] = {"n": len(v), "motivo": f"só {len(v)} {'tarefa medida' if len(v) == 1 else 'tarefas medidas'} "
                                               f"nesta posição ({NOME_DA_POSICAO[p]}); a previsão pede {MINIMO_POR_POSICAO}"}
        else:
            saida[p] = {"n": len(v), "mediana_s": round(percentil(v, 0.5)), "p10_s": round(percentil(v, 0.1)),
                        "p90_s": round(percentil(v, 0.9))}  # fmt: skip
    return saida


# ── A previsão de cada tarefa da Sprint que a aba Ao vivo mostra ─────────────


def _min(s: float) -> str:
    """Minutos para a tela: "menos de 1 min", "8 min", "1 h 05 min"."""
    s = max(0, round(s))
    if s < 60:
        return "menos de 1 min"
    m = round(s / 60)
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d} min"


def _n_min(s: float) -> str:
    """Só o número de minutos (no mínimo 1), para "3 a 27"."""
    return str(max(1, round(s / 60)))


def _hh(d: datetime) -> str:
    return d.strftime("%H:%M")


def previsoes_dos_itens(itens: list[dict], previsao: dict | None, commits: list[dict], inicio: str | None,
                        agora: datetime, rodando: bool) -> None:  # fmt: skip
    """Põe em cada item (os do andamento, já com "estado") a linha embaixo da descrição: {"texto", "atrasada"} em
    item["est"], ou None. Pronta: a hora e quanto levou. Rodando: "há X min · deve acabar perto de HH:MM (até
    HH:MM)"; passou da mediana mas não da faixa: só "até HH:MM"; passou da faixa: âmbar, "passou do esperado (B
    min)". Ainda não começou: "costuma levar X min (A a B)". Com a Sprint parada, esperando ou terminada
    (rodando False), só as prontas têm a linha. Posição sem previsão: a linha diz por quê."""
    fins, _ = fim_de_cada_tarefa(commits)
    ini = _data(inicio)
    total = next((i.get("total") for i in itens if i.get("total")), None) or (len(itens) or None)
    fim_anterior = ini
    for i in itens:
        k = i.get("n") or 0
        i["est"] = None
        fim = fins.get(k)
        if i.get("feito"):
            if fim is not None:
                texto = f"✓ {_hh(fim)}" + (f" · levou {_min((fim - fim_anterior).total_seconds())}" if fim_anterior and fim >= fim_anterior else "")
            elif i.get("hora"):
                texto = f"✓ {i['hora']}"
            else:
                texto = None
            i["est"] = {"texto": texto, "atrasada": False} if texto else None
            if fim is not None:
                fim_anterior = fim
            continue
        if not rodando:
            continue
        pv = (previsao or {}).get(posicao(k, total))
        if i.get("estado") == "em curso":
            desde = fim_anterior or ini
            dec = max(0.0, (agora - desde).total_seconds()) if desde else None
            ha = f"há {_min(dec)}" if dec is not None else "rodando"
            if not pv or "mediana_s" not in pv or desde is None:
                motivo = pv.get("motivo") if pv else None
                i["est"] = {"texto": f"{ha} · sem previsão" + (f": {motivo}" if motivo else ""), "atrasada": False}
            elif dec > pv["p90_s"]:
                i["est"] = {"texto": f"{ha} · passou do esperado ({_n_min(pv['p90_s'])} min)", "atrasada": True}
            elif dec > pv["mediana_s"]:
                ate = desde.timestamp() + pv["p90_s"]
                i["est"] = {"texto": f"{ha} · deve acabar até {_hh(datetime.fromtimestamp(ate, desde.tzinfo))}", "atrasada": False}
            else:
                perto = datetime.fromtimestamp(desde.timestamp() + pv["mediana_s"], desde.tzinfo)
                ate = datetime.fromtimestamp(desde.timestamp() + pv["p90_s"], desde.tzinfo)
                i["est"] = {"texto": f"{ha} · deve acabar perto de {_hh(perto)} (até {_hh(ate)})", "atrasada": False}
        elif pv and "mediana_s" in pv:
            i["est"] = {"texto": f"costuma levar {_n_min(pv['mediana_s'])} min ({_n_min(pv['p10_s'])} a {_n_min(pv['p90_s'])})",
                        "atrasada": False}  # fmt: skip
        elif pv:
            i["est"] = {"texto": f"sem previsão: {pv['motivo']}", "atrasada": False}
