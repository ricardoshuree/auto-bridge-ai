"""A previsão de cada tarefa e o histórico das Sprints (tools-bridge\\observa\\previsao.py e observa.historico).

Por risco: a duração de cada tarefa pela hora do commit (a primeira desde o começo da Sprint; a tarefa com vários
commits conta até o último); a Sprint que parou no meio ou foi continuada fica fora; menos de 8 tarefas numa posição
não dá previsão, e o motivo vai junto; as frases da aba Ao vivo (pronta, rodando, passou da mediana, passou da faixa,
ainda não começou, Sprint parada); o histórico com o que o clique mostra e "não registrado" no que falta; Métricas
antigas sem os blocos novos; o cálculo guardado até a fonte mudar."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))

import observa  # noqa: E402
import previsao  # noqa: E402

FUSO = "-03:00"


def _h(hhmm: str, dia: str = "2026-12-20") -> str:
    return f"{dia}T{hhmm}:00{FUSO}"


def _commits(dia: str, horas: list[tuple[str, int, int]]) -> list[dict]:
    return [{"mensagem": f"Fase 6 · Sprint 1 · item {k}/{m}: x", "hora": _h(h, dia)} for h, k, m in horas]


# ── As contas ────────────────────────────────────────────────────────────────


def test_percentil_e_a_metade_central():
    assert previsao.percentil([], 0.5) is None
    assert previsao.percentil([10, 20, 30, 40], 0.25) == 17.5  # a mesma conta do desenho aprovado
    f = previsao.faixa_central([40, 10, 30, 20])
    assert (f["p25"], f["mediana"], f["p75"], f["n"]) == (17.5, 25, 32.5, 4)
    assert previsao.faixa_central([5]) is None and previsao.faixa_central([None, True, 3]) is None


def test_posicao_da_tarefa():
    assert [previsao.posicao(k, 5) for k in (1, 2, 4, 5)] == ["primeira", "meio", "meio", "ultima"]
    assert previsao.posicao(1, 1) == "primeira" and previsao.posicao(2, 2) == "ultima"


def test_duracao_de_cada_tarefa_pela_hora_do_commit():
    commits = _commits("2026-12-20", [("10:05", 1, 3), ("10:09", 1, 3), ("10:30", 2, 3), ("11:00", 3, 3)])
    commits.append({"mensagem": "Fase 6 · Sprint 1 · o bilhete de volta", "hora": _h("11:05")})
    assert previsao.duracoes_da_sprint(_h("10:00"), commits) == [(1, 3, 540.0), (2, 3, 1260.0), (3, 3, 1800.0)]
    # parou no meio: a tarefa 3 sem commit → a Sprint não entra
    assert previsao.duracoes_da_sprint(_h("10:00"), commits[:3]) == []
    # hora ilegível ou sem começo → não entra
    assert previsao.duracoes_da_sprint(None, commits) == []


def test_menos_de_8_tarefas_numa_posicao_nao_da_previsao():
    sprints = [{"inicio": _h("10:00", f"2026-12-{d:02d}"),
                "commits": _commits(f"2026-12-{d:02d}", [("10:10", 1, 3), ("10:40", 2, 3), ("11:00", 3, 3)])}
               for d in range(1, 8)]  # fmt: skip
    p = previsao.previsao_por_posicao(sprints)
    assert p["primeira"] == {"n": 7, "motivo": "só 7 tarefas medidas nesta posição (a primeira tarefa); a previsão pede 8"}
    sprints.append({"inicio": _h("10:00", "2026-12-09"),
                    "commits": _commits("2026-12-09", [("10:20", 1, 3), ("10:30", 2, 3), ("12:00", 3, 3)])})  # fmt: skip
    p = previsao.previsao_por_posicao(sprints)
    assert p["primeira"]["n"] == 8 and p["primeira"]["mediana_s"] == 600 and p["primeira"]["p90_s"] == 780
    assert p["meio"]["mediana_s"] == 1800 and p["ultima"]["p10_s"] == 1200


# ── As frases da aba Ao vivo ─────────────────────────────────────────────────

PV = {"primeira": {"n": 9, "mediana_s": 600, "p10_s": 180, "p90_s": 1620},
      "meio": {"n": 20, "mediana_s": 660, "p10_s": 180, "p90_s": 1620},
      "ultima": {"n": 3, "motivo": "só 3 tarefas medidas nesta posição (a última tarefa); a previsão pede 8"}}  # fmt: skip


def _itens(feitos: int, total: int = 4) -> list[dict]:
    its = []
    for k in range(1, total + 1):
        feito = k <= feitos
        its.append({"n": k, "total": total, "feito": feito, "hora": None,
                    "estado": "feito" if feito else ("em curso" if k == feitos + 1 else "pendente")})  # fmt: skip
    return its


def test_pronta_rodando_e_ainda_nao_comecou():
    its = _itens(1)
    commits = [{"texto": "abc Fase 6 · Sprint 1 · item 1/4: x", "hora": _h("14:18")}]
    agora = datetime.fromisoformat(_h("14:24"))
    previsao.previsoes_dos_itens(its, PV, commits, _h("14:10"), agora, True)
    assert its[0]["est"] == {"texto": "✓ 14:18 · levou 8 min", "atrasada": False}
    assert its[1]["est"] == {"texto": "há 6 min · deve acabar perto de 14:29 (até 14:45)", "atrasada": False}
    assert its[2]["est"]["texto"] == "costuma levar 11 min (3 a 27)"
    assert its[3]["est"]["texto"].startswith("sem previsão: só 3 tarefas medidas")  # a tela diz por quê


def test_passou_da_mediana_mostra_so_ate_e_passou_da_faixa_fica_ambar():
    commits = [{"texto": "Fase 6 · Sprint 1 · item 1/4: x", "hora": _h("14:18")}]
    its = _itens(1)
    previsao.previsoes_dos_itens(its, PV, commits, _h("14:10"), datetime.fromisoformat(_h("14:35")), True)
    assert its[1]["est"] == {"texto": "há 17 min · deve acabar até 14:45", "atrasada": False}  # nunca uma hora que já passou
    its = _itens(1)
    previsao.previsoes_dos_itens(its, PV, commits, _h("14:10"), datetime.fromisoformat(_h("14:52")), True)
    assert its[1]["est"] == {"texto": "há 34 min · passou do esperado (27 min)", "atrasada": True}


def test_sprint_parada_esperando_ou_terminada_nao_tem_previsao():
    its = _itens(1)
    commits = [{"texto": "Fase 6 · Sprint 1 · item 1/4: x", "hora": _h("14:18")}]
    previsao.previsoes_dos_itens(its, PV, commits, _h("14:10"), datetime.fromisoformat(_h("14:30")), False)
    assert its[0]["est"]["texto"] == "✓ 14:18 · levou 8 min"
    assert [i["est"] for i in its[1:]] == [None, None, None]


def test_pronta_sem_commit_usa_a_hora_do_andamento():
    its = _itens(1)
    its[0]["hora"] = "14:20"
    previsao.previsoes_dos_itens(its, None, [], _h("14:10"), datetime.fromisoformat(_h("14:30")), True)
    assert its[0]["est"]["texto"] == "✓ 14:20"
    assert its[1]["est"]["texto"] == "há 20 min · sem previsão"  # sem histórico


# ── O histórico das Sprints (observa) ────────────────────────────────────────

BILHETES = """# ponte

