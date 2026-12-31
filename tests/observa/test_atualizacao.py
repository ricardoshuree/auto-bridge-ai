"""atualizacao.py e a rota /api/atualizacao da aba Update (Sprint 50). Sem internet e sem atualizar nada de verdade:
a rede é trocada por uma de mentira; o projeto é um repositório git temporário."""

from __future__ import annotations

import http.client
import json
import subprocess
import sys
import threading
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))

import atualizacao as at  # noqa: E402
import observa  # noqa: E402

BAIXAR = at.baixar  # as de verdade: o conftest troca as duas em todo teste
SPRINTS_RODANDO = at.sprints_rodando

AGORA = datetime(2026, 12, 31, 10, 12, tzinfo=timezone(timedelta(hours=-3)))
YAML = 'versao_metodo: 0.7.0   # de onde veio\r\nprojeto:\r\n  nome: Exemplo\r\n  pasta: ".."\r\ncusto:\r\n  teto_lote_usd: 8\r\n'
README = ("# x\n\n## Novidades\n\nTexto.\n\n### 0.8.0\n\n- A **aba** `Update`, no\n  [guia 04](docs/04.md#x).\n- Outra.\n\n"
          "### 0.7.0\n\n- Velha.\n\n## Outra seção\n\n### 9.9.9\n\n- Não é das Novidades.\n")  # fmt: skip


# ── puras ──


def test_versoes_por_numero_e_nunca_por_texto():
    assert at.maior("0.10.0", "0.9.0") and not at.maior("0.9.0", "0.10.0")
    assert not at.maior("0.7", "0.7.0") and not at.maior("0.7.0", "0.7") and at.comparar("0.7", "0.7.0") == 0
    for ruim in (None, "", "abc", "1.2.x", "1.²", "-1.0", "<b>9.9</b>", "1.2.3.4.5"):
        assert not at.maior(ruim, "0.1.0") and not at.maior("99.0", ruim) and at.comparar(ruim, "0.1") is None


def test_versao_do_yaml_so_no_primeiro_nivel():
    assert at.versao_do_yaml(YAML) == "0.7.0"
    assert at.versao_do_yaml('versao_metodo: "0.8.0"\n') == "0.8.0"
    assert at.versao_do_yaml("outra: 1\n  versao_metodo: 0.7.0\n") is None
    assert at.versao_do_yaml("<html>404</html>") is None and at.versao_do_yaml(None) is None


def test_novidades_so_da_secao_e_em_texto_simples():
    lista = at.novidades(README)
    assert lista == [{"versao": "0.8.0", "itens": ["A aba Update, no guia 04.", "Outra."]}, {"versao": "0.7.0", "itens": ["Velha."]}]
    assert at.novidades_desde(lista, "0.7.0") == lista[:1] and at.novidades_desde(lista, "0.8.0") == []
    assert at.novidades_desde(lista, None) == [] and at.novidades("sem seção") == []


def test_o_readme_de_verdade_tem_as_novidades_que_a_tela_le():
    lista = at.novidades((RAIZ / "README.md").read_text(encoding="utf-8"))
    assert lista and lista[0]["versao"] == at.versao_do_yaml((RAIZ / "bridge.yaml").read_text(encoding="utf-8"))
    assert all(n["itens"] for n in lista)


# ── a consulta diária ──


class Rede:
    def __init__(self, falha=None, yaml=None):
        self.pedidos, self.falha, self.yaml = [], falha, yaml or YAML.replace("0.7.0", "0.8.0")

    def __call__(self, arquivo):
        self.pedidos.append(arquivo)
        if self.falha:
            raise self.falha
        return self.yaml if arquivo == "bridge.yaml" else README


def _vigia(pasta, rede, agora=AGORA):
    v = at.Vigia(pasta, baixar_=rede, agora=lambda: agora)
    v._disparar = lambda: (setattr(v, "_em_curso", True), v._consultar())  # na mesma thread
    return v


