"""A aba Configurações com a página servida de verdade (o aviso e a parada
automática, opcional, num combo "desligado" e "ligado").

Teste por risco: o observa de verdade (http.server) numa porta livre, sobre um bridge.yaml temporário
(cópia do modelo; nunca o real), e o navegador sem janela dirigido pelo protocolo de depuração (Node, com o
cdp_avaliar.mjs). Os quatro estados do desenho: neste computador; com lote rodando; de outro aparelho
(sem os botões); arquivo mudou por fora. Falha de rede e recusa: a mensagem na tela e o digitado fica.
A atualização não apaga o que está sendo digitado. Parada automática: ligar, desligar, valor vazio e
inválido, menor ou igual ao aviso (diz e deixa salvar), a linha no gráfico, com teclado, claro e escuro,
1280 e 600. Sem Brave, Chrome nem Edge, ou sem Node, o teste é pulado (com o motivo).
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
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[2]


def _bridge_yaml_amostra() -> bytes:
    """O bridge.yaml do modelo como amostra, com o aviso em 8 e a porta 8701 fixados e sem a linha da rede: o teste
    não depende do valor que esta pasta traz (o repositório público sai com o aviso null e outra porta; a oficina pode
    ter a rede ligada pela aba Configurações)."""
    b = (RAIZ / "bridge.yaml").read_bytes()
    b = re.sub(rb"(?m)^  rede_observa:[^\r\n]*\r?\n", b"", b)
    b = re.sub(rb"(?m)^(  teto_lote_usd:)[^\r\n]*", rb"\1 8              # aviso de custo do lote, em US$", b, count=1)
    return re.sub(rb"(?m)^(  porta_observa:)[^\r\n]*", rb"\1 8701           # porta do observa", b, count=1)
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
DADOS = Path(__file__).resolve().parent / "dados"

pytestmark = pytest.mark.skipif(NAVEGADOR is None or NODE is None, reason="sem Brave, Chrome nem Edge, ou sem Node, nesta máquina")


@pytest.fixture()
def pagina(tmp_path):
    raiz = tmp_path / "ab"
    notas = raiz / "bridge-notes"
    (notas / "placares").mkdir(parents=True)
    for arq in sorted(DADOS.glob("*.json")):
        shutil.copy(arq, notas / "placares" / arq.name)
    (notas / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (notas / "andamento.md").write_text("# andamento\n", encoding="utf-8")
    arq = raiz / "bridge.yaml"
    arq.write_bytes(_bridge_yaml_amostra())  # cópia do modelo (sem o freio, aposentado)
    html = observa.PAGINA.read_text(encoding="utf-8").replace(observa.MARCA_PROJETO, "teste")
    ob = observa.Observa(notas, html.encode("utf-8"), projeto="teste", bridge_yaml=arq)
    srv = observa.criar_servidor(ob, 0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    perfil = tmp_path / "edge"
    url = f"http://127.0.0.1:{srv.server_port}/#config"
    edge = subprocess.Popen([str(NAVEGADOR), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={perfil}",
                             "--no-first-run", "--disable-extensions", "--window-size=1280,900", url],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # fmt: skip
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
        ws = None
        for _ in range(100):
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/list", timeout=5) as r:
                abas = [x for x in json.load(r) if x.get("type") == "page" and x.get("url", "").startswith("http://127.0.0.1")]
            if abas:
                ws = abas[0]["webSocketDebuggerUrl"]
                break
            time.sleep(0.1)
        assert ws, "a aba do observa não apareceu no navegador"
        p = {"srv": srv, "arq": arq, "ws": ws, "notas": notas, "ob": ob}
        # o endereço aparece na lista antes de a página carregar: até lá, a aba é o documento vazio inicial (onde o
        # localStorage é negado); espera a página do observa carregar, como no test_onde_pagina
        esperar(p, 'location.protocol==="http:"&&document.readyState==="complete"', 20000)
        yield p
    finally:
        edge.kill()
        try:
            edge.wait(timeout=40)
        except subprocess.TimeoutExpired:  # o navegador sem janela às vezes demora a sair; o perfil é temporário
            pass
        srv.shutdown()
        srv.server_close()


def _avaliar_cru(p: dict, expressao: str) -> tuple[dict, str]:
    """Uma avaliação na aba: a resposta do navegador lida (pode vir sem o campo "result") e o texto cru dela."""
    r = subprocess.run([NODE, str(CDP), p["ws"]], input=expressao, capture_output=True, text=True,
                       encoding="utf-8", timeout=40, check=False)  # fmt: skip
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout), r.stdout


def js(p: dict, expressao: str):
    saida, cru = _avaliar_cru(p, expressao)
    assert "exceptionDetails" not in saida, saida
    assert "result" in saida, f"o navegador respondeu sem o campo result: {cru}"
    return saida["result"].get("value")


def esperar(p: dict, condicao: str, prazo_ms: int = 10000):
    """Espera a condição (JS) ficar verdadeira na página e devolve o valor dela.

    Resposta do navegador sem o campo "result" (a página no meio de uma troca, a máquina carregada) conta como
    "ainda não", dentro do mesmo prazo; no fim do prazo, a falha mostra a última resposta crua. Nada se repete além do prazo.
    """
    fim = time.monotonic() + prazo_ms / 1000
    while True:
        resta = max(int((fim - time.monotonic()) * 1000), 0)
        saida, cru = _avaliar_cru(p, f"""new Promise((ok,no)=>{{const t0=Date.now();const f=()=>{{let r;try{{r=({condicao})}}catch(e){{}}
        if(r)return ok(r);if(Date.now()-t0>{resta})return no(new Error("prazo: {condicao.replace('"', "'")}"));
        setTimeout(f,100)}};f()}})""")
        if "result" in saida:
            assert "exceptionDetails" not in saida, f"prazo de {prazo_ms} ms: {condicao}; resposta do navegador: {cru}"
            return saida["result"].get("value")
        assert time.monotonic() < fim, f"prazo de {prazo_ms} ms: {condicao}; última resposta do navegador, sem o campo result: {cru}"
        time.sleep(0.2)


DIGITA = """((id,v)=>{const e=document.getElementById(id);e.value=v;e.dispatchEvent(new Event("input",{bubbles:true}));return true})"""
TEXTO = "(id=>document.getElementById(id).innerText)"


def test_neste_computador_salva_e_a_atualizacao_nao_apaga_o_digitado(pagina):
    p = pagina
    esperar(p, 'document.getElementById("cf-aviso").value==="8"')
    assert js(p, '!document.getElementById("cf-freio") && !document.getElementById("cf-l-freio")') is True
    parada = js(p, f'{TEXTO}("cf-parada")')
    assert "Parada automática" in parada and "Quem para a Sprint é você, no botão Parar da aba Ao vivo." in parada
    assert js(p, 'document.getElementById("cf-modo").value') == "desligado"  # nasce desligada
    assert js(p, 'document.getElementById("cf-p-campo").hidden') is True
    assert "freio" not in js(p, f'{TEXTO}("aba-config")').lower()
    cab = js(p, f'{TEXTO}("proj")')
    assert cab == f"teste · porta {p['srv'].server_port}" and "só leitura" not in cab
    assert js(p, 'document.querySelector("nav a.on").textContent') == "Configurações"
    assert js(p, 'document.querySelectorAll("#cf-tab tr").length') == 10
    assert js(p, 'document.querySelectorAll("#cf-area .b").length') == 2  # os dois placares da cópia
    assert js(p, 'document.querySelectorAll("#cf-area .lin").length') == 1  # só a linha do aviso
    assert "do aviso." in js(p, f'{TEXTO}("cf-g-t")')
    assert js(p, '!document.getElementById("cf-acao").hidden && document.getElementById("cf-salvar").disabled')

    # digitando: a atualização (cfAbre puxa na hora) não apaga
    js(p, f'{DIGITA}("cf-aviso","15,5")')
    js(p, "window.cfAbre(true)")
    time.sleep(0.6)
    assert js(p, 'document.getElementById("cf-aviso").value') == "15,5"
    assert "Aviso: de US$ 8,00 para US$ 15,50" in js(p, f'{TEXTO}("cf-res")')

    # valor inválido: marcado, Salvar desligado
    js(p, f'{DIGITA}("cf-aviso","0")')
    assert js(p, 'document.getElementById("cf-aviso").getAttribute("aria-invalid")') == "true"
    assert js(p, 'document.getElementById("cf-salvar").disabled') is True

    js(p, f'{DIGITA}("cf-aviso","9,25")')
    js(p, 'document.getElementById("cf-salvar").click()')
    assert "Salvo às" in esperar(p, f'{TEXTO}("cf-topo").includes("Salvo às")&&{TEXTO}("cf-topo")')
    lido = yaml.safe_load(p["arq"].read_text(encoding="utf-8"))
    assert lido["custo"]["teto_lote_usd"] == 9.25 and "freio_lote_usd" not in lido["custo"]
    assert js(p, f'{TEXTO}("cf-res")') == "Nenhuma mudança."

    # desligar o aviso
    js(p, 'document.getElementById("cf-l-aviso").click()')
    assert "Sem aviso" in js(p, f'{TEXTO}("cf-alerta")')
    js(p, 'document.getElementById("cf-salvar").click()')
    esperar(p, f'{TEXTO}("cf-res")==="Nenhuma mudança."')
    assert yaml.safe_load(p["arq"].read_text(encoding="utf-8"))["custo"]["teto_lote_usd"] is None


def test_copia_antiga_com_freio_salva_o_aviso_e_deixa_a_linha(pagina):
    """Gravação com o campo aposentado no arquivo: a página não mostra o freio, salva o aviso e a linha
    do freio fica byte a byte."""
    p = pagina
    esperar(p, 'document.getElementById("cf-aviso").value==="8"')
    original = p["arq"].read_bytes()
    linha = b"  freio_lote_usd: 12                # antigo\r\n"
    com_freio = re.sub(rb"(\n  teto_lote_usd: 8 [^\r\n]*\r\n)", rb"\g<1>" + linha.replace(b"\\", b"\\\\"), original, count=1)
    assert linha in com_freio
    p["arq"].write_bytes(com_freio)
    js(p, "window.cfAbre(true)")
    time.sleep(1.0)
    assert "freio" not in js(p, f'{TEXTO}("aba-config")').lower()
    js(p, f'{DIGITA}("cf-aviso","10")')
    js(p, 'document.getElementById("cf-salvar").click()')
    esperar(p, f'{TEXTO}("cf-topo").includes("Salvo às")')
    novo = p["arq"].read_bytes()
    assert linha in novo and yaml.safe_load(novo.decode())["custo"]["teto_lote_usd"] == 10


def test_arquivo_mudou_por_fora_nao_salva_e_o_digitado_fica(pagina):
    p = pagina
    esperar(p, 'document.getElementById("cf-aviso").value==="8"')
    js(p, f'{DIGITA}("cf-aviso","7")')
    original = p["arq"].read_bytes()
    p["arq"].write_bytes(original.replace(b"porta_observa: 8701", b"porta_observa: 8702"))
    mudado = p["arq"].read_bytes()
    js(p, 'document.getElementById("cf-salvar").click()')
    assert "mudou depois" in esperar(p, f'{TEXTO}("cf-topo").includes("mudou depois")&&{TEXTO}("cf-topo")')
    assert js(p, 'document.getElementById("cf-aviso").value') == "7"
    assert p["arq"].read_bytes() == mudado
    assert js(p, '!!document.querySelector("#cf-topo button")')  # Recarregar


def test_recusa_do_servidor_mostra_a_mensagem_e_o_digitado_fica(pagina):
    p = pagina
    esperar(p, 'document.getElementById("cf-aviso").value==="8"')
    # aviso com o valor na linha de baixo: o YAML lê 8 (válido; a página pega o arquivo novo sem mexer em
    # nada), mas a troca é recusada (422). Valor inválido aparece já na leitura
    # (test_limite_invalido_no_arquivo_mostra_o_erro_sem_salvar).
    p["arq"].write_bytes(p["arq"].read_bytes().replace(b"teto_lote_usd: 8 ", b"teto_lote_usd:\n    8 "))
    antes = p["arq"].read_bytes()
    js(p, "window.cfAbre(true)")
    time.sleep(1.0)
    js(p, f'{DIGITA}("cf-aviso","7")')
    js(p, 'document.getElementById("cf-salvar").click()')
    topo = esperar(p, f'{TEXTO}("cf-topo").includes("Não salvei")&&{TEXTO}("cf-topo")')
    assert "teto_lote_usd" in topo and "troque à mão" in topo
    assert js(p, 'document.getElementById("cf-aviso").value') == "7"
    assert p["arq"].read_bytes() == antes


@pytest.mark.parametrize(("escrito", "mostrado"), [(b'"doze"', "'doze'"), (b"0", "0"), (b"-3", "-3")])
def test_limite_invalido_no_arquivo_mostra_o_erro_sem_salvar(pagina, escrito, mostrado):
    """Aviso escrito à mão com valor inválido → a mensagem do servidor (campo, valor e "corrija
    no bridge.yaml") na tela, campos desligados e sem Salvar. Corrigido o arquivo, a aba volta."""
    p = pagina
    esperar(p, 'document.getElementById("cf-aviso").value==="8"')
    original = p["arq"].read_bytes()
    p["arq"].write_bytes(original.replace(b"teto_lote_usd: 8 ", b"teto_lote_usd: " + escrito + b" "))
    antes = p["arq"].read_bytes()
    js(p, "window.cfAbre(true)")
    topo = esperar(p, f'{TEXTO}("cf-topo").includes("limite inválido")&&{TEXTO}("cf-topo")')
    assert "custo.teto_lote_usd" in topo and mostrado in topo and "corrija no bridge.yaml" in topo.lower()
    assert js(p, 'document.getElementById("cf-acao").hidden && document.getElementById("cf-salvar").disabled') is True
    assert js(p, 'document.getElementById("cf-aviso").disabled && document.getElementById("cf-l-aviso").disabled') is True
    assert p["arq"].read_bytes() == antes
    p["arq"].write_bytes(original)  # corrigido à mão: a aba volta ao normal
    js(p, "window.cfAbre(true)")
    esperar(p, f'!{TEXTO}("cf-topo").includes("limite inválido")&&document.getElementById("cf-aviso").value==="8"')
    assert js(p, '!document.getElementById("cf-acao").hidden && !document.getElementById("cf-aviso").disabled') is True


def test_falha_de_rede_mostra_a_mensagem_e_o_digitado_fica(pagina):
    p = pagina
    esperar(p, 'document.getElementById("cf-aviso").value==="8"')
    js(p, f'{DIGITA}("cf-aviso","7")')
    p["srv"].shutdown()
    p["srv"].server_close()
    js(p, 'document.getElementById("cf-salvar").click()')
    topo = esperar(p, f'{TEXTO}("cf-topo").includes("Não salvei")&&{TEXTO}("cf-topo")')
    assert "Sem resposta" in topo and js(p, 'document.getElementById("cf-aviso").value') == "7"
    assert yaml.safe_load(p["arq"].read_text(encoding="utf-8"))["custo"]["teto_lote_usd"] == 8


def test_de_outro_aparelho_sem_os_botoes(pagina, monkeypatch):
    p = pagina
    esperar(p, 'document.getElementById("cf-aviso").value==="8"')
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    js(p, "window.cfAbre(true)")
    esperar(p, f'{TEXTO}("cf-topo").includes("outro aparelho")')
    assert js(p, 'document.getElementById("cf-acao").hidden') is True
    assert js(p, 'document.getElementById("cf-aviso").disabled && document.getElementById("cf-l-aviso").disabled') is True
    assert js(p, 'document.getElementById("cf-aviso").value') == "8"


def test_com_lote_rodando_vale_para_o_proximo(pagina):
    p = pagina
    pasta = p["notas"] / "execucoes" / "20991231-000000-abc123"
    pasta.mkdir(parents=True)
    estado = {"id": pasta.name, "estado": "rodando", "pid": 1, "etapa": "Fase 9", "lote": "1",
              "limites_lote": {"teto_lote_usd": 8, "freio_lote_usd": 12}}  # fmt: skip
    (pasta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    p["ob"].vivo = lambda pid: True
    js(p, "window.cfAbre(true)")
    topo = esperar(p, f'{TEXTO}("cf-topo").includes("Sprint rodando")&&{TEXTO}("cf-topo")')
    assert "limites lidos quando começou: aviso US$ 8,00, parada automática desligada." in topo
    assert "vale para o próximo" in topo and "freio" not in topo.lower()
    js(p, f'{DIGITA}("cf-aviso","20")')
    js(p, 'document.getElementById("cf-salvar").click()')
    topo = esperar(p, f'{TEXTO}("cf-topo").includes("Salvo às")&&{TEXTO}("cf-topo")')
    assert "a Sprint que está rodando não muda" in topo

    estado["limites_lote"] = {"teto_lote_usd": 8, "parada_lote_usd": 10}
    (pasta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    js(p, "window.cfAbre(true)")
    assert "parada automática US$ 10,00." in esperar(p, f'{TEXTO}("cf-topo").includes("US$ 10,00")&&{TEXTO}("cf-topo")')


# ── Parada automática ────────────────────────────────────────────────────────

MODO = """(v=>{const e=document.getElementById("cf-modo");e.value=v;e.dispatchEvent(new Event("change",{bubbles:true}));return true})"""


def test_ligar_digitar_salvar_e_desligar(pagina):
    p = pagina
    esperar(p, 'document.getElementById("cf-aviso").value==="8"')
    js(p, f'{MODO}("ligado")')
    parada = js(p, f'{TEXTO}("cf-parada")')
    assert "Ao chegar no limite, o Claude Code termina a tarefa em curso, grava no git, escreve o bilhete e para." in parada
    assert js(p, '!document.getElementById("cf-p-campo").hidden && document.getElementById("cf-p-valor").value===""')
    assert "Digite o limite" in js(p, f'{TEXTO}("cf-e-parada")')  # vazio até o dono digitar: não salva
    assert js(p, 'document.getElementById("cf-salvar").disabled') is True
    js(p, f'{DIGITA}("cf-p-valor","doze")')
    assert js(p, 'document.getElementById("cf-p-valor").getAttribute("aria-invalid")') == "true"
    assert js(p, 'document.getElementById("cf-salvar").disabled') is True
    js(p, f'{DIGITA}("cf-p-valor","12")')
    assert js(p, 'document.getElementById("cf-salvar").disabled') is False
    assert "Parada automática: de desligada para US$ 12,00" in js(p, f'{TEXTO}("cf-res")')
    assert js(p, 'document.querySelectorAll("#cf-area .lin.fr").length') == 1
    assert "parada 12" in js(p, 'document.querySelector("#cf-area .lin.fr").innerText')
    assert "0 chegariam na parada." in js(p, f'{TEXTO}("cf-g-t")')
    js(p, 'document.getElementById("cf-salvar").click()')
    esperar(p, f'{TEXTO}("cf-topo").includes("Salvo às")')
    custo = yaml.safe_load(p["arq"].read_text(encoding="utf-8"))["custo"]
    assert custo["parada_lote_usd"] == 12 and custo["teto_lote_usd"] == 8
    linha = next(x for x in p["arq"].read_text(encoding="utf-8").splitlines() if "parada_lote_usd" in x)
    assert linha.startswith("  parada_lote_usd: 12 ") and "# parada automática" in linha  # o comentário fica
    js(p, "window.cfAbre(true)")
    time.sleep(0.6)
    assert js(p, 'document.getElementById("cf-modo").value') == "ligado"
    assert js(p, 'document.getElementById("cf-p-valor").value') == "12"
    js(p, f'{MODO}("desligado")')
    assert js(p, 'document.getElementById("cf-p-campo").hidden') is True
    assert "Quem para a Sprint é você" in js(p, f'{TEXTO}("cf-parada")')
    js(p, 'document.getElementById("cf-salvar").click()')
    esperar(p, f'{TEXTO}("cf-res")==="Nenhuma mudança."')
    assert p["arq"].read_bytes() == _bridge_yaml_amostra()  # de volta ao arquivo de antes


def test_parada_menor_ou_igual_ao_aviso_diz_e_deixa_salvar(pagina):
    p = pagina
    esperar(p, 'document.getElementById("cf-aviso").value==="8"')
    js(p, f'{MODO}("ligado")')
    js(p, f'{DIGITA}("cf-p-valor","6")')
    assert "igual ou abaixo do aviso" in js(p, f'{TEXTO}("cf-alerta")')
    assert js(p, 'document.getElementById("cf-salvar").disabled') is False
    assert js(p, 'document.querySelectorAll("#cf-area .b.para").length') == 1  # 6,85 chega em 6; 5,11 não
    assert "1 chegaria na parada." in js(p, f'{TEXTO}("cf-g-t")')
    js(p, 'document.getElementById("cf-salvar").click()')
    esperar(p, f'{TEXTO}("cf-topo").includes("Salvo às")')
    assert yaml.safe_load(p["arq"].read_text(encoding="utf-8"))["custo"]["parada_lote_usd"] == 6


def test_parada_invalida_no_arquivo_mostra_o_erro_sem_salvar(pagina):
    p = pagina
    esperar(p, 'document.getElementById("cf-aviso").value==="8"')
    p["arq"].write_bytes(p["arq"].read_bytes().replace(b"parada_lote_usd: null", b"parada_lote_usd: zero"))
    antes = p["arq"].read_bytes()
    js(p, "window.cfAbre(true)")
    topo = esperar(p, f'{TEXTO}("cf-topo").includes("limite inválido")&&{TEXTO}("cf-topo")')
    assert "custo.parada_lote_usd" in topo and "'zero'" in topo
    assert js(p, 'document.getElementById("cf-modo").disabled && document.getElementById("cf-acao").hidden') is True
    assert p["arq"].read_bytes() == antes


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
    """Vários comandos do CDP numa conexão só (a emulação e o teclado valem enquanto ela está aberta)."""
    r = subprocess.run([NODE, "-e", SEQUENCIA], input=json.dumps({"ws": p["ws"], "cmds": cmds}), capture_output=True,
                       text=True, encoding="utf-8", timeout=60, check=False)  # fmt: skip
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _tecla(nome: str, codigo: int) -> list:
    return [["Input.dispatchKeyEvent", {"type": "rawKeyDown", "key": nome, "code": nome, "windowsVirtualKeyCode": codigo}],
            ["Input.dispatchKeyEvent", {"type": "keyUp", "key": nome, "code": nome, "windowsVirtualKeyCode": codigo}]]


def _avaliar(expressao: str) -> list:
    return ["Runtime.evaluate", {"expression": expressao, "awaitPromise": True, "returnByValue": True}]


def test_com_teclado_liga_e_digita_o_limite(pagina):
    """Só teclado: foco no combo, seta para baixo liga, Tab vai ao campo do limite, digita e Salvar liga."""
    p = pagina
    esperar(p, 'document.getElementById("cf-aviso").value==="8"')
    r = cdp(p, [_avaliar('document.getElementById("cf-modo").focus(),document.activeElement.id'),
                *_tecla("ArrowDown", 40),
                _avaliar('new Promise(ok=>setTimeout(()=>ok(document.getElementById("cf-modo").value),200))'),
                *_tecla("Tab", 9),
                _avaliar('document.activeElement.id'),
                ["Input.insertText", {"text": "15"}],
                _avaliar('new Promise(ok=>setTimeout(()=>ok([document.getElementById("cf-p-valor").value,'
                         'document.getElementById("cf-salvar").disabled]),200))')])  # fmt: skip
    valores = [x["result"]["value"] for x in r if isinstance(x, dict) and "result" in x and "value" in x.get("result", {})]
    assert valores == ["cf-modo", "ligado", "cf-p-valor", ["15", False]], valores


@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("largura", [1280, 600])
def test_tema_e_largura_com_a_parada_ligada(pagina, tema, largura):
    p = pagina
    esperar(p, 'document.getElementById("cf-aviso").value==="8"')
    js(p, f'{MODO}("ligado")')
    js(p, f'{DIGITA}("cf-p-valor","6")')
    medir = """new Promise(ok=>setTimeout(()=>{const s=document.getElementById("cf-modo").getBoundingClientRect(),
      c=document.getElementById("cf-parada").getBoundingClientRect(),b=document.querySelector("#cf-area .b.para"),
      l=document.querySelector("#cf-area .lin.fr");
      ok({fundo:getComputedStyle(document.body).backgroundColor,barra:getComputedStyle(b).backgroundColor,
          linha:getComputedStyle(l).borderTopColor,sobra:document.documentElement.scrollWidth-innerWidth,
          dentro:s.left>=c.left&&s.right<=c.right+1&&s.width>60,largura:innerWidth,
          texto:getComputedStyle(document.getElementById("cf-p-txt")).color})},300))"""
    r = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema}]}],
                ["Emulation.setDeviceMetricsOverride", {"width": largura, "height": 900, "deviceScaleFactor": 1, "mobile": False}],
                _avaliar(medir)])[-1]["result"]["value"]  # fmt: skip
    escuro = tema == "dark"
    assert r["largura"] == largura and r["sobra"] <= 0 and r["dentro"], r
    assert (r["fundo"] == "rgb(20, 23, 29)") is escuro, r
    assert r["barra"] == "rgb(207, 59, 59)" and r["linha"] == "rgb(207, 59, 59)", r  # --err nos dois temas
    assert r["texto"] == ("rgb(154, 161, 177)" if escuro else r["texto"]), r


