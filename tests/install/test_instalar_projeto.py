"""install.ps1 -Projeto, testado no Windows PowerShell 5.1.

Cada caso carrega o script com ". .\\install.ps1" e troca por falsas as peças da máquina (as mesmas
do test_install.py: nenhum instalador roda), o iniciar.py, o uv sync, o registrar.py, o doctor, a
leitura dos outros projetos do Claude Desktop e a porta ocupada. O git é o de verdade, numa pasta
temporária, com uma configuração global própria (GIT_CONFIG_GLOBAL): nunca a do dono. A configuração
do Claude Desktop é sempre a de mentira (AUTO_BRIDGE_CONFIG_DESKTOP). Dois casos rodam o iniciar.py
de verdade (acento, espaço e aspas chegando ao Python) e três rodam o install.ps1 por -File, como o
bloco da etapa 5, mas param antes das peças da máquina (valores ou pasta com código)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[2]
INSTALL = RAIZ / "install.ps1"
OK, AVISO, ERRO = "✅", "⚠️", "❌"
ORDEM = ["valores", "pasta", "maquina", "git", "iniciar", "porta", "uv", "registrar", "doctor", "commit"]

pytestmark = pytest.mark.skipif(shutil.which("powershell") is None or shutil.which("git") is None,
                                reason="Windows PowerShell 5.1 ou git não encontrado")  # fmt: skip

PECAS = [("git", "Get-VersaoGit", "Install-Git"), ("node", "Get-VersaoNode", "Install-Node"),
         ("backlog", "Get-VersaoBacklog", "Install-Backlog"), ("uv", "Get-VersaoUv", "Install-Uv"),
         ("python", "Get-PythonDoUv", "Install-Python"), ("venv", "Get-PythonDoVenv", "Install-Venv"),
         ("claude", "Get-VersaoClaude", "Install-ClaudeCode")]  # fmt: skip


def _ps(valor) -> str:
    """Literal do PowerShell entre aspas simples (aspas simples dobradas)."""
    return "'" + str(valor).replace("'", "''") + "'"


CABECALHO = r"""
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:GIT_CONFIG_GLOBAL = {gitcfg}
$env:GIT_CONFIG_NOSYSTEM = '1'
$env:AUTO_BRIDGE_CONFIG_DESKTOP = {desktop}
. {install}
function winget {{ throw 'winget real chamado no teste' }}
function npm {{ throw 'npm real chamado no teste' }}
function uv {{ throw 'uv real chamado no teste' }}
function Invoke-Processo {{ throw 'Invoke-Processo real chamado no teste' }}
function Invoke-InstaladorOficial {{ throw 'instalador oficial real chamado no teste' }}
function Update-PathDaSessao {{ }}
function Get-InfoWindows {{ [pscustomobject]@{{ Build = 26100; Texto = 'Windows falso' }} }}
function Get-VersaoPowerShell {{ [version]'5.1.26100.1' }}
function Test-Winget {{ $true }}
function Get-ClaudeDesktop {{ 'Claude Desktop falso' }}
$script:Chamadas = New-Object System.Collections.ArrayList
$script:Estado = @{{}}
$script:Falhas = @{{}}
$script:Outros = @()
$script:Ocupada = @{{}}
$script:Doctor = 0
"""

FALSOS_DO_PROJETO = r"""
function Get-OutrosProjetos([string]$Copia) { $script:Outros }
function Get-PortaOcupada([int]$Porta, [string]$Copia) { $script:Ocupada["$Porta"] }
function Invoke-ProjetoIniciar($V) {
    [void]$script:Chamadas.Add('iniciar')
    $c = Join-Path $V.Projeto 'auto-bridge'
    if ($script:Falhas['iniciar'] -eq 'erro') { return [pscustomobject]@{ Codigo = 1; Linhas = @('ERRO  recusado pelo iniciar falso') } }
    New-Item -ItemType Directory -Force -Path "$c\bridge-notes", "$c\tools-bridge\ponte" | Out-Null
    if ($script:Falhas['iniciar'] -eq 'meio') {
        $script:Falhas.Remove('iniciar')
        [IO.File]::WriteAllText("$c\doctor.ps1", 'pela metade')
        return [pscustomobject]@{ Codigo = 1; Linhas = @('ERRO  [Errno 28] No space left on device') }
    }
    $yaml = "projeto:`r`n  nome: $(ConvertTo-Json $V.Nome.Trim())`r`nmcp:`r`n  servidor: $(ConvertTo-Json $V.Servidor)`r`n" +
            "  prefixo_tools: $(ConvertTo-Json $V.Prefixo)`r`nexecucao:`r`n  porta_reservada: null`r`n  porta_observa: 8702               # porta`r`n"
    [IO.File]::WriteAllText("$c\bridge.yaml", $yaml, (New-Object Text.UTF8Encoding($false)))
    foreach ($a in 'doctor.ps1', 'bridge-notes\soul.md', 'bridge-notes\CLAUDE.md', 'tools-bridge\ponte\servidor.py') { [IO.File]::WriteAllText("$c\$a", 'x') }
    [IO.File]::WriteAllText("$($V.Projeto)\CLAUDE.md", "@auto-bridge/bridge-notes/CLAUDE.md`r`n")
    [IO.File]::WriteAllText("$($V.Projeto)\.gitignore", "auto-bridge/tools-bridge/.venv/`r`nauto-bridge/bridge-notes/instalacao.json`r`nx_backup/`r`n")
    [pscustomobject]@{ Codigo = 0; Linhas = @("OK    modelo copiado para $c", 'AVISO aviso do iniciar falso') }
}
function Invoke-ProjetoUvSync([string]$Copia) {
    [void]$script:Chamadas.Add('uv-sync')
    if ($script:Falhas['uv'] -eq 'erro') { $script:Falhas.Remove('uv'); return [pscustomobject]@{ Codigo = 2; Linhas = @('error: Failed to fetch: rede fora do ar') } }
    New-Item -ItemType Directory -Force -Path "$Copia\tools-bridge\.venv\Scripts" | Out-Null
    [IO.File]::WriteAllText("$Copia\tools-bridge\.venv\Scripts\python.exe", '')
    [pscustomobject]@{ Codigo = 0; Linhas = @('Installed 9 packages') }
}
function Invoke-ProjetoRegistrar([string]$Copia) {
    [void]$script:Chamadas.Add('registrar')
    if ($script:Falhas['registrar'] -eq 'sem desktop') { return [pscustomobject]@{ Codigo = 1; Linhas = @('AVISO Claude Desktop não encontrado neste usuário: nada foi gravado.') } }
    $marca = "$Copia\tools-bridge\.registrado-falso"
    if (Test-Path -LiteralPath $marca) { return [pscustomobject]@{ Codigo = 0; Linhas = @('OK    ponte já estava registrado em config falso: nada mudou.') } }
    [IO.File]::WriteAllText($marca, '')
    [pscustomobject]@{ Codigo = 0; Linhas = @('OK    ponte registrado em config falso', 'AVISO Reinicie o Claude Desktop (pela bandeja: Sair, e abra de novo).') }
}
function Invoke-ProjetoDoctor([string]$Copia) {
    [void]$script:Chamadas.Add('doctor')
    if ($script:Doctor -ne 0) { return [pscustomobject]@{ Codigo = 1; Linhas = @('❌ alguma coisa do doctor falso', '   → faça isto') } }
    [pscustomobject]@{ Codigo = 0; Linhas = @('Resumo: 20 ✅ · 0 ⚠️ · 0 ❌') }
}
"""


def _maquina(ausentes: set[str], falhas: set[str]) -> str:
    linhas = []
    for chave, conferir, instalar in PECAS:
        linhas.append(f"$script:Estado['{chave}'] = {'$null' if chave in ausentes else repr('v1')}")
        linhas.append(f"function {conferir} {{ $script:Estado['{chave}'] }}")
        corpo = "return 1" if chave in falhas else f"$script:Estado['{chave}'] = 'instalado agora'; return 0"
        linhas.append(f"function {instalar} {{ [void]$script:Chamadas.Add('peca-{chave}'); {corpo} }}")
    return "\n".join(linhas)


def _valores(pasta, nome="Projeto Teste", servidor="ponte-teste", prefixo="ponte_tt_", regra="nunca apagar dados|dados\\ fora do git",
             testes=None) -> str:  # fmt: skip
    return (f"New-ValoresDoProjeto {_ps(pasta)} {_ps(nome)} {_ps(servidor)} {_ps(prefixo)} {_ps(regra)} "
            f"{_ps(testes or '')} ${'true' if testes is not None else 'false'} $false")  # fmt: skip


@pytest.fixture
def git_global(tmp_path):
    """Configuração global do git só do teste, com identidade (a do dono nunca é lida)."""
    arq = tmp_path / "gitconfig"
    arq.write_text("[user]\n\tname = Teste\n\temail = teste@example.invalid\n[init]\n\tdefaultBranch = main\n", encoding="utf-8")
    return arq


def rodar(pasta: Path, git_global: Path, *, rodadas=1, valores: str | None = None, ausentes=(), falhas_maquina=(),
          antes="", entre="", iniciar_real=False) -> dict:  # fmt: skip
    """Roda Invoke-InstalacaoProjeto `rodadas` vezes no mesmo processo; devolve a saída de cada uma."""
    desktop = pasta.parent / "desktop-de-mentira" / "claude_desktop_config.json"
    desktop.parent.mkdir(exist_ok=True)
    script = CABECALHO.format(gitcfg=_ps(git_global), desktop=_ps(desktop), install=_ps(INSTALL))
    script += _maquina(set(ausentes), set(falhas_maquina)) + "\n" + FALSOS_DO_PROJETO
    if iniciar_real:  # o iniciar.py de verdade (Invoke-ProjetoIniciar do script), recarregado por cima do falso
        script += "\n" + _funcao_real("Invoke-ProjetoIniciar") + "\n"
    script += antes + "\n"
    for k in range(rodadas):
        script += f"'=== RODADA {k}'\nInvoke-InstalacaoProjeto ({valores or _valores(pasta)})\n"
        script += "'CHAMADAS=' + ($script:Chamadas -join ',')\n'CODIGO=' + $script:CodigoSaida\n$script:Chamadas.Clear()\n"
        if k == 0:
            script += entre + "\n"
    caso = pasta.parent / "caso.ps1"
    caso.write_bytes(script.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8-sig"))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(caso)],
                       capture_output=True, timeout=300, check=False)  # fmt: skip
    saida = r.stdout.decode("utf-8", "replace")
    erro = r.stderr.decode("utf-8", "replace")
    assert "real chamado no teste" not in saida + erro, saida + erro
    partes = saida.split("=== RODADA ")[1:]
    assert len(partes) == rodadas, saida + erro
    rodadas_saida = []
    for parte in partes:
        linhas = parte.splitlines()[1:]
        fim = {k: v for k, _, v in (x.partition("=") for x in linhas if re.match(r"^(CHAMADAS|CODIGO)=", x))}
        assert set(fim) == {"CHAMADAS", "CODIGO"}, saida + erro
        corpo = [x for x in linhas if not re.match(r"^(CHAMADAS|CODIGO)=", x)]
        rodadas_saida.append({"linhas": corpo, "saida": "\n".join(corpo), "codigo": int(fim["CODIGO"]),
                              "chamadas": [c for c in fim["CHAMADAS"].split(",") if c],
                              "ultima": next((x for x in reversed(corpo) if x.strip()), "")})  # fmt: skip
    return {"rodadas": rodadas_saida, "stderr": erro, **rodadas_saida[-1]}


def _funcao_real(nome: str) -> str:
    """O texto da função `nome` do install.ps1 (para recolocá-la depois dos falsos)."""
    texto = INSTALL.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    m = re.search(rf"(?ms)^function {re.escape(nome)}\b.*?^}}\n", texto)
    assert m, nome
    return m.group(0)


def _json(pasta: Path) -> dict:
    return json.loads((pasta / "auto-bridge" / "bridge-notes" / "instalacao.json").read_text(encoding="utf-8"))


def _situacoes(dados: dict) -> dict[str, str]:
    return {p["chave"]: p["situacao"] for p in dados["passos"]}


def _git(pasta: Path, git_global: Path, *args) -> str:
    env = {"GIT_CONFIG_GLOBAL": str(git_global), "GIT_CONFIG_NOSYSTEM": "1", "PATH": __import__("os").environ["PATH"],
           "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")}  # fmt: skip
    return subprocess.run(["git", "-C", str(pasta), *args], capture_output=True, text=True, encoding="utf-8",
                          env=env, check=False).stdout  # fmt: skip


def _projeto(tmp_path: Path, nome="projeto") -> Path:
    p = tmp_path / nome
    p.mkdir()
    return p


# ── Pasta vazia, com documentos e com código ─────────────────────────────────


def test_pasta_vazia_faz_tudo_na_ordem_e_grava_o_instalacao_json(tmp_path, git_global):
    p = _projeto(tmp_path)
    r = rodar(p, git_global)
    assert r["codigo"] == 0 and r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"] + r["stderr"]
    assert r["chamadas"] == ["iniciar", "uv-sync", "registrar", "doctor"]
    d = _json(p)
    assert [x["chave"] for x in d["passos"]] == ORDEM
    assert _situacoes(d) == {"valores": "feito", "pasta": "feito", "maquina": "já estava", "git": "feito", "iniciar": "feito",
                             "porta": "feito", "uv": "feito", "registrar": "feito", "doctor": "feito", "commit": "feito"}  # fmt: skip
    assert d["pronto"] == "sim" and d["faltas"] == 0 and d["porta"] == 8702
    assert d["projeto"] == "Projeto Teste" and d["ponte"] == "ponte-teste" and d["prefixo"] == "ponte_tt_"
    assert d["pasta"] == str(p) and re.match(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$", d["hora"])
    assert "aviso do iniciar falso" in d["avisos"]
    assert all(set(x) == {"chave", "passo", "situacao", "detalhe", "acao"} for x in d["passos"])
    # o commit tem só o que a instalação gravou; o instalacao.json fica fora do git
    arquivos = _git(p, git_global, "show", "--name-only", "--format=", "HEAD").split()
    assert "CLAUDE.md" in arquivos and ".gitignore" in arquivos and "auto-bridge/bridge.yaml" in arquivos
    assert all(a in ("CLAUDE.md", ".gitignore") or a.startswith("auto-bridge/") for a in arquivos)
    assert not any("instalacao.json" in a or ".venv" in a for a in arquivos)
    assert _git(p, git_global, "log", "--format=%s").strip() == "auto-bridge: instalação do método"
    assert _git(p, git_global, "status", "--porcelain").strip() == ""


def test_pasta_so_com_documentos_e_planilhas_segue_e_nao_poe_os_documentos_no_commit(tmp_path, git_global):
    p = _projeto(tmp_path)
    (p / "proposta.docx").write_bytes(b"PK\x03\x04")
    (p / "custos.xlsx").write_bytes(b"PK\x03\x04")
    (p / "notas.md").write_text("# ideia", encoding="utf-8")
    (p / "imagens").mkdir()
    (p / "imagens" / "tela.png").write_bytes(b"\x89PNG")
    r = rodar(p, git_global)
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"]
    d = _json(p)
    assert d["passos"][1]["detalhe"] == "sem código"
    arquivos = _git(p, git_global, "show", "--name-only", "--format=", "HEAD").split()
    assert not any(a in arquivos for a in ("proposta.docx", "custos.xlsx", "notas.md", "imagens/tela.png"))
    assert "?? custos.xlsx" in _git(p, git_global, "status", "--porcelain")


@pytest.mark.parametrize(("arquivo", "tipo"), [("package.json", "dependências"), ("src/app.py", "fontes"),
                                               ("api/Projeto.csproj", "dependências"), ("scripts/rodar.ps1", "fontes")])  # fmt: skip
def test_pasta_com_codigo_recusa_antes_de_gravar_com_os_arquivos_que_provam(tmp_path, git_global, arquivo, tipo):
    p = _projeto(tmp_path)
    (p / arquivo).parent.mkdir(parents=True, exist_ok=True)
    (p / arquivo).write_text("x", encoding="utf-8")
    (p / "leia.docx").write_bytes(b"PK")
    antes = sorted(x.relative_to(p).as_posix() for x in p.rglob("*"))
    r = rodar(p, git_global)
    assert r["codigo"] == 1 and r["ultima"] == "FALTA RESOLVER: 1", r["saida"]
    linha = next(x for x in r["linhas"] if x.startswith(ERRO + " a pasta do projeto"))
    assert f"{tipo}: {arquivo.replace('/', chr(92))}" in linha
    assert "projeto com código só instala com -ComCodigo, e falta combinar o roteiro B com o chat" in linha
    assert r["chamadas"] == []  # nem as peças da máquina
    assert sorted(x.relative_to(p).as_posix() for x in p.rglob("*")) == antes  # nada gravado, nem .git
    assert not (p / "auto-bridge").exists()


def test_codigo_so_no_historico_do_git_tambem_recusa(tmp_path, git_global):
    p = _projeto(tmp_path)
    _git(p, git_global, "init", "-q")
    (p / "velho.py").write_text("print(1)", encoding="utf-8")
    _git(p, git_global, "add", "-A")
    _git(p, git_global, "commit", "-q", "-m", "c1")
    (p / "velho.py").unlink()
    _git(p, git_global, "commit", "-q", "-am", "c2")
    r = rodar(p, git_global)
    linha = next(x for x in r["linhas"] if x.startswith(ERRO + " a pasta do projeto"))
    assert "commits: velho.py" in linha and r["chamadas"] == []


# ── Segunda rodada, falha no meio e retomada ─────────────────────────────────


def test_segunda_rodada_nao_refaz_nada_e_so_confere(tmp_path, git_global):
    p = _projeto(tmp_path)
    r = rodar(p, git_global, rodadas=2)
    primeira, segunda = r["rodadas"]
    assert primeira["ultima"] == segunda["ultima"] == "INSTALAÇÃO PRONTA", segunda["saida"]
    assert segunda["chamadas"] == ["registrar", "doctor"]  # sem iniciar nem uv sync
    s = _situacoes(_json(p))
    assert s == {"valores": "feito", "pasta": "já estava", "maquina": "já estava", "git": "já estava", "iniciar": "já estava",
                 "porta": "já estava", "uv": "já estava", "registrar": "já estava", "doctor": "feito", "commit": "já estava"}  # fmt: skip
    assert len(_git(p, git_global, "log", "--format=%h").split()) == 1


def test_segunda_rodada_com_outro_servidor_falta_sem_mexer_na_copia(tmp_path, git_global):
    p = _projeto(tmp_path)
    assert rodar(p, git_global)["ultima"] == "INSTALAÇÃO PRONTA"
    r2 = rodar(p, git_global, valores=_valores(p, servidor="ponte-outra"))
    s = _situacoes(_json(p))
    assert s["iniciar"] == "falta" and r2["ultima"].startswith("FALTA RESOLVER")
    assert "-Servidor 'ponte-outra', mas a cópia tem 'ponte-teste'" in _json(p)["passos"][4]["detalhe"]
    assert "iniciar" not in r2["chamadas"]


def test_copia_antiga_sem_a_linha_no_gitignore_nao_poe_o_instalacao_json_no_git(tmp_path, git_global):
    p = _projeto(tmp_path)
    antes = "$script:Falhas['gitignore-antigo'] = 1"
    r = rodar(p, git_global, antes=antes + "\n" + _funcao_sem_linha())
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"]
    assert "instalacao.json" not in (p / ".gitignore").read_text(encoding="utf-8")
    assert not any("instalacao.json" in a for a in _git(p, git_global, "ls-files").split())
    assert "?? auto-bridge/bridge-notes/instalacao.json" in _git(p, git_global, "status", "--porcelain", "-uall")


def _funcao_sem_linha() -> str:
    """O iniciar falso, mas gravando o .gitignore de uma cópia antiga (sem a linha do instalacao.json)."""
    corpo = re.search(r"(?ms)^function Invoke-ProjetoIniciar\b.*?^}\n", FALSOS_DO_PROJETO).group(0)
    return corpo.replace("auto-bridge/bridge-notes/instalacao.json`r`n", "")


def test_iniciar_pela_metade_vai_para_a_quarentena_e_a_segunda_rodada_recomeca(tmp_path, git_global):
    p = _projeto(tmp_path)
    r = rodar(p, git_global, rodadas=2, antes="$script:Falhas['iniciar'] = 'meio'")
    primeira, segunda = r["rodadas"]
    assert primeira["ultima"].startswith("FALTA RESOLVER"), primeira["saida"]
    assert any("No space left" in x for x in primeira["linhas"] if x.startswith(ERRO))
    assert segunda["ultima"] == "INSTALAÇÃO PRONTA", segunda["saida"]
    assert any(x.startswith(AVISO + " a pasta auto-bridge estava pela metade") for x in segunda["linhas"])
    guardadas = list((p / "z_quarentena").iterdir())
    assert len(guardadas) == 1 and (guardadas[0] / "doctor.ps1").read_text() == "pela metade"
    arquivos = _git(p, git_global, "show", "--name-only", "--format=", "HEAD").split()
    assert not any(a.startswith("z_quarentena") for a in arquivos)
    assert any("pela metade" in a for a in _json(p)["avisos"])


def test_uv_sync_que_falha_e_retomado_na_segunda_rodada(tmp_path, git_global):
    p = _projeto(tmp_path)
    r = rodar(p, git_global, rodadas=2, antes="$script:Falhas['uv'] = 'erro'")
    primeira, segunda = r["rodadas"]
    assert primeira["ultima"] == "FALTA RESOLVER: 2", primeira["saida"]  # uv e registrar (depende dele)
    assert "registrar" not in primeira["chamadas"]
    assert segunda["chamadas"] == ["uv-sync", "registrar", "doctor"] and segunda["ultima"] == "INSTALAÇÃO PRONTA"
    s = _situacoes(_json(p))
    assert s["uv"] == "feito" and s["registrar"] == "feito" and s["iniciar"] == "já estava"


def test_peca_da_maquina_que_falha_deixa_a_copia_em_falta_com_a_acao(tmp_path, git_global):
    p = _projeto(tmp_path)
    r = rodar(p, git_global, ausentes={"venv"}, falhas_maquina={"venv"})
    assert r["ultima"].startswith("FALTA RESOLVER") and "iniciar" not in r["chamadas"], r["saida"]
    assert not (p / "auto-bridge").exists()  # sem a cópia, nada de instalacao.json
    linha = next(x for x in r["linhas"] if x.startswith(ERRO + " a cópia do método"))
    assert "tools-bridge\\.venv do modelo" in linha


# ── Valores, aspas, acento e espaço ──────────────────────────────────────────


@pytest.mark.parametrize(("campo", "valor", "trecho"), [
    ("servidor", "ponte-autobridge", "é o do modelo"),
    ("prefixo", "ponte_ab_", "é o do modelo"),
    ("prefixo", "1abc", "-Prefixo inválido"),
    ("servidor", "ponte x", "-Servidor inválido"),
    ("nome", "  ", "falta -Nome"),
    ("nome", 'Projeto "X"', "-Nome com aspas duplas"),
])  # fmt: skip
def test_valor_invalido_falta_e_nada_e_gravado(tmp_path, git_global, campo, valor, trecho):
    p = _projeto(tmp_path)
    r = rodar(p, git_global, valores=_valores(p, **{campo: valor}))
    assert r["ultima"] == "FALTA RESOLVER: 1" and r["chamadas"] == [], r["saida"]
    assert any(trecho in x for x in r["linhas"] if x.startswith(ERRO + " os valores")), r["saida"]
    assert list(p.iterdir()) == []


def test_caminho_partido_pela_barra_do_fim_explica_a_causa(tmp_path, git_global):
    partido = f'{tmp_path}\\minha pasta" -Nome Gestão'
    r = rodar(tmp_path / "x", git_global, valores=_valores(partido))
    linha = next(x for x in r["linhas"] if x.startswith(ERRO + " os valores"))
    assert "chegou partido" in linha and "barra" in linha and r["chamadas"] == []


def test_caminho_copiado_com_aspas_duplas_explica_a_causa(tmp_path, git_global):
    r = rodar(tmp_path / "x", git_global, valores=_valores(f'"{tmp_path}\\minha pasta"'))
    linha = next(x for x in r["linhas"] if x.startswith(ERRO + " os valores"))
    assert "Copiar como caminho" in linha and "aspas simples" in linha and r["chamadas"] == []


def test_caminho_com_barra_no_fim_sem_espaco_e_normalizado(tmp_path, git_global):
    p = _projeto(tmp_path)
    r = rodar(p, git_global, valores=_valores(str(p) + "\\"))
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"]
    assert _json(p)["pasta"] == str(p)


def test_nome_com_acento_e_espaco_caminho_com_espaco_e_aspas_simples_chegam_ao_iniciar_de_verdade(tmp_path, git_global):
    p = _projeto(tmp_path, "Projeto do João Ação")
    regra = "nunca apagar 'clientes'|dados\\ fora do git|-começa com hífen|pasta com espaço\\"
    r = rodar(p, git_global, iniciar_real=True,
              valores=_valores(p, nome="Gestão d'Água · Ação", regra=regra, testes="pytest -q 'tests\\ unitários\\'"))  # fmt: skip
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"] + r["stderr"]
    dados = yaml.safe_load((p / "auto-bridge" / "bridge.yaml").read_text(encoding="utf-8"))
    assert dados["projeto"]["nome"] == "Gestão d'Água · Ação" and dados["autonomia"] is True  # sem -Autonomia: ligada
    assert dados["tester"] is True  # sem -Tester: ligado
    assert dados["regras_do_dominio"] == ["nunca apagar 'clientes'", "dados\\ fora do git", "-começa com hífen", "pasta com espaço\\"]
    assert dados["execucao"]["comando_testes"] == "pytest -q 'tests\\ unitários\\'"
    assert isinstance(dados["execucao"]["porta_observa"], int) and dados["execucao"]["porta_observa"] >= 8702
    assert "auto-bridge/bridge-notes/instalacao.json" in (p / ".gitignore").read_text(encoding="utf-8")
    assert _json(p)["projeto"] == "Gestão d'Água · Ação"


# ── Pelo -File, como o bloco da etapa 5 (param antes das peças da máquina) ───


def _por_file(tmp_path: Path, linha_projeto: str, resto: str) -> str:
    """Um PowerShell que chama o install.ps1 por -File, como a última linha do bloco da etapa 5."""
    script = (f"$env:AUTO_BRIDGE_CONFIG_DESKTOP = {_ps(tmp_path / 'desk.json')}\n{linha_projeto}\n"
              f"powershell -NoProfile -ExecutionPolicy Bypass -File {_ps(INSTALL)} -Projeto $projeto {resto}\n"
              "'SAIDA=' + $LASTEXITCODE\n")  # fmt: skip
    caso = tmp_path / "porfile.ps1"
    caso.write_bytes(script.replace("\n", "\r\n").encode("utf-8-sig"))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(caso)],
                       capture_output=True, timeout=120, check=False)  # fmt: skip
    return r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")


def test_por_file_valores_com_acento_e_aspas_simples_chegam_inteiros(tmp_path):
    p = tmp_path / "com código e espaço"
    (p / "src").mkdir(parents=True)
    (p / "src" / "a.py").write_text("x", encoding="utf-8")
    saida = _por_file(tmp_path, f"$projeto = {_ps(p)}",
                      "-Nome 'Gestão d''Água' -Servidor 'ponte-ga' -Prefixo 'ponte_ga_' -Regra 'nunca ''apagar''|outra'")  # fmt: skip
    assert "os valores: feito · projeto Gestão d'Água · ponte ponte-ga · prefixo ponte_ga_ · 2 regra(s)" in saida, saida
    assert "projeto com código só instala com -ComCodigo, e falta combinar o roteiro B com o chat" in saida
    assert "FALTA RESOLVER: 1" in saida and "SAIDA=1" in saida
    assert not (p / "auto-bridge").exists()


def test_autonomia_desligada_chega_ao_iniciar_de_verdade_e_o_padrao_e_ligada(tmp_path, git_global):
    p = _projeto(tmp_path, "com autonomia")
    r = rodar(p, git_global, iniciar_real=True, valores=_valores(p) + " $false 'desligada' $true")
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"] + r["stderr"]
    assert yaml.safe_load((p / "auto-bridge" / "bridge.yaml").read_text(encoding="utf-8"))["autonomia"] is False
    assert "· autonomia desligada" in r["saida"]


def test_por_file_autonomia_invalida_recusa_com_o_valor_e_desligada_aparece_nos_valores(tmp_path):
    p = tmp_path / "vazia"
    p.mkdir()
    saida = _por_file(tmp_path, f"$projeto = {_ps(p)}", "-Nome 'X' -Servidor 'ponte-x' -Prefixo 'ponte_x_' -Regra 'r' -Autonomia 'talvez'")
    assert "-Autonomia aceita ligada ou desligada (veio: talvez)" in saida and "SAIDA=1" in saida, saida
    assert not (p / "auto-bridge").exists()
    q = tmp_path / "com código"
    (q / "src").mkdir(parents=True)
    (q / "src" / "a.py").write_text("x", encoding="utf-8")
    saida = _por_file(tmp_path, f"$projeto = {_ps(q)}", "-Nome 'X' -Servidor 'ponte-x' -Prefixo 'ponte_x_' -Regra 'r' -Autonomia 'Desligada'")
    assert "· 1 regra(s) · autonomia desligada · tester ligado" in saida, saida
    assert not (q / "auto-bridge").exists()


def test_por_file_tester_invalido_recusa_com_o_valor_e_desligado_aparece_nos_valores(tmp_path):
    p = tmp_path / "vazia"
    p.mkdir()
    saida = _por_file(tmp_path, f"$projeto = {_ps(p)}", "-Nome 'X' -Servidor 'ponte-x' -Prefixo 'ponte_x_' -Regra 'r' -Tester 'talvez'")
    assert "-Tester aceita ligado ou desligado (veio: talvez)" in saida and "SAIDA=1" in saida, saida
    assert not (p / "auto-bridge").exists()
    q = tmp_path / "com código"
    (q / "src").mkdir(parents=True)
    (q / "src" / "a.py").write_text("x", encoding="utf-8")
    saida = _por_file(tmp_path, f"$projeto = {_ps(q)}", "-Nome 'X' -Servidor 'ponte-x' -Prefixo 'ponte_x_' -Regra 'r' -Tester 'Desligado'")
    assert "· autonomia ligada · tester desligado" in saida, saida
    assert not (q / "auto-bridge").exists()


def test_tester_desligado_chega_ao_iniciar_de_verdade_e_o_padrao_e_ligado(tmp_path, git_global):
    p = _projeto(tmp_path, "com tester")
    r = rodar(p, git_global, iniciar_real=True, valores=_valores(p) + " $false 'ligada' $true 'desligado' $true")
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"] + r["stderr"]
    assert yaml.safe_load((p / "auto-bridge" / "bridge.yaml").read_text(encoding="utf-8"))["tester"] is False
    assert "· tester desligado" in r["saida"]


def test_por_file_revisor_invalido_recusa_com_o_valor_e_desligado_aparece_nos_valores(tmp_path):
    p = tmp_path / "vazia"
    p.mkdir()
    saida = _por_file(tmp_path, f"$projeto = {_ps(p)}", "-Nome 'X' -Servidor 'ponte-x' -Prefixo 'ponte_x_' -Regra 'r' -Revisor 'talvez'")
    assert "-Revisor aceita ligado ou desligado (veio: talvez)" in saida and "SAIDA=1" in saida, saida
    assert not (p / "auto-bridge").exists()
    q = tmp_path / "com código"
    (q / "src").mkdir(parents=True)
    (q / "src" / "a.py").write_text("x", encoding="utf-8")
    saida = _por_file(tmp_path, f"$projeto = {_ps(q)}", "-Nome 'X' -Servidor 'ponte-x' -Prefixo 'ponte_x_' -Regra 'r' -Revisor 'Desligado'")
    assert "· tester ligado · revisor desligado" in saida, saida
    assert not (q / "auto-bridge").exists()


def test_revisor_desligado_chega_ao_iniciar_de_verdade_e_o_padrao_e_ligado(tmp_path, git_global):
    p = _projeto(tmp_path, "com revisor")
    r = rodar(p, git_global, iniciar_real=True, valores=_valores(p) + " $false 'ligada' $true 'ligado' $true 'desligado' $true")
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"] + r["stderr"]
    dados = yaml.safe_load((p / "auto-bridge" / "bridge.yaml").read_text(encoding="utf-8"))
    assert dados["revisor"] is False and dados["tester"] is True
    assert "· revisor desligado" in r["saida"]


def test_por_file_fila_invalida_recusa_com_o_valor_e_desligada_aparece_nos_valores(tmp_path):
    p = tmp_path / "vazia"
    p.mkdir()
    saida = _por_file(tmp_path, f"$projeto = {_ps(p)}", "-Nome 'X' -Servidor 'ponte-x' -Prefixo 'ponte_x_' -Regra 'r' -Fila 'ligado'")
    assert "-Fila aceita ligada ou desligada (veio: ligado)" in saida and "SAIDA=1" in saida, saida
    assert not (p / "auto-bridge").exists()
    q = tmp_path / "com código"
    (q / "src").mkdir(parents=True)
    (q / "src" / "a.py").write_text("x", encoding="utf-8")
    saida = _por_file(tmp_path, f"$projeto = {_ps(q)}", "-Nome 'X' -Servidor 'ponte-x' -Prefixo 'ponte_x_' -Regra 'r' -Fila 'Desligada'")
    assert "· revisor ligado · fila desligada" in saida, saida
    assert not (q / "auto-bridge").exists()


def test_fila_desligada_chega_ao_iniciar_de_verdade_e_o_padrao_e_ligada(tmp_path, git_global):
    p = _projeto(tmp_path, "com fila")
    r = rodar(p, git_global, iniciar_real=True,
              valores=_valores(p) + " $false 'ligada' $true 'ligado' $true 'ligado' $true 'desligada' $true")  # fmt: skip
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"] + r["stderr"]
    dados = yaml.safe_load((p / "auto-bridge" / "bridge.yaml").read_text(encoding="utf-8"))
    assert dados["fila"] is False and dados["revisor"] is True
    assert "· fila desligada" in r["saida"]


def test_por_file_caminho_com_espaco_e_barra_no_fim_e_recusado_com_a_causa(tmp_path):
    p = tmp_path / "minha pasta"
    p.mkdir()
    saida = _por_file(tmp_path, f"$projeto = {_ps(str(p) + chr(92))}", "-Nome 'X' -Servidor 'ponte-x' -Prefixo 'ponte_x_' -Regra 'a'")
    assert "chegou partido" in saida and "FALTA RESOLVER: 1" in saida, saida
    assert list(p.iterdir()) == []


def test_por_file_opcao_do_projeto_sem_projeto_falta(tmp_path):
    script = f"powershell -NoProfile -ExecutionPolicy Bypass -File {_ps(INSTALL)} -Nome 'X'\n'SAIDA=' + $LASTEXITCODE\n"
    caso = tmp_path / "semprojeto.ps1"
    caso.write_bytes(script.replace("\n", "\r\n").encode("utf-8-sig"))
    saida = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(caso)],
                           capture_output=True, timeout=120, check=False).stdout.decode("utf-8", "replace")  # fmt: skip
    assert "falta -Projeto" in saida and "FALTA RESOLVER: 1" in saida and "SAIDA=1" in saida, saida


# ── Porta, git sem identidade, lote rodando e registro ───────────────────────


def test_porta_ocupada_falta_com_quem_ocupa(tmp_path, git_global):
    p = _projeto(tmp_path)
    r = rodar(p, git_global, antes="$script:Ocupada['8702'] = 'node (pid 4242)'")
    assert r["ultima"] == "FALTA RESOLVER: 1", r["saida"]
    passo = _json(p)["passos"][5]
    assert passo["situacao"] == "falta" and "8702 ocupada por node (pid 4242)" in passo["detalhe"]
    assert "execucao.porta_observa" in passo["acao"]


def test_porta_igual_a_de_outro_projeto_registrado_falta(tmp_path, git_global):
    p = _projeto(tmp_path)
    r = rodar(p, git_global, antes="$script:Outros = @([pscustomobject]@{ servidor = 'ponte-vizinha'; raiz = 'C:\\x'; porta_observa = 8702; rodando = $null })")
    assert "8702 é a do observa de ponte-vizinha" in _json(p)["passos"][5]["detalhe"], r["saida"]


def test_git_sem_identidade_deixa_o_commit_em_falta_e_a_segunda_rodada_conclui(tmp_path, git_global):
    p = _projeto(tmp_path)
    sem = tmp_path / "gitconfig-vazio"
    sem.write_text("", encoding="utf-8")
    entre = f"$env:GIT_CONFIG_GLOBAL = {_ps(git_global)}"
    r = rodar(p, sem, rodadas=2, entre=entre)
    primeira, segunda = r["rodadas"]
    assert primeira["ultima"] == "FALTA RESOLVER: 1", primeira["saida"]
    linha = next(x for x in primeira["linhas"] if x.startswith(ERRO + " o commit da instalação"))
    assert "user.name nem user.email" in linha
    acao = primeira["linhas"][primeira["linhas"].index(linha) + 1]
    assert 'git config --global user.name "<seu nome>"' in acao
    assert segunda["ultima"] == "INSTALAÇÃO PRONTA" and segunda["chamadas"] == ["registrar", "doctor"], segunda["saida"]
    assert _situacoes(_json(p))["commit"] == "feito"


def test_lote_rodando_noutra_ponte_vira_aviso_sem_impedir(tmp_path, git_global):
    p = _projeto(tmp_path)
    r = rodar(p, git_global, antes="$script:Outros = @([pscustomobject]@{ servidor = 'ponte-vizinha'; raiz = 'C:\\vizinha'; porta_observa = 8710; rodando = '20261224-1' })")
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"]
    assert any("Sprint rodando na ponte ponte-vizinha" in x for x in r["linhas"] if x.startswith(AVISO))
    assert any("ponte-vizinha" in a for a in _json(p)["avisos"])


def test_sem_claude_desktop_o_registro_falta_com_a_acao(tmp_path, git_global):
    p = _projeto(tmp_path)
    r = rodar(p, git_global, antes="$script:Falhas['registrar'] = 'sem desktop'")
    passo = _json(p)["passos"][7]
    assert passo["situacao"] == "falta" and "instale o Claude Desktop" in passo["acao"], r["saida"]


def test_doctor_com_erro_falta_com_a_linha_dele(tmp_path, git_global):
    p = _projeto(tmp_path)
    rodar(p, git_global, antes="$script:Doctor = 1")
    passo = _json(p)["passos"][8]
    assert passo["situacao"] == "falta" and passo["detalhe"] == "alguma coisa do doctor falso" and "doctor.ps1" in passo["acao"]


# ── Guardas do arquivo ───────────────────────────────────────────────────────


def _comandos_por_funcao() -> list[tuple[str, str]]:
    comando = (
        "$e=$null;$t=$null;$a=[System.Management.Automation.Language.Parser]::ParseFile("
        f"'{INSTALL}',[ref]$t,[ref]$e);"
        "$a.FindAll({param($n) $n -is [System.Management.Automation.Language.CommandAst]}, $true) | ForEach-Object {"
        " $f=$_.Parent; while ($f -and -not ($f -is [System.Management.Automation.Language.FunctionDefinitionAst])) { $f=$f.Parent };"
        " $nome = if ($f) { $f.Name } else { '<script>' };"
        " \"$($_.GetCommandName())|$nome\" }"
    )  # fmt: skip
    r = subprocess.run(["powershell", "-NoProfile", "-Command", comando], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120, check=False)  # fmt: skip
    return [tuple(x.split("|")) for x in r.stdout.splitlines() if "|" in x]


def test_so_as_funcoes_invoke_projeto_gravam_ou_rodam_programas_no_projeto():
    pares = _comandos_por_funcao()
    assert pares
    for cmd, funcao in pares:
        if cmd in ("Invoke-Nativo",):
            assert funcao.startswith("Invoke-Projeto"), (cmd, funcao)
        if cmd in ("Move-Item", "New-Item", "Remove-Item", "Set-Content", "Out-File", "Copy-Item"):
            assert funcao.startswith("Invoke-Projeto"), (cmd, funcao)
    texto = INSTALL.read_bytes().decode("utf-8-sig")
    assert "WriteAllText" in texto and texto.count("WriteAllText") == 1  # só o instalacao.json (Save-Instalacao)
    # os falsos deste arquivo cobrem todas as Invoke-Projeto* que rodam programas
    do_script = set(re.findall(r"(?m)^function (Invoke-Projeto[\w-]+)", texto))
    falsas = set(re.findall(r"(?m)^function (Invoke-Projeto[\w-]+)", FALSOS_DO_PROJETO))
    assert do_script - falsas == {"Invoke-ProjetoGitInit", "Invoke-ProjetoCommit", "Invoke-ProjetoQuarentena"}  # git real, na pasta temporária


def test_nunca_reinicia_nem_fecha_o_claude_desktop():
    texto = INSTALL.read_bytes().decode("utf-8-sig")
    for proibido in ("Stop-Process", "taskkill", "Restart-", "CloseMainWindow", "Start-Process claude", "Kill("):
        assert proibido not in texto, proibido


def test_install_ps1_continua_em_utf8_com_bom_e_crlf():
    dados = INSTALL.read_bytes()
    assert dados.startswith(b"\xef\xbb\xbf") and dados.count(b"\n") == dados.count(b"\r\n")


def test_o_texto_da_recusa_e_o_do_bilhete():
    assert "projeto com código só instala com -ComCodigo, e falta combinar o roteiro B com o chat" in INSTALL.read_bytes().decode("utf-8-sig")
    assert sys.platform == "win32"


# ── Prompt, roteiros e guia contra o código ──────────────────────────────────

INSTALACAO = RAIZ / "docs" / "instalacao"
QUATRO = ("prompt-de-instalacao.md", "a-projeto-novo.md", "b-projeto-em-execucao.md", "guia-ilustrado.html")


def _bloco_do_prompt() -> str:
    texto = (INSTALACAO / "prompt-de-instalacao.md").read_text(encoding="utf-8")
    m = re.search(r"(?ms)^```text\n(.*?)\n```", texto)
    assert m, "prompt sem a caixa ```text"
    return m.group(1)


def _comando_da_etapa_5(valores: dict[str, str] | None = None) -> str:
    """As linhas do bloco da etapa 5 (de $projeto até #pronto), com os <sinais> trocados."""
    bloco = _bloco_do_prompt()
    m = re.search(r"(?ms)^(\$projeto = .*?^#pronto)$", bloco)
    assert m, "etapa 5 sem o bloco de $projeto a #pronto"
    comando = m.group(1)
    for sinal, valor in (valores or {}).items():
        comando = comando.replace(sinal, valor.replace("'", "''"))
    return comando


def test_a_caixa_do_prompt_tem_as_oito_etapas_na_ordem():
    bloco = _bloco_do_prompt()
    posicoes = [bloco.find(f"ETAPA {k} · ") for k in range(1, 9)]
    assert all(p >= 0 for p in posicoes) and posicoes == sorted(posicoes), posicoes
    assert "ETAPA 9" not in bloco and "Instalação · etapa N de 8" in bloco


def test_o_comando_da_etapa_5_e_powershell_valido_e_so_usa_opcoes_do_install(tmp_path):
    comando = _comando_da_etapa_5({"<pasta do projeto>": "C:\\projetos\\Gestão d'Água", "<endereço do auto-bridge no GitHub>": "https://example.invalid/x.git",
                                   "<nome>": "Gestão", "<ponte>": "ponte-ga", "<prefixo>": "ponte_ga_", "<regra 1>": "a", "<regra 2>": "b"})  # fmt: skip
    assert "<" not in comando.replace("-lt", ""), comando
    arq = tmp_path / "etapa5.ps1"
    arq.write_bytes(comando.replace("\n", "\r\n").encode("utf-8-sig"))
    script = (
        "$e=$null;$t=$null;$a=[System.Management.Automation.Language.Parser]::ParseFile("
        f"'{arq}',[ref]$t,[ref]$e);'ERROS=' + $e.Count;"
        "$i=$null;$ti=$null;$ai=[System.Management.Automation.Language.Parser]::ParseFile("
        f"'{INSTALL}',[ref]$ti,[ref]$i);'PARAMS=' + (($ai.ParamBlock.Parameters | % {{ $_.Name.VariablePath.UserPath }}) -join ',');"
        "$a.FindAll({param($n) $n -is [System.Management.Automation.Language.CommandParameterAst]}, $true) | % { 'OPCAO=' + $_.ParameterName }"
    )  # fmt: skip
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120, check=False)  # fmt: skip
    linhas = r.stdout.splitlines()
    assert "ERROS=0" in linhas, r.stdout + r.stderr
    params = set(next(x for x in linhas if x.startswith("PARAMS=")).split("=", 1)[1].split(","))
    # as opções depois do -File do install.ps1 são as dele; antes, as do powershell.exe e do Get-Command
    ultima = [x for x in comando.splitlines() if "install.ps1" in x and "-File" in x][0]
    depois = ultima.split('install.ps1"', 1)[1]
    opcoes = set(re.findall(r"\s-([A-Za-z]+)\b", depois))
    assert opcoes == {"Projeto", "Nome", "Servidor", "Prefixo", "Regra"}, opcoes
    assert opcoes <= params and "Testes" in params and "ComCodigo" in params
    assert "-Testes '<comando de testes>'" in _bloco_do_prompt()
    assert "INSTALAÇÃO PRONTA" in _bloco_do_prompt() and "FALTA RESOLVER" in _bloco_do_prompt()
    texto = INSTALL.read_bytes().decode("utf-8-sig")
    assert "'INSTALAÇÃO PRONTA'" in texto and '"FALTA RESOLVER: $faltas"' in texto


