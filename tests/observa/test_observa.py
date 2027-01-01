"""observa.py: o servidor (só lê, salvo o POST da aba Configurações, testado em test_ajustes.py). Servidor de verdade numa porta livre de
teste (127.0.0.1, porta escolhida pelo sistema), sobre uma pasta de notas temporária com cópias dos
placares de amostra (tests\\observa\\dados\\: dois placares no formato que a ponte grava, com valores
inventados) e a amostra do ponte.md das checagens."""

from __future__ import annotations

import builtins
import hashlib
import http.client
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))

import observa  # noqa: E402

DADOS = Path(__file__).resolve().parent / "dados"
PLACARES_AMOSTRA = sorted(DADOS.glob("*.json"))
PONTE_AMOSTRA = RAIZ / "tests" / "checagens" / "dados" / "ponte_amostra.md"
ID_LOTE1 = "20270309-151509-e16b62"
ID_LOTE2 = "20270309-174544-0de1fa"


@pytest.fixture()
def notas(tmp_path):
    """bridge-notes\\ temporário com as cópias dos placares de amostra, um ponte.md e um andamento.md."""
    pasta = tmp_path / "ab" / "bridge-notes"
    (pasta / "placares").mkdir(parents=True)
    for arq in PLACARES_AMOSTRA:
        shutil.copy(arq, pasta / "placares" / arq.name)
    (pasta / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (pasta / "andamento.md").write_text("# andamento\n", encoding="utf-8")
    (tmp_path / "ab" / "segredo.txt").write_text("fora das rotas\n", encoding="utf-8")
    return pasta


@pytest.fixture()
def servidor(notas):
    srv = observa.criar_servidor(observa.Observa(notas, b"<!DOCTYPE html><title>observa</title>"), 0)
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    t.start()
    yield srv
    srv.shutdown()
    srv.server_close()


def pedir(srv, metodo: str, caminho: str) -> tuple[int, dict, bytes]:
    c = http.client.HTTPConnection(observa.HOST, srv.server_port, timeout=10)
    try:
        c.request(metodo, caminho)
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()


def test_ouve_so_em_127_0_0_1(servidor):
    assert servidor.server_address[0] == "127.0.0.1"


def test_rotas_basicas(servidor):
    status, cab, corpo = pedir(servidor, "GET", "/")
    assert status == 200 and cab["Content-Type"].startswith("text/html") and b"observa" in corpo
    status, cab, corpo = pedir(servidor, "GET", "/api/placares")
    assert status == 200 and cab["Content-Type"].startswith("application/json")
    lista = json.loads(corpo)
    assert [x["id"] for x in lista] == [p.stem for p in PLACARES_AMOSTRA]
    lote2 = next(x for x in lista if x["id"] == ID_LOTE2)
    assert lote2 == {"id": ID_LOTE2, "etapa": "Fase 22", "lote": "2",
                     "inicio": "2027-03-09T17:45:44-03:00", "fim": "2027-03-09T18:04:11-03:00",
                     "estado": "terminado", "custo": 6.8476982, "turnos": 110,
                     "duration_ms": 1103610, "origem": None, "custo_proprio": 6.8476982,
                     "custo_proprio_motivo": None}  # fmt: skip
    status, _, corpo = pedir(servidor, "GET", f"/api/placar/{ID_LOTE1}")
    assert status == 200
    assert json.loads(corpo) == json.loads((DADOS / f"{ID_LOTE1}.json").read_text(encoding="utf-8"))
    status, _, corpo = pedir(servidor, "GET", f"/api/etapas/{ID_LOTE2}")
    assert status == 200 and len(json.loads(corpo)["etapas"]) == 7


@pytest.mark.parametrize(
    "id_",
    ["..%2F..%2Fsegredo.txt", "../../segredo.txt", "..", "a.b", "a%20b", "%C3%A7", "x;y", "-x", ""],
)
@pytest.mark.parametrize("rota", ["/api/placar/", "/api/etapas/"])
def test_id_fora_do_padrao_e_400(servidor, rota, id_):
    status, _, corpo = pedir(servidor, "GET", rota + id_)
    assert status == 400, corpo
    assert "id inválido" in json.loads(corpo)["erro"]


@pytest.mark.parametrize("rota", ["/api/placar/", "/api/etapas/"])
def test_id_que_nao_existe_e_404(servidor, rota):
    status, _, corpo = pedir(servidor, "GET", rota + "20990101-000000-nada")
    assert status == 404 and "nenhuma Métrica gravada" in json.loads(corpo)["erro"]


@pytest.mark.parametrize("caminho", ["/api", "/api/placares/", "/observa.html", "/../bridge.yaml", "/x"])
def test_outro_caminho_e_404(servidor, caminho):
    assert pedir(servidor, "GET", caminho)[0] == 404


@pytest.mark.parametrize("metodo", ["POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS", "TRACE", "FOO"])
def test_so_get_outro_metodo_e_405(servidor, metodo):
    status, cab, _ = pedir(servidor, metodo, "/api/placares")
    assert status == 405 and cab["Allow"] == "GET"


def test_nenhuma_rota_le_fora_das_notas_permitidas(servidor, notas, monkeypatch):
    """Toda abertura de arquivo durante os pedidos fica em placares\\*.json, ponte.md ou andamento.md."""
    abertos: list[Path] = []
    open_original, path_open_original = builtins.open, pathlib.Path.open

    def _open(arq, *a, **k):
        if isinstance(arq, str | os.PathLike):
            abertos.append(Path(arq))
        return open_original(arq, *a, **k)

    def _path_open(self, *a, **k):
        abertos.append(Path(self))
        return path_open_original(self, *a, **k)

    monkeypatch.setattr(builtins, "open", _open)
    monkeypatch.setattr(pathlib.Path, "open", _path_open)
    caminhos = ["/", "/api/placares", f"/api/placar/{ID_LOTE2}", f"/api/etapas/{ID_LOTE2}",
                f"/api/etapas/{ID_LOTE1}", "/api/placar/..%2F..%2Fsegredo.txt", "/api/placar/segredo",
                "/api/bilhete", "/api/bilhete?arquivo=..%2Fsegredo.txt", "/api/bilhete/..%2Fsegredo.txt"]  # fmt: skip
    for c in caminhos:
        pedir(servidor, "GET", c)
    monkeypatch.undo()
    fontes = observa.Fontes(notas)
    assert abertos, "nenhuma leitura registrada: o teste não está vendo as aberturas"
    fora = [a for a in abertos if not fontes.permitido(a)]
    assert fora == []


def test_fontes_recusam_arquivo_fora_da_lista(notas):
    fontes = observa.Fontes(notas)
    with pytest.raises(PermissionError):
        fontes.ler(notas.parent / "segredo.txt")
    with pytest.raises(PermissionError):
        fontes.ler(notas / "placares" / ".." / ".." / "segredo.txt")
    assert fontes.ler(notas / "ponte.md") == "# ponte\n"


def test_porta_ocupada_e_erro_visivel_sem_trocar_de_porta(notas):
    ocupante = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        ocupante.bind((observa.HOST, 0))
        ocupante.listen(1)
        porta = ocupante.getsockname()[1]
        with pytest.raises(observa.ErroObserva) as e:
            observa.criar_servidor(observa.Observa(notas, b""), porta)
        texto = str(e.value)
        assert f"porta {porta}" in texto and "não tenta outra porta" in texto
        if sys.platform == "win32":
            assert f"pid {os.getpid()}" in texto  # o processo dono: este pytest
    finally:
        ocupante.close()


# ── Os pontos das 7 etapas e o histórico do O2 ───────────────────────────────

ID_FALSO3 = "20270310-090000-aaaaaa"
ID_FALSO4 = "20270310-120000-bbbbbb"


def _placar_falso(notas: Path, id_: str, etapa: str, lote: str, inicio: str, fim: str | None,
                  custo, estado: str = "terminado", acima=None) -> None:  # fmt: skip
    dados = {"execucao": {"id": id_, "etapa": etapa, "lote": lote, "inicio": inicio, "fim": fim,
                          "estado": estado},
             "lote": {"custo_usd_equivalente": custo, "acima_do_teto": acima},
             "itens": [], "testes": [], "fonte": {}}  # fmt: skip
    (notas / "placares" / f"{id_}.json").write_text(json.dumps(dados), encoding="utf-8")


def _etapas(notas: Path, id_: str) -> dict:
    return observa.Observa(notas, b"").etapas(id_)


def test_historico_com_os_placares_da_amostra_e_um_quarto_falso(notas):
    """Os dois placares da amostra: o do lote 2 tem 1 anterior ("—"). Com um terceiro e um quarto
    falsos, o quarto tem 3 anteriores e a mediana e o maior certos (duração = fim − início)."""
    h = _etapas(notas, ID_LOTE2)["historico"]
    assert (h["anteriores"], h["duracao_s"], h["custo_usd"]) == (1, None, None)
    assert _etapas(notas, ID_LOTE1)["historico"]["anteriores"] == 0
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", "2027-03-10T09:16:40-03:00", 9.0)  # fmt: skip
    _placar_falso(notas, ID_FALSO4, "Fase 23", "2", "2027-03-10T12:00:00-03:00", None, None, "rodando")
    h = _etapas(notas, ID_FALSO4)["historico"]
    assert h["anteriores"] == 3
    # durações: 15:15:09→15:33:14 = 1085 s; 17:45:44→18:04:11 = 1107 s; falso 3 = 1000 s
    assert h["duracao_s"] == {"mediana": 1085, "maior": 1107, "n": 3}
    assert h["custo_usd"] == {"mediana": 6.8476982, "maior": 9.0, "n": 3}
    # o terceiro tem 2 anteriores: mediana de dois valores é a média deles
    h3 = _etapas(notas, ID_FALSO3)["historico"]
    assert h3["duracao_s"] == {"mediana": 1096, "maior": 1107, "n": 2}


def test_historico_ignora_placar_sem_fim_ou_sem_custo(notas):
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", None, None, "erro")
    _placar_falso(notas, ID_FALSO4, "Fase 23", "2", "2027-03-10T12:00:00-03:00", None, None)
    h = _etapas(notas, ID_FALSO4)["historico"]
    assert h["anteriores"] == 3 and h["duracao_s"]["n"] == 2 and h["custo_usd"]["n"] == 2


def _cores(e: dict) -> list[str]:
    return [p["cor"] for p in e["etapas"]]


def test_pontos_pelo_ponte_md_e_pelo_estado(notas):
    shutil.copy(PONTE_AMOSTRA, notas / "ponte.md")
    e = _etapas(notas, ID_LOTE1)  # lote 1 da amostra: chat e volta; o item 3/7 foi DONE_WITH_CONCERNS
    assert [p["nome"] for p in e["etapas"]] == list(observa.ETAPAS)
    assert _cores(e) == ["ok", "ok", "ok", "ok", "warn", "none", "none"]
    assert "3/7 DONE_WITH_CONCERNS" in e["etapas"][4]["razao"]
    assert all(p["razao"] for p in e["etapas"])
    e = _etapas(notas, ID_LOTE2)  # lote 2 da amostra: só o bilhete do chat, sem a volta
    assert _cores(e) == ["ok", "ok", "ok", "ok", "none", "none", "none"]


def test_pontos_sem_bilhete_do_lote_ficam_cinza(notas):
    (notas / "ponte.md").unlink()
    assert _cores(_etapas(notas, ID_LOTE1))[:3] == ["none"] * 3
    _placar_falso(notas, ID_FALSO3, "Fase 28", "1", "2027-03-10T09:00:00-03:00", None, None, "rodando")
    shutil.copy(PONTE_AMOSTRA, notas / "ponte.md")
    assert _cores(_etapas(notas, ID_FALSO3)) == ["none", "none", "none", "run", "none", "none", "none"]


@pytest.mark.parametrize(
    ("estado", "acima", "cor"),
    [("terminado", False, "ok"), ("terminado", True, "warn"), ("rodando", None, "run"),
     ("esperando resposta", None, "warn"), ("erro", None, "err"), ("parado", None, "err"),
     (None, None, "none")],
)  # fmt: skip
def test_ponto_executar_pelo_estado_do_placar(notas, estado, acima, cor):
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", None, 1.0, estado, acima)
    assert _etapas(notas, ID_FALSO3)["etapas"][3]["cor"] == cor


VOLTA = """🟪 BILHETE · Claude do chat → Claude Code
Fase: 23 · Lote: 1

ITENS (um commit e push por item; mensagem "Fase 23 · Lote 1 · item k/2: <resumo>")

1. Um
2. Dois

FIM DO BILHETE

---

🟪 BILHETE · Claude Code → Claude do chat · 10/03/2027 09:00
Fase: 23 · Lote: 1 · completo

STATUS POR ITEM
| Item | Status | Arquivos | Commit |
|---|---|---|---|
| 1/2 | DONE | a | 1 |
| 2/2 | {status} | b | 2 |

NÃO VERIFICADO
- nada

FIM DO BILHETE
"""


@pytest.mark.parametrize(("status", "cor"), [("DONE", "ok"), ("DONE_WITH_CONCERNS", "warn"), ("BLOCKED", "warn")])  # fmt: skip
def test_ponto_bilhete_de_volta_ambar_se_algum_item_nao_e_done(notas, status, cor):
    (notas / "ponte.md").write_text(VOLTA.format(status=status), encoding="utf-8")
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", None, 1.0)
    e = _etapas(notas, ID_FALSO3)
    assert _cores(e)[:5] == ["ok", "ok", "ok", "ok", cor]


def test_ponto_bilhete_de_volta_ambar_com_item_sem_status(notas):
    texto = VOLTA.format(status="DONE").replace("| 2/2 | DONE | b | 2 |\n", "")
    (notas / "ponte.md").write_text(texto, encoding="utf-8")
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", None, 1.0)
    ponto = _etapas(notas, ID_FALSO3)["etapas"][4]
    assert ponto["cor"] == "warn" and "2" in ponto["razao"]


# ── A página (observa.html) ─────────────────────────────────────────────────


@pytest.fixture()
def bridge_yaml(tmp_path, notas):
    """bridge.yaml de um projeto temporário (pasta ".") ao lado do bridge-notes\\ da fixture notas."""
    arq = notas.parent / "bridge.yaml"
    arq.write_text(yaml.safe_dump({
        "projeto": {"nome": "proj <b>&", "pasta": "."},
        "mcp": {"servidor": "ponte-t", "prefixo_tools": "ponte_t_"},
        "execucao": {"porta_observa": 8799},
    }), encoding="utf-8")  # fmt: skip
    return arq


def test_pagina_com_o_nome_do_projeto_escapado_e_as_quatro_abas(bridge_yaml):
    ob, cfg = observa.montar(bridge_yaml)
    pagina = ob.pagina.decode("utf-8")
    assert observa.MARCA_PROJETO not in pagina and "proj &lt;b&gt;&amp;" in pagina
    # a Ao vivo é a primeira aba e a que abre em "/" (sem #); as outras começam escondidas
    assert '<nav><a href="#ao-vivo" data-aba="ao-vivo">Ao vivo</a>' in pagina
    assert '<section class="aba" id="aba-ao-vivo">' in pagina and '(location.hash||"#ao-vivo")' in pagina
    for aba, nome in (("ciclo", "Ciclo"), ("terminal", "Terminal"), ("trilha", "Trilha"), ("placar", "Métricas")):
        assert f'data-aba="{aba}">{nome}</a>' in pagina  # o endereço #placar segue; o nome na tela é Métricas (DN-9)
        assert f'<section class="aba" id="aba-{aba}" hidden>' in pagina
    assert 'class="proto"' not in pagina and "Rascunho." not in pagina  # sem a barra do rascunho
    assert "construída no lote 2" not in pagina  # as três abas prontas, sem o aviso de aba em construção
    assert observa.porta_do_bridge_yaml(cfg) == 8799


def test_pagina_le_os_dados_so_pelas_rotas_do_observa():
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    rotas = set(re.findall(r'api\("([^"]+)"', pagina))
    assert rotas == {"/api/placares", "/api/placar/", "/api/etapas/", "/api/ciclo", "/api/bilhete", "/api/trilha", "/api/ao-vivo", "/api/terminal?",
                     "/api/configuracoes", "/api/backlog", "/api/atualizacao", "/api/desempenho"}  # fmt: skip
    # todo GET passa pela função api(); os outros fetch são os seis POST: o pedido de parada do painel da aba Ao vivo,
    # a gravação da aba Configurações, o botão Liberar do Acesso pela rede, o Conferir instalação, os pedidos da aba
    # Update e os do cartão Este computador
    assert pagina.count("fetch(") == 7
    assert re.findall(r'fetch\("([^"]+)",\{method:"(\w+)"', pagina) == [("/api/desempenho", "POST"), ("/api/parar", "POST"), ("/api/configuracoes", "POST"),
                                                                    ("/api/firewall", "POST"), ("/api/doctor", "POST"), ("/api/atualizacao", "POST")]  # fmt: skip
    assert pagina.count('method:"') == 6


# ── Nada gravado, linha de comando, página sem endereço externo ──────────────


def _retrato(pasta: Path, fora: tuple[str, ...] = ()) -> dict[str, tuple[str, int]]:
    """{caminho relativo: (sha256, mtime_ns)} de todo arquivo da pasta (menos as subpastas `fora`)."""
    r = {}
    for arq in sorted(pasta.rglob("*")):
        rel = arq.relative_to(pasta).as_posix()
        if arq.is_file() and not rel.startswith(fora):
            r[rel] = (hashlib.sha256(arq.read_bytes()).hexdigest(), arq.stat().st_mtime_ns)
    return r


TODAS_AS_ROTAS = ["/", "/api/placares", f"/api/placar/{ID_LOTE1}", f"/api/placar/{ID_LOTE2}",
                  f"/api/etapas/{ID_LOTE1}", f"/api/etapas/{ID_LOTE2}", "/api/placar/..%2Fponte.md",
                  "/api/etapas/20990101-000000-nada", "/x"]  # fmt: skip


def test_nada_gravado_na_pasta_temporaria(servidor, notas):
    """sha256 e mtime de todos os arquivos da raiz temporária antes e depois de todas as rotas e
    métodos: nada muda, nada aparece."""
    shutil.copy(PONTE_AMOSTRA, notas / "ponte.md")
    raiz = notas.parent
    antes = _retrato(raiz)
    for c in TODAS_AS_ROTAS:
        for metodo in ("GET", "POST", "PUT", "DELETE"):
            pedir(servidor, metodo, c)
    assert _retrato(raiz) == antes


def test_nada_gravado_no_bridge_notes_do_modelo():
    """O observa do bridge.yaml de verdade (só lê): sha256 e mtime do bridge-notes\\ antes e depois.
    Fica de fora só execucoes\\, que o executor da ponte grava enquanto um lote roda."""
    ob, cfg = observa.montar(None)
    antes = _retrato(cfg.notas, ("execucoes/",))
    srv = observa.criar_servidor(ob, 0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    try:
        lista = json.loads(pedir(srv, "GET", "/api/placares")[2])
        for c in ["/", *[f"/api/{r}/{x['id']}" for x in lista for r in ("placar", "etapas")]]:
            assert pedir(srv, "GET", c)[0] == 200
            pedir(srv, "POST", c)
    finally:
        srv.shutdown()
        srv.server_close()
    assert _retrato(cfg.notas, ("execucoes/",)) == antes


def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind((observa.HOST, 0))
        return s.getsockname()[1]


def test_linha_de_comando_sobe_imprime_o_endereco_e_cai(bridge_yaml):
    porta = _porta_livre()
    proc = subprocess.Popen(
        [sys.executable, str(observa.PASTA / "observa.py"), "--bridge-yaml", str(bridge_yaml), "--porta", str(porta)],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
    )  # fmt: skip
    try:
        primeira = proc.stdout.readline()
        endereco = proc.stdout.readline()
        assert "grava só o bridge.yaml (custo, ajudantes e rede)" in primeira and f"http://127.0.0.1:{porta}/" in endereco
        c = http.client.HTTPConnection(observa.HOST, porta, timeout=10)
        c.request("GET", "/api/placares")
        assert c.getresponse().status == 200
        c.close()
    finally:
        proc.kill()
        proc.wait(timeout=10)
        proc.stdout.close()


def test_linha_de_comando_porta_ocupada_sai_1_com_o_motivo(bridge_yaml, capsys):
    with socket.socket() as ocupante:
        ocupante.bind((observa.HOST, 0))
        ocupante.listen(1)
        porta = ocupante.getsockname()[1]
        assert observa.main(["--bridge-yaml", str(bridge_yaml), "--porta", str(porta)]) == 1
    saida = capsys.readouterr().out
    assert saida.startswith("ERRO") and f"porta {porta}" in saida


def test_linha_de_comando_sem_porta_no_bridge_yaml_e_erro(bridge_yaml, capsys):
    bridge_yaml.write_text(bridge_yaml.read_text(encoding="utf-8").replace("8799", "null"), encoding="utf-8")
    assert observa.main(["--bridge-yaml", str(bridge_yaml)]) == 1
    assert "porta_observa" in capsys.readouterr().out


def test_pagina_sem_referencia_a_endereco_externo(servidor):
    """A página servida não carrega nada de fora (nada de CDN): nenhum endereço http(s) ou //host,
    src e href só internos (#aba ou data:), e o cabeçalho CSP só permite o próprio servidor."""
    status, cab, corpo = pedir(servidor, "GET", "/")
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    # url( do CSS; o toDataURL( do ícone da aba (canvas, data:) não é endereço
    assert not re.search(r"https?:|//[\w.-]+\.[a-z]{2,}|@import|(?<![\w.])url\(", pagina, flags=re.IGNORECASE)
    for alvo in re.findall(r"""(?:src|href)\s*=\s*["']([^"']*)""", pagina):
        assert alvo.startswith(("#", "data:")), alvo
    assert "default-src 'none'" in cab["Content-Security-Policy"]
    assert "connect-src 'self'" in cab["Content-Security-Policy"]


# ── As cores do dono na aba Placar ──────────────────────────────────────────

NODE = shutil.which("node")


def _funcao_js(nome: str) -> str:
    """A linha `const nome=...;` do script da página (função pura, sem DOM)."""
    m = re.search(rf"^const {nome}=.*;\r?$", observa.PAGINA.read_text(encoding="utf-8"), flags=re.M)
    assert m, f"a página não tem a função {nome}"
    return m.group(0).rstrip("\r")


def _rodar_js(codigo: str) -> str:
    # o código vai pela entrada padrão: pelo -e, a página inteira passa do limite da linha de comando do Windows
    r = subprocess.run([NODE], input=codigo, capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr
    return r.stdout


@pytest.mark.skipif(NODE is None, reason="node não encontrado")
@pytest.mark.parametrize(
    ("resumo", "classe"),
    [("291 passed, 1 skipped in 46.12s", "aprovado"), ("All checks passed!", "aprovado"),
     ("1 failed, 290 passed in 45.0s", "falha"), ("10 failed, 2 passed in 9.0s", "falha"),
     ("2 passed, 1 error in 3.1s", "falha"), ("1 error in 0.5s", "falha"), ("ERROR collecting tests/x.py", "falha"),
     ("12 passed, 0 failed", "aprovado"), ("Found 0 errors. 12 passed", "aprovado"), ("no errors · 3 passed", "aprovado"),
     ("0 errors", ""), ("no errors", ""), ("0 failed", ""),
     ("FAILED tests/x.py::t - assert 0", ""), ("sys 0m0.061s", ""), (None, "")],
)  # fmt: skip
def test_classe_do_resultado_de_teste(resumo, classe):
    """A regra do ao_vivo.py: "N failed" com N > 0, ou "error(s)" fora de "0 errors" e "no errors" → laranja;
    "passed" sem falha → verde terminal. "0 errors" e "0 failed" não são falha (antes, saíam em laranja)."""
    assert _rodar_js(_funcao_js("classeTeste") + f"\nprocess.stdout.write(classeTeste({json.dumps(resumo)}))") == classe  # fmt: skip


@pytest.mark.skipif(NODE is None, reason="node não encontrado")
@pytest.mark.parametrize(("resumo", "erro", "classe"), [("FAILED tests/x.py::t - assert 0", True, "falha"),
                                                         ("12 passed", True, "falha"), ("12 passed", False, "aprovado"),
                                                         ("0 errors", None, "")])  # fmt: skip
def test_classe_do_resultado_com_o_erro_do_comando(resumo, erro, classe):
    """O comando que deu erro (o campo erro do placar: timeout, queda ou saída com falha) é falha, como no
    ao_vivo.py, mesmo que o texto não diga."""
    js_ = _funcao_js("classeTeste") + f"\nprocess.stdout.write(classeTeste({json.dumps(resumo)},{json.dumps(erro)}))"
    assert _rodar_js(js_) == classe


def _variaveis(bloco: str) -> dict[str, str]:
    """{--nome: #rrggbb} das variáveis de cor do bloco (#rgb vira #rrggbb)."""
    cores = re.findall(r"(--[\w-]+):#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", bloco)
    return {k: "#" + (v if len(v) == 6 else "".join(c * 2 for c in v)) for k, v in cores}


def _contraste(a: str, b: str) -> float:
    def lum(c: str) -> float:
        canais = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        lin = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in canais]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    claro, escuro = sorted((lum(a), lum(b)), reverse=True)
    return (claro + 0.05) / (escuro + 0.05)


def test_cores_novas_sao_variaveis_com_um_valor_por_tema_e_legiveis():
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    claro = _variaveis(re.search(r"^:root\{([^}]*)\}", pagina, flags=re.M).group(1))
    escuro = _variaveis(re.search(r"prefers-color-scheme:dark\)\{:root\{([^}]*)\}", pagina).group(1))
    for var in ("--laranja", "--fosforo"):
        assert var in claro and var in escuro and claro[var] != escuro[var], var
        assert _contraste(claro[var], claro["--card"]) >= 4.5, (var, "claro")
        assert _contraste(escuro[var], escuro["--card"]) >= 4.5, (var, "escuro")
    for regra in (".amb{color:var(--warn)}", ".verde{color:var(--ok)}", ".falha{color:var(--laranja)}",
                  ".aprovado{color:var(--fosforo)}", ".fosforo{color:var(--fosforo)}"):  # fmt: skip
        assert regra in pagina, regra


def test_cores_do_dono_nos_lugares_pedidos():
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    for marca in ('id="o0lotes" class="amb"', 'id="itens" class="amb"', 'id="o6custo" class="verde"'):
        assert marca in pagina, marca
    # O4: Item, Commit e Resumo em verde fósforo nas linhas de item e na de total; +/− como estavam
    assert re.search(r'<tr><td class="fosforo">[^`]*?</td><td class="fosforo"><code>[^`]*?</td><td class="fosforo">', pagina)  # fmt: skip
    assert '<tr class="tot"><td colspan="3" class="fosforo">' in pagina
    assert '<td class="n mais">' in pagina and '<td class="n menos">' in pagina
    # resultado de testes: a última rodada e cada linha das rodadas do lote passam pela classeTeste
    assert '$("ultteste").className="big "+classeTeste(' in pagina
    assert '<span class="${classeTeste(x.resumo,x.erro)}">' in pagina  # com o erro do comando, como no ao_vivo.py


# ── A aba Ciclo e a rota /api/ciclo ─────────────────────────────────────────

ANDAMENTO_AMOSTRA = """# Andamento

## Bilhetes

| Etapa | Lote | Assunto | Situação |
|---|---|---|---|
| Fase 20 | 1 | um | ✅ 09/03 (colado) |
| Fase 20 | 2 | dois | ✅ 09/03 (colado) |
| Fase 21 | 1 | três | ✅ 09/03 02:44 (colado) |
| Fase 21 | 3 | quatro | ✅ 09/03 03:33 (pela ponte) |
| Fase 22 | 1 | cinco | ✅ 09/03 15:32 (pela ponte) |
"""


def _estado_json(notas: Path, id_: str, etapa: str, lote: str, estado: str, inicio: str,
                 fim: str | None = None, pid: int | None = 4242) -> None:  # fmt: skip
    """execucoes\\<id>\\estado.json como o executor da ponte grava (sem placar ainda)."""
    pasta = notas / "execucoes" / id_
    pasta.mkdir(parents=True, exist_ok=True)
    dados = {"id": id_, "estado": estado, "inicio": inicio, "etapa": etapa, "lote": lote, "pid": pid}
    if fim:
        dados["fim"] = fim
    (pasta / "estado.json").write_text(json.dumps(dados), encoding="utf-8")


def _ciclo(notas: Path, vivo: bool = True) -> dict:
    return observa.Observa(notas, b"", vivo=lambda pid: vivo).ciclo()


@pytest.fixture()
def notas_amostra(notas):
    """As notas com a amostra do ponte.md das checagens e um andamento.md com lotes colados."""
    shutil.copy(PONTE_AMOSTRA, notas / "ponte.md")
    (notas / "andamento.md").write_text(ANDAMENTO_AMOSTRA, encoding="utf-8")
    return notas


def test_ciclo_com_a_amostra_e_os_placares_da_amostra(notas_amostra):
    """Amostra: último bilhete do chat é o da Fase 22 · Lote 2, sem volta; o placar dele está
    terminado. Nenhuma regra do "agora" vale: sem marcador, com a razão."""
    c = _ciclo(notas_amostra)
    assert c["lote"] == {"etapa": "Fase 22", "lote": "2"}
    assert [f["nome"] for f in c["fases"]] == list(observa.ETAPAS)
    assert [f["cor"] for f in c["fases"]] == ["ok", "ok", "ok", "ok", "none", "none", "none"]
    assert c["agora"]["n"] is None and "sem bilhete de volta" in c["agora"]["razao"]
    assert [(p["n"], p["cor"], p["depois"]) for p in c["portoes"]] == [(1, "ok", 1), (2, "ok", 2), (3, "none", 5)]
    assert [f["o"]["codigo"] for f in c["fases"]] == [f"O{k}" for k in range(7)]
    assert [f["o"]["tipo"] for f in c["fases"]] == ["parcial", "medido", "medido", "medido", "medido", "—", "parcial"]
    assert c["fases"][1]["o"]["texto"] == "linha DET do bilhete do chat (v0.7)"  # a do bilhete da Fase 22 · Lote 2
    assert all(f["o"]["texto"] for f in c["fases"])
    lotes = {x["etapa"]: x for x in c["lotes_por_etapa"]}
    assert [x["etapa"] for x in c["lotes_por_etapa"]] == ["Fase 20", "Fase 21", "Fase 22"]
    # Fase 21: o lote 3 está no ponte.md, mas sem execução nas notas → não conta "pela ponte"
    assert lotes["Fase 20"] == {"etapa": "Fase 20", "lotes": 2, "pela_ponte": 0, "colados": 2, "com_placar": 0}
    assert lotes["Fase 21"] == {"etapa": "Fase 21", "lotes": 1, "pela_ponte": 0, "colados": 1, "com_placar": 0}
    assert lotes["Fase 22"] == {"etapa": "Fase 22", "lotes": 2, "pela_ponte": 2, "colados": 0, "com_placar": 2}
    status = [(s["etapa"], s["lote"], s["DONE"], s["DONE_WITH_CONCERNS"], s["NEEDS_CONTEXT"], s["BLOCKED"])
              for s in c["status_por_lote"]]  # fmt: skip
    assert status == [("Fase 21", "3", 5, 0, 0, 0), ("Fase 22", "1", 6, 1, 0, 0)]


def test_ciclo_agora_bilhete_do_chat_sem_execucao_e_desenhar(notas_amostra):
    (notas_amostra / "placares" / f"{ID_LOTE2}.json").unlink()
    c = _ciclo(notas_amostra)
    assert c["agora"]["n"] == 2 and "sem execução" in c["agora"]["razao"]
    assert c["fases"][3]["cor"] == "none"


def test_ciclo_agora_execucao_rodando_e_executar(notas_amostra):
    _estado_json(notas_amostra, "20270310-100000-cccccc", "Fase 22", "2", "rodando", "2027-03-10T10:00:00-03:00")
    c = _ciclo(notas_amostra, vivo=True)
    assert c["agora"]["n"] == 3 and c["fases"][3]["cor"] == "run"
    assert "estado.json" in c["fases"][3]["razao"]


def test_ciclo_execucao_rodando_com_processo_morto_e_parou(notas_amostra):
    _estado_json(notas_amostra, "20270310-100000-cccccc", "Fase 22", "2", "rodando", "2027-03-10T10:00:00-03:00")
    c = _ciclo(notas_amostra, vivo=False)
    assert c["agora"]["n"] is None and "PAROU" in c["agora"]["razao"]
    assert c["fases"][3]["cor"] == "err" and "PAROU" in c["fases"][3]["razao"]


def test_ciclo_com_o_vivo_de_verdade_e_o_pid_reaproveitado_e_parou(notas_amostra):
    """O vivo padrão do observa (ponte.processo_vivo) com o pid e a hora de início do estado.json: o pid vivo de
    outro programa (a hora de início não bate) não é a execução; a execução antiga, sem a hora, segue pelo pid."""
    import os

    import psutil

    _estado_json(notas_amostra, "20270310-100000-cccccc", "Fase 22", "2", "rodando", "2027-03-10T10:00:00-03:00",
                 pid=os.getpid())  # fmt: skip
    assert observa.Observa(notas_amostra, b"").ciclo()["fases"][3]["cor"] == "run"  # antiga: só o pid
    arq = notas_amostra / "execucoes" / "20270310-100000-cccccc" / "estado.json"
    dados = json.loads(arq.read_text(encoding="utf-8"))
    arq.write_text(json.dumps({**dados, "pid_inicio": psutil.Process().create_time() - 100}), encoding="utf-8")
    c = observa.Observa(notas_amostra, b"").ciclo()
    assert c["fases"][3]["cor"] == "err" and "PAROU" in c["fases"][3]["razao"]


def test_ciclo_agora_esperando_resposta_e_bilhete_de_volta(notas_amostra):
    _estado_json(notas_amostra, "20270310-100000-cccccc", "Fase 22", "2", "esperando resposta",
                 "2027-03-10T10:00:00-03:00", "2027-03-10T10:20:00-03:00")  # fmt: skip
    assert _ciclo(notas_amostra)["agora"]["n"] == 4
    assert "bilhete parcial" in _ciclo(notas_amostra)["agora"]["razao"]


def test_ciclo_agora_execucao_que_voltou_vazia_nao_e_bilhete_parcial(notas_amostra):
    id_ = "20270310-100000-cccccc"
    _estado_json(notas_amostra, id_, "Fase 22", "2", "esperando resposta",
                 "2027-03-10T10:00:00-03:00", "2027-03-10T10:00:10-03:00")  # fmt: skip
    arq = notas_amostra / "execucoes" / id_ / "estado.json"
    arq.write_text(json.dumps({**json.loads(arq.read_text(encoding="utf-8")), "vazia": True, "turnos": 0, "custo_usd": 0}), encoding="utf-8")
    agora = _ciclo(notas_amostra)["agora"]
    assert agora["n"] == 4 and "bilhete parcial" not in agora["razao"]
    assert agora["razao"] == f"a execução {id_} de Fase 22 · Sprint 2 voltou vazia: nada foi feito (zero turnos, sem bilhete novo)"


def test_ciclo_agora_volta_sem_bilhete_mais_novo_e_revisar(notas):
    (notas / "ponte.md").write_text(VOLTA.format(status="DONE"), encoding="utf-8")
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", "2027-03-10T09:20:00-03:00", 1.0)
    c = _ciclo(notas)
    assert c["lote"] == {"etapa": "Fase 23", "lote": "1"} and c["agora"]["n"] == 5
    assert [f["cor"] for f in c["fases"]][:5] == ["ok"] * 5
    assert c["status_por_lote"][-1]["DONE"] == 2


# ── O aprovado com fonte: o card do bilhete na coluna de kanban.etapas.entregue ─────────────────────


def _card(quadro: Path, id_: str, coluna: str, titulo: str = "Um card", nome: str | None = None) -> None:
    """Um card do Backlog.md em LF (como o Backlog.md grava), só na pasta temporária do teste."""
    (quadro / "tasks").mkdir(parents=True, exist_ok=True)
    nome = nome or f"{id_.lower()} - {titulo.replace(' ', '-')}.md"
    (quadro / "tasks" / nome).write_bytes(
        f"---\nid: {id_}\ntitle: {titulo}\nstatus: {coluna}\n---\n\n## Description\n\nx\n".encode("utf-8"))


def _volta_com_card(cards: str | None) -> str:
    """O VOLTA (Fase 23 · Lote 1, itens DONE) com a linha Card no bilhete do chat (None: sem a linha)."""
    texto = VOLTA.format(status="DONE")
    return texto if cards is None else texto.replace("Fase: 23 · Lote: 1\n\nITENS", f"Fase: 23 · Lote: 1\nCard: {cards}\n\nITENS", 1)


def _ciclo_com_quadro(notas: Path, cards: str | None, colunas: dict[str, str], entregue: str | None = "Entregue",
                      vivo: bool = True) -> dict:  # fmt: skip
    quadro = notas / "backlog"
    for id_, coluna in colunas.items():
        _card(quadro, id_, coluna)
    (notas / "ponte.md").write_text(_volta_com_card(cards), encoding="utf-8")
    if not (notas / "placares" / f"{ID_FALSO3}.json").exists():
        _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", "2027-03-10T09:20:00-03:00", 1.0)
    etapas = {**observa.configuracao.COLUNAS_DO_METODO, "entregue": entregue}
    return observa.Observa(notas, b"", vivo=lambda pid: vivo, quadro_pasta=quadro, kanban_etapas=etapas).ciclo()


def test_aprovado_card_em_entregue_da_portao_3_verde_e_agora_6(notas):
    """Antes: com o bilhete de volta e o card já em Entregue, o "agora" ficava na 5 e o Portão 3 âmbar."""
    c = _ciclo_com_quadro(notas, "TASK-7", {"TASK-7": "Entregue"})
    assert c["agora"]["n"] == 6 and "TASK-7" in c["agora"]["razao"] and '"Entregue"' in c["agora"]["razao"]
    assert c["portoes"][2]["cor"] == "ok" and "TASK-7" in c["portoes"][2]["razao"]
    assert c["fases"][5]["cor"] == "ok" and c["fases"][5]["onde"] and c["fases"][5]["o"]["codigo"] == "O5"
    assert c["fases"][5]["o"]["tipo"] == "—"  # sem o arquivo da revisão, o O5 fica sem fonte
    assert c["fases"][6]["cor"] == "none"


def test_aprovado_card_em_teste_fica_na_5_com_o_motivo(notas):
    c = _ciclo_com_quadro(notas, "TASK-7", {"TASK-7": "Em teste"})
    assert c["agora"]["n"] == 5 and c["portoes"][2]["cor"] == "none" and c["fases"][5]["cor"] == "none"
    assert 'o item TASK-7 está em "Em teste", não em "Entregue"' in c["portoes"][2]["razao"]


def test_aprovado_dois_cards_um_so_em_entregue(notas):
    c = _ciclo_com_quadro(notas, "TASK-7, TASK-9", {"TASK-7": "Entregue", "TASK-9": "Em teste"})
    assert c["agora"]["n"] == 5 and c["portoes"][2]["cor"] == "none"
    assert "TASK-9" in c["portoes"][2]["razao"] and "TASK-7 está" not in c["portoes"][2]["razao"]


def test_aprovado_dois_cards_em_entregue(notas):
    c = _ciclo_com_quadro(notas, "TASK-7, TASK-9", {"TASK-7": "Entregue", "TASK-9": "Entregue"})
    assert c["agora"]["n"] == 6 and "TASK-7, TASK-9" in c["portoes"][2]["razao"]


def test_aprovado_card_nao_achado(notas):
    c = _ciclo_com_quadro(notas, "TASK-7", {"TASK-70": "Entregue"})  # task-70 não é task-7
    assert c["agora"]["n"] == 5 and "o item TASK-7 não foi achado no quadro" in c["portoes"][2]["razao"]


def test_aprovado_o_id_vale_pelo_campo_e_nao_pelo_nome_do_arquivo(notas):
    _card(notas / "backlog", "TASK-8", "Entregue", nome="task-7 - Outro.md")
    c = _ciclo_com_quadro(notas, "TASK-7", {})
    assert c["agora"]["n"] == 5 and "não foi achado" in c["portoes"][2]["razao"]


def test_aprovado_card_ilegivel(notas):
    (notas / "backlog" / "tasks").mkdir(parents=True)
    (notas / "backlog" / "tasks" / "task-7 - Ruim.md").write_text("sem cabeçalho\n", encoding="utf-8")
    c = _ciclo_com_quadro(notas, "TASK-7", {})
    assert c["agora"]["n"] == 5 and "TASK-7 está ilegível" in c["portoes"][2]["razao"]


def test_aprovado_colunas_com_outros_nomes(notas):
    """O nome vem de kanban.etapas.entregue: "Concluído" vale; "Entregue" num quadro que chama a etapa de
    "Concluído" não vale."""
    assert _ciclo_com_quadro(notas, "TASK-7", {"TASK-7": "Concluído"}, entregue="Concluído")["agora"]["n"] == 6
    c = _ciclo_com_quadro(notas, "TASK-7", {"TASK-7": "Entregue"}, entregue="Concluído")
    assert c["agora"]["n"] == 5 and 'não em "Concluído"' in c["portoes"][2]["razao"]


def test_aprovado_entregue_null(notas):
    c = _ciclo_com_quadro(notas, "TASK-7", {"TASK-7": "Entregue"}, entregue=None)
    assert c["agora"]["n"] == 5 and "kanban.etapas.entregue é null" in c["portoes"][2]["razao"]


def test_aprovado_bilhete_sem_card(notas):
    c = _ciclo_com_quadro(notas, None, {"TASK-7": "Entregue"})
    assert c["agora"]["n"] == 5 and "não tem a linha Card" in c["portoes"][2]["razao"]


def test_aprovado_sem_o_quadro_fica_como_antes(notas):
    (notas / "ponte.md").write_text(_volta_com_card("TASK-7"), encoding="utf-8")
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", "2027-03-10T09:20:00-03:00", 1.0)
    c = _ciclo(notas)
    assert c["agora"]["n"] == 5 and "kanban.pasta" in c["portoes"][2]["razao"]


def test_aprovado_lote_rodando_com_o_card_ja_em_entregue(notas):
    """Uma continuação do lote rodando: o "agora" é a 3, e o Portão 3 fica cinza, dizendo que falta o fim."""
    _estado_json(notas, "20270310-100000-cccccc", "Fase 23", "1", "rodando", "2027-03-10T10:00:00-03:00")
    c = _ciclo_com_quadro(notas, "TASK-7", {"TASK-7": "Entregue"}, vivo=True)
    assert c["agora"]["n"] == 3 and c["portoes"][2]["cor"] == "none" and c["fases"][5]["cor"] == "none"
    assert "TASK-7" in c["portoes"][2]["razao"] and "nada rodando" in c["portoes"][2]["razao"]


def test_aprovado_bilhete_novo_do_chat_depois_volta_para_a_etapa_2(notas):
    c = _ciclo_com_quadro(notas, "TASK-7", {"TASK-7": "Entregue"})
    assert c["agora"]["n"] == 6
    novo = "\n---\n\n🟪 BILHETE · Claude do chat → Claude Code\nFase: 23 · Lote: 2\nCard: TASK-9\n\nITENS\n\n1. Um\n\nFIM DO BILHETE\n"
    (notas / "ponte.md").write_text(_volta_com_card("TASK-7") + novo, encoding="utf-8")
    c = observa.Observa(notas, b"", quadro_pasta=notas / "backlog").ciclo()
    assert c["lote"] == {"etapa": "Fase 23", "lote": "2"} and c["agora"]["n"] == 2
    assert c["portoes"][2]["cor"] == "none" and "TASK-9 não foi achado" in c["portoes"][2]["razao"]



# ── O resultado da revisão do chat: bridge-notes\\revisoes\\<id da execução>.json ─────────────────────


def _rev(notas: Path, id_: str, texto: str | None = None, **campos) -> Path:
    """revisoes\\<id>.json no formato do arquivo real do lote 19 (com os campos trocados), ou o texto cru."""
    (notas / "revisoes").mkdir(exist_ok=True)
    dados = {"etapa": "Fase 23", "lote": "1", "hora": "2027-03-10T09:40:00-03:00", "correcoes_obrigatorias": 0,
             "sugestoes": 2, "nota": "Revisado sem correção."}  # fmt: skip
    for k, v in campos.items():
        if v is _SEM:
            dados.pop(k)
        else:
            dados[k] = v
    arq = notas / "revisoes" / f"{id_}.json"
    arq.write_text(texto if texto is not None else json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    return arq


_SEM = object()  # campo tirado do arquivo


def _ciclo_rev(notas: Path) -> dict:
    """O lote Fase 23 · 1 com o bilhete de volta (itens DONE) e o placar terminado de ID_FALSO3."""
    (notas / "ponte.md").write_text(VOLTA.format(status="DONE"), encoding="utf-8")
    if not (notas / "placares" / f"{ID_FALSO3}.json").exists():
        _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", "2027-03-10T09:20:00-03:00", 1.0)
    return _ciclo(notas)


def test_fontes_leem_a_pasta_revisoes_so_json_com_id_valido(notas):
    """Antes: o observa recusava a pasta revisoes (PermissionError)."""
    arq = _rev(notas, ID_FALSO3)
    fontes = observa.Fontes(notas)
    assert fontes.permitido(arq) and json.loads(fontes.ler(arq))["lote"] == "1"
    (notas / "revisoes" / "sub").mkdir()
    for fora in ("x.txt", "sub/x.json", "../segredo.json", "-ruim.json", "a b.json"):
        assert not fontes.permitido(notas / "revisoes" / fora), fora
    assert fontes.revisao("../placares/x") == "id de execução inválido: '../placares/x'"


def test_revisao_gravada_vale_com_os_numeros_a_hora_e_a_nota(notas):
    _rev(notas, ID_FALSO3)
    r = _ciclo_rev(notas)["revisao"]
    assert r["estado"] == "gravada" and r["valida"] is True and r["motivo"] is None and r["id"] == ID_FALSO3
    assert (r["correcoes_obrigatorias"], r["sugestoes"], r["hora"], r["nota"]) == (0, 2, "2027-03-10T09:40:00-03:00", "Revisado sem correção.")


def test_revisao_a_nota_e_opcional(notas):
    _rev(notas, ID_FALSO3, nota=_SEM)
    r = _ciclo_rev(notas)["revisao"]
    assert r["valida"] is True and r["nota"] is None


def test_revisao_ausente_ainda_nao_gravada(notas):
    r = _ciclo_rev(notas)["revisao"]
    assert r["estado"] == "ausente" and r["valida"] is False and "revisão ainda não gravada" in r["motivo"]


def test_revisao_so_da_primeira_execucao_do_lote_nao_vale(notas):
    """Lote em duas execuções (uma continuação): vale só a revisão da mais recente."""
    _rev(notas, ID_FALSO3)
    _placar_falso(notas, ID_FALSO4, "Fase 23", "1", "2027-03-10T12:00:00-03:00", "2027-03-10T12:20:00-03:00", 2.0)
    r = _ciclo_rev(notas)["revisao"]
    assert r["id"] == ID_FALSO4 and r["estado"] == "ausente" and r["valida"] is False
    assert f"a de {ID_FALSO3} é de uma execução anterior da Sprint e não vale" in r["motivo"]
    _rev(notas, ID_FALSO4)
    assert _ciclo(notas)["revisao"]["valida"] is True


@pytest.mark.parametrize(("texto", "campos", "motivo"), [
    ('{"etapa": "Fase 23", "lote": "1", "hora": "2027-03-10T09:40', {}, "ilegível: JSONDecodeError"),  # pela metade
    ("", {}, "ilegível: JSONDecodeError"),
    ("[1, 2]", {}, "não é um objeto JSON"),
    (None, {"correcoes_obrigatorias": True}, "correcoes_obrigatorias não é um número inteiro (true)"),
    (None, {"sugestoes": False}, "sugestoes não é um número inteiro (false)"),
    (None, {"correcoes_obrigatorias": -1}, "correcoes_obrigatorias negativo"),
    (None, {"sugestoes": 1.5}, "sugestoes não é um número inteiro (1.5)"),
    (None, {"correcoes_obrigatorias": "0"}, 'correcoes_obrigatorias não é um número inteiro ("0")'),
    (None, {"correcoes_obrigatorias": None}, "correcoes_obrigatorias não é um número inteiro (null)"),
    (None, {"correcoes_obrigatorias": _SEM}, "falta o campo correcoes_obrigatorias"),
    (None, {"hora": _SEM, "sugestoes": _SEM}, "faltam os campos hora, sugestoes"),
    (None, {"etapa": "Fase 22"}, "a revisão é de Fase 22 · Sprint 1, não de Fase 23 · Sprint 1: não vale"),
    (None, {"lote": "2"}, "não de Fase 23 · Sprint 1: não vale"),
    (None, {"hora": "ontem"}, "hora ilegível"),
    (None, {"hora": "2027-03-10T09:40:00"}, "hora ilegível"),  # sem fuso
    (None, {"nota": 7}, "nota não é texto"),
])  # fmt: skip
def test_revisao_com_defeito_nunca_conta_como_revisado(notas, texto, campos, motivo):
    _rev(notas, ID_FALSO3, texto, **campos)
    r = _ciclo_rev(notas)["revisao"]
    assert r["estado"] == "com defeito" and r["valida"] is False, r
    assert r["correcoes_obrigatorias"] is None and r["sugestoes"] is None
    assert "não conta como revisado" in r["motivo"] and motivo in r["motivo"], r["motivo"]


def test_revisao_le_so_o_arquivo_do_id_e_so_quando_muda(notas, monkeypatch):
    """A aba pede a cada 2 s: só o arquivo da execução é aberto (nunca a pasta inteira), e de novo só quando a
    data ou o tamanho mudam."""
    for k in range(30):
        _rev(notas, f"20270101-0000{k:02d}-aaaaaa")
    _rev(notas, ID_FALSO3)
    (notas / "ponte.md").write_text(VOLTA.format(status="DONE"), encoding="utf-8")
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", "2027-03-10T09:20:00-03:00", 1.0)
    obs = observa.Observa(notas, b"", vivo=lambda pid: True)
    abertos, listados = [], []
    ler, iterdir, glob = observa.Fontes.ler, pathlib.Path.iterdir, pathlib.Path.glob
    monkeypatch.setattr(observa.Fontes, "ler", lambda self, arq: abertos.append(Path(arq).parent.name + "/" + Path(arq).name) or ler(self, arq))
    monkeypatch.setattr(pathlib.Path, "iterdir", lambda self: listados.append(self.name) or iterdir(self))
    monkeypatch.setattr(pathlib.Path, "glob", lambda self, *a, **k: listados.append(self.name) or glob(self, *a, **k))
    assert obs.ciclo()["revisao"]["valida"] is True
    assert [a for a in abertos if a.startswith("revisoes/") and a != f"revisoes/{ID_FALSO3}.json"] == []
    assert abertos.count(f"revisoes/{ID_FALSO3}.json") == 1 and "revisoes" not in listados
    abertos.clear()
    obs.ciclo()
    assert f"revisoes/{ID_FALSO3}.json" not in abertos  # nada mudou: não abre de novo
    _rev(notas, ID_FALSO3, correcoes_obrigatorias=12)
    assert obs.ciclo()["revisao"]["correcoes_obrigatorias"] == 12 and abertos.count(f"revisoes/{ID_FALSO3}.json") == 1


@pytest.mark.parametrize(("campos", "momento", "portao", "ponto5"), [
    (None, "em revisão", "none", "none"),
    ({}, "revisado", "warn", "warn"),
    ({"correcoes_obrigatorias": 1}, "correção", "none", "err"),
    ({"correcoes_obrigatorias": True}, "em revisão", "none", "none"),  # com defeito: nunca parece revisão boa
])  # fmt: skip
def test_ciclo_os_tres_momentos_da_etapa_5(notas, campos, momento, portao, ponto5):
    """Antes: Portão 3 sempre âmbar na etapa 5, e o ponto 5 sem fonte."""
    if campos is not None:
        _rev(notas, ID_FALSO3, **campos)
    c = _ciclo_rev(notas)
    assert c["agora"]["n"] == 5 and c["revisao"]["momento"] == momento
    assert c["portoes"][2]["cor"] == portao and c["fases"][5]["cor"] == ponto5
    assert momento in c["agora"]["razao"] or (momento == "correção" and "correção obrigatória" in c["agora"]["razao"])


# ── A aba Placar: O1 (a versão do plano na linha DET do bilhete do chat) e O5 (o resultado da revisão) ─────


VOLTA_DET = VOLTA.format(status="DONE").replace("Fase: 23 · Lote: 1\n\nITENS", "Fase: 23 · Lote: 1\nDET: docs\\plano\\det.md v1.12 (§3: RQ-1).\n\nITENS", 1)


@pytest.mark.parametrize(("ponte", "versao", "motivo"), [
    (VOLTA_DET, "v1.12", None),
    (VOLTA.format(status="DONE"), None, "não tem a linha DET"),
    (VOLTA_DET.replace(" v1.12 ", " "), None, "não traz a versão"),
    (VOLTA_DET.replace("v1.12", "vx.12"), None, "não traz a versão"),
])  # fmt: skip
def test_o1_a_versao_da_linha_det_do_bilhete_do_chat(notas, ponte, versao, motivo):
    """Antes: o O1 era sempre "—" (sem fonte numa cópia)."""
    (notas / "ponte.md").write_text(ponte, encoding="utf-8")
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", "2027-03-10T09:20:00-03:00", 1.0)
    e, c = _etapas(notas, ID_FALSO3), _ciclo(notas)
    assert e["det"]["versao"] == versao and c["det"]["versao"] == versao
    if versao:
        assert e["det"]["linha"] == 3 and c["fases"][1]["o"] == {"codigo": "O1", "tipo": "medido", "texto": f"linha DET do bilhete do chat ({versao})"}
    else:
        assert motivo in e["det"]["motivo"] and c["fases"][1]["o"]["tipo"] == "—" and motivo in c["fases"][1]["o"]["texto"]


def test_o1_sem_o_bilhete_do_lote_no_ponte_md(notas):
    """O placar de um lote cujo bilhete do chat não está no ponte.md: "—" com o motivo."""
    e = _etapas(notas, ID_LOTE2)
    assert e["det"]["versao"] is None and "sem o bilhete do chat da Sprint" in e["det"]["motivo"]


@pytest.mark.parametrize(("campos", "cor", "resultado"), [
    ({}, "ok", "sem correção obrigatória · 2 sugestões · às 09:40"),
    ({"correcoes_obrigatorias": 1, "sugestoes": 1}, "warn", "1 correção obrigatória · 1 sugestão · às 09:40"),
    ({"correcoes_obrigatorias": 2, "sugestoes": 0}, "warn", "2 correções obrigatórias · 0 sugestões · às 09:40"),
])  # fmt: skip
def test_o5_o_resultado_da_revisao_na_aba_placar_e_na_linha_o5(notas, campos, cor, resultado):
    """Antes: o O5 era sempre "—" e o ponto 5 cinza (sem fonte gravada)."""
    _rev(notas, ID_FALSO3, **campos)
    (notas / "ponte.md").write_text(VOLTA_DET, encoding="utf-8")
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", "2027-03-10T09:20:00-03:00", 1.0)
    e = _etapas(notas, ID_FALSO3)
    assert e["revisao"]["valida"] is True and e["revisao"]["resultado"] == resultado
    assert e["etapas"][5]["cor"] == cor and resultado in e["etapas"][5]["razao"]
    o5 = _ciclo(notas)["fases"][5]["o"]
    assert o5["tipo"] == "medido" and resultado in o5["texto"]


def test_o5_na_aba_placar_vale_a_execucao_mais_recente_do_lote(notas):
    """O placar da primeira execução de um lote com continuação: vale a revisão da mais recente, como nas abas
    Ciclo e Ao vivo; a revisão só da primeira não conta."""
    _rev(notas, ID_FALSO3)
    (notas / "ponte.md").write_text(VOLTA_DET, encoding="utf-8")
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", "2027-03-10T09:20:00-03:00", 1.0)
    _placar_falso(notas, ID_FALSO4, "Fase 23", "1", "2027-03-10T12:00:00-03:00", "2027-03-10T12:20:00-03:00", 2.0)
    e = _etapas(notas, ID_FALSO3)
    assert e["revisao"]["id"] == ID_FALSO4 and e["revisao"]["valida"] is False
    assert "execução anterior da Sprint e não vale" in e["revisao"]["motivo"] and e["etapas"][5]["cor"] == "none"


@pytest.mark.parametrize("campos", [{"correcoes_obrigatorias": True}, {"sugestoes": -2}, {"lote": "9"}])
def test_o5_com_defeito_fica_sem_resultado_com_o_motivo(notas, campos):
    _rev(notas, ID_FALSO3, **campos)
    (notas / "ponte.md").write_text(VOLTA_DET, encoding="utf-8")
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", "2027-03-10T09:20:00-03:00", 1.0)
    e = _etapas(notas, ID_FALSO3)
    assert e["revisao"]["valida"] is False and "resultado" not in e["revisao"]
    assert "não conta como revisado" in e["revisao"]["motivo"] and e["etapas"][5]["cor"] == "none"
    assert _ciclo(notas)["fases"][5]["o"]["tipo"] == "—"


def test_ciclo_o_momento_so_vale_na_etapa_5(notas):
    _rev(notas, ID_FALSO3)
    _estado_json(notas, ID_FALSO3, "Fase 23", "1", "rodando", "2027-03-10T09:00:00-03:00")
    c = _ciclo_rev(notas)
    assert c["agora"]["n"] == 3 and c["revisao"]["momento"] is None and c["portoes"][2]["cor"] == "none"


def _par(lote: int, volta: str | None) -> str:
    """Um bilhete do chat da Fase 22 e, se houver, o bilhete de volta do mesmo lote com o corpo `volta`."""
    ida = (f"🟪 BILHETE · Claude do chat → Claude Code\nFase: 22 · Lote: {lote}\n\nITENS\n\n1. Um\n2. Dois\n\n"
           "FIM DO BILHETE\n\n---\n\n")  # fmt: skip
    if volta is None:
        return ida
    return ida + f"🟪 BILHETE · Claude Code → Claude do chat\nFase: 22 · Lote: {lote}\n\n{volta}\n\nFIM DO BILHETE\n\n---\n\n"


TABELA_STATUS = "STATUS POR ITEM\n| Item | Status | Arquivo | Commit |\n|---|---|---|---|\n| 1/2 | DONE | a | 1 |\n| 2/2 | BLOCKED | b | 2 |"
PONTE_STATUS = (_par(1, TABELA_STATUS)
                + _par(2, "STATUS: 2 DONE (itens 1 e 2).\n\nTotal: 2 DONE.")  # sem a seção: nada se deduz deste texto
                + _par(3, "STATUS POR ITEM\nos dois itens ficaram prontos.")  # a seção sem linha | k/M | status |
                + _par(4, None))  # sem bilhete de volta: fica fora  # fmt: skip


def test_status_por_lote_tem_todo_lote_com_bilhete_de_volta_na_ordem(notas):
    """Todo lote com bilhete de volta aparece, na ordem do ponte.md; sem STATUS POR ITEM, None nas quatro
    contagens e o motivo (nunca o número tirado de outro texto); lote sem bilhete de volta fica fora."""
    (notas / "ponte.md").write_text(PONTE_STATUS, encoding="utf-8")
    c = _ciclo(notas)
    linhas = c["status_por_lote"]
    assert [x["lote"] for x in linhas] == ["1", "2", "3"]
    assert (linhas[0]["DONE"], linhas[0]["BLOCKED"], linhas[0]["DONE_WITH_CONCERNS"], linhas[0]["NEEDS_CONTEXT"]) == (1, 1, 0, 0)
    assert "motivo" not in linhas[0]
    for x, sem in ((linhas[1], "sem a seção STATUS POR ITEM"), (linhas[2], "sem nenhuma linha | k/M | status |")):
        assert all(x[s] is None for s in observa.STATUS) and x["outros"] is None
        assert x["motivo"].startswith(f"bilhete de volta na linha {x['linha']} do ponte.md") and sem in x["motivo"]


# o navegador dos testes de página, sem janela e com um perfil temporário próprio (--user-data-dir): o Brave, o
# Chrome ou o Edge, o primeiro que houver (quem baixa o método pode ter só um deles)
_PASTAS = [os.environ.get(v) or d for v, d in (("ProgramFiles", r"C:\Program Files"), ("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                                               ("LOCALAPPDATA", ""))]  # fmt: skip
NAVEGADOR_TABELAS = next((p for exe in (r"BraveSoftware\Brave-Browser\Application\brave.exe", r"Google\Chrome\Application\chrome.exe",
                              r"Microsoft\Edge\Application\msedge.exe")
                  for p in (Path(pasta, exe) for pasta in _PASTAS if pasta) if p.is_file()), None)  # fmt: skip
if NAVEGADOR_TABELAS is not None and shutil.which("node"):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_configuracoes_pagina import _avaliar, cdp, esperar, js, pagina  # noqa: E402, F401 (a página servida de verdade)

MEDIR_TABELAS = """(()=>{const r={};for(const nome of ["ciclo","trilha","placar"]){const s=document.getElementById("aba-"+nome),
  cols=[];for(const tb of s.querySelectorAll("table")){const ths=[...tb.querySelectorAll("thead th")];
  ths.forEach((th,i)=>{const tds=[...tb.querySelectorAll("tbody tr")].map(tr=>na_coluna(tr,i)).filter(Boolean);
    cols.push({th:th.textContent,n:th.classList.contains("n"),a:getComputedStyle(th).textAlign,
      tds:[...new Set(tds.map(td=>getComputedStyle(td).textAlign))],nlin:tds.length,
      tot:tds.filter(td=>td.parentElement.classList.contains("tot")).length})})}
  r[nome]=cols}return r;
  function na_coluna(tr,i){let c=0;for(const td of tr.children){if(c===i&&td.colSpan===1)return td;c+=td.colSpan;if(c>i)return null}return null}})()"""


@pytest.mark.skipif(NAVEGADOR_TABELAS is None or shutil.which("node") is None, reason="sem Brave, Chrome nem Edge, ou sem Node, nesta máquina")
@pytest.mark.parametrize("tema", ["light", "dark"])
def test_titulo_e_valor_no_centro_nas_colunas_de_numero(pagina, tema):
    """Pelo estilo calculado no navegador, nas abas Ciclo, Trilha e Placar: o título de cada coluna de número
    tem o alinhamento do valor (centro), também nas linhas de total; as colunas de texto não mudam (esquerda).
    Antes, o título ficava à esquerda e o valor à direita."""
    p = pagina
    (p["notas"] / "ponte.md").write_text(PONTE_STATUS, encoding="utf-8")
    for nome, pronto in (("ciclo", '#tab-status tr:nth-child(3) td.n'), ("trilha", "#tab-intervalos td.n"), ("placar", "#tab tr.tot td.n")):
        js(p, f'location.hash="#{nome}";true')
        esperar(p, f'document.querySelector("{pronto}")', 15000)
    r = cdp(p, [["Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": tema}]}],
                _avaliar(MEDIR_TABELAS)])[-1]["result"]["value"]  # fmt: skip
    for aba in ("ciclo", "trilha", "placar"):
        numeros = [c for c in r[aba] if c["n"]]
        textos = [c for c in r[aba] if not c["n"]]
        assert numeros and textos, r[aba]
        for c in numeros:
            assert c["a"] == "center" and c["tds"] in (["center"], []), (aba, c)
        assert any(c["nlin"] for c in numeros), (aba, r[aba])
        if aba == "placar":
            assert all(c["tot"] == 1 for c in numeros), r[aba]  # a linha de total acompanha
        for c in textos:
            assert c["a"] in ("left", "start") and set(c["tds"]) <= {"left", "start"}, (aba, c)
    # a tabela de status: os lotes sem STATUS POR ITEM com "—" e o motivo no título
    linhas = js(p, '[...document.querySelectorAll("#tab-status tr")].map(tr=>[tr.children[0].textContent,tr.children[1].textContent,tr.title])')
    assert [x[0] for x in linhas] == ["Fase 22 · Sprint 1", "Fase 22 · Sprint 2", "Fase 22 · Sprint 3"], linhas
    assert linhas[0][1] == "1" and linhas[1][1] == "—" and "sem a seção STATUS POR ITEM" in linhas[1][2]

def test_ciclo_sem_ponte_md_nem_execucao(tmp_path):
    vazio = tmp_path / "bridge-notes"
    vazio.mkdir()
    c = observa.Observa(vazio, b"").ciclo()
    assert c["lote"] is None and c["agora"]["n"] is None
    assert [p["cor"] for p in c["portoes"]] == ["none", "none", "none"]
    assert c["lotes_por_etapa"] == [] and c["status_por_lote"] == []
    assert [f["o"]["tipo"] for f in c["fases"]] == ["—"] * 7


def test_rota_api_ciclo(servidor, notas):
    shutil.copy(PONTE_AMOSTRA, notas / "ponte.md")
    status, cab, corpo = pedir(servidor, "GET", "/api/ciclo")
    assert status == 200 and cab["Content-Type"].startswith("application/json")
    assert json.loads(corpo)["lote"] == {"etapa": "Fase 22", "lote": "2"}


# ── O bilhete do passo 2: o resumo (rotas /api/ciclo e /api/ao-vivo) e o texto inteiro (/api/bilhete) ─────

BIL_IDA = "🟪 BILHETE · Claude do chat → Claude Code"
BIL_VOLTA = "🟪 BILHETE · Claude Code → Claude do chat · 10/03/2027 10:00"


def _linhas_da_amostra(de: int, ate: int) -> str:
    return "\n".join(PONTE_AMOSTRA.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")[de - 1:ate])


def test_bilhete_resumo_da_amostra(notas_amostra):
    """O resumo é o do bilhete do chat do lote mostrado (o mesmo da função ciclo()): o Assunto com a continuação
    da linha seguinte e o título de cada item, sem o "requisito"."""
    b = _ciclo(notas_amostra)["bilhete"]
    assert (b["etapa"], b["lote"], b["linha"], b["completo"], b["faltas"], b["motivo"]) == ("Fase 22", "2", 337, True, [], None)
    assert b["assunto"] == ("as conferências, o aviso no salvar, a ação conferir, o quadro do exemplo e os relatórios "
                            "versionados (último lote da fase 22).")  # fmt: skip
    assert [i["n"] for i in b["itens"]] == list(range(1, 9))
    assert b["itens"][0]["titulo"] == "Relatórios pendentes no git"
    assert b["itens"][1]["titulo"] == "app\\conferir\\formato.py"
    assert b["itens"][7]["titulo"] == "As conferências rodam neste próprio lote"
    assert not any("requisito" in i["titulo"] for i in b["itens"])
    assert b["cards"] == []  # a amostra não tem a linha Card


def test_bilhete_resumo_sem_requisito_nem_card_e_com_os_cards(notas):
    (notas / "ponte.md").write_text(
        f"# ponte\n\n---\n\n{BIL_IDA}\nFase: 3 · Lote: 4\nCard: TASK-47, TASK-46\nBranch: task-47-um-tema-qualquer (sai de main)\n\n"
        "Assunto: um assunto curto.\nOrigem: o chat.\n\nITENS\n\n"
        "1. Junção e pendentes · requisito: R-7 · card: TASK-46\n   - corpo · card: TASK-9\n"
        "2. A tela · requisito: R-8 · card: TASK-47\n3. Sem marcas: a · b\n\nFIM DO BILHETE\n", encoding="utf-8")  # fmt: skip
    b = _ciclo(notas)["bilhete"]
    assert b["cards"] == ["TASK-47", "TASK-46"] and b["assunto"] == "um assunto curto."
    assert [i["titulo"] for i in b["itens"]] == ["Junção e pendentes", "A tela", "Sem marcas: a · b"]


def test_bilhete_fora_do_molde_mostra_o_que_houver_e_vai_ate_o_proximo_bilhete(notas):
    """Sem Assunto, sem itens numerados e sem FIM DO BILHETE: o resumo com as faltas, e o texto até o próximo
    bilhete (sem o "---" e as linhas em branco do fim)."""
    (notas / "ponte.md").write_text(
        f"# ponte\n\n---\n\n{BIL_IDA}\nFase: 3 · Lote: 5\n\nUm pedido solto, sem molde.\n- um ponto\n\n---\n\n"
        f"{BIL_VOLTA}\nFase: 3 · Lote: 5 · completo\n\nFIM DO BILHETE\n", encoding="utf-8")  # fmt: skip
    obs = observa.Observa(notas, b"")
    b = obs.ciclo()["bilhete"]
    assert (b["etapa"], b["lote"], b["assunto"], b["itens"], b["completo"]) == ("Fase 3", "5", None, [], False)
    assert b["faltas"] == ["sem a linha Assunto", "sem itens numerados", "sem a linha FIM DO BILHETE"]
    inteiro = obs.bilhete("")
    assert inteiro["texto"] == f"{BIL_IDA}\nFase: 3 · Lote: 5\n\nUm pedido solto, sem molde.\n- um ponto"
    assert inteiro["completo"] is False


def test_bilhete_fora_do_molde_no_fim_do_arquivo_e_com_linha_de_tracos_dentro(notas):
    obs = observa.Observa(notas, b"")
    (notas / "ponte.md").write_text(f"# ponte\n\n{BIL_IDA}\nFase: 3 · Lote: 6\nAssunto: x.\n\nsem fim\n\n\n", encoding="utf-8")
    assert obs.bilhete("")["texto"] == f"{BIL_IDA}\nFase: 3 · Lote: 6\nAssunto: x.\n\nsem fim"
    # com FIM DO BILHETE, uma linha "---" no meio não corta o texto: vai até o fim, igual ao ponte.md
    (notas / "ponte.md").write_text(f"# ponte\n\n{BIL_IDA}\nFase: 3 · Lote: 7\n\nantes\n---\ndepois\n\nFIM DO BILHETE\n\n---\n", encoding="utf-8")
    b = obs.bilhete("")
    assert b["texto"] == f"{BIL_IDA}\nFase: 3 · Lote: 7\n\nantes\n---\ndepois\n\nFIM DO BILHETE" and b["completo"] is True


def test_bilhete_sem_o_bilhete_vazio_com_o_motivo(notas, tmp_path):
    b = _ciclo(notas)["bilhete"]  # ponte.md sem bilhete; placares da amostra (Fase 22 · Lote 2)
    assert (b["etapa"], b["itens"], b["cards"], b["assunto"]) == (None, [], [], None)
    assert b["motivo"] == "o ponte.md não tem o bilhete do chat de Fase 22 · Sprint 2"
    (notas / "ponte.md").unlink()
    assert _ciclo(notas)["bilhete"]["motivo"] == "ponte.md não encontrado"
    vazio = tmp_path / "vazio"
    vazio.mkdir()
    (vazio / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    assert observa.Observa(vazio, b"").ciclo()["bilhete"]["motivo"] == "o ponte.md não tem bilhete do chat com a linha Fase · Sprint"


def test_bilhete_resumo_igual_nas_abas_ciclo_e_ao_vivo(notas_amostra):
    obs = observa.Observa(notas_amostra, b"", vivo=lambda pid: True)
    assert obs.ao_vivo()["onde"]["bilhete"] == obs.ciclo()["bilhete"]
    assert "texto" not in obs.ciclo()["bilhete"]  # o texto inteiro só na /api/bilhete


def test_bilhete_ponte_ilegivel_na_aba_ao_vivo_tem_o_motivo(notas_amostra, monkeypatch):
    def _quebra(self):
        raise OSError("no meio de uma gravação")
    monkeypatch.setattr(observa.Fontes, "ponte", _quebra)
    onde = observa.Observa(notas_amostra, b"", vivo=lambda pid: True).ao_vivo()["onde"]
    assert onde["bilhete"]["itens"] == [] and "não li o ponte.md" in onde["bilhete"]["motivo"]


def test_bilhete_texto_inteiro_calculado_uma_vez_por_ponte_md(notas_amostra):
    obs = observa.Observa(notas_amostra, b"")
    primeiro = obs.bilhete("")
    guardado = observa._CACHE_INTEIRO  # noqa: SLF001
    obs.ciclo()
    assert observa._CACHE_INTEIRO is guardado  # noqa: SLF001 (o mesmo texto do ponte.md: nada processado de novo)
    assert obs.bilhete("") == primeiro


def test_rota_api_bilhete_o_texto_inteiro(servidor, notas):
    shutil.copy(PONTE_AMOSTRA, notas / "ponte.md")
    status, cab, corpo = pedir(servidor, "GET", "/api/bilhete")
    assert status == 200 and cab["Content-Type"].startswith("application/json")
    b = json.loads(corpo)
    assert (b["etapa"], b["lote"], b["linha"], b["completo"]) == ("Fase 22", "2", 337, True)
    assert b["texto"] == _linhas_da_amostra(337, 448)  # do cabeçalho até FIM DO BILHETE, igual ao ponte.md
    assert b["texto"].endswith("FIM DO BILHETE")


@pytest.mark.parametrize("caminho", ["/api/bilhete?lote=1", "/api/bilhete?caminho=..%2F..%2Fsegredo.txt", "/api/bilhete?1"])
def test_rota_api_bilhete_nao_aceita_consulta(servidor, notas, caminho):
    shutil.copy(PONTE_AMOSTRA, notas / "ponte.md")
    status, _, corpo = pedir(servidor, "GET", caminho)
    assert status == 400 and "não aceita consulta" in json.loads(corpo)["erro"]


@pytest.mark.parametrize("caminho", ["/api/bilhete/1", "/api/bilhete/Fase%2022", "/api/bilhete/..%2Fsegredo.txt"])
def test_rota_api_bilhete_nao_aceita_caminho(servidor, notas, caminho):
    shutil.copy(PONTE_AMOSTRA, notas / "ponte.md")
    assert pedir(servidor, "GET", caminho)[0] == 404


def test_rota_api_bilhete_recusas_claras(servidor, notas):
    status, _, corpo = pedir(servidor, "GET", "/api/bilhete")  # ponte.md sem bilhete
    assert status == 404 and json.loads(corpo)["erro"] == "o ponte.md não tem o bilhete do chat de Fase 22 · Sprint 2"
    (notas / "ponte.md").write_bytes(f"{BIL_IDA}\nFase: 1 · Lote: 1\n".encode() + b"\xff\xfe quebrado\n")
    status, _, corpo = pedir(servidor, "GET", "/api/bilhete")  # ilegível (UTF-8 quebrado)
    assert status == 503 and "não li o ponte.md agora (UnicodeDecodeError)" in json.loads(corpo)["erro"]
    (notas / "ponte.md").unlink()
    status, _, corpo = pedir(servidor, "GET", "/api/bilhete")
    assert status == 404 and json.loads(corpo)["erro"] == "ponte.md não encontrado"


def test_rota_api_bilhete_so_get(servidor):
    for metodo in ("POST", "PUT", "DELETE"):
        status, cab, _ = pedir(servidor, metodo, "/api/bilhete")
        assert status == 405 and cab["Allow"] == "GET"


def test_pagina_tem_a_aba_ciclo_do_rascunho():
    """A aba Ciclo do desenho de desempenho_rascunho.html: Este computador, o gráfico e as listas fechadas; o fluxo
    "Onde estamos" (com os Gates) fica só na aba Ao vivo."""
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    for marca in ('id="pc-card"', 'id="g"', 'id="det"', 'data-g="d"', 'data-g="c"', 'data-g="v"', '<details id="c-listas">',
                  'id="tab-lotes"', 'id="tab-status"', 'api("/api/ciclo")'):  # fmt: skip
        assert marca in pagina, marca
    assert 'id="fluxo"' not in pagina


# ── A aba Trilha e a rota /api/trilha ───────────────────────────────────────
# Teste por risco (datas e mediana): 0, 1, 2 e 5 durações; execução sem fim; dia que vira.

from datetime import datetime  # noqa: E402

# Cinco lotes medidos pela ponte (estes três e os dois placares de tests\observa\dados\):
# durações 668, 684, 1085, 1107 e 1146 s.
OUTROS_TRES = [
    ("20270309-025643-afca22", "Fase 21", "2", "2027-03-09T02:56:43-03:00", "2027-03-09T03:07:51-03:00", 3.5297859),
    ("20270309-032325-3e9b6b", "Fase 21", "3", "2027-03-09T03:23:25-03:00", "2027-03-09T03:34:49-03:00", 3.2391552),
    ("20270310-072859-72f885", "Fase 23", "1", "2027-03-10T07:28:59-03:00", "2027-03-10T07:48:05-03:00", 6.715761),
]  # fmt: skip
AGORA = datetime.fromisoformat("2027-03-10T08:40:00-03:00")


def _trilha(notas: Path, agora: datetime = AGORA, vivo: bool = True) -> dict:
    return observa.Observa(notas, b"", vivo=lambda pid: vivo, agora=lambda: agora).trilha()


def _cinco(notas: Path) -> None:
    for id_, et, lt, ini, fim, custo in OUTROS_TRES:
        _placar_falso(notas, id_, et, lt, ini, fim, custo)


def test_trilha_com_cinco_duracoes(notas):
    _cinco(notas)
    t = _trilha(notas)
    m = t["medidas"]
    assert (m["n"], m["mediana_s"], m["min_s"], m["max_s"]) == (5, 1085, 668, 1146)
    assert [x["duracao_s"] for x in t["execucoes"]] == [668, 684, 1085, 1107, 1146]
    assert [x["dia"] for x in t["execucoes"]] == ["09/03"] * 4 + ["10/03"]
    assert (t["execucoes"][0]["hora_inicio"], t["execucoes"][0]["hora_fim"]) == ("02:56", "03:07")
    assert t["em_curso"] is None
    # sem execução rodando: o próximo lote sem horário (só a duração projetada)
    assert t["projecao"] == {"mediana_s": 1085, "min_s": 668, "max_s": 1146, "horario": None}
    # intervalo entre lotes: fim de um → início do seguinte, nunca projetado
    assert [(i["de"], i["para"], i["segundos"]) for i in t["intervalos"]] == [
        ("Fase 21 · Sprint 2", "Fase 21 · Sprint 3", 934), ("Fase 21 · Sprint 3", "Fase 22 · Sprint 1", 42020),
        ("Fase 22 · Sprint 1", "Fase 22 · Sprint 2", 7950), ("Fase 22 · Sprint 2", "Fase 23 · Sprint 1", 48288)]  # fmt: skip
    assert all(set(i) == {"de", "para", "segundos"} for i in t["intervalos"])
    assert t["escala_s"] >= 1146 and t["escala_s"] % 300 == 0


@pytest.mark.parametrize(("quantos", "mediana"), [(0, None), (1, None), (2, 1096)])
def test_trilha_com_0_1_e_2_duracoes(notas, quantos, mediana):
    """Projeção só com 2 ou mais durações medidas; com 2, a mediana é a média das duas."""
    for arq in sorted((notas / "placares").glob("*.json"))[quantos:]:
        arq.unlink()
    _estado_json(notas, "20270310-082702-dddddd", "Fase 23", "2", "rodando", "2027-03-10T08:27:02-03:00")
    t = _trilha(notas)
    assert t["medidas"]["n"] == quantos and t["medidas"]["mediana_s"] == mediana
    assert t["em_curso"]["decorrido_s"] == 778
    if quantos < 2:
        assert t["projecao"] is None and t["em_curso"]["fim_previsto"] is None
        assert t["medidas"]["min_s"] is None and t["medidas"]["max_s"] is None
    else:
        assert t["em_curso"]["fim_previsto"] == {"mediana": "08:45", "min": "08:45", "max": "08:45"}


def test_trilha_execucao_rodando_mostra_decorrido_e_fim_previsto(notas):
    _cinco(notas)
    _estado_json(notas, "20270310-082702-dddddd", "Fase 23", "2", "rodando", "2027-03-10T08:27:02-03:00")
    t = _trilha(notas)
    e = t["em_curso"]
    assert (e["id"], e["etapa"], e["lote"], e["hora_inicio"], e["decorrido_s"]) == ("20270310-082702-dddddd", "Fase 23", "2", "08:27", 778)  # fmt: skip
    # início + mediana (1085 s), início + mínimo (668 s) e início + máximo (1146 s)
    assert e["fim_previsto"] == {"mediana": "08:45", "min": "08:38", "max": "08:46"}
    assert t["projecao"]["horario"] == e["fim_previsto"]
    assert t["medidas"]["n"] == 5  # a execução rodando não entra nas durações medidas
    assert t["proximo"] == {"etapa": "Fase 23", "lote": "2", "situacao": "em execução desde 08:27"}
    assert t["execucoes"][-1]["duracao_s"] is None and t["execucoes"][-1]["estado"] == "rodando"


def test_trilha_execucao_sem_fim_fica_sem_duracao(notas):
    _cinco(notas)
    _placar_falso(notas, "20270310-090000-eeeeee", "Fase 23", "2", "2027-03-10T09:00:00-03:00", None, None, "erro")
    t = _trilha(notas)
    x = t["execucoes"][-1]
    assert x["duracao_s"] is None and x["hora_fim"] is None
    assert t["medidas"]["n"] == 5 and t["em_curso"] is None
    assert t["intervalos"][-1] == {"de": "Fase 23 · Sprint 1", "para": "Fase 23 · Sprint 2", "segundos": 4315}


def test_trilha_rodando_com_processo_morto_e_parou_sem_projecao(notas):
    _cinco(notas)
    _estado_json(notas, "20270310-082702-dddddd", "Fase 23", "2", "rodando", "2027-03-10T08:27:02-03:00")
    e = _trilha(notas, vivo=False)["em_curso"]
    assert e["parou"] is True and e["fim_previsto"] is None


def test_trilha_dia_que_vira(notas):
    """Execução que começa num dia e acaba no outro; projeção do fim que passa da meia-noite."""
    _cinco(notas)
    _placar_falso(notas, "20270310-235000-ffffff", "Fase 24", "1", "2027-03-10T23:50:00-03:00", "2027-03-11T00:10:30-03:00", 1.0)  # fmt: skip
    _estado_json(notas, "20270311-235500-gggggg", "Fase 24", "2", "rodando", "2027-03-11T23:55:00-03:00")
    t = _trilha(notas, agora=datetime.fromisoformat("2027-03-12T00:01:00-03:00"))
    virada = next(x for x in t["execucoes"] if x["id"] == "20270310-235000-ffffff")
    assert (virada["dia"], virada["duracao_s"], virada["hora_fim"]) == ("10/03", 1230, "00:10 (11/03)")
    assert t["medidas"]["mediana_s"] == 1096  # 6 durações: média de 1085 e 1107
    e = t["em_curso"]
    assert e["decorrido_s"] == 360
    assert e["fim_previsto"]["mediana"] == "00:13 (12/03)" and e["fim_previsto"]["min"] == "00:06 (12/03)"
    assert [x["dia"] for x in t["execucoes"]][-2:] == ["10/03", "11/03"]


def test_trilha_proximo_lote_sem_execucao_e_sem_bilhete(notas):
    _cinco(notas)
    assert _trilha(notas)["proximo"]["etapa"] is None  # ponte.md sem bilhete
    (notas / "ponte.md").write_text(VOLTA.format(status="DONE").replace("Lote: 1", "Lote: 2"), encoding="utf-8")
    p = _trilha(notas)["proximo"]
    assert (p["etapa"], p["lote"]) == ("Fase 23", "2") and "sem execução" in p["situacao"]


def test_rota_api_trilha(servidor, notas):
    status, cab, corpo = pedir(servidor, "GET", "/api/trilha")
    assert status == 200 and cab["Content-Type"].startswith("application/json")
    assert json.loads(corpo)["medidas"]["n"] == 2


def test_pagina_tem_a_aba_trilha_do_rascunho():
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    for marca in ('id="tkpi"', 'id="tlinhas"', 'id="teixo"', 'id="tab-intervalos"', 'api("/api/trilha")', "Intervalo entre Sprints"):
        assert marca in pagina, marca
    assert "construída no lote 2" not in pagina


# ── As regras das primeiras rotas valem para /api/ciclo e /api/trilha ───────

ROTAS_NOVAS = ["/api/ciclo", "/api/trilha"]
PID_MORTO = 2**31 - 7  # nenhum processo tem este pid: estado "rodando" com ele é PAROU


def _execucao_parada(notas: Path) -> Path:
    """Execução com estado.json "rodando" e o processo morto (a ponte regravaria; o observa não) e um
    cartão do Backlog.md (só contado pelo nome, nunca aberto)."""
    _estado_json(notas, "20270310-100000-hhhhhh", "Fase 22", "2", "rodando", "2027-03-10T10:00:00-03:00",
                 pid=PID_MORTO)  # fmt: skip
    (notas / "execucoes" / "20270310-100000-hhhhhh" / "eventos.jsonl").write_text("{}\n", encoding="utf-8")
    (notas / "backlog" / "tasks").mkdir(parents=True)
    (notas / "backlog" / "tasks" / "task-1 - cartao.md").write_text("segredo do cartão\n", encoding="utf-8")
    return notas / "execucoes" / "20270310-100000-hhhhhh" / "estado.json"


@pytest.mark.parametrize("rota", ROTAS_NOVAS)
@pytest.mark.parametrize("metodo", ["POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS", "TRACE", "FOO"])
def test_rotas_novas_so_get(servidor, rota, metodo):
    status, cab, _ = pedir(servidor, metodo, rota)
    assert status == 405 and cab["Allow"] == "GET"


@pytest.mark.parametrize("caminho", ["/api/ciclo/", "/api/ciclo/x", "/api/trilha/", "/api/trilha/..%2F..%2Fsegredo.txt",
                                     "/api/ciclos", "/api/trilha.json"])  # fmt: skip
def test_rotas_novas_com_sobra_no_caminho_sao_404(servidor, caminho):
    status, _, corpo = pedir(servidor, "GET", caminho)
    assert status == 404 and "rota inexistente" in json.loads(corpo)["erro"]


def test_rotas_com_id_continuam_400_e_404(servidor):
    assert pedir(servidor, "GET", "/api/etapas/..%2Fexecucoes")[0] == 400
    assert pedir(servidor, "GET", "/api/placar/20270310-100000-hhhhhh")[0] == 404  # execução sem placar


def test_rotas_novas_nao_leem_fora_das_notas_permitidas(servidor, notas, monkeypatch):
    shutil.copy(PONTE_AMOSTRA, notas / "ponte.md")
    _execucao_parada(notas)
    abertos: list[Path] = []
    open_original, path_open_original = builtins.open, pathlib.Path.open

    def _open(arq, *a, **k):
        if isinstance(arq, str | os.PathLike):
            abertos.append(Path(arq))
        return open_original(arq, *a, **k)

    def _path_open(self, *a, **k):
        abertos.append(Path(self))
        return path_open_original(self, *a, **k)

    monkeypatch.setattr(builtins, "open", _open)
    monkeypatch.setattr(pathlib.Path, "open", _path_open)
    for c in ROTAS_NOVAS:
        assert pedir(servidor, "GET", c)[0] == 200
    monkeypatch.undo()
    fontes = observa.Fontes(notas)
    nomes = {a.name for a in abertos}
    assert {"ponte.md", "andamento.md", "estado.json"} <= nomes
    assert [a for a in abertos if not fontes.permitido(a)] == []
    assert "eventos.jsonl" not in nomes and not any(a.suffix == ".md" and "task" in a.name for a in abertos)


def test_fontes_so_aceitam_o_estado_json_de_uma_pasta_de_execucao(notas):
    fontes = observa.Fontes(notas)
    assert fontes.permitido(notas / "execucoes" / "20270310-100000-hhhhhh" / "estado.json")
    # o eventos.jsonl também é lido (só pela rota /api/ao-vivo; tests\\observa\\test_ao_vivo.py)
    assert fontes.permitido(notas / "execucoes" / "20270310-100000-hhhhhh" / "eventos.jsonl")
    for fora in (notas / "execucoes" / "20270310-100000-hhhhhh" / "pedido.json",
                 notas / "execucoes" / "estado.json", notas / "estado.json",
                 notas / "execucoes" / "a" / "b" / "estado.json",
                 notas / "backlog" / "tasks" / "task-1 - cartao.md"):  # fmt: skip
        assert not fontes.permitido(fora), fora


def test_rotas_novas_nada_gravado_nem_com_execucao_parada(servidor, notas):
    """sha256 e mtime de tudo na raiz temporária (execucoes\\ e backlog\\ incluídos) antes e depois:
    a execução "rodando" com o processo morto aparece como PAROU e o estado.json fica como estava."""
    shutil.copy(PONTE_AMOSTRA, notas / "ponte.md")
    estado = _execucao_parada(notas)
    antes = _retrato(notas.parent)
    for c in ROTAS_NOVAS:
        for metodo in ("GET", "POST", "PUT", "DELETE"):
            pedir(servidor, metodo, c)
    ciclo = json.loads(pedir(servidor, "GET", "/api/ciclo")[2])
    trilha = json.loads(pedir(servidor, "GET", "/api/trilha")[2])
    assert ciclo["execucao"]["parou"] is True and "PAROU" in ciclo["agora"]["razao"]
    assert trilha["em_curso"]["parou"] is True and trilha["em_curso"]["fim_previsto"] is None
    assert _retrato(notas.parent) == antes
    assert json.loads(estado.read_text(encoding="utf-8"))["estado"] == "rodando"


def test_rotas_novas_nada_gravado_no_bridge_notes_do_modelo():
    ob, cfg = observa.montar(None)
    antes = _retrato(cfg.notas, ("execucoes/",))
    estados_antes = _retrato(cfg.notas / "execucoes") if (cfg.notas / "execucoes").is_dir() else {}
    srv = observa.criar_servidor(ob, 0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    try:
        for c in ROTAS_NOVAS:
            assert pedir(srv, "GET", c)[0] == 200
            pedir(srv, "POST", c)
    finally:
        srv.shutdown()
        srv.server_close()
    assert _retrato(cfg.notas, ("execucoes/",)) == antes
    # das execuções, só o executor da ponte grava (eventos.jsonl e estado.json do lote que roda)
    depois = _retrato(cfg.notas / "execucoes") if (cfg.notas / "execucoes").is_dir() else {}
    terminados = [k for k in estados_antes if k.endswith("estado.json") and "rodando" not in
                  (cfg.notas / "execucoes" / k).read_text(encoding="utf-8")]  # fmt: skip
    assert {k: depois.get(k) for k in terminados} == {k: estados_antes[k] for k in terminados}


# ── O motivo do teto null ───────────────────────────────────────────────────


@pytest.mark.skipif(NODE is None, reason="node não encontrado")
@pytest.mark.parametrize(
    ("teto", "acima", "fonte", "esperado"),
    [(8, False, "bridge.yaml (custo.teto_lote_usd)", "teto da Sprint: US$ 8,00 (bridge.yaml, gravado nas Métricas)"),
     (8, True, "bridge.yaml (custo.teto_lote_usd)", "teto da Sprint: US$ 8,00 (bridge.yaml, gravado nas Métricas) · acima do teto"),
     (None, None, "null: placar regravado pela linha de comando (o teto da época da execução não é conhecido)",
      "teto da Sprint: — (placar regravado pela linha de comando (o teto da época da execução não é conhecido))"),
     (None, None, "bridge.yaml (custo.teto_lote_usd)",
      "teto da Sprint: — (o bridge.yaml não tinha teto quando as Métricas foram gravadas)"),
     (None, None, None, "teto da Sprint: — (o bridge.yaml não tinha teto quando as Métricas foram gravadas)")],
)  # fmt: skip
def test_texto_do_teto_com_null_mostra_o_motivo_gravado(teto, acima, fonte, esperado):
    codigo = "\n".join(_funcao_js(f) for f in ("num", "br", "textoTeto"))
    args = ", ".join(json.dumps(x) for x in (teto, acima, fonte))
    assert _rodar_js(codigo + f"\nprocess.stdout.write(textoTeto({args}))") == esperado


def test_pagina_usa_o_texto_do_teto_com_a_fonte_do_placar():
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    assert '$("teto").textContent=textoTeto(teto,l.acima_do_teto,(p.fonte||{}).teto)' in pagina


# ── Continuação fora das durações medidas ───────────────────────────────────
# Um lote parcial e a continuação dele, aqui como terminados: 19:13:59→19:44:03 (1804 s) e
# 19:45:51→19:57:43 (712 s).

ID_PARCIAL = "20270310-191359-ebd71c"
ID_CONTINUACAO = "20270310-194551-61e689"


def _continuacao(notas: Path, com_origem: bool = True) -> None:
    _cinco(notas)
    _placar_falso(notas, ID_PARCIAL, "Fase 26", "2", "2027-03-10T19:13:59-03:00", "2027-03-10T19:44:03-03:00", 8.68)
    _placar_falso(notas, ID_CONTINUACAO, "Fase 26", "2", "2027-03-10T19:45:51-03:00", "2027-03-10T19:57:43-03:00", 11.33)  # fmt: skip
    pasta = notas / "execucoes" / ID_CONTINUACAO
    pasta.mkdir(parents=True)
    estado = {"id": ID_CONTINUACAO, "estado": "terminado", "inicio": "2027-03-10T19:45:51-03:00",
              "fim": "2027-03-10T19:57:43-03:00", "etapa": "Fase 26", "lote": "2", "pid": 1,
              "origem": ID_PARCIAL if com_origem else None}  # fmt: skip
    (pasta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")


def test_continuacao_e_a_continuada_ficam_fora_da_trilha(notas):
    _continuacao(notas)
    t = _trilha(notas, agora=datetime.fromisoformat("2027-03-10T20:00:00-03:00"))
    assert (t["medidas"]["n"], t["medidas"]["mediana_s"], t["medidas"]["max_s"]) == (5, 1085, 1146)
    linhas = {x["id"]: x for x in t["execucoes"]}
    for id_, dur in ((ID_PARCIAL, 1804), (ID_CONTINUACAO, 712)):
        assert linhas[id_]["continuacao"] is True and linhas[id_]["medida"] is False
        assert linhas[id_]["duracao_s"] == dur  # a linha mostra a duração; só não entra na medida
    assert sum(1 for x in t["execucoes"] if x["continuacao"]) == 2


def test_sem_a_origem_gravada_nada_muda(notas):
    _continuacao(notas, com_origem=False)
    t = _trilha(notas, agora=datetime.fromisoformat("2027-03-10T20:00:00-03:00"))
    assert t["medidas"]["n"] == 7 and not any(x["continuacao"] for x in t["execucoes"])
    assert observa.ao_vivo.faixa(observa.execucoes(observa.Fontes(notas)), None)["n"] == 7


def test_continuacao_fora_do_historico_e_da_faixa(notas):
    _continuacao(notas)
    seguinte = "20270310-211015-dab1f8"
    _placar_falso(notas, seguinte, "Fase 25", "1", "2027-03-10T21:10:15-03:00", None, None, "rodando")
    h = _etapas(notas, seguinte)["historico"]
    assert h["anteriores"] == 5 and h["duracao_s"] == {"mediana": 1085, "maior": 1146, "n": 5}
    execs = observa.execucoes(observa.Fontes(notas))
    assert observa.encadeadas(execs) == {ID_PARCIAL, ID_CONTINUACAO}
    f = observa.ao_vivo.faixa(execs, seguinte)
    assert (f["n"], f["max_s"]) == (5, 1146)


def test_origem_gravada_no_placar_tambem_vale(notas):
    _continuacao(notas, com_origem=False)
    arq = notas / "placares" / f"{ID_CONTINUACAO}.json"
    dados = json.loads(arq.read_text(encoding="utf-8"))
    dados["execucao"]["origem"] = ID_PARCIAL
    arq.write_text(json.dumps(dados), encoding="utf-8")
    t = _trilha(notas, agora=datetime.fromisoformat("2027-03-10T20:00:00-03:00"))
    assert t["medidas"]["n"] == 5


# ── O pid do dono da porta só com algarismos de 0 a 9 ────────────────────────


@pytest.mark.parametrize(("pid", "esperado"), [("4321", "python.exe (pid 4321)"), ("²", None), ("4²", None)])
def test_dono_da_porta_so_com_pid_de_algarismos_de_0_a_9(monkeypatch, pid, esperado):
    """O pid vem da saída do netstat. Com ² (isdigit, mas não é número), antes o tasklist era chamado e o
    aviso dizia "pid ²"; agora é como um pid que não se leu: sem dono."""
    chamados = []

    def falso(cmd, **_kw):
        chamados.append(cmd[0])
        if cmd[0] == "netstat":
            saida = f"  TCP    127.0.0.1:8799     0.0.0.0:0      LISTENING       {pid}\n"
        else:
            saida = '"python.exe","4321","Console","1","10.000 K"\n'
        return subprocess.CompletedProcess(cmd, 0, stdout=saida, stderr="")

    monkeypatch.setattr(observa.subprocess, "run", falso)
    assert observa.dono_da_porta(8799) == esperado
    assert chamados == (["netstat", "tasklist"] if esperado else ["netstat"])


# ── As duas palavras: Sprint no lugar de Lote, Release no de Onda ─────────────────────


def test_ciclo_com_bilhete_em_sprint_liga_o_placar_e_a_revisao(notas):
    """O bilhete do chat e o de volta com Sprint: o Ciclo mostra o lote com o número certo, o resumo do bilhete, o
    status da volta, e o placar e a revisão (gravados com etapa e lote, como sempre) se ligam a ele. Antes: sem lote."""
    (notas / "ponte.md").write_text(VOLTA.format(status="DONE").replace("Fase: 23 · Lote: 1", "Fase: 23 · Sprint: 1"), encoding="utf-8")
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", "2027-03-10T09:20:00-03:00", 1.0)
    _rev(notas, ID_FALSO3)
    c = _ciclo(notas)
    assert c["lote"] == {"etapa": "Fase 23", "lote": "1"}
    assert (c["bilhete"]["etapa"], c["bilhete"]["lote"], c["bilhete"]["motivo"]) == ("Fase 23", "1", None)
    assert [(s["etapa"], s["lote"], s["DONE"]) for s in c["status_por_lote"]] == [("Fase 23", "1", 2)]
    assert c["revisao"]["estado"] == "gravada" and c["revisao"]["valida"] is True and c["revisao"]["id"] == ID_FALSO3
    assert [f["cor"] for f in c["fases"]][:5] == ["ok", "ok", "ok", "ok", "ok"]


def test_revisao_de_release_vale_para_a_onda_do_placar(notas):
    """Release é o nome novo de Onda: a revisão gravada com "Release 2" vale para o lote "Onda 2" do placar."""
    (notas / "ponte.md").write_text(VOLTA.format(status="DONE").replace("Fase: 23 · Lote: 1", "Release: 2 · Sprint: 1"), encoding="utf-8")
    _placar_falso(notas, ID_FALSO3, "Onda 2", "1", "2027-03-10T09:00:00-03:00", "2027-03-10T09:20:00-03:00", 1.0)
    _rev(notas, ID_FALSO3, etapa="Release 2")
    c = _ciclo(notas)
    assert c["lote"] == {"etapa": "Onda 2", "lote": "1"} and c["revisao"]["valida"] is True
    assert observa.defeito_da_revisao({**json.loads((notas / "revisoes" / f"{ID_FALSO3}.json").read_text(encoding="utf-8")),
                                       "etapa": "Release 3"}, "Onda 2", "1").startswith("a revisão é de Release 3")  # fmt: skip


def test_ciclo_com_os_dois_formatos_mantem_a_ordem_e_a_contagem(notas_amostra):
    """A amostra com o lote do meio (Fase 22 · 1, o chat e a volta) em Sprint e uma linha colada em Release: as
    mesmas contagens e a mesma ordem da amostra só com Lote."""
    antes = _ciclo(notas_amostra)
    ponte_md = notas_amostra / "ponte.md"
    ponte_md.write_text(ponte_md.read_text(encoding="utf-8").replace("Fase: 22 · Lote: 1", "Fase: 22 · Sprint: 1"), encoding="utf-8")
    assert "Fase: 22 · Sprint: 1 · completo" in ponte_md.read_text(encoding="utf-8")
    depois = _ciclo(notas_amostra)
    for chave in ("lote", "lotes_por_etapa", "status_por_lote", "agora"):
        assert depois[chave] == antes[chave], chave
    assert [x["etapa"] for x in depois["lotes_por_etapa"]] == ["Fase 20", "Fase 21", "Fase 22"]
    assert observa.colados("| Release 2 | 4 | x | ✅ 09/03 (colado) |\n| Onda 2 | 5 | y | ✅ 09/03 (colado) |") == {("Onda 2", "4"), ("Onda 2", "5")}
    assert sorted([("Onda 2", "1"), ("Release 1", "3"), ("Fase 3", "1")], key=observa._chave_lote) == [  # noqa: SLF001
        ("Fase 3", "1"), ("Release 1", "3"), ("Onda 2", "1")]


def test_a_pagina_tira_o_prefixo_do_commit_com_sprint_ou_lote():
    """A página tira "Fase N · Lote M · " (ou com Sprint e Release) da mensagem de commit sem "item k/M": a mesma
    expressão, tirada da página, nos dois formatos. Antes, só Lote."""
    m = re.search(r'\.replace\(/(\^\(Fase[^/]*)/,""\)', observa.PAGINA.read_text(encoding="utf-8"))
    assert m, "a página não tem a expressão do prefixo do commit"
    rx = re.compile(m.group(1))
    for msg in ("Fase 10 · Lote 43 · fim do lote", "Fase 10 · Sprint 44 · fim do lote", "Release 2 · Sprint 1 · fim do lote"):
        assert rx.sub("", msg) == "fim do lote", msg


def test_o_ambar_do_nome_so_no_alto_e_os_outros_ambares_iguais():
    """Os dois tons do nome (os do desenho aprovado) aparecem só na regra do nome no alto e na caixa das Instruções do
    Project da aba Update (o mesmo âmbar do Product Owner); o --warn, o âmbar do resto da página, segue com os mesmos
    valores nos dois temas."""
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    regra = "header .nm{color:#8f5a00;font-weight:600;overflow-wrap:anywhere}@media(prefers-color-scheme:dark){header .nm{color:#f0b429}}"
    assert regra in pagina
    assert "#aba-update pre.u-sm{color:#8f5a00}@media(prefers-color-scheme:dark){#aba-update pre.u-sm{color:#f0b429}}" in pagina
    assert pagina.lower().count("#8f5a00") == 2 and pagina.lower().count("#f0b429") == 2
    assert "--warn:#c98a14" in pagina
    assert '<span class="proj" id="proj"><span class="nm" id="nome">__PROJETO__</span></span>' in pagina
    assert "<title>observa · __PROJETO__</title>" in pagina
