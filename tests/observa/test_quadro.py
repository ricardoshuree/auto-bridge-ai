"""quadro.py e a rota GET /api/backlog do observa : o quadro do Backlog.md lido só dentro da
pasta dele, os cards com o id do cabeçalho, as colunas na ordem do quadro, o card citado nos bilhetes com o custo
(nunca estimado) e os testes do lote. Tudo em pasta temporária; o servidor de verdade numa porta livre."""

from __future__ import annotations

import http.client
import json
import os
import sys
import threading
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))

import observa  # noqa: E402
import quadro  # noqa: E402

COLUNAS = '["A fazer", "Especificar", "Em execução", "Em teste", "Entregue"]'


def _card(pasta: Path, nome: str, id_: str | None, titulo: str, status: str, extra: str = "", corpo: str = "") -> Path:
    arq = pasta / "tasks" / nome
    arq.parent.mkdir(parents=True, exist_ok=True)
    linhas = ["---"] + ([f"id: {id_}"] if id_ else []) + [f"title: {titulo}", f"status: {status}"]
    linhas += [x for x in extra.split("\n") if x] + ["---", "", corpo]
    arq.write_bytes("\n".join(linhas).encode("utf-8"))
    return arq


@pytest.fixture()
def projeto(tmp_path) -> Path:
    """Projeto com o quadro em backlog\\ (config.yml com as cinco colunas) e quatro cards."""
    raiz = tmp_path / "projeto"
    q = raiz / "backlog"
    q.mkdir(parents=True)
    (q / "config.yml").write_text(f"project_name: \"P\"\nstatuses: {COLUNAS}\n", encoding="utf-8")
    _card(q, "task-7 - Tela-login-com-acento e espaço.md", "TASK-7", "'Tela: \"login\" com acento'", "Em execução",
          "priority: high\nassignee:\n  - '@dono'\nordinal: 2000",
          "## Description\n\n<!-- SECTION:DESCRIPTION:BEGIN -->\nA descrição <b>com HTML</b>.\n<!-- SECTION:DESCRIPTION:END -->\n")
    _card(q, "task-9 - Outro.md", "TASK-9", "Outro", "A fazer", "ordinal: 1000", "## Description\n\nSó a seção.\n")
    _card(q, "task-3 - Arquivado.md", "TASK-3", "Coluna própria", "Revisão")
    _card(q, "task-10 - Tarefa-dez.md", "task-10", "Dez", "A fazer")
    return raiz


# ── O quadro ─────────────────────────────────────────────────────────────────


def test_cards_com_id_do_cabecalho_titulo_com_dois_pontos_e_descricao(projeto):
    q = quadro.ler_quadro(projeto / "backlog", projeto)
    assert q["quadro"] is True and q["motivo"] is None and q["aviso"] is None
    por_id = {c["id"]: c for c in q["cards"]}
    c = por_id["TASK-7"]
    assert c["titulo"] == 'Tela: "login" com acento' and c["coluna"] == "Em execução"
    assert c["prioridade"] == "high" and c["responsavel"] == ["@dono"]
    assert c["descricao"] == "A descrição <b>com HTML</b>."  # cru: quem mostra escapa
    assert por_id["TASK-9"]["descricao"] == "Só a seção."
    assert "TASK-10" in por_id  # id em minúsculas no arquivo sai em maiúsculas


def test_colunas_na_ordem_do_quadro_e_a_desconhecida_no_fim(projeto):
    q = quadro.ler_quadro(projeto / "backlog", projeto)
    assert [(c["nome"], c["conhecida"]) for c in q["colunas"]] == [
        ("A fazer", True), ("Especificar", True), ("Em execução", True), ("Em teste", True), ("Entregue", True),
        ("Revisão", False)]  # fmt: skip
    # na coluna: ordinal primeiro, depois o número do id
    assert [c["id"] for c in q["cards"]] == ["TASK-9", "TASK-10", "TASK-7", "TASK-3"]


def test_card_ilegivel_aparece_com_o_erro_e_os_outros_seguem(projeto):
    q = projeto / "backlog" / "tasks"
    (q / "ruim.md").write_text("---\nid: [\n---\n", encoding="utf-8")
    (q / "sem-cabecalho.md").write_text("texto solto\n", encoding="utf-8")
    _card(projeto / "backlog", "sem-id.md", None, "Sem id", "A fazer")
    (q / "latin1.md").write_bytes("---\nid: TASK-50\ntitle: ação\n---\n".encode("latin-1"))
    r = quadro.ler_quadro(projeto / "backlog", projeto)
    erros = {c["arquivo"]: c["erro"] for c in r["cards"] if c["erro"]}
    assert set(erros) == {"ruim.md", "sem-cabecalho.md", "sem-id.md", "latin1.md"}
    assert "sem o campo id" in erros["sem-id.md"]
    assert len([c for c in r["cards"] if not c["erro"]]) == 4


