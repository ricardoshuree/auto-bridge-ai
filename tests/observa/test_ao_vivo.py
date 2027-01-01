"""A rota /api/ao-vivo do observa (cálculo em tools-bridge\\observa\\ao_vivo.py):
pasta de notas temporária com estado.json e eventos.jsonl falsos, relógio e processo vivo trocados.
Teste por risco: sem execução, rodando, terminada, PAROU, esperando resposta, dois agentes, linha
cortada no fim do eventos.jsonl, dia que vira, menos de 2 lotes medidos (faixa null)."""

from __future__ import annotations

import builtins
import hashlib
import http.client
import json
import os
import pathlib
import sys
import threading
from datetime import datetime
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))

import ao_vivo  # noqa: E402
import observa  # noqa: E402

ID = "20261222-180000-aaaaaa"
ANDAMENTO = """# Andamento

## Itens do lote atual (Fase 7 · Lote 1)

- [x] 1/3 · Pendentes no git · 18:02 · placar e DET
- [ ] 2/3 · Agente em cada evento
- [ ] 3/3 · Conferência final
"""


def _h(hms: str, dia: str = "2026-12-22") -> str:
    return f"{dia}T{hms}-03:00"


@pytest.fixture()
def notas(tmp_path):
    pasta = tmp_path / "ab" / "bridge-notes"
    (pasta / "placares").mkdir(parents=True)
    (pasta / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (pasta / "andamento.md").write_text(ANDAMENTO, encoding="utf-8")
    return pasta


def _execucao(notas: Path, estado: dict, eventos: list[dict] | str, id_: str = ID) -> Path:
    pasta = notas / "execucoes" / id_
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "estado.json").write_text(json.dumps({"id": id_, "etapa": "Fase 7", "lote": "1", "pid": 4242, **estado}),
                                       encoding="utf-8")  # fmt: skip
    texto = eventos if isinstance(eventos, str) else "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in eventos)
    (pasta / "eventos.jsonl").write_bytes(texto.encode("utf-8"))
    for nome in ("pedido.json", "saida.md", "stderr.log"):
        (pasta / nome).write_text("segredo da execução\n", encoding="utf-8")
    return pasta


def _ao_vivo(notas: Path, agora: str, vivo: bool = True) -> dict:
    d = datetime.fromisoformat(agora)
    return observa.Observa(notas, b"", vivo=lambda pid: vivo, agora=lambda: d).ao_vivo()


def _placar(notas: Path, id_: str, inicio: str, fim: str, estado: str = "terminado", lote: str = "1") -> None:
    p = {"execucao": {"id": id_, "etapa": "Fase 6", "lote": lote, "inicio": inicio, "fim": fim, "estado": estado},
         "lote": {"custo_usd_equivalente": 5.0}}  # fmt: skip
    (notas / "placares" / f"{id_}.json").write_text(json.dumps(p), encoding="utf-8")


def ev(hms: str, tipo: str, texto: str = "", **extra) -> dict:
    return {"hora": _h(hms), "tipo": tipo, "texto": texto, **extra}


LOTE = [
    ev("18:00:00", "entregue", "Leia o último bilhete"),
    ev("18:00:03", "inicio", "sessão s", modelo="claude-opus-5-5"),
    ev("18:00:05", "texto", "Vou ler o bilhete."),
    ev("18:00:06", "leitura", "bridge-notes/ponte.md"),
    ev("18:00:10", "comando", "sed -n 1,20p bridge-notes/ponte.md", cmd="c1"),
    ev("18:00:11", "retorno", "FIM DO BILHETE", erro=False, cmd="c1"),
    ev("18:00:20", "texto", "Rodo os testes."),
    ev("18:00:21", "comando", "uv run --project tools-bridge pytest tests -q", cmd="c2"),
    ev("18:01:21", "retorno", "1 failed, 10 passed in 60s", erro=True, cmd="c2"),
    ev("18:01:30", "edicao", "x.py (+1 -1)"),
    ev("18:01:40", "comando", "uv run --project tools-bridge pytest tests -q", cmd="c3"),
    ev("18:02:00", "retorno", "11 passed in 20s", erro=False, cmd="c3"),
    ev("18:02:05", "comando", 'git add -A && git commit -q -m "item 1/3"', cmd="c4"),
    ev("18:02:07", "retorno", "(sem saída)", erro=False, cmd="c4"),
    ev("18:02:07", "commit", "abc1234 Fase 7 · Lote 1 · item 1/3: x", hash="abc1234", cmd="c4"),
    ev("18:02:10", "texto", "Agora o item 2."),
    ev("18:02:12", "comando", "python tools-bridge/x.py", cmd="c5"),
]


# ── Sem execução ─────────────────────────────────────────────────────────────


def test_sem_execucao(notas):
    d = _ao_vivo(notas, _h("18:00:00"))
    assert d["execucao"] is None and d["agentes"] == [] and d["alerta"] is None and d["custo_usd"] is None
    assert [(i["n"], i["estado"], i["hora"]) for i in d["itens"]] == [(1, "feito", "18:02"), (2, "pendente", None),
                                                                      (3, "pendente", None)]  # fmt: skip
    assert d["faixa"] is None and d["itens_titulo"] == "Fase 7 · Lote 1"


# ── Rodando ──────────────────────────────────────────────────────────────────


def test_rodando_atividade_trechos_itens_e_custo_null(notas):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00"), "custo_usd": 9.99}, LOTE)
    d = _ao_vivo(notas, _h("18:02:30"))
    ex = d["execucao"]
    assert (ex["estado"], ex["parou"], ex["decorrido_s"], ex["agora"]) == ("rodando", False, 150, _h("18:02:30"))
    assert d["custo_usd"] is None and d["alerta"] is None  # custo só com a execução terminada
    assert [i["estado"] for i in d["itens"]] == ["feito", "em curso", "pendente"]
    (a,) = d["agentes"]
    assert (a["nome"], a["papel"], a["modelo"], a["id"]) == ("Desenvolvedor", "Claude Code · agente principal", "claude-opus-5-5", None)
    assert a["atividade"] == {"tipo": "comando", "alvo": "python tools-bridge/x.py", "desde": _h("18:02:12")}
    assert a["ultima_fala"] == {"hora": _h("18:02:10"), "texto": "Agora o item 2."}
    tipos = [(t["tipo"], t["inicio"][11:19], t["duracao_s"], t.get("resultado")) for t in a["trechos"]]
    assert tipos == [
        ("pensar", "18:00:00", 6, None),
        ("ler", "18:00:06", 0, None),  # Read: sem retorno gravado, duração zero
        ("pensar", "18:00:06", 4, None),
        ("ler", "18:00:10", 1, None),  # sed -n é leitura
        ("pensar", "18:00:11", 10, None),
        ("testar", "18:00:21", 60, "falhou"),
        ("pensar", "18:01:21", 9, None),
        ("escrever", "18:01:30", 0, None),
        ("pensar", "18:01:30", 10, None),
        ("testar", "18:01:40", 20, "passou"),
        ("pensar", "18:02:00", 5, None),
        ("git", "18:02:05", 2, None),
        ("pensar", "18:02:07", 5, None),
        ("comando", "18:02:12", 18, None),
    ]
    assert a["trechos"][-1]["vivo"] is True
    assert sum(t["duracao_s"] for t in a["trechos"]) == ex["decorrido_s"]
    assert [p["texto"] for p in a["passos"]] == ["Vou ler o bilhete.", "Rodo os testes.", "Agora o item 2."]
    assert [e["tipo"] for e in a["passos"][1]["eventos"]] == ["comando", "retorno", "edicao", "comando", "retorno",
                                                              "comando", "retorno", "commit"]  # fmt: skip


def test_rodando_sem_comando_aberto_e_pensar(notas):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE[:16])
    a = _ao_vivo(notas, _h("18:03:00"))["agentes"][0]
    assert a["atividade"] == {"tipo": "pensar", "alvo": "decidindo o próximo passo", "desde": _h("18:02:07")}


# ── Terminada, esperando resposta, PAROU, freio e erro ───────────────────────


def test_terminada_com_custo_e_atividade_terminado(notas):
    _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:02:40"), "custo_usd": 6.5},
              LOTE[:16] + [ev("18:02:40", "fim", "terminado")])  # fmt: skip
    d = _ao_vivo(notas, _h("19:00:00"))
    assert d["custo_usd"] == 6.5 and d["alerta"] is None and d["execucao"]["decorrido_s"] == 160
    a = d["agentes"][0]
    assert a["atividade"]["tipo"] == "terminado" and a["atividade"]["desde"] == _h("18:02:40")
    assert not any(t.get("vivo") for t in a["trechos"])
    assert [i["estado"] for i in d["itens"]] == ["feito", "pendente", "pendente"]


def test_esperando_resposta_alerta_e_item(notas):
    _execucao(notas, {"estado": "esperando resposta", "inicio": _h("18:00:00"), "fim": _h("18:02:40"),
                      "motivo": "bilhete parcial: a Sprint espera uma resposta", "custo_usd": 2.0}, LOTE[:16])  # fmt: skip
    d = _ao_vivo(notas, _h("18:10:00"))
    assert d["alerta"] == {"tipo": "esperando", "texto": "Precisa de você: bilhete parcial: a Sprint espera uma resposta"}
    assert [i["estado"] for i in d["itens"]] == ["feito", "esperando", "pendente"]
    assert d["agentes"][0]["atividade"]["tipo"] == "esperar" and d["custo_usd"] == 2.0


def test_parou_processo_morto(notas):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00"), "custo_usd": 1.0}, LOTE)
    d = _ao_vivo(notas, _h("18:30:00"), vivo=False)
    assert d["execucao"]["parou"] is True and d["custo_usd"] is None
    assert d["execucao"]["decorrido_s"] == 132  # até o último evento, não até agora
    assert d["alerta"]["tipo"] == "parou"
    assert "último evento 18:02:12" in d["alerta"]["texto"] and "primeira sem [x]: 2. Agente em cada evento" in d["alerta"]["texto"]
    assert [i["estado"] for i in d["itens"]] == ["feito", "parou", "pendente"]
    assert d["agentes"][0]["atividade"]["tipo"] == "parar"
    assert not any(t.get("vivo") for t in d["agentes"][0]["trechos"])


