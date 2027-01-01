"""Contador de custo correndo: o receptor em 127.0.0.1 com o segredo no
caminho, a soma dos eventos api_request, as recusas, o custo.json e o executor com o cliente falso
mandando os eventos pelo endereço que recebeu no ambiente. Tudo num auto-bridge temporário (fixture
`repo`); nenhum teste chama o modelo."""

from __future__ import annotations

import asyncio
import gzip
import json
import os
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from conftest import escrever_bridge_yaml

import configuracao
import contador
import executor
import ponte

SEGREDO_DO_PROMPT = "TEXTO-DO-PROMPT-QUE-NUNCA-PODE-SER-GUARDADO"

ANDAMENTO_MD = """\
# Andamento

## Itens do lote atual (1)

- [ ] 1/1 · Item único
"""


def _segundo_novo() -> None:
    """Espera o relógio entrar no segundo seguinte: o que nasce depois (o id, as horas em segundos) fica noutro segundo,
    a garantia que a espera fixa de 1,1 s dava, sem esperar o segundo inteiro."""
    s = int(time.time())
    while int(time.time()) == s:
        time.sleep(0.01)


@pytest.fixture()
def repo(tmp_path, monkeypatch):
    raiz = tmp_path / "ab"
    arq = escrever_bridge_yaml(raiz)
    (raiz / "bridge-notes" / "ponte.md").write_text("# Ponte\n", encoding="utf-8")
    (raiz / "bridge-notes" / "andamento.md").write_text(ANDAMENTO_MD, encoding="utf-8")
    monkeypatch.setenv(configuracao.VARIAVEL, str(arq))
    monkeypatch.setattr(ponte, "_config", configuracao.carregar(arq))
    monkeypatch.setattr(contador, "SILENCIO_FINAL_S", 0.3)
    monkeypatch.setattr(contador, "ESPERA_FINAL_S", 2.0)
    return raiz


# ── Envios no formato OTLP (o mesmo de uma sondagem real) ───────────────────


def _att(chave: str, valor) -> dict:
    if isinstance(valor, dict):
        return {"key": chave, "value": valor}
    if isinstance(valor, bool):
        return {"key": chave, "value": {"boolValue": valor}}
    if isinstance(valor, float):
        return {"key": chave, "value": {"doubleValue": valor}}
    if isinstance(valor, int):
        return {"key": chave, "value": {"intValue": str(valor)}}
    return {"key": chave, "value": {"stringValue": str(valor)}}


def api_request(custo=0.01, request_id="req-1", agente=None, **extra) -> dict:
    atributos = [_att("user.email", "pessoa@exemplo"), _att("event.name", "api_request"),
                 _att("model", "modelo-falso"), _att("input_tokens", 10)]  # fmt: skip
    if custo is not None:
        atributos.append(_att("cost_usd", custo))
    if request_id is not None:
        atributos.append(_att("request_id", request_id))
    if agente is not None:
        atributos.append(_att("agent_id", agente))
    atributos += [_att(k, v) for k, v in extra.items()]
    return {"timeUnixNano": "1", "body": {"stringValue": "claude_code.api_request"}, "attributes": atributos}


def prompt_do_usuario() -> dict:
    return {"body": {"stringValue": "claude_code.user_prompt"},
            "attributes": [_att("event.name", "user_prompt"), _att("prompt", SEGREDO_DO_PROMPT),
                           _att("cost_usd", 99.0), _att("request_id", "req-prompt")]}  # fmt: skip


def envio(*registros: dict) -> bytes:
    return json.dumps({"resourceLogs": [{"resource": {"attributes": []},
                                         "scopeLogs": [{"scope": {"name": "x"}, "logRecords": list(registros)}]}]}).encode()  # fmt: skip


