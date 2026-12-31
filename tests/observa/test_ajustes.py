"""ajustes.py e as rotas /api/configuracoes do observa (leitura, gravação e recusas dos limites de custo).

Teste por risco: tudo em pasta temporária (nunca o bridge.yaml real). Cada recusa deixa o arquivo byte a
byte igual; CRLF e LF; valor com comentário na linha; null; 12, 12.5 e 9999.99; zero, negativo, texto,
booleano e infinito recusados; duas gravações ao mesmo tempo. Mudam o aviso e a
parada automática: o corpo é exatamente {sha256, aviso, parada}, a linha que faltar entra
no fim da seção custo, e um freio_lote_usd (aposentado) que ainda exista no arquivo fica como está, com
número ou com valor inválido."""

from __future__ import annotations

import hashlib
import http.client
import json
import re
import socket
import sys
import threading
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

import ajustes  # noqa: E402
import observa  # noqa: E402

# o do modelo: só lido, copiado para a pasta temporária. Sem o freio (aposentado).
MODELO = _bridge_yaml_amostra()
assert b"freio" not in MODELO and b"\n  teto_lote_usd: 8 " in MODELO
# uma cópia antiga, ainda com o campo aposentado logo abaixo do aviso
COM_FREIO = re.sub(rb"(\n  teto_lote_usd: 8 [^\r\n]*\r?\n)", rb"\g<1>  freio_lote_usd: 12                # antigo\r\n", MODELO, count=1)
assert b"\n  freio_lote_usd: 12 " in COM_FREIO


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _yaml_temp(tmp_path: Path, dados: bytes = MODELO) -> Path:
    raiz = tmp_path / "ab"
    (raiz / "bridge-notes" / "placares").mkdir(parents=True)
    (raiz / "bridge-notes" / "ponte.md").write_text("# ponte\n", encoding="utf-8")
    (raiz / "bridge-notes" / "andamento.md").write_text("# andamento\n", encoding="utf-8")
    arq = raiz / "bridge.yaml"
    arq.write_bytes(dados)
    return arq


MESMA = object()  # a parada que já está no arquivo (os testes do aviso não mexem nela)


def _parada_atual(arq: Path):
    try:
        return ajustes.ler(arq)["parada"]
    except ajustes.ErroAjuste:
        return None


def _pedido(arq: Path, aviso, parada=MESMA) -> dict:
    return {"sha256": _sha(arq.read_bytes()), "aviso": aviso, "parada": _parada_atual(arq) if parada is MESMA else parada}


# ── A troca no texto ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("quebra", ["\r\n", "\n"])
@pytest.mark.parametrize("base", ["modelo", "com_freio"])
@pytest.mark.parametrize(("aviso", "esc_a"), [(12, "12"), (None, "null"), (0.5, "0.5"), (9999.99, "9999.99")])
def test_troca_so_o_aviso_em_crlf_e_lf(tmp_path, quebra, base, aviso, esc_a):
    """Gravação do aviso com e sem o campo aposentado: só a linha do aviso muda; a do freio fica igual."""
    original = (MODELO if base == "modelo" else COM_FREIO).replace(b"\r\n", quebra.encode())
    arq = _yaml_temp(tmp_path, original)
    feito = ajustes.gravar(arq, _pedido(arq, aviso))
    novo = arq.read_bytes()
    assert feito["para"] == {"aviso": aviso, "parada": None} and feito["de"] == {"aviso": 8, "parada": None}
    assert feito["sha256"] == _sha(novo)
    linhas_a, linhas_b = original.split(quebra.encode()), novo.split(quebra.encode())
    assert len(linhas_a) == len(linhas_b)
    if quebra == "\n":
        assert b"\r" not in novo
    else:
        assert novo.count(b"\r\n") == original.count(b"\r\n") and novo.replace(b"\r\n", b"").count(b"\n") == 0
    mudou = [(a, b) for a, b in zip(linhas_a, linhas_b, strict=True) if a != b]
    assert len(mudou) == 1
    a1, b1 = (x.decode() for x in mudou[0])
    assert b1.startswith(f"  teto_lote_usd: {esc_a}")
    # o comentário da linha fica, na mesma coluna quando cabe
    assert a1[a1.index("#"):] == b1[b1.index("#"):]
    if len(esc_a) <= 4:
        assert a1.index("#") == b1.index("#")
    lido = yaml.safe_load(novo.decode())
    assert lido["custo"]["teto_lote_usd"] == aviso
    if base == "com_freio":
        assert lido["custo"]["freio_lote_usd"] == 12 and b"  freio_lote_usd: 12                # antigo" in novo
    else:
        assert "freio_lote_usd" not in lido["custo"] and b"freio" not in novo
    # backup igual ao original, em x_backup\observa\ com o caminho de origem no nome
    backup = Path(feito["backup"])
    assert backup.parent == arq.parent / "x_backup" / "observa" and backup.read_bytes() == original
    assert "bridge.yaml" in backup.name and "ab" in backup.name


@pytest.mark.parametrize("freio", ["doze", "0", "-3", "true", ".inf", "null"])
def test_freio_invalido_no_arquivo_nao_recusa_e_fica_igual(tmp_path, freio):
    """Valor inválido no campo aposentado: a leitura não recusa e a gravação do aviso deixa a linha dele."""
    original = f"projeto:\n  nome: x\ncusto:\n  teto_lote_usd: 8\n  freio_lote_usd: {freio}\n".encode()
    arq = _yaml_temp(tmp_path, original)
    assert ajustes.ler(arq)["aviso"] == 8 and "freio" not in ajustes.ler(arq)
    ajustes.gravar(arq, _pedido(arq, 9))
    assert arq.read_bytes() == original.replace(b"teto_lote_usd: 8", b"teto_lote_usd: 9") + b"  parada_lote_usd: null\n"


def test_bom_e_valor_sem_comentario(tmp_path):
    original = "\ufeffprojeto:\n  nome: x\ncusto:\n  teto_lote_usd: 8\n  freio_lote_usd: 12\n".encode()
    arq = _yaml_temp(tmp_path, original)
    ajustes.gravar(arq, _pedido(arq, 7.25))
    assert arq.read_bytes() == "\ufeffprojeto:\n  nome: x\ncusto:\n  teto_lote_usd: 7.25\n  freio_lote_usd: 12\n  parada_lote_usd: null\n".encode()


def test_campo_ausente_com_a_secao_presente_acrescenta_a_linha(tmp_path):
    original = b"custo:\r\n    teto_onda_usd: null   # outro\r\n\r\nregras_do_dominio:\r\n  - a\r\n"
    arq = _yaml_temp(tmp_path, original)
    ajustes.gravar(arq, _pedido(arq, 8))
    assert arq.read_bytes() == (
        b"custo:\r\n    teto_onda_usd: null   # outro\r\n    teto_lote_usd: 8\r\n    parada_lote_usd: null\r\n"
        b"\r\nregras_do_dominio:\r\n  - a\r\n"
    )


