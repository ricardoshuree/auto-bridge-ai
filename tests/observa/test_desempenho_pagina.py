"""As telas do desempenho (desenho aprovado: docs\\planejamento\\desempenho_rascunho.html), com a página servida de verdade.

O observa de verdade (http.server) numa porta livre, sobre uma pasta de notas temporária com Métricas de Sprints
anteriores (a hora de cada commit), o ponte.md, o andamento.md e uma execução simulada; o navegador sem janela dirigido
pelo protocolo de depuração (Node), com um perfil temporário próprio. Por risco: a previsão embaixo de cada tarefa
(pronta, rodando, passou do esperado em âmbar, ainda não começou, Sprint parada sem previsão) e o custo com duas casas
na aba Ao vivo. Sem Brave, Chrome nem Edge, ou sem Node, os testes são pulados (com o motivo)."""

from __future__ import annotations

import json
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
sys.path.insert(0, str(Path(__file__).resolve().parent))

import observa  # noqa: E402
from test_onde_pagina import COM_NAVEGADOR, NAVEGADOR  # noqa: E402

if NAVEGADOR is not None:
    from test_configuracoes_pagina import esperar, js  # noqa: E402 (os mesmos auxiliares do CDP)

ID = "20261230-140000-aaaaaa"
INICIO = datetime.fromisoformat("2026-12-30T14:10:00-03:00")
ANDAMENTO = """# Andamento

## Itens da Sprint atual (Fase 6 · Sprint 30 · exemplo)

- [x] 1/4 · Registrar cada resumo · 14:18 · feito
- [ ] 2/4 · Iniciar sem o freio <b>do Windows</b>
- [ ] 3/4 · O teste que falha às vezes
- [ ] 4/4 · Fechar
"""


def _h(hhmm: str, dia: str) -> str:
    return f"{dia}T{hhmm}:00-03:00"


