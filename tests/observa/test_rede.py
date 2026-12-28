"""observa.py: acesso pela rede (--rede), guarda de Host e de cliente e /api/saude. Teste por risco (segurança): cada recusa, em todas as rotas, com e sem --rede.
Os testes nunca abrem 0.0.0.0 (o modo rede escuta em 127.0.0.1 aqui; a escolha de 0.0.0.0 é conferida
sem abrir a porta) e nunca mexem no firewall."""

from __future__ import annotations

import http.client
import json
import os
import sys
import threading
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))

import observa  # noqa: E402

NOME = "maquina-teste"
IP = "192.168.50.7"
ROTAS = ["/", "/api/placares", "/api/placar/x", "/api/placar/..%2Fsegredo", "/api/etapas/x", "/api/ciclo", "/api/bilhete",
         "/api/trilha", "/api/ao-vivo", "/api/terminal", "/api/terminal?agente=revisor&desde=0", "/api/saude",
         "/nao-existe"]  # fmt: skip
METODOS = ["GET", "POST", "HEAD", "PUT"]


@pytest.fixture(autouse=True)
def maquina(monkeypatch):
    """Nome e IP da máquina falsos (os de verdade mudam com a rede)."""
    estado = {"nome": NOME, "ips": {IP}}
    monkeypatch.setattr(observa, "nome_da_maquina", lambda: estado["nome"])
    monkeypatch.setattr(observa, "ipv4_da_maquina", lambda: set(estado["ips"]))
    return estado


@pytest.fixture()
def notas(tmp_path):
    pasta = tmp_path / "ab" / "bridge-notes"
    (pasta / "placares").mkdir(parents=True)
    (pasta / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (pasta / "andamento.md").write_text("# andamento\n", encoding="utf-8")
    return pasta


def _subir(notas: Path, rede: bool):
    ob = observa.Observa(notas, b"<!DOCTYPE html>", projeto="teste")
    srv = observa.criar_servidor(ob, 0, rede=rede, host="127.0.0.1")
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    return srv


@pytest.fixture()
def local(notas):
    srv = _subir(notas, rede=False)
    yield srv
    srv.shutdown()
    srv.server_close()


@pytest.fixture()
def rede(notas):
    srv = _subir(notas, rede=True)
    yield srv
    srv.shutdown()
    srv.server_close()


def pedir(srv, metodo: str, caminho: str, hosts: list[str] | None = None) -> tuple[int, bytes]:
    """Pedido com os cabeçalhos Host dados (None: o de sempre, 127.0.0.1:<porta>; []: nenhum)."""
    c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
    try:
        c.putrequest(metodo, caminho, skip_host=True, skip_accept_encoding=True)
        for h in [f"127.0.0.1:{srv.server_port}"] if hosts is None else hosts:
            c.putheader("Host", h)
        c.endheaders()
        r = c.getresponse()
        return r.status, r.read()
    finally:
        c.close()


def _normal(status: int) -> bool:
    return status in (200, 400, 404, 405)  # 400 aqui é o do id inválido, conferido abaixo pelo motivo


# ── A função de recusa ───────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("hosts", "cliente", "status"),
    [
        (["127.0.0.1:80"], "127.0.0.1", None),
        (["LOCALHOST:80"], "127.0.0.1", None),
        ([], "127.0.0.1", 400),
        (["127.0.0.1:80", "127.0.0.1:80"], "127.0.0.1", 400),
        (["127.0.0.1"], "127.0.0.1", 421),  # sem a porta
        (["127.0.0.1:81"], "127.0.0.1", 421),  # outra porta
        (["evil.example:80"], "127.0.0.1", 421),
        ([f"{NOME}:80"], "127.0.0.1", 421),  # sem --rede, o nome da máquina é recusado
        ([f"{IP}:80"], "127.0.0.1", 421),
        (["127.0.0.1:80"], "8.8.8.8", 403),
        (["127.0.0.1:80"], "172.32.0.1", 403),
        (["127.0.0.1:80"], "::ffff:8.8.8.8", 403),
        (["127.0.0.1:80"], "::1", 403),
        (["127.0.0.1:80"], "lixo", 403),
    ],
)
def test_recusa_sem_rede(hosts, cliente, status):
    r = observa.recusa(hosts, cliente, 80, observa.hosts_aceitos(False))
    assert (r[0] if r else None) == status


@pytest.mark.parametrize("cliente", ["127.0.0.5", "10.1.2.3", "172.16.0.1", "172.31.255.254", "192.168.0.10",
                                     "169.254.1.1", "::ffff:192.168.1.2"])  # fmt: skip
