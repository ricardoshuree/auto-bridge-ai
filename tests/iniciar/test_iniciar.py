"""iniciar.py: cópia do modelo para um projeto falso, sempre numa pasta temporária. Nunca toca no
Claude Desktop real (config falso), nem roda uv sync; o Backlog.md só roda de verdade no teste que
o pede (e só se estiver instalado)."""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "iniciar"))
sys.path.insert(0, str(RAIZ / "tools-bridge" / "ponte"))

import configuracao  # noqa: E402
import iniciar  # noqa: E402
import registrar  # noqa: E402


@pytest.fixture(autouse=True)
def _sem_backlog(monkeypatch):
    """Por padrão, o Backlog.md "não está instalado" (o teste do quadro real desliga isto)."""
    monkeypatch.setattr(iniciar, "achar_backlog", lambda: None)


@pytest.fixture()
def projeto(tmp_path) -> Path:
    p = tmp_path / "projeto-falso"
    p.mkdir()
    return p


def _iniciar(destino: Path, servidor="ponte-falso", prefixo="ponte_fx_", nome="Projeto Falso", **kw):
    return iniciar.iniciar(destino, nome, servidor, prefixo, **kw)


def _foto(pasta: Path) -> dict[str, bytes]:
    return {str(p.relative_to(pasta)): (p.read_bytes() if p.is_file() else b"<pasta>")
            for p in sorted(pasta.rglob("*"))}  # fmt: skip


# ── Cópia: o que fica de fora ────────────────────────────────────────────────


def test_copia_deixa_de_fora_o_estado_e_o_cache_do_modelo(projeto):
    r = _iniciar(projeto)
    alvo = projeto / "auto-bridge"
    assert r["alvo"] == alvo
    for fora in (".git", "x_backup", "docs/planejamento", "tools-bridge/.venv", "Claude outputs",
                 ".pytest_cache", "tests"):  # fmt: skip
        assert not (alvo / fora).exists(), fora
    assert not list(alvo.rglob("__pycache__"))
    for dentro in ("knowledge-bridge/regras/trabalho.md", "templates/soul.md", "tools-bridge/uv.lock",
                   "tools-bridge/ponte/servidor.py", "tools-bridge/iniciar/iniciar.py",
                   ".gitattributes", "NOTICE.md", "install.ps1",
                   "docs/01-instalar-maquina-nova.md", "docs/02-primeiro-projeto.md"):  # fmt: skip
        assert (alvo / dentro).is_file(), dentro
    # bridge-notes\ é o gerado, não o do modelo
    notas = sorted(p.name for p in (alvo / "bridge-notes").iterdir())
    assert notas == ["CLAUDE.md", "andamento.md", "ponte.md", "soul.md"]
    ponte_md = (alvo / "bridge-notes" / "ponte.md").read_text(encoding="utf-8")
    assert not [linha for linha in ponte_md.splitlines() if linha.startswith("🟪 BILHETE")]
    assert "Fase: 2 · Lote: 1" not in ponte_md


def test_lista_de_exclusao_cobre_cada_caminho_do_modelo():
    """O filtro da cópia, conferido nome a nome (inclusive o que não existe agora no modelo)."""
    raiz = str(iniciar.MODELO)
    fora = iniciar._ignorar(raiz, [".git", "bridge.yaml", "bridge-notes", "x_backup", "Claude outputs",
                                   ".pytest_cache", "__pycache__", "README.md", "docs", "tests"])  # fmt: skip
    assert fora == {".git", "bridge.yaml", "bridge-notes", "x_backup", "Claude outputs", ".pytest_cache",
                    "__pycache__", "tests"}  # fmt: skip
    assert iniciar._ignorar(str(iniciar.MODELO / "docs"), ["planejamento", "outro"]) == {"planejamento"}
    assert iniciar._ignorar(str(iniciar.MODELO / "tools-bridge"), [".venv", "ponte"]) == {".venv"}
    assert iniciar._ignorar(str(iniciar.MODELO / "tests" / "ponte"), ["__pycache__", "x.py"]) == {"__pycache__"}
    assert iniciar._ignorar(str(iniciar.MODELO / "bridge-notes"), ["backlog", "ponte.md"]) == {"backlog"}


def test_cartoes_do_quadro_do_modelo_nao_vao_para_a_copia(projeto, monkeypatch):
    """Com o Backlog.md instalado, a cópia ganha o quadro dela, vazio: nenhum cartão do modelo."""
    tarefas = iniciar.MODELO / "bridge-notes" / "backlog" / "tasks"
    do_modelo = {p.name for p in tarefas.glob("*.md")} if tarefas.is_dir() else set()
    if shutil.which("backlog"):
        monkeypatch.setattr(iniciar, "achar_backlog", lambda: shutil.which("backlog"))
    alvo = _iniciar(projeto)["alvo"]
    copiados = {p.name for p in alvo.rglob("*.md")}
    assert not do_modelo & copiados
    assert not list((alvo / "bridge-notes").rglob("task-*.md"))


def test_bridge_yaml_gerado_carrega_pelo_configuracao_com_pasta_ponto_ponto(projeto):
    r = _iniciar(projeto, kanban="Quadro do Falso")
    dados = yaml.safe_load(r["bridge_yaml"].read_text(encoding="utf-8"))
    assert dados["projeto"]["pasta"] == ".."
    assert dados["kanban"]["nome"] == "Quadro do Falso"
    assert dados["versao_metodo"] == iniciar.versao_do_metodo()
    cfg = configuracao.carregar(r["bridge_yaml"])
    assert cfg.raiz_projeto == projeto.resolve()
    assert cfg.notas == projeto.resolve() / "auto-bridge" / "bridge-notes"
    assert (cfg.nome_projeto, cfg.servidor, cfg.prefixo) == ("Projeto Falso", "ponte-falso", "ponte_fx_")
    assert cfg.tool("entregar") == "ponte_fx_entregar"
    assert r["pendentes"] == ["execucao.comando_testes", "regras_do_dominio"]


def test_kanban_padrao_e_nome_com_aspas(projeto):
    r = _iniciar(projeto, nome='Projeto "Aspas" · 2')
    cfg = configuracao.carregar(r["bridge_yaml"])
    assert cfg.nome_projeto == 'Projeto "Aspas" · 2'
    dados = yaml.safe_load(r["bridge_yaml"].read_text(encoding="utf-8"))
    assert dados["kanban"]["nome"] == 'Projeto "Aspas" · 2 · auto-bridge'


# ── Recusas: sem gravar nada ─────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("campos", "trecho"),
    [
        ({"servidor": "ponte x"}, "servidor inválido"),
        ({"servidor": ""}, "servidor inválido"),
        ({"prefixo": "1ponte_"}, "prefixo inválido"),
        ({"prefixo": "ponte-x"}, "prefixo inválido"),
        ({"servidor": "ponte-autobridge"}, "é o do modelo"),
        ({"prefixo": "ponte_ab_"}, "é o do modelo"),
        ({"nome": "  "}, "nome vazio"),
        ({"nome": "dois\nnomes"}, "caractere de controle"),
    ],
)
def test_recusa_nome_invalido_ou_do_modelo_sem_gravar(projeto, campos, trecho):
    (projeto / "CLAUDE.md").write_text("do projeto\n", encoding="utf-8")
    antes = _foto(projeto)
    with pytest.raises(iniciar.ErroIniciar, match=trecho):
        _iniciar(projeto, **campos)
    assert _foto(projeto) == antes


def test_recusa_destino_inexistente(tmp_path):
    with pytest.raises(iniciar.ErroIniciar, match="não existe"):
        _iniciar(tmp_path / "nao-existe")
    assert not (tmp_path / "nao-existe").exists()


def test_recusa_auto_bridge_ja_existente(projeto):
    (projeto / "auto-bridge").mkdir()
    (projeto / "auto-bridge" / "meu.txt").write_text("x", encoding="utf-8")
    antes = _foto(projeto)
    with pytest.raises(iniciar.ErroIniciar, match="já existe"):
        _iniciar(projeto)
    assert _foto(projeto) == antes


def test_recusa_destino_dentro_do_modelo(monkeypatch, tmp_path):
    """Um modelo falso (MODELO trocado) para não criar nada dentro do modelo real."""
    modelo = tmp_path / "modelo"
    (modelo / "docs").mkdir(parents=True)
    monkeypatch.setattr(iniciar, "MODELO", modelo)
    with pytest.raises(iniciar.ErroIniciar, match="dentro do modelo"):
        _iniciar(modelo / "docs")
    with pytest.raises(iniciar.ErroIniciar, match="dentro do modelo"):
        _iniciar(modelo)
    assert not (modelo / "docs" / "auto-bridge").exists() and not (modelo / "auto-bridge").exists()


# ── CLAUDE.md e .gitignore da raiz ───────────────────────────────────────────


def test_claude_md_da_raiz_criado_so_com_a_linha_de_import(projeto):
    r = _iniciar(projeto)
    assert r["claude_md"]["criado"] is True
    assert (projeto / "CLAUDE.md").read_bytes() == b"@auto-bridge/bridge-notes/CLAUDE.md\r\n"
    assert not list(projeto.rglob("CLAUDE.backup_*"))


def test_claude_md_da_raiz_acrescentado_com_backup_e_sem_duplicar(projeto):
    original = b"# Regras do projeto\r\n\r\nUse tabs."  # sem quebra no fim
    (projeto / "CLAUDE.md").write_bytes(original)
    r = _iniciar(projeto)
    assert r["claude_md"]["mudou"] is True and r["claude_md"]["criado"] is False
    backup = r["claude_md"]["backup"]
    assert backup.parent == projeto / "auto-bridge" / "x_backup" / "iniciar" and backup.read_bytes() == original
    assert backup.name.startswith("CLAUDE.backup_") and backup.suffix == ".md"
    texto = (projeto / "CLAUDE.md").read_bytes()
    assert texto == b"# Regras do projeto\r\n\r\nUse tabs.\r\n@auto-bridge/bridge-notes/CLAUDE.md\r\n"
    # segunda rodada: não duplica nem faz outro backup
    assert iniciar.ligar_claude_md(projeto) == {"mudou": False, "criado": False, "backup": None,
                                                "acrescentadas": []}  # fmt: skip
    assert (projeto / "CLAUDE.md").read_bytes() == texto
    assert len(list(projeto.rglob("CLAUDE.backup_*"))) == 1
    assert not list(projeto.glob("*.backup_*"))  # nada solto na raiz do projeto


