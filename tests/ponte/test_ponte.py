"""Ponte: registro, recusa da segunda entrega, bilhete, executor com cliente falso e o executor
destacado de verdade (PONTE_SDK_FALSO=1, sem chamar o modelo). Adaptado dos testes da ponte do
primeiro projeto do método. Tudo num auto-bridge temporário (fixture `repo`)."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import pytest
from conftest import PASTA_PONTE, escrever_bridge_yaml

import configuracao
import executor
import ponte
import servidor

# a função de verdade, guardada antes da fixture automática trocá-la (janela sem abrir)
ABRIR_JANELA_DE_VERDADE = ponte.abrir_janela
ABRIR_PAGINA_DE_VERDADE = ponte.abrir_pagina  # idem para o start.ps1 (fixture _paginas)

PONTE_MD = """\
# Ponte

🟪 BILHETE · Claude Code → Claude do chat · 06/05/2026 09:55
🟪🟪🟪
Lote: 12 · antigo
🟪🟪🟪
Volte ao Claude do chat e cole este bilhete.

---

🟪 BILHETE · Claude do chat → Claude Code · 06/05/2026 10:20
🟪🟪🟪
Lote: 13
🟪🟪🟪
"""

ANDAMENTO_MD = """\
# Andamento

## Bilhetes

| Lote | x |

## Itens do lote atual (13)

