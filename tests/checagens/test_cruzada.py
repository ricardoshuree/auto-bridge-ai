"""Checagem cruzada (tools-bridge/checagens/cruzada.py): os pares da amostra passam; itens fora
da tabela, requisitos fora do DET e bilhetes de volta incompletos dão achados com a linha. Só lê."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "checagens"))

import cruzada  # noqa: E402
import molde  # noqa: E402

DADOS = Path(__file__).resolve().parent / "dados"
AMOSTRA = DADOS / "ponte_amostra.md"


@pytest.fixture()
def raiz(tmp_path) -> Path:
    """Raiz de projeto com o DET de amostra no caminho que os bilhetes citam."""
    det = tmp_path / "docs" / "plano" / "requisitos.md"
    det.parent.mkdir(parents=True)
    shutil.copyfile(DADOS / "det_amostra.md", det)
    return tmp_path


def _todos() -> list[molde.Bilhete]:
    return molde.bilhetes(AMOSTRA.read_text(encoding="utf-8"))


def _do_chat(etapa: str, lote: str) -> molde.Bilhete:
    for b in _todos():
        el = b.etapa_lote()
        if b.ida and el and el[:2] == (etapa, lote):
            return b
    raise AssertionError(f"amostra sem o bilhete do chat {etapa} lote {lote}")


def _par(etapa: str, lote: str) -> str:
    """O texto do bilhete do chat e o da volta do mesmo lote, como no ponte.md."""
    chat = _do_chat(etapa, lote)
    volta = cruzada.volta_do_lote(_todos(), chat)
    partes = ["\n".join(chat.linhas)] + (["\n".join(volta.linhas)] if volta else [])
    return "\n\n---\n\n".join(partes) + "\n"


@pytest.mark.parametrize(("etapa", "lote", "tem_volta"), [("Fase 21", "3", True), ("Fase 22", "1", True), ("Fase 22", "2", False)])  # fmt: skip
def test_pares_da_amostra_passam(raiz, etapa, lote, tem_volta):
    r = cruzada.conferir_texto(_par(etapa, lote), raiz)
    assert r["achados"] == [], [str(a) for a in r["achados"]]
    assert (r["volta"] is not None) == tem_volta


def test_amostra_inteira_le_o_ultimo_bilhete_do_chat(raiz):
    r = cruzada.conferir_texto(AMOSTRA.read_text(encoding="utf-8"), raiz)
    assert "Fase 22 · Sprint 2" in r["bilhete"] and r["volta"] is None and r["achados"] == []


def test_tabela_e_requisitos_lidos_do_bilhete_da_amostra():
    b = _do_chat("Fase 22", "2")
    tabela = {req: itens for req, itens, _ in cruzada.tabela_cruzada(b)}
    assert tabela["RQ-5 conferências"] == [2, 3, 4, 7]
    assert sorted({n for itens in tabela.values() for n in itens}) == list(range(1, 9))
    reqs = {n: texto for n, texto, _ in cruzada.requisitos_dos_itens(b)}
    assert reqs[5] == "RQ-7, RQ-8"
    assert reqs[8] == "critério da fase 22 (DET §4)"
    assert cruzada.caminho_do_det(b)[0] == "docs\\plano\\requisitos.md"


def test_referencias_com_faixa_e_secao():
    assert cruzada.referencias("RQ-5 a RQ-8") == ([], ["RQ-5", "RQ-6", "RQ-7", "RQ-8"])
    assert cruzada.referencias("critério da fase 22 (DET §4)") == (["4"], [])
    assert cruzada.referencias("§6.1 e OP-5") == (["6.1"], ["OP-5"])


def test_item_fora_da_tabela_e_item_da_tabela_que_nao_existe(raiz):
    texto = _par("Fase 22", "2").replace("| RQ-9 cartões | 6 |", "| RQ-9 cartões | 9 |")
    achados = cruzada.conferir_texto(texto, raiz)["achados"]
    assert {(a.tipo, a.texto.split(" (")[0]) for a in achados} == {
        (molde.SOBRA, "item 9 na tabela CHECAGEM CRUZADA"),
        (molde.FALTA, "item 6"),
    }
    assert len(achados) == 2
    assert all(a.linha for a in achados)


def test_requisito_que_nao_existe_no_det(raiz):
    texto = _par("Fase 22", "2")
    texto = texto.replace("Quadro de tarefas no exemplo e cartões · requisito: RQ-9", "Quadro · requisito: RQ-99")
    texto = texto.replace("(DET §4)", "(DET §99)")
    achados = cruzada.conferir_texto(texto, raiz)["achados"]
    assert [a.texto for a in achados] == [
        "item 6: requisito RQ-99 não existe no DET docs\\plano\\requisitos.md",
        "item 8: requisito §99 não existe no DET docs\\plano\\requisitos.md",
    ]


def test_requisito_sem_codigo_e_det_ausente(raiz, tmp_path):
    texto = _par("Fase 22", "2").replace("requisito: RQ-9", "requisito: os cartões")
    achados = cruzada.conferir_texto(texto, raiz)["achados"]
    assert [(a.tipo, "sem código" in a.texto) for a in achados] == [(molde.FORA, True)]
    vazio = tmp_path / "sem-det"
    vazio.mkdir()
    achados = cruzada.conferir_texto(_par("Fase 22", "2"), vazio)["achados"]
    assert len(achados) == 1 and achados[0].tipo == molde.FALTA and "não lido" in achados[0].texto


def test_volta_incompleta(raiz):
    texto = _par("Fase 22", "1")
    texto = texto.replace("| 3/7 | DONE_WITH_CONCERNS |", "| 3/7 | FEITO |")
    linhas = [t for t in texto.split("\n") if not t.startswith("| 6/7 |")]
    texto = "\n".join(linhas).replace("NÃO VERIFICADO\n", "OUTRA COISA\n")
    texto = texto.replace("| 7/7 | DONE |", "| 7/7 | DONE |\n| 8/7 | DONE | x | 0000000 |")
    textos = [(a.tipo, a.texto) for a in cruzada.conferir_texto(texto, raiz)["achados"]]
    assert (molde.FORA, "item 3: status 'FEITO' fora de DONE, DONE_WITH_CONCERNS, NEEDS_CONTEXT, BLOCKED") in textos
    assert (molde.FALTA, "item 6/7 em STATUS POR ITEM") in textos
    assert (molde.SOBRA, "item 8/7 em STATUS POR ITEM, mas o bilhete do chat tem 7 itens") in textos
    assert (molde.FALTA, "seção NÃO VERIFICADO no bilhete de volta") in textos
    assert len(textos) == 4


def test_volta_de_outro_lote_nao_conta(raiz):
    chat = _do_chat("Fase 22", "2")
    volta_lote_1 = cruzada.volta_do_lote(_todos(), _do_chat("Fase 22", "1"))
    texto = "\n".join(chat.linhas) + "\n\n---\n\n" + "\n".join(volta_lote_1.linhas) + "\n"
    assert cruzada.conferir_texto(texto, raiz)["volta"] is None


def test_linha_de_comando_so_le(raiz, capsys):
    arq = raiz / "ponte.md"
    arq.write_bytes(AMOSTRA.read_bytes())
    antes = hashlib.sha256(arq.read_bytes()).hexdigest()
    assert cruzada.main(["--arquivo", str(arq), "--raiz", str(raiz)]) == 0
    assert "nenhum achado" in capsys.readouterr().out
    quebrado = raiz / "quebrado.md"
    quebrado.write_text(_par("Fase 22", "2").replace("| RQ-9 cartões | 6 |", ""), encoding="utf-8")
    assert cruzada.main(["--arquivo", str(quebrado), "--raiz", str(raiz)]) == 1
    assert "item 6" in capsys.readouterr().out
    assert cruzada.main(["--arquivo", str(raiz / "nao-existe.md"), "--raiz", str(raiz)]) == 2
    assert hashlib.sha256(arq.read_bytes()).hexdigest() == antes


def test_bloco_de_codigo_com_ok_nenhum_achado_nao_corta_a_secao(raiz):
    """Na volta, um bloco com "OK    nenhum achado" no meio de STATUS POR ITEM não corta a seção
    (as linhas de status depois dele contam), e um NÃO VERIFICADO só dentro de bloco não vale."""
    texto = _par("Fase 22", "1")
    texto = texto.replace("| 1/7 | DONE |", "```\nOK    nenhum achado\n```\n| 1/7 | DONE |", 1)
    r = cruzada.conferir_texto(texto, raiz)
    assert r["achados"] == [], [str(a) for a in r["achados"]]
    texto = texto.replace("NÃO VERIFICADO\n", "```\nNÃO VERIFICADO\n```\n")
    textos = [a.texto for a in cruzada.conferir_texto(texto, raiz)["achados"]]
    assert textos == ["seção NÃO VERIFICADO no bilhete de volta"]


def test_modelo_do_bilhete_de_volta_usa_o_cabecalho_real_da_ponte():
    """O modelo bilhete-de-volta.md mostra o cabeçalho que a ponte grava e a cruzada procura."""
    modelo = (RAIZ / "knowledge-bridge" / "modelos" / "bilhete-de-volta.md").read_text(encoding="utf-8")
    bloco = modelo.split("```markdown", 1)[1].split("```", 1)[0].replace("\r\n", "\n").strip("\n").split("\n")
    assert bloco[0] == molde.CABECALHO_VOLTA + " · <dd/mm/aaaa hh:mm>"
    assert bloco[1] == "<Fase: F | Release: N> · Sprint: <S> · <completo | parcial: motivo>"
    assert bloco[-1] == molde.FIM
    b = molde.Bilhete(tuple(bloco), 1)
    assert b.volta
    nomes = [n for n, _ in molde.secoes(b)]
    assert "STATUS POR ITEM" in nomes and "NÃO VERIFICADO" in nomes


# ── O bilhete de exemplo do docs\02 ──────────────────────────────────────────


def test_bilhete_de_exemplo_do_docs02_sem_achado_no_molde_nem_na_cruzada():
    """O bloco ```markdown do guia é o que o passo 11 copia para o chat: tem de passar nas checagens."""
    guia = (RAIZ / "docs" / "02-primeiro-projeto.md").read_text(encoding="utf-8")
    blocos = re.findall(r"(?s)```markdown\r?\n(.*?FIM DO BILHETE)", guia)
    assert len(blocos) == 1
    bilhete, achados = molde.conferir_texto(blocos[0])
    # o exemplo tem a linha Branch (sai de main; o bloco do passo 11 troca pelo branch principal do projeto):
    # nenhum achado, nem aviso
    assert bilhete.ida and achados == [], [str(a) for a in achados]
    assert "Branch: task-1-primeiro-bilhete (sai de main)" in blocos[0]
    assert len(molde.itens(bilhete)) == 1 and molde.m_do_padrao(bilhete)[0] == 1
    r = cruzada.conferir_texto(blocos[0], RAIZ)
    assert r["achados"] == [], [str(a) for a in r["achados"]]
    assert "Primeiro commit do repositório" not in blocos[0]
    assert "ponte.md" in blocos[0].split("REGRAS DA SPRINT")[1].split("REGRA DE PARADA")[0]


