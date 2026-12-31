"""Conferir instalação: a rota POST /api/doctor e o bloco no fim da aba Configurações.

Teste por risco: o observa de verdade (http.server) numa porta livre e um doctor falso (um script Python que
imprime no formato do doctor.ps1, demora, trava, sai ilegível, traz HTML ou consulta o /api/saude do próprio
observa enquanto roda). As portas (as mesmas do POST de /api/configuracoes), o 409 de uma conferência por vez,
o tempo esgotado (com o processo filho encerrado), a saída ilegível, nada gravado e, com o doctor.ps1 de
verdade, o mesmo resultado do terminal. Na página (navegador sem janela, com o arranjo do
test_configuracoes_pagina): nada roda ao abrir a aba; "Conferindo…" com o botão parado; o resumo, os
problemas e as atenções primeiro, com "O que fazer" e Copiar; os certos recolhidos; todo texto escapado; o
erro visível; de outro aparelho sem o botão, com o motivo; claro e escuro, 1280 e 600.
"""

from __future__ import annotations

import http.client
import json
import re
import subprocess
import sys
import threading
import time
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
sys.path.insert(0, str(Path(__file__).resolve().parent))

import observa  # noqa: E402

FALSO = r'''
import json, os, subprocess, sys, time, urllib.request
modo = sys.argv[1]
marca = os.environ.get("DOCTOR_FALSO_MARCA")
if marca:
    with open(marca, "a", encoding="utf-8") as f:
        f.write(modo + "\n")
def p(t):
    sys.stdout.buffer.write((t + "\r\n").encode("utf-8")); sys.stdout.flush()
if modo == "lento":
    time.sleep(float(os.environ.get("DOCTOR_FALSO_ESPERA", "2")))
if modo == "trava":
    filho = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    with open(os.environ["DOCTOR_FALSO_FILHO"], "w") as f:
        f.write(str(filho.pid))
    time.sleep(120)
if modo == "ilegivel":
    p("isto não é o doctor"); p("nem tem resumo"); sys.exit(3)
if modo == "saude":
    with urllib.request.urlopen(f"http://127.0.0.1:{sys.argv[2]}/api/saude", timeout=5) as r:
        d = json.load(r)
    p("doctor · falso"); p(f"✅ observa respondeu durante o doctor: {d['app']}"); p(""); p("Resumo: 1 ✅ · 0 ⚠️ · 0 ❌")
    sys.exit(0)
if modo == "html":
    p('⚠️ <img src=x onerror="window.XSS=1"> & <b>negrito</b>')
    p('   → rode <script>window.XSS=2</script>: git status')
    p("✅ <i>certo</i>"); p(""); p("Resumo: 1 ✅ · 1 ⚠️ · 0 ❌"); sys.exit(0)
p("doctor · auto-bridge em C:\\falso"); p("")
p("✅ Windows falso")
p("✅ git version falso")
p("⚠️ uv instalado pelo pip do usuário")
p("   → funciona; em máquina nova, o install.ps1 usa o instalador oficial: powershell -ExecutionPolicy ByPass -c \"irm https://astral.sh/uv/install.ps1 | iex\"")
p("❌ git user.email não configurado")
p("   → git config --global user.email \"<seu e-mail>\"")
p("⚠️ bridge.yaml com valor-modelo")
p("   → troque execucao.comando_testes no bridge.yaml")
p("✅ CRLF em 38 arquivos"); p("")
p("Resumo: 3 ✅ · 2 ⚠️ · 1 ❌")
sys.exit(1)
'''