@pytest.mark.parametrize(
    ("texto", "trecho"),
    [
        (b"projeto:\n  nome: x\n", "não tem a seção custo"),
        (b"custo: {teto_lote_usd: 8}\n", "numa linha só"),
        (b"custo:\n  teto_lote_usd: \"8\"\n", "inválido no bridge.yaml: '8' \\(não é um número\\)"),  # valor inválido escrito à mão
        (b"custo:\n  teto_lote_usd:\n    8\n", "não dá para trocar"),
        (b"custo:\n  teto_lote_usd: 8\n  teto_lote_usd: 9\n", "mais de uma vez"),
        (b"custo:\n  teto_lote_usd: 8 9\n", "inválido no bridge.yaml: '8 9'"),  # valor inválido escrito à mão
        (b"outro:\n  teto_lote_usd: 1\ncusto:\n  teto_lote_usd: 8\n", "não dá para trocar"),
        (b"custo:\n  teto_onda_usd: 8", "sem quebra de linha"),  # o aviso falta e não há onde pôr a linha
    ],
)
def test_formato_inseguro_recusa_sem_gravar(tmp_path, texto, trecho):
    arq = _yaml_temp(tmp_path, texto)
    with pytest.raises(ajustes.ErroAjuste, match=trecho) as e:
        ajustes.gravar(arq, _pedido(arq, 9))
    assert e.value.status == 422 and arq.read_bytes() == texto
    assert not (arq.parent / "x_backup").exists()


@pytest.mark.parametrize("valor", [12, 12.5, 9999.99, 0.01, None])
def test_valores_aceitos(valor):
    assert ajustes.valor_valido("aviso", valor) == valor


@pytest.mark.parametrize("valor", [0, -1, -0.5, "12", True, False, 10000, 9999.991, 12.345, float("inf"), float("nan"), [12], {}])
def test_valores_recusados(valor):
    with pytest.raises(ajustes.ErroAjuste) as e:
        ajustes.valor_valido("aviso", valor)
    assert e.value.status == 400


@pytest.mark.parametrize(
    "corpo",
    [b"nada", b"[]", b'{"aviso": 1}', b'{"sha256": "' + b"a" * 64 + b'", "aviso": 1, "x": 1}',
     b'{"sha256": "' + b"a" * 64 + b'", "aviso": 1, "freio": 2}', b'{"sha256": "' + b"a" * 64 + b'", "aviso": 1, "freio": null}',
     b'{"sha256": "' + b"a" * 64 + b'", "freio": 2}',
     b'{"sha256": "abc", "aviso": 1}', b'{"sha256": "' + b"a" * 64 + b'", "aviso": Infinity}',
     b'{"sha256": "' + b"a" * 64 + b'", "aviso": NaN}', b"\xff\xfe"],
)
def test_corpo_invalido_e_400(corpo):
    with pytest.raises(ajustes.ErroAjuste) as e:
        ajustes.pedido_valido(corpo)
    assert e.value.status == 400


def test_corpo_exato_sha256_aviso_e_parada():
    sha = "a" * 64
    assert ajustes.pedido_valido(json.dumps({"sha256": sha, "aviso": 9, "parada": 12}).encode()) == {"sha256": sha, "aviso": 9, "parada": 12}
    assert ajustes.pedido_valido(json.dumps({"sha256": sha, "aviso": None, "parada": None}).encode())["parada"] is None
    for corpo in ({"sha256": sha, "aviso": 9}, {"sha256": sha, "parada": 9}, {"sha256": sha, "aviso": 9, "parada": 9, "freio": None}):
        with pytest.raises(ajustes.ErroAjuste, match="campos esperados: sha256, aviso e parada"):
            ajustes.pedido_valido(json.dumps(corpo).encode())


def test_sha256_diferente_e_409_sem_gravar(tmp_path):
    arq = _yaml_temp(tmp_path)
    with pytest.raises(ajustes.ErroAjuste) as e:
        ajustes.gravar(arq, {"sha256": "0" * 64, "aviso": 9, "parada": None})
    assert e.value.status == 409 and arq.read_bytes() == MODELO


def test_backup_que_falha_nao_grava(tmp_path):
    arq = _yaml_temp(tmp_path)
    (arq.parent / "x_backup").write_text("um arquivo no lugar da pasta", encoding="utf-8")
    with pytest.raises(ajustes.ErroAjuste, match="backup"):
        ajustes.gravar(arq, _pedido(arq, 9))
    assert arq.read_bytes() == MODELO


def test_backup_com_o_relogio_parado_ganha_um_numero_e_o_anterior_fica(tmp_path, monkeypatch):
    """O relógio repete o carimbo (parado aqui): o segundo backup ganha um número, sem perder nem trocar o primeiro."""
    import datetime as dt

    class Parado(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 27, 6, 30, 0, 123456)

    monkeypatch.setattr(ajustes, "datetime", Parado)
    arq = _yaml_temp(tmp_path)
    primeiro = ajustes.gravar(arq, _pedido(arq, 9))["backup"]
    depois_do_primeiro = arq.read_bytes()
    segundo = ajustes.gravar(arq, _pedido(arq, 10))["backup"]
    terceiro = ajustes.gravar(arq, _pedido(arq, 11))["backup"]
    assert primeiro.endswith(".20261227-063000-123456"), primeiro
    assert segundo == primeiro + "-2" and terceiro == primeiro + "-3", (primeiro, segundo, terceiro)
    assert Path(primeiro).read_bytes() == MODELO and Path(segundo).read_bytes() == depois_do_primeiro
    assert len(list((arq.parent / "x_backup" / "observa").iterdir())) == 3


def test_conferencia_cancela_se_outra_linha_mudar(tmp_path, monkeypatch):
    arq = _yaml_temp(tmp_path)
    troca = ajustes.trocar
    monkeypatch.setattr(ajustes, "trocar", lambda t, n: troca(t, n).replace("porta_observa: 8701", "porta_observa: 8702"))
    with pytest.raises(ajustes.ErroAjuste, match="conferência"):
        ajustes.gravar(arq, _pedido(arq, 9))
    assert arq.read_bytes() == MODELO and not (arq.parent / "x_backup").exists()