- [x] Documentação do chat
- [ ] Item 2 · Servidor
"""


def _segundo_novo() -> None:
    """Espera o relógio entrar no segundo seguinte: o que nasce depois (o id, as horas em segundos) fica noutro segundo,
    a garantia que a espera fixa de 1,1 s dava, sem esperar o segundo inteiro."""
    s = int(time.time())
    while int(time.time()) == s:
        time.sleep(0.01)


@pytest.fixture()
def repo(tmp_path, monkeypatch):
    """Um auto-bridge temporário (pasta "."): bridge.yaml, bridge-notes/ponte.md e andamento.md.
    Devolve a raiz; a ponte (e o executor destacado, pelo ambiente) usam esta configuração."""
    raiz = tmp_path / "ab"
    arq = escrever_bridge_yaml(raiz)
    (raiz / "bridge-notes" / "ponte.md").write_text(PONTE_MD, encoding="utf-8")
    (raiz / "bridge-notes" / "andamento.md").write_text(ANDAMENTO_MD, encoding="utf-8")
    monkeypatch.setenv(configuracao.VARIAVEL, str(arq))
    monkeypatch.setattr(ponte, "_config", configuracao.carregar(arq))
    return raiz


def _exec() -> Path:
    return ponte.config().execucoes


def _ponte_md(raiz: Path) -> Path:
    return raiz / "bridge-notes" / "ponte.md"


def _bilhete_novo(raiz: Path, lote: str) -> None:
    with _ponte_md(raiz).open("a", encoding="utf-8") as f:
        f.write(
            f"\n---\n\n🟪 BILHETE · Claude Code → Claude do chat · 06/05/2026 12:00\n🟪🟪🟪\nLote: {lote}\n🟪🟪🟪\n"
        )


def _lancador_vivo(pasta: Path) -> int:
    return os.getpid()  # processo vivo: a execução fica "rodando"


# ── Registro e recusa ────────────────────────────────────────────────────────


def test_entregar_registra_e_recusa_a_segunda(repo):
    r = ponte.entregar("execute o lote 14", lancador=_lancador_vivo)
    pasta = _exec() / r["id"]
    assert pasta.parent == repo.resolve() / "bridge-notes" / "execucoes"
    assert r["estado"] == ponte.RODANDO
    assert ponte.ler_json(pasta / "pedido.json")["mensagem"] == "execute o lote 14"
    assert ponte.ler_json(pasta / "estado.json")["pid"] == os.getpid()
    with pytest.raises(ponte.ErroPonte, match="Já há uma execução em curso"):
        ponte.entregar("outra", lancador=_lancador_vivo)
    assert len(ponte.execucoes()) == 1


def test_recusa_cita_as_tools_com_o_prefixo(repo):
    ponte.entregar("lote", lancador=_lancador_vivo)
    with pytest.raises(ponte.ErroPonte, match="ponte_teste_andamento.*ponte_teste_parar"):
        ponte.entregar("outra", lancador=_lancador_vivo)


def test_mensagem_vazia_recusada(repo):
    with pytest.raises(ponte.ErroPonte, match="Mensagem vazia"):
        ponte.entregar("   ", lancador=_lancador_vivo)


def test_executor_morto_vira_erro_e_libera(repo):
    r = ponte.entregar("lote", lancador=lambda p: 999_999_999)
    est = ponte.conferir_estado(_exec() / r["id"])
    assert est["estado"] == ponte.ERRO
    assert est["erro"].startswith("PAROU: o processo não existe mais")
    assert ponte.em_curso() is None


def test_falha_ao_lancar_fica_visivel(repo):
    def quebra(pasta):
        raise OSError("sem python")

    with pytest.raises(ponte.ErroPonte, match="não consegui iniciar o executor"):
        ponte.entregar("lote", lancador=quebra)
    est = ponte.ler_json(ponte.ultima_execucao() / "estado.json")
    assert est["estado"] == ponte.ERRO


def test_responder_continua_a_mesma_sessao(repo):
    with pytest.raises(ponte.ErroPonte, match="Nenhuma execução"):
        ponte.responder("sim", lancador=_lancador_vivo)
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    with pytest.raises(ponte.ErroPonte, match="ainda está rodando"):
        ponte.responder("sim", lancador=_lancador_vivo)
    pasta = _exec() / r["id"]
    ponte.atualizar_estado(pasta, estado=ponte.ESPERANDO, sessao="abc-123")
    _segundo_novo()  # id novo (data e hora no nome)
    r2 = ponte.responder("pode seguir", lancador=_lancador_vivo)
    pedido = ponte.ler_json(_exec() / r2["id"] / "pedido.json")
    assert pedido == {**pedido, "resume": "abc-123", "origem": r["id"], "mensagem": "pode seguir"}


def test_responder_sem_sessao_explica(repo):
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    ponte.atualizar_estado(_exec() / r["id"], estado=ponte.ERRO, erro="login")
    with pytest.raises(ponte.ErroPonte, match="não tem sessão"):
        ponte.responder("sim", lancador=_lancador_vivo)


def test_parar_sem_execucao(repo):
    with pytest.raises(ponte.ErroPonte, match="Não há execução em curso"):
        ponte.parar()



# ── A configuração é conferida antes da entrega ─────────────────────────────
# O bridge.yaml do disco é lido de novo na hora da entrega; o servidor que já subiu segue com o que
# leu (ponte._config não muda).

INVALIDOS = [
    ("oito", "'oito'", "não é um número"),
    ("true", "True", "é um booleano, não um número"),
    ("0", "0", "precisa ser maior que zero"),
    ("-2", "-2", "precisa ser maior que zero"),
    (".inf", "inf", "não é um número finito"),
]


def _so_custo(repo, linhas: str) -> None:
    """Troca a seção custo do bridge.yaml no disco, sem recarregar a configuração da ponte."""
    arq = repo / "bridge.yaml"
    base = arq.read_text(encoding="utf-8").split("custo:")[0]
    arq.write_text(base + "custo:\n" + linhas, encoding="utf-8")


class _Lancador:
    def __init__(self):
        self.chamadas = []

    def __call__(self, pasta):
        self.chamadas.append(pasta)
        return os.getpid()


def _nada_criado(lancador) -> None:
    assert lancador.chamadas == []
    assert not _exec().exists() or not any(p.is_dir() for p in _exec().iterdir())


def test_entregar_com_bridge_yaml_quebrado_nao_cria_a_pasta(repo):
    cfg = ponte.config()
    for quebrado, trecho in (("projeto: [\n", "ilegível"), ('projeto:\n  nome: "x"\n', "mcp.servidor"), ("- uma lista\n", "não é um mapa")):
        (repo / "bridge.yaml").write_text(quebrado, encoding="utf-8")
        lancador = _Lancador()
        with pytest.raises(ponte.ErroPonte) as e:
            ponte.entregar("execute o lote", lancador=lancador)
        texto = str(e.value)
        assert texto.startswith("Entrega recusada, nada foi criado nem lançado:") and "não carrega" in texto
        assert trecho in texto and "Corrija o bridge.yaml (o doctor.ps1 mostra o mesmo motivo) e entregue de novo" in texto
        assert texto.endswith("o Claude Desktop não precisa reiniciar.") and texto.count("Corrija") == 1
        _nada_criado(lancador)
        assert ponte.config() is cfg  # o servidor que já subiu segue com o que leu


@pytest.mark.parametrize(("linha", "valor", "motivo"), INVALIDOS)
def test_parada_automatica_invalida_recusa_a_entrega_com_campo_valor_e_motivo(repo, linha, valor, motivo):
    _so_custo(repo, f"  teto_lote_usd: 8\n  parada_lote_usd: {linha}\n")
    lancador = _Lancador()
    with pytest.raises(ponte.ErroPonte) as e:
        ponte.entregar("execute o lote", lancador=lancador)
    texto = str(e.value)
    assert texto.startswith("Entrega recusada, nada foi criado nem lançado: custo.parada_lote_usd inválido")
    assert f": {valor} ({motivo})" in texto and "null para Sprint sem parada automática" in texto
    assert texto.endswith("Depois, entregue de novo; o Claude Desktop não precisa reiniciar.") and texto.count("Corrija") == 1
    _nada_criado(lancador)


@pytest.mark.parametrize(("linha", "valor", "motivo"), INVALIDOS)
def test_aviso_de_custo_invalido_nao_recusa_e_volta_no_resultado(repo, linha, valor, motivo):
    _so_custo(repo, f"  teto_lote_usd: {linha}\n")
    lancador = _Lancador()
    r = ponte.entregar("execute o lote", lancador=lancador)
    assert len(lancador.chamadas) == 1 and (_exec() / r["id"]).is_dir()
    (aviso,) = r["avisos_configuracao"]
    assert aviso.startswith("custo.teto_lote_usd inválido") and f": {valor} ({motivo})" in aviso
    assert aviso.endswith("A Sprint segue sem o aviso de custo.")
    proximo = json.loads(servidor._json(servidor._proximo_da_entrega(dict(r))))["proximo"]
    assert proximo.endswith(servidor.AVISO_CONFIGURACAO)


@pytest.mark.parametrize("linhas", ["  teto_lote_usd: 8\n", "  teto_lote_usd: null\n  parada_lote_usd: null\n",
                                    "  teto_lote_usd: 8\n  parada_lote_usd: 12\n", ""])  # fmt: skip
def test_configuracao_valida_entrega_sem_aviso(repo, linhas):
    _so_custo(repo, linhas)
    r = ponte.entregar("execute o lote", lancador=_lancador_vivo)
    assert "avisos_configuracao" not in r
    assert servidor._proximo_da_entrega(dict(r))["proximo"] == servidor.PROXIMO_ENTREGA


@pytest.mark.parametrize(("linha", "trecho"), [("autonomia: sim\n", "'sim' (é um texto, não true nem false)"),
                                               ("autonomia: 1\n", "1 (é um número, não true nem false)"),
                                               ("autonomia:\n", "None (está vazio)")])  # fmt: skip
def test_autonomia_invalida_nao_recusa_a_entrega_e_volta_no_aviso(repo, linha, trecho):
    """Autonomia inválida vale false e nunca derruba a entrega: o aviso volta em avisos_configuracao."""
    with (repo / "bridge.yaml").open("a", encoding="utf-8") as f:
        f.write(linha)
    lancador = _Lancador()
    r = ponte.entregar("execute o lote", lancador=lancador)
    assert len(lancador.chamadas) == 1 and (_exec() / r["id"]).is_dir()
    (aviso,) = r["avisos_configuracao"]
    assert aviso.startswith("autonomia inválido no bridge.yaml") and trecho in aviso and "Vale false" in aviso


@pytest.mark.parametrize("linha", ["", "autonomia: true\n", "autonomia: false\n", "autonomia: TRUE\n"])
def test_autonomia_valida_ou_ausente_entrega_sem_aviso(repo, linha):
    with (repo / "bridge.yaml").open("a", encoding="utf-8") as f:
        f.write(linha)
    r = ponte.entregar("execute o lote", lancador=_lancador_vivo)
    assert "avisos_configuracao" not in r


def test_conferir_de_novo_nao_muda_o_prefixo_nem_as_pastas(repo, tmp_path):
    cfg = ponte.config()
    outra = tmp_path / "outra"
    outra.mkdir()
    texto = (repo / "bridge.yaml").read_text(encoding="utf-8")
    (repo / "bridge.yaml").write_text(texto.replace("ponte_teste_", "outro_").replace('pasta: "."', f'pasta: "{outra.as_posix()}"'),
                                      encoding="utf-8")  # fmt: skip
    r = ponte.entregar("execute o lote", lancador=_lancador_vivo)
    assert ponte.config() is cfg and cfg.prefixo == "ponte_teste_" and cfg.raiz_projeto == repo.resolve()
    assert (cfg.execucoes / r["id"]).is_dir() and not (outra / "bridge-notes").exists()


def test_responder_com_bridge_yaml_quebrado_nao_muda_a_execucao_de_origem(repo):
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    origem = _exec() / r["id"]
    ponte.atualizar_estado(origem, estado=ponte.ESPERANDO, sessao="abc-123")
    antes = {p.name: p.read_bytes() for p in origem.iterdir()}
    for quebrado in ("projeto: [\n", None):
        if quebrado is None:
            _so_custo(repo, "  parada_lote_usd: -1\n")
        else:
            (repo / "bridge.yaml").write_text(quebrado, encoding="utf-8")
        lancador = _Lancador()
        with pytest.raises(ponte.ErroPonte, match="^Entrega recusada, nada foi criado nem lançado"):
            ponte.responder("pode seguir", lancador=lancador)
        assert lancador.chamadas == [] and ponte.execucoes() == [origem]
        assert {p.name: p.read_bytes() for p in origem.iterdir()} == antes


def test_responder_com_aviso_de_custo_invalido_segue_e_avisa(repo):
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    ponte.atualizar_estado(_exec() / r["id"], estado=ponte.ESPERANDO, sessao="abc-123")
    _so_custo(repo, "  teto_lote_usd: zero\n")
    _segundo_novo()  # id novo (data e hora no nome)
    r2 = ponte.responder("pode seguir", lancador=_lancador_vivo)
    assert r2["avisos_configuracao"][0].startswith("custo.teto_lote_usd inválido")
    assert ponte.ler_json(_exec() / r2["id"] / "pedido.json")["resume"] == "abc-123"

# ── Leitura das notas ────────────────────────────────────────────────────────


def test_ultimo_bilhete_de_volta_ignora_o_do_chat(repo):
    b = ponte.ultimo_bilhete_de_volta()
    assert b.startswith("🟪 BILHETE · Claude Code → Claude do chat · 06/05/2026 09:55")
    assert b.endswith("Volte ao Claude do chat e cole este bilhete.")
    assert "Lote: 13" not in b
    _bilhete_novo(repo, "13 · ponte")
    b = ponte.ultimo_bilhete_de_volta()
    assert "Lote: 13 · ponte" in b and ponte.hora_do_bilhete(b) == "06/05/2026 12:00"


def test_sem_bilhete_de_volta(repo):
    _ponte_md(repo).write_text("# Ponte\n", encoding="utf-8")
    assert ponte.ultimo_bilhete_de_volta() is None


def test_andamento_traz_itens_e_execucao(repo):
    r = ponte.resumo_andamento()
    assert r["execucao"] is None and "Item 2" in r["andamento"]
    assert "## Bilhetes" not in r["andamento"]
    ponte.entregar("lote 14", lancador=_lancador_vivo)
    r = ponte.resumo_andamento()
    assert r["execucao"]["estado"] == ponte.RODANDO
    assert r["ultimos_eventos"][0]["tipo"] == "entregue"


class _RelogioParado(datetime):
    """O relógio da ponte parado num instante só: toda execução nasce no mesmo microssegundo."""

    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 26, 21, 0, 5, 123456)


def test_execucoes_no_mesmo_instante_ficam_na_ordem_de_criacao(repo, monkeypatch):
    monkeypatch.setattr(ponte, "datetime", _RelogioParado)
    criados = []
    for _ in range(12):
        r = ponte.entregar("lote", lancador=lambda p: 999_999_999)
        ponte.atualizar_estado(_exec() / r["id"], estado=ponte.TERMINADO, fim=ponte.agora())
        criados.append(r["id"])
    assert len(set(criados)) == 12  # nenhum id repetido
    assert [p.name for p in ponte.execucoes()] == criados  # a ordem dos nomes é a ordem de criação
    assert ponte.ultima_execucao().name == criados[-1] and ponte.resumo_andamento()["execucao"]["id"] == criados[-1]
    assert criados[0] == "20261226-210005-123456" and criados[1] == "20261226-210005-123457"


def test_novo_id_nunca_reaproveita_nem_volta_e_os_antigos_valem(tmp_path):
    base = tmp_path / "execucoes"
    t = datetime(2026, 12, 26, 21, 0, 5, 999999)
    assert ponte.novo_id(base, t) == "20261226-210005-999999"  # sem a pasta
    for nome in ("20261226-210005-999999", "20261226-205959-abc123", "20261226-210006-zzzzzz", "99999999-999999-999999"):
        (base / nome).mkdir(parents=True)
    # já existe: o seguinte, que vira o segundo seguinte
    assert ponte.novo_id(base, t) == "20261226-210006-000000"
    # relógio que voltou: continua depois do último id do formato novo
    assert ponte.novo_id(base, datetime(2026, 12, 26, 20, 0, 0)) == "20261226-210006-000000"
    # os ids antigos seguem valendo na lista e na leitura
    assert "20261226-205959-abc123" in [p.name for p in ponte.execucoes(base)]
    assert ponte._RX_ID_EXECUCAO.match("20261226-205959-abc123") and ponte._RX_ID_EXECUCAO.match("20261226-210006-000000")


def test_andamento_devolve_o_caminho_do_arquivo_da_revisao(repo):
    r = ponte.entregar("lote 14", lancador=_lancador_vivo)
    ex = ponte.resumo_andamento()["execucao"]
    arq = repo / "bridge-notes" / "revisoes" / f"{r['id']}.json"
    assert ex["arquivo_revisao"] == str(arq) and ex["revisao_gravada"] is False
    arq.parent.mkdir(parents=True)
    arq.write_text("{}", encoding="utf-8")
    assert ponte.resumo_andamento()["execucao"]["revisao_gravada"] is True
    assert json.loads(servidor.andamento())["execucao"]["arquivo_revisao"] == str(arq)


def test_andamento_tokens_e_modelo_rodando_so_o_que_tem_fonte(repo):
    r = ponte.entregar("lote 14", lancador=_lancador_vivo)
    ex = ponte.resumo_andamento()["execucao"]
    assert (ex["tokens"], ex["tokens_motivo"]) == (None, ponte.TOKENS_SO_NO_FIM)
    assert (ex["modelo"], ex["modelo_motivo"]) == (None, ponte.MODELO_AINDA_NAO)
    ponte.atualizar_estado(_exec() / r["id"], modelo="claude-opus-5-5")  # o evento inicio chegou
    ex = ponte.resumo_andamento()["execucao"]
    assert (ex["modelo"], ex["modelo_motivo"]) == ("claude-opus-5-5", None)
    assert ex["tokens"] is None and ex["tokens_motivo"] == ponte.TOKENS_SO_NO_FIM  # nunca estimado


@pytest.mark.parametrize(
    ("campos", "tokens", "motivo_tokens", "modelo", "motivo_modelo"),
    [
        ({"estado": "terminado", "custo_usd": 1.0, "turnos": 3, "modelo": "m-1",
          "tokens": {"entrada": 1, "saida": 2, "cache_criado": 3, "cache_lido": 4}},
         {"entrada": 1, "saida": 2, "cache_criado": 3, "cache_lido": 4}, None, "m-1", None),
        ({"estado": "terminado", "custo_usd": 1.0, "turnos": 3}, None, "TOKENS_DE_ANTES", None, "MODELO_SEM"),
        ({"estado": "erro", "erro": "x", "modelo": "m-1"}, None, "SEM_RESULTADO", "m-1", None),
        ({"estado": "esperando resposta", "custo_usd": 1.0, "tokens": None, "modelo": "m-1"}, None, "TOKENS_SEM_USAGE", "m-1", None),
    ],
)  # fmt: skip
def test_andamento_tokens_e_modelo_terminada_do_estado(repo, campos, tokens, motivo_tokens, modelo, motivo_modelo):
    r = ponte.entregar("lote 14", lancador=lambda p: 999_999_999)
    ponte.atualizar_estado(_exec() / r["id"], fim=ponte.agora(), **campos)
    ex = ponte.resumo_andamento()["execucao"]
    esperado = {"SEM_RESULTADO": ponte.TOKENS_SEM_RESULTADO.format(estado=campos["estado"])}.get(motivo_tokens)
    esperado = esperado or (getattr(ponte, motivo_tokens) if motivo_tokens else None)
    assert (ex["tokens"], ex["tokens_motivo"]) == (tokens, esperado)
    assert (ex["modelo"], ex["modelo_motivo"]) == (modelo, getattr(ponte, motivo_modelo) if motivo_modelo else None)


def test_andamento_tokens_e_modelo_depois_do_executor_e_pelo_servidor(repo):
    _executar(ClienteQueEscreve)
    dados = json.loads(servidor.andamento())["execucao"]
    assert dados["modelo"] == "modelo-falso" and dados["modelo_motivo"] is None
    assert dados["tokens"] == {"entrada": 10, "saida": 5, "cache_criado": 2, "cache_lido": 3}
    assert dados["tokens_motivo"] is None


# ── Executor (cliente falso, no mesmo processo) ──────────────────────────────


class ClienteQueEscreve(executor.ClienteFalso):
    lote = "13 · ponte"

    async def receive_response(self):
        _bilhete_novo(ponte.config().raiz_auto_bridge, self.lote)
        async for m in super().receive_response():
            yield m


def _executar(fabrica) -> dict:
    r = ponte.entregar("execute o lote", lancador=lambda p: os.getpid())
    return asyncio.run(executor.executar(_exec() / r["id"], fabrica))


def test_executor_terminado_com_bilhete_novo(repo):
    est = _executar(ClienteQueEscreve)
    assert est["estado"] == ponte.TERMINADO
    assert est["sessao"] == "sessao-falsa" and est["turnos"] == 1
    pasta = ponte.ultima_execucao()
    saida = (pasta / "saida.md").read_text(encoding="utf-8")
    assert saida == "recebi: " + executor.mensagem_do_pedido("execute o lote")
    tipos = [e["tipo"] for e in ponte.ler_eventos(pasta)]
    assert tipos == ["entregue", "pedido", "inicio", "texto", "resultado", "fim"]


def test_executor_bilhete_parcial_espera_resposta(repo):
    class Parcial(ClienteQueEscreve):
        lote = "13 parcial: esperando a rodada real"

    est = _executar(Parcial)
    assert est["estado"] == ponte.ESPERANDO and "parcial" in est["motivo"]


def test_executor_sem_bilhete_espera_resposta(repo):
    est = _executar(executor.ClienteFalso)
    assert est["estado"] == ponte.ESPERANDO and "sem bilhete" in est["motivo"]


# ── Execução que volta vazia (zero turnos no resultado do SDK, sem bilhete novo) ──
# Caso real: uma continuação terminou em 10 s com zero turnos, sem erro e sem bilhete novo, e o
# motivo gravado não dizia que nada tinha sido feito.

MOTIVO_ANTIGO = "o turno terminou sem bilhete de volta novo no ponte.md; leia o fim em saida.md"


def _cliente_com_turnos(turnos, erro: bool = False, bilhete: bool = False):
    class Cliente(ClienteQueEscreve if bilhete else executor.ClienteFalso):
        async def receive_response(self):
            async for m in super().receive_response():
                if type(m).__name__ == "ResultMessage":
                    m.num_turns, m.is_error = turnos, erro
                yield m

    return Cliente


def _continuar(fabrica) -> dict:
    """Uma primeira execução que espera resposta e a continuação dela (responder) com `fabrica`."""
    _executar(executor.ClienteFalso)
    r = ponte.responder("continue o lote", lancador=lambda p: os.getpid())
    return asyncio.run(executor.executar(_exec() / r["id"], fabrica))


def test_continuacao_com_zero_turnos_volta_vazia(repo):
    est = _continuar(_cliente_com_turnos(0))
    assert est["estado"] == ponte.ESPERANDO and est["vazia"] is True
    assert est["motivo"] != MOTIVO_ANTIGO
    for t in ("a continuação voltou vazia", "zero turnos", "nada foi feito", "a mesma mensagem pode ser reenviada"):
        assert t in est["motivo"], (t, est["motivo"])
    assert "pergunta" not in est["motivo"]
    # o responder continua aceito, com a mesma sessão
    r = ponte.responder("continue o lote", lancador=lambda p: os.getpid())
    assert ponte.ler_json(_exec() / r["id"] / "pedido.json")["resume"] == "sessao-falsa"


def test_primeira_entrega_com_zero_turnos_volta_vazia(repo):
    est = _executar(_cliente_com_turnos(0))
    assert est["estado"] == ponte.ESPERANDO and est["vazia"] is True
    for t in ("a entrega voltou vazia", "zero turnos", "a Sprint não começou", "nada foi feito",
              "a mesma mensagem pode ser reenviada"):  # fmt: skip
        assert t in est["motivo"], (t, est["motivo"])
    assert "continuação" not in est["motivo"]


def test_andamento_e_proximo_da_execucao_vazia(repo):
    _continuar(_cliente_com_turnos(0))
    resp = json.loads(servidor.andamento())
    assert resp["execucao"]["estado"] == ponte.ESPERANDO and resp["execucao"]["vazia"] is True
    texto = resp["proximo"]
    for t in ("voltou vazia", "nada foi feito", "Conte ao Product Owner", "não é uma pergunta do Claude Code",
              "a mesma mensagem", "ponte_teste_responder", "só com o sim do Product Owner", "nunca reenvia sozinha"):  # fmt: skip
        assert t in texto, (t, texto)
    assert "bilhete parcial" not in texto
    _sem_nome_de_agendar(texto)


@pytest.mark.parametrize(
    ("turnos", "erro", "bilhete", "estado"),
    [
        (1, False, False, ponte.ESPERANDO),  # um turno sem bilhete: como hoje
        (None, False, False, ponte.ESPERANDO),  # turnos ausentes não é zero: como hoje
        (0, True, False, ponte.ERRO),  # zero turnos com erro: erro
        (0, False, True, ponte.TERMINADO),  # zero turnos com bilhete novo: terminado
    ],
)
def test_so_zero_turnos_sem_erro_e_sem_bilhete_volta_vazia(repo, turnos, erro, bilhete, estado):
    est = _continuar(_cliente_com_turnos(turnos, erro=erro, bilhete=bilhete))
    assert est["estado"] == estado, est
    assert "vazia" not in est
    if estado == ponte.ESPERANDO:
        assert est["motivo"] == MOTIVO_ANTIGO
    resp = json.loads(servidor.andamento())
    assert resp["execucao"]["vazia"] is False and "voltou vazia" not in resp["proximo"]


def test_estado_antigo_sem_o_campo_vazia(repo):
    resp = _andamento_no_estado(repo, ponte.ESPERANDO)
    assert resp["execucao"]["vazia"] is False
    assert resp["proximo"] == servidor.PROXIMO_ANDAMENTO[ponte.ESPERANDO]


def test_executor_erro_do_sdk_fica_visivel(repo):
    class Quebra(executor.ClienteFalso):
        async def connect(self):
            raise RuntimeError("Invalid API key · Please run /login")

    est = _executar(Quebra)
    assert est["estado"] == ponte.ERRO and "/login" in est["erro"]


def test_buffer_do_sdk_maior_e_regra_da_imagem(repo):
    """Buffer de 20 MB nas opções e a regra do tamanho de imagem no APENDICE."""
    pasta = repo / "x"
    pasta.mkdir()
    op = executor.montar_opcoes({}, pasta)
    assert op["max_buffer_size"] == executor.BUFFER_MAXIMO == 20 * 1024 * 1024
    assert "500 KB" in executor.APENDICE and "imagem" in executor.APENDICE.lower()


def test_opcoes_do_claude_code_sem_ponte_bridge_yaml(repo):
    """O executor tem PONTE_BRIDGE_YAML (fixture repo); as opções do Claude Code não a levam."""
    pasta = repo / "x"
    pasta.mkdir()
    assert os.environ.get(configuracao.VARIAVEL)
    op = executor.montar_opcoes({}, pasta)
    assert configuracao.VARIAVEL not in op["env"]
    assert op["env"] == {"ENABLE_CLAUDEAI_MCP_SERVERS": "false"}


def test_claude_code_nasce_sem_ponte_bridge_yaml(repo):
    """O SDK herda o os.environ do executor ao abrir o Claude Code (no connect): nesse momento a
    variável não está lá; depois volta, e a execução segue com o bridge.yaml certo."""
    vistos: list = []
    arquivo = os.environ[configuracao.VARIAVEL]

    class Espia(executor.ClienteFalso):
        def __init__(self, opcoes):
            super().__init__(opcoes)
            vistos.append(os.environ.get(configuracao.VARIAVEL))

        async def connect(self):
            vistos.append(os.environ.get(configuracao.VARIAVEL))
            vistos.append({**os.environ, **self.opcoes["env"]}.get(configuracao.VARIAVEL))

    est = _executar(Espia)
    assert vistos == [None, None, None]
    assert os.environ[configuracao.VARIAVEL] == arquivo
    assert est["estado"] == ponte.ESPERANDO  # terminou normal (sem bilhete novo)


def test_variavel_volta_mesmo_se_o_claude_code_nao_sobe(repo):
    arquivo = os.environ[configuracao.VARIAVEL]

    class Quebra(executor.ClienteFalso):
        async def connect(self):
            raise RuntimeError("falhou ao subir")

    est = _executar(Quebra)
    assert est["estado"] == ponte.ERRO
    assert os.environ[configuracao.VARIAVEL] == arquivo


def test_executor_buffer_estourado_vem_com_motivo_e_dica(repo):
    """Se o buffer estourar mesmo assim, o erro traz o motivo original e a dica."""

    class CLIJSONDecodeError(Exception):
        def __init__(self, line, original_error):
            self.line, self.original_error = line, original_error
            super().__init__(f"Failed to decode JSON: {line[:100]}...")

    class Estoura(executor.ClienteFalso):
        async def query(self, texto):
            raise CLIJSONDecodeError(
                '{"type":"user"', ValueError("Buffer size 25000000 exceeds limit 20971520")
            )

    est = _executar(Estoura)
    assert est["estado"] == ponte.ERRO
    assert "CLIJSONDecodeError" in est["erro"] and "exceeds limit" in est["erro"]
    assert "imagem grande" in est["erro"] and "500 KB" in est["erro"]
    # erro comum não ganha a dica
    assert "imagem" not in executor.motivo_do_erro(RuntimeError("Invalid API key"))


def test_executor_para_pelo_sinal(repo, monkeypatch):
    monkeypatch.setenv("PONTE_FALSO_S", "30")
    monkeypatch.setattr(executor, "INTERVALO_PARAR_S", 0.05)
    r = ponte.entregar("lote", lancador=lambda p: os.getpid())
    pasta = _exec() / r["id"]
    (pasta / "parar").write_text("x", encoding="utf-8")
    inicio = time.monotonic()
    est = asyncio.run(executor.executar(pasta, executor.ClienteFalso))
    assert est["estado"] == ponte.PARADO and time.monotonic() - inicio < 10


def test_opcoes_bloqueiam_o_que_o_lote_nao_usa(repo):
    pasta = repo / "x"
    pasta.mkdir()
    op = executor.montar_opcoes({"resume": "s1"}, pasta)
    assert op["cwd"] == str(ponte.config().raiz_projeto) and op["resume"] == "s1"
    assert op["permission_mode"] == "auto"
    assert op["strict_mcp_config"] is True and op["mcp_servers"] == {}
    assert op["env"]["ENABLE_CLAUDEAI_MCP_SERVERS"] == "false"
    assert {"AskUserQuestion", "WebFetch", "WebSearch", "CronCreate"} <= set(op["disallowed_tools"])
    assert "project" in op["setting_sources"]
    op["stderr"]("linha do CLI")
    assert "linha do CLI" in (pasta / "stderr.log").read_text(encoding="utf-8")


def test_apendice_usa_o_servidor_e_os_caminhos_do_bridge_yaml(repo):
    texto = executor.apendice()
    assert "ponte ponte-testes" in texto
    assert "bridge-notes/ponte.md" in texto and "bridge-notes/andamento.md" in texto
    assert "{" not in texto  # nenhum campo sem preencher


def test_traduzir_ferramenta_e_inicio():
    class ToolUseBlock:
        name, input = "Bash", {"command": "uv run pytest", "description": "Roda os testes"}

    evs = executor.traduzir(executor.AssistantMessage([ToolUseBlock()]))
    assert evs == [{"tipo": "comando", "texto": "uv run pytest"}]
    ini = executor.traduzir(
        executor.SystemMessage(
            {"session_id": "s", "tools": ["Read"], "mcp_servers": [{"name": "a"}]}
        )
    )
    assert ini[0]["sessao"] == "s" and ini[0]["mcp"] == ["a"] and ini[0]["ferramentas"] == ["Read"]


# ── Servidor MCP ─────────────────────────────────────────────────────────────


def test_servidor_tem_as_sete_ferramentas_com_o_prefixo():
    nomes = {t.name for t in asyncio.run(servidor.mcp.list_tools())}
    assert len(configuracao.ACOES) == 7 and {"placar", "checar"} <= set(configuracao.ACOES)
    assert nomes == {f"ponte_teste_{a}" for a in configuracao.ACOES}


def test_servidor_bilhete_e_erro_visivel(repo):
    assert "Lote: 12" in servidor.bilhete()
    _ponte_md(repo).write_text("# Ponte\n", encoding="utf-8")
    with pytest.raises(ponte.ErroPonte):
        servidor.bilhete()
    assert json.loads(servidor.andamento())["execucao"] is None


# ── O "proximo": o chat volta sozinho para buscar o resultado ────────────────

# nomes de ferramenta de agendar mudam com a versão do Claude Desktop: o texto nunca cita um
NOMES_DE_AGENDAR = ("schedule", "cron", "timer", "remind", "lembrete", "mcp__")


def _sem_nome_de_agendar(texto: str) -> None:
    assert not [n for n in NOMES_DE_AGENDAR if n in texto.lower()], texto


def test_proximo_da_entrega_e_da_resposta_manda_agendar_a_volta(repo, monkeypatch):
    monkeypatch.setattr(ponte, "entregar", lambda m, **k: {"id": "x", "avisos_molde": []})
    monkeypatch.setattr(ponte, "responder", lambda m, **k: {"id": "y"})
    for texto in (json.loads(servidor.entregar("lote"))["proximo"],
                  json.loads(servidor.responder("segue"))["proximo"]):  # fmt: skip
        agendar = texto.index("Agende agora, nesta mesma resposta, uma volta a esta conversa")
        volta = texto.index("ponte_teste_andamento")
        fim = texto.index("ponte_teste_bilhete")
        sem = texto.index('"terminou"')
        assert agendar < volta < fim < sem, texto  # nesta ordem
        assert "daqui a 10 minutos" in texto and "diga a hora ao Product Owner" in texto
        assert "sem esperar a pergunta" in texto and "observa" in texto
        _sem_nome_de_agendar(texto)


def test_proximo_da_entrega_diz_que_a_volta_so_confere(repo, monkeypatch):
    """A mensagem agendada só confere e conta: na volta, nada de lote novo, junção ou publicação."""
    monkeypatch.setattr(ponte, "entregar", lambda m, **k: {"id": "x", "avisos_molde": []})
    monkeypatch.setattr(ponte, "responder", lambda m, **k: {"id": "y"})
    for texto in (json.loads(servidor.entregar("lote"))["proximo"],
                  json.loads(servidor.responder("segue"))["proximo"]):  # fmt: skip
        assert "só conferir e contar o resultado" in texto, texto
        for t in ("não entrega outra Sprint", "não junta branch", "não publica", "mesmo com um sim dado antes",
                  "à espera da resposta dele"):  # fmt: skip
            assert t in texto, (t, texto)
        assert texto.index("não publica") < texto.index('"terminou"'), texto


def test_proximo_do_andamento_terminado_diz_que_a_volta_so_confere(repo):
    resp = _andamento_no_estado(repo, ponte.TERMINADO)
    for t in ("não entregue outra Sprint", "não junte branch", "não publique"):
        assert t in resp["proximo"], (t, resp["proximo"])


def test_proximo_da_entrega_com_avisos_do_molde_continua_com_a_volta(repo, monkeypatch):
    monkeypatch.setattr(ponte, "entregar", lambda m, **k: {"id": "x", "avisos_molde": ["sem FIM"]})
    texto = json.loads(servidor.entregar("lote"))["proximo"]
    assert "Agende agora" in texto and "ponte_teste_checar" in texto


def _andamento_no_estado(repo, estado: str | None, lancador=lambda p: os.getpid()) -> dict:
    r = ponte.entregar("lote", lancador=lancador)
    if estado is not None:
        ponte.atualizar_estado(_exec() / r["id"], estado=estado)
    return json.loads(servidor.andamento())


@pytest.mark.parametrize(
    ("estado", "trechos"),
    [
        (ponte.RODANDO, ("agende outra volta", "10 minutos", "diga a hora ao Product Owner")),
        (ponte.TERMINADO, ("ponte_teste_bilhete", "confira", "sem esperar a pergunta", "Voltar não é aprovar")),
        (ponte.ESPERANDO, ("ponte_teste_bilhete", "explique", "o que o Product Owner decide", "ponte_teste_responder")),
        (ponte.PARADO, ("interrompida", "explique", "o que o Product Owner decide")),
        (ponte.ERRO, ("erro", "explique", "o que o Product Owner decide")),
    ],
)
def test_proximo_do_andamento_em_cada_estado(repo, estado, trechos):
    resp = _andamento_no_estado(repo, estado)
    assert resp["execucao"]["estado"] == estado
    for t in trechos:
        assert t in resp["proximo"], (estado, resp["proximo"])
    _sem_nome_de_agendar(resp["proximo"])


def test_proximo_do_andamento_com_parou(repo):
    resp = _andamento_no_estado(repo, None, lancador=lambda p: 999_999_999)
    assert "PAROU" in resp and resp["proximo"].startswith("PAROU")
    assert "explique" in resp["proximo"].lower() and "o que o Product Owner decide" in resp["proximo"]


def _parou_de_mentira(repo) -> tuple[Path, dict]:
    """Uma execução "rodando" com um pid que não existe (nenhum processo de verdade é encerrado)."""
    r = ponte.entregar("lote", lancador=lambda p: 999_999_999)
    pasta = _exec() / r["id"]
    return pasta, {n: (pasta / n).read_bytes() for n in ("estado.json", "eventos.jsonl")}


def test_andamento_so_leitura_conta_o_parou_sem_gravar(repo, monkeypatch):
    pasta, antes = _parou_de_mentira(repo)
    monkeypatch.setenv(ponte.SO_LEITURA, "1")
    resp = json.loads(servidor.andamento())
    assert resp["PAROU"].startswith("PAROU: o processo não existe mais") and resp["proximo"].startswith("PAROU")
    assert resp["execucao"]["estado"] == ponte.ERRO and resp["execucao"]["parou"]["ultimo_evento"]
    assert {n: (pasta / n).read_bytes() for n in antes} == antes
    assert sorted(x.name for x in pasta.iterdir()) == ["estado.json", "eventos.jsonl", "pedido.json"]


def test_andamento_do_chat_continua_gravando_o_parou(repo, monkeypatch):
    pasta, antes = _parou_de_mentira(repo)
    monkeypatch.delenv(ponte.SO_LEITURA, raising=False)
    resp = json.loads(servidor.andamento())
    assert "PAROU" in resp
    est = ponte.ler_json(pasta / "estado.json")
    assert est["estado"] == ponte.ERRO and est["parou"] and est["fim"] and est["erro"].startswith("PAROU")
    assert ponte.ler_eventos(pasta)[-1]["tipo"] == "erro"
    assert {n: (pasta / n).read_bytes() for n in antes} != antes


def test_proximo_do_andamento_sem_execucao_nenhuma_nao_da_erro(repo):
    resp = json.loads(servidor.andamento())
    assert resp["execucao"] is None and "Nenhuma execução" in resp["proximo"]
    assert "agende" not in resp["proximo"].lower()


def test_instrucoes_e_descricao_da_entrega_falam_da_volta():
    entregar = next(t for t in asyncio.run(servidor.mcp.list_tools()) if t.name == "ponte_teste_entregar")
    for texto in (servidor.mcp.instructions, entregar.description):
        assert "agende" in texto.lower() and "volta a esta conversa" in texto, texto
        _sem_nome_de_agendar(texto)


# ── A autonomia do chat: a ponte devolve o valor e o proximo muda com ele ────


def _autonomia(repo, linha: str | None) -> None:
    """Põe (ou tira, com None) a linha autonomia no bridge.yaml do disco, sem recarregar a ponte."""
    arq = repo / "bridge.yaml"
    texto = "".join(x for x in arq.read_text(encoding="utf-8").splitlines(keepends=True) if not x.startswith("autonomia:"))
    arq.write_text(texto + (linha or ""), encoding="utf-8")


def _entrega_e_resposta(monkeypatch) -> list[dict]:
    """A entrega e a resposta pelo servidor, com o entregar e o responder da ponte trocados só aqui dentro: na volta,
    o resto do teste segue com o repo do teste e com as trocas do conftest (sem o start.ps1 de verdade)."""
    with pytest.MonkeyPatch.context() as m:
        m.setattr(ponte, "entregar", lambda m_, **k: {"id": "x", "avisos_molde": []})
        m.setattr(ponte, "responder", lambda m_, **k: {"id": "y"})
        return [json.loads(servidor.entregar("lote")), json.loads(servidor.responder("segue"))]


@pytest.mark.parametrize("linha", [None, "autonomia: false\n"])
def test_autonomia_false_ou_ausente_devolve_false_e_os_textos_de_hoje(repo, monkeypatch, linha):
    """Com false (ou sem o campo, a cópia instalada antes dele): o proximo de hoje, palavra por palavra."""
    _autonomia(repo, linha)
    for r in _entrega_e_resposta(monkeypatch):
        assert r["autonomia"] is False and r["proximo"] == servidor.PROXIMO_ENTREGA
    for estado in (ponte.RODANDO, ponte.TERMINADO, ponte.ESPERANDO, ponte.PARADO, ponte.ERRO):
        resp = _andamento_no_estado(repo, estado)
        assert resp["autonomia"] is False and "aviso_autonomia" not in resp
        assert resp["proximo"] == servidor.PROXIMO_ANDAMENTO[estado], estado
        ponte.atualizar_estado(_exec() / resp["execucao"]["id"], estado=ponte.TERMINADO)
        _segundo_novo()  # id novo (data e hora no nome)


def test_os_textos_de_hoje_nao_mudaram():
    """Os textos com false são os de antes deste lote (trechos que só existiam neles)."""
    assert servidor.PROXIMO_ENTREGA.startswith("Agende agora, nesta mesma resposta, uma volta a esta conversa para daqui a 10 "
                                               "minutos e diga a hora ao Product Owner; a mensagem agendada pede só conferir e contar o resultado.")  # fmt: skip
    assert "Na volta, o chat não entrega outra Sprint, não junta branch e não publica, mesmo com um sim dado antes" in servidor.PROXIMO_ENTREGA
    assert servidor.PROXIMO_ANDAMENTO[ponte.TERMINADO].endswith(
        "Voltar não é aprovar: não entregue outra Sprint, não junte branch e não publique; o que depende do Product Owner fica "
        "preparado, à espera da resposta dele.")  # fmt: skip
    assert servidor.PROXIMO_ANDAMENTO[ponte.RODANDO] == (
        "Ainda rodando: diga ao Product Owner, em uma linha, em que tarefa está, agende outra volta a esta conversa para daqui a "
        "10 minutos e diga a hora ao Product Owner.")  # fmt: skip


NUNCA_COM_AUTONOMIA = ("publicar no GitHub público", "reiniciar programa", "aprovar pedido de permissão",
                       "contornar passo barrado", "seguir Sprint parada, com erro, vazia ou esperando")  # fmt: skip


@pytest.mark.parametrize("linha", ["autonomia: true\n", "autonomia: TRUE\n"])
def test_autonomia_true_na_entrega_e_na_resposta_pede_revisar_e_seguir_a_fila(repo, monkeypatch, linha):
    _autonomia(repo, linha)
    for r in _entrega_e_resposta(monkeypatch):
        texto = r["proximo"]
        assert r["autonomia"] is True and texto == servidor.PROXIMO_ENTREGA_AUTONOMIA
        assert "a mensagem agendada pede conferir, revisar e, passando em todos os critérios, seguir a fila" in texto
        for t in ("revise pelos critérios do trabalho.md §9", "grave a revisão (bridge-notes/revisoes/<id da execução>.json)",
                  "leve o Item do Backlog a Entregue", "entregue a próxima Sprint da fila aprovada pelo Product Owner, com a junção na tarefa 1",
                  "conte ao Product Owner o que aprovou, por quê, e o que vale ele olhar",
                  "Falhando um, ou sem próxima Sprint na fila, pare e conte ao Product Owner", *NUNCA_COM_AUTONOMIA):  # fmt: skip
            assert t in texto, (t, texto)
        ordem = [texto.index(x) for x in ("Agende agora", "ponte_teste_andamento", "ponte_teste_bilhete", "Nunca,", '"terminou"')]
        assert ordem == sorted(ordem), texto
        assert "só conferir e contar" not in texto and "não entrega outra Sprint" not in texto
        _sem_nome_de_agendar(texto)


def test_autonomia_true_no_andamento_muda_so_rodando_e_terminado(repo):
    """Com true: rodando pede a mensagem agendada nova; terminado, revisar e seguir a fila. Esperando,
    parado, erro, PAROU e vazia esperam o dono, com o texto de hoje."""
    _autonomia(repo, "autonomia: true\n")
    for estado in (ponte.RODANDO, ponte.TERMINADO, ponte.ESPERANDO, ponte.PARADO, ponte.ERRO):
        resp = _andamento_no_estado(repo, estado)
        assert resp["autonomia"] is True
        esperado = servidor.PROXIMO_ANDAMENTO_AUTONOMIA.get(estado, servidor.PROXIMO_ANDAMENTO[estado])
        assert resp["proximo"] == esperado, estado
        ponte.atualizar_estado(_exec() / resp["execucao"]["id"], estado=ponte.TERMINADO)
        _segundo_novo()  # id novo (data e hora no nome)
    terminado = servidor.PROXIMO_ANDAMENTO_AUTONOMIA[ponte.TERMINADO]
    assert terminado.startswith("Terminado: leia o bilhete com ponte_teste_bilhete")
    for t in ("revise pelos critérios do trabalho.md §9", "leve o Item do Backlog a Entregue", "fila aprovada pelo Product Owner", *NUNCA_COM_AUTONOMIA):
        assert t in terminado, t
    assert servidor.PROXIMO_ANDAMENTO_AUTONOMIA[ponte.RODANDO].endswith(
        "seguir a fila.") and "10 minutos" in servidor.PROXIMO_ANDAMENTO_AUTONOMIA[ponte.RODANDO]  # fmt: skip
    for estado in (ponte.ESPERANDO, ponte.PARADO, ponte.ERRO):
        assert estado not in servidor.PROXIMO_ANDAMENTO_AUTONOMIA


def test_autonomia_true_com_lote_parado_parou_e_vazio_espera_o_dono(repo):
    _autonomia(repo, "autonomia: true\n")
    resp = _andamento_no_estado(repo, ponte.PARADO)
    assert resp["autonomia"] is True and resp["proximo"] == servidor.PROXIMO_ANDAMENTO[ponte.PARADO]
    ponte.atualizar_estado(_exec() / resp["execucao"]["id"], estado=ponte.ESPERANDO, vazia=True)
    resp = json.loads(servidor.andamento())
    assert resp["execucao"]["vazia"] is True and resp["proximo"] == servidor.PROXIMO_VAZIA
    ponte.atualizar_estado(_exec() / resp["execucao"]["id"], estado=ponte.TERMINADO, vazia=False)
    _segundo_novo()  # id novo
    resp = _andamento_no_estado(repo, None, lancador=lambda p: 999_999_999)
    assert resp["autonomia"] is True and resp["proximo"] == servidor.PROXIMO_PAROU


def test_autonomia_true_com_aviso_de_configuracao(repo, monkeypatch):
    """true e um aviso de custo inválido: o texto com autonomia e o aviso no fim."""
    _so_custo(repo, "  teto_lote_usd: zero\n")
    _autonomia(repo, "autonomia: true\n")
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    r = json.loads(servidor._json(servidor._proximo_da_entrega(r)))
    assert r["autonomia"] is True and len(r["avisos_configuracao"]) == 1
    assert r["proximo"] == servidor.PROXIMO_ENTREGA_AUTONOMIA + servidor.AVISO_CONFIGURACAO


@pytest.mark.parametrize("linha", ["autonomia: sim\n", "autonomia: 1\n", "autonomia:\n"])
def test_autonomia_invalida_vale_false_com_o_aviso(repo, linha):
    _autonomia(repo, linha)
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    r = json.loads(servidor._json(servidor._proximo_da_entrega(r)))
    assert r["autonomia"] is False and r["avisos_configuracao"][0].startswith("autonomia inválido")
    assert r["proximo"] == servidor.PROXIMO_ENTREGA + servidor.AVISO_CONFIGURACAO
    ponte.atualizar_estado(_exec() / r["id"], estado=ponte.TERMINADO)
    resp = json.loads(servidor.andamento())
    assert resp["autonomia"] is False and resp["aviso_autonomia"].startswith("autonomia inválido")
    assert resp["proximo"] == servidor.PROXIMO_ANDAMENTO[ponte.TERMINADO] + servidor.AVISO_AUTONOMIA


def test_autonomia_trocada_entre_duas_chamadas_vale_na_seguinte(repo):
    """Mudar o bridge.yaml vale na consulta seguinte, sem recarregar a configuração da ponte."""
    cfg = ponte.config()
    _autonomia(repo, "autonomia: true\n")
    r = _andamento_no_estado(repo, ponte.TERMINADO)
    assert r["autonomia"] is True and r["proximo"] == servidor.PROXIMO_ANDAMENTO_AUTONOMIA[ponte.TERMINADO]
    _autonomia(repo, "autonomia: false\n")
    r = json.loads(servidor.andamento())
    assert r["autonomia"] is False and r["proximo"] == servidor.PROXIMO_ANDAMENTO[ponte.TERMINADO]
    _autonomia(repo, None)
    assert json.loads(servidor.andamento())["autonomia"] is False
    assert ponte.config() is cfg


def test_instrucoes_e_descricoes_falam_da_autonomia():
    ferramentas = {t.name: t.description for t in asyncio.run(servidor.mcp.list_tools())}
    assert "campo autonomia" in servidor.mcp.instructions and "só confere e conta" in servidor.mcp.instructions
    for acao in ("entregar", "andamento", "responder"):
        assert "autonomia" in ferramentas[f"ponte_teste_{acao}"], acao


# ── Executor destacado de verdade (processo à parte, cliente falso) ──────────


def _esperar(pasta: Path, estados, limite_s: float = 60) -> dict:
    fim = time.monotonic() + limite_s
    while time.monotonic() < fim:
        est = ponte.ler_json(pasta / "estado.json")
        if est.get("estado") in estados:
            return est
        time.sleep(0.2)
    raise AssertionError(f"estado não chegou em {estados}: {ponte.ler_json(pasta / 'estado.json')}")


def test_executor_destacado_roda_e_registra(repo, monkeypatch):
    monkeypatch.setenv("PONTE_SDK_FALSO", "1")
    monkeypatch.setenv("PONTE_FALSO_S", "0")
    r = ponte.entregar("oi")
    est = _esperar(_exec() / r["id"], ponte.ESTADOS_FINAIS)
    assert est["estado"] == ponte.ESPERANDO  # o cliente falso não grava bilhete
    assert est["sessao"] == "sessao-falsa" and est["pid"] != os.getpid()
    lanc = est["lancamento"]  # a execução de mentira completa, pelo caminho de verdade
    assert est["pid_inicio"] and lanc["pid_inicio"]
    if sys.platform == "win32":  # fora do grupo do Claude Desktop (abaixo dele, conferido; no terminal, nada a deixar)
        assert lanc["caminho"] == ponte.CAMINHO_NOVO and lanc["conferencia"] in ("fora", "sem grupo", "acabou"), lanc
        assert "aviso_atualizacao" not in r and r["caminho"] == ponte.CAMINHO_NOVO


@pytest.mark.skipif(sys.platform != "win32", reason="o modo de eficiência só existe no Windows")
def test_executor_destacado_desliga_o_modo_de_eficiencia(repo, monkeypatch):
    """O executor de verdade, pelo caminho da ponte: o modo de eficiência do Windows desligado nele, lido por ele
    (campo eficiencia do estado.json e o evento) e, enquanto roda, lido de fora pelo pid."""
    import eficiencia

    monkeypatch.setenv("PONTE_SDK_FALSO", "1")
    monkeypatch.setenv("PONTE_FALSO_S", "4")
    monkeypatch.setenv("PONTE_FALSO_VELOCIDADE", "1")  # a medida do começo, pelo main de verdade
    r = ponte.entregar("oi")
    pasta = _exec() / r["id"]
    import psutil

    rodando = _esperar(pasta, (ponte.RODANDO,))
    fim = time.monotonic() + 30
    while time.monotonic() < fim and not any(e["tipo"] == "eficiencia" for e in ponte.ler_eventos(pasta, 500)):
        time.sleep(0.1)
    lancador = psutil.Process(rodando["pid"])  # o lançador do .venv; o executor de verdade é o filho dele
    executores = [p for p in [lancador, *lancador.children(recursive=True)] if "executor.py" in " ".join(p.cmdline())]
    de_fora = eficiencia.ler(executores[-1].pid)
    est = _esperar(pasta, ponte.ESTADOS_FINAIS)
    ef = est["eficiencia"]
    assert ef["desligou"] and ef["depois"]["desligado"], ef
    assert de_fora["desligado"], de_fora
    fim = time.monotonic() + 30  # a conta da Vigia no fim vem depois do estado final (no fim do executar)
    while time.monotonic() < fim and not ponte.ler_json(pasta / "estado.json").get("vigia"):
        time.sleep(0.1)
    eventos = [e for e in ponte.ler_eventos(pasta, 500) if e["tipo"] == "eficiencia"]
    assert len(eventos) == 2 and "desligado neste processo" in eventos[0]["texto"], eventos
    assert "a Vigia (fim)" in eventos[1]["texto"] and eventos[1]["vigia"]["quando"] == "fim", eventos
    vigia = ponte.ler_json(pasta / "estado.json")["vigia"]
    vel = ponte.ler_json(pasta / "estado.json")["velocidade"]
    assert vel["medido"] and vel["razao"] and vel["total_s"] <= 5.5, vel  # antes da Vigia, até 5 s
    assert [e["tipo"] for e in ponte.ler_eventos(pasta, 500)].index("velocidade") < [
        e["tipo"] for e in ponte.ler_eventos(pasta, 500)].index("eficiencia")
    assert vigia["falhas"] == 0 and vigia["voltas"] >= 1 and 0.5 <= vigia["intervalo_s"] <= 2.0, vigia


def test_executor_destacado_para_pela_acao_parar(repo, monkeypatch):
    monkeypatch.setenv("PONTE_SDK_FALSO", "1")
    monkeypatch.setenv("PONTE_FALSO_S", "60")
    r = ponte.entregar("lote longo")
    pasta = _exec() / r["id"]
    _esperar(pasta, (ponte.RODANDO,))
    time.sleep(2)  # executor já conectado
    est = ponte.parar()
    assert est["estado"] == ponte.PARADO
    assert ponte.em_curso() is None


def _conversa_stdio(ambiente: dict, chamadas) -> tuple[set, list]:
    """Sobe o servidor.py pelo stdio (como o Claude Desktop), lista as ferramentas e faz as
    chamadas pedidas (função assíncrona que recebe a sessão)."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def conversa():
        params = StdioServerParameters(
            command=sys.executable, args=[str(PASTA_PONTE / "servidor.py")], env=ambiente
        )
        async with stdio_client(params) as (ler, escrever), ClientSession(ler, escrever) as s:
            await s.initialize()
            nomes = {t.name for t in (await s.list_tools()).tools}
            return nomes, await chamadas(s)

    return asyncio.run(conversa())