def test_freio_e_erro(notas):
    _execucao(notas, {"estado": "parado", "inicio": _h("18:00:00"), "fim": _h("18:02:40"),
                      "motivo": "freio de custo de US$ 12 atingido", "custo_usd": 12.3}, LOTE[:16])  # fmt: skip
    d = _ao_vivo(notas, _h("18:10:00"))
    assert d["alerta"]["tipo"] == "freio" and d["alerta"]["texto"].startswith("Freio de custo de US$ 12 atingido")
    assert "última tarefa feita: 1. Pendentes no git" in d["alerta"]["texto"] and d["custo_usd"] == 12.3
    _execucao(notas, {"estado": "erro", "inicio": _h("18:00:00"), "fim": _h("18:00:09"), "erro": "RuntimeError: caiu"},
              LOTE[:3], id_="20261222-190000-bbbbbb")  # fmt: skip
    d = _ao_vivo(notas, _h("19:10:00"))
    assert d["execucao"]["id"] == "20261222-190000-bbbbbb"  # a mais recente
    assert d["alerta"]["tipo"] == "erro" and "RuntimeError: caiu" in d["alerta"]["texto"]


# ── Dois agentes ─────────────────────────────────────────────────────────────

DOIS = LOTE[:3] + [
    ev("18:00:10", "subagente", "Agent: Leitor dos guias", id="ag1", nome="Leitor dos guias", papel="general-purpose"),
    ev("18:00:12", "texto", "Vou seguir o guia 01.", agente="ag1"),
    ev("18:00:13", "comando", "uv run pytest tests/b -q", agente="ag1", cmd="s1"),
    ev("18:00:20", "comando", "uv run pytest tests/a -q", cmd="p1"),  # o principal segue (Agent em segundo plano)
    ev("18:00:30", "retorno", "3 passed in 1s", erro=False, agente="ag1", cmd="s1"),
    ev("18:00:40", "retorno", "1 failed in 1s", erro=True, cmd="p1"),
]


def test_dois_agentes_com_comandos_intercalados_e_principal_esperando(notas):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, DOIS)
    d = _ao_vivo(notas, _h("18:01:00"))
    principal, sub = d["agentes"]
    assert (sub["nome"], sub["papel"], sub["id"], sub["inicio"], sub["fim"]) == (
        "Leitor dos guias", "subagente · general-purpose", "ag1", _h("18:00:10"), None)
    assert principal["atividade"] == {"tipo": "esperar", "alvo": "o subagente Leitor dos guias", "desde": _h("18:00:10")}
    assert sub["atividade"] == {"tipo": "pensar", "alvo": "decidindo o próximo passo", "desde": _h("18:00:30")}
    testes_p = [(t["texto"], t["resultado"]) for t in principal["trechos"] if t["tipo"] == "testar"]
    testes_s = [(t["texto"], t["resultado"]) for t in sub["trechos"] if t["tipo"] == "testar"]
    assert testes_p == [("uv run pytest tests/a -q", "falhou")] and testes_s == [("uv run pytest tests/b -q", "passou")]
    assert sub["ultima_fala"]["texto"] == "Vou seguir o guia 01."
    assert principal["ultima_fala"]["texto"] == "Vou ler o bilhete."


def test_subagente_que_terminou_fecha_a_espera_e_fala_atrasada_continua_dele(notas):
    eventos = DOIS + [
        ev("18:00:50", "subagente_fim", "guias conferidos", id="ag1", nome="Leitor dos guias", erro=False),
        ev("18:00:51", "texto", "terminei a leitura", agente="ag1"),  # chegou depois do retorno da Agent
        ev("18:00:55", "texto", "O subagente terminou."),
    ]
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, eventos)
    principal, sub = _ao_vivo(notas, _h("18:01:00"))["agentes"]
    espera = [t for t in principal["trechos"] if t["tipo"] == "esperar"]
    assert [(t["inicio"], t["fim"]) for t in espera] == [(_h("18:00:10"), _h("18:00:50"))]
    assert principal["atividade"]["tipo"] == "pensar"
    assert sub["fim"] == _h("18:00:50") and sub["atividade"]["tipo"] == "terminado"
    assert sub["ultima_fala"]["texto"] == "terminei a leitura"
    assert not any(t.get("vivo") for t in sub["trechos"])


def test_execucao_antiga_sem_agente_e_sem_cmd_tudo_no_principal(notas):
    antigos = [{k: v for k, v in e.items() if k not in ("agente", "cmd")} for e in LOTE]
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, antigos)
    d = _ao_vivo(notas, _h("18:02:30"))
    (a,) = d["agentes"]
    assert [t["resultado"] for t in a["trechos"] if t["tipo"] == "testar"] == ["falhou", "passou"]
    assert a["atividade"]["tipo"] == "comando"


# ── Linha cortada, dia que vira e faixa ──────────────────────────────────────


def test_linha_cortada_no_fim_do_eventos_jsonl(notas):
    texto = "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in LOTE[:6])
    metade = json.dumps(ev("18:00:15", "texto", "ação"), ensure_ascii=False).encode("utf-8")
    pasta = _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, texto)
    with (pasta / "eventos.jsonl").open("ab") as f:
        f.write(metade[: metade.index("ação".encode()) + 2])  # corta no meio do "ç" (dois bytes)
    d = _ao_vivo(notas, _h("18:00:20"))
    assert d["linhas_ilegiveis"] == 1 and d["execucao"]["eventos"] == 6
    assert d["agentes"][0]["ultima_fala"]["texto"] == "Vou ler o bilhete."


def test_dia_que_vira(notas):
    eventos = [
        {"hora": _h("23:58:00"), "tipo": "texto", "texto": "Começo."},
        {"hora": _h("23:59:30"), "tipo": "comando", "texto": "uv run pytest -q", "cmd": "c1"},
        {"hora": _h("00:01:30", "2026-12-23"), "tipo": "retorno", "texto": "5 passed", "erro": False, "cmd": "c1"},
    ]
    _execucao(notas, {"estado": "rodando", "inicio": _h("23:57:00")}, eventos)
    d = _ao_vivo(notas, _h("00:03:00", "2026-12-23"))
    assert d["execucao"]["decorrido_s"] == 360
    t = d["agentes"][0]["trechos"]
    assert [(x["tipo"], x["duracao_s"]) for x in t] == [("pensar", 150), ("testar", 120), ("pensar", 90)]
    assert sum(x["duracao_s"] for x in t) == 360


def test_faixa_null_com_menos_de_2_lotes_e_sem_a_execucao_atual(notas):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE[:3])
    assert _ao_vivo(notas, _h("18:01:00"))["faixa"] is None
    _placar(notas, "20261221-100000-aaaaaa", "2026-12-21T10:00:00-03:00", "2026-12-21T10:10:00-03:00")
    assert _ao_vivo(notas, _h("18:01:00"))["faixa"] is None  # 1 lote medido
    _placar(notas, "20261221-120000-aaaaaa", "2026-12-21T12:00:00-03:00", "2026-12-21T12:20:00-03:00", lote="2")
    _placar(notas, "20261221-140000-aaaaaa", "2026-12-21T14:00:00-03:00", "2026-12-21T14:30:00-03:00", "erro", lote="3")
    f = _ao_vivo(notas, _h("18:01:00"))["faixa"]
    # a metade central (25% a 75%) com a mediana; a Sprint com erro fica fora
    assert (f["p25_s"], f["mediana_s"], f["p75_s"], f["n"]) == (750, 900, 1050, 2)
    assert f["custo"] == {"p25": 5.0, "mediana": 5.0, "p75": 5.0, "n": 2}
    # a mesma Sprint com duas execuções (continuada) fica fora da faixa
    _placar(notas, "20261221-160000-aaaaaa", "2026-12-21T16:00:00-03:00", "2026-12-21T16:05:00-03:00", lote="2")
    assert _ao_vivo(notas, _h("18:01:00"))["faixa"] is None
    (notas / "placares" / "20261221-160000-aaaaaa.json").unlink()
    # a própria execução, terminada, sem Métricas ainda, não entra na faixa dela
    _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("19:00:00")}, LOTE[:3])
    assert _ao_vivo(notas, _h("19:01:00"))["faixa"]["n"] == 2


# ── Fontes, rota, só GET e nada gravado ──────────────────────────────────────


def test_fontes_aceitam_o_eventos_jsonl_so_na_pasta_de_execucao(notas):
    pasta = _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE[:3])
    fontes = observa.Fontes(notas)
    assert fontes.permitido(pasta / "eventos.jsonl") and fontes.permitido(pasta / "estado.json")
    for fora in (pasta / "pedido.json", pasta / "saida.md", pasta / "stderr.log",
                 notas / "execucoes" / "eventos.jsonl", notas / "eventos.jsonl",
                 notas / "execucoes" / "a" / "b" / "eventos.jsonl", notas / "execucoes" / ".x" / "eventos.jsonl",
                 notas / "execucoes" / ID / ".." / ".." / "ponte.md" / ".." / "segredo" / "eventos.jsonl"):  # fmt: skip
        assert not fontes.permitido(fora), fora
    with pytest.raises(PermissionError):
        fontes.ler(pasta / "pedido.json")
    with pytest.raises(PermissionError):
        fontes.eventos("../..")