def notas_com_historico(tmp_path: Path, sprints: int = 9) -> Path:
    """Métricas de `sprints` Sprints anteriores, cada uma com 4 tarefas: a primeira leva 8 min, as do meio 11 min e
    a última 24 min; a duração da Sprint cresce 5 min por Sprint e o custo, US$ 0,50."""
    notas = tmp_path / "ab" / "bridge-notes"
    for sub in ("placares", "revisoes", "execucoes"):
        (notas / sub).mkdir(parents=True)
    (notas / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (notas / "andamento.md").write_text(ANDAMENTO, encoding="utf-8")
    for d in range(1, sprints + 1):
        dia = f"2026-12-{d:02d}"
        ini = datetime.fromisoformat(_h("10:00", dia))
        fins = [ini + timedelta(minutes=m) for m in (8, 19, 30, 54)]
        itens = [{"hash": f"{d:02d}{k}aaaaa", "item": k, "mensagem": f"Fase 6 · Sprint {d} · item {k}/4: x",
                  "hora": f.isoformat()} for k, f in enumerate(fins, start=1)]  # fmt: skip
        fim = ini + timedelta(minutes=55 + 5 * d)
        p = {"execucao": {"id": f"202612{d:02d}-100000-aaaaaa", "etapa": "Fase 6", "lote": str(d), "inicio": ini.isoformat(),
                          "fim": fim.isoformat(), "estado": "terminado"},
             "lote": {"custo_usd_equivalente": round(2 + 0.5 * d, 2)}, "itens": itens}  # fmt: skip
        (notas / "placares" / f"202612{d:02d}-100000-aaaaaa.json").write_text(json.dumps(p), encoding="utf-8")
    return notas


def execucao_rodando(notas: Path, estado: str = "rodando", custo: float | None = 1.4234) -> None:
    pasta = notas / "execucoes" / ID
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "estado.json").write_text(json.dumps({"id": ID, "etapa": "Fase 6", "lote": "30", "estado": estado,
                                                   "inicio": INICIO.isoformat(), "pid": 4242}), encoding="utf-8")  # fmt: skip
    eventos = [{"hora": INICIO.isoformat(), "tipo": "inicio", "texto": "sessão", "modelo": "claude-opus-5-5"},
               {"hora": "2026-12-30T14:18:00-03:00", "tipo": "commit", "texto": "a1 Fase 6 · Sprint 30 · item 1/4: x", "hash": "a1"}]  # fmt: skip
    (pasta / "eventos.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in eventos), encoding="utf-8")
    if custo is not None:
        (pasta / "custo.json").write_text(json.dumps({"custo_usd": custo, "chamadas": 9}), encoding="utf-8")


@pytest.fixture()
def abrir(tmp_path):
    """abrir(notas, aba, agora) → o observa numa porta livre e o navegador sem janela na aba pedida. `agora` é um
    dicionário {"t": datetime}: o teste muda a hora com a página aberta."""
    abertos = []

    def _abrir(notas: Path, aba: str, agora: dict, vivo: bool = True, largura: int = 1280) -> dict:
        html = observa.PAGINA.read_text(encoding="utf-8").replace(observa.MARCA_PROJETO, "teste")
        ob = observa.Observa(notas, html.encode("utf-8"), projeto="teste", vivo=lambda *a: vivo, agora=lambda: agora["t"])
        srv = observa.criar_servidor(ob, 0)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        perfil = tmp_path / f"navegador{len(abertos)}"
        nav = subprocess.Popen([str(NAVEGADOR), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={perfil}",
                                "--no-first-run", "--disable-extensions", f"--window-size={largura},900",
                                f"http://127.0.0.1:{srv.server_port}/#{aba}"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # fmt: skip
        abertos.append((srv, nav))
        porta = None
        for _ in range(150):
            arq = perfil / "DevToolsActivePort"
            try:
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
                abas = [x for x in json.load(r) if x.get("type") == "page" and x.get("url", "").startswith("http://127.0.0.1")]
            if abas:
                ws = abas[0]["webSocketDebuggerUrl"]
                break
            time.sleep(0.1)
        assert ws, "a aba do observa não apareceu no navegador"
        p = {"srv": srv, "ws": ws, "notas": notas, "ob": ob}
        esperar(p, 'location.protocol==="http:"&&document.readyState==="complete"', 20000)
        return p

    yield _abrir
    for srv, nav in abertos:
        nav.kill()
        try:
            nav.wait(timeout=40)
        except subprocess.TimeoutExpired:
            pass
        srv.shutdown()
        srv.server_close()


ITENS = """[...document.querySelectorAll("#vivo .itens .it")].map(e=>({est:(e.querySelector(".est")||{}).textContent||null,
  late:e.classList.contains("late"),cor:e.querySelector(".est")?getComputedStyle(e.querySelector(".est")).color:null,
  html:e.innerHTML.includes("<b>")}))""".replace("\n", "")


@COM_NAVEGADOR
def test_a_previsao_embaixo_de_cada_tarefa(tmp_path, abrir):
    notas = notas_com_historico(tmp_path)
    execucao_rodando(notas)
    agora = {"t": INICIO + timedelta(minutes=14)}  # 14:24: a tarefa 2 roda há 6 min
    p = abrir(notas, "ao-vivo", agora)
    esperar(p, 'document.querySelectorAll("#vivo .itens .it .est").length===4', 15000)
    r = js(p, ITENS)
    assert [i["est"] for i in r] == ["✓ 14:18 · levou 8 min", "há 6 min · deve acabar perto de 14:29 (até 14:29)",
                                     "costuma levar 11 min (11 a 11)", "costuma levar 24 min (24 a 24)"], r  # fmt: skip
    assert not any(i["html"] for i in r)  # o texto da tarefa entra escapado
    rel = js(p, 'document.querySelector("#vivo .rel").innerText')
    assert "O esperado: 70 a 90 min, metade das Sprints anteriores · a mais comum leva 80 min" in rel, rel
    assert "custo até agora: US$ 1,42" in rel, rel  # duas casas
    # passou da faixa: âmbar, "passou do esperado"
    agora["t"] = INICIO + timedelta(minutes=45)
    esperar(p, 'document.querySelector("#vivo .it.late")!==null', 15000)
    r = js(p, ITENS)
    assert r[1]["est"] == "há 37 min · passou do esperado (11 min)" and r[1]["late"], r
    cor_ambar = js(p, 'getComputedStyle(document.documentElement).getPropertyValue("--warn").trim()')
    assert cor_ambar and r[1]["cor"] != r[0]["cor"], r


@COM_NAVEGADOR
def test_sprint_parada_nao_tem_previsao_e_sem_historico_a_tela_diz_por_que(tmp_path, abrir):
    notas = notas_com_historico(tmp_path, sprints=3)  # 3 Sprints: menos de 8 tarefas por posição
    execucao_rodando(notas)
    p = abrir(notas, "ao-vivo", {"t": INICIO + timedelta(minutes=14)})
    esperar(p, 'document.querySelectorAll("#vivo .itens .it .est").length===4', 15000)
    r = js(p, ITENS)
    assert r[1]["est"].startswith("há 6 min · sem previsão: só 6 tarefas medidas nesta posição"), r
    assert r[2]["est"].startswith("sem previsão: só 6 tarefas medidas nesta posição (as tarefas do meio)"), r
    notas2 = notas_com_historico(tmp_path / "parada")
    execucao_rodando(notas2, estado="parado")
    p = abrir(notas2, "ao-vivo", {"t": INICIO + timedelta(minutes=14)})
    esperar(p, 'document.querySelectorAll("#vivo .itens .it").length===4', 15000)
    r = js(p, ITENS)
    assert r[0]["est"] == "✓ 14:18 · levou 8 min" and [i["est"] for i in r[1:]] == [None, None, None], r
    assert "Sem previsão enquanto estiver parada" in js(p, 'document.querySelector("#vivo .rel").innerText')


# ── A aba Ciclo ──────────────────────────────────────────────────────────────

PONTE_CICLO = """# ponte

🟪 BILHETE · Claude do chat → Claude Code
Fase: 6 · Lote: 24
Card: TASK-24

Assunto: uma Sprint <img src=x onerror="window.xss=1"> de exemplo.

ITENS

1. Pendentes · requisito: X · card: TASK-24
2. A tela <b>nova</b> · requisito: Y
3. O resto · requisito: Z
4. Fechar · requisito: W

FIM DO BILHETE

---

🟪 BILHETE · Claude Code → Claude do chat
Fase: 6 · Lote: 24

STATUS POR ITEM
| Item | Status |
|---|---|
| 1/4 | DONE |
| 2/4 | DONE_WITH_CONCERNS |
| 3/4 | DONE |
| 4/4 | BLOCKED |

FIM DO BILHETE

---
"""

GRAFICO = """(()=>{const g=[...document.querySelectorAll("#g g[data-s]")];return{n:g.length,
  rotulos:g.map(e=>e.querySelector("text").textContent),losangos:g.filter(e=>e.querySelector("rect.al")).map(e=>e.querySelector("text").textContent),
  faixa:!!document.querySelector("#g svg > rect"),tracejado:!!document.querySelector('#g line[stroke-dasharray]'),
  fonte:document.getElementById("gf").textContent,pag:document.getElementById("g-pag").textContent,nav:!document.getElementById("gnav").hidden}})()""".replace("\n", "")


def notas_do_ciclo(tmp_path: Path) -> Path:
    notas = notas_com_historico(tmp_path, sprints=25)
    simples = "".join(f"🟪 BILHETE · Claude do chat → Claude Code\nFase: 6 · Sprint: {k}\n\nITENS\n\n1. Um\n\nFIM DO BILHETE\n\n---\n\n"
                      f"🟪 BILHETE · Claude Code → Claude do chat\nFase: 6 · Sprint: {k}\n\nSTATUS POR ITEM\n| Item | Status |\n"
                      f"|---|---|\n| 1/1 | DONE |\n\nFIM DO BILHETE\n\n---\n\n" for k in range(1, 12))  # fmt: skip
    (notas / "ponte.md").write_text(simples + PONTE_CICLO.replace("# ponte\n", ""), encoding="utf-8")
    (notas / "revisoes" / "20261224-100000-aaaaaa.json").write_text(json.dumps(
        {"etapa": "Fase 6", "lote": "24", "hora": "2026-12-24T12:00:00-03:00", "correcoes_obrigatorias": 2, "sugestoes": 1,
         "nota": "A nota <script>window.xss=2</script> da revisão."}), encoding="utf-8")  # fmt: skip
    # uma Sprint continuada (duas execuções): fora do gráfico e da faixa, e a nota diz qual
    for hora in ("10", "12"):
        p = {"execucao": {"id": f"20261226-{hora}0000-aaaaaa", "etapa": "Fase 6", "lote": "26", "inicio": _h(f"{hora}:00", "2026-12-26"),
                          "fim": _h(f"{hora}:30", "2026-12-26"), "estado": "terminado"}, "lote": {"custo_usd_equivalente": 1.0}}  # fmt: skip
        (notas / "placares" / f"20261226-{hora}0000-aaaaaa.json").write_text(json.dumps(p), encoding="utf-8")
    return notas


@COM_NAVEGADOR
def test_o_grafico_o_clique_e_as_listas(tmp_path, abrir):
    notas = notas_do_ciclo(tmp_path)
    p = abrir(notas, "ciclo", {"t": INICIO})
    esperar(p, 'document.querySelectorAll("#g g[data-s]").length===20', 15000)
    r = js(p, GRAFICO)
    assert r["rotulos"] == [str(k) for k in range(6, 26)] and r["faixa"] and r["tracejado"], r  # as 20 últimas
    assert r["losangos"] == ["21", "22", "23", "24", "25"], r  # acima do esperado (a metade central das mostradas)
    assert "Fase 6 · Sprint 26 (continuada (mais de uma execução))" in r["fonte"], r
    assert r["nav"] and r["pag"] == "Sprints 6 a 25 de 25", r
    # as anteriores
    js(p, 'document.getElementById("g-ant").click();true')
    esperar(p, 'document.getElementById("g-pag").textContent==="Sprints 1 a 5 de 25"', 10000)
    assert "Sprint 26" not in js(p, 'document.getElementById("gf").textContent')  # "fora do gráfico": só as do intervalo mostrado
    js(p, 'document.getElementById("g-prox").click();true')
    esperar(p, 'document.querySelectorAll("#g g[data-s]").length===20', 10000)
    # o clique: a descrição, o que foi implementado e o registro importante, tudo escapado
    js(p, '[...document.querySelectorAll("#g g[data-s]")].find(e=>e.querySelector("text").textContent==="24").dispatchEvent(new MouseEvent("click",{bubbles:true}));true')
    esperar(p, 'document.querySelector("#det h4")!==null', 10000)
    d = js(p, """(()=>{const d=document.getElementById("det"),t=document.querySelector("#g g.sel text"),cs=getComputedStyle(t);
      return{h:d.querySelector("h4").textContent,sub:d.querySelector(".sub").textContent,txt:d.innerText,imgs:d.querySelectorAll("img,script,b").length,
      xss:window.xss||0,sel:t.textContent,peso:cs.fontWeight,cor:cs.fill,
      fosforo:getComputedStyle(document.documentElement).getPropertyValue("--fosforo").trim()}})()""".replace("\n", ""))
    assert d["h"] == "Fase 6 · Sprint 24 · TASK-24" and "2 correções pedidas na revisão" in d["sub"] and "US$ 14,00" in d["sub"], d
    assert "Uma Sprint <img" in d["txt"] and "2. A tela <b>nova</b> · com ressalva" in d["txt"] and "4. Fechar · não feita" in d["txt"], d
    assert "A nota <script>window.xss=2</script> da revisão." in d["txt"] and d["imgs"] == 0 and d["xss"] == 0, d
    assert d["sel"] == "24" and d["peso"] == "700", d
    cor = js(p, 'getComputedStyle(Object.assign(document.createElement("i"),{style:"color:var(--fosforo)"})).color')
    if cor in ("", None):  # o elemento fora da página não calcula a cor: mede num que está nela
        cor = js(p, '(()=>{const i=document.createElement("i");i.style.color="var(--fosforo)";document.body.append(i);const c=getComputedStyle(i).color;i.remove();return c})()')
    assert d["cor"] == cor, (d, cor)  # o número escolhido em verde fósforo
    # uma Sprint sem bilhete nem revisão: "não registrado"
    js(p, '[...document.querySelectorAll("#g g[data-s]")].find(e=>e.querySelector("text").textContent==="12").dispatchEvent(new MouseEvent("click",{bubbles:true}));true')
    esperar(p, 'document.querySelector("#det h4").textContent==="Fase 6 · Sprint 12"', 10000)
    txt = js(p, 'document.getElementById("det").innerText')
    assert "Assunto não registrado." in txt and "Tarefas não registrado" in txt and "Não registrado (sem a nota" in txt, txt
    # com o teclado: Tab até a Sprint e Enter ou espaço
    js(p, '[...document.querySelectorAll("#g g[data-s]")].find(e=>e.querySelector("text").textContent==="25").focus();true')
    js(p, 'document.activeElement.dispatchEvent(new KeyboardEvent("keydown",{key:" ",bubbles:true}));true')
    esperar(p, 'document.querySelector("#det h4").textContent==="Fase 6 · Sprint 25"', 10000)
    # as listas fechadas, com as 10 últimas e "mostrar mais"
    l = js(p, """(()=>{const d=document.getElementById("c-listas");return{aberta:d.open,mais:!document.getElementById("mais-status").hidden}})()""".replace("\n", ""))
    assert l["aberta"] is False and l["mais"], l
    js(p, 'document.getElementById("c-listas").open=true;true')
    assert js(p, 'document.querySelectorAll("#tab-status tr").length') == 10  # as 10 últimas
    js(p, 'document.getElementById("mais-status").click();true')
    esperar(p, 'document.querySelectorAll("#tab-status tr").length===12&&document.getElementById("mais-status").hidden', 10000)


@COM_NAVEGADOR
def test_velocidade_sem_medida_diz_desde_quando(tmp_path, abrir):
    notas = notas_com_historico(tmp_path, sprints=3)
    execucao_rodando(notas)
    est = json.loads((notas / "execucoes" / ID / "estado.json").read_text(encoding="utf-8"))
    est["velocidade"] = {"medido": True, "ponte_s": 0.05, "direto_s": 0.05, "razao": 1.0}
    (notas / "execucoes" / ID / "estado.json").write_text(json.dumps(est), encoding="utf-8")
    p = abrir(notas, "ciclo", {"t": INICIO})
    esperar(p, 'document.querySelectorAll("#g g[data-s]").length===3', 15000)
    js(p, 'document.querySelector("[data-g=v]").click();true')
    esperar(p, 'document.getElementById("gsem")!==null', 10000)
    assert js(p, 'document.getElementById("gsem").textContent') == (
        "Nenhuma Sprint terminada tem a medida da velocidade ainda: ela existe desde a Fase 6 · Sprint 30 (o executor mede no "
        "começo de cada Sprint).")
    js(p, 'document.querySelector("[data-g=c]").click();true')
    esperar(p, 'document.querySelectorAll("#g g[data-s]").length===3', 10000)
    assert js(p, 'document.querySelector("[data-g=c]").getAttribute("aria-pressed")') == "true"


@COM_NAVEGADOR
@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("largura", [1280, 390])
def test_a_aba_ciclo_nos_dois_temas_e_a_390_px(tmp_path, abrir, tema, largura):
    """Nada passa da largura da tela (o gráfico rola dentro do cartão dele); o cartão e os pontos no tema pedido."""
    from test_configuracoes_pagina import _avaliar, cdp

    notas = notas_do_ciclo(tmp_path)
    p = abrir(notas, "ciclo", {"t": INICIO}, largura=largura)
    esperar(p, 'document.querySelectorAll("#g g[data-s]").length===20', 15000)
    medida = """(()=>{const W=document.documentElement.clientWidth,s=document.getElementById("aba-ciclo"),fora=[];
      for(const e of s.querySelectorAll("*")){if(!e.offsetParent||e.closest("#g,table"))continue;const b=e.getBoundingClientRect();
        if(b.width&&b.right>W+1)fora.push(e.tagName+"#"+e.id+"."+e.className)}
      return{sobra:document.documentElement.scrollWidth-W,fora:fora.slice(0,5),fundo:getComputedStyle(document.getElementById("pc-card")).backgroundColor}})()""".replace("\n", "")
    # a emulação do tema e da largura vale enquanto a conexão está aberta: a medida vai na mesma
    saida = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema}]}],
                    ["Emulation.setDeviceMetricsOverride", {"width": largura, "height": 900, "deviceScaleFactor": 1, "mobile": False}],
                    _avaliar("new Promise(ok=>setTimeout(()=>ok(true),400))"), _avaliar(medida)])  # fmt: skip
    r = saida[3]["result"]["value"]
    assert r["fora"] == [], r
    assert (r["fundo"] == "rgb(28, 32, 40)") is (tema == "dark"), r