def _rodar_o_pedido_do_docs02(tmp_path: Path, ramo: str) -> str:
    """Roda o bloco do passo 11 do docs\\02 num projeto de mentira cujo branch principal é `ramo` e devolve o
    texto que o bloco poria na área de transferência (o Set-Clipboard troca por um que grava num arquivo)."""
    guia = (RAIZ / "docs" / "02-primeiro-projeto.md").read_text(encoding="utf-8")
    bloco = guia.split("## Passo 11", 1)[1].split("```powershell", 1)[1].split("```", 1)[0]
    projeto = tmp_path / "meu projeto"
    (projeto / "auto-bridge" / "docs").mkdir(parents=True)
    shutil.copyfile(RAIZ / "docs" / "02-primeiro-projeto.md", projeto / "auto-bridge" / "docs" / "02-primeiro-projeto.md")
    git = ["git", "-C", str(projeto), "-c", "user.name=t", "-c", "user.email=t@t.invalid"]
    subprocess.run(["git", "init", "-q", "-b", ramo, str(projeto)], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "inicio"], check=True)
    saida = tmp_path / "area.txt"
    cabeca = (
        "function Set-Clipboard { param([Parameter(ValueFromPipeline = $true)] $Value) process { "
        f"[IO.File]::WriteAllText('{saida}', [string]$Value, (New-Object Text.UTF8Encoding $false)) }} }}\r\n"
        f"$projeto = '{projeto}'\r\n$nome = 'Projeto X'\r\n"
    )  # fmt: skip
    arq = tmp_path / "pedido.ps1"
    arq.write_bytes((cabeca + bloco.replace("\r\n", "\n").replace("\n", "\r\n")).encode("utf-8-sig"))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(arq)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=120, check=False)  # fmt: skip
    assert r.returncode == 0 and saida.is_file(), r.stdout + r.stderr
    assert "copiado: cole no chat" in r.stdout, r.stdout + r.stderr
    return saida.read_text(encoding="utf-8")


