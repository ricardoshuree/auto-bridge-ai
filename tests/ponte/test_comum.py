"""comum.py: o que o iniciar.py e o diagnostico.py (o doctor) usam igual, e as duas diferenças entre
eles que ficaram como eram (os sinais com espaço em volta e as linhas do .gitignore conferidas)."""

from __future__ import annotations

import sys
from pathlib import Path

from conftest import PASTA_PONTE

import comum
import diagnostico

sys.path.insert(0, str(PASTA_PONTE.parent / "iniciar"))
import iniciar  # noqa: E402

YAML = """\
projeto:
  nome: "  <nome com espaços>  "
  pasta: ".."
mcp:
  servidor: "<servidor>"
  prefixo_tools: "ponte_x_"
execucao:
  comando_testes: "pytest"
regras_do_dominio:
  - "uma regra"
  - "<regra do domínio, escrita pelo dono>"
"""


def _yaml(tmp_path: Path) -> Path:
    arq = tmp_path / "bridge.yaml"
    arq.write_text(YAML, encoding="utf-8")
    return arq


def test_achatar():
    assert comum.achatar({"a": {"b": 1, "c": {"d": [1, 2]}}, "e": None}) == {"a.b": 1, "a.c.d": [1, 2], "e": None}


def test_sinais_com_e_sem_aparar(tmp_path):
    arq = _yaml(tmp_path)
    assert comum.sinais_pendentes(arq, aparar=True) == {
        "projeto.nome": "<nome com espaços>",
        "mcp.servidor": "<servidor>",
        "regras_do_dominio": "<regra do domínio, escrita pelo dono>",
    }
    assert list(comum.sinais_pendentes(arq, aparar=False)) == ["mcp.servidor", "regras_do_dominio"]


def test_iniciar_nao_apara_e_o_doctor_apara(tmp_path):
    arq = _yaml(tmp_path)
    assert iniciar.sinais_pendentes(arq) == ["mcp.servidor", "regras_do_dominio"]
    assert list(diagnostico.sinais_pendentes(arq)) == ["projeto.nome", "mcp.servidor", "regras_do_dominio"]


def test_linhas_do_gitignore_e_import():
    assert comum.linha_import("auto-bridge") == iniciar.LINHA_IMPORT == "@auto-bridge/bridge-notes/CLAUDE.md"
    assert iniciar.LINHAS_GITIGNORE == (
        "auto-bridge/tools-bridge/.venv/",
        "auto-bridge/bridge-notes/execucoes/",
        "auto-bridge/tools-bridge/observa/.observa.log",
        "__pycache__/",
        "x_backup/",
        "auto-bridge/bridge-notes/instalacao.json",
    )
    assert comum.linhas_gitignore("sub/ab", conferidas=True) == (
        "sub/ab/tools-bridge/.venv/",
        "sub/ab/bridge-notes/execucoes/",
        "__pycache__/",
        "x_backup/",
    )
    assert comum.INSTRUCOES == iniciar.INSTRUCOES == diagnostico.INSTRUCOES == ("soul.md", "CLAUDE.md")
