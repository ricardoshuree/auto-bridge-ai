"""Placar de uma execução (tools-bridge/placar/placar.py): repositório git temporário, estado.json
e eventos falsos. Nada toca no bridge-notes real."""

from __future__ import annotations

import json
import re
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]


def _bridge_yaml_amostra() -> bytes:
    """O bridge.yaml do modelo como amostra, com o aviso em 8 e a porta 8701 fixados: o teste não
    depende do valor que esta pasta traz (o repositório público sai com o aviso null e outra porta)."""
    b = (RAIZ / "bridge.yaml").read_bytes()
    b = re.sub(rb"(?m)^(  teto_lote_usd:)[^\r\n]*", rb"\1 8              # aviso de custo do lote, em US$", b, count=1)
    return re.sub(rb"(?m)^(  porta_observa:)[^\r\n]*", rb"\1 8701           # porta do observa", b, count=1)
sys.path.insert(0, str(RAIZ / "tools-bridge" / "placar"))
sys.path.insert(0, str(RAIZ / "tools-bridge" / "ponte"))

import configuracao  # noqa: E402
import placar  # noqa: E402

ID = "20261221-151500-abc123"


def _git(raiz: Path, *args: str, data: str | None = None) -> str:
    amb = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}  # fmt: skip
    if data:
        amb["GIT_AUTHOR_DATE"] = amb["GIT_COMMITTER_DATE"] = data
    r = subprocess.run(["git", *args], cwd=raiz, env=amb, capture_output=True, text=True, check=True)
    return r.stdout.strip()


def _commit(raiz: Path, arquivo: str, texto: str, mensagem: str, data: str | None = None) -> str:
    (raiz / arquivo).write_text(texto, encoding="utf-8")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", mensagem, data=data)
    return _git(raiz, "rev-parse", "HEAD")


@pytest.fixture()
def projeto(tmp_path):
    """Auto-bridge temporário (pasta ".") com git, um commit base e a pasta de uma execução."""
    raiz = tmp_path / "ab"
    (raiz / "bridge-notes" / "execucoes" / ID).mkdir(parents=True)
    (raiz / "bridge.yaml").write_text(
        'projeto:\n  nome: "t"\n  pasta: "."\nmcp:\n  servidor: "ponte-t"\n'
        '  prefixo_tools: "ponte_t_"\ncusto:\n  teto_lote_usd: 1.0\n',
        encoding="utf-8",
    )
    _git(raiz, "init", "-q")
    _git(raiz, "config", "core.autocrlf", "false")
    base = _commit(raiz, "base.txt", "base\n", "base", data="2026-12-21T10:00:00-03:00")
    return {"raiz": raiz, "pasta": raiz / "bridge-notes" / "execucoes" / ID, "base": base}


def _gravar(pasta: Path, nome: str, dados) -> None:
    if isinstance(dados, list):
        texto = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in dados)
    else:
        texto = json.dumps(dados, ensure_ascii=False)
    (pasta / nome).write_text(texto, encoding="utf-8")


def _dois_commits(projeto) -> str:
    raiz = projeto["raiz"]
    _commit(raiz, "a.py", "1\n2\n3\n", "Fase 3 · Lote 1 · item 1/2: três linhas")
    return _commit(raiz, "a.py", "1\nX\n3\n4\n", "Fase 3 · Lote 1 · item 2/2: troca e soma")


ESTADO = {
    "id": ID,
    "estado": "terminado",
    "inicio": "2026-12-21T15:15:00-03:00",
    "fim": "2026-12-21T15:40:00-03:00",
    "custo_usd": 3.21,
    "turnos": 40,
    "tokens": {"entrada": 10, "saida": 5, "cache_criado": 2, "cache_lido": 3},
    "duration_ms": 1500000,
    "duration_api_ms": 900000,
    "modelo": "claude-opus-5-5",
}


