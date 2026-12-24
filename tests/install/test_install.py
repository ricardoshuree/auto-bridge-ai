"""install.ps1, testado por simulação no Windows PowerShell 5.1.

Cada caso carrega o script com ". .\\install.ps1" (que só define funções) e troca por falsas todas as
funções que conferem (Get-*, Test-Winget) e todas as que instalam (Install-*), além do doctor, do
Invoke-Processo e dos comandos winget, npm e uv (os falsos destes lançam erro). Nenhum instalador
roda de verdade: o teste da guarda confere que todo Install-* do script tem falso e que os comandos
que instalam só aparecem dentro das funções Install-* (e dos dois auxiliares delas)."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INSTALL = RAIZ / "install.ps1"
OK, AVISO, ERRO = "✅", "⚠️", "❌"

pytestmark = pytest.mark.skipif(shutil.which("powershell") is None, reason="Windows PowerShell 5.1 não encontrado")

# (chave, função que confere, função que instala, valor de "existe", comando mostrado)
PECAS = [
    ("git", "Get-VersaoGit", "Install-Git", "git version 2.56.1", "winget install --id Git.Git -e"),
    ("node", "Get-VersaoNode", "Install-Node", "v26.15.0", "winget install --id OpenJS.NodeJS.LTS -e"),
    ("backlog", "Get-VersaoBacklog", "Install-Backlog", "1.57.4", "npm i -g backlog.md"),
    ("uv", "Get-VersaoUv", "Install-Uv", "uv 0.14.0",
     'powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"'),  # fmt: skip
    ("python", "Get-PythonDoUv", "Install-Python", "Python 3.11.9", "uv python install 3.11"),
    ("venv", "Get-PythonDoVenv", "Install-Venv", "Python 3.11.9", "uv sync --project tools-bridge --locked"),
    ("claude", "Get-VersaoClaude", "Install-ClaudeCode", "2.1.353 (Claude Code)",
     'powershell -ExecutionPolicy ByPass -c "irm https://claude.ai/install.ps1 | iex"'),  # fmt: skip
]
COMANDO = {p[0]: p[4] for p in PECAS}

CABECALHO = r"""
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
. '{install}'
function winget {{ throw 'winget real chamado no teste' }}
function npm {{ throw 'npm real chamado no teste' }}
function uv {{ throw 'uv real chamado no teste' }}
function Invoke-Processo {{ throw 'Invoke-Processo real chamado no teste' }}
function Invoke-InstaladorOficial {{ throw 'instalador oficial real chamado no teste' }}
$env:USERPROFILE = 'C:\nao-existe-auto-bridge-teste'  # sem o .local\bin real desta máquina
$script:Chamadas = New-Object System.Collections.ArrayList
$script:Path = 0
function Update-PathDaSessao {{ $script:Path += 1 }}
function Invoke-Doctor {{ [void]$script:Chamadas.Add('doctor'); 'linha do doctor falso'; $script:CodigoDoctor = {doctor} }}
function Get-InfoWindows {{ [pscustomobject]@{{ Build = {build}; Texto = 'Windows falso (build {build})' }} }}
function Get-VersaoPowerShell {{ [version]'{ps}' }}
function Test-Winget {{ {winget} }}
function Get-ClaudeDesktop {{ {desktop} }}
$script:Estado = @{{}}
"""

RODAPE = r"""
Invoke-Instalacao {opcao}
"CHAMADAS=" + ($script:Chamadas -join ',')
"CODIGO=" + $script:CodigoSaida
"PATH=" + $script:Path
"""


def _powershell(script: str) -> subprocess.CompletedProcess:
    """Roda o script num .ps1 temporário (UTF-8 com BOM) no Windows PowerShell 5.1."""
    with tempfile.TemporaryDirectory() as pasta:
        arq = Path(pasta) / "caso.ps1"
        arq.write_bytes(script.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8-sig"))
        return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(arq)],
                              capture_output=True, timeout=120, check=False)  # fmt: skip


def _falsos(ausentes: set[str], falhas: dict[str, str]) -> str:
    linhas = []
    for chave, conferir, instalar, valor, _ in PECAS:
        inicial = "$null" if chave in ausentes else f"'{valor}'"
        linhas.append(f"$script:Estado['{chave}'] = {inicial}")
        linhas.append(f"function {conferir} {{ $script:Estado['{chave}'] }}")
        falha = falhas.get(chave)
        if falha == "saida":
            corpo = "return 1"
        elif falha == "excecao":
            corpo = "throw 'rede fora do ar'"
        elif falha == "some":  # o instalador sai 0, mas a peça continua sem aparecer
            corpo = "return 0"
        else:
            corpo = f"$script:Estado['{chave}'] = 'instalado agora'; return 0"
        linhas.append(f"function {instalar} {{ [void]$script:Chamadas.Add('{chave}'); {corpo} }}")
    return "\n".join(linhas)


def rodar(ausentes=(), falhas=None, *, so_conferir=False, winget=True, desktop=True, build=26100,
          ps="5.1.26100.1", doctor=0) -> dict:  # fmt: skip
    script = CABECALHO.format(
        install=INSTALL, build=build, ps=ps, doctor=doctor,
        winget="$true" if winget else "$false",
        desktop="'Claude Desktop 1.0 (pacote MSIX falso)'" if desktop else "$null",
    ) + _falsos(set(ausentes), falhas or {}) + RODAPE.format(opcao="-SoConferir" if so_conferir else "")  # fmt: skip
    r = _powershell(script)
    saida = r.stdout.decode("utf-8", "replace")
    assert "real chamado no teste" not in saida + r.stderr.decode("utf-8", "replace"), saida
    linhas = saida.splitlines()
    fim = {k: v for k, _, v in (linha.partition("=") for linha in linhas if re.match(r"^(CHAMADAS|CODIGO|PATH)=", linha))}
    assert set(fim) == {"CHAMADAS", "CODIGO", "PATH"}, saida + r.stderr.decode("utf-8", "replace")
    return {
        "saida": saida,
        "linhas": linhas,
        "chamadas": [c for c in fim["CHAMADAS"].split(",") if c],
        "codigo": int(fim["CODIGO"]),
        "path": int(fim["PATH"]),
    }


def _com(r: dict, nivel: str) -> list[str]:
    return [linha for linha in r["linhas"] if linha.startswith(nivel + " ")]


# ── A guarda: nenhum instalador de verdade ───────────────────────────────────


def test_todo_install_do_script_tem_falso_e_comandos_que_instalam_so_dentro_deles():
    texto = INSTALL.read_bytes().decode("utf-8-sig")
    do_script = set(re.findall(r"(?m)^function (Install-[\w-]+)", texto))
    assert do_script == {p[2] for p in PECAS}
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
    pares = [linha.split("|") for linha in r.stdout.splitlines() if "|" in linha]
    assert pares, r.stdout + r.stderr
    permitidas = {"Invoke-Processo", "Invoke-InstaladorOficial"}
    for cmd, funcao in pares:
        if cmd in ("winget", "npm", "Start-Process", "Invoke-Processo", "Invoke-InstaladorOficial", "irm", "iex"):
            assert funcao.startswith("Install-") or funcao in permitidas, (cmd, funcao)
    # o uv só aparece para conferir (uv python find) fora dos Install-*
    assert all(f in ("Get-PythonDoUv",) for c, f in pares if c == "uv")


def test_carregado_com_ponto_nao_executa_nada():
    script = f". '{INSTALL}'\n'CARREGADO'\n\"CODIGO=[$script:CodigoSaida]\"\n"
    r = _powershell(script)
    assert r.stdout.decode("utf-8", "replace").split() == ["CARREGADO", "CODIGO=[]"], r.stdout + r.stderr


# ── Casos do bilhete ─────────────────────────────────────────────────────────


def test_tudo_existe_nenhuma_instalacao():
    r = rodar()
    assert r["chamadas"] == ["doctor"] and r["codigo"] == 0 and r["path"] == 0
    assert not _com(r, AVISO) and not _com(r, ERRO)
    assert len(_com(r, OK)) == 2 + len(PECAS) + 1  # Windows, PowerShell, peças b a h, Desktop
    assert "instalando" not in r["saida"] and "linha do doctor falso" in r["saida"]
    assert "Resumo do install: 10 ✅ · 0 ⚠️ · 0 ❌" in r["saida"]


@pytest.mark.parametrize("chave", [p[0] for p in PECAS])
def test_cada_peca_ausente_so_o_comando_dela(chave):
    r = rodar([chave])
    assert r["chamadas"] == [chave, "doctor"] and r["codigo"] == 0, r["saida"]
    assert f"   → instalando: {COMANDO[chave]}" in r["linhas"]
    assert [x for x in r["linhas"] if "instalando:" in x] == [f"   → instalando: {COMANDO[chave]}"]
    assert any(" instalado: instalado agora" in x for x in _com(r, OK)) and not _com(r, ERRO)
    assert r["path"] == 1  # PATH relido depois da instalação


def test_node_ausente_instala_o_node_antes_do_backlog():
    r = rodar(["node", "backlog"])
    assert r["chamadas"] == ["node", "backlog", "doctor"] and r["codigo"] == 0


def test_python_ausente_instala_pelo_uv_e_depois_o_venv():
    r = rodar(["python", "venv"])
    assert r["chamadas"] == ["python", "venv", "doctor"]
    assert "   → instalando: uv python install 3.11" in r["linhas"]


def test_sem_winget_git_e_node_ausentes_viram_erro_com_o_link():
    r = rodar(["git", "node", "backlog"], winget=False)
    assert r["chamadas"] == ["doctor"] and r["codigo"] == 1
    erros = _com(r, ERRO)
    assert len(erros) == 2 and all("winget não existe" in e for e in erros)
    assert "https://git-scm.com/download/win" in r["saida"] and "https://nodejs.org/" in r["saida"]
    assert any("Backlog.md não encontrado: pulado (depende de Node" in x for x in _com(r, AVISO))


def test_sem_winget_com_tudo_instalado_nao_acusa_nada():
    r = rodar(winget=False)
    assert r["codigo"] == 0 and not _com(r, ERRO) and r["chamadas"] == ["doctor"]


@pytest.mark.parametrize("modo", ["saida", "excecao", "some"])
def test_instalador_que_falha_erro_dependentes_pulados_e_saida_1(modo):
    r = rodar(["uv", "python", "venv", "claude"], {"uv": modo})
    assert r["chamadas"] == ["uv", "claude", "doctor"] and r["codigo"] == 1, r["saida"]
    [erro] = _com(r, ERRO)
    assert erro.startswith(ERRO + " uv")
    if modo == "excecao":
        assert "rede fora do ar" in erro
    pulados = [x for x in _com(r, AVISO) if "pulado" in x]
    assert len(pulados) == 2 and "Python 3.11 ou mais novo não encontrado: pulado" in pulados[0]
    assert "tools-bridge\\.venv não encontrado: pulado (depende de uv e Python" in pulados[1]


def test_doctor_com_erro_da_saida_1():
    r = rodar(doctor=1)
    assert r["chamadas"] == ["doctor"] and r["codigo"] == 1 and not _com(r, ERRO)


def test_desktop_ausente_e_aviso_sem_instalacao():
    r = rodar(desktop=False)
    assert r["chamadas"] == ["doctor"] and r["codigo"] == 0
    [aviso] = _com(r, AVISO)
    assert "Claude Desktop não encontrado" in aviso and "https://claude.com/download" in r["saida"]


def test_so_conferir_nenhuma_instalacao_e_mostra_o_que_instalaria():
    r = rodar(["git", "python"], so_conferir=True, desktop=False)
    assert r["chamadas"] == [] and r["codigo"] == 0 and r["path"] == 0
    assert [x for x in r["linhas"] if "instalaria:" in x] == [
        f"   → instalaria: {COMANDO['git']}", f"   → instalaria: {COMANDO['python']}"]  # fmt: skip
    assert "instalando" not in r["saida"] and "só conferir" in r["linhas"][0]


def test_so_conferir_com_tudo_instalado_nao_diz_instalaria():
    r = rodar(so_conferir=True)
    assert r["chamadas"] == [] and r["codigo"] == 0 and "instalaria" not in r["saida"]


@pytest.mark.parametrize(("build", "ps"), [(17134, "5.1.17134.1"), (26100, "5.0.10586.117")])
def test_abaixo_do_minimo_para_antes_de_instalar(build, ps):
    r = rodar(["git", "node"], build=build, ps=ps)
    assert r["chamadas"] == [] and r["codigo"] == 1
    assert len(_com(r, ERRO)) == 1 and "Parado antes de instalar qualquer coisa." in r["linhas"]
    assert not any("Git" in x for x in r["linhas"])


# ── Peça instalada fora do PATH (%USERPROFILE%\.local\bin) ──────────────────


def _fora_do_path(chave: str, exe: str, tmp_path: Path, *, so_conferir=False, no_usuario=False) -> dict:
    """A peça não está no PATH, mas o exe existe em <USERPROFILE falso>\\.local\\bin."""
    pasta = tmp_path / ".local" / "bin"
    pasta.mkdir(parents=True)
    (pasta / exe).write_bytes(b"")  # falso: nunca executado
    usuario = str(pasta) if no_usuario else "C:\\outra"
    extra = (f"$env:USERPROFILE = '{tmp_path}'\n"
             f"$env:Path = 'C:\\Windows\\System32'\n"
             f"function Get-PathDoUsuario {{ '{usuario}' }}\n")  # fmt: skip
    script = CABECALHO.format(install=INSTALL, build=26100, ps="5.1.26100.1", doctor=0, winget="$true",
                              desktop="'Claude Desktop 1.0 (pacote MSIX falso)'") + extra + _falsos({chave}, {}) + (  # fmt: skip
        RODAPE.format(opcao="-SoConferir" if so_conferir else "") + '"SESSAO=" + $env:Path\n')
    r = _powershell(script)
    saida = r.stdout.decode("utf-8", "replace")
    assert "real chamado no teste" not in saida + r.stderr.decode("utf-8", "replace"), saida
    linhas = saida.splitlines()
    fim = {k: v for k, _, v in (x.partition("=") for x in linhas if re.match(r"^(CHAMADAS|CODIGO|SESSAO)=", x))}
    assert set(fim) == {"CHAMADAS", "CODIGO", "SESSAO"}, saida + r.stderr.decode("utf-8", "replace")
    return {"saida": saida, "linhas": linhas, "chamadas": [c for c in fim["CHAMADAS"].split(",") if c],
            "codigo": int(fim["CODIGO"]), "sessao": fim["SESSAO"].split(";"), "pasta": str(pasta)}  # fmt: skip


@pytest.mark.parametrize(("chave", "exe", "nome"), [("uv", "uv.exe", "uv"), ("claude", "claude.exe", "Claude Code")])
def test_peca_fora_do_path_nao_instala_avisa_e_poe_a_pasta_na_sessao(chave, exe, nome, tmp_path):
    r = _fora_do_path(chave, exe, tmp_path)
    assert r["chamadas"] == ["doctor"] and r["codigo"] == 0, r["saida"]
    caminho = str(Path(r["pasta"]) / exe)
    assert f"{AVISO} {nome} instalado em {caminho}, fora do PATH" in r["linhas"], r["saida"]
    i = r["linhas"].index(f"{AVISO} {nome} instalado em {caminho}, fora do PATH")
    acao = r["linhas"][i + 1]
    assert "SetEnvironmentVariable('Path'" in acao and r["pasta"] in acao and "'User'" in acao
    assert "instalando" not in r["saida"] and not _com(r, ERRO)
    assert r["sessao"][0] == "C:\\Windows\\System32" and r["pasta"] in r["sessao"]


def test_peca_fora_do_path_com_so_conferir_tambem_nao_diz_instalaria(tmp_path):
    r = _fora_do_path("uv", "uv.exe", tmp_path, so_conferir=True)
    assert r["chamadas"] == [] and "instalaria" not in r["saida"]
    assert any("uv instalado em" in x and "fora do PATH" in x for x in _com(r, AVISO))


def test_pasta_ja_no_path_do_usuario_pede_so_um_terminal_novo(tmp_path):
    r = _fora_do_path("claude", "claude.exe", tmp_path, no_usuario=True)
    i = next(k for k, x in enumerate(r["linhas"]) if "fora do PATH" in x)
    assert "terminal novo" in r["linhas"][i + 1] and "SetEnvironmentVariable" not in r["linhas"][i + 1]


def test_fora_do_path_sem_o_exe_na_pasta_instala_como_antes(tmp_path):
    (tmp_path / ".local" / "bin").mkdir(parents=True)
    script = CABECALHO.format(install=INSTALL, build=26100, ps="5.1.26100.1", doctor=0, winget="$true",
                              desktop="'x'") + f"$env:USERPROFILE = '{tmp_path}'\n" + _falsos({"uv"}, {}) + RODAPE.format(opcao="")  # fmt: skip
    saida = _powershell(script).stdout.decode("utf-8", "replace")
    assert "CHAMADAS=uv,doctor" in saida and "fora do PATH" not in saida


# ── O PATH relido: acrescenta, não substitui ─────────────────────────────────


def test_path_relido_acrescenta_sem_perder_o_da_sessao():
    script = (f". '{INSTALL}'\n$env:Path = 'C:\\so-da-sessao'\nUpdate-PathDaSessao\n"
              "$env:Path\n[Environment]::GetEnvironmentVariable('Path', 'User')\n")  # fmt: skip
    r = _powershell(script)
    linhas = r.stdout.decode("utf-8", "replace").splitlines()
    sessao, usuario = linhas[0], linhas[1] if len(linhas) > 1 else ""
    partes = sessao.split(";")
    assert partes[0] == "C:\\so-da-sessao"
    for entrada in (x for x in usuario.split(";") if x and "%" not in x):
        assert entrada.lower() in (p.lower() for p in partes)


# ── Arquivo: BOM, CRLF e sintaxe no 5.1 ──────────────────────────────────────


def test_install_ps1_em_utf8_com_bom_e_crlf():
    dados = INSTALL.read_bytes()
    assert dados.startswith(b"\xef\xbb\xbf")
    assert dados.count(b"\n") == dados.count(b"\r\n")


def test_install_ps1_sem_erro_de_sintaxe_no_powershell_5_1():
    comando = (
        "$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile("
        f"'{INSTALL}',[ref]$t,[ref]$e);$e.Count;$PSVersionTable.PSVersion.Major"
    )
    r = subprocess.run(["powershell", "-NoProfile", "-Command", comando], capture_output=True,
                       text=True, timeout=120, check=False)  # fmt: skip
    assert r.returncode == 0 and r.stdout.split() == ["0", "5"], r.stdout + r.stderr


# ── Os blocos de comando dos guias do docs\ ──────────────────────────────────

MARCA = "🟢 **Terminal (PowerShell) · copie e cole:**"
GUIAS = sorted((RAIZ / "docs").glob("*.md"))


def _blocos_powershell(arq: Path) -> list[tuple[int, str, str]]:
    """(linha, linha de cima não vazia, conteúdo) de cada bloco ```powershell do guia."""
    linhas = arq.read_text(encoding="utf-8").splitlines()
    blocos, i = [], 0
    while i < len(linhas):
        if linhas[i].strip() == "```powershell":
            acima = next((linhas[j].strip() for j in range(i - 1, -1, -1) if linhas[j].strip()), "")
            fim = next(j for j in range(i + 1, len(linhas)) if linhas[j].strip() == "```")
            blocos.append((i + 1, acima, "\n".join(linhas[i + 1:fim])))
            i = fim
        i += 1
    return blocos