_SEM_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def postar(url: str, corpo: bytes, metodo: str = "POST", cabecalhos: dict | None = None) -> int:
    pedido = urllib.request.Request(url, data=corpo if metodo == "POST" else None, method=metodo,
                                    headers={"Content-Type": "application/json", **(cabecalhos or {})})  # fmt: skip
    try:
        with _SEM_PROXY.open(pedido, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


@pytest.fixture()
def receptor(tmp_path):
    c = contador.Contador(tmp_path, intervalo_s=0.05)
    c.abrir()
    yield c
    if c.fechado_em is None:
        c.fechar(espera_s=0, silencio_s=0)


def _custo_json(pasta: Path) -> dict:
    return json.loads((pasta / contador.ARQUIVO).read_text(encoding="utf-8"))


# ── Receptor e soma ──────────────────────────────────────────────────────────


def test_soma_os_api_request_e_conta_os_de_subagente(receptor, tmp_path):
    assert postar(receptor.endereco, envio(api_request(0.25, "a"), api_request(0.5, "b", agente="sub-1"))) == 200
    assert postar(receptor.endereco, envio(api_request(0.125, "c"))) == 200
    r = receptor.fechar(espera_s=0)
    assert r["custo_usd"] == 0.875 and r["chamadas"] == 3 and r["chamadas_subagente"] == 1
    assert r["motivo"] is None and r["ultima_em"] and r["envios"] == 2


def test_request_id_repetido_nao_soma_de_novo(receptor):
    postar(receptor.endereco, envio(api_request(0.25, "a"), api_request(0.25, "a")))
    postar(receptor.endereco, envio(api_request(0.25, "a")))
    r = receptor.fechar(espera_s=0)
    assert r["custo_usd"] == 0.25 and r["chamadas"] == 1 and r["repetidos"] == 2


def test_sem_request_id_soma_e_conta_a_parte(receptor):
    postar(receptor.endereco, envio(api_request(0.25, None), api_request(0.25, None)))
    r = receptor.fechar(espera_s=0)
    assert r["custo_usd"] == 0.5 and r["chamadas"] == 2 and r["sem_request_id"] == 2


def test_evento_de_outro_tipo_e_ignorado_sem_guardar(receptor, tmp_path):
    postar(receptor.endereco, envio(prompt_do_usuario(), api_request(0.1, "a")))
    r = receptor.concluir(contador.comparar(receptor.fechar(espera_s=0)["custo_usd"], 0.1))
    assert r["custo_usd"] == 0.1 and r["chamadas"] == 1
    texto = (tmp_path / contador.ARQUIVO).read_text(encoding="utf-8")
    assert SEGREDO_DO_PROMPT not in texto and "pessoa@exemplo" not in texto and "req-prompt" not in texto


@pytest.mark.parametrize(
    "custo, trecho",
    [
        (None, "sem cost_usd"),
        (-0.5, "negativo"),
        ({"stringValue": "0.10"}, "não é número"),
        ({"doubleValue": "NaN"}, "não é número"),
        ({"doubleValue": "Infinity"}, "não é número"),
        ({"boolValue": True}, "não é número"),
    ],
)
def test_valor_ausente_negativo_ou_nao_numerico_nao_entra_e_vira_aviso(receptor, custo, trecho):
    postar(receptor.endereco, envio(api_request(custo, "x"), api_request(0.2, "y")))
    r = receptor.fechar(espera_s=0)
    assert r["custo_usd"] == 0.2 and r["chamadas"] == 1
    assert any(trecho in a["texto"] for a in r["avisos"])


def test_int_value_conta_como_numero(receptor):
    postar(receptor.endereco, envio(api_request({"intValue": "2"}, "x")))
    assert receptor.fechar(espera_s=0)["custo_usd"] == 2.0


def test_corpo_invalido_vira_400_e_aviso(receptor):
    assert postar(receptor.endereco, b"{isto nao e json") == 400
    assert postar(receptor.endereco, json.dumps([1, 2]).encode()) == 400
    r = receptor.fechar(espera_s=0)
    assert r["custo_usd"] is None and r["chamadas"] == 0
    assert sum("(400)" in a["texto"] for a in r["avisos"]) == 2


def test_corpo_grande_demais_vira_413_sem_somar(receptor, monkeypatch):
    monkeypatch.setattr(contador, "CORPO_MAXIMO", 200)
    assert postar(receptor.endereco, envio(*[api_request(0.1, f"r{i}") for i in range(10)])) == 413
    r = receptor.fechar(espera_s=0)
    assert r["chamadas"] == 0 and any("(413)" in a["texto"] for a in r["avisos"])


def test_gzip_aceito_e_bomba_recusada(receptor, monkeypatch):
    assert postar(receptor.endereco, gzip.compress(envio(api_request(0.3, "g"))), cabecalhos={"Content-Encoding": "gzip"}) == 200
    monkeypatch.setattr(contador, "CORPO_MAXIMO", 5000)
    bomba = gzip.compress(b" " * 100_000)  # pequeno fechado, grande aberto
    assert len(bomba) < 5000
    assert postar(receptor.endereco, bomba, cabecalhos={"Content-Encoding": "gzip"}) == 413
    assert receptor.fechar(espera_s=0)["custo_usd"] == 0.3


def test_caminho_sem_o_segredo_e_outro_metodo_recusados(receptor):
    base = f"http://127.0.0.1:{receptor.porta}"
    assert postar(f"{base}/v1/logs", envio(api_request(1.0, "a"))) == 404
    assert postar(f"{base}/outro-segredo/v1/logs", envio(api_request(1.0, "b"))) == 404
    assert postar(receptor.endereco, b"", metodo="GET") == 405
    r = receptor.fechar(espera_s=0)
    assert r["chamadas"] == 0 and r["custo_usd"] is None
    assert {a["texto"].split(")")[0] for a in r["avisos"]} == {"envio recusado (404", "envio recusado (405"}
    assert receptor.segredo not in json.dumps(r)


def test_segredo_aleatorio_e_so_em_127(tmp_path):
    a, b = contador.Contador(tmp_path), contador.Contador(tmp_path)
    assert a.segredo != b.segredo and len(a.segredo) >= 24
    a.abrir()
    try:
        assert a.servidor.server_address[0] == "127.0.0.1" and a.endereco.startswith("http://127.0.0.1:")
    finally:
        a.fechar(espera_s=0)


def test_custo_json_no_maximo_uma_gravacao_por_intervalo(tmp_path, monkeypatch):
    gravacoes: list[float] = []
    original = contador.gravar_custo
    monkeypatch.setattr(contador, "gravar_custo", lambda p, d: (gravacoes.append(time.monotonic()), original(p, d)))
    c = contador.Contador(tmp_path, intervalo_s=0.5)
    c.abrir()
    try:
        for i in range(12):
            postar(c.endereco, envio(api_request(0.01, f"r{i}")))
            time.sleep(0.1)
        time.sleep(0.7)
    finally:
        c.fechar(espera_s=0)
    intervalos = [b - a for a, b in zip(gravacoes, gravacoes[1:])]
    assert len(gravacoes) >= 2 and all(x >= 0.45 for x in intervalos)
    assert _custo_json(tmp_path)["chamadas"] == 12


def test_fechar_espera_o_ultimo_envio(tmp_path):
    c = contador.Contador(tmp_path, intervalo_s=0.05)
    c.abrir()
    postar(c.endereco, envio(api_request(0.1, "a")))

    async def atrasado():
        await asyncio.sleep(0.4)
        await asyncio.to_thread(postar, c.endereco, envio(api_request(0.2, "b")))

    async def tudo():
        tarefa = asyncio.create_task(atrasado())
        r = await asyncio.to_thread(c.fechar, 3.0, 0.8)
        await tarefa
        return r

    assert asyncio.run(tudo())["custo_usd"] == 0.3


def test_ambiente_do_claude_code():
    amb = contador.ambiente_do_claude_code("http://127.0.0.1:1/s/v1/logs", base={"NO_PROXY": "interno.local"})
    assert amb["CLAUDE_CODE_ENABLE_TELEMETRY"] == "1" and amb["OTEL_LOGS_EXPORTER"] == "otlp"
    assert amb["OTEL_EXPORTER_OTLP_LOGS_PROTOCOL"] == "http/json"
    assert amb["OTEL_EXPORTER_OTLP_LOGS_ENDPOINT"] == "http://127.0.0.1:1/s/v1/logs"
    assert amb["OTEL_LOGS_EXPORT_INTERVAL"] == "1000"
    assert amb["OTEL_METRICS_EXPORTER"] == amb["OTEL_TRACES_EXPORTER"] == "none"
    assert amb["NO_PROXY"] == "interno.local,127.0.0.1,localhost" and "127.0.0.1" in amb["no_proxy"]
    assert not [k for k in amb if k.startswith("OTEL_LOG_")]


@pytest.mark.parametrize(
    "contador_usd, sdk, origem, continuacao, esperado",
    [
        (1.5, 1.5, None, False, {"diferenca_usd": 0.0, "custo_sdk_proprio_usd": 1.5, "motivo": None}),
        (1.4, 1.5, None, False, {"diferenca_usd": -0.1}),
        (0.5, 1.5, 1.0, True, {"custo_sdk_proprio_usd": 0.5, "diferenca_usd": 0.0}),
        (0.5, 1.5, None, True, {"diferenca_usd": None, "motivo": "continuação sem o custo da execução de origem"}),
        (0.5, None, None, False, {"diferenca_usd": None, "motivo": "o Agent SDK não trouxe o custo final"}),
        (None, 1.5, None, False, {"diferenca_usd": None, "motivo": "o contador não recebeu nenhum evento"}),
        # execução vazia numa continuação: o SDK devolve 0; nunca o próprio negativo (0 − 0,337)
        (0.019999, 0.0, 0.3374772, True, {"custo_sdk_proprio_usd": None, "diferenca_usd": None,
                                          "motivo": contador.VAZIA_SEM_PROPRIO, "contador_usd": 0.019999}),
        # a continuação seguinte desconta o 0 do SDK da vazia
        (0.173998, 0.1739982, 0.0, True, {"custo_sdk_proprio_usd": 0.173998, "diferenca_usd": 0.0}),
    ],
)
def test_comparar_com_o_custo_final(contador_usd, sdk, origem, continuacao, esperado):
    r = contador.comparar(contador_usd, sdk, origem, continuacao)
    assert r == {**r, **esperado}


# ── Executor com o cliente falso ─────────────────────────────────────────────


def _cliente(custos_por_envio: list[list[dict]], custo_final: float | None, vistos: dict | None = None):
    """Um cliente falso que manda os envios ao endereço do ambiente recebido e termina com custo_final."""

    class Manda(executor.ClienteFalso):
        async def connect(self):
            if vistos is not None:
                vistos["env"] = dict(self.opcoes["env"])
                vistos["os_environ"] = dict(os.environ)

        async def receive_response(self):
            url = self.opcoes["env"].get("OTEL_EXPORTER_OTLP_LOGS_ENDPOINT")
            async for m in super().receive_response():
                if type(m).__name__ == "ResultMessage":
                    for registros in custos_por_envio:
                        if url:
                            await asyncio.to_thread(postar, url, envio(*registros))
                    m.total_cost_usd = custo_final
                yield m

    return Manda


def _executar(fabrica, mensagem="execute o lote", origem=None) -> tuple[dict, Path]:
    r = ponte.entregar(mensagem, lancador=lambda p: os.getpid(), origem=origem)
    pasta = ponte.config().execucoes / r["id"]
    return asyncio.run(executor.executar(pasta, fabrica)), pasta


def test_executor_grava_custo_json_com_a_comparacao_e_o_placar(repo):
    fab = _cliente([[api_request(0.4, "a"), prompt_do_usuario()], [api_request(0.35, "b", agente="s1")]], 0.75)
    est, pasta = _executar(fab)
    assert est["estado"] == ponte.ESPERANDO  # o lote segue igual (sem bilhete novo)
    c = _custo_json(pasta)
    assert c["custo_usd"] == 0.75 and c["chamadas"] == 2 and c["chamadas_subagente"] == 1
    assert c["comparacao"] == {**c["comparacao"], "contador_usd": 0.75, "custo_sdk_usd": 0.75, "diferenca_usd": 0.0}
    assert c["fechado_em"] and SEGREDO_DO_PROMPT not in json.dumps(c)
    placar = json.loads((repo / "bridge-notes" / "placares" / f"{pasta.name}.json").read_text(encoding="utf-8"))
    assert placar["contador"] == {**placar["contador"], "custo_usd": 0.75, "custo_sdk_usd": 0.75, "diferenca_usd": 0.0}
    assert placar["fonte"]["contador"].startswith("custo.json")
    tipos = [e["tipo"] for e in ponte.ler_eventos(pasta, ultimos=50)]
    assert tipos.count("contador") == 2 and "aviso" not in tipos


def test_executor_diferenca_fica_como_veio(repo):
    est, pasta = _executar(_cliente([[api_request(0.7, "a")]], 0.75))
    assert _custo_json(pasta)["comparacao"]["diferenca_usd"] == -0.05


def test_ambiente_so_do_claude_code_e_sem_otel_log(repo, monkeypatch):
    monkeypatch.setenv("OTEL_LOG_USER_PROMPTS", "1")
    monkeypatch.setenv("OTEL_LOG_TOOL_DETAILS", "1")
    vistos: dict = {}
    est, pasta = _executar(_cliente([], 0.0, vistos))
    assert vistos["env"]["OTEL_EXPORTER_OTLP_LOGS_ENDPOINT"].startswith("http://127.0.0.1:")
    assert "OTEL_EXPORTER_OTLP_LOGS_ENDPOINT" not in os.environ  # o executor não mudou de ambiente
    assert "OTEL_LOG_USER_PROMPTS" not in vistos["os_environ"] and "OTEL_LOG_TOOL_DETAILS" not in vistos["os_environ"]
    assert os.environ["OTEL_LOG_USER_PROMPTS"] == "1"  # voltou depois do connect
    eventos = (pasta / "eventos.jsonl").read_text(encoding="utf-8")
    segredo = vistos["env"]["OTEL_EXPORTER_OTLP_LOGS_ENDPOINT"].split("/")[3]
    assert segredo not in eventos


def test_porta_que_nao_abre_vira_aviso_e_o_lote_segue(repo, monkeypatch):
    def quebra(*a, **k):
        raise OSError("porta recusada no teste")

    monkeypatch.setattr(contador, "criar_servidor", quebra)
    vistos: dict = {}
    est, pasta = _executar(_cliente([], 0.5, vistos))
    assert est["estado"] == ponte.ESPERANDO and est["custo_usd"] == 0.5
    assert "OTEL_EXPORTER_OTLP_LOGS_ENDPOINT" not in vistos["env"]
    c = _custo_json(pasta)
    assert c["custo_usd"] is None and "porta recusada no teste" in c["motivo"]
    avisos = [e for e in ponte.ler_eventos(pasta, ultimos=50) if e["tipo"] == "aviso"]
    assert any("sem contador" in a["texto"] for a in avisos)
    placar = json.loads((repo / "bridge-notes" / "placares" / f"{pasta.name}.json").read_text(encoding="utf-8"))
    assert placar["contador"]["custo_usd"] is None and "porta recusada" in placar["contador"]["motivo"]


def test_nenhum_evento_vira_aviso_com_o_motivo(repo):
    est, pasta = _executar(_cliente([], 0.5))
    assert est["estado"] == ponte.ESPERANDO
    c = _custo_json(pasta)
    assert c["custo_usd"] is None and "nenhum evento" in c["motivo"]
    assert c["comparacao"]["diferenca_usd"] is None
    assert any("sem número" in e["texto"] for e in ponte.ler_eventos(pasta, ultimos=50) if e["tipo"] == "aviso")


def test_falha_ao_fechar_o_contador_nao_muda_o_lote(repo, monkeypatch):
    def quebra(self, *a, **k):
        raise RuntimeError("falha de propósito")

    monkeypatch.setattr(contador.Contador, "fechar", quebra)
    est, pasta = _executar(_cliente([[api_request(0.2, "a")]], 0.2))
    assert est["estado"] == ponte.ESPERANDO
    assert any("não fechou" in e["texto"] for e in ponte.ler_eventos(pasta, ultimos=50) if e["tipo"] == "aviso")


def test_continuacao_compara_com_o_custo_proprio(repo):
    est1, pasta1 = _executar(_cliente([[api_request(1.0, "a")]], 1.0))
    ponte.atualizar_estado(pasta1, sessao="sessao-falsa")
    _segundo_novo()  # id novo
    r = ponte.responder("continue", lancador=lambda p: os.getpid())
    pasta2 = ponte.config().execucoes / r["id"]
    asyncio.run(executor.executar(pasta2, _cliente([[api_request(0.5, "b")]], 1.5)))
    comp = _custo_json(pasta2)["comparacao"]
    assert comp == {**comp, "continuacao": True, "custo_origem_usd": 1.0, "custo_sdk_proprio_usd": 0.5,
                    "contador_usd": 0.5, "diferenca_usd": 0.0}  # fmt: skip


def test_placar_de_execucao_antiga_sem_custo_json(repo):
    modulo_placar = executor._modulo_placar()
    r = ponte.entregar("lote", lancador=lambda p: os.getpid())
    pasta = ponte.config().execucoes / r["id"]
    bloco, fonte = modulo_placar.bloco_do_contador(pasta)
    assert bloco is None and "antes do contador" in fonte


# ── Custo acumulado em cada commit ───────────────────────────────────────────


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


def _cliente_com_commits(passos: list[tuple[float | None, str, str]]):
    """Para cada passo: manda um api_request com o custo (None: nada), depois um git commit cujo retorno
    tem a linha "[main <hash>] <mensagem>"."""

    class ComCommits(executor.ClienteFalso):
        async def receive_response(self):
            url = self.opcoes["env"].get("OTEL_EXPORTER_OTLP_LOGS_ENDPOINT")
            yield executor.SystemMessage({"session_id": "s", "tools": [], "mcp_servers": []})
            for i, (custo, hash_, msg) in enumerate(passos):
                if custo is not None and url:
                    await asyncio.to_thread(postar, url, envio(api_request(custo, f"r{i}")))
                yield executor.AssistantMessage([ToolUseBlock(f"c{i}", "Bash", {"command": f'git commit -m "{msg}"'})])
                yield UserMessage([ToolResultBlock(f"c{i}", f"[main {hash_}] {msg}\n 1 file changed")])
            m = executor.ResultMessage("ok", "s")
            m.total_cost_usd = sum(c for c, _, _ in passos if c)
            yield m

    return ComCommits


def test_commit_leva_o_custo_acumulado_do_contador_naquele_momento(repo):
    passos = [(None, "a000001", "L · item 1/3: sem custo ainda"), (0.4, "a000002", "L · item 2/3: x"),
              (0.25, "a000003", "L · item 3/3: y")]  # fmt: skip
    est, pasta = _executar(_cliente_com_commits(passos))
    commits = [e for e in ponte.ler_eventos(pasta, ultimos=50) if e["tipo"] == "commit"]
    assert [c["hash"] for c in commits] == ["a000001", "a000002", "a000003"]
    assert commits[0]["custo_usd"] is None and "nenhum evento api_request" in commits[0]["custo_motivo"]
    assert commits[1]["custo_usd"] == 0.4 and "custo_motivo" not in commits[1]
    assert commits[2]["custo_usd"] == 0.65


def test_commit_sem_contador_leva_null_com_o_motivo(repo, monkeypatch):
    monkeypatch.setattr(contador, "criar_servidor", lambda *a, **k: (_ for _ in ()).throw(OSError("porta recusada")))
    est, pasta = _executar(_cliente_com_commits([(0.3, "b000001", "L · item 1/1: x")]))
    (c,) = [e for e in ponte.ler_eventos(pasta, ultimos=50) if e["tipo"] == "commit"]
    assert c["custo_usd"] is None and c["custo_motivo"] == executor.SEM_CONTADOR_NO_COMMIT


def test_custo_no_commit_falha_do_contador_nunca_levanta():
    class Quebra:
        def resumo(self):
            raise RuntimeError("travado")

    class SemNumero:
        def resumo(self):
            return {"custo_usd": None, "motivo": None}

    assert executor.custo_no_commit(Quebra()) == (None, "contador sem resposta: RuntimeError: travado")
    assert executor.custo_no_commit(SemNumero()) == (None, "contador sem número")
    assert executor.custo_no_commit(None) == (None, executor.SEM_CONTADOR_NO_COMMIT)


@pytest.mark.parametrize(("cont", "sdk", "origem", "cont_"), [(0.0769999, 0.077, None, False), (-0.0, 0.0, None, False),
                                                              (0.5, 1.5, 1.0000000001, True)])  # fmt: skip
def test_comparar_nunca_devolve_menos_zero(cont, sdk, origem, cont_):
    """Diferença que arredonda a zero sai 0.0, nunca -0.0 (o placar e a tela mostravam "-0.0")."""
    import math

    r = contador.comparar(cont, sdk, origem, cont_)
    assert r["diferenca_usd"] == 0 and math.copysign(1, r["diferenca_usd"]) == 1
    assert json.dumps(r["diferenca_usd"]) == "0.0" and math.copysign(1, r["custo_sdk_proprio_usd"]) == 1


# ── O tamanho do corpo só com algarismos de 0 a 9 ────────────────────────────


@pytest.mark.parametrize("tamanho", ["²", "1²", "³"])
def test_tamanho_com_algarismo_de_fora_vira_411_sem_somar(receptor, tamanho):
    """Content-Length com ² passa no isdigit e o int() recusa: antes, erro interno e a conexão caía sem
    resposta; agora, a recusa do corpo sem Content-Length, com o aviso."""
    with socket.create_connection(("127.0.0.1", receptor.porta), timeout=10) as c:
        c.sendall(
            f"POST {receptor.caminho} HTTP/1.1\r\nHost: 127.0.0.1:{receptor.porta}\r\n"
            f"Content-Type: application/json\r\nContent-Length: {tamanho}\r\n\r\n{{}}".encode("latin-1")
        )
        resposta = b"".join(iter(lambda: c.recv(4096), b"")).decode("utf-8", "replace")  # até o servidor fechar
    assert resposta.startswith("HTTP/1.") and " 411 " in resposta.split("\r\n")[0], resposta[:200]
    r = receptor.fechar(espera_s=0)
    assert r["chamadas"] == 0 and any("(411)" in a["texto"] for a in r["avisos"])