@pytest.fixture()
def servidor(notas):
    srv = observa.criar_servidor(observa.Observa(notas, b"<!DOCTYPE html>"), 0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def _pedir(srv, metodo: str, caminho: str) -> tuple[int, dict, bytes]:
    c = http.client.HTTPConnection(observa.HOST, srv.server_port, timeout=10)
    try:
        c.request(metodo, caminho)
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()


def test_rota_so_get_e_caminho_exato(servidor, notas):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00"), "pid": os.getpid()}, LOTE)
    status, cab, corpo = _pedir(servidor, "GET", "/api/ao-vivo")
    assert status == 200 and cab["Content-Type"].startswith("application/json")
    assert json.loads(corpo)["execucao"]["id"] == ID
    for metodo in ("POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"):
        status, cab, _ = _pedir(servidor, metodo, "/api/ao-vivo")
        assert status == 405 and cab["Allow"] == "GET", metodo
    for caminho in ("/api/ao-vivo/", "/api/ao-vivo/x", "/api/ao_vivo", "/api/ao-vivo/..%2F..%2Fpedido.json"):
        assert _pedir(servidor, "GET", caminho)[0] == 404, caminho


def _retrato(raiz: Path) -> dict[str, tuple[str, int]]:
    return {str(a.relative_to(raiz)): (hashlib.sha256(a.read_bytes()).hexdigest(), a.stat().st_mtime_ns)
            for a in sorted(raiz.rglob("*")) if a.is_file()}  # fmt: skip


def test_rota_so_le_os_arquivos_permitidos_e_nada_gravado(servidor, notas, monkeypatch):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00"), "pid": 2**31 - 7}, LOTE)  # PAROU
    antes = _retrato(notas.parent)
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
    status, _, corpo = _pedir(servidor, "GET", "/api/ao-vivo")
    monkeypatch.undo()
    assert status == 200 and json.loads(corpo)["execucao"]["parou"] is True
    fontes = observa.Fontes(notas)
    nomes = {a.name for a in abertos}
    assert {"estado.json", "eventos.jsonl", "andamento.md"} <= nomes
    assert [a for a in abertos if not fontes.permitido(a)] == []
    assert not nomes & {"pedido.json", "saida.md", "stderr.log"}
    assert _retrato(notas.parent) == antes  # o observa não regrava o estado.json "rodando" (PAROU)


def test_tipo_do_comando_e_resultado():
    assert ao_vivo.tipo_do_comando("date +%H:%M && timeout 590 uv run --project tools-bridge pytest tests -q 2>&1 | tail -4") == "testar"
    assert ao_vivo.tipo_do_comando("cd x && git add -A && git commit -m y") == "git"
    assert ao_vivo.tipo_do_comando("grep -n x a.py") == "ler"
    assert ao_vivo.tipo_do_comando("cat > a.py <<'EOF' …") == "comando"
    assert ao_vivo.tipo_do_comando("python x.py", "3 passed in 1s") == "testar"
    assert ao_vivo.resultado_do_teste({"texto": "sys 0m0.06s"}) == "sem resultado"
    assert ao_vivo.resultado_do_teste({"texto": "All checks passed!"}) == "passou"
    assert ao_vivo.resultado_do_teste({"texto": "x", "erro": True}) == "falhou"

# ── "0 errors" ou "no errors" não é falha ─────────────────────────────────────


@pytest.mark.parametrize(
    ("texto", "erro", "esperado"),
    [("Found 0 errors.", False, "sem resultado"), ("All checks passed! no errors", False, "passou"),
     ("Success: no errors found, 12 passed", False, "passou"), ("291 passed, 0 errors in 3.2s", False, "passou"),
     ("0 failed, 3 passed", False, "passou"), ("No Errors", False, "sem resultado"),
     ("Found 3 errors.", False, "falhou"), ("2 passed, 1 error in 3.1s", False, "falhou"),
     ("ERROR collecting tests/x.py", False, "falhou"), ("1 failed, 290 passed", False, "falhou"),
     ("10 failed", False, "falhou"), ("errors: 0 de 3", False, "falhou"), ("12 passed", True, "falhou")],
)  # fmt: skip
def test_zero_errors_nao_e_falha(texto, erro, esperado):
    assert ao_vivo.resultado_do_teste({"texto": texto, "erro": erro}) == esperado


# ── A tela da aba Ao vivo (observa.html) ─────────────────────────────────────
# Teste por risco: escape de HTML (comando e fala podem ter HTML); servidor fora do ar; sem execução;
# título, cor e notificação; dois agentes. Roda no node o trecho puro do script da página
# (entre "ao-vivo:puro:inicio" e "ao-vivo:puro:fim") com os dados da rota calculados de verdade.

import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402

NODE = shutil.which("node")
precisa_node = pytest.mark.skipif(NODE is None, reason="node não encontrado")
HTML_MAU = '<img src=x onerror="alert(1)"><script>alert(2)</script>'


def _trecho_puro() -> str:
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    m = re.search(r"// ao-vivo:puro:inicio.*?\n(.*)// ao-vivo:puro:fim", pagina, flags=re.S)
    assert m, "a página não tem o trecho puro da aba Ao vivo"
    return m.group(1)


def _js(expr: str, **dados) -> str:
    """Avalia `expr` no node com o trecho puro e as variáveis `dados` (JSON)."""
    defs = "".join(f"const {k}={json.dumps(v, ensure_ascii=False)};\n" for k, v in dados.items())
    codigo = _trecho_puro() + defs + f"process.stdout.write(String({expr}));"
    # o código vai pela entrada padrão: pelo -e, a página inteira passa do limite da linha de comando do Windows
    r = subprocess.run([NODE], input=codigo, capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr
    return r.stdout


@precisa_node
def test_tela_escapa_todo_texto_vindo_dos_dados(notas):
    (notas / "andamento.md").write_text(ANDAMENTO.replace("Agente em cada evento", HTML_MAU), encoding="utf-8")
    eventos = [
        ev("18:00:03", "inicio", "sessão s", modelo=HTML_MAU),
        ev("18:00:05", "texto", "fala " + HTML_MAU),
        ev("18:00:10", "comando", "echo " + HTML_MAU, cmd="c1"),
        ev("18:00:11", "retorno", "saída " + HTML_MAU, erro=False, cmd="c1"),
        ev("18:00:12", "subagente", "", id="ag1", nome="sub " + HTML_MAU, papel=HTML_MAU),
        ev("18:00:13", "texto", "do sub " + HTML_MAU, agente="ag1"),
        ev("18:00:14", "comando", "cat " + HTML_MAU, cmd="c2", agente="ag1"),
    ]
    _execucao(notas, {"estado": "esperando resposta", "inicio": _h("18:00:00"), "fim": _h("18:00:20"),
                      "etapa": "Fase <b>7", "motivo": "pergunta " + HTML_MAU}, eventos)  # fmt: skip
    d = _ao_vivo(notas, _h("18:00:30"))
    tela = _js("telaVivo(d,{abertos:new Set(['principal|'+d.agentes[0].passos[0].hora])})", d=d)
    assert "<img" not in tela and "<script" not in tela and "<b>7" not in tela
    assert tela.count("&lt;img src=x onerror=&quot;alert(1)&quot;&gt;") >= 8  # item, modelo, fala, comando, retorno, sub, alerta...
    assert "Fase &lt;b&gt;7" in tela and "Precisa de você" in tela
    fora = _js("telaVivo(d,{fora:{desde:'18:01:00',erro:e},ultimo:'18:00:58'})", d=d, e=HTML_MAU)
    assert "<img" not in fora and "<script" not in fora


@precisa_node
def test_tela_com_o_servidor_fora_do_ar_avisa_a_hora_do_ultimo_dado(notas):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    d = _ao_vivo(notas, _h("18:02:30"))
    tela = _js("telaVivo(d,{fora:{desde:'18:03:10',erro:'Failed to fetch'},ultimo:'18:03:08'})", d=d)
    assert "Sem contato com o observa desde 18:03:10" in tela and "último dado recebido, às 18:03:08" in tela
    assert "não está atualizando" in tela and '<div class="velho">' in tela and ".\\start.ps1 status" in tela
    assert _js("vTitulo(d,'auto-bridge',{desde:'x'})", d=d) == "⚠ sem contato · auto-bridge"
    assert _js("vCor(d,{desde:'x'})", d=d) == "none"
    nunca = _js("telaVivo(null,{fora:{desde:'18:03:10',erro:'Failed to fetch'}})")
    assert "Nenhum dado recebido ainda" in nunca and "velho" not in nunca
    normal = _js("telaVivo(d,{})", d=d)
    assert "Sem contato" not in normal and "velho" not in normal


@precisa_node
def test_tela_sem_execucao_diz_isso_e_o_que_fazer(notas):
    d = _ao_vivo(notas, _h("18:00:00"))
    tela = _js("telaVivo(d,{})", d=d)
    assert "Nenhuma execução da ponte neste projeto" in tela and "entregue o próximo bilhete pela ponte" in tela
    assert "bridge-notes\\execucoes\\" in tela
    assert _js("vTitulo(d,'auto-bridge',null)", d=d) == "observa · auto-bridge"
    assert _js("vCor(d,null)", d=d) == "none" and _js("vMarco(d)", d=d) == "null"


@precisa_node
def test_titulo_cor_e_alerta_de_cada_estado(notas):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    d = _ao_vivo(notas, _h("18:02:30"))
    assert _js("vTitulo(d,'auto-bridge',null)", d=d) == "2/3 · Agente em cada evento · auto-bridge"
    assert _js("vCor(d,null)", d=d) == "run"
    tela = _js("telaVivo(d,{})", d=d)
    assert '<section class="card bl vivo" data-bloco="dev"' in tela and "1 de 3 tarefas prontas" in tela and "custo correndo no painel acima" in tela and "só no fim" not in tela
    for estado, extra, titulo, cor in (
        ({"estado": "esperando resposta", "motivo": "qual porta?"}, {}, "✋ Precisa de você · auto-bridge", "warn"),
        ({"estado": "parado", "motivo": "freio de custo de US$ 12 atingido"}, {}, "■ Freio de custo · auto-bridge", "err"),
        ({"estado": "erro", "erro": "x"}, {}, "⚠ Erro · auto-bridge", "err"),
        ({"estado": "rodando"}, {"vivo": False}, "■ Parou · auto-bridge", "err"),
        ({"estado": "terminado", "custo_usd": 7.5}, {}, "✓ Fase 7 · Sprint 1 terminada · auto-bridge", "ok"),
    ):  # fmt: skip
        _execucao(notas, {"inicio": _h("18:00:00"), "fim": _h("18:03:00"), **estado}, LOTE)
        d = _ao_vivo(notas, _h("18:04:00"), **extra)
        assert _js("vTitulo(d,'auto-bridge',null)", d=d) == titulo
        assert _js("vCor(d,null)", d=d) == cor
    assert "custo final: US$ 7,50" in _js("telaVivo(d,{})", d=d)


@precisa_node
def test_notificacao_so_quando_muda_e_nunca_na_primeira_leitura(notas):
    def dados(estado: dict, id_: str = ID, lote: str = "1") -> dict:
        _execucao(notas, {"inicio": _h("18:00:00"), "lote": lote, **estado}, LOTE, id_=id_)
        return _ao_vivo(notas, _h("18:02:30"))

    rodando = dados({"estado": "rodando"})
    m = _js("vMarco(d)", d=rodando)
    assert _js("JSON.stringify(vAviso(undefined,d))", d=rodando) == "null"  # primeira leitura: sem aviso
    assert _js("JSON.stringify(vAviso(m,d))", d=rodando, m=m) == "null"  # nada mudou
    assert json.loads(_js("JSON.stringify(vAviso(null,d))", d=rodando))["titulo"] == "Sprint nova · Fase 7 · Sprint 1"
    for estado, titulo in (({"estado": "esperando resposta", "motivo": "porta?"}, "Precisa de você"),
                           ({"estado": "erro", "erro": "x"}, "A execução terminou com erro"),
                           ({"estado": "parado", "motivo": "freio de custo de US$ 12 atingido"}, "Freio de custo atingido"),
                           ({"estado": "terminado", "fim": _h("18:02:00")}, "Sprint terminada")):  # fmt: skip
        av = json.loads(_js("JSON.stringify(vAviso(m,d))", d=dados(estado), m=m))
        assert av["titulo"] == titulo + " · Fase 7 · Sprint 1", estado
    outro = dados({"estado": "rodando"}, id_="20261222-190000-bbbbbb", lote="2")
    assert json.loads(_js("JSON.stringify(vAviso(m,d))", d=outro, m=m))["titulo"] == "Sprint nova · Fase 7 · Sprint 2"


@precisa_node
def test_dois_agentes_em_colunas_e_subagente_terminado_recolhido(notas):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, DOIS)
    d = _ao_vivo(notas, _h("18:01:00"))
    tela = _js("telaVivo(d,{})", d=d)
    # o principal no bloco Desenvolvedor; o subagente em curso abaixo dos blocos, como antes
    assert tela.count('data-bloco="dev"') == 1 and '<div class="ags" style="--n:1">' in tela and tela.count('<section class="card vivo">') == 1
    assert tela.index('data-bloco="dev"') < tela.index('<div class="ags" style="--n:1">')
    assert "Esperando" in tela and "o subagente Leitor dos guias" in tela and "subfim" not in tela
    eventos = DOIS + [ev("18:00:50", "subagente_fim", "ok", id="ag1", nome="Leitor dos guias", erro=False)]
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, eventos)
    d = _ao_vivo(notas, _h("18:01:00"))
    tela = _js("telaVivo(d,{})", d=d)
    assert 'class="ags' not in tela and tela.count('<details class="card subfim" data-k="sub|ag1">') == 1
    aberto = _js("telaVivo(d,{abertos:new Set(['sub|ag1'])})", d=d)
    assert '<details class="card subfim" data-k="sub|ag1" open>' in aberto  # o passo aberto continua aberto