def test_gitignore_da_raiz_criado_acrescentado_e_sem_duplicar(projeto):
    r = _iniciar(projeto)
    assert r["gitignore"]["criado"] is True
    linhas = (projeto / ".gitignore").read_bytes().split(b"\r\n")
    assert linhas[:-1] == [linha.encode() for linha in iniciar.LINHAS_GITIGNORE] and linhas[-1] == b""
    assert iniciar.ajustar_gitignore(projeto)["mudou"] is False


def test_gitignore_existente_ganha_so_as_linhas_que_faltam(tmp_path):
    p = tmp_path / "p"
    p.mkdir()
    original = "node_modules/\n__pycache__/\n"
    (p / ".gitignore").write_text(original, encoding="utf-8", newline="")
    r = iniciar.ajustar_gitignore(p)
    assert r["acrescentadas"] == ["auto-bridge/tools-bridge/.venv/", "auto-bridge/bridge-notes/execucoes/",
                                  "auto-bridge/tools-bridge/observa/.observa.log", "x_backup/",
                                  "auto-bridge/bridge-notes/instalacao.json"]  # fmt: skip
    assert r["backup"].read_text(encoding="utf-8") == original
    assert r["backup"].parent == p / "auto-bridge" / "x_backup" / "iniciar"
    assert r["backup"].name.startswith(".gitignore.backup_")
    assert not list(p.glob("*.backup_*"))  # nada solto na raiz do projeto
    texto = (p / ".gitignore").read_text(encoding="utf-8")
    assert texto.count("__pycache__/") == 1
    assert iniciar.ajustar_gitignore(p)["mudou"] is False
    assert (p / ".gitignore").read_text(encoding="utf-8") == texto


# ── soul.md e CLAUDE.md gerados ──────────────────────────────────────────────


def test_soul_e_claude_md_sem_variavel_sobrando_e_com_os_nomes_do_projeto(projeto):
    r = _iniciar(projeto)
    for nome in ("soul.md", "CLAUDE.md", "ponte.md", "andamento.md"):
        texto = r["notas"][nome].read_text(encoding="utf-8")
        assert "{{" not in texto and "}}" not in texto, nome
        assert "ponte_ab_" not in texto and "ponte-autobridge" not in texto, nome
    soul = r["notas"]["soul.md"].read_text(encoding="utf-8")
    for acao in configuracao.ACOES:
        assert f"`ponte_fx_{acao}`" in soul
    assert "`ponte-falso`" in soul and str(projeto.resolve()) in soul
    claude = r["notas"]["CLAUDE.md"].read_text(encoding="utf-8")
    assert "auto-bridge\\bridge-notes\\ponte.md" in claude
    assert "`ponte_fx_`" in claude
    for texto in (soul, claude):
        for marca in ("base:inicio", "base:fim", "projeto:inicio", "projeto:fim"):
            assert texto.count(f"<!-- auto-bridge:{marca} -->") == 1
        assert texto.index("base:fim") < texto.index("projeto:inicio")


def test_regras_do_dominio_e_comando_de_testes_no_bloco_do_projeto(projeto):
    r = _iniciar(projeto)
    arq = r["bridge_yaml"]
    texto = arq.read_text(encoding="utf-8")
    texto = texto.replace('"<comando de testes do projeto>"', '"poetry run pytest"')
    texto = texto.replace('- "<regra do domínio, escrita pelo dono>"',
                          '- "Nunca somar moedas diferentes."\n  - "Números vêm das tools."')  # fmt: skip
    arq.write_text(texto, encoding="utf-8")
    assert iniciar.sinais_pendentes(arq) == []
    notas = iniciar.gerar_notas(r["alvo"])
    for nome in ("soul.md", "CLAUDE.md"):
        t = notas[nome].read_text(encoding="utf-8")
        bloco = t[t.index("projeto:inicio"):t.index("projeto:fim")]
        assert "- Nunca somar moedas diferentes.\n- Números vêm das tools." in bloco
    claude = notas["CLAUDE.md"].read_text(encoding="utf-8")
    assert "`poetry run pytest`" in claude and "590 s" in claude


def test_variavel_desconhecida_no_modelo_e_erro():
    with pytest.raises(iniciar.ErroIniciar, match="nao.existe"):
        iniciar.renderizar("a {{nao.existe}} b", {"x": "1"})
    assert iniciar.renderizar("{{ x }}-{{x}}", {"x": "1"}) == "1-1"


def test_tudo_o_que_o_iniciar_cria_sai_em_crlf_e_o_que_existia_fica_em_lf(projeto):
    (projeto / "CLAUDE.md").write_bytes(b"lf\nsem crlf\n")
    r = _iniciar(projeto)
    gerados = [r["bridge_yaml"], *r["notas"].values(), projeto / ".gitignore"]
    for arq in gerados:
        dados = arq.read_bytes()
        assert dados.count(b"\n") == dados.count(b"\r\n") > 0, arq
    assert (projeto / "CLAUDE.md").read_bytes() == b"lf\nsem crlf\n@auto-bridge/bridge-notes/CLAUDE.md\n"


# ── Arquivo do cliente: CLAUDE.md e .gitignore que já existem ───────────────

BOM = b"\xef\xbb\xbf"
CASOS_FIM_DE_LINHA = {  # nome: (bytes originais, fim de linha esperado nas linhas novas)
    "lf": (b"# Regras\n\nnode_modules/\n", b"\n"),
    "crlf": (b"# Regras\r\n\r\nnode_modules/\r\n", b"\r\n"),
    "misturado_mais_lf": (b"a\nb\nc\r\nd\n", b"\n"),
    "misturado_mais_crlf": (b"a\r\nb\r\nc\nd\r\n", b"\r\n"),
    "misturado_empate": (b"a\r\nb\n", b"\r\n"),
    "lf_sem_quebra_no_fim": (b"a\nb\nsem quebra", b"\n"),
    "crlf_sem_quebra_no_fim": (b"a\r\nb\r\nsem quebra", b"\r\n"),
    "uma_linha_sem_quebra": (b"so uma linha", b"\r\n"),
    "vazio": (b"", b"\r\n"),
    "bom_lf": (BOM + b"# Regras \xc3\xa7\xc3\xa3o\nx\n", b"\n"),
    "bom_crlf": (BOM + b"# Regras\r\nx\r\n", b"\r\n"),
}


@pytest.mark.parametrize("arquivo", ["CLAUDE.md", ".gitignore"])
@pytest.mark.parametrize("caso", sorted(CASOS_FIM_DE_LINHA))
def test_arquivo_existente_conserva_os_bytes_e_o_fim_de_linha(tmp_path, arquivo, caso):
    original, eol = CASOS_FIM_DE_LINHA[caso]
    p = tmp_path / "p"
    p.mkdir()
    (p / arquivo).write_bytes(original)
    r = iniciar.ligar_claude_md(p) if arquivo == "CLAUDE.md" else iniciar.ajustar_gitignore(p)
    depois = (p / arquivo).read_bytes()
    assert r["mudou"] is True and r["criado"] is False
    assert r["backup"].read_bytes() == original
    assert depois.startswith(original)  # byte a byte, BOM incluído
    resto = depois[len(original):]
    if original and not original.endswith(b"\n"):
        assert resto.startswith(eol)
        resto = resto[len(eol):]
    assert resto == eol.join(linha.encode() for linha in r["acrescentadas"]) + eol
    if eol == b"\n":
        assert b"\r" not in resto
    else:
        assert resto.count(b"\n") == resto.count(b"\r\n")
    # segunda rodada: nada muda, nenhum backup novo
    seg = iniciar.ligar_claude_md(p) if arquivo == "CLAUDE.md" else iniciar.ajustar_gitignore(p)
    assert seg == {"mudou": False, "criado": False, "backup": None, "acrescentadas": []}
    assert (p / arquivo).read_bytes() == depois


@pytest.mark.parametrize("eol", [b"\n", b"\r\n"])
@pytest.mark.parametrize("bom", [b"", BOM])
def test_arquivo_ja_com_as_linhas_fica_intacto_e_sem_backup(tmp_path, eol, bom):
    p = tmp_path / "p"
    p.mkdir()
    claude = bom + eol.join([b"# meu", b"  @auto-bridge/bridge-notes/CLAUDE.md  "]) + eol
    gitignore = bom + eol.join(linha.encode() for linha in iniciar.LINHAS_GITIGNORE)  # sem quebra no fim
    (p / "CLAUDE.md").write_bytes(claude)
    (p / ".gitignore").write_bytes(gitignore)
    assert iniciar.ligar_claude_md(p)["mudou"] is False
    assert iniciar.ajustar_gitignore(p)["mudou"] is False
    assert (p / "CLAUDE.md").read_bytes() == claude and (p / ".gitignore").read_bytes() == gitignore
    assert not (p / "auto-bridge").exists()


def test_fim_de_linha_pelo_mais_usado():
    assert iniciar.fim_de_linha(b"a\nb\n") == b"\n"
    assert iniciar.fim_de_linha(b"a\r\nb\r\n") == b"\r\n"
    assert iniciar.fim_de_linha(b"a\nb\nc\r\n") == b"\n"
    assert iniciar.fim_de_linha(b"a\r\nb\n") == b"\r\n"
    assert iniciar.fim_de_linha(b"sem quebra") == b"\r\n"


# ── --sem-quadro ─────────────────────────────────────────────────────────────


def _backlog_proibido(monkeypatch):
    def nunca(*_a, **_k):
        raise AssertionError("o iniciar tentou criar o quadro com --sem-quadro")

    monkeypatch.setattr(iniciar, "achar_backlog", lambda: "C:\\backlog-falso.exe")
    monkeypatch.setattr(iniciar, "criar_kanban", nunca)


def test_sem_quadro_nao_cria_nem_avisa_e_o_bridge_yaml_tem_o_nome(projeto, monkeypatch):
    _backlog_proibido(monkeypatch)
    r = _iniciar(projeto, sem_quadro=True)
    assert r["kanban"] is None
    assert not any("backlog" in a.lower() or "quadro" in a.lower() for a in r["avisos"])
    assert not (projeto / "auto-bridge" / "bridge-notes" / "backlog").exists()
    dados = yaml.safe_load((projeto / "auto-bridge" / "bridge.yaml").read_text(encoding="utf-8"))
    assert dados["kanban"]["nome"] == "Projeto Falso · auto-bridge"


