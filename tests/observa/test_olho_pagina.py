"""O olho no ícone da aba do observa, com a página servida de verdade e o navegador sem janela.

Teste por risco: o observa de verdade (http.server) numa porta livre, sobre uma pasta de notas temporária (com ou sem
uma execução rodando, escrita pelo teste), e o navegador sem janela dirigido pelo protocolo de depuração (Node). Os tempos
vêm de um relógio acelerado (OLHO.ritmo), não de esperas longas. Cada imagem do ícone é lida de volta em pixels: o
olho aberto tem o branco do olho; a pálpebra fechada, não; a íris tem a cor da situação. Riscos: o ícone parado;
uma cor errada; o olho parado com o Windows pedindo menos animações; o worker recusado ou mudo; dois ciclos ou um
canvas novo a cada desenho; um erro no desenho parando a atualização da página.
Sem Brave, Chrome nem Edge, ou sem Node, o teste é pulado (com o motivo).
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
from datetime import datetime, timedelta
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

pytestmark = pytest.mark.skipif(NAVEGADOR is None or NODE is None, reason="sem Brave, Chrome nem Edge, ou sem Node, nesta máquina")

ID = "20261225-000000-abc123"
COR = {"run": (0x2D, 0x6F, 0xD6), "warn": (0xD9, 0x92, 0x0F), "err": (0xCF, 0x3B, 0x3B), "ok": (0x2F, 0x9E, 0x5B),
       "none": (0x7D, 0x84, 0x96)}  # fmt: skip

# Vários comandos do CDP numa conexão só (a emulação vale enquanto a conexão está aberta); junta os erros do console.
SEQUENCIA = r"""
const {ws,cmds}=JSON.parse(require("fs").readFileSync(0,"utf8"));
const s=new WebSocket(ws);let id=0;const out=[],erros=[];
const prazo=setTimeout(()=>{console.error("sem resposta do navegador");process.exit(3)},60000);
function next(){if(id>=cmds.length){clearTimeout(prazo);process.stdout.write(JSON.stringify({out,erros}));s.close();process.exit(0)}
 const [m,p]=cmds[id];id++;s.send(JSON.stringify({id,method:m,params:p||{}}))}
s.onopen=()=>next();
s.onmessage=e=>{const d=JSON.parse(e.data);
 if(d.method==="Log.entryAdded"&&d.params.entry.level==="error")erros.push(d.params.entry.text);
 if(d.method==="Runtime.exceptionThrown")erros.push(JSON.stringify(d.params.exceptionDetails.exception||d.params.exceptionDetails.text));
 if(d.method==="Runtime.consoleAPICalled"&&d.params.type==="error")erros.push("console.error");
 if(d.id!==id)return;out.push(d.result??d);next()};
