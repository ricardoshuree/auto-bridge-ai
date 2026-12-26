"""registrar.py: registro da ponte no claude_desktop_config.json, sempre num config falso numa
pasta temporária (nunca o real), com um tools-bridge falso (Python do .venv e servidor.py)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import escrever_bridge_yaml

import configuracao
import registrar


@pytest.fixture()
def tools(tmp_path) -> Path:
    """tools-bridge falso: .venv\\Scripts\\python.exe e ponte\\servidor.py existem."""
    t = tmp_path / "tools-bridge"
    (t / ".venv" / "Scripts").mkdir(parents=True)
    (t / ".venv" / "Scripts" / "python.exe").write_bytes(b"")
    (t / "ponte").mkdir()
    (t / "ponte" / "servidor.py").write_text("", encoding="utf-8")
    return t


@pytest.fixture()
def cfg_desktop(tmp_path) -> Path:
    return tmp_path / "Claude" / "claude_desktop_config.json"


def test_entrada_usa_o_python_do_venv_e_o_servidor_em_caminho_completo(tools):
    e = registrar.entrada_desktop(tools)
    assert e["command"] == str(tools / ".venv" / "Scripts" / "python.exe")
    assert e["args"] == [str(tools / "ponte" / "servidor.py")]
    assert Path(e["command"]).is_absolute() and Path(e["args"][0]).is_absolute()
    assert e["env"] == {"PYTHONUTF8": "1"}


def test_entrada_padrao_aponta_para_este_tools_bridge():
    e = registrar.entrada_desktop()
    assert e["args"][0].endswith(str(Path("tools-bridge") / "ponte" / "servidor.py"))
    assert e["command"].endswith(str(Path("tools-bridge") / ".venv" / "Scripts" / "python.exe"))


def test_registra_em_config_novo_e_e_idempotente(tools, cfg_desktop):
    r = registrar.registrar_no_desktop(cfg_desktop, "ponte-x", tools)
    assert r == {"mudou": True, "backup": None}
    dados = json.loads(cfg_desktop.read_text(encoding="utf-8"))
    assert dados["mcpServers"]["ponte-x"] == registrar.entrada_desktop(tools)
    antes = cfg_desktop.read_bytes()
    assert registrar.registrar_no_desktop(cfg_desktop, "ponte-x", tools) == {"mudou": False, "backup": None}
    assert cfg_desktop.read_bytes() == antes
    assert registrar.situacao_registro(cfg_desktop, "ponte-x", tools) == "registrado"


def test_registra_com_backup_e_preserva_os_outros(tools, cfg_desktop):
    cfg_desktop.parent.mkdir(parents=True)
    outro = {"command": "x.exe", "args": ["outro.py"]}
    cfg_desktop.write_text(json.dumps({"mcpServers": {"ponte-code": outro}, "a": 1}), encoding="utf-8")
    original = cfg_desktop.read_bytes()
    r = registrar.registrar_no_desktop(cfg_desktop, "ponte-autobridge", tools)
    assert r["mudou"] is True and r["backup"].read_bytes() == original
    dados = json.loads(cfg_desktop.read_text(encoding="utf-8"))
    assert dados["a"] == 1 and dados["mcpServers"]["ponte-code"] == outro
    assert "ponte-autobridge" in dados["mcpServers"]


def test_atualiza_o_python_do_mesmo_servidor(tools, cfg_desktop):
    """Mesmo servidor.py com outro Python (ex.: .venv recriado em outro lugar): atualiza."""
    velho = {**registrar.entrada_desktop(tools), "command": "C:/velho/python.exe"}
    cfg_desktop.parent.mkdir(parents=True)
    cfg_desktop.write_text(json.dumps({"mcpServers": {"ponte-x": velho}}), encoding="utf-8")
    assert registrar.situacao_registro(cfg_desktop, "ponte-x", tools) == "diferente"
    assert registrar.registrar_no_desktop(cfg_desktop, "ponte-x", tools)["mudou"] is True
    assert registrar.situacao_registro(cfg_desktop, "ponte-x", tools) == "registrado"


def test_recusa_nome_de_outro_projeto(tools, cfg_desktop):
    cfg_desktop.parent.mkdir(parents=True)
    alheio = {"command": "p.exe", "args": ["C:/outro-projeto/auto-bridge/tools-bridge/ponte/servidor.py"]}
    cfg_desktop.write_text(json.dumps({"mcpServers": {"ponte-x": alheio}}), encoding="utf-8")
    antes = cfg_desktop.read_bytes()
    with pytest.raises(registrar.ErroRegistro, match="outro projeto"):
        registrar.registrar_no_desktop(cfg_desktop, "ponte-x", tools)
    assert cfg_desktop.read_bytes() == antes
    assert not list(cfg_desktop.parent.glob("*.backup_*"))


def test_recusa_sem_o_python_do_venv(tools, cfg_desktop):
    (tools / ".venv" / "Scripts" / "python.exe").unlink()
    with pytest.raises(registrar.ErroRegistro, match="uv sync --project tools-bridge"):
        registrar.registrar_no_desktop(cfg_desktop, "ponte-x", tools)
    assert not cfg_desktop.exists()


def test_config_ilegivel_recusa(tools, cfg_desktop):
    cfg_desktop.parent.mkdir(parents=True)
    cfg_desktop.write_text("{não é json", encoding="utf-8")
    with pytest.raises(registrar.ErroRegistro, match="ilegível"):
        registrar.registrar_no_desktop(cfg_desktop, "ponte-x", tools)


def test_dois_projetos_convivem_no_mesmo_desktop(tmp_path, cfg_desktop):
    t1, t2 = tmp_path / "a" / "tools-bridge", tmp_path / "b" / "tools-bridge"
    for t in (t1, t2):
        (t / ".venv" / "Scripts").mkdir(parents=True)
        (t / ".venv" / "Scripts" / "python.exe").write_bytes(b"")
    registrar.registrar_no_desktop(cfg_desktop, "ponte-autobridge", t1)
    registrar.registrar_no_desktop(cfg_desktop, "ponte-marketing", t2)
    servidores = json.loads(cfg_desktop.read_text(encoding="utf-8"))["mcpServers"]
    assert set(servidores) == {"ponte-autobridge", "ponte-marketing"}


def test_remover_com_backup_e_sem_registro_nao_grava(tools, cfg_desktop):
    outro = {"command": "x.exe"}
    cfg_desktop.parent.mkdir(parents=True)
    cfg_desktop.write_text(json.dumps({"mcpServers": {"ponte-x": registrar.entrada_desktop(tools), "outro": outro}, "a": 1}),
                           encoding="utf-8")  # fmt: skip
    r = registrar.remover_do_desktop(cfg_desktop, "ponte-x", tools)
    assert r["mudou"] is True and "ponte-x" in r["backup"].read_text(encoding="utf-8")
    assert json.loads(cfg_desktop.read_text(encoding="utf-8")) == {"mcpServers": {"outro": outro}, "a": 1}
    antes = cfg_desktop.read_bytes()
    assert registrar.remover_do_desktop(cfg_desktop, "ponte-x", tools) == {"mudou": False, "backup": None}
    assert cfg_desktop.read_bytes() == antes


@pytest.mark.parametrize("alheio", [
    {"command": "p.exe", "args": ["C:/outra pasta/auto-bridge/tools-bridge/ponte/servidor.py"]},
    {"command": "p.exe"},  # sem servidor.py: não dá para dizer que é desta cópia
])  # fmt: skip
def test_remover_so_tira_o_registro_desta_copia(tools, cfg_desktop, alheio):
    """O mesmo projeto em duas pastas da máquina (o mesmo nome de ponte): tirar uma não tira o registro
    da outra."""
    cfg_desktop.parent.mkdir(parents=True)
    cfg_desktop.write_text(json.dumps({"mcpServers": {"ponte-x": alheio}}), encoding="utf-8")
    antes = cfg_desktop.read_bytes()
    r = registrar.remover_do_desktop(cfg_desktop, "ponte-x", tools)
    assert r == {"mudou": False, "backup": None, "outro": (alheio.get("args") or ["?"])[0]}
    assert cfg_desktop.read_bytes() == antes and not list(cfg_desktop.parent.glob("*.backup_*"))


def test_main_remover_com_raiz_tira_a_copia_indicada_e_deixa_a_de_outra_pasta(tmp_path, cfg_desktop, capsys):
    """--remover --raiz <cópia>: o bridge.yaml e o tools-bridge são os da cópia (o uninstall roda o
    registrar.py do modelo, que já tem a regra, mesmo numa cópia antiga)."""
    copia = tmp_path / "projeto" / "auto-bridge"
    escrever_bridge_yaml(copia, servidor="ponte-loja", pasta="..")
    outra = tmp_path / "outra" / "auto-bridge"
    cfg_desktop.parent.mkdir(parents=True)
    cfg_desktop.write_text(json.dumps({"mcpServers": {"ponte-loja": registrar.entrada_desktop(outra / "tools-bridge")}}),
                           encoding="utf-8")  # fmt: skip
    antes = cfg_desktop.read_bytes()
    assert registrar.main(["--remover", "--raiz", str(copia)], config=cfg_desktop) == 0
    saida = capsys.readouterr().out
    assert saida.startswith("AVISO ponte-loja") and "aponta para outro servidor.py" in saida and "ficou como está" in saida
    assert str(outra / "tools-bridge" / "ponte" / "servidor.py") in saida
    assert cfg_desktop.read_bytes() == antes
    cfg_desktop.write_text(json.dumps({"mcpServers": {"ponte-loja": registrar.entrada_desktop(copia / "tools-bridge")}}),
                           encoding="utf-8")  # fmt: skip
    assert registrar.main(["--remover", "--raiz", str(copia)], config=cfg_desktop) == 0
    assert "OK    ponte-loja removido de" in capsys.readouterr().out
    assert json.loads(cfg_desktop.read_text(encoding="utf-8"))["mcpServers"] == {}
    assert registrar.main(["--raiz", str(copia)], config=cfg_desktop) == 2  # --raiz só com --remover (ou --outros)


def test_main_usa_o_nome_do_bridge_yaml(tmp_path, monkeypatch, cfg_desktop, tools, capsys):
    arq = escrever_bridge_yaml(tmp_path / "ab", servidor="ponte-do-yaml")
    monkeypatch.setenv(configuracao.VARIAVEL, str(arq))
    monkeypatch.setattr(registrar, "TOOLS", tools)
    assert registrar.main([], config=cfg_desktop) == 0
    assert "ponte-do-yaml" in json.loads(cfg_desktop.read_text(encoding="utf-8"))["mcpServers"]
    assert "Reinicie o Claude Desktop" in capsys.readouterr().out
    capsys.readouterr()
    assert registrar.main(["--remover"], config=cfg_desktop) == 0
    assert "ponte-do-yaml" not in json.loads(cfg_desktop.read_text(encoding="utf-8"))["mcpServers"]
    ultima = capsys.readouterr().out.strip().splitlines()[-1]
    assert "Reinicie o Claude Desktop" in ultima and "pasta do projeto" in ultima
    assert ultima.index("Reinicie") < ultima.index("apagar")
    assert registrar.main(["--forcar"], config=cfg_desktop) == 2


def test_main_sem_bridge_yaml_recusa(tmp_path, monkeypatch, cfg_desktop, capsys):
    monkeypatch.setenv(configuracao.VARIAVEL, str(tmp_path / "nao-existe.yaml"))
    assert registrar.main([], config=cfg_desktop) == 1
    assert "bridge.yaml não encontrado" in capsys.readouterr().out
    assert not cfg_desktop.exists()


@pytest.mark.parametrize("opcoes", [["--help"], ["-h"], ["--forcar"], ["--remover", "--help"], ["/?"]])
def test_main_recusa_opcao_desconhecida_sem_gravar(tmp_path, monkeypatch, cfg_desktop, tools, capsys, opcoes):
    """Opção desconhecida, até --help: saída 2, a mensagem com a única opção aceita e nenhum
    arquivo tocado. O registro real nunca é procurado (config_do_desktop troca por um erro)."""
    arq = escrever_bridge_yaml(tmp_path / "ab", servidor="ponte-recusa")
    monkeypatch.setenv(configuracao.VARIAVEL, str(arq))
    monkeypatch.setattr(registrar, "TOOLS", tools)

    def nunca():
        raise AssertionError("o registrar procurou o config do Claude Desktop")

    monkeypatch.setattr(registrar, "config_do_desktop", nunca)
    cfg_desktop.parent.mkdir(parents=True)
    cfg_desktop.write_text('{"mcpServers": {"outro": {"command": "x"}}}\n', encoding="utf-8")
    antes = cfg_desktop.read_bytes()
    assert registrar.main(opcoes) == 2
    assert registrar.main(opcoes, config=cfg_desktop) == 2
    assert cfg_desktop.read_bytes() == antes
    assert sorted(p.name for p in cfg_desktop.parent.iterdir()) == [cfg_desktop.name]
    assert "aceito só --remover" in capsys.readouterr().out


# ── --outros e a configuração de mentira ────────────────────────────────────


def _auto_bridge(raiz: Path, porta="null", estado: dict | None = None) -> str:
    (raiz / "tools-bridge" / "ponte").mkdir(parents=True)
    (raiz / "tools-bridge" / "ponte" / "servidor.py").write_text("#", encoding="utf-8")
    (raiz / "bridge.yaml").write_text(f"execucao:\n  porta_observa: {porta}\n", encoding="utf-8")
    if estado is not None:
        ex = raiz / "bridge-notes" / "execucoes" / "20261224-100000-abcdef"
        ex.mkdir(parents=True)
        (ex / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    return str(raiz / "tools-bridge" / "ponte" / "servidor.py")


def test_variavel_de_ambiente_aponta_a_configuracao(monkeypatch, tmp_path):
    alvo = tmp_path / "mentira.json"
    monkeypatch.setenv("AUTO_BRIDGE_CONFIG_DESKTOP", str(alvo))
    assert registrar.config_do_desktop() == alvo


def test_outros_projetos_com_porta_lote_rodando_e_sem_a_propria(tmp_path, cfg_desktop):
    a = _auto_bridge(tmp_path / "a", 8702, {"estado": "rodando"})  # sem pid ainda: rodando
    b = _auto_bridge(tmp_path / "b", "null", {"estado": "terminado", "pid": 1})
    morto = _auto_bridge(tmp_path / "c", 8710, {"estado": "rodando", "pid": 999999999})
    propria = _auto_bridge(tmp_path / "eu", 8703)
    cfg_desktop.parent.mkdir(parents=True)
    cfg_desktop.write_text(json.dumps({"mcpServers": {
        "ponte-a": {"args": [a]}, "ponte-b": {"args": [b]}, "ponte-c": {"args": [morto]},
        "ponte-eu": {"args": [propria]}, "outra-coisa": {"command": "npx", "args": ["algum-mcp"]}, "sem-args": {}}}), encoding="utf-8")  # fmt: skip
    outros = registrar.outros_projetos(cfg_desktop, tmp_path / "eu")
    assert [o["servidor"] for o in outros] == ["ponte-a", "ponte-b", "ponte-c"]
    assert outros[0]["porta_observa"] == 8702 and outros[0]["rodando"] == "20261224-100000-abcdef"
    assert outros[1]["porta_observa"] is None and outros[1]["rodando"] is None
    assert outros[2]["rodando"] is None  # processo morto não conta
    assert outros[0]["raiz"] == str(tmp_path / "a")


def test_servidor_py_sem_bridge_yaml_nao_e_auto_bridge(tmp_path, cfg_desktop):
    alheio = tmp_path / "outro-mcp" / "src" / "servidor.py"
    alheio.parent.mkdir(parents=True)
    alheio.write_text("#", encoding="utf-8")
    a = _auto_bridge(tmp_path / "a", 8702)
    cfg_desktop.parent.mkdir(parents=True)
    cfg_desktop.write_text(json.dumps({"mcpServers": {"mcp-alheio": {"args": [str(alheio)]}, "ponte-a": {"args": [a]}}}), encoding="utf-8")
    assert [o["servidor"] for o in registrar.outros_projetos(cfg_desktop)] == ["ponte-a"]


def test_outros_projetos_sem_configuracao_ou_ilegivel(tmp_path, cfg_desktop):
    assert registrar.outros_projetos(None) == [] and registrar.outros_projetos(cfg_desktop) == []
    cfg_desktop.parent.mkdir(parents=True)
    cfg_desktop.write_text("{ ruim", encoding="utf-8")
    assert registrar.outros_projetos(cfg_desktop) == []


def test_main_outros_imprime_json_e_nao_grava(tmp_path, cfg_desktop, capsys):
    a = _auto_bridge(tmp_path / "a", 8702)
    cfg_desktop.parent.mkdir(parents=True)
    cfg_desktop.write_text(json.dumps({"mcpServers": {"ponte-a": {"args": [a]}}}), encoding="utf-8")
    antes = cfg_desktop.read_bytes()
    assert registrar.main(["--outros", "--raiz", str(tmp_path / "x")], cfg_desktop) == 0
    assert json.loads(capsys.readouterr().out)[0]["porta_observa"] == 8702
    assert cfg_desktop.read_bytes() == antes and len(list(cfg_desktop.parent.iterdir())) == 1
    assert registrar.main(["--outros", "--qualquer"], cfg_desktop) == 2