# ── O cartão Este computador: as situações (o lançador e a medida trocados; nenhuma janela de administrador) ──

CARTAO = """(()=>{const c=document.getElementById("pc-card");return{sit:c.dataset.situacao,cls:c.className,
  txt:document.getElementById("pc").innerText,bts:[...document.querySelectorAll("#pc [data-pc]")].map(b=>b.dataset.pc+(b.disabled?":off":"")),
  ps:[...document.querySelectorAll("#pc-ps .pz")].map(z=>z.innerText.replace(/\\s+/g," ").trim())}})()""".replace("\n", "")


def _cartao(tmp_path, monkeypatch, abrir, velocidade=None, estado="terminado", lancar=None, medir=None):
    import computador

    monkeypatch.setenv("AUTO_BRIDGE_DESEMPENHO_LISTA", str(tmp_path / "ab-local" / "ajustados.txt"))
    monkeypatch.setenv("AUTO_BRIDGE_DESEMPENHO_RESULTADO", str(tmp_path / "ab-local" / "resultado.json"))
    notas = notas_com_historico(tmp_path, sprints=3)
    execucao_rodando(notas, estado=estado)
    if velocidade:
        est = json.loads((notas / "execucoes" / ID / "estado.json").read_text(encoding="utf-8"))
        est["velocidade"] = velocidade
        (notas / "execucoes" / ID / "estado.json").write_text(json.dumps(est), encoding="utf-8")
    p = abrir(notas, "ciclo", {"t": INICIO})
    fixos = {"energia": lambda: {"na_tomada": False, "bateria": True, "plano_energia": "Equilibrado"}, "processador": lambda: 12,
             "disco": lambda _p: 200}  # fmt: skip
    p["ob"].computador = computador.Estado(Path("."), lancar=lancar or (lambda raiz, acao: computador.RECUSADO),
                                           medir=medir or (lambda: dict(MEDIDA_NORMAL)),
                                           conferir_=lambda raiz: computador.conferir(raiz, **fixos))  # fmt: skip
    js(p, "pcPuxa();true")
    return p


