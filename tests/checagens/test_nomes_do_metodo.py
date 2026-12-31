"""Os nomes do método nos textos que se publicam: nenhum nome antigo fora das exceções.

Os nomes mudaram para os do Scrum (Portão → Gate, Lote → Sprint, Card → Item do Backlog, Onda → Release,
Placar → Métricas, Dono → Product Owner; o quadro está no docs/04-atualizar-o-metodo.md, seção "Nomes que
mudaram"). Este teste varre o método (knowledge-bridge, fora de origens), os modelos (templates), os guias
(docs/01 a docs/05 e docs/instalacao), os dois README (fora da seção das Novidades, que é histórico) e os dois desenhos
do ciclo, e falha se achar um nome antigo fora da lista curta de exceções abaixo, cada uma com o seu motivo.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def _arquivos() -> list[Path]:
    kb = [p for p in sorted((RAIZ / "knowledge-bridge").rglob("*.md")) if "origens" not in p.parts]
    tpl = [RAIZ / "templates" / n for n in ("CLAUDE.md", "soul.md", "bridge.yaml")]
    docs = sorted((RAIZ / "docs").glob("0[1-5]-*.md")) + sorted((RAIZ / "docs" / "instalacao").glob("*.*"))
    resto = [RAIZ / "README.md", RAIZ / "README.en.md", RAIZ / "docs" / "imagens" / "ciclo.svg",
             RAIZ / "docs" / "imagens" / "ciclo.en.svg",
             RAIZ / "docs" / "telas" / "terminal.svg", RAIZ / "docs" / "telas" / "terminal.html"]  # fmt: skip (a tela de exemplo dos README)
    return kb + tpl + docs + resto


# Os nomes antigos, em português (todos os arquivos) e em inglês (só os arquivos em inglês; "card" já está no primeiro).
ANTIGOS_PT = re.compile(r"\b(port[ãa]o|port[õo]es|lotes?|cards?|ondas?|placar(?:es)?|donos?)\b", re.IGNORECASE)
ANTIGOS_EN = re.compile(r"\b(batch(?:es)?|waves?|scoreboards?|owners?)\b", re.IGNORECASE)

# Exceções: o trecho que casa é tirado da linha antes da busca. Cada uma com o motivo.
EXCECOES: list[tuple[str, str]] = [
    (r"`[^`\n]*`", "código, campo, caminho, ferramenta ou formato entre crases: o programa lê o nome como está"),
    (r"\b(?:Card|card):", "a linha Card do bilhete e o \"card:\" da tarefa: o molde e a ponte leem esse campo"),
    (r"\b[Ll]inha Card\b", "a linha Card do bilhete, pelo nome do campo"),
    (r"[\w.-]+(?:\\[\w.<>*-]+)+\\?", "caminho de pasta ou arquivo: o nome da pasta não muda"),
    (r"Fase: F · Lote: L|Onda: N · Lote: L|REGRAS DO LOTE|Fase/Lote",
     "o formato antigo do bilhete, que segue valendo"),  # fmt: skip
    (r"\bItens do lote atual\b", "a seção antiga do andamento, que a ponte ainda lê"),
    (r'"lote"|"Onda 2"', "campo e valor gravados nos arquivos de dados (a etapa gravada diz Onda)"),
    (r"escrita pelo dono", "o marcador da regra do domínio, que o iniciar.py procura no bridge.yaml"),
    (r"o dono do projeto|the owner of the project", "explica quem é o Product Owner"),
    (r"Product Owners?", "o nome novo"),
    (r"<dono>", "o dono da conta no GitHub, num exemplo de endereço"),
    (r"--card\b", "variável de cor do CSS"),
    (r"'placar'", "o nome da ferramenta da ponte, numa lista de comandos"),
    (r"o antigo card|formerly card", "histórico: conta o nome de antes"),
]
_RX_EXCECOES = re.compile("|".join(f"(?:{rx})" for rx, _ in EXCECOES))


def _sem_novidades(t: str) -> str:
    """Tira só a seção das Novidades (histórico), até o próximo título de mesmo nível ("## "), e mantém o resto.

    As linhas tiradas viram linhas vazias, para o número da linha no achado seguir o do arquivo."""
    m = re.search(r"^## (?:Novidades|What's new)\b.*$", t, re.MULTILINE)
    if not m:
        return t
    fim = re.search(r"^## ", t[m.end() :], re.MULTILINE)
    j = m.end() + fim.start() if fim else len(t)
    return t[: m.start()] + "\n" * t[m.start() : j].count("\n") + t[j:]


def _texto_vigente(p: Path) -> str:
    t = p.read_text(encoding="utf-8")
    if p.name.startswith("README"):
        t = _sem_novidades(t)
    if p.name == "04-atualizar-o-metodo.md":
        # As Novidades publicadas (histórico) e o quadro "Nomes que mudaram" (conta os nomes de antes).
        i, j = t.find("## Nomes que mudaram"), t.find("## Uma cópia antiga com")
        assert 0 < i < j, "docs/04 sem as seções que este teste espera"
        t = t[:i] + t[j:]
    return t


def _achados() -> list[str]:
    achados = []
    for p in _arquivos():
        antigos = [ANTIGOS_PT] + ([ANTIGOS_EN] if ".en." in p.name else [])
        for n, linha in enumerate(_texto_vigente(p).splitlines(), 1):
            limpa = _RX_EXCECOES.sub(" ", linha)
            for rx in antigos:
                for m in rx.finditer(limpa):
                    achados.append(f"{p.relative_to(RAIZ)}:{n}: {m.group(1)!r} em {linha.strip()[:120]!r}")
    return achados


def test_os_arquivos_varridos_existem():
    faltam = [str(p.relative_to(RAIZ)) for p in _arquivos() if not p.is_file()]
    assert not faltam, faltam
    assert len(_arquivos()) > 25


def test_nenhum_nome_antigo_fora_das_excecoes():
    achados = _achados()
    assert not achados, "nome antigo fora das exceções:\n" + "\n".join(achados)


def test_a_varredura_acha_um_nome_antigo_quando_ele_aparece(tmp_path, monkeypatch):
    """O teste não passa por engano: um arquivo com nome antigo dá achado, e a exceção tira só o seu trecho."""
    a = tmp_path / "a.md"
    a.write_text("O lote fecha no portão 3.\nA linha `Lote: 2` e a linha Card: TASK-1.\n", encoding="utf-8")
    e = tmp_path / "b.en.md"
    e.write_text("Each batch has a card; the Product Owner says yes.\n", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "_arquivos", lambda: [a, e], raising=True)
    monkeypatch.setattr(sys.modules[__name__], "RAIZ", tmp_path, raising=True)
    achados = _achados()
    assert len(achados) == 4, achados
    assert any("'lote'" in x for x in achados) and any("'portão'" in x for x in achados)
    assert any("'batch'" in x for x in achados) and any("'card'" in x for x in achados)


def test_o_readme_e_lido_depois_das_novidades(tmp_path, monkeypatch):
    """Só a seção das Novidades sai da varredura: o que vem depois dela (Limites de hoje, Licença) é lido."""
    r = tmp_path / "README.md"
    r.write_text(
        "# Título\n\nA Sprint fecha.\n\n## Novidades\n\n### Da 0.5 para a 0.6\n\n- O lote antigo.\n\n"
        "## Limites de hoje\n\n- Um lote por vez.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(sys.modules[__name__], "_arquivos", lambda: [r], raising=True)
    monkeypatch.setattr(sys.modules[__name__], "RAIZ", tmp_path, raising=True)
    achados = _achados()
    assert achados == ["README.md:13: 'lote' em '- Um lote por vez.'"], achados


def test_cada_excecao_tem_motivo():
    assert all(rx and len(motivo) > 10 for rx, motivo in EXCECOES)