@pytest.mark.skipif(sys.platform != "win32", reason="o bloco é do Windows PowerShell")
@pytest.mark.parametrize("ramo", ["master", "main", "desenvolvimento"])
def test_o_pedido_do_docs02_escreve_o_branch_principal_do_projeto_na_linha_branch(tmp_path, ramo):
    """Falhava antes: num projeto cujo branch principal é master, o bloco gravava "sai de main" e o leitor
    tinha de trocar à mão."""
    texto = _rodar_o_pedido_do_docs02(tmp_path, ramo)
    assert f"Branch: task-1-primeiro-bilhete (sai de {ramo})" in texto
    assert ramo == "main" or "sai de main" not in texto
    assert str(tmp_path / "meu projeto") in texto and 'Project "Projeto X"' in texto
    assert texto.rstrip().endswith("FIM DO BILHETE")


# ── O card no bilhete ────────────────────────────────────────────────────────


def _com_card(linha_card: str | None, item_extra: str = "") -> str:
    """O bilhete da amostra da Fase 22 · Lote 1 com a linha Card (ou sem ela) e, se pedido, um texto a mais
    no título do item 1. A linha Branch vai sempre, com o número do TASK-7 (sem card citado, o número dela
    não é conferido)."""
    linhas = list(_do_chat("Fase 22", "1").linhas)
    linhas.insert(2, "Branch: task-7-tela-de-login (sai de main)")
    if linha_card is not None:
        linhas.insert(2, linha_card)
    if item_extra:
        i = next(k for k, t in enumerate(linhas) if t.startswith("1. "))
        linhas[i] += item_extra
    return "\n".join(linhas) + "\n"