def test_dois_commits_linhas_certas_e_custo_do_estado(projeto):
    fim = _dois_commits(projeto)
    _gravar(projeto["pasta"], "estado.json",
            {**ESTADO, "commit_inicio": projeto["base"], "commit_fim": fim})  # fmt: skip
    _gravar(projeto["pasta"], "pedido.json", {"etapa": "Fase 3", "lote": "1"})
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"], 5.0)
    assert [i["item"] for i in p["itens"]] == [1, 2]
    assert [(i["linhas_mais"], i["linhas_menos"]) for i in p["itens"]] == [(3, 0), (2, 1)]
    assert p["itens"][0]["arquivos"] == ["a.py"] and len(p["itens"][1]["hash"]) >= 7
    assert p["itens"][1]["mensagem"] == "Fase 3 · Lote 1 · item 2/2: troca e soma"
    assert p["lote"]["custo_usd_equivalente"] == 3.21 and p["lote"]["turnos"] == 40
    assert p["lote"]["tokens"] == ESTADO["tokens"] and p["lote"]["modelo"] == "claude-opus-5-5"
    assert (p["lote"]["teto_lote_usd"], p["lote"]["acima_do_teto"]) == (5.0, False)
    assert p["execucao"] == {"id": ID, "etapa": "Fase 3", "lote": "1", "inicio": ESTADO["inicio"],
                             "fim": ESTADO["fim"], "estado": "terminado", "origem": None}  # fmt: skip
    assert p["fonte"]["versao_esquema"] == 1 and "hash" in p["fonte"]["itens"]
    assert p["fonte"]["lote"].startswith("sdk") and p["fonte"]["testes"].startswith("eventos")


def test_estado_sem_custo_vira_null_nunca_zero(projeto):
    """Execução que terminou em erro, sem ResultMessage: só id, estado, início, fim e erro."""
    _gravar(projeto["pasta"], "estado.json",
            {"id": ID, "estado": "erro", "inicio": ESTADO["inicio"], "fim": ESTADO["fim"],
             "erro": "RuntimeError: x"})  # fmt: skip
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"], 1.0)
    lote = p["lote"]
    for campo in ("custo_usd_equivalente", "tokens", "turnos", "duration_ms", "duration_api_ms",
                  "modelo", "acima_do_teto"):  # fmt: skip
        assert lote[campo] is None, campo
    assert lote["teto_lote_usd"] == 1.0
    assert p["execucao"]["etapa"] is None and p["itens"] == [] and p["testes"] == []


def test_acima_do_teto_so_com_teto(projeto):
    _gravar(projeto["pasta"], "estado.json", {**ESTADO, "custo_usd": 1.5})
    assert placar.montar_placar(projeto["pasta"], projeto["raiz"], 1.0)["lote"]["acima_do_teto"] is True
    assert placar.montar_placar(projeto["pasta"], projeto["raiz"], None)["lote"]["acima_do_teto"] is None


def test_sem_commits_guardados_usa_a_hora(projeto):
    raiz = projeto["raiz"]
    _commit(raiz, "x.txt", "antes\n", "antes da execução", data="2026-12-21T15:00:00-03:00")
    _commit(raiz, "x.txt", "dentro\n", "item 1/1: dentro", data="2026-12-21T15:20:00-03:00")
    _commit(raiz, "x.txt", "depois\n", "depois da execução", data="2026-12-21T16:00:00-03:00")
    _gravar(projeto["pasta"], "estado.json", ESTADO)
    p = placar.montar_placar(projeto["pasta"], raiz)
    assert [i["mensagem"] for i in p["itens"]] == ["item 1/1: dentro"]
    assert "hora" in p["fonte"]["itens"]


def test_git_indisponivel_itens_null_com_motivo(projeto, tmp_path):
    _gravar(projeto["pasta"], "estado.json", ESTADO)
    sem_git = tmp_path / "sem-git"
    sem_git.mkdir()
    p = placar.montar_placar(projeto["pasta"], sem_git)
    assert p["itens"] is None and p["fonte"]["itens"].startswith("git indisponível")


def test_testes_dos_eventos_ultimo_de_cada_comando():
    eventos = [
        {"tipo": "comando", "texto": "uv run --project tools-bridge pytest tests -q"},
        {"tipo": "retorno", "texto": "1 failed, 3 passed in 1.0s", "erro": True},
        {"tipo": "comando", "texto": "cat saida.txt"},
        {"tipo": "retorno", "texto": "4 passed"},
        {"tipo": "comando", "texto": "uv run --project tools-bridge pytest tests -q"},
        {"tipo": "comando", "texto": "ruff check ."},
        {"tipo": "retorno", "texto": "4 passed in 1.1s", "erro": False, "hora": "h1"},
        {"tipo": "retorno", "texto": "All checks passed!", "erro": False},
    ]
    t = placar.testes_dos_eventos(eventos)
    assert [x["comando"] for x in t] == ["uv run --project tools-bridge pytest tests -q", "ruff check ."]
    assert t[0] == {"comando": "uv run --project tools-bridge pytest tests -q",
                    "resumo": "4 passed in 1.1s", "erro": False, "hora": "h1"}  # fmt: skip
    assert placar.testes_dos_eventos([]) == []


