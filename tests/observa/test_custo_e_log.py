"""Custo próprio de uma continuação e o log do observa.

Custo próprio: calculado na leitura (placar nenhum é regravado), custo da continuação menos o da
execução que ela continua. Conferência com os placares de amostra de dois lotes, cada um com uma
continuação (dados\\continuacao\\, com a origem das duas continuações no estado.json delas):
US$ 20,75, e não US$ 37,29.
Log: GET atendido com sucesso nas rotas /api/ não entra; erros, recusas, a página e as gravações entram."""

from __future__ import annotations

import hashlib
import http.client
import json
import re
import shutil
import sys
import threading
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]


def _bridge_yaml_amostra() -> bytes:
    """O bridge.yaml do modelo como amostra, com o aviso em 8 e a porta 8701 fixados: o teste não
    depende do valor que esta pasta traz (o repositório público sai com o aviso null e outra porta)."""
    b = (RAIZ / "bridge.yaml").read_bytes()
    b = re.sub(rb"(?m)^(  teto_lote_usd:)[^\r\n]*", rb"\1 8              # aviso de custo do lote, em US$", b, count=1)
    return re.sub(rb"(?m)^(  porta_observa:)[^\r\n]*", rb"\1 8701           # porta do observa", b, count=1)
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))

import observa  # noqa: E402

CONTINUACAO = Path(__file__).resolve().parent / "dados" / "continuacao"
ORIGENS = {"20270310-190631-c27363": "20270310-183904-b39211", "20270310-194551-61e689": "20270310-191359-ebd71c"}


