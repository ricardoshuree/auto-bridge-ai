"""O cartão Este computador da aba Ciclo (tools-bridge\\observa\\computador.py e a rota /api/desempenho do observa).

Nenhum teste abre a janela de administrador nem muda o Windows: o lançador e a medida são trocados; o que roda o
desempenho.ps1 de verdade usa o powercfg de mentira (como em tests\\install\\test_desempenho.py) e a conferência de
administrador trocada. Por risco: a medida mais nova (a da Sprint ou a feita aqui); o comando fixo, sem nada da
página; o ajuste feito, recusado na janela, sem resultado e o que continua lento (a solução de problemas); o corpo
exato; a Sprint rodando; só deste computador, com Origin; a solução de problemas só lê."""

from __future__ import annotations

import http.client
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "install"))

import computador  # noqa: E402
import observa  # noqa: E402

NO_WINDOWS = pytest.mark.skipif(sys.platform != "win32", reason="só no Windows")


@pytest.fixture()
def arquivos(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTO_BRIDGE_DESEMPENHO_LISTA", str(tmp_path / "ab-local" / "ajustados.txt"))
    monkeypatch.setenv("AUTO_BRIDGE_DESEMPENHO_RESULTADO", str(tmp_path / "ab-local" / "resultado.json"))
    return tmp_path


def _resultado(acao: str, codigo: int = 0, programas: int = 22, falhas: int = 0, motivo=None) -> None:
    arq = computador.arquivo_do_resultado()
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps({"acao": acao, "hora": "2026-12-30T10:00:00-03:00", "codigo": codigo, "programas": programas,
                               "falhas": falhas, "motivo": motivo}), encoding="utf-8")  # fmt: skip


def _esperar(estado: computador.Estado, prazo: float = 10.0) -> dict:
    fim = time.monotonic() + prazo
    while estado.ocupado():
        assert time.monotonic() < fim, estado.op
        time.sleep(0.02)
    return estado.op


MEDIDA_LENTA = {"medido": True, "ponte_s": 5.45, "direto_s": 0.70, "razao": 7.79, "hora": "2026-12-30T09:00:00-03:00"}
MEDIDA_BOA = {"medido": True, "ponte_s": 0.74, "direto_s": 0.72, "razao": 1.03, "hora": "2026-12-30T10:01:00-03:00"}
FIXOS = {"energia": lambda: {"na_tomada": False, "bateria": True, "plano_energia": "Equilibrado"}, "processador": lambda: 78,
         "disco": lambda _p: 212}  # fmt: skip


# ── As partes ────────────────────────────────────────────────────────────────


def test_a_medida_mais_nova_entre_a_da_sprint_e_a_feita_aqui():
    estados = [("a", {"etapa": "Fase 6", "lote": "1", "velocidade": {**MEDIDA_LENTA, "hora": "2026-12-29T10:00:00-03:00"}}),
               ("b", {"etapa": "Fase 6", "lote": "2", "velocidade": MEDIDA_LENTA}), ("c", {"etapa": "Fase 6", "lote": "3"})]  # fmt: skip
    m = computador.medida_do_estado(estados)
    assert m["razao"] == 7.79 and m["sprint"] == ("Fase 6", "2") and m["origem"] == "sprint"
    aqui = {**MEDIDA_BOA, "origem": "observa"}
    assert computador.mais_nova(m, aqui) is aqui and computador.mais_nova(m, None) is m
    assert computador.lenta(m) and not computador.lenta(aqui) and not computador.lenta(None)
    assert computador.medida_do_estado([("x", {"etapa": "F", "lote": "1"})]) is None


def test_o_comando_de_administrador_e_fixo():
    c = computador.comando_admin(Path(r"C:\uma pasta\auto-bridge"), "ajustar")
    assert c[:4] == ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command"]
    assert "-Verb RunAs" in c[4] and "-Wait" in c[4] and "'\"C:\\uma pasta\\auto-bridge\\desempenho.ps1\"','ajustar'" in c[4]
    assert f"exit {computador.RECUSADO}" in c[4]
    with pytest.raises(ValueError):
        computador.comando_admin(Path("."), "medir; Remove-Item x")