def test_numstat_com_renomeacao_e_binario():
    saida = "-\t-\tbin.dat\x001\t0\t\x00x.txt\x00y.txt\x003\t2\tz.md\x00"
    assert placar.arquivos_e_linhas(saida) == (["bin.dat", "y.txt", "z.md"], 4, 2)
    assert placar.item_da_mensagem("Fase 3 · Lote 1 · item 4/7: x") == 4
    assert placar.item_da_mensagem("bilhete de volta") is None


def test_gravar_cria_a_pasta_e_nao_regrava_sem_pedir(projeto):
    fim = _dois_commits(projeto)
    _gravar(projeto["pasta"], "estado.json",
            {**ESTADO, "commit_inicio": projeto["base"], "commit_fim": fim})  # fmt: skip
    cfg = configuracao.carregar(projeto["raiz"] / "bridge.yaml")
    alvo = placar.gravar_placar(projeto["pasta"], cfg)
    assert alvo == projeto["raiz"] / "bridge-notes" / "placares" / f"{ID}.json"
    dados = alvo.read_bytes()
    assert dados.count(b"\n") == dados.count(b"\r\n")  # CRLF
    p = json.loads(dados.decode("utf-8"))
    assert len(p["itens"]) == 2 and p["lote"]["teto_lote_usd"] == 1.0
    assert p["lote"]["acima_do_teto"] is True
    with pytest.raises(placar.ErroPlacar, match="já existe"):
        placar.gravar_placar(projeto["pasta"], cfg)
    assert placar.gravar_placar(projeto["pasta"], cfg, regravar=True) == alvo


def test_linha_de_comando_regrava_a_indicada_ou_a_ultima(projeto, capsys):
    _gravar(projeto["pasta"], "estado.json", ESTADO)
    arq = str(projeto["raiz"] / "bridge.yaml")
    alvo = projeto["raiz"] / "bridge-notes" / "placares" / f"{ID}.json"
    assert placar.main(["--bridge-yaml", arq, "--execucao", ID]) == 0
    assert alvo.is_file()
    assert placar.main(["--bridge-yaml", arq]) == 0  # sem --execucao: a última (regrava)
    assert placar.main(["--bridge-yaml", arq, "--execucao", "../fora"]) == 1
    assert placar.main(["--bridge-yaml", arq, "--execucao", "20990101-000000-nada"]) == 1
    saida = capsys.readouterr().out
    assert "OK    Métricas gravadas" in saida and "inválido" in saida and "não encontrada" in saida
    # pela linha de comando o teto da época não é conhecido (o bridge.yaml tem 1.0 e o custo é 3.21)
    p = json.loads(alvo.read_text(encoding="utf-8"))
    assert (p["lote"]["teto_lote_usd"], p["lote"]["acima_do_teto"]) == (None, None)
    assert "linha de comando" in p["fonte"]["teto"]


def test_gravacao_automatica_continua_com_o_teto_do_bridge_yaml(projeto):
    """A gravação do executor (sem regravar) segue lendo o teto do bridge.yaml."""
    _gravar(projeto["pasta"], "estado.json", ESTADO)
    cfg = configuracao.carregar(projeto["raiz"] / "bridge.yaml")
    p = json.loads(placar.gravar_placar(projeto["pasta"], cfg).read_text(encoding="utf-8"))
    assert (p["lote"]["teto_lote_usd"], p["lote"]["acima_do_teto"]) == (1.0, True)
    assert p["fonte"]["teto"] == "bridge.yaml (custo.teto_lote_usd)"



@pytest.mark.parametrize(("linha", "valor", "motivo"), [
    ("oito", "'oito'", "não é um número"),
    ("true", "True", "é um booleano, não um número"),
    ("0", "0", "precisa ser maior que zero"),
    ("-2", "-2", "precisa ser maior que zero"),
    (".inf", "inf", "não é um número finito"),
])  # fmt: skip
def test_execucao_antiga_usa_a_regra_unica_do_teto(projeto, linha, valor, motivo):
    """Execução sem limites_lote no estado.json: o teto do bridge.yaml segue a regra única dos limites;
    inválido sai null, com o motivo em fonte.teto (antes, zero, negativo e infinito passavam)."""
    arq = projeto["raiz"] / "bridge.yaml"
    arq.write_text(arq.read_text(encoding="utf-8").replace("teto_lote_usd: 1.0", f"teto_lote_usd: {linha}"), encoding="utf-8")
    _gravar(projeto["pasta"], "estado.json", ESTADO)
    cfg = configuracao.carregar(arq)
    p = json.loads(placar.gravar_placar(projeto["pasta"], cfg).read_text(encoding="utf-8"))
    assert (p["lote"]["teto_lote_usd"], p["lote"]["acima_do_teto"]) == (None, None)
    assert p["fonte"]["teto"] == f"null: custo.teto_lote_usd inválido no bridge.yaml: {valor} ({motivo})"
    assert placar.teto_do_lote(arq) is None