🟪 BILHETE · Claude do chat → Claude Code
Fase: 6 · Lote: 1
Card: TASK-9

Assunto: a primeira Sprint <b>de exemplo</b>.

ITENS

1. Pendentes · requisito: X · card: TASK-9
   - Tamanho: pequena.
2. A tela · requisito: Y

FIM DO BILHETE

---

🟪 BILHETE · Claude Code → Claude do chat
Fase: 6 · Lote: 1

STATUS POR ITEM
| Item | Status |
|---|---|
| 1/2 | DONE |
| 2/2 | DONE_WITH_CONCERNS |

FIM DO BILHETE

---
"""


@pytest.fixture()
def notas(tmp_path):
    pasta = tmp_path / "ab" / "bridge-notes"
    for sub in ("placares", "revisoes", "execucoes"):
        (pasta / sub).mkdir(parents=True)
    (pasta / "ponte.md").write_text(BILHETES, encoding="utf-8")
    (pasta / "andamento.md").write_text("# Andamento\n", encoding="utf-8")
    return pasta


def _placar(notas: Path, id_: str, lote: str, ini: str, fim: str, itens: list | None = None, estado: str = "terminado",
            **extra) -> None:  # fmt: skip
    p = {"execucao": {"id": id_, "etapa": "Fase 6", "lote": lote, "inicio": ini, "fim": fim, "estado": estado},
         "lote": {"custo_usd_equivalente": 2.5}, **extra}  # fmt: skip
    if itens is not None:
        p["itens"] = itens
    (notas / "placares" / f"{id_}.json").write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")


def test_historico_com_o_que_o_clique_mostra_e_o_que_falta(notas):
    itens = [{"hash": "aaa1111", "item": 1, "mensagem": "Fase 6 · Lote 1 · item 1/2: x", "hora": _h("10:05")},
             {"hash": "bbb2222", "item": 2, "mensagem": "Fase 6 · Lote 1 · item 2/2: y", "hora": _h("10:40")}]  # fmt: skip
    _placar(notas, "20261220-100000-aaaaaa", "1", _h("10:00"), _h("10:50"), itens,
            velocidade={"medido": True, "razao": 1.02})  # fmt: skip
    (notas / "revisoes" / "20261220-100000-aaaaaa.json").write_text(json.dumps(
        {"etapa": "Fase 6", "lote": "1", "hora": _h("11:00"), "correcoes_obrigatorias": 1, "sugestoes": 2,
         "nota": "Uma correção."}), encoding="utf-8")  # fmt: skip
    # uma Sprint de antes, sem bilhete, sem itens, sem velocidade e sem revisão: nada quebra nem vira zero
    _placar(notas, "20261219-100000-aaaaaa", "9", _h("10:00", "2026-12-19"), _h("11:00", "2026-12-19"))
    # uma Sprint que parou e uma continuada (duas execuções): fora da faixa, com o motivo
    _placar(notas, "20261218-100000-aaaaaa", "7", _h("10:00", "2026-12-18"), None, estado="erro")
    _placar(notas, "20261217-100000-aaaaaa", "8", _h("10:00", "2026-12-17"), _h("10:30", "2026-12-17"))
    _placar(notas, "20261217-120000-aaaaaa", "8", _h("12:00", "2026-12-17"), _h("12:30", "2026-12-17"))
    h = observa.Observa(notas, b"").historico()
    assert [s["lote"] for s in h["sprints"]] == ["9", "1"]
    assert {f["nome"]: f["motivo"] for f in h["fora"]} == {"Fase 6 · Sprint 7": "parou no meio (erro)",
                                                          "Fase 6 · Sprint 8": "continuada (mais de uma execução)"}  # fmt: skip
    s = h["sprints"][1]
    assert s["nome"] == "Fase 6 · Sprint 1" and s["duracao_s"] == 3000 and s["custo_usd"] == 2.5 and s["velocidade"] == 1.02
    assert s["cards"] == ["TASK-9"] and s["assunto"] == "a primeira Sprint <b>de exemplo</b>."  # a página escapa
    assert s["tarefas"] == [{"n": 1, "titulo": "Pendentes", "status": "DONE"},
                            {"n": 2, "titulo": "A tela", "status": "DONE_WITH_CONCERNS"}]  # fmt: skip
    assert s["correcoes"] == 1 and s["nota"] == "Uma correção."
    velha = h["sprints"][0]
    assert velha["tarefas"] == [] and velha["assunto"] is None and velha["correcoes"] is None and velha["nota"] is None
    assert velha["velocidade"] is None and velha["custo_usd"] == 2.5
    assert h["faixa_duracao"]["n"] == 2 and h["faixa_custo"]["mediana"] == 2.5
    assert h["velocidade_desde"] == "Fase 6 · Sprint 1"


def _git(raiz: Path, *args: str, data: str | None = None) -> None:
    import os

    amb = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}  # fmt: skip
    if data:
        amb["GIT_AUTHOR_DATE"] = amb["GIT_COMMITTER_DATE"] = data
    subprocess.run(["git", *args], cwd=raiz, env=amb, capture_output=True, check=True)


def test_metricas_de_antes_da_hora_pegam_a_hora_do_commit_no_git(notas):
    raiz = notas.parent
    _git(raiz, "init", "-q")
    hashes = []
    for k, h in ((1, "10:05"), (2, "10:40")):
        (raiz / "a.txt").write_text(str(k), encoding="utf-8")
        _git(raiz, "add", "a.txt")
        _git(raiz, "commit", "-q", "-m", f"Fase 6 · Lote 1 · item {k}/2: x", data=_h(h, "2026-12-01"))
        hashes.append(subprocess.run(["git", "rev-parse", "--short=7", "HEAD"], cwd=raiz, capture_output=True,
                                     text=True, check=True).stdout.strip())  # fmt: skip
    itens = [{"hash": hashes[0], "item": 1, "mensagem": "Fase 6 · Lote 1 · item 1/2: x"},
             {"hash": hashes[1], "item": 2, "mensagem": "Fase 6 · Lote 1 · item 2/2: y"}]  # fmt: skip
    o = observa.Observa(notas, b"")
    for d in range(1, 9):  # 8 Sprints iguais, com as mesmas horas: dá previsão
        dia = f"2026-12-{d:02d}"
        its = itens if d == 1 else [{**i, "hora": _h(h, dia)} for i, h in zip(itens, ("10:05", "10:40"), strict=True)]
        _placar(notas, f"202612{d:02d}-100000-aaaaaa", str(d), _h("10:00", dia), _h("10:50", dia), its)
    h = o.historico()
    assert h["previsao"]["primeira"] == {"n": 8, "mediana_s": 300, "p10_s": 300, "p90_s": 300}
    assert h["previsao"]["ultima"]["mediana_s"] == 2100 and h["previsao"]["meio"]["n"] == 0


def test_o_historico_fica_guardado_ate_a_fonte_mudar(notas, monkeypatch):
    _placar(notas, "20261220-100000-aaaaaa", "1", _h("10:00"), _h("10:50"), [])
    o = observa.Observa(notas, b"")
    contas = []
    original = observa.historico_das_sprints
    monkeypatch.setattr(observa, "historico_das_sprints", lambda *a, **k: contas.append(1) or original(*a, **k))
    primeiro = o.historico()
    assert o.historico() is primeiro and o.rota("/api/ciclo")[0].startswith("application/json")
    assert len(contas) == 1  # a aba Ciclo e a Ao vivo usam o guardado
    _placar(notas, "20261221-100000-aaaaaa", "2", _h("10:00", "2026-12-21"), _h("10:20", "2026-12-21"), [])
    assert len(o.historico()["sprints"]) == 2 and len(contas) == 2  # Métricas novas: refeito
    rev = notas / "revisoes" / "20261221-100000-aaaaaa.json"
    rev.write_text('{"correcoes_obrigatorias": 0, "nota": "ok"}', encoding="utf-8")
    assert o.historico()["sprints"][1]["nota"] == "ok" and len(contas) == 3  # revisão nova: refeito


def test_a_aba_ao_vivo_recebe_a_previsao_e_a_faixa_do_historico(notas):
    ini = datetime.fromisoformat(_h("10:00", "2026-12-30"))
    pasta = notas / "execucoes" / "20261230-100000-aaaaaa"
    pasta.mkdir()
    (pasta / "estado.json").write_text(json.dumps({"id": pasta.name, "etapa": "Fase 6", "lote": "30", "estado": "rodando",
                                                   "inicio": ini.isoformat(), "pid": 1}), encoding="utf-8")  # fmt: skip
    (pasta / "eventos.jsonl").write_text("", encoding="utf-8")
    (notas / "andamento.md").write_text("# A\n\n## Itens da Sprint atual (Fase 6 · Sprint 30 · x)\n\n- [ ] 1/2 · Um\n- [ ] 2/2 · Dois\n",
                                        encoding="utf-8")  # fmt: skip
    for d in range(1, 4):
        dia = f"2026-12-{d:02d}"
        _placar(notas, f"202612{d:02d}-100000-aaaaaa", str(d), _h("10:00", dia), _h(f"1{d}:00", dia), [])
    agora = ini + timedelta(minutes=5)
    dados = observa.Observa(notas, b"", vivo=lambda *a: True, agora=lambda: agora).ao_vivo()
    assert dados["faixa"]["p25_s"] == 5400 and dados["faixa"]["p75_s"] == 9000 and dados["faixa"]["custo"]["mediana"] == 2.5
    assert dados["itens"][0]["est"]["texto"].startswith("há 5 min · sem previsão: só 0 tarefas medidas")
    assert dados["itens"][1]["est"]["texto"].startswith("sem previsão: só 0 tarefas medidas")


def test_a_sprint_que_terminou_nao_conta_na_propria_faixa(notas):
    (notas / "andamento.md").write_text("# A\n\n## Itens da Sprint atual (Fase 6 · Sprint 4 · x)\n\n- [x] 1/1 · Um\n", encoding="utf-8")
    for d in range(1, 4):  # 1 h, 2 h e 3 h
        dia = f"2026-12-{d:02d}"
        _placar(notas, f"202612{d:02d}-100000-aaaaaa", str(d), _h("10:00", dia), _h(f"1{d}:00", dia), [])
    # a Sprint mostrada na aba Ao vivo terminou com 9 h: no histórico (aba Ciclo), sim; na própria faixa, não
    _placar(notas, "20261204-100000-aaaaaa", "4", _h("10:00", "2026-12-04"), _h("19:00", "2026-12-04"), [])
    pasta = notas / "execucoes" / "20261204-100000-aaaaaa"
    pasta.mkdir()
    (pasta / "estado.json").write_text(json.dumps({"id": pasta.name, "etapa": "Fase 6", "lote": "4", "estado": "terminado",
                                                   "inicio": _h("10:00", "2026-12-04"), "fim": _h("19:00", "2026-12-04"),
                                                   "pid": 1}), encoding="utf-8")  # fmt: skip
    (pasta / "eventos.jsonl").write_text("", encoding="utf-8")
    agora = datetime.fromisoformat(_h("19:05", "2026-12-04"))
    o = observa.Observa(notas, b"", vivo=lambda *a: False, agora=lambda: agora)
    assert len(o.historico()["sprints"]) == 4 and o.historico()["faixa_duracao"]["p75_s"] > 9000
    dados = o.ao_vivo()
    assert dados["faixa"]["p25_s"] == 5400 and dados["faixa"]["p75_s"] == 9000 and dados["faixa"]["n"] == 3, dados["faixa"]
