"""update.ps1, testado no Windows PowerShell 5.1.

Todo caso roda em pasta temporária. O projeto é instalado uma vez por sessão pelo install.ps1 -Projeto (com o
iniciar.py de verdade e as peças da máquina, o uv sync, o registrar e o doctor falsos, como no
test_instalar_projeto.py) e "envelhecido" para a 0.5.0: versao_metodo 0.5.0, sem o campo fila, um arquivo da
base mudado, um tirado e uma linha a mais na base do soul.md, tudo num commit. Cada caso copia esse projeto.

O modelo é esta pasta (a versão dela é a nova). A versão nova, a lista do Claude Desktop, o uv sync e o doctor
são falsos (nada de rede, nada de Claude Desktop); o iniciar.py --regerar é o de verdade, rodado pelo Python
destes testes; a troca, a cópia de segurança, o commit e a volta são os de verdade, com o git de verdade e uma
configuração global própria (GIT_CONFIG_GLOBAL), nunca a do dono. A configuração do Claude Desktop é sempre a
de mentira (AUTO_BRIDGE_CONFIG_DESKTOP)."""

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
UPDATE = RAIZ / "update.ps1"
OK, AVISO, ERRO = "✅", "⚠️", "❌"
PRONTA = "ATUALIZAÇÃO PRONTA"
NADA = "NADA A ATUALIZAR"
CONFERI = "SÓ CONFERI: nada foi mudado"
PERGUNTA = "Atualizar agora? (S/N)"
ANTIGA = "0.5.0"


def _versao_da_oficina() -> str:
    return re.search(r"(?m)^versao_metodo:\s*(\S+)", (RAIZ / "bridge.yaml").read_text(encoding="utf-8")).group(1)


NOVA = _versao_da_oficina()
BRANCH = "auto-bridge-" + re.sub(r"[^0-9A-Za-z]+", "-", NOVA)

pytestmark = pytest.mark.skipif(shutil.which("powershell") is None or shutil.which("git") is None,
                                reason="Windows PowerShell 5.1 ou git não encontrado")  # fmt: skip

CABECALHO = r"""
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:GIT_CONFIG_GLOBAL = {gitcfg}
$env:GIT_CONFIG_NOSYSTEM = '1'
$env:AUTO_BRIDGE_CONFIG_DESKTOP = {desktop}
. {update}
$script:Respostas = New-Object System.Collections.ArrayList
$script:Outros = @()
$script:Falhar = @{{}}
$script:Chamadas = New-Object System.Collections.ArrayList
$script:Nova = [pscustomobject]@{{ Versao = {nova}; DaPasta = {nova}; DoOrigin = {nova}; Ref = 'origin/main'; Pull = $false; Texto = 'a da pasta do modelo (falsa nos testes)' }}
$script:TrocaReal = ${{function:Invoke-AtualizacaoTroca}}
function Get-VersaoNova([string]$Modelo) {{ $script:Nova }}
function Get-OutrosProjetos([string]$Copia) {{ $script:Outros }}
function Invoke-AtualizacaoPull([string]$Modelo) {{ [void]$script:Chamadas.Add('pull'); [pscustomobject]@{{ Codigo = 0; Linhas = @() }} }}
function Invoke-AtualizacaoClone([string]$Pasta) {{ throw 'clone real chamado no teste' }}
function Invoke-AtualizacaoRegerar([string]$Copia) {{
    [void]$script:Chamadas.Add('regerar')
    if ($script:Falhar['regerar']) {{
        [IO.File]::AppendAllText("$Copia\bridge-notes\soul.md", "estrago do regerar falso`r`n")
        return [pscustomobject]@{{ Codigo = 1; Linhas = @('ERRO  bridge-notes\soul.md: o marcador base:fim aparece 2 vez(es) (falso)') }}
    }}
    Invoke-Nativo {python} @("$Copia\tools-bridge\iniciar\iniciar.py", '--regerar')
}}
function Invoke-AtualizacaoTroca([string]$Modelo, [string]$Copia, $Lista) {{
    [void]$script:Chamadas.Add('troca')
    if ($script:Falhar['troca']) {{ & $script:TrocaReal $Modelo $Copia (@($Lista) | Select-Object -First 3); throw 'disco cheio (falso)' }}
    & $script:TrocaReal $Modelo $Copia $Lista
}}
function Invoke-AtualizacaoUvSync([string]$Copia) {{
    [void]$script:Chamadas.Add('uv-sync')
    if ($script:Falhar['uv']) {{ return [pscustomobject]@{{ Codigo = 2; Linhas = @('error: failed to remove file python.exe: O arquivo já está sendo usado por outro processo. (os error 32)') }} }}
    [pscustomobject]@{{ Codigo = 0; Linhas = @('Checked 40 packages') }}
}}
function Invoke-AtualizacaoDoctor([string]$Copia) {{
    [void]$script:Chamadas.Add('doctor')
    if ($script:Falhar['doctor']) {{ return [pscustomobject]@{{ Codigo = 1; Linhas = @('❌ a ponte não respondeu (falso)', '   → reinicie') }} }}
    [pscustomobject]@{{ Codigo = 0; Linhas = @('Resumo: 30 ✅ · 0 ⚠️ · 0 ❌') }}
}}
"""

RESPOSTA_FALSA = r"""
function Read-Resposta { if ($script:Respostas.Count -eq 0) { return $null }; $r = $script:Respostas[0]; $script:Respostas.RemoveAt(0); return $r }
"""


# ── Apoio ────────────────────────────────────────────────────────────────────


def _env(git_cfg: Path) -> dict:
    return {**os.environ, "GIT_CONFIG_GLOBAL": str(git_cfg), "GIT_CONFIG_NOSYSTEM": "1"}


def _git(p: Path, git_cfg: Path, *args) -> str:
    return subprocess.run(["git", "-C", str(p), *args], capture_output=True, text=True, encoding="utf-8",
                          env=_env(git_cfg), check=False).stdout  # fmt: skip


def _arquivos(p: Path) -> dict[str, bytes]:
    """Todo arquivo da pasta (fora do .git, do x_backup da cópia, dos __pycache__ e do instalacao.json), com os bytes."""
    saida = {}
    for x in p.rglob("*"):
        rel = x.relative_to(p)
        if not x.is_file() or ".git" in rel.parts or "__pycache__" in rel.parts or rel.as_posix().startswith("auto-bridge/x_backup/"):
            continue
        if rel.as_posix() == "auto-bridge/bridge-notes/instalacao.json":
            continue
        saida[rel.as_posix()] = x.read_bytes()
    return saida


def atualizar(p: Path | str | None, git_cfg: Path, tmp: Path, *, so_conferir=False, sim=False, respostas=(),
              antes="", script: Path = UPDATE, resposta_real=False, entrada: bytes | None = None,
              nova: str = NOVA) -> dict:  # fmt: skip
    """Uma rodada do Invoke-Atualizacao (o script carregado com "."); devolve a saída e o código."""
    desktop = tmp / "desktop" / "claude_desktop_config.json"
    desktop.parent.mkdir(parents=True, exist_ok=True)
    if not desktop.exists():
        desktop.write_text('{"mcpServers": {}}', encoding="utf-8")
    texto = CABECALHO.format(gitcfg=_ps(git_cfg), desktop=_ps(desktop), update=_ps(script), nova=_ps(nova), python=_ps(sys.executable))
    if not resposta_real:
        texto += RESPOSTA_FALSA
    for r in respostas:
        texto += f"[void]$script:Respostas.Add({_ps(r)})\n"
    texto += antes + "\n"
    alvo = "''" if p is None else _ps(p)
    com = "$false" if p is None else "$true"
    texto += f"Invoke-Atualizacao {alvo} {com}{' -SoConferir' if so_conferir else ''}{' -Sim' if sim else ''}\n"
    texto += "'CHAMADAS=' + ($script:Chamadas -join ',')\n'CODIGO=' + $script:CodigoSaida\n"
    caso = tmp / f"caso-{time.time_ns()}.ps1"
    caso.write_bytes(texto.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8-sig"))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(caso)],
                       input=entrada if entrada is not None else b"", capture_output=True, timeout=300, check=False)  # fmt: skip
    saida = r.stdout.decode("utf-8", "replace")
    erro = r.stderr.decode("utf-8", "replace")
    assert "real chamado no teste" not in saida + erro, saida + erro
    linhas = saida.splitlines()
    fim = {k: v for k, _, v in (x.partition("=") for x in linhas if re.match(r"^(CHAMADAS|CODIGO)=", x))}
    assert set(fim) == {"CHAMADAS", "CODIGO"}, saida + erro
    corpo = [x for x in linhas if not re.match(r"^(CHAMADAS|CODIGO)=", x)]
    return {"linhas": corpo, "saida": "\n".join(corpo) + "\n" + erro, "codigo": int(fim["CODIGO"]),
            "chamadas": [c for c in fim["CHAMADAS"].split(",") if c],
            "ultima": next((x for x in reversed(corpo) if x.strip()), "")}  # fmt: skip


