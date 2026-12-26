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
            linhas_menos (git, numstat) e o item lido da mensagem ("item k/M" → k; senão null);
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

import configuracao  # noqa: E402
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
FONTE_TETO_DO_INICIO = "estado.json (limites_lote: custo.teto_lote_usd no início do lote)"
FONTE_TETO_LINHA_DE_COMANDO = (
    "null: placar regravado pela linha de comando (o teto da época da execução não é conhecido)"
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
    curto, _, mensagem = _git(raiz, "log", "-1", "--format=%h%x00%s", hash_).strip().partition("\0")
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
SEM_CUSTO_NO_COMMIT = "execução de antes do custo por item (o evento commit não traz custo_usd)"
SOMA_NO_SEGUINTE = "commit sem número de item: o custo soma no item seguinte"
NO_FECHAMENTO = "commit depois do último item: o custo entra no fechamento"


def _evento_do_commit(commits: list[dict], hash_: str) -> dict | None:
    """O evento "commit" do hash (curto no git e no evento, com comprimentos que podem diferir)."""
    achados = [e for e in commits if e.get("hash") and (str(e["hash"]).startswith(hash_) or hash_.startswith(str(e["hash"])))]
    return achados[-1] if achados else None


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
    try:
        hashes, criterio = commits_da_execucao(Path(raiz_git), estado)
        itens = [item_do_commit(Path(raiz_git), h) for h in hashes]
        fonte["itens"] = f"git · commits por {criterio}"
    except ErroPlacar as e:
        itens = None
        fonte["itens"] = f"git indisponível: {e}"
    eventos = _ler_eventos(pasta)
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
    p = argparse.ArgumentParser(prog="placar.py", description="Grava o placar de uma execução.")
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
    print(f"OK    placar gravado em {alvo}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