def test_uma_consulta_por_dia(tmp_path):
    rede = Rede()
    _vigia(tmp_path, rede).ver(True)
    for h in (0, 1, 23):
        s = _vigia(tmp_path, rede, AGORA + timedelta(hours=h)).ver(True)
    assert rede.pedidos == ["bridge.yaml", "README.md"] and s["publicada"] == "0.8.0" and s["erro"] is None
    assert s["conferida_em"] == AGORA.isoformat(timespec="seconds") and s["novidades"][0]["versao"] == "0.8.0"
    _vigia(tmp_path, rede, AGORA + timedelta(hours=24)).ver(True)
    assert len(rede.pedidos) == 4


def test_a_consulta_roda_noutra_thread_e_a_leitura_nao_espera(tmp_path):
    solta = threading.Event()

    def lenta(arquivo):
        solta.wait(5)
        return Rede()(arquivo)

    v = at.Vigia(tmp_path, baixar_=lenta, agora=lambda: AGORA)
    s = v.ver(True)
    assert s["consultando"] and s["publicada"] is None
    solta.set()
    for _ in range(100):
        if not v._em_curso:
            break
        threading.Event().wait(0.05)
    assert v.ver(True)["publicada"] == "0.8.0"


def test_desligada_nenhum_pedido_sai(tmp_path):
    rede = Rede()
    v = _vigia(tmp_path, rede)
    assert v.ver(False)["publicada"] is None
    with pytest.raises(at.ErroAtualizacao) as e:
        v.de_novo(False)
    assert e.value.status == 409 and rede.pedidos == []
    at.gravar_estado(tmp_path, consulta=False)
    assert not at.consulta_ligada(tmp_path)
    at.gravar_estado(tmp_path, consulta=True)
    assert at.consulta_ligada(tmp_path)


@pytest.mark.parametrize("falha,trecho", [
    (urllib.error.URLError("getaddrinfo failed"), "sem internet"),
    (TimeoutError("timed out"), "sem internet"),
    (urllib.error.HTTPError("x", 503, "x", None, None), "erro 503"),
    (UnicodeDecodeError("utf-8", b"\xff", 0, 1, "x"), "estranha"),
])  # fmt: skip
def test_falha_guarda_o_motivo_e_mantem_a_ultima_certa_com_a_hora_dela(tmp_path, falha, trecho):
    _vigia(tmp_path, Rede()).ver(True)
    ruim, depois = Rede(falha=falha), AGORA + timedelta(days=2)
    for _ in range(3):
        _vigia(tmp_path, ruim, depois).ver(True)
    s = _vigia(tmp_path, ruim, depois).ver(True)
    assert len(ruim.pedidos) == 1 and trecho in s["erro"] and "http" not in s["erro"]
    assert s["publicada"] == "0.8.0" and s["conferida_em"] == AGORA.isoformat(timespec="seconds")
    assert s["tentada_em"] == depois.isoformat(timespec="seconds")


def test_resposta_estranha_nao_vira_versao(tmp_path):
    v = _vigia(tmp_path, Rede(yaml="<html>login</html>"))
    v.ver(True)
    s = v.ver(True)
    assert s["publicada"] is None and "versao_metodo" in s["erro"]
    assert at.situacao(s, "0.7.0")["estado"] == "sem_conferir"


@pytest.mark.parametrize("conteudo", ["", "{", "[]", "nulo", '{"tentada_em": "ontem"}', '{"tentada_em": "2099-01-01T00:00:00-03:00"}',
                                      '{"tentada_em": "2026-12-31T10:00:00"}'])  # fmt: skip
def test_estado_que_falta_cortado_ou_com_data_no_futuro_volta_a_conferir(tmp_path, conteudo):
    (tmp_path / at.ARQ_ESTADO).write_text(conteudo, encoding="utf-8")
    rede = Rede()
    _vigia(tmp_path, rede).ver(True)
    assert len(rede.pedidos) == 2