def _json(p: Path) -> dict:
    return json.loads((p / "auto-bridge" / "bridge-notes" / "instalacao.json").read_text(encoding="utf-8"))


def _ramo(p: Path, git_cfg: Path) -> str:
    return _git(p, git_cfg, "symbolic-ref", "--short", "HEAD").strip()


# ── O projeto instalado e envelhecido (um por sessão, copiado para cada caso) ─


@pytest.fixture(scope="session")
def git_cfg(tmp_path_factory) -> Path:
    arq = tmp_path_factory.mktemp("gitcfg") / "gitconfig"
    arq.write_text("[user]\n\tname = Teste\n\temail = teste@example.invalid\n[init]\n\tdefaultBranch = main\n"
                   "[core]\n\tautocrlf = false\n", encoding="utf-8")  # fmt: skip
    return arq


def _envelhecer(copia: Path) -> None:
    """A cópia como se viesse da 0.5.0: versão, sem o campo fila, um arquivo da base mudado e outro tirado, e
    uma linha a mais na base do soul.md."""
    yaml = copia / "bridge.yaml"
    dados = yaml.read_bytes()
    dados = re.sub(rb"(?m)^versao_metodo:[ \t]*\S+", b"versao_metodo: " + ANTIGA.encode(), dados, count=1)
    dados = re.sub(rb"(?m)^fila:[^\n]*\n", b"", dados, count=1)
    yaml.write_bytes(dados)
    (copia / "doctor.ps1").write_bytes((copia / "doctor.ps1").read_bytes() + b"# linha da versao antiga\r\n")
    (copia / "docs" / "05-problemas-comuns.md").unlink()
    soul = copia / "bridge-notes" / "soul.md"
    texto = soul.read_bytes().replace(b"<!-- auto-bridge:base:fim -->", b"Linha da base antiga.\r\n<!-- auto-bridge:base:fim -->", 1)
    soul.write_bytes(texto)


@pytest.fixture(scope="session")
def fx_antigo(tmp_path_factory, git_cfg) -> dict:
    """Projeto com código no branch trabalho, instalado e envelhecido para a 0.5.0, git limpo."""
    p = tmp_path_factory.mktemp("antigo") / "Loja do Zé"
    (p / "app").mkdir(parents=True)
    (p / "app" / "calc.py").write_bytes(b"def total(itens):\r\n    return sum(itens)\r\n")
    _git(p, git_cfg, "init", "-q")
    _git(p, git_cfg, "add", "-A")
    _git(p, git_cfg, "commit", "-q", "-m", "inicio")
    _git(p, git_cfg, "switch", "-q", "-c", "trabalho")
    r = rodar(p, git_cfg, valores=f"New-ValoresDoProjeto {_ps(p)} 'Loja do Zé' 'ponte-loja' 'ponte_lj_' 'nunca apagar pedidos' "
                                  "'python -m pytest -q' $true $false $true", iniciar_real=True)  # fmt: skip
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"] + r["stderr"]
    _envelhecer(p / "auto-bridge")
    _git(p, git_cfg, "add", "-A")
    _git(p, git_cfg, "commit", "-q", "-m", "auto-bridge 0.5.0 (envelhecida no teste)")
    assert _git(p, git_cfg, "status", "--porcelain") == ""
    return {"pasta": p}


@pytest.fixture
def caso(tmp_path, fx_antigo, git_cfg):
    """O projeto envelhecido copiado para este caso, com um placar por guardar (registro do método)."""

    def preparar(registros=True) -> Path:
        p = tmp_path / "proj" / fx_antigo["pasta"].name
        shutil.copytree(fx_antigo["pasta"], p, symlinks=True)
        if registros:
            placar = p / "auto-bridge" / "bridge-notes" / "placares" / "20261228-000000-abcdef.json"
            placar.parent.mkdir(parents=True, exist_ok=True)
            placar.write_text("{}", encoding="utf-8")
        return p

    return preparar


def _foto(p: Path, git_cfg: Path) -> dict:
    return {"arquivos": _arquivos(p), "head": _git(p, git_cfg, "rev-parse", "HEAD").strip(), "ramo": _ramo(p, git_cfg),
            "status": _git(p, git_cfg, "status", "--porcelain"),
            "branches": _git(p, git_cfg, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads")}  # fmt: skip


# ── As versões ───────────────────────────────────────────────────────────────


def _ps_avaliar(expressoes: list[str], tmp: Path) -> list[str]:
    texto = f"$ErrorActionPreference = 'Stop'\n[Console]::OutputEncoding = [Text.Encoding]::UTF8\n. {_ps(UPDATE)}\n" + "".join(f"'R=' + ({e})\n" for e in expressoes)
    caso = tmp / f"expr-{time.time_ns()}.ps1"
    caso.write_bytes(texto.replace("\n", "\r\n").encode("utf-8-sig"))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(caso)], capture_output=True, timeout=120, check=False)
    saida = r.stdout.decode("utf-8", "replace")
    res = [x[2:] for x in saida.splitlines() if x.startswith("R=")]
    assert len(res) == len(expressoes), saida + r.stderr.decode("utf-8", "replace")
    return res


def test_versoes_comparadas_por_numeros_e_o_nome_do_branch(tmp_path):
    casos = [("'0.10.0'", "'0.9.0'", "1"), ("'0.9.0'", "'0.10.0'", "-1"), ("'0.6'", "'0.6.0'", "0"), ("'0.5.1'", "'0.5.1'", "0"),
             ("'1.0.0'", "'0.99.99'", "1"), ("'x'", "'0.1.0'", "-1"), ("'0.5.0'", "'0.5.1'", "-1")]  # fmt: skip
    res = _ps_avaliar([f"Compare-Versao {a} {b}" for a, b, _ in casos] + ["Get-NomeDoBranch '0.6.0'", "Get-NomeDoBranch '0.10.1'"], tmp_path)
    assert res[: len(casos)] == [c for _, _, c in casos]
    assert res[len(casos):] == ["auto-bridge-0-6-0", "auto-bridge-0-10-1"]


def _repo_modelo(tmp: Path, git_cfg: Path, versao_origin: str, versao_pasta: str) -> Path:
    """Um modelo de mentira: um origin (repositório nu) com versao_origin e um clone com versao_pasta."""
    origem, trabalho, modelo = tmp / "origem.git", tmp / "trabalho", tmp / "modelo"
    subprocess.run(["git", "init", "-q", "--bare", str(origem)], env=_env(git_cfg), check=True)
    subprocess.run(["git", "clone", "-q", str(origem), str(trabalho)], env=_env(git_cfg), check=True, capture_output=True)
    (trabalho / "bridge.yaml").write_text(f"versao_metodo: {versao_pasta}            # comentário\n", encoding="utf-8")
    _git(trabalho, git_cfg, "add", "-A")
    _git(trabalho, git_cfg, "commit", "-q", "-m", "a")
    _git(trabalho, git_cfg, "push", "-q", "origin", "HEAD:main")
    subprocess.run(["git", "clone", "-q", "-b", "main", str(origem), str(modelo)], env=_env(git_cfg), check=True, capture_output=True)
    if versao_origin != versao_pasta:
        (trabalho / "bridge.yaml").write_text(f"versao_metodo: {versao_origin}\n", encoding="utf-8")
        _git(trabalho, git_cfg, "commit", "-q", "-am", "b")
        _git(trabalho, git_cfg, "push", "-q", "origin", "HEAD:main")
        if (tuple(map(int, versao_pasta.split("."))) > tuple(map(int, versao_origin.split(".")))):
            # a pasta à frente do origin: um commit só local, depois de trazer o do origin
            _git(modelo, git_cfg, "pull", "-q")
            (modelo / "bridge.yaml").write_text(f"versao_metodo: {versao_pasta}\n", encoding="utf-8")
            _git(modelo, git_cfg, "commit", "-q", "-am", "c")
    return modelo


def _versao_nova(modelo: Path, git_cfg: Path, tmp: Path) -> dict:
    texto = (f"$ErrorActionPreference = 'Continue'\n[Console]::OutputEncoding = [Text.Encoding]::UTF8\n$env:GIT_CONFIG_GLOBAL = {_ps(git_cfg)}\n$env:GIT_CONFIG_NOSYSTEM = '1'\n"
             f". {_ps(UPDATE)}\n$n = Get-VersaoNova {_ps(modelo)}\n"
             "'R=' + (ConvertTo-Json -Compress @{ Versao = $n.Versao; DaPasta = $n.DaPasta; DoOrigin = $n.DoOrigin; Pull = $n.Pull; Texto = $n.Texto })\n")  # fmt: skip
    caso = tmp / f"nova-{time.time_ns()}.ps1"
    caso.write_bytes(texto.replace("\n", "\r\n").encode("utf-8-sig"))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(caso)], capture_output=True, timeout=120, check=False)
    saida = r.stdout.decode("utf-8", "replace")
    linha = [x for x in saida.splitlines() if x.startswith("R=")]
    assert linha, saida + r.stderr.decode("utf-8", "replace")
    return json.loads(linha[0][2:])