def test_sem_quadro_na_linha_de_comando_nao_pergunta_o_nome_do_quadro(projeto, capsys, tmp_path, monkeypatch):
    _backlog_proibido(monkeypatch)
    respostas = iter(["", ""])  # testes e regra: Enter
    perguntas = []

    def perguntar(texto):
        perguntas.append(texto)
        return next(respostas)

    saida = _main_ok(projeto, tmp_path, capsys, "--sem-quadro", perguntar=perguntar)
    assert len(perguntas) == 2 and not any("quadro" in q for q in perguntas)
    avisos = [linha for linha in saida.splitlines() if linha.startswith("AVISO")]
    assert not any("backlog" in a.lower() or "quadro" in a.lower() for a in avisos), avisos
    assert "backlog" not in saida.lower()


@pytest.mark.parametrize("extra", [["--sem-perguntas"], []])
def test_sem_quadro_com_kanban_e_erro_sem_gravar(projeto, capsys, tmp_path, extra):
    rc = iniciar.main(["--destino", str(projeto), "--nome", "Falso", "--servidor", "ponte-falso",
                       "--prefixo", "ponte_fx_", "--sem-quadro", "--kanban", "Meu quadro", *extra],
                      perguntar=lambda _t: pytest.fail("perguntou"), config_desktop=tmp_path / "n.json")  # fmt: skip
    assert rc == 1 and "--sem-quadro e --kanban juntos" in capsys.readouterr().out
    assert list(projeto.iterdir()) == []
    with pytest.raises(iniciar.ErroIniciar, match="juntos"):
        _iniciar(projeto, kanban="Q", sem_quadro=True)
    assert list(projeto.iterdir()) == []


# ── Dois projetos no mesmo Desktop (config falso) ────────────────────────────


def _venv_falso(alvo: Path) -> Path:
    """Sem uv sync: só o arquivo do Python do .venv, para o registrar aceitar."""
    py = alvo / "tools-bridge" / ".venv" / "Scripts" / "python.exe"
    py.parent.mkdir(parents=True)
    py.write_bytes(b"")
    return alvo / "tools-bridge"


def test_dois_projetos_com_nomes_diferentes_convivem_e_o_terceiro_repetido_e_recusado(tmp_path):
    desktop = tmp_path / "Claude" / "claude_desktop_config.json"
    desktop.parent.mkdir()
    desktop.write_text(json.dumps({"mcpServers": {"ponte-autobridge": {"command": "x", "args": ["m.py"]}}}),
                       encoding="utf-8")  # fmt: skip
    copias = {}
    for pasta, servidor, prefixo in (("a", "ponte-a", "ponte_a_"), ("b", "ponte-b", "ponte_b_")):
        (tmp_path / pasta).mkdir()
        r = _iniciar(tmp_path / pasta, servidor=servidor, prefixo=prefixo, config_desktop=desktop)
        assert not any("Claude Desktop já tem" in a for a in r["avisos"])
        cfg = configuracao.carregar(r["bridge_yaml"])
        assert registrar.registrar_no_desktop(desktop, cfg.servidor, _venv_falso(r["alvo"]))["mudou"]
        copias[pasta] = cfg
    servidores = json.loads(desktop.read_text(encoding="utf-8"))["mcpServers"]
    assert set(servidores) == {"ponte-autobridge", "ponte-a", "ponte-b"}
    assert servidores["ponte-a"]["args"][0] != servidores["ponte-b"]["args"][0]
    assert set(copias["a"].tools.values()).isdisjoint(copias["b"].tools.values())
    # terceira cópia com o servidor da primeira: o iniciar avisa e o registrar recusa
    (tmp_path / "c").mkdir()
    r = _iniciar(tmp_path / "c", servidor="ponte-a", prefixo="ponte_c_", config_desktop=desktop)
    assert any('já tem um servidor "ponte-a"' in a for a in r["avisos"])
    antes = desktop.read_bytes()
    with pytest.raises(registrar.ErroRegistro, match="ponte-a"):
        registrar.registrar_no_desktop(desktop, "ponte-a", _venv_falso(r["alvo"]))
    assert desktop.read_bytes() == antes


# ── Kanban ───────────────────────────────────────────────────────────────────


def test_sem_backlog_instalado_o_iniciar_segue_e_avisa(projeto):
    r = _iniciar(projeto)
    assert r["kanban"][0] is False
    assert any("backlog" in a and "não encontrado" in a for a in r["avisos"])
    assert not (projeto / "auto-bridge" / "bridge-notes" / "backlog").exists()
    assert (projeto / "auto-bridge" / "bridge-notes" / "soul.md").is_file()


def test_backlog_que_falha_nao_para_o_iniciar(projeto, tmp_path, monkeypatch):
    monkeypatch.setattr(iniciar, "achar_backlog", lambda: str(tmp_path / "nao-existe" / "backlog.exe"))
    r = _iniciar(projeto)
    assert r["kanban"][0] is False and any("backlog init falhou" in a for a in r["avisos"])
    assert (projeto / ".gitignore").is_file()


@pytest.mark.skipif(shutil.which("backlog") is None, reason="Backlog.md não instalado nesta máquina")
def test_com_backlog_instalado_cria_o_quadro_em_bridge_notes(projeto, monkeypatch):
    monkeypatch.setattr(iniciar, "achar_backlog", lambda: shutil.which("backlog"))
    r = _iniciar(projeto, kanban="Quadro · Falso")
    assert r["kanban"][0] is True, r["kanban"][1]
    config = projeto / "auto-bridge" / "bridge-notes" / "backlog" / "config.yml"
    assert 'project_name: "Quadro · Falso"' in config.read_text(encoding="utf-8")
    assert 'statuses: ["A fazer", "Especificar", "Em execução", "Em teste", "Entregue"]' in config.read_text(encoding="utf-8")
    assert 'default_status: "A fazer"' in config.read_text(encoding="utf-8")
    assert not (projeto / "backlog").exists()


# ── Linha de comando ─────────────────────────────────────────────────────────


def test_sem_perguntas_campo_faltando_e_erro_com_o_nome_do_campo(projeto, capsys, tmp_path):
    rc = iniciar.main(["--destino", str(projeto), "--nome", "X", "--sem-perguntas"],
                      config_desktop=tmp_path / "nao.json")  # fmt: skip
    saida = capsys.readouterr().out
    assert rc == 1 and "--servidor" in saida and "--prefixo" in saida and "--nome" not in saida
    assert list(projeto.iterdir()) == []


def test_campo_faltando_e_perguntado_no_terminal(projeto, capsys, tmp_path):
    # vazio repete; Enter aceita o quadro padrão; Enter no comando de testes e na regra deixa para depois
    respostas = iter(["", "ponte-perg", "ponte_pg_", "", "", ""])
    perguntas = []

    def perguntar(texto):
        perguntas.append(texto)
        return next(respostas)

    rc = iniciar.main(["--destino", str(projeto), "--nome", "Perguntado"], perguntar=perguntar,
                      config_desktop=tmp_path / "nao.json")  # fmt: skip
    assert rc == 0, capsys.readouterr().out
    assert len(perguntas) == 6 and "servidor" in perguntas[0] and "quadro" in perguntas[3]
    assert "testes" in perguntas[4] and "regra" in perguntas[5].lower()
    cfg = configuracao.carregar(projeto / "auto-bridge" / "bridge.yaml")
    assert (cfg.servidor, cfg.prefixo) == ("ponte-perg", "ponte_pg_")


def test_main_imprime_os_comandos_do_dono_e_nao_registra(projeto, capsys, tmp_path):
    desktop = tmp_path / "Claude" / "claude_desktop_config.json"
    rc = iniciar.main(["--destino", str(projeto), "--nome", "Falso", "--servidor", "ponte-falso",
                       "--prefixo", "ponte_fx_", "--sem-perguntas"], config_desktop=desktop)  # fmt: skip
    saida = capsys.readouterr().out
    alvo = projeto / "auto-bridge"
    assert rc == 0, saida
    assert "uv sync --project tools-bridge" in saida
    assert "tools-bridge\\.venv\\Scripts\\python.exe tools-bridge\\ponte\\registrar.py" in saida
    assert str(alvo / "bridge-notes" / "soul.md") in saida and f"cd {alvo}" in saida
    assert "AVISO" in saida and "backlog" in saida
    assert not desktop.exists()  # não registrou
    assert not (alvo / "tools-bridge" / ".venv").exists()  # não rodou uv sync


def test_main_recusa_com_erro_visivel(projeto, capsys, tmp_path):
    rc = iniciar.main(["--destino", str(projeto), "--nome", "Falso", "--servidor", "ponte-autobridge",
                       "--prefixo", "ponte_fx_", "--sem-perguntas"], config_desktop=tmp_path / "n.json")  # fmt: skip
    assert rc == 1 and capsys.readouterr().out.startswith("ERRO  servidor 'ponte-autobridge' é o do modelo")
    assert list(projeto.iterdir()) == []


# ── --testes, --regra e a lista final ────────────────────────────────────────

TESTES_DIFICIL = 'uv run pytest -q -k "não: lento" --tb=short'
REGRAS_DIFICEIS = ['Nunca somar "moedas" diferentes: real e dólar.', "Números vêm das tools; nada de estimativa."]


def _main_ok(projeto, tmp_path, capsys, *extra, perguntar=None):
    argv = ["--destino", str(projeto), "--nome", "Falso", "--servidor", "ponte-falso", "--prefixo", "ponte_fx_",
            *extra]  # fmt: skip
    kw = {"perguntar": perguntar} if perguntar else {}
    rc = iniciar.main(argv, config_desktop=tmp_path / "nao.json", **kw)
    saida = capsys.readouterr().out
    assert rc == 0, saida
    return saida