# ── Custo correndo, parada e POST /api/parar ─────────────────────────────────


def _custo(pasta: Path, **dados) -> None:
    (pasta / "custo.json").write_text(json.dumps({"custo_usd": None, "chamadas": 0, "ultima_em": None, **dados}),
                                      encoding="utf-8")  # fmt: skip


def _rodando(notas: Path, **extra) -> Path:
    estado = {"estado": "rodando", "inicio": _h("18:00:00"), "pid": os.getpid(),
              "limites_lote": {"teto_lote_usd": 8, "freio_lote_usd": None}, **extra}  # fmt: skip
    return _execucao(notas, estado, LOTE)


def test_custo_correndo_passou_do_aviso_do_inicio_do_lote(notas):
    pasta = _rodando(notas)
    _custo(pasta, custo_usd=8.37, chamadas=120, ultima_em=_h("18:02:27"), motivo=None)
    d = _ao_vivo(notas, _h("18:02:30"))
    assert d["custo"] == {"custo_usd": 8.37, "chamadas": 120, "ultima_em": _h("18:02:27"), "motivo": None,
                          "aviso": 8, "passou": True, "parada": None, "chegou": False, "comparacao": None}  # fmt: skip
    assert d["custo_motivo"] is None and d["custo_usd"] is None  # o custo final do SDK segue só no fim


def test_custo_traz_a_comparacao_do_fim(notas):
    """A rota traz a comparação do custo.json (contador × custo final do SDK), sem correção."""
    pasta = _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:30:00"), "custo_usd": 0.2}, LOTE)
    comp = {"contador_usd": 0.194775, "custo_sdk_usd": 0.2, "custo_origem_usd": None, "custo_sdk_proprio_usd": 0.2,
            "diferenca_usd": -0.005225, "continuacao": False, "motivo": None, "extra": "fora"}  # fmt: skip
    _custo(pasta, custo_usd=0.194775, chamadas=9, comparacao=comp)
    c = _ao_vivo(notas, _h("18:40:00"))["custo"]
    assert c["comparacao"] == {"contador_usd": 0.194775, "custo_sdk_usd": 0.2, "custo_sdk_proprio_usd": 0.2,
                               "diferenca_usd": -0.005225, "continuacao": False, "motivo": None}  # fmt: skip
    _custo(pasta, custo_usd=None, comparacao={"motivo": "o contador não recebeu nenhum evento", "diferenca_usd": None})
    c = _ao_vivo(notas, _h("18:40:00"))["custo"]
    assert c["comparacao"]["diferenca_usd"] is None and c["comparacao"]["motivo"].startswith("o contador")
    _execucao(notas, {"estado": "parado", "inicio": _h("18:00:00"), "fim": _h("18:03:00"),
                      "motivo": "parado pelo operador no fim da tarefa 1"}, LOTE)  # fmt: skip
    assert _ao_vivo(notas, _h("18:40:00"))["execucao"]["motivo"] == "parado pelo operador no fim da tarefa 1"


def test_custo_abaixo_do_aviso_e_sem_numero_com_o_motivo(notas):
    pasta = _rodando(notas)
    _custo(pasta, custo_usd=5.42, chamadas=70)
    assert _ao_vivo(notas, _h("18:02:30"))["custo"]["passou"] is False
    _custo(pasta, motivo="nenhum evento api_request recebido ainda")
    c = _ao_vivo(notas, _h("18:02:30"))["custo"]
    assert c["custo_usd"] is None and c["passou"] is False and c["motivo"] == "nenhum evento api_request recebido ainda"


def test_custo_sem_aviso_gravado_nunca_passou(notas):
    pasta = _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00"), "pid": os.getpid()}, LOTE)
    _custo(pasta, custo_usd=50.0, chamadas=1)
    c = _ao_vivo(notas, _h("18:02:30"))["custo"]
    assert c["aviso"] is None and c["passou"] is False


def test_execucao_antiga_sem_custo_json_tem_custo_null_com_o_motivo(notas):
    _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:30:00"), "custo_usd": 3.36}, LOTE)
    d = _ao_vivo(notas, _h("18:40:00"))
    assert d["custo"] is None and "antes do contador" in d["custo_motivo"] and d["custo_usd"] == 3.36
    _rodando(notas, )
    (notas / "execucoes" / ID / "custo.json").unlink(missing_ok=True)
    d = _ao_vivo(notas, _h("18:02:30"))
    assert d["custo"] is None and "ainda não gravou" in d["custo_motivo"]
    assert _ao_vivo(notas.parent / "vazia", _h("18:00:00"))["custo"] is None


def test_estado_da_parada(notas):
    pasta = _rodando(notas)
    assert _ao_vivo(notas, _h("18:02:30"))["parada"]["estado"] == "nenhuma"
    (pasta / "parar_no_item").write_text(_h("18:02:20"), encoding="utf-8")
    p = _ao_vivo(notas, _h("18:02:30"))["parada"]
    assert (p["estado"], p["modo"], p["pedida_em"]) == ("pedida", "item", _h("18:02:20"))
    _rodando(notas, recado_entregue_em=_h("18:02:25"))
    p = _ao_vivo(notas, _h("18:02:30"))["parada"]
    assert (p["estado"], p["recado_em"]) == ("recado entregue", _h("18:02:25"))
    (pasta / "parar").write_text(_h("18:02:28"), encoding="utf-8")
    assert _ao_vivo(notas, _h("18:02:30"))["parada"]["modo"] == "agora"
    _execucao(notas, {"estado": "parado", "inicio": _h("18:00:00"), "fim": _h("18:03:00"), "parado_em": _h("18:03:00"),
                      "motivo": "parado pelo operador no fim da tarefa 1", "recado_entregue_em": _h("18:02:25")}, LOTE)  # fmt: skip
    p = _ao_vivo(notas, _h("18:04:00"))["parada"]
    assert (p["estado"], p["parado_em"]) == ("parado", _h("18:03:00"))


def test_pode_parar_so_rodando_e_deste_computador(notas, monkeypatch):
    _rodando(notas)
    ob = observa.Observa(notas, b"", agora=lambda: datetime.fromisoformat(_h("18:02:30")))
    assert ob.ao_vivo("127.0.0.1")["pode_parar"] is True
    assert ob.ao_vivo("192.168.0.20")["pode_parar"] is False  # outro aparelho da rede
    assert ob.ao_vivo("")["pode_parar"] is False
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00"), "pid": 2**31 - 7}, LOTE)  # PAROU
    assert ob.ao_vivo("127.0.0.1")["pode_parar"] is False


def test_fontes_leem_custo_e_pedidos_so_na_pasta_de_execucao(notas):
    pasta = _rodando(notas)
    fontes = observa.Fontes(notas)
    for nome in ("custo.json", "parar", "parar_no_item"):
        assert fontes.permitido(pasta / nome) and not fontes.permitido(notas / nome)
    assert not fontes.permitido(pasta / "pedido.json")
    (pasta / "custo.json").write_text("{meio", encoding="utf-8")
    assert "ilegível" in fontes.custo(ID)