def test_servidor_pelo_stdio_como_o_claude_desktop(repo):
    """Lista as ferramentas e chama o bilhete e o andamento. Só leitura das notas."""

    async def chamadas(s):
        return [await s.call_tool("ponte_teste_bilhete", {}),
                await s.call_tool("ponte_teste_andamento", {})]  # fmt: skip

    nomes, (bilhete, andamento) = _conversa_stdio({**os.environ}, chamadas)
    assert "ponte_teste_entregar" in nomes and len(nomes) == 7
    assert not bilhete.isError
    assert bilhete.content[0].text.startswith("🟪 BILHETE · Claude Code → Claude do chat")
    assert "andamento" in json.loads(andamento.content[0].text)


# ── Ensaio sem custo: a ponte do próprio modelo, numa cópia temporária ───────

BRIDGE_YAML_DO_MODELO = PASTA_PONTE.parents[1] / "bridge.yaml"


def _motivo_para_pular_o_ensaio() -> str | None:
    """O ensaio só vale no repositório modelo: na cópia de um projeto, o bridge.yaml da raiz é o
    do projeto (pasta "..", servidor e prefixo próprios) e o ensaio não se aplica. O modelo se
    reconhece pela pasta "." (a oficina e o repositório público têm pontes de nomes diferentes)."""
    if not BRIDGE_YAML_DO_MODELO.is_file():
        return "bridge.yaml do modelo ainda não existe"
    try:
        cfg = configuracao.carregar(BRIDGE_YAML_DO_MODELO)
    except configuracao.ErroConfiguracao as e:
        return f"bridge.yaml da raiz não carrega: {e}"
    if cfg.raiz_projeto != BRIDGE_YAML_DO_MODELO.parent.resolve():
        return (
            f"bridge.yaml da raiz é o de um projeto (servidor {cfg.servidor!r}, raiz {cfg.raiz_projeto}), "
            "não o do modelo: o ensaio só roda no repositório modelo"
        )
    return None


_MOTIVO_ENSAIO = _motivo_para_pular_o_ensaio()

PONTE_MD_ENSAIO = """\
# Ponte

---

🟪 BILHETE · Claude do chat → Claude Code
Fase: 2 · Lote: 1

Ensaio sem custo.
"""