def test_sem_quadro_diz_o_motivo(tmp_path):
    assert quadro.ler_quadro(None)["quadro"] is False
    r = quadro.ler_quadro(tmp_path / "nao-existe", tmp_path)
    assert r["quadro"] is False and "não existe" in r["motivo"] and r["cards"] == []


def test_quadro_com_a_configuracao_na_raiz(tmp_path):
    raiz = tmp_path / "p"
    (raiz / "gestao").mkdir(parents=True)
    (raiz / "backlog.config.yml").write_text('backlog_directory: "gestao"\nstatuses: ["Doing", "Done"]\n',
                                            encoding="utf-8")  # fmt: skip
    _card(raiz / "gestao", "x.md", "PROJ-1", "Um", "Done")
    r = quadro.ler_quadro(raiz / "gestao", raiz)
    assert [c["nome"] for c in r["colunas"]] == ["Doing", "Done"] and r["cards"][0]["id"] == "PROJ-1"


def test_sem_configuracao_as_colunas_vem_dos_cards(tmp_path):
    q = tmp_path / "q"
    _card(q, "a.md", "T-1", "a", "Fila")
    _card(q, "b.md", "T-2", "b", "Feito")
    r = quadro.ler_quadro(q, tmp_path)
    assert [c["nome"] for c in r["colunas"]] == ["Fila", "Feito"] and "sem configuração" in r["aviso"]


def _atalho(atalho: Path, alvo: Path) -> None:
    try:
        os.symlink(alvo, atalho, target_is_directory=True)
        return
    except OSError:
        pass
    try:
        import _winapi

        _winapi.CreateJunction(str(alvo), str(atalho))
    except (ImportError, OSError):
        pytest.skip("sem como criar atalho do sistema nesta máquina")


def test_atalho_do_sistema_para_fora_do_quadro_nao_e_aberto(tmp_path):
    fora = tmp_path / "fora"
    _card(fora, "segredo.md", "SEG-1", "segredo", "A fazer")
    q = tmp_path / "q"
    (q / "archive").mkdir(parents=True)
    _card(q, "a.md", "T-1", "a", "A fazer")
    _atalho(q / "completed", fora / "tasks")  # pasta de cards que leva para fora
    _atalho(q / "archive" / "tasks", fora / "tasks")
    ids = [c["id"] for c in quadro.ler_quadro(q, tmp_path)["cards"]]
    assert ids == ["T-1"]


def test_config_fora_da_pasta_do_quadro_nao_e_aberta(tmp_path):
    """Só o backlog.config.yml da raiz que aponta para a pasta; config.yml de outro lugar, não."""
    raiz = tmp_path / "p"
    q = raiz / "q"
    _card(q, "a.md", "T-1", "a", "Fila")
    outro = tmp_path / "outro.yml"
    outro.write_text("statuses: [X]\n", encoding="utf-8")
    assert quadro.config_permitida(q, raiz) is None


def test_ler_quadro_nao_grava_nada(projeto):
    antes = {p: p.read_bytes() for p in projeto.rglob("*") if p.is_file()}
    quadro.ler_quadro(projeto / "backlog", projeto)
    assert {p: p.read_bytes() for p in projeto.rglob("*") if p.is_file()} == antes


# ── Bilhetes, custo e testes ─────────────────────────────────────────────────


def _bilhete(lote: str, card: str | None, itens: list[str]) -> str:
    linhas = ["🟪 BILHETE · Claude do chat → Claude Code", f"Fase: 30 · Lote: {lote}"]
    linhas += [f"Card: {card}"] if card else []
    linhas += ["", "Assunto: x", "DET: docs\\det.md v0.1 (§3)", "", "LEITURA", "- nada", "",
               f"ITENS (mensagem \"Fase 30 · Lote {lote} · item k/{len(itens)}: <resumo>\")", ""]  # fmt: skip
    linhas += [f"{k}. {t}" for k, t in enumerate(itens, 1)]
    linhas += ["", "FIM DO BILHETE", "", "---", ""]
    return "\n".join(linhas)


def _placar(id_: str, lote: str, itens: list[tuple[int, float | None]], testes: list[dict] | None = None) -> tuple:
    return (id_, {
        "execucao": {"id": id_, "etapa": "Fase 30", "lote": lote},
        "itens": [{"item": k, "hash": f"h{k}", "custo_usd": c, "custo_motivo": None if c is not None else "sem evento"}
                  for k, c in itens],
        "testes": testes or [],
    })  # fmt: skip