def test_o_prompt_avisa_da_autonomia_na_etapa_3_e_passa_a_escolha_na_etapa_5():
    """Etapa 3: nasce ligada, o que permite, o que nunca permite, como desligar e a pergunta; etapa 5: a
    opção -Autonomia 'desligada', que o install.ps1 aceita."""
    bloco = _bloco_do_prompt()
    etapa3 = bloco.split("ETAPA 3 · ", 1)[1].split("ETAPA 4 · ", 1)[0]
    for t in ("a autonomia do chat nasce ligada", 'a sua revisão vale como o meu "Entregue"', "você manda a próxima Sprint dessa fila",
              "Ela nunca permite: publicar no GitHub público, reiniciar programas, aprovar pedido de permissão",
              "Desligada, você só confere e conta", "autonomia: true por autonomia: false", "Pergunte se ela fica ligada."):  # fmt: skip
        assert t in etapa3, t
    etapa5 = bloco.split("ETAPA 5 · ", 1)[1].split("ETAPA 6 · ", 1)[0]
    assert "termina com -Autonomia 'desligada'; ligada, não use a opção." in etapa5
    texto = INSTALL.read_bytes().decode("utf-8-sig")
    assert "[string]$Autonomia, [string]$Tester, [string]$Revisor,\n      [string]$Fila)" in texto.replace("\r\n", "\n")
    assert "--autonomia=$($V.Autonomia)" in texto