def test_a_solucao_de_problemas_so_le_e_explica(arquivos):
    itens = {i["nome"]: i for i in computador.conferir(Path("."), **FIXOS)}
    assert itens["Programas da ponte sem o freio"]["estado"] == "atencao"  # sem a lista do ajuste
    assert itens["Energia"] == {"nome": "Energia", "estado": "atencao", "valor": "na bateria",
                                "dica": "Ligue o computador na tomada e confira de novo."}  # fmt: skip
    assert itens["Plano de energia"]["estado"] == "ok" and itens["Plano de energia"]["valor"] == "Equilibrado"
    assert itens["Processador ocupado por outro programa"]["valor"] == "78% em uso" and itens["Processador ocupado por outro programa"]["estado"] == "atencao"
    assert itens["Espaço livre no disco"]["valor"] == "212 GB" and itens["Espaço livre no disco"]["estado"] == "ok"
    assert itens["Antivírus"]["estado"] == "nao_conferido" and itens["Antivírus"]["valor"] == "não conferido"
    computador.arquivo_da_lista().parent.mkdir(parents=True, exist_ok=True)
    computador.arquivo_da_lista().write_text("\ufeffC:\\a.exe\nC:\\b.exe\n", encoding="utf-8")
    itens = {i["nome"]: i for i in computador.conferir(Path("."), **{**FIXOS, "energia": lambda: {"na_tomada": True, "plano_energia": "Economia de energia"}})}
    assert itens["Programas da ponte sem o freio"]["valor"] == "2 na lista do ajuste" and itens["Energia"]["estado"] == "ok"
    assert itens["Plano de energia"]["estado"] == "atencao"


def _estado(lancar, medir=lambda: MEDIDA_BOA) -> computador.Estado:
    return computador.Estado(Path("."), lancar=lancar, medir=medir, conferir_=lambda raiz: computador.conferir(raiz, **FIXOS))


def test_ajuste_feito_le_o_resultado_e_mede_de_novo(arquivos):
    def lancar(raiz, acao):
        _resultado(acao)
        return 0

    e = _estado(lancar)
    e.iniciar("ajustar", MEDIDA_LENTA)
    op = _esperar(e)
    assert op["etapa"] == "feito" and op["programas"] == 22 and op["falhas"] == 0, op
    assert op["antes"]["razao"] == 7.79 and op["depois"]["razao"] == 1.03 and "problemas" not in op


def test_recusado_na_janela_nada_mudou(arquivos):
    e = _estado(lambda raiz, acao: computador.RECUSADO)
    e.iniciar("ajustar", MEDIDA_LENTA)
    op = _esperar(e)
    assert op["etapa"] == "recusado" and "nada mudou" in op["motivo"] and op["depois"] is None


def test_sem_resultado_novo_nao_diz_que_ajustou(arquivos):
    _resultado("ajustar")  # um resultado antigo, de antes do pedido
    e = _estado(lambda raiz, acao: 0)
    e.iniciar("ajustar", MEDIDA_LENTA)
    op = _esperar(e)
    assert op["etapa"] == "falhou" and "não li o resultado" in op["motivo"], op


def test_continuou_lenta_abre_a_solucao_de_problemas(arquivos):
    def lancar(raiz, acao):
        _resultado(acao, programas=22, falhas=1)
        return 1

    e = _estado(lancar, medir=lambda: MEDIDA_LENTA)
    e.iniciar("ajustar", MEDIDA_LENTA)
    op = _esperar(e)
    assert op["etapa"] == "feito" and op["falhas"] == 1 and len(op["problemas"]) == 6 and e.problemas is op["problemas"], op


@pytest.mark.parametrize("acao", ["ajustar", "desfazer"])
@pytest.mark.parametrize("motivo", ["sem administrador: nada foi mudado", "não achei o powercfg: nada foi mudado"])
def test_nada_foi_mudado_e_falha_com_o_motivo(arquivos, acao, motivo):
    # o desempenho.ps1 grava o total de programas também quando nada mudou: não é "Ajustado" nem "Desfeito"
    medidas = []

    def lancar(raiz, a):
        _resultado(a, codigo=1, programas=22, falhas=0, motivo=motivo)
        return 1

    e = _estado(lancar, medir=lambda: medidas.append(1) or MEDIDA_BOA)
    e.iniciar(acao, MEDIDA_LENTA)
    op = _esperar(e)
    assert op["etapa"] == "falhou" and op["motivo"] == motivo and op["mudaram"] == 0 and op["depois"] is None, op
    assert medidas == []