# ── O nome do projeto em âmbar no alto ───────────────────────────────────────────

NOME_COMPRIDO = "nome_de_projeto_bem_comprido_sem_espaco_nem_hifen_para_quebrar_em_lugar_algum_2026"
ALTO = """new Promise(ok=>setTimeout(()=>{const n=document.getElementById("nome"),p=document.getElementById("proj"),
  h=document.querySelector("header"),cn=getComputedStyle(n);
  ok({nome:cn.color,peso:cn.fontWeight,porta:getComputedStyle(p).color,fundo:getComputedStyle(h).backgroundColor,
      texto:p.innerText,so_o_nome:p.childElementCount===1&&p.firstElementChild===n,titulo:document.title,
      sobra:document.documentElement.scrollWidth-document.documentElement.clientWidth,largura:innerWidth,
      direita:Math.round(p.getBoundingClientRect().right)})},300))"""


def _rgb(texto: str) -> tuple[int, int, int]:
    r, g, b = (int(x) for x in texto[texto.index("(") + 1:texto.index(")")].split(",")[:3])
    return r, g, b


def _contraste(a: str, b: str) -> float:
    def lum(c: tuple[int, int, int]) -> float:
        v = [x / 255 for x in c]
        v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]

    la, lb = sorted((lum(_rgb(a)), lum(_rgb(b))), reverse=True)
    return (la + 0.05) / (lb + 0.05)


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_o_nome_do_projeto_em_ambar_e_a_porta_em_cinza(pagina, tema):
    """Só o nome fica âmbar e em negrito leve (#8f5a00 no claro, #f0b429 no escuro, os do desenho); o " · porta N"
    segue cinza (--mut); o contraste do nome com o fundo do alto, medido, passa de 4,5; o título da aba não muda.
    Com a variável AB_FOTOS (uma pasta), grava a foto do alto nos dois temas. Antes, o nome era cinza como a porta."""
    p = pagina
    esperar(p, 'document.getElementById("proj").innerText.includes("porta")')
    r = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema}]}],
                ["Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 900, "deviceScaleFactor": 1, "mobile": False}],
                _avaliar(ALTO), ["Page.captureScreenshot", {"format": "png", "clip": {"x": 0, "y": 0, "width": 1280, "height": 120, "scale": 1}}]])  # fmt: skip
    a = r[2]["result"]["value"]
    escuro = tema == "dark"
    assert a["nome"] == ("rgb(240, 180, 41)" if escuro else "rgb(143, 90, 0)"), a
    assert a["peso"] == "600", a
    assert a["porta"] == ("rgb(154, 161, 177)" if escuro else "rgb(107, 115, 133)"), a  # --mut, como hoje
    assert a["fundo"] == ("rgb(28, 32, 40)" if escuro else "rgb(255, 255, 255)"), a  # --card, o fundo do alto
    assert _contraste(a["nome"], a["fundo"]) >= 4.5, (a, _contraste(a["nome"], a["fundo"]))
    assert a["texto"] == f"teste · porta {p['srv'].server_port}" and a["so_o_nome"], a
    assert a["titulo"] == "observa · teste", a
    pasta = os.environ.get("AB_FOTOS")
    if pasta:
        (Path(pasta) / f"alto-{tema}.png").write_bytes(base64.b64decode(r[3]["data"]))


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_nome_comprido_em_390_px_nao_faz_a_pagina_rolar_para_o_lado(pagina, tema):
    """Um nome comprido, sem espaço nem hífen, a 390 px: a página não rola para o lado (o nome quebra dentro do alto) e a porta
    continua logo depois dele. Antes, o nome comprido empurrava a página para a direita."""
    p = pagina
    esperar(p, 'document.getElementById("proj").innerText.includes("porta")')
    js(p, f'document.getElementById("nome").textContent={json.dumps(NOME_COMPRIDO)};true')
    r = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema}]}],
                ["Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": False}],
                _avaliar(ALTO), ["Page.captureScreenshot", {"format": "png", "clip": {"x": 0, "y": 0, "width": 390, "height": 200, "scale": 1}}]])  # fmt: skip
    a = r[2]["result"]["value"]
    assert a["largura"] == 390 and a["sobra"] <= 0 and a["direita"] <= 390, a
    assert a["texto"].replace("\n", "") == f"{NOME_COMPRIDO} · porta {p['srv'].server_port}", a
    pasta = os.environ.get("AB_FOTOS")
    if pasta:
        (Path(pasta) / f"alto-390-{tema}.png").write_bytes(base64.b64decode(r[3]["data"]))