def test_cliente_de_rede_privada_aceito(cliente):
    assert observa.recusa(["127.0.0.1:80"], cliente, 80, observa.hosts_aceitos(False)) is None


def test_com_rede_aceita_o_nome_e_o_ip_da_maquina():
    aceitos = observa.hosts_aceitos(True)
    for h in (f"{NOME}:80", f"{NOME.upper()}:80", f"{IP}:80", "localhost:80", "127.0.0.1:80"):
        assert observa.recusa([h], "192.168.1.9", 80, aceitos) is None, h
    for h in ("evil.example:80", f"{NOME}.evil.example:80", f"{NOME}:81", "10.9.9.9:80"):
        assert observa.recusa([h], "192.168.1.9", 80, aceitos)[0] == 421, h


# ── Em todas as rotas, sem e com --rede ──────────────────────────────────────


@pytest.mark.parametrize("modo", ["local", "rede"])
@pytest.mark.parametrize("metodo", METODOS)
@pytest.mark.parametrize("rota", ROTAS)
def test_host_desconhecido_ausente_e_repetido_recusados_em_toda_rota(request, modo, metodo, rota):
    srv = request.getfixturevalue(modo)
    p = srv.server_port
    assert pedir(srv, metodo, rota, [f"evil.example:{p}"])[0] == 421
    assert pedir(srv, metodo, rota, [])[0] == 400
    assert pedir(srv, metodo, rota, [f"127.0.0.1:{p}", f"127.0.0.1:{p}"])[0] == 400
    assert pedir(srv, metodo, rota, [f"127.0.0.1:{p + 1}"])[0] == 421
    nome = pedir(srv, metodo, rota, [f"{NOME}:{p}"])[0]
    ip = pedir(srv, metodo, rota, [f"{IP}:{p}"])[0]
    if modo == "local":
        assert (nome, ip) == (421, 421)  # sem --rede, nome e IP da máquina são recusados
    else:
        assert _normal(nome) and _normal(ip)
    status = pedir(srv, metodo, rota)[0]
    assert _normal(status)
    if metodo != "GET":
        assert status == 405


@pytest.mark.parametrize("modo", ["local", "rede"])
@pytest.mark.parametrize("metodo", METODOS)
@pytest.mark.parametrize("rota", ROTAS)
def test_cliente_fora_de_rede_privada_recusado_em_toda_rota(request, monkeypatch, modo, metodo, rota):
    srv = request.getfixturevalue(modo)
    monkeypatch.setattr(observa, "cliente_de_rede_privada", lambda c: False)
    status, corpo = pedir(srv, metodo, rota)
    assert status == 403
    if metodo != "HEAD":
        assert "fora de rede privada" in json.loads(corpo)["erro"]


def test_recusa_nao_le_nada_e_responde_json(local, monkeypatch):
    lidos = []
    monkeypatch.setattr(observa.Fontes, "ler", lambda self, arq: lidos.append(arq))
    status, corpo = pedir(local, "GET", "/api/ao-vivo", [f"evil.example:{local.server_port}"])
    assert status == 421 and "DNS rebinding" in json.loads(corpo)["erro"] and lidos == []


def test_host_conferido_a_cada_pedido(rede, maquina):
    p = rede.server_port
    assert pedir(rede, "GET", "/api/saude", [f"{NOME}:{p}"])[0] == 200
    maquina["nome"], maquina["ips"] = "outro-nome", {"10.0.0.9"}  # a rede mudou (Wi-Fi, VPN)
    assert pedir(rede, "GET", "/api/saude", [f"{NOME}:{p}"])[0] == 421
    assert pedir(rede, "GET", "/api/saude", [f"{IP}:{p}"])[0] == 421
    assert pedir(rede, "GET", "/api/saude", [f"outro-nome:{p}"])[0] == 200
    assert pedir(rede, "GET", "/api/saude", [f"10.0.0.9:{p}"])[0] == 200


# ── /api/saude e a escuta ────────────────────────────────────────────────────


@pytest.mark.parametrize("modo", ["local", "rede"])
def test_api_saude(request, modo):
    srv = request.getfixturevalue(modo)
    status, corpo = pedir(srv, "GET", "/api/saude")
    d = json.loads(corpo)
    assert status == 200 and set(d) == {"app", "projeto", "pid", "iniciado_em", "porta", "rede", "pagina_vista_ha_s"}
    assert (d["app"], d["projeto"], d["pid"], d["porta"], d["rede"]) == (
        "observa", "teste", os.getpid(), srv.server_port, modo == "rede")
    assert d["iniciado_em"][:4] == "2026" or d["iniciado_em"][4] == "-"


