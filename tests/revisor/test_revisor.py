"""O revisor: outro Claude, só leitura, depois do tester. Cliente falso, sem custo e sem o Agent SDK."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "tools-bridge" / "ponte"), str(RAIZ / "tools-bridge" / "revisor")]

import configuracao  # noqa: E402
import executor  # noqa: E402
import ponte  # noqa: E402
import revisor  # noqa: E402

BOM = {"resumo": "Feito como pedido.", "itens": [{"item": "1", "cumpriu": "sim", "motivo": "codigo.py:1"}],
       "correcoes_obrigatorias": [], "sugestoes": [], "nao_verificado": ["Windows"]}  # fmt: skip
ACHADO = {"titulo": "soma errada", "arquivo": "codigo.py", "linha": 1, "motivo": "subtrai"}


def _git(raiz, *a):
    amb = {**os.environ, **{f"GIT_{q}_{c}": v for q in ("AUTHOR", "COMMITTER") for c, v in (("NAME", "t"), ("EMAIL", "t@t"))}}
    return subprocess.run(["git", *a], cwd=raiz, env=amb, capture_output=True, text=True, check=True).stdout.strip()


def _commit(raiz, nome, texto, msg="item 1/1"):
    (raiz / nome).parent.mkdir(parents=True, exist_ok=True)
    (raiz / nome).write_text(texto, encoding="utf-8")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", msg)


@pytest.fixture()
def ab(tmp_path, monkeypatch):
    raiz = tmp_path / "ab com espaço é"
    (raiz / "bridge-notes").mkdir(parents=True)
    (raiz / "bridge-notes" / "ponte.md").write_text(f"# P\n\n{ponte.CABECALHO_IDA}\nFase: 1 · Lote: 1\n\n1. somar\nFIM DO BILHETE\n", encoding="utf-8")
    (raiz / "bridge-notes" / "andamento.md").write_text("## Itens do lote atual (Fase 1 · Lote 1)\n\n- [ ] 1/1 · um\n", encoding="utf-8")
    (raiz / ".gitignore").write_text("bridge-notes/execucoes/\nbridge-notes/placares/\n", encoding="utf-8")
    (raiz / "codigo.py").write_text("a = 1\n", encoding="utf-8")
    _git(raiz, "init", "-q", "-b", "main")

    def configurar(extra="revisor: true\n"):
        arq = raiz / "bridge.yaml"
        arq.write_text('projeto:\n  nome: "t"\n  pasta: "."\nmcp:\n  servidor: "p"\n  prefixo_tools: "p_"\n' + extra, encoding="utf-8")
        _git(raiz, "add", "-A")
        _git(raiz, "commit", "-q", "-m", "começo")
        monkeypatch.setenv(configuracao.VARIAVEL, str(arq))
        monkeypatch.setattr(ponte, "_config", configuracao.carregar(arq))
        return raiz

    for n in ("abrir_janela", "abrir_pagina"):
        monkeypatch.setattr(ponte, n, lambda *a, **k: None)
    monkeypatch.setattr(executor, "abrir_contador", lambda pasta: None)
    monkeypatch.setattr(executor, "abrir_contador_do_revisor", lambda pasta: None)
    monkeypatch.setattr(revisor, "INTERVALO_S", 0.05)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return configurar


def _fabrica(parecer=BOM, *, codigo="a = 2\n", erro=None, trava=False, is_error=False, texto="", parar=False, bilhete=True):
    """A mesma fábrica atende os dois: o desenvolvedor (com hooks de PostToolUse) e o revisor (PreToolUse)."""
    vistos = []

    class C(executor.ClienteFalso):
        async def query(self, t):
            self.pedido = t
            vistos.append(self)

        async def receive_response(self):
            raiz = ponte.config().raiz_projeto
            yield executor.SystemMessage({"session_id": "s", "model": "modelo-falso", "tools": [], "mcp_servers": []})
            if "PreToolUse" not in self.opcoes["hooks"]:
                if codigo is not None:
                    _commit(raiz, "codigo.py", codigo)
                if bilhete:
                    a = raiz / "bridge-notes" / "andamento.md"
                    a.write_text(a.read_text(encoding="utf-8").replace("[ ]", "[x]"), encoding="utf-8")
                    with ponte.config().ponte_md.open("a", encoding="utf-8") as f:
                        f.write(f"\n---\n\n{ponte.CABECALHO_VOLTA}\nFase: 1 · Lote: 1\n\nfeito\n")
                yield executor.ResultMessage("fim", "s")
                return
            if erro:
                raise erro
            if parar:
                (ponte.ultima_execucao() / ponte.ARQUIVO_PARAR).write_text("x")
            while trava or parar:
                await asyncio.sleep(0.02)
                if self.interrompido:
                    break
            m = executor.ResultMessage(texto, "s2")
            m.structured_output, m.is_error, m.total_cost_usd, m.num_turns = parecer, is_error, 0.42, 7
            yield m

    C.vistos = vistos
    return C


def _lote(fabrica):
    r = ponte.entregar("execute", lancador=lambda p: os.getpid())
    pasta = ponte.config().execucoes / r["id"]
    est = asyncio.run(executor.executar(pasta, fabrica))
    arq = pasta / "revisor" / "parecer.json"
    return est, pasta, json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else None


# ── o campo ──


@pytest.mark.parametrize(("dados", "ligado", "aviso"), [
    ({"revisor": True}, True, 0), ({"revisor": False}, False, 0), ({}, False, 0), (None, False, 0),
    ({"revisor": "sim"}, False, 1), ({"revisor": 1}, False, 1), ({"revisor": None}, False, 1), ({"revisor": []}, False, 1)])  # fmt: skip
def test_o_campo(dados, ligado, aviso):
    c = revisor.config_do_projeto(dados)
    assert c.ligado is ligado and len(c.avisos) == aviso


# ── dentro do lote ──


def test_sem_correcao_o_lote_segue_terminado_com_custo_a_parte(ab):
    ab()
    f = _fabrica()
    est, pasta, p = _lote(f)
    assert est["estado"] == ponte.TERMINADO and est["custo_usd"] == 0.0  # o do desenvolvedor
    assert p["situacao"] == revisor.SEM_CORRECAO and p["custo_usd"] == 0.42 and p["turnos"] == 7 and p["fim"]
    assert est["revisor"]["situacao"] == revisor.SEM_CORRECAO and est["revisor"]["custo_usd"] == 0.42
    assert len(f.vistos) == 2 and f.vistos[0] is not f.vistos[1] and not f.vistos[1].opcoes.get("resume")


def test_com_correcao_o_estado_do_lote_nao_muda(ab):
    ab()
    est, _, p = _lote(_fabrica({**BOM, "correcoes_obrigatorias": [ACHADO]}))
    assert est["estado"] == ponte.TERMINADO and p["situacao"] == revisor.COM_CORRECAO
    assert "1 correção obrigatória" in est["revisor"]["resumo"]


def test_item_nao_cumprido_conta_como_correcao(ab):
    ab()
    _, _, p = _lote(_fabrica({**BOM, "itens": [{"item": "1", "cumpriu": "nao", "motivo": "falta"}]}))
    assert p["situacao"] == revisor.COM_CORRECAO


@pytest.mark.parametrize("caso", ["erro", "is_error", "vazio", "sem_itens", "texto_solto"])
def test_sem_parecer_valido_nunca_parece_aprovado(ab, caso):
    ab()
    f = {"erro": _fabrica(erro=RuntimeError("caiu")), "is_error": _fabrica(is_error=True), "vazio": _fabrica(None),
         "sem_itens": _fabrica({**BOM, "itens": []}), "texto_solto": _fabrica(None, texto="Está tudo certo, sem correções.")}[caso]  # fmt: skip
    est, _, p = _lote(f)
    assert est["estado"] == ponte.TERMINADO and p["situacao"] == revisor.NAO_REVISOU and p["motivo"]
    assert "não quer dizer que está certo" in est["revisor"]["resumo"]


def test_parar_vale_para_o_revisor(ab):
    ab()
    est, _, p = _lote(_fabrica(parar=True))
    assert p["situacao"] == revisor.NAO_REVISOU and "Parar" in p["motivo"] and est["estado"] == ponte.TERMINADO


def test_tempo_maximo(ab, monkeypatch):
    ab()
    original = revisor.revisar
    monkeypatch.setattr(revisor, "revisar", lambda *a, **k: original(*a, **{**k, "tempo_maximo_s": 0.3}))
    _, _, p = _lote(_fabrica(trava=True))
    assert p["situacao"] == revisor.NAO_REVISOU and "tempo máximo" in p["motivo"]


def test_desligado_ausente_e_lote_que_nao_terminou(ab):
    ab("revisor: false\n")
    f = _fabrica()
    est, _, p = _lote(f)
    assert p is None and len(f.vistos) == 1 and est["revisor"] == {"ligado": False}


def test_lote_sem_bilhete_de_volta_nao_se_revisa(ab):
    ab()
    f = _fabrica(bilhete=False)
    est, _, p = _lote(f)
    assert est["estado"] != ponte.TERMINADO and p is None and len(f.vistos) == 1 and est["revisor"]["situacao"] == revisor.NAO_REVISOU


def test_sem_mudanca_de_codigo_nao_chama_o_modelo(ab):
    ab()
    f = _fabrica(codigo=None)
    _, _, p = _lote(f)
    assert len(f.vistos) == 1 and p["situacao"] == revisor.NAO_REVISOU and "nada a revisar" in p["motivo"]


def test_o_material(ab):
    raiz = ab()
    _, pasta, _ = _lote(_fabrica())
    m = pasta / "revisor" / "material"
    b, d, t = ((m / n).read_text(encoding="utf-8") for n in ("bilhete.md", "mudanca.diff", "testes.md"))
    assert "1. somar" in b and "feito" in b and "+a = 2" in d and "bridge-notes" not in d and "Isto não quer dizer que passou" in t
    assert _git(raiz, "status", "--porcelain", "codigo.py") == ""


def test_diff_grande_e_cortado_e_dito(ab, monkeypatch):
    ab()
    monkeypatch.setattr(revisor, "DIFF_MAXIMO", 200)
    _, pasta, p = _lote(_fabrica(codigo="x = 1\n" * 500))
    assert "só os primeiros 200" in p["avisos"][0] and "[CORTADO" in (pasta / "revisor/material/mudanca.diff").read_text(encoding="utf-8")


# ── só leitura ──


def test_a_sessao_nasce_so_com_leitura(ab):
    ab()
    f = _fabrica()
    _lote(f)
    o = f.vistos[1].opcoes
    assert o["tools"] == ["Read", "Glob", "Grep"] and o["permission_mode"] == "dontAsk" and o["setting_sources"] == [] and o["mcp_servers"] == {}


def _atalho(link: Path, alvo: Path) -> None:
    """Um link para fora do projeto: no Windows, uma junção (o link simbólico pede privilégio)."""
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(alvo), str(link))
    else:
        link.symlink_to(alvo)


@pytest.mark.parametrize(("nome", "entrada", "pode"), [
    ("Read", {"file_path": "codigo.py"}, True), ("Read", {"file_path": "{raiz}/codigo.py"}, True), ("Read", {"file_path": "{material}/bilhete.md"}, True),
    ("Grep", {"pattern": "x"}, True), ("Glob", {"pattern": "**/*.py"}, True), ("StructuredOutput", {}, True),
    ("Bash", {"command": "ls"}, False), ("Write", {"file_path": "codigo.py"}, False), ("Edit", {}, False), ("Task", {}, False), ("WebFetch", {}, False),
    ("mcp__x__y", {}, False), ("", {}, False), ("Read", {}, False), ("Read", {"file_path": "../fora.txt"}, False), ("Read", {"file_path": "/etc/passwd"}, False),
    ("Read", {"file_path": ".git/config"}, False), ("Read", {"file_path": ".env"}, False), ("Read", {"file_path": "conf/.env.local"}, False),
    ("Read", {"file_path": "chave.pem"}, False), ("Read", {"file_path": "atalho/x.txt"}, False), ("Grep", {"pattern": "x", "path": ".."}, False),
    ("Grep", {"pattern": "x", "glob": ".env"}, False), ("Glob", {"pattern": "../**"}, False), ("Glob", {"pattern": "/etc/*"}, False),
    ("Grep", {"pattern": "x", "output_mode": "content"}, False), ("Grep", {"pattern": "x", "output_mode": "content", "path": "codigo.py"}, True),
    ("Grep", {"pattern": "x", "output_mode": "content", "path": ".env"}, False), ("Read", {"file_path": "exec/1/eventos.jsonl"}, False),
    ("Read", {"file_path": "exec/1/revisor/material/bilhete.md"}, True), ("Glob", {"pattern": "C:\\Users\\*"}, False)])  # fmt: skip
def test_o_que_o_revisor_pode(tmp_path, nome, entrada, pode):
    raiz, fora = tmp_path / "r", tmp_path / "fora"
    material = raiz / "exec" / "1" / "revisor" / "material"
    for p in (material, fora):
        p.mkdir(parents=True)
    (raiz / "codigo.py").write_text("x", encoding="utf-8")
    (raiz / ".env").write_text("x", encoding="utf-8")
    _atalho(raiz / "atalho", fora)
    entrada = {k: v.replace("{raiz}", str(raiz)).replace("{material}", str(material)) for k, v in entrada.items()}
    assert (revisor.motivo_da_recusa(nome, entrada, raiz, material, raiz / "exec") is None) is pode


def test_o_gancho_nega_e_registra(ab):
    raiz = ab()
    r = ponte.entregar("x", lancador=lambda p: os.getpid())
    pasta = ponte.config().execucoes / r["id"]
    s = asyncio.run(revisor.gancho_so_leitura(pasta, raiz, raiz)({"tool_name": "Bash", "tool_input": {"command": "rm x"}}))
    assert s["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "Bash recusada" in (pasta / "eventos.jsonl").read_text(encoding="utf-8")


# ── o parecer ──


@pytest.mark.parametrize("ruim", [None, [], {}, {**BOM, "resumo": ""}, {**BOM, "sugestoes": "x"}, {**BOM, "correcoes_obrigatorias": [{**ACHADO, "linha": True}]},
                                  {**BOM, "correcoes_obrigatorias": [{**ACHADO, "linha": 0}]}, {**BOM, "correcoes_obrigatorias": [{**ACHADO, "arquivo": None}]},
                                  {**BOM, "itens": [{"item": "1", "cumpriu": "talvez", "motivo": "x"}]}, {**BOM, "sugestoes": [ACHADO] * 51}])  # fmt: skip
def test_parecer_que_nao_serve(ruim):
    with pytest.raises(ValueError):
        revisor.validar(ruim)


def test_parecer_pelo_texto_so_se_for_o_json_inteiro():
    j = json.dumps(BOM)
    assert revisor.parecer_da_resposta(None, j)["resumo"] and revisor.parecer_da_resposta(None, f"```json\n{j}\n```")["resumo"]
    with pytest.raises(ValueError):
        revisor.parecer_da_resposta(None, f"Aqui está: {j}")


@pytest.mark.parametrize(("nome", "entrada", "pode"), [
    ("Read", {"file_path": "{raiz_bs}\\codigo.py"}, True), ("Read", {"file_path": "{raiz_minuscula}\\codigo.py"}, True),
    ("Read", {"file_path": "sub\\..\\codigo.py"}, True), ("Read", {"file_path": "..\\fora\\x.txt"}, False),
    ("Read", {"file_path": "{fora_bs}\\x.txt"}, False), ("Read", {"file_path": "C:\\Windows\\win.ini"}, False),
    ("Read", {"file_path": ".GIT\\config"}, False), ("Read", {"file_path": "conf\\.ENV"}, False),
    ("Read", {"file_path": "{raiz_bs}\\exec\\1\\eventos.jsonl"}, False), ("Read", {"file_path": "exec\\1\\revisor\\instrucoes.md"}, False),
    ("Read", {"file_path": "{material_bs}\\bilhete.md"}, True), ("Grep", {"pattern": "x", "path": "{fora_bs}"}, False),
    ("Glob", {"pattern": "..\\**"}, False), ("Glob", {"pattern": "D:\\**"}, False), ("Glob", {"pattern": "\\\\servidor\\c$\\*"}, False)])  # fmt: skip
@pytest.mark.skipif(sys.platform != "win32", reason="caminhos do Windows")
def test_caminhos_do_windows(tmp_path, nome, entrada, pode):
    raiz, fora = tmp_path / "r", tmp_path / "fora"
    material = raiz / "exec" / "1" / "revisor" / "material"
    for p in (material, fora, raiz / "sub", raiz / "conf", raiz / ".git"):
        p.mkdir(parents=True)
    for p in (raiz / "codigo.py", raiz / "conf" / ".env", raiz / ".git" / "config", fora / "x.txt"):
        p.write_text("x", encoding="utf-8")
    troca = {"{raiz_bs}": str(raiz).replace("/", "\\"), "{raiz_minuscula}": str(raiz)[0].lower() + str(raiz)[1:],
             "{fora_bs}": str(fora), "{material_bs}": str(material)}  # fmt: skip
    for k, v in troca.items():
        entrada = {c: x.replace(k, v) for c, x in entrada.items()}
    assert (revisor.motivo_da_recusa(nome, entrada, raiz, material, raiz / "exec") is None) is pode


def test_as_instrucoes_vao_por_arquivo(ab):
    ab()
    f = _fabrica()
    _, pasta, _ = _lote(f)
    o = f.vistos[1].opcoes
    arq = Path(o["system_prompt"]["path"])
    assert o["system_prompt"]["type"] == "file" and arq == pasta / "revisor" / "instrucoes.md"
    assert str(pasta / "revisor" / "material") in arq.read_text(encoding="utf-8") and o["add_dirs"] == []
    assert o["output_format"]["schema"] == revisor.ESQUEMA


def test_na_continuacao_a_mudanca_conta_desde_o_comeco_do_lote(ab):
    raiz = ab()
    primeiro = _git(raiz, "rev-parse", "HEAD")
    r = ponte.entregar("execute", lancador=lambda p: os.getpid())
    origem = ponte.config().execucoes / r["id"]
    ponte.atualizar_estado(origem, commit_inicio=primeiro, estado=ponte.ESPERANDO)
    _commit(raiz, "outro.py", "b = 1\n", "item 1/2")
    segunda = ponte.config().execucoes / "continua"
    segunda.mkdir()
    ponte.gravar_json(segunda / "pedido.json", {"origem": origem.name})
    ponte.gravar_json(segunda / "estado.json", {"commit_inicio": _git(raiz, "rev-parse", "HEAD")})
    assert revisor.commit_do_comeco(segunda) == primeiro
    ponte.gravar_json(segunda / "pedido.json", {"origem": "nao-existe"})
    assert revisor.commit_do_comeco(segunda) != primeiro


def test_parar_no_revisor_cabe_no_prazo_da_acao_parar(ab):
    import time

    ab()
    t0 = time.monotonic()
    est, _, p = _lote(_fabrica(parar=True))
    assert p["situacao"] == revisor.NAO_REVISOU and est["estado"] == ponte.TERMINADO
    assert time.monotonic() - t0 < ponte.ESPERA_PARAR_S
    assert revisor.ESPERA_NUMEROS_S + revisor.ESPERA_DESLIGAR_S + revisor.INTERVALO_S < ponte.ESPERA_PARAR_S


def test_o_estado_do_lote_diz_onde_esta_o_parecer(ab):
    ab()
    est, pasta, _ = _lote(_fabrica())
    assert Path(est["revisor"]["parecer"]) == pasta / "revisor" / "parecer.json" and est["revisor"]["inicio"] and est["revisor"]["fim"]
    evs = [json.loads(x) for x in (pasta / "eventos.jsonl").read_text(encoding="utf-8").splitlines()]
    assert all(e.get("agente") == "revisor" for e in evs if e["tipo"] == "revisor")
    assert not (pasta / "revisor" / "eventos.jsonl").exists()


# ── o placar, o doctor e o andamento ──


def _placar(pasta):
    sys.path.insert(0, str(RAIZ / "tools-bridge" / "placar"))
    import placar

    return placar.montar_placar(pasta, ponte.config().raiz_projeto)


def test_o_placar_guarda_o_revisor_a_parte_do_custo_do_lote(ab):
    ab()
    est, pasta, _ = _lote(_fabrica({**BOM, "correcoes_obrigatorias": [ACHADO], "sugestoes": [ACHADO, ACHADO]}))
    pl = _placar(pasta)
    r = pl["revisor"]
    assert r["situacao"] == revisor.COM_CORRECAO and r["correcoes_obrigatorias"] == 1 and r["sugestoes"] == 2
    assert r["itens"] == 1 and r["itens_nao_cumpridos"] == 0 and r["nao_verificado"] == 1
    assert r["custo_usd"] == 0.42 and r["turnos"] == 7 and Path(r["parecer"]) == pasta / "revisor" / "parecer.json"
    assert pl["lote"]["custo_usd_equivalente"] == 0.0 and pl["lote"]["turnos"] == 1  # o do desenvolvedor, sem o revisor
    assert "revisor" in pl["fonte"]["revisor"]


def test_o_placar_sem_parecer_tem_contagens_nulas_e_sem_revisor_e_null(ab):
    raiz = ab()
    _, pasta, _ = _lote(_fabrica(None))
    r = _placar(pasta)["revisor"]
    assert r["situacao"] == revisor.NAO_REVISOU and r["motivo"] and r["correcoes_obrigatorias"] is None and r["sugestoes"] is None
    (raiz / "bridge.yaml").write_text((raiz / "bridge.yaml").read_text(encoding="utf-8").replace("revisor: true", "revisor: false"), encoding="utf-8")
    _, pasta2, _ = _lote(_fabrica())
    pl = _placar(pasta2)
    assert pl["revisor"] is None and pl["fonte"]["revisor"].startswith("revisor desligado")


def test_o_andamento_devolve_o_resumo_e_o_caminho_do_parecer(ab):
    ab()
    _, pasta, _ = _lote(_fabrica())
    r = ponte.resumo_andamento()["execucao"]["revisor"]
    assert r["ligado"] and r["situacao"] == revisor.SEM_CORRECAO and "nenhuma correção obrigatória" in r["resumo"]
    assert Path(r["parecer"]) == pasta / "revisor" / "parecer.json" and r["custo_usd"] == 0.42
    assert ponte.revisor_do_estado({}) is None and ponte.revisor_do_estado({"revisor": {"ligado": False}}) == {"ligado": False}


def test_o_andamento_mostra_o_revisor_lendo_com_o_lote_rodando(ab):
    ab()
    f = _fabrica(trava=True)
    vistos = {}
    original = revisor._conversar

    async def espiar(pasta, *a, **k):
        tarefa = asyncio.ensure_future(original(pasta, *a, **k))
        await asyncio.sleep(0.3)
        vistos["andamento"] = ponte.resumo_andamento()["execucao"]
        (pasta / ponte.ARQUIVO_PARAR).write_text("x")
        return await tarefa

    revisor._conversar = espiar
    try:
        est, _, _ = _lote(f)
    finally:
        revisor._conversar = original
    a = vistos["andamento"]
    assert a["estado"] == ponte.RODANDO and a["revisor"]["situacao"] == revisor.REVISANDO and "lendo" in a["revisor"]["resumo"]
    assert est["estado"] == ponte.TERMINADO


@pytest.mark.parametrize(("linha", "nivel", "trecho"), [
    ("revisor: true\n", "ok", "revisor ligado (true)"), ("revisor: false\n", "ok", "revisor desligado (false)"),
    ("", "ok", "campo revisor ausente"), ("revisor: talvez\n", "aviso", "revisor inválido")])  # fmt: skip
def test_o_doctor_diz_se_o_revisor_esta_ligado(ab, linha, nivel, trecho):
    import diagnostico

    ab(linha)
    c = diagnostico.conferir_revisor(ponte.config())
    assert len(c) == 1 and trecho in c[0].texto and c[0].nivel == getattr(diagnostico, nivel.upper())


def test_bilhete_que_chega_a_fila_enquanto_o_revisor_le_fica_marcado_na_hora(ab, monkeypatch):
    """A marca que separa "a fila parou" de "aguardando" é gravada também com o revisor lendo: se o executor cair
    nessa fase, o estado.json já diz que havia bilhete esperando durante o lote."""
    ab()
    monkeypatch.setattr(executor, "INTERVALO_PARAR_S", 0.05)
    f = _fabrica(trava=True)
    vistos = {}
    original = revisor._conversar

    async def espiar(pasta, *a, **k):
        tarefa = asyncio.ensure_future(original(pasta, *a, **k))
        await asyncio.sleep(0.2)
        arq = ponte.config().notas / "fila" / "1-lote-2.md"
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text("bilhete esperando", encoding="utf-8")
        await asyncio.sleep(0.4)
        est = ponte.ler_json(pasta / "estado.json")
        vistos["revisor"] = (est.get("revisor") or {}).get("situacao")
        vistos["marca"] = est.get("fila_vista")
        (pasta / ponte.ARQUIVO_PARAR).write_text("x")
        return await tarefa

    revisor._conversar = espiar
    try:
        _lote(f)
    finally:
        revisor._conversar = original
    assert vistos["revisor"] == revisor.REVISANDO, vistos  # ainda lendo
    assert vistos["marca"] and vistos["marca"]["bilhetes"] == ["1-lote-2.md"], vistos