def test_o_prompt_avisa_do_revisor_na_etapa_3_e_passa_a_escolha_na_etapa_5():
    """Etapa 3: nasce ligado, só lê, o parecer é apoio, o custo à parte, como desligar e a pergunta; etapa 5: a opção
    -Revisor 'desligado', que o install.ps1 aceita."""
    bloco = _bloco_do_prompt()
    etapa3 = bloco.split("ETAPA 3 · ", 1)[1].split("ETAPA 4 · ", 1)[0]
    for t in ("o revisor nasce ligado", "sem poder gravar nada", "O parecer é apoio", "a revisão do chat continua sendo a que vale",
              "à parte do custo da Sprint", "revisor: true por revisor: false"):  # fmt: skip
        assert t in etapa3, t
    assert etapa3.count("Pergunte se ele fica ligado.") == 2
    etapa5 = bloco.split("ETAPA 5 · ", 1)[1].split("ETAPA 6 · ", 1)[0]
    assert "termina também com -Revisor 'desligado'; ligado, não use a opção." in etapa5
    texto = INSTALL.read_bytes().decode("utf-8-sig")
    assert '"--revisor=$($V.Revisor)"' in texto


def test_o_prompt_avisa_da_fila_na_etapa_3_e_passa_a_escolha_na_etapa_5():
    """Etapa 3: nasce ligada, até 3 lotes, para ao primeiro sinal ruim e no Parar, nada vai à linha principal, o chat
    revisa todos no fim, como desligar e a pergunta; etapa 5: a opção -Fila 'desligada', que o install.ps1 aceita."""
    bloco = _bloco_do_prompt()
    etapa3 = bloco.split("ETAPA 3 · ", 1)[1].split("ETAPA 4 · ", 1)[0]
    for t in ("a fila de bilhetes nasce ligada", "até 3 Sprints", "sem nenhuma ressalva", "se eu clicar em Parar",
              "Nada vai para a linha principal", "você revisa todas as Sprints dela", "fila: true por fila: false",
              "Pergunte se ela fica ligada."):  # fmt: skip
        assert t in etapa3, t
    etapa5 = bloco.split("ETAPA 5 · ", 1)[1].split("ETAPA 6 · ", 1)[0]
    assert "termina também com -Fila 'desligada'; ligada, não use a opção." in etapa5
    texto = INSTALL.read_bytes().decode("utf-8-sig")
    assert '"--fila=$($V.Fila)"' in texto