def _quadro(pasta: Path, cards: dict[str, str]) -> Path:
    """Quadro de mentira: um arquivo por card, com o nome feito do título (acento e espaço) e o id no
    cabeçalho, diferente do nome do arquivo."""
    (pasta / "tasks").mkdir(parents=True)
    for k, (id_, titulo) in enumerate(cards.items(), 1):
        limpo = "".join(c for c in titulo if c not in ':"')
        nome = f"outro-{k} - {limpo}.md"
        (pasta / "tasks" / nome).write_text(
            f"---\nid: {id_}\ntitle: {titulo!r}\nstatus: A fazer\n---\n\ncorpo\n", encoding="utf-8")
    return pasta


@pytest.mark.parametrize(("linha", "esperado"), [
    ("Card: TASK-7", ["TASK-7"]),
    ("Card: TASK-7, TASK-9", ["TASK-7", "TASK-9"]),
    ("Card: task-7,PROJ-12.", ["TASK-7", "PROJ-12"]),
    ("  Card:   TASK-7  ", ["TASK-7"]),
])  # fmt: skip
def test_linha_card_do_cabecalho(linha, esperado):
    b = molde.bilhete_do_texto(_com_card(linha))
    cards, i = molde.cards_do_cabecalho(b)
    assert cards == esperado and b.linhas[i] == linha
    assert not [a for a in molde.conferir(b) if a.tipo == molde.AVISO]