def test_escuta_127_sem_rede_e_0_0_0_0_com_rede(notas, monkeypatch):
    enderecos = []

    class Falso:
        server_port = 1234

        def __init__(self, endereco, ob, rede):
            enderecos.append((endereco, rede))

    monkeypatch.setattr(observa, "Servidor", Falso)
    ob = observa.Observa(notas, b"")
    observa.criar_servidor(ob, 1234)
    observa.criar_servidor(ob, 1234, rede=True)
    assert enderecos == [(("127.0.0.1", 1234), False), (("0.0.0.0", 1234), True)]
    assert (ob.porta, ob.rede) == (1234, True)


def test_ip_da_rota_padrao_e_ipv4_sem_127():
    ip = observa.ip_da_rota_padrao()
    assert ip is None or (ip.count(".") == 3 and not ip.startswith("127."))


# ── Há quantos segundos a página pediu /api/ao-vivo desta máquina ──


def _saude(srv) -> dict:
    return json.loads(pedir(srv, "GET", "/api/saude")[1])


@pytest.mark.parametrize("modo", ["local", "rede"])
def test_pagina_vista_so_com_o_ao_vivo_pedido_desta_maquina(request, modo, monkeypatch):
    srv = request.getfixturevalue(modo)
    relogio = {"t": 1000.0}
    monkeypatch.setattr(observa.time, "monotonic", lambda: relogio["t"])
    assert _saude(srv)["pagina_vista_ha_s"] is None  # nunca
    for caminho in ("/", "/api/placares", "/api/saude", "/api/trilha", "/x"):
        pedir(srv, "GET", caminho)
    pedir(srv, "POST", "/api/ao-vivo")
    pedir(srv, "GET", "/api/ao-vivo", hosts=["evil.example:80"])  # recusado: não conta
    assert _saude(srv)["pagina_vista_ha_s"] is None
    assert pedir(srv, "GET", "/api/ao-vivo")[0] == 200
    relogio["t"] += 95.4
    assert _saude(srv)["pagina_vista_ha_s"] == 95
    pedir(srv, "GET", "/api/ao-vivo")
    assert _saude(srv)["pagina_vista_ha_s"] == 0


def test_pagina_vista_de_outro_aparelho_da_rede_nao_conta(notas, maquina, monkeypatch):
    monkeypatch.setattr(observa.time, "monotonic", lambda: 50.0)
    ob = observa.Observa(notas, b"")
    for cliente in ("192.168.1.50", "10.0.0.9", "::1", "x"):
        ob.pagina_vista(cliente)
    assert ob.saude()["pagina_vista_ha_s"] is None
    ob.pagina_vista(IP)  # o IP desta máquina, pela rede
    assert ob.saude()["pagina_vista_ha_s"] == 0
    ob2 = observa.Observa(notas, b"")
    ob2.pagina_vista("127.0.0.5")
    assert ob2.saude()["pagina_vista_ha_s"] == 0



# ── A porta do Host só com algarismos de 0 a 9 ───────────────────────────────


@pytest.mark.parametrize("escrita", ["²", "8²", "٨٠", "８０"])
def test_porta_do_host_so_com_algarismos_de_0_a_9(escrita):
    """O ² passa no isdigit e o int() recusa (antes: erro interno); o ٨٠ e o ８０ o int() lê como 80 (antes:
    aceitos). Agora todos recebem a recusa de uma porta errada."""
    r = observa.recusa([f"127.0.0.1:{escrita}"], "127.0.0.1", 80, observa.hosts_aceitos(False))
    assert r is not None and r[0] == 421 and "sem a porta 80" in r[1]


@pytest.mark.parametrize("modo", ["local", "rede"])
def test_host_com_porta_em_sobrescrito_recusado_pela_rede(request, modo):
    """Pelo HTTP, o cabeçalho chega em latin-1: dos algarismos de fora, só o ¹, o ² e o ³ chegam. Antes, o
    pedido derrubava a conexão sem resposta; agora é 421, com o motivo."""
    srv = request.getfixturevalue(modo)
    for host in ("127.0.0.1:²", f"127.0.0.1:{srv.server_port}³"):
        status, corpo = pedir(srv, "GET", "/api/saude", [host])
        assert status == 421 and "recusado" in corpo.decode("utf-8"), host
    assert pedir(srv, "GET", "/api/saude")[0] == 200
