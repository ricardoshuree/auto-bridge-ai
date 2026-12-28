"""O bloco "Onde estamos" na aba Ao vivo, com a página servida de verdade.

Teste por risco: o observa de verdade (http.server) numa porta livre, sobre uma pasta de notas temporária com o
ponte.md, o andamento.md, um quadro do Backlog.md e uma execução simulada (estado.json e eventos.jsonl escritos pelo
teste; o processo "vivo" é trocado pelo teste), e o Edge sem janela dirigido pelo protocolo de depuração (Node). A ordem
dos blocos (custo, onde estamos, lote); as dez situações trocadas nos arquivos com a página aberta (rodando,
esperando resposta, parado pelo operador, erro ou processo morto, terminado e em revisão, revisado sem correção
obrigatória, revisado com correção, aprovado com o resultado da revisão gravado, bilhete sem execução e nada ainda),
com o alerta "Precisa de você" e "A execução parou" no lugar de hoje, e o Portão 3 cinza, âmbar só no revisado e
verde no aprovado; o bloco só é trocado quando o conteúdo muda; HTML no título do card, no item e na nota da revisão
não executa; sem contato, o bloco fica apagado; "menos animações" desliga o
pulsar; tela estreita rola de lado dentro do bloco; claro e escuro. Sem Edge ou sem Node, os testes de navegador são
pulados (com o motivo).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import observa  # noqa: E402

EDGE = next((p for p in (Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                         Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")) if p.is_file()), None)  # fmt: skip
NODE = shutil.which("node")
COM_NAVEGADOR = pytest.mark.skipif(EDGE is None or NODE is None, reason="sem Edge ou sem Node nesta máquina")
if EDGE is not None and NODE is not None:
    from test_configuracoes_pagina import _avaliar, _tecla, cdp, esperar, js  # noqa: E402 (os mesmos auxiliares do CDP)

ID = "20261222-180000-aaaaaa"
AGORA = datetime.fromisoformat("2026-12-22T18:05:07-03:00")
ANDAMENTO = """# Andamento

## Itens do lote atual (Fase 7 · Lote 1)