def test_o_prompt_avisa_do_tester_na_etapa_3_e_passa_a_escolha_na_etapa_5():
    """Etapa 3: nasce ligado, que é um programa, a regra de fechar, as perguntas (comando, partes, preparo), como
    desligar e a pergunta; etapa 5: a opção -Tester 'desligado', que o install.ps1 aceita."""
    bloco = _bloco_do_prompt()
    etapa3 = bloco.split("ETAPA 3 · ", 1)[1].split("ETAPA 4 · ", 1)[0]
    for t in ("o tester nasce ligado", "um programa, que não usa o modelo", "a Sprint só fecha com o último commit passando",
              "Pergunte o comando de testes", "se a suíte se divide em partes", "preparo", "tester: true por tester: false",
              "Pergunte se ele fica ligado."):  # fmt: skip
        assert t in etapa3, t
    etapa5 = bloco.split("ETAPA 5 · ", 1)[1].split("ETAPA 6 · ", 1)[0]
    assert "termina também com -Tester 'desligado'; ligado, não use a opção." in etapa5
    texto = INSTALL.read_bytes().decode("utf-8-sig")
    assert '"--tester=$($V.Tester)"' in texto


@pytest.fixture(scope="module")
def copia_instalada(tmp_path_factory) -> Path:
    """Uma cópia de verdade, feita pelo iniciar.py (sem o Backlog.md e sem o Claude Desktop)."""
    sys.path.insert(0, str(RAIZ / "tools-bridge" / "iniciar"))
    import iniciar

    destino = tmp_path_factory.mktemp("instalada") / "projeto"
    destino.mkdir()
    antes = iniciar.achar_backlog
    iniciar.achar_backlog = lambda: None
    try:
        r = iniciar.iniciar(destino, "Projeto", "ponte-copia", "ponte_cp_", config_desktop=None)
    finally:
        iniciar.achar_backlog = antes
    return r["alvo"]