def _resultado(acao, programas=22, falhas=0):
    import computador

    arq = computador.arquivo_do_resultado()
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps({"acao": acao, "codigo": 0, "programas": programas, "falhas": falhas, "motivo": None}), encoding="utf-8")


MEDIDA_LENTA = {"medido": True, "ponte_s": 5.45, "direto_s": 0.70, "razao": 7.79, "hora": "2026-12-30T14:10:00-03:00"}
MEDIDA_NORMAL = {"medido": True, "ponte_s": 0.74, "direto_s": 0.72, "razao": 1.03, "hora": "2026-12-30T14:20:00-03:00"}


@COM_NAVEGADOR
@pytest.mark.skipif(sys.platform != "win32", reason="o Ajustar só existe no Windows")
def test_o_cartao_lento_ajustar_esperando_o_windows_e_ajustado(tmp_path, monkeypatch, abrir):
    solta = threading.Event()

    def lancar(raiz, acao):
        solta.wait(20)
        _resultado(acao)
        return 0

    p = _cartao(tmp_path, monkeypatch, abrir, velocidade=MEDIDA_LENTA, lancar=lancar)
    esperar(p, 'document.getElementById("pc-card").dataset.situacao==="lenta"', 10000)
    r = js(p, CARTAO)
    assert "A ponte está mais lenta que o normal" in r["txt"] and "7,8×" in r["txt"] and "Pela ponte, 5,45 s; direto, 0,70 s" in r["txt"], r
    assert r["bts"] == ["medir", "ajustar"] and r["cls"] == "card w", r
    js(p, 'document.querySelector("[data-pc=ajustar]").click();true')
    esperar(p, 'document.getElementById("pc-card").dataset.situacao==="esperando_windows"', 10000)
    r = js(p, CARTAO)
    assert "Esperando a sua confirmação no Windows" in r["txt"] and "Sem o seu sim, nada muda." in r["txt"] and r["bts"] == [], r
    solta.set()
    esperar(p, 'document.getElementById("pc-card").dataset.situacao==="ajustar-feito"', 15000)
    r = js(p, CARTAO)
    assert "Ajustado: a velocidade voltou ao normal" in r["txt"] and "Antes, 5,45 s; agora, 0,74 s · 22 programas ajustados, nenhuma falha" in r["txt"], r
    assert r["bts"] == ["desfazer"] and r["cls"] == "card o" and r["ps"] == [], r