@pytest.mark.skipif(_MOTIVO_ENSAIO is not None, reason=_MOTIVO_ENSAIO or "")
def test_ensaio_sem_custo_com_o_bridge_yaml_do_modelo(tmp_path, monkeypatch):
    """Com o bridge.yaml do modelo (copiado para uma pasta temporária, com "pasta: ."), sobe o
    servidor pelo stdio, confere que as tools começam com o prefixo dele e faz uma entrega falsa
    (PONTE_SDK_FALSO=1) até "terminado". Nada toca no bridge-notes real."""
    raiz = tmp_path / "ab"
    (raiz / "bridge-notes").mkdir(parents=True)
    shutil.copyfile(BRIDGE_YAML_DO_MODELO, raiz / "bridge.yaml")
    (raiz / "bridge-notes" / "ponte.md").write_text(PONTE_MD_ENSAIO, encoding="utf-8")
    cfg = configuracao.carregar(raiz / "bridge.yaml")
    assert cfg.raiz_projeto == raiz.resolve()  # pasta "." do modelo
    monkeypatch.setattr(ponte, "_config", cfg)
    ambiente = {**os.environ, configuracao.VARIAVEL: str(cfg.arquivo),
                "PONTE_SDK_FALSO": "1", "PONTE_FALSO_S": "0", "PONTE_FALSO_BILHETE": "1"}  # fmt: skip
    p = cfg.prefixo

    async def chamadas(s):
        entrega = await s.call_tool(f"{p}entregar", {"mensagem": "ensaio", "janela": False})
        fim = time.monotonic() + 60
        while time.monotonic() < fim:
            r = json.loads((await s.call_tool(f"{p}andamento", {})).content[0].text)
            if r["execucao"]["estado"] in ponte.ESTADOS_FINAIS:
                break
            await asyncio.sleep(0.3)
        return entrega, r, await s.call_tool(f"{p}bilhete", {})

    nomes, (entrega, andamento, bilhete) = _conversa_stdio(ambiente, chamadas)
    print("tools no ensaio:", ", ".join(sorted(nomes)))
    assert nomes == {f"{p}{a}" for a in configuracao.ACOES}
    assert not entrega.isError
    assert andamento["execucao"]["estado"] == ponte.TERMINADO, andamento
    assert "Ensaio sem custo" in bilhete.content[0].text
    pedido = ponte.ler_json(cfg.execucoes / json.loads(entrega.content[0].text)["id"] / "pedido.json")
    assert (pedido["etapa"], pedido["lote"]) == ("Fase 2", "1")


# ── Liberar, parar com resumo e hora real ────────────────────────────────────


def test_liberar_padrao_tudo_bloqueado(repo):
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    pasta = _exec() / r["id"]
    assert r["liberar"] == [] and ponte.ler_json(pasta / "pedido.json")["liberar"] == []
    op = executor.montar_opcoes(ponte.ler_json(pasta / "pedido.json"), pasta)
    assert {"WebSearch", "WebFetch"} <= set(op["disallowed_tools"])
    assert op["extra_args"] == {"no-chrome": None}
    assert op["strict_mcp_config"] is True


def test_liberar_web_e_navegador(repo):
    r = ponte.entregar("lote", liberar=["navegador", "web", "web"], lancador=_lancador_vivo)
    pasta = _exec() / r["id"]
    pedido = ponte.ler_json(pasta / "pedido.json")
    assert pedido["liberar"] == ["navegador", "web"]
    (ev,) = ponte.ler_eventos(pasta)
    assert ev["tipo"] == "entregue" and ev["liberar"] == ["navegador", "web"]
    op = executor.montar_opcoes(pedido, pasta)
    assert not {"WebSearch", "WebFetch"} & set(op["disallowed_tools"])
    assert "AskUserQuestion" in op["disallowed_tools"]  # o resto continua bloqueado
    assert op["extra_args"] == {"chrome": None}
    assert op["strict_mcp_config"] is True and op["mcp_servers"] == {}


def test_liberar_texto_e_recusa_valor_desconhecido(repo):
    assert ponte.normalizar_liberar("web, navegador") == ["navegador", "web"]
    assert ponte.normalizar_liberar(None) == []
    with pytest.raises(ponte.ErroPonte, match="liberar aceita só navegador, web"):
        ponte.entregar("lote", liberar=["gmail"], lancador=_lancador_vivo)
    assert ponte.execucoes() == []  # recusado antes de criar a execução


def test_responder_herda_o_liberado(repo):
    r = ponte.entregar("lote", liberar="web", lancador=lambda p: 999999)
    pasta = _exec() / r["id"]
    ponte.atualizar_estado(pasta, estado=ponte.ESPERANDO, sessao="s1")
    r2 = ponte.responder("segue", lancador=_lancador_vivo)
    assert r2["liberar"] == ["web"]


def test_inicio_registra_o_liberado_e_avisa_sem_navegador(repo):
    r = ponte.entregar("lote", liberar=["navegador"], lancador=lambda p: os.getpid())
    pasta = _exec() / r["id"]
    asyncio.run(executor.executar(pasta, executor.ClienteFalso))
    eventos = ponte.ler_eventos(pasta, ultimos=50)
    (ini,) = [e for e in eventos if e["tipo"] == "inicio"]
    assert ini["liberado"] == ["navegador"]
    assert any(e["tipo"] == "aviso" and "Claude in Chrome não apareceu" in e["texto"]
               for e in eventos)  # fmt: skip
    assert ponte.ler_json(pasta / "estado.json")["navegador_disponivel"] is False
    assert executor.navegador_na_sessao({"mcp": ["claude-in-chrome"], "ferramentas": []})


def test_o_resumo_do_contexto_vira_evento_com_os_numeros():
    meta = {"trigger": "auto", "pre_tokens": 167434, "post_tokens": 11303, "duration_ms": 65470}
    (ev,) = executor.traduzir(executor.SystemMessage({"compact_metadata": meta}, executor.SUBTIPO_RESUMO))
    assert ev == {"tipo": "resumo", "texto": "resumo automático do contexto: 167.434 → 11.303 tokens em 65,5 s",
                  "motivo": "automático", "tokens_antes": 167434, "tokens_depois": 11303, "duracao_s": 65.5}
    (pedido,) = executor.traduzir(executor.SystemMessage({"compact_metadata": {"trigger": "manual"}}, "compact_boundary"))
    assert pedido["motivo"] == "pedido" and pedido["tokens_antes"] is None and pedido["duracao_s"] is None
    (vazio,) = executor.traduzir(executor.SystemMessage({}, "compact_boundary"))
    assert vazio["motivo"] is None and "sem motivo lido" in vazio["texto"]
    assert executor.traduzir(executor.SystemMessage({}, "outro")) == []


def test_o_resumo_e_o_limite_em_vigor_ficam_no_estado(repo, monkeypatch):
    monkeypatch.setenv("PONTE_FALSO_RESUMO", "1")
    r = ponte.entregar("lote", lancador=lambda p: os.getpid())
    pasta = _exec() / r["id"]
    asyncio.run(executor.executar(pasta, executor.ClienteFalso))
    est = ponte.ler_json(pasta / "estado.json")
    assert est["resumo_limite"] == {"janela": 1000000, "limite": 967000, "ligado": True}
    assert est["resumos"] == 1
    (ev,) = [e for e in ponte.ler_eventos(pasta, ultimos=50) if e["tipo"] == "resumo"]
    assert ev["tokens_antes"] == 167434 and ev["motivo"] == "automático"


LIDO = {"janela": 1000000, "limite": 967000, "ligado": True}