def test_nada_a_desfazer_com_codigo_0_nao_e_desfeito(arquivos):
    # o desempenho.ps1 grava código 0 com o motivo quando a lista sumiu entre a tela e o clique: não é "Desfeito"
    def lancar(raiz, a):
        _resultado(a, codigo=0, programas=0, falhas=0, motivo="nada a desfazer: não há lista do ajustar")
        return 0

    e = _estado(lancar, medir=lambda: MEDIDA_BOA)
    e.iniciar("desfazer", MEDIDA_LENTA)
    op = _esperar(e)
    assert op["etapa"] == "falhou" and op["motivo"] == "nada a desfazer: não há lista do ajustar" and op["mudaram"] == 0, op


@pytest.mark.parametrize("acao", ["ajustar", "desfazer"])
def test_todos_os_programas_falharam_e_falha(arquivos, acao):
    def lancar(raiz, a):
        _resultado(a, codigo=1, programas=3, falhas=3)
        return 1

    e = _estado(lancar)
    e.iniciar(acao, MEDIDA_LENTA)
    op = _esperar(e)
    assert op["etapa"] == "falhou" and op["motivo"] == "os 3 programas falharam: nada mudou" and op["mudaram"] == 0, op


@pytest.mark.parametrize("acao", ["ajustar", "desfazer"])
def test_falha_em_parte_diz_quantos_mudaram(arquivos, acao):
    def lancar(raiz, a):
        _resultado(a, codigo=1, programas=5, falhas=2)
        return 1

    e = _estado(lancar)
    e.iniciar(acao, MEDIDA_LENTA)
    op = _esperar(e)
    assert op["etapa"] == "feito" and op["mudaram"] == 3 and op["falhas"] == 2 and op["programas"] == 5, op


def test_a_sprint_que_comecou_depois_do_clique_segura_a_janela(arquivos):
    chamadas = []
    e = _estado(lambda raiz, acao: chamadas.append(acao) or 0)
    e.iniciar("ajustar", MEDIDA_LENTA, rodando=lambda: "Fase 6 · Sprint 7")
    op = _esperar(e)
    assert op["etapa"] == "falhou" and "Sprint rodando (Fase 6 · Sprint 7)" in op["motivo"] and chamadas == [], op


def test_uma_operacao_por_vez(arquivos):
    solta = threading.Event()
    e = _estado(lambda raiz, acao: solta.wait(10) and computador.RECUSADO)
    e.iniciar("ajustar", MEDIDA_LENTA)
    assert e.op["etapa"] == "esperando_windows"
    with pytest.raises(ValueError):
        e.iniciar("medir", None)
    solta.set()
    assert _esperar(e)["etapa"] == "recusado"


@NO_WINDOWS
@pytest.mark.skipif(shutil.which("powershell") is None, reason="precisa do Windows PowerShell")
def test_o_desempenho_ps1_de_verdade_com_o_powercfg_de_mentira(arquivos, monkeypatch):
    """A corrente inteira menos a janela de administrador: o observa roda o desempenho.ps1 (aqui sem RunAs, com a
    conferência de administrador trocada e o powercfg de mentira), lê o resultado e mede de novo."""
    from test_desempenho import POWERCFG_DE_MENTIRA

    pc = arquivos / "powercfg.cmd"
    pc.write_text(POWERCFG_DE_MENTIRA, encoding="ascii")
    cfg = arquivos / "claude_desktop_config.json"
    cfg.write_text("{}", encoding="utf-8")
    amb = {**os.environ, "AUTO_BRIDGE_POWERCFG": str(pc), "POWERCFG_LOG": str(arquivos / "chamadas.txt"), "AUTO_BRIDGE_ADMIN": "1",
           "AUTO_BRIDGE_CONFIG_DESKTOP": str(cfg)}  # fmt: skip

    def lancar(raiz, acao):
        assert "System32" not in amb["AUTO_BRIDGE_POWERCFG"]  # nunca o de verdade
        return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(Path(raiz) / "desempenho.ps1"), acao],
                              env=amb, capture_output=True, timeout=180).returncode  # fmt: skip

    e = computador.Estado(RAIZ, lancar=lancar, medir=lambda: MEDIDA_BOA)
    e.iniciar("ajustar", MEDIDA_LENTA)
    op = _esperar(e, 180)
    assert op["etapa"] == "feito" and op["programas"] > 0 and op["falhas"] == 0, op
    assert len(computador.ajustados()) == op["programas"]
    e.iniciar("desfazer", MEDIDA_BOA)
    op = _esperar(e, 180)
    assert op["etapa"] == "feito" and op["acao"] == "desfazer" and computador.ajustados() == [], op