@COM_NAVEGADOR
@pytest.mark.skipif(sys.platform != "win32", reason="o Ajustar só existe no Windows")
def test_recusado_na_janela_e_o_que_continua_lento(tmp_path, monkeypatch, abrir):
    import computador

    vez = {"n": 0}

    def lancar(raiz, acao):
        vez["n"] += 1
        if vez["n"] == 1:
            return computador.RECUSADO
        _resultado(acao, programas=22, falhas=1)
        return 1

    p = _cartao(tmp_path, monkeypatch, abrir, velocidade=MEDIDA_LENTA, lancar=lancar, medir=lambda: dict(MEDIDA_LENTA))
    esperar(p, 'document.getElementById("pc-card").dataset.situacao==="lenta"', 10000)
    js(p, 'document.querySelector("[data-pc=ajustar]").click();true')
    esperar(p, 'document.getElementById("pc-card").dataset.situacao==="recusado"', 15000)
    r = js(p, CARTAO)
    assert "Recusado na janela do Windows: nada mudou." in r["txt"] and r["bts"] == ["medir", "ajustar"], r
    js(p, 'document.querySelector("[data-pc=ajustar]").click();true')
    esperar(p, 'document.getElementById("pc-card").dataset.situacao==="ajustar-feito"&&document.querySelectorAll("#pc-ps .pz").length===6', 15000)
    r = js(p, CARTAO)
    assert "Ajustado em parte, e continua lenta" in r["txt"] and "mudaram 21 de 22 programas; 1 não mudou" in r["txt"] and r["bts"] == ["desfazer"], r
    assert "Energia na bateria Ligue o computador na tomada e confira de novo." in r["ps"][1], r
    assert r["ps"][5].startswith("– Antivírus não conferido"), r
    assert js(p, 'document.querySelector("#pc-problemas b").textContent') == "O ajuste não bastou: o que foi conferido"
    assert js(p, '!!document.querySelector("#pc-ps [data-pc=conferir]")')


