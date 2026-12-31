"""Os testes do observa nunca leem o firewall de verdade: a leitura (observa.ler_firewall, só leitura, mas lenta e
deste computador) é trocada por uma resposta fixa. O teste que precisa de outra resposta troca de novo."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools-bridge" / "observa"))

import observa  # noqa: E402


@pytest.fixture(autouse=True)
def firewall_simulado(monkeypatch):
    lidos: list = []

    def ler(porta: int, pid: int) -> dict:
        lidos.append(porta)
        return {"situacao": "liberado", "por": "porta"}

    monkeypatch.setattr(observa, "ler_firewall", ler)
    return lidos