def test_placar_ja_gravado_nao_muda_com_a_regra_nova(projeto):
    """Um placar já gravado não é regravado pela gravação do executor (só pela linha de comando)."""
    _gravar(projeto["pasta"], "estado.json", ESTADO)
    cfg = configuracao.carregar(projeto["raiz"] / "bridge.yaml")
    alvo = placar.gravar_placar(projeto["pasta"], cfg)
    antes = alvo.read_bytes()
    arq = projeto["raiz"] / "bridge.yaml"
    arq.write_text(arq.read_text(encoding="utf-8").replace("teto_lote_usd: 1.0", "teto_lote_usd: -1"), encoding="utf-8")
    with pytest.raises(placar.ErroPlacar, match="já existe"):
        placar.gravar_placar(projeto["pasta"], configuracao.carregar(arq))
    assert alvo.read_bytes() == antes

def test_retorno_sem_resultado_de_teste_nao_conta_salvo_com_erro():
    """"sys 0m0.061s" (saída do time) não é rodada de testes; com erro (timeout, queda do
    comando), o retorno entra mesmo sem as palavras."""
    cmd = "time uv run --project tools-bridge pytest tests -q 2>&1 | tail -2"
    assert placar.testes_dos_eventos([
        {"tipo": "comando", "texto": cmd},
        {"tipo": "retorno", "texto": "sys 0m0.061s", "erro": False},
    ]) == []
    t = placar.testes_dos_eventos([
        {"tipo": "comando", "texto": cmd},
        {"tipo": "retorno", "texto": "3 PASSED in 1s", "hora": "h1"},
        {"tipo": "comando", "texto": cmd},
        {"tipo": "retorno", "texto": "sys 0m0.061s"},  # não apaga o resultado anterior
        {"tipo": "comando", "texto": "ruff check ."},
        {"tipo": "retorno", "texto": "Command timed out after 590s", "erro": True, "hora": "h3"},
        {"tipo": "comando", "texto": "uv run pytest tests/x -q"},
        {"tipo": "retorno", "texto": "ERROR collecting tests/x", "hora": "h4"},
    ])
    assert [(x["comando"], x["resumo"], x["erro"]) for x in t] == [
        (cmd, "3 PASSED in 1s", False),
        ("ruff check .", "Command timed out after 590s", True),
        ("uv run pytest tests/x -q", "ERROR collecting tests/x", False),
    ]


def test_teto_do_modelo_marca_acima_do_teto_com_custo_9(projeto):
    """Com custo.teto_lote_usd 8 no bridge.yaml do modelo, uma execução falsa com custo 9 sai
    acima do teto. O templates\\bridge.yaml continua sem teto (null)."""
    modelo = projeto["pasta"] / "bridge-modelo.yaml"
    modelo.write_bytes(_bridge_yaml_amostra())
    assert placar.teto_do_lote(modelo) == 8
    assert placar.teto_do_lote(RAIZ / "templates" / "bridge.yaml") is None
    _gravar(projeto["pasta"], "estado.json", {**ESTADO, "custo_usd": 9})
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"], placar.teto_do_lote(modelo))
    assert (p["lote"]["custo_usd_equivalente"], p["lote"]["teto_lote_usd"]) == (9, 8)
    assert p["lote"]["acima_do_teto"] is True


def test_retorno_casa_com_o_comando_pelo_id_com_agentes_intercalados():
    """O retorno do teste do subagente chega antes do retorno do principal; pelo id, cada um
    fica com o seu comando (a fila trocaria os dois)."""
    eventos = [
        {"tipo": "comando", "texto": "uv run pytest tests/a -q", "cmd": "p1"},
        {"tipo": "comando", "texto": "uv run pytest tests/b -q", "cmd": "s1", "agente": "ag1"},
        {"tipo": "retorno", "texto": "3 passed in 1.0s", "erro": False, "cmd": "s1", "agente": "ag1", "hora": "h1"},
        {"tipo": "retorno", "texto": "erro: 1 failed, 2 passed in 1.0s", "erro": True, "cmd": "p1", "hora": "h2"},
    ]  # fmt: skip
    t = {x["comando"]: (x["resumo"], x["erro"]) for x in placar.testes_dos_eventos(eventos)}
    assert t == {"uv run pytest tests/b -q": ("3 passed in 1.0s", False),
                 "uv run pytest tests/a -q": ("erro: 1 failed, 2 passed in 1.0s", True)}  # fmt: skip