def test_conferencia_com_hora_no_futuro_nao_vale_como_certa(tmp_path):
    at.gravar_estado(tmp_path, publicada="0.7.0", conferida_em="2099-01-01T00:00:00-03:00", tentada_em="2099-01-01T00:00:00-03:00")
    v = at.Vigia(tmp_path, baixar_=Rede(falha=OSError("x")), agora=lambda: AGORA)
    v._disparar = lambda: None
    s = v.ver(True)
    assert s["publicada"] is None and s["hora_no_futuro"]
    assert at.situacao(s, "0.7.0")["estado"] == "sem_conferir"


def test_de_novo_tem_intervalo_minimo(tmp_path):
    rede = Rede()
    assert _vigia(tmp_path, rede).de_novo(True)["publicada"] == "0.8.0"
    with pytest.raises(at.ErroAtualizacao) as e:
        _vigia(tmp_path, rede, AGORA + timedelta(seconds=30)).de_novo(True)
    assert e.value.status == 429 and len(rede.pedidos) == 2
    assert _vigia(tmp_path, rede, AGORA + timedelta(seconds=61)).de_novo(True)["publicada"] == "0.8.0"


def test_o_pedido_nao_leva_nada_do_projeto(monkeypatch):
    visto = {}

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, n):
            return b"versao_metodo: 0.8.0\n"

    def abre(p, timeout):
        visto.update(url=p.full_url, cab=dict(p.header_items()), corpo=p.data, metodo=p.get_method())
        return R()

    monkeypatch.setattr(at.urllib.request, "urlopen", abre)
    BAIXAR("bridge.yaml")
    assert visto == {"url": at.ORIGEM + "bridge.yaml", "cab": {"User-agent": "auto-bridge"}, "corpo": None, "metodo": "GET"}
    assert at.ORIGEM.startswith("https://raw.githubusercontent.com/") and "?" not in at.ORIGEM


def test_o_endereco_e_o_mesmo_repositorio_do_update_ps1():
    texto = (RAIZ / "update.ps1").read_text(encoding="utf-8-sig")
    dono_repo = at.ORIGEM.split("raw.githubusercontent.com/")[1].split("/main/")[0]
    assert f"https://github.com/{dono_repo}.git" in texto


@pytest.mark.parametrize("pub,estado", [("0.8.0", "nova"), ("0.7.0", "em_dia"), ("0.7", "em_dia"), ("0.6.1", "publicada_menor")])
def test_situacao_compara_por_numero(pub, estado):
    assert at.situacao({"ligada": True, "publicada": pub}, "0.7.0") == {"estado": estado, "ha_nova": estado == "nova"}


def test_situacao_nunca_diz_em_dia_sem_conferir():
    assert at.situacao({"ligada": True, "publicada": None}, "0.7.0")["estado"] == "sem_conferir"
    assert at.situacao({"ligada": False, "publicada": "0.8.0"}, "0.7.0")["estado"] == "desligada"
    assert at.situacao({"ligada": True, "publicada": "0.8.0"}, None)["estado"] == "sem_conferir"


# ── a rota, num projeto de mentira ──