def test_todo_bloco_powershell_dos_guias_tem_a_marca_e_o_pronto():
    assert len(GUIAS) >= 2
    total = 0
    for arq in GUIAS:
        for linha, acima, conteudo in _blocos_powershell(arq):
            total += 1
            assert acima == MARCA, f"{arq.name}:{linha} sem a marca acima"
            assert conteudo.rstrip().splitlines()[-1].strip() == "#pronto", f"{arq.name}:{linha} sem #pronto"
            assert not re.search(r"(?m)^\s*claude\s*$", conteudo), f"{arq.name}:{linha}: o login não vai em bloco"
    assert total >= 15


def test_todo_bloco_powershell_dos_guias_passa_no_parser_do_5_1():
    casos = [(arq.name, linha, conteudo) for arq in GUIAS for linha, _, conteudo in _blocos_powershell(arq)]
    with tempfile.TemporaryDirectory() as pasta:
        script = []
        for k, (nome, linha, conteudo) in enumerate(casos):
            arq = Path(pasta) / f"bloco{k}.ps1"
            arq.write_bytes(conteudo.replace("\n", "\r\n").encode("utf-8-sig"))
            script.append(f"$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile("
                          f"'{arq}',[ref]$t,[ref]$e);'{nome}:{linha}=' + $e.Count")  # fmt: skip
        r = _powershell("\n".join(script))
    saida = r.stdout.decode("utf-8", "replace").split()
    assert len(saida) == len(casos), r.stdout + r.stderr
    assert all(x.endswith("=0") for x in saida), saida
