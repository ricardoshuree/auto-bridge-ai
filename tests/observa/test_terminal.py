"""
A aba Terminal do observa: o cálculo (terminal.py) e a rota GET /api/terminal (observa.py).
Sem modelo: eventos.jsonl escritos à mão numa pasta temporária.
"""

from __future__ import annotations

import builtins
import http.client
import json
import os
import pathlib
import shutil
import sys
import threading
from pathlib import Path
from urllib.parse import quote

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))

import observa  # noqa: E402
import terminal  # noqa: E402

ID1 = "20270101-100000-aaaaaa"
ID2 = "20270101-110000-bbbbbb"


@pytest.fixture()
def notas(tmp_path):
    pasta = tmp_path / "ab" / "bridge-notes"
    (pasta / "execucoes").mkdir(parents=True)
    (pasta / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (pasta / "andamento.md").write_text("# andamento\n", encoding="utf-8")
    return pasta


@pytest.fixture()
def servidor(notas):
    srv = observa.criar_servidor(observa.Observa(notas, b"<!DOCTYPE html>", vivo=lambda pid: True), 0)
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    t.start()
    yield srv
    srv.shutdown()
    srv.server_close()


def pedir(srv, caminho: str, metodo: str = "GET") -> tuple[int, dict, dict]:
    c = http.client.HTTPConnection(observa.HOST, srv.server_port, timeout=10)
    try:
        c.request(metodo, caminho)
        r = c.getresponse()
        corpo = r.read()
        return r.status, dict(r.getheaders()), json.loads(corpo) if corpo else {}
    finally:
        c.close()


def _ev(tipo: str, texto: str = "", hora: str = "2027-01-01T10:00:01-03:00", **extra) -> dict:
    return {"hora": hora, "tipo": tipo, "texto": texto, **extra}


def execucao(notas: Path, id_: str, eventos: list[dict], estado: str = "rodando", **campos) -> Path:
    pasta = notas / "execucoes" / id_
    pasta.mkdir(parents=True, exist_ok=True)
    est = {"id": id_, "estado": estado, "inicio": "2027-01-01T10:00:00-03:00", "etapa": "Fase 1", "lote": "3",
           "pid": 4242, **campos}  # fmt: skip
    (pasta / "estado.json").write_text(json.dumps(est), encoding="utf-8")
    acrescentar(pasta, eventos)
    return pasta


def acrescentar(pasta: Path, eventos: list[dict], resto: str = "") -> None:
    with (pasta / "eventos.jsonl").open("a", encoding="utf-8", newline="\n") as f:
        for e in eventos:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
        f.write(resto)


CONVERSA = [
    _ev("entregue", "lote"),
    _ev("pedido", "Leia o último bilhete…", inteiro="Leia o último bilhete\nno fim do ponte.md."),
    _ev("inicio", "sessão s", modelo="m"),
    _ev("texto", "Só notas mudaram.", inteiro=None),
    _ev("comando", "git log --merges -3", cmd="c1"),
    _ev("texto", "Vou conferir o DET.", inteiro="Vou conferir\no DET."),
    _ev("leitura", "docs/planejamento/det.md"),
    _ev("retorno", "2 linhas", cmd="c1", erro=False),
    _ev("ferramenta", "Grep: TETO_FALA"),
    _ev("ferramenta", "TodoWrite"),
    _ev("comando", "pytest tests/observa", cmd="c2"),
    _ev("retorno", "erro: 1 failed, 88 passed", cmd="c2", erro=True),
    _ev("edicao", "tools-bridge/observa/observa.html (+3 -1)", arquivo="x", mais=3, menos=1),
    _ev("comando", "git commit -m x", cmd="c3"),
    _ev("retorno", "[b abc1234] x", cmd="c3", erro=False),
    _ev("commit", "abc1234 x", cmd="c3", hash="abc1234"),
    _ev("subagente", "Agent: procurar", nome="procurar", id="ag1"),
    _ev("texto", "fala do subagente", agente="ag1"),
    _ev("subagente_fim", "achei", id="ag1", nome="procurar", erro=False),
    _ev("contador", "contador de custo aberto"),
    _ev("tester", "tester subiu"),
    _ev("aviso", "o lote passou do aviso de custo"),
    _ev("resultado", "fim do turno"),
    _ev("revisor", "revisor começou", agente="revisor"),
    _ev("pedido", "Revise este lote e devolva o parecer no formato pedido.", agente="revisor"),
    _ev("texto", "Leio o diff.", agente="revisor"),
    _ev("comando", "git diff --stat", cmd="r1", agente="revisor"),
    _ev("retorno", "3 files changed", cmd="r1", agente="revisor", erro=False),
    _ev("revisor", "o revisor apontou: nenhuma correção obrigatória, 0 sugestões", agente="revisor", situacao="sem_correcao"),
    _ev("fim", "terminado"),
]


# ── O cálculo ────────────────────────────────────────────────────────────────


def test_linhas_do_desenvolvedor_na_ordem_com_o_resultado_junto_da_acao():
    ls = terminal.linhas(CONVERSA, "desenvolvedor")
    resumo = [(x["tipo"], x.get("rotulo"), x["texto"], x.get("resultado"), x.get("erro")) for x in ls]
    assert resumo == [
        ("pedido", None, "Leia o último bilhete\nno fim do ponte.md.", None, None),  # a fala inteira
        ("fala", None, "Só notas mudaram.", None, None),
        ("acao", "Comando", "git log --merges -3", "2 linhas", False),  # o resultado veio depois de outra fala
        ("fala", None, "Vou conferir\no DET.", None, None),
        ("acao", "Leitura", "docs/planejamento/det.md", None, False),
        ("acao", "Busca", "TETO_FALA", None, False),
        ("acao", "Ferramenta", "TodoWrite", None, False),
        ("acao", "Comando", "pytest tests/observa", "erro: 1 failed, 88 passed", True),
        ("acao", "Edição", "tools-bridge/observa/observa.html (+3 -1)", None, False),
        ("acao", "Comando", "git commit -m x", "[b abc1234] x", False),
        ("acao", "Commit", "abc1234 x", None, False),
        ("acao", "Subagente", "procurar", "achei", False),
        ("fala", None, "fala do subagente", None, None),
        ("aviso", None, "o lote passou do aviso de custo", None, False),
        ("fim", None, "terminado", None, False),
    ]
    assert ls[12].get("subagente") is True and "subagente" not in ls[1]
    assert all(x.get("acao") != "leitura" or "resultado" in x for x in ls)  # leitura sem conteúdo do arquivo


def test_linhas_do_revisor_so_dele():
    ls = terminal.linhas(CONVERSA, "revisor")
    assert [(x["tipo"], x["texto"], x.get("resultado")) for x in ls] == [
        ("aviso", "revisor começou", None),
        ("pedido", "Revise este lote e devolva o parecer no formato pedido.", None),
        ("fala", "Leio o diff.", None),
        ("acao", "git diff --stat", "3 files changed"),
        ("fim", "o revisor apontou: nenhuma correção obrigatória, 0 sugestões", None),
    ]


def test_resultado_em_outra_leitura_vem_com_o_cmd_e_execucao_antiga_casa_pela_ordem():
    primeira = terminal.linhas(CONVERSA[:5], "desenvolvedor")
    assert primeira[-1]["cmd"] == "c1" and primeira[-1]["resultado"] is None
    segunda = terminal.linhas(CONVERSA[5:8], "desenvolvedor")
    assert segunda[-1] == {"tipo": "resultado", "texto": "2 linhas", "erro": False, "cmd": "c1", "hora": CONVERSA[7]["hora"]}
    antiga = [_ev("comando", "ls"), _ev("comando", "pwd"), _ev("retorno", "a b"), _ev("retorno", "/x")]
    ls = terminal.linhas(antiga, "desenvolvedor")
    assert [(x["texto"], x["resultado"]) for x in ls] == [("ls", "a b"), ("pwd", "/x")]
    assert terminal.linhas([_ev("texto", "fala antiga cortada…")], "desenvolvedor")[0]["texto"] == "fala antiga cortada…"


def test_so_linhas_completas_e_a_ilegivel_contada():
    dados = (json.dumps(_ev("texto", "a")) + "\nisto não é json\n" + '{"tipo": "texto", "tex').encode()
    r = terminal.calcular(ID1, {"estado": "rodando", "pid": 1}, dados, 100, False, "desenvolvedor", lambda p: True, "agora")
    completo = dados[: dados.rfind(b"\n") + 1]
    assert r["posicao"] == 100 + len(completo) and r["ilegiveis"] == 1 and [x["texto"] for x in r["linhas"]] == ["a"]
    assert terminal.calcular(ID1, {"estado": "rodando"}, b'{"tipo"', 7, False, "desenvolvedor", lambda p: True, "x")["posicao"] == 7


def test_lote_longo_vem_aos_pedacos():
    dados = "".join(json.dumps(_ev("texto", f"fala {i}")) + "\n" for i in range(terminal.MAX_EVENTOS + 5)).encode()
    r = terminal.calcular(ID1, {"estado": "rodando"}, dados, 0, False, "desenvolvedor", lambda p: True, "x")
    assert r["mais"] is True and len(r["linhas"]) == terminal.MAX_EVENTOS
    r2 = terminal.calcular(ID1, {"estado": "rodando"}, dados[r["posicao"]:], r["posicao"], False, "desenvolvedor", lambda p: True, "x")
    assert r2["mais"] is False and [x["texto"] for x in r2["linhas"]][-1] == f"fala {terminal.MAX_EVENTOS + 4}"


# ── A rota ───────────────────────────────────────────────────────────────────


def test_rota_sem_execucao(servidor):
    status, cab, r = pedir(servidor, "/api/terminal")
    assert status == 200 and cab["Content-Type"].startswith("application/json")
    assert r["execucao"] is None and r["linhas"] == [] and r["posicao"] == 0


def test_rota_so_o_que_ainda_nao_tem_e_a_linha_pela_metade_fica_para_depois(servidor, notas):
    pasta = execucao(notas, ID1, CONVERSA[:5])
    s, _, r = pedir(servidor, "/api/terminal?agente=desenvolvedor")
    assert s == 200 and r["execucao"] == ID1 and r["recomeco"] is False and r["estado"] == "rodando"
    assert (r["etapa"], r["lote"], r["inicio"]) == ("Fase 1", "3", "2027-01-01T10:00:00-03:00")
    assert [x["tipo"] for x in r["linhas"]] == ["pedido", "fala", "acao"]
    tamanho = (pasta / "eventos.jsonl").stat().st_size
    assert r["posicao"] == tamanho
    meio = json.dumps(CONVERSA[7], ensure_ascii=False)
    acrescentar(pasta, CONVERSA[5:7], resto=meio[:20])  # o executor no meio de uma linha
    s, _, r = pedir(servidor, f"/api/terminal?agente=desenvolvedor&execucao={ID1}&desde={tamanho}")
    assert s == 200 and r["desde"] == tamanho and [x["texto"] for x in r["linhas"]] == ["Vou conferir\no DET.", "docs/planejamento/det.md"]
    assert r["posicao"] == (pasta / "eventos.jsonl").stat().st_size - 20 and r["ilegiveis"] == 0
    acrescentar(pasta, [], resto=meio[20:] + "\n")
    s, _, r2 = pedir(servidor, f"/api/terminal?agente=desenvolvedor&execucao={ID1}&desde={r['posicao']}")
    assert r2["linhas"] == [{"tipo": "resultado", "texto": "2 linhas", "erro": False, "cmd": "c1", "hora": CONVERSA[7]["hora"]}]
    s, _, r3 = pedir(servidor, f"/api/terminal?agente=desenvolvedor&execucao={ID1}&desde={r2['posicao']}")
    assert r3["linhas"] == [] and r3["posicao"] == r2["posicao"]


def test_rota_execucao_nova_recomeca_e_arquivo_menor_tambem(servidor, notas):
    execucao(notas, ID1, CONVERSA, estado="terminado")
    _, _, r = pedir(servidor, "/api/terminal?agente=revisor")
    assert r["execucao"] == ID1 and [x["tipo"] for x in r["linhas"]][-1] == "fim"
    execucao(notas, ID2, CONVERSA[:4])
    _, _, r2 = pedir(servidor, f"/api/terminal?agente=desenvolvedor&execucao={ID1}&desde={r['posicao']}")
    assert r2["execucao"] == ID2 and r2["recomeco"] is True and r2["desde"] == 0
    assert [x["tipo"] for x in r2["linhas"]] == ["pedido", "fala"]
    _, _, r3 = pedir(servidor, f"/api/terminal?agente=desenvolvedor&execucao={ID2}&desde=999999")
    assert r3["recomeco"] is True and r3["desde"] == 0 and len(r3["linhas"]) == 2


def test_rota_execucao_parou_e_revisor_no_estado(notas):
    execucao(notas, ID1, CONVERSA[:3], revisor={"ligado": True, "situacao": "revisando", "inicio": "x"})
    obs = observa.Observa(notas, b"", vivo=lambda pid: False)
    r = json.loads(obs.rota("/api/terminal", "127.0.0.1", "agente=revisor")[1])
    assert r["parou"] is True and r["revisor"] == {"ligado": True, "situacao": "revisando", "inicio": "x", "fim": None}


@pytest.mark.parametrize("consulta", ["agente=outro", "desde=-1", "desde=abc", "desde=1.5", "x=1", "agente=revisor&agente=revisor",
                                      f"execucao={quote('../x')}", "desde=" + "9" * 16, "agente"])  # fmt: skip
def test_rota_consulta_invalida_e_400(servidor, notas, consulta):
    execucao(notas, ID1, CONVERSA[:3])
    s, _, r = pedir(servidor, "/api/terminal?" + consulta)
    assert s == 400 and r["erro"], consulta


@pytest.mark.parametrize("algarismo", ["%C2%B2", "%D9%A3", "%EF%BC%91"])  # ², o 3 arábico e o 1 de largura cheia
def test_rota_desde_com_algarismo_que_nao_e_de_0_a_9_e_400(servidor, notas, algarismo):
    execucao(notas, ID1, CONVERSA[:3])
    s, _, r = pedir(servidor, f"/api/terminal?agente=desenvolvedor&execucao={ID1}&desde={algarismo}")
    assert s == 400 and "desde" in r["erro"], algarismo


@pytest.mark.parametrize("metodo", ["POST", "PUT", "DELETE", "PATCH"])
def test_rota_so_le(servidor, metodo):
    s, cab, _ = pedir(servidor, "/api/terminal?agente=desenvolvedor", metodo)
    assert s == 405 and cab["Allow"] == "GET"


def test_rota_nao_le_o_pedido_json_nem_outro_arquivo(servidor, notas, monkeypatch):
    pasta = execucao(notas, ID1, CONVERSA)
    (pasta / "pedido.json").write_text(json.dumps({"mensagem": "SEGREDO-DO-PEDIDO"}), encoding="utf-8")
    (pasta / "saida.md").write_text("SEGREDO-DA-SAIDA", encoding="utf-8")
    abertos: list[Path] = []
    open_original, path_open_original = builtins.open, pathlib.Path.open

    def _open(arq, *a, **k):
        if isinstance(arq, str | os.PathLike):
            abertos.append(Path(arq))
        return open_original(arq, *a, **k)

    def _path_open(self, *a, **k):
        abertos.append(Path(self))
        return path_open_original(self, *a, **k)

    monkeypatch.setattr(builtins, "open", _open)
    monkeypatch.setattr(pathlib.Path, "open", _path_open)
    respostas = [pedir(servidor, f"/api/terminal?agente={a}")[2] for a in ("desenvolvedor", "revisor")]
    monkeypatch.undo()
    assert abertos and not [a for a in abertos if not observa.Fontes(notas).permitido(a)]
    assert "SEGREDO" not in json.dumps(respostas)


def test_rota_mostra_html_como_texto(servidor, notas):
    """A rota devolve o texto como está; a página escreve tudo pelo escape (o teste no navegador confere)."""
    execucao(notas, ID1, [_ev("texto", "<img src=x onerror=alert(1)> e <b>negrito</b>")])
    _, cab, r = pedir(servidor, "/api/terminal")
    assert r["linhas"][0]["texto"] == "<img src=x onerror=alert(1)> e <b>negrito</b>"
    assert cab["Content-Type"].startswith("application/json") and cab["X-Content-Type-Options"] == "nosniff"


def test_a_maior_execucao_que_houver_responde_inteira(notas):
    """Mede com o maior eventos.jsonl da pasta de notas real (se houver): todos os eventos em poucas respostas."""
    reais = sorted((RAIZ / "bridge-notes" / "execucoes").glob("*/eventos.jsonl"), key=lambda a: a.stat().st_size)
    if not reais:
        pytest.skip("nenhuma execução nesta pasta")
    maior = reais[-1]
    shutil.copy(maior, execucao(notas, ID1, []) / "eventos.jsonl")
    obs = observa.Observa(notas, b"", vivo=lambda pid: True)
    pos, respostas, linhas = 0, 0, 0
    while True:
        r = json.loads(obs.rota("/api/terminal", "127.0.0.1", f"execucao={ID1}&desde={pos}")[1])
        respostas, linhas, pos = respostas + 1, linhas + len(r["linhas"]), r["posicao"]
        if not r["mais"]:
            break
    assert pos == maior.stat().st_size and linhas > 0 and respostas <= 5
