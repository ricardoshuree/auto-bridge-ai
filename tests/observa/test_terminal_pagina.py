"""A aba Terminal com a página servida de verdade.

O observa de verdade (http.server) numa porta livre, sobre uma pasta de notas temporária com execuções simuladas
(estado.json e eventos.jsonl escritos pelo teste; o processo "vivo" é trocado pelo teste), e o navegador sem janela dirigido
pelo protocolo de depuração (Node). Linhas novas chegando com "Seguir o fim"; rolar para cima no meio (desliga, a
posição, a seleção e o foco ficam; chegar ao fim liga de novo); o resultado que chega depois da ação; trocar de agente;
execução nova; HTML numa fala; fundo escuro também com o tema claro e o contraste; só leitura (nenhum campo e só
pedidos GET, só com a aba aberta); teclado e leitor de tela; tela de 600 px; e a medida com milhares de linhas. Sem Brave,
Chrome nem Edge, ou sem Node, os testes são pulados (com o motivo).
"""

from __future__ import annotations

import json
import os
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

# o navegador dos testes de página, sem janela e com um perfil temporário próprio (--user-data-dir): o Brave, o
# Chrome ou o Edge, o primeiro que houver (quem baixa o método pode ter só um deles)
_PASTAS = [os.environ.get(v) or d for v, d in (("ProgramFiles", r"C:\Program Files"), ("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                                               ("LOCALAPPDATA", ""))]  # fmt: skip
NAVEGADOR = next((p for exe in (r"BraveSoftware\Brave-Browser\Application\brave.exe", r"Google\Chrome\Application\chrome.exe",
                              r"Microsoft\Edge\Application\msedge.exe")
                  for p in (Path(pasta, exe) for pasta in _PASTAS if pasta) if p.is_file()), None)  # fmt: skip
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NAVEGADOR is None or NODE is None, reason="sem Brave, Chrome nem Edge, ou sem Node, nesta máquina")
if NAVEGADOR is not None and NODE is not None:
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
    edge = subprocess.Popen([str(NAVEGADOR), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={perfil}",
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
        assert porta, "o navegador não abriu a porta de depuração"
        ws = None
        for _ in range(100):
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/list", timeout=5) as r:
                abas = [x for x in json.load(r) if x.get("type") == "page" and x.get("url", "").startswith("http://127.0.0.1")]
            if abas:
                ws = abas[0]["webSocketDebuggerUrl"]
                break
            time.sleep(0.1)
        assert ws, "a aba do observa não apareceu no navegador"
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
    assert js(p, 'document.getElementById("tm-lote").textContent') == "Fase 1 · Sprint 3 · só leitura"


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
    esperar(p, 'document.getElementById("tm-lote").textContent==="Fase 1 · Sprint 4 · só leitura"')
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


# ── a faixa da ponte (docs\planejamento\ponte_rascunho.html): fixa entre a barra e o log, por cima dele, com o bondinho
FX = 'document.getElementById("tm-fx")'
CAIXAS = ('(()=>{const r=e=>e.getBoundingClientRect(),f=document.getElementById("tm-fx"),l=document.getElementById("tm-li"),'
          'b=document.querySelector("#aba-terminal .tm-br"),g=l.querySelector(".g");'
          'return{fx:[r(f).top,r(f).bottom,r(f).left,r(f).right],li:[r(l).top,r(l).left,r(l).left+l.clientLeft+l.clientWidth],'
          'br:r(b).bottom,barra:l.offsetWidth-l.clientWidth,g:g?r(g).top:null,topo:l.scrollTop}})()')
X_BONDE = 'new DOMMatrix(getComputedStyle(document.querySelector("#tm-fx .bd")).transform).m41'


def test_a_faixa_da_ponte_no_lugar_e_fora_do_caminho(tela):
    p = tela
    esperar(p, f'{FX}.querySelector(".pt").textContent.includes("╔═╗")')
    c = js(p, CAIXAS)
    assert abs(c["fx"][0] - c["br"]) <= 1 and abs(c["fx"][0] - c["li"][0]) <= 1, c  # logo abaixo da barra, no alto do log
    assert round(c["fx"][1] - c["fx"][0]) == 134 and abs(c["fx"][2] - c["li"][1]) <= 1, c  # a mesma altura do rascunho
    estilo = js(p, f'(()=>{{const f={FX},s=getComputedStyle(f),pt=getComputedStyle(f.querySelector(".pt")),bd=getComputedStyle(f.querySelector(".bd"));'
                   'return[s.position,s.zIndex,s.pointerEvents,s.userSelect,s.backdropFilter,s.backgroundColor,f.getAttribute("aria-hidden"),f.inert,'
                   'f.querySelectorAll("a,button,input,[tabindex]").length,pt.fontSize,pt.lineHeight,pt.color,bd.color,bd.animationName,'
                   f'bd.animationIterationCount,bd.animationTimingFunction,f.querySelector(".bd").innerText.split("\\n")[1]]}})()')  # fmt: skip
    assert estilo == ["absolute", "1", "none", "none", "blur(4px)", "rgba(12, 12, 12, 0.22)", "true", True, 0, "12px", "13px",
                      "rgb(170, 166, 158)", "rgb(217, 119, 87)", "bonde", "infinite", "linear", "▄██████████████████████▄"]  # fmt: skip
    # a mesma velocidade: (largura da faixa + largura do bonde) / 55 px por segundo
    dur = js(p, f'(()=>{{const f={FX};return[parseFloat(f.style.getPropertyValue("--dur")),(f.clientWidth+f.querySelector(".bd").offsetWidth)/55,'
                'parseFloat(f.style.getPropertyValue("--fim")),f.clientWidth]})()')
    assert abs(dur[0] - dur[1]) <= 0.06 and dur[2] == dur[3], dur
    # fora da seleção: selecionar a página inteira não leva nenhum caractere da ponte nem do bonde
    sel = js(p, '(()=>{const s=getSelection();s.removeAllRanges();s.selectAllChildren(document.body);const t=s.toString();s.removeAllRanges();return t})()')
    assert "Comando(git log --merges -3)" in sel and not any(ch in sel for ch in "═╔║▄█~")
    # com o log no topo, a primeira linha fica inteira abaixo da faixa
    js(p, 'document.getElementById("tm-li").scrollTop=0')
    c = js(p, CAIXAS)
    assert c["topo"] == 0 and c["g"] >= c["fx"][1], c


def _bonde_anda(p, movimento: str) -> dict:
    """Numa conexão só (a emulação vale enquanto ela está aberta): o x do bonde agora e 600 ms depois; e a volta ao começo."""
    conta = (f'new Promise(ok=>{{const a=document.querySelector("#tm-fx .bd").getAnimations()[0],x0={X_BONDE};'
             f'setTimeout(()=>{{const x1={X_BONDE},d=a.effect.getComputedTiming().duration;a.currentTime=d-50;const fim={X_BONDE};'
             f'a.currentTime=d+50;const volta={X_BONDE};ok({{reduz:matchMedia("(prefers-reduced-motion: reduce)").matches,estado:a.playState,'
             f'sempre:a.effect.getComputedTiming().iterations===Infinity,x0,x1,fim,volta,largura:{FX}.clientWidth,bonde:document.querySelector("#tm-fx .bd").offsetWidth}})}},600)}})')  # fmt: skip
    r = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": movimento}]}], _avaliar(conta)])
    return r[-1]["result"]["value"]


@pytest.mark.parametrize("movimento", ["no-preference", "reduce"])
def test_o_bondinho_anda_da_esquerda_para_a_direita_e_volta_ao_comeco(tela, movimento):
    """Sem lote rodando também (a execução do teste só fala), e com o Windows pedindo menos animações: a regra do olho."""
    p = tela
    esperar(p, f'{FX}.querySelector(".bd").getAnimations().length===1')
    r = _bonde_anda(p, movimento)
    assert r["reduz"] is (movimento == "reduce") and r["estado"] == "running" and r["sempre"] is True, r
    assert r["x1"] > r["x0"], r  # anda para a direita
    assert r["largura"] - 5 <= r["fim"] <= r["largura"], r  # no fim da volta, sai pela direita
    assert -r["bonde"] <= r["volta"] < -r["bonde"] + 5, r  # e recomeça fora, à esquerda


def test_a_roda_em_cima_da_faixa_rola_o_log(tela):
    p = tela
    _mais(p["pasta"], [_ev("texto", f"fala número {i}") for i in range(120)])
    esperar(p, f"{N_LINHAS}===123")
    esperar(p, 'document.getElementById("tm-seguir").checked')
    meio = js(p, f'(()=>{{const b={FX}.getBoundingClientRect(),x=b.x+b.width/2,y=b.y+b.height/2;'
                 'return[x,y,document.getElementById("tm-li").contains(document.elementFromPoint(x,y))]})()')
    assert meio[2] is True  # o mouse passa pela faixa e chega ao log
    antes = js(p, 'document.getElementById("tm-li").scrollTop')
    cdp(p, [["Input.dispatchMouseEvent", {"type": "mouseWheel", "x": meio[0], "y": meio[1], "deltaX": 0, "deltaY": -1500}]])
    esperar(p, '!document.getElementById("tm-seguir").checked')
    assert js(p, 'document.getElementById("tm-li").scrollTop') < antes


def test_a_faixa_nao_cobre_a_barra_de_rolagem_que_aparece_depois(tela):
    p = tela
    c = js(p, CAIXAS)
    assert c["barra"] == 0 and abs(c["fx"][3] - c["li"][2]) <= 1, c  # sem barra ainda: a faixa vai até a borda
    _mais(p["pasta"], [_ev("texto", f"fala número {i}") for i in range(120)])
    esperar(p, f"{N_LINHAS}===123")
    esperar(p, 'document.getElementById("tm-li").offsetWidth-document.getElementById("tm-li").clientWidth>0')
    esperar(p, f'(()=>{{const c={CAIXAS};return Math.abs(c.fx[3]-c.li[2])<=1}})()')
    c = js(p, CAIXAS)
    assert c["barra"] > 0 and c["fx"][3] <= c["li"][2] + 0.5, c
    # e a primeira linha, com o log no topo, ainda inteira abaixo da faixa
    js(p, 'document.getElementById("tm-li").scrollTop=0')
    c = js(p, CAIXAS)
    assert c["g"] >= c["fx"][1], c


LARGURA = (f'new Promise(ok=>setTimeout(()=>{{const f={FX},pt=f.querySelector(".pt"),l1=pt.textContent.split("\\n")[0],'
           'w=pt.getBoundingClientRect().width/l1.length;ok({doc:document.documentElement.scrollWidth<=innerWidth,dir:f.getBoundingClientRect().right<=innerWidth,'
           'fx:f.clientWidth,linha:l1.length*w,w,fim:parseFloat(f.style.getPropertyValue("--fim")),torres:(l1.match(/╔═╗/g)||[]).length})},400))')


@pytest.mark.parametrize("largura", [1280, 600, 390])
def test_a_ponte_se_redesenha_na_largura_sem_rolagem_para_o_lado(tela, largura):
    p = tela
    r = cdp(p, [["Emulation.setDeviceMetricsOverride", {"width": largura, "height": 800, "deviceScaleFactor": 1, "mobile": False}],
                _avaliar(LARGURA)])[-1]["result"]["value"]  # fmt: skip
    assert r["doc"] and r["dir"], r
    assert r["fim"] == r["fx"] and r["fx"] <= r["linha"] <= r["fx"] + 2 * r["w"] + 0.5, r  # a ponte ocupa a faixa inteira
    assert r["torres"] >= 1, r


def test_a_ponte_aparece_quando_a_aba_abre_depois(tela):
    p = tela
    js(p, 'location.hash="#ciclo"')
    js(p, "location.reload()")
    esperar(p, 'document.readyState==="complete"&&!document.getElementById("aba-ciclo").hidden', 20000)
    js(p, "new Promise(ok=>setTimeout(ok,500))")
    assert js(p, f'[{FX}.clientWidth,{FX}.querySelector(".pt").textContent]') == [0, ""]  # fechada: nada desenhado
    js(p, 'location.hash="#terminal"')
    esperar(p, f'{FX}.querySelector(".pt").textContent.includes("╔═╗")')
    r = js(p, LARGURA)
    assert r["fim"] == r["fx"] > 0 and r["fx"] <= r["linha"] <= r["fx"] + 2 * r["w"] + 0.5, r


# ── A tela de exemplo do README (docs\telas\terminal.html), aberta do arquivo, sem servidor ──

TELA_EXEMPLO = RAIZ / "docs" / "telas" / "terminal.html"

# Numa conexão só: liga os avisos, recarrega a página (os erros do carregamento chegam como eventos), espera o fim do
# carregamento e mais 2 s, e mede o bondinho e o log de exemplo. Devolve a medida e os erros vistos.
ABRIR_EXEMPLO = r"""
const {ws}=JSON.parse(require("fs").readFileSync(0,"utf8"));
const s=new WebSocket(ws);let id=0;const espera={},erros=[];
const prazo=setTimeout(()=>{console.error("sem resposta do navegador");process.exit(3)},45000);
const manda=(m,p)=>new Promise(ok=>{id++;espera[id]=ok;s.send(JSON.stringify({id,method:m,params:p||{}}))});
let carregou;const carregada=new Promise(ok=>carregou=ok);
s.onmessage=e=>{const d=JSON.parse(e.data);
 if(d.id&&espera[d.id]){espera[d.id](d.result??d);delete espera[d.id];return}
 if(d.method==="Page.loadEventFired")carregou();
 if(d.method==="Runtime.exceptionThrown")erros.push("exceção: "+(d.params.exceptionDetails.exception?.description||d.params.exceptionDetails.text));
 if(d.method==="Runtime.consoleAPICalled"&&["error","assert"].includes(d.params.type))erros.push("console: "+d.params.args.map(a=>a.value??a.description).join(" "));
 if(d.method==="Log.entryAdded"&&d.params.entry.level==="error")erros.push("log: "+d.params.entry.text)};
s.onerror=e=>{console.error(String(e.message||e));process.exit(2)};
s.onopen=async()=>{
 await manda("Page.enable");await manda("Runtime.enable");await manda("Log.enable");
 await manda("Page.reload",{ignoreCache:true});await carregada;
 await new Promise(ok=>setTimeout(ok,2000));
 const r=await manda("Runtime.evaluate",{awaitPromise:true,returnByValue:true,expression:`new Promise(ok=>{
  const b=document.querySelector("#fx .bd"),x=()=>new DOMMatrix(getComputedStyle(b).transform).m41,a=b.getAnimations(),x0=x(),n0=document.querySelectorAll("#li .g").length;
  setTimeout(()=>ok({protocolo:location.protocol,animacoes:a.length,estado:a[0]&&a[0].playState,nome:getComputedStyle(b).animationName,
   x0,x1:x(),n0,n1:document.querySelectorAll("#li .g").length,torres:(document.querySelector("#fx .pt").textContent.match(/╔═╗/g)||[]).length,
   bonde:b.innerText.split("\\n")[1],lado:document.documentElement.scrollWidth<=innerWidth}),1700)})`});
 clearTimeout(prazo);process.stdout.write(JSON.stringify({medida:r.result&&r.result.value,resposta:r,erros}));s.close();process.exit(0)};
"""


@pytest.fixture()
def exemplo(tmp_path):
    perfil = tmp_path / "edge"
    edge = subprocess.Popen([str(NAVEGADOR), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={perfil}",
                             "--no-first-run", "--disable-extensions", "--window-size=1280,900", TELA_EXEMPLO.as_uri()],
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
        assert porta, "o navegador não abriu a porta de depuração"
        ws = None
        for _ in range(100):
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/list", timeout=5) as r:
                abas = [x for x in json.load(r) if x.get("type") == "page" and x.get("url", "").startswith("file:")]
            if abas:
                ws = abas[0]["webSocketDebuggerUrl"]
                break
            time.sleep(0.1)
        assert ws, "a aba da tela de exemplo não apareceu no navegador"
        yield ws
    finally:
        edge.kill()
        try:
            edge.wait(timeout=40)
        except subprocess.TimeoutExpired:
            pass


def test_a_tela_de_exemplo_do_readme_abre_sem_erro_com_o_bondinho_andando(exemplo):
    """O arquivo local (o endereço público só responde depois do envio): sem erro, o bonde anda e o log de exemplo cresce."""
    r = subprocess.run([NODE, "-e", ABRIR_EXEMPLO], input=json.dumps({"ws": exemplo}), capture_output=True, text=True,
                       encoding="utf-8", timeout=60, check=False)  # fmt: skip
    assert r.returncode == 0, r.stderr
    saida = json.loads(r.stdout)
    assert saida["erros"] == [], saida["erros"]
    m = saida["medida"]
    assert m, saida["resposta"]
    assert m["protocolo"] == "file:" and m["animacoes"] == 1 and m["estado"] == "running" and m["nome"] == "bonde", m
    assert m["x1"] > m["x0"], m  # o bondinho anda para a direita
    assert m["bonde"] == "▄██████████████████████▄" and m["torres"] >= 1 and m["lado"], m
    assert m["n0"] >= 24 and m["n1"] > m["n0"], m  # o log de exemplo anda sozinho