def _casa(tmp_path, settings=None, claude=None):
    (tmp_path / ".claude").mkdir(parents=True, exist_ok=True)
    if settings is not None:
        (tmp_path / ".claude" / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
    if claude is not None:
        (tmp_path / ".claude.json").write_text(json.dumps(claude), encoding="utf-8")
    return tmp_path


def test_a_janela_do_resumo_auto_vem_da_configuracao_em_cache_e_o_limite_fica_nao_confirmado(tmp_path):
    casa = _casa(tmp_path, {"modelSettings": {"claude-opus-5-5": {"autoCompactWindow": "auto"}}},
                 {"cachedGrowthBookFeatures": {executor.BANDEIRA_JANELA_AUTO: {"windows": {"claude-opus-5-5": 400000}}}})  # fmt: skip
    r = executor.conferir_janela_do_resumo(LIDO, "claude-opus-5-5", casa=casa, ambiente={})
    assert r["janela_do_resumo"] == 400000 and r["limite_confirmado"] is False and r["limite"] == 967000, r
    assert "não confirmado" in r["motivo"] and "400.000" in r["motivo"] and '"auto"' in r["janela_origem"], r


def test_a_janela_do_resumo_pela_variavel_vale_sobre_a_configuracao(tmp_path):
    casa = _casa(tmp_path, {"modelSettings": {"m": {"autoCompactWindow": 1000000}}})
    r = executor.conferir_janela_do_resumo(LIDO, "m", casa=casa, ambiente={executor.VARIAVEL_JANELA_DO_RESUMO: "200k"})
    assert r["janela_do_resumo"] == 200000 and r["limite_confirmado"] is False and "variável" in r["janela_origem"], r
    igual = executor.conferir_janela_do_resumo(LIDO, "m", casa=casa, ambiente={})
    assert igual["janela_do_resumo"] == 1000000 and igual["limite_confirmado"] is True and "motivo" not in igual, igual


def test_a_janela_do_resumo_auto_sem_cache_diz_nao_confirmado_e_sem_configuracao_nada_muda(tmp_path):
    casa = _casa(tmp_path, {"modelSettings": {"m": {"autoCompactWindow": "auto"}}}, {})
    r = executor.conferir_janela_do_resumo(LIDO, "m", casa=casa, ambiente={})
    assert r["janela_do_resumo"] is None and r["limite_confirmado"] is False and r["motivo"].startswith("não confirmado"), r
    vazia = _casa(tmp_path / "outra")
    assert executor.conferir_janela_do_resumo(LIDO, "m", casa=vazia, ambiente={}) == LIDO
    assert executor.conferir_janela_do_resumo(None, "m", casa=vazia, ambiente={}) is None


def test_sem_resumo_o_estado_diz_zero(repo):
    r = ponte.entregar("lote", lancador=lambda p: os.getpid())
    pasta = _exec() / r["id"]
    asyncio.run(executor.executar(pasta, executor.ClienteFalso))
    est = ponte.ler_json(pasta / "estado.json")
    assert est["resumos"] == 0 and est["resumo_limite"]["limite"] == 967000


def test_a_leitura_do_limite_nunca_derruba_nem_atrasa():
    class Sem:
        pass

    class Lento:
        async def get_context_usage(self):
            await asyncio.sleep(5)

    class Quebra:
        async def get_context_usage(self):
            raise RuntimeError("caiu")

    class SemLimite:
        async def get_context_usage(self):
            return {"maxTokens": 200000}

    sem = asyncio.run(executor.ler_limite_do_resumo(Sem()))
    assert sem["limite"] is None and "get_context_usage" in sem["motivo"]
    t0 = time.monotonic()
    lento = asyncio.run(executor.ler_limite_do_resumo(Lento(), limite_s=0.1))
    assert time.monotonic() - t0 < 2 and lento["limite"] is None and "não respondeu" in lento["motivo"]
    quebra = asyncio.run(executor.ler_limite_do_resumo(Quebra()))
    assert quebra["janela"] is None and "RuntimeError: caiu" in quebra["motivo"]
    meio = asyncio.run(executor.ler_limite_do_resumo(SemLimite()))
    assert meio["janela"] == 200000 and meio["limite"] is None and "autoCompactThreshold" in meio["motivo"]


def test_parar_devolve_hora_e_itens_e_libera_a_trava(repo, monkeypatch):
    monkeypatch.setenv("PONTE_FALSO_S", "30")
    monkeypatch.setattr(executor, "INTERVALO_PARAR_S", 0.05)
    r = ponte.entregar("lote", lancador=lambda p: os.getpid())
    pasta = _exec() / r["id"]

    async def rodar_e_parar():
        tarefa = asyncio.create_task(executor.executar(pasta, executor.ClienteFalso))
        await asyncio.sleep(0.5)
        resp = await asyncio.to_thread(ponte.parar, espera_s=15)
        await tarefa
        return resp

    antes = ponte.agora()
    resp = asyncio.run(rodar_e_parar())
    assert resp["estado"] == ponte.PARADO
    assert resp["hora_parada"] >= antes  # relógio da máquina, ISO com fuso
    assert resp["ultimo_feito"] == "Documentação do chat"
    assert resp["primeiro_pendente"] == "Item 2 · Servidor"
    assert resp["trava_livre"] is True and ponte.em_curso() is None
    est = ponte.ler_json(pasta / "estado.json")
    assert est["estado"] == ponte.PARADO and est["parado_em"] == resp["hora_parada"]
    # a trava livre aceita uma entrega nova
    assert ponte.entregar("outro", lancador=_lancador_vivo)["estado"] == ponte.RODANDO


def test_parar_que_encerra_o_processo_grava_a_hora(repo):
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    pasta = _exec() / r["id"]
    import unittest.mock as um

    with um.patch.object(ponte, "encerrar_arvore") as enc:
        resp = ponte.parar(espera_s=0.2)
    enc.assert_called_once()
    assert resp["estado"] == ponte.PARADO and resp["hora_parada"]
    assert ponte.ler_json(pasta / "estado.json")["parado_em"] == resp["hora_parada"]
    assert resp["trava_livre"] is True


def test_itens_marcados_sem_secao(repo):
    (repo / "bridge-notes" / "andamento.md").write_text("# Andamento\n", encoding="utf-8")
    assert ponte.itens_marcados() == {"ultimo_feito": None, "primeiro_pendente": None}


def test_apendice_traz_a_regra_da_hora_real():
    assert "Hora real" in executor.APENDICE and "date +%H:%M" in executor.APENDICE


# ── Log detalhado (Leitura, Edição, Comando, Resultado, Commit) ──────────────


class _Uso:
    def __init__(self, ident, name, inp):
        self.id, self.name, self.input = ident, name, inp


class ToolUseBlock(_Uso):
    pass


class ToolResultBlock:
    def __init__(self, tool_use_id, content, is_error=False):
        self.tool_use_id, self.content, self.is_error = tool_use_id, content, is_error


class UserMessage:
    def __init__(self, content):
        self.content = content


def test_tradutor_leitura_edicao_comando_e_resultado(repo):
    raiz = ponte.config().raiz_projeto
    t = executor.Tradutor(raiz)
    ler = ToolUseBlock("a", "Read", {"file_path": str(raiz / "src" / "x.py")})
    edit = ToolUseBlock("b", "Edit", {"file_path": str(raiz / "carga.py"),
                                      "old_string": "a\nb\n", "new_string": "a\nc\nd\n"})  # fmt: skip
    cmd = ToolUseBlock("c", "Bash", {"command": "uv run pytest -q tests/carga\necho fim",
                                     "description": "Roda os testes"})  # fmt: skip
    evs = t(executor.AssistantMessage([ler, edit, cmd]))
    assert [e["tipo"] for e in evs] == ["leitura", "edicao", "comando"]
    assert evs[0]["texto"] == "src/x.py"
    assert evs[1]["texto"] == "carga.py (+2 -1)"
    assert evs[2]["texto"] == "uv run pytest -q tests/carga …"
    saida = "....\n============ 112 passed in 3.21s ============\n"
    (ret,) = t(UserMessage([ToolResultBlock("c", [{"type": "text", "text": saida}])]))
    assert ret == {"tipo": "retorno", "texto": "112 passed in 3.21s", "erro": False, "cmd": "c"}
    # retorno de ferramenta que não é comando não vira linha
    assert t(UserMessage([ToolResultBlock("a", "conteúdo do arquivo")])) == []


def test_resumo_retorno_ruff_erro_e_vazio():
    assert executor.resumo_retorno("All checks passed!\n") == "All checks passed!"
    assert executor.resumo_retorno("x.py:1:1: F401\nFound 3 errors.", erro=True).startswith(
        "erro: Found 3 errors"
    )
    assert executor.resumo_retorno("Exit code 2\nboom", erro=True) == "erro: Exit code 2"
    assert executor.resumo_retorno("") == "(sem saída)"
    assert executor.resumo_retorno("1 failed, 12 passed in 2s") == "1 failed, 12 passed in 2s"


def test_tradutor_commit_pela_saida_e_sem_repetir(repo, monkeypatch):
    monkeypatch.setattr(
        executor, "ultimo_commit", lambda raiz=None: ("a1b2c3d", "Fase 2 · Lote 1 · item 1/4: x")
    )
    t = executor.Tradutor(repo, commit_inicial=("0000000", "antigo"))
    t(
        executor.AssistantMessage(
            [ToolUseBlock("c", "Bash", {"command": 'git add . && git commit -q -m "x"'})]
        )
    )
    evs = t(UserMessage([ToolResultBlock("c", "")]))  # -q: sem saída → pega no git log
    assert evs[1] == {
        "tipo": "commit",
        "texto": "a1b2c3d Fase 2 · Lote 1 · item 1/4: x",
        "hash": "a1b2c3d",
        "cmd": "c",
    }
    # outro commit com saída "[main ...]"
    t(executor.AssistantMessage([ToolUseBlock("d", "Bash", {"command": "git commit -m y"})]))
    evs = t(
        UserMessage([ToolResultBlock("d", "[main 9f70a3e] Lote 14 · fechamento\n 1 file changed")])
    )
    assert evs[1]["texto"] == "9f70a3e Lote 14 · fechamento"
    # commit que falhou (nada a commitar): HEAD igual, nenhuma linha Commit
    t(executor.AssistantMessage([ToolUseBlock("e", "Bash", {"command": "git commit -m z"})]))
    monkeypatch.setattr(
        executor, "ultimo_commit", lambda raiz=None: ("9f70a3e", "Lote 14 · fechamento")
    )
    evs = t(UserMessage([ToolResultBlock("e", "nothing to commit", is_error=True)]))
    assert [e["tipo"] for e in evs] == ["retorno"]


def test_log_sem_segredo():
    assert "sk-ant" not in executor.primeira_linha("curl -H 'x-api-key: sk-ant-abc123' url")
    assert "s3cr3t" not in executor.primeira_linha("set ANTHROPIC_API_KEY=s3cr3t && run")
    assert "abc" not in executor.primeira_linha("carga --senha abc --lote 2")
    assert "hunter2" not in executor.resumo_retorno("password: hunter2")
    assert executor.primeira_linha("uv run pytest") == "uv run pytest"


def test_executor_grava_comando_resultado_e_commit(repo, monkeypatch):
    monkeypatch.setattr(executor, "ultimo_commit", lambda raiz=None: None)

    class ComComando(executor.ClienteFalso):
        async def receive_response(self):
            yield executor.SystemMessage({"session_id": "s", "tools": [], "mcp_servers": []})
            yield executor.AssistantMessage(
                [ToolUseBlock("1", "Bash", {"command": "git commit -m 'Lote 1 · item 1/1'"})]
            )
            yield UserMessage([ToolResultBlock("1", "[main abc1234] Lote 1 · item 1/1")])
            yield executor.ResultMessage("ok", "s")

    est = _executar(ComComando)
    eventos = ponte.ler_eventos(ponte.ultima_execucao(), ultimos=50)
    tipos = [e["tipo"] for e in eventos]
    assert tipos == ["entregue", "pedido", "inicio", "comando", "retorno", "commit", "resultado", "fim"]
    assert eventos[5]["texto"] == "abc1234 Lote 1 · item 1/1"
    assert eventos[5]["custo_usd"] is None and eventos[5]["custo_motivo"] == executor.SEM_CONTADOR_NO_COMMIT  # commit sem número do contador
    assert est["sessao"] == "s"


# ── Janela, PAROU, ANTHROPIC_API_KEY ─────────────────────────────────────────


def test_entregar_e_responder_abrem_a_janela_na_execucao_certa(repo, _sem_janela_e_sem_chave):
    janelas = _sem_janela_e_sem_chave
    r = ponte.entregar("lote", lancador=lambda p: 999_999_999, janela=True)
    assert r["janela"] == "aberta" and janelas == [r["id"]]
    ponte.atualizar_estado(_exec() / r["id"], estado=ponte.ESPERANDO, sessao="s1")
    r2 = ponte.responder("segue", lancador=_lancador_vivo, janela=True)
    assert janelas == [r["id"], r2["id"]] and r2["janela"] == "aberta"


def test_janela_false_nao_abre(repo, _sem_janela_e_sem_chave):
    r = ponte.entregar("lote", lancador=_lancador_vivo, janela=False)
    assert _sem_janela_e_sem_chave == [] and "não aberta" in r["janela"]


def test_janela_que_falha_nao_derruba_a_entrega(repo):
    def quebra(ident):
        raise OSError("sem console")

    r = ponte.entregar("lote", lancador=_lancador_vivo, abridor=quebra, janela=True)
    assert r["estado"] == ponte.RODANDO
    assert "não abriu (OSError: sem console)" in r["janela"]
    assert f"acompanhar.ps1 -Id {r['id']}" in r["janela"]


def test_servidor_passa_janela(repo, monkeypatch):
    visto = {}
    monkeypatch.setattr(ponte, "entregar", lambda m, **k: visto.update(k) or {"id": "x"})
    servidor.entregar("lote", janela=False)
    assert visto["janela"] is False
    monkeypatch.setattr(ponte, "responder", lambda m, **k: visto.update(k) or {"id": "y"})
    servidor.responder("segue")
    assert visto["janela"] is False  # padrão false (a página Ao vivo é a tela)
    servidor.entregar("lote", janela=True)
    assert visto["janela"] is True


def test_andamento_acusa_parou_e_grava_no_estado(repo):
    r = ponte.entregar("lote", lancador=lambda p: 999_999_999)
    pasta = _exec() / r["id"]
    ponte.registrar_evento(pasta, "comando", "uv run pytest")
    hora = ponte._hora_curta(ponte.ler_eventos(pasta)[-1]["hora"])
    resp = ponte.resumo_andamento()
    assert resp["execucao"]["estado"] == ponte.ERRO
    assert resp["PAROU"].startswith("PAROU: o processo não existe mais")
    assert f"último evento {hora}" in resp["PAROU"] and "Item 2 · Servidor sem [x]" in resp["PAROU"]
    est = ponte.ler_json(pasta / "estado.json")
    assert est["parou"]["ultimo_evento"] == hora
    assert est["parou"]["primeiro_pendente"] == "Item 2 · Servidor"
    assert resp["ultimos_eventos"][-1]["tipo"] == "erro"
    # a segunda consulta não repete o PAROU
    ponte.resumo_andamento()
    assert sum(e["tipo"] == "erro" for e in ponte.ler_eventos(pasta, ultimos=50)) == 1


def test_chave_api_recusada_na_entrega_e_na_resposta(repo, monkeypatch):
    r = ponte.entregar("lote", lancador=lambda p: 999_999_999)
    ponte.atualizar_estado(_exec() / r["id"], estado=ponte.ESPERANDO, sessao="s1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    with pytest.raises(ponte.ErroPonte, match="cobraria pela API"):
        ponte.entregar("outro", lancador=_lancador_vivo)
    with pytest.raises(ponte.ErroPonte, match="ANTHROPIC_API_KEY está definida"):
        ponte.responder("segue", lancador=_lancador_vivo)
    assert os.environ["ANTHROPIC_API_KEY"] == "x"  # nunca apaga
    assert len(ponte.execucoes()) == 1  # nenhuma execução nova


def test_chave_api_recusada_no_executor(repo, monkeypatch):
    r = ponte.entregar("lote", lancador=lambda p: os.getpid())
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    pasta = _exec() / r["id"]
    est = asyncio.run(executor.executar(pasta, executor.ClienteFalso))
    assert est["estado"] == ponte.ERRO and "cobraria pela API" in est["erro"]
    assert ponte.ler_eventos(pasta)[-1]["tipo"] == "erro"
    assert "ANTHROPIC_API_KEY" in os.environ


@pytest.mark.skipif(sys.platform != "win32", reason="janela só no Windows")
def test_janela_nao_herda_o_stdout_do_servidor_mcp(repo, monkeypatch):
    """O stdout do servidor é o canal do protocolo MCP: a janela usa o console novo dela, com as
    pastas do bridge.yaml."""
    chamadas = []
    monkeypatch.setattr(ponte.subprocess, "Popen", lambda cmd, **k: chamadas.append((cmd, k)))
    ABRIR_JANELA_DE_VERDADE("20261206-120000-abcdef")
    cmd, k = chamadas[0]
    assert cmd[cmd.index("-Id") + 1] == "20261206-120000-abcdef" and str(ponte.ACOMPANHAR) in cmd
    cfg = ponte.config()
    assert cmd[cmd.index("-Execucoes") + 1] == str(cfg.execucoes)
    assert cmd[cmd.index("-Andamento") + 1] == str(cfg.andamento_md)
    assert not {"stdin", "stdout", "stderr"} & set(k)
    assert k["creationflags"] & ponte.subprocess.CREATE_NEW_CONSOLE


# ── Etapa e lote, Resultado honesto, Bash de várias linhas, português ────────


def _bilhete_do_chat(raiz: Path, cabeca: str) -> None:
    with _ponte_md(raiz).open("a", encoding="utf-8") as f:
        f.write(
            "\n---\n\n🟪 BILHETE · Claude do chat → Claude Code · 06/05/2026 15:04\n"
            f"{cabeca}🟪🟪🟪\nLote: 16 · Janela\n🟪🟪🟪\n"
        )


def test_onda_e_lote_lidos_do_ultimo_bilhete_do_chat_e_gravados(repo):
    _bilhete_do_chat(repo, "Onda: 1 · Lote: 16\n")
    _bilhete_novo(repo, "16 · volta")  # bilhete de volta depois não muda nada
    r = ponte.entregar("execute o lote 16", lancador=_lancador_vivo)
    pasta = _exec() / r["id"]
    for arq in ("pedido.json", "estado.json"):
        dados = ponte.ler_json(pasta / arq)
        assert (dados["etapa"], dados["lote"]) == ("Onda 1", "16"), arq


def test_fase_e_lote_lidos_do_bilhete(repo):
    _bilhete_do_chat(repo, "Fase: 2 · Lote: 1\n")
    assert ponte.etapa_e_lote_do_pedido() == {"etapa": "Fase 2", "lote": "1"}


@pytest.mark.parametrize(("linha", "etapa"), [("Fase: 10 · Sprint: 43\n", "Fase 10"), ("Release: 1 · Sprint: 43\n", "Onda 1"),
                                              ("Onda: 1 · Sprint: 43\n", "Onda 1"), ("Release: 1 · Lote: 43\n", "Onda 1")])  # fmt: skip
def test_bilhete_com_sprint_entregue_com_o_numero_certo(repo, linha, etapa):
    """A linha fixa com Sprint (e Release no lugar de Onda) grava a mesma etapa e o mesmo lote no pedido.json e no
    estado.json; antes, o pedido ficava com "?"."""
    _bilhete_do_chat(repo, linha)
    r = ponte.entregar("execute a sprint 43", lancador=_lancador_vivo)
    for arq in ("pedido.json", "estado.json"):
        dados = ponte.ler_json(_exec() / r["id"] / arq)
        assert (dados["etapa"], dados["lote"]) == (etapa, "43"), arq


def test_bilhete_que_so_cita_sprint_no_meio_da_frase_fica_interrogacao(repo):
    _bilhete_do_chat(repo, "Este pedido cita Fase: 10 · Sprint: 43 no meio de uma frase.\n")
    assert ponte.etapa_e_lote_do_pedido() == {"etapa": "?", "lote": "?"}


def test_sem_a_linha_fica_interrogacao(repo):
    _bilhete_do_chat(repo, "")  # bilhete sem a linha fixa: nunca adivinhar pelo "Lote: 16"
    assert ponte.etapa_e_lote_do_pedido() == {"etapa": "?", "lote": "?"}
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    assert ponte.ler_json(_exec() / r["id"] / "pedido.json")["lote"] == "?"
    assert ponte.etapa_e_lote("🟪 BILHETE · x\nOnda: 2 · Lote: 14.1\n") == {
        "etapa": "Onda 2",
        "lote": "14.1",
    }
    assert ponte.etapa_e_lote("🟪 BILHETE · x\nEtapa: 2 · Lote: 1\n") == {"etapa": "?", "lote": "?"}


def test_etapa_e_lote_sem_ponte_md(repo):
    _ponte_md(repo).unlink()
    assert ponte.etapa_e_lote_do_pedido() == {"etapa": "?", "lote": "?"}


def test_resultado_de_leitura_nao_vira_resumo_de_teste(repo):
    t = executor.Tradutor(repo)
    lido = "Revisão: 585 passed\nAll checks passed!\nfim do bilhete"
    for i, cmd in enumerate(["cat bridge-notes/ponte.md", "sed -n 1,5p x.md", "grep -n passed log",
                             "tail -3 bridge-notes/ponte.md", "grep pytest pyproject.toml"]):  # fmt: skip
        t(executor.AssistantMessage([ToolUseBlock(str(i), "Bash", {"command": cmd})]))
        (ret,) = t(UserMessage([ToolResultBlock(str(i), lido)]))
        assert ret["texto"] == "fim do bilhete", cmd
    # pytest e ruff de verdade continuam com o resumo
    for i, cmd in enumerate(["uv run pytest -q", "cd x && uv run ruff check ."]):
        t(executor.AssistantMessage([ToolUseBlock(f"p{i}", "Bash", {"command": cmd})]))
        saida = "....\n== 590 passed in 9s ==\nAll checks passed!\n"
        (ret,) = t(UserMessage([ToolResultBlock(f"p{i}", saida)]))
        assert ret["texto"] in ("590 passed in 9s", "All checks passed!"), cmd


def test_roda_testes():
    sim = ["poetry run pytest -q", "python -m pytest", "FOO=1 pytest", "a; uv run ruff check .",
           "C:/x/.venv/Scripts/pytest.exe -q", "& uv run pytest",
           "uv run --project tools-bridge pytest tests -q", "uv run --quiet pytest",
           "uv run --project tools-bridge python -m pytest tests/placar -q",
           "time uv run --project tools-bridge pytest tests -q 2>&1 | tail -2"]  # fmt: skip
    nao = ["cat a.txt", "grep pytest pyproject.toml", "cat tests/test_pytest.py",
           "tail -5 log | grep passed", ""]  # fmt: skip
    assert all(executor.roda_testes(c) for c in sim)
    assert not any(executor.roda_testes(c) for c in nao)


def test_bash_de_varias_linhas_vira_comando_com_a_primeira_linha(repo):
    t = executor.Tradutor(repo)
    heredoc = "python - <<'EOF'\np='bridge-notes/andamento.md'\nprint(1)\nEOF"
    (ev,) = t(executor.AssistantMessage([ToolUseBlock("h", "Bash", {"command": heredoc})]))
    assert ev == {"tipo": "comando", "texto": "python - <<'EOF' …", "cmd": "h"}
    cadeia = "git status && python - <<'EOF'\nx = 1\nEOF"
    (ev,) = t(executor.AssistantMessage([ToolUseBlock("i", "Bash", {"command": cadeia})]))
    assert ev["tipo"] == "comando" and ev["texto"] == "git status && python - <<'EOF' …"


def test_pedido_reforca_o_portugues(repo):
    assert "português" in executor.APENDICE and "Now the" in executor.APENDICE
    msg = executor.mensagem_do_pedido("execute o lote 16")
    assert msg.startswith("execute o lote 16") and msg.endswith(executor.LEMBRETE_PORTUGUES)
    assert executor.mensagem_do_pedido(msg) == msg  # uma vez só

    recebido = {}

    class Guarda(executor.ClienteFalso):
        async def query(self, texto):
            recebido["texto"] = texto
            await super().query(texto)

    _executar(Guarda)
    assert recebido["texto"].endswith(executor.LEMBRETE_PORTUGUES)


# ── Números do resultado do SDK no estado.json ───────────────────────────────


def test_estado_guarda_os_numeros_do_resultado_do_sdk(repo):
    est = _executar(executor.ClienteFalso)
    assert est["modelo"] == "modelo-falso"
    assert est["tokens"] == {"entrada": 10, "saida": 5, "cache_criado": 2, "cache_lido": 3}
    assert (est["duration_ms"], est["duration_api_ms"]) == (1200, 900)
    assert est["subtype"] == "success" and est["turnos"] == 1 and est["custo_usd"] == 0.0


class _ResultadoMagro:
    """ResultMessage sem os campos opcionais (CLI antigo ou resultado de erro)."""

    def __init__(self, usage):
        self.result, self.session_id, self.is_error, self.num_turns = "ok", "s", False, 2
        if usage is not None:
            self.usage = usage


def test_resultado_sem_usage_e_com_usage_parcial_vira_null():
    sem = executor.numeros_do_resultado(_ResultadoMagro(None))
    assert sem["tokens"] is None and sem["custo_usd"] is None
    assert sem["duration_ms"] is None and sem["duration_api_ms"] is None and sem["subtype"] is None
    assert sem["turnos"] == 2
    parcial = executor.numeros_do_resultado(_ResultadoMagro({"output_tokens": 7, "outro": "x"}))
    assert parcial["tokens"] == {"entrada": None, "saida": 7, "cache_criado": None, "cache_lido": None}
    ruim = executor.numeros_do_resultado(_ResultadoMagro("não é dicionário"))
    assert ruim["tokens"] is None


def test_resultado_sem_usage_no_executor_fica_null(repo):
    class Magro(executor.ClienteFalso):
        async def receive_response(self):
            yield executor.SystemMessage({"session_id": "s", "tools": [], "mcp_servers": []})
            yield _ResultadoMagroComNome(None)

    est = _executar(Magro)
    assert est["estado"] == ponte.ESPERANDO
    assert est["tokens"] is None and est["custo_usd"] is None and est["modelo"] is None


class _ResultadoMagroComNome(_ResultadoMagro):
    pass


_ResultadoMagroComNome.__name__ = "ResultMessage"


# ── Placar gravado ao fim de toda execução ───────────────────────────────────


def _git_no(raiz: Path, *args: str) -> str:
    import subprocess

    amb = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}  # fmt: skip
    r = subprocess.run(["git", *args], cwd=raiz, env=amb, capture_output=True, text=True, check=True)
    return r.stdout.strip()


def _repo_com_git(raiz: Path) -> str:
    _git_no(raiz, "init", "-q")
    _git_no(raiz, "config", "core.autocrlf", "false")
    (raiz / "base.txt").write_text("base\n", encoding="utf-8")
    _git_no(raiz, "add", "base.txt")
    _git_no(raiz, "commit", "-q", "-m", "base")
    return _git_no(raiz, "rev-parse", "HEAD")


def _placar_de(id_execucao: str) -> Path:
    return ponte.config().notas / "placares" / f"{id_execucao}.json"


def test_executor_grava_o_placar_com_os_commits_da_execucao(repo):
    base = _repo_com_git(repo)

    class Commita(ClienteQueEscreve):
        async def receive_response(self):
            (repo / "novo.py").write_text("a\nb\n", encoding="utf-8")
            _git_no(repo, "add", "novo.py")
            _git_no(repo, "commit", "-q", "-m", "Fase 3 · Lote 1 · item 1/1: novo")
            async for m in super().receive_response():
                yield m

    est = _executar(Commita)
    assert est["estado"] == ponte.TERMINADO
    assert est["commit_inicio"] == base and est["commit_fim"] == _git_no(repo, "rev-parse", "HEAD")
    p = json.loads(_placar_de(est["id"]).read_text(encoding="utf-8"))
    assert [(i["item"], i["linhas_mais"], i["arquivos"]) for i in p["itens"]] == [(1, 2, ["novo.py"])]
    assert p["lote"]["custo_usd_equivalente"] == 0.0 and p["lote"]["modelo"] == "modelo-falso"
    assert p["execucao"]["estado"] == ponte.TERMINADO and "hash" in p["fonte"]["itens"]


def test_placar_tambem_no_erro_sem_resultado(repo):
    class Quebra(executor.ClienteFalso):
        async def connect(self):
            raise RuntimeError("caiu")

    est = _executar(Quebra)
    assert est["estado"] == ponte.ERRO
    p = json.loads(_placar_de(est["id"]).read_text(encoding="utf-8"))
    assert p["lote"]["custo_usd_equivalente"] is None and p["lote"]["tokens"] is None


def test_placar_que_falha_vira_aviso_e_o_estado_nao_muda(repo, monkeypatch):
    class Quebrado:
        @staticmethod
        def gravar_placar(pasta, cfg, regravar=False):
            raise ValueError("disco cheio")

    monkeypatch.setattr(executor, "_modulo_placar", lambda: Quebrado)
    est = _executar(ClienteQueEscreve)
    assert est["estado"] == ponte.TERMINADO
    assert not _placar_de(est["id"]).exists()
    avisos = [e for e in ponte.ler_eventos(ponte.ultima_execucao()) if e["tipo"] == "aviso"]
    assert len(avisos) == 1 and "disco cheio" in avisos[0]["texto"]


def test_executor_destacado_grava_o_placar(repo, monkeypatch):
    """Ensaio sem custo (PONTE_SDK_FALSO=1) no executor de verdade, num repositório temporário."""
    _repo_com_git(repo)
    monkeypatch.setenv("PONTE_SDK_FALSO", "1")
    monkeypatch.setenv("PONTE_FALSO_S", "0")
    r = ponte.entregar("oi", janela=False)
    _esperar(_exec() / r["id"], ponte.ESTADOS_FINAIS)
    alvo = _placar_de(r["id"])
    fim = time.monotonic() + 30
    while not alvo.exists() and time.monotonic() < fim:
        time.sleep(0.2)
    p = json.loads(alvo.read_text(encoding="utf-8"))
    assert p["execucao"]["id"] == r["id"] and p["itens"] == []


# ── Tool <prefixo>placar ─────────────────────────────────────────────────────


def test_tool_placar_devolve_o_placar_do_ensaio(repo):
    est = _executar(ClienteQueEscreve)
    r = json.loads(servidor.placar())
    assert r["execucao"] == est["id"] and r["placar"]["execucao"]["id"] == est["id"]
    assert r["placar"]["lote"]["modelo"] == "modelo-falso"
    assert r["arquivo"].endswith(f"placares/{est['id']}.json")
    assert json.loads(servidor.placar(est["id"]))["placar"] == r["placar"]


def test_tool_placar_sem_placar_diz_o_comando(repo):
    r = json.loads(servidor.placar())
    assert "nenhuma métrica" in r["aviso"].lower() and "placar.py" in r["comando"]
    pasta = _exec() / ponte.entregar("x", lancador=_lancador_vivo)["id"]
    r = json.loads(servidor.placar(pasta.name))
    assert pasta.name in r["aviso"] and f"--execucao {pasta.name}" in r["comando"]
    with pytest.raises(ponte.ErroPonte, match="inválido"):
        servidor.placar("../fora")


def test_tool_placar_avisa_quando_a_ultima_execucao_nao_tem_placar(repo):
    est = _executar(ClienteQueEscreve)
    _segundo_novo()  # o id começa pela hora, em segundos: a nova execução vem depois
    nova = ponte.entregar("outra", lancador=_lancador_vivo)["id"]
    r = json.loads(servidor.placar())
    assert r["execucao"] == est["id"] and nova in r["aviso"]


# ── Aviso do molde no entregar e tool <prefixo>checar ────────────────────────

AMOSTRA_BILHETES = Path(__file__).resolve().parents[1] / "checagens" / "dados" / "ponte_amostra.md"


def test_entregar_com_bilhete_fora_do_molde_entrega_e_avisa(repo):
    r = ponte.entregar("execute o lote 13", lancador=_lancador_vivo)  # o PONTE_MD dos testes é antigo
    assert r["estado"] == ponte.RODANDO and r["pid"] == os.getpid()
    avisos = r["avisos_molde"]
    assert any("seção ITENS" in a for a in avisos) and any("FIM DO BILHETE" in a for a in avisos)
    assert all(a.startswith("linha ") for a in avisos)


def test_entregar_com_bilhete_no_molde_devolve_lista_vazia(repo):
    shutil.copyfile(AMOSTRA_BILHETES, _ponte_md(repo))
    r = ponte.entregar("execute o lote 2", lancador=_lancador_vivo)
    # a amostra é de antes das linhas Card e Branch: os avisos delas são os únicos
    assert [a for a in r["avisos_molde"] if "Card:" not in a and "Branch:" not in a] == []
    assert ponte.ler_json(_exec() / r["id"] / "pedido.json")["lote"] == "2"


def test_checagem_que_quebra_vira_aviso_e_nao_bloqueia(repo, monkeypatch):
    def quebrada():
        raise ImportError("sem checagens")

    monkeypatch.setattr(ponte, "_checagens", quebrada)
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    assert r["estado"] == ponte.RODANDO
    assert r["avisos_molde"] == ["a checagem do molde não rodou: ImportError: sem checagens"]


def test_entregar_sem_bilhete_do_chat_avisa(repo):
    _ponte_md(repo).write_text("# Ponte\n", encoding="utf-8")
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    assert len(r["avisos_molde"]) == 1 and "não há bilhete do chat" in r["avisos_molde"][0]


def test_responder_nao_roda_o_molde(repo):
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    ponte.atualizar_estado(_exec() / r["id"], estado=ponte.ESPERANDO, sessao="abc")
    _segundo_novo()
    r2 = ponte.responder("sim", lancador=_lancador_vivo)
    assert "avisos_molde" not in r2


def test_servidor_entregar_aponta_para_a_tool_checar(repo, monkeypatch):
    # ponte.entregar falso: o servidor.entregar de verdade lançaria o executor
    falso = {"id": "x", "estado": ponte.RODANDO, "avisos_molde": ["linha 1 · falta: seção ITENS"]}
    monkeypatch.setattr(ponte, "entregar", lambda *a, **k: dict(falso))
    r = json.loads(servidor.entregar("lote", janela=False))
    assert r["avisos_molde"] == falso["avisos_molde"] and "ponte_teste_checar" in r["proximo"]
    monkeypatch.setattr(ponte, "entregar", lambda *a, **k: {**falso, "avisos_molde": []})
    assert "checar" not in json.loads(servidor.entregar("lote", janela=False))["proximo"]


def test_checar_devolve_as_tres_checagens_e_so_le(repo):
    _repo_com_git(repo)
    shutil.copyfile(AMOSTRA_BILHETES, _ponte_md(repo))
    # o DET no caminho que a amostra cita na última linha "DET:"
    caminho_det = [li.split()[1] for li in AMOSTRA_BILHETES.read_text(encoding="utf-8").splitlines()
                   if li.startswith("DET:")][-1]
    det = repo / caminho_det.replace("\\", "/")
    # a etapa e o lote do último bilhete da amostra ("Fase: N · Lote: M" vira "Fase N · Lote M")
    linha_lote = [li for li in AMOSTRA_BILHETES.read_text(encoding="utf-8").splitlines() if li.startswith("Fase:")][-1]
    etapa_lote = " · ".join(p.replace(":", "") for p in linha_lote.split(" · ")[:2]).replace(" · Lote ", " · Sprint ")  # o nome da tela
    det.parent.mkdir(parents=True)
    shutil.copyfile(AMOSTRA_BILHETES.parent / "det_amostra.md", det)
    (repo / "codigo.py").write_text("x = 1\n# shortcut: provisório\n", encoding="utf-8")
    _git_no(repo, "add", "codigo.py")
    antes = _ponte_md(repo).read_bytes()
    r = json.loads(servidor.checar())
    assert r["so_le"] is True and r["ponte_md"] == "bridge-notes/ponte.md"
    assert [a for a in r["molde"]["achados"] if "Card:" not in a and "Branch:" not in a] == [] and etapa_lote in r["molde"]["bilhete"]
    assert r["cruzada"]["achados"] == [] and r["cruzada"]["volta"] is None
    assert r["atalhos"]["total"] == 1 and r["atalhos"]["fora_do_formato"] == 1
    assert r["atalhos"]["atalhos"][0]["arquivo"] == "codigo.py"
    assert r["resumo"] == "molde: 2 achado(s) · cruzada: 0 achado(s) · atalhos: 1 (1 fora do formato)"  # 2: os avisos das linhas Card e Branch
    assert _ponte_md(repo).read_bytes() == antes


def test_checar_sem_git_da_erro_so_na_parte_dos_atalhos(repo):
    r = ponte.checar()  # PONTE_MD antigo, pasta temporária sem git
    assert r["molde"]["achados"] and "erro" not in r["molde"]
    assert "erro" in r["atalhos"] and "git" in r["atalhos"]["erro"]
    assert r["resumo"].endswith("atalhos: erro")


# ── Agente e id do comando em cada evento ────────────────────────────────────


class AssistenteSDK:
    """AssistantMessage com o parent_tool_use_id (claude-agent-sdk 0.2.200)."""

    def __init__(self, content, parent_tool_use_id=None):
        self.content, self.parent_tool_use_id = content, parent_tool_use_id


class UsuarioSDK:
    def __init__(self, content, parent_tool_use_id=None):
        self.content, self.parent_tool_use_id = content, parent_tool_use_id


AssistenteSDK.__name__ = "AssistantMessage"
UsuarioSDK.__name__ = "UserMessage"

CHAMADA_AGENT = {"description": "Leitor dos guias", "prompt": "siga o docs", "subagent_type": "general-purpose"}


def _conversa_com_subagente() -> list:
    """Principal chama um subagente; os dois rodam testes intercalados; o retorno do subagente
    chega antes do retorno do principal; uma mensagem do subagente chega depois do fim dele."""
    return [
        AssistenteSDK([ToolUseBlock("ag1", "Agent", CHAMADA_AGENT)]),
        AssistenteSDK([ToolUseBlock("p1", "Bash", {"command": "uv run pytest tests/a -q"})]),
        AssistenteSDK([executor.TextBlock("Vou rodar os testes b."),
                       ToolUseBlock("s1", "Bash", {"command": "uv run pytest tests/b -q"})], "ag1"),
        UsuarioSDK([ToolResultBlock("s1", "3 passed in 1.0s")], "ag1"),
        UsuarioSDK([ToolResultBlock("p1", "1 failed, 2 passed in 1.0s", is_error=True)]),
        UsuarioSDK([ToolResultBlock("ag1", [{"type": "text", "text": "Relatório:\nguias conferidos"}])]),
        AssistenteSDK([executor.TextBlock("terminei a leitura")], "ag1"),
    ]  # fmt: skip


def test_agente_e_cmd_em_cada_evento_com_comandos_intercalados(repo):
    t = executor.Tradutor(ponte.config().raiz_projeto)
    evs = [ev for msg in _conversa_com_subagente() for ev in t(msg)]
    assert [(e["tipo"], e.get("agente"), e.get("cmd")) for e in evs] == [
        ("subagente", None, None),
        ("comando", None, "p1"),
        ("texto", "ag1", None),
        ("comando", "ag1", "s1"),
        ("retorno", "ag1", "s1"),
        ("retorno", None, "p1"),
        ("subagente_fim", None, None),
        ("texto", "ag1", None),  # chegou depois do retorno da Agent: continua do subagente
    ]
    assert evs[0] == {"tipo": "subagente", "texto": "Agent: Leitor dos guias", "nome": "Leitor dos guias",
                      "papel": "general-purpose", "id": "ag1"}  # fmt: skip
    assert evs[4]["texto"] == "3 passed in 1.0s" and evs[5]["texto"] == "erro: 1 failed, 2 passed in 1.0s"
    assert evs[6] == {"tipo": "subagente_fim", "texto": "guias conferidos", "id": "ag1",
                      "nome": "Leitor dos guias", "erro": False}  # fmt: skip


def test_task_com_name_e_principal_sem_campo_agente(repo):
    t = executor.Tradutor(ponte.config().raiz_projeto)
    (ev,) = t(AssistenteSDK([ToolUseBlock("t9", "Task", {"name": "revisor", "description": "x", "model": "haiku"})]))
    assert (ev["tipo"], ev["nome"], ev["id"], ev["modelo"]) == ("subagente", "revisor", "t9", "haiku")
    assert "agente" not in ev
    (ev,) = t(executor.AssistantMessage([executor.TextBlock("sem parent")]))
    assert "agente" not in ev  # cliente falso antigo, sem o atributo


def test_executor_grava_o_agente_e_o_andamento_devolve(repo, monkeypatch):
    monkeypatch.setattr(executor, "ultimo_commit", lambda raiz=None: None)

    class ComSubagente(executor.ClienteFalso):
        async def receive_response(self):
            yield executor.SystemMessage({"session_id": "s", "tools": [], "mcp_servers": []})
            for msg in _conversa_com_subagente():
                yield msg
            yield executor.ResultMessage("ok", "s")

    _executar(ComSubagente)
    eventos = ponte.ler_eventos(ponte.ultima_execucao(), ultimos=50)
    meio = [e for e in eventos if e["tipo"] not in ("entregue", "pedido", "inicio", "resultado", "fim")]
    assert [e.get("agente") for e in meio] == [None, None, "ag1", "ag1", "ag1", None, None, "ag1"]
    assert [e.get("cmd") for e in meio if e["tipo"] in ("comando", "retorno")] == ["p1", "s1", "s1", "p1"]
    ultimos = ponte.resumo_andamento()["ultimos_eventos"]
    assert {e.get("agente") for e in ultimos} == {None, "ag1"}


# ── O freio sai: nenhum limite de custo corta o lote no meio ─────────────────
# Teste por risco: nenhuma opção do SDK leva limite de custo, com qualquer valor no campo aposentado;
# número ou valor inválido nele não para nada e vira um evento "aviso"; null ou ausente, nada.


def _freio(repo, linha: str) -> None:
    arq = repo / "bridge.yaml"
    with arq.open("a", encoding="utf-8") as f:
        f.write(f"custo:\n  freio_lote_usd: {linha}\n")
    ponte._config = configuracao.carregar(arq)


@pytest.mark.parametrize("linha", [None, "12", "5.5", "null", "-1", "doze"])
def test_nenhuma_opcao_do_sdk_leva_limite_de_custo(repo, linha):
    if linha is not None:
        _freio(repo, linha)
    pasta = repo / "x"
    pasta.mkdir()
    opcoes = executor.montar_opcoes({"mensagem": "m"}, pasta, sinal={"parado": False, "recado_em": None})
    assert not [k for k in opcoes if "budget" in k.lower() or "custo" in k.lower() or "cost" in k.lower()]
    sdk = pytest.importorskip("claude_agent_sdk")
    vistos = {}

    class Opcoes(sdk.ClaudeAgentOptions):
        def __init__(self, **kw):
            vistos.update(kw)
            super().__init__(**kw)

    class Cliente:
        def __init__(self, options):
            vistos["options"] = options

    import unittest.mock as mock

    with mock.patch.object(sdk, "ClaudeAgentOptions", Opcoes), mock.patch.object(sdk, "ClaudeSDKClient", Cliente):
        executor.fabrica_sdk(opcoes)
    assert vistos["options"].max_budget_usd is None
    assert not hasattr(executor, "SUBTIPO_FREIO") and not hasattr(executor, "estado_do_freio")


class _ResultadoSemSucesso:
    """Um ResultMessage com erro e um subtipo qualquer (o de limite de custo não tem mais tratamento)."""

    def __init__(self, subtipo="error_max_budget_usd"):
        self.result, self.session_id, self.is_error = None, "s", True
        self.subtype, self.num_turns, self.total_cost_usd = subtipo, 7, 5.61


_ResultadoSemSucesso.__name__ = "ResultMessage"


@pytest.mark.parametrize(("linha", "aviso"), [("12", True), ("5.5", True), ("doze", True), ("0", True),
                                              ("null", False), (None, False)])  # fmt: skip
def test_freio_no_bridge_yaml_nao_para_e_vira_aviso(repo, linha, aviso):
    if linha is not None:
        _freio(repo, linha)
    est = _executar(ClienteQueEscreve)
    assert est["estado"] == ponte.TERMINADO and "motivo" not in est
    assert est["limites_lote"] == {"teto_lote_usd": None, "parada_lote_usd": None}
    avisos = [e for e in ponte.ler_eventos(ponte.ultima_execucao(), ultimos=50) if e["tipo"] == "aviso"]
    if aviso:
        assert len(avisos) == 1 and avisos[0]["campo"] == "custo.freio_lote_usd"
        assert "aposentado" in avisos[0]["texto"] and "botão Parar" in avisos[0]["texto"]
    else:
        assert avisos == []


# ── O aviso é o do início do lote ────────────────────────────────────────────
# Teste por risco: mudar o bridge.yaml no meio de uma execução simulada não muda o aviso do placar;
# execução antiga (sem limites_lote) segue como antes.


def _limites(repo, teto: str, freio: str | None = None) -> None:
    arq = repo / "bridge.yaml"
    base = arq.read_text(encoding="utf-8").split("custo:")[0]
    extra = f"  freio_lote_usd: {freio}\n" if freio is not None else ""
    arq.write_text(base + f"custo:\n  teto_lote_usd: {teto}\n{extra}", encoding="utf-8")
    ponte._config = configuracao.carregar(arq)


def test_mudar_o_bridge_yaml_no_meio_nao_muda_o_aviso(repo):
    _limites(repo, "8")

    class MudaNoMeio(executor.ClienteFalso):
        async def receive_response(self):
            yield executor.SystemMessage({"session_id": "s", "tools": [], "mcp_servers": []})
            _limites(repo, "2")  # o dono salva na aba Configurações com o lote rodando
            yield _ResultadoSemSucesso("success")  # custo 5,61: acima do teto novo (2), abaixo do do início (8)

    est = _executar(MudaNoMeio)
    assert est["limites_lote"] == {"teto_lote_usd": 8, "parada_lote_usd": None}
    p = json.loads(_placar_de(est["id"]).read_text(encoding="utf-8"))
    assert p["lote"]["teto_lote_usd"] == 8 and p["lote"]["acima_do_teto"] is False
    assert p["fonte"]["teto"].startswith("estado.json")


def test_resultado_de_limite_de_custo_nao_vira_parada_por_freio(repo):
    """Sem tratamento próprio: um resultado com o subtipo antigo segue o caminho de qualquer resultado."""

    class Antigo(executor.ClienteFalso):
        async def receive_response(self):
            yield executor.SystemMessage({"session_id": "s", "tools": [], "mcp_servers": []})
            yield _ResultadoSemSucesso()

    est = _executar(Antigo)
    assert not str(est.get("motivo") or "").startswith("freio")


def test_sem_aviso_no_inicio_grava_null(repo):
    _limites(repo, "null")
    est = _executar(ClienteQueEscreve)
    assert est["limites_lote"] == {"teto_lote_usd": None, "parada_lote_usd": None}
    p = json.loads(_placar_de(est["id"]).read_text(encoding="utf-8"))
    assert p["lote"]["teto_lote_usd"] is None and p["lote"]["acima_do_teto"] is None


def test_execucao_antiga_sem_limites(repo):
    _limites(repo, "8")
    pasta = repo / "antiga"
    pasta.mkdir()
    (pasta / "estado.json").write_text('{"id": "antiga", "custo_usd": 9}', encoding="utf-8")
    assert "max_budget_usd" not in executor.montar_opcoes({"mensagem": "m"}, pasta)
    assert executor.limites_gravados(pasta) is None


# ── Limite inválido com o motivo ─────────────────────────────────────────────
# Teste por risco: bridge.yaml que não carrega (campo obrigatório faltando ou arquivo ilegível) termina a execução
# como "erro", com fim e o motivo no estado.json e nos eventos, sem criar o cliente do modelo. Com o
# código de antes, o ErroPonte saía sem tratamento e o estado.json ficava "rodando".


class _ClienteVigiado(executor.ClienteFalso):
    criados: list = []

    def __init__(self, opcoes):
        _ClienteVigiado.criados.append(opcoes)
        super().__init__(opcoes)


def _entregar_e_estragar(repo, conteudo: str) -> Path:
    r = ponte.entregar("execute o lote", lancador=lambda p: os.getpid())
    pasta = _exec() / r["id"]
    (repo / "bridge.yaml").write_text(conteudo, encoding="utf-8")
    ponte._config = None  # o executor destacado lê o bridge.yaml do zero
    return pasta


def _trocar_secao(base: str, secao: str) -> str:
    """O bridge.yaml com uma seção de raiz trocada (o YAML recusa chave repetida só em alguns leitores)."""
    nome = secao.split(":", 1)[0]
    import yaml

    dados = yaml.safe_load(base)
    dados[nome] = {**dados.get(nome, {}), **yaml.safe_load(secao)[nome]}
    return yaml.safe_dump(dados, allow_unicode=True)


@pytest.mark.parametrize(
    ("conteudo", "trecho"),
    [
        ("mcp:\n  servidor: \"ponte ab\"\n", "mcp.servidor inválido"),
        ("projeto:\n  nome: \"\"\n", "campo obrigatório ausente"),
        (None, "ilegível"),
    ],
    ids=["servidor", "sem-nome", "ilegivel"],
)
def test_bridge_yaml_que_nao_carrega_termina_como_erro_sem_chamar_o_modelo(repo, conteudo, trecho):
    base = (repo / "bridge.yaml").read_text(encoding="utf-8")
    texto = _trocar_secao(base, conteudo) if conteudo is not None else "projeto: [sem fim\n  nome: x\n"
    pasta = _entregar_e_estragar(repo, texto)
    _ClienteVigiado.criados = []
    est = asyncio.run(executor.executar(pasta, _ClienteVigiado))
    assert _ClienteVigiado.criados == []
    gravado = ponte.ler_json(pasta / "estado.json")
    assert gravado["estado"] == ponte.ERRO and gravado["fim"]
    assert trecho in gravado["erro"] and gravado["erro"].startswith("bridge.yaml não carrega")
    assert est["estado"] == ponte.ERRO
    eventos = ponte.ler_eventos(pasta, ultimos=50)
    erros = [e for e in eventos if e["tipo"] == "erro"]
    assert len(erros) == 1 and erros[0]["texto"] == gravado["erro"]
    assert [e for e in eventos if e["tipo"] == "fim"][0]["texto"] == gravado["erro"]


@pytest.mark.parametrize(
    ("linha", "valor", "motivo"),
    [
        ("oito", "oito", "não é um número"),
        ("true", "True", "é um booleano, não um número"),
        ("0", "0", "precisa ser maior que zero"),
        ("-2", "-2", "precisa ser maior que zero"),
        (".inf", "inf", "não é um número finito"),
    ],
)
def test_aviso_invalido_nao_derruba_o_lote_mas_vira_evento_de_aviso(repo, linha, valor, motivo):
    _limites(repo, linha)
    est = _executar(ClienteQueEscreve)
    assert est["estado"] == ponte.TERMINADO
    assert est["limites_lote"] == {"teto_lote_usd": None, "parada_lote_usd": None}
    avisos = [e for e in ponte.ler_eventos(ponte.ultima_execucao(), ultimos=50) if e["tipo"] == "aviso"]
    assert len(avisos) == 1
    assert avisos[0]["campo"] == "custo.teto_lote_usd" and avisos[0]["valor"] == valor
    assert avisos[0]["motivo"] == motivo and "corrija no bridge.yaml" in avisos[0]["texto"].lower()


def test_aviso_null_ou_ausente_segue_sem_evento(repo):
    for linha in ("null", None):
        if linha is None:
            arq = repo / "bridge.yaml"
            arq.write_text(arq.read_text(encoding="utf-8").split("custo:")[0], encoding="utf-8")
            ponte._config = configuracao.carregar(arq)
        else:
            _limites(repo, linha)
        est = _executar(ClienteQueEscreve)
        assert est["estado"] != ponte.ERRO and est["limites_lote"]["teto_lote_usd"] is None
        assert not [e for e in ponte.ler_eventos(ponte.ultima_execucao(), ultimos=50) if e["tipo"] == "aviso"]


COMANDO_DO_LOTE_ANTERIOR = (
    "date +%H:%M && timeout 590 uv run --project tools-bridge pytest tests -q 2>&1 | tail -4; date +%H:%M"
)


def test_timeout_antes_do_comando_de_testes():
    assert executor.roda_testes(COMANDO_DO_LOTE_ANTERIOR)
    for c in ("timeout 590 pytest -q", "timeout -k 5 590 uv run pytest", "timeout -s KILL 10m ruff check .",
              "timeout --preserve-status 2.5 python -m pytest"):  # fmt: skip
        assert executor.roda_testes(c), c
    for c in ("timeout 5 cat log.txt", "echo timeout 590 pytest", "grep timeout executor.py"):
        assert not executor.roda_testes(c), c


def test_resumo_do_caso_real_e_o_do_pytest_nao_a_hora(repo):
    """O caso que já se perdeu: o resumo saiu "18:16" (a hora do último date)."""
    saida = "18:14\n........ [100%]\n404 passed, 1 skipped in 61.75s (0:01:01)\n18:16\n"
    assert executor.resumo_retorno(saida, comando=COMANDO_DO_LOTE_ANTERIOR) == (
        "404 passed, 1 skipped in 61.75s (0:01:01)"
    )
    t = executor.Tradutor(repo)
    t(executor.AssistantMessage([ToolUseBlock("z", "Bash", {"command": COMANDO_DO_LOTE_ANTERIOR})]))
    (ret,) = t(UserMessage([ToolResultBlock("z", saida)]))
    assert ret["texto"].startswith("404 passed, 1 skipped in 61.75s")



def test_outro_resulterror_continua_erro(repo):
    class OutroErro(executor.ClienteFalso):
        async def receive_response(self):
            yield executor.SystemMessage({"session_id": "s", "tools": [], "mcp_servers": []})
            erro = RuntimeError("Claude Code returned an error result: max turns")
            erro.subtype = "error_max_turns"
            raise erro

    est = _executar(OutroErro)
    assert est["estado"] == ponte.ERRO and "max turns" in est["erro"]


# ── A página na entrega (start.ps1) e a janela como opção ──
# Teste por risco: start que falha, que demora e que não existe → a entrega segue; nada do start no
# stdout do servidor MCP. O start.ps1 de verdade nunca roda aqui: os testes usam start.ps1 falsos.


def test_entregar_e_responder_chamam_o_start_e_janela_e_opcao(repo, _sem_janela_e_sem_chave, _paginas):
    r = ponte.entregar("lote", lancador=lambda p: 999_999_999)
    assert _paginas == [1] and r["pagina"] == "http://127.0.0.1:8799/ (teste)"
    assert _sem_janela_e_sem_chave == [] and "não aberta" in r["janela"]  # janela: padrão false
    ponte.atualizar_estado(_exec() / r["id"], estado=ponte.ESPERANDO, sessao="s1")
    r2 = ponte.responder("segue", lancador=_lancador_vivo)
    assert _paginas == [1, 1] and r2["pagina"].startswith("http://127.0.0.1:8799/")
    assert _sem_janela_e_sem_chave == []


def test_pagina_que_levanta_nao_derruba_a_entrega(repo, monkeypatch):
    def quebra():
        raise RuntimeError("sem PowerShell")

    monkeypatch.setattr(ponte, "abrir_pagina", quebra)
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    assert r["estado"] == ponte.RODANDO and r["pagina"] == "não abriu (RuntimeError: sem PowerShell)"


def _start_falso(tmp_path: Path, corpo: str) -> Path:
    arq = tmp_path / "start.ps1"
    arq.write_text(corpo, encoding="utf-8-sig")
    return arq


so_windows = pytest.mark.skipif(sys.platform != "win32", reason="start.ps1 só no Windows")


@so_windows
def test_pagina_com_o_endereco_quando_o_start_da_certo(tmp_path):
    arq = _start_falso(tmp_path, "Write-Output 'Subiu o observa · t (pid 1, porta 8799).'\n"
                       "Write-Output '   neste computador: http://127.0.0.1:8799/'\n"
                       "Write-Output '   navegador: abri http://127.0.0.1:8799/'\nexit 0\n")  # fmt: skip
    assert ABRIR_PAGINA_DE_VERDADE(arq) == "http://127.0.0.1:8799/ · navegador: abri http://127.0.0.1:8799/"


@so_windows
def test_pagina_com_o_aviso_do_start_que_nao_impede(tmp_path):
    """O start que avisa e sai com 0 (a rede salva que só vale ao reiniciar): a página volta, com o aviso junto."""
    arq = _start_falso(tmp_path, "[Console]::OutputEncoding = [Text.Encoding]::UTF8\n"  # como o start.ps1 de verdade
                       "[Console]::Out.WriteLine('AVISO  a rede está ligada no bridge.yaml: falta reiniciar.')\n"
                       "[Console]::Out.WriteLine('O observa já está no ar (pid 1, desde 08:00): não subi outro.')\n"
                       "[Console]::Out.WriteLine('   neste computador: http://127.0.0.1:8799/')\n"
                       "[Console]::Out.WriteLine('   navegador: não abri (já está aberta)')\nexit 0\n")  # fmt: skip
    assert ABRIR_PAGINA_DE_VERDADE(arq) == ("http://127.0.0.1:8799/ · navegador: não abri (já está aberta) · "
                                            "AVISO  a rede está ligada no bridge.yaml: falta reiniciar.")  # fmt: skip


@so_windows
def test_pagina_com_o_motivo_quando_o_start_falha(tmp_path):
    arq = _start_falso(tmp_path, "Write-Output 'ERRO  porta 8701 ocupada por x (pid 7). Nada foi encerrado.'\n"
                       "Write-Output '   -> troque a porta'\nexit 1\n")  # fmt: skip
    r = ABRIR_PAGINA_DE_VERDADE(arq)
    assert r.startswith("não abriu (start.ps1 saiu com 1): ERRO  porta 8701 ocupada por x (pid 7)") and "start.ps1" in r


@so_windows
def test_pagina_quando_o_start_demora_nao_atrasa_a_entrega_mais_que_o_limite(tmp_path):
    arq = _start_falso(tmp_path, "Start-Sleep -Seconds 40\n")
    t0 = time.monotonic()
    r = ABRIR_PAGINA_DE_VERDADE(arq, espera_s=2)
    assert time.monotonic() - t0 < 8 and r.startswith("não abriu: o start.ps1 passou de 2 s")


def test_pagina_quando_o_start_nao_existe(tmp_path):
    r = ABRIR_PAGINA_DE_VERDADE(tmp_path / "nao-existe" / "start.ps1")
    assert r.startswith("não abriu: start.ps1 não encontrado em ")


def test_pagina_espera_no_maximo_15_s_e_o_start_e_o_da_raiz():
    assert ponte.ESPERA_PAGINA_S == 15 and ponte.START == ponte.PASTA.parents[1] / "start.ps1"
    assert ponte.START.is_file()


@so_windows
def test_start_nao_herda_o_stdout_do_servidor_mcp(tmp_path, capfd, monkeypatch):
    arq = _start_falso(tmp_path, "Write-Output 'LIXO-DO-START'\n[Console]::Out.WriteLine('LIXO-DIRETO')\n"
                       "[Console]::Error.WriteLine('LIXO-ERRO')\nexit 0\n")  # fmt: skip
    ABRIR_PAGINA_DE_VERDADE(arq)
    saida = capfd.readouterr()
    assert "LIXO" not in saida.out and "LIXO" not in saida.err
    chamadas = []
    real = ponte.subprocess.Popen

    def espia(cmd, **k):
        chamadas.append(k)
        return real(cmd, **k)

    monkeypatch.setattr(ponte.subprocess, "Popen", espia)
    ABRIR_PAGINA_DE_VERDADE(arq)
    k = chamadas[0]
    assert k["stdin"] is ponte.subprocess.DEVNULL and k["stdout"] is ponte.subprocess.PIPE
    assert k["stderr"] is ponte.subprocess.STDOUT and k["creationflags"] & ponte.subprocess.CREATE_NO_WINDOW


# ── Lote completo depois de uma continuação ──────────────────────────────────
# Amostra: dois bilhetes de volta do mesmo lote, no formato real (o parcial e o completo, que cita
# "o bilhete parcial" na terceira linha).

DADOS = Path(__file__).resolve().parent / "dados"
VOLTA_PARCIAL = (DADOS / "volta_parcial.md").read_text(encoding="utf-8")
VOLTA_COMPLETO = (DADOS / "volta_completo.md").read_text(encoding="utf-8")


def test_bilhetes_de_volta_parcial_e_completo():
    assert "parcial" in "\n".join(VOLTA_COMPLETO.splitlines()[:4]).lower()  # a regra antiga errava aqui
    assert executor.bilhete_parcial(VOLTA_PARCIAL) is True
    assert executor.bilhete_parcial(VOLTA_COMPLETO) is False


@pytest.mark.parametrize(("volta", "esperado"), [(VOLTA_PARCIAL, ponte.ESPERANDO), (VOLTA_COMPLETO, ponte.TERMINADO)])
def test_estado_final_com_os_bilhetes_reais(repo, volta, esperado):
    antes = ponte.ultimo_bilhete_de_volta()
    with _ponte_md(repo).open("a", encoding="utf-8") as f:
        f.write("\n---\n\n" + volta)
    est = executor.estado_final(repo, antes, {})
    assert est["estado"] == esperado, est


@pytest.mark.parametrize(("bilhete", "parcial"), [
    ("🟪 BILHETE · Claude Code → Claude do chat · parcial\nFase: 1 · Lote: 1\n", True),
    ("🟪 BILHETE · Claude Code → Claude do chat\n\nOnda: 3 · Lote: 2 · parcial: esperando\n", True),
    ("🟪 BILHETE · Claude Code → Claude do chat\nFase: 1 · Lote: 1 · completo\nO bilhete parcial foi aprovado.\n", False),
    ("🟪 BILHETE · Claude Code → Claude do chat\nFase: 1 · Lote: 1\n\nparcial\nparcial\n", False),
    ("🟪 BILHETE · Claude Code → Claude do chat\nRecebi a resposta ao bilhete parcial.\nFase: 1 · Lote: 1\n", False),
])  # fmt: skip
def test_parcial_so_no_cabecalho_e_na_linha_do_lote(bilhete, parcial):
    assert executor.bilhete_parcial(bilhete) is parcial


# ── estado.json com dois processos (Windows recusa trocar ou ler um arquivo aberto) ──


def test_gravar_e_ler_json_tentam_de_novo_quando_o_arquivo_esta_aberto(tmp_path, monkeypatch):
    """O observa lê o estado.json enquanto o executor o troca: no Windows, a troca (ou a leitura) falha
    com PermissionError naquele instante. A ponte tenta de novo em vez de derrubar o lote."""
    arq = tmp_path / "estado.json"
    falhas = {"replace": 2, "ler": 2}
    replace, read_text = os.replace, Path.read_text

    def replace_ocupado(a, b):
        if falhas["replace"]:
            falhas["replace"] -= 1
            raise PermissionError(13, "Acesso negado")
        return replace(a, b)

    def ler_ocupado(self, *a, **k):
        if self == arq and falhas["ler"]:
            falhas["ler"] -= 1
            raise PermissionError(13, "Acesso negado")
        return read_text(self, *a, **k)

    monkeypatch.setattr(ponte, "ESPERA_TENTATIVA_S", 0.001)
    monkeypatch.setattr(ponte.os, "replace", replace_ocupado)
    monkeypatch.setattr(Path, "read_text", ler_ocupado)
    ponte.gravar_json(arq, {"estado": "rodando"})
    assert ponte.ler_json(arq) == {"estado": "rodando"} and falhas == {"replace": 0, "ler": 0}
    falhas["replace"] = 99
    with pytest.raises(PermissionError):
        ponte.gravar_json(arq, {"estado": "outro"})


# ── Parar no fim do item ─────────────────────────────────────────────────────

ANDAMENTO_3_ITENS = """\
# Andamento

## Itens do lote atual (Fase 2 · Lote 1)

- [ ] 1/3 · Primeiro
- [ ] 2/3 · Segundo
- [ ] 3/3 · Terceiro
"""


def _marcar(raiz: Path, k: int) -> None:
    arq = raiz / "bridge-notes" / "andamento.md"
    t = arq.read_text(encoding="utf-8").replace(f"- [ ] {k}/3", f"- [x] {k}/3", 1)
    arq.write_text(t, encoding="utf-8")


class ClienteComGanchos(executor.ClienteFalso):
    """Roda um roteiro: ("ferramenta", agent_id, evento) chama o gancho como o SDK chamaria;
    ("pedido",) e ("agora",) pedem a parada pela ponte; ("item", k) marca o item; ("bilhete", lote)
    grava a volta; ("esperar",) espera a interrupção (até 10 s). Guarda o que cada gancho devolveu."""

    roteiro: list = []
    respostas: list = []

    async def receive_response(self):
        sessao = self.opcoes.get("resume") or "sessao-falsa"
        yield executor.SystemMessage({"session_id": sessao, "model": "modelo-falso", "tools": [], "mcp_servers": []})
        pasta = ponte.ultima_execucao()
        for passo in self.roteiro:
            if passo[0] == "ferramenta":
                agente, evento = passo[1], passo[2] if len(passo) > 2 else "PostToolUse"
                entrada = {"hook_event_name": evento, "tool_name": "Agent" if agente is None else "Bash",
                           "tool_input": {}, "tool_use_id": "t1", "session_id": sessao}  # fmt: skip
                if agente:
                    entrada["agent_id"] = agente
                gancho = self.opcoes["hooks"][evento][0]
                type(self).respostas.append(await gancho(entrada, "t1", {"signal": None}))
            elif passo[0] == "pedido":
                ponte.pedir_parada_no_item(pasta.name)
            elif passo[0] == "agora":
                ponte.pedir_parada_agora(pasta.name)
            elif passo[0] == "item":
                _marcar(ponte.config().raiz_auto_bridge, passo[1])
            elif passo[0] == "bilhete":
                _bilhete_novo(ponte.config().raiz_auto_bridge, passo[1])
            elif passo[0] == "esperar":
                fim = asyncio.get_running_loop().time() + 10
                while not self.interrompido and asyncio.get_running_loop().time() < fim:
                    await asyncio.sleep(0.05)
                if self.interrompido:
                    return
        yield executor.ResultMessage("fim do turno", sessao)


def _com_roteiro(roteiro: list, antes=None) -> tuple[dict, Path, list]:
    class Cliente(ClienteComGanchos):
        pass

    Cliente.roteiro, Cliente.respostas = roteiro, []
    r = ponte.entregar("execute o lote", lancador=lambda p: os.getpid())
    pasta = _exec() / r["id"]
    if antes:
        antes(pasta)
    est = asyncio.run(executor.executar(pasta, Cliente))
    return est, pasta, Cliente.respostas


def _recados(respostas: list) -> list[bool]:
    return [bool(r.get("hookSpecificOutput", {}).get("additionalContext")) for r in respostas]


@pytest.fixture()
def lote3(repo, monkeypatch):
    (repo / "bridge-notes" / "andamento.md").write_text(ANDAMENTO_3_ITENS, encoding="utf-8")
    monkeypatch.setattr(executor, "INTERVALO_PARAR_S", 0.05)
    return repo


def test_pedido_antes_da_primeira_ferramenta(lote3):
    est, pasta, resp = _com_roteiro(
        [("ferramenta", None), ("item", 1), ("bilhete", "1 parcial: parado pelo operador no fim da tarefa 1"), ("ferramenta", None)],
        antes=lambda p: ponte.pedir_parada_no_item(p.name),
    )
    assert _recados(resp) == [True, False]
    assert resp[0]["hookSpecificOutput"] == {"hookEventName": "PostToolUse", "additionalContext": executor.RECADO_PARADA}
    assert est["estado"] == ponte.PARADO and est["motivo"] == "parado pelo operador no fim da tarefa 1"
    assert est["parado_em"] and est["recado_entregue_em"] and est["primeiro_pendente"].startswith("2/3")
    tipos = [e["tipo"] for e in ponte.ler_eventos(pasta, ultimos=50)]
    assert tipos.count("recado_entregue") == 1 and tipos.count("parar") == 1


def test_pedido_durante_o_lote_vale_na_ferramenta_seguinte(lote3):
    est, pasta, resp = _com_roteiro([("ferramenta", None), ("item", 1), ("ferramenta", None), ("pedido",),
                                     ("ferramenta", None), ("item", 2), ("bilhete", "1 parcial: falta o item 3")])  # fmt: skip
    assert _recados(resp) == [False, False, True]
    assert est["estado"] == ponte.PARADO and est["motivo"] == "parado pelo operador no fim da tarefa 2"


def test_pedido_repetido_nao_muda_nada(lote3):
    est, pasta, resp = _com_roteiro([("pedido",), ("pedido",), ("ferramenta", None), ("pedido",), ("ferramenta", None),
                                     ("ferramenta", None, "PostToolUseFailure"), ("bilhete", "1 parcial")])  # fmt: skip
    assert _recados(resp) == [True, False, False]
    eventos = ponte.ler_eventos(pasta, ultimos=50)
    assert [e["tipo"] for e in eventos].count("parar") == 1
    assert est["motivo"] == "parado pelo operador no fim da tarefa"  # nenhum [x] no andamento: sem o número


def test_pedido_com_subagente_em_curso_espera_o_principal(lote3):
    est, pasta, resp = _com_roteiro([("pedido",), ("ferramenta", "sub-1"), ("ferramenta", "sub-1", "PostToolUseFailure"),
                                     ("ferramenta", None), ("item", 1), ("bilhete", "1 parcial")])  # fmt: skip
    assert _recados(resp) == [False, False, True]
    recado = next(e for e in ponte.ler_eventos(pasta, ultimos=50) if e["tipo"] == "recado_entregue")
    assert "agente" not in recado and recado["ferramenta"] == "Agent"
    assert est["estado"] == ponte.PARADO


def test_recado_pela_falha_da_ferramenta(lote3):
    est, pasta, resp = _com_roteiro([("pedido",), ("ferramenta", None, "PostToolUseFailure"), ("bilhete", "1 parcial")])
    assert resp[0]["hookSpecificOutput"]["hookEventName"] == "PostToolUseFailure"
    assert est["estado"] == ponte.PARADO


def test_lote_ja_no_fim_termina_inteiro(lote3):
    """O recado chega no último item: ele termina, o bilhete é completo e não sobra item sem [x]."""
    est, pasta, resp = _com_roteiro([("item", 1), ("item", 2), ("pedido",), ("ferramenta", None), ("item", 3),
                                     ("bilhete", "1 completo")])  # fmt: skip
    assert _recados(resp) == [True]
    assert est["estado"] == ponte.TERMINADO and "motivo" not in est


def test_pedido_sem_ferramenta_depois_nao_entrega_recado(lote3):
    est, pasta, resp = _com_roteiro([("item", 1), ("item", 2), ("item", 3), ("pedido",), ("bilhete", "1 completo")])
    assert resp == [] and est["estado"] == ponte.TERMINADO and "recado_entregue_em" not in est


def test_bilhete_completo_com_item_sem_x_fica_parado(lote3):
    est, pasta, resp = _com_roteiro([("pedido",), ("ferramenta", None), ("item", 1), ("bilhete", "1 completo")])
    assert est["estado"] == ponte.PARADO and est["motivo"].endswith("tarefa 1")


def test_parar_agora_depois_do_pedido(lote3):
    inicio = time.monotonic()
    est, pasta, resp = _com_roteiro([("pedido",), ("ferramenta", None), ("agora",), ("esperar",)])
    assert _recados(resp) == [True]
    assert est["estado"] == ponte.PARADO and est["motivo"] == "interrompido pela ação parar"
    assert time.monotonic() - inicio < 10
    modos = [e.get("modo") for e in ponte.ler_eventos(pasta, ultimos=50) if e["tipo"] == "parar"]
    assert modos[:2] == ["item", "agora"]


def test_responder_continua_depois_da_parada_no_item(lote3):
    est, pasta, resp = _com_roteiro([("pedido",), ("ferramenta", None), ("item", 1), ("bilhete", "1 parcial")])
    assert est["estado"] == ponte.PARADO
    _segundo_novo()
    r = ponte.responder("continue do item 2", lancador=_lancador_vivo)
    pedido = ponte.ler_json(_exec() / r["id"] / "pedido.json")
    assert pedido["resume"] == "sessao-falsa" and pedido["origem"] == pasta.name
    assert not (_exec() / r["id"] / ponte.ARQUIVO_PARAR_NO_ITEM).exists()


def test_pedir_parada_so_com_a_execucao_rodando(repo):
    with pytest.raises(ponte.ErroPonte, match="inválido"):
        ponte.pedir_parada_no_item("../fora")
    with pytest.raises(ponte.ErroPonte, match="não encontrada"):
        ponte.pedir_parada_no_item("20990101-000000-abcdef")
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    pasta = _exec() / r["id"]
    ponte.atualizar_estado(pasta, estado=ponte.TERMINADO)
    antes = sorted(p.name for p in pasta.iterdir())
    for pedir in (ponte.pedir_parada_no_item, ponte.pedir_parada_agora):
        with pytest.raises(ponte.ErroPonte, match="não está rodando"):
            pedir(r["id"])
    assert sorted(p.name for p in pasta.iterdir()) == antes
    ponte.atualizar_estado(pasta, estado=ponte.RODANDO, pid=999_999_999)  # processo morto
    with pytest.raises(ponte.ErroPonte, match="não está rodando"):
        ponte.pedir_parada_no_item(r["id"])


def test_pedir_parada_grava_a_hora_e_o_evento_e_nao_espera(repo):
    r = ponte.entregar("lote", lancador=_lancador_vivo)
    pasta = _exec() / r["id"]
    a = ponte.pedir_parada_no_item(r["id"])
    b = ponte.pedir_parada_no_item(r["id"])
    assert a["repetido"] is False and b == {**a, "repetido": True}
    assert (pasta / "parar_no_item").read_text(encoding="utf-8") == a["pedido_em"]
    c = ponte.pedir_parada_agora(r["id"])
    assert c["modo"] == "agora" and (pasta / "parar").read_text(encoding="utf-8") == c["pedido_em"]
    assert ponte.ler_json(pasta / "estado.json")["estado"] == ponte.RODANDO  # não esperou parar


def test_opcoes_levam_os_ganchos_e_a_fabrica_monta_o_hook_matcher(repo):
    pasta = repo / "x"
    pasta.mkdir()
    assert "hooks" not in executor.montar_opcoes({}, pasta)
    op = executor.montar_opcoes({}, pasta, sinal={"parado": False, "recado_em": None})
    assert set(op["hooks"]) == {"PostToolUse", "PostToolUseFailure"}
    from claude_agent_sdk import HookMatcher

    vistos = {}

    class Espia:
        def __init__(self, options):
            vistos["hooks"] = options.hooks

    import claude_agent_sdk

    original = claude_agent_sdk.ClaudeSDKClient
    claude_agent_sdk.ClaudeSDKClient = Espia
    try:
        executor.fabrica_sdk(op)
    finally:
        claude_agent_sdk.ClaudeSDKClient = original
    assert all(isinstance(m, HookMatcher) and m.matcher is None and len(m.hooks) == 1
               for ms in vistos["hooks"].values() for m in ms)  # fmt: skip


# ── Parada automática, opcional ──────────────────────────────────────────────
# Teste por risco: desligada, chega, não chega, chega no último item, pedido do operador antes,
# continuação (a conta recomeça), valor inválido e contador sem número.


class _ContadorFalso:
    """O contador que a vigia lê: custo e envios mudam pelo roteiro ("custo", x)."""

    def __init__(self):
        self.custo, self.envios = None, 0

    def resumo(self) -> dict:
        tem = self.custo is not None
        return {"custo_usd": self.custo, "envios": self.envios, "chamadas": int(tem),
                "motivo": None if tem else "nenhum evento api_request recebido ainda"}  # fmt: skip

    def fechar(self) -> dict:
        return self.resumo()

    def concluir(self, comparacao) -> dict:
        return self.resumo()

    def ambiente(self) -> dict:
        return {}


class ClienteComCusto(ClienteComGanchos):
    """ClienteComGanchos com o passo ("custo", x): o contador falso passa a ter x e a vigia tem tempo de ver."""

    async def receive_response(self):
        roteiro = list(type(self).roteiro)
        passos, type(self).roteiro = [], []
        for passo in roteiro:
            if passo[0] == "custo":
                passos.append(("_custo", passo[1]))
            else:
                passos.append(passo)
        type(self).roteiro = [p for p in passos if p[0] != "_custo"]
        sessao = self.opcoes.get("resume") or "sessao-falsa"
        yield executor.SystemMessage({"session_id": sessao, "model": "modelo-falso", "tools": [], "mcp_servers": []})
        for passo in passos:
            if passo[0] == "_custo":
                _CONTADORES[-1].custo, _CONTADORES[-1].envios = passo[1], int(passo[1] is not None)
                await asyncio.sleep(0.25)
                continue
            type(self).roteiro = [passo]
            async for m in ClienteComGanchos.receive_response(self):
                if type(m).__name__ in ("SystemMessage", "ResultMessage"):
                    continue
                yield m
            if self.interrompido:
                return
        yield executor.ResultMessage("fim do turno", sessao)


_CONTADORES: list[_ContadorFalso] = []


def _parada(repo, linha: str | None, teto: str = "8") -> None:
    arq = repo / "bridge.yaml"
    base = arq.read_text(encoding="utf-8").split("custo:")[0]
    extra = f"  parada_lote_usd: {linha}\n" if linha is not None else ""
    arq.write_text(base + f"custo:\n  teto_lote_usd: {teto}\n{extra}", encoding="utf-8")
    ponte._config = configuracao.carregar(arq)


def _com_custo(roteiro: list, antes=None, responder: str | None = None) -> tuple[dict, Path, list]:
    class Cliente(ClienteComCusto):
        pass

    Cliente.roteiro, Cliente.respostas = roteiro, []
    if responder:
        r = ponte.responder(responder, lancador=lambda p: os.getpid())
    else:
        r = ponte.entregar("execute o lote", lancador=lambda p: os.getpid())
    pasta = _exec() / r["id"]
    if antes:
        antes(pasta)
    est = asyncio.run(executor.executar(pasta, Cliente))
    return est, pasta, Cliente.respostas


@pytest.fixture()
def auto(lote3, monkeypatch):
    _CONTADORES.clear()

    def abrir(pasta):
        _CONTADORES.append(_ContadorFalso())
        return _CONTADORES[-1]

    monkeypatch.setattr(executor, "abrir_contador", abrir)
    return lote3


def _eventos(pasta: Path, tipo: str) -> list[dict]:
    return [e for e in ponte.ler_eventos(pasta, ultimos=200) if e["tipo"] == tipo]


def test_parada_desligada_nao_para_por_custo_algum(auto):
    for linha in (None, "null"):
        _parada(auto, linha)
        est, pasta, resp = _com_custo([("ferramenta", None), ("custo", 50.0), ("ferramenta", None), ("item", 1),
                                       ("item", 2), ("item", 3), ("bilhete", f"1 completo {linha}")])  # fmt: skip
        assert est["limites_lote"] == {"teto_lote_usd": 8, "parada_lote_usd": None}
        assert est["estado"] == ponte.TERMINADO and _recados(resp) == [False, False]
        assert not _eventos(pasta, "parar") and "parada_origem" not in est
        assert not (pasta / ponte.ARQUIVO_PARAR_NO_ITEM).exists()
        _segundo_novo()  # id novo


def test_chega_no_limite_e_para_no_fim_do_item_pelo_mesmo_caminho_do_botao(auto):
    _parada(auto, "1")
    est, pasta, resp = _com_custo([("ferramenta", None), ("custo", 0.5), ("item", 1), ("ferramenta", None),
                                   ("custo", 1.2), ("ferramenta", None), ("ferramenta", None), ("item", 2),
                                   ("bilhete", "1 parcial: parado pelo limite de US$ 1 no fim da tarefa 2")])  # fmt: skip
    assert _recados(resp) == [False, False, True, False]
    recado = resp[2]["hookSpecificOutput"]["additionalContext"]
    assert "limite de US$ 1" in recado and "parado pelo limite de US$ 1 no fim da tarefa k" in recado
    assert est["estado"] == ponte.PARADO and est["motivo"] == "parado pelo limite de US$ 1 no fim da tarefa 2"
    assert est["parada_origem"] == "limite" and est["limite_custo_usd"] == 1.2 and est["limite_atingido_em"]
    assert (pasta / ponte.ARQUIVO_PARAR_NO_ITEM).read_text(encoding="utf-8") == est["limite_atingido_em"]
    (parar,) = _eventos(pasta, "parar")
    assert parar["origem"] == "limite" and parar["modo"] == "item" and parar["limite_usd"] == 1
    assert "US$ 1" in parar["texto"]
    (entregue,) = _eventos(pasta, "recado_entregue")
    assert entregue["origem"] == "limite"


def test_igual_ao_limite_ja_conta_e_valor_com_centavos_no_texto(auto):
    _parada(auto, "2.5")
    est, pasta, resp = _com_custo([("custo", 2.5), ("ferramenta", None), ("item", 1), ("bilhete", "1 parcial")])
    assert est["motivo"] == "parado pelo limite de US$ 2,50 no fim da tarefa 1"


def test_nao_chega_no_limite_termina_como_sempre(auto):
    _parada(auto, "5")
    est, pasta, resp = _com_custo([("ferramenta", None), ("custo", 4.99), ("item", 1), ("ferramenta", None),
                                   ("item", 2), ("item", 3), ("bilhete", "1 completo")])  # fmt: skip
    assert est["estado"] == ponte.TERMINADO and "motivo" not in est and _recados(resp) == [False, False]
    assert not _eventos(pasta, "parar") and est["limites_lote"]["parada_lote_usd"] == 5


def test_chega_no_ultimo_item_termina_como_lote_completo(auto):
    _parada(auto, "1")
    est, pasta, resp = _com_custo([("item", 1), ("item", 2), ("custo", 1.0), ("ferramenta", None), ("item", 3),
                                   ("bilhete", "1 completo")])  # fmt: skip
    assert _recados(resp) == [True]
    assert est["estado"] == ponte.TERMINADO and "motivo" not in est
    assert est["parada_origem"] == "limite"  # o pedido existiu; o lote acabou inteiro


def test_pedido_do_operador_antes_vale_o_dele_e_um_recado_so(auto):
    _parada(auto, "1")
    est, pasta, resp = _com_custo([("pedido",), ("ferramenta", None), ("custo", 3.0), ("ferramenta", None),
                                   ("pedido",), ("item", 1), ("bilhete", "1 parcial")])  # fmt: skip
    assert _recados(resp) == [True, False]
    assert resp[0]["hookSpecificOutput"]["additionalContext"] == executor.RECADO_PARADA
    assert est["motivo"] == "parado pelo operador no fim da tarefa 1" and est["parada_origem"] == "operador"
    (parar,) = _eventos(pasta, "parar")
    assert parar["origem"] == "operador"
    assert "limite_atingido_em" not in est


def test_operador_e_limite_ao_mesmo_tempo_gravam_um_pedido_so(auto):
    _parada(auto, "1")
    r = ponte.entregar("execute o lote", lancador=lambda p: os.getpid())
    pasta = _exec() / r["id"]
    ponte.pedir_parada_no_item(r["id"])
    sinal = {"limite": 1.0, "origem": None}
    assert executor.pedir_parada_pelo_limite(pasta, sinal, 1.5) is False
    assert sinal["origem"] == "operador" and len(_eventos(pasta, "parar")) == 1
    assert executor.pedir_parada_pelo_limite(pasta, sinal, 9.0) is False  # uma vez só
    outra = {"limite": 1.0, "origem": None}
    (pasta / ponte.ARQUIVO_PARAR_NO_ITEM).unlink()
    assert executor.pedir_parada_pelo_limite(pasta, outra, 1.5) is True
    assert ponte.pedir_parada_no_item(r["id"])["repetido"] is True  # o botão depois: o mesmo pedido


def test_parar_agora_segue_valendo_depois_do_pedido_automatico(auto):
    _parada(auto, "1")
    est, pasta, resp = _com_custo([("custo", 2.0), ("ferramenta", None), ("agora",), ("esperar",)])
    assert _recados(resp) == [True]
    assert est["estado"] == ponte.PARADO and est["motivo"] == "interrompido pela ação parar"
    assert [e["origem"] for e in _eventos(pasta, "parar") if e.get("modo")] == ["limite", "operador"]


def test_continuacao_recomeca_a_conta(auto):
    _parada(auto, "1")
    est, pasta, resp = _com_custo([("custo", 1.2), ("ferramenta", None), ("item", 1), ("bilhete", "1 parcial")])
    assert est["motivo"] == "parado pelo limite de US$ 1 no fim da tarefa 1"
    _segundo_novo()
    est2, pasta2, resp2 = _com_custo([("custo", 0.6), ("ferramenta", None), ("item", 2), ("item", 3),
                                      ("bilhete", "1 completo")], responder="continue do item 2")  # fmt: skip
    assert ponte.ler_json(pasta2 / "pedido.json")["origem"] == pasta.name
    assert est2["estado"] == ponte.TERMINADO and _recados(resp2) == [False]  # 0,6 próprio, não 1,8 somado
    assert not _eventos(pasta2, "parar") and est2["limites_lote"]["parada_lote_usd"] == 1


@pytest.mark.parametrize(
    ("linha", "valor", "motivo"),
    [("doze", "doze", "não é um número"), ("true", "True", "é um booleano, não um número"),
     ("0", "0", "precisa ser maior que zero"), ("-3", "-3", "precisa ser maior que zero"),
     (".nan", "nan", "não é um número finito")],
)  # fmt: skip
def test_valor_invalido_vira_aviso_e_o_lote_segue_sem_parada(auto, linha, valor, motivo):
    """A entrega recusa parada inválida; se o arquivo muda entre a entrega e o começo do
    executor, o executor ainda registra o aviso e segue sem parada."""
    _parada(auto, None)
    est, pasta, resp = _com_custo([("custo", 99.0), ("ferramenta", None), ("item", 1), ("item", 2), ("item", 3),
                                   ("bilhete", "1 completo")], antes=lambda p: _parada(auto, linha))  # fmt: skip
    assert est["estado"] == ponte.TERMINADO and est["limites_lote"] == {"teto_lote_usd": 8, "parada_lote_usd": None}
    (aviso,) = _eventos(pasta, "aviso")
    assert aviso["campo"] == "custo.parada_lote_usd" and aviso["valor"] == valor and aviso["motivo"] == motivo
    assert aviso["texto"].startswith("Sprint sem parada automática") and "null para Sprint sem parada automática" in aviso["texto"]
    assert not _eventos(pasta, "parar")


def test_sem_contador_avisa_logo_e_segue_sem_parada(auto, monkeypatch):
    _parada(auto, "1")
    monkeypatch.setattr(executor, "abrir_contador", lambda pasta: None)
    est, pasta, resp = _com_custo([("ferramenta", None), ("item", 1), ("item", 2), ("item", 3), ("bilhete", "1 completo")])
    assert est["estado"] == ponte.TERMINADO
    assert est["parada_inativa_motivo"] == executor.SEM_CONTADOR_NO_COMMIT
    (aviso,) = [a for a in _eventos(pasta, "aviso") if "parada automática" in a["texto"]]
    assert aviso["texto"].startswith("a parada automática não vai funcionar nesta Sprint: ")
    assert not _eventos(pasta, "parar")


def test_contador_sem_numero_depois_da_espera_avisa_uma_vez(auto, monkeypatch):
    _parada(auto, "1")
    monkeypatch.setattr(executor, "ESPERA_SEM_NUMERO_S", 0.1)
    est, pasta, resp = _com_custo([("ferramenta", None), ("custo", None), ("ferramenta", None), ("item", 1),
                                   ("item", 2), ("item", 3), ("bilhete", "1 completo")])  # fmt: skip
    avisos = [a for a in _eventos(pasta, "aviso") if "não vai funcionar" in a["texto"]]
    assert len(avisos) == 1 and "nenhum evento api_request" in avisos[0]["texto"]
    assert est["estado"] == ponte.TERMINADO and not _eventos(pasta, "parar")


def test_conferir_limite_commit_sem_numero_e_falha_do_contador(tmp_path):
    pasta = tmp_path / "x"
    pasta.mkdir()
    ponte.gravar_json(pasta / "estado.json", {})

    class Quebra:
        def resumo(self):
            raise RuntimeError("travado")

    sinal = {"limite": 1.0, "origem": None}
    executor.conferir_limite(pasta, Quebra(), sinal, 0.0)
    assert sinal["limite_encerrado"]
    assert "travado" in ponte.ler_json(pasta / "estado.json")["parada_inativa_motivo"]
    desligada = {"limite": None}
    executor.conferir_limite(pasta, Quebra(), desligada, 999.0)  # desligada: nem lê o contador
    assert "limite_encerrado" not in desligada
    espera = {"limite": 1.0}
    c = _ContadorFalso()
    executor.conferir_limite(pasta, c, espera, 1.0)  # sem número ainda, dentro da espera: nada
    assert "limite_encerrado" not in espera
    c.envios = 3
    executor.conferir_limite(pasta, c, espera, 9999.0)  # há envios, só sem custo ainda: espera
    assert "limite_encerrado" not in espera


def test_nunca_max_budget_usd_com_a_parada_ligada(auto):
    _parada(auto, "1")
    pasta = auto / "y"
    pasta.mkdir()
    op = executor.montar_opcoes({}, pasta, sinal={"parado": False, "recado_em": None, "limite": 1.0})
    assert "max_budget_usd" not in op and "max_turns" not in op


def test_motivo_da_parada_e_dinheiro():
    assert executor.motivo_da_parada("limite", 3, "2") == "parado pelo limite de US$ 3 no fim da tarefa 2"
    assert executor.motivo_da_parada("operador", 3, None) == "parado pelo operador no fim da tarefa"
    assert executor.motivo_da_parada(None, None, "1") == "parado pelo operador no fim da tarefa 1"
    assert configuracao.dinheiro(12) == "US$ 12" and configuracao.dinheiro(0.5) == "US$ 0,50"


# ── A fala inteira e o pedido, para a aba Terminal do observa ────────────────


def test_fala_inteira_no_campo_inteiro_e_o_texto_resumido_como_antes():
    longa = "Primeira linha da fala.\n\n" + "palavra " * 120 + "\nchave sk-ant-abc123XYZ no meio"
    ev = executor.traduzir(executor.AssistantMessage([executor.TextBlock(longa)]))[0]
    assert ev["texto"] == executor.sem_segredo(executor._curto(longa)) and len(ev["texto"]) <= 300
    assert ev["inteiro"].startswith("Primeira linha da fala.\n\npalavra ")  # as quebras de linha ficam
    assert "sk-ant-" not in ev["inteiro"] and ev["inteiro"].endswith("chave *** no meio")
    curta = executor.traduzir(executor.AssistantMessage([executor.TextBlock("Só notas mudaram.")]))[0]
    assert curta == {"tipo": "texto", "texto": "Só notas mudaram."}  # igual ao resumo: sem o campo
    enorme = executor.traduzir(executor.AssistantMessage([executor.TextBlock("x" * (executor.TETO_FALA + 500))]))[0]
    assert len(enorme["inteiro"]) == executor.TETO_FALA and enorme["inteiro"].endswith("…")


def test_executor_grava_o_pedido_e_o_status_da_ponte_segue_sem_o_inteiro(repo):
    _executar(executor.ClienteFalso)
    pasta = ponte.ultima_execucao()
    crus = [json.loads(x) for x in (pasta / "eventos.jsonl").read_text(encoding="utf-8").splitlines()]
    pedido = next(e for e in crus if e["tipo"] == "pedido")
    enviado = executor.mensagem_do_pedido("execute o lote")
    assert pedido["inteiro"] == enviado and pedido["texto"] == executor._curto(enviado)
    assert "agente" not in pedido  # do desenvolvedor
    fala = next(e for e in crus if e["tipo"] == "texto")
    assert fala["inteiro"] == f"recebi: {enviado}" and "\n" in fala["inteiro"]
    lidos = ponte.ler_eventos(pasta, ultimos=50)
    assert lidos and not [e for e in lidos if "inteiro" in e]  # o chat recebe só o resumo, como antes
    assert (pasta / "saida.md").read_text(encoding="utf-8") == f"recebi: {enviado}"