def _git(p, *a):
    return subprocess.run(["git", "-C", str(p), *a], capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()


@pytest.fixture()
def projeto(tmp_path):
    p = tmp_path / "projeto"
    copia = p / "auto-bridge"
    (copia / "bridge-notes" / "execucoes").mkdir(parents=True)
    (copia / "bridge.yaml").write_bytes(YAML.encode())
    for n in ("ponte.md", "andamento.md"):
        (copia / "bridge-notes" / n).write_text("# x\n", encoding="utf-8")
    (p / ".gitignore").write_text("x_backup/\nauto-bridge/bridge-notes/instalacao.json\n", encoding="utf-8")  # a linha do install.ps1
    _git(p, "init", "-q", "-b", "main")
    for k, v in (("user.name", "t"), ("user.email", "t@example.com"), ("core.autocrlf", "false")):
        _git(p, "config", k, v)
    _git(p, "add", "-A")
    _git(p, "commit", "-q", "-m", "base")
    return p


@pytest.fixture()
def srv(projeto):
    copia = projeto / "auto-bridge"
    ob = observa.Observa(copia / "bridge-notes", b"<!DOCTYPE html>", projeto="Exemplo", bridge_yaml=copia / "bridge.yaml")
    ob.rede_falsa = Rede()
    ob.vigia = _vigia(copia / "x_backup" / "observa", ob.rede_falsa, datetime.now().astimezone())
    s = observa.criar_servidor(ob, 0, host="127.0.0.1")
    threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    yield s
    s.shutdown()
    s.server_close()


def _pede(srv, metodo="GET", corpo=None, **cab):
    c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=20)
    base = f"127.0.0.1:{srv.server_port}"
    dados = None if corpo is None else json.dumps(corpo).encode()
    extra = {"Origin": "http://" + base, "Content-Type": "application/json"} if dados is not None else {}
    c.request(metodo, "/api/atualizacao", dados, {"Host": base, **extra, **cab})
    r = c.getresponse()
    d = json.loads(r.read() or b"{}")
    c.close()
    return r.status, d


def test_a_rota_diz_a_versao_nova_e_o_que_mudou(srv):
    st, d = _pede(srv)
    assert st == 200 and d["copia"] and d["ha_nova"] and d["estado"] == "nova" and d["versao"] == "0.7.0"
    assert d["consulta"]["publicada"] == "0.8.0" and [n["versao"] for n in d["consulta"]["novidades"]] == ["0.8.0"]
    assert d["pode_mexer"] and d["iniciado_em"]


def test_na_oficina_e_no_modelo_nao_consulta(srv, projeto):
    y = projeto / "auto-bridge" / "bridge.yaml"
    y.write_bytes(y.read_bytes().replace(b'pasta: ".."', b'pasta: "."'))
    st, d = _pede(srv)
    assert st == 200 and not d["copia"] and "aqui não se atualiza por esse caminho" in d["motivo"]
    assert srv.observa.rede_falsa.pedidos == []
    assert _pede(srv, "POST", {"acao": "conferir"})[0] == 409


def test_a_propria_aba_nao_cria_mudanca_por_guardar(srv, projeto):
    _pede(srv)
    assert _pede(srv, "POST", {"acao": "consulta", "ligada": False}) == (200, {"feito": "consulta", "ligada": False})
    assert (projeto / "auto-bridge" / "x_backup" / "observa" / at.ARQ_ESTADO).is_file()
    assert _git(projeto, "status", "--porcelain", "--untracked-files=all") == ""


def test_desligar_pela_tela_e_nenhuma_consulta_sai(srv):
    assert _pede(srv, "POST", {"acao": "consulta", "ligada": False})[0] == 200
    st, d = _pede(srv)
    assert st == 200 and d["estado"] == "desligada" and not d["consulta"]["ligada"]
    st, d = _pede(srv, "POST", {"acao": "conferir"})
    assert st == 409 and "desligado" in d["erro"] and srv.observa.rede_falsa.pedidos == []
    assert _pede(srv, "POST", {"acao": "consulta", "ligada": True})[0] == 200
    assert _pede(srv)[1]["estado"] == "nova"


def test_conferir_agora_e_o_intervalo_minimo(srv):
    st, d = _pede(srv, "POST", {"acao": "conferir"})
    assert st == 200 and d["consulta"]["publicada"] == "0.8.0"
    st, d = _pede(srv, "POST", {"acao": "conferir"})
    assert st == 429 and "espere um minuto" in d["erro"]


@pytest.mark.parametrize("corpo", [{}, {"acao": "x"}, {"acao": "conferir", "mais": 1}, {"acao": "consulta"}, {"acao": "consulta", "ligada": "sim"}, [], "conferir"])
def test_corpo_fora_do_combinado_e_recusado(srv, corpo):
    assert _pede(srv, "POST", corpo)[0] == 400


