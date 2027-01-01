"""O painel do custo e do botão Parar na aba Ao vivo, com a página servida de verdade (custo correndo, aviso e parada).

Teste por risco: o observa de verdade (http.server) numa porta livre, sobre uma pasta de notas temporária com uma
execução simulada (estado.json, eventos.jsonl e custo.json escritos pelo teste; o processo "vivo" é o do próprio
teste), e o navegador sem janela dirigido pelo protocolo de depuração (Node). Cada estado do desenho aprovado:
rodando; passou do aviso (o lote continua); clique em Parar (no fim do
item, agora, não parar); pedida; recado entregue; parado, com o item e o que falta; de outro aparelho; sem custo;
sem aviso. A atualização a cada 2 s não fecha a escolha aberta nem dispara nada; um clique manda um pedido só, também
no clique duplo; recusa e falha de rede deixam a mensagem e o botão volta. Claro e escuro; 1280 e 600 de largura.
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
CDP = Path(__file__).resolve().parent / "cdp_avaliar.mjs"

pytestmark = pytest.mark.skipif(NAVEGADOR is None or NODE is None, reason="sem Brave, Chrome nem Edge, ou sem Node, nesta máquina")

ID = "20261224-000000-abc123"
ANDAMENTO = """# Andamento

## Itens do lote atual (Fase 9 · Lote 2)