def test_duas_gravacoes_ao_mesmo_tempo(tmp_path, monkeypatch):
    """As duas leram o mesmo sha256: uma grava, a outra recebe 409; o arquivo fica inteiro e válido."""
    arq = _yaml_temp(tmp_path, COM_FREIO)
    sha = _sha(COM_FREIO)
    lento = ajustes.conferir

    def conferir_devagar(*a):
        threading.Event().wait(0.2)  # a segunda chega enquanto a primeira grava
        return lento(*a)

    monkeypatch.setattr(ajustes, "conferir", conferir_devagar)
    saidas: list = []

    def grava(aviso):
        try:
            saidas.append(ajustes.gravar(arq, {"sha256": sha, "aviso": aviso, "parada": None}))
        except ajustes.ErroAjuste as e:
            saidas.append(e.status)

    ts = [threading.Thread(target=grava, args=(v,)) for v in (5, 6)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert sorted(x if isinstance(x, int) else 200 for x in saidas) == [200, 409]
    lido = yaml.safe_load(arq.read_text(encoding="utf-8"))
    assert lido["custo"]["freio_lote_usd"] == 12 and lido["custo"]["teto_lote_usd"] in (5, 6)


# ── As rotas, com o servidor de verdade (bridge.yaml temporário) ─────────────


@pytest.fixture()
def srv(tmp_path):
    arq = _yaml_temp(tmp_path)
    ob = observa.Observa(arq.parent / "bridge-notes", b"<!DOCTYPE html>", bridge_yaml=arq)
    s = observa.criar_servidor(ob, 0)
    threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    s.arq = arq
    yield s
    s.shutdown()
    s.server_close()


def _pedir(s, metodo, caminho, corpo: bytes | None = None, cab: dict | None = None):
    c = http.client.HTTPConnection(observa.HOST, s.server_port, timeout=10)
    try:
        c.request(metodo, caminho, body=corpo, headers=cab or {})
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()


def _cab(s, **extra) -> dict:
    return {"Origin": f"http://127.0.0.1:{s.server_port}", "Content-Type": "application/json", **extra}


def _corpo(s, aviso=9, parada=MESMA) -> bytes:
    return json.dumps(_pedido(s.arq, aviso, parada)).encode()


def test_get_configuracoes(srv):
    status, _, corpo = _pedir(srv, "GET", "/api/configuracoes")
    d = json.loads(corpo)
    assert status == 200 and d["aviso"] == 8 and "freio" not in d and d["sha256"] == _sha(MODELO)
    assert d["parada"] is None and d["parada_ausente"] is False
    assert d["pode_salvar"] is True and d["lote_rodando"] is None and d["lotes"] == []
    campos = {x["campo"]: x["valor"] for x in d["consulta"]}
    assert campos["Porta desta página"] == "8701" and campos["Regras do domínio"] == "1 regra"
    assert campos["Tempo máximo dos testes"] == "590 s" and campos["Porta do app do projeto"] == "não tem"


def test_get_com_bridge_yaml_invalido_da_o_motivo(srv):
    srv.arq.write_bytes(b"custo: [\n")
    status, _, corpo = _pedir(srv, "GET", "/api/configuracoes")
    assert status == 500 and "inválido" in json.loads(corpo)["erro"]


# Teste por risco: limite escrito à mão com valor inválido. Antes, o
# texto aparecia como desligado e zero ou negativo como valor; agora a rota responde 422 com o campo, o
# valor e "corrija no bridge.yaml", e a gravação também recusa (o arquivo fica igual).
INVALIDOS = [("doze", "'doze'", "não é um número"), ("true", "True", "é um booleano"),
             ("0", "0", "maior que zero"), ("-3", "-3", "maior que zero"), (".inf", "inf", "não é um número finito")]  # fmt: skip


def _com_limites(srv, aviso: str | None, freio: str | None = None) -> None:
    linhas = [f"  teto_lote_usd: {aviso}" if aviso is not None else "", f"  freio_lote_usd: {freio}" if freio is not None else ""]
    base = MODELO.decode("utf-8").replace("\r\n", "\n").split("custo:")[0]
    srv.arq.write_text(base + "custo:\n" + "\n".join(x for x in linhas if x) + "\n", encoding="utf-8")


@pytest.mark.parametrize(("escrito", "mostrado", "motivo"), INVALIDOS, ids=[x[0] for x in INVALIDOS])
def test_aviso_invalido_no_arquivo_e_erro_com_o_campo_e_o_valor(srv, escrito, mostrado, motivo):
    _com_limites(srv, escrito)
    antes = srv.arq.read_bytes()
    status, _, corpo = _pedir(srv, "GET", "/api/configuracoes")
    erro = json.loads(corpo)["erro"]
    assert status == 422 and "custo.teto_lote_usd" in erro and mostrado in erro and motivo in erro
    assert "corrija no bridge.yaml" in erro.lower()
    status, _, corpo = _pedir(srv, "POST", "/api/configuracoes", _corpo(srv), _cab(srv))
    assert status == 422 and "custo.teto_lote_usd" in json.loads(corpo)["erro"] and srv.arq.read_bytes() == antes


@pytest.mark.parametrize(("escrito", "mostrado", "motivo"), INVALIDOS, ids=[x[0] for x in INVALIDOS])
def test_freio_invalido_no_arquivo_nao_e_erro(srv, escrito, mostrado, motivo):
    _com_limites(srv, "8", escrito)
    status, _, corpo = _pedir(srv, "GET", "/api/configuracoes")
    assert status == 200 and json.loads(corpo)["aviso"] == 8
    status, _, corpo = _pedir(srv, "POST", "/api/configuracoes", _corpo(srv, 9), _cab(srv))
    assert status == 200, corpo
    assert f"  freio_lote_usd: {escrito}\n" in srv.arq.read_text(encoding="utf-8")


@pytest.mark.parametrize(("aviso", "freio", "esperado"), [
    ("null", "null", None), (None, None, None), ("null", None, None), (None, "12", None), ("8", "12", 8), ("8", None, 8),
])  # fmt: skip
def test_aviso_null_ou_ausente(srv, aviso, freio, esperado):
    _com_limites(srv, aviso, freio)
    status, _, corpo = _pedir(srv, "GET", "/api/configuracoes")
    d = json.loads(corpo)
    assert status == 200 and d["aviso"] == esperado and "freio" not in d and "freio_ausente" not in d
    assert d["aviso_ausente"] is (aviso is None) and d["parada"] is None and d["parada_ausente"] is True


def test_post_grava_e_o_get_mostra(srv):
    status, _, corpo = _pedir(srv, "POST", "/api/configuracoes", _corpo(srv, 9.5), _cab(srv))
    assert status == 200, corpo
    d = json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])
    assert d["aviso"] == 9.5 and d["sha256"] == json.loads(corpo)["sha256"]


def test_post_com_freio_no_corpo_e_400_sem_gravar(srv):
    for corpo in ({"aviso": 9, "freio": 10}, {"aviso": 9, "freio": None}, {"freio": 10}):
        corpo = json.dumps({"sha256": _sha(srv.arq.read_bytes()), **corpo}).encode()
        status, _, resposta = _pedir(srv, "POST", "/api/configuracoes", corpo, _cab(srv))
        assert status == 400 and "sha256, aviso e parada" in json.loads(resposta)["erro"]
        assert srv.arq.read_bytes() == MODELO