def test_os_quatro_arquivos_vao_na_copia_do_projeto(copia_instalada):
    for nome in QUATRO:
        copiado = copia_instalada / "docs" / "instalacao" / nome
        assert copiado.is_file(), nome
        assert copiado.read_bytes() == (INSTALACAO / nome).read_bytes(), nome


def test_os_caminhos_citados_existem_numa_copia_instalada(copia_instalada):
    citados = set()
    for nome in QUATRO:
        texto = (INSTALACAO / nome).read_text(encoding="utf-8")
        citados |= {c.rstrip(".") for c in re.findall(r"auto-bridge\\([A-Za-z0-9_\\.-]+)", texto)}
    assert {"bridge-notes\\soul.md", "bridge-notes\\instalacao.json", "docs\\instalacao\\a-projeto-novo.md"} <= citados
    for rel in sorted(citados):
        if rel == "bridge-notes\\instalacao.json":  # gravado pelo install.ps1 -Projeto, não pelo iniciar.py
            assert "'instalacao.json'" in INSTALL.read_bytes().decode("utf-8-sig")
            continue
        assert (copia_instalada / rel).exists(), rel
    # o roteiro B pela etapa 8 e o start.ps1 dos dois roteiros
    assert (copia_instalada / "docs" / "instalacao" / "b-projeto-em-execucao.md").is_file()
    assert (copia_instalada / "start.ps1").is_file()


