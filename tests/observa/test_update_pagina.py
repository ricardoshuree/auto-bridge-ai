"""A aba Update com a página servida de verdade (Sprint 50).

O observa de verdade numa porta livre, com o GET /api/atualizacao trocado por respostas de mentira (os estados do
desenho), e o navegador sem janela dirigido pelo protocolo de depuração, com perfil temporário próprio (o mesmo jeito
dos outros testes de página). Confere: a aba é a última do menu, o 🔔 com texto no mouse e nome para leitor de tela, e
ele some sem versão nova; os botões mandam o pedido certo e não mandam dois; o Copiar sem área de transferência deixa
o texto selecionado; a página se recarrega quando o observa reinicia; claro e escuro, 1280 e 390, sem rolar para o
lado. Sem Brave, Chrome nem Edge, ou sem Node, o teste é pulado.
"""

from __future__ import annotations

import json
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
from test_backlog_pagina import NAVEGADOR, NODE, _avaliar, _fechar, cdp  # noqa: E402
from test_configuracoes_pagina import SEM_CLIPBOARD, esperar, js  # noqa: E402
from test_update_tela import BASE, CONSULTA, _etapas  # noqa: E402

pytestmark = pytest.mark.skipif(NAVEGADOR is None or NODE is None, reason="sem Brave, Chrome nem Edge, ou sem Node, nesta máquina")

FIM = {"soul_mudou": True, "soul": "# Instruções do projeto\n\n" + "Uma linha comprida das instruções. " * 30, "pedido": "O auto-bridge foi atualizado para a 0.8.0."}
ESTADOS = {
    "nova": BASE,
    "espera": {**BASE, "sprints": [{"projeto": "outro-projeto", "execucao": "1"}]},
    "em_dia": {**BASE, "estado": "em_dia", "ha_nova": False, "consulta": {**CONSULTA, "publicada": "0.7.0"}},
    "atualizando": {**BASE, "andamento": {"vale": True, "estado": "rodando", "etapa": 9, "para": "0.8.0", "de": "0.7.0", "etapas": _etapas(9)}},
    "falha": {**BASE, "andamento": {"vale": True, "estado": "falha", "etapa": 9, "para": "0.8.0", "de": "0.7.0", "etapas": _etapas(9, "falha"), "voltou": True,
                                    "motivo": "Atualizar as ferramentas: sem internet para baixar uma biblioteca.", "acao": "Confira a conexão e tente de novo."}},
    "pronto": {**BASE, "versao": "0.8.0", "estado": "em_dia", "ha_nova": False,
               "andamento": {"vale": True, "estado": "pronto", "etapa": 16, "para": "0.8.0", "de": "0.7.0", "etapas": _etapas(16), "fim_em": "2026-12-31T22:58:00-03:00", "fim": FIM}},
}  # fmt: skip