- [x] 1/3 · Pendentes no git · 18:02 · placar e DET
- [ ] 2/3 · {item2}
- [ ] 3/3 · Conferência final
"""
IDA = "🟪 BILHETE · Claude do chat → Claude Code\nFase: 7 · Lote: {lote}\nCard: {card}\n\nITENS\n\n1. Um\n2. Dois\n3. Três\n\nFIM DO BILHETE\n\n---\n\n"
VOLTA = ("🟪 BILHETE · Claude Code → Claude do chat\nFase: 7 · Lote: 1\n\nSTATUS POR ITEM\n| Item | Status | Arquivo | Commit |\n"
         "|---|---|---|---|\n| 1/3 | DONE | a | 1 |\n| 2/3 | DONE | b | 2 |\n| 3/3 | DONE | c | 3 |\n\nFIM DO BILHETE\n\n---\n\n")  # fmt: skip
EVENTOS = [
    {"hora": "2026-12-22T18:00:03-03:00", "tipo": "inicio", "texto": "sessão s", "modelo": "claude-opus-5-5"},
    {"hora": "2026-12-22T18:00:05-03:00", "tipo": "texto", "texto": "Vou ler o bilhete."},
    {"hora": "2026-12-22T18:02:07-03:00", "tipo": "commit", "texto": "abc1234 Fase 7 · Lote 1 · item 1/3: x", "hash": "abc1234"},
]


def _escrever(notas: Path, *, ponte: str, estado: dict | None, coluna: str = "Em execução", titulo: str = "Um card",
              item2: str = "Agente em cada evento", revisao: dict | None = None) -> None:  # fmt: skip
    """Os arquivos de uma situação: ponte.md, andamento.md, o card TASK-5 (em LF, como o Backlog.md grava), a
    execução (estado None: sem execução) e o resultado da revisão do chat (revisao None: sem o arquivo)."""
    arq_rev = notas / "revisoes" / f"{ID}.json"
    if revisao is None:
        arq_rev.unlink(missing_ok=True)
    else:
        arq_rev.parent.mkdir(exist_ok=True)
        arq_rev.write_text(json.dumps({"etapa": "Fase 7", "lote": "1", "hora": "2026-12-22T18:52:00-03:00",
                                       "sugestoes": 2, **revisao}, ensure_ascii=False), encoding="utf-8")  # fmt: skip
    (notas / "ponte.md").write_text(ponte, encoding="utf-8")
    (notas / "andamento.md").write_text(ANDAMENTO.format(item2=item2), encoding="utf-8")
    tarefas = notas / "backlog" / "tasks"
    tarefas.mkdir(parents=True, exist_ok=True)
    (tarefas / "task-5 - Um-card.md").write_bytes(
        f"---\nid: TASK-5\ntitle: {json.dumps(titulo, ensure_ascii=False)}\nstatus: {coluna}\n---\n".encode("utf-8"))
    pasta = notas / "execucoes" / ID
    if estado is None:
        shutil.rmtree(notas / "execucoes", ignore_errors=True)
        return
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "estado.json").write_text(json.dumps({"id": ID, "etapa": "Fase 7", "lote": "1", "pid": 4242,
                                                   "inicio": "2026-12-22T18:00:00-03:00", **estado}), encoding="utf-8")  # fmt: skip
    (pasta / "eventos.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in EVENTOS), encoding="utf-8")


PONTE_1 = "# ponte\n\n" + IDA.format(lote=1, card="TASK-5")
FIM = "2026-12-22T18:30:00-03:00"
# (nome, arquivos, processo vivo, caixa com "agora" (-1: nenhuma), cor da caixa, começo da linha "Agora:", alerta do lote)
SITUACOES = [
    ("rodando", {"ponte": PONTE_1, "estado": {"estado": "rodando"}}, True, 3, "run",
     "o Claude Code executa o item 2 de 3, há 3 min", None),
    ("esperando resposta", {"ponte": PONTE_1, "estado": {"estado": "esperando resposta", "fim": "2026-12-22T18:04:00-03:00",
                                                         "motivo": "qual porta?"}}, True, 4, "warn",
     "o Claude Code parou no item 2 com uma pergunta", "Precisa de você"),
    ("parado pelo operador", {"ponte": PONTE_1 + VOLTA, "estado": {"estado": "parado", "fim": FIM,
                                                                   "motivo": "parado pelo operador no fim do item 1"}}, True, 5, "run",
     "o lote foi parado com 1 de 3 itens", "A execução parou"),
    ("erro ou processo morto", {"ponte": PONTE_1, "estado": {"estado": "rodando"}}, False, 3, "err",
     "a execução parou no item 2", "A execução parou"),
    ("terminado", {"ponte": PONTE_1 + VOLTA, "estado": {"estado": "terminado", "fim": FIM}}, True, 5, "run",
     "o lote terminou às 18:30; o chat está revisando", None),
    ("revisado", {"ponte": PONTE_1 + VOLTA, "estado": {"estado": "terminado", "fim": FIM},
                  "revisao": {"correcoes_obrigatorias": 0}}, True, 5, "warn",
     "o chat revisou e não achou correção obrigatória; falta o seu aprovado", None),
    ("com correção", {"ponte": PONTE_1 + VOLTA, "estado": {"estado": "terminado", "fim": FIM},
                      "revisao": {"correcoes_obrigatorias": 1}}, True, 5, "err", "a revisão achou 1 correção obrigatória", None),
    ("aprovado", {"ponte": PONTE_1 + VOLTA, "estado": {"estado": "terminado", "fim": FIM}, "coluna": "Entregue",
                  "revisao": {"correcoes_obrigatorias": 0}}, True, 6, "ok", "o card está em Entregue; nada rodando", None),
    ("bilhete sem execução", {"ponte": PONTE_1 + VOLTA + IDA.format(lote=2, card="TASK-5"), "estado": {"estado": "terminado", "fim": FIM},
                              "coluna": "Entregue"}, True, 2, "run", "o bilhete está no ponte.md, ainda sem execução", None),
    ("nada ainda", {"ponte": "# ponte\n", "estado": None}, True, -1, None, "nenhum bilhete no ponte.md nem execução", None),
]  # fmt: skip


@pytest.fixture()
def tela(tmp_path):
    """O observa com a página de verdade numa porta livre e o Edge sem janela na aba Ao vivo."""
    notas = tmp_path / "ab" / "bridge-notes"
    (notas / "placares").mkdir(parents=True)
    _escrever(notas, **SITUACOES[0][1])
    vivo = {"sim": True}
    html = observa.PAGINA.read_text(encoding="utf-8").replace(observa.MARCA_PROJETO, "teste")
    ob = observa.Observa(notas, html.encode("utf-8"), projeto="teste", vivo=lambda pid: vivo["sim"], agora=lambda: AGORA,
                         quadro_pasta=notas / "backlog")  # fmt: skip
    srv = observa.criar_servidor(ob, 0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    perfil = tmp_path / "edge"
    edge = subprocess.Popen([str(EDGE), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={perfil}",
                             "--no-first-run", "--disable-extensions", "--window-size=1280,900",
                             f"http://127.0.0.1:{srv.server_port}/#ao-vivo"],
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
        p = {"srv": srv, "ws": ws, "notas": notas, "vivo": vivo, "ob": ob}
        # o endereço aparece na lista antes de a página carregar: até lá, a aba é o documento vazio inicial, onde o
        # localStorage é negado (SecurityError). Com a máquina carregada, o primeiro comando do teste caía ali.
        esperar(p, 'location.protocol==="http:"&&document.readyState==="complete"', 20000)
        yield p
    finally:
        edge.kill()
        try:
            edge.wait(timeout=40)
        except subprocess.TimeoutExpired:
            pass
        srv.shutdown()
        srv.server_close()


BLOCO = ("""(()=>{const b=document.getElementById("onde-bloco");if(!b)return null;const obs=[...b.querySelectorAll(".ob")],
  aq=obs.find(o=>o.classList.contains("aq")),f=b.querySelector(".ofim");
  return{aq:obs.indexOf(aq),oc:aq?aq.style.getPropertyValue("--oc"):null,tg:b.querySelectorAll(".tg").length,
    agora:f?f.children[0].innerText:"",quem:f?f.children[1].innerText:"",depois:f?f.children[2].innerText:"",
    s:obs.map(o=>o.querySelector(".s").textContent),pulsa:!!b.querySelector(".ob.pulsa"),
    portoes:[...b.querySelectorAll(".portao")].map(p=>p.className),sub:b.querySelector(".topo .sub").textContent,
    alerta:(document.querySelector("#vivo .alerta b")||{}).textContent||null,velho:b.classList.contains("velho")}})()""").replace("\r", "").replace("\n", "")


@COM_NAVEGADOR
def test_ordem_dos_blocos_custo_onde_estamos_e_lote(tela):
    p = tela
    esperar(p, 'document.getElementById("onde-bloco")&&document.querySelector("#vivo .topo")&&!document.getElementById("pn").hidden', 15000)
    r = js(p, """(()=>{const t=e=>e.getBoundingClientRect().top,pn=document.getElementById("pn"),o=document.getElementById("onde-bloco"),
      l=document.querySelector("#vivo section.card");return{pn:t(pn),onde:t(o),lote:t(l),
      ordem:[...document.querySelectorAll("#aba-ao-vivo > div")].map(d=>d.id).filter(Boolean)}})()""")
    assert r["pn"] < r["onde"] < r["lote"], r
    assert r["ordem"][:3] == ["painel", "onde", "vivo"], r  # só acréscimo: o painel e o lote no mesmo lugar
    b = js(p, BLOCO)
    assert b["sub"].startswith("Fase 7 · Lote 1 · TASK-5") and len(b["portoes"]) == 3 and b["tg"] == 1, b
    # a aba Ciclo mantém o bloco dela
    js(p, 'location.hash="#ciclo";true')
    esperar(p, 'document.querySelectorAll("#fluxo .fase").length===7', 15000)


@COM_NAVEGADOR
def test_as_situacoes_com_a_pagina_aberta(tela):
    p = tela
    for nome, arquivos, vivo, aq, cor, agora, alerta in SITUACOES:
        p["vivo"]["sim"] = vivo
        _escrever(p["notas"], **arquivos)
        cond = (f'(()=>{{const b={BLOCO};return b&&b.aq==={aq}&&b.agora.includes({json.dumps(agora)})'
                + (f'&&b.alerta&&b.alerta.startsWith({json.dumps(alerta)})' if alerta else "") + "?b:null})()")  # fmt: skip
        b = esperar(p, cond, 12000)
        assert b, nome
        assert b["oc"] == (f"var(--{cor})" if cor else None), (nome, b)
        assert b["pulsa"] is (nome == "rodando"), (nome, b)
        if nome == "erro ou processo morto":
            assert b["s"][3] == "parou no item 2 de 3" and b["s"][4:] == ["—"] * 3, b
        if nome == "aprovado":
            assert b["portoes"][2] == "portao pok" and b["quem"] == "Com quem está: chat", b
        elif nome == "revisado":  # âmbar só quando a vez é do dono
            assert b["portoes"][2] == "portao pesp" and b["quem"] == "Com quem está: você", b
            assert b["s"][5] == "revisado às 18:52" and b["depois"] == "Depois: fechar ou o próximo lote", b
        else:
            assert b["portoes"][2] == "portao", (nome, b)
        if nome == "com correção":
            assert b["s"][5] == "1 correção, às 18:52" and b["quem"] == "Com quem está: chat, que propõe a correção", b
            assert b["depois"] == "Depois: um lote de correção, com o seu sim", b
        if nome == "terminado":
            assert b["s"][5] == "em revisão" and b["quem"] == "Com quem está: chat", b
            assert b["depois"] == "Depois: o resultado da revisão", b
        if nome == "nada ainda":
            assert b["s"] == ["—"] * 7 and b["sub"].startswith("nenhum lote"), b


@COM_NAVEGADOR
def test_o_bloco_so_e_trocado_quando_o_conteudo_muda(tela):
    p = tela
    esperar(p, 'document.getElementById("onde-bloco")', 15000)
    js(p, 'document.getElementById("onde-bloco").dataset.marca="1";window.__puxadas=0;'
          'const f0=window.fetch;window.fetch=(...a)=>{if(String(a[0]).includes("/api/ao-vivo"))window.__puxadas++;return f0(...a)};true')
    esperar(p, "window.__puxadas>=2", 8000)  # duas atualizações da aba, sem mudança nos dados
    assert js(p, 'document.getElementById("onde-bloco").dataset.marca') == "1"
    _escrever(p["notas"], **{**SITUACOES[0][1], "item2": "O item mudou de nome"})  # muda só a dica da etapa 3
    esperar(p, '!document.getElementById("onde-bloco").dataset.marca&&document.querySelector("#onde-bloco .ob.aq").title.includes("O item mudou de nome")', 8000)
    assert "O item mudou de nome" in js(p, 'document.querySelector("#onde-bloco .ob.aq").title')


@COM_NAVEGADOR
def test_html_no_titulo_do_card_e_no_item_nao_executa(tela):
    p = tela
    js(p, "window.__x=0;true")
    _escrever(p["notas"], **SITUACOES[0][1], titulo='<img src=x onerror="window.__x=1">', item2='<b id="injetado">x</b>')
    # o card e o andamento são dois arquivos: espera os dois campos mudarem, o título (card) e a dica (andamento)
    esperar(p, '(()=>{const s=document.querySelector("#onde-bloco .topo .sub"),a=document.querySelector("#onde-bloco .ob.aq");'
               'return s&&a&&s.title.includes("<img")&&a.title.includes("injetado")})()', 12000)
    r = js(p, """({x:window.__x,img:document.querySelectorAll("#onde-bloco img").length,b:!!document.getElementById("injetado"),
      dica:document.querySelector("#onde-bloco .ob.aq").title,tit:document.querySelector("#onde-bloco .topo .sub").title})""")
    assert r["x"] == 0 and r["img"] == 0 and r["b"] is False, r
    assert '<b id="injetado">x</b>' in r["dica"] and 'onerror="window.__x=1"' in r["tit"], r


@COM_NAVEGADOR
def test_html_na_nota_da_revisao_nao_executa(tela):
    """A nota vem do arquivo da revisão (gravado pelo chat): vai na dica da etapa 5, sempre pelo escape."""
    p = tela
    js(p, "window.__x=0;true")
    nota = '<img src=x onerror="window.__x=1"><script>window.__x=2</script>'
    _escrever(p["notas"], ponte=PONTE_1 + VOLTA, estado={"estado": "terminado", "fim": FIM},
              revisao={"correcoes_obrigatorias": 0, "nota": nota})  # fmt: skip
    esperar(p, '(()=>{const o=document.querySelectorAll("#onde-bloco .ob")[5];return o&&o.title.includes("<img")})()', 12000)
    r = js(p, """({x:window.__x,img:document.querySelectorAll("#onde-bloco img").length,sc:document.querySelectorAll("#onde-bloco script").length,
      dica:document.querySelectorAll("#onde-bloco .ob")[5].title})""")
    assert r["x"] == 0 and r["img"] == 0 and r["sc"] == 0 and nota in r["dica"], r


@COM_NAVEGADOR
def test_sem_contato_o_bloco_fica_apagado(tela):
    p = tela
    esperar(p, 'document.getElementById("onde-bloco")', 15000)
    p["srv"].shutdown()
    p["srv"].server_close()
    b = esperar(p, f"(()=>{{const b={BLOCO};return b&&b.velho?b:null}})()", 12000)
    assert b["agora"].startswith("Agora:"), b  # o último dado, apagado como o resto da aba
    assert js(p, 'document.querySelector("#vivo .alerta b").textContent').startswith("Sem contato com o observa")


@COM_NAVEGADOR
@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("largura", [1280, 600])
def test_tema_largura_e_menos_animacoes(tela, tema, largura):
    p = tela
    esperar(p, 'document.querySelector("#onde-bloco .ob.pulsa")', 15000)
    medir = """new Promise(ok=>setTimeout(()=>{const of=document.querySelector("#onde-bloco .of"),d=document.querySelector("#onde-bloco .ob.pulsa .dot"),
      tg=document.querySelector("#onde-bloco .tg");ok({sobra:document.documentElement.scrollWidth-innerWidth,rola:of.scrollWidth>of.clientWidth,
      fundo:getComputedStyle(document.body).backgroundColor,tg:getComputedStyle(tg).backgroundColor,anim:getComputedStyle(d).animationName,
      caixa:getComputedStyle(document.querySelector("#onde-bloco .ob:not(.aq)")).backgroundColor,largura:innerWidth})},300))"""
    tela_ = ["Emulation.setDeviceMetricsOverride", {"width": largura, "height": 900, "deviceScaleFactor": 1, "mobile": False}]
    r = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema},  # o Windows pode já pedir menos animações
                                                             {"name": "prefers-reduced-motion", "value": "no-preference"}]}], tela_,
                _avaliar(medir),
                ["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema},
                                                             {"name": "prefers-reduced-motion", "value": "reduce"}]}],
                _avaliar(medir)])  # fmt: skip
    antes, depois = r[2]["result"]["value"], r[4]["result"]["value"]
    escuro = tema == "dark"
    assert antes["largura"] == largura and antes["sobra"] <= 0, antes  # a página não alarga
    assert antes["rola"] is (largura == 600), antes  # estreita: rola de lado dentro do bloco
    assert (antes["fundo"] == "rgb(20, 23, 29)") is escuro and antes["caixa"] == antes["fundo"], antes
    assert antes["tg"] == ("rgb(45, 111, 214)" if not escuro else antes["tg"]) and antes["tg"] != "rgba(0, 0, 0, 0)", antes
    assert antes["anim"] == "pulsa" and depois["anim"] == "none", (antes, depois)


def test_outro_aparelho_da_rede_ve_o_mesmo_bloco(tmp_path):
    """O bloco não depende de quem pede: de outro aparelho da rede privada, a chave onde é a mesma."""
    notas = tmp_path / "ab" / "bridge-notes"
    (notas / "placares").mkdir(parents=True)
    _escrever(notas, **SITUACOES[0][1])
    ob = observa.Observa(notas, b"", vivo=lambda pid: True, agora=lambda: AGORA, quadro_pasta=notas / "backlog")
    local, rede = ob.ao_vivo("127.0.0.1"), ob.ao_vivo("192.168.0.20")
    assert rede["onde"] == local["onde"] and rede["onde"]["situacao"] == "rodando"
    assert rede["pode_parar"] is False and local["pode_parar"] is True


# ── Os blocos Desenvolvedor e Tester: mover pela quina, com o redesenho de 2 s no meio ──

ORDEM = '[...document.querySelectorAll("#filas .fila")].map(f=>[...f.children].map(b=>b.dataset.bloco))'
CAIXA = '(s=>{const r=document.querySelector(s).getBoundingClientRect();return[r.left,r.top,r.width,r.height]})'
DOIS_BLOCOS = '(()=>{const f=[...document.querySelectorAll("#filas .fila")];return f.length===1&&f[0].children.length===2})()'


def _com_tester(notas: Path, curto: str = "a1b2c3d") -> None:
    """A execução rodando com o tester ligado e um commit em teste (uma parte passou, outra em curso)."""
    _escrever(notas, ponte=PONTE_1, estado={"estado": "rodando", "tester": {"ligado": True, "partes": 2, "partes_juntas": 2}})
    tj = {"situacao": "testando", "commits": [{"commit": "c0ffee1234", "curto": curto, "item": "2/3", "inicio": "2026-12-22T18:03:00-03:00",
                                               "fim": None, "veredicto": None, "partes": [
        {"indice": 1, "comando": "pytest tests/um", "estado": "passou", "passaram": 5},
        {"indice": 2, "comando": "pytest tests/dois", "estado": "rodando"}]}]}  # fmt: skip
    (notas / "execucoes" / ID / "tester.json").write_text(json.dumps(tj, ensure_ascii=False), encoding="utf-8")


def _mouse(tipo: str, x: float, y: float) -> list:
    return ["Input.dispatchMouseEvent", {"type": tipo, "x": x, "y": y, "button": "left", "clickCount": 1,
                                         "buttons": 0 if tipo == "mouseReleased" else 1}]  # fmt: skip


def _valores(r: list) -> list:
    return [x["result"]["value"] for x in r if isinstance(x, dict) and "value" in (x.get("result") or {})]


@COM_NAVEGADOR
def test_blocos_arraste_com_mouse_e_o_redesenho_no_meio_nao_solta(tela):
    p = tela
    js(p, 'localStorage.removeItem("observa-blocos");true')
    _com_tester(p["notas"])
    esperar(p, DOIS_BLOCOS, 15000)
    assert js(p, ORDEM) == [["dev", "tes"]]  # a posição original: lado a lado, Desenvolvedor primeiro
    q = js(p, CAIXA + '("[data-bloco=tes] .quina")')
    d = js(p, CAIXA + '("[data-bloco=dev]")')
    js(p, 'window.__el=document.querySelector("[data-bloco=tes]");window.__q=window.__el.querySelector(".quina");window.__puxadas=0;'
          'const f0=window.fetch;window.fetch=(...a)=>{if(String(a[0]).includes("/api/ao-vivo"))window.__puxadas++;return f0(...a)};true')
    x0, y0 = q[0] + q[2] / 2, q[1] + q[3] / 2
    ax, ay = d[0] + d[2] * 0.25, d[1] + d[3] * 0.5  # metade esquerda do Desenvolvedor, na altura do meio
    trilha = [_mouse("mousePressed", x0, y0), _mouse("mouseMoved", x0, ay)]  # desce dentro do próprio bloco
    trilha += [_mouse("mouseMoved", x0 + (ax - x0) * k / 6, ay) for k in range(1, 7)]
    meio = _avaliar('new Promise(ok=>setTimeout(()=>ok({puxadas:window.__puxadas,mesmo:window.__el.isConnected&&window.__el.classList.contains("vaga"),'
                    'voando:document.querySelectorAll(".voando").length,foco:document.activeElement===window.__q,'
                    'commit:window.__el.querySelector(".tst").innerText.includes("b2c3d4e"),ordem:' + ORDEM + '}),4500))')
    mudar = threading.Timer(0.8, lambda: _com_tester(p["notas"], "b2c3d4e"))  # o tester muda no meio do arraste
    mudar.start()
    try:
        r = _valores(cdp(p, [*trilha, meio, _mouse("mouseMoved", ax, ay), _mouse("mouseReleased", ax, ay)]))
    finally:
        mudar.join()
    m = r[-1]
    assert m["puxadas"] >= 2 and m["commit"] is True, m  # a aba se redesenhou durante o arraste, com o dado novo no bloco
    assert m["mesmo"] is True and m["voando"] == 1 and m["foco"] is True, m  # o bloco não foi solto nem trocado; a quina tem o foco
    assert m["ordem"] == [["tes", "dev"]], m  # o outro bloco se acomodou durante o arraste
    guardado = esperar(p, '!document.querySelector(".voando")&&!document.querySelector(".bl.vaga")&&localStorage.getItem("observa-blocos")', 5000)
    assert json.loads(guardado) == [["tes", "dev"], ["rev"]] and js(p, ORDEM) == [["tes", "dev"]]


@COM_NAVEGADOR
def test_blocos_teclado_posicao_guardada_tela_estreita_e_html_no_commit(tela):
    p = tela
    js(p, 'localStorage.removeItem("observa-blocos");window.__x=0;true')
    _com_tester(p["notas"], curto='<img src=x onerror="window.__x=1">')
    esperar(p, DOIS_BLOCOS, 15000)
    r = js(p, '({x:window.__x,img:document.querySelectorAll("#filas img").length,t:document.querySelector("[data-bloco=tes] .tst").innerText})')
    assert r["x"] == 0 and r["img"] == 0 and '<img src=x onerror="window.__x=1">' in r["t"], r  # HTML no nome do commit não executa
    depois = '({o:' + ORDEM + ',f:(document.activeElement.closest(".bl")||{dataset:{}}).dataset.bloco})'
    r = _valores(cdp(p, [_avaliar('document.querySelector("[data-bloco=dev] .quina").focus(),document.activeElement.getAttribute("aria-label")'),
                         *_tecla("ArrowDown", 40), _avaliar(f"new Promise(ok=>setTimeout(()=>ok({depois}),2600))"),  # passa um redesenho
                         *_tecla("ArrowUp", 38), _avaliar(depois),
                         *_tecla("ArrowRight", 39), _avaliar(depois)]))  # fmt: skip
    assert r[0] == "Mover o bloco Desenvolvedor: arraste, ou use as setas do teclado", r
    assert r[1] == {"o": [["tes"], ["dev"]], "f": "dev"}, r  # abaixo do outro, e a quina segue com o foco depois do redesenho
    assert r[2] == {"o": [["dev"], ["tes"]], "f": "dev"}, r  # acima
    assert r[3] == {"o": [["tes", "dev"]], "f": "dev"}, r  # lado a lado, à direita
    assert json.loads(js(p, 'localStorage.getItem("observa-blocos")')) == [["tes", "dev"], ["rev"]]
    cdp(p, [["Page.reload", {}]])
    esperar(p, DOIS_BLOCOS, 15000)
    assert js(p, ORDEM) == [["tes", "dev"]]  # a posição guardada volta depois de recarregar
    estreita = cdp(p, [["Emulation.setDeviceMetricsOverride", {"width": 600, "height": 900, "deviceScaleFactor": 1, "mobile": False}],
                       _avaliar('new Promise(ok=>setTimeout(()=>ok(getComputedStyle(document.querySelector("#filas .fila")).flexDirection),300))')])  # fmt: skip
    assert _valores(estreita) == ["column"]  # até 760 px: um abaixo do outro
    js(p, 'document.getElementById("bl-padrao").click();true')
    assert js(p, ORDEM) == [["dev", "tes"]] and json.loads(js(p, 'localStorage.getItem("observa-blocos")')) == [["dev", "tes"], ["rev"]]


@COM_NAVEGADOR
def test_tester_desligado_so_o_bloco_desenvolvedor(tela):
    p = tela
    esperar(p, 'document.querySelector("#filas [data-bloco=dev]")', 15000)
    r = js(p, '({n:document.querySelectorAll("#filas .bl").length,dica:document.querySelector("#vivo .dica").hidden,nome:document.querySelector("[data-bloco=dev] .quem b").textContent})')
    assert r == {"n": 1, "dica": True, "nome": "Desenvolvedor"}, r


def _com_revisor(notas: Path, situacao: str, estado: str = "rodando", motivo: str | None = None) -> None:
    """A execução com o tester e o revisor ligados: o parecer.json na situação pedida."""
    _com_tester(notas)
    pasta = notas / "execucoes" / ID
    est = json.loads((pasta / "estado.json").read_text(encoding="utf-8"))
    est.update(estado=estado, revisor={"ligado": True, "situacao": situacao, "inicio": "2026-12-22T18:04:00-03:00"})
    if estado != "rodando":
        est["fim"] = "2026-12-22T18:06:00-03:00"
    (pasta / "estado.json").write_text(json.dumps(est), encoding="utf-8")
    (pasta / "revisor").mkdir(exist_ok=True)
    (pasta / "revisor" / "parecer.json").write_text(json.dumps({"situacao": situacao, "motivo": motivo, "inicio": "2026-12-22T18:04:00-03:00",
                                                                "fim": None if situacao == "revisando" else "2026-12-22T18:06:00-03:00",
                                                                "parecer": None, "custo_usd": 0.42}), encoding="utf-8")  # fmt: skip


@COM_NAVEGADOR
def test_o_terceiro_bloco_revisor_e_o_nao_revisou_na_hora(tela):
    p = tela
    js(p, 'localStorage.removeItem("observa-blocos");true')
    _com_revisor(p["notas"], "revisando")
    esperar(p, 'document.querySelector("#filas [data-bloco=rev] [data-rst=lendo]")', 15000)
    assert js(p, ORDEM) == [["dev", "tes"], ["rev"]]  # a posição original: o Revisor na fila de baixo
    r = js(p, '({q:document.querySelector("[data-bloco=rev] .quina").getAttribute("aria-label"),nome:document.querySelector("[data-bloco=rev] .quem b").textContent,'
              'dev:document.querySelector("[data-bloco=dev] .agora .alvo").textContent})')
    assert r["nome"] == "Revisor" and r["q"].startswith("Mover o bloco Revisor") and r["dev"] == "entregou; o Revisor está lendo", r
    js(p, 'window.__rev=document.querySelector("[data-bloco=rev]");true')
    _com_revisor(p["notas"], "nao_revisou", "terminado", "interrompido pelo Parar")
    texto = esperar(p, '(e=>e&&e.innerText)(document.querySelector("[data-bloco=rev] [data-rst=nao_revisou]"))', 8000)
    assert "Não revisou" in texto and "não quer dizer que está certo" in texto and "Sem correção" not in texto, texto
    assert js(p, 'window.__rev===document.querySelector("[data-bloco=rev]")&&window.__rev.isConnected') is True  # o redesenho troca só o miolo


# ── O "Passo a passo" que recolhe, nos três blocos: clique, teclado, redesenho no meio, recarregar e alturas ──

PP = """(k=>{const s=document.querySelector(`[data-bloco=${k}]`),w=s&&s.querySelector(".ppw"),b=w&&w.querySelector(".pp"),c=w&&document.getElementById(b.getAttribute("aria-controls"));
  return w?{visivel:!w.hidden,exp:b.getAttribute("aria-expanded"),ctl:b.getAttribute("aria-controls"),dentro:!!c&&w.contains(c),inerte:!!c&&c.inert,
    texto:b.innerText.replace(/\\s+/g," ").trim(),alt:c?Math.round(c.getBoundingClientRect().height):-1,itens:c?c.querySelectorAll(".passo,.tpasso").length:0}:null})""".replace("\r", "").replace("\n", "")


def _tecla_texto(nome: str, codigo: int, texto: str) -> list:
    """Uma tecla que escreve (Enter, Espaço): o botão só é acionado com o evento que traz o texto."""
    return [["Input.dispatchKeyEvent", {"type": "keyDown", "key": nome, "code": nome, "windowsVirtualKeyCode": codigo, "text": texto}],
            ["Input.dispatchKeyEvent", {"type": "keyUp", "key": nome, "code": nome, "windowsVirtualKeyCode": codigo}]]


def _com_revisor_e_falas(notas: Path) -> None:
    """Os três blocos: o tester testando, o revisor lendo e duas falas dele (os eventos com o agente do revisor)."""
    _com_revisor(notas, "revisando")
    falas = [{"hora": "2026-12-22T18:04:05-03:00", "tipo": "texto", "texto": "Leio o bilhete.", "agente": "revisor"},
             {"hora": "2026-12-22T18:04:30-03:00", "tipo": "texto", "texto": "Confiro o diff.", "agente": "revisor"}]
    with (notas / "execucoes" / ID / "eventos.jsonl").open("a", encoding="utf-8") as f:
        f.write("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in falas))


# o Windows desta máquina pode pedir menos animações, e o Edge segue: a emulação vale enquanto a conexão do cdp está aberta
MOVIMENTO = ["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "no-preference"}]}]
TRES_COM_PASSOS = '["dev","tes","rev"].every(k=>{const w=document.querySelector(`[data-bloco=${k}] .ppw`);return w&&!w.hidden})'


@COM_NAVEGADOR
def test_passo_a_passo_recolhe_por_clique_e_teclado_e_o_redesenho_nao_interrompe(tela):
    p = tela
    js(p, 'localStorage.removeItem("observa-passos");localStorage.removeItem("observa-blocos");true')
    _com_revisor_e_falas(p["notas"])
    esperar(p, TRES_COM_PASSOS, 15000)
    for k in ("dev", "tes", "rev"):  # começa aberto, nos três: o título é um botão com a seta e o número de passos
        r = js(p, PP + f'("{k}")')
        assert r["exp"] == "true" and r["ctl"] == f"pp-{k}" and r["dentro"] and not r["inerte"] and r["alt"] > 0, (k, r)
        assert r["texto"].startswith("Passo a passo ") and r["texto"].endswith(("passo", "passos")), (k, r)
        assert r["texto"] == f"Passo a passo {r['itens']} {'passo' if r['itens'] == 1 else 'passos'}", (k, r)
    assert js(p, PP + '("rev")')["itens"] == 2
    # clique de verdade (mouse) no botão do Revisor: recolhe; com a animação mais longa, um redesenho com dado novo cai no meio
    js(p, 'document.head.insertAdjacentHTML("beforeend","<style id=lento>.cx{transition-duration:3.5s!important}</style>");'
          'window.__b=document.querySelector("[data-bloco=rev] .pp");window.__c=document.getElementById("pp-rev");window.__puxadas=0;'
          'const f0=window.fetch;window.fetch=(...a)=>{if(String(a[0]).includes("/api/ao-vivo"))window.__puxadas++;return f0(...a)};true')
    q = js(p, '(b=>(b.scrollIntoView({block:"center"}),' + CAIXA + '("[data-bloco=rev] .pp")))(document.querySelector("[data-bloco=rev] .pp"))')
    x, y = q[0] + q[2] / 2, q[1] + q[3] / 2
    meio = _avaliar('new Promise(ok=>setTimeout(()=>{const a=window.__c.getAnimations();ok({puxadas:window.__puxadas,mesmo:window.__b.isConnected&&window.__c.isConnected'
                    '&&window.__b===document.querySelector("[data-bloco=rev] .pp"),foco:document.activeElement===window.__b,exp:window.__b.getAttribute("aria-expanded"),'
                    'anim:a.filter(z=>z.playState==="running").length,alt:Math.round(window.__c.getBoundingClientRect().height),'
                    'commit:document.querySelector("[data-bloco=tes] .tst").innerText.includes("b2c3d4e")})},2900))')
    tj = p["notas"] / "execucoes" / ID / "tester.json"
    mudar = threading.Timer(0.5, lambda: tj.write_text(tj.read_text(encoding="utf-8").replace("a1b2c3d", "b2c3d4e"), encoding="utf-8"))  # o tester muda durante a animação
    alto = js(p, PP + '("rev")')["alt"]
    mudar.start()
    try:
        r = _valores(cdp(p, [MOVIMENTO, _mouse("mousePressed", x, y), _mouse("mouseReleased", x, y), meio]))
    finally:
        mudar.join()
    m = r[-1]
    assert m["puxadas"] >= 1 and m["commit"] is True, m  # a aba se redesenhou no meio, com o dado novo
    assert m["mesmo"] is True and m["foco"] is True and m["exp"] == "false", m  # o mesmo botão, com o foco
    assert m["anim"] >= 1 and 0 < m["alt"] < alto, json.dumps([m, alto])  # a animação segue, a meio caminho
    js(p, 'document.getElementById("lento").remove();true')
    # o fim da troca; depois, o Desenvolvedor pelo teclado
    fim = esperar(p, f'(r=>r.alt===0&&r)({PP}("rev"))', 5000)
    assert fim["exp"] == "false" and fim["inerte"] is True, fim  # recolhido: altura zero e inerte
    r = _valores(cdp(p, [MOVIMENTO, _avaliar('document.querySelector("[data-bloco=dev] .pp").focus(),document.activeElement.className'),
                         *_tecla_texto("Enter", 13, "\r"), _avaliar('new Promise(ok=>setTimeout(()=>ok(' + PP + '("dev")),450))'),
                         *_tecla("Tab", 9), _avaliar('!!document.activeElement.closest("#pp-dev")'),
                         _avaliar('document.querySelector("[data-bloco=dev] .pp").focus(),true'),
                         *_tecla_texto(" ", 32, " "), _avaliar('new Promise(ok=>setTimeout(()=>ok(' + PP + '("dev")),450))'),
                         *_tecla("Tab", 9), _avaliar('!!document.activeElement.closest("#pp-dev")'),
                         _avaliar('(s=>(s.focus(),document.activeElement===s))(document.querySelector("#pp-dev summary"))')]))  # fmt: skip
    assert r[0] == "pp", r
    assert r[1]["exp"] == "false" and r[1]["alt"] == 0 and r[1]["inerte"] is True, r  # Enter recolhe
    assert r[2] is False, r  # recolhida: o Tab passa por cima da lista
    assert r[3] is True and r[4]["exp"] == "true" and r[4]["alt"] > 0 and r[4]["inerte"] is False, r  # Espaço abre
    assert r[5] is True, r  # aberta: o Tab entra na lista
    assert r[6] is True, r
    escolha = json.loads(js(p, 'localStorage.getItem("observa-passos")'))
    assert escolha == {"rev": False, "dev": True}, escolha


@COM_NAVEGADOR
def test_passo_a_passo_escolha_guardada_alturas_iguais_e_tela_estreita(tela):
    p = tela
    js(p, 'localStorage.removeItem("observa-passos");localStorage.removeItem("observa-blocos");true')
    _com_revisor_e_falas(p["notas"])
    esperar(p, TRES_COM_PASSOS, 15000)
    ALT = '(()=>{const a=s=>document.querySelector(s).getBoundingClientRect().height;return{dev:a("[data-bloco=dev]"),tes:a("[data-bloco=tes]"),fila:a("#filas .fila")}})()'
    antes = js(p, ALT)
    assert abs(antes["dev"] - antes["tes"]) < 1 and abs(antes["fila"] - antes["dev"]) < 1, antes  # lado a lado: a altura do mais alto
    # um passo aberto por dentro continua aberto depois de recolher e abrir
    js(p, 'document.querySelector("#pp-dev details.passo").open=true;true')
    js(p, 'document.querySelector("[data-bloco=tes] .pp").click();true')
    um = esperar(p, f'(r=>r.alt===0&&r)({PP}("tes"))', 5000)
    assert um["exp"] == "false", um
    meio = js(p, ALT)
    assert abs(meio["dev"] - meio["tes"]) < 1, meio  # um só recolhido: os dois seguem da mesma altura
    js(p, 'document.querySelector("[data-bloco=dev] .pp").click();true')
    esperar(p, f'(r=>r.alt===0&&r)({PP}("dev"))', 5000)
    depois = js(p, ALT)
    assert abs(depois["dev"] - depois["tes"]) < 1 and depois["fila"] < antes["fila"] - 20, (antes, depois)  # os dois: a linha encolhe
    js(p, 'document.querySelector("[data-bloco=dev] .pp").click();true')
    esperar(p, f'(r=>r.alt>0&&r.exp==="true"&&r)({PP}("dev"))', 5000)
    assert js(p, 'document.querySelector("#pp-dev details.passo").open') is True
    # recarregar: o Tester volta recolhido, os outros abertos
    cdp(p, [["Page.reload", {}]])
    esperar(p, TRES_COM_PASSOS, 15000)
    r = {k: js(p, PP + f'("{k}")') for k in ("dev", "tes", "rev")}
    assert (r["dev"]["exp"], r["tes"]["exp"], r["rev"]["exp"]) == ("true", "false", "true"), r
    assert r["tes"]["alt"] == 0 and r["tes"]["inerte"] is True, r
    # mover o bloco: a escolha vai junto; depois de um redesenho de 2 s, nada muda
    cdp(p, [_avaliar('document.querySelector("[data-bloco=tes] .quina").focus(),true'), *_tecla("ArrowLeft", 37)])
    movido = js(p, 'new Promise(ok=>setTimeout(()=>ok({o:' + ORDEM + ',r:' + PP + '("tes")}),2600))')
    assert movido["o"] == [["tes", "dev"], ["rev"]] and movido["r"]["exp"] == "false" and movido["r"]["alt"] == 0, movido
    # menos animações: a troca é direta, sem transição
    r = _valores(cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]}],
                         _avaliar('(b=>(b.click(),{d:getComputedStyle(document.getElementById("pp-tes")).transitionDuration,'
                                  'a:document.getElementById("pp-tes").getAnimations().length,h:Math.round(document.getElementById("pp-tes").getBoundingClientRect().height)}))'
                                  '(document.querySelector("[data-bloco=tes] .pp"))')]))  # fmt: skip
    assert r[0]["d"] == "0s" and r[0]["a"] == 0 and r[0]["h"] > 0, r
    # tela de 600 px: um abaixo do outro; o botão cabe e funciona
    r = _valores(cdp(p, [["Emulation.setDeviceMetricsOverride", {"width": 600, "height": 900, "deviceScaleFactor": 1, "mobile": False}],
                         _avaliar('new Promise(ok=>setTimeout(()=>{const s=document.querySelector("[data-bloco=dev]"),b=s.querySelector(".pp"),bs=b.getBoundingClientRect(),ss=s.getBoundingClientRect();'
                                  'b.click();setTimeout(()=>ok({dir:getComputedStyle(document.querySelector("#filas .fila")).flexDirection,cabe:bs.right<=ss.right+0.5&&bs.left>=ss.left-0.5,'
                                  'rola:document.documentElement.scrollWidth>innerWidth,exp:b.getAttribute("aria-expanded"),'
                                  'alt:Math.round(document.getElementById("pp-dev").getBoundingClientRect().height)}),450)},300))')]))  # fmt: skip
    assert r[0] == {"dir": "column", "cabe": True, "rola": False, "exp": "false", "alt": 0}, r