def test_bilhetes_por_card_cabecalho_e_itens():
    texto = _bilhete("1", "TASK-7, TASK-9", ["Um · requisito: RQ-6 · card: TASK-9", "Dois · card: task-7"])
    r = quadro.bilhetes_por_card(texto)
    assert set(r) == {"TASK-7", "TASK-9"}
    assert r["TASK-9"][0]["itens_do_card"] == [1] and r["TASK-7"][0]["itens_do_card"] == [2]
    assert r["TASK-7"][0]["det"] == "docs\\det.md v0.1 (§3)" and r["TASK-7"][0]["lote"] == "1"
    assert [i["k"] for i in r["TASK-7"][0]["itens"]] == [1, 2]
    assert quadro.bilhetes_por_card(_bilhete("2", None, ["Sem card"])) == {}


def test_custo_soma_os_itens_que_citam_o_card():
    texto = _bilhete("1", "TASK-7, TASK-9", ["Um · card: TASK-9", "Dois · card: TASK-7", "Três · card: TASK-7"])
    b = quadro.bilhetes_por_card(texto)
    placares = [_placar("a", "1", [(1, 0.5), (2, 0.25), (3, 1.0), (3, 0.125)])]
    assert quadro.custo_do_card("TASK-7", b["TASK-7"][0], placares, {}) == (1.375, None)
    assert quadro.custo_do_card("TASK-9", b["TASK-9"][0], placares, {}) == (0.5, None)


def test_custo_do_lote_com_um_card_so_e_sem_citacao_por_item():
    b = quadro.bilhetes_por_card(_bilhete("1", "TASK-7", ["Um", "Dois"]))["TASK-7"][0]
    placares = [_placar("a", "1", [(1, 0.5)]), _placar("b", "1", [(2, 0.7)])]
    assert quadro.custo_do_card("TASK-7", b, placares, {"a": (3.0, None), "b": (1.5, None)}) == (4.5, None)
    custo, motivo = quadro.custo_do_card("TASK-7", b, placares, {"a": (3.0, None), "b": (None, "continuação sem custo")})
    assert custo is None and "continuação sem custo" in motivo


@pytest.mark.parametrize(("card", "itens", "placares", "trecho"), [
    ("TASK-7, TASK-9", ["Um", "Dois"], [("a", "1", [(1, 0.5)])], "mais de um Item do Backlog"),
    ("TASK-7", ["Um · card: TASK-9", "Dois"], [("a", "1", [(1, 0.5)])], "nenhuma tarefa cita este"),
    ("TASK-7", ["Um · card: TASK-7"], [], "ainda não tem Métricas gravadas"),
    ("TASK-7", ["Um", "Dois · card: TASK-7"], [("a", "1", [(1, 0.5)])], "tarefa 2 não tem commit"),
    ("TASK-7", ["Um · card: TASK-7"], [("a", "1", [(1, None)])], "tarefa 1 sem custo"),
    ("TASK-7", ["Um · card: TASK-7"], [("a", "9", [(1, 0.5)])], "ainda não tem Métricas gravadas"),
])  # fmt: skip
def test_custo_sem_dado_e_null_com_o_motivo(card, itens, placares, trecho):
    b = quadro.bilhetes_por_card(_bilhete("1", card, itens))["TASK-7"][0]
    do_lote = quadro._do_lote([_placar(*p) for p in placares], "Fase 30", "1")
    custo, motivo = quadro.custo_do_card("TASK-7", b, do_lote, {"a": (2.0, None)})
    assert custo is None and trecho in motivo, motivo


@pytest.mark.parametrize(("resumo", "erro", "ok"), [
    ("1084 passed, 1 skipped in 9s", False, True),
    ("12 passed, 0 errors in 1s", False, True),
    ("1 failed, 3 passed", False, False),
    ("3 passed, 2 errors", False, False),
    ("3 passed", True, False),
])  # fmt: skip
def test_testes_do_lote_a_ultima_rodada(resumo, erro, ok):
    t1 = {"resumo": "1 failed", "erro": False, "hora": "09:00", "comando": "a"}
    t2 = {"resumo": resumo, "erro": erro, "hora": "10:00", "comando": "b"}
    do_lote = [_placar("a", "1", [], [t1]), _placar("b", "1", [], [t1, t2]), _placar("c", "1", [], [])]
    r = quadro.testes_do_lote(do_lote)
    assert r["resumo"] == resumo and r["ok"] is ok and r["comando"] == "b"
    assert quadro.testes_do_lote([_placar("a", "1", [])]) is None


# ── A rota, servida de verdade ───────────────────────────────────────────────