def test_a_caixa_copiar_do_guia_e_igual_ao_bloco_do_prompt():
    import html as html_mod

    pagina = (INSTALACAO / "guia-ilustrado.html").read_text(encoding="utf-8")
    m = re.search(r'(?s)<pre id="tx"[^>]*>(.*?)</pre>', pagina)
    assert m, "guia sem a caixa <pre id=\"tx\">"
    assert html_mod.unescape(m.group(1)) == _bloco_do_prompt()


def test_o_guia_diz_que_o_chat_volta_sozinho_e_o_que_fazer_se_nao_voltar():
    """Depois do primeiro bilhete: a volta do chat, que ela só confere e conta, e o "terminou" do prompt."""
    pagina = (INSTALACAO / "guia-ilustrado.html").read_text(encoding="utf-8")
    secao = pagina.split('<h2 id="volta">', 1)[1].split("<h2 ", 1)[0]
    assert 'href="#volta"' in pagina.split("</nav>", 1)[0]
    for trecho in ("volta sozinho", "só confere e conta", "não entrega outro bilhete", "não publica", 'escreva "terminou"'):
        assert trecho in secao, trecho
    assert '"terminou"' in _bloco_do_prompt()
    # desfazer num lugar só da página: o "Quero desistir" de "Se algo der errado"
    assert pagina.count("uninstall") == 0 and pagina.count("Quero desistir") == 1


ENDERECO_PUBLICO = "https://github.com/ricardoshuree/auto-bridge-ai.git"
PREFIXO_GITHUB = "'https://github.com/'"  # só no script do fim: monta, na página pública, o link do texto no GitHub


def test_todo_link_do_guia_abre_um_arquivo_que_existe_e_nada_vem_da_internet(copia_instalada):
    pagina = (INSTALACAO / "guia-ilustrado.html").read_text(encoding="utf-8")
    # O endereço público do modelo aparece só como texto do comando da etapa 5 (de onde o install baixa),
    # nunca como link nem como algo que a página carrega.
    assert not re.search(r"(?:href|src)=[\"']?https?:", pagina, re.IGNORECASE)
    script = re.search(r"(?s)<script>(.*?)</script>", pagina).group(1)
    assert pagina.count(PREFIXO_GITHUB) == script.count(PREFIXO_GITHUB) == 1
    sem_origem = pagina.replace(ENDERECO_PUBLICO, "").replace(PREFIXO_GITHUB, "")
    assert not re.search(r"https?://|//[a-z0-9.-]+\.[a-z]{2,}/", sem_origem, re.IGNORECASE), "endereço da internet no guia"
    assert not re.search(r"(?i)@import|<link\b|<script\b[^>]*\bsrc=|<img\b|<iframe\b", pagina)
    ids = set(re.findall(r'\bid="([^"]+)"', pagina))
    links = re.findall(r'\bhref="([^"]+)"', pagina)
    assert len(links) >= 15
    for href in links:
        if href.startswith("#"):
            assert href[1:] in ids, href
            continue
        for base in (INSTALACAO, copia_instalada / "docs" / "instalacao"):
            assert (base / href).resolve().is_file(), (href, base)


JS_DO_GUIA = r"""
const src = require('fs').readFileSync(0, 'utf8');
function el() { return { textContent: '', innerHTML: '', kids: [], replaceChildren(...c) { this.kids = c } } }
const els = { cp: el(), tx: el(), msg: el(), rt: el(), rd: el(), rp: el() };
const vals = { cod: 'n', con: 's', maq: 'n' };
els.dec = { elements: { cod: { get value() { return vals.cod } }, con: { get value() { return vals.con } },
                        maq: { get value() { return vals.maq } } } };
global.document = { getElementById: i => els[i], createElement: () => ({ textContent: '' }), createRange: () => ({ selectNodeContents() {} }),
                    querySelectorAll: () => [] };
global.location = { hostname: '', pathname: '/C:/guia/docs/instalacao/guia-ilustrado.html', href: 'file:///C:/guia/docs/instalacao/guia-ilustrado.html' };
global.getSelection = () => ({ removeAllRanges() {}, addRange() {} });
(0, eval)(src);
const saida = [];
for (const cod of ['n', 's']) for (const con of ['n', 's']) for (const maq of ['n', 's']) {
  Object.assign(vals, { cod, con, maq }); els.dec.onchange();
  saida.push({ cod, con, maq, rt: els.rt.innerHTML, rd: els.rd.textContent, rp: els.rp.kids.map(k => k.textContent) });
}
console.log(JSON.stringify(saida));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="sem Node nesta máquina")
def test_as_tres_perguntas_do_guia_levam_ao_roteiro_certo_nas_quatro_combinacoes():
    pagina = (INSTALACAO / "guia-ilustrado.html").read_text(encoding="utf-8")
    script = re.search(r"(?s)<script>(.*?)</script>", pagina).group(1)
    r = subprocess.run(["node", "-e", JS_DO_GUIA], input=script, capture_output=True, text=True, encoding="utf-8",
                       timeout=60, check=False)  # fmt: skip
    assert r.returncode == 0, r.stderr
    casos = json.loads(r.stdout)
    assert len(casos) == 8
    textos = set()
    for c in casos:
        if c["cod"] == "s":
            assert 'href="#roteiro-b"' in c["rt"] and "Roteiro B" in c["rt"], c
            assert any("Guarde no git" in x for x in c["rp"]), c
        else:
            assert 'href="#roteiro-a"' in c["rt"] and "Roteiro A" in c["rt"], c
        assert any(("mesmo Project" in x) == (c["con"] == "s") for x in c["rp"][:1]), c
        assert any(("Nada a instalar" in x) == (c["maq"] == "s") for x in c["rp"][-1:]), c
        textos.add((c["cod"], c["con"], c["rd"]))
    assert len({t[2] for t in textos}) == 4  # um texto para cada combinação de código e conversas


JS_DOS_LINKS = r"""
const entrada = JSON.parse(require('fs').readFileSync(0, 'utf8'));
function el() { return { textContent: '', innerHTML: '', replaceChildren() {} } }
const els = { cp: el(), tx: el(), msg: el(), rt: el(), rd: el(), rp: el() };
els.dec = { elements: { cod: { value: 'n' }, con: { value: 's' }, maq: { value: 'n' } } };
const links = entrada.hrefs.map(h => ({ h, href: h, getAttribute(n) { return n === 'href' ? this.h : null } }));
global.document = { getElementById: i => els[i], createElement: () => ({ textContent: '' }),
                    createRange: () => ({ selectNodeContents() {} }), querySelectorAll: () => links };