def test_testes_e_regras_entram_no_bridge_yaml_sem_sinal_nem_aviso(projeto, tmp_path, capsys):
    saida = _main_ok(projeto, tmp_path, capsys, "--testes", TESTES_DIFICIL, "--regra", REGRAS_DIFICEIS[0],
                     "--regra", REGRAS_DIFICEIS[1], "--sem-perguntas")  # fmt: skip
    alvo = projeto / "auto-bridge"
    arq = alvo / "bridge.yaml"
    configuracao.carregar(arq)  # carrega como a ponte carrega
    dados = yaml.safe_load(arq.read_text(encoding="utf-8"))
    assert dados["execucao"]["comando_testes"] == TESTES_DIFICIL
    assert dados["regras_do_dominio"] == REGRAS_DIFICEIS
    assert iniciar.sinais_pendentes(arq) == []
    for nome in ("bridge.yaml", "bridge-notes/soul.md", "bridge-notes/CLAUDE.md"):
        texto = (alvo / nome).read_text(encoding="utf-8")
        assert "<comando de testes" not in texto and "<regra do domínio" not in texto, nome
    for nome in ("soul.md", "CLAUDE.md"):
        texto = (alvo / "bridge-notes" / nome).read_text(encoding="utf-8")
        bloco = texto[texto.index("projeto:inicio"):texto.index("projeto:fim")]
        assert f"- {REGRAS_DIFICEIS[0]}\n- {REGRAS_DIFICEIS[1]}" in bloco, nome
    assert TESTES_DIFICIL in (alvo / "bridge-notes" / "CLAUDE.md").read_text(encoding="utf-8")
    assert "<sinais>" not in saida and "valor-modelo" not in saida
    assert "preencha os <sinais>" not in saida.lower()


def test_sem_as_opcoes_e_sem_perguntas_fica_o_valor_modelo_e_o_aviso(projeto, tmp_path, capsys):
    saida = _main_ok(projeto, tmp_path, capsys, "--sem-perguntas")
    assert "AVISO bridge.yaml da cópia com valor-modelo entre <sinais>" in saida
    assert iniciar.sinais_pendentes(projeto / "auto-bridge" / "bridge.yaml") == [
        "execucao.comando_testes", "regras_do_dominio"]  # fmt: skip


def test_sem_as_opcoes_no_terminal_pergunta_e_enter_deixa_para_depois(projeto, tmp_path, capsys):
    respostas = iter(["pytest -q", "Regra um.", "Regra: dois.", ""])
    perguntas = []

    def perguntar(texto):
        perguntas.append(texto)
        return next(respostas)

    _main_ok(projeto, tmp_path, capsys, "--kanban", "Q", perguntar=perguntar)
    assert len(perguntas) == 4 and "testes" in perguntas[0] and all("regra" in p.lower() for p in perguntas[1:])
    dados = yaml.safe_load((projeto / "auto-bridge" / "bridge.yaml").read_text(encoding="utf-8"))
    assert dados["execucao"]["comando_testes"] == "pytest -q"
    assert dados["regras_do_dominio"] == ["Regra um.", "Regra: dois."]
    # Enter nas duas: fica para depois (valor-modelo e aviso)
    outro = tmp_path / "outro"
    outro.mkdir()
    vazias = iter(["", ""])
    saida = _main_ok(outro, tmp_path, capsys, "--kanban", "Q", perguntar=lambda _t: next(vazias))
    assert "valor-modelo entre <sinais>" in saida


@pytest.mark.parametrize("opcao", [["--testes", "a\nb"], ["--regra", "x\ty"], ["--regra", "  "], ["--testes", " "]])
def test_testes_ou_regra_invalidos_sao_recusados_sem_gravar(projeto, tmp_path, capsys, opcao):
    rc = iniciar.main(["--destino", str(projeto), "--nome", "F", "--servidor", "ponte-falso", "--prefixo", "ponte_fx_",
                       *opcao, "--sem-perguntas"], config_desktop=tmp_path / "nao.json")  # fmt: skip
    assert rc == 1 and capsys.readouterr().out.startswith("ERRO")
    assert list(projeto.iterdir()) == []


def test_lista_final_na_ordem_com_os_comandos_completos(projeto, tmp_path, capsys):
    saida = _main_ok(projeto, tmp_path, capsys, "--sem-perguntas")
    alvo = projeto / "auto-bridge"
    marcos = [
        "<sinais>",
        "uv sync --project tools-bridge",
        "tools-bridge\\.venv\\Scripts\\python.exe tools-bridge\\ponte\\registrar.py",
        "powershell -NoProfile -ExecutionPolicy Bypass -File .\\doctor.ps1",
        "git add -A",
        "git commit -m",
        "pontes de todos os projetos",
        "Reinicie o Claude Desktop",
        "Project",
        f"cole o conteúdo de {alvo / 'bridge-notes' / 'soul.md'}",
        "Add folder",
    ]
    lista = saida[saida.index("Próximos passos"):]
    posicoes = [lista.find(m) for m in marcos]
    assert all(p >= 0 for p in posicoes), list(zip(marcos, posicoes))
    assert posicoes == sorted(posicoes), list(zip(marcos, posicoes))
    assert f"cd {alvo}" in lista and f"cd {projeto.resolve()}" in lista


def test_lista_final_sem_sinais_nao_pede_para_preencher(projeto, tmp_path, capsys):
    saida = _main_ok(projeto, tmp_path, capsys, "--testes", "pytest", "--regra", "R.", "--sem-perguntas")
    lista = saida[saida.index("Próximos passos"):]
    assert "<sinais>" not in lista and lista.lstrip().splitlines()[1].lstrip().startswith("1.")
    assert "uv sync" in lista.splitlines()[2] or "uv sync" in "\n".join(lista.splitlines()[1:4])


def test_lista_final_cita_as_pontes_registradas_no_desktop(projeto, tmp_path, capsys):
    desktop = tmp_path / "Claude" / "claude_desktop_config.json"
    desktop.parent.mkdir()
    desktop.write_text(json.dumps({"mcpServers": {"ponte-x": {"command": "p", "args": ["s.py"]},
                                                  "ponte-y": {"command": "p", "args": ["t.py"]}}}),
                       encoding="utf-8")  # fmt: skip
    rc = iniciar.main(["--destino", str(projeto), "--nome", "F", "--servidor", "ponte-falso", "--prefixo", "ponte_fx_",
                       "--sem-perguntas"], config_desktop=desktop)  # fmt: skip
    saida = capsys.readouterr().out
    assert rc == 0 and "ponte-x, ponte-y" in saida


@pytest.mark.parametrize(("opcao", "valor"), [(None, True), ("ligada", True), ("desligada", False), ("Desligada", False)])
def test_autonomia_da_instalacao_nova_ligada_sem_a_opcao_e_desligada_com_ela(projeto, opcao, valor):
    """Sem a opção, a autonomia nasce ligada; com desligada, o campo sai false, com o comentário dos dois
    valores na mesma coluna e o arquivo em CRLF."""
    r = _iniciar(projeto, autonomia=opcao)
    arq = r["bridge_yaml"]
    assert r["autonomia"] is valor and configuracao.autonomia(arq) == (valor, None)
    linhas = arq.read_bytes().decode("utf-8").split("\r\n")
    k = next(i for i, x in enumerate(linhas) if x.startswith("autonomia:"))
    modelo = (iniciar.TEMPLATES / "bridge.yaml").read_bytes().decode("utf-8").split("\r\n")
    j = next(i for i, x in enumerate(modelo) if x.startswith("autonomia:"))
    assert linhas[k].index("#") == modelo[j].index("#") and linhas[k + 1] == modelo[j + 1]
    assert linhas[k].startswith(f"autonomia: {'true' if valor else 'false'} ")
    assert b"\n" not in arq.read_bytes().replace(b"\r\n", b"")


@pytest.mark.parametrize(("opcao", "valor"), [(None, True), ("ligado", True), ("desligado", False), ("Desligado", False)])
def test_tester_da_instalacao_nova_ligado_sem_a_opcao_e_desligado_com_ela(projeto, opcao, valor):
    """Sem a opção, o tester nasce ligado; com desligado, o campo sai false, com o comentário na mesma coluna,
    as linhas de execucao (partes_testes, partes_juntas, preparo_testes) e o arquivo em CRLF."""
    import yaml

    r = _iniciar(projeto, tester=opcao)
    arq = r["bridge_yaml"]
    dados = yaml.safe_load(arq.read_text(encoding="utf-8"))
    assert r["tester"] is valor and dados["tester"] is valor
    assert (dados["execucao"]["partes_testes"], dados["execucao"]["partes_juntas"], dados["execucao"]["preparo_testes"]) == ([], 1, None)
    linhas = arq.read_bytes().decode("utf-8").split("\r\n")
    k = next(i for i, x in enumerate(linhas) if x.startswith("tester:"))
    modelo = (iniciar.TEMPLATES / "bridge.yaml").read_bytes().decode("utf-8").split("\r\n")
    j = next(i for i, x in enumerate(modelo) if x.startswith("tester:"))
    assert linhas[k].index("#") == modelo[j].index("#") and linhas[k + 1] == modelo[j + 1]
    assert b"\n" not in arq.read_bytes().replace(b"\r\n", b"")


def test_tester_invalido_recusa_sem_gravar(projeto):
    with pytest.raises(iniciar.ErroIniciar, match="--tester aceita ligado ou desligado"):
        _iniciar(projeto, tester="talvez")
    assert not (projeto / "auto-bridge").exists()


@pytest.mark.parametrize(("opcao", "valor"), [(None, True), ("ligado", True), ("desligado", False), ("DESLIGADO", False)])
def test_revisor_da_instalacao_nova_ligado_sem_a_opcao_e_desligado_com_ela(projeto, opcao, valor):
    """Sem a opção, o revisor nasce ligado; com desligado, o campo sai false, com o comentário na mesma coluna e
    o arquivo em CRLF; o tester não muda."""
    import yaml

    r = _iniciar(projeto, revisor=opcao)
    arq = r["bridge_yaml"]
    dados = yaml.safe_load(arq.read_text(encoding="utf-8"))
    assert r["revisor"] is valor and dados["revisor"] is valor and dados["tester"] is True
    linhas = arq.read_bytes().decode("utf-8").split("\r\n")
    k = next(i for i, x in enumerate(linhas) if x.startswith("revisor:"))
    modelo = (iniciar.TEMPLATES / "bridge.yaml").read_bytes().decode("utf-8").split("\r\n")
    j = next(i for i, x in enumerate(modelo) if x.startswith("revisor:"))
    assert linhas[k].index("#") == modelo[j].index("#") and linhas[k + 1] == modelo[j + 1]
    assert linhas[k - 2].startswith("tester:")
    assert b"\n" not in arq.read_bytes().replace(b"\r\n", b"")