# ── A rota /api/desempenho ───────────────────────────────────────────────────


@pytest.fixture()
def notas(tmp_path):
    pasta = tmp_path / "ab" / "bridge-notes"
    (pasta / "placares").mkdir(parents=True)
    (pasta / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (pasta / "andamento.md").write_text("# Andamento\n", encoding="utf-8")
    return pasta


def _exec(notas: Path, estado: str = "terminado", velocidade: dict | None = MEDIDA_LENTA) -> None:
    pasta = notas / "execucoes" / "20261230-090000-aaaaaa"
    pasta.mkdir(parents=True, exist_ok=True)
    est = {"id": pasta.name, "etapa": "Fase 6", "lote": "7", "estado": estado, "inicio": "2026-12-30T09:00:00-03:00", "pid": 4242}
    if velocidade:
        est["velocidade"] = velocidade
    (pasta / "estado.json").write_text(json.dumps(est), encoding="utf-8")


def test_a_rota_a_situacao_e_o_corpo_exato(notas, arquivos):
    _exec(notas)
    o = observa.Observa(notas, b"", vivo=lambda *a: True)
    o.computador = _estado(lambda raiz, acao: (_resultado(acao), 0)[1])
    d = o.desempenho("127.0.0.1")
    assert d["situacao"] == "lenta" and d["pode_mexer"] and d["medida"]["sprint"] == "Fase 6 · Sprint 7" and d["sprint_rodando"] is None
    assert not o.desempenho("192.168.0.9")["pode_mexer"]  # de outro aparelho: sem botões
    for corpo in (b"x", b"[]", b'{"acao": "formatar"}', b'{"acao": "ajustar", "cmd": "x"}'):
        with pytest.raises(observa.ErroRota) as e:
            o.mexer_desempenho(corpo, "127.0.0.1")
        assert e.value.status == 400, corpo
    if sys.platform == "win32":
        d = o.mexer_desempenho(b'{"acao": "ajustar"}', "127.0.0.1")
        assert d["operacao"]["acao"] == "ajustar"
        assert _esperar(o.computador)["etapa"] == "feito"
        assert o.desempenho("127.0.0.1")["operacao"]["depois"]["razao"] == 1.03


@NO_WINDOWS
def test_com_sprint_rodando_o_ajuste_espera(notas, arquivos):
    _exec(notas, estado="rodando")
    o = observa.Observa(notas, b"", vivo=lambda *a: True)
    chamadas = []
    o.computador = _estado(lambda raiz, acao: chamadas.append(acao) or 0)
    with pytest.raises(observa.ErroRota) as e:
        o.mexer_desempenho(b'{"acao": "ajustar"}', "127.0.0.1")
    assert e.value.status == 409 and "Sprint rodando (Fase 6 · Sprint 7)" in e.value.motivo and chamadas == []
    assert o.desempenho("127.0.0.1")["sprint_rodando"] == "Fase 6 · Sprint 7"
    o.mexer_desempenho(b'{"acao": "medir"}', "127.0.0.1")  # medir pode
    assert _esperar(o.computador)["etapa"] == "feito"


def test_pelo_http_so_deste_computador_com_origin(notas, arquivos):
    _exec(notas)
    o = observa.Observa(notas, b"", vivo=lambda *a: True)
    chamadas = []
    o.computador = _estado(lambda raiz, acao: chamadas.append(acao) or computador.RECUSADO)
    srv = observa.criar_servidor(o, 0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    try:
        def pedir(metodo, corpo=None, cab=None):
            c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
            c.request(metodo, "/api/desempenho", body=corpo, headers=cab or {})
            r = c.getresponse()
            return r.status, json.loads(r.read() or b"{}")

        assert pedir("GET")[0] == 200
        assert pedir("PUT")[0] == 405
        sem_origin = pedir("POST", b'{"acao":"ajustar"}', {"Content-Type": "application/json"})
        assert sem_origin[0] == 403 and chamadas == [], sem_origin
        host = f"127.0.0.1:{srv.server_port}"
        ok = pedir("POST", b'{"acao":"ajustar"}', {"Content-Type": "application/json", "Origin": f"http://{host}"})
        if sys.platform == "win32":
            assert ok[0] == 200, ok
            assert _esperar(o.computador)["etapa"] == "recusado" and chamadas == ["ajustar"]
    finally:
        srv.shutdown()
        srv.server_close()