@COM_NAVEGADOR
@pytest.mark.skipif(sys.platform != "win32", reason="o Ajustar só existe no Windows")
def test_com_sprint_rodando_o_ajustar_fica_desligado_e_diz_por_que(tmp_path, monkeypatch, abrir):
    chamadas = []
    p = _cartao(tmp_path, monkeypatch, abrir, velocidade=MEDIDA_LENTA, estado="rodando", lancar=lambda raiz, acao: chamadas.append(acao) or 0)
    esperar(p, 'document.getElementById("pc-card").dataset.situacao==="lenta"', 10000)
    r = js(p, CARTAO)
    assert r["bts"] == ["medir", "ajustar:off"], r
    assert "Há uma Sprint rodando (Fase 6 · Sprint 30): o ajuste muda os programas que ela usa, então espera ela terminar." in r["txt"], r
    # mesmo pedido direto, o observa recusa (a página não decide sozinha)
    st = js(p, 'fetch("/api/desempenho",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({acao:"ajustar"})}).then(r=>r.status)')
    assert st == 409 and chamadas == []


@COM_NAVEGADOR
@pytest.mark.skipif(sys.platform != "win32", reason="a medida curta só roda no Windows")
def test_sem_medida_medir_agora_e_a_velocidade_normal(tmp_path, monkeypatch, abrir):
    p = _cartao(tmp_path, monkeypatch, abrir)
    esperar(p, 'document.getElementById("pc-card").dataset.situacao==="sem_medida"', 10000)
    r = js(p, CARTAO)
    assert "A velocidade ainda não foi medida" in r["txt"] and r["bts"] == ["medir"] and "Medir agora" in r["txt"], r
    js(p, 'document.querySelector("[data-pc=medir]").click();true')
    esperar(p, 'document.getElementById("pc-card").dataset.situacao==="normal"', 15000)
    r = js(p, CARTAO)
    assert "Velocidade normal" in r["txt"] and "1,0×" in r["txt"] and "pela ponte, 0,74 s; direto, 0,72 s · medido aqui às" in r["txt"], r
    assert r["bts"] == ["medir"] and r["cls"] == "card", r