def test_eventos_sem_id_seguem_a_fila_e_retorno_sem_comando_e_ignorado():
    """Execuções antigas (sem "cmd"): a fila de antes; retorno com id que não casa não rouba comando."""
    eventos = [
        {"tipo": "comando", "texto": "uv run pytest tests/a -q"},
        {"tipo": "retorno", "texto": "9 passed", "cmd": "fantasma"},
        {"tipo": "retorno", "texto": "2 passed", "hora": "h1"},
    ]
    assert placar.testes_dos_eventos(eventos) == [
        {"comando": "uv run pytest tests/a -q", "resumo": "2 passed", "erro": False, "hora": "h1"}
    ]



def test_comando_com_timeout_entra_nos_testes_do_placar():
    """"timeout N" antes do comando de testes (um caso real)."""
    cmd = "date +%H:%M && timeout 590 uv run --project tools-bridge pytest tests -q 2>&1 | tail -4; date +%H:%M"
    t = placar.testes_dos_eventos([
        {"tipo": "comando", "texto": cmd, "cmd": "z"},
        {"tipo": "retorno", "texto": "404 passed, 1 skipped in 61.75s (0:01:01)", "cmd": "z", "hora": "h"},
    ])
    assert t == [{"comando": cmd, "resumo": "404 passed, 1 skipped in 61.75s (0:01:01)", "erro": False, "hora": "h"}]


# ── Custo por item ───────────────────────────────────────────────────────────


def _commit_ev(hash_: str, custo, **extra) -> dict:
    return {"tipo": "commit", "texto": f"{hash_[:7]} x", "hash": hash_[:7], "custo_usd": custo, **extra}


def _custo_json(pasta: Path, final, **comp) -> None:
    dados = {"custo_usd": final, "chamadas": 9, "motivo": None if final is not None else "nenhum evento api_request",
             "comparacao": {"contador_usd": final, "custo_sdk_usd": final, "custo_sdk_proprio_usd": final,
                            "diferenca_usd": 0.0, "continuacao": False, "motivo": None, **comp}}  # fmt: skip
    _gravar(pasta, placar.contador_de_custo.ARQUIVO, dados)


def _quatro_commits(projeto) -> list[str]:
    raiz = projeto["raiz"]
    return [_commit(raiz, "a.py", "1\n", "Fase 9 · Lote 3 · item 1/2: um"),
            _commit(raiz, "b.py", "1\n", "andamento no meio"),
            _commit(raiz, "a.py", "2\n", "Fase 9 · Lote 3 · item 2/2: dois"),
            _commit(raiz, "c.md", "1\n", "Fase 9 · Lote 3: bilhete de volta")]  # fmt: skip


def test_custo_por_item_soma_que_fecha_e_commit_sem_item(projeto):
    h = _quatro_commits(projeto)
    _gravar(projeto["pasta"], "estado.json", {**ESTADO, "commit_inicio": projeto["base"], "commit_fim": h[-1]})
    _gravar(projeto["pasta"], "eventos.jsonl", [_commit_ev(h[0], 1.25), _commit_ev(h[1], 1.5),
                                                 _commit_ev(h[2], 2.75), _commit_ev(h[3], 3.0)])  # fmt: skip
    _custo_json(projeto["pasta"], 3.21)
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"])
    assert [i["custo_usd"] for i in p["itens"]] == [1.25, None, 1.5, None]  # o commit do meio soma no item 2
    assert p["itens"][1]["custo_motivo"] == placar.SOMA_NO_SEGUINTE and p["itens"][3]["custo_motivo"] == placar.NO_FECHAMENTO
    assert p["itens"][0]["custo_motivo"] is None
    assert p["lote"]["custo_fechamento_usd"] == 0.46 and p["lote"]["custo_fechamento_motivo"] is None
    soma = sum(i["custo_usd"] or 0 for i in p["itens"]) + p["lote"]["custo_fechamento_usd"]
    assert round(soma, 6) == p["contador"]["custo_usd"] == 3.21
    assert p["fonte"]["custo_por_item"] == placar.FONTE_CUSTO_POR_ITEM


