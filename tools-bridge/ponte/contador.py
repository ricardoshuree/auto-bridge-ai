r"""
tools-bridge/ponte/contador.py — o contador de custo correndo de uma execução da ponte. Só
biblioteca padrão.

O executor abre um receptor HTTP em 127.0.0.1, numa porta livre, com um segredo aleatório no caminho
(http://127.0.0.1:<porta>/<segredo>/v1/logs), e passa o endereço ao Claude Code pelas variáveis de
ambiente de ambiente_do_claude_code (só no ambiente do Claude Code, nunca no do executor). O Claude Code
manda, a cada segundo, os registros OpenTelemetry em JSON (resourceLogs → scopeLogs → logRecords). Só os
de event.name "api_request" contam: o cost_usd de cada chamada ao modelo, subagentes incluídos (o
registro do subagente traz agent_id). Os outros registros (user_prompt, assistant_response, tool_result…)
são descartados na hora, sem guardar nada deles; do api_request só se leem event.name, cost_usd,
request_id e agent_id. Nenhuma variável OTEL_LOG_* que peça conteúdo é ligada.

Regras da soma:
  - cada evento conta uma vez: request_id repetido não soma de novo (conta em "repetidos"); sem
    request_id, soma e conta à parte ("sem_request_id");
  - cost_usd ausente, negativo, infinito ou que não é número (doubleValue ou intValue do OTLP) não entra
    e vira aviso (sem o valor recebido);
  - o receptor aceita só POST no caminho com o segredo, com Content-Length até CORPO_MAXIMO (gzip
    aceito, com o mesmo limite depois de aberto); caminho errado → 404, corpo grande → 413, JSON
    inválido → 400, outro método → 405; cada recusa vira aviso.

custo.json, na pasta da execução (fora do git; arquivo próprio porque o estado.json é gravado por mais
de um processo): custo_usd (null sem evento, com o motivo), chamadas, chamadas_subagente,
sem_request_id, repetidos, ultima_em, motivo, avisos, aberto_em e, no fim, fechado_em e comparacao
(o contador contra o custo final do Agent SDK; numa continuação, o custo próprio). Gravação de uma vez
(temporário e troca), no máximo uma por segundo.

Falha do contador nunca para nem muda o lote: o executor registra um aviso com o motivo e segue.
"""

from __future__ import annotations

import json
import math
import os
import secrets
import threading
import time
import zlib
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ARQUIVO = "custo.json"
EVENTO = "api_request"
HOST = "127.0.0.1"
CORPO_MAXIMO = 4 * 1024 * 1024  # bytes por envio (um envio por segundo; o maior visto na sondagem: 20 KB)
INTERVALO_GRAVACAO_S = 1.0  # no máximo uma gravação do custo.json por segundo
ESPERA_FINAL_S = 5.0  # no fim, quanto se espera pelo último envio
SILENCIO_FINAL_S = 2.0  # ... e o silêncio que encerra a espera antes disso (o envio é a cada 1 s)
MAX_AVISOS = 20
FONTE = "evento api_request do Claude Code (OpenTelemetry, logs em JSON), recebido em 127.0.0.1"
SEM_EVENTO = "nenhum evento api_request recebido ainda"
VARIAVEIS_DE_CONTEUDO = "OTEL_LOG_"  # OTEL_LOG_USER_PROMPTS, OTEL_LOG_TOOL_DETAILS…: nunca ligadas


def agora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _numero(valor) -> float | None:
    return float(valor) if isinstance(valor, int | float) and not isinstance(valor, bool) else None


# ── Leitura dos registros OTLP ───────────────────────────────────────────────