# ── Quem trabalha em cada Sprint ────────────────────────────────────────────

AG = 'document.querySelector("#ag [data-c=%s]")'
ET = '(c=>document.querySelector(`#ag [data-c=${c}]`).closest("label").querySelector(".et").textContent)'


def test_ajudantes_desligar_avisar_descartar_e_salvar(pagina):
    p = pagina
    esperar(p, f'{AG % "tester"}.checked&&{AG % "autonomia"}.checked&&{TEXTO}("ag-cmd").includes("Comando:")')
    assert js(p, f'["tester","revisor","fila","autonomia"].map({ET}).join()') == "ligado,ligado,ligada,ligada"
    # a Fila diz que, desligada no meio de uma Sprint, a próxima já não começa sozinha (a fila decide no fim dela)
    assert "Desligada no meio de uma Sprint, a próxima já não começa sozinha." in js(p, f'{AG % "fila"}.closest("label").textContent')
    assert js(p, 'document.getElementById("ag-salvar").disabled') is True
    js(p, f'{AG % "tester"}.click();true')
    assert js(p, f'{ET}("tester")') == "desligado"
    assert js(p, f'{TEXTO}("ag-res")') == "Mudança ainda não salva"
    assert "A fila fica parada: ela só anda com o Tester e o Revisor ligados." in js(p, f'{TEXTO}("ag-al")')
    js(p, 'document.getElementById("ag-desc").click();true')  # Descartar volta ao que está salvo
    assert js(p, f'{AG % "tester"}.checked') is True and js(p, f'{TEXTO}("ag-al")') == ""
    antes = p["arq"].read_bytes()
    js(p, f'{AG % "revisor"}.click();document.getElementById("ag-salvar").click();true')
    esperar(p, f'{TEXTO}("ag-res").startsWith("Salvo no bridge.yaml, com cópia de segurança.")')
    depois = p["arq"].read_bytes()
    assert re.search(rb"(?m)^revisor: false ", depois) and depois.replace(b"revisor: false", b"revisor: true ", 1) == antes
    assert yaml.safe_load(depois)["custo"] == yaml.safe_load(antes)["custo"]  # o custo não mudou
    time.sleep(5.5)  # uma volta da atualização: o salvo fica, e o custo não acusa mudança por fora
    assert js(p, f'{AG % "revisor"}.checked') is False and "mudou depois" not in js(p, f'{TEXTO}("cf-topo")')
    assert js(p, f'{TEXTO}("ag-al")').startswith("A fila fica parada")  # a fila ligada sem o revisor