def test_revisor_invalido_recusa_sem_gravar(projeto):
    with pytest.raises(iniciar.ErroIniciar, match="--revisor aceita ligado ou desligado"):
        _iniciar(projeto, revisor="talvez")
    assert not (projeto / "auto-bridge").exists()


@pytest.mark.parametrize(("opcao", "valor"), [(None, True), ("ligada", True), ("desligada", False), ("DESLIGADA", False)])
def test_fila_da_instalacao_nova_ligada_sem_a_opcao_e_desligada_com_ela(projeto, opcao, valor):
    """Sem a opção, a fila nasce ligada; com desligada, o campo sai false, com o comentário na mesma coluna, logo
    depois do revisor, e o arquivo em CRLF; o tester e o revisor não mudam."""
    import yaml

    r = _iniciar(projeto, fila=opcao)
    arq = r["bridge_yaml"]
    dados = yaml.safe_load(arq.read_text(encoding="utf-8"))
    assert r["fila"] is valor and dados["fila"] is valor and dados["tester"] is True and dados["revisor"] is True
    linhas = arq.read_bytes().decode("utf-8").split("\r\n")
    k = next(i for i, x in enumerate(linhas) if x.startswith("fila:"))
    modelo = (iniciar.TEMPLATES / "bridge.yaml").read_bytes().decode("utf-8").split("\r\n")
    j = next(i for i, x in enumerate(modelo) if x.startswith("fila:"))
    assert linhas[k].index("#") == modelo[j].index("#") and linhas[k + 1] == modelo[j + 1]
    assert linhas[k - 2].startswith("revisor:")
    assert b"\n" not in arq.read_bytes().replace(b"\r\n", b"")


def test_fila_invalida_recusa_sem_gravar(projeto):
    with pytest.raises(iniciar.ErroIniciar, match="--fila aceita ligada ou desligada"):
        _iniciar(projeto, fila="ligado")
    assert not (projeto / "auto-bridge").exists()


def test_bilhetes_da_fila_do_modelo_nao_vao_para_a_copia(projeto):
    """A pasta da fila do modelo fica de fora da cópia, também com bilhetes nela."""
    assert iniciar._ignorar(str(iniciar.MODELO / "bridge-notes"), ["fila", "ponte.md"]) == {"fila"}
    alvo = _iniciar(projeto)["alvo"]
    assert not (alvo / "bridge-notes" / "fila").exists()


def test_os_textos_trazem_os_tres_papeis_e_a_regra_de_fechar():
    """O método diz os papéis (desenvolvedor, tester e revisor), que o tester é um programa sem modelo, a regra de
    fechar e que o parecer do revisor é apoio, nos textos que vão para o projeto; nenhum diz mais "em breve"."""
    raiz = iniciar.TEMPLATES.parent
    trabalho = (raiz / "knowledge-bridge" / "regras" / "trabalho.md").read_text(encoding="utf-8")
    secao = trabalho.split("### 10.1", 1)[1]
    for t in ("**desenvolvedor:**", "**tester:**", "**programa**", "**não gasta modelo**", "**revisor:**", "**só de leitura**",
              "**O parecer é apoio.**", 'nunca conta como "sem correção"', "a revisão do chat continua sendo a que vale",
              "**último commit de código passando**", "nunca conta como passou", "decisão do Product Owner, 26/12/2026", "27/12/2026"):  # fmt: skip
        assert t in secao, t
    assert "Em breve" not in secao
    for arq, trechos in (("templates/CLAUDE.md", ("Com o tester ligado", "nunca a suíte inteira", "--esperar", "§10.1")),
                         ("templates/soul.md", ("o **desenvolvedor**", "o **tester**", "**revisor**", "último commit de código passando",
                                                "**O parecer é apoio:**")),
                         ("knowledge-bridge/ciclo/ciclo.md", ("**desenvolvedor**", "**tester**", "**revisor**", "26/12/2026", "é apoio")),
                         ("docs/03-dia-a-dia.md", ("**O tester.**", "**programa**", "Ligar e desligar o tester", "**O revisor.**",
                                                   "**O parecer é apoio:**", "revisor: false")),
                         ("docs/04-atualizar-o-metodo.md", ("## O tester numa cópia já instalada", "Sem o campo, vale desligado",
                                                            "## O revisor numa cópia já instalada")),
                         ("README.md", ("*tester*", "*revisor*")), ("README.en.md", ("*tester*", "*reviewer*"))):  # fmt: skip
        texto = (raiz / arq).read_text(encoding="utf-8")
        for t in trechos:
            assert t in texto, (arq, t)
        assert "em breve" not in texto.lower() and "coming soon" not in texto.lower(), arq


def test_os_textos_trazem_a_fila_de_verdade():
    """A fila de bilhetes deixou de ser prevista: o ciclo, o trabalho.md, o soul.md e os guias dizem como ela anda,
    quando para, que nada chega à main por ela e que o chat revisa todos os lotes no fim."""
    raiz = iniciar.TEMPLATES.parent
    ciclo = (raiz / "knowledge-bridge" / "ciclo" / "ciclo.md").read_text(encoding="utf-8")
    secao = ciclo.split("## 5. Fila de bilhetes", 1)[1]
    assert "Prevista" not in secao and "ainda não faz" not in secao
    for t in ("até **3 Sprints aprovadas**", "bridge-notes\\fila\\", "**Tester ou revisor desligado: a fila não anda.**",
              "**para a fila sozinha**", "**nada recomeça sozinho**", "**Nada chega à `main` nem a \"Entregue\" pela fila:**",
              "da primeira à última"):  # fmt: skip
        assert t in secao, t
    secao_junta = " ".join(secao.split())
    for t in ('**"aguardando"**: a fila começa quando a primeira Sprint for entregue', "inclusive no intervalo entre duas Sprints",
              "se a Sprint seguinte já começou, o pedido vai para ela", "antes de a próxima começar"):  # fmt: skip
        assert t in secao_junta, t
    trabalho = (raiz / "knowledge-bridge" / "regras" / "trabalho.md").read_text(encoding="utf-8").split("### 10.2 A fila de bilhetes", 1)[1]
    trabalho = " ".join(trabalho.split())  # as frases quebram a linha no meio
    for t in ("**Não há junção à `main`**", "Sprint k de n", "da primeira à última", "Nada recomeça sozinho", "Tester ou revisor desligado",
              '"aguardando"', "O Parar vale também no intervalo entre duas Sprints", "antes de a próxima começar"):  # fmt: skip
        assert t in trabalho, t
    for arq, trechos in (("templates/soul.md", ("**A fila de bilhetes.**", "bridge-notes\\fila\\", "da primeira à última", "no máximo 2")),
                         ("docs/03-dia-a-dia.md", ("**A fila de bilhetes.**", "A fila parou: <motivo>", "**Nada chega à `main` pela fila:**",
                                                  "a fila começa quando a primeira Sprint for entregue", "entre uma Sprint e a outra")),
                         ("docs/04-atualizar-o-metodo.md", ("## A fila de bilhetes numa cópia já instalada", "fila: true  "))):  # fmt: skip
        texto = (raiz / arq).read_text(encoding="utf-8")
        for t in trechos:
            assert t in texto, (arq, t)
        assert "fila prevista" not in texto.lower(), arq


@pytest.mark.parametrize("opcao", ["sim", "true", "", "ligado"])
def test_autonomia_invalida_recusa_antes_de_gravar(projeto, opcao):
    antes = _foto(projeto)
    with pytest.raises(iniciar.ErroIniciar, match="--autonomia aceita ligada ou desligada"):
        _iniciar(projeto, autonomia=opcao)
    assert _foto(projeto) == antes


def test_main_diz_a_autonomia_e_como_mudar(projeto, capsys):
    for opcao, trecho in ((None, "OK    autonomia do chat ligada (autonomia: true no bridge.yaml)"),
                          ("desligada", "OK    autonomia do chat desligada (autonomia: false no bridge.yaml)")):  # fmt: skip
        destino = projeto / (opcao or "padrao")
        destino.mkdir()
        argv = ["--destino", str(destino), "--nome", "X", "--servidor", "ponte-x", "--prefixo", "ponte_x_", "--sem-quadro",
                "--sem-perguntas"] + ([f"--autonomia={opcao}"] if opcao else [])  # fmt: skip
        assert iniciar.main(argv, config_desktop=projeto / "nao-existe.json") == 0
        saida = capsys.readouterr().out
        assert trecho in saida and ("para desligar" in saida if opcao is None else "para ligar" in saida)


def test_docs_03_e_04_dizem_como_ligar_e_desligar_a_autonomia():
    """docs\\04: numa atualização, sem o campo vale desligada, e as duas linhas para ligar são as do modelo;
    docs\\03: como ligar e desligar, sem reiniciar."""
    modelo = (iniciar.TEMPLATES / "bridge.yaml").read_text(encoding="utf-8").splitlines()
    k = next(i for i, x in enumerate(modelo) if x.startswith("autonomia:"))
    guia04 = (RAIZ / "docs" / "04-atualizar-o-metodo.md").read_text(encoding="utf-8")
    secao = guia04.split("## A autonomia do chat numa cópia já instalada", 1)[1].split("\n## ", 1)[0]
    linhas = secao.splitlines()
    j = next(i for i, x in enumerate(linhas) if x.strip().startswith("autonomia: true"))
    assert [linhas[j][2:], linhas[j + 1][2:]] == modelo[k:k + 2]
    assert "**Sem o campo, vale desligada:**" in secao and "não acrescenta o campo" in secao
    guia03 = " ".join((RAIZ / "docs" / "03-dia-a-dia.md").read_text(encoding="utf-8").split())
    assert "**Ligar e desligar a autonomia**" in guia03 and "sem reiniciar o Claude Desktop" in guia03


