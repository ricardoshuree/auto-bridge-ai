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
    assert status == 404 and "nenhum placar" in json.loads(corpo)["erro"]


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
                f"/api/etapas/{ID_LOTE1}", "/api/placar/..%2F..%2Fsegredo.txt", "/api/placar/segredo"]  # fmt: skip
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
    for aba in ("Ciclo", "Trilha", "Placar"):
        assert f'data-aba="{aba.lower()}">{aba}</a>' in pagina
        assert f'<section class="aba" id="aba-{aba.lower()}" hidden>' in pagina
    assert 'class="proto"' not in pagina and "Rascunho." not in pagina  # sem a barra do rascunho
    assert "construída no lote 2" not in pagina  # as três abas prontas, sem o aviso de aba em construção
    assert observa.porta_do_bridge_yaml(cfg) == 8799


def test_pagina_le_os_dados_so_pelas_rotas_do_observa():
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    rotas = set(re.findall(r'api\("([^"]+)"', pagina))
    assert rotas == {"/api/placares", "/api/placar/", "/api/etapas/", "/api/ciclo", "/api/trilha", "/api/ao-vivo",
                     "/api/configuracoes", "/api/backlog"}  # fmt: skip
    # todo GET passa pela função api(); os outros fetch são os três POST: o pedido de parada do painel da aba Ao vivo,
    # a gravação da aba Configurações e o Conferir instalação
    assert pagina.count("fetch(") == 4
    assert re.findall(r'fetch\("([^"]+)",\{method:"(\w+)"', pagina) == [("/api/parar", "POST"), ("/api/configuracoes", "POST"),
                                                                    ("/api/doctor", "POST")]  # fmt: skip
    assert pagina.count('method:"') == 3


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
        assert "grava só os limites de custo" in primeira and f"http://127.0.0.1:{porta}/" in endereco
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
    r = subprocess.run([NODE, "-e", codigo], capture_output=True, text=True, encoding="utf-8", timeout=30)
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
    assert [(p["n"], p["cor"], p["depois"]) for p in c["portoes"]] == [(1, "ok", 1), (2, "ok", 2), (3, "warn", 5)]
    assert [f["o"]["codigo"] for f in c["fases"]] == [f"O{k}" for k in range(7)]
    assert [f["o"]["tipo"] for f in c["fases"]] == ["parcial", "—", "medido", "medido", "medido", "—", "parcial"]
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


def test_ciclo_agora_esperando_resposta_e_bilhete_de_volta(notas_amostra):
    _estado_json(notas_amostra, "20270310-100000-cccccc", "Fase 22", "2", "esperando resposta",
                 "2027-03-10T10:00:00-03:00", "2027-03-10T10:20:00-03:00")  # fmt: skip
    assert _ciclo(notas_amostra)["agora"]["n"] == 4


def test_ciclo_agora_volta_sem_bilhete_mais_novo_e_revisar(notas):
    (notas / "ponte.md").write_text(VOLTA.format(status="DONE"), encoding="utf-8")
    _placar_falso(notas, ID_FALSO3, "Fase 23", "1", "2027-03-10T09:00:00-03:00", "2027-03-10T09:20:00-03:00", 1.0)
    c = _ciclo(notas)
    assert c["lote"] == {"etapa": "Fase 23", "lote": "1"} and c["agora"]["n"] == 5
    assert [f["cor"] for f in c["fases"]][:5] == ["ok"] * 5
    assert c["status_por_lote"][-1]["DONE"] == 2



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


EDGE_TABELAS = next((p for p in (Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                                 Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")) if p.is_file()), None)  # fmt: skip
if EDGE_TABELAS is not None and shutil.which("node"):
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


@pytest.mark.skipif(EDGE_TABELAS is None or shutil.which("node") is None, reason="sem Edge ou sem Node nesta máquina")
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
    assert [x[0] for x in linhas] == ["Fase 22 · 1", "Fase 22 · 2", "Fase 22 · 3"], linhas
    assert linhas[0][1] == "1" and linhas[1][1] == "—" and "sem a seção STATUS POR ITEM" in linhas[1][2]

def test_ciclo_sem_ponte_md_nem_execucao(tmp_path):
    vazio = tmp_path / "bridge-notes"
    vazio.mkdir()
    c = observa.Observa(vazio, b"").ciclo()
    assert c["lote"] is None and c["agora"]["n"] is None
    assert [p["cor"] for p in c["portoes"]] == ["none", "none", "warn"]
    assert c["lotes_por_etapa"] == [] and c["status_por_lote"] == []
    assert [f["o"]["tipo"] for f in c["fases"]] == ["—"] * 7


def test_rota_api_ciclo(servidor, notas):
    shutil.copy(PONTE_AMOSTRA, notas / "ponte.md")
    status, cab, corpo = pedir(servidor, "GET", "/api/ciclo")
    assert status == 200 and cab["Content-Type"].startswith("application/json")
    assert json.loads(corpo)["lote"] == {"etapa": "Fase 22", "lote": "2"}


def test_pagina_tem_a_aba_ciclo_do_rascunho():
    pagina = observa.PAGINA.read_text(encoding="utf-8")
    for marca in ('id="fluxo"', 'id="tab-lotes"', 'id="tab-status"', 'class="aqui-tag"', "Portão ", 'api("/api/ciclo")'):
        assert marca in pagina, marca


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
        ("Fase 21 · 2", "Fase 21 · 3", 934), ("Fase 21 · 3", "Fase 22 · 1", 42020),
        ("Fase 22 · 1", "Fase 22 · 2", 7950), ("Fase 22 · 2", "Fase 23 · 1", 48288)]  # fmt: skip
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
    assert t["intervalos"][-1] == {"de": "Fase 23 · 1", "para": "Fase 23 · 2", "segundos": 4315}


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
    for marca in ('id="tkpi"', 'id="tlinhas"', 'id="teixo"', 'id="tab-intervalos"', 'api("/api/trilha")', "Intervalo entre lotes"):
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
    [(8, False, "bridge.yaml (custo.teto_lote_usd)", "teto do lote: US$ 8,00 (bridge.yaml, gravado no placar)"),
     (8, True, "bridge.yaml (custo.teto_lote_usd)", "teto do lote: US$ 8,00 (bridge.yaml, gravado no placar) · acima do teto"),
     (None, None, "null: placar regravado pela linha de comando (o teto da época da execução não é conhecido)",
      "teto do lote: — (placar regravado pela linha de comando (o teto da época da execução não é conhecido))"),
     (None, None, "bridge.yaml (custo.teto_lote_usd)",
      "teto do lote: — (o bridge.yaml não tinha teto quando o placar foi gravado)"),
     (None, None, None, "teto do lote: — (o bridge.yaml não tinha teto quando o placar foi gravado)")],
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
