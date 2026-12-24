"""Atalhos declarados (tools-bridge/checagens/atalhos.py): repositório git temporário com um marcador
certo, um sem cartão, um em texto que não é comentário e os que ficam de fora (.md, binário, não
versionado). Só lê.

As linhas com o marcador ficam dentro de textos Python (começam com aspas): este arquivo não tem
atalho declarado."""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "checagens"))

import atalhos  # noqa: E402


@pytest.fixture()
def repo(tmp_path) -> Path:
    arquivos = {
        "certo.py": "\n".join(["import os", "", "# shortcut: sem cache por ora · task-3", "x = 1", ""]),
        "sem_cartao.ps1": "\n".join(["Write-Host 'oi'", "  # shortcut: falta o teste do erro", ""]),
        "codigo.py": "\n".join(['MSG = "shortcut: não é comentário · task-9"', 'y = 2  # shortcut: fim de linha · task-8', ""]),  # fmt: skip
        "doc.md": "\n".join(["# shortcut: exemplo no texto · task-1", ""]),
        "web.js": "\n".join(["// shortcut: sem paginação · task-4", "/* shortcut: · task-5 */", ""]),
        "pagina.html": "\n".join(["<!-- shortcut: layout provisório · task-6 -->", ""]),
    }
    for nome, texto in arquivos.items():
        (tmp_path / nome).write_text(texto, encoding="utf-8")
    (tmp_path / "imagem.bin").write_bytes(b"\0\1# shortcut: binario \xb7 task-7\n")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    (tmp_path / "solto.py").write_text("# shortcut: não versionado · task-2\n", encoding="utf-8")
    return tmp_path


def test_lista_os_atalhos_de_comentario_com_arquivo_e_linha(repo):
    achados = {(a.arquivo, a.linha): a for a in atalhos.procurar(repo)}
    assert set(achados) == {("certo.py", 3), ("sem_cartao.ps1", 2), ("web.js", 1), ("web.js", 2), ("pagina.html", 1)}  # fmt: skip
    certo = achados[("certo.py", 3)]
    assert (certo.motivo, certo.cartao, certo.no_formato) == ("sem cache por ora", "task-3", True)
    assert str(certo) == "certo.py:3 · sem cache por ora · cartão task-3"
    html = achados[("pagina.html", 1)]
    assert (html.motivo, html.cartao) == ("layout provisório", "task-6")


def test_sem_cartao_e_sem_motivo_ficam_fora_do_formato(repo):
    achados = {(a.arquivo, a.linha): a for a in atalhos.procurar(repo)}
    sem_cartao = achados[("sem_cartao.ps1", 2)]
    assert (sem_cartao.motivo, sem_cartao.cartao, sem_cartao.no_formato) == ("falta o teste do erro", None, False)  # fmt: skip
    assert "fora do formato (sem cartão)" in str(sem_cartao)
    sem_motivo = achados[("web.js", 2)]
    assert (sem_motivo.motivo, sem_motivo.cartao, sem_motivo.no_formato) == (None, "task-5", False)
    assert "(sem motivo)" in str(sem_motivo)


def test_texto_que_nao_e_comentario_md_binario_e_solto_nao_contam(repo):
    arquivos = {a.arquivo for a in atalhos.procurar(repo)}
    assert not arquivos & {"codigo.py", "doc.md", "imagem.bin", "solto.py"}


@pytest.mark.parametrize(
    ("linha", "esperado"),
    [
        ("# shortcut: a · b", ("a · b", "a", "b")),
        ("    -- shortcut: consulta lenta · task-12", ("consulta lenta · task-12", "consulta lenta", "task-12")),  # fmt: skip
        ("; shortcut:", ("", None, None)),
        ("x = 1  # shortcut: a · b", None),
        ("shortcut: a · b", None),
    ],
)
def test_ler_marcador(linha, esperado):
    assert atalhos.ler_marcador(linha) == esperado


def test_linha_de_comando_so_le(repo, capsys):
    antes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in repo.iterdir() if p.is_file()}
    assert atalhos.main(["--raiz", str(repo)]) == 1
    saida = capsys.readouterr().out
    assert "ATALHO certo.py:3" in saida and "ACHADO sem_cartao.ps1:2" in saida
    assert "Resumo: 5 atalho(s), 2 fora do formato" in saida
    depois = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in repo.iterdir() if p.is_file()}
    assert depois == antes


def test_fora_de_um_repositorio_e_erro_visivel(tmp_path, capsys):
    assert atalhos.main(["--raiz", str(tmp_path)]) == 2
    assert "git ls-files falhou" in capsys.readouterr().out


@pytest.mark.skipif(not (RAIZ / ".git").exists(), reason="só no modelo (a cópia não leva o .git)")
def test_relatorio_e_o_proprio_modelo_sem_atalho_fora_do_formato():
    r = atalhos.relatorio(RAIZ)
    assert r["fora_do_formato"] == 0, r["atalhos"]