def _post(srv, corpo: bytes | None, cab: dict | None = None, metodo: str = "POST", caminho: str = "/api/parar"):
    c = http.client.HTTPConnection(observa.HOST, srv.server_port, timeout=10)
    try:
        c.request(metodo, caminho, body=corpo, headers=cab if cab is not None else {})
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()


def _cab(srv, **extra) -> dict:
    return {"Origin": f"http://127.0.0.1:{srv.server_port}", "Content-Type": "application/json", **extra}


def _pedido(execucao=ID, modo="item", **extra) -> bytes:
    return json.dumps({"execucao": execucao, "modo": modo, **extra}).encode()


@pytest.fixture()
def com_log(monkeypatch):
    linhas: list[str] = []
    monkeypatch.setattr(observa.Pedido, "log_message", lambda self, fmt, *a: linhas.append(fmt % a))
    return linhas


def test_post_parar_no_item_e_agora(servidor, notas, com_log):
    pasta = _rodando(notas)
    status, _, corpo = _post(servidor, _pedido(), _cab(servidor))
    d = json.loads(corpo)
    assert status == 200 and d["id"] == ID and d["modo"] == "item" and d["repetido"] is False
    assert (pasta / "parar_no_item").read_text(encoding="utf-8") == d["pedido_em"]
    status, _, corpo = _post(servidor, _pedido(), _cab(servidor))
    assert status == 200 and json.loads(corpo)["repetido"] is True
    status, _, corpo = _post(servidor, _pedido(modo="agora"), _cab(servidor))
    assert status == 200 and (pasta / "parar").is_file()
    eventos = [json.loads(x) for x in (pasta / "eventos.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [e.get("modo") for e in eventos if e["tipo"] == "parar"] == ["item", "agora"]
    assert json.loads((pasta / "estado.json").read_text(encoding="utf-8"))["estado"] == "rodando"  # não esperou
    assert sum("parada pedida: execução" in x for x in com_log) == 3


def _retrato_da_pasta(pasta: Path) -> dict:
    return {a.name: a.read_bytes() for a in sorted(pasta.iterdir()) if a.is_file()}


def test_cada_recusa_do_parar_nao_grava_nada_na_pasta(servidor, notas, com_log):
    pasta = _rodando(notas)
    porta = servidor.server_port
    recusas = [
        (403, {"Content-Type": "application/json"}, _pedido()),  # sem Origin
        (403, _cab(servidor, Origin="http://site-qualquer.example"), _pedido()),
        (403, _cab(servidor, Origin=f"http://localhost:{porta}"), _pedido()),
        (415, _cab(servidor, **{"Content-Type": "text/plain"}), _pedido()),
        (413, _cab(servidor), b"{" + b" " * 5000 + b"}"),
        (400, _cab(servidor), b"{nada"),
        (400, _cab(servidor), json.dumps([ID, "item"]).encode()),
        (400, _cab(servidor), json.dumps({"execucao": ID}).encode()),
        (400, _cab(servidor), _pedido(extra="x")),
        (400, _cab(servidor), _pedido(modo="ja")),
        (400, _cab(servidor), _pedido(modo=None)),
        (400, _cab(servidor), _pedido(execucao="../fora")),
        (400, _cab(servidor), _pedido(execucao=7)),
        (409, _cab(servidor), _pedido(execucao="20261222-170000-bbbbbb")),
    ]
    antes = _retrato_da_pasta(pasta)
    for esperado, cab, corpo in recusas:
        status, _, resposta = _post(servidor, corpo, cab)
        assert status == esperado, (esperado, cab, corpo, resposta)
        assert json.loads(resposta)["erro"]
        assert _retrato_da_pasta(pasta) == antes, (esperado, corpo)
    assert sum("parada recusada:" in x for x in com_log) == len(recusas)


def test_parar_de_outro_aparelho_e_403(servidor, notas, monkeypatch):
    pasta = _rodando(notas)
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    antes = _retrato_da_pasta(pasta)
    assert _post(servidor, _pedido(), _cab(servidor))[0] == 403 and _retrato_da_pasta(pasta) == antes


def test_execucao_que_terminou_entre_a_tela_e_o_clique(servidor, notas, monkeypatch, com_log):
    pasta = _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:05:00"), "pid": os.getpid()}, LOTE)
    antes = _retrato_da_pasta(pasta)
    status, _, corpo = _post(servidor, _pedido(), _cab(servidor))
    assert status == 409 and "nenhuma roda agora" in json.loads(corpo)["erro"] and _retrato_da_pasta(pasta) == antes
    # a tela via rodando e o lote terminou entre a conferência do observa e a gravação do pedido
    _rodando(notas)
    antes = _retrato_da_pasta(pasta)
    monkeypatch.setattr(observa.ponte, "rodando_agora", lambda p: False)
    status, _, corpo = _post(servidor, _pedido(modo="agora"), _cab(servidor))
    assert status == 409 and "não está rodando" in json.loads(corpo)["erro"] and _retrato_da_pasta(pasta) == antes
    assert any("parada recusada: 409" in x for x in com_log)


@pytest.mark.parametrize("metodo", ["GET", "PUT", "DELETE", "PATCH", "OPTIONS"])
def test_outro_metodo_no_parar_e_405(servidor, notas, metodo):
    pasta = _rodando(notas)
    antes = _retrato_da_pasta(pasta)
    status, cab, _ = _post(servidor, None, _cab(servidor), metodo=metodo)
    assert status == 405 and cab["Allow"] == "POST" and _retrato_da_pasta(pasta) == antes


def test_rota_ao_vivo_traz_custo_parada_e_pode_parar(servidor, notas):
    pasta = _rodando(notas)
    _custo(pasta, custo_usd=1.25, chamadas=9)
    d = json.loads(_pedir(servidor, "GET", "/api/ao-vivo")[2])
    assert d["custo"]["custo_usd"] == 1.25 and d["parada"]["estado"] == "nenhuma" and d["pode_parar"] is True


# ── Parada automática: os blocos custo e parada ──────────────────────────────


def test_blocos_com_a_parada_ligada_chegou_e_inativa():
    est = {"estado": "rodando", "limites_lote": {"teto_lote_usd": 8, "parada_lote_usd": 10}}
    c, _ = ao_vivo.bloco_do_custo({"custo_usd": 9.99, "chamadas": 3}, est, True)
    assert c["parada"] == 10 and c["chegou"] is False and c["passou"] is True
    c, _ = ao_vivo.bloco_do_custo({"custo_usd": 10.0, "chamadas": 3}, est, True)
    assert c["chegou"] is True  # ≥, como o executor
    p = ao_vivo.bloco_da_parada(est, None)
    assert p == {"estado": "nenhuma", "modo": None, "pedida_em": None, "recado_em": None, "parado_em": None,
                 "origem": None, "limite": 10, "limite_atingido_em": None, "inativa_motivo": None}  # fmt: skip
    pelo = {**est, "parada_origem": "limite", "limite_atingido_em": "2026-12-24T10:00:00-03:00"}
    p = ao_vivo.bloco_da_parada(pelo, {"item": "2026-12-24T10:00:00-03:00"})
    assert p["estado"] == "pedida" and p["origem"] == "limite" and p["limite_atingido_em"].endswith("10:00:00-03:00")
    p = ao_vivo.bloco_da_parada({**est, "parada_inativa_motivo": "Sprint sem contador de custo"}, None)
    assert p["inativa_motivo"] == "Sprint sem contador de custo"


def test_blocos_com_a_parada_desligada_ou_execucao_antiga():
    for est in ({"limites_lote": {"teto_lote_usd": 8, "parada_lote_usd": None}, "parada_inativa_motivo": "x"},
                {"limites_lote": {"teto_lote_usd": 8}}, {}, {"parada_origem": "outro"}):
        p = ao_vivo.bloco_da_parada(est, None)
        assert p["limite"] is None and p["inativa_motivo"] is None and p["origem"] is None
    c, _ = ao_vivo.bloco_do_custo({"custo_usd": 99.0}, {"limites_lote": {"teto_lote_usd": 8}}, True)
    assert c["parada"] is None and c["chegou"] is False


# ── O bloco "Onde estamos" (chave onde): a regra da aba Ciclo, com os textos do bloco ─────────────

CHAVES_DE_HOJE = {"execucao", "itens_titulo", "itens", "faixa", "agentes", "alerta", "custo_usd", "linhas_ilegiveis",
                  "agora", "custo", "custo_motivo", "parada", "pode_parar", "fonte", "tester", "revisor", "fila"}  # fmt: skip
IDA = "🟪 BILHETE · Claude do chat → Claude Code\nFase: 7 · Lote: {lote}\nCard: {card}\n\nITENS\n\n1. Um\n2. Dois\n3. Três\n\nFIM DO BILHETE\n\n---\n\n"
VOLTA_7 = ("🟪 BILHETE · Claude Code → Claude do chat\nFase: 7 · Lote: 1\n\nSTATUS POR ITEM\n| Item | Status | Arquivo | Commit |\n"
           "|---|---|---|---|\n| 1/3 | DONE | a | 1 |\n| 2/3 | DONE | b | 2 |\n| 3/3 | DONE | c | 3 |\n\nFIM DO BILHETE\n\n---\n\n")  # fmt: skip


def _ponte(notas: Path, volta: bool = False, card: str = "TASK-5", mais: str = "") -> None:
    (notas / "ponte.md").write_text("# ponte\n\n" + IDA.format(lote=1, card=card) + (VOLTA_7 if volta else "") + mais, encoding="utf-8")


def _quadro(notas: Path, coluna: str, titulo: str = "Um card") -> Path:
    q = notas / "backlog"
    (q / "tasks").mkdir(parents=True, exist_ok=True)
    (q / "tasks" / "task-5 - Um-card.md").write_bytes(f"---\nid: TASK-5\ntitle: '{titulo}'\nstatus: {coluna}\n---\n".encode("utf-8"))
    return q


def _onde(notas: Path, agora: str, vivo: bool = True, coluna: str = "Em execução") -> dict:
    d = datetime.fromisoformat(agora)
    ob = observa.Observa(notas, b"", vivo=lambda pid: vivo, agora=lambda: d, quadro_pasta=_quadro(notas, coluna))
    return ob.ao_vivo()


def _textos(w: dict) -> tuple[str, str, str]:
    return w["textos"]["agora"], w["textos"]["com_quem"], w["textos"]["depois"]


def test_a_rota_tem_onde_e_as_chaves_de_hoje_nao_mudam(notas):
    """Antes: a rota não tinha a chave onde."""
    _ponte(notas)
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    d = _onde(notas, _h("18:05:07"))
    assert set(d) == CHAVES_DE_HOJE | {"onde"}
    w = d["onde"]
    assert w["lote"] == {"etapa": "Fase 7", "lote": "1"} and [c["id"] for c in w["cards"]] == ["TASK-5"]
    assert [e["nome"] for e in w["etapas"]] == list(observa.ETAPAS)
    assert [e["com_quem"] for e in w["etapas"]] == ["Quadro", "Chat", "Chat", "Desenvolvedor", "Desenvolvedor", "Chat", "Chat"]
    assert [(p["n"], p["depois"]) for p in w["portoes"]] == [(1, 1), (2, 2), (3, 5)]


def test_onde_rodando_com_o_tempo_no_item_desde_o_commit_do_anterior(notas):
    _ponte(notas)
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)  # commit do item 1 às 18:02:07
    w = _onde(notas, _h("18:05:07"))["onde"]
    assert (w["situacao"], w["destaque"], w["cor"]) == ("rodando", 3, "run")
    assert [e["estado"] for e in w["etapas"]] == ["feito"] * 3 + ["agora"] + ["a seguir"] * 3
    assert [e["texto"] for e in w["etapas"]] == ["TASK-5", "feito", "bilhete entregue", "tarefa 2 de 3 · 5 min",
                                                 "a seguir", "a seguir", "a seguir"]  # fmt: skip
    assert w["etapas"][3]["item"] == "2. Agente em cada evento"
    assert _textos(w) == ("o Claude Code executa a tarefa 2 de 3, há 3 min", "Desenvolvedor (Claude Code)", "bilhete de volta")
    assert w["portoes"][2]["cor"] == "none" and w["agora"]["n"] == 3  # cinza até a revisão sem correção


def test_onde_rodando_sem_o_commit_do_item_anterior_fica_sem_o_tempo(notas):
    _ponte(notas)
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, [e for e in LOTE if e["tipo"] != "commit"])
    assert _textos(_onde(notas, _h("18:05:07"))["onde"])[0] == "o Claude Code executa a tarefa 2 de 3"


