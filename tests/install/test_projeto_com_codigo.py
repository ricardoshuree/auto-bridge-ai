"""install.ps1 -Projeto -ComCodigo, testado no Windows PowerShell 5.1.

Usa o mesmo arranjo do test_instalar_projeto.py: as peças da máquina, o uv sync, o registrar.py e o
doctor são falsos; o git é o de verdade, numa pasta temporária, com uma configuração global própria
(GIT_CONFIG_GLOBAL, sem a do sistema): nunca a do dono. A configuração do Claude Desktop é sempre a de
mentira (AUTO_BRIDGE_CONFIG_DESKTOP). Nos casos que conferem o CLAUDE.md e o .gitignore byte a byte, o
iniciar.py roda de verdade."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_instalar_projeto import AVISO, ERRO, _git, _json, _ps, _situacoes, git_global, rodar  # noqa: E402,F401

RAIZ = Path(__file__).resolve().parents[2]
INSTALL = RAIZ / "install.ps1"
sys.path.insert(0, str(RAIZ / "tools-bridge" / "iniciar"))
TEXTO_RECUSA = "projeto com código só instala com -ComCodigo, e falta combinar o roteiro B com o chat"
LINHA_IMPORT = "@auto-bridge/bridge-notes/CLAUDE.md"

pytestmark = pytest.mark.skipif(shutil.which("powershell") is None or shutil.which("git") is None,
                                reason="Windows PowerShell 5.1 ou git não encontrado")  # fmt: skip


def _valores(pasta, *, com_codigo=True, testes="python -m pytest -q") -> str:
    t = testes or ""
    return (f"New-ValoresDoProjeto {_ps(pasta)} 'Loja do Zé' 'ponte-loja' 'ponte_lj_' 'nunca apagar pedidos' "
            f"{_ps(t)} ${'true' if testes is not None else 'false'} $false ${'true' if com_codigo else 'false'}")  # fmt: skip


def _hashes(pasta: Path) -> dict[str, str]:
    """sha256 de todo arquivo da pasta, fora do .git."""
    return {x.relative_to(pasta).as_posix(): hashlib.sha256(x.read_bytes()).hexdigest()
            for x in pasta.rglob("*") if x.is_file() and ".git" not in x.relative_to(pasta).parts}  # fmt: skip


def _projeto(tmp_path: Path, git_global: Path, *, eol: bytes = b"\n", ramo: str | None = "trabalho/cupom",
             git: bool = True, pendente: bool = True) -> Path:  # fmt: skip
    """Projeto pequeno de mentira, com código, testes, CLAUDE.md e .gitignore próprios."""
    p = tmp_path / "Loja do Zé"
    (p / "app").mkdir(parents=True)
    (p / "tests").mkdir()
    (p / "app" / "calc.py").write_bytes(b"def total(itens):" + eol + b"    return sum(itens)" + eol)
    (p / "tests" / "test_calc.py").write_bytes(b"from app.calc import total" + eol + eol + b"def test_total():" + eol +
                                               b"    assert total([1, 2]) == 3" + eol)  # fmt: skip
    (p / "CLAUDE.md").write_bytes("# Regras da loja".encode() + eol + eol + "- nunca apagar pedidos".encode() + eol)
    (p / ".gitignore").write_bytes(b"*.log" + eol + b"dados/" + eol)
    if not git:
        return p
    _git(p, git_global, "init", "-q")
    _git(p, git_global, "add", "-A")
    _git(p, git_global, "commit", "-q", "-m", "inicio")
    if ramo:
        _git(p, git_global, "switch", "-q", "-c", ramo)
        (p / "app" / "cupom.py").write_bytes(b"DESCONTO = 10" + eol)
        _git(p, git_global, "add", "-A")
        _git(p, git_global, "commit", "-q", "-m", "cupom")
    if pendente:
        (p / "app" / "calc.py").write_bytes(b"def total(itens):" + eol + b"    return sum(itens)  # em andamento" + eol)
        (p / "rascunho.txt").write_bytes(b"ideia" + eol)
    return p


def _so_linhas_no_fim(antes: bytes, depois: bytes, eol: bytes, nossas: set[str]) -> None:
    assert depois.startswith(antes), (antes, depois)
    resto = depois[len(antes):]
    assert resto.endswith(eol) and (eol == b"\r\n" or b"\r" not in resto), resto
    assert {x for x in resto.decode().split(eol.decode()) if x} <= nossas, resto


def _commits(p: Path, git_global: Path) -> list[str]:
    return _git(p, git_global, "log", "--format=%s").split("\n")[:-1]


# ── A recusa sem -ComCodigo e o aviso com -ComCodigo numa pasta sem código ───


def test_sem_com_codigo_a_pasta_com_codigo_segue_recusada_com_o_texto_novo_e_nada_muda(tmp_path, git_global):
    p = _projeto(tmp_path, git_global)
    antes, log = _hashes(p), _commits(p, git_global)
    r = rodar(p, git_global, valores=_valores(p, com_codigo=False))
    assert r["ultima"] == "FALTA RESOLVER: 1" and r["chamadas"] == [], r["saida"]
    linha = next(x for x in r["linhas"] if x.startswith(ERRO + " a pasta do projeto"))
    assert TEXTO_RECUSA in linha and "app\\calc.py" in linha
    assert "volte ao chat" in r["linhas"][r["linhas"].index(linha) + 1]
    assert _hashes(p) == antes and _commits(p, git_global) == log and not (p / "auto-bridge").exists()


def test_com_codigo_numa_pasta_sem_codigo_segue_com_aviso(tmp_path, git_global):
    p = tmp_path / "so docs"
    p.mkdir()
    (p / "proposta.docx").write_bytes(b"PK")
    r = rodar(p, git_global, valores=_valores(p))
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"]
    assert any("-ComCodigo numa pasta sem código" in x for x in r["linhas"] if x.startswith(AVISO))
    assert _json(p)["passos"][1]["detalhe"] == "sem código"


# ── O caso principal: ramo próprio, trabalho por guardar, CLAUDE.md em LF e em CRLF ─


@pytest.mark.parametrize("eol", [b"\n", b"\r\n"], ids=["LF", "CRLF"])
def test_com_codigo_instala_no_ramo_atual_sem_tocar_no_que_ja_existia(tmp_path, git_global, eol):
    p = _projeto(tmp_path, git_global, eol=eol)
    antes = _hashes(p)
    bytes_antes = {n: (p / n).read_bytes() for n in ("CLAUDE.md", ".gitignore")}
    status_antes = _git(p, git_global, "status", "--porcelain")
    r = rodar(p, git_global, valores=_valores(p), iniciar_real=True)
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"] + r["stderr"]
    # o ramo: o mesmo, informado; nenhum outro criado
    assert _git(p, git_global, "branch", "--show-current").strip() == "trabalho/cupom"
    assert sorted(_git(p, git_global, "branch", "--format=%(refname:short)").split()) == ["main", "trabalho/cupom"]
    d = _json(p)
    assert "no branch trabalho/cupom" in d["passos"][3]["detalhe"] and "no branch trabalho/cupom" in d["passos"][-1]["detalhe"]
    assert d["passos"][1]["detalhe"].startswith("com código (")
    # o trabalho por guardar: aviso com a lista, fora do commit, ainda por guardar
    aviso = next(x for x in r["linhas"] if x.startswith(AVISO + " trabalho por guardar"))
    assert "app/calc.py" in aviso and "rascunho.txt" in aviso
    arquivos = _git(p, git_global, "show", "--name-only", "--format=", "HEAD").split()
    assert "app/calc.py" not in arquivos and "rascunho.txt" not in arquivos
    assert all(a in ("CLAUDE.md", ".gitignore") or a.startswith("auto-bridge/") for a in arquivos)
    assert _commits(p, git_global) == ["auto-bridge: instalação do método", "cupom", "inicio"]
    status = _git(p, git_global, "status", "--porcelain")
    assert " M app/calc.py" in status and "?? rascunho.txt" in status
    assert set(status_antes.splitlines()) == set(status.splitlines())
    # todo arquivo que já existia: igual; CLAUDE.md e .gitignore só com linhas no fim, no fim de linha deles
    depois = _hashes(p)
    for rel, h in antes.items():
        if rel not in ("CLAUDE.md", ".gitignore"):
            assert depois[rel] == h, rel
    _so_linhas_no_fim(bytes_antes["CLAUDE.md"], (p / "CLAUDE.md").read_bytes(), eol, {LINHA_IMPORT})
    import iniciar

    _so_linhas_no_fim(bytes_antes[".gitignore"], (p / ".gitignore").read_bytes(), eol, set(iniciar.LINHAS_GITIGNORE))
    # os backups do CLAUDE.md e do .gitignore são iguais aos originais e ficam fora do git
    backups = list((p / "auto-bridge" / "x_backup" / "iniciar").iterdir())
    assert sorted(b.read_bytes() for b in backups) == sorted(bytes_antes.values())
    assert not any("x_backup" in a for a in arquivos)


def test_as_linhas_que_o_install_reconhece_sao_as_do_iniciar():
    import iniciar

    texto = INSTALL.read_bytes().decode("utf-8-sig")
    assert f"'CLAUDE.md' = @('{iniciar.LINHA_IMPORT}')" in texto
    for linha in iniciar.LINHAS_GITIGNORE:
        assert f"'{linha}'" in texto, linha


def test_segunda_rodada_com_codigo_so_confere_e_nao_cria_commit(tmp_path, git_global):
    p = _projeto(tmp_path, git_global)
    r = rodar(p, git_global, valores=_valores(p), rodadas=2)
    primeira, segunda = r["rodadas"]
    assert primeira["ultima"] == segunda["ultima"] == "INSTALAÇÃO PRONTA", segunda["saida"]
    assert segunda["chamadas"] == ["registrar", "doctor"]
    assert _situacoes(_json(p))["commit"] == "já estava"
    assert len(_commits(p, git_global)) == 3


@pytest.mark.parametrize("autocrlf", ["false", "true"])
def test_retomada_depois_de_falha_reconhece_as_proprias_linhas_e_conclui(tmp_path, git_global, autocrlf):
    """A primeira rodada para no uv sync com o CLAUDE.md e o .gitignore já com as linhas, sem commit; a
    segunda não confunde essas linhas com mudança do dono (também com autocrlf e o arquivo em CRLF)."""
    p = _projeto(tmp_path, git_global, eol=b"\r\n", pendente=False)
    _git(p, git_global, "config", "core.autocrlf", autocrlf)
    r = rodar(p, git_global, valores=_valores(p), rodadas=2, iniciar_real=True, antes="$script:Falhas['uv'] = 'erro'")
    primeira, segunda = r["rodadas"]
    assert primeira["ultima"].startswith("FALTA RESOLVER"), primeira["saida"]
    assert segunda["ultima"] == "INSTALAÇÃO PRONTA", segunda["saida"] + r["stderr"]
    assert not any("mudanças por guardar" in x for x in segunda["linhas"])
    assert _commits(p, git_global)[0] == "auto-bridge: instalação do método"
    assert _git(p, git_global, "status", "--porcelain").strip() == ""


# ── O que impede antes de gravar ─────────────────────────────────────────────


def _recusa_sem_gravar(p: Path, git_global: Path, trecho: str, **kw) -> dict:
    antes, log = _hashes(p), _commits(p, git_global)
    r = rodar(p, git_global, valores=_valores(p), **kw)
    assert r["ultima"] == "FALTA RESOLVER: 1" and r["chamadas"] == [], r["saida"]
    linha = next(x for x in r["linhas"] if x.startswith(ERRO + " o repositório git do projeto"))
    assert trecho in linha, linha
    acao = r["linhas"][r["linhas"].index(linha) + 1]
    assert "nada foi gravado" in acao
    assert _hashes(p) == antes and _commits(p, git_global) == log and not (p / "auto-bridge").exists()
    assert not (p / "z_quarentena").exists()
    return {"linha": linha, "acao": acao}


def test_claude_md_com_mudanca_por_guardar_para_antes_de_gravar(tmp_path, git_global):
    p = _projeto(tmp_path, git_global)
    with open(p / "CLAUDE.md", "ab") as f:
        f.write(b"- regra nova, ainda sem commit\n")
    r = _recusa_sem_gravar(p, git_global, "o CLAUDE.md da raiz tem mudanças por guardar")
    assert "git add CLAUDE.md" in r["acao"]


def test_gitignore_com_mudanca_ja_no_indice_para_antes_de_gravar(tmp_path, git_global):
    p = _projeto(tmp_path, git_global)
    with open(p / ".gitignore", "ab") as f:
        f.write(b"segredos/\n")
    _git(p, git_global, "add", ".gitignore")
    _recusa_sem_gravar(p, git_global, "o .gitignore da raiz tem mudanças por guardar")


def test_claude_md_do_dono_fora_do_git_tambem_para(tmp_path, git_global):
    p = _projeto(tmp_path, git_global, ramo=None, pendente=False)
    _git(p, git_global, "rm", "-q", "--cached", "CLAUDE.md")
    _git(p, git_global, "commit", "-q", "-m", "tira o CLAUDE.md do git")
    _recusa_sem_gravar(p, git_global, "o CLAUDE.md da raiz tem mudanças por guardar")


# ── Sem -ComCodigo, numa pasta só com documentos e com git: o CLAUDE.md e o .gitignore também param ─


def _docs_com_git(tmp_path: Path, git_global: Path) -> Path:
    """Pasta só com documentos, com git e commit, CLAUDE.md e .gitignore próprios (roteiro A)."""
    p = tmp_path / "Propostas da Loja"
    p.mkdir()
    (p / "proposta.docx").write_bytes(b"PK")
    (p / "CLAUDE.md").write_bytes(b"# Regras das propostas\n\n- sempre em reais\n")
    (p / ".gitignore").write_bytes(b"*.tmp\n")
    _git(p, git_global, "init", "-q")
    _git(p, git_global, "add", "-A")
    _git(p, git_global, "commit", "-q", "-m", "inicio")
    return p


def _recusa_sem_com_codigo(p: Path, git_global: Path, trecho: str) -> dict:
    antes, log = _hashes(p), _commits(p, git_global)
    status = _git(p, git_global, "status", "--porcelain")
    r = rodar(p, git_global, valores=_valores(p, com_codigo=False, testes=None))
    assert r["ultima"] == "FALTA RESOLVER: 1" and r["chamadas"] == [], r["saida"]
    assert any(x.startswith("✅ a pasta do projeto") for x in r["linhas"]), r["saida"]
    linha = next(x for x in r["linhas"] if x.startswith(ERRO + " o repositório git do projeto"))
    assert trecho in linha, linha
    acao = r["linhas"][r["linhas"].index(linha) + 1]
    assert "nada foi gravado" in acao
    assert _hashes(p) == antes and _commits(p, git_global) == log and _git(p, git_global, "status", "--porcelain") == status
    assert not (p / "auto-bridge").exists() and not (p / "z_quarentena").exists()
    return {"linha": linha, "acao": acao}


def test_sem_com_codigo_claude_md_por_guardar_numa_pasta_com_git_para_antes_de_gravar(tmp_path, git_global):
    p = _docs_com_git(tmp_path, git_global)
    with open(p / "CLAUDE.md", "ab") as f:
        f.write(b"- regra nova, ainda sem commit\n")
    r = _recusa_sem_com_codigo(p, git_global, "o CLAUDE.md da raiz tem mudanças por guardar")
    assert "git add CLAUDE.md" in r["acao"]


def test_sem_com_codigo_gitignore_no_indice_para_antes_de_gravar(tmp_path, git_global):
    p = _docs_com_git(tmp_path, git_global)
    with open(p / ".gitignore", "ab") as f:
        f.write(b"segredos/\n")
    _git(p, git_global, "add", ".gitignore")
    _recusa_sem_com_codigo(p, git_global, "o .gitignore da raiz tem mudanças por guardar")


def test_sem_com_codigo_claude_md_do_dono_fora_do_git_tambem_para(tmp_path, git_global):
    p = _docs_com_git(tmp_path, git_global)
    _git(p, git_global, "rm", "-q", "--cached", "CLAUDE.md")
    _git(p, git_global, "commit", "-q", "-m", "tira o CLAUDE.md do git")
    _recusa_sem_com_codigo(p, git_global, "o CLAUDE.md da raiz tem mudanças por guardar")


def test_sem_com_codigo_pasta_com_git_limpa_instala_sem_aviso_de_ramo_nem_de_trabalho(tmp_path, git_global):
    """Sem mudança no CLAUDE.md e no .gitignore, segue como antes: documento novo por guardar não
    para nem vira aviso (isso é do -ComCodigo), e o commit leva só a instalação."""
    p = _docs_com_git(tmp_path, git_global)
    (p / "rascunho.docx").write_bytes(b"PK")
    r = rodar(p, git_global, valores=_valores(p, com_codigo=False, testes=None))
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"]
    assert not any("trabalho por guardar" in x or "HEAD solto" in x for x in r["linhas"]), r["saida"]
    assert _json(p)["passos"][1]["detalhe"] == "sem código"
    assert _commits(p, git_global)[1:] == ["inicio"]
    nomes = set(_git(p, git_global, "show", "--name-only", "--format=", "HEAD").split("\n")) - {""}
    assert "rascunho.docx" not in nomes and "proposta.docx" not in nomes
    assert _git(p, git_global, "status", "--porcelain", "--", "rascunho.docx").startswith("??")


def test_sem_com_codigo_segunda_rodada_reconhece_as_proprias_linhas(tmp_path, git_global):
    """As linhas que a instalação pôs no CLAUDE.md e no .gitignore (já no commit dela) não param a
    segunda rodada."""
    p = _docs_com_git(tmp_path, git_global)
    assert rodar(p, git_global, valores=_valores(p, com_codigo=False, testes=None))["ultima"] == "INSTALAÇÃO PRONTA"
    r = rodar(p, git_global, valores=_valores(p, com_codigo=False, testes=None))
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"]


def _conflito(p: Path, git_global: Path) -> None:
    """Dois ramos que mudam a mesma linha: lado e o ramo atual."""
    _git(p, git_global, "switch", "-q", "-c", "lado")
    (p / "app" / "calc.py").write_text("def total(itens):\n    return 0\n", encoding="utf-8")
    _git(p, git_global, "commit", "-q", "-am", "lado")
    _git(p, git_global, "switch", "-q", "trabalho/cupom")
    (p / "app" / "calc.py").write_text("def total(itens):\n    return 1\n", encoding="utf-8")
    _git(p, git_global, "commit", "-q", "-am", "aqui")


@pytest.mark.parametrize(("operacao", "args", "nome"), [
    ("merge", ("merge", "lado"), "merge"),
    ("rebase", ("rebase", "lado"), "rebase"),
    ("cherry-pick", ("cherry-pick", "lado"), "cherry-pick"),
])  # fmt: skip
def test_operacao_pela_metade_para_antes_de_gravar(tmp_path, git_global, operacao, args, nome):
    p = _projeto(tmp_path, git_global, pendente=False)
    _conflito(p, git_global)
    _git(p, git_global, *args)
    assert "UU app/calc.py" in _git(p, git_global, "status", "--porcelain"), operacao
    r = _recusa_sem_gravar(p, git_global, f"há um {nome} pela metade no git")
    assert f"git {nome} --abort" in r["acao"]


# ── Sem git, worktree, HEAD solto, subpasta, gancho e varredura ──────────────


def test_pasta_com_codigo_sem_git_ganha_git_init_e_o_commit_so_da_instalacao(tmp_path, git_global):
    p = _projeto(tmp_path, git_global, git=False)
    r = rodar(p, git_global, valores=_valores(p))
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"]
    assert any("o código do projeto continua fora do git" in x for x in r["linhas"] if x.startswith(AVISO))
    arquivos = _git(p, git_global, "ls-files").split()
    assert not any(a.startswith(("app/", "tests/")) for a in arquivos)
    assert "?? app/" in _git(p, git_global, "status", "--porcelain")


def test_worktree_com_git_em_arquivo_instala_no_ramo_dele(tmp_path, git_global):
    base = _projeto(tmp_path, git_global, pendente=False)
    _git(base, git_global, "switch", "-q", "main")
    wt = tmp_path / "loja wt"
    _git(base, git_global, "worktree", "add", "-q", str(wt), "trabalho/cupom")
    assert (wt / ".git").is_file()
    r = rodar(wt, git_global, valores=_valores(wt))
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"]
    assert "no branch trabalho/cupom" in _json(wt)["passos"][3]["detalhe"]
    assert _commits(wt, git_global)[0] == "auto-bridge: instalação do método"
    assert _git(base, git_global, "branch", "--show-current").strip() == "main"


def test_head_solto_vira_aviso(tmp_path, git_global):
    p = _projeto(tmp_path, git_global, pendente=False)
    _git(p, git_global, "switch", "-q", "--detach", "HEAD~1")
    r = rodar(p, git_global, valores=_valores(p))
    assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"]
    assert any("HEAD solto" in x for x in r["linhas"] if x.startswith(AVISO))


def test_subpasta_de_outro_repositorio_confere_o_claude_md_da_subpasta(tmp_path, git_global):
    mono = tmp_path / "mono"
    mono.mkdir()
    _git(mono, git_global, "init", "-q")
    p = mono / "loja"
    p.mkdir()
    (p / "main.py").write_text("print(1)\n", encoding="utf-8")
    (p / "CLAUDE.md").write_text("# regras\n", encoding="utf-8")
    _git(mono, git_global, "add", "-A")
    _git(mono, git_global, "commit", "-q", "-m", "c1")
    (p / "CLAUDE.md").write_text("# regras\n- outra\n", encoding="utf-8")
    _recusa_sem_gravar(p, git_global, "o CLAUDE.md da raiz tem mudanças por guardar")


def test_gancho_que_recusa_o_commit_deixa_o_commit_em_falta_com_a_saida(tmp_path, git_global):
    p = _projeto(tmp_path, git_global, pendente=False)
    gancho = p / ".git" / "hooks" / "pre-commit"
    gancho.write_bytes(b"#!/bin/sh\necho 'gancho do projeto: lint falhou'\nexit 1\n")
    r = rodar(p, git_global, valores=_valores(p))
    assert r["ultima"] == "FALTA RESOLVER: 1", r["saida"]
    assert _situacoes(_json(p))["commit"] == "falta"
    assert "gancho do projeto: lint falhou" in r["saida"]
    assert "--no-verify" not in r["saida"] and "--no-verify" not in INSTALL.read_bytes().decode("utf-8-sig")
    assert _commits(p, git_global)[0] == "cupom"


@pytest.mark.parametrize("com_codigo", [False, True])
def test_varredura_no_limite_sem_achar_codigo(tmp_path, git_global, com_codigo):
    p = tmp_path / "muitos"
    (p / "docs").mkdir(parents=True)
    for k in range(40):
        (p / "docs" / f"ata{k:02}.md").write_text("ata", encoding="utf-8")
    antes = sorted(x.name for x in p.rglob("*"))
    r = rodar(p, git_global, valores=_valores(p, com_codigo=com_codigo), antes="$LimiteDaVarredura = 20")
    if com_codigo:
        assert r["ultima"] == "INSTALAÇÃO PRONTA", r["saida"]
        assert "a procura por código parou antes de ver tudo" in _json(p)["passos"][1]["detalhe"]
    else:
        assert r["ultima"] == "FALTA RESOLVER: 1" and r["chamadas"] == [], r["saida"]
        linha = next(x for x in r["linhas"] if x.startswith(ERRO + " a pasta do projeto"))
        assert "mais de 20 itens" in linha and "parou antes de ver tudo" in linha
        assert sorted(x.name for x in p.rglob("*")) == antes


def test_por_file_com_codigo_chega_ao_install(tmp_path):
    """-ComCodigo pelo -File, como a caixa da etapa 5: com o CLAUDE.md por guardar, para antes de gravar."""
    p = tmp_path / "com código"
    (p / "src").mkdir(parents=True)
    (p / "src" / "a.py").write_text("x", encoding="utf-8")
    (p / "CLAUDE.md").write_text("# r\n", encoding="utf-8")
    gitcfg = tmp_path / "gitconfig"
    gitcfg.write_text("[user]\n\tname = T\n\temail = t@example.invalid\n[init]\n\tdefaultBranch = main\n", encoding="utf-8")
    _git(p, gitcfg, "init", "-q")
    script = (f"$env:AUTO_BRIDGE_CONFIG_DESKTOP = {_ps(tmp_path / 'desk.json')}\n$env:GIT_CONFIG_GLOBAL = {_ps(gitcfg)}\n"
              f"$env:GIT_CONFIG_NOSYSTEM = '1'\n$projeto = {_ps(p)}\n"
              f"powershell -NoProfile -ExecutionPolicy Bypass -File {_ps(INSTALL)} -Projeto $projeto -Nome 'X' -Servidor 'ponte-x' "
              "-Prefixo 'ponte_x_' -Regra 'a' -ComCodigo -Testes 'npm test'\n'SAIDA=' + $LASTEXITCODE\n")  # fmt: skip
    caso = tmp_path / "porfile.ps1"
    caso.write_bytes(script.replace("\n", "\r\n").encode("utf-8-sig"))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(caso)],
                       capture_output=True, timeout=120, check=False)  # fmt: skip
    saida = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    assert "a pasta do projeto: feito · com código (fontes: src\\a.py)" in saida, saida
    assert "o CLAUDE.md da raiz tem mudanças por guardar" in saida and "SAIDA=1" in saida
    assert not (p / "auto-bridge").exists()