s.onerror=e=>{console.error(String(e.message||e));process.exit(2)};
"""

# Acelera o relógio do olho e encerra a espera em curso (que começou no ritmo normal).
ACELERA = 'typeof OLHO!=="undefined"&&(OLHO.ritmo=.02,olhoChega(),true)'

# Junta as imagens do ícone por ms milissegundos e lê cada uma em pixels: o branco do olho e a cor de cada situação.
COLETA = """(async ms=>{const ic=document.getElementById("icone"),vistos=new Set([ic.href]);
 const ob=new MutationObserver(()=>vistos.add(ic.href));ob.observe(ic,{attributes:true,attributeFilter:["href"]});
 await new Promise(r=>setTimeout(r,ms));ob.disconnect();return await LER([...vistos])})"""

LER = """(async hrefs=>{const COR=%s,cv=document.createElement("canvas");cv.width=cv.height=32;const g=cv.getContext("2d",{willReadFrequently:true}),res=[];
 for(const h of hrefs){if(!h.startsWith("data:image")){res.push({branco:-1,tinta:0,cores:{}});continue}const im=new Image();im.src=h;await im.decode();g.clearRect(0,0,32,32);g.drawImage(im,0,0);
  const d=g.getImageData(0,0,32,32).data,cores={};let branco=0,tinta=0;for(const k in COR)cores[k]=0;
  for(let i=0;i<d.length;i+=4){if(d[i+3]<200)continue;tinta++;if(d[i]>240&&d[i+1]>240&&d[i+2]>240)branco++;
   for(const k in COR){const c=COR[k];if(Math.abs(d[i]-c[0])<6&&Math.abs(d[i+1]-c[1])<6&&Math.abs(d[i+2]-c[2])<6)cores[k]++}}
  res.push({branco,tinta,cores})}return res})""" % json.dumps(COR)

COLETA = COLETA.replace("LER(", LER + "(")


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


@pytest.fixture()
def abrir(tmp_path, monkeypatch):
    """Devolve abre(rodando, csp, antes): o observa numa porta livre e o navegador sem janela nele. csp troca o cabeçalho
    Content-Security-Policy; antes é um script que roda na página antes do dela."""
    vivos = []

    def abre(rodando: bool = True, csp: str | None = None, antes: str | None = None) -> dict:
        notas = tmp_path / "ab" / "bridge-notes"
        (notas / "placares").mkdir(parents=True)
        (notas / "ponte.md").write_text("# ponte\n", encoding="utf-8")
        (notas / "andamento.md").write_text("# Andamento\n\n## Itens do lote atual (Fase 10 · Lote 7)\n\n- [ ] 1/1 · O olho\n",
                                            encoding="utf-8")  # fmt: skip
        if rodando:
            pasta = notas / "execucoes" / ID
            pasta.mkdir(parents=True)
            inicio = datetime.now().astimezone() - timedelta(minutes=3)
            estado = {"id": ID, "etapa": "Fase 10", "lote": "7", "estado": "rodando", "pid": os.getpid(), "inicio": _iso(inicio)}
            (pasta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
            ev = {"hora": _iso(inicio), "tipo": "entregue", "texto": "Leia o último bilhete"}
            (pasta / "eventos.jsonl").write_text(json.dumps(ev, ensure_ascii=False) + "\n", encoding="utf-8")
        if csp is not None:
            monkeypatch.setitem(observa.CABECALHOS, "Content-Security-Policy", csp)
        monkeypatch.setattr(observa.Pedido, "log_message", lambda self, fmt, *a: None)
        html = observa.PAGINA.read_text(encoding="utf-8").replace(observa.MARCA_PROJETO, "teste")
        srv = observa.criar_servidor(observa.Observa(notas, html.encode("utf-8"), projeto="teste"), 0)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        perfil = tmp_path / "edge"
        edge = subprocess.Popen([str(NAVEGADOR), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={perfil}",
                                 "--no-first-run", "--disable-extensions", "--window-size=1000,700", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # fmt: skip
        vivos.append((edge, srv))
        porta = None
        for _ in range(150):
            try:  # o navegador pode estar gravando o arquivo (PermissionError no Windows): tenta de novo
                arq = perfil / "DevToolsActivePort"
                texto = arq.read_text() if arq.is_file() else ""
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
                abas = [x for x in json.load(r) if x.get("type") == "page"]
            if abas:
                ws = abas[0]["webSocketDebuggerUrl"]
                break
            time.sleep(0.1)
        assert ws, "a aba do navegador não apareceu"
        p = {"ws": ws, "srv": srv}
        cmds = [["Page.enable"]]
        if antes:
            cmds.append(["Page.addScriptToEvaluateOnNewDocument", {"source": antes}])
        cmds.append(["Page.navigate", {"url": f"http://127.0.0.1:{srv.server_port}/#ao-vivo"}])
        cdp(p, cmds)
        # a aba navega para o observa: espera a página carregar (fora do documento vazio inicial), como no test_onde_pagina
        esperar(p, 'location.protocol==="http:"&&document.readyState==="complete"', 20000)
        esperar(p, 'typeof VULT!=="undefined"&&VULT!==null&&document.getElementById("icone").href.startsWith("data:image")')
        return p

    yield abre
    for edge, srv in vivos:
        edge.kill()
        try:
            edge.wait(timeout=40)
        except subprocess.TimeoutExpired:  # o navegador sem janela às vezes demora a sair; o perfil é temporário
            pass
        srv.shutdown()
        srv.server_close()


def cdp(p: dict, cmds: list) -> dict:
    r = subprocess.run([NODE, "-e", SEQUENCIA], input=json.dumps({"ws": p["ws"], "cmds": cmds}), capture_output=True,
                       text=True, encoding="utf-8", timeout=90, check=False)  # fmt: skip
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def js(p: dict, expressao: str, antes: list | None = None, erros: list | None = None):
    """Avalia a expressão (com await) depois dos comandos de antes, na mesma conexão; erros recebe os do console."""
    params = {"expression": expressao, "awaitPromise": True, "returnByValue": True}
    r = cdp(p, [*(antes or []), ["Runtime.evaluate", params]])
    if erros is not None:
        erros.extend(r["erros"])
    saida = r["out"][-1]
    assert "exceptionDetails" not in saida, saida
    assert "result" in saida, f"o navegador respondeu sem o campo result: {json.dumps(saida, ensure_ascii=False)}"
    return saida["result"].get("value")


def esperar(p: dict, condicao: str, prazo_ms: int = 15000):
    """Como nos outros testes de página: resposta sem "result" conta como "ainda não", dentro do prazo; no fim do
    prazo, a falha mostra a resposta crua."""
    fim = time.monotonic() + prazo_ms / 1000
    while True:
        resta = max(int((fim - time.monotonic()) * 1000), 0)
        expressao = f"""new Promise((ok,no)=>{{const t0=Date.now();const f=()=>{{let r;try{{r=({condicao})}}catch(e){{}}
        if(r)return ok(r);if(Date.now()-t0>{resta})return no(new Error("prazo: {condicao.replace('"', "'")}"));
        setTimeout(f,100)}};f()}})"""
        saida = cdp(p, [["Runtime.evaluate", {"expression": expressao, "awaitPromise": True, "returnByValue": True}]])["out"][-1]
        cru = json.dumps(saida, ensure_ascii=False)
        if "result" in saida:
            assert "exceptionDetails" not in saida, f"prazo de {prazo_ms} ms: {condicao}; resposta do navegador: {cru}"
            return saida["result"].get("value")
        assert time.monotonic() < fim, f"prazo de {prazo_ms} ms: {condicao}; última resposta do navegador, sem o campo result: {cru}"
        time.sleep(0.2)


def coleta(p: dict, ms: int, antes: list | None = None, erros: list | None = None) -> list[dict]:
    js(p, ACELERA)
    return js(p, f"{COLETA}({ms})", antes=antes, erros=erros)


def _se_move(imagens: list[dict], cor: str) -> None:
    abertos = [x for x in imagens if x["branco"] > 0]
    fechados = [x for x in imagens if x["branco"] == 0 and x["tinta"] > 0]
    assert len(imagens) >= 3, f"o ícone não se move: {len(imagens)} imagem(ns)"
    assert fechados, "nenhuma imagem com a pálpebra fechada"
    assert abertos, "nenhuma imagem com o olho aberto"
    for x in imagens:
        assert x["cores"][cor] >= 10, (cor, x)


# ── O olho se move, com a cor da situação ────────────────────────────────────


def test_o_olho_pisca_e_olha_com_o_relogio_do_worker(abrir):
    """Antes do olho, o ícone era sempre a mesma bolinha: uma imagem só."""
    p = abrir(rodando=True)
    imagens = coleta(p, 3000)
    _se_move(imagens, "run")
    assert js(p, "OLHO.w!==null&&OLHO.workers===1"), "o worker não assumiu o relógio (worker-src data: no cabeçalho?)"


def test_cada_situacao_tem_a_sua_cor_e_a_atualizacao_volta_a_real(abrir):
    p = abrir(rodando=False)
    for cor in COR:
        imagem = js(p, f'(()=>{{vIconeAba("{cor}");return {LER}([document.getElementById("icone").href])}})()')[0]
        assert imagem["cores"][cor] >= 10, (cor, imagem)
        assert all(imagem["cores"][k] < 3 for k in COR if k != cor), (cor, imagem)
    # sem lote, a atualização de 2 em 2 s devolve o cinza
    js(p, 'vIconeAba("err")')
    esperar(p, 'OLHO.cor==="none"', prazo_ms=5000)


def test_sem_lote_o_olho_cinza_tambem_se_move_mesmo_com_menos_animacoes(abrir):
    p = abrir(rodando=False)
    reduz = ["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]}]
    assert js(p, 'matchMedia("(prefers-reduced-motion: reduce)").matches', antes=[reduz])
    js(p, ACELERA)
    imagens = js(p, f'matchMedia("(prefers-reduced-motion: reduce)").matches&&{COLETA}(3000)', antes=[reduz])
    _se_move(imagens, "none")


# ── O relógio: worker recusado ou mudo ───────────────────────────────────────


def test_worker_recusado_pelo_cabecalho_o_olho_segue_no_relogio_da_pagina(abrir):
    antigo = observa.CABECALHOS["Content-Security-Policy"].replace("worker-src data:; ", "")
    assert "worker" not in antigo
    p = abrir(rodando=True, csp=antigo)
    erros: list = []
    imagens = coleta(p, 3000, antes=[["Log.enable"], ["Runtime.enable"]], erros=erros)
    _se_move(imagens, "run")
    assert js(p, "OLHO.w===null")
    assert len(erros) <= 1, f"erro no console a cada tentativa: {erros}"


def test_worker_mudo_o_olho_segue_no_relogio_da_pagina_sem_erro(abrir):
    mudo = "window.Worker=class{constructor(){window.__workers=(window.__workers||0)+1}postMessage(){}terminate(){}};"
    p = abrir(rodando=True, antes=mudo)
    erros: list = []
    imagens = coleta(p, 3000, antes=[["Log.enable"], ["Runtime.enable"]], erros=erros)
    _se_move(imagens, "run")
    assert js(p, "OLHO.w===null&&window.__workers===1")
    assert erros == []


def test_worker_que_cala_depois_de_assumir_passa_ao_relogio_da_pagina_sem_dois_ciclos(abrir):
    """O worker responde ao teste de partida e depois se cala: a espera dele vence, ele é encerrado e o relógio da
    página assume, com um ciclo só (o ritmo das imagens não dobra)."""
    cala = """window.Worker=class{constructor(){this.fim=false;window.__w=this}
        postMessage(m){if(m<0)setTimeout(()=>this.onmessage&&this.onmessage({data:"ok"}),0)}terminate(){this.fim=true}};"""
    p = abrir(rodando=True, antes=cala)
    esperar(p, "OLHO.w!==null")
    imagens = coleta(p, 4500)
    assert js(p, "OLHO.w===null&&window.__w.fim===true&&OLHO.ciclos===1")
    _se_move(imagens, "run")


# ── Uma animação só, sem vazamento; erro no desenho não para a página ───────


def test_uma_animacao_so_depois_de_varias_atualizacoes_e_nenhum_canvas_novo(abrir):
    p = abrir(rodando=True)
    js(p, """(()=>{window.__cv=0;const ce=document.createElement.bind(document);
        document.createElement=(n,...a)=>{if(String(n).toLowerCase()==="canvas")window.__cv++;return ce(n,...a)};return true})()""")
    u0 = js(p, "VULT")
    js(p, ACELERA)
    for cor in ["warn", "run", "err", "run", "ok", "run"]:
        js(p, f'vIconeAba("{cor}")')
    time.sleep(5)  # pelo menos duas atualizações de 2 em 2 s
    assert js(p, "VULT") != u0
    assert js(p, "OLHO.ciclos===1&&OLHO.workers===1")
    assert js(p, "window.__cv") == 0


def test_erro_no_desenho_do_icone_nao_para_a_atualizacao_da_pagina(abrir):
    p = abrir(rodando=True)
    js(p, ACELERA)
    js(p, """(()=>{window.__td=HTMLCanvasElement.prototype.toDataURL;HTMLCanvasElement.prototype.toDataURL=function(){throw new Error("desenho quebrado")};
        try{vIconeAba("err")}catch(e){};return true})()""")
    # as horas da última atualização em 7 s: a de agora e pelo menos mais duas (a página puxa 2 s depois de cada
    # resposta; com 5 s, uma resposta lenta, sob carga, deixava só duas horas: visto em 31/12/2026)
    horas = js(p, "new Promise(r=>{const s=new Set([VULT]),t=setInterval(()=>s.add(VULT),200);setTimeout(()=>{clearInterval(t);r(s.size)},7000)})")
    assert horas >= 3, f"a atualização da página parou: {horas} hora(s)"
    # o desenho volta: a animação seguiu viva
    js(p, "(HTMLCanvasElement.prototype.toDataURL=window.__td,true)")
    _se_move(coleta(p, 3000), "run")