def test_a_base_deixa_de_fora_o_git_tambem_como_arquivo(tmp_path):
    """Num modelo tirado por git worktree, o .git é um arquivo: fica fora da base, como a pasta .git."""
    m = tmp_path / "modelo worktree"
    (m / "docs").mkdir(parents=True)
    (m / ".git").write_text("gitdir: C:/outro/repositorio/.git/worktrees/x\n", encoding="utf-8")
    (m / "docs" / "a.md").write_text("a\n", encoding="utf-8")
    (m / "doctor.ps1").write_text("b\n", encoding="utf-8")
    caso = tmp_path / "base.ps1"
    caso.write_bytes((f". {_ps(UPDATE)}\r\n'R=' + ((Get-ArquivosDaBase {_ps(m)}) -join '|')\r\n").encode("utf-8-sig"))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(caso)], capture_output=True, timeout=120, check=False)
    linha = [x for x in r.stdout.decode("utf-8", "replace").splitlines() if x.startswith("R=")]
    assert linha == ["R=docs\\a.md|doctor.ps1"], r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")


def test_versao_nova_do_origin_maior_pede_o_pull_so_depois(tmp_path, git_cfg):
    modelo = _repo_modelo(tmp_path, git_cfg, "0.10.0", "0.9.0")
    n = _versao_nova(modelo, git_cfg, tmp_path)
    assert (n["Versao"], n["DaPasta"], n["DoOrigin"], n["Pull"]) == ("0.10.0", "0.9.0", "0.10.0", True), n
    assert "git pull --ff-only, só depois do sim" in n["Texto"]
    assert (modelo / "bridge.yaml").read_text(encoding="utf-8").startswith("versao_metodo: 0.9.0")  # o fetch não muda a pasta


def test_versao_nova_da_pasta_maior_que_a_do_origin_sem_pull(tmp_path, git_cfg):
    n = _versao_nova(_repo_modelo(tmp_path, git_cfg, "0.6.0", "0.7.0"), git_cfg, tmp_path)
    assert (n["Versao"], n["DoOrigin"], n["Pull"]) == ("0.7.0", "0.6.0", False), n
    assert "mais nova que a do GitHub" in n["Texto"]


def test_versao_nova_igual_nos_dois(tmp_path, git_cfg):
    n = _versao_nova(_repo_modelo(tmp_path, git_cfg, "0.6.0", "0.6.0"), git_cfg, tmp_path)
    assert (n["Versao"], n["Pull"]) == ("0.6.0", False) and "a mesma do GitHub" in n["Texto"], n


def test_versao_nova_sem_internet_usa_a_da_pasta_e_diz_isso(tmp_path, git_cfg):
    modelo = _repo_modelo(tmp_path, git_cfg, "0.6.0", "0.6.0")
    _git(modelo, git_cfg, "remote", "set-url", "origin", str(tmp_path / "nao-existe.git"))
    n = _versao_nova(modelo, git_cfg, tmp_path)
    assert (n["Versao"], n["DoOrigin"], n["Pull"]) == ("0.6.0", None, False), n
    assert "sem internet" in n["Texto"]


# ── Conferir, nada a atualizar e recusas ─────────────────────────────────────


def test_so_conferir_mostra_o_plano_e_nao_muda_nada(caso, git_cfg, tmp_path):
    p = caso()
    antes = _foto(p, git_cfg)
    r = atualizar(p, git_cfg, tmp_path, so_conferir=True)
    assert r["codigo"] == 0 and r["ultima"] == CONFERI, r["saida"]
    assert f"Versão: {ANTIGA} hoje → {NOVA}" in r["saida"]
    assert f"Branch: trabalho hoje → {BRANCH}, novo" in r["saida"]
    assert re.search(r"arquivos da base: 1 mudam, 1 entram, \d+ ficam iguais", r["saida"]), r["saida"]
    assert "Campos novos" in r["saida"] and "fila" in r["saida"]
    assert "Não troca (é do projeto)" in r["saida"] and "registros de bridge-notes\\ por guardar (1)" in r["saida"]
    assert PERGUNTA not in r["saida"] and r["chamadas"] == []
    assert _foto(p, git_cfg) == antes
    assert not (p / "auto-bridge" / "bridge-notes" / "instalacao.json").exists() or "atualizacao" not in (p / "auto-bridge" / "bridge-notes" / "instalacao.json").read_text(encoding="utf-8")
    assert not (p / "auto-bridge" / "x_backup" / "update").exists()


@pytest.mark.parametrize("versao", [NOVA, "0.99.0"])
def test_projeto_igual_ou_mais_novo_nada_a_atualizar(caso, git_cfg, tmp_path, versao):
    p = caso()
    yaml = p / "auto-bridge" / "bridge.yaml"
    yaml.write_bytes(re.sub(rb"(?m)^versao_metodo:[ \t]*\S+", b"versao_metodo: " + versao.encode(), yaml.read_bytes(), count=1))
    antes = _foto(p, git_cfg)
    r = atualizar(p, git_cfg, tmp_path, sim=True)
    assert r["codigo"] == 0 and r["ultima"] == NADA, r["saida"]
    assert "já está na versão mais nova" in r["saida"] and r["chamadas"] == []
    assert _foto(p, git_cfg) == antes
    assert _json(p)["tipo"] == "atualizacao" and _json(p)["resultado"] == NADA


def _rodando(p: Path) -> None:
    e = p / "auto-bridge" / "bridge-notes" / "execucoes" / "20261228-090000-aaaaaa" / "estado.json"
    e.parent.mkdir(parents=True)
    e.write_text('{"estado": "rodando"}', encoding="utf-8")


def _solto(p, g):
    _git(p, g, "checkout", "-q", "--detach")


def _merge(p, g):
    (Path(_git(p, g, "rev-parse", "--absolute-git-dir").strip()) / "MERGE_HEAD").write_text(_git(p, g, "rev-parse", "HEAD"), encoding="utf-8")


def _soul(p, g):
    s = p / "auto-bridge" / "bridge-notes" / "soul.md"
    s.write_bytes(s.read_bytes() + b"nota do dono\r\n")


def _yaml(p, g):
    s = p / "auto-bridge" / "bridge.yaml"
    s.write_bytes(s.read_bytes() + b"# comentario por guardar\r\n")


def _base(p, g):
    s = p / "auto-bridge" / "start.ps1"
    s.write_bytes(s.read_bytes() + b"# mudanca por guardar\r\n")


def _branch(p, g):
    _git(p, g, "branch", BRANCH)


@pytest.mark.parametrize("preparo,trecho", [
    (lambda p, g: _rodando(p), "há uma Sprint rodando na ponte ponte-loja"),
    (_solto, "fora de um branch (HEAD solto"),
    (_merge, "há um merge pela metade"),
    (_soul, "auto-bridge/bridge-notes/soul.md"),
    (_yaml, "auto-bridge/bridge.yaml"),
    (_base, "auto-bridge/start.ps1"),
    (_branch, f"o branch {BRANCH} já existe"),
], ids=["lote-rodando", "head-solto", "merge", "soul-por-guardar", "yaml-por-guardar", "base-por-guardar", "branch-existe"])  # fmt: skip
def test_recusa_antes_de_mudar_e_o_sim_nao_passa_por_cima(caso, git_cfg, tmp_path, preparo, trecho):
    p = caso()
    preparo(p, git_cfg)
    antes = _foto(p, git_cfg)
    r = atualizar(p, git_cfg, tmp_path, sim=True)
    assert r["codigo"] == 1 and r["ultima"].startswith("FALTA RESOLVER: "), r["saida"]
    recusa = next(x for x in r["linhas"] if x.startswith(f"{ERRO} recusado:") and trecho in x)
    i = r["linhas"].index(recusa)
    assert "nada foi mudado" in r["linhas"][i + 1], r["saida"]
    assert r["chamadas"] == [] and PERGUNTA not in r["saida"]
    assert _foto(p, git_cfg) == antes
    assert _json(p)["pronto"] == "não"