def _valor_otlp(valor) -> object:
    """O valor de um AnyValue do OTLP em JSON (stringValue, intValue, doubleValue, boolValue); outro
    formato → None. intValue vem como texto no JSON do protobuf."""
    if not isinstance(valor, dict) or len(valor) != 1:
        return None
    tipo, bruto = next(iter(valor.items()))
    if tipo == "stringValue":
        return bruto if isinstance(bruto, str) else None
    if tipo == "boolValue":
        return bruto if isinstance(bruto, bool) else None
    if tipo in ("intValue", "doubleValue"):
        if isinstance(bruto, bool):
            return None
        if isinstance(bruto, int | float):
            return float(bruto)
        if isinstance(bruto, str):
            try:
                return float(bruto) if tipo == "doubleValue" else float(int(bruto))
            except ValueError:
                return None
    return None


LIDOS = ("event.name", "cost_usd", "request_id", "agent_id")  # nada além disto é lido de um registro


def atributos(registro: dict) -> dict:
    """Os atributos de LIDOS de um logRecord (o resto nem é convertido)."""
    lidos = {}
    for a in registro.get("attributes") or []:
        if isinstance(a, dict) and a.get("key") in LIDOS:
            lidos[a["key"]] = a.get("value")
    return lidos


def registros(dados) -> list[dict]:
    """Os logRecords de um envio (resourceLogs → scopeLogs → logRecords). Estrutura que não é essa →
    ValueError."""
    if not isinstance(dados, dict) or not isinstance(dados.get("resourceLogs", []), list):
        raise ValueError("o corpo não é um envio de logs OTLP (resourceLogs)")
    lista = []
    for rl in dados.get("resourceLogs") or []:
        for sl in (rl.get("scopeLogs") or []) if isinstance(rl, dict) else []:
            for r in (sl.get("logRecords") or []) if isinstance(sl, dict) else []:
                if isinstance(r, dict):
                    lista.append(r)
    return lista


def abrir_corpo(corpo: bytes, codificacao: str | None) -> bytes:
    """O corpo, aberto se vier em gzip (até CORPO_MAXIMO depois de aberto). Outra codificação →
    ValueError."""
    cod = (codificacao or "identity").strip().lower()
    if cod in ("", "identity"):
        return corpo
    if cod != "gzip":
        raise ValueError(f"codificação {cod[:20]} não aceita")
    d = zlib.decompressobj(16 + zlib.MAX_WBITS)
    aberto = d.decompress(corpo, CORPO_MAXIMO + 1)
    if len(aberto) > CORPO_MAXIMO or d.unconsumed_tail:
        raise OverflowError("corpo aberto acima do limite")
    return aberto


# ── O contador ───────────────────────────────────────────────────────────────