@pytest.mark.parametrize("linha", [None, "Card:", "Card: sete", "Cards: TASK-7", "card TASK-7"])
def test_sem_a_linha_card_e_aviso_que_nao_impede(linha, tmp_path, capsys):
    b = molde.bilhete_do_texto(_com_card(linha))
    assert molde.cards_do_cabecalho(b) is None
    avisos = [a for a in molde.conferir(b) if a.tipo == molde.AVISO]
    assert len(avisos) == 1 and "Card: TASK-N" in avisos[0].texto and avisos[0].linha is not None
    arq = tmp_path / "b.md"
    arq.write_text(_com_card(linha), encoding="utf-8")
    assert molde.main(["--arquivo", str(arq)]) == 0  # só aviso: saída 0
    assert "AVISO " in capsys.readouterr().out


def test_linha_card_dentro_de_uma_secao_nao_vale_como_cabecalho():
    linhas = _com_card(None).split("\n")
    k = linhas.index("TETO DE CUSTO")
    linhas.insert(k + 1, "Card: TASK-7")
    assert molde.cards_do_cabecalho(molde.bilhete_do_texto("\n".join(linhas))) is None


def test_card_nos_itens_e_requisito_com_card_no_mesmo_titulo(raiz):
    texto = _com_card("Card: TASK-7", " · card: TASK-9, TASK-10")
    b = molde.bilhete_do_texto(texto)
    assert molde.cards_dos_itens(b)[0][:2] == (1, ["TASK-9", "TASK-10"])
    r = cruzada.conferir_texto(texto, raiz)  # sem quadro: os cards não são conferidos
    assert r["achados"] == [], [str(a) for a in r["achados"]]  # TASK-9 não vira requisito do DET


def test_card_que_nao_existe_no_quadro_e_aviso_com_a_linha(raiz, tmp_path):
    quadro = _quadro(tmp_path / "quadro", {"TASK-7": "Tela: \"login\" com acento", "TASK-9": "Outro"})
    texto = _com_card("Card: TASK-7, TASK-8", " · card: TASK-9, TASK-11")
    r = cruzada.conferir_texto(texto, raiz, quadro)
    avisos = [a for a in r["achados"] if a.tipo == molde.AVISO]
    assert {a.texto.split(":")[0] for a in avisos} == {"linha Card", "item 1"}
    assert any("Item do Backlog TASK-8 não existe" in a.texto for a in avisos)
    assert any("Item do Backlog TASK-11 não existe" in a.texto for a in avisos)
    assert not any("TASK-7 " in a.texto or "TASK-9 " in a.texto for a in avisos)
    assert all(a.linha for a in avisos) and len(r["achados"]) == 2


def test_prefixo_proprio_do_quadro_e_id_do_cabecalho_nao_do_nome(raiz, tmp_path):
    quadro = _quadro(tmp_path / "q", {"PROJ-3": "Tela: login"})
    assert cruzada.conferir_texto(_com_card("Card: proj-3"), raiz, quadro)["achados"] == []
    r = cruzada.conferir_texto(_com_card("Card: OUTRO-1"), raiz, quadro)  # nome do arquivo: "outro-1 - …"
    assert [a.tipo for a in r["achados"]] == [molde.AVISO]


def test_quadro_que_nao_existe_e_um_aviso_so(raiz, tmp_path):
    r = cruzada.conferir_texto(_com_card("Card: TASK-7, TASK-9"), raiz, tmp_path / "nao-existe")
    assert [a.tipo for a in r["achados"]] == [molde.AVISO] and "não existe" in r["achados"][0].texto


def test_bilhete_antigo_sem_card_nao_e_acusado_quando_nao_e_o_ultimo(raiz, tmp_path):
    antigo = _com_card(None)
    novo = _com_card("Card: TASK-7").replace("Lote: 1", "Lote: 9", 1)
    texto = antigo + "\n---\n\n" + novo
    assert not [a for a in molde.conferir_texto(texto)[1] if a.tipo == molde.AVISO]
    quadro = _quadro(tmp_path / "q", {"TASK-7": "x"})
    assert cruzada.conferir_texto(texto, raiz, quadro)["achados"] == []