def test_portas_do_post(srv, monkeypatch):
    base = f"127.0.0.1:{srv.server_port}"
    assert _pede(srv, "POST", {"acao": "conferir"}, Origin="http://mau.example")[0] == 403
    assert _pede(srv, "POST", {"acao": "conferir"}, **{"Content-Type": "text/plain"})[0] == 415
    assert _pede(srv, "PUT", {"acao": "conferir"}, Origin="http://" + base)[0] == 405
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    st, d = _pede(srv, "POST", {"acao": "conferir"})
    assert st == 403 and "só o computador onde o observa roda" in d["erro"]
    st, d = _pede(srv)
    assert st == 200 and not d["pode_mexer"]
    assert srv.observa.rede_falsa.pedidos.count("bridge.yaml") == 1  # só a consulta automática do GET


@pytest.mark.parametrize(("pasta", "copia"), [('"."', False), ('".."', True), ("..", True), ('"../x"', False)])
def test_so_numa_copia_instalada_pela_regra_do_update_ps1(projeto, pasta, copia):
    """A regra do update.ps1: projeto.pasta ".." é uma cópia instalada; "." é o modelo ou a oficina."""
    y = projeto / "auto-bridge" / "bridge.yaml"
    y.write_bytes(y.read_bytes().replace(b'pasta: ".."', b"pasta: " + pasta.encode()))
    ob = observa.Observa(y.parent / "bridge-notes", b"", projeto="Exemplo", bridge_yaml=y)
    ob.vigia = _vigia(y.parent / "x_backup" / "observa", Rede())
    assert ob.update("127.0.0.1")["copia"] is copia
    texto = (RAIZ / "update.ps1").read_text(encoding="utf-8-sig")
    assert "(Read-CampoYaml $yaml 'projeto' 'pasta') -ne '..'" in texto and "é um modelo ou a oficina" in texto


# ── as Sprints rodando neste computador ──


def _outro(tmp_path, nome, estado=None, pid=None, nome_yaml=None):
    raiz = tmp_path / nome / "auto-bridge"
    (raiz / "bridge-notes" / "execucoes").mkdir(parents=True)
    (raiz / "bridge.yaml").write_text(f"projeto:\n  nome: {nome_yaml or nome}\n", encoding="utf-8")
    if estado:
        d = raiz / "bridge-notes" / "execucoes" / "20261231-100000-aaaaaa"
        d.mkdir()
        (d / "estado.json").write_text(json.dumps({"estado": estado, **({"pid": pid} if pid else {})}), encoding="utf-8")
    return raiz


def test_sprints_rodando_nos_projetos_registrados_e_no_proprio(tmp_path):
    import os

    a = _outro(tmp_path, "a", "rodando", os.getpid(), "Projeto <A>")
    b = _outro(tmp_path, "b", "terminado")
    c = _outro(tmp_path, "c", "rodando", 999999)  # processo morto: PAROU, não rodando
    propria = _outro(tmp_path, "propria", "rodando")  # sem pid ainda: rodando
    lista = SPRINTS_RODANDO(propria, outros=lambda: [{"servidor": "pa", "raiz": str(a), "rodando": "20261231-100000-aaaaaa"},
                                                     {"servidor": "pb", "raiz": str(b), "rodando": None}])  # fmt: skip
    assert [(s["projeto"], s["execucao"]) for s in lista] == [("Projeto <A>", "20261231-100000-aaaaaa"), ("propria", "20261231-100000-aaaaaa")]
    assert SPRINTS_RODANDO(c, outros=lambda: []) == []


def test_o_get_traz_as_sprints_sem_a_pasta(srv, monkeypatch):
    srv.observa.sprints_rodando = lambda raiz: [{"projeto": "Outro", "execucao": "1", "raiz": "C:\\x"}]
    st, d = _pede(srv)
    assert st == 200 and d["sprints"] == [{"projeto": "Outro", "execucao": "1"}]
