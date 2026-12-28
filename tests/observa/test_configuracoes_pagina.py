"""A aba Configurações com a página servida de verdade (o aviso e a parada
automática, opcional, num combo "desligado" e "ligado").

Teste por risco: o observa de verdade (http.server) numa porta livre, sobre um bridge.yaml temporário
(cópia do modelo; nunca o real), e o Edge sem janela dirigido pelo protocolo de depuração (Node, com o
cdp_avaliar.mjs). Os quatro estados do desenho: neste computador; com lote rodando; de outro aparelho
(sem os botões); arquivo mudou por fora. Falha de rede e recusa: a mensagem na tela e o digitado fica.
A atualização não apaga o que está sendo digitado. Parada automática: ligar, desligar, valor vazio e
inválido, menor ou igual ao aviso (diz e deixa salvar), a linha no gráfico, com teclado, claro e escuro,
1280 e 600. Sem Edge ou sem Node, o teste é pulado (com o motivo).
"""

from __future__ import annotations

import json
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
    """O bridge.yaml do modelo como amostra, com o aviso em 8 e a porta 8701 fixados: o teste não
    depende do valor que esta pasta traz (o repositório público sai com o aviso null e outra porta)."""
    b = (RAIZ / "bridge.yaml").read_bytes()
    b = re.sub(rb"(?m)^(  teto_lote_usd:)[^\r\n]*", rb"\1 8              # aviso de custo do lote, em US$", b, count=1)
    return re.sub(rb"(?m)^(  porta_observa:)[^\r\n]*", rb"\1 8701           # porta do observa", b, count=1)
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))

import observa  # noqa: E402

EDGE = next((p for p in (Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                         Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")) if p.is_file()), None)  # fmt: skip
NODE = shutil.which("node")
CDP = Path(__file__).resolve().parent / "cdp_avaliar.mjs"
DADOS = Path(__file__).resolve().parent / "dados"

pytestmark = pytest.mark.skipif(EDGE is None or NODE is None, reason="sem Edge ou sem Node nesta máquina")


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
    edge = subprocess.Popen([str(EDGE), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={perfil}",
                             "--no-first-run", "--disable-extensions", "--window-size=1280,900", url],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # fmt: skip
    try:
        porta = None
        for _ in range(150):
            arq_porta = perfil / "DevToolsActivePort"
            try:  # o Edge pode estar gravando o arquivo (PermissionError no Windows): tenta de novo
                texto_porta = arq_porta.read_text() if arq_porta.is_file() else ""
            except OSError:
                texto_porta = ""
            if texto_porta.strip():
                porta = int(texto_porta.split()[0])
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
        p = {"srv": srv, "arq": arq, "ws": ws, "notas": notas, "ob": ob}
        # o endereço aparece na lista antes de a página carregar: até lá, a aba é o documento vazio inicial (onde o
        # localStorage é negado); espera a página do observa carregar, como no test_onde_pagina
        esperar(p, 'location.protocol==="http:"&&document.readyState==="complete"', 20000)
        yield p
    finally:
        edge.kill()
        try:
            edge.wait(timeout=40)
        except subprocess.TimeoutExpired:  # o Edge sem janela às vezes demora a sair; o perfil é temporário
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
    assert "Parada automática" in parada and "Quem para o lote é você, no botão Parar da aba Ao vivo." in parada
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
    topo = esperar(p, f'{TEXTO}("cf-topo").includes("lote rodando")&&{TEXTO}("cf-topo")')
    assert "limites lidos quando começou: aviso US$ 8,00, parada automática desligada." in topo
    assert "vale para o próximo" in topo and "freio" not in topo.lower()
    js(p, f'{DIGITA}("cf-aviso","20")')
    js(p, 'document.getElementById("cf-salvar").click()')
    topo = esperar(p, f'{TEXTO}("cf-topo").includes("Salvo às")&&{TEXTO}("cf-topo")')
    assert "o lote que está rodando não muda" in topo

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
    assert "Ao chegar no limite, o Claude Code termina o item em curso, grava no git, escreve o bilhete e para." in parada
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
    assert "Quem para o lote é você" in js(p, f'{TEXTO}("cf-parada")')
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