def test_ajudantes_sem_comando_de_testes_o_tester_nao_liga(pagina):
    p = pagina
    b = p["arq"].read_bytes()
    b = re.sub(rb"(?m)^  comando_testes:[^\n]*\n", b"", b, count=1)
    b = re.sub(rb"(?m)^  partes_testes:[^\n]*\n(?:    - [^\n]*\n)*", b"", b, count=1)
    p["arq"].write_bytes(b)
    js(p, "location.reload();true")
    esperar(p, f'{AG % "tester"}.disabled&&{TEXTO}("ag-cmd").length>10', 20000)
    assert js(p, f'{TEXTO}("ag-cmd")') == "Não dá para ligar ainda: falta o comando de testes no bridge.yaml. Peça ao chat para preencher."
    assert js(p, f'{AG % "tester"}.checked') is False and js(p, f'{ET}("tester")') == "desligado"
    assert js(p, f'{AG % "revisor"}.disabled') is False


def test_ajudantes_de_outro_aparelho_mostra_e_nao_muda(pagina, monkeypatch):
    p = pagina
    esperar(p, f'{AG % "tester"}.checked')
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    js(p, "window.cfAbre(true)")
    esperar(p, f'{TEXTO}("cf-topo").includes("outro aparelho")')
    esperar(p, 'document.getElementById("ag-acao").hidden')
    assert js(p, '[...document.querySelectorAll("#ag [data-c]")].every(c=>c.disabled&&c.checked)') is True