class Contador:
    """Soma o cost_usd dos eventos api_request recebidos e grava o custo.json da pasta da execução."""

    def __init__(self, pasta: Path, intervalo_s: float = INTERVALO_GRAVACAO_S):
        self.pasta = Path(pasta)
        self.intervalo_s = intervalo_s
        self.segredo = secrets.token_urlsafe(24)
        self.caminho = f"/{self.segredo}/v1/logs"
        self._trava = threading.Lock()
        self._ids: set[str] = set()
        self.custo = 0.0
        self.chamadas = 0
        self.chamadas_subagente = 0
        self.sem_request_id = 0
        self.repetidos = 0
        self.envios = 0
        self.ultima_em: str | None = None
        self.avisos: list[dict] = []
        self.avisos_omitidos = 0
        self.aberto_em: str | None = None
        self.fechado_em: str | None = None
        self.comparacao: dict | None = None
        self._ultimo_envio: float | None = None  # time.monotonic() do último POST aceito
        self._sujo = False
        self._gravado_em = 0.0
        self._parar = threading.Event()
        self.servidor: ThreadingHTTPServer | None = None
        self._fios: list[threading.Thread] = []

    # ── receptor ──

    @property
    def porta(self) -> int | None:
        return self.servidor.server_address[1] if self.servidor else None

    @property
    def endereco(self) -> str:
        return f"http://{HOST}:{self.porta}{self.caminho}"

    def abrir(self) -> None:
        """Abre o receptor em 127.0.0.1, porta livre, e grava o custo.json inicial. Falha → exceção
        (o executor vira aviso e segue sem contador)."""
        self.servidor = criar_servidor(self)
        self.aberto_em = agora()
        for alvo in (self.servidor.serve_forever, self._gravador):
            fio = threading.Thread(target=alvo, daemon=True)
            fio.start()
            self._fios.append(fio)
        self.gravar()

    def ambiente(self) -> dict:
        """As variáveis do Claude Code para mandar os eventos a este receptor (só logs; métricas e
        traces desligados; 127.0.0.1 fora de proxy)."""
        return ambiente_do_claude_code(self.endereco)

    def aviso(self, texto: str) -> None:
        with self._trava:
            self._aviso(texto)

    def _aviso(self, texto: str) -> None:
        if len(self.avisos) >= MAX_AVISOS:
            self.avisos_omitidos += 1
        else:
            self.avisos.append({"hora": agora(), "texto": texto})
        self._sujo = True

    def receber(self, corpo: bytes) -> int:
        """Soma os api_request de um envio (JSON já aberto). Devolve quantos entraram. JSON inválido →
        ValueError (o receptor responde 400 e registra o aviso)."""
        try:
            dados = json.loads(corpo.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValueError(f"JSON inválido ({type(e).__name__})") from e
        lista = registros(dados)
        entraram = 0
        with self._trava:
            self.envios += 1
            self._ultimo_envio = time.monotonic()
            for r in lista:
                att = atributos(r)
                if _valor_otlp(att.get("event.name")) != EVENTO:
                    continue  # outro evento: descartado sem guardar
                entraram += self._somar(att)
            self._sujo = True
        return entraram

    def _somar(self, att: dict) -> int:
        custo = _valor_otlp(att.get("cost_usd")) if "cost_usd" in att else None
        if "cost_usd" not in att:
            self._aviso("evento api_request sem cost_usd: não entrou na soma")
            return 0
        if not isinstance(custo, float) or not math.isfinite(custo):
            self._aviso("evento api_request com cost_usd que não é número: não entrou na soma")
            return 0
        if custo < 0:
            self._aviso("evento api_request com cost_usd negativo: não entrou na soma")
            return 0
        rid = _valor_otlp(att.get("request_id"))
        if isinstance(rid, str) and rid:
            if rid in self._ids:
                self.repetidos += 1
                return 0
            self._ids.add(rid)
        else:
            self.sem_request_id += 1
        agente = _valor_otlp(att.get("agent_id"))
        if isinstance(agente, str) and agente:
            self.chamadas_subagente += 1
        self.custo += custo
        self.chamadas += 1
        self.ultima_em = agora()
        return 1

    # ── custo.json ──

    def resumo(self) -> dict:
        with self._trava:
            return self._resumo()

    def _resumo(self) -> dict:
        tem = self.chamadas > 0
        r = {
            "custo_usd": round(self.custo, 6) if tem else None,
            "chamadas": self.chamadas,
            "chamadas_subagente": self.chamadas_subagente,
            "sem_request_id": self.sem_request_id,
            "repetidos": self.repetidos,
            "envios": self.envios,
            "ultima_em": self.ultima_em,
            "motivo": None if tem else SEM_EVENTO,
            "avisos": list(self.avisos),
            "avisos_omitidos": self.avisos_omitidos,
            "aberto_em": self.aberto_em,
            "fonte": FONTE,
        }
        if self.fechado_em:
            r["fechado_em"] = self.fechado_em
            if not tem:
                r["motivo"] = "nenhum evento api_request recebido (telemetria do Claude Code desligada ou levada para outro destino?)"
        if self.comparacao is not None:
            r["comparacao"] = self.comparacao
        return r

    def gravar(self) -> None:
        with self._trava:
            dados = self._resumo()
            self._sujo = False
            self._gravado_em = time.monotonic()
        gravar_custo(self.pasta, dados)

    def _gravador(self) -> None:
        """Grava o custo.json quando há novidade, no máximo uma vez por intervalo."""
        while not self._parar.wait(0.2):
            if self._sujo and time.monotonic() - self._gravado_em >= self.intervalo_s:
                try:
                    self.gravar()
                except OSError:
                    pass  # o observa pode estar lendo; a próxima volta grava

    # ── fim ──

    def fechar(self, espera_s: float | None = None, silencio_s: float | None = None) -> dict:
        """Espera o último envio (até espera_s, ou silencio_s sem envio), fecha o receptor e devolve o
        resumo. Não grava: o executor grava depois de comparar com o custo final. Sem nenhum envio na
        execução inteira (o Claude Code manda o primeiro em cerca de 1 s), não espera: a telemetria não
        está vindo para cá."""
        espera_s = ESPERA_FINAL_S if espera_s is None else espera_s
        silencio_s = SILENCIO_FINAL_S if silencio_s is None else silencio_s
        inicio = time.monotonic()
        while time.monotonic() - inicio < espera_s:
            with self._trava:
                ultimo = self._ultimo_envio
            if ultimo is None:
                break
            desde = time.monotonic() - max(ultimo, inicio)
            if desde >= silencio_s:
                break
            time.sleep(0.1)
        self._parar.set()
        if self.servidor is not None:
            self.servidor.shutdown()
            self.servidor.server_close()
        with self._trava:
            self.fechado_em = agora()
        return self.resumo()

    def concluir(self, comparacao: dict) -> dict:
        """Guarda a comparação com o custo final e grava o custo.json final."""
        with self._trava:
            self.comparacao = comparacao
        self.gravar()
        return self.resumo()


def ambiente_do_claude_code(endereco: str, base: dict | None = None) -> dict:
    """As variáveis de ambiente do Claude Code para o contador."""
    base = os.environ if base is None else base
    locais = "127.0.0.1,localhost"
    sem_proxy = {}
    for nome in ("NO_PROXY", "no_proxy"):
        atual = (base.get(nome) or "").strip().strip(",")
        sem_proxy[nome] = f"{atual},{locais}" if atual else locais
    return {
        "CLAUDE_CODE_ENABLE_TELEMETRY": "1",
        "OTEL_LOGS_EXPORTER": "otlp",
        "OTEL_EXPORTER_OTLP_LOGS_PROTOCOL": "http/json",
        "OTEL_EXPORTER_OTLP_LOGS_ENDPOINT": endereco,
        "OTEL_LOGS_EXPORT_INTERVAL": "1000",
        "OTEL_METRICS_EXPORTER": "none",
        "OTEL_TRACES_EXPORTER": "none",
        **sem_proxy,
    }


def gravar_custo(pasta: Path, dados: dict) -> None:
    """custo.json de uma vez (temporário e troca); no Windows, a troca tenta de novo se o arquivo
    estiver aberto por um leitor."""
    alvo = Path(pasta) / ARQUIVO
    tmp = alvo.with_name(f"{ARQUIVO}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    for tentativa in range(5):
        try:
            os.replace(tmp, alvo)
            return
        except PermissionError:
            if tentativa == 4:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.05)


def gravar_sem_contador(pasta: Path, motivo: str) -> None:
    """custo.json quando o contador não abriu: custo null, com o motivo."""
    gravar_custo(pasta, {"custo_usd": None, "chamadas": 0, "chamadas_subagente": 0, "ultima_em": None,
                         "motivo": motivo, "avisos": [], "fonte": FONTE})  # fmt: skip


def ler_custo(pasta: Path) -> dict | None:
    """O custo.json da pasta; ausente ou ilegível → None."""
    try:
        dados = json.loads((Path(pasta) / ARQUIVO).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return dados if isinstance(dados, dict) else None


VAZIA_SEM_PROPRIO = "execução vazia: o Agent SDK devolveu custo 0; vale o número do contador"


def comparar(contador_usd, custo_sdk, custo_origem=None, continuacao: bool = False) -> dict:
    """O contador contra o custo final do Agent SDK. Numa continuação, o SDK traz o acumulado da
    sessão: o custo próprio é o dele menos o da execução de origem. A diferença (contador − SDK
    próprio) nunca é escondida nem corrigida; sem um dos números, null com o motivo."""
    sdk = _numero(custo_sdk)
    origem = _numero(custo_origem)
    proprio = sdk
    motivo = None
    if sdk is None:
        motivo = "o Agent SDK não trouxe o custo final"
    elif continuacao:
        if origem is None:
            proprio, motivo = None, "continuação sem o custo da execução de origem"
        elif sdk == 0:  # execução vazia: o SDK devolve 0 e a soma da sessão recomeça dali; nunca negativo
            proprio, motivo = None, VAZIA_SEM_PROPRIO
        else:
            proprio = round(sdk - origem, 6) + 0.0
    cont = _numero(contador_usd)
    if motivo is None and cont is None:
        motivo = "o contador não recebeu nenhum evento"
    r = {
        "contador_usd": None if cont is None else round(cont, 6),
        "custo_sdk_usd": sdk,
        "custo_origem_usd": origem if continuacao else None,
        "custo_sdk_proprio_usd": proprio,
        "diferenca_usd": None if motivo else round(cont - proprio, 6) + 0.0,  # + 0.0: nunca -0.0 (sai 0.0)
        "continuacao": continuacao,
        "motivo": motivo,
    }
    return r


# ── HTTP ─────────────────────────────────────────────────────────────────────


def criar_servidor(contador: Contador, porta: int = 0) -> ThreadingHTTPServer:
    """O servidor do receptor em 127.0.0.1 (porta livre com porta=0)."""

    class Receptor(BaseHTTPRequestHandler):
        server_version = "contador"
        sys_version = ""

        def log_message(self, *args) -> None:  # nada de log (o caminho tem o segredo)
            return

        def _responder(self, status: int, corpo: bytes = b"{}") -> None:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def _recusar(self, status: int, texto: str, lido: bool = False) -> None:
            contador.aviso(f"envio recusado ({status}): {texto}")
            self.close_connection = True
            if not lido:
                self._descartar_corpo()
            self._responder(status, json.dumps({"erro": texto}).encode("utf-8"))

        def _descartar_corpo(self, limite: int = 65536) -> None:
            """Lê e joga fora o corpo recusado de até `limite` bytes: fechar sem ler faz o Windows anular
            a conexão (o mesmo cuidado do observa). Nada do que é lido aqui é olhado."""
            tamanho = (self.headers.get("Content-Length") or "").strip()
            if not (tamanho.isascii() and tamanho.isdigit()) or int(tamanho) > limite:  # só de 0 a 9
                return
            try:
                self.connection.settimeout(5)
                self.rfile.read(int(tamanho))
            except OSError:
                pass

        def do_POST(self) -> None:  # noqa: N802 (nome do http.server)
            if self.path.split("?", 1)[0] != contador.caminho:
                self._recusar(404, "caminho sem o segredo")
                return
            tamanho = (self.headers.get("Content-Length") or "").strip()
            if not (tamanho.isascii() and tamanho.isdigit()):  # só de 0 a 9 (o ² também é isdigit)
                self._recusar(411, "corpo sem Content-Length")
                return
            if int(tamanho) > CORPO_MAXIMO:
                self._recusar(413, f"corpo de {tamanho} bytes, acima de {CORPO_MAXIMO}")
                return
            corpo = self.rfile.read(int(tamanho))
            try:
                contador.receber(abrir_corpo(corpo, self.headers.get("Content-Encoding")))
            except OverflowError:
                self._recusar(413, "corpo aberto acima do limite", lido=True)
                return
            except (ValueError, zlib.error) as e:
                self._recusar(400, str(e)[:120], lido=True)
                return
            self._responder(200)

        def _outro_metodo(self) -> None:
            self._recusar(405, f"método {self.command} não aceito")

        do_GET = do_PUT = do_DELETE = do_PATCH = do_HEAD = do_OPTIONS = _outro_metodo  # noqa: N815

    srv = ThreadingHTTPServer((HOST, porta), Receptor)
    srv.daemon_threads = True
    return srv