def test_copia_sem_a_linha_versao_metodo_recusa_antes_e_guarda_o_instalacao_json(caso, git_cfg, tmp_path):
    p = caso()
    yaml = p / "auto-bridge" / "bridge.yaml"
    yaml.write_bytes(re.sub(rb"(?m)^versao_metodo:[^\n]*\n", b"", yaml.read_bytes(), count=1))
    _git(p, git_cfg, "commit", "-q", "-am", "sem a linha da versão")
    resultado = p / "auto-bridge" / "bridge-notes" / "instalacao.json"
    anterior = resultado.read_bytes()
    antes = _foto(p, git_cfg)
    r = atualizar(p, git_cfg, tmp_path, sim=True)
    assert r["codigo"] == 1 and r["ultima"].startswith("FALTA RESOLVER: "), r["saida"]
    recusa = next(x for x in r["linhas"] if x.startswith(f"{ERRO} recusado:") and "não tem a linha versao_metodo" in x)
    acao = r["linhas"][r["linhas"].index(recusa) + 1]
    assert "versao_metodo: 0.0.0" in acao and "projeto:" in acao and "nada foi mudado" in acao, r["saida"]
    assert r["chamadas"] == [] and _foto(p, git_cfg) == antes
    # o instalacao.json de antes (o da instalação) foi para uma pasta da cópia de segurança, só com ele
    pastas = list((p / "auto-bridge" / "x_backup" / "update").iterdir())
    assert len(pastas) == 1 and [x.name for x in pastas[0].iterdir()] == ["instalacao.json"], pastas
    assert (pastas[0] / "instalacao.json").read_bytes() == anterior and b'"tipo": "atualizacao"' not in anterior
    assert _json(p)["resultado"].startswith("FALTA RESOLVER") and "O instalacao.json de antes ficou guardado em" in r["saida"]


def test_recusa_pasta_sem_auto_bridge_o_modelo_e_uma_pasta_que_nao_e_copia(git_cfg, tmp_path):
    vazia = tmp_path / "vazia"
    vazia.mkdir()
    r = atualizar(vazia, git_cfg, tmp_path, sim=True)
    assert r["codigo"] == 1 and "não tem o auto-bridge instalado" in r["saida"], r["saida"]
    r = atualizar(RAIZ, git_cfg, tmp_path, sim=True)
    assert r["codigo"] == 1 and "aponta para o próprio modelo" in r["saida"], r["saida"]
    oficina = tmp_path / "outra" / "auto-bridge"
    oficina.mkdir(parents=True)
    (oficina / "bridge.yaml").write_text('versao_metodo: 0.1.0\nprojeto:\n  nome: "x"\n  pasta: "."\n', encoding="utf-8")
    r = atualizar(oficina.parent, git_cfg, tmp_path, sim=True)
    assert r["codigo"] == 1 and "não é uma cópia instalada num projeto" in r["saida"], r["saida"]
    assert r["chamadas"] == []


def test_pasta_fora_do_git_recusa(caso, git_cfg, tmp_path):
    p = caso()
    (p / ".git").rename(p / ".git-guardado")  # fora do git (a pasta temporária não fica dentro de outro repositório)
    r = atualizar(p, git_cfg, tmp_path, sim=True)
    assert r["codigo"] == 1 and "não está no git" in r["saida"] and r["chamadas"] == [], r["saida"]


def test_trabalho_do_dono_fora_da_copia_so_avisa(caso, git_cfg, tmp_path):
    p = caso()
    (p / "app" / "nota.txt").write_text("rascunho do dono", encoding="utf-8")
    (p / "app" / "calc.py").write_bytes(b"# mudado pelo dono\r\n")
    r = atualizar(p, git_cfg, tmp_path, so_conferir=True)
    assert r["codigo"] == 0 and r["ultima"] == CONFERI, r["saida"]
    aviso = next(x for x in r["linhas"] if x.startswith(AVISO) and "trabalho seu por guardar fora da auto-bridge (2)" in x)
    assert "app/nota.txt" in aviso and "fora do commit" in aviso


# ── A pergunta ───────────────────────────────────────────────────────────────


def test_pergunta_ignora_o_pronto_e_a_linha_vazia_e_so_s_ou_sim_atualiza(caso, git_cfg, tmp_path):
    p = caso()
    antes = _foto(p, git_cfg)
    r = atualizar(p, git_cfg, tmp_path, respostas=["#pronto", "   ", "talvez"])
    assert r["codigo"] == 1 and r["ultima"].startswith('NÃO ATUALIZEI: a resposta foi "talvez"'), r["saida"]
    assert r["saida"].count(PERGUNTA) == 3 and r["chamadas"] == []
    assert _foto(p, git_cfg) == antes
    r = atualizar(p, git_cfg, tmp_path, respostas=["N"])
    assert r["codigo"] == 1 and r["ultima"].startswith('NÃO ATUALIZEI: a resposta foi "N"'), r["saida"]
    assert _foto(p, git_cfg) == antes


def test_pergunta_pelo_terminal_de_verdade_com_o_pronto_do_bloco_colado(caso, git_cfg, tmp_path):
    """A Read-Resposta de verdade, lendo a entrada do processo: o #pronto e a linha vazia não valem."""
    p = caso()
    antes = _foto(p, git_cfg)
    r = atualizar(p, git_cfg, tmp_path, resposta_real=True, entrada=b"#pronto\r\n\r\nnao\r\n")
    assert r["codigo"] == 1 and r["ultima"].startswith('NÃO ATUALIZEI: a resposta foi "nao"'), r["saida"]
    assert r["saida"].count(PERGUNTA) == 3
    assert _foto(p, git_cfg) == antes


def test_sem_terminal_para_responder_nao_atualiza_e_diz_para_usar_o_sim(caso, git_cfg, tmp_path):
    p = caso()
    antes = _foto(p, git_cfg)
    r = atualizar(p, git_cfg, tmp_path, resposta_real=True, entrada=b"#pronto\r\n")
    assert r["codigo"] == 1 and r["ultima"] == "NÃO ATUALIZEI: sem terminal para responder; com o sim dado, rode de novo com -Sim", r["saida"]
    assert r["chamadas"] == [] and _foto(p, git_cfg) == antes


# ── A lista de projetos (na pasta do modelo, sem -Projeto) ───────────────────


def _outros(*itens) -> str:
    linhas = ", ".join(f"[pscustomobject]@{{ servidor = {_ps(s)}; raiz = {_ps(r)}; porta_observa = 8702; rodando = $null }}" for s, r in itens)
    return f"$script:Outros = @({linhas})\n"


def test_lista_sem_o_modelo_e_com_um_so_projeto_ja_oferece(caso, git_cfg, tmp_path):
    p = caso()
    r = atualizar(None, git_cfg, tmp_path, so_conferir=True,
                  antes=_outros(("ponte-autobridge", str(RAIZ)), ("ponte-loja", str(p / "auto-bridge"))))  # fmt: skip
    assert r["codigo"] == 0 and r["ultima"] == CONFERI, r["saida"]
    itens = [x for x in r["linhas"] if re.match(r"^  \d+\. ", x)]
    assert itens == [f"  1. Loja do Zé · {p} · hoje: {ANTIGA} · nova: {NOVA}"], r["saida"]
    assert "Só um projeto: Loja do Zé." in r["saida"] and f"Projeto: Loja do Zé ({p})" in r["saida"]


def test_lista_com_varios_o_dono_digita_o_numero(caso, git_cfg, tmp_path, fx_antigo):
    p = caso()
    q = tmp_path / "proj2" / "Outra Loja"
    shutil.copytree(fx_antigo["pasta"], q, symlinks=True)
    yaml = q / "auto-bridge" / "bridge.yaml"
    yaml.write_bytes(re.sub(rb"(?m)^versao_metodo:[ \t]*\S+", b"versao_metodo: " + NOVA.encode(), yaml.read_bytes(), count=1))
    antes = _foto(p, git_cfg)
    r = atualizar(None, git_cfg, tmp_path, respostas=["#pronto", "7", "1", "n"],
                  antes=_outros(("ponte-outra", str(q / "auto-bridge")), ("ponte-loja", str(p / "auto-bridge"))))  # fmt: skip
    itens = [x for x in r["linhas"] if re.match(r"^  \d+\. ", x)]
    assert itens[0].endswith(f"hoje: {NOVA} · já na mais nova") and itens[1].endswith(f"nova: {NOVA}"), r["saida"]
    assert '"7" não é um número da lista' in r["saida"]
    assert r["ultima"] == NADA, r["saida"]  # o 1 é a Outra Loja, já na mais nova
    r = atualizar(None, git_cfg, tmp_path, respostas=["2", "n"],
                  antes=_outros(("ponte-outra", str(q / "auto-bridge")), ("ponte-loja", str(p / "auto-bridge"))))  # fmt: skip
    assert f"Projeto: Loja do Zé ({p})" in r["saida"] and r["ultima"].startswith("NÃO ATUALIZEI"), r["saida"]
    assert _foto(p, git_cfg) == antes