def test_ajudantes_valor_invalido_no_arquivo_mostra_o_erro_sem_salvar(pagina):
    p = pagina
    p["arq"].write_bytes(re.sub(rb"(?m)^fila: true", b"fila: sim", p["arq"].read_bytes(), count=1))
    js(p, "location.reload();true")
    erro = esperar(p, f'{TEXTO}("ag-erro").length>10&&{TEXTO}("ag-erro")', 20000)
    assert "O bridge.yaml tem um valor inválido neste bloco." in erro and "fila inválido no bridge.yaml: 'sim'" in erro
    assert js(p, 'document.getElementById("ag-acao").hidden') is True
    assert js(p, '[...document.querySelectorAll("#ag [data-c]")].every(c=>c.disabled)') is True
    assert js(p, 'document.getElementById("cf-aviso").value') == "8"  # o custo segue


# ── A atualização, o Copiar e o acesso pela rede ────────────────────────────

# troca a área de transferência por um espião: o texto que o Copiar entrega fica em window.__copiado
ESPIAO_CLIPBOARD = """(()=>{window.__copiado=null;Object.defineProperty(navigator,"clipboard",{configurable:true,
  value:{writeText:t=>{window.__copiado=t;return Promise.resolve()}}});return true})()"""
# como em http pelo IP: sem área de transferência; o execCommand("copy") falha (devolve false) ou copia (true)
SEM_CLIPBOARD = """(ok=>{window.__selecionado=null;Object.defineProperty(navigator,"clipboard",{configurable:true,value:undefined});
  document.execCommand=c=>{window.__selecionado=getSelection().toString();return ok};return true})"""


