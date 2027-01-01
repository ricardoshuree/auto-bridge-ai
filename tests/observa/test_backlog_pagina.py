"""A aba Backlog com a página servida de verdade (o quadro, o detalhe do card e a busca).

Teste por risco: o observa de verdade (http.server) numa porta livre, sobre um quadro de mentira em pasta temporária
(nunca o do modelo), e o navegador sem janela dirigido pelo protocolo de depuração (Node, com o cdp_avaliar.mjs). Confere:
"<projeto> · Backlog" no título e na aba do navegador; as colunas do quadro, também as próprias; card com HTML no
título, na descrição e no nome da coluna, sempre escapado; busca; detalhe ao clicar, com especificação, bilhete,
custo e testes; a atualização não perde o card aberto nem a busca; muitos cards numa coluna: a página rola, sem
cortar; sem quadro; claro e escuro; 1280 e 600; só teclado. Sem Brave, Chrome nem Edge, ou sem Node, o teste é pulado (com o motivo).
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

import observa  # noqa: E402

# o navegador dos testes de página, sem janela e com um perfil temporário próprio (--user-data-dir): o Brave, o
# Chrome ou o Edge, o primeiro que houver (quem baixa o método pode ter só um deles)
_PASTAS = [os.environ.get(v) or d for v, d in (("ProgramFiles", r"C:\Program Files"), ("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                                               ("LOCALAPPDATA", ""))]  # fmt: skip
NAVEGADOR = next((p for exe in (r"BraveSoftware\Brave-Browser\Application\brave.exe", r"Google\Chrome\Application\chrome.exe",
                              r"Microsoft\Edge\Application\msedge.exe")
                  for p in (Path(pasta, exe) for pasta in _PASTAS if pasta) if p.is_file()), None)  # fmt: skip
NODE = shutil.which("node")
CDP = Path(__file__).resolve().parent / "cdp_avaliar.mjs"

pytestmark = pytest.mark.skipif(NAVEGADOR is None or NODE is None, reason="sem Brave, Chrome nem Edge, ou sem Node, nesta máquina")

PROJETO = 'Meu <b>projeto</b> & "aspas"'
COLUNAS = '["A fazer", "Especificar", "Em execução", "Em teste", "Entregue"]'
BILHETE = """🟪 BILHETE · Claude do chat → Claude Code
Fase: 2 · Lote: 1
Card: TASK-7

Assunto: x
DET: DET-02 v0.3 <script>

ITENS (mensagem "Fase 2 · Lote 1 · item k/3: <resumo>")

1. Um
2. Dois · card: TASK-7
3. Três · card: TASK-7

FIM DO BILHETE

