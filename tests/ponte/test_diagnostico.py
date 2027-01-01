"""diagnostico.py (as conferências em Python do doctor) e o doctor.ps1. Tudo num projeto falso
temporário, com um claude_desktop_config.json falso: nunca o Claude Desktop real."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import PASTA_PONTE

import configuracao
import diagnostico
import registrar

OK, AVISO, ERRO = diagnostico.OK, diagnostico.AVISO, diagnostico.ERRO
RAIZ_MODELO = PASTA_PONTE.parents[1]

BRIDGE_YAML = """\
projeto:
  nome: "Projeto Falso"
  pasta: ".."
kanban:
  nome: "Quadro Falso"
mcp:
  servidor: "ponte-falso"
  prefixo_tools: "ponte_fx_"
execucao:
  comando_testes: "{comando}"
  porta_reservada: null
  porta_observa: null
regras_do_dominio:
  - "{regra}"
"""


def _crlf(arq: Path, texto: str, bom: bool = False) -> Path:
    arq.parent.mkdir(parents=True, exist_ok=True)
    dados = texto.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")
    arq.write_bytes((b"\xef\xbb\xbf" if bom else b"") + dados)
    return arq


@pytest.fixture()
def projeto(tmp_path) -> Path:
    """Projeto do cliente com a cópia em auto-bridge\\ já em dia: bridge.yaml sem <sinais>,
    instruções preenchidas, CLAUDE.md e .gitignore da raiz, arquivos da amostra em CRLF, o projeto
    num repositório git (o atalhos.py lê os arquivos versionados). Devolve a raiz da cópia
    (auto-bridge\\)."""
    proj = (tmp_path / "projeto").resolve()
    ab = proj / "auto-bridge"
    _crlf(ab / "bridge.yaml", BRIDGE_YAML.format(comando="pytest -q", regra="Nada se apaga."))
    _crlf(ab / "bridge-notes" / "soul.md", "# Soul · Projeto Falso\n")
    _crlf(ab / "bridge-notes" / "CLAUDE.md", "# CLAUDE · ponte_fx_entregar\n")
    _crlf(ab / "bridge-notes" / "backlog" / "config.yml",
          'statuses: ["A fazer", "Especificar", "Em execução", "Em teste", "Entregue"]\n')
    _crlf(ab / "bridge-notes" / "backlog" / "tasks" / "task-1 - Primeiro-card.md",
          "---\nid: TASK-1\ntitle: 'Primeiro: card'\nstatus: A fazer\n---\n")
    _crlf(ab / "tools-bridge" / "ponte" / "servidor.py", "# servidor\n")
    _crlf(ab / "knowledge-bridge" / "regras" / "trabalho.md", "# Regra\n\ntexto\n")
    _crlf(ab / "templates" / "soul.md", "# {{projeto.nome}}\n")
    _crlf(ab / "doctor.ps1", "# doctor · só lê\n", bom=True)
    _crlf(ab / "install.ps1", "# install · instala o que falta\n", bom=True)
    _crlf(ab / "docs" / "01-instalar-maquina-nova.md", "# Instalar\n\ntexto\n")
    _crlf(proj / "CLAUDE.md", "# Regras do projeto\n@auto-bridge/bridge-notes/CLAUDE.md\n")
    _crlf(proj / ".gitignore", "auto-bridge/tools-bridge/.venv/\nauto-bridge/bridge-notes/execucoes/\n"
                               "__pycache__/\nx_backup/\n")  # fmt: skip
    subprocess.run(["git", "init", "-q"], cwd=proj, check=True)
    return ab


def _desktop(tmp_path: Path, servidores: dict) -> Path:
    arq = tmp_path / "desktop" / "claude_desktop_config.json"
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps({"mcpServers": servidores}), encoding="utf-8")
    return arq


def _registrado(ab: Path) -> dict:
    return registrar.entrada_desktop(ab / "tools-bridge")


def _niveis(conferencias) -> list[str]:
    return [c.nivel for c in conferencias]


def _com(conferencias, nivel: str, trecho: str) -> list:
    return [c for c in conferencias if c.nivel == nivel and trecho in c.texto]


CONFERIR_PONTE = diagnostico.conferir_ponte  # a de verdade, para os casos test_ponte_*


@pytest.fixture(autouse=True)
def _ponte_falsa(monkeypatch, request):
    """Fora dos casos test_ponte_*, a conferência da ponte vira um ✅: o servidor.py do projeto falso
    é só um texto."""
    if not request.node.name.startswith("test_ponte_"):
        monkeypatch.setattr(diagnostico, "conferir_ponte", lambda cfg, **k: [diagnostico.Conferencia(OK, "a ponte responde (falsa)")])
    if not request.node.name.startswith("test_grupo_"):  # o caminho novo de verdade só nos casos test_grupo_*
        monkeypatch.setattr(diagnostico, "conferir_grupo", lambda cfg, **k: [diagnostico.Conferencia(OK, "a Sprint nasce fora do grupo (falso)")])


# ── Tudo em dia ──────────────────────────────────────────────────────────────


def test_projeto_em_dia_so_tem_ok(projeto, tmp_path):
    config = _desktop(tmp_path, {"ponte-falso": _registrado(projeto)})
    r = diagnostico.diagnosticar(projeto, config)
    assert set(_niveis(r)) == {OK}, [c.linhas() for c in r]
    textos = " | ".join(c.texto for c in r)
    for trecho in ("bridge.yaml carrega", "soul.md sem", "CLAUDE.md sem", "@auto-bridge/bridge-notes/CLAUDE.md",
                   ".gitignore", "registrada", "sem colisão", "CRLF em 5 arquivos",
                   "checagens sem achado"):  # fmt: skip
        assert trecho in textos


def test_main_sai_0_sem_erro_e_1_com_erro(projeto, tmp_path, capsys):
    config = _desktop(tmp_path, {"ponte-falso": _registrado(projeto)})
    assert diagnostico.main(["--raiz", str(projeto), "--config-desktop", str(config)]) == 0
    assert capsys.readouterr().out.splitlines()[0].startswith(OK + " bridge.yaml carrega")
    (projeto.parent / "CLAUDE.md").write_text("# sem a linha\n", encoding="utf-8")
    assert diagnostico.main(["--raiz", str(projeto), "--config-desktop", str(config)]) == 1
    saida = capsys.readouterr().out
    assert ERRO + " CLAUDE.md da raiz do projeto sem a linha" in saida
    assert "   → acrescente a linha @auto-bridge/bridge-notes/CLAUDE.md" in saida


def test_le_o_bridge_yaml_da_raiz_e_nao_o_da_variavel(projeto, tmp_path):
    """PONTE_BRIDGE_YAML (dos testes, ou herdada) não desvia o doctor para outro bridge.yaml."""
    assert configuracao.VARIAVEL in os.environ
    r = diagnostico.diagnosticar(projeto, _desktop(tmp_path, {}))
    assert "projeto 'Projeto Falso'" in r[0].texto


# ── bridge.yaml ──────────────────────────────────────────────────────────────


def test_bridge_yaml_com_sinais_vira_aviso_com_o_campo(projeto, tmp_path):
    _crlf(projeto / "bridge.yaml", BRIDGE_YAML.format(comando="<comando de testes do projeto>",
                                                      regra="<regra do domínio>"))  # fmt: skip
    r = diagnostico.diagnosticar(projeto, _desktop(tmp_path, {"ponte-falso": _registrado(projeto)}))
    avisos = _com(r, AVISO, "valor-modelo")
    assert [a.texto.split(":")[1].split()[0] for a in avisos] == ["execucao.comando_testes", "regras_do_dominio"]
    assert all("bridge.yaml" in a.acao for a in avisos)
    assert ERRO not in _niveis(r)


@pytest.mark.parametrize(("linha", "avisa"), [("12", True), ("doze", True), ("null", False), (None, False)])
def test_freio_aposentado_com_valor_e_aviso_e_null_ou_ausente_nada(projeto, tmp_path, linha, avisa):
    """custo.freio_lote_usd com valor (número ou inválido) → ⚠️ dizendo que o campo
    foi aposentado e que se para pelo botão; null ou ausente → nada. Nunca ❌."""
    texto = BRIDGE_YAML.format(comando="pytest -q", regra="Nada se apaga.")
    if linha is not None:
        texto += f"custo:\n  teto_lote_usd: 8\n  freio_lote_usd: {linha}\n"
    _crlf(projeto / "bridge.yaml", texto)
    r = diagnostico.diagnosticar(projeto, _desktop(tmp_path, {"ponte-falso": _registrado(projeto)}))
    avisos = _com(r, AVISO, "freio_lote_usd")
    assert ERRO not in _niveis(r)
    if avisa:
        assert len(avisos) == 1 and "aposentado" in avisos[0].texto and "botão Parar" in avisos[0].texto
        assert "botão Parar" in avisos[0].acao
    else:
        assert avisos == [] and set(_niveis(r)) == {OK}


def test_bridge_yaml_que_nao_carrega_e_erro_e_segue_no_crlf(projeto, tmp_path):
    _crlf(projeto / "bridge.yaml", "projeto:\n  nome: x\n")
    r = diagnostico.diagnosticar(projeto, _desktop(tmp_path, {}))
    assert r[0].nivel == ERRO and "mcp.servidor" in r[0].texto
    assert "CRLF em" in r[-1].texto  # o resto que não depende do bridge.yaml ainda roda


# ── Instruções e projeto do cliente ──────────────────────────────────────────


def test_instrucao_com_variavel_sobrando_e_erro(projeto, tmp_path):
    _crlf(projeto / "bridge-notes" / "soul.md", "# Soul · {{projeto.nome}} · {{ mcp.servidor }}\n")
    r = diagnostico.diagnosticar(projeto, _desktop(tmp_path, {"ponte-falso": _registrado(projeto)}))
    [erro] = _com(r, ERRO, "soul.md")
    assert "{{projeto.nome}}" in erro.texto and "{{ mcp.servidor }}" in erro.texto
    assert _com(r, OK, "CLAUDE.md sem")


def test_instrucao_ausente_na_copia_e_aviso(projeto, tmp_path):
    (projeto / "bridge-notes" / "CLAUDE.md").unlink()
    r = diagnostico.diagnosticar(projeto, _desktop(tmp_path, {}))
    assert _com(r, AVISO, "bridge-notes\\CLAUDE.md não existe")


def test_gitignore_sem_linhas_e_aviso(projeto, tmp_path):
    (projeto.parent / ".gitignore").write_text("x_backup/\n", encoding="utf-8")
    r = diagnostico.diagnosticar(projeto, _desktop(tmp_path, {}))
    [aviso] = _com(r, AVISO, ".gitignore")
    assert "auto-bridge/tools-bridge/.venv/" in aviso.texto and "x_backup/" not in aviso.texto


def test_no_modelo_o_projeto_do_cliente_nao_se_aplica(tmp_path):
    raiz = tmp_path / "modelo"
    _crlf(raiz / "bridge.yaml", BRIDGE_YAML.format(comando="pytest", regra="r").replace('".."', '"."'))
    (raiz / "bridge-notes").mkdir()
    cfg = configuracao.carregar(raiz / "bridge.yaml")
    r = diagnostico.conferir_instrucoes(cfg) + diagnostico.conferir_projeto_do_cliente(cfg)
    assert _niveis(r) == [OK, OK, OK] and all("não se aplica" in c.texto for c in r)


# ── Claude Desktop: registro e colisão ───────────────────────────────────────


def test_registro_registrado(projeto, tmp_path):
    cfg = configuracao.carregar(projeto / "bridge.yaml")
    r = diagnostico.conferir_desktop(cfg, _desktop(tmp_path, {"ponte-falso": _registrado(projeto)}))
    assert _niveis(r) == [OK, OK]


def test_registro_ausente_e_aviso_com_o_comando_do_registrar(projeto, tmp_path):
    cfg = configuracao.carregar(projeto / "bridge.yaml")
    r = diagnostico.conferir_desktop(cfg, _desktop(tmp_path, {"outro": {"command": "x", "args": ["y.js"]}}))
    assert _niveis(r) == [AVISO, OK]
    assert r[0].acao.startswith("na raiz do auto-bridge: tools-bridge\\.venv\\Scripts\\python.exe "
                                "tools-bridge\\ponte\\registrar.py")  # fmt: skip


def test_registro_diferente_e_erro(projeto, tmp_path):
    """Mesmo servidor.py, outro Python: o registrar.py regrava (com backup)."""
    cfg = configuracao.carregar(projeto / "bridge.yaml")
    entrada = {**_registrado(projeto), "command": "C:\\outro\\python.exe"}
    r = diagnostico.conferir_desktop(cfg, _desktop(tmp_path, {"ponte-falso": entrada}))
    assert _niveis(r) == [ERRO, OK]
    assert "outro Python" in r[0].texto and "registrar.py" in r[0].acao


def test_colisao_com_outro_servidor_de_mesmo_nome(projeto, tmp_path):
    cfg = configuracao.carregar(projeto / "bridge.yaml")
    outro = {"command": "python", "args": [str(tmp_path / "outro" / "tools-bridge" / "ponte" / "servidor.py")]}
    r = diagnostico.conferir_desktop(cfg, _desktop(tmp_path, {"ponte-falso": outro}))
    assert _niveis(r) == [ERRO]  # uma linha só para a mesma causa: a de colisão
    [colisao] = _com(r, ERRO, "colisão")
    assert "outro" in colisao.texto and "mcp.servidor" in colisao.acao


def test_registro_sem_servidor_py_continua_erro(projeto, tmp_path):
    cfg = configuracao.carregar(projeto / "bridge.yaml")
    r = diagnostico.conferir_desktop(cfg, _desktop(tmp_path, {"ponte-falso": {"command": "x.exe"}}))
    assert _niveis(r) == [ERRO, OK] and "sem servidor.py" in r[0].texto


def test_colisao_de_prefixo_com_outro_auto_bridge(projeto, tmp_path):
    """Outro auto-bridge registrado com outro nome, mas o mesmo prefixo de tools."""
    outro = tmp_path / "outro-projeto" / "auto-bridge"
    _crlf(outro / "bridge.yaml", 'mcp:\n  servidor: "ponte-outro"\n  prefixo_tools: "ponte_fx_"\n')
    servidor_py = _crlf(outro / "tools-bridge" / "ponte" / "servidor.py", "#\n")
    cfg = configuracao.carregar(projeto / "bridge.yaml")
    config = _desktop(tmp_path, {"ponte-falso": _registrado(projeto),
                                 "ponte-outro": {"command": "python", "args": [str(servidor_py)]}})  # fmt: skip
    r = diagnostico.conferir_desktop(cfg, config)
    [colisao] = _com(r, ERRO, "mesmo prefixo")
    assert "ponte-outro" in colisao.texto and "prefixo_tools" in colisao.acao


def test_sem_desktop_e_config_ilegivel(projeto, tmp_path):
    cfg = configuracao.carregar(projeto / "bridge.yaml")
    assert _niveis(diagnostico.conferir_desktop(cfg, None)) == [AVISO]
    ruim = tmp_path / "ruim.json"
    ruim.write_text("{ não é json", encoding="utf-8")
    [erro] = diagnostico.conferir_desktop(cfg, ruim)
    assert erro.nivel == ERRO and "ilegível" in erro.texto


def test_doctor_nao_grava_no_config_do_desktop(projeto, tmp_path):
    config = _desktop(tmp_path, {})
    antes = config.read_bytes()
    diagnostico.diagnosticar(projeto, config)
    assert config.read_bytes() == antes
    assert list(config.parent.iterdir()) == [config]  # nem backup


# ── CRLF e BOM ───────────────────────────────────────────────────────────────


def test_arquivo_em_lf_e_acusado(projeto):
    (projeto / "templates" / "soul.md").write_bytes(b"# em LF\nsegunda linha\n")
    r = diagnostico.conferir_crlf(projeto)
    [erro] = _com(r, ERRO, "LF")
    assert "templates/soul.md" in erro.texto and "knowledge-bridge" not in erro.texto
    assert "CRLF" in erro.acao


def test_install_ps1_sem_bom_e_docs_em_lf_sao_acusados(projeto):
    """A amostra inclui o install.ps1 (com BOM) e o docs\\."""
    _crlf(projeto / "install.ps1", "# sem BOM\n", bom=False)
    (projeto / "docs" / "02-primeiro-projeto.md").write_bytes(b"# em LF\nsegunda linha\n")
    r = diagnostico.conferir_crlf(projeto)
    [lf] = _com(r, ERRO, "LF")
    assert "docs/02-primeiro-projeto.md" in lf.texto and "docs/01" not in lf.texto
    [bom] = _com(r, ERRO, "BOM")
    assert "install.ps1" in bom.texto and "doctor.ps1" not in bom.texto


def test_lf_solto_no_meio_de_crlf_tambem_conta():
    assert diagnostico.tem_lf_solto(b"a\r\nb\nc\r\n")
    assert not diagnostico.tem_lf_solto(b"a\r\nb\r\n") and not diagnostico.tem_lf_solto(b"sem quebra")


def test_ps1_sem_bom_e_acusado(projeto):
    _crlf(projeto / "doctor.ps1", "# sem BOM\n", bom=False)
    [erro] = _com(diagnostico.conferir_crlf(projeto), ERRO, "BOM")
    assert "doctor.ps1" in erro.texto


def test_amostra_usa_os_arquivos_versionados_no_modelo():
    """No repositório modelo, a amostra vem do git ls-files (e inclui o doctor.ps1)."""
    nomes = {a.relative_to(RAIZ_MODELO).as_posix() for a in diagnostico.arquivos_da_amostra(RAIZ_MODELO)}
    if not nomes or not (RAIZ_MODELO / ".git").exists():
        pytest.skip("fora do repositório modelo")
    assert "doctor.ps1" in nomes and any(n.startswith("knowledge-bridge/") for n in nomes)
    assert "install.ps1" in nomes and any(n.startswith("docs/") for n in nomes)
    assert all(n.split("/")[0] in ("knowledge-bridge", "templates", "doctor.ps1", "install.ps1", "docs")
               for n in nomes)  # fmt: skip


# ── Resumo das checagens (uma linha; nunca ❌) ────────────────────────────────

PONTE_COM_BILHETE = """# ponte