def _notas(tmp_path: Path, origens: dict[str, str] = ORIGENS) -> Path:
    notas = tmp_path / "ab" / "bridge-notes"
    (notas / "placares").mkdir(parents=True)
    for arq in sorted(CONTINUACAO.glob("*.json")):
        shutil.copy(arq, notas / "placares" / arq.name)
    for id_, origem in origens.items():
        (notas / "execucoes" / id_).mkdir(parents=True)
        (notas / "execucoes" / id_ / "estado.json").write_text(json.dumps({"id": id_, "estado": "esperando resposta", "origem": origem}), encoding="utf-8")
    (notas / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (notas / "andamento.md").write_text("# andamento\n", encoding="utf-8")
    return notas


def test_dois_lotes_com_continuacao_somam_20_75_com_o_custo_proprio(tmp_path):
    notas = _notas(tmp_path)
    antes = {a.name: a.read_bytes() for a in (notas / "placares").iterdir()}
    ob = observa.Observa(notas, b"")
    lista = ob.placares()
    assert [round(x["custo"], 2) for x in lista] == [7.86, 9.42, 8.68, 11.33]
    assert [round(x["custo_proprio"], 2) for x in lista] == [7.86, 1.56, 8.68, 2.65]
    assert round(sum(x["custo_proprio"] for x in lista), 2) == 20.75
    assert round(sum(x["custo"] for x in lista), 2) == 37.29  # a soma de antes, que contava duas vezes
    lotes = observa.custos_dos_lotes(observa.execucoes(ob.fontes))
    assert [(x["nome"], x["custo"], x["execucoes"]) for x in lotes] == [("26.1", 9.42, 2), ("26.2", 11.33, 2)]
    assert {a.name: a.read_bytes() for a in (notas / "placares").iterdir()} == antes  # nada regravado


def test_sem_origem_gravada_o_custo_proprio_e_o_custo(tmp_path):
    lista = observa.Observa(_notas(tmp_path, {}), b"").placares()
    assert [x["custo_proprio"] for x in lista] == [x["custo"] for x in lista]


@pytest.mark.parametrize(
    ("x", "por_id", "valor", "trecho"),
    [
        ({"custo": 5.0, "origem": "a"}, {"a": {"custo": None}}, None, "não tem custo gravado"),
        ({"custo": 5.0, "origem": "a"}, {}, None, "não está nos placares"),
        ({"custo": 5.0, "origem": "a"}, {"a": {"custo": 7.0}}, None, "menor que o da execução de origem"),
        ({"custo": None, "origem": "a"}, {"a": {"custo": 1.0}}, None, "sem custo gravado"),
        ({"custo": 5.0, "origem": "a"}, {"a": {"custo": 5.0}}, 0.0, None),
        ({"custo": 5.0}, {}, 5.0, None),
    ],
)
def test_custo_proprio_casos(x, por_id, valor, trecho):
    v, motivo = observa.custo_proprio(x, por_id)
    assert v == valor
    assert (motivo is None) if trecho is None else (trecho in motivo)


def test_lote_com_execucao_sem_custo_proprio_fica_fora_do_grafico():
    execs = [{"id": "1", "etapa": "Fase 20", "lote": "1", "custo": 3.0, "custo_proprio": 3.0},
             {"id": "2", "etapa": "Fase 20", "lote": "1", "custo": 2.0, "custo_proprio": None},
             {"id": "3", "etapa": "Fase 20", "lote": "2", "custo": 4.0, "custo_proprio": 4.0}]  # fmt: skip
    assert [x["nome"] for x in observa.custos_dos_lotes(execs)] == ["20.2"]


def test_o0_e_o6_somam_o_custo_proprio():
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    trecho = pagina[pagina.index("// O0 e O6"):pagina.index("// ── Aba Ciclo")]
    assert "x.custo_proprio" in trecho and "s+x.custo," not in trecho
    assert "custo_proprio_motivo" in trecho


# ── Log ──────────────────────────────────────────────────────────────────────


@pytest.fixture()
def srv_com_log(tmp_path, monkeypatch):
    notas = _notas(tmp_path)
    arq = notas.parent / "bridge.yaml"
    arq.write_bytes(_bridge_yaml_amostra())  # cópia do modelo (sem o freio, que saiu do bridge.yaml)
    linhas: list[str] = []
    monkeypatch.setattr(observa.Pedido, "log_message", lambda self, fmt, *a: linhas.append(fmt % a))
    s = observa.criar_servidor(observa.Observa(notas, b"<!DOCTYPE html>", bridge_yaml=arq), 0)
    threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    s.linhas, s.arq = linhas, arq
    yield s
    s.shutdown()
    s.server_close()


def _pedir(s, metodo, caminho, corpo=None, cab=None):
    c = http.client.HTTPConnection(observa.HOST, s.server_port, timeout=10)
    try:
        c.request(metodo, caminho, body=corpo, headers=cab or {})
        r = c.getresponse()
        r.read()
        return r.status
    finally:
        c.close()


def test_log_sem_get_de_sucesso_nas_rotas_api(srv_com_log):
    s = srv_com_log
    for caminho in ("/api/ao-vivo", "/api/placares", "/api/saude", "/api/trilha", "/api/ciclo", "/api/configuracoes",
                    "/api/placar/20270310-183904-b39211", "/api/etapas/20270310-183904-b39211"):  # fmt: skip
        assert _pedir(s, "GET", caminho) == 200, caminho
    assert s.linhas == []
    assert _pedir(s, "GET", "/") == 200
    assert _pedir(s, "GET", "/api/placar/nao-existe") == 404
    assert _pedir(s, "GET", "/api/nada") == 404
    assert _pedir(s, "POST", "/api/placares") == 405
    assert _pedir(s, "GET", "/api/ao-vivo", cab={"Host": "evil.example:80"}) == 421
    vistos = "\n".join(s.linhas)
    assert '"GET / HTTP/1.1" 200' in vistos
    for trecho in ("/api/placar/nao-existe HTTP/1.1\" 404", "/api/nada HTTP/1.1\" 404", "POST /api/placares HTTP/1.1\" 405",
                   "/api/ao-vivo HTTP/1.1\" 421"):  # fmt: skip
        assert trecho in vistos, trecho
    assert "200" not in "".join(x for x in s.linhas if "/api/" in x and '" 200' in x)


def test_log_de_toda_gravacao_e_recusa(srv_com_log):
    s = srv_com_log
    cab = {"Origin": f"http://127.0.0.1:{s.server_port}", "Content-Type": "application/json"}
    sha = hashlib.sha256(s.arq.read_bytes()).hexdigest()
    assert _pedir(s, "POST", "/api/configuracoes", json.dumps({"sha256": sha, "aviso": 9, "parada": 12}).encode(), cab) == 200
    assert _pedir(s, "POST", "/api/configuracoes", json.dumps({"sha256": sha, "aviso": 3, "parada": None}).encode(), cab) == 409
    assert _pedir(s, "POST", "/api/configuracoes", b"{}", {"Content-Type": "application/json"}) == 403
    vistos = "\n".join(s.linhas)
    assert "gravado custo.teto_lote_usd: de 8 para 9" in vistos
    assert "gravado custo.parada_lote_usd: de null para 12" in vistos
    assert "freio" not in vistos
    assert re.search(r"gravação recusada: 409 ", vistos) and re.search(r"gravação recusada: 403 Origin", vistos)
    assert '"POST /api/configuracoes HTTP/1.1" 200' in vistos