def test_portao_2_e_o_entregue_com_a_autonomia_nos_textos(projeto):
    """Com a autonomia ligada, o sim do dono à fila escrita no plano vale para o bilhete de cada lote dela, dentro
    do assunto; fora dele, espera o sim ao bilhete; desligada, nada muda. O "Entregue" é do dono, ou da revisão do
    chat com a autonomia ligada (CLAUDE.md gerado e molde do bilhete), e o Origem aceita a fila, com a data do sim."""
    r = _iniciar(projeto)
    junta = lambda arq: " ".join(Path(arq).read_text(encoding="utf-8").split())  # noqa: E731
    claude = junta(r["notas"]["CLAUDE.md"])
    assert 'o "Entregue" é do Product Owner, ou da revisão do chat com a autonomia ligada' in claude
    assert 'Depois do "Entregue" (do Product Owner, ou da revisão do chat com a autonomia ligada)' in claude
    assert '"Entregue", só com o sim do Product Owner' not in claude
    soul = junta(r["notas"]["soul.md"])
    assert "- **O Gate 2:** com `false`, cada bilhete espera o sim do Product Owner." in soul
    assert "o sim dele à fila escrita no plano vale para o bilhete de cada Sprint dela, dentro do assunto que a fila descreve" in soul
    assert "espera o sim do Product Owner ao bilhete" in soul and "o Gate 1 e o Gate 2 também" not in soul
    kb = iniciar.MODELO / "knowledge-bridge"
    bilhete = junta(kb / "modelos" / "bilhete.md")
    assert 'pela fila que o Product Owner aprovou em <dd/mm> (autonomia ligada)>.' in bilhete
    assert "só com o sim do Product Owner o chat o leva" not in bilhete and "ou pela própria revisão com a autonomia ligada" in bilhete
    trabalho = junta(kb / "regras" / "trabalho.md")
    assert "o sim do Product Owner à fila escrita no plano vale para o bilhete de cada Sprint dela, dentro do assunto" in trabalho
    assert "espera o sim do Product Owner ao bilhete" in trabalho and "Com a autonomia desligada, nada muda" in trabalho
    ciclo = junta(kb / "ciclo" / "ciclo.md")
    assert "o sim à fila escrita no plano vale para o bilhete de cada Sprint dela" in ciclo
    assert "A autonomia do chat só muda o Gate 3" not in ciclo and "Com ela desligada, nada muda." in ciclo


def test_soul_gerado_e_trabalho_md_explicam_a_autonomia(projeto):
    """O soul.md gerado explica os dois valores e manda seguir o campo autonomia que a ponte devolve; o
    trabalho.md §9 traz os cinco critérios, o que continua com o dono e a fila escrita no plano."""
    r = _iniciar(projeto)
    soul = " ".join(r["notas"]["soul.md"].read_text(encoding="utf-8").split())
    for t in ("**O que a volta faz depende da autonomia.**", "**Siga o campo que a ponte devolve**",
              "sem precisar colar estas instruções de novo", "- **`false`** (ou campo ausente",
              "- **`true`** (o valor de fábrica)", "**Com os dois valores, nunca:**",
              "a sua revisão que passa nos critérios do método vale como o sim dele no Gate 3"):  # fmt: skip
        assert t in soul, t
    trabalho = " ".join((iniciar.MODELO / "knowledge-bridge" / "regras" / "trabalho.md").read_text(encoding="utf-8").split())
    for t in ("6. **A autonomia do chat.**", "todas as tarefas DONE, **sem ressalva**", "testes **sem falha nem erro**",
              "**nenhuma correção obrigatória**", "**nada além do bilhete**", "**próxima Sprint está na fila aprovada pelo Product Owner**",
              "**A fila aprovada fica escrita no plano**", "Sem fila escrita, o chat não segue sozinho",
              "**Continua só com o Product Owner**", "**Contar a cada Sprint:**", "**O Gate 1 não muda, e o Gate 2 vale pela fila:**",
              "por decisão do Product Owner, 26/12/2026"):  # fmt: skip
        assert t in trabalho, t


def test_instrucoes_geradas_dizem_o_backup_com_o_caminho_completo(projeto):
    """Backup só em auto-bridge\\x_backup\\<quem gravou>\\, nunca na raiz do projeto."""
    r = _iniciar(projeto)
    soul = r["notas"]["soul.md"].read_text(encoding="utf-8")
    claude = r["notas"]["CLAUDE.md"].read_text(encoding="utf-8")
    assert "`auto-bridge\\x_backup\\chat\\`" in soul and "`auto-bridge\\x_backup\\claude-code\\`" in soul
    assert "`auto-bridge\\x_backup\\claude-code\\`" in claude
    for texto in (soul, claude):
        assert "`x_backup\\`" not in texto and "nunca na raiz do projeto" in " ".join(texto.split())


def test_log_do_start_fica_fora_da_copia_e_do_git_do_projeto():
    """O .observa.log do start.ps1 nunca vai para um projeto."""
    pasta = iniciar.MODELO / "tools-bridge" / "observa"
    assert iniciar._ignorar(str(pasta), ["observa.py", ".observa.log", "observa.html"]) == {".observa.log"}
    assert "auto-bridge/tools-bridge/observa/.observa.log" in iniciar.LINHAS_GITIGNORE


# ── O quadro que o projeto já tem ────────────────────────────────────────────

CARD = ("---\nid: PROJ-3\ntitle: 'Tela: \"login\" com acento'\nstatus: Doing\nassignee: []\n"
        "created_date: '2026-12-01 10:00'\nlabels: []\ndependencies: []\n---\n\n## Description\n\ntexto\n")


def _quadro(raiz: Path, formato: str, statuses: str = '["To Do", "Doing", "Done"]') -> Path:
    """Um quadro de mentira na raiz do projeto, no formato pedido; devolve a pasta dele."""
    if formato == "backlog.config.yml":
        pasta = raiz / "gestao" / "quadro"
        (raiz / "backlog.config.yml").write_bytes(
            f'project_name: "Proj"\nbacklog_directory: "gestao/quadro"\nstatuses: {statuses}\n'.encode())
    else:
        pasta = raiz / formato
        pasta.mkdir(parents=True)
        (pasta / "config.yml").write_bytes(
            f'project_name: "Proj"\ndefault_status: "To Do"\nstatuses: {statuses}\ntask_prefix: "proj"\n'.encode())
    (pasta / "tasks").mkdir(parents=True)
    (pasta / "tasks" / "proj-3 - Tela-login-com-acento.md").write_bytes(CARD.encode("utf-8"))
    return pasta


def _foto_quadro(raiz: Path) -> dict[str, bytes]:
    return {k: v for k, v in _foto(raiz).items() if not k.startswith("auto-bridge")
            and k not in (".gitignore", "CLAUDE.md")}  # fmt: skip


@pytest.mark.parametrize("formato, relativo", [
    ("backlog.config.yml", "gestao/quadro"), ("backlog", "backlog"), (".backlog", ".backlog"),
])  # fmt: skip
def test_quadro_existente_nos_tres_formatos_e_usado_onde_esta_e_fica_intacto(projeto, monkeypatch, formato, relativo):
    monkeypatch.setattr(iniciar, "achar_backlog", lambda: "nao-deveria-ser-chamado")
    monkeypatch.setattr(iniciar, "criar_kanban", lambda *a, **k: (_ for _ in ()).throw(AssertionError("criou")))
    _quadro(projeto, formato)
    antes = _foto_quadro(projeto)
    r = _iniciar(projeto)
    assert _foto_quadro(projeto) == antes  # byte a byte, nada gravado nem criado no quadro
    assert r["kanban"] is None and r["quadro_existente"]["relativo"] == relativo
    assert not (projeto / "auto-bridge" / "bridge-notes" / "backlog").exists()
    dados = yaml.safe_load((projeto / "auto-bridge" / "bridge.yaml").read_text(encoding="utf-8"))
    assert dados["kanban"]["pasta"] == relativo
    assert dados["kanban"]["etapas"] == {e: None for e in configuracao.ETAPAS}
    assert any("não tem coluna de nome igual" in a and "To Do, Doing, Done" in a for a in r["avisos"])
    cfg = configuracao.carregar(projeto / "auto-bridge" / "bridge.yaml")
    assert cfg.kanban_pasta == (projeto / relativo).resolve() and cfg.kanban_pasta_definida


def test_quadro_com_colunas_proprias_casa_so_as_de_nome_igual(projeto):
    _quadro(projeto, "backlog", '["a fazer", "Doing", "EM TESTE", "Entregue", "Arquivo"]')
    r = _iniciar(projeto)
    dados = yaml.safe_load((projeto / "auto-bridge" / "bridge.yaml").read_text(encoding="utf-8"))
    assert dados["kanban"]["etapas"] == {"especificar": None, "execucao": None, "teste": "EM TESTE",
                                         "entregue": "Entregue", "a_fazer": "a fazer"}  # fmt: skip
    aviso = next(a for a in r["avisos"] if "não tem coluna de nome igual" in a)
    assert "especificar (Especificar)" in aviso and "execucao (Em execução)" in aviso and "teste (" not in aviso
    assert (projeto / "auto-bridge" / "bridge.yaml").read_bytes().count(b"\r\n") > 10  # CRLF


def test_quadro_com_todas_as_colunas_do_metodo_nao_avisa(projeto):
    _quadro(projeto, ".backlog", '["A fazer", "Especificar", "Em execução", "Em teste", "Entregue"]')
    r = _iniciar(projeto)
    assert not any("coluna" in a for a in r["avisos"])
    dados = yaml.safe_load((projeto / "auto-bridge" / "bridge.yaml").read_text(encoding="utf-8"))
    assert dados["kanban"]["etapas"]["execucao"] == "Em execução"


def test_backlog_directory_invalido_avisa_e_o_iniciar_segue_sem_quadro(projeto):
    (projeto / "backlog.config.yml").write_text('backlog_directory: "../fora"\n', encoding="utf-8")
    antes = (projeto / "backlog.config.yml").read_bytes()
    r = _iniciar(projeto)
    assert r["quadro_existente"] is None and r["kanban"][0] is False  # tentou criar o do auto-bridge
    assert (projeto / "backlog.config.yml").read_bytes() == antes
    dados = yaml.safe_load((projeto / "auto-bridge" / "bridge.yaml").read_text(encoding="utf-8"))
    assert dados["kanban"]["pasta"] is None


