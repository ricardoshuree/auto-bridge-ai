"""O bloco Revisor na aba Ao vivo (ao_vivo.bloco_do_revisor, pela rota de verdade do observa, e a página no
node): desligado sem bloco, esperando o lote, lendo, sem correção, com correção e não revisou; os eventos do
revisor só no bloco dele (nunca como subagente); o escape de todo texto do parecer; e a regra: "não revisou"
nunca parece "sem correção"."""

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
ACHADO = {"titulo": "soma errada", "arquivo": "calc.py", "linha": 3, "motivo": "subtrai em vez de somar"}
PARECER = {"resumo": "Feito como pedido, com um defeito.", "itens": [{"item": "1", "cumpriu": "sim", "motivo": "calc.py:1"}],
           "correcoes_obrigatorias": [], "sugestoes": [ACHADO], "nao_verificado": ["o Windows"]}  # fmt: skip


def _h(hms: str) -> str:
    return f"2027-01-05T{hms}-03:00"


@pytest.fixture()
def notas(tmp_path):
    pasta = tmp_path / "ab" / "bridge-notes"
    (pasta / "placares").mkdir(parents=True)
    (pasta / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (pasta / "andamento.md").write_text("# Andamento\n\n## Itens do lote atual (Fase 2 · Lote 4)\n\n- [x] 1/1 · Um · 14:20\n", encoding="utf-8")
    return pasta


EVENTOS_DEV = [{"hora": _h("14:00:03"), "tipo": "inicio", "texto": "s", "modelo": "m"},
               {"hora": _h("14:10:00"), "tipo": "texto", "texto": "Item 1 gravado."}]  # fmt: skip
EVENTOS_REV = [{"hora": _h("14:30:00"), "tipo": "revisor", "texto": "revisor começou", "agente": "revisor"},
               {"hora": _h("14:30:02"), "tipo": "inicio", "texto": "s2", "modelo": "modelo-do-revisor", "agente": "revisor"},
               {"hora": _h("14:30:05"), "tipo": "leitura", "texto": "C:/p/calc.py", "agente": "revisor"},
               {"hora": _h("14:30:09"), "tipo": "texto", "texto": "Comparo a mudança com o bilhete.", "agente": "revisor"}]  # fmt: skip


def _dados(notas: Path, revisor: dict | None, parecer=None, estado: str = "rodando", eventos=None, vivo: bool = True) -> dict:
    pasta = notas / "execucoes" / ID
    (pasta / "revisor").mkdir(parents=True, exist_ok=True)
    est = {"id": ID, "etapa": "Fase 2", "lote": "4", "pid": 4242, "estado": estado, "inicio": _h("14:00:00")}
    if revisor is not None:
        est["revisor"] = revisor
    if estado != "rodando":
        est["fim"] = _h("14:40:00")
    (pasta / "estado.json").write_text(json.dumps(est), encoding="utf-8")
    evs = EVENTOS_DEV + EVENTOS_REV if eventos is None else eventos
    (pasta / "eventos.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in evs), encoding="utf-8")
    arq = pasta / "revisor" / "parecer.json"
    if isinstance(parecer, str):
        arq.write_text(parecer, encoding="utf-8")
    elif parecer is not None:
        arq.write_text(json.dumps(parecer, ensure_ascii=False), encoding="utf-8")
    agora = datetime.fromisoformat(_h("14:32:10"))
    return observa.Observa(notas, b"", vivo=lambda pid: vivo, agora=lambda: agora).ao_vivo()


def _parecer(situacao: str, parecer=None, **extra) -> dict:
    return {"versao": 1, "inicio": _h("14:30:00"), "fim": None if situacao == "revisando" else _h("14:39:00"), "situacao": situacao,
            "motivo": None, "avisos": [], "parecer": parecer, "custo_usd": 0.42, "turnos": 7, "modelo": "modelo-do-revisor", **extra}  # fmt: skip


SITUACOES = {
    "desligado": ({"ligado": False}, None, "rodando"),
    "esperando": ({"ligado": True}, None, "rodando"),
    "lendo": ({"ligado": True, "situacao": "revisando", "inicio": _h("14:30:00")}, _parecer("revisando"), "rodando"),
    "sem_correcao": ({"ligado": True, "situacao": "sem_correcao"}, _parecer("sem_correcao", PARECER), "terminado"),
    "com_correcao": ({"ligado": True, "situacao": "com_correcao"}, _parecer("com_correcao", {**PARECER, "correcoes_obrigatorias": [ACHADO]}), "terminado"),
    "nao_revisou": ({"ligado": True, "situacao": "nao_revisou"}, _parecer("nao_revisou", motivo="interrompido pelo Parar"), "terminado"),
}


def _trecho_puro() -> str:
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    return re.search(r"// ao-vivo:puro:inicio.*?\n(.*)// ao-vivo:puro:fim", pagina, flags=re.S).group(1)


def _js(expr: str, **dados) -> str:
    defs = "".join(f"const {k}={json.dumps(v, ensure_ascii=False)};\n" for k, v in dados.items())
    r = subprocess.run([NODE], input=_trecho_puro() + defs + f"process.stdout.write(String({expr}));",
                       capture_output=True, text=True, encoding="utf-8", timeout=30)  # fmt: skip
    assert r.returncode == 0, r.stderr
    return r.stdout


@pytest.mark.parametrize("nome", list(SITUACOES))
def test_as_seis_situacoes_pela_rota(notas, nome):
    cfg, par, estado = SITUACOES[nome]
    d = _dados(notas, cfg, par, estado)
    b = d["revisor"]
    if nome == "desligado":
        assert b is None
        return
    esperado = {"esperando": ("Esperando a Sprint", "none"), "lendo": ("Lendo", "run"), "sem_correcao": ("Sem correção", "ok"),
                "com_correcao": ("Com correção", "laranja"), "nao_revisou": ("Não revisou", "warn")}[nome]  # fmt: skip
    assert (b["situacao"], b["titulo"], b["cor"]) == (nome, *esperado)
    if nome != "esperando":
        assert b["papel"] == "outro Claude · só lê · US$ 0,42"
    if nome == "nao_revisou":
        assert "não quer dizer que está certo" in b["resumo"] and "Parar" in b["motivo"] and b["correcoes"] == []
        assert "correção" not in b["resumo"].replace("nada foi revisado", "")
    if nome == "sem_correcao":
        assert b["resumo"] == "nenhuma correção obrigatória, 1 sugestão" and "apoio" in b["aviso"] and b["nao_verificado"] == ["o Windows"]
    if nome == "com_correcao":
        assert b["resumo"].startswith("1 correção obrigatória") and b["correcoes"][0]["linha"] == 3
    if nome == "lendo":
        assert b["agente"]["atividade"]["tipo"] == "pensar" and any(t["tipo"] == "ler" for t in b["agente"]["trechos"]) and b["agente"]["ultima_fala"]["texto"] == "Comparo a mudança com o bilhete."


def test_sem_revisor_no_estado_nao_ha_bloco(notas):
    assert _dados(notas, None)["revisor"] is None  # execução de antes do revisor


def test_os_eventos_do_revisor_vao_so_para_o_bloco_dele(notas):
    cfg, par, _ = SITUACOES["lendo"]
    d = _dados(notas, cfg, par)
    assert [a["id"] for a in d["agentes"]] == [None]  # nenhum subagente "revisor"
    dev = d["agentes"][0]
    assert all("calc.py" not in (t.get("texto") or "") for t in dev["trechos"])
    assert dev["ultima_fala"]["texto"] == "Item 1 gravado."
    assert dev["atividade"] == {"tipo": "terminado", "alvo": "entregou; o Revisor está lendo", "desde": _h("14:30:00")}
    assert d["execucao"]["estado"] == "rodando"  # o lote não aparece terminado enquanto o revisor lê
    rev = d["revisor"]["agente"]
    assert rev["modelo"] == "modelo-do-revisor" and any("calc.py" in (t.get("texto") or "") for t in rev["trechos"])


def test_o_executor_parado_no_meio_da_revisao_e_nao_revisou(notas):
    cfg, par, _ = SITUACOES["lendo"]
    b = _dados(notas, cfg, par, vivo=False)["revisor"]
    assert b["situacao"] == "nao_revisou" and "no meio da revisão" in b["motivo"]


@pytest.mark.parametrize("parecer", ["{meio", json.dumps(_parecer("sem_correcao", None))])
def test_sem_correcao_sem_o_parecer_que_prova_e_nao_revisou(notas, parecer):
    b = _dados(notas, {"ligado": True, "situacao": "sem_correcao"}, parecer, "terminado")["revisor"]
    assert b["situacao"] == "nao_revisou" and b["titulo"] == "Não revisou" and b["motivo"]


def test_lote_que_terminou_sem_revisao(notas):
    b = _dados(notas, {"ligado": True, "situacao": "nao_revisou", "motivo": 'o lote terminou em "esperando resposta"'}, None,
               "esperando resposta")["revisor"]  # fmt: skip
    assert b["situacao"] == "nao_revisou" and "esperando resposta" in b["motivo"]


def test_o_observa_le_so_o_parecer_da_pasta_do_revisor(notas):
    f = observa.Fontes(notas)
    base = notas / "execucoes" / ID / "revisor"
    assert f.permitido(base / "parecer.json")
    for outro in ("instrucoes.md", "custo.json", "stderr.log", "material/bilhete.md", "material/mudanca.diff"):
        assert not f.permitido(base / outro), outro
    assert not f.permitido(notas / "execucoes" / "../fora" / "revisor" / "parecer.json")


@precisa_node
@pytest.mark.parametrize("nome", list(SITUACOES))
def test_a_pagina_mostra_o_terceiro_bloco(notas, nome):
    cfg, par, estado = SITUACOES[nome]
    tela = _js("telaVivo(d,{})", d=_dados(notas, cfg, par, estado))
    if nome == "desligado":
        assert 'data-bloco="rev"' not in tela and "<b>Revisor</b>" not in tela
        return
    rev = tela[tela.index('data-bloco="rev"'):]
    assert tela.index('data-bloco="dev"') < tela.index('data-bloco="rev"')  # a posição original: o Revisor abaixo
    assert f'data-rst="{nome}"' in rev and "<b>Revisor</b><span>outro Claude · só lê" in rev
    assert "--bc:var(--pensar)" in tela[tela.index('data-bloco="rev"') - 120:tela.index('data-bloco="rev"') + 120]
    assert 'data-rst' not in tela[:tela.index('data-bloco="rev"')]  # nada do revisor nos outros blocos
    if nome == "nao_revisou":  # nunca parece "sem correção"
        assert "Sem correção" not in rev and "nenhuma correção" not in rev and "não quer dizer que está certo" in rev
    if nome == "com_correcao":
        assert "<h2>Correções obrigatórias</h2>" in rev and "calc.py:3" in rev
    if nome == "lendo":
        assert '<section class="card bl vivo" data-bloco="rev"' in tela and "Comparo a mudança com o bilhete." in rev


@precisa_node
def test_todo_texto_do_parecer_passa_pelo_escape(notas):
    mau = {"titulo": HTML_MAU, "arquivo": HTML_MAU, "linha": 2, "motivo": HTML_MAU}
    par = _parecer("com_correcao", {"resumo": HTML_MAU, "itens": [{"item": HTML_MAU, "cumpriu": "nao", "motivo": HTML_MAU}],
                                    "correcoes_obrigatorias": [mau], "sugestoes": [mau], "nao_verificado": [HTML_MAU]})  # fmt: skip
    evs = EVENTOS_DEV + [{**e, "texto": HTML_MAU} for e in EVENTOS_REV]
    tela = _js("telaVivo(d,{})", d=_dados(notas, {"ligado": True, "situacao": "com_correcao"}, par, "terminado", eventos=evs))
    assert "<img" not in tela and "<script" not in tela and tela.count("&lt;img") >= 7
    tela = _js("telaVivo(d,{})", d=_dados(notas, {"ligado": True, "situacao": "nao_revisou"}, _parecer("nao_revisou", motivo=HTML_MAU), "terminado"))
    assert "<img" not in tela and "<script" not in tela and "&lt;img" in tela
    cru = _js("vBlocoRevisor(b,x,new Set())", b={"situacao": HTML_MAU, "cor": "x;background:red", "titulo": HTML_MAU, "papel": HTML_MAU,
                                                  "correcoes": [{"titulo": HTML_MAU, "linha": "9;x"}]}, x={"estado": "terminado"})  # fmt: skip
    assert "<img" not in cru and "red" not in cru and "--tc:var(--none)" in cru and ":9;x" not in cru


@pytest.mark.parametrize(("bruto", "trecho"), [
    ({}, "itens não é uma lista"),
    ({**PARECER, "itens": []}, "nenhum item"),
    ({**PARECER, "itens": "tudo certo"}, "itens não é uma lista"),
    ({**PARECER, "nao_verificado": "nada"}, "não verificado não é uma lista"),
    ({**PARECER, "correcoes_obrigatorias": {"titulo": "x"}}, "correções não é uma lista"),
    ({**PARECER, "resumo": ""}, "resumo não é um texto"),
])  # fmt: skip
def test_parecer_que_nao_passa_na_validacao_e_nao_revisou(notas, bruto, trecho):
    """O parecer {} aparecia como "Sem correção", e listas que não são lista derrubavam a rota: agora o parecer
    passa pela validação do revisor.py antes de mostrar."""
    for sit in ("sem_correcao", "com_correcao"):
        b = _dados(notas, {"ligado": True, "situacao": sit}, _parecer(sit, bruto), "terminado")["revisor"]
        assert b["situacao"] == "nao_revisou" and b["titulo"] == "Não revisou" and b["cor"] == "warn", b
        assert "validação do revisor" in b["motivo"] and trecho in b["motivo"] and b["correcoes"] == []


@pytest.mark.parametrize("dentro", [{"correcoes_obrigatorias": [ACHADO]},
                                    {"itens": [{"item": "1", "cumpriu": "nao", "motivo": "faltou o teste"}]}])  # fmt: skip
def test_sem_correcao_com_correcao_dentro_nunca_fica_verde(notas, dentro):
    b = _dados(notas, {"ligado": True, "situacao": "sem_correcao"}, _parecer("sem_correcao", {**PARECER, **dentro}), "terminado")["revisor"]
    assert b["situacao"] == "com_correcao" and b["cor"] == "laranja" and b["titulo"] == "Com correção"


@precisa_node
def test_a_pagina_nao_mostra_sem_correcao_para_parecer_vazio(notas):
    tela = _js("telaVivo(d,{})", d=_dados(notas, {"ligado": True, "situacao": "sem_correcao"}, _parecer("sem_correcao", {}), "terminado"))
    rev = tela[tela.index('data-bloco="rev"'):]
    assert "Sem correção" not in rev and 'data-rst="nao_revisou"' in rev and "não quer dizer que está certo" in rev