def test_lista_com_sim_e_sem_projeto_recusa_e_sem_nenhum_tambem(caso, git_cfg, tmp_path):
    p = caso()
    r = atualizar(None, git_cfg, tmp_path, sim=True, antes=_outros(("ponte-loja", str(p / "auto-bridge"))))
    assert r["codigo"] == 1 and "-Sim sem -Projeto" in r["saida"] and r["chamadas"] == [], r["saida"]
    r = atualizar(None, git_cfg, tmp_path)
    assert r["codigo"] == 1 and "nenhum projeto com auto-bridge registrado" in r["saida"], r["saida"]


# ── Dentro de uma cópia: quem trabalha é o update.ps1 do modelo ──────────────


def _modelo_de_mentira(tmp: Path) -> Path:
    m = tmp / "modelo de mentira"
    m.mkdir()
    (m / "update.ps1").write_bytes(("param([string]$Projeto, [switch]$SoConferir, [switch]$Sim)\r\n"
                                    "\"MODELO CHAMADO: $Projeto | $($SoConferir.IsPresent) | $($Sim.IsPresent)\"\r\nexit 0\r\n").encode("utf-8-sig"))  # fmt: skip
    return m


def test_a_copia_chama_o_update_do_modelo_com_o_proprio_projeto(caso, git_cfg, tmp_path):
    p = caso()
    m = _modelo_de_mentira(tmp_path)
    r = atualizar(None, git_cfg, tmp_path, sim=True, script=p / "auto-bridge" / "update.ps1", antes=f"$PastaPadraoDoModelo = {_ps(m)}\n")
    assert r["codigo"] == 0, r["saida"]
    assert f"MODELO CHAMADO: {p} | False | True" in r["saida"]
    assert "quem atualiza é o update.ps1 do modelo" in r["saida"]


def test_a_copia_recusa_modelo_sem_update_e_outro_projeto(caso, git_cfg, tmp_path):
    p = caso()
    m = tmp_path / "modelo velho"
    m.mkdir()
    r = atualizar(None, git_cfg, tmp_path, script=p / "auto-bridge" / "update.ps1", antes=f"$PastaPadraoDoModelo = {_ps(m)}\n")
    assert r["codigo"] == 1 and "de uma versão sem o update.ps1" in r["saida"] and "pull --ff-only" in r["saida"], r["saida"]
    r = atualizar(tmp_path, git_cfg, tmp_path, script=p / "auto-bridge" / "update.ps1", antes=f"$PastaPadraoDoModelo = {_ps(_modelo_de_mentira(tmp_path))}\n")
    assert r["codigo"] == 1 and "cuida só do projeto dela" in r["saida"], r["saida"]


def test_a_copia_sem_a_pasta_do_modelo_baixa_do_endereco_publico(caso, git_cfg, tmp_path):
    p = caso()
    m = tmp_path / "ainda nao existe"
    clone = ("function Invoke-AtualizacaoClone([string]$Pasta) { [void]$script:Chamadas.Add('clone:' + $Pasta); "
             f"New-Item -ItemType Directory -Force $Pasta | Out-Null; Copy-Item {_ps(_modelo_de_mentira(tmp_path) / 'update.ps1')} $Pasta; "
             "[pscustomobject]@{ Codigo = 0; Linhas = @() } }\n")  # fmt: skip
    r = atualizar(None, git_cfg, tmp_path, sim=True, script=p / "auto-bridge" / "update.ps1", antes=f"$PastaPadraoDoModelo = {_ps(m)}\n" + clone)
    assert r["chamadas"] == [f"clone:{m}"] and f"MODELO CHAMADO: {p} | False | True" in r["saida"], r["saida"]


def test_so_conferir_na_copia_sem_a_pasta_do_modelo_nao_baixa_e_diz_o_comando(caso, git_cfg, tmp_path):
    p = caso()
    m = tmp_path / "ainda nao existe"
    clone = "function Invoke-AtualizacaoClone([string]$Pasta) { [void]$script:Chamadas.Add('clone:' + $Pasta); [pscustomobject]@{ Codigo = 0; Linhas = @() } }\n"
    antes = _foto(p, git_cfg)
    r = atualizar(None, git_cfg, tmp_path, so_conferir=True, script=p / "auto-bridge" / "update.ps1", antes=f"$PastaPadraoDoModelo = {_ps(m)}\n" + clone)
    assert r["codigo"] == 1 and r["chamadas"] == [] and not m.exists(), r["saida"]
    recusa = next(x for x in r["linhas"] if x.startswith(f"{ERRO} recusado:") and f"a pasta do modelo ({m}) não existe" in x)
    acao = r["linhas"][r["linhas"].index(recusa) + 1]
    assert f"git clone https://github.com/ricardoshuree/auto-bridge-ai.git '{m}'" in acao and "nada foi mudado" in acao, r["saida"]
    assert "MODELO CHAMADO" not in r["saida"] and _foto(p, git_cfg) == antes


# ── A atualização ────────────────────────────────────────────────────────────


def _registros_e_trabalho(p: Path) -> None:
    """Além do placar novo: o andamento mudado (registro do método) e um rascunho do dono fora da cópia."""
    a = p / "auto-bridge" / "bridge-notes" / "andamento.md"
    a.write_bytes(a.read_bytes() + b"- [ ] item do lote por guardar\r\n")
    (p / "app" / "rascunho.txt").write_text("do dono", encoding="utf-8")


def test_atualiza_num_branch_novo_com_um_commit_so_da_copia(caso, git_cfg, tmp_path):
    p = caso()
    _registros_e_trabalho(p)
    copia = p / "auto-bridge"
    head = _git(p, git_cfg, "rev-parse", "HEAD").strip()
    yaml_antes = (copia / "bridge.yaml").read_bytes()
    notas_antes = {k: v for k, v in _arquivos(copia / "bridge-notes").items() if k not in ("soul.md", "CLAUDE.md", "instalacao.json")}
    soul_antes = (copia / "bridge-notes" / "soul.md").read_bytes()
    resultado_antes = (copia / "bridge-notes" / "instalacao.json").read_bytes()
    r = atualizar(p, git_cfg, tmp_path, respostas=["#pronto", "Sim"])
    assert r["codigo"] == 0 and r["ultima"] == PRONTA, r["saida"]
    assert r["chamadas"] == ["troca", "regerar", "uv-sync", "doctor"], r["chamadas"]
    passos = [re.match(r"^✅ ([^:]+):", x).group(1) for x in r["linhas"] if re.match(r"^✅ [^:]+: (feito|conferida)", x)]
    assert passos[-8:] == ["o branch novo", "a cópia de segurança", "a troca da base", "as instruções (iniciar.py --regerar)",
                           "a linha versao_metodo", "as ferramentas da cópia (uv sync)", "o doctor da cópia", "o commit da atualização"], r["saida"]  # fmt: skip
    # o git: branch novo com um commit por cima do trabalho, que ficou como estava; nada enviado
    assert _ramo(p, git_cfg) == BRANCH
    assert _git(p, git_cfg, "rev-parse", "trabalho").strip() == head
    assert _git(p, git_cfg, "rev-list", "--count", f"{head}..HEAD").strip() == "1"
    assert _git(p, git_cfg, "log", "-1", "--format=%s").strip() == f"auto-bridge: método atualizado da {ANTIGA} para a {NOVA}"
    no_commit = _git(p, git_cfg, "diff", "--name-only", head, "HEAD").split()
    assert no_commit and all(x.startswith("auto-bridge/") for x in no_commit), no_commit
    assert "auto-bridge/doctor.ps1" in no_commit and "auto-bridge/docs/05-problemas-comuns.md" in no_commit
    assert "auto-bridge/bridge-notes/soul.md" in no_commit and "auto-bridge/bridge.yaml" in no_commit
    assert not [x for x in no_commit if x.startswith("auto-bridge/bridge-notes/") and x != "auto-bridge/bridge-notes/soul.md"], no_commit
    pendentes = sorted(x[3:] for x in _git(p, git_cfg, "status", "--porcelain", "--untracked-files=all").splitlines())
    assert pendentes == ["app/rascunho.txt", "auto-bridge/bridge-notes/andamento.md", "auto-bridge/bridge-notes/placares/20261228-000000-abcdef.json"], pendentes
    # os arquivos: a base igual à do modelo; o bridge.yaml só com a versão nova; o bridge-notes igual, fora a base do soul.md
    assert (copia / "doctor.ps1").read_bytes() == (RAIZ / "doctor.ps1").read_bytes()
    assert (copia / "docs" / "05-problemas-comuns.md").read_bytes() == (RAIZ / "docs" / "05-problemas-comuns.md").read_bytes()
    assert (copia / "bridge.yaml").read_bytes() == yaml_antes.replace(f"versao_metodo: {ANTIGA}".encode(), f"versao_metodo: {NOVA}".encode(), 1)
    assert {k: v for k, v in _arquivos(copia / "bridge-notes").items() if k not in ("soul.md", "CLAUDE.md", "instalacao.json")} == notas_antes
    soul = (copia / "bridge-notes" / "soul.md").read_bytes()
    assert b"Linha da base antiga." in soul_antes and b"Linha da base antiga." not in soul
    assert (copia / "tools-bridge" / ".registrado-falso").exists()  # arquivo que não está no modelo fica
    # o resultado
    j = _json(p)
    assert (j["tipo"], j["versao_antes"], j["versao_depois"], j["branch_antes"], j["branch_novo"]) == ("atualizacao", ANTIGA, NOVA, "trabalho", BRANCH)
    assert j["campos_novos"] == ["fila"] and j["instrucoes_mudaram"] is True and j["pronto"] == "sim" and j["resultado"] == PRONTA
    assert [x["chave"] for x in j["passos"]][-8:] == ["branch", "backup", "troca", "regerar", "versao_metodo", "uv", "doctor", "commit"]
    assert Path(j["backup"]).is_dir() and (Path(j["backup"]) / "arquivos" / "doctor.ps1").read_bytes().endswith(b"# linha da versao antiga\r\n")
    assert "cole de novo o conteúdo" in r["saida"] and "Reinicie o Claude Desktop pela bandeja" in r["saida"]
    assert "Os campos novos (fila) estão desligados" in r["saida"] and f"O branch {BRANCH} fica só nesta máquina" in r["saida"]
    assert (Path(j["backup"]) / "instalacao.json").read_bytes() == resultado_antes  # o de antes, guardado antes de ser trocado
    observa = next(x for x in r["linhas"] if "observa desta cópia" in x)
    assert f"na pasta {copia}" in observa and ".\\start.ps1 restart" in observa and "Ctrl+F5" in observa, observa