def test_sem_quadro_com_quadro_existente_usa_o_existente_sem_aviso_de_falta(projeto):
    _quadro(projeto, "backlog", '["A fazer", "Especificar", "Em execução", "Em teste", "Entregue"]')
    r = _iniciar(projeto, sem_quadro=True)
    assert r["kanban"] is None and r["quadro_existente"]["relativo"] == "backlog"
    assert not any("quadro" in a or "backlog" in a or "coluna" in a for a in r["avisos"]), r["avisos"]


def test_main_diz_o_quadro_existente(projeto, capsys, tmp_path):
    _quadro(projeto, "backlog")
    saida = _main_ok(projeto, tmp_path, capsys, "--kanban", "Q", perguntar=lambda _t: "")
    assert "quadro do projeto em" in saida and "kanban.pasta: backlog" in saida


@pytest.mark.parametrize("eol", ["\n", "\r\n"])
def test_quadro_novo_ganha_as_cinco_colunas_do_metodo(tmp_path, eol):
    config = tmp_path / "config.yml"
    original = eol.join(['project_name: "Q"', 'default_status: "To Do"', 'statuses: ["To Do", "In Progress", "Done"]',
                         'labels: []', ""])  # fmt: skip
    config.write_bytes(original.encode())
    iniciar.colunas_do_metodo_no_quadro(config)
    dados = config.read_bytes()
    assert dados == eol.join(['project_name: "Q"', 'default_status: "A fazer"',
                              'statuses: ["A fazer", "Especificar", "Em execução", "Em teste", "Entregue"]',
                              "labels: []", ""]).encode("utf-8")  # fmt: skip


def test_instrucoes_geradas_dizem_quem_move_o_card_com_as_colunas_do_quadro(projeto, tmp_path):
    """O CLAUDE.md gerado diz as colunas de execução e teste; o soul.md, as de especificar e entregue
    e a linha da etapa; num quadro com colunas próprias, a etapa sem coluna sai como "—"."""
    r = _iniciar(projeto)
    notas = r["alvo"] / "bridge-notes"
    claude = (notas / "CLAUDE.md").read_text(encoding="utf-8")
    soul = (notas / "soul.md").read_text(encoding="utf-8")
    assert '"Em execução"' in claude and '"Em teste"' in claude and "backlog task edit" in claude
    assert '"Especificar"' in soul and '"Entregue"' in soul and "Etapa: Especificar · TASK-7" in soul
    outro = tmp_path / "outro"
    outro.mkdir()
    _quadro(outro, "backlog", '["A fazer", "Doing", "Em teste", "Entregue"]')
    r = _iniciar(outro, servidor="ponte-outro", prefixo="ponte_ou_")
    claude = (r["alvo"] / "bridge-notes" / "CLAUDE.md").read_text(encoding="utf-8")
    assert '**"—"**' in claude and '"Em teste"' in claude


# ── Porta do observa e lista pelo install.ps1 ────────────────────────────────


def _desktop_com(tmp_path: Path, portas: dict[str, object]) -> Path:
    """Configuração do Claude Desktop de mentira com outros auto-bridges (servidor → porta_observa)."""
    servidores = {}
    for nome, porta in portas.items():
        ab = tmp_path / f"outro-{nome}" / "auto-bridge"
        (ab / "tools-bridge" / "ponte").mkdir(parents=True)
        (ab / "tools-bridge" / "ponte" / "servidor.py").write_text("#", encoding="utf-8")
        valor = "null" if porta is None else porta
        (ab / "bridge.yaml").write_text(f"execucao:\n  porta_observa: {valor}\n", encoding="utf-8")
        servidores[nome] = {"command": "python", "args": [str(ab / "tools-bridge" / "ponte" / "servidor.py")]}
    arq = tmp_path / "desktop" / "claude_desktop_config.json"
    arq.parent.mkdir(parents=True)
    arq.write_text(json.dumps({"mcpServers": servidores}), encoding="utf-8")
    return arq


def test_porta_auto_pula_a_dos_outros_projetos_e_a_ocupada(tmp_path):
    config = _desktop_com(tmp_path, {"ponte-a": 8702, "ponte-b": 8704})
    assert iniciar.escolher_porta("auto", config, em_uso=lambda p: False) == 8703
    assert iniciar.escolher_porta("auto", config, em_uso=lambda p: p == 8703) == 8705
    assert iniciar.escolher_porta("AUTO", None, em_uso=lambda p: False) == 8702
    assert iniciar.escolher_porta(None, config) is None


def test_porta_auto_sem_nenhuma_livre_recusa(tmp_path):
    with pytest.raises(iniciar.ErroIniciar, match="nenhuma porta livre"):
        iniciar.escolher_porta("auto", None, em_uso=lambda p: True)


@pytest.mark.parametrize("valor", ["abc", "0", "70000", "87 02", "-1", ""])
def test_porta_invalida_recusa(valor):
    with pytest.raises(iniciar.ErroIniciar, match="--porta-observa inválida"):
        iniciar.escolher_porta(valor, None)


def test_porta_de_outro_projeto_recusa_antes_de_gravar(projeto, tmp_path):
    config = _desktop_com(tmp_path, {"ponte-vizinha": 8710})
    antes = _foto(projeto)
    with pytest.raises(iniciar.ErroIniciar, match="8710 é a do observa de ponte-vizinha"):
        _iniciar(projeto, porta_observa="8710", config_desktop=config)
    assert _foto(projeto) == antes and not (projeto / "auto-bridge").exists()


def test_porta_escolhida_vai_para_o_bridge_yaml_como_numero(projeto, tmp_path, monkeypatch):
    monkeypatch.setattr(iniciar, "porta_em_uso", lambda p: False)
    config = _desktop_com(tmp_path, {"ponte-a": 8702})
    r = _iniciar(projeto, porta_observa="auto", config_desktop=config)
    dados = yaml.safe_load(r["bridge_yaml"].read_text(encoding="utf-8"))
    assert dados["execucao"]["porta_observa"] == 8703 and r["porta_observa"] == 8703
    assert configuracao.carregar(r["bridge_yaml"]).servidor == "ponte-falso"


def test_sem_porta_observa_fica_null_como_antes(projeto):
    r = _iniciar(projeto)
    assert yaml.safe_load(r["bridge_yaml"].read_text(encoding="utf-8"))["execucao"]["porta_observa"] is None


def test_porta_igual_a_null_de_outro_nao_conta_como_numero(tmp_path):
    config = _desktop_com(tmp_path, {"ponte-a": None})
    assert iniciar.escolher_porta("8701", config) == 8701  # o doctor avisa a repetição com o null (8701)


def test_porta_em_uso_de_verdade():
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen(1)
        assert iniciar.porta_em_uso(s.getsockname()[1]) is True


def test_lista_pelo_install_tem_so_o_que_e_do_dono(tmp_path):
    alvo = tmp_path / "p" / "auto-bridge"
    lista = iniciar.comandos_para_o_dono(alvo, [], ["ponte-a"], "ponte_x_", pelo_install=True)
    assert lista.startswith("O que ainda é do Product Owner")
    for fora in ("uv sync", "registrar.py", "doctor.ps1", "git commit"):
        assert fora not in lista, fora
    assert "Reinicie o Claude Desktop" in lista and "soul.md" in lista and "ponte-a" in lista
    completa = iniciar.comandos_para_o_dono(alvo, [], [], "ponte_x_")
    assert "uv sync" in completa and "registrar.py" in completa and "git commit" in completa