def test_onde_itens_de_outro_lote_no_andamento_nao_contam(notas):
    (notas / "andamento.md").write_text(ANDAMENTO.replace("Fase 7 · Lote 1", "Fase 7 · Lote 9"), encoding="utf-8")
    _ponte(notas)
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    w = _onde(notas, _h("18:05:07"))["onde"]
    assert _textos(w)[0] == "o Claude Code executa a Sprint" and w["etapas"][3]["texto"] == "5 min"


def test_onde_esperando_resposta(notas):
    _ponte(notas)
    _execucao(notas, {"estado": "esperando resposta", "inicio": _h("18:00:00"), "fim": _h("18:10:00")}, LOTE)
    w = _onde(notas, _h("18:20:00"))["onde"]
    assert (w["situacao"], w["destaque"], w["cor"]) == ("esperando", 4, "warn")
    assert w["etapas"][3]["texto"] == "1 de 3 tarefas · 10 min" and w["etapas"][4]["texto"] == "bilhete parcial às 18:10"
    assert _textos(w) == ("o Claude Code parou na tarefa 2 com uma pergunta", "você, pelo chat", "volta a executar a tarefa 2")


def test_onde_e_alerta_da_execucao_que_voltou_vazia(notas):
    """Zero turnos, sem bilhete novo (vazia no estado.json): nada foi feito, e não é uma pergunta."""
    _ponte(notas)
    motivo = "a continuação voltou vazia: o Claude Code terminou com zero turnos; nada foi feito"
    _execucao(notas, {"estado": "esperando resposta", "inicio": _h("18:00:00"), "fim": _h("18:00:10"),
                      "motivo": motivo, "vazia": True}, LOTE)  # fmt: skip
    d = _onde(notas, _h("18:20:00"))
    w = d["onde"]
    assert d["execucao"]["vazia"] is True
    assert (w["situacao"], w["destaque"], w["cor"]) == ("esperando", 4, "warn")
    assert _textos(w) == ("a execução voltou vazia na tarefa 2; nada foi feito", "você, pelo chat",
                          "reenviar a mesma mensagem pelo chat")  # fmt: skip
    assert w["etapas"][4]["texto"] == "voltou vazia às 18:00, nada feito"  # não é "bilhete parcial"
    assert d["alerta"] == {"tipo": "esperando", "texto": "Precisa de você: a execução voltou vazia, nada foi feito; "
                                                         "a mesma mensagem pode ser reenviada pelo chat"}  # fmt: skip
    assert "pergunta" not in _textos(w)[0] + d["alerta"]["texto"]


def test_onde_esperando_com_estado_antigo_sem_o_campo_vazia(notas):
    _ponte(notas)
    _execucao(notas, {"estado": "esperando resposta", "inicio": _h("18:00:00"), "fim": _h("18:10:00"),
                      "motivo": "bilhete parcial: a Sprint espera uma resposta"}, LOTE)  # fmt: skip
    d = _onde(notas, _h("18:20:00"))
    assert d["execucao"]["vazia"] is False
    assert _textos(d["onde"])[0] == "o Claude Code parou na tarefa 2 com uma pergunta"
    assert d["alerta"]["texto"] == "Precisa de você: bilhete parcial: a Sprint espera uma resposta"


@pytest.mark.parametrize(("estado", "vivo", "texto"), [
    ("rodando", False, "a execução parou na tarefa 2"),  # processo morto
    ("erro", True, "a execução terminou com erro na tarefa 2"),
    ("parado", True, "a execução foi parada na tarefa 2"),  # parado sem o bilhete de volta
])  # fmt: skip
def test_onde_parou_destaca_a_etapa_3_em_vermelho_e_a_aba_ciclo_segue_sem_marcador(notas, estado, vivo, texto):
    _ponte(notas)
    _execucao(notas, {"estado": estado, "inicio": _h("18:00:00"), "fim": None if estado == "rodando" else _h("18:03:00")}, LOTE)
    w = _onde(notas, _h("18:05:00"), vivo=vivo)["onde"]
    assert (w["situacao"], w["destaque"], w["cor"]) == ("parou", 3, "err")
    assert w["agora"]["n"] is None  # a regra da aba Ciclo: sem marcador
    assert w["etapas"][3]["texto"] == "parou na tarefa 2 de 3" and [e["texto"] for e in w["etapas"][4:]] == ["—"] * 3
    assert _textos(w) == (texto, "você, pelo chat", "continuar a Sprint ou encerrar")
    c = observa.Observa(notas, b"", vivo=lambda pid: vivo).ciclo()
    assert c["agora"]["n"] is None


def test_onde_terminado_com_o_bilhete_de_volta_e_revisar(notas):
    _ponte(notas, volta=True)
    _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:30:00")}, LOTE)
    w = _onde(notas, _h("18:40:00"))["onde"]
    assert (w["situacao"], w["destaque"]) == ("terminado", 5)
    assert w["etapas"][4]["texto"] == "chegou às 18:30" and w["etapas"][5]["texto"] == "em revisão"
    assert w["etapas"][3]["texto"] == "1 de 3 tarefas · 30 min"
    assert _textos(w) == ("a Sprint terminou às 18:30; o chat está revisando", "chat", "o resultado da revisão")
    assert w["portoes"][2]["cor"] == "none" and "Em execução" in w["portoes"][2]["razao"]
    assert "revisão ainda não gravada" in w["portoes"][2]["razao"] and w["cor"] == "run"


def test_onde_parado_pelo_operador_com_o_bilhete_de_volta(notas):
    _ponte(notas, volta=True)
    _execucao(notas, {"estado": "parado", "inicio": _h("18:00:00"), "fim": _h("18:30:00"),
                      "motivo": "parado pelo operador no fim da tarefa 1"}, LOTE)  # fmt: skip
    w = _onde(notas, _h("18:40:00"))["onde"]
    assert (w["situacao"], w["destaque"]) == ("parado", 5)
    assert _textos(w)[0] == "a Sprint foi parada com 1 de 3 tarefas; o chat revisa o bilhete de volta"


def _revisao(notas: Path, correcoes, sugestoes=2, nota="Lido e rodado numa cópia.", id_: str = ID, **mais) -> None:
    (notas / "revisoes").mkdir(exist_ok=True)
    dados = {"etapa": "Fase 7", "lote": "1", "hora": "2026-12-22T18:52:00-03:00", "correcoes_obrigatorias": correcoes,
             "sugestoes": sugestoes, "nota": nota, **mais}  # fmt: skip
    (notas / "revisoes" / f"{id_}.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")


def test_onde_revisado_sem_correcao_espera_o_dono_e_portao_3_ambar(notas):
    """Antes: com a revisão gravada, o bloco seguia em "em revisão", azul."""
    _ponte(notas, volta=True)
    _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:30:00")}, LOTE)
    _revisao(notas, 0)
    w = _onde(notas, _h("18:55:00"))["onde"]
    assert (w["situacao"], w["destaque"], w["cor"]) == ("revisado", 5, "warn")
    assert w["etapas"][5]["texto"] == "revisado às 18:52" and w["etapas"][5]["cor"] == "warn"
    assert _textos(w) == ("o chat revisou e não achou correção obrigatória; falta o seu aprovado", "você", "fechar ou a próxima Sprint")
    assert w["portoes"][2]["cor"] == "warn" and "espera o aprovado do Product Owner" in w["portoes"][2]["razao"]
    assert "sem correção obrigatória · 2 sugestões · às 18:52" in w["portoes"][2]["razao"]
    assert "Lido e rodado numa cópia." in w["etapas"][5]["razao"]