def _abrir(tmp_path: Path, hash_: str = "#update") -> dict:
    notas = tmp_path / "ab" / "bridge-notes"
    (notas / "placares").mkdir(parents=True, exist_ok=True)
    (notas / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (notas / "andamento.md").write_text("# andamento\n", encoding="utf-8")
    ob = observa.Observa(notas, observa.PAGINA.read_bytes().replace(observa.MARCA_PROJETO.encode(), b"Exemplo"), projeto="Exemplo")
    ob.resposta_update = dict(ESTADOS["nova"])
    ob.pedidos_update = []
    ob.update = lambda cliente: {**ob.resposta_update, "iniciado_em": ob.iniciado_em}

    def mexer(corpo: bytes) -> dict:
        ob.pedidos_update.append(json.loads(corpo))
        time.sleep(0.5)  # um pedido lento: o segundo clique chega com o primeiro em curso
        return {"feito": json.loads(corpo)["acao"]}

    ob.mexer_update = mexer
    srv = observa.criar_servidor(ob, 0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    perfil = tmp_path / "navegador"
    url = f"http://127.0.0.1:{srv.server_port}/{hash_}"
    nav = subprocess.Popen([str(NAVEGADOR), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={perfil}", "--no-first-run",
                            "--disable-extensions", "--window-size=1280,900", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # fmt: skip
    porta = ws = None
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
    for _ in range(100 if porta else 0):
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/list", timeout=5) as r:
            abas = [x for x in json.load(r) if x.get("type") == "page" and x.get("url", "").startswith("http://127.0.0.1")]
        if abas:
            ws = abas[0]["webSocketDebuggerUrl"]
            break
        time.sleep(0.1)
    return {"srv": srv, "edge": nav, "ws": ws, "ob": ob}


@pytest.fixture()
def pagina(tmp_path):
    p = _abrir(tmp_path)
    try:
        assert p["ws"], "a aba do observa não apareceu no navegador"
        esperar(p, 'location.protocol==="http:"&&document.readyState==="complete"', 20000)
        yield p
    finally:
        _fechar(p)


def _estado(p: dict, nome: str, **extra) -> None:
    p["ob"].resposta_update = {**ESTADOS[nome], **extra}


TELA = 'document.getElementById("u-tela").innerText'


def test_a_aba_e_a_ultima_do_menu_com_o_sino_que_some(pagina):
    p = pagina
    esperar(p, f'{TELA}.startsWith("Há uma versão nova: 0.8.0")', 20000)
    r = js(p, """(()=>{const a=[...document.querySelectorAll('nav a')],s=document.getElementById('u-sino');
      return {ordem:a.map(x=>x.firstChild.textContent),on:document.querySelector('nav a.on').dataset.aba,sino:!s.hidden&&s.textContent,
        titulo:s.title,nome:s.getAttribute('aria-label'),papel:s.getAttribute('role'),visivel:getComputedStyle(document.getElementById('aba-update')).display}})()""")
    assert r["ordem"] == ["Ao vivo", "Ciclo", "Terminal", "Trilha", "Métricas", "Backlog", "Configurações", "Upgrade"], r
    assert r["on"] == "update" and r["sino"] == "🔔" and r["titulo"] == "Há versão nova para instalar", r
    assert r["nome"] == "há versão nova para instalar" and r["papel"] == "img" and r["visivel"] != "none", r
    _estado(p, "pronto")
    esperar(p, f'document.getElementById("u-sino").hidden&&{TELA}.startsWith("Pronto: você está na 0.8.0")', 20000)


def test_o_sino_aparece_tambem_noutra_aba(tmp_path):
    p = _abrir(tmp_path, "#ao-vivo")
    try:
        esperar(p, 'location.protocol==="http:"&&!document.getElementById("u-sino").hidden', 20000)
        assert js(p, 'document.getElementById("aba-update").hidden') is True
    finally:
        _fechar(p)


def test_atualizar_manda_um_pedido_so_mesmo_com_dois_cliques(pagina):
    p = pagina
    esperar(p, 'document.querySelector("[data-u=atualizar]")', 20000)
    js(p, '(()=>{const b=document.querySelector("[data-u=atualizar]");b.click();b.click();return true})()')
    esperar(p, "true", 2000)
    time.sleep(1.5)
    assert p["ob"].pedidos_update == [{"acao": "atualizar"}]
    _estado(p, "atualizando")
    esperar(p, f'{TELA}.startsWith("Atualizando para a 0.8.0")', 20000)
    assert js(p, 'document.querySelectorAll("#u-tela button").length') == 0


def test_espera_e_de_outro_aparelho_o_botao_nao_age(pagina):
    p = pagina
    _estado(p, "espera")
    esperar(p, f'{TELA}.includes("Espere para atualizar: há uma Sprint rodando no projeto outro-projeto.")', 20000)
    assert js(p, 'document.querySelector("[data-u=atualizar]").disabled') is True
    js(p, 'document.querySelector("[data-u=atualizar]").click();true')
    _estado(p, "nova", pode_mexer=False)
    esperar(p, f'{TELA}.includes("De outro aparelho, esta aba só mostra")', 20000)
    assert js(p, 'document.querySelectorAll("[data-u=atualizar],[data-u=conferir]").length') == 0
    assert p["ob"].pedidos_update == []


def test_conferir_agora(pagina):
    p = pagina
    esperar(p, 'document.querySelector("[data-u=conferir]")', 20000)
    js(p, 'document.querySelector("[data-u=conferir]").click();true')
    esperar(p, "true", 2000)
    time.sleep(1)
    assert p["ob"].pedidos_update == [{"acao": "conferir"}]


@pytest.mark.parametrize(("copiou", "botao"), [(False, "Selecionado: use Ctrl+C"), (True, "Copiado")])
def test_copiar_sem_area_de_transferencia_deixa_o_texto_selecionado(pagina, copiou, botao):
    """Em http pelo IP, o navegador não libera a área de transferência: o texto fica à mostra e selecionado."""
    p = pagina
    _estado(p, "pronto")
    esperar(p, 'document.querySelector("[data-c=c]")', 20000)
    js(p, f"{SEM_CLIPBOARD}({json.dumps(copiou)})")
    js(p, 'document.querySelector("[data-c=c]").click();true')
    esperar(p, f'document.querySelector("[data-c=c]").textContent==={json.dumps(botao)}')
    assert js(p, "window.__selecionado") == FIM["pedido"]
    assert js(p, '!document.getElementById("u-ped").hidden') is True
    js(p, 'document.querySelector("[data-c=i]").click();true')
    esperar(p, f'document.querySelector("[data-c=i]").textContent==={json.dumps(botao)}')
    assert js(p, "window.__selecionado") == FIM["soul"]


def test_copiar_com_area_de_transferencia(pagina):
    p = pagina
    _estado(p, "pronto")
    esperar(p, 'document.querySelector("[data-c=i]")', 20000)
    js(p, """(()=>{window.__copiado=null;Object.defineProperty(navigator,"clipboard",{configurable:true,
      value:{writeText:t=>{window.__copiado=t;return Promise.resolve()}}});Object.defineProperty(window,"isSecureContext",{configurable:true,value:true});return true})()""")
    js(p, 'document.querySelector("[data-c=i]").click();true')
    assert esperar(p, "window.__copiado") == FIM["soul"]
    assert js(p, 'document.getElementById("u-ped").hidden') is True


def test_a_pagina_se_recarrega_quando_o_observa_reinicia(pagina):
    p = pagina
    esperar(p, f'{TELA}.startsWith("Há uma versão nova")', 20000)
    js(p, "window.__antiga=1;true")
    p["ob"].iniciado_em = "2026-12-31T23:59:59-03:00"
    esperar(p, 'window.__antiga===undefined&&document.readyState==="complete"', 20000)


MEDE = r"""new Promise(ok=>setTimeout(()=>{const s=document.getElementById("aba-update"),W=document.documentElement.clientWidth,fora=[];
  for(const e of s.querySelectorAll("*")){if(!e.offsetParent||e.closest("pre"))continue;const r=e.getBoundingClientRect();
    if(r.width&&r.right>W+1&&e.childElementCount===0&&e.textContent.trim())fora.push(e.tagName+": "+e.textContent.trim().slice(0,40))}
  const pre=document.getElementById("u-soul");
  ok({sobra:document.documentElement.scrollWidth-W,fora,largura:innerWidth,fundo:getComputedStyle(document.body).backgroundColor,
      ambar:pre&&getComputedStyle(pre).color,etapa:getComputedStyle(document.querySelector("#aba-update .u-ps.u-ok")).backgroundColor})},400))"""


@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("largura", [1280, 390])
def test_pronto_nos_dois_temas_e_larguras_sem_rolar_para_o_lado_e_o_soul_em_ambar(pagina, tema, largura):
    p = pagina
    _estado(p, "pronto")
    esperar(p, 'document.getElementById("u-soul")', 20000)
    r = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema}]}],
                ["Emulation.setDeviceMetricsOverride", {"width": largura, "height": 900, "deviceScaleFactor": 1, "mobile": False}],
                _avaliar(MEDE)])[-1]["result"]["value"]  # fmt: skip
    assert r["largura"] == largura and r["sobra"] <= 0 and r["fora"] == [], r
    assert (r["fundo"] == "rgb(20, 23, 29)") is (tema == "dark"), r
    assert r["ambar"] == ("rgb(240, 180, 41)" if tema == "dark" else "rgb(143, 90, 0)"), r  # a cor âmbar do Product Owner
    assert r["etapa"] == "rgba(0, 0, 0, 0)", r  # a etapa feita sem fundo (a classe .ok da página pinta o fundo)