def _recusas(s):
    porta = s.server_port
    ok = _corpo(s)
    return [
        (403, {"Content-Type": "application/json"}, ok),  # sem Origin
        (403, _cab(s, Origin="http://site-qualquer.example"), ok),
        (403, _cab(s, Origin=f"http://localhost:{porta}"), ok),  # Host pedido é 127.0.0.1
        (403, _cab(s, Origin="null"), ok),
        (415, _cab(s, **{"Content-Type": "text/plain"}), ok),
        (415, _cab(s, **{"Content-Type": "application/x-www-form-urlencoded"}), ok),
        (413, _cab(s), b"{" + b" " * 5000 + b"}"),
        (400, _cab(s), b"{nada"),
        (400, _cab(s), json.dumps({"sha256": _sha(s.arq.read_bytes()), "aviso": 0, "parada": None}).encode()),
        (400, _cab(s), json.dumps({"sha256": _sha(s.arq.read_bytes()), "aviso": -1, "parada": None}).encode()),
        (400, _cab(s), json.dumps({"sha256": _sha(s.arq.read_bytes()), "aviso": "9", "parada": None}).encode()),
        (400, _cab(s), json.dumps({"sha256": _sha(s.arq.read_bytes()), "aviso": True, "parada": None}).encode()),
        (400, _cab(s), ok.replace(b'"aviso": 9', b'"aviso": Infinity')),
        (409, _cab(s), json.dumps({"sha256": "1" * 64, "aviso": 9, "parada": None}).encode()),
        (400, _cab(s), json.dumps({"sha256": _sha(s.arq.read_bytes()), "aviso": 9}).encode()),  # sem a parada
        (400, _cab(s), json.dumps({"sha256": _sha(s.arq.read_bytes()), "parada": 9}).encode()),  # sem o aviso
        (400, _cab(s), json.dumps({"sha256": _sha(s.arq.read_bytes()), "aviso": 9, "parada": 0}).encode()),
        (400, _cab(s), json.dumps({"sha256": _sha(s.arq.read_bytes()), "aviso": 9, "parada": ""}).encode()),
        (400, _cab(s), json.dumps({"sha256": _sha(s.arq.read_bytes()), "aviso": 9, "parada": "10"}).encode()),
        (400, _cab(s), json.dumps({"sha256": _sha(s.arq.read_bytes()), "aviso": 9, "parada": -2}).encode()),
        (400, _cab(s), json.dumps({"sha256": _sha(s.arq.read_bytes()), "aviso": 9, "parada": 10.555}).encode()),
    ]


def test_cada_recusa_deixa_o_arquivo_igual(srv):
    for esperado, cab, corpo in _recusas(srv):
        status, _, resposta = _pedir(srv, "POST", "/api/configuracoes", corpo, cab)
        assert status == esperado, (esperado, cab, resposta)
        assert json.loads(resposta)["erro"]
        assert srv.arq.read_bytes() == MODELO
    assert not (srv.arq.parent / "x_backup").exists()


def test_corpo_sem_tamanho_e_413(srv):
    with socket.create_connection((observa.HOST, srv.server_port), timeout=10) as c:
        c.sendall(
            f"POST /api/configuracoes HTTP/1.1\r\nHost: 127.0.0.1:{srv.server_port}\r\n"
            f"Origin: http://127.0.0.1:{srv.server_port}\r\nContent-Type: application/json\r\n"
            "Transfer-Encoding: chunked\r\n\r\n0\r\n\r\n".encode()
        )
        resposta = c.recv(4096).decode()
    assert resposta.startswith("HTTP/1.0 413") and srv.arq.read_bytes() == MODELO


def test_cliente_de_outro_aparelho_ve_sem_salvar_e_post_e_403(srv, monkeypatch):
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    d = json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])
    assert d["pode_salvar"] is False and d["aviso"] == 8
    status, _, _ = _pedir(srv, "POST", "/api/configuracoes", _corpo(srv), _cab(srv))
    assert status == 403 and srv.arq.read_bytes() == MODELO


@pytest.mark.parametrize("metodo", ["PUT", "DELETE", "PATCH", "HEAD", "OPTIONS", "FOO"])
def test_outro_metodo_na_rota_e_405(srv, metodo):
    status, cab, _ = _pedir(srv, metodo, "/api/configuracoes", None, _cab(srv))
    assert status == 405 and cab["Allow"] == "GET, POST" and srv.arq.read_bytes() == MODELO


@pytest.mark.parametrize("caminho", ["/", "/api/placares", "/api/configuracoes/", "/api/configuracoes/x", "/x"])
def test_post_em_outra_rota_e_405(srv, caminho):
    status, cab, _ = _pedir(srv, "POST", caminho, _corpo(srv), _cab(srv))
    assert status == 405 and cab["Allow"] == "GET" and srv.arq.read_bytes() == MODELO


def test_post_com_host_estranho_cai_na_guarda_antes(srv):
    status, _, _ = _pedir(srv, "POST", "/api/configuracoes", _corpo(srv),
                          {**_cab(srv, Origin="http://evil.example:1"), "Host": "evil.example:1"})  # fmt: skip
    assert status == 421 and srv.arq.read_bytes() == MODELO


def test_lote_rodando_sem_freio(srv):
    notas = srv.arq.parent / "bridge-notes"
    pasta = notas / "execucoes" / "20991231-000000-abc123"
    pasta.mkdir(parents=True)
    estado = {"id": pasta.name, "estado": "rodando", "pid": 1, "etapa": "Fase 9", "lote": "1",
              "limites_lote": {"teto_lote_usd": 8, "freio_lote_usd": 12}}  # fmt: skip
    (pasta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    srv.observa.vivo = lambda pid: True
    d = json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])
    base = {"id": pasta.name, "etapa": "Fase 9", "lote": "1", "limites_conhecidos": True}
    assert d["lote_rodando"] == {**base, "aviso": 8, "parada": None}  # o freio antigo não aparece
    estado["limites_lote"] = {"teto_lote_usd": 8, "parada_lote_usd": 10}
    (pasta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    d = json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])
    assert d["lote_rodando"] == {**base, "aviso": 8, "parada": 10}
    del estado["limites_lote"]  # execução de antes dos limites do começo
    (pasta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    d = json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])
    assert d["lote_rodando"] == {**base, "limites_conhecidos": False, "aviso": None, "parada": None}


# ── Parada automática ────────────────────────────────────────────────────────
# Teste por risco (grava arquivo do dono): ligar, desligar, valor vazio e inválido, linha ausente, CRLF e
# LF, comentário que fica, recusas. Sempre em pasta temporária.

SEM_PARADA = re.sub(rb"\n  parada_lote_usd:[^\r\n]*\r?\n", b"\n", MODELO, count=1)
assert b"parada" not in SEM_PARADA and len(SEM_PARADA) < len(MODELO)