---
"""


def _card(pasta: Path, nome: str, id_: str, titulo: str, status: str, extra: str = "", corpo: str = "") -> None:
    arq = pasta / "tasks" / nome
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text("\n".join(["---", f"id: {id_}", f"title: {json.dumps(titulo, ensure_ascii=False)}",
                              f"status: {json.dumps(status, ensure_ascii=False)}", *[x for x in extra.split("\n") if x],
                              "---", "", corpo]), encoding="utf-8")  # fmt: skip


def _placar(notas: Path) -> None:
    pid = "20261224-100000-aaaaaa"
    dados = {"execucao": {"id": pid, "etapa": "Fase 2", "lote": "1", "inicio": "2026-12-24T10:00:00-03:00",
                          "fim": "2026-12-24T10:30:00-03:00", "estado": "terminado"},
             "lote": {"custo_usd_equivalente": 2.0},
             "itens": [{"item": 1, "custo_usd": 0.5}, {"item": 2, "custo_usd": 0.75}, {"item": 3, "custo_usd": 0.65}],
             "testes": [{"resumo": "2 failed, 46 passed", "erro": False, "hora": "2026-12-24T10:20:00-03:00"},
                        {"resumo": "48 passed in 3s", "erro": False, "hora": "2026-12-24T10:28:00-03:00"}]}  # fmt: skip
    (notas / "placares" / f"{pid}.json").write_text(json.dumps(dados), encoding="utf-8")


def _abrir(tmp_path: Path, quadro: Path | None, url_hash: str = "#backlog"):
    notas = tmp_path / "ab" / "bridge-notes"
    (notas / "placares").mkdir(parents=True, exist_ok=True)
    (notas / "ponte.md").write_text("# ponte\n\n" + BILHETE, encoding="utf-8")
    (notas / "andamento.md").write_text("# andamento\n", encoding="utf-8")
    _placar(notas)
    import html as html_mod

    pagina = observa.PAGINA.read_text(encoding="utf-8").replace(observa.MARCA_PROJETO, html_mod.escape(PROJETO))
    ob = observa.Observa(notas, pagina.encode("utf-8"), projeto=PROJETO, quadro_pasta=quadro,
                         raiz_projeto=quadro.parent if quadro else None)  # fmt: skip
    srv = observa.criar_servidor(ob, 0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    perfil = tmp_path / "edge"
    url = f"http://127.0.0.1:{srv.server_port}/{url_hash}"
    edge = subprocess.Popen([str(NAVEGADOR), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={perfil}",
                             "--no-first-run", "--disable-extensions", "--window-size=1280,900", url],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # fmt: skip
    porta = None
    for _ in range(150):
        arq_porta = perfil / "DevToolsActivePort"
        try:
            texto = arq_porta.read_text() if arq_porta.is_file() else ""
        except OSError:
            texto = ""
        if texto.strip():
            porta = int(texto.split()[0])
            break
        time.sleep(0.1)
    ws = None
    for _ in range(100 if porta else 0):
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/list", timeout=5) as r:
            abas = [x for x in json.load(r) if x.get("type") == "page" and x.get("url", "").startswith("http://127.0.0.1")]
        if abas:
            ws = abas[0]["webSocketDebuggerUrl"]
            break
        time.sleep(0.1)
    return {"srv": srv, "edge": edge, "ws": ws, "ob": ob, "quadro": quadro}


def _fechar(p: dict) -> None:
    p["edge"].kill()
    try:
        p["edge"].wait(timeout=40)
    except subprocess.TimeoutExpired:  # o navegador sem janela às vezes demora a sair; o perfil é temporário
        pass
    p["srv"].shutdown()
    p["srv"].server_close()


@pytest.fixture()
def quadro_mentira(tmp_path) -> Path:
    q = tmp_path / "projeto" / "backlog"
    q.mkdir(parents=True)
    (q / "config.yml").write_text(f"statuses: {COLUNAS}\n", encoding="utf-8")
    _card(q, "task-7 - Cadastro.md", "TASK-7", 'Cadastro <img src=x onerror="window.XSS=1">', "Em execução",
          "priority: high\nassignee:\n  - '@dono'",
          "## Description\n\n<!-- SECTION:DESCRIPTION:BEGIN -->\nLinha 1 <script>window.XSS=2</script>\nLinha 2\n"
          "<!-- SECTION:DESCRIPTION:END -->\n")  # fmt: skip
    _card(q, "task-9 - Filtro.md", "TASK-9", "Filtro por período", "Especificar", "priority: medium")
    _card(q, "task-3 - Coluna.md", "TASK-3", "Em coluna própria", "<i>Revisão</i>")
    return q


@pytest.fixture()
def pagina(tmp_path, quadro_mentira):
    p = _abrir(tmp_path, quadro_mentira)
    try:
        assert p["ws"], "a aba do observa não apareceu no navegador"
        # o endereço aparece na lista antes de a página carregar: até lá, a aba é o documento vazio inicial (onde o
        # localStorage é negado); espera a página do observa carregar, como no test_onde_pagina
        esperar(p, 'location.protocol==="http:"&&document.readyState==="complete"', 20000)
        yield p
    finally:
        _fechar(p)


sys.path.insert(0, str(Path(__file__).resolve().parent))
# a mesma espera dos outros testes de página: resposta do navegador sem "result" conta como "ainda não", dentro do
# prazo; no fim do prazo, a falha mostra a resposta crua
from test_configuracoes_pagina import esperar, js  # noqa: E402


SEQUENCIA = r"""
const {ws,cmds}=JSON.parse(require("fs").readFileSync(0,"utf8"));
const s=new WebSocket(ws);let id=0;const out=[];
const prazo=setTimeout(()=>{console.error("sem resposta do navegador");process.exit(3)},30000);
function next(){if(id>=cmds.length){clearTimeout(prazo);process.stdout.write(JSON.stringify(out));s.close();process.exit(0)}
 const [m,p]=cmds[id];id++;s.send(JSON.stringify({id,method:m,params:p||{}}))}
