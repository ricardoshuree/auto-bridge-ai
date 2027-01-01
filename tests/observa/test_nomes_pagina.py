"""Os nomes do Scrum nas sete abas do observa, com a página servida de verdade.

Teste por risco: o observa de verdade (http.server) numa porta livre, sobre uma pasta de notas temporária com dados de
exemplo (dois placares gravados, a revisão de um deles, o ponte.md com os bilhetes, o andamento.md, um card do quadro
do Backlog.md, uma execução rodando com o tester e o revisor ligados, e o bridge.yaml), e o navegador sem janela dirigido
pelo protocolo de depuração (Node). Em cada aba (Ao vivo, Ciclo, Terminal, Trilha, Métricas, Backlog e Configurações),
o texto visível, os textos de ajuda ao passar o mouse (title, data-tip, data-dica), os rótulos para leitor de tela, o
resumo do bilhete do passo 2 e o título da aba não podem trazer lote, portão, onda, placar ou dono. Fica de fora só o
texto de um bilhete (a janela do bilhete inteiro); endereços, rotas, arquivos e campos (#placar, /api/placares,
bridge-notes\\placares\\, teto_lote_usd) também não contam, porque não mudam. Com os textos de antes, falha
(a aba se chamava Placar). Em 1280 e 390 px, nenhum texto passa da tela nem a página rola para o lado. Com a variável
AB_FOTOS (uma pasta), grava as fotos das sete abas em 1280 e em 390. Sem Brave, Chrome nem Edge, ou sem Node, os
testes são pulados (com o motivo).
"""

from __future__ import annotations

import base64
import json
import os
import re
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