@pytest.fixture()
def servidor(projeto, tmp_path):
    notas = tmp_path / "ab" / "bridge-notes"
    (notas / "placares").mkdir(parents=True)
    texto = _bilhete("1", "TASK-7", ["Um · card: TASK-7", "Dois"])
    (notas / "ponte.md").write_text("# ponte\n\n" + texto, encoding="utf-8")
    (notas / "andamento.md").write_text("# andamento\n", encoding="utf-8")
    pid, dados = _placar("20261224-100000-aaaaaa", "1", [(1, 0.42), (2, 0.1)],
                         [{"resumo": "5 passed", "erro": False, "hora": "10:00", "comando": "pytest"}])  # fmt: skip
    dados["execucao"].update({"inicio": "2026-12-24T10:00:00-03:00", "fim": "2026-12-24T10:30:00-03:00",
                              "estado": "terminado"})  # fmt: skip
    dados["lote"] = {"custo_usd_equivalente": 0.52}
    (notas / "placares" / f"{pid}.json").write_text(json.dumps(dados), encoding="utf-8")
    ob = observa.Observa(notas, b"<!DOCTYPE html>", projeto="Projeto: <b>x</b>", quadro_pasta=projeto / "backlog",
                         raiz_projeto=projeto)  # fmt: skip
    srv = observa.criar_servidor(ob, 0)
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    t.start()
    yield srv
    srv.shutdown()
    srv.server_close()


def _pedir(srv, metodo: str, caminho: str, host: str | None = None) -> tuple[int, bytes]:
    c = http.client.HTTPConnection(observa.HOST, srv.server_port, timeout=10)
    try:
        c.putrequest(metodo, caminho, skip_host=True)
        c.putheader("Host", host or f"127.0.0.1:{srv.server_port}")
        c.endheaders()
        r = c.getresponse()
        return r.status, r.read()
    finally:
        c.close()


def test_rota_backlog_devolve_o_quadro_com_custo_e_testes(servidor, projeto):
    antes = {p: p.read_bytes() for p in projeto.rglob("*") if p.is_file()}
    status, corpo = _pedir(servidor, "GET", "/api/backlog")
    assert status == 200
    d = json.loads(corpo)
    assert d["projeto"] == "Projeto: <b>x</b>" and d["quadro"] is True
    assert d["pasta"] == str((projeto / "backlog").resolve())
    assert [c["nome"] for c in d["colunas"]][:5] == ["A fazer", "Especificar", "Em execução", "Em teste", "Entregue"]
    card = next(c for c in d["cards"] if c["id"] == "TASK-7")
    [b] = card["bilhetes"]
    assert b["etapa"] == "Fase 30" and b["lote"] == "1" and b["especificacao"].startswith("docs\\det.md")
    assert b["custo_usd"] == 0.42 and b["custo_motivo"] is None
    assert b["testes"]["ok"] is True and b["testes"]["resumo"] == "5 passed"
    assert next(c for c in d["cards"] if c["id"] == "TASK-9")["bilhetes"] == []
    assert {p: p.read_bytes() for p in projeto.rglob("*") if p.is_file()} == antes


def test_rota_backlog_tem_as_mesmas_portas(servidor):
    assert _pedir(servidor, "GET", "/api/backlog", host="evil.example:80")[0] == 421
    assert _pedir(servidor, "POST", "/api/backlog")[0] == 405
    assert _pedir(servidor, "DELETE", "/api/backlog")[0] == 405


def test_rota_backlog_sem_quadro(tmp_path):
    notas = tmp_path / "bridge-notes"
    notas.mkdir()
    ob = observa.Observa(notas, b"", projeto="P", quadro_pasta=tmp_path / "nao-existe")
    d = json.loads(ob.rota("/api/backlog")[1])
    assert d["quadro"] is False and "não existe" in d["motivo"] and d["projeto"] == "P"
    d = json.loads(observa.Observa(notas, b"").rota("/api/backlog")[1])
    assert d["quadro"] is False


def test_montar_liga_o_quadro_do_bridge_yaml(tmp_path):
    ab = tmp_path / "ab"
    (ab / "bridge-notes").mkdir(parents=True)
    (ab / "bridge.yaml").write_text('projeto:\n  nome: "P"\n  pasta: "."\nmcp:\n  servidor: "s"\n'
                                    '  prefixo_tools: "p_"\nexecucao:\n  porta_observa: 8799\n', encoding="utf-8")  # fmt: skip
    ob, cfg = observa.montar(ab / "bridge.yaml")
    assert ob.quadro_pasta == (ab / "bridge-notes" / "backlog").resolve() and ob.raiz_projeto == ab.resolve()
