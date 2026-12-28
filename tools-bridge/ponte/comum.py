r"""
tools-bridge/ponte/comum.py — o que o iniciar.py e o diagnostico.py (o doctor) usam igual.

Antes, cada um tinha a sua cópia. Aqui ficam:
  - achatar: o bridge.yaml lido vira um dicionário de uma camada (projeto.nome, mcp.prefixo_tools…);
  - sinais_pendentes: os campos que ainda têm valor-modelo entre <sinais>;
  - a linha de import do CLAUDE.md da raiz do projeto e as linhas do método no .gitignore da raiz,
    com a pasta da cópia vista da raiz do projeto ("auto-bridge" no iniciar; a de verdade no doctor);
  - os nomes das instruções geradas (soul.md e CLAUDE.md).

Onde os dois se comportavam diferente, cada um continua como era, pelo parâmetro:
  - sinais_pendentes(aparar=False) é o do iniciar: o valor tem de começar com "<" e terminar com ">"
    sem espaço em volta; aparar=True é o do doctor, que tira os espaços antes de olhar;
  - linhas_gitignore(pasta) são as seis que o iniciar grava; linhas_gitignore(pasta, conferidas=True)
    são as quatro que o doctor confere (o log do observa e o instalacao.json ficam de fora da conferência).

Só usa o que os dois já pedem (Python e o yaml do .venv): o doctor e o iniciar rodam antes de o ambiente
estar completo. Nada aqui grava arquivo.
"""

from __future__ import annotations

from pathlib import Path

import yaml

INSTRUCOES = ("soul.md", "CLAUDE.md")  # bridge-notes\ da cópia, geradas de templates\

_LINHA_IMPORT = "@{pasta}/bridge-notes/CLAUDE.md"

# (linha, o doctor confere): o iniciar grava todas; o doctor confere as marcadas.
_LINHAS_GITIGNORE = (
    ("{pasta}/tools-bridge/.venv/", True),
    ("{pasta}/bridge-notes/execucoes/", True),
    ("{pasta}/tools-bridge/observa/.observa.log", False),  # o log do start.ps1
    ("__pycache__/", True),
    ("x_backup/", True),
    ("{pasta}/bridge-notes/instalacao.json", False),  # o resultado do install.ps1 -Projeto
)


def linha_import(pasta: str) -> str:
    """A linha do CLAUDE.md da raiz do projeto que traz as regras geradas da cópia."""
    return _LINHA_IMPORT.format(pasta=pasta)


def linhas_gitignore(pasta: str, conferidas: bool = False) -> tuple[str, ...]:
    """As linhas do método no .gitignore da raiz, na ordem em que o iniciar grava; com
    conferidas=True, só as que o doctor confere."""
    return tuple(linha.format(pasta=pasta) for linha, doctor in _LINHAS_GITIGNORE if doctor or not conferidas)


def achatar(dados, prefixo: str = "") -> dict[str, object]:
    """{"projeto": {"nome": "x"}} → {"projeto.nome": "x"}; lista e valor simples ficam como estão."""
    planos: dict[str, object] = {}
    if isinstance(dados, dict):
        for k, v in dados.items():
            planos.update(achatar(v, f"{prefixo}{k}."))
    else:
        planos[prefixo[:-1]] = dados
    return planos


def _e_sinal(item, aparar: bool) -> bool:
    if not isinstance(item, str):
        return False
    texto = item.strip() if aparar else item
    return texto.startswith("<") and texto.endswith(">")


def sinais_pendentes(arquivo: Path, aparar: bool) -> dict[str, str]:
    """Campos do bridge.yaml com valor-modelo entre <sinais> (campo → o primeiro valor-modelo, sem
    os espaços em volta), na ordem do arquivo. Numa lista, basta um item com sinal."""
    dados = yaml.safe_load(Path(arquivo).read_text(encoding="utf-8")) or {}
    pendentes: dict[str, str] = {}
    for campo, valor in achatar(dados).items():
        for item in valor if isinstance(valor, list) else [valor]:
            if _e_sinal(item, aparar):
                pendentes[campo] = item.strip()
                break
    return pendentes