def test_custo_por_item_na_continuacao_usa_o_custo_proprio(projeto):
    raiz = projeto["raiz"]
    h = [_commit(raiz, "a.py", "1\n", "item 2/2: o resto")]
    # o custo do SDK numa continuação é o acumulado da sessão (5,21); o contador é só desta execução (1,21)
    _gravar(projeto["pasta"], "estado.json", {**ESTADO, "custo_usd": 5.21, "commit_inicio": projeto["base"], "commit_fim": h[-1]})
    _gravar(projeto["pasta"], "pedido.json", {"etapa": "Fase 9", "lote": "3", "origem": "20261221-140000-aaaaaa"})
    _gravar(projeto["pasta"], "eventos.jsonl", [_commit_ev(h[0], 1.0)])
    _custo_json(projeto["pasta"], 1.21, continuacao=True, custo_sdk_usd=5.21, custo_sdk_proprio_usd=1.21)
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"])
    assert p["itens"][0]["custo_usd"] == 1.0  # desde o início desta execução, não da sessão
    assert p["lote"]["custo_fechamento_usd"] == 0.21
    assert round(p["itens"][0]["custo_usd"] + p["lote"]["custo_fechamento_usd"], 6) == p["contador"]["custo_usd"]


def test_custo_por_item_contador_sem_numero_vira_null_com_o_motivo(projeto):
    h = _quatro_commits(projeto)
    _gravar(projeto["pasta"], "estado.json", {**ESTADO, "commit_inicio": projeto["base"], "commit_fim": h[-1]})
    _gravar(projeto["pasta"], "eventos.jsonl", [_commit_ev(h[0], None, custo_motivo="nenhum evento api_request recebido ainda"),
                                                 _commit_ev(h[1], 1.5), _commit_ev(h[2], 2.75), _commit_ev(h[3], 3.0)])  # fmt: skip
    _custo_json(projeto["pasta"], 3.21)
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"])
    assert p["itens"][0]["custo_usd"] is None and "nenhum evento api_request" in p["itens"][0]["custo_motivo"]
    # o item 2 não vira 2,75 inteiro nem metade: sem o ponto de partida, null com o motivo
    assert p["itens"][2]["custo_usd"] is None and "sem o custo do commit de item anterior" in p["itens"][2]["custo_motivo"]
    assert p["lote"]["custo_fechamento_usd"] == 0.46  # o último commit de item tem número
    # sem o custo final do contador: fechamento null
    _custo_json(projeto["pasta"], None)
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"])
    assert p["lote"]["custo_fechamento_usd"] is None and "sem o custo final do contador" in p["lote"]["custo_fechamento_motivo"]


def test_custo_por_item_commit_sem_evento_e_sem_commit_de_item(projeto):
    h = _quatro_commits(projeto)
    _gravar(projeto["pasta"], "estado.json", {**ESTADO, "commit_inicio": projeto["base"], "commit_fim": h[-1]})
    _gravar(projeto["pasta"], "eventos.jsonl", [_commit_ev(h[0], 1.25), _commit_ev(h[3], 3.0)])  # o item 2 não aparece
    _custo_json(projeto["pasta"], 3.21)
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"])
    assert p["itens"][2]["custo_usd"] is None and p["itens"][2]["custo_motivo"] == "commit sem evento nesta execução"
    assert p["lote"]["custo_fechamento_usd"] is None and "último commit de item" in p["lote"]["custo_fechamento_motivo"]
    itens = [{"hash": "abc1234", "item": None}]
    assert placar.custo_por_item(itens, [_commit_ev("abc1234", 1.0)], {"custo_usd": 2.0}) == (None, "nenhum commit com número de item")
    assert placar.custo_por_item([], [], {"custo_usd": 2.0}) == (None, "nenhum commit nesta execução")
    assert placar.custo_por_item(None, [], None) == (None, "sem os commits do git")


def test_custo_por_item_execucao_antiga_e_placares_versionados_legiveis(projeto):
    fim = _dois_commits(projeto)
    _gravar(projeto["pasta"], "estado.json", {**ESTADO, "commit_inicio": projeto["base"], "commit_fim": fim})
    eventos = [{"tipo": "commit", "texto": "x", "hash": h[:7]} for h in _git(projeto["raiz"], "rev-list", "-2", "HEAD").split()]
    _gravar(projeto["pasta"], "eventos.jsonl", eventos)  # executor de antes: o evento commit sem custo_usd
    _custo_json(projeto["pasta"], 3.21)
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"])
    assert [i["custo_usd"] for i in p["itens"]] == [None, None]
    assert {i["custo_motivo"] for i in p["itens"]} == {placar.SEM_CUSTO_NO_COMMIT}
    assert p["lote"]["custo_fechamento_usd"] is None and p["lote"]["custo_fechamento_motivo"] == placar.SEM_CUSTO_NO_COMMIT
    # os placares versionados seguem legíveis (os de antes não têm os campos novos e não são regravados)
    for arq in sorted((RAIZ / "bridge-notes" / "placares").glob("*.json")):
        dados = json.loads(arq.read_text(encoding="utf-8"))
        assert isinstance(dados["lote"], dict) and dados["itens"] is None or isinstance(dados["itens"], list), arq.name