def test_com_sim_nao_pergunta_e_avisa_o_lote_rodando_noutra_ponte(caso, git_cfg, tmp_path):
    p = caso()
    outros = "$script:Outros = @([pscustomobject]@{ servidor = 'ponte-outra'; raiz = 'C:\\outra\\auto-bridge'; porta_observa = 8703; rodando = '20261228-1' })\n"
    r = atualizar(p, git_cfg, tmp_path, sim=True, antes=outros)
    assert r["codigo"] == 0 and r["ultima"] == PRONTA and PERGUNTA not in r["saida"], r["saida"]
    assert any(x.startswith(AVISO) and "Sprint rodando noutra ponte (ponte-outra" in x for x in r["linhas"]), r["saida"]
    assert "Não reinicie o Claude Desktop ainda" in r["saida"]


def test_a_segunda_rodada_diz_nada_a_atualizar(caso, git_cfg, tmp_path):
    p = caso()
    assert atualizar(p, git_cfg, tmp_path, sim=True)["ultima"] == PRONTA
    r = atualizar(p, git_cfg, tmp_path, sim=True)
    assert r["codigo"] == 0 and r["ultima"] == NADA and r["chamadas"] == [], r["saida"]


def test_o_origin_mais_novo_faz_o_pull_so_depois_do_sim(caso, git_cfg, tmp_path):
    p = caso()
    nova = f"$script:Nova.Pull = $true; $script:Nova.Texto = 'a do GitHub (falsa)'\n"
    r = atualizar(p, git_cfg, tmp_path, respostas=["n"], antes=nova)
    assert r["chamadas"] == [] and "contados depois do git pull" in r["saida"], r["saida"]
    r = atualizar(p, git_cfg, tmp_path, so_conferir=True, antes=nova)
    assert r["chamadas"] == [] and "git pull --ff-only na pasta do modelo" in r["saida"], r["saida"]
    r = atualizar(p, git_cfg, tmp_path, sim=True, antes=nova)
    assert r["codigo"] == 0 and r["chamadas"][0] == "pull" and r["ultima"] == PRONTA, r["saida"]


@pytest.mark.parametrize("passo,trecho", [
    ("troca", "a troca da base"),
    ("regerar", "as instruções (iniciar.py --regerar)"),
    ("uv", "as ferramentas da cópia (uv sync)"),
    ("doctor", "o doctor da cópia"),
])  # fmt: skip
def test_falha_simulada_volta_ao_branch_e_aos_arquivos_de_antes(caso, git_cfg, tmp_path, passo, trecho):
    p = caso()
    _registros_e_trabalho(p)
    antes = _foto(p, git_cfg)
    r = atualizar(p, git_cfg, tmp_path, sim=True, antes=f"$script:Falhar['{passo}'] = $true\n")
    assert r["codigo"] == 1 and r["ultima"].startswith(f'NÃO ATUALIZEI: o passo "{trecho}" falhou'), r["saida"]
    assert r["ultima"].endswith("o projeto voltou ao que era"), r["ultima"]
    falha = next(x for x in r["linhas"] if x.startswith(f"{ERRO} {trecho}: falta"))
    assert falha, r["saida"]
    volta = [x for x in r["linhas"] if x.startswith("   ↩ ")]
    assert "   ↩ de volta ao branch trabalho" in volta and f"   ↩ branch {BRANCH} apagado (não tinha commit)" in volta, r["saida"]
    assert not [x for x in volta if "não deu" in x], volta
    assert _foto(p, git_cfg) == antes
    j = _json(p)
    assert j["pronto"] == "não" and j["versao_depois"] == ANTIGA and j["resultado"] == r["ultima"]
    assert not [x for x in volta if "uv sync" in x], volta  # a troca não mudou as dependências: nada a refazer nelas


def test_falha_no_commit_tambem_volta(caso, git_cfg, tmp_path):
    p = caso()
    _registros_e_trabalho(p)
    antes = _foto(p, git_cfg)
    hook = "function Invoke-AtualizacaoCommit([string]$Proj, $Caminhos, [string]$Mensagem) { $null = Invoke-Nativo 'git' (@('-C', $Proj, 'add', '-A', '--') + @($Caminhos)); [pscustomobject]@{ Codigo = 1; Linhas = @('fatal: commit recusado (falso)') } }\n"
    r = atualizar(p, git_cfg, tmp_path, sim=True, antes=hook)
    assert r["codigo"] == 1 and 'o passo "o commit da atualização" falhou (fatal: commit recusado (falso))' in r["ultima"], r["saida"]
    assert _foto(p, git_cfg) == antes


def test_uv_sync_preso_pela_ponte_diz_que_falta_reiniciar(caso, git_cfg, tmp_path):
    p = caso()
    ponte = "function Get-PontesDaCopia([string]$Copia) { @([pscustomobject]@{ ProcessId = 4242; Name = 'python.exe' }) }\n"
    r = atualizar(p, git_cfg, tmp_path, sim=True, antes="$script:Falhar['uv'] = $true\n" + ponte)
    assert r["codigo"] == 1, r["saida"]
    assert "o python.exe da cópia está preso pela ponte ponte-loja, aberta no Claude Desktop (pid 4242): falta reiniciar o Claude Desktop" in r["ultima"], r["ultima"]


def test_campos_novos_numa_copia_como_a_040(caso, git_cfg, tmp_path):
    p = caso()
    yaml = p / "auto-bridge" / "bridge.yaml"
    dados = yaml.read_bytes()
    for campo in (b"autonomia", b"tester", b"revisor"):
        dados = re.sub(rb"(?m)^" + campo + rb":[^\n]*\n", b"", dados, count=1)
    yaml.write_bytes(dados)
    _git(p, git_cfg, "commit", "-q", "-am", "como a 0.4.0")
    r = atualizar(p, git_cfg, tmp_path, sim=True)
    assert r["ultima"] == PRONTA, r["saida"]
    assert _json(p)["campos_novos"] == ["autonomia", "tester", "revisor", "fila"]
    assert yaml.read_bytes() == dados.replace(f"versao_metodo: {ANTIGA}".encode(), f"versao_metodo: {NOVA}".encode(), 1)


def test_campo_novo_da_rede_numa_copia_de_antes(caso, git_cfg, tmp_path):
    """Uma cópia sem execucao.rede_observa: o campo aparece entre os campos novos (desligado até ligar), e o
    bridge.yaml da cópia não ganha a linha (só a versão muda)."""
    p = caso()
    yaml = p / "auto-bridge" / "bridge.yaml"
    dados = re.sub(rb"(?m)^  rede_observa:[^\n]*\n", b"", yaml.read_bytes(), count=1)
    assert b"rede_observa" not in dados
    yaml.write_bytes(dados)
    _git(p, git_cfg, "commit", "-q", "-am", "antes da rede")
    r = atualizar(p, git_cfg, tmp_path, sim=True)
    assert r["ultima"] == PRONTA, r["saida"]
    assert "execucao.rede_observa" in _json(p)["campos_novos"] and "execucao.rede_observa" in r["saida"]
    assert yaml.read_bytes() == dados.replace(f"versao_metodo: {ANTIGA}".encode(), f"versao_metodo: {NOVA}".encode(), 1)