s.onopen=()=>next();
s.onmessage=e=>{const d=JSON.parse(e.data);if(d.id!==id)return;out.push(d.result??d);next()};
s.onerror=e=>{console.error(String(e.message||e));process.exit(2)};
"""


def cdp(p: dict, cmds: list) -> list:
    r = subprocess.run([NODE, "-e", SEQUENCIA], input=json.dumps({"ws": p["ws"], "cmds": cmds}), capture_output=True,
                       text=True, encoding="utf-8", timeout=60, check=False)  # fmt: skip
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _tecla(nome: str, codigo: int) -> list:
    """A tecla como o teclado manda; o Enter leva o texto, que é o que faz o botão virar clique."""
    descer = {"type": "keyDown", "text": "\r"} if nome == "Enter" else {"type": "rawKeyDown"}
    return [["Input.dispatchKeyEvent", {**descer, "key": nome, "code": nome, "windowsVirtualKeyCode": codigo}],
            ["Input.dispatchKeyEvent", {"type": "keyUp", "key": nome, "code": nome, "windowsVirtualKeyCode": codigo}]]  # fmt: skip


def _avaliar(expressao: str) -> list:
    return ["Runtime.evaluate", {"expression": expressao, "awaitPromise": True, "returnByValue": True}]


PRONTO = 'document.querySelectorAll("#bk-kb .bk-cd").length===3'
CLICA = '(id=>{[...document.querySelectorAll("#bk-kb [data-id]")].find(b=>b.dataset.id===id).click();return true})'


def test_titulo_colunas_e_card_com_html_escapado(pagina):
    p = pagina
    esperar(p, PRONTO)
    r = js(p, """({titulo:document.title,h2:document.getElementById("bk-titulo").textContent,
        aba:document.querySelector('nav a.on').textContent,ordem:[...document.querySelectorAll('nav a')].map(a=>a.firstChild.textContent),
        colunas:[...document.querySelectorAll('#bk-kb .bk-cl h3 > span:first-child')].map(s=>s.textContent),
        xss:window.XSS===undefined,imgs:document.querySelectorAll('#aba-backlog img,#aba-backlog script,#aba-backlog i').length,
        card7:[...document.querySelectorAll('#bk-kb [data-id]')].find(b=>b.dataset.id==="TASK-7").innerText,
        sub:document.getElementById("bk-sub").textContent})""")
    assert r["titulo"] == f"{PROJETO} · Backlog" and r["h2"] == f"{PROJETO} · Backlog", r
    assert r["aba"] == "Backlog" and r["ordem"] == ["Ao vivo", "Ciclo", "Terminal", "Trilha", "Métricas", "Backlog", "Configurações", "Upgrade"]
    assert r["colunas"] == ["A fazer", "Especificar", "Em execução", "Em teste", "Entregue",
                            "<i>Revisão</i>fora das colunas do quadro"], r  # fmt: skip
    assert r["xss"] is True and r["imgs"] == 0, r
    assert 'Cadastro <img src=x onerror="window.XSS=1">' in r["card7"] and "TASK-7 · alta" in r["card7"]
    assert "✓ 48 passed in 3s" in r["card7"]  # a última rodada do lote
    assert "3 itens" in r["sub"] and "só leitura" in r["sub"]


def test_detalhe_ao_clicar_com_especificacao_bilhete_custo_e_testes(pagina):
    p = pagina
    esperar(p, PRONTO)
    js(p, f'{CLICA}("TASK-7")')
    texto = esperar(p, '!document.getElementById("bk-dt").hidden && document.getElementById("bk-dt").innerText')
    for trecho in ("TASK-7 · Cadastro <img", "Em execução", "alta", "@dono", "DET-02 v0.3 <script>",
                   "Fase 2 · Sprint 1 · tarefas 2 e 3", "US$ 1,40", "✓ 48 passed in 3s", "Linha 1 <script>window.XSS=2</script>\nLinha 2"):  # fmt: skip
        assert trecho in texto, (trecho, texto)
    assert js(p, "window.XSS===undefined") is True
    assert js(p, '[...document.querySelectorAll("#bk-kb [aria-pressed=true]")].map(b=>b.dataset.id)') == ["TASK-7"]
    js(p, f'{CLICA}("TASK-9")')
    texto = esperar(p, 'document.getElementById("bk-dt").innerText.includes("TASK-9")&&document.getElementById("bk-dt").innerText')
    assert "nenhum bilhete cita este item" in texto and "média" in texto


def test_busca_e_atualizacao_sem_perder_o_card_aberto_nem_a_busca(pagina):
    p = pagina
    esperar(p, PRONTO)
    js(p, f'{CLICA}("TASK-7")')
    js(p, '(()=>{const e=document.getElementById("bk-busca");e.focus();e.value="cadas";e.dispatchEvent(new Event("input",{bubbles:true}));return true})()')
    assert js(p, '[...document.querySelectorAll("#bk-kb [data-id]")].map(b=>b.dataset.id)') == ["TASK-7"]
    # um card novo no quadro: a próxima atualização (5 s) traz o card, e a busca e o detalhe ficam
    _card(p["quadro"], "task-12 - Cadastro-novo.md", "TASK-12", "Cadastro de fornecedor", "A fazer")
    esperar(p, '[...document.querySelectorAll("#bk-kb [data-id]")].length===2', prazo_ms=12000)
    r = js(p, """({busca:document.getElementById("bk-busca").value,foco:document.activeElement.id,
        aberto:document.getElementById("bk-dt").innerText.includes("TASK-7"),hidden:document.getElementById("bk-dt").hidden})""")
    assert r == {"busca": "cadas", "foco": "bk-busca", "aberto": True, "hidden": False}, r


def test_muitos_cards_numa_coluna_a_pagina_rola_sem_cortar(tmp_path, quadro_mentira):
    for k in range(40, 100):
        _card(quadro_mentira, f"task-{k}.md", f"TASK-{k}", f"Card número {k} com um título comprido para quebrar", "A fazer")
    p = _abrir(tmp_path, quadro_mentira)
    try:
        esperar(p, 'document.querySelectorAll("#bk-kb .bk-cd").length===63')
        r = js(p, """(()=>{const c=document.querySelector('#bk-kb .bk-cl'),u=[...c.querySelectorAll('.bk-cd')].pop(),s=getComputedStyle(c);
            return {altura:document.documentElement.scrollHeight>innerHeight,cl:s.overflowY,mh:s.maxHeight,
                    ultimo:u.getBoundingClientRect().bottom<=c.getBoundingClientRect().bottom+0.5,conta:c.querySelector('h3 .sub').textContent}})()""")
        assert r == {"altura": True, "cl": "visible", "mh": "none", "ultimo": True, "conta": "60"}, r
    finally:
        _fechar(p)


def test_sem_quadro_diz_como_criar(tmp_path):
    p = _abrir(tmp_path, tmp_path / "nao-existe")
    try:
        texto = esperar(p, 'document.getElementById("bk-kb").innerText.includes("não tem quadro")&&document.getElementById("bk-kb").innerText')
        assert 'peça no chat: "crie o quadro do projeto"' in texto and f"{PROJETO} · Backlog" in texto
        assert js(p, "document.title") == f"{PROJETO} · Backlog"
    finally:
        _fechar(p)


def test_titulo_das_outras_abas_tem_o_projeto(tmp_path, quadro_mentira):
    p = _abrir(tmp_path, quadro_mentira, "#placar")
    try:
        esperar(p, 'document.title.length>0 && !document.title.startsWith("observa · __")')
        assert js(p, "document.title").endswith(PROJETO)
        js(p, 'location.hash="#backlog",true')
        esperar(p, f'document.title==={json.dumps(PROJETO + " · Backlog")}')
        js(p, 'location.hash="#ciclo",true')
        esperar(p, f'document.title!=={json.dumps(PROJETO + " · Backlog")} && document.title.endsWith({json.dumps(PROJETO)})')
    finally:
        _fechar(p)


def test_so_teclado_abre_e_fecha_o_detalhe(pagina):
    p = pagina
    esperar(p, PRONTO)
    r = cdp(p, [_avaliar('document.getElementById("bk-busca").focus(),document.activeElement.id'),
                *_tecla("Tab", 9),
                _avaliar("document.activeElement.dataset.id"),
                *_tecla("Enter", 13),
                _avaliar('new Promise(ok=>setTimeout(()=>ok([document.getElementById("bk-dt").hidden,document.activeElement.dataset.id]),300))'),
                *_tecla("Escape", 27),
                _avaliar('new Promise(ok=>setTimeout(()=>ok(document.getElementById("bk-dt").hidden),300))')])  # fmt: skip
    valores = [x["result"]["value"] for x in r if isinstance(x, dict) and "value" in x.get("result", {})]
    assert valores == ["bk-busca", "TASK-9", [False, "TASK-9"], True], valores


@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("largura", [1280, 600])
def test_tema_e_largura(pagina, tema, largura):
    p = pagina
    esperar(p, PRONTO)
    js(p, f'{CLICA}("TASK-7")')
    medir = """new Promise(ok=>setTimeout(()=>{const cls=[...document.querySelectorAll('#bk-kb .bk-cl')].map(c=>c.getBoundingClientRect()),
      t=document.querySelector('#bk-kb .bk-t');
      ok({fundo:getComputedStyle(document.body).backgroundColor,coluna:getComputedStyle(document.querySelector('#bk-kb .bk-cl')).backgroundColor,
          teste:getComputedStyle(t).color,sobra:document.documentElement.scrollWidth-innerWidth,largura:innerWidth,
          umaPorLinha:cls.every((r,i)=>i===0||r.top>cls[i-1].top),lado:cls[1].top===cls[0].top})},300))"""
    r = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema}]}],
                ["Emulation.setDeviceMetricsOverride", {"width": largura, "height": 900, "deviceScaleFactor": 1, "mobile": False}],
                _avaliar(medir)])[-1]["result"]["value"]  # fmt: skip
    escuro = tema == "dark"
    assert r["largura"] == largura and r["sobra"] <= 0, r
    assert (r["fundo"] == "rgb(20, 23, 29)") is escuro, r
    assert r["coluna"] == ("rgb(37, 42, 51)" if escuro else "rgb(236, 239, 244)"), r
    assert r["teste"] == "rgb(47, 158, 91)", r  # ✓ na cor de ok
    if largura == 600:
        assert r["umaPorLinha"] is True, r
    else:
        assert r["lado"] is True, r