@pytest.mark.parametrize("quebra", ["\r\n", "\n"])
def test_ligar_e_desligar_mexe_so_na_linha_da_parada_e_o_comentario_fica(tmp_path, quebra):
    original = MODELO.replace(b"\r\n", quebra.encode())
    arq = _yaml_temp(tmp_path, original)
    feito = ajustes.gravar(arq, _pedido(arq, 8, 10))
    ligado = arq.read_bytes()
    assert feito["de"] == {"aviso": 8, "parada": None} and feito["para"] == {"aviso": 8, "parada": 10}
    mudou = [(a, b) for a, b in zip(original.split(quebra.encode()), ligado.split(quebra.encode()), strict=True) if a != b]
    assert len(mudou) == 1
    a1, b1 = (x.decode() for x in mudou[0])
    assert b1.startswith("  parada_lote_usd: 10 ") and a1[a1.index("#"):] == b1[b1.index("#"):]
    assert a1.index("#") == b1.index("#")  # a mesma coluna
    assert (b"\r" in ligado) == (quebra == "\r\n") and ligado.count(b"\n") == original.count(b"\n")
    assert ajustes.ler(arq)["parada"] == 10
    ajustes.gravar(arq, _pedido(arq, 8, None))  # desligar volta ao arquivo de antes, byte a byte
    assert arq.read_bytes() == original
    ajustes.gravar(arq, _pedido(arq, 8, 12.5))
    assert yaml.safe_load(arq.read_bytes().decode())["custo"]["parada_lote_usd"] == 12.5


@pytest.mark.parametrize("quebra", ["\r\n", "\n"])
def test_linha_ausente_entra_no_fim_da_secao_custo(tmp_path, quebra):
    original = SEM_PARADA.replace(b"\r\n", quebra.encode())
    arq = _yaml_temp(tmp_path, original)
    assert ajustes.ler(arq)["parada_ausente"] is True and ajustes.ler(arq)["parada"] is None
    ajustes.gravar(arq, _pedido(arq, 8, 10))
    novo = arq.read_bytes()
    linhas_a, linhas_b = original.split(quebra.encode()), novo.split(quebra.encode())
    assert len(linhas_b) == len(linhas_a) + 1
    i = linhas_b.index(b"  parada_lote_usd: 10")
    assert linhas_b[i - 1].startswith(b"  teto_onda_usd:") and linhas_b[i + 1] == b"regras_do_dominio:              # a lista \"nunca se corta\" do projeto, escrita pelo Product Owner"
    assert linhas_b[:i] + linhas_b[i + 1:] == linhas_a
    assert (b"\r" in novo) == (quebra == "\r\n")


def test_parada_menor_ou_igual_ao_aviso_e_aceita(tmp_path):
    arq = _yaml_temp(tmp_path)
    for parada in (8, 3):
        ajustes.gravar(arq, _pedido(arq, 8, parada))
        assert ajustes.ler(arq)["parada"] == parada


def test_freio_aposentado_fica_ao_ligar_a_parada(tmp_path):
    arq = _yaml_temp(tmp_path, COM_FREIO)
    ajustes.gravar(arq, _pedido(arq, 8, 10))
    novo = arq.read_bytes()
    assert b"  freio_lote_usd: 12                # antigo" in novo
    assert yaml.safe_load(novo.decode())["custo"] == {**yaml.safe_load(COM_FREIO.decode())["custo"], "parada_lote_usd": 10}


@pytest.mark.parametrize("valor", ["", "10", 0, -1, 10000, 10.555, True, [10], float("inf")])
def test_parada_com_valor_vazio_ou_invalido_e_400_sem_gravar(tmp_path, valor):
    arq = _yaml_temp(tmp_path)
    corpo = json.dumps({"sha256": _sha(MODELO), "aviso": 8, "parada": valor}).encode()
    with pytest.raises(ajustes.ErroAjuste) as e:
        ajustes.gravar(arq, ajustes.pedido_valido(corpo))
    assert e.value.status == 400 and arq.read_bytes() == MODELO
    assert "parada" in e.value.motivo or "Infinity" in e.value.motivo


@pytest.mark.parametrize(("escrito", "mostrado", "motivo"), INVALIDOS, ids=[x[0] for x in INVALIDOS])
def test_parada_invalida_no_arquivo_e_422_com_o_campo(srv, escrito, mostrado, motivo):
    base = MODELO.decode("utf-8").replace("\r\n", "\n").split("custo:")[0]
    srv.arq.write_text(base + f"custo:\n  teto_lote_usd: 8\n  parada_lote_usd: {escrito}\n", encoding="utf-8")
    antes = srv.arq.read_bytes()
    status, _, corpo = _pedir(srv, "GET", "/api/configuracoes")
    erro = json.loads(corpo)["erro"]
    assert status == 422 and "custo.parada_lote_usd" in erro and mostrado in erro and motivo in erro
    corpo = json.dumps({"sha256": _sha(antes), "aviso": 8, "parada": 10}).encode()
    status, _, resposta = _pedir(srv, "POST", "/api/configuracoes", corpo, _cab(srv))
    assert status == 422 and "custo.parada_lote_usd" in json.loads(resposta)["erro"] and srv.arq.read_bytes() == antes


def test_post_liga_a_parada_e_o_get_mostra(srv):
    status, _, corpo = _pedir(srv, "POST", "/api/configuracoes", _corpo(srv, 8, 10), _cab(srv))
    assert status == 200, corpo
    assert json.loads(corpo)["para"] == {"aviso": 8, "parada": 10}
    d = json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])
    assert d["parada"] == 10 and d["aviso"] == 8 and d["sha256"] == json.loads(corpo)["sha256"]
    status, _, corpo = _pedir(srv, "POST", "/api/configuracoes", _corpo(srv, 8, None), _cab(srv))
    assert status == 200 and srv.arq.read_bytes() == MODELO


# ── O tamanho do corpo só com algarismos de 0 a 9 ────────────────────────────


@pytest.mark.parametrize("rota", ["/api/configuracoes", "/api/parar", "/api/doctor"])
@pytest.mark.parametrize("tamanho", ["²", "1²", "³"])
def test_tamanho_com_algarismo_de_fora_e_413(srv, rota, tamanho):
    """Content-Length com ² passa no isdigit e o int() recusa: antes, erro interno e a conexão caía sem
    resposta; agora, a recusa do corpo sem tamanho, nas três gravações."""
    with socket.create_connection((observa.HOST, srv.server_port), timeout=10) as c:
        c.sendall(
            f"POST {rota} HTTP/1.1\r\nHost: 127.0.0.1:{srv.server_port}\r\n"
            f"Origin: http://127.0.0.1:{srv.server_port}\r\nContent-Type: application/json\r\n"
            f"Content-Length: {tamanho}\r\n\r\n{{}}".encode("latin-1")
        )
        resposta = b"".join(iter(lambda: c.recv(4096), b"")).decode("utf-8", "replace")  # até o servidor fechar
    assert resposta.startswith("HTTP/1.0 413") and "sem tamanho" in resposta, resposta[:200]
    assert srv.arq.read_bytes() == MODELO