def test_main_com_porta_auto_e_pelo_install(projeto, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(iniciar, "porta_em_uso", lambda p: False)
    config = _desktop_com(tmp_path, {})
    codigo = iniciar.main(["--destino", str(projeto), "--nome", "P", "--servidor", "ponte-p", "--prefixo", "ponte_p_",
                           "--porta-observa=auto", "--pelo-install", "--sem-perguntas"], config_desktop=config)  # fmt: skip
    saida = capsys.readouterr().out
    assert codigo == 0 and "porta_observa: 8702" in saida and "O que ainda é do Product Owner" in saida
    assert "uv sync" not in saida


def test_escolher_porta_le_a_porta_em_uso_na_hora_da_chamada(monkeypatch):
    """A troca do porta_em_uso chega à função: o teste não depende da porta real da máquina."""
    monkeypatch.setattr(iniciar, "porta_em_uso", lambda p: p != 8710)
    assert iniciar.escolher_porta("auto", None) == 8710


def test_main_recusa_porta_invalida_sem_gravar(projeto, tmp_path, capsys):
    codigo = iniciar.main(["--destino", str(projeto), "--nome", "P", "--servidor", "ponte-p", "--prefixo", "ponte_p_",
                           "--porta-observa", "x", "--sem-perguntas"], config_desktop=_desktop_com(tmp_path, {}))  # fmt: skip
    assert codigo == 1 and "--porta-observa inválida" in capsys.readouterr().out
    assert not (projeto / "auto-bridge").exists()


# ── A cópia sem os testes da fábrica ─────────────────────────────────────────


def test_numa_copia_dentro_de_projeto_com_testes_o_comando_de_testes_acha_so_os_do_projeto(tmp_path):
    """O pytest rodado na raiz do projeto (o comando de testes dele) coleta só os testes do projeto."""
    import subprocess

    p = tmp_path / "loja"
    (p / "tests").mkdir(parents=True)
    (p / "tests" / "test_loja.py").write_text("def test_soma():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    _iniciar(p)
    assert not (p / "auto-bridge" / "tests").exists()
    assert not [x for x in (p / "auto-bridge").rglob("test_*.py")], "arquivo de teste na cópia"
    assert not [x for x in (p / "auto-bridge").rglob("conftest.py")], "conftest.py na cópia"
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"], cwd=str(p),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, check=False)  # fmt: skip
    coletados = [x for x in r.stdout.splitlines() if "::" in x]
    assert coletados == ["tests/test_loja.py::test_soma"], r.stdout + r.stderr


def test_copia_antiga_com_a_pasta_tests_o_doctor_segue_sem_reclamar(projeto, tmp_path):
    """Uma cópia antiga, de quando a cópia ainda levava os testes, tem tests\\: o doctor dá o mesmo resultado com e sem ela."""
    sys.path.insert(0, str(RAIZ / "tools-bridge" / "ponte"))
    import diagnostico

    _iniciar(projeto)
    copia = projeto / "auto-bridge"
    config = _desktop_com(tmp_path, {})
    sem = [(c.nivel, c.texto) for c in diagnostico.diagnosticar(copia, config)]
    shutil.copytree(RAIZ / "tests" / "ponte", copia / "tests" / "ponte", ignore=shutil.ignore_patterns("__pycache__"))
    com = [(c.nivel, c.texto) for c in diagnostico.diagnosticar(copia, config)]
    assert com == sem
    assert not any("tests" in texto for _, texto in com)


def test_docs_04_nao_copia_a_pasta_tests_e_diz_que_a_antiga_pode_sair():
    texto = (RAIZ / "docs" / "04-atualizar-o-metodo.md").read_text(encoding="utf-8")
    robocopy = next(x for x in texto.splitlines() if x.startswith("robocopy $modelo $copia"))
    assert "(Join-Path $modelo 'tests')" in robocopy
    tabela = next(x for x in texto.splitlines() if x.startswith("| `knowledge-bridge\\`"))
    assert "`tests\\`" not in tabela
    assert "pode sair" in texto and "z_quarentena" in texto


# ── Gerar de novo as instruções (--regerar) ──────────────────────────────────


def _copia(projeto: Path, **kw) -> Path:
    _iniciar(projeto, testes="pytest -q", regras=["Nada se apaga."], **kw)
    return projeto / "auto-bridge"


def _trocar(arq: Path, velho: str, novo: str) -> None:
    texto = arq.read_bytes().decode("utf-8")
    assert texto.count(velho) == 1, velho
    arq.write_bytes(texto.replace(velho, novo).encode("utf-8"))


def _notas(copia: Path) -> dict[str, bytes]:
    return {n: (copia / "bridge-notes" / n).read_bytes() for n in ("soul.md", "CLAUDE.md")}


def test_regerar_leva_o_comando_de_testes_novo_do_bridge_yaml_ao_claude_md(projeto):
    copia = _copia(projeto)
    _trocar(copia / "bridge.yaml", '"pytest -q"', '"npm test -- --ci"')
    r = iniciar.regerar(copia)
    claude = (copia / "bridge-notes" / "CLAUDE.md").read_text(encoding="utf-8")
    assert "- **Comando de testes (na raiz do projeto):** `npm test -- --ci`" in claude and "pytest -q" not in claude
    info = r["arquivos"]["CLAUDE.md"]
    assert info["mudou"] and info["backup"].parent == copia / "x_backup" / "iniciar" / "bridge-notes"
    assert info["backup"].read_bytes().decode("utf-8").count("`pytest -q`") == 1
    assert info["linhas"] == ["-- **Comando de testes (na raiz do projeto):** `pytest -q`",
                              "+- **Comando de testes (na raiz do projeto):** `npm test -- --ci`"]  # fmt: skip
    assert not r["arquivos"]["soul.md"]["mudou"]  # o soul.md não cita o comando de testes
    assert b"\r\n" in (copia / "bridge-notes" / "CLAUDE.md").read_bytes() and b"\n" not in (copia / "bridge-notes" / "CLAUDE.md").read_bytes().replace(b"\r\n", b"")


@pytest.mark.parametrize("trocar", [None, ("autonomia: true ", "autonomia: false"), ("autonomia: true ", "autonomia: sim  ")])
def test_regerar_conserva_o_bridge_yaml_byte_a_byte_com_a_autonomia(projeto, trocar):
    """O --regerar não grava o bridge.yaml: o valor da autonomia, os comentários e o CRLF ficam como
    estão (true, false ou inválido)."""
    copia = _copia(projeto)
    arq = copia / "bridge.yaml"
    if trocar:
        _trocar(arq, *trocar)
    antes = arq.read_bytes()
    assert b"\r\n" in antes and b"\n" not in antes.replace(b"\r\n", b"")
    assert b"# false: o chat s" in antes
    iniciar.regerar(copia)
    assert arq.read_bytes() == antes


def test_regerar_nao_acrescenta_a_autonomia_numa_copia_sem_o_campo(projeto):
    """Cópia instalada antes do campo: o --regerar não acrescenta a linha sozinho (vale false)."""
    copia = _copia(projeto)
    arq = copia / "bridge.yaml"
    linhas = arq.read_bytes().decode("utf-8").split("\r\n")
    sem = "\r\n".join(x for x in linhas if not x.startswith("autonomia:") and "# false: o chat" not in x)
    arq.write_bytes(sem.encode("utf-8"))
    iniciar.regerar(copia)
    assert arq.read_bytes() == sem.encode("utf-8") and b"\r\nautonomia:" not in arq.read_bytes()  # o campo; a palavra aparece em comentários
    assert configuracao.autonomia(arq) == (False, None)


def test_regerar_sem_mudanca_nao_grava_nada_nem_backup(projeto, capsys):
    copia = _copia(projeto)
    antes = _notas(copia)
    assert iniciar.main_regerar(copia) == 0
    saida = capsys.readouterr().out
    assert "bridge-notes\\soul.md: sem mudança" in saida and "nada mudou" in saida and "cole de novo" not in saida
    assert _notas(copia) == antes and not (copia / "x_backup" / "iniciar" / "bridge-notes").exists()


def test_regerar_conserva_o_que_foi_escrito_a_mao_e_troca_as_regras_e_o_nome(projeto, capsys):
    copia = _copia(projeto)
    claude = copia / "bridge-notes" / "CLAUDE.md"
    _trocar(claude, "- **Projeto:** Projeto Falso\r\n", "- **Projeto:** Projeto Falso\r\n- **Banco:** Postgres 16 (escrito à mão)\r\n")
    _trocar(claude, "- Nada se apaga.\r\n<!-- auto-bridge:projeto:fim -->",
            "- Nada se apaga.\r\n\r\nObservação do dono: o deploy é às sextas.\r\n<!-- auto-bridge:projeto:fim -->")
    _trocar(copia / "bridge.yaml", '"Projeto Falso"', '"Projeto Novo"')
    _trocar(copia / "bridge.yaml", '  - "Nada se apaga."', '  - "Nunca apagar pedidos."\r\n  - "Dados fora do git."')
    assert iniciar.main_regerar(copia) == 0
    texto = claude.read_text(encoding="utf-8")
    bloco = texto[texto.index("<!-- auto-bridge:projeto:inicio -->"):]
    assert "- **Projeto:** Projeto Novo\n- **Banco:** Postgres 16 (escrito à mão)\n- **Comando de testes (na raiz do projeto):** `pytest -q`\n" in bloco
    assert "- Nunca apagar pedidos.\n- Dados fora do git.\n\nObservação do dono: o deploy é às sextas.\n<!-- auto-bridge:projeto:fim -->" in bloco
    assert "Nada se apaga." not in bloco
    soul = (copia / "bridge-notes" / "soul.md").read_text(encoding="utf-8")
    assert "- **Projeto:** Projeto Novo" in soul and "- Nunca apagar pedidos." in soul
    saida = capsys.readouterr().out
    assert "+- **Projeto:** Projeto Novo" in saida and "-- Nada se apaga." in saida
    assert "AVISO o soul.md mudou: cole de novo" in saida and "Instruções do Project" in saida
    # a segunda rodada não muda nada
    antes = _notas(copia)
    r = iniciar.regerar(copia)
    assert not any(i["mudou"] for i in r["arquivos"].values()) and _notas(copia) == antes


def test_regerar_traz_a_base_nova_dos_templates_sem_tocar_no_bloco(projeto, tmp_path):
    copia = _copia(projeto)
    claude = copia / "bridge-notes" / "CLAUDE.md"
    _trocar(claude, "- **Projeto:** Projeto Falso\r\n", "- **Projeto:** Projeto Falso\r\n- linha do dono\r\n")
    novos = tmp_path / "templates"
    shutil.copytree(iniciar.TEMPLATES, novos)
    _trocar(novos / "CLAUDE.md", "<!-- auto-bridge:base:fim -->", "Linha nova da base ({{mcp.servidor}}).\n<!-- auto-bridge:base:fim -->")
    r = iniciar.regerar(copia, templates=novos)
    texto = claude.read_text(encoding="utf-8")
    assert "Linha nova da base (ponte-falso).\n<!-- auto-bridge:base:fim -->" in texto and "- linha do dono\n" in texto
    assert r["arquivos"]["CLAUDE.md"]["linhas"] == ["+Linha nova da base (ponte-falso)."]


@pytest.mark.parametrize("arquivo,velho,novo,trecho", [
    ("soul.md", "<!-- auto-bridge:projeto:fim -->", "", "projeto:fim --> aparece 0 vez(es)"),
    ("CLAUDE.md", "<!-- auto-bridge:base:inicio -->", "<!-- auto-bridge:base:inicio -->\r\n<!-- auto-bridge:base:inicio -->",
     "base:inicio --> aparece 2 vez(es)"),
], ids=["ausente", "repetido"])  # fmt: skip
def test_regerar_recusa_marcador_ausente_ou_repetido_sem_gravar_nenhum(projeto, arquivo, velho, novo, trecho):
    copia = _copia(projeto)
    _trocar(copia / "bridge.yaml", '"pytest -q"', '"npm test"')  # haveria mudança no CLAUDE.md
    _trocar(copia / "bridge-notes" / arquivo, velho, novo)
    antes = _notas(copia)
    with pytest.raises(iniciar.ErroIniciar, match=re.escape(trecho)):
        iniciar.regerar(copia)
    assert _notas(copia) == antes and not (copia / "x_backup" / "iniciar" / "bridge-notes").exists()


def test_regerar_recusa_bridge_yaml_invalido_e_o_modelo(projeto, capsys):
    copia = _copia(projeto)
    _trocar(copia / "bridge.yaml", '  servidor: "ponte-falso"', '  servidor: ""')
    antes = _notas(copia)
    assert iniciar.main_regerar(copia) == 1
    assert "ERRO  campo obrigatório ausente ou vazio" in capsys.readouterr().out
    assert _notas(copia) == antes
    with pytest.raises(iniciar.ErroIniciar, match="é para a cópia que está dentro de um projeto"):
        iniciar.regerar(RAIZ)
    assert iniciar.main(["--regerar", "--nome", "x"]) == 2
