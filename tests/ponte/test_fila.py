"""A fila de bilhetes (tools-bridge/ponte/fila.py): quando segue, quando para e a passagem que nunca perde nem
repete bilhete. Projeto temporário com git, quadro e DET; o executor novo não sobe (lançador falso)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "tools-bridge" / "ponte")]

import configuracao  # noqa: E402
import executor  # noqa: E402
import fila  # noqa: E402
import ponte  # noqa: E402

BRANCH = "task-1-fila-de-teste"
BOM = {"resumo": "Feito.", "itens": [{"item": "1", "cumpriu": "sim", "motivo": "a.py:1"}],
       "correcoes_obrigatorias": [], "sugestoes": [], "nao_verificado": []}  # fmt: skip

BILHETE = """🟪 BILHETE · Claude do chat → Claude Code
Fase: 1 · Lote: {lote}
Card: {card}
Branch: {branch} (sai de main)

Assunto: {assunto}
DET: det.md

LEITURA
- nada

ITENS (um commit e push por item; mensagem "Fase 1 · Lote {lote} · item k/1: <resumo>")

1. Fazer · requisito: RQ-1 · card: {card}
   - fazer.

ONDE PODE QUEBRAR
- nada

TETO DE CUSTO
- 1

CHECAGEM CRUZADA
| Requisito do DET | Item |
|---|---|
| RQ-1 | 1 |

REGRAS DO LOTE
- só isso

REGRA DE PARADA
- 1 item

BILHETE DE VOLTA
- tabela

FIM DO BILHETE
"""

VOLTA = """🟪 BILHETE · Claude Code → Claude do chat
Fase: 1 · Lote: {lote}

STATUS POR ITEM
| Item | Status | Commit |
|---|---|---|
| 1/1 | {status} | abc1234 |