# ── Os ajudantes: tester, revisor, fila e autonomia ─────────────────────────

AJ = {"tester": True, "revisor": True, "fila": True, "autonomia": True}


def _pedido_aj(arq: Path, **mudar) -> dict:
    return {"sha256": _sha(arq.read_bytes()), **AJ, **mudar}


def _linhas_diferentes(antes: bytes, depois: bytes) -> list[tuple[bytes, bytes]]:
    a, d = antes.splitlines(keepends=True), depois.splitlines(keepends=True)
    assert len(a) == len(d)
    return [(x, y) for x, y in zip(a, d) if x != y]


def test_ajudantes_lidos_do_modelo(tmp_path):
    aj = ajustes.ler(_yaml_temp(tmp_path))["ajudantes"]
    assert aj["valores"] == AJ and aj["ausentes"] == [] and aj["erro"] is None and aj["tester_nao_liga"] is None
    assert aj["comando_testes"].endswith("partes (execucao.partes_testes)")


@pytest.mark.parametrize("quebra", ["\r\n", "\n"])
def test_desligar_troca_so_o_valor_e_o_comentario_fica(tmp_path, quebra):
    base = MODELO.replace(b"\r\n", quebra.encode())
    arq = _yaml_temp(tmp_path, base)
    feito = ajustes.gravar(arq, _pedido_aj(arq, tester=False, fila=False))
    depois = arq.read_bytes()
    trocas = _linhas_diferentes(base, depois)
    assert [x.split(b":")[0] for x, _ in trocas] == [b"tester", b"fila"]
    for x, y in trocas:  # só o valor: o comentário na mesma coluna, o fim de linha igual
        assert y.replace(b"false", b"true ", 1) == x
    assert feito["de"] == AJ and feito["para"] == {**AJ, "tester": False, "fila": False}
    assert feito["campos"] == {k: k for k in ajustes.AJUDANTES} and Path(feito["backup"]).read_bytes() == base
    assert ajustes.ler(arq)["ajudantes"]["valores"] == {**AJ, "tester": False, "fila": False}
    ajustes.gravar(arq, _pedido_aj(arq))  # ligar de novo volta ao arquivo de antes, byte a byte
    assert arq.read_bytes() == base


def test_nada_mudou_nada_gravado_e_sem_backup(tmp_path):
    arq = _yaml_temp(tmp_path)
    feito = ajustes.gravar(arq, _pedido_aj(arq))
    assert feito["backup"] is None and arq.read_bytes() == MODELO and feito["sha256"] == _sha(MODELO)
    assert not (arq.parent / "x_backup").exists()


def _sem_ajudantes(base: bytes, *tirar: str) -> bytes:
    """Uma cópia instalada antes: sem as linhas de alguns ajudantes (e as de comentário de baixo delas)."""
    for campo in tirar:
        base = re.sub(rb"(?m)^" + campo.encode() + rb":[^\n]*\n(?:[ \t]+#[^\n]*\n)*", b"", base, count=1)
    return base


@pytest.mark.parametrize("quebra", ["\r\n", "\n"])
def test_campo_ausente_pedido_true_entra_no_lugar_do_modelo(tmp_path, quebra):
    base = _sem_ajudantes(MODELO.replace(b"\r\n", quebra.encode()), "revisor", "fila")
    arq = _yaml_temp(tmp_path, base)
    aj = ajustes.ler(arq)["ajudantes"]
    assert aj["ausentes"] == ["revisor", "fila"] and aj["valores"]["revisor"] is False and aj["valores"]["fila"] is False
    ajustes.gravar(arq, _pedido_aj(arq, fila=False))  # revisor entra; fila ausente pedida false fica ausente
    texto = arq.read_bytes().decode()
    linhas = texto.split(quebra)
    i = next(k for k, x in enumerate(linhas) if x.startswith("tester:"))
    assert linhas[i + 1].lstrip().startswith("#") and linhas[i + 2] == "revisor: true"  # depois do comentário do tester
    assert "\nfila:" not in texto and texto.replace(f"revisor: true{quebra}", "") == base.decode()
    assert quebra == "\n" or "\r\n" in texto and texto.count("\n") == texto.count("\r\n")
    ajustes.gravar(arq, _pedido_aj(arq))  # e a fila entra logo depois do revisor
    linhas = arq.read_bytes().decode().split(quebra)
    j = linhas.index("revisor: true")
    assert linhas[j + 1] == "fila: true"
    assert yaml.safe_load(arq.read_bytes())["kanban"] == yaml.safe_load(MODELO)["kanban"]


def test_sem_nenhum_ajudante_entram_no_fim_da_secao_projeto(tmp_path):
    base = b'projeto:\n  nome: "x"\n  pasta: "."\n\nmcp:\n  servidor: "p"\n'
    arq = _yaml_temp(tmp_path, base)
    ajustes.gravar(arq, {"sha256": _sha(base), "tester": False, "revisor": True, "fila": False, "autonomia": True})
    assert arq.read_bytes() == b'projeto:\n  nome: "x"\n  pasta: "."\nautonomia: true\nrevisor: true\n\nmcp:\n  servidor: "p"\n'


@pytest.mark.parametrize(("escrito", "trecho"), [
    ('"true"', "é um texto"), ("sim", "é um texto"), ("1", "é um número"), ("", "está vazio"), ("null", "está vazio"),
])  # fmt: skip
def test_valor_invalido_a_mao_da_erro_no_bloco_e_recusa_com_o_campo(srv, escrito, trecho):
    base = re.sub(rb"(?m)^fila: true", b"fila: " + escrito.encode(), MODELO, count=1)
    srv.arq.write_bytes(base)
    d = json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])  # a aba abre; o custo segue
    assert d["aviso"] == 8 and d["ajudantes"]["erro"].startswith("fila inválido no bridge.yaml") and trecho in d["ajudantes"]["erro"]
    assert "este bloco não salva" in d["ajudantes"]["erro"]
    status, _, corpo = _pedir(srv, "POST", "/api/configuracoes", json.dumps(_pedido_aj(srv.arq, fila=False)).encode(), _cab(srv))
    assert status == 422 and "fila inválido" in json.loads(corpo)["erro"] and srv.arq.read_bytes() == base