# ── O commit apareceu nos eventos da execução ───────────────────────────────


def test_commit_nos_eventos_true_e_o_de_outra_pessoa_false_e_continua_na_lista(projeto):
    h = _quatro_commits(projeto)  # o segundo ("andamento no meio") foi de outra pessoa: o executor não o viu
    _gravar(projeto["pasta"], "estado.json", {**ESTADO, "commit_inicio": projeto["base"], "commit_fim": h[-1]})
    _gravar(projeto["pasta"], "eventos.jsonl", [{"tipo": "texto", "texto": "oi"}, _commit_ev(h[0], 1.0),
                                                 _commit_ev(h[2], 2.0), _commit_ev(h[3], 3.0)])  # fmt: skip
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"])
    assert len(p["itens"]) == 4  # o de outra pessoa continua na lista
    assert [i["commit_nos_eventos"] for i in p["itens"]] == [True, False, True, True]
    assert {i["commit_nos_eventos_motivo"] for i in p["itens"]} == {None}
    assert p["fonte"]["commit_nos_eventos"] == placar.FONTE_COMMIT_NOS_EVENTOS
    # o hash longo do evento casa com o curto do git, e vice-versa
    itens = [{"hash": h[0][:7]}, {"hash": h[2][:12]}, {"hash": ""}]
    placar.marcar_commit_nos_eventos(itens, [{"tipo": "commit", "hash": h[0]}, {"tipo": "commit", "hash": h[2][:7]}], None)
    assert [i["commit_nos_eventos"] for i in itens] == [True, True, False]


def test_commit_nos_eventos_null_com_o_motivo_sem_eventos(projeto):
    fim = _dois_commits(projeto)
    _gravar(projeto["pasta"], "estado.json", {**ESTADO, "commit_inicio": projeto["base"], "commit_fim": fim})
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"])  # sem eventos.jsonl
    assert [i["commit_nos_eventos"] for i in p["itens"]] == [None, None]
    assert {i["commit_nos_eventos_motivo"] for i in p["itens"]} == {placar.SEM_ARQUIVO_DE_EVENTOS}
    (projeto["pasta"] / "eventos.jsonl").write_text("linha quebrada\n\n", encoding="utf-8")  # arquivo sem evento legível
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"])
    assert [i["commit_nos_eventos"] for i in p["itens"]] == [None, None]
    assert {i["commit_nos_eventos_motivo"] for i in p["itens"]} == {placar.SEM_EVENTOS}
    # eventos sem nenhum commit: false, não null (os eventos existem e o commit não está neles)
    _gravar(projeto["pasta"], "eventos.jsonl", [{"tipo": "texto", "texto": "oi"}])
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"])
    assert [i["commit_nos_eventos"] for i in p["itens"]] == [False, False]


def test_commit_nos_eventos_git_indisponivel_e_placar_antigo_sem_o_campo(projeto, tmp_path):
    _gravar(projeto["pasta"], "estado.json", ESTADO)
    p = placar.montar_placar(projeto["pasta"], tmp_path / "sem_git")
    assert p["itens"] is None  # sem itens, nada a marcar
    # Métricas de mentira, gravadas antes do campo, numa pasta temporária (a vitrine não traz as da oficina)
    antigo = projeto["raiz"] / "bridge-notes" / "placares" / "20261201-090000-antigo.json"
    antigo.parent.mkdir(parents=True)
    antigo.write_bytes(json.dumps({"id": "20261201-090000-antigo", "itens": [{"k": 1, "commit": "abc1234"}]}).encode("utf-8"))
    antes = antigo.read_bytes()
    placar.gravar_placar(projeto["pasta"], configuracao.carregar(projeto["raiz"] / "bridge.yaml"))
    assert antigo.read_bytes() == antes  # os gravados antes do campo não o têm e não são regravados
    assert all("commit_nos_eventos" not in i for i in json.loads(antes)["itens"])


# ── Os resumos do contexto ───────────────────────────────────────────────────