global.getSelection = () => ({ removeAllRanges() {}, addRange() {} });
const u = new URL(entrada.endereco);
global.location = { hostname: u.hostname, pathname: u.pathname, href: u.href };
(0, eval)(entrada.script);
console.log(JSON.stringify(links.map(l => [l.h, l.href])));
"""

PAGINA_PUBLICA = "https://ricardoshuree.github.io/auto-bridge-ai/docs/instalacao/guia-ilustrado.html"


def _links_no_endereco(endereco: str) -> dict[str, str]:
    """{href escrito no HTML: href depois do script} com a página aberta em `endereco` (Node)."""
    pagina = (INSTALACAO / "guia-ilustrado.html").read_text(encoding="utf-8")
    script = re.search(r"(?s)<script>(.*?)</script>", pagina).group(1)
    hrefs = re.findall(r'\bhref="([^"]+)"', pagina)
    entrada = json.dumps({"script": script, "hrefs": hrefs, "endereco": endereco})
    r = subprocess.run(["node", "-e", JS_DOS_LINKS], input=entrada, capture_output=True, text=True, encoding="utf-8",
                       timeout=60, check=False)  # fmt: skip
    assert r.returncode == 0, r.stderr
    return dict(json.loads(r.stdout))


@pytest.mark.skipif(shutil.which("node") is None, reason="sem Node nesta máquina")
def test_na_pagina_publica_os_links_dos_textos_md_abrem_no_github():
    """Falhava antes: na página pública, os 8 textos .md do guia abriam como texto cru do Pages."""
    links = _links_no_endereco(PAGINA_PUBLICA)
    md = {h: novo for h, novo in links.items() if h.endswith(".md")}
    assert len(md) == 8
    base = "https://github.com/ricardoshuree/auto-bridge-ai/blob/HEAD/"
    for h, novo in md.items():
        caminho = h[3:] if h.startswith("../") else "instalacao/" + h
        assert novo == base + "docs/" + caminho, (h, novo)
    assert md["../05-problemas-comuns.md"] == base + "docs/05-problemas-comuns.md"
    assert md["prompt-de-instalacao.md"] == base + "docs/instalacao/prompt-de-instalacao.md"
    # as âncoras da própria página não mudam
    assert all(novo == h for h, novo in links.items() if h.startswith("#"))


@pytest.mark.skipif(shutil.which("node") is None, reason="sem Node nesta máquina")
@pytest.mark.parametrize("endereco", [
    "file:///C:/project-claude/auto-bridge-ai/docs/instalacao/guia-ilustrado.html",
    "http://localhost:8000/docs/instalacao/guia-ilustrado.html",
    "http://127.0.0.1:8701/docs/instalacao/guia-ilustrado.html",
    "https://exemplo.com/auto-bridge-ai/docs/instalacao/guia-ilustrado.html",
    "https://github.io.exemplo.com/auto-bridge-ai/docs/instalacao/guia-ilustrado.html",
])  # fmt: skip
def test_do_disco_ou_de_outro_endereco_nenhum_link_muda(endereco):
    assert all(novo == h for h, novo in _links_no_endereco(endereco).items())


@pytest.mark.skipif(shutil.which("node") is None, reason="sem Node nesta máquina")
def test_github_io_de_outro_dono_aponta_para_o_repositorio_dele():
    links = _links_no_endereco("https://outra-pessoa.github.io/copia-do-metodo/docs/instalacao/guia-ilustrado.html")
    assert links["a-projeto-novo.md"] == "https://github.com/outra-pessoa/copia-do-metodo/blob/HEAD/docs/instalacao/a-projeto-novo.md"
    assert links["../03-dia-a-dia.md"] == "https://github.com/outra-pessoa/copia-do-metodo/blob/HEAD/docs/03-dia-a-dia.md"
    assert not any("ricardoshuree" in novo for novo in links.values())


def test_o_prompt_tem_as_opcoes_do_caso_com_codigo_e_o_guia_nao_tem_mais_o_aviso_da_recusa(tmp_path):
    """A caixa da etapa 5 com -ComCodigo e -Testes (do install.ps1) é PowerShell válido."""
    bloco = _bloco_do_prompt()
    assert "-ComCodigo -Testes '<comando de testes>'" in bloco
    assert "Sem código, não use nenhum dos dois." in bloco and "tire o -Testes" in bloco
    pagina = (INSTALACAO / "guia-ilustrado.html").read_text(encoding="utf-8")
    assert "aviso-b" not in pagina and "recusa pasta com código" not in pagina
    assert "-ComCodigo" in pagina
    comando = _comando_da_etapa_5({"<pasta do projeto>": "C:\\projetos\\x", "<endereço do auto-bridge no GitHub>": "https://example.invalid/x.git",
                                   "<nome>": "X", "<ponte>": "ponte-x", "<prefixo>": "ponte_x_", "<regra 1>": "a", "<regra 2>": "b"})  # fmt: skip
    linhas = comando.splitlines()
    k = next(i for i, x in enumerate(linhas) if x.startswith("powershell") and "install.ps1" in x)
    linhas[k] += " -ComCodigo -Testes 'npm test'"
    arq = tmp_path / "etapa5-codigo.ps1"
    arq.write_bytes("\r\n".join(linhas).encode("utf-8-sig"))
    script = (
        "$e=$null;$t=$null;$a=[System.Management.Automation.Language.Parser]::ParseFile("
        f"'{arq}',[ref]$t,[ref]$e);'ERROS=' + $e.Count;"
        "$i=$null;$ti=$null;$ai=[System.Management.Automation.Language.Parser]::ParseFile("
        f"'{INSTALL}',[ref]$ti,[ref]$i);'PARAMS=' + (($ai.ParamBlock.Parameters | % {{ $_.Name.VariablePath.UserPath }}) -join ',')"
    )  # fmt: skip
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120, check=False)  # fmt: skip
    assert "ERROS=0" in r.stdout.splitlines(), r.stdout + r.stderr
    params = set(next(x for x in r.stdout.splitlines() if x.startswith("PARAMS=")).split("=", 1)[1].split(","))
    depois = linhas[k].split('install.ps1"', 1)[1]
    assert set(re.findall(r"\s-([A-Za-z]+)\b", depois)) == {"Projeto", "Nome", "Servidor", "Prefixo", "Regra", "ComCodigo", "Testes"} <= params


def test_roteiro_b_so_cita_nomes_e_caminhos_que_existem():
    texto = (INSTALACAO / "b-projeto-em-execucao.md").read_text(encoding="utf-8")
    for rel in ("knowledge-bridge\\modelos\\bilhete.md", "bridge.yaml", "start.ps1"):
        assert rel in texto and (RAIZ / rel).is_file(), rel
    assert "docs\\raio-x-do-projeto.md" in texto and "prompt-de-instalacao.md" in texto


def test_outros_projetos_de_verdade_vem_um_por_item(tmp_path):
    """Get-OutrosProjetos real (registrar.py --outros do modelo), com a configuração de mentira."""
    servidores = {}
    for nome, porta in (("ponte-a", 8702), ("ponte-b", 8703)):
        ab = tmp_path / nome / "auto-bridge"
        (ab / "tools-bridge" / "ponte").mkdir(parents=True)
        (ab / "tools-bridge" / "ponte" / "servidor.py").write_text("#", encoding="utf-8")
        (ab / "bridge.yaml").write_text(f"execucao:\n  porta_observa: {porta}\n", encoding="utf-8")
        servidores[nome] = {"args": [str(ab / "tools-bridge" / "ponte" / "servidor.py")]}
    desk = tmp_path / "desk.json"
    desk.write_text(json.dumps({"mcpServers": servidores}), encoding="utf-8")
    script = (f"$env:AUTO_BRIDGE_CONFIG_DESKTOP = {_ps(desk)}\n. {_ps(INSTALL)}\n"
              f"$o = @(Get-OutrosProjetos {_ps(tmp_path / 'eu' / 'auto-bridge')})\n"
              "'N=' + $o.Count\n$o | ForEach-Object { 'S=' + $_.servidor + ':' + $_.porta_observa }\n")
    caso = tmp_path / "outros.ps1"
    caso.write_bytes(script.replace("\n", "\r\n").encode("utf-8-sig"))
    saida = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(caso)],
                           capture_output=True, timeout=120, check=False).stdout.decode("utf-8", "replace")  # fmt: skip
    assert "N=2" in saida and "S=ponte-a:8702" in saida and "S=ponte-b:8703" in saida, saida


# ── A apresentação: os dois README, os links e os desenhos ───────────────────

LEIAME = {"pt": RAIZ / "README.md", "en": RAIZ / "README.en.md"}
_PUBLICAR = RAIZ / "tools-bridge" / "publicar" / "publicar.py"


def _secoes(texto: str) -> list[str]:
    return [x for x in texto.splitlines() if re.match(r"#{1,6} ", x)]


def _vai_para_a_vitrine(rel: str) -> bool:
    """Na oficina, pela lista do publicar.py; na vitrine (sem o publicar.py), existir já diz que foi."""
    alvo = RAIZ / rel
    if not _PUBLICAR.exists():
        return alvo.exists()
    import importlib.util
    spec = importlib.util.spec_from_file_location("publicar", _PUBLICAR)
    mod = sys.modules.setdefault("publicar", importlib.util.module_from_spec(spec))
    spec.loader.exec_module(mod)
    saem, _ = mod.separar(RAIZ)
    return rel in saem if alvo.is_file() else any(x.startswith(rel.rstrip("/") + "/") for x in saem)


def test_os_dois_readme_tem_as_mesmas_secoes_na_mesma_ordem_e_o_link_um_para_o_outro():
    pt, en = (LEIAME[k].read_text(encoding="utf-8") for k in ("pt", "en"))
    spt, sen = _secoes(pt), _secoes(en)
    assert len(spt) == len(sen) >= 8, (spt, sen)
    assert [x.split(" ", 1)[0] for x in spt] == [x.split(" ", 1)[0] for x in sen]  # mesmos níveis, na mesma ordem
    assert spt[0] == "# auto-bridge · para desenvolvimento de software, não para automação"
    assert sen[0] == "# auto-bridge · for software development, not for automation"
    assert "[English](README.en.md)" in pt.splitlines()[2] and "[Português](README.md)" in en.splitlines()[2]
    for texto in (pt, en):  # as mesmas tabelas e os mesmos desenhos, na mesma ordem
        assert texto.count("![") == 4  # os três desenhos e a tela de exemplo da aba Terminal
    assert re.findall(r"!\[[^\]]*\]\(docs/imagens/(\w+)\.svg\)", pt) == re.findall(r"!\[[^\]]*\]\(docs/imagens/(\w+)\.en\.svg\)", en)



TELA_SVG = "docs/telas/terminal.svg"
TELA_HTML = "docs/telas/terminal.html"
TELA_ENDERECO = "https://ricardoshuree.github.io/auto-bridge-ai/docs/telas/terminal.html"
_RX_TELA = re.compile(r"\[!\[([^\]]+)\]\(([^)\s]+)\)\]\(([^)\s]+)\)")


@pytest.mark.parametrize(("idioma", "fim_da_tabela", "seguinte"),
                         [("pt", "| Upgrade |", "## Os princípios"), ("en", "| Upgrade |", "## Principles")])  # fmt: skip  (a última linha da tabela)
def test_a_tela_da_aba_terminal_logo_depois_da_tabela_das_abas_com_o_clique_no_exemplo(idioma, fim_da_tabela, seguinte):
    """A mesma imagem (sem ".en") e o mesmo endereço nos dois; o texto alternativo diz o que ela mostra; a frase de baixo."""
    texto = LEIAME[idioma].read_text(encoding="utf-8")
    linhas = texto.splitlines()
    fim = max(i for i, x in enumerate(linhas) if x.startswith(fim_da_tabela))
    resto = [x for x in linhas[fim + 1:linhas.index(seguinte)] if x.strip()]
    assert len(resto) == 2, resto  # a imagem com o clique e a frase, nada mais entre a tabela e a seção seguinte
    achado = _RX_TELA.fullmatch(resto[0])
    assert achado, resto[0]
    alt, imagem, endereco = achado.groups()
    assert (imagem, endereco) == (TELA_SVG, TELA_ENDERECO)
    assert len(_RX_TELA.findall(texto)) == 1 and texto.count("docs/telas/") == 2
    frase = resto[1]
    if idioma == "pt":
        assert "Terminal" in alt and "bondinho" in alt and "ponte" in alt, alt
        assert "exemplo" in frase and "clique" in frase and "rolar" in frase, frase
    else:
        assert "Terminal" in alt and "tram" in alt and "bridge" in alt, alt
        assert "example" in frase and "click" in frase and "scroll" in frase and "Portuguese" in frase, frase
        assert "cable car" not in texto.lower()  # o bondinho, em inglês, é "tram": no texto alternativo e nas Novidades
        novidade = texto.split("\n### 0.6.1", 1)[1].split("\n### ", 1)[0]
        assert any("Terminal tab" in x and "moving tram" in x for x in novidade.splitlines()), novidade


def test_a_tela_de_exemplo_existe_e_vai_para_a_vitrine():
    for rel in (TELA_SVG, TELA_HTML):
        assert (RAIZ / rel).is_file(), rel
        assert _vai_para_a_vitrine(rel), rel


def test_a_imagem_da_tela_e_um_svg_valido_sem_script_e_sem_endereco_de_fora():
    """O GitHub mostra o SVG como imagem: XML válido, nenhum script nem evento, e nenhum endereço além dos do formato."""
    import xml.etree.ElementTree as ET

    bruto = (RAIZ / TELA_SVG).read_text(encoding="utf-8")
    raiz = ET.fromstring(bruto)
    assert raiz.tag == "{http://www.w3.org/2000/svg}svg"
    nomes = {el.tag.rsplit("}", 1)[-1].lower() for el in raiz.iter()}
    assert not nomes & {"script", "foreignobject", "iframe", "image", "a"}, nomes
    for el in raiz.iter():
        for chave, valor in el.attrib.items():
            local = chave.rsplit("}", 1)[-1].lower()
            assert not local.startswith("on"), (el.tag, chave)
            if local == "href":
                assert valor.startswith("#"), (el.tag, chave, valor)  # só referência dentro do próprio arquivo
    assert "javascript:" not in bruto.lower() and "@import" not in bruto
    formato = set(re.findall(r'\sxmlns(?::\w+)?="([^"]+)"', bruto))  # os endereços que são nomes do formato
    assert formato <= {"http://www.w3.org/2000/svg", "http://www.w3.org/1999/xlink", "http://c2pa.org/manifest"}, formato
    enderecos = set(re.findall(r"(?i)(?:https?:)?//[\w.-]+\.[a-z]{2,}[^\s\"'<>)]*", bruto))
    assert enderecos <= formato, enderecos - formato
    assert all("url(#" in u for u in re.findall(r"url\([^)]*\)", bruto))


@pytest.mark.parametrize(("idioma", "titulo"), [("pt", "## Novidades"), ("en", "## What's new")])
def test_as_novidades_comecam_pela_versao_do_bridge_yaml_e_vao_da_mais_nova_para_a_mais_antiga(idioma, titulo):
    texto = LEIAME[idioma].read_text(encoding="utf-8")
    secao = texto.split("\n" + titulo, 1)[1].split("\n## ", 1)[0]
    versoes = re.findall(r"(?m)^### (\d+)\.(\d+)\.(\d+)\s*$", secao)
    assert [".".join(v) for v in versoes] == ["0.9.0", "0.8.0", "0.7.0", "0.6.1", "0.6.0", "0.5.1", "0.5.0", "0.4.0", "0.3.0", "0.2.0"]
    atual = re.search(r"(?m)^versao_metodo:\s*(\S+)", (RAIZ / "bridge.yaml").read_text(encoding="utf-8")).group(1)
    assert ".".join(versoes[0]) == atual
    assert versoes == sorted(versoes, key=lambda v: tuple(map(int, v)), reverse=True)


def test_a_linha_do_tools_bridge_cita_o_tester_e_o_revisor_e_o_ingles_diz_your_yes():
    pt, en = (LEIAME[k].read_text(encoding="utf-8") for k in ("pt", "en"))
    linha_pt = next(x for x in pt.splitlines() if x.startswith("| [tools-bridge]"))
    linha_en = next(x for x in en.splitlines() if x.startswith("| [tools-bridge]"))
    assert "o tester" in linha_pt and "o revisor" in linha_pt, linha_pt
    assert "the tester" in linha_en and "the reviewer" in linha_en, linha_en
    assert "can count as your yes at delivery" in en and "the chat's review counts as your yes)" in en
    assert "count as it" not in en and "counts as it" not in en


def test_o_roteiro_a_pergunta_se_o_repositorio_e_publico_e_o_ingles_diz_reach_observa():
    roteiro = " ".join((RAIZ / "docs" / "instalacao" / "a-projeto-novo.md").read_text(encoding="utf-8").split())
    passo5 = roteiro.split("## Passo 5", 1)[1].split("## Passo 6", 1)[0]
    assert ("Se o bilhete envia o projeto a um repositório remoto, e ninguém perguntou ainda, pergunte se ele é público. "
            "Se for, ou se o Product Owner não souber, avise que qualquer pessoa verá a pasta `auto-bridge` inteira. "
            "Sem resposta clara, não envia.") in passo5
    en = LEIAME["en"].read_text(encoding="utf-8")
    assert "reach observa and the bridge" in en and "the observa" not in en


@pytest.mark.parametrize("idioma", ["pt", "en"])
def test_todo_link_dos_readme_abre_um_arquivo_que_vai_para_a_vitrine(idioma):
    texto = LEIAME[idioma].read_text(encoding="utf-8")
    links = re.findall(r"\]\(([^)\s]+)\)", texto) + re.findall(r'\bsrc="([^"]+)"', texto)
    assert len(links) >= 15
    pages = "https://ricardoshuree.github.io/auto-bridge-ai/"
    for href in links:
        if href.startswith(pages):
            href = href[len(pages):]  # o guia pelo GitHub Pages da vitrine: o arquivo tem de ir
        elif href.startswith(("https://github.com/", "http")):
            assert href.startswith("https://github.com/"), href  # fora daqui, só os projetos citados e o autor
            continue
        rel = href.split("#", 1)[0]
        assert (RAIZ / rel).exists(), href
        assert _vai_para_a_vitrine(rel), f"{href} não vai para a vitrine"


@pytest.mark.parametrize("nome", ["papeis", "instalacao", "ciclo"])
@pytest.mark.parametrize("sufixo", ["", ".en"])
def test_os_desenhos_sao_xml_valido_sem_nada_de_fora(nome, sufixo):
    import xml.etree.ElementTree as ET
    arq = RAIZ / "docs" / "imagens" / f"{nome}{sufixo}.svg"
    texto = arq.read_text(encoding="utf-8")
    raiz = ET.fromstring(texto)
    assert raiz.tag == "{http://www.w3.org/2000/svg}svg"
    sem_ns = re.sub(r'\sxmlns(?::\w+)?="[^"]*"', "", texto)
    assert not re.search(r"(?i)https?:|<script|<image|<foreignObject|@import|url\(\s*['\"]?(?!#)|\bon\w+\s*=|<!ENTITY|<!DOCTYPE", sem_ns), arq.name
    assert not re.search(r"(?i)(?:xlink:)?href\s*=\s*[\"'](?!#)", sem_ns), arq.name
    assert [x for x in raiz.iter() if x.tag.endswith("}text")], "desenho sem texto"


def test_toda_declaracao_da_versao_e_a_do_bridge_yaml():
    """A versão se declara em sete lugares: o bridge.yaml (versao_metodo), o iniciar.py (VERSAO_PADRAO), o pyproject.toml
    e o uv.lock das ferramentas, a primeira das Novidades nos dois README e a primeira seção "Da X para a Y" do docs\\04.
    Todas iguais: nenhuma fica na versão anterior quando a versão muda."""
    atual = re.search(r"(?m)^versao_metodo:\s*(\S+)", (RAIZ / "bridge.yaml").read_text(encoding="utf-8")).group(1)
    tb = RAIZ / "tools-bridge"
    achadas = {
        "iniciar.py": re.search(r'(?m)^VERSAO_PADRAO = "([^"]+)"', (tb / "iniciar" / "iniciar.py").read_text(encoding="utf-8")).group(1),
        "pyproject.toml": re.search(r'(?m)^version = "([^"]+)"', (tb / "pyproject.toml").read_text(encoding="utf-8")).group(1),
        "uv.lock": re.search(r'(?m)^name = "tools-bridge"\nversion = "([^"]+)"', (tb / "uv.lock").read_text(encoding="utf-8")).group(1),
        "docs\\04": re.search(r"(?m)^## Da \S+ para a (\S+)\s*$", (RAIZ / "docs" / "04-atualizar-o-metodo.md").read_text(encoding="utf-8")).group(1),
    }  # fmt: skip
    for idioma, arq in LEIAME.items():
        achadas[f"README {idioma}"] = re.search(r"(?m)^### (\d+\.\d+\.\d+)\s*$", arq.read_text(encoding="utf-8")).group(1)
    assert {k: v for k, v in achadas.items() if v != atual} == {}, (atual, achadas)