def test_card_ilegivel_no_quadro_fica_de_fora_dos_ids(tmp_path):
    import configuracao

    quadro = _quadro(tmp_path / "q", {"TASK-1": "a"})
    (quadro / "tasks" / "ruim.md").write_text("---\nid: [\n---\n", encoding="utf-8")
    (quadro / "tasks" / "sem.md").write_text("sem cabeçalho\n", encoding="utf-8")
    assert configuracao.ids_do_quadro(quadro) == {"TASK-1"}
    assert configuracao.ids_do_quadro(tmp_path / "nada") is None


def test_card_no_corpo_do_item_nao_conta_so_no_titulo():
    """Um exemplo entre aspas no corpo do item não é citação."""
    linhas = _com_card("Card: TASK-7").split("\n")
    i = next(k for k, t in enumerate(linhas) if t.startswith("1. "))
    linhas.insert(i + 1, '   - Item pode dizer "card: TASK-9" e "Card: TASK-7, TASK-9".')
    assert molde.cards_dos_itens(molde.bilhete_do_texto("\n".join(linhas))) == []


# ── As duas palavras: Sprint no lugar de Lote, Release no de Onda ─────────────────────


@pytest.mark.parametrize(("ida", "volta"), [
    ("Fase: 21 · Sprint: 3", "Fase: 21 · Lote: 3 · completo"),
    ("Fase: 21 · Sprint: 3", "Fase: 21 · Sprint: 3 · completo"),
    ("Fase: 21 · Lote: 3", "Fase: 21 · Sprint: 3 · completo"),
    ("Release: 21 · Sprint: 3", "Onda: 21 · Lote: 3 · completo"),
])  # fmt: skip
def test_bilhete_com_sprint_passa_no_molde_e_na_cruzada_e_acha_a_volta(raiz, ida, volta):
    """O par da amostra com a palavra trocada na linha fixa, de um lado ou dos dois: o mesmo lote, nenhum achado,
    e a cruzada junta o bilhete do chat com o de volta pelo número. Antes, o molde dava "falta" na linha."""
    texto = _par("Fase 21", "3").replace("Fase: 21 · Lote: 3 · completo", volta).replace("Fase: 21 · Lote: 3\n", ida + "\n", 1)
    assert ida in texto and volta in texto
    b, achados = molde.conferir_texto(texto)
    assert b.etapa_lote()[:2] == ("Onda 21" if ida.startswith("Release") else "Fase 21", "3")
    assert [a for a in achados if a.tipo != molde.AVISO] == [], [str(a) for a in achados]
    r = cruzada.conferir_texto(texto, raiz)
    assert r["achados"] == [], [str(a) for a in r["achados"]]
    assert r["volta"] is not None


def test_ponte_md_com_os_dois_formatos_mantem_a_ordem_e_a_contagem():
    """A amostra com o lote do meio em Sprint: os mesmos bilhetes, na mesma ordem, com os mesmos lotes."""
    antes = [(b.ida, b.etapa_lote()[:2] if b.etapa_lote() else None, b.inicio) for b in _todos()]
    misto = AMOSTRA.read_text(encoding="utf-8").replace("Fase: 22 · Lote: 1", "Fase: 22 · Sprint: 1")
    assert "Fase: 22 · Sprint: 1" in misto and "Fase: 22 · Lote: 2" in misto
    depois = [(b.ida, b.etapa_lote()[:2] if b.etapa_lote() else None, b.inicio) for b in molde.bilhetes(misto)]
    assert depois == antes
    assert sum(1 for x in depois if x[0]) == 3


def test_o_bilhete_antigo_segue_igual(raiz):
    """Sem nenhuma troca: os pares da amostra, com Lote, seguem lidos e conferidos como antes."""
    assert [b.etapa_lote()[:2] for b in _todos() if b.ida] == [("Fase 21", "3"), ("Fase 22", "1"), ("Fase 22", "2")]
    assert cruzada.conferir_texto(_par("Fase 22", "1"), raiz)["achados"] == []
