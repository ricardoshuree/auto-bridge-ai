"""uninstall.ps1, testado no Windows PowerShell 5.1.

Apaga arquivos: todo caso roda em pasta temporária. A instalação é a do install.ps1 -Projeto, com as
peças da máquina, o uv sync e o doctor falsos (como no test_instalar_projeto.py), o iniciar.py de
verdade e o registrar.py da cópia de verdade, rodado pelo Python do modelo. A configuração do Claude
Desktop é sempre a de mentira (AUTO_BRIDGE_CONFIG_DESKTOP), conferida antes de cada caso; o git é o de
verdade, com uma configuração global própria (GIT_CONFIG_GLOBAL), nunca a do dono. As cópias de
segurança vão para uma pasta do teste ($PastaDosBackups trocada depois de carregar o script), nunca
para o x_backup do modelo.

Cada projeto é instalado uma vez por sessão e copiado para cada caso."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_instalar_projeto import _ps, rodar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
UNINSTALL = RAIZ / "uninstall.ps1"
OK, AVISO, ERRO = "✅", "⚠️", "❌"
PRONTA = "DESINSTALAÇÃO PRONTA"
REINICIAR = "FALTA REINICIAR: reinicie o Claude Desktop e rode o mesmo comando de novo"
INSTRUCOES_VZ = "procure por ponte_vz_; se aparecer, o texto do auto-bridge ainda está lá: apague-o e deixe o que for seu"
SEM_REINICIO_VZ = "Não precisa reiniciar o Claude Desktop: a ponte ponte-vazio desta cópia não está aberta"
RETIRADA = "auto-bridge: método retirado do projeto"
INSTALACAO = "auto-bridge: instalação do método"

pytestmark = pytest.mark.skipif(shutil.which("powershell") is None or shutil.which("git") is None,
                                reason="Windows PowerShell 5.1 ou git não encontrado")  # fmt: skip

REGISTRAR_REAL = r"""
function Invoke-ProjetoRegistrar([string]$Copia) {
    [void]$script:Chamadas.Add('registrar')
    Invoke-Nativo (Join-Path $Raiz 'tools-bridge\.venv\Scripts\python.exe') @((Join-Path $Copia 'tools-bridge\ponte\registrar.py'))
}
"""

CABECALHO = r"""
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:GIT_CONFIG_GLOBAL = {gitcfg}
$env:GIT_CONFIG_NOSYSTEM = '1'
$env:AUTO_BRIDGE_CONFIG_DESKTOP = {desktop}
. {uninstall}
$PastaDosBackups = {backups}
"""


# ── Apoio ────────────────────────────────────────────────────────────────────


def _env(git_cfg: Path, desktop: Path | None = None) -> dict:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": str(git_cfg), "GIT_CONFIG_NOSYSTEM": "1"}
    if desktop is not None:
        env["AUTO_BRIDGE_CONFIG_DESKTOP"] = str(desktop)
    return env


def _git(p: Path, git_cfg: Path, *args) -> str:
    return subprocess.run(["git", "-C", str(p), *args], capture_output=True, text=True, encoding="utf-8",
                          env=_env(git_cfg), check=False).stdout  # fmt: skip


def _arquivos(p: Path) -> dict[str, bytes]:
    """Todo arquivo da pasta (fora do .git), com os bytes."""
    return {x.relative_to(p).as_posix(): x.read_bytes()
            for x in p.rglob("*") if x.is_file() and ".git" not in x.relative_to(p).parts}  # fmt: skip


def _entrada(p: Path) -> dict:
    tools = p / "auto-bridge" / "tools-bridge"
    return {"command": str(tools / ".venv" / "Scripts" / "python.exe"), "args": [str(tools / "ponte" / "servidor.py")],
            "env": {"PYTHONUTF8": "1"}}  # fmt: skip


def _desktop(tmp_path: Path, servidores: dict | None = None) -> Path:
    """A configuração do Claude Desktop de mentira deste caso (nunca a real)."""
    arq = tmp_path / "desktop" / "claude_desktop_config.json"
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps({"mcpServers": servidores or {}, "outraChave": 1}, indent=2), encoding="utf-8")
    real = Path(os.environ.get("APPDATA", "")) / "Claude"
    assert real not in arq.parents and "Claude-Data" not in str(arq) and "Packages" not in str(arq)
    return arq


def desinstalar(p, git_cfg: Path, desktop: Path, backups: Path, *, so_conferir=False, script: Path | None = None,
                antes: str = "") -> dict:  # fmt: skip
    """Uma rodada do Invoke-Desinstalacao (o script carregado com "."); devolve a saída e o código. `antes`: linhas
    de PowerShell depois de carregar o script (variáveis de ambiente, funções trocadas)."""
    caso = desktop.parent / f"caso-{time.time_ns()}.ps1"
    texto = CABECALHO.format(gitcfg=_ps(git_cfg), desktop=_ps(desktop), uninstall=_ps(script or UNINSTALL), backups=_ps(backups))
    texto += antes + "\n"
    texto += f"Invoke-Desinstalacao {_ps(p)}{' -SoConferir' if so_conferir else ''}\n'CODIGO=' + $script:CodigoSaida\n"
    caso.write_bytes(texto.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8-sig"))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(caso)],
                       capture_output=True, timeout=300, check=False)  # fmt: skip
    saida = r.stdout.decode("utf-8", "replace")
    erro = r.stderr.decode("utf-8", "replace")
    linhas = saida.splitlines()
    cod = [x for x in linhas if x.startswith("CODIGO=")]
    assert cod, saida + erro
    corpo = [x for x in linhas if not x.startswith("CODIGO=")]
    return {"linhas": corpo, "saida": "\n".join(corpo) + "\n" + erro, "codigo": int(cod[-1][7:]),
            "ultima": next((x for x in reversed(corpo) if x.strip()), "")}  # fmt: skip


def _etapa(r: dict, letra: str) -> str:
    return next(x for x in r["linhas"] if f"({letra})" in x and (x.startswith(OK) or x.startswith(ERRO)))


def _commits(p: Path, git_cfg: Path) -> list[str]:
    return [x for x in _git(p, git_cfg, "log", "--format=%s").splitlines() if x]


# ── As instalações (uma por sessão, copiadas para cada caso) ────────────────


@pytest.fixture(scope="session")
def git_cfg(tmp_path_factory) -> Path:
    arq = tmp_path_factory.mktemp("gitcfg") / "gitconfig"
    arq.write_text("[user]\n\tname = Teste\n\temail = teste@example.invalid\n[init]\n\tdefaultBranch = main\n"
                   "[core]\n\tautocrlf = false\n", encoding="utf-8")  # fmt: skip
    return arq


def _instalar(p: Path, git_cfg: Path, valores: str) -> None:
    r = rodar(p, git_cfg, valores=valores, iniciar_real=True, antes=REGISTRAR_REAL)
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"] + r["stderr"]


@pytest.fixture(scope="session")
def fx_vazio(tmp_path_factory, git_cfg) -> dict:
    """Projeto vazio (com espaço e acento no nome), instalado."""
    p = tmp_path_factory.mktemp("vazio") / "projeto vazio Ação"
    p.mkdir()
    _instalar(p, git_cfg, f"New-ValoresDoProjeto {_ps(p)} 'Vazio' 'ponte-vazio' 'ponte_vz_' 'nunca apagar' '' $false $false")
    return {"pasta": p, "antes": {}, "servidor": "ponte-vazio"}


def _projeto_com_codigo(base: Path, git_cfg: Path, eol: bytes, bom: bool) -> Path:
    p = base / "Loja do Zé"
    (p / "app").mkdir(parents=True)
    (p / "backlog" / "tasks").mkdir(parents=True)
    (p / "app" / "calc.py").write_bytes(b"def total(itens):" + eol + b"    return sum(itens)" + eol)
    (p / "CLAUDE.md").write_bytes((b"\xef\xbb\xbf" if bom else b"") + "# Regras da loja".encode() + eol + eol +
                                  "- nunca apagar pedidos".encode() + eol)  # fmt: skip
    (p / ".gitignore").write_bytes(b"*.log\n__pycache__/\n")  # o __pycache__/ já era do dono
    (p / "backlog" / "config.yml").write_text('project_name: "Loja"\nstatuses: ["A fazer", "Em execução", "Feito"]\n'
                                              'default_status: "A fazer"\n', encoding="utf-8")  # fmt: skip
    (p / "backlog" / "tasks" / "task-1 - Primeira.md").write_text("---\nid: TASK-1\ntitle: Primeira\nstatus: A fazer\n---\n", encoding="utf-8")
    _git(p, git_cfg, "init", "-q")
    _git(p, git_cfg, "add", "-A")
    _git(p, git_cfg, "commit", "-q", "-m", "inicio")
    _git(p, git_cfg, "switch", "-q", "-c", "trabalho")
    (p / "app" / "cupom.py").write_bytes(b"DESCONTO = 10" + eol)
    _git(p, git_cfg, "add", "-A")
    _git(p, git_cfg, "commit", "-q", "-m", "cupom")
    return p


@pytest.fixture(scope="session", params=["LF", "CRLF-BOM"])
def fx_codigo(request, tmp_path_factory, git_cfg) -> dict:
    """Projeto com código, quadro e regras próprias (CLAUDE.md em LF, ou em CRLF com BOM), instalado
    com -ComCodigo no branch trabalho."""
    eol, bom = (b"\n", False) if request.param == "LF" else (b"\r\n", True)
    p = _projeto_com_codigo(tmp_path_factory.mktemp("codigo"), git_cfg, eol, bom)
    antes = _arquivos(p)
    arvore = _git(p, git_cfg, "rev-parse", "HEAD^{tree}").strip()
    _instalar(p, git_cfg, f"New-ValoresDoProjeto {_ps(p)} 'Loja do Zé' 'ponte-loja' 'ponte_lj_' 'nunca apagar pedidos' "
                          "'python -m pytest -q' $true $false $true")  # fmt: skip
    return {"pasta": p, "antes": antes, "arvore": arvore, "servidor": "ponte-loja", "eol": eol}


@pytest.fixture
def caso(tmp_path):
    """Um projeto instalado copiado para este caso, a configuração de mentira e a pasta das cópias."""

    def preparar(fx: dict, registrado=True) -> dict:
        p = tmp_path / fx["pasta"].name
        shutil.copytree(fx["pasta"], p, symlinks=True)
        desk = _desktop(tmp_path, {fx["servidor"]: _entrada(p), "outro": {"command": "x.exe", "args": ["y"]}} if registrado else None)
        return {"pasta": p, "desktop": desk, "backups": tmp_path / "backups", "fx": fx}

    return preparar


def _sem_mudanca(c: dict, git_cfg: Path, antes: dict, head: str, desk: bytes) -> None:
    assert _arquivos(c["pasta"]) == antes
    assert _git(c["pasta"], git_cfg, "rev-parse", "HEAD").strip() == head
    assert c["desktop"].read_bytes() == desk
    assert not c["backups"].exists()


# ── Instalar e desfazer ──────────────────────────────────────────────────────


def test_projeto_vazio_instala_desfaz_e_volta_ao_que_era(caso, git_cfg, fx_vazio):
    c = caso(fx_vazio)
    p = c["pasta"]
    placar = p / "auto-bridge" / "bridge-notes" / "placares" / "20261225-000000-abcdef.json"
    placar.parent.mkdir(parents=True, exist_ok=True)
    placar.write_text("{}", encoding="utf-8")  # placar fora do git, como depois de todo lote: é do método
    r = desinstalar(p, git_cfg, c["desktop"], c["backups"])
    assert r["codigo"] == 0 and r["ultima"] == PRONTA, r["saida"]
    etapas = [x.split(":")[0][2:] for x in r["linhas"] if re.match(r"^(✅|❌) \([a-f]\)", x)]
    assert [e[:3] for e in etapas] == ["(a)", "(b)", "(b)", "(c)", "(d)", "(d)", "(e)", "(f)"], r["saida"]
    assert "(b) o firewall do observa: já estava · o acesso pela rede desta cópia não mexeu no firewall" in r["saida"], r["saida"]
    assert _arquivos(p) == {} and sorted(x.name for x in p.iterdir()) == [".git"]
    assert _commits(p, git_cfg) == [RETIRADA, INSTALACAO]
    assert _git(p, git_cfg, "ls-tree", "HEAD").strip() == "" and _git(p, git_cfg, "status", "--porcelain").strip() == ""
    # o registro: só a ponte do projeto saiu, com backup da configuração
    dados = json.loads(c["desktop"].read_text(encoding="utf-8"))
    assert list(dados["mcpServers"]) == ["outro"] and dados["outraChave"] == 1
    assert len(list(c["desktop"].parent.glob("claude_desktop_config.backup_*.json"))) == 1
    # a cópia de segurança: contagem conferida, com o placar, sem o .venv
    (pasta,) = list(c["backups"].iterdir())
    assert pasta.name.startswith("projeto vazio Ação.")
    m = json.loads((pasta / "uninstall.json").read_text(encoding="utf-8"))
    copiados = [x for x in (pasta / "auto-bridge").rglob("*") if x.is_file()]
    assert m["projeto"] == str(p) and m["arquivos"] == len(copiados) > 50 and m["da_raiz"] == 2
    assert (pasta / "auto-bridge" / "bridge-notes" / "placares" / placar.name).is_file()
    assert (pasta / "auto-bridge" / "bridge.yaml").is_file() and (pasta / "CLAUDE.md").is_file()
    assert not (pasta / "auto-bridge" / "tools-bridge" / ".venv").exists()
    assert "Fica como está:" in r["saida"] and "devolva as Instruções" in r["saida"] and INSTRUCOES_VZ in r["saida"]
    assert SEM_REINICIO_VZ in r["saida"] and "Reinicie o Claude Desktop" not in r["saida"]  # a ponte não está aberta
    # rodar de novo numa pasta já limpa: nada a fazer, saída 0
    r2 = desinstalar(p, git_cfg, c["desktop"], c["backups"])
    assert r2["codigo"] == 0 and r2["ultima"] == PRONTA and "não há nada a fazer" in r2["saida"], r2["saida"]
    assert len(list(c["backups"].iterdir())) == 1


def test_projeto_com_codigo_quadro_e_regras_volta_byte_a_byte(caso, git_cfg, fx_codigo):
    c = caso(fx_codigo, registrado=False)
    p = c["pasta"]
    eol = fx_codigo["eol"]
    # trabalho do dono por guardar: fica como está e fora do commit
    (p / "app" / "calc.py").write_bytes(b"def total(itens):" + eol + b"    return sum(itens)  # em andamento" + eol)
    (p / "rascunho.txt").write_bytes(b"ideia" + eol)
    esperado = {**fx_codigo["antes"], "app/calc.py": (p / "app" / "calc.py").read_bytes(), "rascunho.txt": b"ideia" + eol}
    r = desinstalar(p, git_cfg, c["desktop"], c["backups"])
    assert r["codigo"] == 0 and r["ultima"] == PRONTA, r["saida"]
    assert _arquivos(p) == esperado  # CLAUDE.md (BOM e fim de linha), .gitignore, quadro e código: byte a byte
    assert _git(p, git_cfg, "rev-parse", "HEAD^{tree}").strip() == fx_codigo["arvore"]
    assert _git(p, git_cfg, "branch", "--show-current").strip() == "trabalho"
    assert sorted(_git(p, git_cfg, "branch", "--format=%(refname:short)").split()) == ["main", "trabalho"]
    assert _commits(p, git_cfg)[:2] == [RETIRADA, INSTALACAO]
    no_commit = [x for x in _git(p, git_cfg, "show", "--name-only", "--format=", "HEAD").splitlines() if x]
    assert no_commit and all(x in ("CLAUDE.md", ".gitignore") or x.startswith("auto-bridge/") for x in no_commit)
    assert set(_git(p, git_cfg, "status", "--porcelain").splitlines()) == {" M app/calc.py", "?? rascunho.txt"}
    assert "no branch trabalho" in _etapa(r, "e") and "sem envio" in _etapa(r, "e")
    assert "não estava registrada" in _etapa(r, "c")
    assert "o quadro do projeto, em backlog (kanban.pasta)" in r["saida"]


@pytest.mark.parametrize("fx_codigo", ["LF"], indirect=True)
def test_linhas_do_dono_depois_das_da_instalacao_ficam_mesmo_sem_o_backup_do_iniciar(caso, git_cfg, fx_codigo):
    c = caso(fx_codigo)
    p = c["pasta"]
    with open(p / "CLAUDE.md", "ab") as f:
        f.write(b"- regra nova do dono\n")
    with open(p / ".gitignore", "ab") as f:
        f.write(b"build/\n")
    _git(p, git_cfg, "commit", "-q", "-am", "regras novas")
    shutil.rmtree(p / "auto-bridge" / "x_backup")  # como noutra máquina: a fonte passa a ser o commit da instalação
    r = desinstalar(p, git_cfg, c["desktop"], c["backups"])
    assert r["codigo"] == 0 and r["ultima"] == PRONTA, r["saida"]
    antes = fx_codigo["antes"]
    assert (p / "CLAUDE.md").read_bytes() == antes["CLAUDE.md"] + b"- regra nova do dono\n"
    assert (p / ".gitignore").read_bytes() == antes[".gitignore"] + b"build/\n"  # o __pycache__/ do dono fica


def test_so_conferir_nao_muda_nada_tambem_pelo_file(caso, git_cfg, fx_codigo):
    c = caso(fx_codigo)
    p = c["pasta"]
    antes, head, desk = _arquivos(p), _git(p, git_cfg, "rev-parse", "HEAD").strip(), c["desktop"].read_bytes()
    r = desinstalar(p, git_cfg, c["desktop"], c["backups"], so_conferir=True)
    assert r["codigo"] == 0 and r["ultima"] == "SÓ CONFERI: nada foi mudado", r["saida"]
    assert all(f"({x}) " in r["saida"] for x in "abcdef")
    assert "tiraria @auto-bridge/bridge-notes/CLAUDE.md" in r["saida"] and "no branch trabalho" in r["saida"]
    _sem_mudanca(c, git_cfg, antes, head, desk)
    # pelo -File, como o bloco colado, com espaço e acento no caminho
    r2 = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(UNINSTALL), "-Projeto", str(p), "-SoConferir"],
                        capture_output=True, timeout=300, env=_env(git_cfg, c["desktop"]), check=False)  # fmt: skip
    saida = r2.stdout.decode("utf-8", "replace")
    assert r2.returncode == 0 and saida.rstrip().splitlines()[-1] == "SÓ CONFERI: nada foi mudado", saida
    assert str(p) in saida
    _sem_mudanca(c, git_cfg, antes, head, desk)


# ── As recusas: nada muda ────────────────────────────────────────────────────


def _recusa_lote(p, git_cfg):
    est = p / "auto-bridge" / "bridge-notes" / "execucoes" / "20261225-000000-abcdef" / "estado.json"
    est.parent.mkdir(parents=True)
    est.write_text(json.dumps({"estado": "rodando", "pid": os.getpid()}), encoding="utf-8")
    return p, "há uma Sprint rodando na ponte ponte-loja"


def _recusa_merge(p, git_cfg):
    (p / ".git" / "MERGE_HEAD").write_text(_git(p, git_cfg, "rev-parse", "HEAD"), encoding="utf-8")
    return p, "há um merge pela metade no git"


def _recusa_claude_md(p, git_cfg):
    with open(p / "CLAUDE.md", "ab") as f:
        f.write(b"- regra por guardar\n")
    return p, "o CLAUDE.md da raiz tem mudanças por guardar que não são da instalação"


def _recusa_copia(p, git_cfg):
    with open(p / "auto-bridge" / "tools-bridge" / "ponte" / "servidor.py", "ab") as f:
        f.write(b"# outra linha\n")
    return p, "a auto-bridge tem mudanças por guardar fora dos registros do método: auto-bridge/tools-bridge/ponte/servidor.py"


def _recusa_sem_instalacao(p, git_cfg):
    vazia = p.parent / "sem auto-bridge"
    vazia.mkdir()
    return vazia, "não tem o auto-bridge instalado"


def _recusa_modelo(p, git_cfg):
    # A pasta-mãe só quando o modelo se chama auto-bridge (a cópia seria o próprio modelo); com outro nome
    # (um clone em auto-bridge-ai), a pasta-mãe pode ter outra auto-bridge ao lado, que não é deste teste.
    return (RAIZ.parent if RAIZ.name.lower() == "auto-bridge" else RAIZ), "aponta para o próprio modelo"


@pytest.mark.parametrize("fx_codigo", ["LF"], indirect=True)
@pytest.mark.parametrize("montar", [_recusa_lote, _recusa_merge, _recusa_claude_md, _recusa_copia, _recusa_sem_instalacao,
                                    _recusa_modelo], ids=lambda f: f.__name__[8:])  # fmt: skip
def test_cada_recusa_nao_muda_nada(caso, git_cfg, fx_codigo, montar):
    c = caso(fx_codigo)
    alvo, texto = montar(c["pasta"], git_cfg)
    p = c["pasta"]
    antes, head, desk = _arquivos(p), _git(p, git_cfg, "rev-parse", "HEAD").strip(), c["desktop"].read_bytes()
    r = desinstalar(alvo, git_cfg, c["desktop"], c["backups"])
    assert r["codigo"] == 1 and r["ultima"] == "FALTA RESOLVER: 1", r["saida"]
    recusa = next(x for x in r["linhas"] if x.startswith(ERRO + " recusado:"))
    assert texto in recusa, r["saida"]
    assert r["linhas"][r["linhas"].index(recusa) + 1].endswith("nada foi mudado")
    _sem_mudanca(c, git_cfg, antes, head, desk)


@pytest.mark.parametrize("fx_codigo", ["LF"], indirect=True)
def test_o_uninstall_da_copia_recusa_e_manda_usar_o_do_modelo(caso, git_cfg, fx_codigo):
    c = caso(fx_codigo)
    p = c["pasta"]
    antes, head, desk = _arquivos(p), _git(p, git_cfg, "rev-parse", "HEAD").strip(), c["desktop"].read_bytes()
    r = desinstalar(p, git_cfg, c["desktop"], c["backups"], script=p / "auto-bridge" / "uninstall.ps1")
    assert r["codigo"] == 1 and "é o da cópia que está dentro de um projeto" in r["saida"], r["saida"]
    assert "rode o uninstall.ps1 da pasta do modelo" in r["saida"]
    _sem_mudanca(c, git_cfg, antes, head, desk)


# ── O python.exe preso, a cópia de segurança que falha, o observa e os atalhos ─


def test_python_preso_falta_resolver_e_a_segunda_rodada_termina(caso, git_cfg, fx_vazio):
    """Preso por outro programa (este processo do pytest), sem a ponte aberta: ❌ e FALTA RESOLVER, com o
    programa na linha e sem pedir o reinício."""
    c = caso(fx_vazio)
    p = c["pasta"]
    preso = p / "auto-bridge" / "tools-bridge" / ".venv" / "Scripts" / "python.exe"
    with open(preso, "rb"):  # o Windows não deixa apagar
        r = desinstalar(p, git_cfg, c["desktop"], c["backups"])
    assert r["codigo"] == 1 and r["ultima"] == "FALTA RESOLVER: 1", r["saida"]
    assert _etapa(r, "f").startswith(ERRO) and "python.exe" in _etapa(r, "f")
    assert f"outro programa: python.exe (pid {os.getpid()})" in _etapa(r, "f") or "outro programa: python" in _etapa(r, "f"), r["saida"]
    acao = r["linhas"][r["linhas"].index(_etapa(r, "f")) + 1]
    assert "feche o programa que usa a pasta auto-bridge" in acao and "reinicie" not in acao, acao
    assert SEM_REINICIO_VZ in r["saida"] and REINICIAR not in r["saida"]
    assert _commits(p, git_cfg)[0] == RETIRADA and preso.exists() and not (p / "CLAUDE.md").exists()
    r2 = desinstalar(p, git_cfg, c["desktop"], c["backups"])
    assert r2["codigo"] == 0 and r2["ultima"] == PRONTA, r2["saida"]
    assert "já estava · feita na rodada anterior" in _etapa(r2, "a") and _etapa(r2, "f").startswith(OK)
    assert INSTRUCOES_VZ in r2["saida"] and SEM_REINICIO_VZ in r2["saida"]  # o prefixo vem do uninstall.json
    assert _arquivos(p) == {} and not (p / "auto-bridge").exists()
    assert _commits(p, git_cfg) == [RETIRADA, INSTALACAO] and len(list(c["backups"].iterdir())) == 1
    r3 = desinstalar(p, git_cfg, c["desktop"], c["backups"])
    assert r3["codigo"] == 0 and "não há nada a fazer" in r3["saida"], r3["saida"]


# ── A ponte aberta: só os processos de mentira, pela linha de comando da cópia temporária ─

PRENDE = "import sys, time; f = open(sys.argv[1], 'rb'); print('pronto', flush=True); time.sleep(300)"


def _prender(arquivo: Path, servidor_py: Path | None = None) -> subprocess.Popen:
    """Um processo de mentira que segura o arquivo aberto; com servidor_py, a linha de comando dele é a de
    uma ponte (o servidor.py da pasta dada). Nunca uma ponte de verdade."""
    args = [sys.executable, "-c", PRENDE, str(arquivo)] + ([str(servidor_py)] if servidor_py else [])
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, text=True)
    assert proc.stdout.readline().strip() == "pronto"
    return proc


def _servidor_py(p: Path) -> Path:
    return p / "auto-bridge" / "tools-bridge" / "ponte" / "servidor.py"


def _fechar(proc: subprocess.Popen) -> None:
    _matar(proc)
    proc.wait(timeout=20)
    if proc.stdout:
        proc.stdout.close()


def _aviso_f(r: dict) -> str:
    return next(x for x in r["linhas"] if x.startswith(AVISO + " (f)"))


def test_python_preso_pela_ponte_desta_copia_falta_reiniciar_tambem_na_segunda_rodada(caso, git_cfg, fx_vazio):
    """O primeiro uso real: só falta apagar o python.exe, e quem o prende é a ponte desta cópia, aberta.
    No código antigo: ❌ e FALTA RESOLVER: 1."""
    c = caso(fx_vazio)
    p = c["pasta"]
    preso = p / "auto-bridge" / "tools-bridge" / ".venv" / "Scripts" / "python.exe"
    ponte = _prender(preso, _servidor_py(p))
    try:
        r = desinstalar(p, git_cfg, c["desktop"], c["backups"])
        assert r["codigo"] == 1 and r["ultima"] == REINICIAR, r["saida"]
        f = _aviso_f(r)
        assert f.startswith(AVISO + " (f) o que sobra da auto-bridge: falta reiniciar · o Windows não deixou apagar 1 item(ns)"), f
        assert "python.exe" in f and "a ponte ponte-vazio desta cópia, aberta pelo Claude Desktop" in f, f
        assert not any(x.startswith(ERRO) for x in r["linhas"]) and "FALTA RESOLVER" not in r["saida"], r["saida"]
        assert "Reinicie o Claude Desktop pela bandeja (Sair, e abra de novo) e rode o mesmo comando de novo" in r["saida"]
        assert INSTRUCOES_VZ in r["saida"] and "Não precisa reiniciar" not in r["saida"]
        # a segunda rodada, com a ponte ainda aberta: a mesma coisa
        r2 = desinstalar(p, git_cfg, c["desktop"], c["backups"])
        assert r2["codigo"] == 1 and r2["ultima"] == REINICIAR, r2["saida"]
        assert "falta reiniciar" in _aviso_f(r2) and "feita na rodada anterior" in _etapa(r2, "a")
        assert INSTRUCOES_VZ in r2["saida"] and "Reinicie o Claude Desktop" in r2["saida"]
    finally:
        _fechar(ponte)
    # depois do "reinício": termina, sem pedir outro
    r3 = desinstalar(p, git_cfg, c["desktop"], c["backups"])
    assert r3["codigo"] == 0 and r3["ultima"] == PRONTA, r3["saida"]
    assert SEM_REINICIO_VZ in r3["saida"] and not (p / "auto-bridge").exists()
    assert len(list(c["backups"].iterdir())) == 1


def test_ponte_de_outra_copia_aberta_falta_resolver_sem_pedir_reinicio(caso, git_cfg, fx_vazio, tmp_path):
    """Quem prende tem a linha de comando de uma ponte, mas de outra pasta: não é a desta cópia."""
    c = caso(fx_vazio)
    p = c["pasta"]
    preso = p / "auto-bridge" / "tools-bridge" / ".venv" / "Scripts" / "python.exe"
    outra = _prender(preso, _servidor_py(tmp_path / "outra pasta" / p.name))
    try:
        r = desinstalar(p, git_cfg, c["desktop"], c["backups"])
    finally:
        _fechar(outra)
    assert r["codigo"] == 1 and r["ultima"] == "FALTA RESOLVER: 1", r["saida"]
    assert _etapa(r, "f").startswith(ERRO) and f"outro programa: python.exe (pid " in _etapa(r, "f"), r["saida"]
    assert "desta cópia, aberta" not in _etapa(r, "f") and REINICIAR not in r["saida"]
    assert SEM_REINICIO_VZ in r["saida"]


def test_duas_causas_juntas_a_ponte_e_outro_programa_falta_resolver(caso, git_cfg, fx_vazio):
    """A ponte desta cópia prende o python.exe e outro programa prende um placar: ❌, com as duas ações."""
    c = caso(fx_vazio)
    p = c["pasta"]
    preso = p / "auto-bridge" / "tools-bridge" / ".venv" / "Scripts" / "python.exe"
    placar = p / "auto-bridge" / "bridge-notes" / "placares" / "20261225-000000-abcdef.json"
    placar.parent.mkdir(parents=True, exist_ok=True)
    placar.write_text("{}", encoding="utf-8")
    ponte = _prender(preso, _servidor_py(p))
    outro = _prender(placar)
    try:
        r = desinstalar(p, git_cfg, c["desktop"], c["backups"])
        assert r["codigo"] == 1 and r["ultima"] == "FALTA RESOLVER: 1", r["saida"]
        f = _etapa(r, "f")
        assert f.startswith(ERRO) and "o Windows não deixou apagar 2 item(ns)" in f, f
        assert "a ponte ponte-vazio desta cópia, aberta pelo Claude Desktop" in f and f"outro programa: python.exe (pid " in f, f
        acao = r["linhas"][r["linhas"].index(f) + 1]
        assert "feche o programa que usa a pasta auto-bridge" in acao and "reinicie o Claude Desktop" in acao, acao
        assert REINICIAR not in r["saida"] and "Reinicie o Claude Desktop" in r["saida"]
    finally:
        _fechar(ponte)
        _fechar(outro)


def test_so_conferir_com_a_ponte_aberta_pede_o_reinicio_sem_mudar_nada(caso, git_cfg, fx_vazio):
    c = caso(fx_vazio)
    p = c["pasta"]
    antes, head, desk = _arquivos(p), _git(p, git_cfg, "rev-parse", "HEAD").strip(), c["desktop"].read_bytes()
    ponte = _prender(p / "auto-bridge" / "tools-bridge" / ".venv" / "Scripts" / "python.exe", _servidor_py(p))
    try:
        r = desinstalar(p, git_cfg, c["desktop"], c["backups"], so_conferir=True)
    finally:
        _fechar(ponte)
    assert r["codigo"] == 0 and r["ultima"] == "SÓ CONFERI: nada foi mudado", r["saida"]
    assert f"a ponte ponte-vazio desta cópia está aberta (pid " in _etapa(r, "f"), r["saida"]
    assert "Reinicie o Claude Desktop pela bandeja (Sair, e abra de novo): a ponte ponte-vazio desta cópia ainda está aberta" in r["saida"]
    assert INSTRUCOES_VZ in r["saida"]
    _sem_mudanca(c, git_cfg, antes, head, desk)
    r2 = desinstalar(p, git_cfg, c["desktop"], c["backups"], so_conferir=True)  # fechada: não pede
    assert SEM_REINICIO_VZ in r2["saida"] and "está aberta" not in _etapa(r2, "f"), r2["saida"]


def test_copia_de_seguranca_que_falha_para_sem_mudar_nada(caso, git_cfg, fx_vazio):
    c = caso(fx_vazio)
    p = c["pasta"]
    bloqueio = p.parent / "um arquivo no caminho"
    bloqueio.write_text("x", encoding="utf-8")
    c["backups"] = bloqueio / "uninstall"  # a pasta das cópias não pode ser criada dentro de um arquivo
    antes, head, desk = _arquivos(p), _git(p, git_cfg, "rev-parse", "HEAD").strip(), c["desktop"].read_bytes()
    r = desinstalar(p, git_cfg, c["desktop"], c["backups"])
    assert r["codigo"] == 1 and r["ultima"] == "FALTA RESOLVER: 1", r["saida"]
    assert _etapa(r, "a").startswith(ERRO + " (a) a cópia de segurança: falta") and "nada foi mudado no projeto" in _etapa(r, "a")
    assert not any(f"({x})" in r["saida"] for x in "bcdef")
    assert _arquivos(p) == antes and _git(p, git_cfg, "rev-parse", "HEAD").strip() == head and c["desktop"].read_bytes() == desk


def _matar(proc: subprocess.Popen) -> None:
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, check=False)


def test_para_so_o_observa_desta_copia(caso, git_cfg, fx_vazio, tmp_path):
    c = caso(fx_vazio)
    p = c["pasta"]
    dorme = "import time; time.sleep(120)"
    deste = subprocess.Popen([sys.executable, "-c", dorme, str(p / "auto-bridge" / "tools-bridge" / "observa" / "observa.py")])
    outro = subprocess.Popen([sys.executable, "-c", dorme, str(tmp_path / "outro" / "auto-bridge" / "tools-bridge" / "observa" / "observa.py")])
    try:
        time.sleep(1)
        r = desinstalar(p, git_cfg, c["desktop"], c["backups"])
        assert r["codigo"] == 0 and r["ultima"] == PRONTA, r["saida"]
        assert f"(pid {deste.pid})" in _etapa(r, "b") and str(outro.pid) not in _etapa(r, "b")
        deste.wait(timeout=10)
        assert outro.poll() is None
    finally:
        _matar(deste)
        _matar(outro)


def test_atalho_de_pasta_dentro_da_copia_sai_sem_apagar_o_destino(caso, git_cfg, fx_vazio, tmp_path):
    c = caso(fx_vazio)
    p = c["pasta"]
    fora = tmp_path / "fora do projeto"
    fora.mkdir()
    (fora / "importante.txt").write_text("fica", encoding="utf-8")
    atalho = p / "auto-bridge" / "bridge-notes" / "atalho"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(atalho), str(fora)], capture_output=True, check=True)
    r = desinstalar(p, git_cfg, c["desktop"], c["backups"])
    assert r["codigo"] == 0 and r["ultima"] == PRONTA, r["saida"]
    assert any(x.startswith(AVISO) and "atalho" in x for x in r["linhas"])
    assert (fora / "importante.txt").read_text(encoding="utf-8") == "fica" and not (p / "auto-bridge").exists()


# ── Três acertos achados num projeto real: outro branch, __pycache__/ e o registro de outra pasta ─


def _aviso(r: dict, trecho: str) -> list[str]:
    return [x for x in r["linhas"] if x.startswith(AVISO) and trecho in x]


def test_outro_branch_com_a_auto_bridge_avisa_tambem_no_so_conferir(caso, git_cfg, fx_vazio):
    """A retirada vale só no branch em que a pasta está: um branch de card que ainda tem a auto-bridge
    sai num aviso com o nome e a ação, sem impedir a retirada."""
    c = caso(fx_vazio)
    p = c["pasta"]
    ramo = _git(p, git_cfg, "branch", "--show-current").strip()
    _git(p, git_cfg, "switch", "-q", "-c", "task-1-pagina-nova")
    (p / "pagina.txt").write_text("nova\n", encoding="utf-8")
    _git(p, git_cfg, "add", "pagina.txt")
    _git(p, git_cfg, "commit", "-q", "-m", "pagina")
    _git(p, git_cfg, "switch", "-q", ramo)
    _git(p, git_cfg, "branch", "task-2-sem-nada", "HEAD~1")  # antes da instalação: sem a auto-bridge
    for so_conferir in (True, False):
        r = desinstalar(p, git_cfg, c["desktop"], c["backups"], so_conferir=so_conferir)
        assert r["codigo"] == 0, r["saida"]
        (linha,) = _aviso(r, "outros branches locais ainda têm a auto-bridge")
        assert f"a retirada vale só no branch {ramo}" in linha and linha.endswith(": task-1-pagina-nova"), linha
        acao = r["linhas"][r["linhas"].index(linha) + 1]
        assert "junte ao branch principal o que falta" in acao and "rode o uninstall no principal" in acao
    assert r["ultima"] == PRONTA and not (p / "auto-bridge").exists()
    assert _git(p, git_cfg, "ls-tree", "--name-only", "task-1-pagina-nova", "--", "auto-bridge").strip() == "auto-bridge"


@pytest.mark.parametrize(("onde", "fica"), [("src", True), (".venv/Lib/site-packages/x", False), ("auto-bridge/extra", False)])
def test_linha_pycache_fica_quando_o_projeto_tem_pasta_pycache(caso, git_cfg, fx_vazio, onde, fica):
    """O .gitignore que a instalação criou tem __pycache__/: com uma pasta __pycache__ do projeto (fora da
    auto-bridge, do .venv e do .git), a linha fica, e a saída diz por quê."""
    c = caso(fx_vazio)
    p = c["pasta"]
    pyc = p / Path(onde) / "__pycache__"
    pyc.mkdir(parents=True)
    (pyc / "calc.cpython-312.pyc").write_bytes(b"\x00")
    conferir = desinstalar(p, git_cfg, c["desktop"], c["backups"], so_conferir=True)
    r = desinstalar(p, git_cfg, c["desktop"], c["backups"])
    assert r["codigo"] == 0 and r["ultima"] == PRONTA, r["saida"]
    gi = next(x for x in r["linhas"] if x.startswith(OK + " (d) o .gitignore da raiz"))
    if fica:
        motivo = "fica __pycache__/: o projeto tem a pasta src\\__pycache__, fora da auto-bridge"
        assert motivo in gi and motivo in conferir["saida"], r["saida"]
        assert (p / ".gitignore").read_bytes().replace(b"\r\n", b"\n") == b"__pycache__/\n"
        assert "__pycache__/" not in gi.split("tiradas ")[1].split(";")[0]
        assert _git(p, git_cfg, "status", "--porcelain").strip() == ""  # o cache do projeto segue fora do git
    else:
        assert "fica __pycache__/" not in r["saida"] and not (p / ".gitignore").exists(), r["saida"]


def test_registro_de_outra_pasta_com_o_mesmo_nome_fica(caso, git_cfg, fx_vazio, tmp_path):
    """O mesmo projeto em duas pastas da máquina (o mesmo nome de ponte): tirar uma não tira o registro da
    outra; o uninstall segue e diz qual é."""
    c = caso(fx_vazio, registrado=False)
    p = c["pasta"]
    outra = tmp_path / "outra pasta" / p.name
    c["desktop"].write_text(json.dumps({"mcpServers": {fx_vazio["servidor"]: _entrada(outra), "outro": {"command": "x.exe"}}, "outraChave": 1},
                                       indent=2), encoding="utf-8")  # fmt: skip
    desk = c["desktop"].read_bytes()
    r = desinstalar(p, git_cfg, c["desktop"], c["backups"])
    assert r["codigo"] == 0 and r["ultima"] == PRONTA, r["saida"]
    (linha,) = _aviso(r, "(c) o registro da ponte no Claude Desktop: ficou")
    servidor_py = str(outra / "auto-bridge" / "tools-bridge" / "ponte" / "servidor.py")
    assert servidor_py in linha and "não a desta cópia" in linha, linha
    assert c["desktop"].read_bytes() == desk and not list(c["desktop"].parent.glob("claude_desktop_config.backup_*"))
    assert not (p / "auto-bridge").exists()


# ── O firewall do acesso pela rede (o firewall.ps1 de verdade, com as funções de mentira: nada muda no Windows) ──

FW_FALSO = RAIZ / "tests" / "observa" / "firewall_falso.ps1"
PY_REAL = r"C:\uv\python\cpython-3.14.3-windows-x86_64-none\python.exe"


def _firewall_do_caso(tmp_path: Path, copia: Path, recusar: bool = False) -> tuple[Path, Path, str]:
    pasta, estado = tmp_path / "ab-local", tmp_path / "fw-estado.json"
    pasta.mkdir(parents=True, exist_ok=True)
    estado.write_text(json.dumps({"admin": False, "exe": "", "caminho_real": "", "recusar": recusar, "chamadas": [],
        "rede": {"Indice": 3, "Categoria": 1, "Nome": "Casa"}, "regras": [
            {"Nome": "observa auto-bridge 8790", "Ligada": True, "Entrada": True, "Permite": True, "Protocolo": 6, "Portas": "8790",
             "Programa": "", "Servico": "", "Perfis": 2},
            {"Nome": "observa auto-bridge 8791", "Ligada": True, "Entrada": True, "Permite": True, "Protocolo": 6, "Portas": "8791",
             "Programa": "", "Servico": "", "Perfis": 2},
            {"Nome": "python.exe", "Ligada": False, "Entrada": True, "Permite": False, "Protocolo": 6, "Portas": "*",
             "Programa": PY_REAL, "Servico": "", "Perfis": 2}]}), encoding="utf-8")  # fmt: skip
    (pasta / "firewall-8790.json").write_text(json.dumps({"porta": 8790, "raiz": str(copia), "regra": "observa auto-bridge 8790",
        "criada": True, "programa": PY_REAL, "caminhos": [PY_REAL],
        "desligadas": [{"nome": "python.exe", "programa": PY_REAL, "protocolo": 6, "perfis": 2}]}), encoding="utf-8")  # fmt: skip
    # o de outro projeto, com outro Python: não se toca
    (pasta / "firewall-8791.json").write_text(json.dumps({"porta": 8791, "raiz": r"C:\outro\auto-bridge", "regra": "observa auto-bridge 8791",
        "criada": True, "programa": r"C:\outro\python.exe", "caminhos": [r"C:\outro\python.exe"], "desligadas": []}), encoding="utf-8")  # fmt: skip
    antes = (f"$env:AUTO_BRIDGE_FIREWALL_PASTA = {_ps(pasta)}\n$env:AUTO_BRIDGE_FIREWALL_FALSO = {_ps(FW_FALSO)}\n"
             f"$env:AUTO_BRIDGE_FIREWALL_ESTADO = {_ps(estado)}")  # fmt: skip
    return pasta, estado, antes


def test_o_firewall_que_o_acesso_pela_rede_criou_sai_e_o_python_volta(caso, git_cfg, fx_vazio, tmp_path):
    c = caso(fx_vazio)
    pasta, estado, antes = _firewall_do_caso(tmp_path, c["pasta"] / "auto-bridge")
    r = desinstalar(c["pasta"], git_cfg, c["desktop"], c["backups"], antes=antes)
    assert r["codigo"] == 0 and r["ultima"] == PRONTA, r["saida"]
    assert "(b) o firewall do observa: feito · desfeito: a regra 'observa auto-bridge 8790'; 1 regra(s) que bloqueavam o Python" in r["saida"], r["saida"]
    e = json.loads(estado.read_text(encoding="utf-8-sig"))
    nomes = [x["Nome"] for x in e["regras"]]
    assert "observa auto-bridge 8790" not in nomes and "observa auto-bridge 8791" in nomes, nomes  # a do outro projeto fica
    assert [x["Ligada"] for x in e["regras"] if not x["Permite"]] == [True]  # o Python volta a ser bloqueado
    assert len([x for x in e["chamadas"] if x.startswith("janela ")]) == 1
    assert not (pasta / "firewall-8790.json").exists() and (pasta / "firewall-8791.json").exists()


def test_o_firewall_recusado_diz_o_que_ficou_e_a_desinstalacao_segue(caso, git_cfg, fx_vazio, tmp_path):
    c = caso(fx_vazio)
    pasta, estado, antes = _firewall_do_caso(tmp_path, c["pasta"] / "auto-bridge", recusar=True)
    conferir = desinstalar(c["pasta"], git_cfg, c["desktop"], c["backups"], so_conferir=True, antes=antes)
    assert "(b) o firewall do observa: faria · desfaria, numa janela de administrador do Windows: a regra 'observa auto-bridge 8790'" in conferir["saida"], conferir["saida"]
    r = desinstalar(c["pasta"], git_cfg, c["desktop"], c["backups"], antes=antes)
    assert r["codigo"] == 0 and r["ultima"] == PRONTA, r["saida"]
    linha = next(x for x in r["linhas"] if "(b) o firewall do observa" in x)
    assert linha.startswith(AVISO) and "recusado na janela do Windows; ficou: a regra 'observa auto-bridge 8790'" in linha, linha
    assert "firewall.ps1 desfazer -Raiz" in r["saida"]
    assert len(json.loads(estado.read_text(encoding="utf-8-sig"))["regras"]) == 3 and (pasta / "firewall-8790.json").exists()