def test_resumos_o_limite_em_vigor_e_cada_resumo(projeto):
    _gravar(projeto["pasta"], "estado.json", {**ESTADO, "resumos": 2,
            "resumo_limite": {"janela": 1000000, "limite": 967000, "ligado": True}})  # fmt: skip
    _gravar(projeto["pasta"], "eventos.jsonl", [
        {"tipo": "resumo", "hora": "2027-01-01T10:00:00-03:00", "motivo": "automático", "tokens_antes": 967500,
         "tokens_depois": 12000, "duracao_s": 65.5},
        {"tipo": "texto", "texto": "x"},
        {"tipo": "resumo", "hora": "2027-01-01T10:30:00-03:00", "motivo": "pedido", "tokens_antes": None,
         "tokens_depois": None, "duracao_s": None}])  # fmt: skip
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"])
    r = p["resumos"]
    assert (r["limite"], r["janela"], r["ligado"], r["limite_motivo"], r["quantos"]) == (967000, 1000000, True, None, 2)
    assert [x["motivo"] for x in r["lista"]] == ["automático", "pedido"]
    assert r["lista"][0]["tokens_antes"] == 967500 and r["lista"][1]["duracao_s"] is None
    assert p["fonte"]["resumos"] == placar.FONTE_RESUMOS


def test_resumos_com_a_janela_do_resumo_conferida(projeto):
    _gravar(projeto["pasta"], "estado.json", {**ESTADO, "resumos": 1, "resumo_limite": {
        "janela": 1000000, "limite": 967000, "ligado": True, "janela_do_resumo": 400000, "janela_origem": "variável X",
        "limite_confirmado": False, "motivo": "não confirmado: a janela de 400.000"}})  # fmt: skip
    r = placar.montar_placar(projeto["pasta"], projeto["raiz"])["resumos"]
    assert (r["janela_do_resumo"], r["janela_origem"], r["limite_confirmado"]) == (400000, "variável X", False), r
    assert r["limite_motivo"].startswith("não confirmado")


def test_resumos_limite_nao_lido_sai_null_com_o_motivo_e_execucao_antiga_sem_o_bloco(projeto):
    _gravar(projeto["pasta"], "estado.json", {**ESTADO, "resumos": 0, "resumo_limite": {
        "janela": None, "limite": None, "ligado": None, "motivo": "a leitura do contexto não respondeu em 5 s"}})  # fmt: skip
    r = placar.montar_placar(projeto["pasta"], projeto["raiz"])["resumos"]
    assert r["limite"] is None and "não respondeu" in r["limite_motivo"] and r["quantos"] == 0 and r["lista"] == []
    _gravar(projeto["pasta"], "estado.json", ESTADO)  # execução de antes do registro
    p = placar.montar_placar(projeto["pasta"], projeto["raiz"])
    assert p["resumos"] is None and p["fonte"]["resumos"] == placar.SEM_RESUMOS


def test_a_hora_de_cada_commit_e_o_tamanho_de_cada_tarefa(projeto):
    """Cada item ganha a hora do commit (git, com fuso); o bloco tamanhos vem da linha "Tamanho:" de cada tarefa do
    bilhete do chat da Sprint no ponte.md (só para medir depois)."""
    raiz = projeto["raiz"]
    _commit(raiz, "a.py", "1\n", "Fase 3 · Lote 1 · item 1/2: um", data="2026-12-21T15:20:00-03:00")
    fim = _commit(raiz, "a.py", "2\n", "Fase 3 · Lote 1 · item 2/2: dois", data="2026-12-21T15:31:00-03:00")
    _gravar(projeto["pasta"], "estado.json", {**ESTADO, "commit_inicio": projeto["base"], "commit_fim": fim})
    _gravar(projeto["pasta"], "pedido.json", {"etapa": "Fase 3", "lote": "1"})
    p = placar.montar_placar(projeto["pasta"], raiz)
    assert [i["hora"] for i in p["itens"]] == ["2026-12-21T15:20:00-03:00", "2026-12-21T15:31:00-03:00"]
    assert p["tamanhos"] is None and "ponte.md" in p["fonte"]["tamanhos"]  # sem ponte.md: null com o motivo
    (raiz / "bridge-notes" / "ponte.md").write_text(
        "🟪 BILHETE · Claude do chat → Claude Code\nFase: 3 · Sprint: 1\n\nITENS\n\n"
        "1. Um · requisito: X\n   - Tamanho: grande.\n   - outra linha\n2. Dois · requisito: Y\n   - sem tamanho\n\n"
        "REGRA DE PARADA\n- Tamanho: pequena (fora dos itens)\n\nFIM DO BILHETE\n", encoding="utf-8")
    p = placar.montar_placar(projeto["pasta"], raiz)
    assert p["tamanhos"] == {"1": "grande"} and p["fonte"]["tamanhos"].startswith("ponte.md")