@COM_NAVEGADOR
@pytest.mark.skipif(sys.platform != "win32", reason="o Ajustar só existe no Windows")
def test_nada_foi_mudado_e_falha_com_o_motivo_na_tela(tmp_path, monkeypatch, abrir):
    import computador

    def lancar(raiz, acao):
        arq = computador.arquivo_do_resultado()
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(json.dumps({"acao": acao, "codigo": 1, "programas": 22, "falhas": 0,
                                   "motivo": "não achei o powercfg: nada foi mudado"}), encoding="utf-8")  # fmt: skip
        return 1

    p = _cartao(tmp_path, monkeypatch, abrir, velocidade=MEDIDA_LENTA, lancar=lancar, medir=lambda: dict(MEDIDA_LENTA))
    esperar(p, 'document.getElementById("pc-card").dataset.situacao==="lenta"', 10000)
    js(p, 'document.querySelector("[data-pc=ajustar]").click();true')
    esperar(p, 'document.getElementById("pc-card").dataset.situacao==="falhou"', 15000)
    r = js(p, CARTAO)
    assert "O ajustar não terminou: não achei o powercfg: nada foi mudado" in r["txt"], r
    assert "Ajustado" not in r["txt"] and r["bts"] == ["medir", "ajustar"], r


@COM_NAVEGADOR
def test_o_nome_hostil_da_sprint_no_cartao_fica_escapado(tmp_path, monkeypatch, abrir):
    hostil = {**MEDIDA_NORMAL, "hora": "2026-12-30T14:00:00-03:00"}
    p = _cartao(tmp_path, monkeypatch, abrir, velocidade=hostil)
    arq = p["notas"] / "execucoes" / ID / "estado.json"
    est = json.loads(arq.read_text(encoding="utf-8"))
    est["etapa"] = 'Fase <img src=x onerror="window.xss=1">'
    arq.write_text(json.dumps(est), encoding="utf-8")
    js(p, "pcPuxa();true")
    esperar(p, 'document.getElementById("pc").innerText.includes("onerror")', 10000)
    r = js(p, CARTAO)
    assert "Velocidade normal" in r["txt"] and 'medido no começo da Fase <img src=x onerror="window.xss=1">' in r["txt"], r
    assert js(p, '!document.querySelector("#pc img")&&!window.xss')


@COM_NAVEGADOR
def test_no_celular_o_grafico_abre_nas_sprints_mais_recentes(tmp_path, abrir):
    notas = notas_do_ciclo(tmp_path)
    p = abrir(notas, "ciclo", {"t": INICIO}, largura=390)
    esperar(p, 'document.querySelectorAll("#g g[data-s]").length===20', 15000)
    rol = '(()=>{const g=document.getElementById("g");return{x:g.scrollLeft,max:g.scrollWidth-g.clientWidth}})()'
    r = js(p, rol)
    assert r["max"] > 0 and r["x"] >= r["max"] - 1, r  # rola de lado e abre à direita
    js(p, 'document.getElementById("g").scrollLeft=0;cDes();true')  # o redesenho da mesma página fica onde estava
    assert js(p, rol)["x"] == 0