def _como_copia_instalada(p: dict) -> str:
    b = re.sub(rb'(?m)^  pasta: "\."', b'  pasta: ".."', p["arq"].read_bytes(), count=1)
    p["arq"].write_bytes(b)
    js(p, "location.reload();true")
    esperar(p, '!document.getElementById("cs").hidden', 20000)
    return yaml.safe_load(b)["versao_metodo"]


def test_conferir_sozinho_nao_aparece_na_oficina_e_o_bloco_antigo_saiu(pagina):
    p = pagina
    esperar(p, f'{AG % "tester"}.checked')
    time.sleep(1)  # a primeira leitura da aba Update já voltou (ela é pedida ao abrir a página)
    assert js(p, 'document.getElementById("cs").hidden') is True
    assert js(p, '!document.getElementById("up")&&!document.getElementById("up-cmd")') is True


def test_conferir_sozinho_numa_copia_liga_e_desliga_sem_mexer_no_bridge_yaml(pagina):
    """A escolha fica em x_backup\\observa\\atualizacao.json, e não no bridge.yaml (DN-32)."""
    p = pagina
    _como_copia_instalada(p)
    antes = p["arq"].read_bytes()
    esperar(p, 'document.getElementById("cs-op").checked&&document.getElementById("cs-et").textContent==="ligado"')
    js(p, 'document.getElementById("cs-op").click();true')
    esperar(p, '!document.getElementById("cs-op").checked&&document.getElementById("cs-et").textContent==="desligado"&&!document.getElementById("cs-op").disabled')
    estado = json.loads((p["arq"].parent / "x_backup" / "observa" / "atualizacao.json").read_text(encoding="utf-8"))
    assert estado["consulta"] is False and p["arq"].read_bytes() == antes
    js(p, 'document.getElementById("cs-op").click();true')
    esperar(p, 'document.getElementById("cs-op").checked&&!document.getElementById("cs-op").disabled')
    assert json.loads((p["arq"].parent / "x_backup" / "observa" / "atualizacao.json").read_text(encoding="utf-8"))["consulta"] is True


def test_rede_desligada_ligar_salvar_e_o_comando_de_reinicio(pagina):
    p = pagina
    esperar(p, f'{TEXTO}("rd-agora").length>0', 20000)
    assert js(p, 'document.getElementById("rd-op").checked') is False
    assert js(p, f'{TEXTO}("rd-agora")') == "Agora: esta tela só abre neste computador."
    assert js(p, f'{TEXTO}("rd-end")') == "Com a rede ligada, o endereço para abrir no celular aparece aqui."
    assert js(p, f'{TEXTO}("rd-fw")') == ""  # com a rede desligada, nada do firewall
    assert js(p, f'{TEXTO}("rd-dif")') == ""
    js(p, 'document.getElementById("rd-op").click();document.getElementById("rd-salvar").click();true')
    esperar(p, f'{TEXTO}("rd-res").startsWith("Salvo no bridge.yaml, com cópia de segurança. Vale quando o observa reiniciar.")')
    assert re.search(rb"(?m)^  rede_observa: true\r?$", p["arq"].read_bytes())
    fw = esperar(p, f'{TEXTO}("rd-fw").startsWith("✓")&&{TEXTO}("rd-fw")', 20000)  # o simulado (conftest): liberado
    assert fw == f"✓ Acessível pela rede. O firewall do Windows libera a porta {p['srv'].server_port}; vale quando o observa reiniciar.", fw
    dif = esperar(p, f'{TEXTO}("rd-dif").length>10&&{TEXTO}("rd-dif")')
    assert "A opção está salva, mas o observa ainda não reiniciou" in dif
    cmd = js(p, 'document.getElementById("rd-cmd").textContent')
    assert cmd == f"cd '{p['arq'].parent.resolve()}'\npowershell -NoProfile -ExecutionPolicy Bypass -File .\\start.ps1 restart\n#pronto"
    js(p, ESPIAO_CLIPBOARD)
    js(p, 'document.querySelector("[data-copia=rd-cmd]").click();true')
    assert esperar(p, "window.__copiado") == cmd + "\n"
    time.sleep(5.5)  # uma volta da atualização: a opção salva fica e o custo não acusa mudança por fora
    assert js(p, 'document.getElementById("rd-op").checked') is True and "mudou depois" not in js(p, f'{TEXTO}("cf-topo")')