NÃO VERIFICADO
- nada
"""


def bilhete(lote="2", card="TASK-1", branch=BRANCH, assunto="o segundo lote"):
    return BILHETE.format(lote=lote, card=card, branch=branch, assunto=assunto)


def _git(raiz, *a):
    amb = {**os.environ, **{f"GIT_{q}_{c}": v for q in ("AUTHOR", "COMMITTER") for c, v in (("NAME", "t"), ("EMAIL", "t@t"))}}
    return subprocess.run(["git", *a], cwd=raiz, env=amb, capture_output=True, text=True, check=True).stdout.strip()


def _crlf(texto: str) -> bytes:
    return texto.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")


class Projeto:
    def __init__(self, raiz: Path):
        self.raiz = raiz
        self.notas = raiz / "bridge-notes"
        self.lancados: list[Path] = []

    @property
    def ponte_md(self) -> Path:
        return self.notas / "ponte.md"

    def na_fila(self, nome="1-lote-2.md", texto=None) -> Path:
        arq = self.notas / "fila" / nome
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(texto if texto is not None else bilhete(), encoding="utf-8")
        return arq

    def execucao(self, *, estado="terminado", veredicto="passou", tester=True, revisor=True, situacao="sem_correcao",
                 parecer=BOM, resume=None, elo=None) -> Path:  # fmt: skip
        pasta = self.notas / "execucoes" / ponte.novo_id(self.notas / "execucoes")
        pasta.mkdir(parents=True)
        ponte.gravar_json(pasta / "pedido.json", {"mensagem": "lote", "resume": resume})
        est = {"id": pasta.name, "estado": estado, "tester": {"ligado": tester}, "tester_veredicto": veredicto,
               "revisor": {"ligado": revisor, "situacao": situacao, "resumo": f"o revisor: {situacao}"}}  # fmt: skip
        ponte.gravar_json(pasta / "estado.json", est)
        if parecer is not None:
            (pasta / "revisor").mkdir()
            ponte.gravar_json(pasta / "revisor" / "parecer.json", {"situacao": situacao, "parecer": parecer})
        if elo is not None:
            ponte.gravar_json(pasta / fila.ARQUIVO_ELO, elo)
        return pasta

    def lancador(self, pasta: Path) -> int:
        self.lancados.append(pasta)
        return 999999


@pytest.fixture(scope="session")
def _modelo_proj(tmp_path_factory) -> Path:
    """O projeto de partida, montado uma vez (arquivos e o repositório git com o branch do card). Cada teste recebe a
    sua cópia inteira (proj): nenhum teste mexe no modelo."""
    raiz = tmp_path_factory.mktemp("modelo-fila") / "projeto com espaço"
    notas = raiz / "bridge-notes"
    (notas / "backlog" / "tasks").mkdir(parents=True)
    (notas / "backlog" / "tasks" / "task-1 - Fila.md").write_text("---\nid: TASK-1\ntitle: Fila\nstatus: Em execução\n---\n", encoding="utf-8")
    (notas / "ponte.md").write_bytes(_crlf("# Ponte\n\n---\n\n" + bilhete("1", assunto="o primeiro") + "\n---\n\n" + VOLTA.format(lote="1", status="DONE")))
    (notas / "andamento.md").write_bytes(_crlf("## Itens do lote atual (Fase 1 · Lote 1)\n\n- [x] 1/1 · fazer · 10:00\n"))
    (raiz / "det.md").write_text("# DET\n\n- RQ-1 a fila\n", encoding="utf-8")
    (raiz / ".gitignore").write_text("bridge-notes/execucoes/\n", encoding="utf-8")
    arq = raiz / "bridge.yaml"
    arq.write_text('projeto:\n  nome: "t"\n  pasta: "."\nmcp:\n  servidor: "p"\n  prefixo_tools: "p_"\n'
                   "autonomia: true\ntester: true\nrevisor: true\nfila: true\n", encoding="utf-8")  # fmt: skip
    _git(raiz, "init", "-q", "-b", "main")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", "começo")
    _git(raiz, "checkout", "-q", "-b", BRANCH)
    return raiz


@pytest.fixture()
def proj(tmp_path, monkeypatch, _modelo_proj):
    raiz = tmp_path / "projeto com espaço"
    shutil.copytree(_modelo_proj, raiz, symlinks=True)
    arq = raiz / "bridge.yaml"
    monkeypatch.setenv(configuracao.VARIAVEL, str(arq))
    monkeypatch.setattr(ponte, "_config", configuracao.carregar(arq))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    p = Projeto(raiz)
    monkeypatch.setattr(ponte, "lancar_executor", p.lancador)
    return p


def _decidir(proj, pasta):
    return fila.decidir(pasta, lancador=proj.lancador)


# ── Sem fila, nada muda ──────────────────────────────────────────────────────


def test_sem_bilhete_esperando_nada_muda(proj):
    pasta = proj.execucao()
    antes = proj.ponte_md.read_bytes()
    assert _decidir(proj, pasta) is None
    assert "fila" not in ponte.ler_json(pasta / "estado.json")
    assert proj.ponte_md.read_bytes() == antes and proj.lancados == []


def test_pasta_entregues_nao_conta_como_esperando(proj):
    (proj.notas / "fila" / "entregues").mkdir(parents=True)
    (proj.notas / "fila" / "entregues" / "x-1-lote-2.md").write_text(bilhete(), encoding="utf-8")
    (proj.notas / "fila" / "leia.txt").write_text("não é bilhete", encoding="utf-8")
    assert fila.esperando(proj.notas) == []
    assert _decidir(proj, proj.execucao()) is None


# ── Seguindo ─────────────────────────────────────────────────────────────────


def test_tudo_certo_segue_com_o_proximo(proj):
    arq = proj.na_fila()
    proj.na_fila("2-lote-3.md", bilhete("3"))
    pasta = proj.execucao()
    r = _decidir(proj, pasta)
    assert r["situacao"] == fila.SEGUIU, r
    assert r["posicao"] == 1 and r["total"] == 3 and r["esperando"] == 1
    # o texto no fim do ponte.md, em CRLF, como último bilhete do chat
    dados = proj.ponte_md.read_bytes()
    assert dados.endswith(_crlf("\n---\n\n" + bilhete()))
    assert b"\n" not in dados.replace(b"\r\n", b"")
    assert ponte.etapa_e_lote(ponte.ultimo_bilhete_do_chat()) == {"etapa": "Fase 1", "lote": "2"}
    # o arquivo em entregues, com o id da execução, nada apagado
    assert not arq.exists()
    destino = proj.notas / "fila" / "entregues" / f"{pasta.name}-1-lote-2.md"
    assert destino.read_text(encoding="utf-8") == bilhete()
    assert (proj.notas / "fila" / "2-lote-3.md").exists()
    # o lote começou pela ponte.entregar, com o elo gravado antes do executor
    assert len(proj.lancados) == 1
    nova = proj.lancados[0]
    assert r["proxima_execucao"] == nova.name
    elo = ponte.ler_json(nova / fila.ARQUIVO_ELO)
    assert elo["posicao"] == 2 and elo["total"] == 3 and elo["ids"] == [pasta.name] and elo["anterior"] == pasta.name
    assert elo["bilhete"] == f"fila/entregues/{pasta.name}-1-lote-2.md"
    pedido = ponte.ler_json(nova / "pedido.json")
    assert "Sprint 2 de 3" in pedido["mensagem"] and "Não há junção à main" in pedido["mensagem"]
    assert "Fase: 1 · Lote: 2" in pedido["mensagem"] and "bridge-notes/ponte.md" in pedido["mensagem"]
    assert pedido["etapa"] == "Fase 1" and pedido["lote"] == "2"
    tipos = [e["tipo"] for e in ponte.ler_eventos(pasta, 50)]
    assert "fila" in tipos


def test_segundo_lote_da_fila_segue_para_o_terceiro(proj):
    proj.na_fila("2-lote-3.md", bilhete("3"))
    proj.ponte_md.write_bytes(proj.ponte_md.read_bytes() + _crlf("\n---\n\n" + bilhete("2") + "\n---\n\n" + VOLTA.format(lote="2", status="DONE")))
    _git(proj.raiz, "commit", "-qam", "lote 2")
    pasta = proj.execucao(elo={"posicao": 2, "total": 3, "ids": ["a1"]})
    r = _decidir(proj, pasta)
    assert r["situacao"] == fila.SEGUIU, r
    elo = ponte.ler_json(proj.lancados[0] / fila.ARQUIVO_ELO)
    assert elo["posicao"] == 3 and elo["ids"] == ["a1", pasta.name]


def test_ultimo_da_fila_termina(proj):
    pasta = proj.execucao(elo={"posicao": 3, "total": 3, "ids": ["a1", "a2"]})
    r = _decidir(proj, pasta)
    assert r["situacao"] == fila.TERMINOU and r["ids"] == ["a1", "a2", pasta.name] and r["total"] == 3


def test_placar_revisao_e_fila_fora_do_git_nao_param(proj):
    proj.na_fila()
    (proj.notas / "placares").mkdir()
    (proj.notas / "placares" / "x.json").write_text("{}", encoding="utf-8")
    (proj.notas / "revisoes").mkdir()
    (proj.notas / "revisoes" / "x.json").write_text("{}", encoding="utf-8")
    assert _decidir(proj, proj.execucao())["situacao"] == fila.SEGUIU


# ── Parando ──────────────────────────────────────────────────────────────────


def _para(proj, pasta, trecho):
    r = _decidir(proj, pasta)
    assert r["situacao"] == fila.PAROU, r
    assert trecho in r["motivo"], r["motivo"]
    assert proj.lancados == []
    assert (proj.notas / "fila" / "1-lote-2.md").exists()  # o bilhete fica onde está
    est = ponte.ler_json(pasta / "estado.json")
    assert est["fila"]["situacao"] == fila.PAROU and est["fila"]["proximo"]["arquivo"] == "1-lote-2.md"
    assert any(e["tipo"] == "fila" and "parou" in e["texto"] for e in ponte.ler_eventos(pasta, 50))
    return r


@pytest.mark.parametrize(("campo", "trecho"), [
    ({"estado": "esperando resposta"}, 'terminou em "esperando resposta"'),
    ({"estado": "parado"}, 'terminou em "parado"'),
    ({"veredicto": "falhou"}, 'tester não deu "passou"'),
    ({"veredicto": None}, 'tester não deu "passou"'),
    ({"tester": False}, "tester está desligado"),
    ({"revisor": False}, "revisor está desligado"),
    ({"situacao": "com_correcao"}, 'revisor não deu "sem correção"'),
    ({"situacao": "nao_revisou", "parecer": None}, 'revisor não deu "sem correção"'),
    ({"parecer": {}}, "não passa na validação"),
    ({"parecer": {**BOM, "itens": "nada"}}, "não passa na validação"),
    ({"parecer": {**BOM, "correcoes_obrigatorias": [{"titulo": "x", "arquivo": "a", "linha": 1, "motivo": "m"}]}}, 'não confirma "sem correção"'),
    ({"parecer": {**BOM, "itens": [{"item": "1", "cumpriu": "nao", "motivo": "m"}]}}, 'não confirma "sem correção"'),
    ({"resume": "sessao"}, "continuação"),
])  # fmt: skip
def test_para_pelo_lote(proj, campo, trecho):
    proj.na_fila()
    _para(proj, proj.execucao(**campo), trecho)


@pytest.mark.parametrize("status", ["DONE_WITH_CONCERNS", "BLOCKED", "NEEDS_CONTEXT"])
def test_para_por_item_que_nao_e_done(proj, status):
    proj.na_fila()
    texto = proj.ponte_md.read_text(encoding="utf-8").replace("| 1/1 | DONE |", f"| 1/1 | {status} |")
    proj.ponte_md.write_text(texto, encoding="utf-8", newline="")
    _git(proj.raiz, "commit", "-qam", "volta")
    _para(proj, proj.execucao(), f"o item 1/1 voltou {status}")


def test_para_sem_bilhete_de_volta_do_lote(proj):
    proj.na_fila()
    texto = proj.ponte_md.read_text(encoding="utf-8").split("🟪 BILHETE · Claude Code")[0]
    proj.ponte_md.write_text(texto, encoding="utf-8", newline="")
    _git(proj.raiz, "commit", "-qam", "sem volta")
    _para(proj, proj.execucao(), "não há bilhete de volta desta Sprint")


def test_para_com_item_aberto_no_andamento(proj):
    proj.na_fila()
    (proj.notas / "andamento.md").write_bytes(_crlf("## Itens do lote atual (Fase 1 · Lote 1)\n\n- [ ] 1/1 · fazer\n"))
    _git(proj.raiz, "commit", "-qam", "aberto")
    _para(proj, proj.execucao(), "andamento tem tarefa aberta")


@pytest.mark.parametrize("arquivo", ["parar", "parar_no_item"])
def test_parar_em_qualquer_modo_para_a_fila(proj, arquivo):
    proj.na_fila()
    pasta = proj.execucao()
    (pasta / arquivo).write_text("agora", encoding="utf-8")
    _para(proj, pasta, "foi pedido nesta Sprint")


def test_cruzada_com_achado_para(proj):
    proj.na_fila()
    (proj.raiz / "det.md").write_text("# DET sem o requisito\n", encoding="utf-8")
    _git(proj.raiz, "commit", "-qam", "det")
    _para(proj, proj.execucao(), "checagem cruzada achou")


@pytest.mark.parametrize(("linha", "trecho"), [("fila: false\n", "está desligado"), ("", "está desligado"),
                                               ('fila: "sim"\n', "fila inválido")])  # fmt: skip
def test_campo_fila_desligado_ausente_ou_invalido_para(proj, linha, trecho):
    arq = proj.raiz / "bridge.yaml"
    arq.write_text(arq.read_text(encoding="utf-8").replace("fila: true\n", linha), encoding="utf-8")
    _git(proj.raiz, "commit", "-qam", "campo")
    proj.na_fila()
    _para(proj, proj.execucao(), trecho)


@pytest.mark.parametrize(("texto", "trecho"), [
    (bilhete(branch="task-1-outro-branch-aqui"), "branch task-1-outro-branch-aqui"),
    (bilhete(card="TASK-2"), "primeiro Item do Backlog TASK-2"),
    (bilhete(lote="1"), "o mesmo número de Sprint"),
    (bilhete().replace("REGRA DE PARADA\n- 1 item\n\n", ""), "fora do molde"),
    (bilhete().replace("FIM DO BILHETE\n", ""), "fora do molde"),
    (bilhete().replace("Card: TASK-1\n", ""), "fora do molde"),
    (bilhete().replace("- só isso", "- só isso\n---\n- e o resto"), "fora do molde"),
    ("texto antes\n" + bilhete(), "não começa pelo cabeçalho"),
    (bilhete() + "\n" + bilhete("3"), "mais de um bilhete"),
])  # fmt: skip
def test_para_pelo_proximo_bilhete(proj, texto, trecho):
    proj.na_fila(texto=texto)
    _para(proj, proj.execucao(), trecho)


def test_para_com_mudanca_fora_do_metodo_no_git(proj):
    proj.na_fila()
    (proj.raiz / "solto.py").write_text("x = 1\n", encoding="utf-8")
    _para(proj, proj.execucao(), "solto.py")


def test_para_fora_do_branch_do_bilhete(proj):
    proj.na_fila()
    _git(proj.raiz, "checkout", "-q", "main")
    _para(proj, proj.execucao(), "o git está no branch main")


def test_mais_de_dois_esperando_para(proj):
    for n in (2, 3, 4):
        proj.na_fila(f"{n - 1}-lote-{n}.md", bilhete(str(n)))
    _para(proj, proj.execucao(), "3 bilhetes esperando")


def test_terceiro_lote_nao_passa_para_um_quarto(proj):
    proj.na_fila()
    _para(proj, proj.execucao(elo={"posicao": 3, "total": 3, "ids": ["a", "b"]}), "já rodou 3 Sprints")


def test_bridge_yaml_que_nao_carrega_para(proj, monkeypatch):
    proj.na_fila()
    pasta = proj.execucao()
    (proj.raiz / "bridge.yaml").write_text("projeto: [\n", encoding="utf-8")
    r = _decidir(proj, pasta)
    assert r["situacao"] == fila.PAROU and proj.lancados == []


# ── Falha no meio da passagem ────────────────────────────────────────────────


def test_lote_que_nao_comeca_nao_perde_nem_repete_o_bilhete(proj):
    arq = proj.na_fila()
    pasta = proj.execucao()

    def quebra(p):
        raise OSError("sem processo")

    r = fila.decidir(pasta, lancador=quebra)
    assert r["situacao"] == fila.PAROU and "não começou" in r["motivo"]
    assert "não volta para a fila" in r["motivo"]
    assert not arq.exists()  # não se repete
    assert (proj.notas / "fila" / "entregues" / f"{pasta.name}-1-lote-2.md").exists()  # não se perde
    assert ponte.etapa_e_lote(ponte.ultimo_bilhete_do_chat())["lote"] == "2"
    # e a decisão seguinte não põe o bilhete de novo
    antes = proj.ponte_md.read_bytes()
    assert fila.decidir(pasta, lancador=quebra) is None
    assert proj.ponte_md.read_bytes() == antes


def test_ponte_md_que_nao_grava_deixa_o_bilhete_na_fila(proj, monkeypatch):
    arq = proj.na_fila()
    pasta = proj.execucao()

    def falha(*a, **k):
        raise OSError("disco cheio")

    monkeypatch.setattr(fila, "anexar_ao_ponte", falha)
    r = _decidir(proj, pasta)
    assert r["situacao"] == fila.PAROU and "não entrou no ponte.md" in r["motivo"] and "segue na fila" in r["motivo"]
    assert arq.exists() and proj.lancados == []


def test_queda_no_meio_deixa_o_passo_no_estado(proj, monkeypatch):
    proj.na_fila()
    pasta = proj.execucao()

    def cai(*a, **k):
        raise KeyboardInterrupt  # o programa cai: nada trata, nada recomeça

    monkeypatch.setattr(fila, "mover", cai)
    with pytest.raises(KeyboardInterrupt):
        _decidir(proj, pasta)
    f = ponte.ler_json(pasta / "estado.json")["fila"]
    assert f["situacao"] == fila.PASSANDO and "fim do ponte.md" in f["passo"]
    assert proj.lancados == []


def test_anexar_confere_crlf_e_o_ultimo_bilhete(proj):
    sem_fim = proj.ponte_md.read_bytes().rstrip(b"\r\n")
    proj.ponte_md.write_bytes(sem_fim)
    fila.anexar_ao_ponte(proj.ponte_md, bilhete())
    dados = proj.ponte_md.read_bytes()
    assert dados.startswith(sem_fim + b"\r\n\r\n---\r\n\r\n") and b"\n" not in dados.replace(b"\r\n", b"")


def test_bilhete_da_fila_com_lf_ou_bom_entra_em_crlf(proj):
    (proj.notas / "fila").mkdir()
    (proj.notas / "fila" / "1-lote-2.md").write_bytes(("\ufeff" + bilhete().replace("\n", "\r\n") + "\r\n\r\n").encode("utf-8"))
    assert _decidir(proj, proj.execucao())["situacao"] == fila.SEGUIU
    assert proj.ponte_md.read_bytes().endswith(_crlf(bilhete()))


# ── O executor chama a fila depois do estado final e do placar ───────────────


def test_executor_decide_a_fila_depois_do_placar(proj, monkeypatch):
    ordem = []

    async def lote(pasta, fabrica):
        ponte.atualizar_estado(pasta, estado="terminado")
        ordem.append("estado")

    monkeypatch.setattr(executor, "_executar_lote", lote)
    monkeypatch.setattr(executor, "gravar_o_placar", lambda p, regravar=False: ordem.append("placar"))

    class F:
        @staticmethod
        def decidir(p, placar=None):
            ordem.append(("fila", ponte.ler_json(p / "estado.json")["estado"]))

    monkeypatch.setattr(executor, "_modulo_fila", lambda: F)
    import asyncio

    asyncio.run(executor.executar(proj.execucao(estado="rodando")))
    assert ordem == ["estado", "placar", ("fila", "terminado")]


def test_fila_que_quebra_nao_derruba_o_executor(proj, monkeypatch):
    class F:
        @staticmethod
        def decidir(p, placar=None):
            raise RuntimeError("quebrou")

    monkeypatch.setattr(executor, "_modulo_fila", lambda: F)
    pasta = proj.execucao()
    executor.seguir_a_fila(pasta)
    assert any("a fila não decidiu" in e["texto"] for e in ponte.ler_eventos(pasta, 50))


def test_config_da_fila_pela_regra_do_autonomia():
    assert fila.config_do_projeto({}).ligado is False and fila.config_do_projeto({}).avisos == []
    assert fila.config_do_projeto({"fila": True}).ligado is True
    c = fila.config_do_projeto({"fila": "true"})
    assert c.ligado is False and "fila inválido" in c.avisos[0]
    assert json.dumps(fila.config_do_projeto({"fila": None}).avisos, ensure_ascii=False).count("vazio") == 1


# ── Andamento, proximo, placar e doctor ──────────────────────────────────────


def _placar():
    pasta = str(RAIZ / "tools-bridge" / "placar")
    if pasta not in sys.path:
        sys.path.insert(0, pasta)
    import placar

    return placar


def _servidor():
    import servidor

    return servidor


def test_andamento_sem_fila_e_null(proj):
    proj.execucao()
    assert ponte.resumo_andamento()["fila"] is None


def test_andamento_com_bilhete_esperando_e_o_lote_rodando(proj):
    proj.na_fila()
    pasta = proj.execucao(estado="rodando")
    ponte.atualizar_estado(pasta, pid=os.getpid())
    f = ponte.resumo_andamento()["fila"]
    assert f["situacao"] == fila.AGUARDANDO and f["esperando"] == 1 and f["ligada"] is True
    assert f["proximo"]["lote"] == "2" and f["proximo"]["assunto"] == "o segundo lote" and f["lotes"] == []


def test_andamento_de_um_lote_da_fila_rodando(proj):
    pasta = proj.execucao(estado="rodando", elo={"posicao": 2, "total": 3, "ids": ["a1"]})
    ponte.atualizar_estado(pasta, pid=os.getpid())
    proj.na_fila("2-lote-3.md", bilhete("3"))
    f = ponte.resumo_andamento()["fila"]
    assert f["situacao"] == fila.RODANDO and f["posicao"] == 2 and f["total"] == 3 and f["lotes"] == ["a1", pasta.name]
    assert f["proximo"]["lote"] == "3"


def test_andamento_depois_da_parada_traz_o_motivo_e_os_lotes(proj):
    proj.na_fila()
    pasta = proj.execucao(veredicto="falhou")
    _decidir(proj, pasta)
    f = ponte.resumo_andamento()["fila"]
    assert f["situacao"] == fila.PAROU and "passou" in f["motivo"] and f["lotes"] == [pasta.name] and f["esperando"] == 1


def test_andamento_da_passagem_que_caiu(proj):
    proj.na_fila()
    pasta = proj.execucao()
    ponte.atualizar_estado(pasta, pid=999_999_999, fila={"situacao": fila.PASSANDO, "passo": "movendo", "ids": [pasta.name]})
    f = ponte.resumo_andamento()["fila"]
    assert f["situacao"] == fila.CAIU and "movendo" in f["motivo"] and "nada recomeça sozinho" in f["motivo"]


def test_andamento_do_lote_que_caiu_sem_decisao(proj):
    proj.na_fila()
    pasta = proj.execucao(estado="erro")
    ponte.atualizar_estado(pasta, pid=999_999_999, fila_vista={"hora": "x", "bilhetes": ["1-lote-2.md"]})
    f = ponte.resumo_andamento()["fila"]
    assert f["situacao"] == fila.PAROU and 'terminou em "erro"' in f["motivo"] and f["comecou"] is True


# ── A fila que ainda não começou (aguardando) e a parada de verdade ──────────


def _texto_aguardando(n=1):
    return f"{n} bilhete(s) esperando; a fila começa quando a primeira Sprint for entregue"


def test_bilhete_gravado_depois_do_lote_encerrado_aguarda(proj):
    """O chat grava a fila antes de entregar o primeiro lote: a última execução já acabou sem passar pela fila."""
    pasta = proj.execucao()
    ponte.atualizar_estado(pasta, pid=999_999_999)
    proj.na_fila()
    proj.na_fila("2-lote-3.md", bilhete("3"))
    r = json.loads(_servidor().andamento())
    f = r["fila"]
    assert f["situacao"] == fila.AGUARDANDO and f["comecou"] is False and f["motivo"] == _texto_aguardando(2)
    assert f["lotes"] == [] and f["esperando"] == 2
    assert not r["proximo"].startswith("A fila de bilhetes") and "Revise agora todas as Sprints" not in r["proximo"]
    assert r["proximo"] == _servidor().proximo_do_andamento(r, r["autonomia"])  # o proximo de sem fila


def test_sem_execucao_nenhuma_com_bilhete_aguarda(proj):
    proj.na_fila()
    f = ponte.resumo_andamento()["fila"]
    assert f["situacao"] == fila.AGUARDANDO and f["comecou"] is False and f["motivo"] == _texto_aguardando()


def test_decisao_que_rodou_sem_bilhete_e_bilhete_depois_aguarda(proj):
    pasta = proj.execucao()
    ponte.atualizar_estado(pasta, fila_vista={"hora": "x", "bilhetes": ["velho.md"]})  # visto e tirado antes do fim
    assert _decidir(proj, pasta) is None
    assert ponte.ler_json(pasta / "estado.json")[fila.CAMPO_DECIDIDA]
    proj.na_fila()
    f = ponte.resumo_andamento()["fila"]
    assert f["situacao"] == fila.AGUARDANDO and f["comecou"] is False


def test_executor_que_caiu_no_meio_do_lote_com_bilhete_visto_parou(proj):
    proj.na_fila()
    pasta = proj.execucao(estado="rodando")
    ponte.atualizar_estado(pasta, pid=999_999_999, fila_vista={"hora": "x", "bilhetes": ["1-lote-2.md"]})
    f = ponte.resumo_andamento()["fila"]
    assert f["situacao"] == fila.PAROU and f["comecou"] is True and "(o processo caiu)" in f["motivo"]
    assert "bilhete já esperando" in f["motivo"]


def test_executor_que_caiu_antes_de_decidir_parou(proj):
    proj.na_fila()
    pasta = proj.execucao()
    ponte.atualizar_estado(pasta, pid=999_999_999, fila_vista={"hora": "x", "bilhetes": ["1-lote-2.md"]})
    f = ponte.resumo_andamento()["fila"]
    assert f["situacao"] == fila.PAROU and 'terminou em "terminado" sem a decisão da fila' in f["motivo"]
    assert _servidor().proximo_com_a_fila({"execucao": {"estado": "terminado"}, "fila": f}, "B").startswith("A fila de bilhetes parou")


def test_lote_da_fila_que_caiu_sem_decisao_parou(proj):
    pasta = proj.execucao(elo={"posicao": 2, "total": 3, "ids": ["a1"]})
    ponte.atualizar_estado(pasta, pid=999_999_999)
    proj.na_fila("2-lote-3.md", bilhete("3"))
    f = ponte.resumo_andamento()["fila"]
    assert f["situacao"] == fila.PAROU and f["motivo"].startswith("a Sprint da fila terminou") and f["lotes"] == ["a1", pasta.name]


def test_marcar_vista_grava_uma_vez_e_so_com_bilhete(proj):
    pasta = proj.execucao(estado="rodando")
    assert fila.marcar_vista(pasta) is False and fila.CAMPO_VISTA not in ponte.ler_json(pasta / "estado.json")
    proj.na_fila()
    assert fila.marcar_vista(pasta) is True
    marca = ponte.ler_json(pasta / "estado.json")[fila.CAMPO_VISTA]
    assert marca["bilhetes"] == ["1-lote-2.md"] and marca["hora"]
    proj.na_fila("2-lote-3.md", bilhete("3"))
    assert fila.marcar_vista(pasta) is True and ponte.ler_json(pasta / "estado.json")[fila.CAMPO_VISTA] == marca


def test_o_executor_marca_o_bilhete_visto_durante_o_lote(proj, monkeypatch):
    """A vigia do Parar marca o bilhete que chega à fila com o lote rodando; o fim também marca, antes do placar."""
    import asyncio

    monkeypatch.setattr(executor, "INTERVALO_PARAR_S", 0.01)
    pasta = proj.execucao(estado="rodando")
    sinal = {}

    class Cliente:
        async def interrupt(self):
            return None

    async def roda():
        vigia = asyncio.create_task(executor._vigiar_parada(pasta, Cliente(), sinal))
        await asyncio.sleep(0.05)
        assert fila.CAMPO_VISTA not in ponte.ler_json(pasta / "estado.json")
        proj.na_fila()
        await asyncio.sleep(0.1)
        vigia.cancel()

    asyncio.run(roda())
    assert sinal["fila_vista"] is True and ponte.ler_json(pasta / "estado.json")[fila.CAMPO_VISTA]["bilhetes"] == ["1-lote-2.md"]

    ordem = []
    outra = proj.execucao(estado="rodando")

    async def lote(p, fabrica):
        ponte.atualizar_estado(p, estado="terminado")

    monkeypatch.setattr(executor, "_executar_lote", lote)
    monkeypatch.setattr(executor, "gravar_o_placar", lambda p, regravar=False: ordem.append(fila.CAMPO_VISTA in ponte.ler_json(p / "estado.json")))
    monkeypatch.setattr(executor, "seguir_a_fila", lambda p: None)
    asyncio.run(executor.executar(outra))
    assert ordem == [True]


def test_marca_que_falha_nao_derruba_o_executor(proj, monkeypatch):
    class F:
        @staticmethod
        def marcar_vista(p):
            raise RuntimeError("quebrou")

    monkeypatch.setattr(executor, "_modulo_fila", lambda: F)
    assert executor.marcar_fila_vista(proj.execucao()) is False


@pytest.mark.parametrize("situacao", [fila.TERMINOU, fila.PAROU, fila.CAIU])
def test_proximo_manda_revisar_todos_os_lotes_no_fim_da_fila(proj, situacao):
    s = _servidor()
    r = {"execucao": {"estado": "terminado"}, "fila": {"situacao": situacao, "motivo": "o tester falhou", "lotes": ["a1", "a2"]}}
    texto = s.proximo_com_a_fila(r, "BASE")
    assert texto.startswith("A fila de bilhetes") and texto.endswith("BASE")
    assert "da primeira à última (a1, a2)" in texto and "revisoes" in texto and "nada da fila chega à main" in texto


def test_proximo_com_a_fila_em_curso_nao_manda_revisar(proj):
    s = _servidor()
    r = {"execucao": {"estado": "rodando"}, "fila": {"situacao": fila.RODANDO, "posicao": 2, "total": 3}}
    assert s.proximo_com_a_fila(r, "BASE") == "BASE" + s.FILA_EM_CURSO.format(k=2, n=3)
    for situacao in (fila.DECIDINDO, fila.PASSANDO, fila.SEGUIU):
        r = {"execucao": {"estado": "terminado"}, "fila": {"situacao": situacao}}
        assert s.proximo_com_a_fila(r, "BASE") == s.FILA_PASSANDO
    assert s.proximo_com_a_fila({"execucao": {"estado": "terminado"}, "fila": None}, "BASE") == "BASE"


def test_placar_guarda_a_posicao(proj, monkeypatch):
    p = _placar()
    fora = proj.execucao()
    assert p.bloco_da_fila(fora, ponte.ler_json(fora / "estado.json")) == (None, p.SEM_FILA)
    pasta = proj.execucao(elo={"posicao": 2, "total": 3, "ids": ["a1"], "anterior": "a1", "bilhete": "fila/entregues/a1-x.md"})
    b, fonte = p.bloco_da_fila(pasta, ponte.ler_json(pasta / "estado.json"))
    assert b["posicao"] == 2 and b["total"] == 3 and b["ids"] == ["a1", pasta.name] and b["anterior"] == "a1" and fonte == p.FONTE_FILA
    proj.na_fila()
    primeira = proj.execucao()
    _decidir(proj, primeira)
    b, _ = p.bloco_da_fila(primeira, ponte.ler_json(primeira / "estado.json"))
    assert b["posicao"] == 1 and b["total"] == 2 and b["situacao"] == fila.SEGUIU and b["proxima_execucao"]


def test_executor_grava_o_placar_de_novo_depois_da_decisao(proj, monkeypatch):
    """O executor passa o gancho placar (regravar) à fila; a fila o chama com a decisão gravada."""
    vezes = []
    monkeypatch.setattr(executor, "gravar_o_placar", lambda p, regravar=False: vezes.append(regravar))
    for retorno in ({"situacao": "parou"}, None):
        vezes.clear()

        class F:
            @staticmethod
            def decidir(p, placar=None, _r=retorno):
                if _r is not None:
                    placar(p)
                return _r

        monkeypatch.setattr(executor, "_modulo_fila", lambda F=F: F)
        executor.seguir_a_fila(proj.execucao())
        assert vezes == ([True] if retorno else [])


def test_o_placar_regravado_traz_a_fila_sem_aviso(proj):
    """O placar de verdade: o fim do lote grava; a decisão da fila troca o arquivo, com o bloco fila, sem o aviso
    "já existe" (a prova de ponta a ponta achou o placar sem a regravação)."""
    proj.na_fila(texto=bilhete(card="TASK-9"))  # para: outro card
    pasta = proj.execucao()
    executor.gravar_o_placar(pasta)
    alvo = proj.notas / "placares" / f"{pasta.name}.json"
    assert json.loads(alvo.read_text(encoding="utf-8"))["fila"] is None
    executor.seguir_a_fila(pasta)
    b = json.loads(alvo.read_text(encoding="utf-8"))["fila"]
    assert b["situacao"] == fila.PAROU and b["posicao"] == 1
    eventos = (pasta / "eventos.jsonl").read_text(encoding="utf-8") if (pasta / "eventos.jsonl").exists() else ""
    assert "placar não gravado" not in eventos and "a fila não decidiu" not in eventos


def _doctor():
    import diagnostico

    return diagnostico


def test_doctor_mostra_o_campo_e_quantos_esperam(proj):
    d = _doctor()
    linhas = d.conferir_fila(ponte.config())
    assert len(linhas) == 1 and linhas[0].nivel == d.OK and "ligada (true)" in linhas[0].texto and "nenhum bilhete esperando" in linhas[0].texto
    proj.na_fila()
    proj.na_fila("2-lote-3.md", bilhete("3"))
    linhas = d.conferir_fila(ponte.config())
    assert len(linhas) == 1 and "2 bilhete(s) esperando (1-lote-2.md, 2-lote-3.md)" in linhas[0].texto


def test_doctor_usa_a_mesma_regra_aguardando_e_parou(proj):
    d = _doctor()
    pasta = proj.execucao()
    ponte.atualizar_estado(pasta, pid=999_999_999)
    proj.na_fila()
    linhas = d.conferir_fila(ponte.config())
    assert len(linhas) == 1 and linhas[0].nivel == d.OK and "aguardando: a fila começa quando a primeira Sprint for entregue" in linhas[0].texto
    ponte.atualizar_estado(pasta, fila_vista={"hora": "x", "bilhetes": ["1-lote-2.md"]})
    linhas = d.conferir_fila(ponte.config())
    avisos = [x for x in linhas if x.nivel == d.AVISO]
    assert len(avisos) == 1 and avisos[0].texto.startswith("fila: a fila parou:") and "sem a decisão da fila" in avisos[0].texto
    assert ponte.ler_json(pasta / "estado.json").get("parou") is None  # o doctor só lê


def test_doctor_avisa_bilhete_fora_do_molde_e_mais_de_dois(proj):
    d = _doctor()
    proj.na_fila()
    proj.na_fila("2-lote-3.md", bilhete("3").replace("FIM DO BILHETE\n", ""))
    proj.na_fila("3-lote-4.md", bilhete("4"))
    linhas = d.conferir_fila(ponte.config())
    avisos = [x for x in linhas if x.nivel == d.AVISO]
    assert any("3 bilhetes esperando" in x.texto for x in avisos)
    assert any("2-lote-3.md está fora do molde" in x.texto and "FIM DO BILHETE" in x.texto for x in avisos)
    assert not any("1-lote-2.md" in x.texto and "fora do molde" in x.texto for x in avisos)


@pytest.mark.parametrize(("linha", "nivel", "trecho"), [("fila: false\n", "✅", "desligada (false)"),
                                                        ("", "✅", "campo fila ausente"),
                                                        ("fila: 1\n", "⚠️", "fila inválido")])  # fmt: skip
def test_doctor_campo_desligado_ausente_ou_invalido(proj, linha, nivel, trecho):
    arq = proj.raiz / "bridge.yaml"
    arq.write_text(arq.read_text(encoding="utf-8").replace("fila: true\n", linha), encoding="utf-8")
    linhas = _doctor().conferir_fila(ponte.config())
    assert linhas[0].nivel == nivel and trecho in linhas[0].texto, linhas[0].texto


# ── O Parar entre dois lotes e o placar antes do próximo ─────────────────────


def _placar_de(proj, pasta):
    return json.loads((proj.notas / "placares" / f"{pasta.name}.json").read_text(encoding="utf-8"))


def test_placar_pronto_com_a_fila_antes_de_o_proximo_lote_comecar(proj, monkeypatch):
    proj.na_fila()
    pasta = proj.execucao()
    executor.gravar_o_placar(pasta)
    visto = []

    def lancador(nova):
        visto.append(_placar_de(proj, pasta)["fila"])
        return 999999

    monkeypatch.setattr(ponte, "lancar_executor", lancador)
    executor.seguir_a_fila(pasta)  # o gancho do executor de verdade
    dec = ponte.ler_json(pasta / "estado.json")["fila"]
    assert dec["situacao"] == fila.SEGUIU and dec["proxima_execucao"]
    assert len(visto) == 1 and visto[0]["situacao"] == fila.SEGUIU and visto[0]["posicao"] == 1 and visto[0]["total"] == 2
    assert visto[0]["bilhete"].startswith("fila/entregues/") and visto[0]["proxima_execucao"] is None
    assert _placar_de(proj, pasta)["fila"]["proxima_execucao"] is None  # o id da execução nova não obriga a regravar
    nova = proj.notas / "execucoes" / dec["proxima_execucao"]
    assert ponte.ler_json(nova / fila.ARQUIVO_ELO)["anterior"] == pasta.name  # o placar do lote seguinte traz o anterior


def test_placar_regravado_quando_a_fila_para_ou_termina(proj):
    chamadas = []
    proj.na_fila(texto=bilhete(card="TASK-9"))
    pasta = proj.execucao()
    fila.decidir(pasta, lancador=proj.lancador, placar=lambda p: chamadas.append(ponte.ler_json(p / "estado.json")["fila"]["situacao"]))
    ultima = proj.execucao(elo={"posicao": 2, "total": 2, "ids": ["a1"]})
    (proj.notas / "fila" / "1-lote-2.md").unlink()
    fila.decidir(ultima, lancador=proj.lancador, placar=lambda p: chamadas.append(ponte.ler_json(p / "estado.json")["fila"]["situacao"]))
    assert chamadas == [fila.PAROU, fila.TERMINOU]


def _pedir_em(pasta, arquivo="parar"):
    ponte.gravar_pedido(pasta, arquivo)


def test_parar_depois_das_conferencias_para_antes_do_ponte_md(proj, monkeypatch):
    proj.na_fila()
    pasta = proj.execucao()
    antes = proj.ponte_md.read_bytes()
    original = fila.conferir_proximo

    def conferir_e_parar(texto, atual):  # o Parar chega no meio da decisão, depois da conferência do lote
        _pedir_em(pasta)
        return original(texto, atual)

    monkeypatch.setattr(fila, "conferir_proximo", conferir_e_parar)
    r = _decidir(proj, pasta)
    assert r["situacao"] == fila.PAROU and "Parar (agora) foi pedido" in r["motivo"] and "segue na fila, e o ponte.md não mudou" in r["motivo"]
    assert proj.ponte_md.read_bytes() == antes and [p.name for p in fila.esperando(proj.notas)] == ["1-lote-2.md"] and proj.lancados == []


@pytest.mark.parametrize("ponto", ["anexar_ao_ponte", "mover"])
def test_parar_depois_do_ponte_md_diz_onde_o_bilhete_ficou(proj, monkeypatch, ponto):
    proj.na_fila()
    pasta = proj.execucao()
    original = getattr(fila, ponto)

    def e_parar(*a):
        original(*a)
        _pedir_em(pasta, "parar_no_item")

    monkeypatch.setattr(fila, ponto, e_parar)
    r = _decidir(proj, pasta)
    assert r["situacao"] == fila.PAROU and r["esperando"] == 0 and proj.lancados == []
    assert "Parar no fim da tarefa foi pedido" in r["motivo"] and "está no fim do ponte.md e em entregues" in r["motivo"]
    assert "não volta para a fila" in r["motivo"] and "a Sprint 2 não começou" in r["motivo"]
    assert fila.esperando(proj.notas) == [] and len(list((proj.notas / "fila" / "entregues").iterdir())) == 1
    assert ponte.ultimo_bilhete_do_chat().splitlines()[1] == "Fase: 1 · Lote: 2"


def test_parar_com_o_lote_comecando_vai_para_o_lote_novo_antes_do_executor(proj, monkeypatch):
    proj.na_fila()
    pasta = proj.execucao()
    original = ponte.avisos_do_molde
    vistos = []

    def molde_e_parar():  # dentro do entregar: a pasta nova já existe, o executor ainda não
        _pedir_em(pasta)
        return original()

    def lancador(nova):
        vistos.append((nova / "parar").exists())
        return 999999

    monkeypatch.setattr(ponte, "avisos_do_molde", molde_e_parar)
    monkeypatch.setattr(ponte, "lancar_executor", lancador)
    r = fila.decidir(pasta)
    assert r["situacao"] == fila.SEGUIU and vistos == [True]
    nova = proj.notas / "execucoes" / r["proxima_execucao"]
    assert any(e["tipo"] == "parar" and "durante a passagem da fila" in e["texto"] for e in ponte.ler_eventos(nova, 50))


def test_parar_depois_de_o_lote_novo_comecar_vai_para_ele(proj, monkeypatch):
    proj.na_fila()
    pasta = proj.execucao()

    def lancador(nova):  # o executor já foi lançado quando o pedido chega na execução antiga
        _pedir_em(pasta, "parar_no_item")
        return 999999

    monkeypatch.setattr(ponte, "lancar_executor", lancador)
    r = fila.decidir(pasta)
    nova = proj.notas / "execucoes" / r["proxima_execucao"]
    assert r["situacao"] == fila.SEGUIU and r["parada_repassada"] is True and (nova / "parar_no_item").exists()


def test_executor_que_nasce_com_o_parar_nao_roda_nada(proj):
    import asyncio

    pasta = proj.execucao(estado="rodando")
    _pedir_em(pasta)

    def fabrica(opcoes):
        raise AssertionError("o Claude Code não devia subir")

    est = asyncio.run(executor._executar_lote(pasta, fabrica))
    assert est["estado"] == ponte.PARADO and "nada rodou" in est["motivo"] and est["parado_em"]


def test_parar_de_uma_execucao_antiga_nao_vale_para_outro_lote(proj):
    antiga = proj.execucao()
    _pedir_em(antiga)
    _pedir_em(antiga, "parar_no_item")
    proj.na_fila()
    pasta = proj.execucao()
    r = _decidir(proj, pasta)
    nova = proj.lancados[0]
    assert r["situacao"] == fila.SEGUIU and not (nova / "parar").exists() and not (nova / "parar_no_item").exists()


def test_ferramenta_parar_no_intervalo_vale_para_a_fila(proj):
    proj.na_fila()
    pasta = proj.execucao()
    ponte.atualizar_estado(pasta, pid=os.getpid())  # o executor ainda vivo, decidindo
    assert fila.decidindo() == pasta
    r = ponte.parar(espera_s=0.3)
    assert r["id"] == pasta.name and r["fila"]["situacao"] == "decidindo" and (pasta / "parar").exists()
    d = _decidir(proj, pasta)
    assert d["situacao"] == fila.PAROU and "Parar (agora) foi pedido nesta Sprint" in d["motivo"] and proj.lancados == []


def test_ferramenta_parar_fora_do_intervalo_segue_recusando(proj):
    pasta = proj.execucao()
    ponte.atualizar_estado(pasta, pid=999_999_999)
    proj.na_fila()
    with pytest.raises(ponte.ErroPonte, match="Não há execução em curso"):
        ponte.parar(espera_s=0.1)
    ponte.atualizar_estado(pasta, pid=os.getpid(), fila={"situacao": fila.PAROU, "motivo": "x"})  # já decidiu
    with pytest.raises(ponte.ErroPonte, match="Não há execução em curso"):
        ponte.parar(espera_s=0.1)
    assert not (pasta / "parar").exists()


def test_ferramenta_parar_quando_o_lote_seguinte_comeca_durante_a_espera(proj):
    import threading

    pasta = proj.execucao()
    ponte.atualizar_estado(pasta, pid=os.getpid(), fila={"situacao": fila.SEGUIU, "proxima_execucao": None, "ids": [pasta.name]})
    nova_id = []

    def comeca():  # a fila começa o lote seguinte enquanto o parar espera
        import time

        time.sleep(0.2)
        nova = proj.execucao(estado="rodando", elo={"posicao": 2, "total": 2, "ids": [pasta.name], "anterior": pasta.name})
        nova_id.append(nova.name)
        ponte.atualizar_estado(pasta, fila={"situacao": fila.SEGUIU, "proxima_execucao": nova.name, "ids": [pasta.name]})

    t = threading.Thread(target=comeca)
    t.start()
    r = ponte.parar(espera_s=0.6)
    t.join()
    assert r["id"] == nova_id[0] and r["fila"]["pedido_em"] == pasta.name and (proj.notas / "execucoes" / nova_id[0] / "parar").exists()


def test_botao_parar_no_intervalo_e_com_o_lote_seguinte_ja_rodando(proj):
    proj.na_fila()
    pasta = proj.execucao()
    ponte.atualizar_estado(pasta, pid=os.getpid())
    r = ponte.pedir_parada_agora(pasta.name)
    assert r["id"] == pasta.name and "a fila está decidindo" in r["fila"] and (pasta / "parar").exists()
    nova = proj.execucao(estado="rodando", elo={"posicao": 2, "total": 2, "ids": [pasta.name], "anterior": pasta.name})
    ponte.atualizar_estado(nova, pid=os.getpid())
    r = ponte.pedir_parada_no_item(pasta.name)
    assert r["id"] == nova.name and "já começou" in r["fila"] and (nova / "parar_no_item").exists()
    velha = proj.execucao()
    with pytest.raises(ponte.ErroPonte, match="não está rodando"):
        ponte.pedir_parada_agora(velha.name)


def test_seguiu_sem_o_id_do_lote_novo_ainda_esta_passando(proj):
    dec = {"situacao": fila.SEGUIU, "proxima_execucao": None, "passo": "começando o lote"}
    assert fila.situacao_da_fila({"fila": dec}, {}, False, True, 1)[0] == fila.PASSANDO
    s, motivo, _ = fila.situacao_da_fila({"fila": dec}, {}, False, False, 1)
    assert s == fila.CAIU and "começando o lote" in motivo
    assert fila.situacao_da_fila({"fila": {**dec, "proxima_execucao": "x"}}, {}, False, False, 1)[0] == fila.SEGUIU


# ── A mesma resposta depois de fila_decidida_em, e o doctor sem "em curso (aguardando)" ──


def test_depois_da_decisao_sem_bilhete_a_regra_e_o_intervalo_concordam(proj):
    """A decisão rodou sem bilhete (fila_decidida_em) e o executor ainda sai: o bilhete que chega agora espera a fila
    começar. A tela (situacao_da_fila) e o Parar (decidindo) dão a mesma resposta: nada de "decidindo" com o botão."""
    pasta = proj.execucao()
    ponte.atualizar_estado(pasta, pid=os.getpid(), **{fila.CAMPO_DECIDIDA: "2026-12-27T18:00:00-03:00"})
    proj.na_fila()
    assert fila.decidindo() is None
    s, motivo, comecou = fila.situacao_da_fila(ponte.ler_json(pasta / "estado.json"), {}, False, True, 1)
    assert (s, comecou) == (fila.AGUARDANDO, False) and motivo == fila.AGUARDANDO_TEXTO.format(n=1)
    assert ponte.resumo_andamento()["fila"]["situacao"] == fila.AGUARDANDO
    with pytest.raises(ponte.ErroPonte, match="Não há execução em curso"):
        ponte.parar(espera_s=0.1)
    # sem a marca da decisão, segue no intervalo, nas duas
    pasta2 = proj.execucao()
    ponte.atualizar_estado(pasta2, pid=os.getpid())
    assert fila.decidindo() == pasta2
    assert fila.situacao_da_fila(ponte.ler_json(pasta2 / "estado.json"), {}, False, True, 1)[0] == fila.DECIDINDO


def test_doctor_com_lote_fora_da_fila_rodando_nao_diz_em_curso_aguardando(proj):
    d = _doctor()
    pasta = proj.execucao(estado="rodando")
    ponte.atualizar_estado(pasta, pid=os.getpid())  # um lote sem fila rodando, com um bilhete esperando
    proj.na_fila()
    assert fila.situacao_da_ultima(ponte.config().execucoes, 1)[:3:2] == (fila.AGUARDANDO, True)
    texto = d.conferir_fila(ponte.config())[0].texto
    assert "em curso (aguardando)" not in texto and "a Sprint em curso é a primeira da fila: ela decide no fim dela" in texto, texto
