"""A aba Terminal com a página servida de verdade.

O observa de verdade (http.server) numa porta livre, sobre uma pasta de notas temporária com execuções simuladas
(estado.json e eventos.jsonl escritos pelo teste; o processo "vivo" é trocado pelo teste), e o Edge sem janela dirigido
pelo protocolo de depuração (Node). Linhas novas chegando com "Seguir o fim"; rolar para cima no meio (desliga, a
posição, a seleção e o foco ficam; chegar ao fim liga de novo); o resultado que chega depois da ação; trocar de agente;
execução nova; HTML numa fala; fundo escuro também com o tema claro e o contraste; só leitura (nenhum campo e só
pedidos GET, só com a aba aberta); teclado e leitor de tela; tela de 600 px; e a medida com milhares de linhas. Sem
Edge ou sem Node, os testes são pulados (com o motivo).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import observa  # noqa: E402

EDGE = next((p for p in (Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                         Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")) if p.is_file()), None)  # fmt: skip
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(EDGE is None or NODE is None, reason="sem Edge ou sem Node nesta máquina")
if EDGE is not None and NODE is not None:
    from test_configuracoes_pagina import _avaliar, _tecla, cdp, esperar, js  # noqa: E402 (os mesmos auxiliares do CDP)
    from test_onde_pagina import _tecla_texto  # noqa: E402

ID1 = "20270101-100000-aaaaaa"
ID2 = "20270101-110000-bbbbbb"
N_LINHAS = 'document.querySelectorAll("#tm-li .g").length'


def _ev(tipo: str, texto: str = "", **extra) -> dict:
    return {"hora": "2027-01-01T10:00:05-03:00", "tipo": tipo, "texto": texto, **extra}


def _execucao(notas: Path, id_: str, eventos: list[dict], **estado) -> Path:
    pasta = notas / "execucoes" / id_
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "estado.json").write_text(json.dumps({"id": id_, "estado": "rodando", "inicio": "2027-01-01T10:00:00-03:00",
                                                   "etapa": "Fase 1", "lote": "3", "pid": 4242, **estado}), encoding="utf-8")  # fmt: skip
    _mais(pasta, eventos)
    return pasta


def _mais(pasta: Path, eventos: list[dict]) -> None:
    with (pasta / "eventos.jsonl").open("a", encoding="utf-8", newline="\n") as f:
        f.write("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in eventos))


INICIO = [
    _ev("pedido", "Leia o último bilhete…", inteiro="Leia o último bilhete\nno fim do ponte.md e execute o lote."),
    _ev("texto", "Só notas mudaram. Vejo como foi a junção anterior."),
    _ev("comando", "git log --merges -3", cmd="c1"),
]


@pytest.fixture()
def tela(tmp_path):
    notas = tmp_path / "ab" / "bridge-notes"
    (notas / "execucoes").mkdir(parents=True)
    pasta = _execucao(notas, ID1, INICIO)
    vivo = {"sim": True}
    html = observa.PAGINA.read_text(encoding="utf-8").replace(observa.MARCA_PROJETO, "teste")
    ob = observa.Observa(notas, html.encode("utf-8"), projeto="teste", vivo=lambda pid: vivo["sim"])
    srv = observa.criar_servidor(ob, 0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    perfil = tmp_path / "edge"
    edge = subprocess.Popen([str(EDGE), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={perfil}",
                             "--no-first-run", "--disable-extensions", "--window-size=1280,900",
                             f"http://127.0.0.1:{srv.server_port}/#terminal"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # fmt: skip
    try:
        porta = None
        for _ in range(150):
            try:
                texto = (perfil / "DevToolsActivePort").read_text() if (perfil / "DevToolsActivePort").is_file() else ""
            except OSError:
                texto = ""
            if texto.strip():
                porta = int(texto.split()[0])
                break
            time.sleep(0.1)
        assert porta, "o Edge não abriu a porta de depuração"
        ws = None
        for _ in range(100):
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/list", timeout=5) as r:
                abas = [x for x in json.load(r) if x.get("type") == "page" and x.get("url", "").startswith("http://127.0.0.1")]
            if abas:
                ws = abas[0]["webSocketDebuggerUrl"]
                break
            time.sleep(0.1)
        assert ws, "a aba do observa não apareceu no Edge"
        p = {"srv": srv, "ws": ws, "notas": notas, "pasta": pasta, "vivo": vivo}
        esperar(p, 'location.protocol==="http:"&&document.readyState==="complete"', 20000)
        esperar(p, f"{N_LINHAS}===3", 15000)
        yield p
    finally:
        edge.kill()
        try:
            edge.wait(timeout=40)
        except subprocess.TimeoutExpired:
            pass
        srv.shutdown()
        srv.server_close()


def _textos(p) -> list[str]:
    return js(p, '[...document.querySelectorAll("#tm-li .g")].map(g=>g.querySelector(".tx").innerText)')


def test_a_aba_entre_ciclo_e_trilha_com_o_desenho(tela):
    p = tela
    abas = js(p, '[...document.querySelectorAll("nav a")].map(a=>[a.textContent,a.getAttribute("href")])')
    assert [a[0] for a in abas][:4] == ["Ao vivo", "Ciclo", "Terminal", "Trilha"] and abas[2][1] == "#terminal"
    assert js(p, 'document.querySelector("nav a.on").dataset.aba') == "terminal"
    t = _textos(p)
    assert t[0].endswith("Leia o último bilhete\nno fim do ponte.md e execute o lote.")  # a fala inteira, com a quebra
    assert t[2] == "Comando(git log --merges -3)"
    assert js(p, '[...document.querySelectorAll("#tm-li .g")].map(g=>g.className)') == ["g t-pedido", "g t-fala", "g t-acao k-pd"]
    assert js(p, 'document.getElementById("tm-nome").textContent') == "Claude Code"
    assert js(p, 'document.querySelectorAll("#aba-terminal img,#aba-terminal svg").length') == 0  # o nome só em texto
    esperar(p, 'document.getElementById("tm-sit").textContent.startsWith("Trabalhando há ")')
    assert js(p, 'document.getElementById("tm-lote").textContent') == "Fase 1 · Lote 3 · só leitura"


def test_linhas_novas_e_o_resultado_que_chega_depois_da_acao(tela):
    p = tela
    _mais(p["pasta"], [_ev("texto", "Vou conferir o DET."), _ev("leitura", "docs/det.md")])
    esperar(p, f"{N_LINHAS}===5")
    _mais(p["pasta"], [_ev("retorno", "2 linhas", cmd="c1"), _ev("comando", "pytest tests/observa", cmd="c2"),
                       _ev("retorno", "erro: 1 failed, 88 passed", cmd="c2", erro=True)])  # fmt: skip
    esperar(p, f"{N_LINHAS}===6")
    t = _textos(p)
    assert t[2] == "Comando(git log --merges -3)\n└ 2 linhas" and t[5] == "Comando(pytest tests/observa)\n└ erro: 1 failed, 88 passed"
    assert js(p, '[...document.querySelectorAll("#tm-li .g")].map(g=>g.className)')[2:] == [
        "g t-acao k-ok", "g t-fala", "g t-acao k-ok", "g t-acao k-er"]


def test_rolar_para_cima_no_meio_desliga_o_seguir_e_nada_mexe(tela):
    p = tela
    _mais(p["pasta"], [_ev("texto", f"fala número {i}\nsegunda linha") for i in range(120)])
    esperar(p, f"{N_LINHAS}===123")
    fim = 'const l=document.getElementById("tm-li");return l.scrollHeight-l.scrollTop-l.clientHeight<=8'
    assert js(p, f"(()=>{{{fim}}})()") is True and js(p, 'document.getElementById("tm-seguir").checked') is True
    # rolar para cima pela roda do mouse, com uma seleção de texto e o foco na lista
    js(p, '(()=>{const l=document.getElementById("tm-li");l.focus();const s=getSelection();s.removeAllRanges();'
          'const r=document.createRange();r.selectNodeContents(l.children[10].querySelector(".tx span"));s.addRange(r)})()')
    caixa = js(p, '(()=>{const b=document.getElementById("tm-li").getBoundingClientRect();return[b.x+b.width/2,b.y+b.height/2]})()')
    cdp(p, [["Input.dispatchMouseEvent", {"type": "mouseWheel", "x": caixa[0], "y": caixa[1], "deltaX": 0, "deltaY": -1500}]])
    esperar(p, '!document.getElementById("tm-seguir").checked')
    antes = js(p, 'document.getElementById("tm-li").scrollTop')
    _mais(p["pasta"], [_ev("texto", f"nova {i}") for i in range(30)])
    esperar(p, f"{N_LINHAS}===153")
    js(p, "new Promise(ok=>setTimeout(ok,300))")
    depois = js(p, '[document.getElementById("tm-li").scrollTop,getSelection().toString(),document.activeElement.id,'
                   'document.getElementById("tm-seguir").checked]')  # fmt: skip
    assert depois == [antes, "fala número 7\nsegunda linha", "tm-li", False]  # a 11ª linha (3 antes das falas)
    # chegar ao fim liga de novo e as linhas seguintes levam a lista junto
    cdp(p, [["Input.dispatchMouseEvent", {"type": "mouseWheel", "x": caixa[0], "y": caixa[1], "deltaX": 0, "deltaY": 99999}]])
    esperar(p, 'document.getElementById("tm-seguir").checked')
    _mais(p["pasta"], [_ev("texto", "a última")])
    esperar(p, f"{N_LINHAS}===154")
    esperar(p, f"(()=>{{{fim}}})()")
    # a caixa ligada à mão leva ao fim
    js(p, 'document.getElementById("tm-li").scrollTop=0')
    esperar(p, '!document.getElementById("tm-seguir").checked')
    js(p, 'document.getElementById("tm-seguir").click()')
    esperar(p, f"(()=>{{{fim}}})()")


def test_trocar_de_agente_e_execucao_nova(tela):
    p = tela
    _mais(p["pasta"], [_ev("revisor", "revisor começou", agente="revisor"),
                       _ev("pedido", "Revise este lote e devolva o parecer no formato pedido.", agente="revisor"),
                       _ev("texto", "Leio o diff.", agente="revisor")])  # fmt: skip
    js(p, 'document.querySelector("[data-ag=revisor]").click()')
    esperar(p, f"{N_LINHAS}===3&&document.querySelector('#tm-li .g:last-child .tx').innerText==='Leio o diff.'")
    assert js(p, '[...document.querySelectorAll("[data-ag]")].map(b=>b.getAttribute("aria-pressed"))') == ["false", "true"]
    assert "Desenvolvedor" not in " ".join(_textos(p)) and "Só notas" not in " ".join(_textos(p))
    esperar(p, 'document.getElementById("tm-anuncio").textContent==="Mostrando o Revisor"')
    js(p, 'document.querySelector("[data-ag=desenvolvedor]").click()')
    esperar(p, f"{N_LINHAS}===3&&document.querySelector('#tm-li .g').className==='g t-pedido'")
    assert _textos(p)[1] == "Só notas mudaram. Vejo como foi a junção anterior."
    # execução nova: a lista recomeça com ela
    _execucao(p["notas"], ID2, [_ev("pedido", "outro lote"), _ev("texto", "Começo o lote novo.")], lote="4")
    esperar(p, f"{N_LINHAS}===2&&document.querySelectorAll('#tm-li .g .tx')[1].innerText==='Começo o lote novo.'")
    esperar(p, 'document.getElementById("tm-lote").textContent==="Fase 1 · Lote 4 · só leitura"')
    # o revisor sem nada: a frase do vazio; o fim da execução muda o rodapé
    js(p, 'document.querySelector("[data-ag=revisor]").click()')
    esperar(p, 'document.querySelector("#tm-li .tm-vz")&&document.querySelector("#tm-li .tm-vz").textContent.includes("revisor")')
    est = p["notas"] / "execucoes" / ID2 / "estado.json"
    est.write_text(json.dumps({**json.loads(est.read_text(encoding="utf-8")), "estado": "terminado",
                               "fim": "2027-01-01T11:20:00-03:00"}), encoding="utf-8")  # fmt: skip
    js(p, 'document.querySelector("[data-ag=desenvolvedor]").click()')
    esperar(p, 'document.getElementById("tm-sit").textContent==="Terminou às 11:20 · durou 1 h 20 min"')


def test_html_numa_fala_vira_texto(tela):
    p = tela
    _mais(p["pasta"], [_ev("texto", '<img src=x onerror="window.injetado=1"> e <b>negrito</b>'),
                       _ev("comando", "<script>window.injetado=2</script>", cmd="c9")])  # fmt: skip
    esperar(p, f"{N_LINHAS}===5")
    assert js(p, 'document.querySelectorAll("#tm-li img,#tm-li b,#tm-li script").length') == 0
    assert js(p, "window.injetado===undefined") is True
    assert _textos(p)[3:] == ['<img src=x onerror="window.injetado=1"> e <b>negrito</b>', "Comando(<script>window.injetado=2</script>)"]


def _luz(rgb) -> float:
    c = [x / 255 for x in rgb]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _contraste(a, b) -> float:
    la, lb = sorted((_luz(a), _luz(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_fundo_escuro_tambem_com_o_tema_claro_e_o_contraste(tela):
    p = tela
    cores = ('(()=>{const s=getComputedStyle(document.querySelector("#aba-terminal .tm"));'
             'return["--f","--t","--m","--q","--v","--e","--a"].map(v=>s.getPropertyValue(v).trim()).concat([s.backgroundColor])})()')
    vistas = {}
    for tema in ("light", "dark"):
        r = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema}]}], _avaliar(cores)])
        vistas[tema] = r[-1]["result"]["value"]
    assert vistas["light"] == vistas["dark"] and vistas["light"][-1] == "rgb(12, 12, 12)"
    hexa = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))  # noqa: E731
    fundo, pedido = hexa(vistas["light"][0]), hexa("#1d1c1b")
    for cor in vistas["light"][1:7]:
        assert _contraste(hexa(cor), fundo) >= 4.5, cor
        assert _contraste(hexa(cor), pedido) >= 4.5, cor


def test_so_leitura_e_so_pede_com_a_aba_aberta(tela):
    p = tela
    campos = js(p, '[...document.querySelectorAll("#aba-terminal input,#aba-terminal textarea,#aba-terminal select,'
                   '#aba-terminal [contenteditable],#aba-terminal form,#aba-terminal button")].map(e=>e.type||e.tagName)')  # fmt: skip
    assert sorted(campos) == ["button", "button", "checkbox"]
    conta = 'performance.getEntriesByType("resource").filter(e=>e.name.includes("/api/terminal")).length'
    js(p, 'location.hash="#ciclo"')
    js(p, "new Promise(ok=>setTimeout(ok,500))")
    n = js(p, conta)
    js(p, "new Promise(ok=>setTimeout(ok,4500))")
    assert js(p, conta) == n  # fechada, não pede
    js(p, 'location.hash="#terminal"')
    esperar(p, f"{conta}>{n}")
    metodos = js(p, 'performance.getEntriesByType("resource").filter(e=>e.name.includes("/api/")).map(e=>e.initiatorType)')
    assert set(metodos) <= {"fetch"}  # e a rota só aceita GET (test_terminal.py)


def test_teclado_e_leitor_de_tela(tela):
    p = tela
    li = js(p, '(()=>{const l=document.getElementById("tm-li");return[l.getAttribute("role"),l.getAttribute("aria-live"),l.tabIndex]})()')
    assert li == ["log", "off", 0]  # não anuncia cada linha nova
    r = cdp(p, [_avaliar('document.querySelector("[data-ag=desenvolvedor]").focus(),document.activeElement.dataset.ag'),
                *_tecla("Tab", 9), _avaliar("document.activeElement.dataset.ag"),
                *_tecla_texto("Enter", 13, "\r"), _avaliar('new Promise(ok=>setTimeout(()=>ok(document.querySelector("[data-ag=revisor]").getAttribute("aria-pressed")),300))'),
                *_tecla("Tab", 9), _avaliar("document.activeElement.id"),
                *_tecla_texto(" ", 32, " "), _avaliar('new Promise(ok=>setTimeout(()=>ok(document.getElementById("tm-seguir").checked),200))'),
                *_tecla_texto(" ", 32, " "), _avaliar('new Promise(ok=>setTimeout(()=>ok(document.getElementById("tm-seguir").checked),200))'),
                *_tecla("Tab", 9), _avaliar("document.activeElement.id")])  # fmt: skip
    valores = [x["result"]["value"] for x in r if "result" in x and isinstance(x["result"], dict) and "value" in x["result"]]
    assert valores == ["desenvolvedor", "revisor", "true", "tm-seguir", False, True, "tm-li"]  # Espaço desliga e liga o Seguir o fim
    assert js(p, '[...document.querySelectorAll("#tm-li .g>i")].every(i=>i.getAttribute("aria-hidden")==="true")') is True


def test_tela_de_600_px(tela):
    p = tela
    _mais(p["pasta"], [_ev("comando", "uv run --project tools-bridge python -m pytest " + "tests/observa/test_terminal.py " * 8, cmd="c5")])
    esperar(p, f"{N_LINHAS}===4")
    r = cdp(p, [["Emulation.setDeviceMetricsOverride", {"width": 600, "height": 800, "deviceScaleFactor": 1, "mobile": False}],
                _avaliar('new Promise(ok=>setTimeout(()=>{const t=document.querySelector("#aba-terminal .tm"),l=document.getElementById("tm-li");'
                         'ok([document.documentElement.scrollWidth<=innerWidth,t.getBoundingClientRect().right<=innerWidth,l.scrollWidth<=l.clientWidth])},300))')])  # fmt: skip
    assert r[-1]["result"]["value"] == [True, True, True]


def test_milhares_de_linhas_nao_travam_a_pagina(tela, capsys):
    """Uma execução com 20 mil eventos (mais que o maior lote que há): o tempo até a lista inteira, a página respondendo."""
    p = tela
    n = 20000
    evs = []
    for i in range(n // 4):
        evs += [_ev("texto", f"fala {i}: " + "uma frase de tamanho comum " * 3), _ev("comando", f"git status {i}", cmd=f"k{i}"),
                _ev("retorno", f"{i} linhas", cmd=f"k{i}"), _ev("edicao", f"arquivo{i}.py (+1 -1)")]  # fmt: skip
    _execucao(p["notas"], ID2, evs)
    inicio = time.monotonic()
    esperar(p, f"{N_LINHAS}==={n * 3 // 4}", 60000)
    segundos = time.monotonic() - inicio
    t0 = time.monotonic()
    assert js(p, "1+1") == 2
    resposta = time.monotonic() - t0
    pos = js(p, '(()=>{const l=document.getElementById("tm-li");l.scrollTop=l.scrollHeight/2;return l.scrollTop>0})()')
    with capsys.disabled():
        print(f"\n[medida] {n} eventos, {n * 3 // 4} linhas na tela em {segundos:.1f} s; a página respondeu em {resposta * 1000:.0f} ms")
    assert pos is True and segundos < 30 and resposta < 2