🟪 BILHETE · Claude do chat → Claude Code
Fase: 1 · Lote: 1
Card: TASK-1
Branch: task-1-primeiro-bilhete (sai de main)

LEITURA
- nada

ITENS (um commit e push por item; mensagem "Fase 1 · Lote 1 · item k/1: <resumo>")

1. Um

ONDE PODE QUEBRAR
- nada

TETO DE CUSTO
- nada

CHECAGEM CRUZADA
| Requisito | Item |
|---|---|
| x | 1 |

REGRAS DO LOTE
- nada

REGRA DE PARADA
- nada

BILHETE DE VOLTA
- nada

FIM DO BILHETE
"""


def _checagens(projeto: Path) -> list:
    cfg = configuracao.carregar(projeto / "bridge.yaml")
    return diagnostico.conferir_checagens(cfg)


def test_checagens_sem_ponte_md_e_sem_atalho_e_ok(projeto):
    [c] = _checagens(projeto)
    assert c.nivel == OK and "checagens sem achado" in c.texto
    assert "sem bilhete do chat" in c.texto and "atalhos 0" in c.texto


def test_checagens_com_bilhete_no_molde_e_ok_com_o_lote(projeto):
    _crlf(projeto / "bridge-notes" / "ponte.md", PONTE_COM_BILHETE)
    [c] = _checagens(projeto)
    assert c.nivel == OK, c.linhas()
    assert "molde 0 · cruzada 0 (Fase 1 · Sprint 1)" in c.texto


def test_checagens_com_achado_no_molde_e_aviso_com_a_tool(projeto):
    _crlf(projeto / "bridge-notes" / "ponte.md", PONTE_COM_BILHETE.replace("FIM DO BILHETE\n", ""))
    [c] = _checagens(projeto)
    assert c.nivel == AVISO and "checagens com achado" in c.texto and "molde 1" in c.texto
    assert "ponte_fx_checar" in c.acao


def test_checagens_atalho_fora_do_formato_e_aviso(projeto):
    proj = projeto.parent
    _crlf(proj / "app.py", "x = 1\n# shortcut: sem cartão\n")
    subprocess.run(["git", "add", "app.py"], cwd=proj, check=True)
    [c] = _checagens(projeto)
    assert c.nivel == AVISO and "atalhos 1 (1 fora do formato)" in c.texto


def test_checagens_que_nao_rodam_sao_aviso_nunca_erro(projeto, monkeypatch):
    shutil.rmtree(projeto.parent / ".git")  # sem git: o atalhos.py não lê os versionados
    [c] = _checagens(projeto)
    assert c.nivel == AVISO and "atalhos não rodou" in c.texto

    def _quebra():
        raise ImportError("sem módulo")

    monkeypatch.setattr(diagnostico, "_checagens", _quebra)
    [c] = _checagens(projeto)
    assert c.nivel == AVISO and "não rodaram" in c.texto


# ── doctor.ps1 ───────────────────────────────────────────────────────────────

DOCTOR = RAIZ_MODELO / "doctor.ps1"


def test_doctor_ps1_em_utf8_com_bom_e_crlf():
    dados = DOCTOR.read_bytes()
    assert dados.startswith(b"\xef\xbb\xbf")
    assert not diagnostico.tem_lf_solto(dados)
    texto = dados.decode("utf-8-sig")
    assert "diagnostico.py" in texto and "exit 1" in texto


def test_doctor_ps1_confere_o_claude_desktop_e_o_texto_do_uv():
    """Linha do Claude Desktop (MSIX ou instalação antiga por usuário; ausente = aviso
    com o link) e o aviso do uv do pip sem citar etapa do plano ("na fase …")."""
    texto = DOCTOR.read_bytes().decode("utf-8-sig")
    assert "Get-AppxPackage -Name Claude" in texto and "AnthropicClaude" in texto
    assert "https://claude.com/download" in texto
    assert "na fase " not in texto and "o install.ps1 usa o" in texto


@pytest.mark.skipif(shutil.which("powershell") is None, reason="Windows PowerShell 5.1 não encontrado")
def test_doctor_ps1_sem_erro_de_sintaxe_no_powershell_5_1():
    comando = (
        "$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile("
        f"'{DOCTOR}',[ref]$t,[ref]$e);$e.Count"
    )
    r = subprocess.run(["powershell", "-NoProfile", "-Command", comando], capture_output=True,
                       text=True, timeout=120, check=False)  # fmt: skip
    assert r.returncode == 0 and r.stdout.strip() == "0", r.stdout + r.stderr


def _ambiente_fora_do_path(tmp_path: Path) -> dict[str, str]:
    """O ambiente do doctor fora do PATH: o PATH sem uv e sem claude e um USERPROFILE falso cujo
    .local\\bin tem uv.exe e claude.exe vazios (nunca executados). O perfil falso tem AppData\\Local:
    sem ela, o Windows não acha a pasta LocalApplicationData, o PowerShell grava o cache de módulos
    (Microsoft\\Windows\\PowerShell\\ModuleAnalysisCache) na pasta de trabalho, e a raiz da oficina
    ganhava uma pasta Microsoft\\ (24/12/2026, 22:47)."""
    perfil = tmp_path / "perfil"
    (perfil / ".local" / "bin").mkdir(parents=True)
    (perfil / "AppData" / "Local").mkdir(parents=True)
    for exe in ("uv.exe", "claude.exe"):
        (perfil / ".local" / "bin" / exe).write_bytes(b"")
    nomes = ("uv.exe", "uv", "claude.exe", "claude.cmd", "claude.ps1", "claude")
    path = [p for p in os.environ.get("PATH", "").split(os.pathsep)
            if p and not any((Path(p) / n).is_file() for n in nomes)]  # fmt: skip
    return {**os.environ, "PATH": os.pathsep.join(path), "USERPROFILE": str(perfil)}


def _doctor_fora_do_path(doctor: Path, tmp_path: Path) -> list[str]:
    """Roda uma cópia do doctor.ps1 numa pasta temporária (sem .venv nem bridge.yaml: as conferências em
    Python ficam de fora) no ambiente de _ambiente_fora_do_path."""
    pasta = tmp_path / "ab"
    pasta.mkdir()
    shutil.copy(doctor, pasta / "doctor.ps1")
    env = _ambiente_fora_do_path(tmp_path)
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(pasta / "doctor.ps1")],
                       capture_output=True, env=env, timeout=120, check=False)  # fmt: skip
    return r.stdout.decode("utf-8", "replace").splitlines()


# O cache de módulos do PowerShell: para onde ele iria e a gravação forçada (sem esperar a gravação atrasada,
# que só acontece quando o processo demora).
FORCA_CACHE = r"""
$a = [System.Management.Automation.PSObject].Assembly
$f = [Reflection.BindingFlags]'NonPublic,Static'
$t = $a.GetType('System.Management.Automation.AnalysisCacheData')
$local = $t.GetField('cacheStoreLocation', $f).GetValue($null)
$dados = $a.GetType('System.Management.Automation.AnalysisCache').GetField('cacheData', $f).GetValue($null)
$t.GetMethod('Serialize', [Reflection.BindingFlags]'NonPublic,Instance').Invoke($dados, @($local)) | Out-Null
'LOCAL=' + $local
"""


@pytest.mark.skipif(shutil.which("powershell") is None, reason="Windows PowerShell 5.1 não encontrado")
def test_powershell_do_doctor_fora_do_path_nao_grava_o_cache_de_modulos_na_pasta_de_trabalho(tmp_path):
    """Falhava antes: com o USERPROFILE falso sem AppData\\Local, o cache ia para
    Microsoft\\Windows\\PowerShell\\ModuleAnalysisCache na pasta de trabalho (no pytest, a raiz da oficina)."""
    env = _ambiente_fora_do_path(tmp_path)
    trabalho = tmp_path / "trabalho"
    trabalho.mkdir()
    r = subprocess.run(["powershell", "-NoProfile", "-Command", FORCA_CACHE], cwd=trabalho, capture_output=True,
                       text=True, timeout=120, check=False, env=env)  # fmt: skip
    local = next((x[6:] for x in r.stdout.splitlines() if x.startswith("LOCAL=")), "")
    assert list(trabalho.iterdir()) == [], (r.stdout + r.stderr, [str(p) for p in trabalho.iterdir()])
    assert Path(local).is_absolute() and Path(local).is_relative_to(tmp_path / "perfil"), r.stdout + r.stderr
    assert Path(local).is_file(), local


@pytest.mark.skipif(shutil.which("powershell") is None, reason="Windows PowerShell 5.1 não encontrado")
def test_doctor_peca_fora_do_path_e_aviso_com_o_comando_e_nao_erro(tmp_path):
    """Claude Code e uv em %USERPROFILE%\\.local\\bin, fora do PATH → ⚠️, não ❌."""
    linhas = _doctor_fora_do_path(DOCTOR, tmp_path)
    pasta = str(tmp_path / "perfil" / ".local" / "bin")
    for nome, exe in (("uv", "uv.exe"), ("Claude Code", "claude.exe")):
        linha = f"{AVISO} {nome} instalado em {pasta}\\{exe}, fora do PATH"
        assert linha in linhas, "\n".join(linhas)
        acao = linhas[linhas.index(linha) + 1]
        assert "SetEnvironmentVariable('Path'" in acao and pasta in acao and "'User'" in acao
    assert not any(x.startswith(ERRO) and ("uv" in x or "claude" in x) for x in linhas), "\n".join(linhas)


@pytest.mark.parametrize(("linhas", "nivel", "trecho"), [
    ("  teto_lote_usd: 8\n  parada_lote_usd: doze\n", ERRO, "não é um número"),
    ("  teto_lote_usd: 8\n  parada_lote_usd: 0\n", ERRO, "precisa ser maior que zero"),
    ("  teto_lote_usd: 8\n  parada_lote_usd: 8\n", AVISO, "menor ou igual ao aviso"),
    ("  teto_lote_usd: 8\n  parada_lote_usd: 5\n", AVISO, "menor ou igual ao aviso"),
    ("  teto_lote_usd: 8\n  parada_lote_usd: 12\n", OK, "parada automática ligada em US$ 12"),
    ("  teto_lote_usd: null\n  parada_lote_usd: 3\n", OK, "parada automática ligada em US$ 3"),
])  # fmt: skip
def test_parada_automatica_no_doctor(projeto, tmp_path, linhas, nivel, trecho):
    """Parada inválida → ❌ com o motivo; menor ou igual ao aviso → ⚠️; ligada → ✅."""
    texto = BRIDGE_YAML.format(comando="pytest -q", regra="Nada se apaga.") + "custo:\n" + linhas
    _crlf(projeto / "bridge.yaml", texto)
    r = diagnostico.diagnosticar(projeto, _desktop(tmp_path, {"ponte-falso": _registrado(projeto)}))
    achados = [c for c in r if "parada_lote_usd" in c.texto or "parada automática" in c.texto]
    assert len(achados) == 1 and achados[0].nivel == nivel and trecho in achados[0].texto
    if nivel != OK:
        assert "Configurações" in achados[0].acao
    assert (ERRO in _niveis(r)) == (nivel == ERRO)


@pytest.mark.parametrize("linha", ["  parada_lote_usd: null\n", ""])
def test_parada_desligada_no_doctor_nao_diz_nada(projeto, tmp_path, linha):
    texto = BRIDGE_YAML.format(comando="pytest -q", regra="Nada se apaga.") + "custo:\n  teto_lote_usd: 8\n" + linha
    _crlf(projeto / "bridge.yaml", texto)
    r = diagnostico.diagnosticar(projeto, _desktop(tmp_path, {"ponte-falso": _registrado(projeto)}))
    assert not [c for c in r if "parada_lote_usd" in c.texto or "parada automática" in c.texto] and set(_niveis(r)) == {OK}



@pytest.mark.parametrize(("linha", "nivel", "trechos"), [
    ("", OK, ("autonomia do chat desligada (campo autonomia ausente", 'Para ligar, acrescente a linha "autonomia: true"')),
    ("autonomia: true\n", OK, ("autonomia do chat ligada (true)", "Entregue do Product Owner")),
    ("autonomia: True\n", OK, ("autonomia do chat ligada (true)",)),
    ("autonomia: false\n", OK, ("autonomia do chat desligada (false): o chat só confere e conta",)),
    ("autonomia: sim\n", AVISO, ("autonomia inválido", "'sim' (é um texto, não true nem false)", "Vale false até corrigir")),
    ("autonomia: 1\n", AVISO, ("autonomia inválido", "1 (é um número, não true nem false)")),
    ("autonomia:\n", AVISO, ("autonomia inválido", "None (está vazio)")),
])  # fmt: skip
def test_autonomia_no_doctor_sempre_numa_linha_com_o_valor_em_vigor(projeto, tmp_path, linha, nivel, trechos):
    """O doctor mostra o valor em vigor; ausente, como ligar; inválido, ⚠️ com o campo, o valor e o
    motivo (vale false), nunca ❌. Antes deste lote, o doctor não dizia nada da autonomia."""
    _crlf(projeto / "bridge.yaml", BRIDGE_YAML.format(comando="pytest -q", regra="Nada se apaga.") + linha)
    r = diagnostico.diagnosticar(projeto, _desktop(tmp_path, {"ponte-falso": _registrado(projeto)}))
    (achado,) = [c for c in r if c.texto.startswith("bridge.yaml: autonomia")]
    assert achado.nivel == nivel and all(t in achado.texto for t in trechos), achado.texto
    if nivel == AVISO:
        assert "autonomia: true ou autonomia: false" in achado.acao and "sem reiniciar" in achado.acao
    assert ERRO not in _niveis(r)


@pytest.mark.parametrize(("linha", "valor", "motivo"), [
    ("oito", "'oito'", "não é um número"),
    ("true", "True", "é um booleano, não um número"),
    ("0", "0", "precisa ser maior que zero"),
    ("-2", "-2", "precisa ser maior que zero"),
    (".inf", "inf", "não é um número finito"),
])  # fmt: skip
def test_aviso_de_custo_invalido_no_doctor_e_erro_com_campo_valor_e_motivo(projeto, tmp_path, linha, valor, motivo):
    """custo.teto_lote_usd inválido → ❌ com o campo, o valor e o motivo, pela regra única da entrega
    (antes deste lote, o doctor não dizia nada e o problema só aparecia com o lote rodando)."""
    texto = BRIDGE_YAML.format(comando="pytest -q", regra="Nada se apaga.") + f"custo:\n  teto_lote_usd: {linha}\n"
    _crlf(projeto / "bridge.yaml", texto)
    r = diagnostico.diagnosticar(projeto, _desktop(tmp_path, {"ponte-falso": _registrado(projeto)}))
    (erro,) = [c for c in r if c.nivel == ERRO]
    assert "custo.teto_lote_usd" in erro.texto and f"inválido: {valor} ({motivo})" in erro.texto
    assert "custo.teto_lote_usd" in erro.acao and "Configurações" in erro.acao
    assert diagnostico.conferir_teto({"custo": {"teto_lote_usd": 8}}, projeto / "bridge.yaml") == []
    assert diagnostico.conferir_teto({"custo": {"teto_lote_usd": None}}, projeto / "bridge.yaml") == []
    assert diagnostico.conferir_teto({}, projeto / "bridge.yaml") == []

# ── O quadro do Backlog.md ───────────────────────────────────────────────────


def _kanban(ab: Path, linhas: str) -> None:
    arq = ab / "bridge.yaml"
    _crlf(arq, arq.read_text(encoding="utf-8").replace("kanban:\n", "kanban:\n" + linhas, 1))


def test_quadro_em_dia_e_ok_com_o_caminho(projeto):
    cfg = configuracao.carregar(projeto / "bridge.yaml")
    r = diagnostico.conferir_quadro(cfg)
    assert _niveis(r) == [OK] and str(projeto / "bridge-notes" / "backlog") in r[0].texto


def test_quadro_do_auto_bridge_ainda_nao_criado_e_aviso_com_o_comando(projeto):
    shutil.rmtree(projeto / "bridge-notes" / "backlog")
    r = diagnostico.conferir_quadro(configuracao.carregar(projeto / "bridge.yaml"))
    assert _niveis(r) == [AVISO] and "backlog init" in r[0].acao


def test_kanban_pasta_que_nao_existe_e_erro(projeto, tmp_path):
    _kanban(projeto, '  pasta: "nao-existe"\n')
    config = _desktop(tmp_path, {"ponte-falso": _registrado(projeto)})
    r = diagnostico.diagnosticar(projeto, config)
    assert _com(r, ERRO, "kanban.pasta aponta para") and "nao-existe" in _com(r, ERRO, "kanban.pasta")[0].texto


def test_kanban_pasta_fora_da_raiz_e_erro_do_bridge_yaml(projeto, tmp_path):
    _kanban(projeto, '  pasta: "../../fora"\n')
    r = diagnostico.diagnosticar(projeto, _desktop(tmp_path, {}))
    assert _com(r, ERRO, "bridge.yaml não carrega") and "kanban.pasta" in _com(r, ERRO, "não carrega")[0].texto


def test_quadro_do_projeto_com_etapa_sem_coluna_e_aviso(projeto):
    quadro = projeto.parent / "backlog"
    _crlf(quadro / "config.yml", 'statuses: ["To Do", "Doing", "Em teste"]\n')
    _kanban(projeto, '  pasta: "backlog"\n  etapas:\n    execucao: "Doing"\n    especificar: null\n')
    r = diagnostico.conferir_quadro(configuracao.carregar(projeto / "bridge.yaml"))
    assert _niveis(r) == [AVISO]
    for trecho in ("especificar (sem coluna)", "'Entregue' não é coluna", "'A fazer' não é coluna", str(quadro)):
        assert trecho in r[0].texto, r[0].texto
    assert "execucao" not in r[0].texto.split("Colunas")[0] and "teste" not in r[0].texto.split("Colunas")[0]


def test_quadro_na_raiz_com_backlog_config_yml(projeto):
    raiz = projeto.parent
    (raiz / "gestao").mkdir()
    _crlf(raiz / "backlog.config.yml", 'backlog_directory: "gestao"\n'
          'statuses: ["A fazer", "Especificar", "Em execução", "Em teste", "Entregue"]\n')  # fmt: skip
    _kanban(projeto, '  pasta: "gestao"\n')
    r = diagnostico.conferir_quadro(configuracao.carregar(projeto / "bridge.yaml"))
    assert _niveis(r) == [OK] and str(raiz / "gestao") in r[0].texto


def test_quadro_sem_configuracao_e_aviso(projeto):
    (projeto.parent / "q").mkdir()
    _kanban(projeto, '  pasta: "q"\n')
    r = diagnostico.conferir_quadro(configuracao.carregar(projeto / "bridge.yaml"))
    assert _niveis(r) == [AVISO] and "sem configuração" in r[0].texto


def test_checagens_com_card_que_nao_existe_no_quadro_e_aviso(projeto):
    """O doctor passa o quadro de kanban.pasta para a cruzada."""
    _crlf(projeto / "bridge-notes" / "ponte.md", PONTE_COM_BILHETE.replace("Card: TASK-1", "Card: TASK-99").replace("task-1-", "task-99-"))
    [c] = _checagens(projeto)
    assert c.nivel == AVISO and "molde 0 · cruzada 1" in c.texto


# ── Porta do observa repetida entre projetos ────────────────────────────────


def _outro(tmp_path: Path, nome: str, porta: str) -> dict:
    ab = tmp_path / nome / "auto-bridge"
    _crlf(ab / "bridge.yaml", f'mcp:\n  servidor: "{nome}"\n  prefixo_tools: "ponte_{nome[-2:]}_"\nexecucao:\n  porta_observa: {porta}\n')
    return {"command": "python", "args": [str(_crlf(ab / "tools-bridge" / "ponte" / "servidor.py", "#\n"))]}


def _com_porta(projeto: Path, porta: str):
    arq = projeto / "bridge.yaml"
    arq.write_bytes(arq.read_bytes().replace(b"porta_observa: null", f"porta_observa: {porta}".encode()))
    return configuracao.carregar(arq)


def test_porta_igual_a_de_outro_projeto_registrado_e_aviso(projeto, tmp_path):
    cfg = _com_porta(projeto, "8702")
    config = _desktop(tmp_path, {"ponte-falso": _registrado(projeto), "ponte-vz": _outro(tmp_path, "ponte-vz", "8702"),
                                 "ponte-ok": _outro(tmp_path, "ponte-ok", "8703")})  # fmt: skip
    [aviso] = diagnostico.conferir_porta_observa(cfg, config)
    assert aviso.nivel == AVISO and "8702 é também a do observa de ponte-vz" in aviso.texto
    assert "execucao.porta_observa" in aviso.acao
    assert _com(diagnostico.diagnosticar(projeto, config), AVISO, "também a do observa")


def test_porta_null_conta_como_8701(projeto, tmp_path):
    cfg = configuracao.carregar(projeto / "bridge.yaml")  # porta_observa: null
    config = _desktop(tmp_path, {"ponte-vz": _outro(tmp_path, "ponte-vz", "null")})
    [aviso] = diagnostico.conferir_porta_observa(cfg, config)
    assert "8701" in aviso.texto and "null" in aviso.texto


def test_porta_so_deste_projeto_nao_gera_linha(projeto, tmp_path):
    cfg = _com_porta(projeto, "8705")
    config = _desktop(tmp_path, {"ponte-falso": _registrado(projeto), "ponte-vz": _outro(tmp_path, "ponte-vz", "8702")})
    assert diagnostico.conferir_porta_observa(cfg, config) == []
    assert diagnostico.conferir_porta_observa(cfg, None) == []


# ── A ponte responde (o servidor.py pelo stdio) ─────────────────────────────


def _servidor_falso(ab: Path, prefixo: str = "ponte_fx_", modo: str = "ok") -> Path:
    """Um servidor MCP de mentira no lugar do servidor.py da cópia: ok, mudo (não responde), cai (sai
    na subida com o motivo na saída de erro) ou erro (o andamento falha)."""
    texto = f'''import sys, time
from mcp.server.fastmcp import FastMCP
if {modo!r} == "mudo":
    time.sleep(120)
if {modo!r} == "cai":
    print("ponte: não subi. campo obrigatório ausente no bridge.yaml: mcp.servidor", file=sys.stderr)
    raise SystemExit(2)
mcp = FastMCP("falso")
def _fazer(acao):
    def f() -> str:
        if acao == "andamento" and {modo!r} == "erro":
            raise RuntimeError("andamento quebrado de propósito")
        return '{{"andamento": []}}'
    return f
for acao in ("entregar", "andamento", "bilhete", "responder", "parar", "placar", "checar"):
    mcp.tool(name={prefixo!r} + acao)(_fazer(acao))
mcp.run()
'''
    arq = ab / "tools-bridge" / "ponte" / "servidor.py"
    arq.write_text(texto, encoding="utf-8")
    return arq


def _cfg(ab: Path):
    return configuracao.carregar(ab / "bridge.yaml")


def test_ponte_que_nao_sobe_e_erro_no_doctor(projeto, tmp_path):
    _servidor_falso(projeto, modo="cai")
    r = diagnostico.diagnosticar(projeto, _desktop(tmp_path, {"ponte-falso": _registrado(projeto)}))
    (c,) = _com(r, ERRO, "a ponte não subiu pelo stdio")
    assert "campo obrigatório ausente no bridge.yaml: mcp.servidor" in c.texto
    assert "reinicie o Claude Desktop" in c.acao


def test_ponte_com_as_sete_ferramentas_e_ok_com_o_numero(projeto):
    _servidor_falso(projeto)
    (c,) = CONFERIR_PONTE(_cfg(projeto))
    assert c.nivel == OK and "7 ferramentas com o prefixo ponte_fx_" in c.texto, c.linhas()


def test_ponte_com_prefixo_trocado_e_erro(projeto):
    _servidor_falso(projeto, prefixo="ponte_xx_")
    (c,) = CONFERIR_PONTE(_cfg(projeto))
    assert c.nivel == ERRO and "sem as ferramentas ponte_fx_andamento" in c.texto and "ponte_xx_entregar" in c.texto, c.linhas()


def test_ponte_muda_e_erro_no_limite_e_o_processo_sai(projeto):
    import psutil

    arq = _servidor_falso(projeto, modo="mudo")
    inicio = __import__("time").monotonic()
    (c,) = CONFERIR_PONTE(_cfg(projeto), limite_s=3)
    assert c.nivel == ERRO and "não respondeu em 3 s" in c.texto, c.linhas()
    assert __import__("time").monotonic() - inicio < 15

    def vivos():
        achados = []
        for p in psutil.process_iter(["cmdline"]):
            try:
                if str(arq) in " ".join(p.info["cmdline"] or []):
                    achados.append(p.pid)
            except (psutil.Error, TypeError):
                continue
        return achados

    for _ in range(20):
        if not vivos():
            break
        __import__("time").sleep(0.25)
    assert vivos() == []


def test_ponte_com_o_andamento_em_erro_e_erro(projeto):
    _servidor_falso(projeto, modo="erro")
    (c,) = CONFERIR_PONTE(_cfg(projeto))
    assert c.nivel == ERRO and "ponte_fx_andamento deu erro" in c.texto and "andamento quebrado de propósito" in c.texto, c.linhas()


def test_ponte_de_verdade_responde_e_nao_grava_nada(projeto):
    for arq in (RAIZ_MODELO / "tools-bridge" / "ponte").glob("*.py"):
        shutil.copy2(arq, projeto / "tools-bridge" / "ponte" / arq.name)
    pasta = projeto.parent
    antes = {x: x.read_bytes() for x in pasta.rglob("*") if x.is_file() and ".git" not in x.parts}
    (c,) = CONFERIR_PONTE(_cfg(projeto))
    assert c.nivel == OK and "7 ferramentas com o prefixo ponte_fx_" in c.texto and "ponte_fx_andamento respondeu" in c.texto, c.linhas()
    depois = {x: x.read_bytes() for x in pasta.rglob("*") if x.is_file() and ".git" not in x.parts}
    assert depois == antes


def test_doctor_conta_o_parou_sem_gravar_na_execucao(projeto):
    """Execução "rodando" com o processo morto (pid de mentira): antes, o andamento chamado pelo doctor
    gravava o PAROU (estado, fim e evento) na execução. Agora estado.json e eventos.jsonl ficam iguais."""
    for arq in (RAIZ_MODELO / "tools-bridge" / "ponte").glob("*.py"):
        shutil.copy2(arq, projeto / "tools-bridge" / "ponte" / arq.name)
    execucao = projeto / "bridge-notes" / "execucoes" / "20261226-100000-abc123"
    execucao.mkdir(parents=True)
    (execucao / "pedido.json").write_text(json.dumps({"mensagem": "lote", "resume": None}), encoding="utf-8")
    (execucao / "estado.json").write_text(json.dumps({"id": execucao.name, "estado": "rodando", "pid": 999_999_999,
                                                      "inicio": "2026-12-26T10:00:00-03:00"}), encoding="utf-8")  # fmt: skip
    (execucao / "eventos.jsonl").write_text(json.dumps({"hora": "2026-12-26T10:01:00-03:00", "tipo": "texto", "texto": "x"}) + "\n",
                                            encoding="utf-8")  # fmt: skip
    pasta = projeto.parent
    antes = {x: x.read_bytes() for x in pasta.rglob("*") if x.is_file() and ".git" not in x.parts}
    (c,) = CONFERIR_PONTE(_cfg(projeto))
    assert c.nivel == OK and "ponte_fx_andamento respondeu" in c.texto, c.linhas()
    depois = {x: x.read_bytes() for x in pasta.rglob("*") if x.is_file() and ".git" not in x.parts}
    assert depois[execucao / "estado.json"] == antes[execucao / "estado.json"]
    assert depois[execucao / "eventos.jsonl"] == antes[execucao / "eventos.jsonl"]
    assert depois == antes


# ── As revisões do chat (bridge-notes\revisoes\), com a regra do observa ────

ID_REV = "20261226-203748-508199"
REVISAO_OK = {"etapa": "Fase 10", "lote": "21", "hora": "2026-12-26T21:55:00-03:00", "correcoes_obrigatorias": 0, "sugestoes": 2}


def _placar_rev(ab: Path, id_: str = ID_REV, etapa: str = "Fase 10", lote: str = "21") -> None:
    arq = ab / "bridge-notes" / "placares" / f"{id_}.json"
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps({"execucao": {"id": id_, "etapa": etapa, "lote": lote, "estado": "terminado"},
                               "lote": {"custo_usd_equivalente": 1.0, "turnos": 3}}), encoding="utf-8")  # fmt: skip


def _revisao(ab: Path, dados, id_: str = ID_REV) -> None:
    arq = ab / "bridge-notes" / "revisoes" / f"{id_}.json"
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(dados if isinstance(dados, str) else json.dumps(dados), encoding="utf-8")


def _revs(ab: Path):
    return diagnostico.conferir_revisoes(_cfg(ab))


def test_revisoes_sem_a_pasta_nada(projeto):
    assert _revs(projeto) == []
    assert not [c for c in diagnostico.diagnosticar(projeto, None) if "revisões do chat" in c.texto or "revisoes" in c.texto.split(":")[0]]


def test_revisoes_pasta_vazia_e_arquivo_valido_sao_ok(projeto):
    (projeto / "bridge-notes" / "revisoes").mkdir(parents=True)
    assert [(c.nivel, c.texto) for c in _revs(projeto)] == [(OK, "revisões do chat (bridge-notes\\revisoes\\): nenhum arquivo ainda")]
    _placar_rev(projeto)
    _revisao(projeto, REVISAO_OK)
    assert [(c.nivel, c.texto) for c in _revs(projeto)] == [(OK, "revisões do chat (bridge-notes\\revisoes\\): 1 arquivo, sem defeito")]


@pytest.mark.parametrize(
    ("dados", "trecho"),
    [
        ({k: v for k, v in REVISAO_OK.items() if k != "hora"}, "falta o campo hora"),
        ({**REVISAO_OK, "correcoes_obrigatorias": -1}, "correcoes_obrigatorias negativo"),
        ({**REVISAO_OK, "sugestoes": "duas"}, "sugestoes não é um número inteiro"),
        ({**REVISAO_OK, "lote": "20"}, "a revisão é de Fase 10 · Sprint 20, não de Fase 10 · Sprint 21: não vale"),
        ({**REVISAO_OK, "hora": "21:55"}, "hora ilegível"),
        ("{ não é json", "ilegível"),
        ([1, 2], "não é um objeto JSON"),
    ],
)  # fmt: skip
def test_revisao_com_defeito_e_aviso_com_o_arquivo_e_o_motivo(projeto, dados, trecho):
    _placar_rev(projeto)
    _revisao(projeto, dados)
    r = _revs(projeto)
    assert len(r) == 1 and r[0].nivel == AVISO, r
    assert r[0].texto.startswith(f"bridge-notes\\revisoes\\{ID_REV}.json com defeito (não conta como revisado): ")
    assert trecho in r[0].texto and "revisao.md" in r[0].acao


def test_revisao_e_a_mesma_regra_do_observa(projeto, monkeypatch):
    """Uma regra só: o doctor chama a defeito_da_revisao do observa, sem cópia."""
    ob = diagnostico._observa()
    vistos = []
    monkeypatch.setattr(ob, "defeito_da_revisao", lambda dados, etapa, lote: vistos.append((etapa, lote)) or "defeito de teste")
    _placar_rev(projeto)
    _revisao(projeto, REVISAO_OK)
    r = _revs(projeto)
    assert vistos == [("Fase 10", "21")] and "defeito de teste" in r[0].texto
    fonte = (PASTA_PONTE / "diagnostico.py").read_text(encoding="utf-8")
    assert "def defeito_da_revisao" not in fonte and "CAMPOS_DA_REVISAO" not in fonte


def test_revisao_sem_execucao_e_nome_invalido_e_leitura_que_falha(projeto, monkeypatch):
    _revisao(projeto, REVISAO_OK)  # sem placar nem estado.json desse id
    r = _revs(projeto)
    assert r[0].nivel == AVISO and "não está nas Métricas nem nas execuções" in r[0].texto
    _revisao(projeto, REVISAO_OK, id_="nome com espaço")
    textos = [c.texto for c in _revs(projeto)]
    assert any("nome com espaço.json" in x and "id de execução inválido" in x for x in textos)
    monkeypatch.setattr(diagnostico, "_observa", lambda: (_ for _ in ()).throw(ImportError("sem o observa")))
    r = _revs(projeto)
    assert [c.nivel for c in r] == [AVISO] and "não conferidas" in r[0].texto and "sem o observa" in r[0].texto


# ── A Sprint fora do grupo do Claude Desktop ─────────────────────────────────


def test_grupo_de_verdade_inicia_um_programa_de_teste_e_o_encerra(projeto):
    """Sem mudar nada: o programa de teste nasce pelo caminho novo, filho do WmiPrvSE.exe, e não fica no ar."""
    import grupo
    import psutil

    antes = {p.pid for p in psutil.process_iter()}
    r = diagnostico.conferir_grupo(diagnostico.conferir_bridge_yaml(projeto)[1])
    if sys.platform != "win32":
        assert r[0].nivel == OK and "fora do Windows" in r[0].texto
        return
    assert r[0].nivel == OK and "fora do grupo do Claude Desktop" in r[0].texto and "WmiPrvSE" in r[0].texto, r[0].linhas()
    novos = [p for p in psutil.process_iter(["cmdline"]) if p.pid not in antes and str(grupo.ARQUIVO) in (p.info["cmdline"] or [])]
    assert novos == []


def test_grupo_que_nao_deu_vira_aviso_com_o_que_fazer(projeto):
    cfg = diagnostico.conferir_bridge_yaml(projeto)[1]
    r = diagnostico.conferir_grupo(cfg, testar=lambda: {"ok": False, "motivo": "o Windows não respondeu em 10 s"})
    assert r[0].nivel == AVISO and "do jeito antigo" in r[0].texto and "não respondeu" in r[0].texto
    assert "WMI" in r[0].acao
    quebra = diagnostico.conferir_grupo(cfg, testar=lambda: 1 / 0)
    assert quebra[0].nivel == AVISO and "ZeroDivisionError" in quebra[0].texto


def test_grupo_e_a_ultima_sprint_com_o_caminho_guardado(projeto):
    cfg = diagnostico.conferir_bridge_yaml(projeto)[1]
    ok = lambda: {"ok": True, "conferido": True, "como": "fora da lista (teste)", "segundos": 0.6, "pai": "WmiPrvSE.exe",
                  "variaveis": 60}  # noqa: E731
    assert len(diagnostico.conferir_grupo(cfg, testar=ok)) == 1  # sem execução: só a linha do teste
    antiga = cfg.execucoes / "20990101-000000-000001"
    antiga.mkdir(parents=True)
    (antiga / "estado.json").write_text(json.dumps({"estado": "terminado"}), encoding="utf-8")
    assert len(diagnostico.conferir_grupo(cfg, testar=ok)) == 1  # execução de antes do caminho novo: nada
    nova = cfg.execucoes / "20990101-000000-000002"
    nova.mkdir()
    (nova / "estado.json").write_text(json.dumps({"lancamento": {"caminho": "fora do grupo do Claude Desktop",
                                                                 "conferencia": "fora"}}), encoding="utf-8")  # fmt: skip
    r = diagnostico.conferir_grupo(cfg, testar=ok)
    assert r[1].nivel == OK and "fora do grupo do Claude Desktop (conferido: fora do grupo)" in r[1].texto
    (nova / "estado.json").write_text(json.dumps({"lancamento": {"caminho": "como antes", "motivo": "código 2: acesso negado",
                                                                 "aviso": "Esta Sprint não sobrevive"}}), encoding="utf-8")  # fmt: skip
    r = diagnostico.conferir_grupo(cfg, testar=ok)
    assert r[1].nivel == AVISO and "nasceu como antes" in r[1].texto and "acesso negado" in r[1].texto
    (nova / "estado.json").write_text(json.dumps({"lancamento": {"caminho": "fora do grupo do Claude Desktop",
                                                                 "conferencia": "não conferido",
                                                                 "motivo": "a lista do grupo não veio (TimeoutExpired)",
                                                                 "aviso": "Não deu para confirmar"}}), encoding="utf-8")  # fmt: skip
    r = diagnostico.conferir_grupo(cfg, testar=ok)
    assert r[1].nivel == AVISO and "nasceu pelo caminho novo" in r[1].texto and "não deu para conferir" in r[1].texto
    assert "não veio" in r[1].texto and "como antes" not in r[1].texto


def test_grupo_nao_conferido_nao_vira_ok(projeto):
    """O programa de teste nasceu, mas o grupo não foi conferido: ⚠️ dizendo que não conferiu e por quê, nunca ✅."""
    cfg = diagnostico.conferir_bridge_yaml(projeto)[1]
    r = diagnostico.conferir_grupo(cfg, testar=lambda: {"ok": True, "conferido": False, "pai": "WmiPrvSE.exe",
                                                        "como": "o grupo do programa de teste tem o Claude Desktop e não deu para separar do grupo dele",
                                                        "variaveis": 60, "segundos": 0.5})  # fmt: skip
    assert r[0].nivel == AVISO and "não conferi" in r[0].texto and "não deu para separar" in r[0].texto
    assert "nasce fora do grupo" not in r[0].texto and r[0].acao
    sem_chave = diagnostico.conferir_grupo(cfg, testar=lambda: {"ok": True, "pai": "WmiPrvSE.exe", "variaveis": 60})
    assert sem_chave[0].nivel == AVISO  # resposta sem "conferido" também não é ✅


def test_grupo_conferido_diz_como_entre_parenteses(projeto):
    cfg = diagnostico.conferir_bridge_yaml(projeto)[1]
    r = diagnostico.conferir_grupo(cfg, testar=lambda: {"ok": True, "conferido": True, "pai": "WmiPrvSE.exe",
                                                        "como": "fora da lista do grupo do Claude Desktop, lida depois de ele nascer",
                                                        "variaveis": 60})  # fmt: skip
    assert r[0].nivel == OK and "nasce fora do grupo do Claude Desktop" in r[0].texto
    assert "(conferido: fora da lista do grupo" in r[0].texto


def test_a_ultima_medida_da_velocidade_no_doctor(projeto):
    cfg = diagnostico.conferir_bridge_yaml(projeto)[1]
    (c,) = diagnostico.conferir_velocidade(cfg)
    assert c.nivel == OK and "ainda não foi medida" in c.texto  # sem Sprint medida
    antiga = cfg.execucoes / "20990101-000000-000001"
    antiga.mkdir(parents=True)
    v = {"medido": True, "ponte_s": 0.39, "direto_s": 0.05, "razao": 7.8, "computador": "PC-EXEMPLO"}
    (antiga / "estado.json").write_text(json.dumps({"velocidade": v}), encoding="utf-8")
    nova = cfg.execucoes / "20990101-000000-000002"
    nova.mkdir()
    (nova / "estado.json").write_text(json.dumps({"estado": "terminado"}), encoding="utf-8")  # sem a medida: a anterior vale
    (c,) = diagnostico.conferir_velocidade(cfg)
    assert c.nivel == AVISO and "razão 7,8" in c.texto and "PC-EXEMPLO" in c.texto and "000001" in c.texto
    assert "desempenho.ps1 ajustar" in c.acao and "A ponte está lenta" in c.acao
    (nova / "estado.json").write_text(json.dumps({"velocidade": {**v, "ponte_s": 0.05, "razao": 1.02}}), encoding="utf-8")
    (c,) = diagnostico.conferir_velocidade(cfg)
    assert c.nivel == OK and "razão 1,02" in c.texto and "000002" in c.texto
    (nova / "estado.json").write_text(json.dumps({"velocidade": {"medido": False, "motivo": "só no Windows"}}), encoding="utf-8")
    (c,) = diagnostico.conferir_velocidade(cfg)
    assert c.nivel == OK and "não foi medida" in c.texto and "só no Windows" in c.texto