def test_campos_comentados_do_tester_economico_numa_copia_de_antes(caso, git_cfg, tmp_path):
    """Uma cópia sem as três linhas comentadas do tester mais econômico: os campos aparecem entre os campos novos
    (é deles que o pedido de handoff fala), e o bridge.yaml da cópia não ganha as linhas (só a versão muda)."""
    p = caso()
    yaml = p / "auto-bridge" / "bridge.yaml"
    dados = yaml.read_bytes()
    for campo in (b"suite_completa", b"partes_rapidas", b"pastas_de_registro"):
        dados, n = re.subn(rb"(?m)^  # " + campo + rb":[^\n]*\n", b"", dados, count=1)
        assert n == 1, campo
    yaml.write_bytes(dados)
    _git(p, git_cfg, "commit", "-q", "-am", "antes do tester mais econômico")
    r = atualizar(p, git_cfg, tmp_path, sim=True)
    assert r["ultima"] == PRONTA, r["saida"]
    novos = _json(p)["campos_novos"]
    for campo in ("execucao.suite_completa", "execucao.partes_rapidas", "execucao.pastas_de_registro"):
        assert campo in novos and campo in r["saida"], (campo, novos)
    assert yaml.read_bytes() == dados.replace(f"versao_metodo: {ANTIGA}".encode(), f"versao_metodo: {NOVA}".encode(), 1)


# ── A cópia, a vitrine e o prompt ────────────────────────────────────────────


def test_o_update_vai_na_copia_pelo_iniciar_e_na_lista_do_publicar(fx_antigo):
    assert (fx_antigo["pasta"] / "auto-bridge" / "update.ps1").is_file()
    if (RAIZ / "tools-bridge" / "publicar").is_dir():  # na vitrine (sem o publicar), o update.ps1 existir já diz que foi
        sys.path.insert(0, str(RAIZ / "tools-bridge" / "publicar"))
        import publicar

        assert "update.ps1" in publicar.PODE_SAIR
    assert UPDATE.read_bytes().startswith(b"\xef\xbb\xbf") and b"\r\n" in UPDATE.read_bytes() and b"\n" not in UPDATE.read_bytes().replace(b"\r\n", b"")


def _bloco_do_prompt() -> str:
    texto = (RAIZ / "docs" / "instalacao" / "prompt-de-instalacao.md").read_text(encoding="utf-8")
    return re.search(r"(?ms)^```text\n(.*?)\n```", texto).group(1)


def test_o_prompt_reconhece_o_auto_bridge_instalado_e_tem_as_sete_etapas_da_atualizacao():
    bloco = _bloco_do_prompt()
    assert '"Atualização · etapa N de 7"' in bloco and '"Instalação · etapa N de 8"' in bloco
    etapa2 = bloco.split("ETAPA 2 · ", 1)[1].split("ETAPA 3 · ", 1)[0]
    assert "veja se existe auto-bridge\\bridge.yaml na pasta" in etapa2 and "no lugar das etapas 3 a 8" in etapa2
    atual = bloco.split("\nATUALIZAÇÃO (", 1)[1]
    posicoes = [atual.find(f"ATUALIZAÇÃO · ETAPA {k} · ") for k in range(1, 8)]
    assert all(x >= 0 for x in posicoes) and posicoes == sorted(posicoes) and "ATUALIZAÇÃO · ETAPA 8" not in atual, posicoes
    assert bloco.index("ETAPA 8 · ") < bloco.index("\nATUALIZAÇÃO (")  # a instalação nova segue igual, antes
    for t in ("Espere o meu sim.", "-Projeto $projeto -Sim", '"instrucoes_mudaram"', '"campos_novos"', '"tipo": "atualizacao"',
              "a junção é a tarefa 1 da próxima Sprint", "sem o sim, o branch espera", "Sprint rodando"):  # fmt: skip
        assert t in atual, t


def test_a_etapa_6_da_atualizacao_lembra_de_reiniciar_o_observa():
    """O prompt e o guia ilustrado (a caixa dele é igual ao prompt, conferida em test_instalar_projeto) numa frase."""
    etapa6 = _bloco_do_prompt().split("ATUALIZAÇÃO · ETAPA 6 · ", 1)[1].split("ATUALIZAÇÃO · ETAPA 7 · ", 1)[0]
    frase = next(f for f in etapa6.split(". ") if "observa" in f)
    assert "start.ps1 restart" in frase and "Ctrl+F5" in frase and "tela antiga" in etapa6, etapa6
    guia = (RAIZ / "docs" / "instalacao" / "guia-ilustrado.html").read_text(encoding="utf-8")
    assert etapa6.strip() in guia


def test_o_reinicio_diz_qual_projeto_segura_o_lote_e_que_cada_projeto_tem_o_seu_painel():
    """Etapa 8 da instalação e etapa 6 da atualização: o painel de um projeto não mostra o lote de outro."""
    bloco = _bloco_do_prompt()
    etapa8 = bloco.split("\nETAPA 8 · ", 1)[1].split("\nATUALIZAÇÃO (", 1)[0]
    assert "não está trabalhando em outro projeto (cada projeto tem o seu painel, com o nome no alto da página), sair do Claude Desktop" in etapa8, etapa8
    etapa6 = bloco.split("ATUALIZAÇÃO · ETAPA 6 · ", 1)[1].split("ATUALIZAÇÃO · ETAPA 7 · ", 1)[0]
    frase = etapa6.split("Se o instalacao.json avisar de Sprint rodando noutra ponte, ", 1)[1].split(" Se as ferramentas", 1)[0]
    for parte in ("diga de qual projeto ela é", "só o painel daquele projeto mostra essa Sprint", "o deste já diz terminado",
                  "pela ponte dele", "agende uma volta a esta conversa", "me diga a hora", "Só peça o reinício quando ela terminar."):  # fmt: skip
        assert parte in frase, (parte, frase)
    assert "peça para eu esperar ele terminar antes de reiniciar" not in etapa6
    guia = (RAIZ / "docs" / "instalacao" / "guia-ilustrado.html").read_text(encoding="utf-8")
    assert etapa8.strip() in guia and etapa6.strip() in guia


def test_a_caixa_da_atualizacao_e_powershell_valido_e_so_usa_opcoes_do_update(tmp_path):
    atual = _bloco_do_prompt().split("\nATUALIZAÇÃO (", 1)[1]
    caixa = re.search(r"(?ms)^(\$projeto = .*?^#pronto)$", atual).group(1).replace("<pasta do projeto>", "C:\\projetos\\Gestão d''Água")
    arq = tmp_path / "caixa.ps1"
    arq.write_bytes(caixa.replace("\n", "\r\n").encode("utf-8-sig"))
    script = (f"$e=$null;$t=$null;$a=[System.Management.Automation.Language.Parser]::ParseFile('{arq}',[ref]$t,[ref]$e);'ERROS=' + $e.Count;"
              f"$i=$null;$ti=$null;$ai=[System.Management.Automation.Language.Parser]::ParseFile('{UPDATE}',[ref]$ti,[ref]$i);"
              "'PARAMS=' + (($ai.ParamBlock.Parameters | % { $_.Name.VariablePath.UserPath }) -join ',')")  # fmt: skip
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, check=False)
    linhas = r.stdout.splitlines()
    assert "ERROS=0" in linhas, r.stdout + r.stderr
    params = set(next(x for x in linhas if x.startswith("PARAMS=")).split("=", 1)[1].split(","))
    assert params == {"Projeto", "SoConferir", "Sim", "Andamento"}  # o -Andamento é da aba Update (Sprint 50): a caixa não o usa
    ultima = [x for x in caixa.splitlines() if "update.ps1" in x and "-File" in x][0]
    assert set(re.findall(r"\s-([A-Za-z]+)\b", ultima.split('update.ps1"', 1)[1])) == {"Projeto", "Sim"}
    assert "C:\\project-claude\\auto-bridge-ai" in caixa and "https://github.com/ricardoshuree/auto-bridge-ai.git" in caixa
    texto = UPDATE.read_bytes().decode("utf-8-sig")
    for final in ("'ATUALIZAÇÃO PRONTA'", "'NADA A ATUALIZAR'", "'SÓ CONFERI: nada foi mudado'", '"NÃO ATUALIZEI: ', '"FALTA RESOLVER: '):
        assert final in texto, final
    for campo in ("tipo = 'atualizacao'", "campos_novos =", "instrucoes_mudaram =", "versao_antes =", "branch_novo ="):
        assert campo in texto, campo


