"""O tester dentro do lote: o executor sobe o tester, o recado da falha chega pelo gancho da parada, o texto
do começo muda com o campo e o lote só fecha com o último commit de código passando. Cliente falso (sem
custo) que faz commits num auto-bridge temporário com git; o tester roda de verdade, como processo."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "ponte"))
sys.path.insert(0, str(RAIZ / "tools-bridge" / "tester"))

import configuracao  # noqa: E402
import executor  # noqa: E402
import ponte  # noqa: E402
import tester  # noqa: E402

PY = f'"{sys.executable}"'

PONTE_MD = """\
# Ponte

🟪 BILHETE · Claude do chat → Claude Code
Fase: 1 · Lote: 1

1. item
FIM DO BILHETE
"""

ANDAMENTO = """\
# Andamento

## Itens do lote atual (Fase 1 · Lote 1)

- [ ] 1/2 · Primeiro
- [ ] 2/2 · Segundo
"""

PARTE = """\
import sys, time, pathlib
time.sleep(float(sys.argv[2]) if len(sys.argv) > 2 else 0)
if pathlib.Path("codigo.txt").read_text().strip() == "ruim" and sys.argv[1] == "um":
    print("FAILED tests/test_um.py::test_soma - assert 1 == 2")
    print("1 failed, 3 passed in 0.10s")
    sys.exit(1)
