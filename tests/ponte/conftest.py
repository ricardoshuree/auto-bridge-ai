"""Testes da ponte: nunca abrir a janela de acompanhamento de verdade, nunca herdar uma
ANTHROPIC_API_KEY do ambiente (o teste da recusa a define de propósito) e nunca ler o bridge.yaml
nem o bridge-notes reais: cada teste usa um auto-bridge temporário (fixture `repo`). O contador de
custo só liga no test_contador.py.

O servidor.py lê o bridge.yaml ao ser importado: aqui ele recebe um bridge.yaml de sessão,
numa pasta temporária, com servidor e prefixo próprios dos testes."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

PASTA_PONTE = Path(__file__).resolve().parents[2] / "tools-bridge" / "ponte"
sys.path.insert(0, str(PASTA_PONTE))

import configuracao  # noqa: E402

SERVIDOR_TESTES = "ponte-testes"
PREFIXO_TESTES = "ponte_teste_"


def escrever_bridge_yaml(raiz: Path, servidor: str = SERVIDOR_TESTES,
                         prefixo: str = PREFIXO_TESTES, pasta: str = ".") -> Path:  # fmt: skip
    """Um auto-bridge mínimo: bridge.yaml e bridge-notes/ vazio."""
    raiz.mkdir(parents=True, exist_ok=True)
    (raiz / "bridge-notes").mkdir(exist_ok=True)
    arq = raiz / "bridge.yaml"
    arq.write_text(
        f'projeto:\n  nome: "testes"\n  pasta: "{pasta}"\n'
        f'mcp:\n  servidor: "{servidor}"\n  prefixo_tools: "{prefixo}"\n',
        encoding="utf-8",
    )
    return arq


# bridge.yaml de sessão, antes de qualquer import do ponte.py ou do servidor.py
_SESSAO = Path(tempfile.mkdtemp(prefix="ponte-testes-"))
os.environ[configuracao.VARIAVEL] = str(escrever_bridge_yaml(_SESSAO / "auto-bridge"))

import ponte  # noqa: E402


@pytest.fixture(autouse=True)
def _sem_janela_e_sem_chave(monkeypatch):
    janelas: list[str] = []
    monkeypatch.setattr(ponte, "abrir_janela", janelas.append)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return janelas


@pytest.fixture(autouse=True)
def _sem_contador(request, monkeypatch):
    """O contador de custo (contador.py) fica desligado nos testes do executor que não são dele: eles
    contam os eventos exatos e usam clientes falsos que não mandam telemetria. O test_contador.py
    usa o contador de verdade."""
    if request.module.__name__.endswith("test_contador"):
        return
    import executor

    monkeypatch.setattr(executor, "abrir_contador", lambda pasta: None)


@pytest.fixture(autouse=True)
def _paginas(monkeypatch):
    """Nunca rodar o start.ps1 de verdade (subiria o observa na porta do projeto): anota e responde."""
    chamadas: list[int] = []

    def falso() -> str:
        chamadas.append(1)
        return "http://127.0.0.1:8799/ (teste)"

    monkeypatch.setattr(ponte, "abrir_pagina", falso)
    return chamadas