@pytest.mark.parametrize(("n", "s5", "agora"), [
    (1, "1 correção, às 18:52", "a revisão achou 1 correção obrigatória"),
    (3, "3 correções, às 18:52", "a revisão achou 3 correções obrigatórias"),
])  # fmt: skip
def test_onde_revisado_com_correcao_e_vermelho_e_portao_3_cinza(notas, n, s5, agora):
    _ponte(notas, volta=True)
    _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:30:00")}, LOTE)
    _revisao(notas, n)
    w = _onde(notas, _h("18:55:00"))["onde"]
    assert (w["situacao"], w["destaque"], w["cor"]) == ("correcao", 5, "err")
    assert w["etapas"][5]["texto"] == s5
    assert _textos(w) == (agora, "chat, que propõe a correção", "uma Sprint de correção, com o seu sim")
    assert w["portoes"][2]["cor"] == "none" and "a revisão achou" in w["portoes"][2]["razao"]


def test_onde_revisao_com_defeito_segue_em_revisao_com_o_motivo(notas):
    _ponte(notas, volta=True)
    _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:30:00")}, LOTE)
    _revisao(notas, True)  # true no lugar de número: nunca parece revisão boa
    w = _onde(notas, _h("18:55:00"))["onde"]
    assert (w["situacao"], w["cor"]) == ("terminado", "run") and w["etapas"][5]["texto"] == "em revisão"
    assert w["portoes"][2]["cor"] == "none" and "não conta como revisado" in w["portoes"][2]["razao"]
    assert "não é um número inteiro (true)" in w["etapas"][5]["razao"]


def test_onde_revisao_de_outra_etapa_nao_vale(notas):
    _ponte(notas, volta=True)
    _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:30:00")}, LOTE)
    _revisao(notas, 0, etapa="Fase 8")
    w = _onde(notas, _h("18:55:00"))["onde"]
    assert w["situacao"] == "terminado" and "não vale" in w["etapas"][5]["razao"]


def test_onde_card_em_entregue_leva_a_etapa_6_com_ou_sem_revisao(notas):
    for correcoes in (None, 0, 2):
        if correcoes is not None:
            _revisao(notas, correcoes)
        _ponte(notas, volta=True)
        _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:30:00")}, LOTE)
        w = _onde(notas, _h("18:55:00"), coluna="Entregue")["onde"]
        assert (w["situacao"], w["destaque"], w["cor"]) == ("aprovado", 6, "ok"), correcoes
        assert w["portoes"][2]["cor"] == "ok"


def test_onde_revisao_gravada_com_o_lote_rodando_nao_muda_o_rodando(notas):
    _ponte(notas)
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    _revisao(notas, 0)
    w = _onde(notas, _h("18:05:07"))["onde"]
    assert (w["situacao"], w["destaque"]) == ("rodando", 3) and w["portoes"][2]["cor"] == "none"


def test_onde_aprovado_com_o_card_em_entregue(notas):
    _ponte(notas, volta=True)
    _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:30:00")}, LOTE)
    w = _onde(notas, _h("18:40:00"), coluna="Entregue")["onde"]
    assert (w["situacao"], w["destaque"], w["cor"]) == ("aprovado", 6, "ok")
    assert [e["estado"] for e in w["etapas"]] == ["feito"] * 6 + ["agora"]
    assert w["etapas"][5]["texto"] == "aprovado" and w["etapas"][6]["texto"] == "a próxima Sprint ou a Retrospectiva"
    assert _textos(w) == ("o Item do Backlog está em Entregue; nada rodando", "chat", "a próxima Sprint")
    assert w["portoes"][2]["cor"] == "ok"


def test_onde_bilhete_entregue_ao_ponte_md_sem_execucao(notas):
    _ponte(notas, volta=True, mais=IDA.format(lote=2, card="TASK-6"))
    _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:30:00")}, LOTE)
    w = _onde(notas, _h("18:40:00"), coluna="Entregue")["onde"]
    assert w["lote"] == {"etapa": "Fase 7", "lote": "2"} and (w["situacao"], w["destaque"]) == ("bilhete", 2)
    assert [e["texto"] for e in w["etapas"]][:4] == ["TASK-6", "feito", "bilhete no ponte.md, sem execução", "a seguir"]
    assert _textos(w) == ("o bilhete está no ponte.md, ainda sem execução", "chat, que entrega pela ponte", "o Claude Code executa a Sprint")
    assert w["etapas"][3]["texto"] == "a seguir"  # os itens e o tempo do lote anterior não entram


def test_onde_nada_ainda(notas):
    w = _onde(notas, _h("18:00:00"))["onde"]
    assert (w["situacao"], w["destaque"], w["lote"]) == ("nada", None, None)
    assert [e["texto"] for e in w["etapas"]] == ["—"] * 7
    assert _textos(w) == ("nenhum bilhete no ponte.md nem execução", "—", "—")


def test_onde_sem_ponte_md(notas):
    (notas / "ponte.md").unlink()
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    w = _onde(notas, _h("18:05:07"))["onde"]
    assert w["aviso"] == "ponte.md não encontrado" and w["situacao"] == "rodando" and w["cards"] == []


def test_onde_ponte_md_mudando_entre_dois_pedidos(notas, monkeypatch):
    """O ponte.md é relido só quando a data ou o tamanho mudam: dois pedidos sem mudança, uma leitura; com
    a mudança (também com o mesmo tamanho e outra data), o segundo pedido já mostra o texto novo."""
    _ponte(notas)
    lidos = []
    ler = observa.Fontes.ler
    monkeypatch.setattr(observa.Fontes, "ler", lambda self, arq: (lidos.append(Path(arq).name), ler(self, arq))[1])
    d = datetime.fromisoformat(_h("18:00:00"))
    ob = observa.Observa(notas, b"", vivo=lambda pid: True, agora=lambda: d)
    assert ob.ao_vivo()["onde"]["situacao"] == "bilhete" and ob.ao_vivo()["onde"]["situacao"] == "bilhete"
    assert lidos.count("ponte.md") == 1
    arq = notas / "ponte.md"
    antes = arq.stat()
    arq.write_text(arq.read_text(encoding="utf-8").replace("Lote: 1", "Lote: 3"), encoding="utf-8")  # o mesmo tamanho
    os.utime(arq, ns=(antes.st_atime_ns, antes.st_mtime_ns + 5_000_000_000))
    assert arq.stat().st_size == antes.st_size
    assert ob.ao_vivo()["onde"]["lote"] == {"etapa": "Fase 7", "lote": "3"} and lidos.count("ponte.md") == 2
    arq.write_text("# ponte\n", encoding="utf-8")
    assert ob.ao_vivo()["onde"]["situacao"] == "nada" and lidos.count("ponte.md") == 3


def test_onde_ponte_md_ilegivel_no_meio_de_uma_gravacao_a_aba_nao_cai(servidor, notas):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    (notas / "ponte.md").write_bytes("Fase: 7 · Lote: 1\n".encode("utf-8") + b"\xe2\x80")  # um caractere pela metade
    status, _, corpo = _pedir(servidor, "GET", "/api/ao-vivo")
    d = json.loads(corpo)
    assert status == 200 and d["execucao"]["id"] == ID and set(d) == CHAVES_DE_HOJE | {"onde"}
    assert d["onde"]["etapas"] == [] and d["onde"]["motivo"].startswith("não li o ponte.md agora (UnicodeDecodeError)")


# ── A fila de bilhetes (chave fila): uma linha no cartão do lote, só quando há fila ───────────────

HTML_MAU = '<img src=x onerror="alert(1)"><script>alert(2)</script>'
BILHETE_FILA = "🟪 BILHETE · Claude do chat → Claude Code\nFase: 7 · Lote: {lote}\nCard: TASK-1\n\nAssunto: {assunto}\n\nITENS\n\n1. Um\n\nFIM DO BILHETE\n"


def _na_fila(notas: Path, nome: str, lote: str, assunto: str) -> None:
    (notas / "fila").mkdir(exist_ok=True)
    (notas / "fila" / nome).write_text(BILHETE_FILA.format(lote=lote, assunto=assunto), encoding="utf-8")


def test_sem_fila_a_tela_fica_como_hoje(notas):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    (notas / "fila" / "entregues").mkdir(parents=True)
    (notas / "fila" / "entregues" / "x-1.md").write_text(BILHETE_FILA.format(lote="9", assunto="velho"), encoding="utf-8")
    assert _ao_vivo(notas, _h("18:03:00"))["fila"] is None


def test_lote_da_fila_rodando_mostra_a_posicao_e_o_proximo(notas):
    pasta = _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    (pasta / "fila.json").write_text(json.dumps({"posicao": 2, "total": 3, "ids": ["a1"]}), encoding="utf-8")
    _na_fila(notas, "2-lote-3.md", "3", "o terceiro lote")
    f = _ao_vivo(notas, _h("18:03:00"))["fila"]
    assert f["texto"] == "Fila: Sprint 2 de 3 · próxima: Sprint 3, o terceiro lote" and f["parada"] is False


def test_primeiro_lote_com_bilhetes_esperando(notas):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    _na_fila(notas, "1-lote-2.md", "2", "o segundo")
    _na_fila(notas, "2-lote-3.md", "3", "o terceiro")
    f = _ao_vivo(notas, _h("18:03:00"))["fila"]
    assert f["situacao"] == "aguardando" and f["texto"] == "Fila: Sprint 1 de 3 · próxima: Sprint 2, o segundo"


def test_fila_parada_mostra_o_motivo_e_quantos_esperam(notas):
    _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:20:00"),
                      "fila": {"situacao": "parou", "motivo": "o item 2/3 voltou DONE_WITH_CONCERNS (com ressalva)", "posicao": 1}}, LOTE)  # fmt: skip
    _na_fila(notas, "1-lote-2.md", "2", "o segundo")
    f = _ao_vivo(notas, _h("18:30:00"), vivo=False)["fila"]
    assert f["texto"] == "A fila parou: o item 2/3 voltou DONE_WITH_CONCERNS (com ressalva) · 1 bilhete(s) esperando" and f["parada"]


