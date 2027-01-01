"""atualizar.py, o processo que corre a lista da aba Update, e as ações "atualizar" e "reiniciar" do observa (Sprint 50).

Nada de verdade: o sistema (git, update.ps1, start.ps1, Claude Desktop, as Sprints) é um de mentira, que só anota o
que pediram e responde como o de verdade responderia. Nenhum processo começa, nada fecha nem abre."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))

import atualizacao as at  # noqa: E402
import atualizar  # noqa: E402
import observa  # noqa: E402
from test_atualizacao import _pede, projeto, srv  # noqa: E402, F401  (as mesmas fixtures)

YAML = 'versao_metodo: 0.7.0\r\nprojeto:\r\n  nome: Exemplo\r\n  pasta: ".."\r\n'


def _linha(chave, situacao, detalhe="", acao="", **extra):
    return {"hora": "2026-12-31T10:00:00-03:00", "chave": chave, "situacao": situacao, "detalhe": detalhe, "acao": acao, **extra}


def _do_update_feliz():
    linhas = []
    for c in atualizar.DO_UPDATE:
        linhas.append(_linha(c, "rodando"))
        det = {"backup": r"C:\p\auto-bridge\x_backup\update\20261231-100000\ ", "commit": 'abc1234 "auto-bridge: ..." no branch x'}.get(c, "")
        linhas.append(_linha(c, "feito", det.strip()))
    return linhas + [_linha("fim", "ATUALIZAÇÃO PRONTA")]


class Desktop:
    def __init__(self, sis):
        self.sis = sis

    def fechar(self):
        self.sis.feito.append("fechar")
        return self.sis.fechar

    def abrir(self):
        self.sis.feito.append("abrir")
        return {"estado": "aberto"}

    def esperar_ponte(self, copia, desde):
        self.sis.feito.append("ponte")
        return self.sis.ponte


class Sis(atualizar.Sistema):
    """O sistema de mentira: `conferir` são as linhas do -SoConferir (uma lista por chamada), `atualizar` as do -Sim."""

    def __init__(self, copia, modelo):
        self.copia, self.modelo, self.feito, self.comandos = copia, modelo, [], []
        self.lista_sprints = [[], []]  # a do começo e a de logo antes de fechar
        self.conferir = [[_linha("fim", "SÓ CONFERI: nada foi mudado")]]
        self.atualizar = _do_update_feliz()
        self.codigo_sim = 0
        self.instalacao = {"commit": "abc1234", "versao_depois": "0.8.0", "instrucoes_mudaram": True, "campos_novos": ["tester"]}
        self.fechar = {"estado": "fechado", "fechados": 7}
        self.ponte = {"estado": "respondeu", "nota": "na 0.8.0"}
        self.andamentos = []  # o andamento.json a cada passo do -Sim (para ver que grava na hora)

    def sprints(self, copia):
        return self.lista_sprints.pop(0) if self.lista_sprints else []

    def existe(self, pasta):
        return Path(pasta).exists()

    def desktop(self):
        return Desktop(self)

    def rodar(self, comando, pasta, saida, *, limite_s, ambiente=None, a_cada=None):
        self.comandos.append(comando)
        if comando[0] == "git":
            return 0, "abc9999\n" if "rev-parse" in comando else ""
        alvo = comando[comando.index("-File") + 1] if "-File" in comando else ""
        if alvo.endswith("start.ps1"):
            self.feito.append("start " + " ".join(comando[comando.index("-File") + 2:]))
            assert ambiente == {"AUTO_BRIDGE_FORA_DO_GRUPO": "1", "AUTO_BRIDGE_SEM_PEDIDO_ADMIN": "1"}
            return 0, "observa de pé\n"
        assert alvo == str(self.modelo / "update.ps1") and comando[comando.index("-Projeto") + 1] == str(self.copia.parent)
        arq = Path(comando[comando.index("-Andamento") + 1])
        linhas = self.conferir.pop(0) if "-SoConferir" in comando else self.atualizar
        with open(arq, "a", encoding="utf-8") as f:
            for x in linhas:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
                f.flush()
                if a_cada:
                    a_cada()
                    self.andamentos.append(json.loads((self.copia / atualizar.PASTA_DO_ESTADO / atualizar.ARQ_ANDAMENTO).read_text(encoding="utf-8")))
        if "-Sim" in comando:
            if self.codigo_sim == 0:
                (self.copia / "bridge-notes" / "instalacao.json").write_text(json.dumps(self.instalacao), encoding="utf-8")
            return self.codigo_sim, linhas[-1]["situacao"] if linhas else ""
        return 0, linhas[-1]["situacao"] if linhas else ""


@pytest.fixture()
def caso(tmp_path):
    copia = tmp_path / "projeto" / "auto-bridge"
    modelo = tmp_path / "modelo"
    (copia / "bridge-notes").mkdir(parents=True)
    (modelo / ".git").mkdir(parents=True)
    (copia / "bridge.yaml").write_text(YAML, encoding="utf-8")
    (modelo / "bridge.yaml").write_text("versao_metodo: 0.8.0\n", encoding="utf-8")
    (copia / "update.ps1").write_text(f"$PastaPadraoDoModelo = '{modelo}'\r\n$OrigemPublica = 'https://exemplo.invalid/m.git'\r\n", encoding="utf-8-sig")
    return Sis(copia, modelo)


def _corre(sis, **kw):
    return atualizar.Corrida(sis.copia, "t1", sistema=sis, **kw).correr()


def _estados(d):
    return {e["chave"]: e["estado"] for e in d["etapas"]}


def test_a_lista_tem_as_16_etapas_do_desenho_e_as_de_atualizar_sao_do_update_ps1():
    assert len(atualizar.CHAVES) == 16 and atualizar.CHAVES[atualizar.PRIMEIRA_DO_REINICIO] == "observa"
    texto = (RAIZ / "update.ps1").read_text(encoding="utf-8-sig")
    for c in atualizar.DO_UPDATE:
        assert f"Write-AndamentoDoPasso '{c}' 'rodando'" in texto
    assert atualizar.nome_do_branch("0.8.0") == "auto-bridge-0-8-0" and "auto-bridge-0-8-0" in atualizar.textos("0.8.0")[4][1]


def test_o_modelo_e_o_endereco_vem_do_update_ps1_da_copia():
    modelo, origem = atualizar.do_update_ps1(RAIZ / "update.ps1")
    assert modelo and origem and origem.startswith("https://github.com/")
    assert atualizar.do_update_ps1(RAIZ / "nao-existe.ps1") == (None, None)


def test_tudo_certo_as_16_etapas_em_ordem_e_o_pronto(caso):
    d = _corre(caso)
    assert d["estado"] == "pronto" and d["instalada"] and d["commit"] == "abc1234" and d["para"] == "0.8.0" and d["de"] == "0.7.0"
    est = _estados(d)
    assert est["guardar"] == "nao_se_aplica" and all(v == "feito" for k, v in est.items() if k != "guardar")
    assert caso.feito == ["start restart --sem-navegador", "fechar", "abrir", "ponte"]
    assert d["fim"] == {"soul_mudou": True, "campos_novos": ["tester"]}
    assert d["etapas"][atualizar.CHAVES.index("backup")]["nota"].startswith("x_backup\\update\\")
    assert d["etapas"][atualizar.CHAVES.index("commit")]["nota"] == "commit abc1234"
    assert ["git", "-C", str(caso.modelo), "pull", "-q", "--ff-only"] in caso.comandos
    assert not (caso.copia / atualizar.PASTA_DO_ESTADO / atualizar.ARQ_UPDATE).read_text(encoding="utf-8").count("-SoConferir")


def test_cada_passo_do_update_ps1_vira_etapa_na_hora_e_so_ganha_feito_quando_acontece(caso):
    _corre(caso)
    vistos = [_estados(a) for a in caso.andamentos]
    k = vistos.index(next(v for v in vistos if v["troca"] == "rodando"))
    assert vistos[k]["backup"] == "feito" and vistos[k]["regerar"] == "espera" and vistos[k]["commit"] == "espera"
    assert all(v["observa"] == "espera" for v in vistos)


def test_so_o_bridge_yaml_por_guardar_vira_um_commit_so_dele(caso):
    pend = _linha("recusa", "falta", "há mudança por guardar", "faça o commit", pendentes=["auto-bridge/bridge.yaml"])
    caso.conferir = [[pend, _linha("fim", "NÃO ATUALIZEI")], [_linha("fim", "SÓ CONFERI: nada foi mudado")]]
    d = _corre(caso)
    assert d["estado"] == "pronto" and _estados(d)["guardar"] == "feito"
    commit = next(c for c in caso.comandos if "commit" in c)
    assert commit[-3:] == ["--only", "--", "auto-bridge/bridge.yaml"]
    assert "só desse arquivo" in d["etapas"][atualizar.CHAVES.index("guardar")]["nota"]


def test_outra_recusa_para_antes_de_mudar_com_o_motivo_e_o_que_fazer(caso):
    rec = _linha("recusa", "falta", "o projeto não está num repositório git", "rode git init", pendentes=None)
    caso.conferir = [[rec, _linha("fim", "NÃO ATUALIZEI")]]
    d = _corre(caso)
    assert d["estado"] == "falha" and d["voltou"] and not d["instalada"]
    assert "não está num repositório git" in d["motivo"] and "git init" in d["acao"]
    assert _estados(d)["conferir"] == "falha" and _estados(d)["branch"] == "espera"
    assert not any("-Sim" in c for c in caso.comandos) and caso.feito == []


def test_sprint_rodando_no_comeco_nao_comeca(caso):
    caso.lista_sprints = [[{"projeto": "Outro", "execucao": "x", "raiz": "r"}]]
    d = _corre(caso)
    assert d["estado"] == "falha" and "Outro" in d["motivo"] and caso.comandos == []


def test_versao_do_modelo_que_nao_e_maior_nao_atualiza(caso):
    (caso.modelo / "bridge.yaml").write_text("versao_metodo: 0.7.0\n", encoding="utf-8")
    d = _corre(caso)
    assert d["estado"] == "falha" and "não é mais nova" in d["motivo"] and not any("update.ps1" in " ".join(c) for c in caso.comandos)


def test_falha_no_meio_antes_do_commit_diz_que_tudo_voltou(caso):
    caso.atualizar = [_linha("branch", "rodando"), _linha("branch", "feito"), _linha("uv", "rodando"),
                      _linha("uv", "falta", "o uv sync falhou: sem rede", "x"), _linha("fim", "NÃO ATUALIZEI: o passo ... falhou; o projeto voltou ao que era")]  # fmt: skip
    caso.codigo_sim = 1
    d = _corre(caso)
    assert d["estado"] == "falha" and d["voltou"] and not d["instalada"] and "sem rede" in d["motivo"]
    assert _estados(d)["uv"] == "falha" and _estados(d)["doctor"] == "espera" and caso.feito == []


def test_a_falha_da_linha_versao_metodo_cai_na_etapa_certa(caso):
    caso.atualizar = [_linha("versao_metodo", "rodando"), _linha("versao", "falta", "não gravou"), _linha("fim", "NÃO ATUALIZEI: ... voltou ao que era")]
    caso.codigo_sim = 1
    d = _corre(caso)
    assert _estados(d)["versao_metodo"] == "falha" and d["etapa"] == atualizar.CHAVES.index("versao_metodo")


def test_sprint_que_comecou_no_meio_nao_deixa_fechar_e_a_versao_nova_fica(caso):
    caso.lista_sprints = [[], [{"projeto": "Outro", "execucao": "x", "raiz": "r"}]]
    d = _corre(caso)
    assert d["estado"] == "falta_reiniciar" and d["instalada"] and "Outro" in d["motivo"] and "Reiniciar o Claude Desktop agora" in d["acao"]
    assert caso.feito == ["start restart --sem-navegador"] and _estados(d)["fechar"] == "espera"


def test_continuar_de_onde_parou_so_refaz_o_reinicio(caso):
    caso.lista_sprints = [[], [{"projeto": "Outro", "execucao": "x", "raiz": "r"}]]
    _corre(caso)
    caso.comandos, caso.feito = [], []
    d = _corre(caso, desde="fechar")
    assert d["estado"] == "pronto" and caso.feito == ["fechar", "abrir", "ponte"] and caso.comandos == []
    assert _estados(d)["commit"] == "feito"


def test_continuar_sem_atualizacao_instalada_nao_faz_nada(caso):
    with pytest.raises(SystemExit):
        _corre(caso, desde="fechar")


def test_falha_depois_do_commit_nao_desfaz(caso):
    caso.ponte = {"estado": "sem_resposta", "motivo": "a ponte não respondeu em 120 s"}
    d = _corre(caso)
    assert d["estado"] == "falha" and d["instalada"] and not d["voltou"] and "120 s" in d["motivo"]
    assert _estados(d)["ponte"] == "falha" and _estados(d)["commit"] == "feito"


def test_claude_desktop_fechado_a_etapa_diz_que_nao_se_aplica(caso):
    caso.fechar = {"estado": "nao_estava_aberto"}
    d = _corre(caso)
    assert d["estado"] == "pronto" and _estados(d)["fechar"] == "nao_se_aplica"


def test_erro_inesperado_fica_no_andamento(caso, monkeypatch):
    monkeypatch.setattr(atualizar.Corrida, "e_baixar", lambda self: 1 / 0)
    assert atualizar.main(["--copia", str(caso.copia), "--id", "t1"], sistema=caso) == 1
    d = json.loads((caso.copia / atualizar.PASTA_DO_ESTADO / atualizar.ARQ_ANDAMENTO).read_text(encoding="utf-8"))
    assert d["estado"] == "falha" and "ZeroDivisionError" in d["motivo"]
    assert (caso.copia / atualizar.PASTA_DO_ESTADO / atualizar.ARQ_ERRO).is_file()


def test_acentos_na_saida_gravada(caso):
    caso.atualizar = [_linha("branch", "rodando"), _linha("branch", "falta", "não há ç nem ã aqui? há"), _linha("fim", "NÃO ATUALIZEI: ... voltou ao que era")]
    caso.codigo_sim = 1
    d = _corre(caso)
    texto = (caso.copia / atualizar.PASTA_DO_ESTADO / atualizar.ARQ_ANDAMENTO).read_text(encoding="utf-8")
    assert "não há ç nem ã aqui? há" in d["motivo"] and "não há ç nem ã aqui? há" in json.loads(texto)["motivo"]


def test_rodar_de_verdade_le_a_saida_em_utf8_por_arquivo(tmp_path):
    # um comando de verdade, inofensivo: o Python escrevendo acentos
    codigo, txt = atualizar.Sistema().rodar([sys.executable, "-c", "print('ação ç')"], tmp_path, tmp_path / "s.log", limite_s=60)
    assert codigo == 0 and "ação ç" in txt


# ── ler_andamento e o pedido de handoff ──


def _grava(pasta, **campos):
    d = {"estado": "rodando", "etapas": atualizar.etapas_novas("0.8.0"), "pid": 1, "inicio": 1.0, **campos}
    at.gravar_json(pasta / at.PASTA_DO_ANDAMENTO / at.ARQ_ANDAMENTO, d)


@pytest.mark.parametrize("conteudo", ["", "{", "[]", '{"estado": "x", "etapas": []}', '{"estado": "rodando"}'])
def test_andamento_que_falta_ou_cortado_a_tela_mostra_a_versao(tmp_path, conteudo):
    assert at.ler_andamento(tmp_path) is None
    (tmp_path / at.PASTA_DO_ANDAMENTO).mkdir()
    (tmp_path / at.PASTA_DO_ANDAMENTO / at.ARQ_ANDAMENTO).write_text(conteudo, encoding="utf-8")
    assert at.ler_andamento(tmp_path) is None


def test_processo_que_sumiu_no_meio_vira_parou(tmp_path):
    _grava(tmp_path, atualizado_em="2026-12-31T10:00:00-03:00")
    a = at.ler_andamento(tmp_path, vivo=lambda p, i: False)
    assert a["estado"] == "parou" and a["parou_em"] == "2026-12-31T10:00:00-03:00" and a["vale"]
    assert at.ler_andamento(tmp_path, vivo=lambda p, i: True)["estado"] == "rodando"


def test_iniciando_espera_um_pouco_antes_de_dizer_que_parou(tmp_path):
    agora = datetime.now().astimezone()
    _grava(tmp_path, estado="iniciando", atualizado_em=agora.isoformat())
    assert at.ler_andamento(tmp_path, vivo=lambda p, i: False, agora=agora + timedelta(seconds=30))["estado"] == "iniciando"
    assert at.ler_andamento(tmp_path, vivo=lambda p, i: False, agora=agora + timedelta(seconds=300))["estado"] == "parou"


def test_pronto_e_falha_valem_por_um_dia_e_hora_no_futuro_nao_vale(tmp_path):
    agora = datetime.now().astimezone()
    for fim, vale in ((agora - timedelta(hours=2), True), (agora - timedelta(days=2), False), (agora + timedelta(hours=2), False)):
        _grava(tmp_path, estado="pronto", fim_em=fim.isoformat())
        assert at.ler_andamento(tmp_path, agora=agora)["vale"] is vale


def test_processo_vivo_confere_a_hora_de_inicio():
    import os

    import psutil

    inicio = psutil.Process(os.getpid()).create_time()
    assert at.processo_vivo(os.getpid(), inicio) and not at.processo_vivo(os.getpid(), inicio - 1000)
    assert not at.processo_vivo(None, None) and not at.processo_vivo(2**31 - 5, None)


def test_pedido_de_handoff_so_cita_opcoes_novas_quando_ha():
    assert at.pedido_de_handoff("0.7.0", "0.8.0") == "O auto-bridge foi atualizado para a 0.8.0. Escreva o handoff para um chat novo, no modelo do método."
    p = at.pedido_de_handoff("0.7.0", "0.8.0", ["a", "b", "c"])
    assert '"Da 0.7.0 para a 0.8.0"' in p and "a, b e c" in p and "sem mudar nada antes do meu sim" in p


# ── as ações do observa ──


@pytest.fixture()
def lancados(srv, monkeypatch):
    ob = srv.observa
    ob.lista = []
    ob.lancar_processo = lambda comando, pasta, saida: (ob.lista.append((comando, pasta, saida)), (4242, 1.0))[1]
    ob.processo_vivo = lambda pid, inicio: True
    monkeypatch.setattr(observa, "copiar_o_processo", lambda tools, destino: destino)
    return ob


def _andamento(projeto):
    return json.loads((projeto / "auto-bridge" / "x_backup" / "observa" / at.PASTA_DO_ANDAMENTO / at.ARQ_ANDAMENTO).read_text(encoding="utf-8"))


def test_atualizar_inicia_um_processo_so_e_o_segundo_clique_e_recusado(lancados, srv, projeto):
    _pede(srv)  # a consulta: 0.8.0
    st, d = _pede(srv, "POST", {"acao": "atualizar"})
    assert st == 200 and d["andamento"]["pid"] == 4242 and len(lancados.lista) == 1
    comando, pasta, saida = lancados.lista[0]
    assert comando[1].endswith(str(Path("atualizacao", "codigo", "observa", "atualizar.py"))) and comando[2:4] == ["--copia", str(projeto / "auto-bridge")]
    assert comando[-2:] == ["--para", "0.8.0"] and saida.name == atualizar.ARQ_SAIDA
    a = _andamento(projeto)
    assert a["estado"] == "iniciando" and a["pid"] == 4242 and a["de"] == "0.7.0" and len(a["etapas"]) == 16
    st, d = _pede(srv, "POST", {"acao": "atualizar"})
    assert st == 409 and "já está rodando" in d["erro"] and len(lancados.lista) == 1
    st, d = _pede(srv)
    assert d["andamento"]["estado"] == "iniciando" and d["andamento"]["vale"]


def test_atualizar_com_sprint_rodando_e_recusado(lancados, srv):
    lancados.sprints_rodando = lambda raiz: [{"projeto": "Outro", "execucao": "x", "raiz": "r"}]
    st, d = _pede(srv, "POST", {"acao": "atualizar"})
    assert st == 409 and "Outro" in d["erro"] and lancados.lista == []


def test_na_oficina_nao_atualiza(lancados, srv, projeto):
    y = projeto / "auto-bridge" / "bridge.yaml"
    y.write_bytes(y.read_bytes().replace(b'pasta: ".."', b'pasta: "."'))
    assert _pede(srv, "POST", {"acao": "atualizar"})[0] == 409 and lancados.lista == []


def test_outro_aparelho_nao_atualiza(lancados, srv, monkeypatch):
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    assert _pede(srv, "POST", {"acao": "atualizar"})[0] == 403 and lancados.lista == []


def test_o_processo_que_nao_comeca_vira_falha_na_tela(lancados, srv, projeto):
    def recusa(*a):
        raise RuntimeError("o Windows recusou")

    lancados.lancar_processo = recusa
    st, d = _pede(srv, "POST", {"acao": "atualizar"})
    assert st == 500 and "não começou" in d["erro"]
    a = _andamento(projeto)
    assert a["estado"] == "falha" and a["voltou"] and "o Windows recusou" in a["motivo"]


def test_reiniciar_so_com_atualizacao_instalada_e_a_partir_da_etapa_que_parou(lancados, srv, projeto):
    assert _pede(srv, "POST", {"acao": "reiniciar"})[0] == 409
    pasta = projeto / "auto-bridge" / "x_backup" / "observa"
    _grava(pasta, estado="falta_reiniciar", instalada=True, etapa=atualizar.CHAVES.index("fechar"), de="0.7.0", para="0.8.0")
    st, d = _pede(srv, "POST", {"acao": "reiniciar"})
    assert st == 200 and d["andamento"]["desde"] == "fechar" and lancados.lista[0][0][-2:] == ["--desde", "fechar"]
    assert _andamento(projeto)["estado"] == "iniciando" and _andamento(projeto)["instalada"]


def test_o_pronto_traz_o_soul_e_o_pedido(lancados, srv, projeto):
    copia = projeto / "auto-bridge"
    (copia / "bridge-notes" / "soul.md").write_text("# Instruções\nÇ texto\n", encoding="utf-8")
    agora = datetime.now().astimezone().isoformat()
    _grava(copia / "x_backup" / "observa", estado="pronto", instalada=True, fim_em=agora, de="0.7.0", para="0.8.0",
           fim={"soul_mudou": True, "campos_novos": ["tester"]})  # fmt: skip
    a = _pede(srv)[1]["andamento"]
    assert a["vale"] and a["fim"]["soul"] == "# Instruções\nÇ texto\n" and "propor os valores de tester" in a["fim"]["pedido"]
    _grava(copia / "x_backup" / "observa", estado="pronto", instalada=True, fim_em=agora, de="0.7.0", para="0.8.0", fim={"soul_mudou": False})
    a = _pede(srv)[1]["andamento"]
    assert a["fim"]["soul"] is None and "Inclua" not in a["fim"]["pedido"]


def test_copiar_o_processo_leva_os_dois_diretorios(tmp_path):
    d = observa.copiar_o_processo(RAIZ / "tools-bridge", tmp_path / "codigo")
    assert (d / "observa" / "atualizar.py").is_file() and (d / "observa" / "atualizacao.py").is_file() and (d / "ponte" / "registrar.py").is_file()
    observa.copiar_o_processo(RAIZ / "tools-bridge", tmp_path / "codigo")  # de novo, por cima


def test_o_desktop_de_mentira_so_com_as_duas_variaveis(tmp_path, monkeypatch):
    arq = tmp_path / "d.jsonl"
    monkeypatch.delenv("AUTO_BRIDGE_CONFIG_DESKTOP", raising=False)
    monkeypatch.setenv(atualizar.DESKTOP_DE_MENTIRA, str(arq))
    assert atualizar.desktop_de_mentira() is None  # sozinha, não basta
    monkeypatch.setenv("AUTO_BRIDGE_CONFIG_DESKTOP", str(tmp_path / "c.json"))
    d = atualizar.Sistema().desktop()
    assert d.fechar()["estado"] == "fechado" and d.abrir()["estado"] == "aberto" and d.esperar_ponte(tmp_path, 0)["estado"] == "respondeu"
    assert [json.loads(x)["o"] for x in arq.read_text(encoding="utf-8").splitlines()] == ["fechar", "abrir", "esperar_ponte"]


def test_gravar_com_o_arquivo_aberto_por_outro_processo_espera_e_grava(tmp_path):
    """O caso da prova do clique: no Windows, a página lendo o andamento.json recusa a troca por um instante. Um
    processo de verdade segura o arquivo aberto por 0,5 s; a gravação espera, grava, e nenhum .tmp sobra."""
    import subprocess
    import time

    arq = tmp_path / "andamento.json"
    at.gravar_json(arq, {"n": 1})
    segura = subprocess.Popen([sys.executable, "-c", "import sys,time; f=open(sys.argv[1]); print('aberto', flush=True); time.sleep(0.5)", str(arq)],
                              stdout=subprocess.PIPE, text=True)  # fmt: skip
    assert segura.stdout.readline().strip() == "aberto"
    t0 = time.monotonic()
    at.gravar_json(arq, {"n": 2})
    segura.wait(10)
    assert at.ler_json(arq) == {"n": 2} and list(tmp_path.glob("*.tmp")) == []
    assert time.monotonic() - t0 < at.TENTATIVAS * at.ENTRE_TENTATIVAS_S + 1


def test_sem_bridge_yaml_a_rota_responde_sem_erro(tmp_path):
    """A página pede a rota ao abrir (o sino): sem bridge.yaml, 200 com o motivo, e nenhum 404 no console."""
    (tmp_path / "notas").mkdir()
    ob = observa.Observa(tmp_path / "notas", b"<!DOCTYPE html>", projeto="X")
    d = ob.update("127.0.0.1")
    assert d["copia"] is False and "não tem bridge.yaml" in d["motivo"] and not d["pode_mexer"]
