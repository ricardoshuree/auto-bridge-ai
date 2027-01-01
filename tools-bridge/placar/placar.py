r"""
tools-bridge/placar/placar.py — o placar de uma execução da ponte.

Lê a pasta da execução (<bridge-notes>\execucoes\<id>\: estado.json, pedido.json e eventos.jsonl)
e o git da raiz do projeto, e grava <bridge-notes>\placares\<id>.json (UTF-8, CRLF, arquivo inteiro
de uma vez; a pasta é criada na hora). O placar é versionado no git (só números, sem dado de cliente).

Blocos do placar (esquema 1):
  execucao  id, etapa ("Fase N" ou "Onda N") e lote (do pedido.json, como a ponte já lê), início,
            fim e estado final;
  lote      custo_usd_equivalente, tokens, turnos, duration_ms, duration_api_ms e modelo (do
            estado.json, gravados pelo executor a partir do resultado do Agent SDK); teto_lote_usd
            do bridge.yaml e acima_do_teto (só com teto e custo; senão null); o teto segue a regra
            única dos limites (configuracao.teto_do_lote): valor inválido sai null, com o motivo
            em fonte.teto. Pela linha de
            comando (regravação de execução antiga), os dois saem null: o teto da época não é
            conhecido; o motivo fica em fonte.teto. Com limites_lote no estado.json
            (gravado pelo executor ao começar), o teto é o do início do lote,
            nos dois caminhos: mudar o bridge.yaml com o lote rodando não muda o aviso;
  itens     um por commit da execução, na ordem: hash curto, mensagem, arquivos, linhas_mais,
            linhas_menos (git, numstat), a hora do commit (git, data de commit com fuso) e o item lido da
            mensagem ("item k/M" → k; senão null). Métricas gravadas antes da hora não a têm;
            commit_nos_eventos: true se o commit aparece num evento "commit" da execução (o executor
            viu o git commit), false se não aparece (commit de outra pessoa no meio do lote, por
            exemplo: continua na lista); null, com o motivo em commit_nos_eventos_motivo, quando a
            execução não tem eventos (sem eventos.jsonl ou sem nenhum evento legível). Placar gravado
            antes do campo não o tem e segue legível;
  testes    o último resultado de cada comando de teste (pytest ou ruff) visto nos eventos; um
            retorno sem "passed", "failed" ou "error" não conta, salvo se o evento tem erro
            (timeout ou queda do comando);
  contador  o custo correndo, do custo.json da execução: custo_usd do contador,
            chamadas, chamadas_subagente, o custo final do SDK (custo_sdk_usd e, numa continuação,
            custo_sdk_proprio_usd) e diferenca_usd (contador − SDK próprio), sem correção; null com
            o motivo quando falta um dos números. Execução de antes do contador (sem custo.json): null,
            com o motivo em fonte.contador;
  custo por item: cada item ganha custo_usd, a diferença entre o custo acumulado
            gravado no evento "commit" dele (executor, do contador) e o do commit de item anterior (o
            primeiro conta desde o início da execução, 0); o lote ganha custo_fechamento_usd, o custo
            final do contador menos o do último commit de item. A soma dos itens com o fechamento é o
            custo final do contador (o custo próprio, também numa continuação). Commit sem número de item
            antes do último item: null, e o custo dele soma no item seguinte; commit depois do último item:
            null, entra no fechamento. Sem dado (executor de antes, contador sem número, commit sem evento):
            null, com o motivo em custo_motivo e custo_fechamento_motivo; nunca uma média;
  tester    o tester do lote (tester.json, tester_esperas.jsonl e estado.json da execução): ligado,
            commits_testados (com ao menos uma parte rodada), partes, partes_juntas, tempo_s (do início
            da primeira parte ao fim da última), partes_que_falharam, veredicto (o do fechamento),
            espera_desenvolvedor_s (a soma dos --esperar: quanto o desenvolvedor esperou no fim) e
            espera_fechamento_s (o executor esperando o veredicto depois do desenvolvedor). Tester
            desligado, ou execução de antes dele: null, com o motivo em fonte.tester. Placar gravado antes
            do bloco não o tem e segue legível;
  revisor   o revisor do lote (revisor\parecer.json e estado.json da execução): ligado, situacao (revisando,
            sem_correcao, com_correcao ou nao_revisou), motivo (do não revisou), as contagens do parecer
            (itens, itens_nao_cumpridos, correcoes_obrigatorias, sugestoes, nao_verificado), o custo dele à
            parte (custo_usd da sessão do revisor e custo_contador_usd do contador dele: nunca somados ao
            custo do lote), turnos, modelo, inicio, fim e o caminho do parecer. Sem parecer, as contagens
            são null (nunca 0). Revisor desligado, ou execução de antes dele: null, com o motivo em
            fonte.revisor. Placar gravado antes do bloco não o tem e segue legível;
  fila      a posição do lote na fila de bilhetes (fila.json e o campo fila do estado.json): posicao e total
            (k de n), ids (os lotes da fila até este, na ordem), anterior, o bilhete (em fila\entregues\), a
            situacao da decisão do fim do lote (seguiu, parou, terminou ou passando), o motivo, a próxima
            execução e quantos esperavam. O executor grava o placar de novo depois da decisão, com o bloco. Lote
            fora da fila: null, com o motivo em fonte.fila;
  resumos   os resumos do contexto (estado.json e eventos): limite e janela do resumo automático em vigor na
            sessão, lidos no começo (null, com o motivo em limite_motivo, quando não deu para ler), ligado, quantos
            houve e a lista (hora, motivo automático ou pedido, tokens_antes, tokens_depois, duracao_s). Execução de
            antes do registro: null, com o motivo em fonte.resumos. Métricas gravadas antes do bloco não o têm;
  velocidade a medida do começo da Sprint (estado.json): os tempos do mesmo trabalho pela ponte, direto e pelo
            explorer, a razão (ponte sobre direto), o computador, a hora, a tomada e o plano de energia; motivo quando
            não mediu. Sem a medida (execução de antes, cliente falso): null, com o motivo em fonte.velocidade;
  tamanhos  o tamanho de cada tarefa, da linha "Tamanho:" do bilhete do chat da Sprint no ponte.md ({"1":
            "grande", ...}: pequena, média ou grande), só para medir depois se a previsão melhora. Bilhete sem
            a linha (de antes da regra) ou ausente: null, com o motivo em fonte.tamanhos;
  fonte     de onde veio cada bloco e o critério dos commits.

Nada é estimado: valor sem fonte é null (nunca 0). Git indisponível: itens null, com o motivo em
fonte.itens.

Commits da execução: com commit_inicio e commit_fim no estado.json (gravados pelo executor), os
commits de commit_inicio..commit_fim; sem eles (execuções de antes), os commits com data de
commit entre o início e o fim da execução (sem fim, até agora).

Uso, na raiz do auto-bridge (regrava o placar daquela execução; sem --execucao, a última):
    uv run --project tools-bridge python tools-bridge\placar\placar.py --execucao <id>
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ponte"))

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checagens"))
import configuracao  # noqa: E402
import molde  # noqa: E402  (os bilhetes do ponte.md: a linha Tamanho: de cada tarefa)
import contador as contador_de_custo  # noqa: E402  (custo.json: o custo correndo)
import executor  # noqa: E402  (roda_testes: o mesmo critério do executor)
import yaml  # noqa: E402

VERSAO_ESQUEMA = 1
PASTA_PLACARES = "placares"
TIMEOUT_GIT_S = 30

_RX_ID = re.compile(r"^[0-9A-Za-z][0-9A-Za-z_-]*$")
_RX_ITEM = re.compile(r"\bitem (\d+)/(\d+)\b", re.IGNORECASE)
_RX_RESULTADO_TESTE = re.compile(r"passed|failed|error", re.IGNORECASE)

FONTE_TETO = "bridge.yaml (custo.teto_lote_usd)"
FONTE_TETO_DO_INICIO = "estado.json (limites_lote: custo.teto_lote_usd no início da Sprint)"
FONTE_TETO_LINHA_DE_COMANDO = (
    "null: Métricas regravadas pela linha de comando (o teto da época da execução não é conhecido)"
)


class ErroPlacar(RuntimeError):
    """Placar que não pôde ser montado ou gravado, com o motivo."""


# ── Leitura ──────────────────────────────────────────────────────────────────


def _ler_json(arq: Path) -> dict:
    """O JSON do arquivo; ausente → {}; ilegível → ErroPlacar (nunca em silêncio)."""
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ErroPlacar(f"{arq} ilegível: {e}") from e
    if not isinstance(dados, dict):
        raise ErroPlacar(f"{arq} não é um objeto JSON")
    return dados


SEM_ARQUIVO_DE_EVENTOS = "execução sem eventos.jsonl: não dá para saber se o commit é dela"
SEM_EVENTOS = "eventos.jsonl sem nenhum evento legível: não dá para saber se o commit é dela"


def motivo_sem_eventos(pasta: Path, eventos: list[dict]) -> str | None:
    """Por que não dá para dizer se um commit apareceu nos eventos (None: dá)."""
    if eventos:
        return None
    return SEM_EVENTOS if (Path(pasta) / "eventos.jsonl").is_file() else SEM_ARQUIVO_DE_EVENTOS


def _ler_eventos(pasta: Path) -> list[dict]:
    arq = pasta / "eventos.jsonl"
    if not arq.is_file():
        return []
    eventos = []
    for linha in arq.read_text(encoding="utf-8").splitlines():
        try:
            ev = json.loads(linha)
        except json.JSONDecodeError:
            continue  # linha ilegível: não é resultado de teste
        if isinstance(ev, dict):
            eventos.append(ev)
    return eventos


def _numero(valor):
    return valor if isinstance(valor, int | float) and not isinstance(valor, bool) else None


def teto_gravado(pasta: Path) -> tuple[bool, float | None]:
    """(True, teto) quando o estado.json tem limites_lote com o teto do início do lote;
    (False, None) em execução antiga."""
    limites = _ler_json(Path(pasta) / "estado.json").get("limites_lote")
    if isinstance(limites, dict) and "teto_lote_usd" in limites:
        return True, _numero(limites["teto_lote_usd"])
    return False, None


def teto_e_fonte(bridge_yaml: Path) -> tuple[float | None, str]:
    """(custo.teto_lote_usd do bridge.yaml, fonte.teto), pela regra única dos limites
    (configuracao.teto_do_lote): null ou ausente → (None, FONTE_TETO); número maior que zero e finito →
    (ele, FONTE_TETO); inválido (texto, booleano, zero, negativo, infinito) → (None, o motivo, com o
    campo e o valor). bridge.yaml ilegível → ErroPlacar."""
    try:
        dados = yaml.safe_load(Path(bridge_yaml).read_text(encoding="utf-8")) or {}
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as e:
        raise ErroPlacar(f"{bridge_yaml} ilegível: {e}") from e
    if not isinstance(dados, dict):
        return None, f"null: {bridge_yaml} não é um mapa YAML (campo: valor)"
    try:
        return configuracao.teto_do_lote(dados, Path(bridge_yaml)), FONTE_TETO
    except configuracao.LimiteInvalido as e:
        return None, f"null: {e.campo} inválido no bridge.yaml: {e.valor!r} ({e.motivo})"
    except configuracao.ErroConfiguracao as e:
        return None, f"null: {e}"


def teto_do_lote(bridge_yaml: Path) -> float | None:
    """custo.teto_lote_usd do bridge.yaml pela regra única (teto_e_fonte); inválido → None."""
    return teto_e_fonte(bridge_yaml)[0]


# ── Git ──────────────────────────────────────────────────────────────────────


def _git(raiz: Path, *args: str) -> str:
    try:
        r = subprocess.run(
            ["git", "-c", "core.quotepath=off", *args],
            cwd=str(raiz),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_GIT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as e:
        raise ErroPlacar(f"git {args[0]} não rodou: {type(e).__name__}: {e}") from e
    if r.returncode != 0:
        raise ErroPlacar(f"git {args[0]} falhou: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout


def commits_da_execucao(raiz: Path, estado: dict) -> tuple[list[str], str]:
    """(hashes completos, na ordem, do mais antigo ao mais novo; critério usado)."""
    fim_hash = estado.get("commit_fim")
    if "commit_inicio" in estado and fim_hash:
        ini = estado.get("commit_inicio")
        faixa = f"{ini}..{fim_hash}" if ini else fim_hash  # sem commit no início: todos até o fim
        saida = _git(raiz, "rev-list", "--reverse", faixa)
        return [h for h in saida.split() if h], "hash (commit_inicio..commit_fim do estado.json)"
    inicio = estado.get("inicio")
    if not inicio:
        return [], "nenhum (estado.json sem início)"
    ate = estado.get("fim") or datetime.now().astimezone().isoformat(timespec="seconds")
    saida = _git(raiz, "log", "--reverse", f"--since={inicio}", f"--until={ate}", "--format=%H")
    return [h for h in saida.split() if h], "hora (data de commit entre o início e o fim)"


def arquivos_e_linhas(saida_numstat: str) -> tuple[list[str], int, int]:
    """Parser do `git show --numstat -z`: (arquivos, linhas_mais, linhas_menos). Renomeação conta
    pelo caminho novo; arquivo binário entra na lista sem linhas (o git não conta linhas nele)."""
    partes = saida_numstat.lstrip("\n").split("\0")
    arquivos: list[str] = []
    mais = menos = 0
    i = 0
    while i < len(partes):
        campo = partes[i].lstrip("\n")
        i += 1
        if not campo:
            continue
        pedacos = campo.split("\t", 2)
        if len(pedacos) != 3:
            continue
        a, d, caminho = pedacos
        if not caminho:  # renomeação: os dois próximos campos são o caminho antigo e o novo
            caminho = partes[i + 1] if i + 1 < len(partes) else ""
            i += 2
        arquivos.append(caminho)
        if a.isdigit() and d.isdigit():
            mais, menos = mais + int(a), menos + int(d)
    return arquivos, mais, menos


def item_da_mensagem(mensagem: str) -> int | None:
    m = _RX_ITEM.search(mensagem or "")
    return int(m.group(1)) if m else None


def item_do_commit(raiz: Path, hash_: str) -> dict:
    curto, _, resto = _git(raiz, "log", "-1", "--format=%h%x00%cI%x00%s", hash_).strip().partition("\0")
    hora, _, mensagem = resto.partition("\0")
    arquivos, mais, menos = arquivos_e_linhas(
        _git(raiz, "show", "--numstat", "-z", "--format=", hash_)
    )
    return {
        "hash": curto,
        "item": item_da_mensagem(mensagem),
        "mensagem": mensagem,
        "arquivos": arquivos,
        "linhas_mais": mais,
        "linhas_menos": menos,
        "hora": hora or None,
    }


# ── Testes vistos nos eventos ────────────────────────────────────────────────


def e_resultado_de_teste(retorno: dict) -> bool:
    """O retorno traz resultado de teste ("passed", "failed" ou "error", sem diferenciar
    maiúsculas) ou o comando deu erro (timeout ou queda não somem)."""
    return bool(retorno.get("erro")) or bool(_RX_RESULTADO_TESTE.search(str(retorno.get("texto") or "")))


def testes_dos_eventos(eventos: list[dict]) -> list[dict]:
    """O último resultado de cada comando de teste (pytest ou ruff). Retorno com "cmd" casa com o
    comando do mesmo "cmd" (o id da chamada da ferramenta), mesmo com agentes intercalados;
    sem "cmd" (execuções antigas), é do comando sem id pendente mais antigo. Retorno sem resultado
    de teste (ex.: "sys 0m0.061s" do time) é ignorado e não apaga o resultado anterior do comando."""
    pendentes: list[dict] = []  # comandos sem id, na ordem
    por_id: dict[str, dict] = {}
    ultimos: dict[str, dict] = {}
    for ev in eventos:
        if ev.get("tipo") == "comando":
            if ev.get("cmd"):
                por_id[str(ev["cmd"])] = ev
            else:
                pendentes.append(ev)
        elif ev.get("tipo") == "retorno":
            if ev.get("cmd"):
                cmd = por_id.pop(str(ev["cmd"]), None)
            else:
                cmd = pendentes.pop(0) if pendentes else None
            if cmd is None:
                continue
            texto = str(cmd.get("texto") or "")
            if executor.roda_testes(texto.removesuffix(" …")) and e_resultado_de_teste(ev):
                ultimos.pop(texto, None)  # a ordem final é a do último resultado
                ultimos[texto] = {
                    "comando": texto,
                    "resumo": ev.get("texto"),
                    "erro": bool(ev.get("erro")),
                    "hora": ev.get("hora"),
                }
    return list(ultimos.values())


# ── Contador de custo (custo.json) ───────────────────────────────────────────

FONTE_CONTADOR = "custo.json (contador do evento api_request, comparado no fim com o custo final do SDK)"
SEM_CONTADOR = "sem custo.json: execução de antes do contador de custo"


def bloco_do_contador(pasta: Path) -> tuple[dict | None, str]:
    """(bloco contador do placar, fonte). Sem custo.json: (None, motivo)."""
    custo = contador_de_custo.ler_custo(pasta)
    if custo is None:
        return None, SEM_CONTADOR
    comp = custo.get("comparacao") if isinstance(custo.get("comparacao"), dict) else {}
    motivo = custo.get("motivo") or comp.get("motivo")
    if not comp and not motivo:
        motivo = "o contador não chegou ao fim (sem comparação com o custo final)"
    return {
        "custo_usd": _numero(custo.get("custo_usd")),
        "chamadas": _numero(custo.get("chamadas")),
        "chamadas_subagente": _numero(custo.get("chamadas_subagente")),
        "custo_sdk_usd": _numero(comp.get("custo_sdk_usd")),
        "custo_sdk_proprio_usd": _numero(comp.get("custo_sdk_proprio_usd")),
        "diferenca_usd": _numero(comp.get("diferenca_usd")),
        "continuacao": bool(comp.get("continuacao")),
        "motivo": motivo,
    }, FONTE_CONTADOR


# ── Custo por item (eventos "commit" com o custo acumulado) ─────────────────

FONTE_CUSTO_POR_ITEM = ("eventos (custo_usd do evento commit: o acumulado do contador naquele momento) e "
                        "custo.json (custo final do contador)")  # fmt: skip
FONTE_COMMIT_NOS_EVENTOS = "eventos (evento commit com o hash do item, gravado pelo executor ao ver o git commit)"
SEM_CUSTO_NO_COMMIT = "execução de antes do custo por item (o evento commit não traz custo_usd)"
SOMA_NO_SEGUINTE = "commit sem número de item: o custo soma no item seguinte"
NO_FECHAMENTO = "commit depois do último item: o custo entra no fechamento"


def _evento_do_commit(commits: list[dict], hash_: str) -> dict | None:
    """O evento "commit" do hash (curto no git e no evento, com comprimentos que podem diferir)."""
    achados = [e for e in commits if e.get("hash") and (str(e["hash"]).startswith(hash_) or hash_.startswith(str(e["hash"])))]
    return achados[-1] if achados else None


def marcar_commit_nos_eventos(itens: list[dict] | None, eventos: list[dict], motivo: str | None) -> None:
    """Preenche commit_nos_eventos e commit_nos_eventos_motivo de cada item (no lugar): true ou false
    pelo evento "commit" com o mesmo hash; null com o motivo quando não há eventos."""
    commits = [e for e in eventos if e.get("tipo") == "commit"]
    for it in itens or []:
        if motivo:
            it["commit_nos_eventos"], it["commit_nos_eventos_motivo"] = None, motivo
            continue
        hash_ = str(it.get("hash") or "")
        it["commit_nos_eventos"] = bool(hash_) and _evento_do_commit(commits, hash_) is not None
        it["commit_nos_eventos_motivo"] = None


def custo_por_item(itens: list[dict] | None, eventos: list[dict], contador: dict | None) -> tuple[float | None, str | None]:
    """Preenche custo_usd e custo_motivo de cada item (no lugar) e devolve (custo_fechamento_usd, motivo)."""
    if itens is None:
        return None, "sem os commits do git"
    commits = [e for e in eventos if e.get("tipo") == "commit"]
    tem_custo = any("custo_usd" in e for e in commits)
    numerados = [i for i, it in enumerate(itens) if it.get("item") is not None]
    ultimo = numerados[-1] if numerados else -1
    anterior: float | None = 0.0  # o início da execução
    motivo_anterior = None
    for i, it in enumerate(itens):
        valor, motivo = None, None
        if not tem_custo:
            motivo = SEM_CUSTO_NO_COMMIT
        elif i > ultimo:
            motivo = NO_FECHAMENTO
        elif it.get("item") is None:
            motivo = SOMA_NO_SEGUINTE
        else:
            ev = _evento_do_commit(commits, str(it.get("hash") or ""))
            acumulado = _numero(ev.get("custo_usd")) if ev else None
            if ev is None:
                motivo = "commit sem evento nesta execução"
            elif acumulado is None:
                motivo = "o contador não tinha número no commit" + (f": {ev['custo_motivo']}" if ev.get("custo_motivo") else "")
            elif anterior is None:
                motivo = f"sem o custo do commit de item anterior ({motivo_anterior})"
            else:
                valor = round(acumulado - anterior, 6)
            anterior, motivo_anterior = acumulado, motivo
        it["custo_usd"], it["custo_motivo"] = valor, motivo
    if not itens:
        return None, "nenhum commit nesta execução"
    if not tem_custo:
        return None, SEM_CUSTO_NO_COMMIT
    if ultimo < 0:
        return None, "nenhum commit com número de item"
    final = _numero(contador.get("custo_usd")) if contador else None
    if final is None:
        return None, "sem o custo final do contador" + (f": {contador['motivo']}" if contador and contador.get("motivo") else "")
    if anterior is None:
        return None, f"sem o custo do último commit de item ({motivo_anterior})"
    return round(final - anterior, 6), None


# ── Montar e gravar ──────────────────────────────────────────────────────────


FONTE_TESTER = "tester.json, tester_esperas.jsonl e estado.json da execução"
SEM_TESTER = "tester desligado nesta Sprint, ou execução de antes do tester"


def _hora(iso):
    from datetime import datetime

    try:
        return datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None


def bloco_do_tester(pasta: Path, estado: dict) -> tuple[dict | None, str]:
    """(bloco tester do placar, fonte). Sem tester neste lote: (None, motivo)."""
    t = _ler_json(pasta / "tester.json")
    cfg = estado.get("tester") if isinstance(estado.get("tester"), dict) else {}
    if not t and not cfg.get("ligado"):
        return None, SEM_TESTER
    commits = [c for c in (t.get("commits") or []) if isinstance(c, dict)]
    partes = [p for c in commits for p in (c.get("partes") or []) if isinstance(p, dict)]
    rodadas = [p for p in partes if p.get("inicio")]
    inicios = [h for h in (_hora(p.get("inicio")) for p in rodadas) if h]
    fins = [h for h in (_hora(p.get("fim")) for p in rodadas) if h]
    tempo = round((max(fins) - min(inicios)).total_seconds(), 1) if inicios and fins else None
    esperas = []
    arq = pasta / "tester_esperas.jsonl"
    if arq.exists():
        for linha in arq.read_text(encoding="utf-8").splitlines():
            try:
                esperas.append(_numero(json.loads(linha).get("segundos")))
            except (ValueError, AttributeError):
                continue
    conf = t.get("config") if isinstance(t.get("config"), dict) else {}
    extra = {}
    if "suite_completa" in t:  # o tester mais econômico em diante: o modo, as rodadas, o aproveitado e a segunda vez
        def _tipo(c):
            return c.get("tipo", "suite")
        rodou = [c for c in commits if any(p.get("inicio") and not p.get("aproveitada") for p in c.get("partes") or [])]
        extra = {
            "suite_completa": t.get("suite_completa"),
            "rodadas_rapidas": sum(1 for c in rodou if _tipo(c) == "rapidas"),
            "suites_inteiras": sum(1 for c in rodou if _tipo(c) == "suite"),
            "nao_testados": sum(1 for c in commits if c.get("resultado") == "nao_testado"),
            "aproveitados": [{"commit": c.get("curto"), "de": (c.get("aproveitado") or {}).get("curto"),
                              "execucao": (c.get("aproveitado") or {}).get("execucao"), "hora": (c.get("aproveitado") or {}).get("hora")}
                             for c in commits if isinstance(c.get("aproveitado"), dict)],
            "partes_na_segunda_vez": sum(1 for p in partes if p.get("segunda_vez")),
            "falhas_por_tempo_duas_vezes": sum(1 for p in partes if p.get("estado") == "tempo" and p.get("tentativa") == 2),
            "tempo_de_maquina_s": round(sum((p.get("duracao_s") or 0) + (p.get("primeira_s") or 0) for p in partes
                                            if not p.get("aproveitada")), 1),
        }  # fmt: skip
    return {
        "ligado": bool(cfg.get("ligado", conf.get("ligado", True))),
        "situacao": t.get("situacao"),
        "commits_testados": sum(1 for c in commits if any(p.get("inicio") for p in c.get("partes") or [])),
        "partes": _numero(cfg.get("partes")) if cfg.get("partes") is not None else len(conf.get("partes") or []) or None,
        "partes_juntas": _numero(cfg.get("partes_juntas") or conf.get("partes_juntas")),
        "tempo_s": tempo,
        "partes_que_falharam": sum(1 for p in partes if p.get("estado") in ("falhou", "tempo")),
        "veredicto": estado.get("tester_veredicto") or (commits[-1].get("veredicto") if commits else None),
        "espera_desenvolvedor_s": round(sum(x for x in esperas if x is not None), 1) if esperas else None,
        "espera_fechamento_s": _numero(estado.get("tester_espera_fim_s")),
        "fechamento": estado.get("tester_fechamento"),
        **extra,
    }, FONTE_TESTER


FONTE_REVISOR = "revisor\\parecer.json e estado.json da execução"
SEM_REVISOR = "revisor desligado nesta Sprint, ou execução de antes do revisor"


def bloco_do_revisor(pasta: Path, estado: dict) -> tuple[dict | None, str]:
    """(bloco revisor do placar, fonte). Sem revisor neste lote: (None, motivo). O custo do revisor fica
    aqui, à parte: o custo do lote (bloco lote e contador) não o inclui."""
    arq = pasta / "revisor" / "parecer.json"
    r = _ler_json(arq)
    cfg = estado.get("revisor") if isinstance(estado.get("revisor"), dict) else {}
    if not r and not cfg.get("ligado"):
        return None, SEM_REVISOR
    p = r.get("parecer") if isinstance(r.get("parecer"), dict) else None

    def _conta(chave: str):
        v = (p or {}).get(chave)
        return len(v) if isinstance(v, list) else None

    itens = (p or {}).get("itens") if isinstance((p or {}).get("itens"), list) else None
    return {
        "ligado": bool(cfg.get("ligado", True)),
        "situacao": r.get("situacao") or cfg.get("situacao"),
        "motivo": r.get("motivo") or cfg.get("motivo"),
        "itens": len(itens) if itens is not None else None,
        "itens_nao_cumpridos": sum(1 for x in itens if isinstance(x, dict) and x.get("cumpriu") == "nao") if itens is not None else None,
        "correcoes_obrigatorias": _conta("correcoes_obrigatorias"),
        "sugestoes": _conta("sugestoes"),
        "nao_verificado": _conta("nao_verificado"),
        "custo_usd": _numero(r.get("custo_usd")),
        "custo_contador_usd": _numero(r.get("custo_contador_usd")),
        "custo_motivo": r.get("custo_motivo"),
        "turnos": _numero(r.get("turnos")),
        "modelo": r.get("modelo") if isinstance(r.get("modelo"), str) else None,
        "inicio": r.get("inicio") or cfg.get("inicio"),
        "fim": r.get("fim") or cfg.get("fim"),
        "parecer": str(arq) if arq.exists() else None,
    }, FONTE_REVISOR


FONTE_FILA = "fila.json e o campo fila do estado.json da execução"
SEM_FILA = "Sprint fora da fila de bilhetes"


def bloco_da_fila(pasta: Path, estado: dict) -> tuple[dict | None, str]:
    """(bloco fila do placar, fonte). Lote fora da fila: (None, motivo)."""
    elo = _ler_json(pasta / "fila.json")
    dec = estado.get("fila") if isinstance(estado.get("fila"), dict) else {}
    if not elo and not dec:
        return None, SEM_FILA
    posicao = _numero(dec.get("posicao")) or _numero(elo.get("posicao")) or 1
    ids = dec.get("ids") if isinstance(dec.get("ids"), list) else [*(elo.get("ids") or []), pasta.name]
    return {
        "posicao": posicao,
        "total": _numero(dec.get("total")) or _numero(elo.get("total")),
        "ids": ids,
        "anterior": elo.get("anterior"),
        "bilhete": elo.get("bilhete") or dec.get("bilhete"),
        "situacao": dec.get("situacao"),
        "motivo": dec.get("motivo"),
        "proxima_execucao": dec.get("proxima_execucao"),
        "esperando": _numero(dec.get("esperando")),
    }, FONTE_FILA


FONTE_RESUMOS = "estado.json (resumo_limite e resumos) e eventos (evento resumo)"
SEM_RESUMOS = "execução de antes do registro dos resumos (estado.json sem resumo_limite)"


def bloco_dos_resumos(estado: dict, eventos: list[dict]) -> tuple[dict | None, str]:
    """(bloco resumos das Métricas, fonte): o limite do resumo automático em vigor na sessão (lido no começo; null
    com o motivo quando não deu para ler), quantos resumos houve e cada um (hora, motivo, tokens de antes e de
    depois, duração). Execução de antes do registro: (None, motivo)."""
    lim = estado.get("resumo_limite")
    if not isinstance(lim, dict):
        return None, SEM_RESUMOS
    lista = [{"hora": ev.get("hora"), "motivo": ev.get("motivo"), "tokens_antes": _numero(ev.get("tokens_antes")),
              "tokens_depois": _numero(ev.get("tokens_depois")), "duracao_s": _numero(ev.get("duracao_s"))}
             for ev in eventos if ev.get("tipo") == "resumo"]  # fmt: skip
    quantos = _numero(estado.get("resumos"))
    return {
        "limite": _numero(lim.get("limite")),
        "janela": _numero(lim.get("janela")),
        "ligado": lim.get("ligado") if isinstance(lim.get("ligado"), bool) else None,
        "limite_motivo": lim.get("motivo"),
        "janela_do_resumo": _numero(lim.get("janela_do_resumo")),
        "janela_origem": lim.get("janela_origem"),
        "limite_confirmado": lim.get("limite_confirmado") if isinstance(lim.get("limite_confirmado"), bool) else None,
        "quantos": quantos if quantos is not None else len(lista),
        "lista": lista,
    }, FONTE_RESUMOS


FONTE_VELOCIDADE = "estado.json (velocidade: a medida do começo da Sprint)"
SEM_VELOCIDADE = "execução de antes da medida de velocidade, ou com o cliente falso"
CAMPOS_VELOCIDADE = ("medido", "ponte_s", "direto_s", "explorer_s", "razao", "razao_explorer", "tempos", "total_s",
                     "computador", "hora", "na_tomada", "bateria", "plano_energia", "motivo", "explorer_motivo")  # fmt: skip


def bloco_da_velocidade(estado: dict) -> tuple[dict | None, str]:
    """(bloco velocidade das Métricas, fonte): a medida do começo da Sprint como o executor gravou (os tempos, a razão,
    o computador, a hora, a tomada e o plano de energia; motivo quando não mediu). Sem a medida: (None, motivo)."""
    v = estado.get("velocidade")
    if not isinstance(v, dict):
        return None, SEM_VELOCIDADE
    return {c: v.get(c) for c in CAMPOS_VELOCIDADE}, FONTE_VELOCIDADE


FONTE_TAMANHOS = "ponte.md (a linha Tamanho: de cada tarefa do bilhete do chat da Sprint)"


def bloco_dos_tamanhos(ponte_md: Path, etapa, lote) -> tuple[dict | None, str]:
    """(bloco tamanhos das Métricas, fonte): {"k": tamanho} do último bilhete do chat da Sprint no ponte.md (a linha
    "Tamanho:" de cada tarefa). Sem ponte.md, sem o bilhete ou sem nenhuma linha Tamanho: (None, motivo)."""
    if not etapa or lote is None:
        return None, "execução sem etapa e Sprint: não sei qual bilhete ler"
    try:
        texto = Path(ponte_md).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return None, f"ponte.md não lido ({type(e).__name__})"
    idas = [b for b in molde.bilhetes(texto) if b.ida and (b.etapa_lote() or ("", "", 0))[:2] == (str(etapa), str(lote))]
    if not idas:
        return None, "o ponte.md não tem o bilhete do chat desta Sprint"
    achados = molde.tamanhos(idas[-1])
    if not achados:
        return None, "bilhete sem a linha Tamanho: nas tarefas (de antes da regra)"
    return {str(k): v for k, v in sorted(achados.items())}, FONTE_TAMANHOS


def montar_placar(pasta: Path, raiz_git: Path, teto_lote_usd: float | None = None,
                  fonte_teto: str = FONTE_TETO) -> dict:  # fmt: skip
    """O placar da execução em `pasta`, com os commits do git em `raiz_git`."""
    pasta = Path(pasta)
    estado = _ler_json(pasta / "estado.json")
    pedido = _ler_json(pasta / "pedido.json")
    custo = _numero(estado.get("custo_usd"))
    tokens = estado.get("tokens") if isinstance(estado.get("tokens"), dict) else None
    acima = None
    if teto_lote_usd is not None and custo is not None:
        acima = custo > teto_lote_usd
    fonte = {
        "execucao": "ponte (estado.json e pedido.json)",
        "lote": "sdk (estado.json)",
        "teto": fonte_teto,
        "itens": "git",
        "testes": "eventos (eventos.jsonl)",
        "versao_esquema": VERSAO_ESQUEMA,
    }
    bloco_contador, fonte["contador"] = bloco_do_contador(pasta)
    bloco_tester, fonte["tester"] = bloco_do_tester(pasta, estado)
    bloco_revisor, fonte["revisor"] = bloco_do_revisor(pasta, estado)
    bloco_fila, fonte["fila"] = bloco_da_fila(pasta, estado)
    try:
        hashes, criterio = commits_da_execucao(Path(raiz_git), estado)
        itens = [item_do_commit(Path(raiz_git), h) for h in hashes]
        fonte["itens"] = f"git · commits por {criterio}"
    except ErroPlacar as e:
        itens = None
        fonte["itens"] = f"git indisponível: {e}"
    eventos = _ler_eventos(pasta)
    bloco_resumos, fonte["resumos"] = bloco_dos_resumos(estado, eventos)
    bloco_velocidade, fonte["velocidade"] = bloco_da_velocidade(estado)
    bloco_tamanhos, fonte["tamanhos"] = bloco_dos_tamanhos(pasta.parent.parent / "ponte.md",
                                                           pedido.get("etapa") or estado.get("etapa"),
                                                           pedido.get("lote") or estado.get("lote"))  # fmt: skip
    marcar_commit_nos_eventos(itens, eventos, motivo_sem_eventos(pasta, eventos))
    fonte["commit_nos_eventos"] = FONTE_COMMIT_NOS_EVENTOS
    fechamento, motivo_fechamento = custo_por_item(itens, eventos, bloco_contador)
    fonte["custo_por_item"] = FONTE_CUSTO_POR_ITEM
    return {
        "execucao": {
            "id": estado.get("id") or pasta.name,
            "etapa": pedido.get("etapa") or estado.get("etapa"),
            "lote": pedido.get("lote") or estado.get("lote"),
            "inicio": estado.get("inicio"),
            "fim": estado.get("fim"),
            "estado": estado.get("estado"),
            "origem": estado.get("origem") or pedido.get("origem"),  # continuação: a execução que ela continua
        },
        "lote": {
            "custo_usd_equivalente": custo,
            "tokens": tokens,
            "turnos": _numero(estado.get("turnos")),
            "duration_ms": _numero(estado.get("duration_ms")),
            "duration_api_ms": _numero(estado.get("duration_api_ms")),
            "modelo": estado.get("modelo") if isinstance(estado.get("modelo"), str) else None,
            "teto_lote_usd": teto_lote_usd,
            "acima_do_teto": acima,
            "custo_fechamento_usd": fechamento,
            "custo_fechamento_motivo": motivo_fechamento,
        },
        "itens": itens,
        "testes": testes_dos_eventos(eventos),
        "contador": bloco_contador,
        "tester": bloco_tester,
        "revisor": bloco_revisor,
        "fila": bloco_fila,
        "resumos": bloco_resumos,
        "velocidade": bloco_velocidade,
        "tamanhos": bloco_tamanhos,
        "fonte": fonte,
    }


def caminho_do_placar(cfg: configuracao.Configuracao, id_execucao: str) -> Path:
    return cfg.notas / PASTA_PLACARES / f"{id_execucao}.json"


def gravar_placar(pasta: Path, cfg: configuracao.Configuracao, *, regravar: bool = False,
                  teto_do_bridge_yaml: bool = True) -> Path:  # fmt: skip
    """Monta e grava o placar da execução em `pasta`. Arquivo inteiro de uma vez (temporário e
    troca). Um placar que já existe só é regravado com regravar=True (linha de comando). Com
    teto_do_bridge_yaml=False (linha de comando), teto_lote_usd e acima_do_teto saem null."""
    pasta = Path(pasta)
    alvo = caminho_do_placar(cfg, pasta.name)
    if alvo.exists() and not regravar:
        raise ErroPlacar(f"{alvo} já existe; para regravar, use a linha de comando do placar.py")
    gravado, teto = teto_gravado(pasta)
    if gravado:
        placar = montar_placar(pasta, cfg.raiz_projeto, teto, FONTE_TETO_DO_INICIO)
    elif teto_do_bridge_yaml:
        placar = montar_placar(pasta, cfg.raiz_projeto, *teto_e_fonte(cfg.arquivo))
    else:
        placar = montar_placar(pasta, cfg.raiz_projeto, None, FONTE_TETO_LINHA_DE_COMANDO)
    texto = json.dumps(placar, ensure_ascii=False, indent=2) + "\n"
    alvo.parent.mkdir(parents=True, exist_ok=True)
    tmp = alvo.with_suffix(".tmp")
    tmp.write_bytes(texto.replace("\n", "\r\n").encode("utf-8"))
    os.replace(tmp, alvo)
    return alvo


def pasta_da_execucao(cfg: configuracao.Configuracao, id_execucao: str | None) -> Path:
    """A pasta da execução indicada (id validado) ou a da última."""
    if id_execucao is None:
        todas = sorted(p for p in cfg.execucoes.iterdir() if p.is_dir()) if cfg.execucoes.is_dir() else []
        if not todas:
            raise ErroPlacar(f"nenhuma execução em {cfg.execucoes}")
        return todas[-1]
    if not _RX_ID.match(id_execucao):
        raise ErroPlacar(f"id de execução inválido: {id_execucao!r} (letras, números, '-' e '_')")
    pasta = cfg.execucoes / id_execucao
    if not pasta.is_dir():
        raise ErroPlacar(f"execução {id_execucao} não encontrada em {cfg.execucoes}")
    return pasta


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    p = argparse.ArgumentParser(prog="placar.py", description="Grava as Métricas de uma execução (bridge-notes/placares/<id>.json).")
    p.add_argument("--execucao", help="id da execução (padrão: a última)")
    p.add_argument("--bridge-yaml", help="bridge.yaml (padrão: o da raiz do auto-bridge)")
    args = p.parse_args(argv)
    try:
        cfg = configuracao.carregar(Path(args.bridge_yaml) if args.bridge_yaml else None)
        alvo = gravar_placar(pasta_da_execucao(cfg, args.execucao), cfg, regravar=True,
                             teto_do_bridge_yaml=False)  # fmt: skip
    except (configuracao.ErroConfiguracao, ErroPlacar, OSError) as e:
        print(f"ERRO  {e}")
        return 1
    print(f"OK    Métricas gravadas em {alvo}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