@pytest.mark.parametrize(("linha", "status"), [
    (b"tester: yes", 422),  # o YAML lê true, mas o texto não é true nem false: troque à mão
    (b"tester: true\r\ntester: true", 422),  # repetido
    (b"tester : true", 422),  # fora do formato
])  # fmt: skip
def test_formato_que_nao_da_para_trocar_e_recusado_sem_gravar(tmp_path, linha, status):
    base = re.sub(rb"(?m)^tester: true", linha, MODELO, count=1)
    arq = _yaml_temp(tmp_path, base)
    with pytest.raises(ajustes.ErroAjuste) as e:
        ajustes.gravar(arq, _pedido_aj(arq, tester=False))
    assert e.value.status == status and "troque à mão" in e.value.motivo and arq.read_bytes() == base


def _sem_comando(base: bytes) -> bytes:
    """Sem execucao.comando_testes nem partes_testes: o tester não tem o que rodar."""
    base = re.sub(rb"(?m)^  comando_testes:[^\n]*\n", b"", base, count=1)
    return re.sub(rb"(?m)^  partes_testes:[^\n]*\n(?:    - [^\n]*\n)*", b"", base, count=1)


def test_sem_comando_de_testes_o_tester_nao_liga(tmp_path):
    base = _sem_comando(re.sub(rb"(?m)^tester: true ", b"tester: false", MODELO, count=1))
    arq = _yaml_temp(tmp_path, base)
    aj = ajustes.ler(arq)["ajudantes"]
    assert aj["tester_nao_liga"] == ajustes.TXT_SEM_COMANDO and aj["comando_testes"] is None
    with pytest.raises(ajustes.ErroAjuste) as e:
        ajustes.gravar(arq, _pedido_aj(arq))
    assert e.value.status == 422 and "falta o comando de testes" in e.value.motivo and arq.read_bytes() == base
    ajustes.gravar(arq, _pedido_aj(arq, tester=False, autonomia=False))  # o resto salva
    assert ajustes.ler(arq)["ajudantes"]["valores"] == {**AJ, "tester": False, "autonomia": False}


def test_um_true_que_ja_esta_no_arquivo_sem_comando_fica(tmp_path):
    """Sem comando, o tester true do arquivo vale desligado na ponte (o doctor avisa); salvar outro ajudante não
    mexe na linha dele."""
    base = _sem_comando(MODELO)
    arq = _yaml_temp(tmp_path, base)
    assert ajustes.ler(arq)["ajudantes"]["tester_nao_liga"] == ajustes.TXT_SEM_COMANDO
    ajustes.gravar(arq, _pedido_aj(arq, revisor=False))
    assert [x.split(b":")[0] for x, _ in _linhas_diferentes(base, arq.read_bytes())] == [b"revisor"]


@pytest.mark.parametrize("corpo", [
    {"tester": 1, "revisor": True, "fila": True, "autonomia": True},
    {"tester": None, "revisor": True, "fila": True, "autonomia": True},
    {"tester": "true", "revisor": True, "fila": True, "autonomia": True},
    {"tester": True, "revisor": True, "fila": True},
    {"tester": True, "revisor": True, "fila": True, "autonomia": True, "aviso": 8},
    {"rede": "sim"},
    {"rede": True, "tester": True},
])  # fmt: skip
def test_corpo_dos_ajudantes_e_da_rede_invalido_e_400(corpo):
    with pytest.raises(ajustes.ErroAjuste) as e:
        ajustes.pedido_valido(json.dumps({"sha256": "a" * 64, **corpo}).encode())
    assert e.value.status == 400


def test_ajudantes_sha256_diferente_e_409_e_de_outro_aparelho_403(srv, monkeypatch):
    corpo = json.dumps({**_pedido_aj(srv.arq, tester=False), "sha256": "0" * 64}).encode()
    assert _pedir(srv, "POST", "/api/configuracoes", corpo, _cab(srv))[0] == 409
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    d = json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])
    assert d["pode_salvar"] is False and d["ajudantes"]["valores"] == AJ  # os valores aparecem
    status, _, _ = _pedir(srv, "POST", "/api/configuracoes", json.dumps(_pedido_aj(srv.arq, tester=False)).encode(), _cab(srv))
    assert status == 403 and srv.arq.read_bytes() == MODELO  # e nada muda


def test_post_dos_ajudantes_grava_e_vai_para_o_log(srv, capsys):
    status, _, corpo = _pedir(srv, "POST", "/api/configuracoes", json.dumps(_pedido_aj(srv.arq, revisor=False)).encode(), _cab(srv))
    assert status == 200 and json.loads(corpo)["para"]["revisor"] is False
    assert "gravado revisor: de true para false" in capsys.readouterr().err
    assert "revisor: false" in srv.arq.read_text(encoding="utf-8")


def test_autonomia_vale_na_consulta_seguinte(tmp_path):
    """A autonomia muda na hora: a regra da ponte (configuracao.autonomia) lê o arquivo a cada consulta."""
    import configuracao

    arq = _yaml_temp(tmp_path)
    assert configuracao.autonomia(arq) == (True, None)
    ajustes.gravar(arq, _pedido_aj(arq, autonomia=False))
    assert configuracao.autonomia(arq) == (False, None)


# ── O acesso pela rede (execucao.rede_observa) e a atualização ──────────────


def _pedido_rede(arq: Path, rede: bool) -> dict:
    return {"sha256": _sha(arq.read_bytes()), "rede": rede}


def test_o_modelo_tem_a_rede_desligada():
    modelo = yaml.safe_load((RAIZ / "templates" / "bridge.yaml").read_text(encoding="utf-8"))
    assert modelo["execucao"]["rede_observa"] is False


@pytest.mark.parametrize("quebra", ["\r\n", "\n"])
def test_rede_ausente_e_desligada_e_ligar_entra_depois_da_porta(tmp_path, quebra):
    base = MODELO.replace(b"\r\n", quebra.encode())
    arq = _yaml_temp(tmp_path, base)
    r = ajustes.ler(arq)["rede"]
    assert r["guardada"] is False and r["ausente"] is True and r["erro"] is None
    assert ajustes.gravar(arq, _pedido_rede(arq, False))["backup"] is None and arq.read_bytes() == base  # ausente já é false
    feito = ajustes.gravar(arq, _pedido_rede(arq, True))
    assert feito["de"] == {"rede": False} and feito["para"] == {"rede": True} and feito["campos"] == {"rede": "execucao.rede_observa"}
    linhas = arq.read_bytes().decode().split(quebra)
    i = next(k for k, x in enumerate(linhas) if x.startswith("  porta_observa:"))
    assert linhas[i + 1] == "  rede_observa: true"
    assert arq.read_bytes().decode().replace(f"  rede_observa: true{quebra}", "") == base.decode()
    ajustes.gravar(arq, _pedido_rede(arq, False))  # desligar troca só o valor; a linha fica
    assert f"  rede_observa: false{quebra}" in arq.read_bytes().decode()
    assert ajustes.ler(arq)["rede"] == {**ajustes.ler(arq)["rede"], "guardada": False, "ausente": False}