- [x] 1/3 · Pendentes no git · 00:01 · ok
- [ ] 2/3 · O freio sai
- [ ] 3/3 · O painel
"""

# Vários comandos do CDP numa conexão só (a emulação de tema e largura vale enquanto a conexão está aberta).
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


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


@pytest.fixture()
def pagina(tmp_path, monkeypatch):
    notas = tmp_path / "ab" / "bridge-notes"
    (notas / "placares").mkdir(parents=True)
    (notas / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (notas / "andamento.md").write_text(ANDAMENTO, encoding="utf-8")
    pasta = notas / "execucoes" / ID
    pasta.mkdir(parents=True)
    inicio = datetime.now().astimezone() - timedelta(minutes=18, seconds=42)
    p = {"notas": notas, "pasta": pasta, "inicio": inicio, "log": []}
    _estado(p)
    eventos = [{"hora": _iso(inicio), "tipo": "entregue", "texto": "Leia o último bilhete"},
               {"hora": _iso(inicio + timedelta(seconds=3)), "tipo": "inicio", "texto": "sessão s", "modelo": "claude-opus-5-5"},
               {"hora": _iso(inicio + timedelta(seconds=9)), "tipo": "texto", "texto": "Vou ler o bilhete."}]  # fmt: skip
    (pasta / "eventos.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in eventos), encoding="utf-8")
    _custo(p, 5.42, 70)
    monkeypatch.setattr(observa.Pedido, "log_message", lambda self, fmt, *a: p["log"].append(fmt % a))
    html = observa.PAGINA.read_text(encoding="utf-8").replace(observa.MARCA_PROJETO, "teste")
    ob = observa.Observa(notas, html.encode("utf-8"), projeto="teste")
    srv = observa.criar_servidor(ob, 0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    perfil = tmp_path / "edge"
    url = f"http://127.0.0.1:{srv.server_port}/#ao-vivo"
    saida_edge = tmp_path / "edge-saida.txt"  # a saída inteira do navegador, para o relatório se o preparo falhar
    t0 = time.monotonic()
    with open(saida_edge, "wb") as saida:
        edge = subprocess.Popen([str(NAVEGADOR), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={perfil}",
                                 "--no-first-run", "--disable-extensions", "--window-size=1280,900", url],
                                stdout=saida, stderr=subprocess.STDOUT)  # fmt: skip
    etapa = "a porta de depuração do navegador (DevToolsActivePort)"
    try:
        try:
            porta = None
            for _ in range(150):
                arq_porta = perfil / "DevToolsActivePort"
                try:  # o navegador pode estar gravando o arquivo (PermissionError no Windows): tenta de novo
                    texto_porta = arq_porta.read_text() if arq_porta.is_file() else ""
                except OSError:
                    texto_porta = ""
                if texto_porta.strip():
                    porta = int(texto_porta.split()[0])
                    break
                time.sleep(0.1)
            assert porta, "o navegador não abriu a porta de depuração"
            etapa = "a aba do observa no navegador (/json/list)"
            ws = None
            for _ in range(100):
                with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/list", timeout=5) as r:
                    abas = [x for x in json.load(r) if x.get("type") == "page" and x.get("url", "").startswith("http://127.0.0.1")]
                if abas:
                    ws = abas[0]["webSocketDebuggerUrl"]
                    break
                time.sleep(0.1)
            assert ws, "a aba do observa não apareceu no navegador"
            p.update(srv=srv, ws=ws, ob=ob)
            etapa = "a página do observa carregada"
            # o endereço aparece na lista antes de a página carregar: até lá, a aba é o documento vazio inicial (onde o
            # localStorage é negado); espera a página do observa carregar, como no test_onde_pagina
            esperar(p, 'location.protocol==="http:"&&document.readyState==="complete"', 20000)
            etapa = "o painel do custo na página (#pn)"
            esperar(p, '!document.getElementById("pn").hidden&&document.querySelector("#pn-v .pval")')
        except Exception as e:  # o preparo não subiu: a mensagem traz tudo o que se viu, sem repetir nem esperar mais
            raise AssertionError(relatorio_do_preparo(etapa, time.monotonic() - t0, e, edge, saida_edge, srv, p["log"])) from e
        yield p
    finally:
        edge.kill()
        try:
            edge.wait(timeout=40)
        except subprocess.TimeoutExpired:  # o navegador sem janela às vezes demora a sair; o perfil é temporário
            pass
        srv.shutdown()
        srv.server_close()


def relatorio_do_preparo(etapa: str, esperou_s: float, erro: BaseException, edge, saida_edge: Path, srv, log: list) -> str:
    """A mensagem do preparo que falhou: a etapa, quanto esperou, o erro, o navegador (se ainda roda e a saída inteira
    dele) e o servidor do observa (se responde e o log inteiro). A causa dos erros de preparo vistos uma vez é
    desconhecida: o que se quer é ver a causa, não esconder a falha."""
    codigo = edge.poll()
    try:
        saida = saida_edge.read_bytes().decode("utf-8", errors="replace")
    except OSError as e:
        saida = f"(não li a saída do navegador: {type(e).__name__}: {e})"
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{srv.server_port}/api/ao-vivo", timeout=5) as r:
            servidor = f"respondeu {r.status} em /api/ao-vivo"
    except Exception as e:  # noqa: BLE001 (relatório: qualquer falha do servidor entra no texto)
        servidor = f"não respondeu em /api/ao-vivo: {type(e).__name__}: {e}"
    return "\n".join([
        f"o preparo da página não subiu: {etapa}, depois de {esperou_s:.1f} s",
        f"erro: {type(erro).__name__}: {erro}",
        f"navegador: {'ainda rodando' if codigo is None else f'saiu com o código {codigo}'}; saída inteira ({len(saida)} caracteres):",
        saida if saida.strip() else "(vazia)",
        f"servidor do observa (porta {srv.server_port}): {servidor}; log inteiro ({len(log)} linhas):",
        "\n".join(log) if log else "(vazio)",
    ])  # fmt: skip


def test_relatorio_do_preparo_traz_a_saida_inteira_e_quanto_esperou(tmp_path):
    """Sem subir nada: o navegador que saiu, a saída dele num arquivo e um servidor que não responde."""
    import socket

    with socket.socket() as s:  # uma porta livre, fechada logo depois: ninguém responde nela
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]
    saida = tmp_path / "edge-saida.txt"
    texto = "".join(f"[{k}] linha do navegador {k}\n" for k in range(300)) + "ERROR:gpu_init.cc falhou\n"
    saida.write_bytes(texto.encode("utf-8"))  # os bytes como o navegador grava
    edge = type("Navegador", (), {"poll": lambda self: 21})()
    srv = type("Srv", (), {"server_port": porta})()
    msg = relatorio_do_preparo("a aba do observa no navegador (/json/list)", 12.34, AssertionError("a aba não apareceu"),
                               edge, saida, srv, ["GET / 200", "GET /api/ao-vivo 200"])  # fmt: skip
    assert msg.startswith("o preparo da página não subiu: a aba do observa no navegador (/json/list), depois de 12.3 s")
    assert "erro: AssertionError: a aba não apareceu" in msg and "navegador: saiu com o código 21" in msg
    assert texto in msg  # a saída inteira, sem corte
    assert f"servidor do observa (porta {porta}): não respondeu em /api/ao-vivo" in msg
    assert msg.endswith("log inteiro (2 linhas):\nGET / 200\nGET /api/ao-vivo 200")
    saida.unlink()
    assert "(não li a saída do navegador" in relatorio_do_preparo("x", 0.0, OSError("y"), edge, saida, srv, [])


def _estado(p: dict, **extra) -> None:
    estado = {"id": ID, "etapa": "Fase 9", "lote": "2", "estado": "rodando", "pid": os.getpid(),
              "inicio": _iso(p["inicio"]), "limites_lote": {"teto_lote_usd": 8}, **extra}  # fmt: skip
    (p["pasta"] / "estado.json").write_text(json.dumps(estado), encoding="utf-8")


def _custo(p: dict, valor, chamadas, **extra) -> None:
    ultima = _iso(datetime.now().astimezone() - timedelta(seconds=3))
    dados = {"custo_usd": valor, "chamadas": chamadas, "ultima_em": ultima, "motivo": None, **extra}
    (p["pasta"] / "custo.json").write_text(json.dumps(dados), encoding="utf-8")


sys.path.insert(0, str(Path(__file__).resolve().parent))
# a mesma espera dos outros testes de página: resposta do navegador sem "result" conta como "ainda não", dentro do
# prazo; no fim do prazo, a falha mostra a resposta crua
from test_configuracoes_pagina import esperar, js  # noqa: E402


def cdp(p: dict, cmds: list) -> list:
    r = subprocess.run([NODE, "-e", SEQUENCIA], input=json.dumps({"ws": p["ws"], "cmds": cmds}), capture_output=True,
                       text=True, encoding="utf-8", timeout=60, check=False)  # fmt: skip
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)



TEXTO = "(id=>document.getElementById(id).innerText)"
CLICA = """(s=>{const b=document.querySelector(s);if(!b)throw new Error("sem "+s);b.click();return true})"""


def _pedidos(p: dict) -> list[str]:
    return [x for x in p["log"] if x.startswith("parada")]


# ── Rodando, passou do aviso, sem custo, sem aviso ───────────────────────────


def test_rodando_mostra_o_custo_o_tempo_as_respostas_e_o_botao(pagina):
    p = pagina
    assert "5,42" in js(p, f'{TEXTO}("pn-v")') and "custo até agora" in js(p, f'{TEXTO}("pn-v")')
    t = js(p, f'{TEXTO}("pn-t")')
    assert "rodando" in t and "70 respostas do modelo" in t and "última às" in t and "aviso US$ 8,00" in t
    assert js(p, 'document.querySelector("#pn-bt .parar").textContent') == "Parar"
    assert js(p, 'document.getElementById("pn").className') == "card pn"
    assert js(p, f'{TEXTO}("pn-al")') == ""
    assert js(p, 'getComputedStyle(document.getElementById("painel")).position') == "sticky"
    assert js(p, f'{TEXTO}("aba-ao-vivo")').count("O custo só existe no fim") == 0
    # o custo muda na tela sem recarregar
    _custo(p, 6.1, 80)
    esperar(p, f'{TEXTO}("pn-v").includes("6,10")&&{TEXTO}("pn-t").includes("80 respostas")')


def test_passou_do_aviso_fica_ambar_avisa_uma_vez_e_o_lote_continua(pagina):
    p = pagina
    js(p, """(()=>{sessionStorage.clear();window.__n=[];window.Notification=class{static permission="granted";
        constructor(t,o){window.__n.push(t)}};return true})()""")
    _custo(p, 8.37, 120)
    esperar(p, 'document.getElementById("pn").classList.contains("passou")')
    al = js(p, f'{TEXTO}("pn-al")')
    assert "passou do aviso de US$ 8,00 e continua rodando" in al and "Você decide" in al
    assert js(p, "document.title").startswith("⚠ Passou do aviso · US$ 8,37")
    time.sleep(4.5)  # duas atualizações: a notificação não se repete
    assert js(p, "window.__n") == ["Passou do aviso · Fase 9 · Sprint 2"]
    assert js(p, 'getComputedStyle(document.querySelector("#pn .ptrilho i")).backgroundColor') == "rgb(201, 138, 20)"
    assert not (p["pasta"] / "parar").exists() and not (p["pasta"] / "parar_no_item").exists() and _pedidos(p) == []
    assert js(p, 'document.querySelector("#pn-bt .parar").disabled') is False


def test_sem_custo_mostra_traco_com_o_motivo(pagina):
    p = pagina
    (p["pasta"] / "custo.json").unlink()
    esperar(p, f'{TEXTO}("pn-v").includes("—")')
    assert "o contador ainda não gravou o custo.json" in js(p, f'{TEXTO}("pn-v")')
    assert "— respostas do modelo" in js(p, f'{TEXTO}("pn-t")')
    (p["pasta"] / "custo.json").write_text(json.dumps({"custo_usd": None, "chamadas": 0, "motivo": "nenhum evento api_request recebido ainda"}), encoding="utf-8")
    esperar(p, f'{TEXTO}("pn-v").includes("nenhum evento api_request")')


def test_sem_aviso_configurado_nao_ha_linha_nem_alerta(pagina):
    p = pagina
    _estado(p, limites_lote={"teto_lote_usd": None})
    _custo(p, 50.0, 400)
    esperar(p, f'{TEXTO}("pn-v").includes("50,00")')
    assert js(p, '!document.querySelector("#pn .ptrilho")') is True
    assert "sem aviso configurado" in js(p, f'{TEXTO}("pn-t")')
    assert js(p, f'{TEXTO}("pn-al")') == "" and "passou" not in js(p, 'document.getElementById("pn").className')


def test_de_outro_aparelho_sem_botao(pagina, monkeypatch):
    p = pagina
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    esperar(p, f'{TEXTO}("pn-bt").includes("Só o computador")')
    assert js(p, '!document.querySelector("#pn .parar")') is True


# ── O clique ─────────────────────────────────────────────────────────────────


def test_escolha_aberta_sobrevive_a_atualizacao_e_nao_dispara_nada(pagina):
    p = pagina
    js(p, f'{CLICA}("#pn-bt .parar")')
    x = js(p, f'{TEXTO}("pn-x")')
    assert "Como você quer parar?" in x and "No fim da tarefa atual (recomendado)" in x and "Termina a tarefa 2" in x
    assert "Agora" in x and "Não parar, continuar a Sprint" in x
    assert js(p, 'document.activeElement.dataset.acao') == "item"
    js(p, 'window.__marca=document.querySelector("#pn-x .pconf");true')
    _custo(p, 5.9, 75)
    esperar(p, f'{TEXTO}("pn-v").includes("5,90")')
    time.sleep(2.3)
    assert js(p, 'document.querySelector("#pn-x .pconf")===window.__marca') is True  # o mesmo nó: não foi redesenhado
    assert js(p, 'document.activeElement.dataset.acao') == "item"
    assert _pedidos(p) == [] and not (p["pasta"] / "parar_no_item").exists() and not (p["pasta"] / "parar").exists()
    js(p, f'{CLICA}("[data-acao=fechar]")')
    assert js(p, f'{TEXTO}("pn-x")') == "" and js(p, 'document.querySelector("#pn-bt .parar").disabled') is False


def test_no_fim_do_item_um_pedido_so_e_depois_parar_agora(pagina):
    p = pagina
    js(p, f'{CLICA}("#pn-bt .parar")')
    js(p, '(()=>{const b=document.querySelector("[data-acao=item]");b.click();b.click();b.dispatchEvent(new MouseEvent("dblclick",{bubbles:true}));return true})()')
    x = esperar(p, f'{TEXTO}("pn-x").includes("Pedido de parar no fim da tarefa")&&{TEXTO}("pn-x")')
    # sem o número: na virada de um item, o andamento já pode marcar o seguinte (visto num ensaio real)
    assert "Esperando a próxima ferramenta" in x and "termina a tarefa em curso" in x and "tarefa 3" not in x
    assert len(_pedidos(p)) == 1 and "modo item" in _pedidos(p)[0]
    assert (p["pasta"] / "parar_no_item").exists() and not (p["pasta"] / "parar").exists()
    assert js(p, 'document.querySelector("#pn-bt .parar").textContent') == "Parando…"
    assert js(p, '!!document.querySelector("#pn-x [data-acao=agora]")') is True
    # o executor entrega o recado
    _estado(p, recado_entregue_em=_iso(datetime.now().astimezone()))
    x = esperar(p, f'{TEXTO}("pn-x").includes("Recado entregue")&&{TEXTO}("pn-x")')
    assert "termina a tarefa em curso (sem começar outra)" in x
    js(p, f'{CLICA}("#pn-x [data-acao=agora]")')
    esperar(p, f'{TEXTO}("pn-x").includes("Pedido de parar agora")')
    assert (p["pasta"] / "parar").exists() and len(_pedidos(p)) == 2 and "modo agora" in _pedidos(p)[1]
    assert js(p, '!document.querySelector("#pn-x [data-acao=agora]")') is True


def test_parado_no_fim_do_item_com_o_que_falta_e_a_conferencia(pagina):
    p = pagina
    (p["notas"] / "andamento.md").write_text(ANDAMENTO.replace("- [ ] 2/3 · O freio sai", "- [x] 2/3 · O freio sai · 00:20"), encoding="utf-8")
    fim = datetime.now().astimezone()
    _estado(p, estado="parado", fim=_iso(fim), parado_em=_iso(fim), custo_usd=0.25,
            motivo="parado pelo operador no fim da tarefa 2")  # fmt: skip
    comp = {"contador_usd": 0.25, "custo_sdk_usd": 0.25, "custo_sdk_proprio_usd": 0.25, "diferenca_usd": 0.0,
            "continuacao": False, "motivo": None}  # fmt: skip
    _custo(p, 0.25, 9, comparacao=comp)
    x = esperar(p, f'{TEXTO}("pn-x").includes("Parado por você")&&{TEXTO}("pn-x")')
    assert "no fim da tarefa 2" in x and "2 de 3 tarefas prontas" in x and "Falta: 3. O painel" in x and "da tarefa 3" in x
    assert "custo final" in js(p, f'{TEXTO}("pn-v")') and "0,25" in js(p, f'{TEXTO}("pn-v")')
    assert "Conferido" in js(p, f'{TEXTO}("pn-t")') and js(p, '!document.querySelector("#pn .parar")') is True
    _custo(p, 0.2512, 9, comparacao={**comp, "contador_usd": 0.2512, "diferenca_usd": 0.0012})
    t = esperar(p, f'{TEXTO}("pn-t").includes("Diferença")&&{TEXTO}("pn-t")')
    assert "Diferença de menos de US$ 0,01" in t and "contador (US$ 0,25)" in t and "(US$ 0,25)" in t  # duas casas em toda a aba


def test_recusa_mostra_a_mensagem_e_o_botao_volta(pagina):
    p = pagina

    def recusa(corpo):
        raise observa.ErroRota(409, "a execução terminou entre a tela e o clique (teste)")

    p["ob"].parar = recusa
    js(p, f'{CLICA}("#pn-bt .parar")')
    js(p, f'{CLICA}("[data-acao=item]")')
    x = esperar(p, f'{TEXTO}("pn-x").includes("não foi aceito")&&{TEXTO}("pn-x")')
    assert "terminou entre a tela e o clique (teste)" in x
    assert js(p, 'document.querySelector("#pn-bt .parar").disabled') is False
    assert not (p["pasta"] / "parar_no_item").exists() and any("parada recusada: 409" in x for x in p["log"])


def test_falha_de_rede_mostra_a_mensagem_e_o_botao_volta(pagina):
    p = pagina
    js(p, """(()=>{const f=window.fetch;window.fetch=(u,o)=>String(u).includes("/api/parar")?Promise.reject(new TypeError("Failed to fetch")):f(u,o);return true})()""")
    js(p, f'{CLICA}("#pn-bt .parar")')
    js(p, f'{CLICA}("[data-acao=agora]")')
    x = esperar(p, f'{TEXTO}("pn-x").includes("não foi aceito")&&{TEXTO}("pn-x")')
    assert "Sem resposta do observa" in x and js(p, 'document.querySelector("#pn-bt .parar").disabled') is False
    assert _pedidos(p) == [] and not (p["pasta"] / "parar").exists()


# ── Claro e escuro; 1280 e 600 ───────────────────────────────────────────────


@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("largura", [1280, 600])
def test_tema_e_largura(pagina, tema, largura):
    p = pagina
    _custo(p, 8.37, 120)
    esperar(p, 'document.getElementById("pn").classList.contains("passou")')
    js(p, f'{CLICA}("#pn-bt .parar")')
    medir = """new Promise(ok=>setTimeout(()=>{const pn=document.getElementById("pn"),g=getComputedStyle(pn.querySelector(".plin"));
      document.getElementById("vivo").style.paddingBottom="3000px";window.scrollTo(0,1500);
      setTimeout(()=>{const r=pn.getBoundingClientRect(),b=document.querySelector("#pn-bt .parar").getBoundingClientRect();
        ok({fundo:getComputedStyle(document.body).backgroundColor,painel:getComputedStyle(pn).backgroundColor,
            alerta:getComputedStyle(document.querySelector(".palerta")).color,colunas:g.gridTemplateColumns.split(" ").length,
            op:getComputedStyle(pn.querySelector(".pop")).gridTemplateColumns.split(" ").length,
            sobra:document.documentElement.scrollWidth-innerWidth,topo:Math.round(r.top),dentro:r.right<=innerWidth+1,
            botao:Math.round(b.width),largura:innerWidth})},150)},300))"""
    r = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema}]}],
                ["Emulation.setDeviceMetricsOverride", {"width": largura, "height": 900, "deviceScaleFactor": 1, "mobile": False}],
                ["Runtime.evaluate", {"expression": medir, "awaitPromise": True, "returnByValue": True}]])[-1]["result"]["value"]  # fmt: skip
    assert r["largura"] == largura and r["sobra"] <= 0 and r["dentro"], r
    assert r["topo"] == 8, r  # preso ao rolar
    escuro = tema == "dark"
    assert (r["fundo"] == "rgb(20, 23, 29)") is escuro and (r["fundo"] == "rgb(246, 247, 249)") is not escuro, r
    assert r["painel"] == ("rgb(46, 39, 21)" if escuro else "rgb(255, 246, 226)"), r  # âmbar de fundo
    assert r["alerta"] == ("rgb(240, 191, 94)" if escuro else "rgb(122, 82, 0)"), r
    if largura == 600:
        assert r["colunas"] == 1 and r["op"] == 1 and r["botao"] > 500, r
    else:
        assert r["colunas"] == 3 and r["op"] == 2, r


# ── Borda âmbar sempre; a parada pedida fica como está ───────────────────────


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_borda_ambar_em_todos_os_estados_e_fundo_so_ao_passar_do_aviso(pagina, tema):
    p = pagina
    escuro = tema == "dark"
    card = "rgb(28, 32, 40)" if escuro else "rgb(255, 255, 255)"
    ambar_fundo = "rgb(46, 39, 21)" if escuro else "rgb(255, 246, 226)"
    ambar = "rgb(201, 138, 20)"  # --warn, o mesmo nos dois temas

    def medir(condicao: str) -> dict:
        espera = f"""new Promise((ok,no)=>{{const t0=Date.now();const f=()=>{{let r;try{{r=({condicao})}}catch(e){{}}
          if(r){{const g=getComputedStyle(document.getElementById("pn"));return ok({{borda:g.borderTopColor,
            largura:g.borderTopWidth,fundo:g.backgroundColor,cls:document.getElementById("pn").className,
            corpo:getComputedStyle(document.body).backgroundColor,
            tela:document.getElementById("aba-ao-vivo").innerText}})}}
          if(Date.now()-t0>10000)return no(new Error("prazo"));setTimeout(f,100)}};f()}})"""
        return cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema}]}],
                       ["Runtime.evaluate", {"expression": espera, "awaitPromise": True, "returnByValue": True}]])[-1]["result"]["value"]  # fmt: skip

    # rodando, abaixo do aviso
    r = medir(f'{TEXTO}("pn-v").includes("5,42")')
    assert (r["corpo"] == "rgb(20, 23, 29)") is escuro, r
    assert r["borda"] == ambar and r["largura"] == "2px" and r["fundo"] == card and r["cls"] == "card pn", r
    # passou do aviso: o fundo também fica âmbar e a mensagem aparece
    _custo(p, 8.37, 120)
    r = medir('document.getElementById("pn").classList.contains("passou")')
    assert r["borda"] == ambar and r["fundo"] == ambar_fundo and "passou do aviso" in r["tela"], r
    # terminado, abaixo do aviso
    fim = datetime.now().astimezone()
    _estado(p, estado="terminado", fim=_iso(fim), custo_usd=6.0)
    _custo(p, 6.0, 90)
    r = medir(f'{TEXTO}("pn-v").includes("custo final")&&{TEXTO}("pn-v").includes("6,00")')
    assert r["borda"] == ambar and r["fundo"] == card and "passou" not in r["cls"], r
    # parado pelo operador: borda âmbar; a faixa verde e o alerta vermelho continuam (decisão do dono)
    _estado(p, estado="parado", fim=_iso(fim), parado_em=_iso(fim), custo_usd=0.25, motivo="parado pelo operador no fim da tarefa 2")
    _custo(p, 0.25, 9)
    r = medir(f'{TEXTO}("pn-x").includes("Parado por você")')
    assert r["borda"] == ambar and r["fundo"] == card, r
    assert "A execução parou" in r["tela"], r
    assert js(p, 'getComputedStyle(document.querySelector("#pn-x .faixa.o")).borderTopColor') == "rgb(47, 158, 91)"
    assert js(p, 'getComputedStyle(document.querySelector(".alerta.e")).borderTopColor') == "rgb(207, 59, 59)"


# ── Aba Placar: custo por item e fechamento; placar antigo com "—" ─────────


def _placar(notas: Path, id_: str, novo: bool) -> None:
    itens = [{"hash": "a000001", "item": 1, "mensagem": "Fase 9 · Lote 3 · item 1/2: um", "arquivos": ["a"], "linhas_mais": 1, "linhas_menos": 0},
             {"hash": "a000002", "item": None, "mensagem": "andamento", "arquivos": ["b"], "linhas_mais": 1, "linhas_menos": 0},
             {"hash": "a000003", "item": 2, "mensagem": "Fase 9 · Lote 3 · item 2/2: dois", "arquivos": ["a"], "linhas_mais": 1, "linhas_menos": 1}]  # fmt: skip
    lote = {"custo_usd_equivalente": 4.0, "tokens": None, "turnos": 50, "duration_ms": 60000, "duration_api_ms": None,
            "modelo": "m", "teto_lote_usd": 8, "acima_do_teto": False}  # fmt: skip
    if novo:
        for it, (v, m) in zip(itens, [(1.0, None), (None, "commit sem número de item: o custo soma no item seguinte"), (2.0, None)], strict=True):
            it["custo_usd"], it["custo_motivo"] = v, m
        lote.update(custo_fechamento_usd=1.0, custo_fechamento_motivo=None)
    dados = {"execucao": {"id": id_, "etapa": "Fase 9", "lote": "3" if novo else "2", "inicio": "2026-12-24T08:00:00-03:00",
                          "fim": "2026-12-24T08:30:00-03:00", "estado": "terminado", "origem": None},
             "lote": lote, "itens": itens, "testes": [], "contador": {"custo_usd": 4.0} if novo else None,
             "fonte": {"itens": "git", "versao_esquema": 1}}  # fmt: skip
    (notas / "placares" / f"{id_}.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")


def test_aba_placar_mostra_o_custo_de_cada_item_e_o_do_fechamento(pagina):
    p = pagina
    _placar(p["notas"], "20261224-070000-aaaaaa", novo=False)
    _placar(p["notas"], "20261224-080000-bbbbbb", novo=True)
    js(p, 'location.hash="#placar";inicia().then(()=>true)')
    esperar(p, 'document.querySelectorAll("#tab tr").length===5&&document.getElementById("tab").innerText.includes("50,0%")')
    linhas = js(p, '[...document.querySelectorAll("#tab tr")].map(r=>[...r.cells].map(c=>c.innerText.trim()))')
    assert [x[-1] for x in linhas] == ["US$ 1,00 · 25,0%", "—", "US$ 2,00 · 50,0%", "US$ 1,00 · 25,0%", "US$ 4,00 · 100,0%"]
    assert linhas[3][0].startswith("Fechamento")
    titulo = js(p, 'document.querySelectorAll("#tab tr")[1].cells[6].title')
    assert titulo == "commit sem número de item: o custo soma no item seguinte"
    # placar antigo: "—" na coluna, no fechamento e no total, com o motivo no título
    js(p, 'mostra("20261224-070000-aaaaaa").then(()=>true)')
    esperar(p, '!document.getElementById("tab").innerText.includes("%")')
    linhas = js(p, '[...document.querySelectorAll("#tab tr")].map(r=>r.cells[r.cells.length-1].innerText.trim())')
    assert linhas == ["—"] * 5
    assert js(p, 'document.querySelectorAll("#tab tr")[0].cells[6].title') == "Métricas de antes do custo por tarefa"


# ── Parada automática no painel ──────────────────────────────────────────────
# Teste por risco: os estados novos na página servida (ligada rodando, chegou, parado pelo limite, sem
# número); desligada, a tela de hoje igual.


def _ligada(p: dict, limite=10, **extra) -> None:
    _estado(p, limites_lote={"teto_lote_usd": 8, "parada_lote_usd": limite}, **extra)


def test_ligada_rodando_mostra_a_segunda_marca_no_trilho(pagina):
    p = pagina
    _ligada(p)
    t = esperar(p, f'{TEXTO}("pn-t").includes("parada US$ 10,00")&&{TEXTO}("pn-t")')
    assert "aviso US$ 8,00" in t
    marcas = js(p, '[...document.querySelectorAll("#pn .ptrilho s")].map(s=>s.className+"|"+s.innerText)')
    assert marcas == ["|aviso US$ 8,00", "pa|parada US$ 10,00"]
    assert js(p, 'getComputedStyle(document.querySelector("#pn .ptrilho s.pa")).borderLeftColor') == "rgb(207, 59, 59)"
    assert js(p, f'{TEXTO}("pn-x")') == "" and js(p, 'document.querySelector("#pn-bt .parar").textContent') == "Parar"


def test_chegou_ao_limite_mostra_a_faixa_com_parar_agora(pagina):
    p = pagina
    agora = datetime.now().astimezone()
    _custo(p, 10.2, 130)
    (p["pasta"] / "parar_no_item").write_text(_iso(agora), encoding="utf-8")
    _ligada(p, parada_origem="limite", limite_atingido_em=_iso(agora), limite_custo_usd=10.2)
    x = esperar(p, f'{TEXTO}("pn-x").includes("Chegou ao limite")&&{TEXTO}("pn-x")')
    assert f"Chegou ao limite de US$ 10,00 às {agora:%H:%M}." in x and "O Claude Code termina a tarefa em curso e para." in x
    assert js(p, '!!document.querySelector("#pn-x [data-acao=agora]")') is True
    assert js(p, 'document.querySelector("#pn-bt .parar").textContent') == "Parando…"
    _ligada(p, parada_origem="limite", limite_atingido_em=_iso(agora), recado_entregue_em=_iso(agora))
    time.sleep(2.5)  # o recado entregue não troca a faixa do limite
    assert "Chegou ao limite" in js(p, f'{TEXTO}("pn-x")')
    js(p, f'{CLICA}("#pn-x [data-acao=agora]")')
    esperar(p, f'{TEXTO}("pn-x").includes("Pedido de parar agora")')
    assert (p["pasta"] / "parar").exists() and len(_pedidos(p)) == 1 and "modo agora" in _pedidos(p)[0]


def test_parado_pelo_limite_com_o_que_falta_e_como_continuar(pagina):
    p = pagina
    (p["notas"] / "andamento.md").write_text(ANDAMENTO.replace("- [ ] 2/3 · O freio sai", "- [x] 2/3 · O freio sai · 00:20"), encoding="utf-8")
    fim = datetime.now().astimezone()
    _ligada(p, estado="parado", fim=_iso(fim), parado_em=_iso(fim), custo_usd=10.4, parada_origem="limite",
            motivo="parado pelo limite de US$ 10 no fim da tarefa 2")  # fmt: skip
    _custo(p, 10.4, 140)
    x = esperar(p, f'{TEXTO}("pn-x").includes("Parado pelo limite")&&{TEXTO}("pn-x")')
    assert f"Parado pelo limite de US$ 10,00, no fim da tarefa 2 às {fim:%H:%M}." in x
    assert "2 de 3 tarefas prontas" in x and "Falta: 3. O painel" in x and "da tarefa 3" in x and "recomeça" in x
    assert "Parado por você" not in x and js(p, '!document.querySelector("#pn .parar")') is True


def test_ligada_sem_numero_avisa_que_nao_vai_funcionar(pagina):
    p = pagina
    _custo(p, None, 0, motivo="nenhum evento api_request recebido ainda")
    _ligada(p, parada_inativa_motivo="Sprint sem contador de custo")
    w = esperar(p, f'{TEXTO}("pn-x").includes("não vai funcionar")&&{TEXTO}("pn-x")')
    assert "A parada automática não vai funcionar nesta Sprint." in w and "Sprint sem contador de custo" in w
    assert js(p, 'document.querySelector("#pn-bt .parar").textContent') == "Parar"


def test_desligada_a_tela_de_hoje_igual(pagina):
    p = pagina
    _estado(p, limites_lote={"teto_lote_usd": 8, "parada_lote_usd": None}, parada_inativa_motivo="ignorado")
    time.sleep(2.5)
    assert js(p, 'document.querySelectorAll("#pn .ptrilho s").length') == 1
    assert "parada" not in js(p, f'{TEXTO}("pn")').lower() and js(p, f'{TEXTO}("pn-x")') == ""