def test_o_docs04_comeca_pelo_update_e_o_robocopy_deixa_de_fora_o_mesmo_que_ele():
    texto = (RAIZ / "docs" / "04-atualizar-o-metodo.md").read_text(encoding="utf-8")
    assert texto.index("## O caminho curto: o update.ps1") < texto.index("## Passo 1 · ")
    assert "caminho manual" in texto.split("## Passo 1 · ", 1)[0]
    robocopy = next(x for x in texto.splitlines() if x.startswith("robocopy $modelo $copia"))
    xd, xf = robocopy.split(" /XD ", 1)[1].split(" /XF ", 1)
    script = UPDATE.read_bytes().decode("utf-8-sig")
    for pasta in re.search(r"\$PastasForaDaBase = @\((.*?)\)", script).group(1).replace("'", "").split(", "):
        assert f"(Join-Path $modelo '{pasta}')" in xd, pasta
    arquivos = re.search(r"\$ArquivosForaDaBase = @\((.*?)\)", script).group(1).replace("'", "").split(", ")
    assert ".git" in arquivos  # o .git como arquivo (modelo tirado por git worktree) fica de fora nos dois caminhos
    for arq in arquivos:
        assert f"(Join-Path $modelo '{arq}')" in xf, arq
    assert "__pycache__ .pytest_cache" in robocopy
    guia05 = (RAIZ / "docs" / "05-problemas-comuns.md").read_text(encoding="utf-8")
    assert "## A ponte não responde depois de atualizar" in guia05 and 'Bloco "A ponte não responde depois de atualizar"' in guia05


def test_por_file_as_opcoes_chegam_inteiras_com_espaco_no_caminho(tmp_path):
    """O script de verdade, por -File (como no bloco colado): -Projeto com espaço, -SoConferir e -Sim chegam. O
    modelo é uma pasta de mentira, fora do git (sem git fetch), com os três .ps1 desta pasta."""
    modelo = tmp_path / "modelo de mentira"
    modelo.mkdir()
    for nome in ("install.ps1", "uninstall.ps1", "update.ps1"):
        shutil.copy2(RAIZ / nome, modelo / nome)
    (modelo / "bridge.yaml").write_text('versao_metodo: 9.9.9\nprojeto:\n  nome: "m"\n  pasta: "."\n', encoding="utf-8")
    alvo = tmp_path / "pasta com espaço"
    alvo.mkdir()
    for extra, modo in ((["-SoConferir"], "só conferir (-SoConferir)"), (["-Sim"], "-Sim: sem perguntar")):
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(modelo / "update.ps1"), "-Projeto", str(alvo), *extra],
                           capture_output=True, timeout=120, stdin=subprocess.DEVNULL, check=False)  # fmt: skip
        saida = r.stdout.decode("utf-8", "replace")
        assert r.returncode == 1 and modo in saida, saida + r.stderr.decode("utf-8", "replace")
        assert f"a pasta {alvo} não tem o auto-bridge instalado" in saida and "Projetos com auto-bridge registrados" not in saida, saida


# ── -Andamento: cada passo contado na hora (a aba Update do observa lê) ─────


def _andamento(arq: Path) -> list[dict]:
    return [json.loads(x) for x in arq.read_text(encoding="utf-8").splitlines() if x.strip()]


CHAVES_DA_ATUALIZACAO = ["branch", "backup", "troca", "regerar", "versao_metodo", "uv", "doctor", "commit"]


def test_andamento_conta_cada_passo_ao_comecar_e_ao_terminar(caso, git_cfg, tmp_path):
    p = caso()
    arq = tmp_path / "andamento com espaço" / "update.jsonl"
    arq.parent.mkdir()
    r = atualizar(p, git_cfg, tmp_path, sim=True, antes=f"$ArquivoDoAndamento = {_ps(arq)}\n")
    assert r["codigo"] == 0 and r["ultima"] == PRONTA, r["saida"]
    linhas = _andamento(arq)
    passos = [(x["chave"], x["situacao"]) for x in linhas if x["chave"] in CHAVES_DA_ATUALIZACAO]
    assert passos == [par for c in CHAVES_DA_ATUALIZACAO for par in ((c, "rodando"), (c, "feito"))], passos
    assert linhas[-1]["chave"] == "fim" and linhas[-1]["situacao"] == PRONTA  # com o acento, em UTF-8
    regerar = next(x for x in linhas if x["chave"] == "regerar" and x["situacao"] == "feito")
    assert "mudou" in regerar["detalhe"] and "Instruções" in regerar["detalhe"]
    commit = next(x for x in linhas if x["chave"] == "commit" and x["situacao"] == "feito")
    assert _git(p, git_cfg, "rev-parse", "--short", "HEAD").strip() in commit["detalhe"]
    assert all(re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[-+]\d\d:\d\d$", x["hora"]) for x in linhas), linhas[0]


def test_andamento_da_recusa_traz_a_lista_do_que_falta_guardar(caso, git_cfg, tmp_path):
    p = caso()
    _yaml(p, git_cfg)
    arq = tmp_path / "update.jsonl"
    antes = _foto(p, git_cfg)
    r = atualizar(p, git_cfg, tmp_path, so_conferir=True, antes=f"$ArquivoDoAndamento = {_ps(arq)}\n")
    assert r["codigo"] == 1 and r["ultima"] == "FALTA RESOLVER: 1", r["saida"]
    recusas = [x for x in _andamento(arq) if x["chave"] == "recusa"]
    assert len(recusas) == 1 and recusas[0]["pendentes"] == ["auto-bridge/bridge.yaml"] and "guarde num commit" in recusas[0]["acao"]
    assert _andamento(arq)[-1] == {**_andamento(arq)[-1], "chave": "fim", "situacao": "FALTA RESOLVER: 1"}
    assert _foto(p, git_cfg) == antes


def test_andamento_do_passo_que_falha_e_sem_a_opcao_nada_e_gravado(caso, git_cfg, tmp_path):
    p = caso()
    arq = tmp_path / "update.jsonl"
    r = atualizar(p, git_cfg, tmp_path, sim=True, antes=f"$script:Falhar['uv'] = $true\n$ArquivoDoAndamento = {_ps(arq)}\n")
    assert r["codigo"] == 1, r["saida"]
    linhas = _andamento(arq)
    assert [(x["chave"], x["situacao"]) for x in linhas if x["chave"] == "uv"] == [("uv", "rodando"), ("uv", "falta")]
    assert linhas[-1]["chave"] == "fim" and linhas[-1]["situacao"].startswith("NÃO ATUALIZEI")
    assert not any(x["chave"] == "doctor" for x in linhas)
    antes = set(tmp_path.rglob("*.jsonl"))  # o projeto voltou ao que era: sem a opção, a mesma atualização não grava nada
    assert atualizar(p, git_cfg, tmp_path, sim=True)["ultima"] == PRONTA
    assert set(tmp_path.rglob("*.jsonl")) == antes


def test_a_copia_passa_o_andamento_ao_update_do_modelo(caso, git_cfg, tmp_path):
    p = caso()
    m = tmp_path / "modelo de mentira"
    m.mkdir()
    (m / "update.ps1").write_bytes(("param([string]$Projeto, [switch]$SoConferir, [switch]$Sim, [string]$Andamento)\r\n"
                                    "\"MODELO CHAMADO: $Projeto | $($Sim.IsPresent) | $Andamento\"\r\nexit 0\r\n").encode("utf-8-sig"))  # fmt: skip
    arq = tmp_path / "pasta com espaço" / "update.jsonl"
    r = atualizar(None, git_cfg, tmp_path, sim=True, script=p / "auto-bridge" / "update.ps1",
                  antes=f"$PastaPadraoDoModelo = {_ps(m)}\n$ArquivoDoAndamento = {_ps(arq)}\n")  # fmt: skip
    assert r["codigo"] == 0 and f"MODELO CHAMADO: {p} | True | {arq}" in r["saida"], r["saida"]


def test_a_opcao_andamento_pela_linha_de_comando_nao_se_perde_ao_carregar_o_uninstall(tmp_path):
    """O update.ps1 carrega o uninstall.ps1 e o install.ps1 com ".": o param() deles não pode zerar o -Andamento."""
    arq = tmp_path / "x.jsonl"
    caso_ps = tmp_path / "caso.ps1"
    caso_ps.write_bytes(f". {_ps(UPDATE)} -Andamento {_ps(arq)}\r\n'ANDAMENTO=' + $ArquivoDoAndamento\r\n".encode("utf-8-sig"))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(caso_ps)], capture_output=True, timeout=120, check=False)
    assert f"ANDAMENTO={arq}" in r.stdout.decode("utf-8", "replace"), r.stdout + r.stderr
