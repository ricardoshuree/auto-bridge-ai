"""Os testes do observa nunca leem o firewall de verdade: a leitura (observa.ler_firewall, só leitura, mas lenta e
deste computador) é trocada por uma resposta fixa. O teste que precisa de outra resposta troca de novo. E nenhum
pede a liberação de verdade (sem_janela_de_administrador).

Nem a internet nem os outros projetos deste computador: a consulta da versão publicada da aba Update
(atualizacao.baixar) responde uma versão de mentira, sem sair da máquina, e a leitura das Sprints rodando
(atualizacao.sprints_rodando, que leria o registro do Claude Desktop) devolve a lista vazia."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools-bridge" / "observa"))

import atualizacao  # noqa: E402
import observa  # noqa: E402


@pytest.fixture(autouse=True)
def firewall_simulado(monkeypatch):
    lidos: list = []

    def ler(porta: int, pid: int) -> dict:
        lidos.append(porta)
        return {"situacao": "liberado", "por": "porta"}

    monkeypatch.setattr(observa, "ler_firewall", ler)
    return lidos


@pytest.fixture(autouse=True)
def sem_janela_de_administrador(monkeypatch):
    """Nenhum teste pede a liberação do firewall de verdade: sem o firewall de mentira (AUTO_BRIDGE_FIREWALL_FALSO),
    o pedido falha o teste."""
    import firewall

    original = firewall.pedir

    def pedir(*a, **k):
        import os

        assert os.environ.get("AUTO_BRIDGE_FIREWALL_FALSO"), "um teste tentou abrir a janela de administrador de verdade"
        return original(*a, **k)

    monkeypatch.setattr(firewall, "pedir", pedir)


@pytest.fixture(autouse=True)
def sem_internet_nem_outros_projetos(monkeypatch):
    pedidos: list = []

    def baixar(arquivo: str) -> str:
        pedidos.append(arquivo)
        return "versao_metodo: 0.0.1\n" if arquivo == "bridge.yaml" else "## Novidades\n"

    monkeypatch.setattr(atualizacao, "baixar", baixar)
    monkeypatch.setattr(atualizacao, "sprints_rodando", lambda propria=None, **k: [])
    return pedidos