def test_fila_que_ainda_nao_comecou_aguarda_e_nao_aparece_parada(notas):
    """Bilhete gravado depois de a última execução acabar, sem passar pela fila: a mesma regra do andamento."""
    _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:20:00")}, LOTE)
    _na_fila(notas, "1-lote-2.md", "2", "o segundo")
    f = _ao_vivo(notas, _h("18:30:00"), vivo=False)["fila"]
    assert f["situacao"] == "aguardando" and f["parada"] is False and f["comecou"] is False
    assert f["texto"] == "1 bilhete(s) esperando; a fila começa quando a primeira Sprint for entregue"


@pytest.mark.parametrize(("estado", "caiu"), [("rodando", True), ("terminado", False)])
def test_executor_que_caiu_com_bilhete_visto_aparece_parado(notas, estado, caiu):
    _execucao(notas, {"estado": estado, "inicio": _h("18:00:00"), "fila_vista": {"hora": _h("18:05:00"), "bilhetes": ["1-lote-2.md"]}}, LOTE)
    _na_fila(notas, "1-lote-2.md", "2", "o segundo")
    f = _ao_vivo(notas, _h("18:30:00"), vivo=False)["fila"]
    assert f["situacao"] == "parou" and f["parada"] and f["texto"].startswith("A fila parou: a Sprint, com bilhete já esperando")
    assert ("(o processo caiu)" in f["texto"]) is caiu


def test_a_tela_nao_tem_copia_da_regra_da_fila():
    import inspect

    fonte = inspect.getsource(ao_vivo.bloco_da_fila)
    assert "fila.situacao_da_fila(" in fonte and "sem a decisão da fila" not in fonte and '"decidindo"' not in fonte


def test_passagem_que_caiu_aparece_parada(notas):
    _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:20:00"),
                      "fila": {"situacao": "passando", "passo": "movendo para entregues"}}, LOTE)  # fmt: skip
    _na_fila(notas, "1-lote-2.md", "2", "o segundo")
    f = _ao_vivo(notas, _h("18:30:00"), vivo=False)["fila"]
    assert f["situacao"] == "caiu" and f["parada"] and "nada recomeça sozinho" in f["texto"]


def test_ultimo_da_fila_e_fila_que_terminou(notas):
    pasta = _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    (pasta / "fila.json").write_text(json.dumps({"posicao": 3, "total": 3, "ids": ["a1", "a2"]}), encoding="utf-8")
    assert _ao_vivo(notas, _h("18:03:00"))["fila"]["texto"] == "Fila: Sprint 3 de 3 · última da fila"
    est = json.loads((pasta / "estado.json").read_text(encoding="utf-8"))
    est.update(estado="terminado", fim=_h("18:20:00"), fila={"situacao": "terminou", "posicao": 3, "total": 3})
    (pasta / "estado.json").write_text(json.dumps(est), encoding="utf-8")
    assert _ao_vivo(notas, _h("18:30:00"), vivo=False)["fila"]["texto"] == "A fila terminou: Sprint 3 de 3 · nenhum bilhete esperando"


def test_o_observa_le_so_o_fila_json_e_os_bilhetes_que_esperam(notas):
    f = observa.Fontes(notas)
    assert f.permitido(notas / "execucoes" / ID / "fila.json")
    assert f.permitido(notas / "fila" / "1-lote-2.md")
    for fora in (notas / "fila" / "entregues" / "x-1.md", notas / "fila" / "notas.txt", notas / "fila" / ".." / "segredo.md"):
        assert not f.permitido(fora), fora


def test_assunto_da_fila_pula_a_linha_assunto_vazia(notas):
    """A linha "Assunto:" vazia não é o assunto do bilhete da fila: vale a primeira linha Assunto com texto; só com a
    vazia, nenhum. (A regex do resumo do bilhete, que aceita a vazia, tem nome próprio e não muda a da fila.)"""
    (notas / "fila").mkdir()
    base = "🟪 BILHETE · Claude do chat → Claude Code\nFase: 7 · Lote: {lote}\nCard: TASK-1\n\n{linhas}\n\nITENS\n\n1. Um\n\nFIM DO BILHETE\n"
    (notas / "fila" / "1-lote-2.md").write_text(base.format(lote="2", linhas="Assunto:\nAssunto: o certo"), encoding="utf-8")
    (notas / "fila" / "2-lote-3.md").write_text(base.format(lote="3", linhas="Assunto:"), encoding="utf-8")
    esperando = observa.Fontes(notas).bilhetes_da_fila(None)["esperando"]
    assert [(e["lote"], e["assunto"]) for e in esperando] == [("2", "o certo"), ("3", None)]


@precisa_node
def test_a_pagina_mostra_a_linha_so_com_fila_e_escapa_o_texto(notas):
    pasta = _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    d = _ao_vivo(notas, _h("18:03:00"))
    tela = _js("telaVivo(d,{})", d=d)
    assert "filalinha" not in tela and "Fila:" not in tela
    (pasta / "fila.json").write_text(json.dumps({"posicao": 2, "total": 3}), encoding="utf-8")
    _na_fila(notas, "2-lote-3.md", "3", HTML_MAU)
    tela = _js("telaVivo(d,{})", d=_ao_vivo(notas, _h("18:03:00")))
    linha = tela[tela.index('class="filalinha"'):]
    assert 'data-fila="em-curso"' in linha and "Fila: Sprint 2 de 3 · próxima: Sprint 3, &lt;img" in linha
    assert "<img" not in tela and "<script" not in tela
    assert tela.index("filalinha") < tela.index('class="itens"')  # no cartão do lote, logo abaixo do título
    parada = _js("vLinhaFila(f)", f={"texto": HTML_MAU, "parada": True})
    assert 'class="filalinha amb"' in parada and 'data-fila="parada"' in parada and "<img" not in parada
    assert _js("vLinhaFila(f)", f=None) == "" and _js("vLinhaFila(f)", f={"texto": ""}) == ""


def test_botao_parar_no_intervalo_da_fila_vale_para_a_fila(servidor, notas, com_log):
    """O lote terminou e o executor segue vivo, decidindo a fila: o botão aparece e o pedido fica para a fila."""
    pasta = _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:20:00"), "pid": os.getpid()}, LOTE)
    ob = observa.Observa(notas, b"", agora=lambda: datetime.fromisoformat(_h("18:20:30")))
    assert ob.ao_vivo("127.0.0.1")["pode_parar"] is False  # sem fila, como antes
    _na_fila(notas, "1-lote-2.md", "2", "o segundo")
    d = ob.ao_vivo("127.0.0.1")
    assert d["fila"]["situacao"] == "decidindo" and d["pode_parar"] is True and ob.ao_vivo("192.168.0.20")["pode_parar"] is False
    status, _, corpo = _post(servidor, _pedido(modo="agora"), _cab(servidor))
    r = json.loads(corpo)
    assert status == 200 and r["id"] == ID and "a fila está decidindo" in r["fila"] and (pasta / "parar").is_file()


def test_botao_parar_de_execucao_encerrada_sem_fila_segue_recusado(servidor, notas, com_log):
    pasta = _execucao(notas, {"estado": "terminado", "inicio": _h("18:00:00"), "fim": _h("18:20:00"), "pid": 2**31 - 7}, LOTE)
    _na_fila(notas, "1-lote-2.md", "2", "o segundo")  # bilhete esperando, mas o executor já saiu: não é o intervalo
    status, _, corpo = _post(servidor, _pedido(modo="agora"), _cab(servidor))
    assert status == 409 and "não está rodando" in json.loads(corpo)["erro"] and not (pasta / "parar").exists()


# ── As duas palavras: Sprint no lugar de Lote ─────────────────────────────────────────


def test_ao_vivo_com_a_sprint_no_bilhete_e_no_andamento(notas):
    """O bilhete do chat com "Fase: 7 · Sprint: 1" e o andamento com "## Itens da Sprint atual (Fase 7 · Sprint 1)":
    os itens contam e o bloco "Onde estamos" mostra o item em curso, como com Lote. Antes: sem lote e sem itens."""
    (notas / "andamento.md").write_text(ANDAMENTO.replace("## Itens do lote atual (Fase 7 · Lote 1)",
                                                          "## Itens da Sprint atual (Fase 7 · Sprint 1)"), encoding="utf-8")  # fmt: skip
    (notas / "ponte.md").write_text("# ponte\n\n" + IDA.format(lote=1, card="TASK-5").replace("Lote: 1", "Sprint: 1"), encoding="utf-8")
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    d = _onde(notas, _h("18:05:07"))
    assert d["itens_titulo"] == "Fase 7 · Lote 1"
    assert [i["estado"] for i in d["itens"]] == ["feito", "em curso", "pendente"]
    w = d["onde"]
    assert w["lote"] == {"etapa": "Fase 7", "lote": "1"} and [c["id"] for c in w["cards"]] == ["TASK-5"]
    assert w["etapas"][3]["texto"] == "tarefa 2 de 3 · 5 min" and w["etapas"][3]["item"] == "2. Agente em cada evento"


def test_bilhete_da_fila_com_sprint_mostra_o_numero(notas):
    _execucao(notas, {"estado": "rodando", "inicio": _h("18:00:00")}, LOTE)
    (notas / "fila").mkdir()
    (notas / "fila" / "1-lote-2.md").write_text(BILHETE_FILA.format(lote="2", assunto="o segundo").replace("Lote: 2", "Sprint: 2"),
                                                encoding="utf-8")  # fmt: skip
    assert "Sprint: 2" in (notas / "fila" / "1-lote-2.md").read_text(encoding="utf-8")
    esperando = observa.Fontes(notas).bilhetes_da_fila(None)["esperando"]
    assert [(e["etapa"], e["lote"], e["assunto"]) for e in esperando] == [("Fase 7", "2", "o segundo")]
    assert _ao_vivo(notas, _h("18:03:00"))["fila"]["texto"] == "Fila: Sprint 1 de 2 · próxima: Sprint 2, o segundo"