@pytest.fixture()
def servidor(tmp_path):
    raiz = tmp_path / "ab"
    notas = raiz / "bridge-notes"
    (notas / "placares").mkdir(parents=True)
    (notas / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (notas / "andamento.md").write_text("# andamento\n", encoding="utf-8")
    arq = raiz / "bridge.yaml"
    arq.write_bytes(_bridge_yaml_amostra())
    falso = tmp_path / "doctor_falso.py"
    falso.write_text(FALSO, encoding="utf-8")
    ob = observa.Observa(notas, b"<html></html>", projeto="teste", bridge_yaml=arq)
    srv = observa.criar_servidor(ob, 0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    try:
        yield {"srv": srv, "ob": ob, "falso": falso, "raiz": raiz, "arq": arq, "porta": srv.server_port, "tmp": tmp_path}
    finally:
        srv.shutdown()
        srv.server_close()


def _usar(s: dict, modo: str, *extra: str) -> None:
    s["ob"].comando_doctor = [sys.executable, str(s["falso"]), modo, *extra]


def pedir(porta: int, metodo="POST", corpo: bytes | None = b"{}", host: str | None = None, origem: str | None | bool = True,
          tipo: str | None = "application/json", tamanho: str | None | bool = True, timeout=120) -> tuple[int, dict, dict]:  # fmt: skip
    c = http.client.HTTPConnection("127.0.0.1", porta, timeout=timeout)
    c.putrequest(metodo, "/api/doctor", skip_host=True, skip_accept_encoding=True)
    h = host or f"127.0.0.1:{porta}"
    c.putheader("Host", h)
    if origem is True:
        c.putheader("Origin", f"http://{h}")
    elif origem:
        c.putheader("Origin", origem)
    if tipo:
        c.putheader("Content-Type", tipo)
    if corpo is not None and tamanho is True:
        c.putheader("Content-Length", str(len(corpo)))
    elif isinstance(tamanho, str):
        c.putheader("Content-Length", tamanho)
    c.endheaders()
    if corpo is not None and (tamanho is True or isinstance(tamanho, str)):
        c.send(corpo)
    r = c.getresponse()
    dados = r.read()
    c.close()
    try:
        d = json.loads(dados.decode("utf-8")) if dados else {}
    except ValueError:
        d = {"bruto": dados.decode("utf-8", "replace")}
    return r.status, d, dict(r.getheaders())


def _foto(pasta: Path) -> dict[str, bytes]:
    return {str(p.relative_to(pasta)): p.read_bytes() for p in sorted(pasta.rglob("*")) if p.is_file()}


# ── A rota ───────────────────────────────────────────────────────────────────


def test_responde_hora_duracao_contagem_e_linhas_com_o_comando_das_acoes(servidor):
    s = servidor
    _usar(s, "ok")
    antes = _foto(s["raiz"])
    st, d, _ = pedir(s["porta"])
    assert st == 200, d
    assert d["contagem"] == {"certos": 3, "atencao": 2, "problema": 1}
    assert d["codigo"] == 1 and isinstance(d["duracao_s"], float) and d["hora"][:4].isdigit() and "T" in d["hora"]
    niveis = [x["nivel"] for x in d["linhas"]]
    assert niveis == ["ok", "ok", "atencao", "problema", "atencao", "ok"]
    uv, email, yaml_ = d["linhas"][2], d["linhas"][3], d["linhas"][4]
    assert uv["acao"].startswith("funciona;") and uv["comando"] is None  # nada a rodar: sem Copiar
    assert email["texto"] == "git user.email não configurado" and email["comando"] == 'git config --global user.email "<seu e-mail>"'
    assert yaml_["acao"] == "troque execucao.comando_testes no bridge.yaml" and yaml_["comando"] is None
    assert d["linhas"][0] == {"nivel": "ok", "texto": "Windows falso", "acao": "", "comando": None}
    assert _foto(s["raiz"]) == antes  # não grava nada


@pytest.mark.parametrize(("acao", "comando"), [
    ("instale o Git for Windows (winget install --id Git.Git -e) e abra um terminal novo", "winget install --id Git.Git -e"),
    ("na raiz do auto-bridge (C:\\x): uv sync --project tools-bridge", "uv sync --project tools-bridge"),
    ("na raiz do auto-bridge: uv sync --project tools-bridge ; depois rode o doctor de novo", "uv sync --project tools-bridge"),
    ("npm i -g backlog.md", "npm i -g backlog.md"),
    ("baixe e instale por https://claude.com/download ; abra uma vez e faça login", None),
    ("se não for o app ou o observa deste projeto, encerre o processo ou troque execucao.porta_observa no bridge.yaml", None),
    ("rode o doctor de novo; se repetir, leve esta linha ao bilhete", None),
    ("", None),
    ('funciona; em máquina nova, o install.ps1 usa o instalador oficial: powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"', None),
    ("Funciona assim; em máquina nova: winget install --id Git.Git -e", None),
    ("  funciona; uv sync --project tools-bridge", None),
    ("se não funciona, rode uv sync --project tools-bridge", "uv sync --project tools-bridge"),
])  # fmt: skip
def test_comando_da_acao(acao, comando):
    assert observa.comando_da_acao(acao) == comando


def test_o_uv_pelo_pip_do_doctor_de_verdade_fica_sem_copiar():
    """A ação do doctor.ps1 para o uv instalado pelo pip começa por "funciona": nada a rodar, sem Copiar,
    mesmo citando o instalador; o uv que falta segue com o Copiar do instalador."""
    texto = (RAIZ / "doctor.ps1").read_text(encoding="utf-8-sig")
    linha = next(x for x in texto.splitlines() if "instalado pelo pip do usuário" in x)
    acao = linha.rsplit('" "', 1)[1].rstrip().rstrip('"').replace("$instalador", 'instalador oficial: powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"')
    assert acao.startswith("funciona;") and "irm https://astral.sh" in acao
    assert observa.comando_da_acao(acao) is None
    saida = f"⚠️ uv 0.9 instalado pelo pip do usuário (C:\\x\\Scripts\\uv.exe)\n   → {acao}\n❌ uv não encontrado no PATH\n   → {acao.split('usa o ', 1)[1]} e abra um terminal novo\nResumo: 0 ✅ · 1 ⚠️ · 1 ❌\n"
    pip, falta = observa.ler_saida_do_doctor(saida)["linhas"]
    assert pip["acao"] == acao and pip["comando"] is None
    assert falta["comando"] == 'powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"'


def test_as_portas_sao_as_do_post_de_configuracoes_e_nada_roda(servidor, monkeypatch):
    s = servidor
    marca = s["tmp"] / "rodou.txt"
    monkeypatch.setenv("DOCTOR_FALSO_MARCA", str(marca))
    _usar(s, "ok")
    porta = s["porta"]
    casos = [
        (dict(host="exemplo.invalid:%d" % porta), 421),
        (dict(origem=None), 403),
        (dict(origem="http://site.invalid"), 403),
        (dict(tipo="text/plain"), 415),
        (dict(tamanho=False), 413),
        (dict(corpo=b"{" + b" " * 5000 + b"}"), 413),
        (dict(corpo=b'{"a": 1}'), 400),
        (dict(corpo=b"[]"), 400),
        (dict(corpo=b"nao e json"), 400),
        (dict(corpo=b"null"), 400),
    ]  # fmt: skip
    for kw, esperado in casos:
        st, d, _ = pedir(porta, **kw)
        assert st == esperado, (kw, st, d)
        assert d.get("erro"), (kw, d)
    st, d, h = pedir(porta, metodo="GET", corpo=None, tipo=None)
    assert st == 405 and h.get("Allow") == "POST", (st, h)
    st, d, h = pedir(porta, metodo="PUT")
    assert st == 405 and h.get("Allow") == "POST", (st, h)
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    st, d, _ = pedir(porta)
    assert st == 403 and "só o computador" in d["erro"]
    assert not marca.exists(), "o doctor rodou num pedido recusado"


def test_uma_conferencia_por_vez_a_segunda_recebe_409(servidor, monkeypatch):
    s = servidor
    monkeypatch.setenv("DOCTOR_FALSO_ESPERA", "3")
    _usar(s, "lento")
    res = {}
    t = threading.Thread(target=lambda: res.setdefault("primeira", pedir(s["porta"])))
    t.start()
    time.sleep(1.0)
    st, d, _ = pedir(s["porta"])
    t.join(30)
    assert st == 409 and "outra conferência" in d["erro"], (st, d)
    assert res["primeira"][0] == 200
    assert pedir(s["porta"])[0] == 200  # terminada a primeira, outra pode rodar


def test_tempo_esgotado_da_erro_visivel_e_encerra_o_doctor_e_o_filho(servidor, monkeypatch):
    import psutil

    s = servidor
    arq_filho = s["tmp"] / "filho.pid"
    monkeypatch.setenv("DOCTOR_FALSO_FILHO", str(arq_filho))
    s["ob"].limite_doctor_s = 3
    _usar(s, "trava")
    t0 = time.monotonic()
    st, d, _ = pedir(s["porta"])
    assert st == 504 and "não respondeu em 3 s" in d["erro"] and "doctor.ps1" in d["erro"], (st, d)
    assert time.monotonic() - t0 < 30
    pid = int(arq_filho.read_text())
    for _ in range(50):
        if not psutil.pid_exists(pid) or psutil.Process(pid).status() == psutil.STATUS_ZOMBIE:
            break
        time.sleep(0.1)
    assert not psutil.pid_exists(pid), "o processo filho do doctor ficou rodando"
    _usar(s, "ok")
    assert pedir(s["porta"])[0] == 200  # a trava foi liberada


def test_saida_ilegivel_da_502_com_o_fim_da_saida(servidor):
    s = servidor
    _usar(s, "ilegivel")
    st, d, _ = pedir(s["porta"])
    assert st == 502 and "Resumo:" in d["erro"] and "nem tem resumo" in d["erro"], (st, d)


def test_o_doctor_consulta_o_proprio_observa_sem_travar(servidor):
    s = servidor
    _usar(s, "saude", str(s["porta"]))
    st, d, _ = pedir(s["porta"])
    assert st == 200, d
    assert d["linhas"][0]["texto"] == "observa respondeu durante o doctor: observa"


def test_sem_doctor_ps1_ao_lado_do_bridge_yaml_404(servidor):
    s = servidor
    st, d, _ = pedir(s["porta"])  # comando_doctor None e a pasta temporária não tem doctor.ps1
    assert st == 404 and "doctor.ps1" in d["erro"], (st, d)


def test_o_doctor_ps1_de_verdade_da_o_mesmo_resultado_do_terminal(tmp_path):
    """O observa sobre o bridge.yaml do modelo roda o doctor.ps1 do modelo (só lê): a mesma contagem do terminal."""
    ob = observa.Observa(RAIZ / "bridge-notes", b"", projeto="modelo", bridge_yaml=RAIZ / "bridge.yaml")
    srv = observa.criar_servidor(ob, 0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    try:
        st, d, _ = pedir(srv.server_port, timeout=200)
    finally:
        srv.shutdown()
        srv.server_close()
    assert st == 200, d
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(RAIZ / "doctor.ps1")],
                       capture_output=True, timeout=200, check=False)  # fmt: skip
    terminal = observa.ler_saida_do_doctor(r.stdout.decode("utf-8", "replace"))
    pela_pagina = [(x["nivel"], x["texto"].split(" (")[0]) for x in d["linhas"]]
    no_terminal = [(x["nivel"], x["texto"].split(" (")[0]) for x in terminal["linhas"]]
    so_na_pagina = [x for x in d["linhas"] if (x["nivel"], x["texto"].split(" (")[0]) not in no_terminal]
    so_no_terminal = [x for x in terminal["linhas"] if (x["nivel"], x["texto"].split(" (")[0]) not in pela_pagina]
    mudou = {"só pela página": so_na_pagina, "só no terminal": so_no_terminal}  # a falha diz quais linhas mudaram
    assert d["contagem"] == terminal["contagem"], (d["contagem"], terminal["contagem"], mudou)
    assert pela_pagina == no_terminal, mudou
    # a ponte que responde pelo stdio também aparece no botão "Conferir instalação"
    assert any(x["nivel"] == "ok" and x["texto"].startswith("a ponte responde pelo stdio: 7 ferramentas") for x in d["linhas"]), d["linhas"]


# ── A página (navegador sem janela) ───────────────────────────────────────────────

from test_configuracoes_pagina import NAVEGADOR, NODE, TEXTO, _avaliar, cdp, esperar, js, pagina  # noqa: E402,F401

sem_navegador = pytest.mark.skipif(NAVEGADOR is None or NODE is None, reason="sem Brave, Chrome nem Edge, ou sem Node, nesta máquina")


@pytest.fixture()
def tela(pagina, tmp_path, monkeypatch):
    falso = tmp_path / "doctor_falso.py"
    falso.write_text(FALSO, encoding="utf-8")
    marca = tmp_path / "rodou.txt"
    monkeypatch.setenv("DOCTOR_FALSO_MARCA", str(marca))
    pagina["falso"], pagina["marca"] = falso, marca
    esperar(pagina, 'document.getElementById("cf-aviso").value==="8"')
    return pagina


def _modo(p: dict, modo: str) -> None:
    p["ob"].comando_doctor = [sys.executable, str(p["falso"]), modo]


@sem_navegador
def test_nada_roda_ao_abrir_a_aba_e_o_clique_mostra_conferindo_e_o_resultado(tela, monkeypatch):
    p = tela
    monkeypatch.setenv("DOCTOR_FALSO_ESPERA", "2")
    _modo(p, "lento")
    time.sleep(1.5)
    assert not p["marca"].exists(), "o doctor rodou ao abrir a aba"
    assert js(p, f'{TEXTO}("dr")').startswith("Conferir instalação\nSó lê: não corrige nada e não gasta modelo.")
    assert js(p, 'document.getElementById("dr-botao").textContent') == "Conferir agora"
    js(p, 'document.getElementById("dr-botao").click(),true')
    durante = esperar(p, 'document.getElementById("dr-estado").textContent==="Conferindo…"&&[document.getElementById("dr-botao").disabled]')
    assert durante == [True]
    esperar(p, 'document.getElementById("dr-resumo")', 20000)
    assert p["marca"].read_text(encoding="utf-8").splitlines() == ["lento"]
    r = js(p, """(()=>{const it=[...document.querySelectorAll("#dr-res .dr-it")];return {
      resumo:document.getElementById("dr-resumo").innerText,
      itens:it.map(x=>[x.className,x.querySelector("b").innerText,(x.querySelector(".dr-faz")||{}).innerText||"",
                      (x.querySelector(".dr-cmd code")||{}).innerText||"",!!x.querySelector(".dr-cmd button")]),
      certosAberto:document.getElementById("dr-certos").open,certos:document.querySelector("#dr-certos summary").innerText,
      botao:document.getElementById("dr-botao").disabled,estado:document.getElementById("dr-estado").textContent}})()""")
    assert r["resumo"].startswith("3 certos · 2 atenção · 1 problema · às "), r
    assert [x[0] for x in r["itens"]] == ["dr-it problema", "dr-it atencao", "dr-it atencao"]  # problemas primeiro
    assert r["itens"][0][1] == "❌ git user.email não configurado"
    assert r["itens"][0][2].startswith("O que fazer: git config --global user.email")
    assert r["itens"][0][3] == 'git config --global user.email "<seu e-mail>"' and r["itens"][0][4] is True
    assert r["itens"][2][3] == "" and r["itens"][2][4] is False  # ação sem comando: sem Copiar
    assert r["itens"][1][1].startswith("⚠️ uv instalado pelo pip") and r["itens"][1][2].startswith("O que fazer: funciona;")
    assert r["itens"][1][3] == "" and r["itens"][1][4] is False  # "funciona": nada a rodar, sem Copiar
    assert r["certosAberto"] is False and r["certos"] == "3 certos"
    assert r["botao"] is False and r["estado"] == ""


@sem_navegador
def test_todo_texto_do_doctor_e_escapado(tela):
    p = tela
    _modo(p, "html")
    js(p, 'document.getElementById("dr-botao").click(),true')
    esperar(p, 'document.getElementById("dr-resumo")', 20000)
    r = js(p, """(()=>({img:document.querySelectorAll("#dr-res img, #dr-res script, #dr-res b b, #dr-res i").length,
      xss:window.XSS||0,texto:document.getElementById("dr-res").innerText}))()""")
    assert r["img"] == 0 and r["xss"] == 0, r
    assert '<img src=x onerror="window.XSS=1"> & <b>negrito</b>' in r["texto"]
    assert "<script>window.XSS=2</script>" in r["texto"]


@sem_navegador
@pytest.mark.parametrize(("modo", "trecho"), [("ilegivel", "sem a linha"), ("trava", "não respondeu em 2 s")])
def test_erro_da_conferencia_fica_visivel(tela, tmp_path, monkeypatch, modo, trecho):
    p = tela
    monkeypatch.setenv("DOCTOR_FALSO_FILHO", str(tmp_path / "filho.pid"))
    p["ob"].limite_doctor_s = 2
    _modo(p, modo)
    js(p, 'document.getElementById("dr-botao").click(),true')
    texto = esperar(p, f'{TEXTO}("dr-res").includes("Não deu para conferir")&&{TEXTO}("dr-res")', 30000)
    assert trecho in texto, texto
    assert js(p, 'document.getElementById("dr-botao").disabled') is False


@sem_navegador
def test_de_outro_aparelho_sem_o_botao_com_o_motivo(tela, monkeypatch):
    p = tela
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    js(p, "window.cfAbre(true)")
    esperar(p, 'document.getElementById("dr-acao").hidden')
    assert js(p, f'!document.getElementById("dr-fora").hidden&&{TEXTO}("dr-fora")').startswith("De outro aparelho, a conferência não roda")
    assert js(p, 'getComputedStyle(document.getElementById("dr-botao")).display==="none"||document.getElementById("dr-acao").style.display==="none"') is True


@sem_navegador
@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("largura", [1280, 600])
def test_claro_e_escuro_em_1280_e_600(tela, tema, largura):
    p = tela
    _modo(p, "ok")
    js(p, 'document.getElementById("dr-botao").click(),true')
    esperar(p, 'document.getElementById("dr-resumo")', 20000)
    medir = """new Promise(ok=>setTimeout(()=>{const pr=document.querySelector(".dr-it.problema"),at=document.querySelector(".dr-it.atencao"),
      cmd=document.querySelector(".dr-cmd code"),card=document.getElementById("dr").getBoundingClientRect();
      ok({fundo:getComputedStyle(document.body).backgroundColor,borda_p:getComputedStyle(pr).borderLeftColor,
          borda_a:getComputedStyle(at).borderLeftColor,sobra:document.documentElement.scrollWidth-innerWidth,
          cmd_dentro:cmd.getBoundingClientRect().right<=card.right+1,largura:innerWidth,
          texto:getComputedStyle(pr).color})},300))"""
    r = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema}]}],
                ["Emulation.setDeviceMetricsOverride", {"width": largura, "height": 900, "deviceScaleFactor": 1, "mobile": False}],
                _avaliar(medir)])[-1]["result"]["value"]  # fmt: skip
    escuro = tema == "dark"
    assert r["largura"] == largura and r["sobra"] <= 0 and r["cmd_dentro"], r
    assert (r["fundo"] == "rgb(20, 23, 29)") is escuro, r
    assert r["borda_p"] == "rgb(207, 59, 59)" and r["borda_a"] != r["borda_p"], r