# o navegador dos testes de página, sem janela e com um perfil temporário próprio (--user-data-dir): o Brave, o
# Chrome ou o Edge, o primeiro que houver (quem baixa o método pode ter só um deles)
_PASTAS = [os.environ.get(v) or d for v, d in (("ProgramFiles", r"C:\Program Files"), ("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                                               ("LOCALAPPDATA", ""))]  # fmt: skip
NAVEGADOR = next((p for exe in (r"BraveSoftware\Brave-Browser\Application\brave.exe", r"Google\Chrome\Application\chrome.exe",
                              r"Microsoft\Edge\Application\msedge.exe")
                  for p in (Path(pasta, exe) for pasta in _PASTAS if pasta) if p.is_file()), None)  # fmt: skip
NODE = shutil.which("node")
COM_NAVEGADOR = pytest.mark.skipif(NAVEGADOR is None or NODE is None, reason="sem Brave, Chrome nem Edge, ou sem Node, nesta máquina")
if NAVEGADOR is not None and NODE is not None:
    from test_configuracoes_pagina import _avaliar, _bridge_yaml_amostra, cdp, esperar, js  # noqa: E402

AGORA = datetime.fromisoformat("2026-12-22T18:05:07-03:00")
ID_VIVO = "20261222-180000-cccccc"
PLACARES = (("20261221-100000-aaaaaa", "1", "2026-12-21T10:00:00-03:00", "2026-12-21T10:20:00-03:00", 2.5),
            ("20261222-100000-bbbbbb", "2", "2026-12-22T10:00:00-03:00", "2026-12-22T10:31:00-03:00", 3.75))  # fmt: skip


def _ida(etapa: int, n: int) -> str:
    return (f"🟪 BILHETE · Claude do chat → Claude Code\nFase: {etapa} · Lote: {n}\nCard: TASK-5\n"
            "Branch: task-5-um-exemplo (sai de main)\nDET: docs\\det.md v0.10\n\nAssunto: um exemplo de tela.\n\n"
            "ITENS\n\n1. Primeira tarefa\n2. Segunda tarefa\n3. Terceira tarefa\n\nFIM DO BILHETE\n\n---\n\n")  # fmt: skip


def _volta(etapa: int, n: int) -> str:
    return (f"🟪 BILHETE · Claude Code → Claude do chat\nFase: {etapa} · Lote: {n}\n\nSTATUS POR ITEM\n"
            "| Item | Status | Arquivo | Commit |\n|---|---|---|---|\n| 1/3 | DONE | a | 1 |\n| 2/3 | DONE | b | 2 |\n"
            "| 3/3 | DONE_WITH_CONCERNS | c | 3 |\n\nFIM DO BILHETE\n\n---\n\n")  # fmt: skip


def _placar(id_: str, lote: str, inicio: str, fim: str, custo: float) -> dict:
    return {
        "execucao": {"id": id_, "etapa": "Fase 6", "lote": lote, "inicio": inicio, "fim": fim, "estado": "terminado"},
        "lote": {"custo_usd_equivalente": custo, "tokens": {"entrada": 10, "saida": 200, "cache_criado": 300, "cache_lido": 4000},
                 "turnos": 40, "duration_ms": 1200000, "duration_api_ms": 900000, "modelo": "claude-opus-5-5",
                 "teto_lote_usd": 8, "acima_do_teto": False, "custo_fechamento_usd": custo},
        "itens": [{"hash": f"a{k}{lote}0000", "item": k, "mensagem": f"Fase 6 · Sprint {lote} · item {k}/3: a tarefa {k}",
                   "arquivos": ["app/um.py"], "linhas_mais": 10 * k, "linhas_menos": k, "custo_usd": round(custo / 3, 2),
                   "custo_motivo": None} for k in (1, 2, 3)],
        "testes": [{"comando": "uv run pytest -q", "resumo": "12 passed in 0.50s", "erro": False, "hora": fim}],
        "contador": {"custo_usd": custo},
        "fonte": {"execucao": "ponte (estado.json e pedido.json)", "lote": "sdk (estado.json)", "teto": "bridge.yaml (custo.teto_lote_usd)",
                  "itens": "git · commits por hash", "testes": "eventos (eventos.jsonl)", "versao_esquema": 1},
    }  # fmt: skip


def _montar(raiz: Path) -> Path:
    notas = raiz / "bridge-notes"
    (notas / "placares").mkdir(parents=True)
    for p in PLACARES:
        (notas / "placares" / f"{p[0]}.json").write_text(json.dumps(_placar(*p), ensure_ascii=False), encoding="utf-8")
    (notas / "revisoes").mkdir()
    (notas / "revisoes" / f"{PLACARES[1][0]}.json").write_text(json.dumps(
        {"etapa": "Fase 6", "lote": "2", "hora": "2026-12-22T11:00:00-03:00", "correcoes_obrigatorias": 0, "sugestoes": 1,
         "nota": "Sem correção."}, ensure_ascii=False), encoding="utf-8")  # fmt: skip
    (notas / "ponte.md").write_text("# ponte\n\n" + _ida(6, 1) + _volta(6, 1) + _ida(6, 2) + _volta(6, 2) + _ida(7, 1), encoding="utf-8")
    (notas / "andamento.md").write_text(
        "# Andamento\n\n## Itens do lote atual (Fase 7 · Lote 1)\n\n- [x] 1/3 · Primeira tarefa · 18:02 · feita\n"
        "- [ ] 2/3 · Segunda tarefa\n- [ ] 3/3 · Terceira tarefa\n", encoding="utf-8")  # fmt: skip
    tarefas = notas / "backlog" / "tasks"
    tarefas.mkdir(parents=True)
    (tarefas / "task-5 - Um-exemplo.md").write_bytes(
        b"---\nid: TASK-5\ntitle: Um exemplo de tela\nstatus: Em execu\xc3\xa7\xc3\xa3o\npriority: high\n---\n\n"
        b"## Description\n\nUm exemplo.\n")  # fmt: skip
    pasta = notas / "execucoes" / ID_VIVO
    pasta.mkdir(parents=True)
    (pasta / "estado.json").write_text(json.dumps({
        "id": ID_VIVO, "etapa": "Fase 7", "lote": "1", "pid": 4242, "estado": "rodando", "inicio": "2026-12-22T18:00:00-03:00",
        "limites_lote": {"teto_lote_usd": 8, "parada_lote_usd": None}, "tester": {"ligado": True, "partes": 3},
        "revisor": {"ligado": True}}), encoding="utf-8")  # fmt: skip
    eventos = [
        {"hora": "2026-12-22T18:00:03-03:00", "tipo": "inicio", "texto": "sessão s", "modelo": "claude-opus-5-5"},
        {"hora": "2026-12-22T18:00:05-03:00", "tipo": "texto", "texto": "Vou ler o bilhete."},
        {"hora": "2026-12-22T18:00:09-03:00", "tipo": "comando", "texto": "uv run pytest -q", "id": "c1"},
        {"hora": "2026-12-22T18:00:20-03:00", "tipo": "retorno", "texto": "12 passed in 0.50s", "id": "c1"},
        {"hora": "2026-12-22T18:02:07-03:00", "tipo": "commit", "texto": "abc1234 Fase 7 · Sprint 1 · item 1/3: a primeira", "hash": "abc1234"},
    ]  # fmt: skip
    (pasta / "eventos.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in eventos), encoding="utf-8")
    (pasta / "custo.json").write_text(json.dumps({"custo_usd": 1.25, "chamadas": 9, "ultima_em": "2026-12-22T18:04:50-03:00"}), encoding="utf-8")
    (raiz / "bridge.yaml").write_bytes(_bridge_yaml_amostra())
    return notas


@pytest.fixture(scope="module")
def tela(tmp_path_factory):
    """O observa com a página de verdade numa porta livre e o navegador sem janela, sobre os dados de exemplo."""
    tmp = tmp_path_factory.mktemp("nomes")
    raiz = tmp / "ab"
    notas = _montar(raiz)
    html = observa.PAGINA.read_text(encoding="utf-8").replace(observa.MARCA_PROJETO, "exemplo")
    ob = observa.Observa(notas, html.encode("utf-8"), projeto="exemplo", vivo=lambda pid: True, agora=lambda: AGORA,
                         bridge_yaml=raiz / "bridge.yaml", quadro_pasta=notas / "backlog")  # fmt: skip
    srv = observa.criar_servidor(ob, 0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    perfil = tmp / "edge"
    edge = subprocess.Popen([str(NAVEGADOR), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={perfil}",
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
        p = {"srv": srv, "ws": ws, "notas": notas}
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


# (aba, condição de pronta: os dados já chegaram)
ABAS = (
    ("ao-vivo", 'document.querySelector("#vivo .topo")&&document.getElementById("onde-bloco")&&document.querySelector("[data-bloco=tes] .tst")'),
    ("ciclo", 'document.querySelector("#g svg,#gsem")&&document.querySelector("#tab-status tr td")&&document.getElementById("pc").textContent.length>20'),
    ("terminal", 'document.querySelector("#tm-li .g")&&document.getElementById("tm-lote").textContent.includes("Sprint")'),
    ("trilha", 'document.querySelector("#tlinhas .linha")&&document.querySelector("#tab-intervalos td")'),
    ("placar", 'document.querySelector("#tab tr td")&&document.getElementById("o5rev").textContent.length>2'),
    ("backlog", 'document.querySelector("#bk-kb [data-id]")'),
    ("config", 'document.querySelector("#cf-tab tr td")&&document.getElementById("cf-g-t").textContent.length>2'),
)  # fmt: skip

# O texto que a pessoa lê na aba aberta: o alto (nome, porta e as abas), a aba, os textos ao passar o mouse, os rótulos
# para leitor de tela, o título da aba do navegador e, na aba Ao vivo, o resumo do bilhete do passo 2.
# Fica de fora o que é dado do projeto, escrito como está no arquivo: o valor de cada campo do bridge.yaml (aba Configurações).
TEXTO = r"""(qual=>{const s=document.getElementById("aba-"+qual),h=document.querySelector("header");let corpo=s.innerText;
  for(const d of s.querySelectorAll("#cf-tab td:nth-child(2)"))corpo=corpo.replace(d.innerText,"");
  const t=[h.innerText,corpo,document.title];
  for(const e of [h,...h.querySelectorAll("*"),s,...s.querySelectorAll("*")])for(const a of ["title","data-tip","data-dica","aria-label","placeholder"])if(e.getAttribute&&e.getAttribute(a))t.push(e.getAttribute(a));
  if(qual==="ao-vivo"&&VD&&VD.onde)t.push(vResumo(VD.onde.bilhete,""));
  return t.join("\n")})"""

# endereços, rotas, arquivos e campos não mudam: saem antes da busca
_RX_IDENTIFICADOR = re.compile(r"\S*[\\/_#]\S*|\S+\.(?:py|json|jsonl|md|yaml|ps1|html)\b")
_RX_ANTIGO = re.compile(r"\b(lotes?|port[ãa]o|port[õo]es|ondas?|placar(?:es)?|donos?)\b", re.IGNORECASE)


def nomes_antigos(texto: str) -> list[str]:
    """As palavras antigas no texto, fora de endereços, rotas, arquivos e campos, com um pedaço em volta."""
    limpo = _RX_IDENTIFICADOR.sub(" ", texto)
    return [limpo[max(0, m.start() - 40):m.end() + 40].replace("\n", " ⏎ ") for m in _RX_ANTIGO.finditer(limpo)]


def test_a_busca_pega_as_palavras_e_deixa_os_enderecos():
    assert nomes_antigos("Placar · Lote 3 · Portão 1 · os portões · Fechar a onda · aprovado do dono") != []
    assert len(nomes_antigos("Placar · Lote 3 · Portão 1 · os portões · Fechar a onda · aprovado do dono")) == 6
    assert nomes_antigos("#placar /api/placares bridge-notes\\placares\\ teto_lote_usd placar.py · Sprint 3 · Gate 1") == []


def _abrir(p: dict, aba: str, pronta: str) -> None:
    js(p, f'location.hash="#{aba}";true')
    esperar(p, pronta, 20000)
    if aba == "ciclo":  # as listas fechadas também são texto da aba
        js(p, 'document.getElementById("c-listas").open=true;true')
    if aba == "backlog":  # o detalhe do card também é texto da aba (o clique abre e fecha: só se estiver fechado)
        js(p, 'document.getElementById("bk-dt").hidden&&document.querySelector("#bk-kb [data-id]").click();true')
        esperar(p, '!document.getElementById("bk-dt").hidden', 10000)


@COM_NAVEGADOR
@pytest.mark.parametrize(("aba", "pronta"), ABAS, ids=[a for a, _ in ABAS])
def test_nenhum_nome_antigo_no_texto_da_aba(tela, aba, pronta):
    _abrir(tela, aba, pronta)
    texto = js(tela, f"{TEXTO}({json.dumps(aba)})")
    assert len(texto) > 200, texto  # a aba carregou os dados de exemplo
    assert nomes_antigos(texto) == [], aba


@COM_NAVEGADOR
def test_os_nomes_novos_estao_la(tela):
    """O que mudou de nome aparece com o nome novo: a aba Métricas (endereço #placar), os Gates, as etapas do Scrum e
    "Sprint N" no lugar de "Lote N", também num lote antigo."""
    _abrir(tela, "ao-vivo", ABAS[0][1])  # o fluxo "Onde estamos" fica na aba Ao vivo
    vivo = js(tela, f'{TEXTO}("ao-vivo")').lower()  # os títulos dos blocos vêm em maiúsculas pela folha de estilo
    for nome in ("Backlog", "Refinamento", "Sprint Planning", "Incremento", "Sprint Review", "Retrospectiva", "Gate 1",
                 "Gate 3", "Fase 7 · Sprint 1"):  # fmt: skip
        assert nome.lower() in vivo, nome
    _abrir(tela, "ciclo", ABAS[1][1])
    ciclo = js(tela, f'{TEXTO}("ciclo")').lower()
    for nome in ("Fase 6 · Sprint 1", "Status das tarefas por Sprint", "Esperado e realizado, por Sprint",
                 "Este computador"):  # fmt: skip
        assert nome.lower() in ciclo, nome
    # o nome de cada aba sem o sino da aba Update (um span à parte, escondido sem versão nova)
    assert js(tela, '[...document.querySelectorAll("nav a")].map(a=>a.getAttribute("href")+" "+a.firstChild.textContent).join("|")') == (
        "#ao-vivo Ao vivo|#ciclo Ciclo|#terminal Terminal|#trilha Trilha|#placar Métricas|#backlog Backlog|#config Configurações|#update Upgrade")
    _abrir(tela, "placar", ABAS[4][1])
    assert "o4 · métricas da sprint, por tarefa" in js(tela, f'{TEXTO}("placar")').lower()


MEDIDA = r"""(()=>{const s=document.querySelector(".aba:not([hidden])"),W=document.documentElement.clientWidth,fora=[];
  for(const e of s.querySelectorAll("*")){if(!e.offsetParent||e.closest(".of,.fluxo,.tm-li,.fx,pre,table"))continue;const r=e.getBoundingClientRect();
    if(r.width&&r.right>W+1&&getComputedStyle(e).overflow==="visible"&&e.childElementCount===0&&e.textContent.trim())fora.push(e.tagName+"."+e.className+": "+e.textContent.trim().slice(0,50))}
  return{sobra:document.documentElement.scrollWidth-W,largura:innerWidth,fora:fora.slice(0,5)}})()"""


def _foto(p: dict, largura: int, tema: str, nome: str) -> dict:
    altura = 900 if largura > 600 else 844
    r = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema}]}],
                ["Emulation.setDeviceMetricsOverride", {"width": largura, "height": altura, "deviceScaleFactor": 1, "mobile": False}],
                _avaliar("new Promise(ok=>setTimeout(()=>ok(true),400))"), _avaliar(MEDIDA),
                ["Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False}]])  # fmt: skip
    pasta = os.environ.get("AB_FOTOS")
    if pasta:
        (Path(pasta) / f"{nome}-{largura}-{tema}.png").write_bytes(base64.b64decode(r[4]["data"]))
    return r[3]["result"]["value"]


@COM_NAVEGADOR
@pytest.mark.parametrize(("aba", "pronta"), ABAS, ids=[a for a, _ in ABAS])
def test_em_1280_px_nada_passa_da_tela(tela, aba, pronta):
    _abrir(tela, aba, pronta)
    for tema in ("light", "dark"):
        m = _foto(tela, 1280, tema, aba)
        assert m["largura"] == 1280 and m["sobra"] <= 0 and m["fora"] == [], (tema, m)


@COM_NAVEGADOR
@pytest.mark.parametrize("aba", [a for a, _ in ABAS])
def test_em_390_px_nada_passa_da_tela(tela, aba):
    _abrir(tela, aba, dict(ABAS)[aba])
    for tema in ("light", "dark"):
        m = _foto(tela, 390, tema, aba)
        assert m["largura"] == 390 and m["sobra"] <= 0 and m["fora"] == [], (tema, m)
    cdp(tela, [["Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 900, "deviceScaleFactor": 1, "mobile": False}]])
