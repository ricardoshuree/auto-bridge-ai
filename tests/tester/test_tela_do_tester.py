"""A faixa do tester na aba Ao vivo (ao_vivo.bloco_do_tester, pela rota de verdade do observa, e a página
no node): as oito situações do desenho, o nome do desenvolvedor, o escape de todo texto vindo de arquivo e a
regra de ouro: situação sem veredicto nunca parece "passou"."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))

import ao_vivo  # noqa: E402
import observa  # noqa: E402

ID = "20270105-140000-000001"
NODE = shutil.which("node")
precisa_node = pytest.mark.skipif(NODE is None, reason="node não encontrado")
HTML_MAU = '<img src=x onerror="alert(1)"><script>alert(2)</script>'


def _h(hms: str) -> str:
    return f"2027-01-05T{hms}-03:00"


def _parte(i, estado, passaram=None, falharam=None, falhos=()):
    return {"indice": i, "comando": f"pytest parte{i}", "estado": estado, "passaram": passaram, "falharam": falharam,
            "testes_falhos": list(falhos), "saida": f"C:/x/parte{i}.txt"}  # fmt: skip


def _commit(partes, veredicto=None, inicio="14:28:00", fim=None, commit="a1b2c3d4e5"):
    return {"commit": commit, "curto": commit[:7], "item": "3/5", "inicio": _h(inicio), "fim": _h(fim) if fim else None,
            "veredicto": veredicto, "partes": partes}  # fmt: skip


SITUACOES = {
    "testando": ({"situacao": "testando", "commits": [_commit([_parte(1, "passou", 200), _parte(2, "passou", 212), _parte(3, "rodando"), _parte(4, "na_fila")])]}, {}),
    "passou": ({"situacao": "passou", "commits": [_commit([_parte(i, "passou", 100) for i in range(1, 5)], "passou", fim="14:31:00")]}, {}),
    "falhou": ({"situacao": "testando", "commits": [_commit([_parte(1, "falhou", 90, 1, ["tests/t.py::test_total_do_mes"]), _parte(2, "passou", 100), _parte(3, "rodando"), _parte(4, "na_fila")])]}, {}),
    "final": ({"situacao": "testando", "commits": [_commit([_parte(1, "passou", 50), _parte(2, "rodando"), _parte(3, "na_fila"), _parte(4, "na_fila")], commit="f9e8d7c6b5")]},
              {"tester_fechando": _h("14:29:00")}),
    "fila": ({"situacao": "esperando_commit", "commits": []}, {}),
    "sem": ({"situacao": "sem_testes", "commits": [], "motivo": "este projeto não tem comando de testes"}, {}),
    "preparo": ({"situacao": "preparo_falhou", "commits": [], "texto": "o comando de preparo falhou às 14:20; o desenvolvedor roda os testes neste lote",
                 "motivo": "npm ci: o pacote exemplo não foi encontrado"}, {}),
    "desligado": (None, {}),
}


@pytest.fixture()
def notas(tmp_path):
    pasta = tmp_path / "ab" / "bridge-notes"
    (pasta / "placares").mkdir(parents=True)
    (pasta / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (pasta / "andamento.md").write_text("# Andamento\n\n## Itens do lote atual (Fase 2 · Lote 4)\n\n- [ ] 1/5 · Um\n", encoding="utf-8")
    return pasta


def _dados(notas: Path, tester_json, estado_extra: dict, ligado: bool = True, estado: str = "rodando", eventos=None) -> dict:
    pasta = notas / "execucoes" / ID
    pasta.mkdir(parents=True, exist_ok=True)
    est = {"id": ID, "etapa": "Fase 2", "lote": "4", "pid": 4242, "estado": estado, "inicio": _h("14:00:00"),
           "tester": {"ligado": ligado, "partes": 4, "partes_juntas": 2}, **estado_extra}  # fmt: skip
    if estado != "rodando":
        est["fim"] = _h("14:40:00")
    (pasta / "estado.json").write_text(json.dumps(est), encoding="utf-8")
    evs = eventos or [{"hora": _h("14:00:03"), "tipo": "inicio", "texto": "s", "modelo": "m"}]
    (pasta / "eventos.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in evs), encoding="utf-8")
    if tester_json is not None:
        (pasta / "tester.json").write_text(json.dumps(tester_json, ensure_ascii=False), encoding="utf-8")
    agora = datetime.fromisoformat(_h("14:32:10"))
    return observa.Observa(notas, b"", vivo=lambda pid: True, agora=lambda: agora).ao_vivo()


def _trecho_puro() -> str:
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    return re.search(r"// ao-vivo:puro:inicio.*?\n(.*)// ao-vivo:puro:fim", pagina, flags=re.S).group(1)


def _js(expr: str, **dados) -> str:
    defs = "".join(f"const {k}={json.dumps(v, ensure_ascii=False)};\n" for k, v in dados.items())
    r = subprocess.run([NODE], input=_trecho_puro() + defs + f"process.stdout.write(String({expr}));",
                       capture_output=True, text=True, encoding="utf-8", timeout=30)  # fmt: skip
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_o_agente_principal_se_chama_desenvolvedor(notas):
    d = _dados(notas, None, {}, ligado=False)
    a = d["agentes"][0]
    assert (a["nome"], a["papel"]) == ("Desenvolvedor", "Claude Code · agente principal")
    assert d["tester"] is None  # desligado: a faixa não aparece


@pytest.mark.parametrize("nome", list(SITUACOES))
def test_as_oito_situacoes_pela_rota(notas, nome):
    tj, extra = SITUACOES[nome]
    d = _dados(notas, tj, extra, ligado=nome != "desligado")
    b = d["tester"]
    if nome == "desligado":
        assert b is None
        return
    esperado = {"testando": ("Testando", "run"), "passou": ("Passou", "ok"), "falhou": ("Falhou", "laranja"),
                "final": ("Testando o último commit", "run"), "fila": ("Esperando um commit", "none"),
                "sem": ("Sem testes", "warn"), "preparo": ("Não consegui preparar a cópia", "err")}[nome]  # fmt: skip
    assert (b["situacao"], b["titulo"], b["cor"]) == (nome, *esperado)
    if nome != "passou":
        assert "0 falhas" not in b["resumo"] and b["titulo"] != "Passou"
    if nome in ("sem",):
        assert "não quer dizer que passou" in b["resumo"]
    if nome == "testando":
        assert b["linha"] == ["Testando o commit ", "a1b2c3d", ", da tarefa 3/5"] and b["progresso"] == "2 de 4 partes · 4 min 10 s"
        assert b["barras"] == {"n": 4, "o": 2, "r": 1, "f": 0} and b["resumo"] == "412 testes passaram até agora"
    if nome == "passou":
        assert b["resumo"] == "400 testes passaram, 0 falhas" and b["progresso"] == "4 de 4 partes · 3 min 00 s"
    if nome == "falhou":
        assert b["falhos"] == ["tests/t.py::test_total_do_mes"] and "1 falhou" in b["resumo"]
        assert "o aviso ao desenvolvedor sai na próxima ferramenta dele" in b["resumo"]
    if nome == "final":
        assert b["linha"][1] == "f9e8d7c" and "a Sprint só fecha com este commit" in b["linha"][0]
    if nome == "preparo":
        assert "npm ci" in b["erro"] and b["resumo"] == "nada foi testado por aqui"


def test_falhou_diz_a_hora_do_aviso(notas):
    tj, _ = SITUACOES["falhou"]
    evs = [{"hora": _h("14:00:03"), "tipo": "inicio", "texto": "s"},
           {"hora": _h("14:32:00"), "tipo": "recado_tester", "texto": "x", "commit": "a1b2c3d4e5", "parte": 1}]  # fmt: skip
    assert "o desenvolvedor foi avisado às 14:32" in _dados(notas, tj, {}, eventos=evs)["tester"]["resumo"]


def test_encerrado_sem_veredicto_e_execucao_terminada(notas):
    tj = {"situacao": "encerrado", "motivo": "não testado: o tester foi encerrado (Parar)", "commits": [
        _commit([_parte(1, "interrompida"), _parte(2, "interrompida")])]}
    b = _dados(notas, tj, {}, estado="parado")["tester"]
    assert b["situacao"] == "encerrado" and "não quer dizer que passou" in b["resumo"] and "Parar" in b["linha"][0]


def test_tester_json_ilegivel_diz(notas):
    pasta = notas / "execucoes" / ID
    d = _dados(notas, None, {})
    assert d["tester"]["situacao"] == "fila"  # ligado e rodando, antes do tester gravar
    (pasta / "tester.json").write_text("{meio", encoding="utf-8")
    b = _dados(notas, None, {})["tester"]
    assert b["situacao"] == "erro" and "ilegível" in b["linha"][0]


@precisa_node
@pytest.mark.parametrize("nome", list(SITUACOES))
def test_a_pagina_mostra_os_blocos_desenvolvedor_e_tester(notas, nome):
    tj, extra = SITUACOES[nome]
    d = _dados(notas, tj, extra, ligado=nome != "desligado")
    tela = _js("telaVivo(d,{})", d=d)
    assert '<section class="card bl vivo" data-bloco="dev"' in tela and "<b>Desenvolvedor</b><span>Claude Code · agente principal" in tela
    if nome == "desligado":  # só o bloco Desenvolvedor
        assert 'class="tst"' not in tela and 'data-bloco="tes"' not in tela
        return
    tes = tela[tela.index('data-bloco="tes"'):]
    assert tela.index('data-bloco="dev"') < tela.index('data-bloco="tes"')  # a posição original: Desenvolvedor, depois Tester
    assert f'data-tst="{nome}"' in tes and "<b>Tester</b><span>programa, não gasta modelo" in tes
    assert 'class="tst"' not in tela[:tela.index('data-bloco="tes"')]  # nada do tester no bloco Desenvolvedor
    if nome in ("sem", "fila", "preparo", "erro", "nao_rodou", "encerrado"):  # sem veredicto: nunca parece "passou"
        assert "passou" not in tes.split("Passo a passo")[0].replace("isto não quer dizer que passou", "")
    if nome == "testando":
        assert '<i class="o"></i><i class="o"></i><i class="r"></i><i></i>' in tela and "<b>a1b2c3d</b>" in tela


@precisa_node
def test_a_faixa_escapa_todo_texto_vindo_do_arquivo(notas):
    tj = {"situacao": "preparo_falhou", "texto": HTML_MAU, "motivo": HTML_MAU, "commits": []}
    tela = _js("telaVivo(d,{})", d=_dados(notas, tj, {}))
    assert "<img" not in tela and "<script" not in tela and tela.count("&lt;img") >= 2
    tj = {"situacao": "testando", "commits": [{**_commit([_parte(1, "falhou", 1, 1, [HTML_MAU])]), "curto": HTML_MAU, "item": HTML_MAU}]}
    tela = _js("telaVivo(d,{})", d=_dados(notas, tj, {}))
    assert "<img" not in tela and "<script" not in tela
    mau = _js("vTester(b)", b={"situacao": HTML_MAU, "cor": "x;background:red", "titulo": HTML_MAU, "barras": {"n": "9; x", "o": -3}})
    assert "<img" not in mau and "red" not in mau and "--tc:var(--none)" in mau


@precisa_node
def test_bloco_tester_html_no_nome_do_commit_nao_executa_e_muitas_partes_resumem(notas):
    """Commit, item, comando e motivo vêm do tester.json: tudo pelo escape, também nas partes e no passo a passo."""
    partes = [{**_parte(i, "passou", 10), "comando": HTML_MAU} for i in range(1, 21)]
    partes[3] = _parte(4, "rodando")
    partes[7] = _parte(8, "falhou", 5, 1, [HTML_MAU])
    partes[12] = _parte(13, "na_fila")
    velho = {**_commit([_parte(1, "passou", 3)], "passou", fim="14:20:00", commit="<b>velho</b>x"), "item": HTML_MAU}
    novo = {**_commit(partes, commit="<img src=x>"), "item": HTML_MAU}
    tj = {"situacao": "testando", "commits": [velho, {**novo, "veredicto": None, "motivo": HTML_MAU, "commit": "zz", "curto": "zz"}, novo]}
    d = _dados(notas, tj, {})
    assert [p["nome"] for p in d["tester"]["partes"][:2]] == ["parte 1", "parte 2"] and len(d["tester"]["passos"]) == 3
    tela = _js("telaVivo(d,{})", d=d)
    assert "<img" not in tela and "<script" not in tela and "<b>velho" not in tela, tela
    tes = tela[tela.index('data-bloco="tes"'):]
    # 20 partes: as em curso e as que falharam aparecem; o resto em números; a lista inteira num clique
    assert tes.count('<div class="raia"') == 2 + 20 and '<b class="r" style="left:0;width:100%">' in tes and "%</" not in tes
    assert "E mais: 17 passou · 1 na fila" in tes and '<details class="tlista" data-k="tst|partes"><summary>Ver as 20 partes</summary>' in tes
    aberto = _js("telaVivo(d,{abertos:new Set(['tst|partes'])})", d=d)
    assert '<details class="tlista" data-k="tst|partes" open>' in aberto


# ── o tester mais econômico: só textos e estados novos, nas cores de sempre ─────────────


def _rapida(c: dict, tipo: str = "rapidas", **extra) -> dict:
    return {**c, "tipo": tipo, **extra}


def test_no_fim_as_partes_rapidas_passando_nunca_parecem_passou(notas):
    t = {"situacao": "rapidas_passou", "suite_completa": "no_fim",
         "commits": [_rapida(_commit([_parte(1, "passou", 54), _parte(2, "passou", 98)], None, fim="14:29:00"), resultado="passou")]}
    b = _dados(notas, t, {})["tester"]
    assert b["situacao"] == "rapidas" and b["cor"] == "run" and b["titulo"] == "As partes rápidas passaram"
    assert "152 testes passaram nas partes rápidas" in b["resumo"] and "ainda não é o \"passou\"" in b["resumo"]
    assert b["cor"] != ao_vivo.COR_TESTER["passou"]


def test_no_fim_testando_diz_se_sao_as_rapidas_ou_a_suite_inteira(notas):
    t = {"situacao": "testando", "suite_completa": "no_fim", "commits": [_rapida(_commit([_parte(1, "rodando")]))]}
    assert _dados(notas, t, {})["tester"]["linha"][0] == "Testando as partes rápidas do commit "
    t["commits"] = [_rapida(_commit([_parte(1, "rodando"), _parte(2, "segunda_vez")]), tipo="suite")]
    b = _dados(notas, t, {})["tester"]
    assert b["linha"][0] == "Testando a suíte inteira do commit " and "rodam mais uma vez, sozinhas, no fim" in b["resumo"]
    assert [p["estado"] for p in b["partes"]] == ["rodando", "segunda_vez"]
    t["commits"] = [_rapida(_commit([_parte(1, "passou", 10)]), tipo="suite")]
    b = _dados(notas, t, {"tester_fechando": _h("14:29:00")})["tester"]
    assert b["situacao"] == "final" and "suíte inteira deste commit" in b["linha"][0]


def test_de_fabrica_o_texto_de_testando_e_o_de_sempre(notas):
    b = _dados(notas, SITUACOES["testando"][0], {})["tester"]
    assert b["linha"][0] == "Testando o commit "


def test_no_fim_sem_partes_rapidas_o_commit_fica_nao_testado(notas):
    t = {"situacao": "nao_testado", "suite_completa": "no_fim",
         "commits": [_rapida(_commit([], None, fim="14:29:00"), resultado="nao_testado", motivo="não testado: sem partes rápidas")]}
    b = _dados(notas, t, {})["tester"]
    assert b["situacao"] == "nao_testado" and b["cor"] == "warn" and b["titulo"] == "Não testado"
    assert ao_vivo.NAO_TESTADO in b["resumo"] and b["barras"] is None


def test_resultado_aproveitado_diz_de_onde_veio_e_que_nada_rodou(notas):
    partes = [dict(_parte(i, "passou", 100), aproveitada=True) for i in (1, 2)]
    c = _rapida(_commit(partes, "passou", fim="14:29:00"), tipo="suite",
                aproveitado={"commit": "f" * 40, "curto": "fffffff", "execucao": "20270104-100000-000001", "hora": _h("10:15:00")})
    b = _dados(notas, {"situacao": "passou", "suite_completa": "no_fim", "commits": [c]}, {})["tester"]
    assert b["titulo"] == "Passou (resultado aproveitado)" and "fffffff" in b["resumo"] and "nada rodou de novo" in b["resumo"]
    assert "20270104-100000-000001" in b["resumo"] and "10:15" in b["resumo"]
    assert "aproveitado do commit fffffff" in b["passos"][0]["texto"]


def test_segunda_vez_e_falha_por_tempo_ditas_assim(notas):
    ok2 = dict(_parte(1, "passou", 100), segunda_vez=True, tentativa=2)
    t = {"situacao": "passou", "suite_completa": "no_fim", "commits": [_rapida(_commit([ok2, _parte(2, "passou", 5)], "passou", fim="14:30:00"), tipo="suite")]}
    assert "1 parte(s) passaram na segunda vez, sozinhas, por tempo" in _dados(notas, t, {})["tester"]["resumo"]
    tempo2 = dict(_parte(1, "tempo"), tentativa=2)
    t = {"situacao": "falhou", "suite_completa": "no_fim", "commits": [_rapida(_commit([tempo2], "falhou", fim="14:30:00"), tipo="suite")]}
    assert "falha por tempo, não um teste falhando" in _dados(notas, t, {})["tester"]["resumo"]


@precisa_node
def test_a_pagina_conhece_o_estado_da_segunda_vez():
    assert _js('V_PEST.segunda_vez[2]') == "espera a segunda vez"