def test_rede_com_comentario_troca_so_o_valor(tmp_path):
    base = MODELO.replace(b"  porta_observa: 8701 ", b"  rede_observa: false              # pela rede\r\n  porta_observa: 8701 ", 1)
    arq = _yaml_temp(tmp_path, base)
    ajustes.gravar(arq, _pedido_rede(arq, True))
    assert _linhas_diferentes(base, arq.read_bytes()) == [(b"  rede_observa: false              # pela rede\r\n",
                                                          b"  rede_observa: true               # pela rede\r\n")]  # fmt: skip


@pytest.mark.parametrize("escrito", ["sim", '"true"', "1"])
def test_rede_invalida_a_mao_da_erro_e_recusa(tmp_path, escrito):
    base = MODELO.replace(b"  porta_observa: 8701 ", b"  rede_observa: " + escrito.encode() + b"\r\n  porta_observa: 8701 ", 1)
    arq = _yaml_temp(tmp_path, base)
    assert ajustes.ler(arq)["rede"]["erro"].startswith("execucao.rede_observa inválido no bridge.yaml")
    with pytest.raises(ajustes.ErroAjuste) as e:
        ajustes.gravar(arq, _pedido_rede(arq, True))
    assert e.value.status == 422 and arq.read_bytes() == base


def test_rede_sem_secao_execucao_e_recusada(tmp_path):
    base = b'projeto:\n  nome: "x"\n  pasta: "."\n'
    arq = _yaml_temp(tmp_path, base)
    with pytest.raises(ajustes.ErroAjuste) as e:
        ajustes.gravar(arq, {"sha256": _sha(base), "rede": True})
    assert e.value.status == 422 and "seção execucao" in e.value.motivo and arq.read_bytes() == base


def test_comando_na_pasta_entre_aspas_simples_com_a_aspa_dobrada(tmp_path):
    pasta = tmp_path / "proj d'Ana" / "auto-bridge"
    pasta.mkdir(parents=True)
    cmd = ajustes.comando_na_pasta(pasta / "bridge.yaml", r".\update.ps1")
    linhas = cmd.split("\n")
    assert linhas[0] == "cd '" + str(pasta.resolve()).replace("'", "''") + "'" and "d''Ana" in linhas[0]
    assert linhas[1:] == [r"powershell -NoProfile -ExecutionPolicy Bypass -File .\update.ps1", "#pronto"]


@pytest.mark.parametrize(("pasta", "mostra"), [('"."', False), ('".."', True), ("..", True), ('"../x"', False)])
def test_atualizar_so_numa_copia_instalada(tmp_path, pasta, mostra):
    """A regra do update.ps1: projeto.pasta ".." é uma cópia instalada; "." é o modelo ou a oficina."""
    base = re.sub(rb'(?m)^  pasta: "\."', b"  pasta: " + pasta.encode(), MODELO, count=1)
    arq = _yaml_temp(tmp_path, base)
    u = ajustes.ler(arq)["atualizar"]
    assert u["mostrar"] is mostra and u["versao"] == str(yaml.safe_load(MODELO)["versao_metodo"])
    assert u["comando"].endswith("-File .\\update.ps1\n#pronto")
    assert ajustes.ler(arq)["rede"]["reinicio"].endswith("-File .\\start.ps1 restart\n#pronto")


def test_o_update_ps1_reconhece_a_copia_pela_mesma_regra():
    """A tela não tem outra regra: o update.ps1 recusa o que não tem projeto.pasta '..' (o modelo e a oficina)."""
    texto = (RAIZ / "update.ps1").read_text(encoding="utf-8-sig")
    assert "(Read-CampoYaml $yaml 'projeto' 'pasta') -ne '..'" in texto and "é um modelo ou a oficina" in texto


def test_o_comando_do_firewall_e_o_mesmo_do_start_ps1():
    texto = (RAIZ / "start.ps1").read_text(encoding="utf-8-sig")
    linha = next(x.strip() for x in texto.splitlines() if "New-NetFirewallRule" in x and "Write-Linha" in x)
    no_start = re.search(r'"\s*(New-NetFirewallRule[^"]*)"', linha)[1].replace("$Porta", "8701")
    assert observa.comando_liberar_firewall(8701) == no_start


def test_rede_de_agora_e_firewall_na_rota(srv, monkeypatch, firewall_simulado):
    d = json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])
    assert d["rede_agora"] == {"ligada": False, "porta": srv.server_port, "pelo_nome": None, "pelo_ip": None}
    assert d["firewall"]["situacao"] in ("lendo", "liberado")  # a leitura roda em outra thread
    for _ in range(50):
        d = json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])
        if d["firewall"]["situacao"] != "lendo":
            break
        threading.Event().wait(0.05)
    assert d["firewall"] == {"situacao": "liberado", "por": "porta"} and firewall_simulado == [srv.server_port]
    json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])
    assert firewall_simulado == [srv.server_port]  # o resultado vale um minuto: não lê de novo a cada pedido
    monkeypatch.setattr(observa, "nome_da_maquina", lambda: "PC-TESTE")
    monkeypatch.setattr(observa, "ip_da_rota_padrao", lambda: "192.0.2.10")
    srv.observa.rede = True  # a rede ligada de verdade, simulada: o servidor segue ouvindo só em 127.0.0.1
    d = json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])
    p = srv.server_port
    assert d["rede_agora"] == {"ligada": True, "porta": p, "pelo_nome": f"http://PC-TESTE:{p}/", "pelo_ip": f"http://192.0.2.10:{p}/"}
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    d = json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])
    assert d["firewall"] is None and d["rede_agora"]["ligada"] is True  # de outro aparelho: sem o firewall


def test_firewall_que_nao_se_le_da_o_motivo(srv, monkeypatch):
    def quebra(porta, pid):
        raise OSError("sem PowerShell")

    monkeypatch.setattr(observa, "ler_firewall", quebra)
    fw = {"situacao": "lendo"}
    for _ in range(50):
        fw = json.loads(_pedir(srv, "GET", "/api/configuracoes")[2])["firewall"]
        if fw["situacao"] != "lendo":
            break
        threading.Event().wait(0.05)
    assert fw == {"situacao": "nao_li", "motivo": "OSError: sem PowerShell"}


def test_post_da_rede_grava_e_de_outro_aparelho_e_403(srv, monkeypatch, capsys):
    status, _, corpo = _pedir(srv, "POST", "/api/configuracoes", json.dumps(_pedido_rede(srv.arq, True)).encode(), _cab(srv))
    assert status == 200 and json.loads(corpo)["para"] == {"rede": True}
    assert "gravado execucao.rede_observa: de false para true" in capsys.readouterr().err
    gravado = srv.arq.read_bytes()
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    status, _, _ = _pedir(srv, "POST", "/api/configuracoes", json.dumps(_pedido_rede(srv.arq, False)).encode(), _cab(srv))
    assert status == 403 and srv.arq.read_bytes() == gravado