def test_rede_ligada_de_verdade_mostra_os_enderecos_e_copia(pagina, monkeypatch):
    """Subiu com --rede (simulado: o servidor do teste ouve só em 127.0.0.1) e a opção guardada está desligada."""
    p = pagina
    monkeypatch.setattr(observa, "nome_da_maquina", lambda: "PC-TESTE")
    monkeypatch.setattr(observa, "ip_da_rota_padrao", lambda: "192.0.2.10")
    p["ob"].rede = True
    js(p, "window.cfAbre(true)")
    esperar(p, 'document.getElementById("rd-ip")', 20000)
    porta = p["srv"].server_port
    assert js(p, 'document.getElementById("rd-ip").textContent') == f"http://192.0.2.10:{porta}/"
    # com a rede ligada, só duas coisas: o endereço (o IP, que abre no celular) e se está acessível; nenhuma ressalva
    rotulos = js(p, '[...document.querySelectorAll("#rd-end .cpt span")].map(e=>e.textContent)')
    assert rotulos == ["Endereço no celular ou em outro computador"], rotulos
    esperar(p, f'{TEXTO}("rd-fw").startsWith("✓")', 20000)
    assert js(p, f'{TEXTO}("rd-fw")') == "✓ Acessível pela rede. Abra o endereço acima no outro aparelho."
    bloco = js(p, f'{TEXTO}("rd")')
    for ressalva in ("sem senha", "vê a tela", "só dá para olhar", "O IP pode mudar", "Pelo nome"):
        assert ressalva not in bloco, ressalva
    assert js(p, f'{TEXTO}("rd-agora")') == ""
    assert "subiu com --rede" in js(p, f'{TEXTO}("rd-dif")')
    js(p, ESPIAO_CLIPBOARD)
    js(p, 'document.querySelector("[data-copia=rd-ip]").click();true')
    assert esperar(p, "window.__copiado") == f"http://192.0.2.10:{porta}/"  # endereço, sem quebra no fim
    pasta = os.environ.get("AB_FOTOS")  # com a variável (uma pasta), grava a foto da tela com o bloco no meio
    if pasta:
        js(p, 'document.getElementById("rd").scrollIntoView({block:"center"});true')
        time.sleep(0.5)
        r = cdp(p, [["Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False}]])
        (Path(pasta) / "rede.png").write_bytes(base64.b64decode(r[0]["data"]))


def _fechado_e_liberar(p, monkeypatch, situacao="fechado", codigo=0):
    """O firewall fechado (simulado) e o pedido de mentira: grava o resultado e, aceito, a leitura passa a liberado."""
    import firewall as firewall_mod

    estado = {"situacao": situacao, "nome_da_rede": "Café"}
    pedidos: list = []

    def pedir(porta, processo, raiz, privada=False):
        pedidos.append((porta, privada))
        if codigo == firewall_mod.RECUSADO:
            return codigo
        arq = firewall_mod.arquivo_do_resultado()
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(json.dumps({"acao": "liberar", "codigo": 0, "criada": True, "desligadas": 0, "privada": privada}), encoding="utf-8")
        estado["situacao"] = "liberado"
        return 0

    monkeypatch.setattr(observa, "ler_firewall", lambda porta, pid: dict(estado))
    monkeypatch.setattr(observa, "nome_da_maquina", lambda: "PC-TESTE")
    monkeypatch.setattr(observa, "ip_da_rota_padrao", lambda: "192.0.2.10")
    p["ob"].liberacao.pedir = pedir
    p["ob"].rede, p["ob"]._firewall, p["ob"]._firewall_em = True, None, 0.0
    js(p, "window.cfAbre(true)")
    return pedidos


def test_firewall_fechado_o_botao_liberar_e_o_endereco_depois(pagina, monkeypatch, tmp_path):
    p = pagina
    monkeypatch.setenv("AUTO_BRIDGE_FIREWALL_PASTA", str(tmp_path / "ab-local"))
    pedidos = _fechado_e_liberar(p, monkeypatch)
    porta = p["srv"].server_port
    fw = esperar(p, 'document.querySelector("[data-rdfw=liberar]")&&' + f'{TEXTO}("rd-fw")', 20000)
    assert fw.startswith(f"✗ Ainda não acessível pela rede: o firewall do Windows fecha a porta {porta}."), fw
    assert "Liberar" in fw and "New-NetFirewallRule" not in fw and "nunca altera" not in fw
    js(p, 'document.querySelector("[data-rdfw=liberar]").click();true')
    fw = esperar(p, f'{TEXTO}("rd-fw").startsWith("✓")&&{TEXTO}("rd-fw")', 20000)
    assert fw == "✓ Acessível pela rede. Abra o endereço acima no outro aparelho.", fw
    assert js(p, 'document.getElementById("rd-ip").textContent') == f"http://192.0.2.10:{porta}/"
    assert pedidos == [(porta, False)]


def test_firewall_recusado_fica_o_botao_e_a_rede_publica_marca_no_clique(pagina, monkeypatch, tmp_path):
    import firewall as firewall_mod

    p = pagina
    monkeypatch.setenv("AUTO_BRIDGE_FIREWALL_PASTA", str(tmp_path / "ab-local"))
    pedidos = _fechado_e_liberar(p, monkeypatch, codigo=firewall_mod.RECUSADO)
    esperar(p, 'document.querySelector("[data-rdfw=liberar]")', 20000)
    js(p, 'document.querySelector("[data-rdfw=liberar]").click();true')
    fw = esperar(p, f'{TEXTO}("rd-fw").includes("Recusado")&&{TEXTO}("rd-fw")', 20000)
    assert "Recusado na janela do Windows: nada mudou." in fw and js(p, '!!document.querySelector("[data-rdfw=liberar]")'), fw
    pedidos = _fechado_e_liberar(p, monkeypatch, situacao="rede_publica")
    fw = esperar(p, f'{TEXTO}("rd-fw").includes("pública")&&{TEXTO}("rd-fw")', 20000)
    assert "o Windows marca esta rede (Café) como pública" in fw, fw
    js(p, 'document.querySelector("[data-rdfw=liberar_e_marcar_privada]").click();true')
    esperar(p, f'{TEXTO}("rd-fw").startsWith("✓")', 20000)
    assert pedidos == [(p["srv"].server_port, True)]


def test_rede_de_outro_aparelho_so_mostra(pagina, monkeypatch):
    p = pagina
    esperar(p, f'{TEXTO}("rd-agora").length>0', 20000)
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    js(p, "window.cfAbre(true)")
    esperar(p, 'document.getElementById("rd-acao").hidden&&document.getElementById("rd-op").disabled')
    assert js(p, f'{TEXTO}("rd-fw")') == ""  # o firewall só se lê no computador do observa


# ── O reinício ao salvar a rede: o observa reinicia sozinho, e a página volta sozinha na mesma aba ──────────────


def _reinicio_de_mentira(p, voltar: bool = True, quebrar: bool = False):
    """O reinício ligado, com o lançador de mentira: "voltar" troca o iniciado_em 1,5 s depois (o observa novo)."""
    (p["arq"].parent / "start.ps1").write_text("# de mentira\n", encoding="utf-8")
    chamadas: list = []

    def lancar(raiz, saida):
        chamadas.append(raiz)
        if quebrar:
            raise OSError("o Windows recusou")
        if voltar:
            threading.Timer(1.5, lambda: setattr(p["ob"], "iniciado_em", "2099-01-01T00:00:00-03:00")).start()
        return 4321

    p["ob"].reiniciar_ao_salvar = True
    p["ob"].lancar_reinicio = lancar
    return chamadas


def test_salvar_a_rede_reinicia_e_a_pagina_volta_sozinha_na_mesma_aba(pagina):
    p = pagina
    chamadas = _reinicio_de_mentira(p)
    esperar(p, f'{TEXTO}("rd-agora").length>0', 20000)
    js(p, 'window.__antes=1;document.getElementById("rd-op").click();document.getElementById("rd-salvar").click();true')
    re_ = esperar(p, 'document.querySelector("[data-re]")&&document.querySelector("[data-re]").innerText', 10000)
    assert re_ == "Reiniciando o observa… Esta página volta sozinha, nesta aba.", re_
    assert "O observa reinicia sozinho para valer." in js(p, f'{TEXTO}("rd-res")')
    # o observa "voltou" (outro iniciado_em): a página se recarrega no mesmo endereço, na aba Configurações
    esperar(p, '!window.__antes&&location.hash==="#config"&&document.getElementById("rd-op").checked', 20000)
    assert js(p, "location.href") == f"http://127.0.0.1:{p['srv'].server_port}/#config"
    assert len(chamadas) == 1


def test_o_observa_que_nao_volta_mostra_o_comando_e_o_copiar(pagina):
    p = pagina
    _reinicio_de_mentira(p, voltar=False)
    esperar(p, f'{TEXTO}("rd-agora").length>0', 20000)
    js(p, 'window.RD_RE_LIMITE_MS=2000;document.getElementById("rd-op").click();document.getElementById("rd-salvar").click();true')
    txt = esperar(p, 'document.querySelector("[data-re=nao_voltou]")&&document.querySelector("[data-re=nao_voltou]").innerText', 20000)
    assert txt == "O observa não voltou em 2 s. Reinicie você: copie e cole no PowerShell. Depois, recarregue esta página.", txt
    cmd = js(p, 'document.getElementById("rd-cmd").textContent')
    assert cmd.endswith("powershell -NoProfile -ExecutionPolicy Bypass -File .\\start.ps1 restart\n#pronto"), cmd
    js(p, ESPIAO_CLIPBOARD)
    js(p, 'document.querySelector("[data-copia=rd-cmd]").click();true')
    assert esperar(p, "window.__copiado") == cmd + "\n"


def test_rede_desligada_com_a_pagina_aberta_pelo_ip_fica_o_aviso_do_endereco_local(pagina):
    """Pelo IP (simulado pelo RD_RE_HOST), desligar a rede: o observa novo só ouve neste computador; passado o limite,
    fica o aviso de abrir localhost, nunca o "não voltou"."""
    p = pagina
    _reinicio_de_mentira(p, voltar=False)
    p["ob"].rede = True  # no ar com a rede
    esperar(p, f'{TEXTO}("rd-agora").length>0', 20000)
    js(p, 'document.getElementById("rd-op").click();document.getElementById("rd-salvar").click();true')
    esperar(p, f'{TEXTO}("rd-res").startsWith("Salvo no bridge.yaml")', 20000)  # ligada, como o observa: sem reinício
    js(p, 'window.RD_RE_LIMITE_MS=1500;window.RD_RE_HOST="192.0.2.10";'
          'document.getElementById("rd-op").click();document.getElementById("rd-salvar").click();true')  # fmt: skip
    esperar(p, 'document.querySelector("[data-re=reiniciando]")', 10000)
    time.sleep(4)
    assert js(p, '!document.querySelector("[data-re=nao_voltou]")') is True
    txt = js(p, 'document.querySelector("[data-re=reiniciando]").innerText')
    port = p["srv"].server_port
    assert txt == (f"Reiniciando o observa… Esta página volta sozinha, nesta aba. Com a rede desligada, este endereço deixa de "
                   f"abrir: neste computador, abra localhost:{port} no navegador."), txt  # fmt: skip


def test_o_reinicio_que_nao_comeca_diz_o_motivo_e_o_comando(pagina):
    p = pagina
    _reinicio_de_mentira(p, quebrar=True)
    esperar(p, f'{TEXTO}("rd-agora").length>0', 20000)
    js(p, 'document.getElementById("rd-op").click();document.getElementById("rd-salvar").click();true')
    txt = esperar(p, 'document.querySelector("[data-re=falhou]")&&document.querySelector("[data-re=falhou]").innerText', 20000)
    assert txt.startswith("O observa não reiniciou: o reinício não começou (OSError: o Windows recusou)."), txt
    assert js(p, '!!document.getElementById("rd-cmd")') is True


def test_a_rede_de_dominio_diz_o_motivo_sem_o_botao(pagina, monkeypatch, tmp_path):
    p = pagina
    monkeypatch.setenv("AUTO_BRIDGE_FIREWALL_PASTA", str(tmp_path / "ab-local"))
    _fechado_e_liberar(p, monkeypatch, situacao="rede_dominio")
    fw = esperar(p, f'{TEXTO}("rd-fw").includes("domínio")&&{TEXTO}("rd-fw")', 20000)
    assert "o Windows marca esta rede (Café) como de empresa (domínio), e a liberação do auto-bridge vale só na rede privada" in fw, fw
    assert f"Nesta rede, quem libera a porta {p['srv'].server_port} é quem cuida dela." in fw
    assert js(p, '!document.querySelector("[data-rdfw]")') is True



def aba_cheia(p: dict, monkeypatch) -> None:
    """A aba no estado mais cheio: cópia instalada (o bloco da atualização), a rede ligada de verdade (simulada, com
    nome e IP de documentação) e a opção desligada (a faixa e o comando de reinício), o firewall fechado (o botão
    Liberar) e a fila sem o revisor (o aviso)."""
    monkeypatch.setattr(observa, "nome_da_maquina", lambda: "PC-TESTE")
    monkeypatch.setattr(observa, "ip_da_rota_padrao", lambda: "192.0.2.10")
    monkeypatch.setattr(observa, "ler_firewall", lambda porta, pid: {"situacao": "fechado"})
    p["ob"].rede, p["ob"]._firewall, p["ob"]._firewall_em = True, None, 0.0
    _como_copia_instalada(p)
    esperar(p, 'document.getElementById("rd-ip")&&document.querySelector("[data-rdfw=liberar]")&&document.getElementById("rd-cmd")', 20000)
    js(p, f'{AG % "revisor"}.click();true')
    esperar(p, f'{TEXTO}("ag-al").startsWith("A fila fica parada")')


MEDE_ABA = r"""new Promise(ok=>setTimeout(()=>{const s=document.getElementById("aba-config"),W=document.documentElement.clientWidth,fora=[];
  for(const e of s.querySelectorAll("*")){if(!e.offsetParent||e.closest("pre,table"))continue;const r=e.getBoundingClientRect();
    if(r.width&&r.right>W+1&&e.childElementCount===0&&e.textContent.trim())fora.push(e.tagName+"#"+e.id+": "+e.textContent.trim().slice(0,40))}
  const cols=getComputedStyle(document.querySelector("#ag .ajs")).gridTemplateColumns.split(" ").length;
  ok({sobra:document.documentElement.scrollWidth-W,fora,cols,largura:innerWidth,fundo:getComputedStyle(document.body).backgroundColor,
      aviso:getComputedStyle(document.querySelector("#ag-al .faixa")).color,et:getComputedStyle(document.querySelector("#ag .agi .et")).color})},300))"""


@pytest.mark.parametrize("tema", ["light", "dark"])
@pytest.mark.parametrize("largura", [1280, 390])
def test_blocos_novos_nos_dois_temas_e_larguras_sem_rolar_para_o_lado(pagina, monkeypatch, tema, largura):
    p = pagina
    aba_cheia(p, monkeypatch)
    r = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema}]}],
                ["Emulation.setDeviceMetricsOverride", {"width": largura, "height": 900, "deviceScaleFactor": 1, "mobile": False}],
                _avaliar(MEDE_ABA)])[-1]["result"]["value"]  # fmt: skip
    assert r["largura"] == largura and r["sobra"] <= 0 and r["fora"] == [], r  # os comandos longos rolam dentro da caixa
    assert r["cols"] == (2 if largura == 1280 else 1), r  # os quatro ajudantes em duas colunas; no celular, em uma
    assert (r["fundo"] == "rgb(20, 23, 29)") is (tema == "dark"), r
    assert r["et"] == "rgb(47, 158, 91)", r  # "ligado" do Tester na cor --ok, nos dois temas