print("4 passed in 0.10s")
"""


def _git(raiz: Path, *args: str) -> str:
    amb = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}  # fmt: skip
    return subprocess.run(["git", *args], cwd=raiz, env=amb, capture_output=True, text=True, check=True).stdout.strip()


def _commit(raiz: Path, arquivo: str, texto: str, msg: str) -> str:
    (raiz / arquivo).write_text(texto, encoding="utf-8")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", msg)
    return _git(raiz, "rev-parse", "HEAD")


def _bridge_yaml(raiz: Path, extra: str) -> Path:
    arq = raiz / "bridge.yaml"
    arq.write_text('projeto:\n  nome: "t"\n  pasta: "."\nmcp:\n  servidor: "ponte-t"\n  prefixo_tools: "pt_"\n' + extra,
                   encoding="utf-8")  # fmt: skip
    return arq


LIGADO = f"tester: true\nexecucao:\n  partes_testes: ['{PY} parte.py um', '{PY} parte.py dois']\n  partes_juntas: 2\n  timeout_testes_s: 60\n"


@pytest.fixture()
def ab(tmp_path, monkeypatch):
    """Um auto-bridge temporário com git (pasta "."), as notas e as partes; a ponte usa esta configuração."""
    raiz = tmp_path / "ab com espaço"
    (raiz / "bridge-notes").mkdir(parents=True)
    (raiz / "bridge-notes" / "ponte.md").write_text(PONTE_MD, encoding="utf-8")
    (raiz / "bridge-notes" / "andamento.md").write_text(ANDAMENTO, encoding="utf-8")
    (raiz / "parte.py").write_text(PARTE, encoding="utf-8")
    (raiz / "codigo.txt").write_text("bom\n", encoding="utf-8")
    (raiz / ".gitignore").write_text("bridge-notes/execucoes/\n", encoding="utf-8")
    _git(raiz, "init", "-q", "-b", "main")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", "começo")

    def configurar(extra: str = LIGADO) -> Path:
        arq = _bridge_yaml(raiz, extra)
        _git(raiz, "add", "-A")
        _git(raiz, "commit", "-q", "-m", "bridge.yaml")
        monkeypatch.setenv(configuracao.VARIAVEL, str(arq))
        monkeypatch.setattr(ponte, "_config", configuracao.carregar(arq))
        return raiz

    monkeypatch.setattr(ponte, "abrir_janela", lambda *_: None)
    monkeypatch.setattr(ponte, "abrir_pagina", lambda *a, **k: "http://127.0.0.1:1/ (teste)")
    monkeypatch.setattr(executor, "abrir_contador", lambda pasta: None)
    monkeypatch.setattr(executor, "INTERVALO_TESTER_S", 0.2)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return configurar


class Desenvolvedor(executor.ClienteFalso):
    """Roteiro: ("commit", arquivo, texto, msg); ("ferramenta",) chama o gancho como o SDK; ("recado", trecho)
    chama o gancho até um recado com o trecho (até 60 s); ("veredicto",) espera o tester dar o veredicto do
    HEAD; ("chamar", f) chama f; ("item", k); ("bilhete",) grava a volta; ("agora",) pede a parada já e espera a
    interrupção."""

    roteiro: list = []
    recados: list = []
    pedidos: list = []

    async def query(self, texto):
        self.pedido = texto
        type(self).pedidos.append(texto)

    async def _gancho(self) -> str:
        entrada = {"hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {}, "tool_use_id": "t", "session_id": "s"}
        r = await self.opcoes["hooks"]["PostToolUse"][0](entrada, "t", {"signal": None})
        texto = (r or {}).get("hookSpecificOutput", {}).get("additionalContext") or ""
        if texto:
            type(self).recados.append(texto)
        return texto

    async def receive_response(self):
        sessao = self.opcoes.get("resume") or "sessao-falsa"
        yield executor.SystemMessage({"session_id": sessao, "model": "modelo-falso", "tools": [], "mcp_servers": []})
        cfg = ponte.config()
        raiz = cfg.raiz_auto_bridge
        pasta = ponte.ultima_execucao()
        for passo in self.roteiro:
            if passo[0] == "commit":
                _commit(raiz, *passo[1:])
            elif passo[0] == "ferramenta":
                await self._gancho()
            elif passo[0] == "recado":
                fim = time.monotonic() + 60
                while time.monotonic() < fim and passo[1] not in await self._gancho():
                    await asyncio.sleep(0.2)
            elif passo[0] == "veredicto":
                h = _git(raiz, "rev-parse", "HEAD")
                fim = time.monotonic() + 60
                while time.monotonic() < fim:
                    est = tester.ler_json(pasta / "tester.json")
                    if any(c["commit"] == h and c.get("veredicto") for c in est.get("commits", [])):
                        break
                    await asyncio.sleep(0.2)
            elif passo[0] == "chamar":  # algo de fora durante o lote (ex.: a aba Configurações salvando)
                passo[1]()
            elif passo[0] == "item":
                arq = raiz / "bridge-notes" / "andamento.md"
                arq.write_text(arq.read_text(encoding="utf-8").replace(f"- [ ] {passo[1]}/2", f"- [x] {passo[1]}/2"), encoding="utf-8")
            elif passo[0] == "bilhete":
                with cfg.ponte_md.open("a", encoding="utf-8") as f:
                    f.write(f"\n---\n\n{ponte.CABECALHO_VOLTA}\nFase: 1 · Lote: 1\n\nfeito\n")
            elif passo[0] == "agora":
                ponte.pedir_parada_agora(pasta.name)
                fim = asyncio.get_running_loop().time() + 20
                while not self.interrompido and asyncio.get_running_loop().time() < fim:
                    await asyncio.sleep(0.05)
                if self.interrompido:
                    return
        yield executor.ResultMessage("fim do turno", sessao)


def _lote(roteiro: list, resume: bool = False) -> tuple[dict, Path]:
    class Cliente(Desenvolvedor):
        pass

    Cliente.roteiro, Cliente.recados, Cliente.pedidos = roteiro, [], []
    r = ponte.entregar("execute o lote", lancador=lambda p: os.getpid())
    pasta = ponte.config().execucoes / r["id"]
    if resume:
        pedido = ponte.ler_json(pasta / "pedido.json")
        ponte.gravar_json(pasta / "pedido.json", {**pedido, "resume": "sessao-antiga"})
    est = asyncio.run(executor.executar(pasta, Cliente))
    _lote.cliente = Cliente
    return est, pasta


def _sem_copias(raiz: Path) -> bool:
    return tester.copias_registradas(raiz) == []


def test_passa_e_o_lote_fecha_terminado(ab):
    raiz = ab()
    est, pasta = _lote([("commit", "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 1/2: um"), ("item", 1), ("item", 2),
                        ("veredicto",), ("bilhete",)])  # fmt: skip
    assert est["estado"] == ponte.TERMINADO and est["tester_veredicto"] == "passou"
    assert "passou no tester" in est["tester_fechamento"] and est["tester"]["ligado"] is True
    t = tester.ler_json(pasta / "tester.json")
    assert t["fim"] and t["encerrado_por"] == "fim do lote" and _sem_copias(raiz)
    pedido = _lote.cliente.pedidos[0]
    assert executor.TEXTO_TESTER_LIGADO.split("{")[0] in pedido and "tester.py --esperar" in pedido
    assert pedido.endswith(executor.LEMBRETE_PORTUGUES)
    tipos = [e["tipo"] for e in ponte.ler_eventos(pasta, ultimos=80)]
    assert "tester" in tipos and "recado_tester" not in tipos


def test_falha_avisa_uma_vez_corrige_e_fecha(ab):
    raiz = ab()
    est, pasta = _lote([("commit", "codigo.txt", "ruim\n", "Fase 1 · Lote 1 · item 1/2: quebra"), ("recado", "achou falha"),
                        ("ferramenta",), ("ferramenta",),
                        ("commit", "codigo.txt", "bom\n", "Fase 1 · Lote 1 · item 1/2: corrige"), ("item", 1), ("item", 2),
                        ("veredicto",), ("bilhete",)])  # fmt: skip
    recados = _lote.cliente.recados
    assert len(recados) == 1  # uma vez por falha
    r = recados[0]
    assert "da tarefa 1/2" in r and "parte 1" in r and "tests/test_um.py::test_soma" in r and "parte1.txt" in r
    assert "Corrija antes de começar outra tarefa" in r
    assert est["estado"] == ponte.TERMINADO and est["tester_veredicto"] == "passou" and _sem_copias(raiz)


def test_falha_e_nao_corrige_o_lote_espera_resposta(ab):
    raiz = ab()
    est, pasta = _lote([("commit", "codigo.txt", "ruim\n", "Fase 1 · Lote 1 · item 1/2: quebra"), ("recado", "achou falha"),
                        ("item", 1), ("item", 2), ("bilhete",)])  # fmt: skip
    assert est["estado"] == ponte.ESPERANDO and "falhou no tester" in est["motivo"] and "parte 1" in est["motivo"]
    assert est["tester_veredicto"] == "falhou" and _sem_copias(raiz)


def test_tester_que_nao_rodou_avisa_e_o_lote_fecha_como_antes(ab):
    raiz = ab("tester: true\nexecucao:\n  timeout_testes_s: 60\n")  # sem comando de testes
    est, pasta = _lote([("recado", "o tester não testou"), ("ferramenta",), ("commit", "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 1/2: um"),
                        ("item", 1), ("item", 2), ("bilhete",)])  # fmt: skip
    recados = _lote.cliente.recados
    assert len(recados) == 1 and "o tester não testou" in recados[0] and "não quer dizer que passou" in recados[0]
    assert est["estado"] == ponte.TERMINADO and "não rodou" in est["tester_fechamento"]
    assert tester.ler_json(pasta / "tester.json")["situacao"] == tester.SEM_TESTES and _sem_copias(raiz)


def test_parar_no_meio_encerra_o_tester_e_tira_a_copia(ab):
    raiz = ab(f"tester: true\nexecucao:\n  partes_testes: ['{PY} parte.py um 60']\n  timeout_testes_s: 120\n")
    est, pasta = _lote([("commit", "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 1/2: um"), ("ferramenta",), ("agora",)])
    assert est["estado"] == ponte.PARADO
    t = tester.ler_json(pasta / "tester.json")
    assert t["fim"] and t["situacao"] in (tester.ENCERRADO, tester.ESPERANDO_COMMIT) and _sem_copias(raiz)



def test_continuacao_comeca_pelo_commit_atual(ab):
    raiz = ab()
    h = _git(raiz, "rev-parse", "HEAD")
    est, pasta = _lote([("veredicto",), ("item", 1), ("item", 2), ("bilhete",)], resume=True)
    t = tester.ler_json(pasta / "tester.json")
    assert t["commits"][0]["commit"] == h and est["estado"] == ponte.TERMINADO and est["tester_veredicto"] == "passou"


def test_desligado_nada_muda(ab):
    raiz = ab("tester: false\nexecucao:\n  comando_testes: 'x'\n")
    est, pasta = _lote([("ferramenta",), ("commit", "codigo.txt", "ruim\n", "Fase 1 · Lote 1 · item 1/2: x"), ("item", 1),
                        ("item", 2), ("bilhete",)])  # fmt: skip
    assert est["estado"] == ponte.TERMINADO and not (pasta / "tester.json").exists() and "tester_fechamento" not in est
    assert executor.TEXTO_TESTER_LIGADO.split("{")[0] not in _lote.cliente.pedidos[0]


def test_bilhete_que_chega_a_fila_na_espera_do_veredicto_fica_marcado_na_hora(ab, monkeypatch):
    """A marca da fila também na espera do veredicto do tester, que prende o laço do executor: o bilhete chega
    nessa espera, e a marca está no estado.json antes de o veredicto sair."""
    raiz = ab()
    vistos: dict = {"voltas": 0}

    class Espia:
        def __getattr__(self, nome):
            return getattr(tester, nome)

        def ler_json(self, arq):
            real = tester.ler_json(arq)
            pasta = Path(arq).parent
            if Path(arq).name != "tester.json" or "tester_fechando" not in ponte.ler_json(pasta / "estado.json"):
                return real
            vistos["voltas"] += 1
            if vistos["voltas"] == 1:  # já na espera do veredicto: chega um bilhete à fila
                (raiz / "bridge-notes" / "fila").mkdir(exist_ok=True)
                (raiz / "bridge-notes" / "fila" / "1-lote-2.md").write_text("bilhete esperando", encoding="utf-8")
            if vistos["voltas"] <= 2:  # duas voltas sem veredicto, e na segunda a marca já tem de estar lá
                if vistos["voltas"] == 2:
                    vistos["marca"] = ponte.ler_json(pasta / "estado.json").get("fila_vista")
                return {**real, "commits": [], "fim": None}
            return real

    espia = Espia()
    monkeypatch.setattr(executor, "_modulo_tester", lambda: espia)
    # o veredicto antes do bilhete (como no test_passa_e_o_lote_fecha_terminado): sem ele, a primeira leitura de verdade
    # do tester.json (a 3ª volta, depois das duas forçadas) podia vir antes de o tester, um processo filho, gravá-lo, e
    # sob carga a Sprint de teste fechava como "não rodou" (visto em 30/12/2026, com a máquina em 85% de CPU)
    est, pasta = _lote([("commit", "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 1/2: um"), ("item", 1), ("item", 2),
                        ("veredicto",), ("bilhete",)])  # fmt: skip
    assert vistos["voltas"] >= 3 and est["tester_veredicto"] == "passou", (vistos, est.get("tester_fechamento"))
    assert vistos["marca"] and vistos["marca"]["bilhetes"] == ["1-lote-2.md"], vistos


# ── o recado das partes mudadas ─────────────────────────────────────────────


def test_recado_das_partes_mudadas_uma_vez_por_commit(ab, tmp_path):
    ab()
    pasta = tmp_path / "exec"
    pasta.mkdir()
    pm = {"commit": "a1b2c3d4e5", "curto": "a1b2c3d", "entraram": ["pytest tests/c"], "sairam": [],
          "texto": "o commit a1b2c3d mudou as partes do tester no bridge.yaml (entraram 1: pytest tests/c): este lote "
                   "segue com as 2 partes do começo; as novas valem no próximo lote"}  # fmt: skip
    tester.gravar_json(pasta / "tester.json", {"situacao": "testando", "commits": [], "partes_mudadas": pm})
    sinal: dict = {}
    r = executor.recados_do_tester(pasta, sinal)
    assert r == [f"Recado da ponte: {pm['texto']}. Nada muda nesta Sprint; se a mudança foi de propósito, diga no bilhete de volta."]
    assert executor.recados_do_tester(pasta, sinal) == []
    eventos = (pasta / "eventos.jsonl").read_text(encoding="utf-8")
    assert "partes mudadas no commit a1b2c3d: recado entregue" in eventos


def test_um_recado_por_mudanca_das_partes_nos_commits_seguidos(ab, tmp_path):
    raiz = ab()
    arq = raiz / "bridge.yaml"
    um, dois = f"{PY} parte.py um", f"{PY} parte.py dois"
    cfg = tester.Config(ligado=True, partes=[um, dois], partes_juntas=2, preparo=None, timeout_s=60)
    pasta = tmp_path / "exec"
    t = tester.Tester(raiz, pasta, cfg, notas="bridge-notes", arquivo_config=arq)
    sinal: dict = {}

    def partes(*p: str) -> str:
        return arq.read_text(encoding="utf-8").split("tester: true")[0] + (
            "tester: true\nexecucao:\n  partes_testes:\n" + "".join(f"    - '{x}'\n" for x in p) + "  partes_juntas: 2\n")

    antes = _git(raiz, "rev-parse", "HEAD")
    x = _commit(raiz, "bridge.yaml", partes(um, f"{PY} parte.py tres"), "Fase 1 · Lote 1 · item 1/1: x")
    t.conferir_partes(x, antes)
    r = executor.recados_do_tester(pasta, sinal)
    assert len(r) == 1 and f"o commit {x[:7]} mudou as partes" in r[0]
    anterior = x
    for k in ("y", "z"):  # Y e Z não tocam no bridge.yaml: nenhum recado a mais
        c = _commit(raiz, "codigo.txt", f"{k}\n", f"Fase 1 · Lote 1 · item 1/1: {k}")
        t.conferir_partes(c, anterior)
        anterior = c
        assert executor.recados_do_tester(pasta, sinal) == []
    w = _commit(raiz, "bridge.yaml", partes(um, f"{PY} parte.py quatro"), "Fase 1 · Lote 1 · item 1/1: w")
    t.conferir_partes(w, anterior)
    r = executor.recados_do_tester(pasta, sinal)
    assert len(r) == 1 and f"o commit {w[:7]} mudou as partes" in r[0] and "parte.py quatro" in r[0]
    assert executor.recados_do_tester(pasta, sinal) == []
    eventos = (pasta / "eventos.jsonl").read_text(encoding="utf-8")
    assert eventos.count("partes mudadas no commit") == 2


# ── a aba Configurações durante o lote ──────────────────────────────────────


def test_ajudantes_salvos_no_meio_da_sprint_valem_na_proxima_e_a_autonomia_na_hora(ab, monkeypatch):
    """A aba Configurações desliga o Tester e o Revisor e liga a Autonomia com a Sprint rodando: a Sprint termina
    como começou (o tester dá o veredicto, o revisor é chamado ligado), a Autonomia já vale na consulta seguinte, e a
    próxima Sprint lê os dois desligados."""
    sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))
    import ajustes

    raiz = ab(LIGADO + "revisor: true\nfila: false\nautonomia: false\n")
    arq = raiz / "bridge.yaml"
    revisor_visto: list = []

    async def revisar(pasta, cfg_revisor, final, fabrica):
        revisor_visto.append(bool(cfg_revisor and cfg_revisor.ligado))

    monkeypatch.setattr(executor, "revisar_o_lote", revisar)
    # a pasta temporária é funda e o nome do backup leva o caminho inteiro: aqui, o backup vai para um nome curto
    monkeypatch.setattr(ajustes, "_backup", lambda a, dados: (raiz.parent / "bk.yaml", (raiz.parent / "bk.yaml").write_bytes(dados))[0])
    autonomia_no_meio: list = []

    def salvar_pela_aba():
        sha = ajustes.ler(arq)["sha256"]
        ajustes.gravar(arq, {"sha256": sha, "tester": False, "revisor": False, "fila": False, "autonomia": True})
        autonomia_no_meio.append(configuracao.autonomia(arq))

    est, pasta = _lote([("commit", "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 1/2: um"), ("chamar", salvar_pela_aba),
                        ("item", 1), ("item", 2), ("veredicto",), ("bilhete",)])  # fmt: skip
    assert autonomia_no_meio == [(True, None)], est.get("erro")  # a Autonomia, na hora
    assert est["estado"] == ponte.TERMINADO and est["tester"]["ligado"] is True and est["tester_veredicto"] == "passou"
    assert revisor_visto == [True]  # a Sprint rodando termina como começou
    assert ponte.ler_json(pasta / "estado.json")["revisor"] == {"ligado": True}
    import revisor as modulo_revisor

    assert tester.ler_config(arq).ligado is False and modulo_revisor.ler_config(arq).ligado is False  # a próxima lê assim


# ── suite_completa: no_fim ──────────────────────────────────────

NO_FIM = (f"tester: true\nexecucao:\n  partes_testes: ['{PY} parte.py um', '{PY} parte.py dois']\n  partes_juntas: 2\n"
          f"  timeout_testes_s: 60\n  suite_completa: no_fim\n  partes_rapidas: ['{PY} parte.py dois']\n")


def test_no_fim_o_fechamento_pede_a_suite_e_so_ela_fecha(ab):
    raiz = ab(NO_FIM)
    est, pasta = _lote([("commit", "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 1/2: um"), ("item", 1), ("item", 2),
                        ("bilhete",)])  # fmt: skip
    assert est["estado"] == ponte.TERMINADO and est["tester_veredicto"] == "passou", est.get("tester_fechamento")
    assert "da suíte inteira" in est["tester_fechamento"] and est["tester"]["suite_completa"] == "no_fim"
    t = tester.ler_json(pasta / "tester.json")
    h = _git(raiz, "rev-parse", "HEAD")
    suite = tester.suite_do_commit(t, h)
    assert suite and suite["origem"] == tester.ORIGEM_FECHAMENTO and len(suite["partes"]) == 2 and suite["veredicto"] == "passou"
    assert [c["tipo"] for c in t["commits"]][-1] == tester.SUITE and _sem_copias(raiz)
    pedido = _lote.cliente.pedidos[0]
    assert "suite_completa: no_fim" in pedido and "1 partes rápidas" in pedido and "tester.py suite" in pedido
    assert executor.TEXTO_TESTER_LIGADO.split("{")[0] in pedido


def test_no_fim_falha_rapida_no_fim_nao_fecha_e_nao_pede_a_suite(ab):
    raiz = ab(NO_FIM.replace("partes_rapidas: ['" + f"{PY} parte.py dois" + "']", "partes_rapidas: ['" + f"{PY} parte.py um" + "']"))
    est, pasta = _lote([("commit", "codigo.txt", "ruim\n", "Fase 1 · Lote 1 · item 1/2: quebra"), ("recado", "achou falha"),
                        ("item", 1), ("item", 2), ("bilhete",)])  # fmt: skip
    assert est["estado"] == ponte.ESPERANDO and est["tester_veredicto"] == "falhou" and "parte 1" in est["motivo"]
    assert not (pasta / tester.ARQUIVO_PEDIDOS).exists() and _sem_copias(raiz)


def test_no_fim_sem_partes_rapidas_o_texto_diz_que_o_meio_nao_se_testa_e_o_fim_testa(ab):
    raiz = ab(NO_FIM.replace(f"  partes_rapidas: ['{PY} parte.py dois']\n", ""))
    est, pasta = _lote([("commit", "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 1/2: um"), ("item", 1), ("item", 2),
                        ("bilhete",)])  # fmt: skip
    assert "os commits do meio não são testados" in _lote.cliente.pedidos[0]
    assert est["estado"] == ponte.TERMINADO and est["tester_veredicto"] == "passou"
    t = tester.ler_json(pasta / "tester.json")
    assert [c.get("resultado") for c in t["commits"]][0] == tester.NAO_TESTADO


def test_de_fabrica_o_texto_diz_como_testar_de_novo_o_mesmo_commit(ab):
    ab()
    est, pasta = _lote([("commit", "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 1/2: um"), ("item", 1), ("item", 2),
                        ("veredicto",), ("bilhete",)])  # fmt: skip
    pedido = _lote.cliente.pedidos[0]
    assert executor.TEXTO_TESTER_PEDIR.split("{")[0] in pedido and "tester.py suite" in pedido and "no_fim" not in pedido
    assert est["tester"]["suite_completa"] == "a_cada_commit"


def _matar_tester():
    pasta = ponte.ultima_execucao()
    fim = time.monotonic() + 30
    while not (pasta / "tester.json").exists() and time.monotonic() < fim:
        time.sleep(0.1)
    proc = executor._TESTERS[str(pasta)]
    ponte.encerrar_arvore(proc.pid)
    proc.wait(30)


def test_tester_que_morre_no_meio_nao_fecha_terminado(ab):
    raiz = ab(NO_FIM)
    est, pasta = _lote([("commit", "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 1/2: um"), ("chamar", _matar_tester),
                        ("item", 1), ("item", 2), ("bilhete",)])  # fmt: skip
    assert est["estado"] == ponte.ESPERANDO and est["tester_veredicto"] == "sem_veredicto", est.get("tester_fechamento")
    assert "parou no meio" in est["tester_fechamento"]


def test_no_fim_continuacao_depois_de_queda_fecha_com_a_suite(ab):
    raiz = ab(NO_FIM)
    h = _git(raiz, "rev-parse", "HEAD")
    est, pasta = _lote([("item", 1), ("item", 2), ("bilhete",)], resume=True)
    t = tester.ler_json(pasta / "tester.json")
    assert t["commits"][0]["commit"] == h and t["commits"][0]["tipo"] == tester.RAPIDAS
    assert est["estado"] == ponte.TERMINADO and est["tester_veredicto"] == "passou"
    assert tester.suite_do_commit(t, h)["origem"] == tester.ORIGEM_FECHAMENTO


def test_no_fim_commit_depois_do_pedido_a_suite_e_a_do_ultimo_commit(ab):
    raiz = ab(NO_FIM.replace("parte.py um'", "parte.py um 2'"))

    def pedir():
        tester.pedir_suite(ponte.ultima_execucao(), tester.ORIGEM_DESENVOLVEDOR, None)

    est, pasta = _lote([("commit", "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 1/2: um"), ("chamar", pedir),
                        ("commit", "codigo.txt", "bom  \n", "Fase 1 · Lote 1 · item 2/2: dois"), ("item", 1), ("item", 2),
                        ("bilhete",)])  # fmt: skip
    h = _git(raiz, "rev-parse", "HEAD")
    t = tester.ler_json(pasta / "tester.json")
    assert est["estado"] == ponte.TERMINADO and est["tester_veredicto"] == "passou", est.get("tester_fechamento")
    assert tester.suite_do_commit(t, h)["veredicto"] == "passou" and h[:7] in est["tester_fechamento"]


def _volta_nova():
    with ponte.config().ponte_md.open("a", encoding="utf-8") as f:
        f.write(f"\n---\n\n{ponte.CABECALHO_VOLTA}\nFase: 1 · Lote: 1\n\nfeito de novo\n")


def test_no_fim_o_fechamento_aproveita_o_mesmo_codigo_de_outra_sprint_e_diz(ab):
    raiz = ab(NO_FIM)
    est1, pasta1 = _lote([("commit", "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 1/2: um"), ("item", 1), ("item", 2),
                          ("bilhete",)])  # fmt: skip
    assert est1["tester_veredicto"] == "passou"
    a = _git(raiz, "rev-parse", "HEAD")
    with ponte.config().ponte_md.open("a", encoding="utf-8") as f:  # o bilhete da Sprint seguinte
        f.write("\n---\n\n" + PONTE_MD.split("# Ponte\n")[1])
    _commit(raiz, "codigo.txt", "bom  \n", "um commit de código fora das Sprints")  # a Sprint 2 começa noutro código
    est2, pasta2 = _lote([("commit", "codigo.txt", "bom \n", "Fase 1 · Lote 1 · item 1/2: volta ao código que passou"),
                          ("chamar", _volta_nova)])  # fmt: skip
    assert est2.get("tester_veredicto") == "passou", {k: est2.get(k) for k in ("estado", "motivo", "tester_fechamento")}
    assert "aproveitado" in est2["tester_fechamento"] and pasta1.name in est2["tester_fechamento"]
    assert "nada rodou de novo" in est2["tester_fechamento"]
    t = tester.ler_json(pasta2 / "tester.json")
    assert t["commits"][-1]["aproveitado"]["commit"] in {a, *[c["commit"] for c in tester.ler_json(pasta1 / "tester.json")["commits"]]}
