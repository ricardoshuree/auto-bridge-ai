"""O firewall.ps1, o caminho único da liberação do firewall para o observa abrir nos outros aparelhos, com o
firewall de mentira (tests\\observa\\firewall_falso.ps1): nenhum teste muda o firewall deste computador
nem abre a janela de administrador. Cada teste numa pasta temporária."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "tools-bridge" / "observa" / "firewall.ps1"
FALSO = Path(__file__).resolve().parent / "firewall_falso.ps1"
EXE = r"C:\uv\python\cpython-3.14-windows-x86_64-none\python.exe"
REAL = r"C:\uv\python\cpython-3.14.3-windows-x86_64-none\python.exe"

pytestmark = [pytest.mark.skipif(sys.platform != "win32", reason="só no Windows"),
              pytest.mark.skipif(shutil.which("powershell") is None, reason="precisa do Windows PowerShell")]  # fmt: skip


def regra(nome, permite=True, programa="", portas="*", protocolo=6, perfis=2, ligada=True, servico=""):
    return {"Nome": nome, "Ligada": ligada, "Entrada": True, "Permite": permite, "Protocolo": protocolo, "Portas": portas,
            "Programa": programa, "Servico": servico, "Perfis": perfis}  # fmt: skip


class Fw:
    def __init__(self, tmp: Path, **estado):
        self.tmp = tmp
        self.pasta = tmp / "ab-local"
        self.arq = tmp / "estado.json"
        base = {"admin": False, "exe": EXE, "caminho_real": REAL, "regras": [], "recusar": False, "chamadas": [],
                "rede": {"Indice": 7, "Categoria": 1, "Nome": "Casa"}}  # fmt: skip
        base.update(estado)
        self.arq.write_text(json.dumps(base), encoding="utf-8")

    @property
    def estado(self) -> dict:
        return json.loads(self.arq.read_text(encoding="utf-8-sig"))

    def rodar(self, acao: str, porta: int = 8790, raiz: str | None = None, privada: bool = False, processo: int = 4242):
        cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT), acao, "-Porta", str(porta),
               "-Processo", str(processo), "-Pasta", str(self.pasta)]  # fmt: skip
        if raiz is not None:
            cmd += ["-Raiz", raiz]
        if privada:
            cmd.append("-Privada")
        amb = {**os.environ, "AUTO_BRIDGE_FIREWALL_FALSO": str(FALSO), "AUTO_BRIDGE_FIREWALL_ESTADO": str(self.arq)}
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=amb, timeout=120)
        return r.returncode, r.stdout, r.stderr

    def ler(self, porta: int = 8790) -> dict:
        c, out, err = self.rodar("ler", porta)
        assert c == 0, (out, err)
        return json.loads(out.strip().splitlines()[-1])

    def resultado(self) -> dict:
        return json.loads((self.pasta / "firewall-resultado.json").read_text(encoding="utf-8"))

    def registro(self, porta: int = 8790) -> dict:
        return json.loads((self.pasta / f"firewall-{porta}.json").read_text(encoding="utf-8"))


def test_ler_fechado_liberado_e_a_regra_de_outro_programa_nao_conta(tmp_path):
    fw = Fw(tmp_path, regras=[regra("Teams", programa=r"C:\teams.exe"), regra("serviço", servico="RpcSs"),
                              regra("outra porta", portas="8000-8100", perfis=4)])  # fmt: skip
    r = fw.ler()
    assert r["situacao"] == "fechado" and r["rede"] == "privada" and r["regra"] == "observa auto-bridge 8790", r
    fw = Fw(tmp_path, regras=[regra("faixa", portas="8780-8800")])
    assert fw.ler()["situacao"] == "liberado" and fw.ler()["por"] == "porta"
    fw = Fw(tmp_path, regras=[regra("o Python", programa=REAL)])  # pelo caminho real, não o da junção
    assert fw.ler()["por"] == "programa"


def test_ler_o_python_bloqueado_e_a_rede_publica(tmp_path):
    fw = Fw(tmp_path, regras=[regra("observa auto-bridge 8790", portas="8790"), regra("python.exe", permite=False, programa=REAL)])
    r = fw.ler()
    assert r["situacao"] == "python_bloqueado" and r["bloqueios"] == 1, r
    fw = Fw(tmp_path, regras=[regra("observa auto-bridge 8790", portas="8790")], rede={"Indice": 7, "Categoria": 0, "Nome": "Café"})
    assert fw.ler()["situacao"] == "rede_publica" and fw.ler()["rede"] == "publica"
    # o bloqueio só no perfil público não pesa na rede privada
    fw = Fw(tmp_path, regras=[regra("a", portas="8790"), regra("python.exe", permite=False, programa=REAL, perfis=4)])
    assert fw.ler()["situacao"] == "liberado"


def test_a_rede_de_dominio_nao_pede_e_diz_o_motivo(tmp_path):
    # a regra do auto-bridge vale só no perfil privado: na rede de empresa, nada é pedido sozinho (nem no start)
    fw = Fw(tmp_path, regras=[regra("observa auto-bridge 8790", portas="8790")], rede={"Indice": 3, "Categoria": 2, "Nome": "Empresa"})
    r = fw.ler()
    assert r["situacao"] == "rede_dominio" and r["rede"] == "dominio" and r["nome_da_rede"] == "Empresa", r
    # com uma regra do perfil de domínio (de quem cuida da rede), está liberado
    fw = Fw(tmp_path, regras=[regra("da empresa", portas="8790", perfis=1)], rede={"Indice": 3, "Categoria": 2, "Nome": "Empresa"})
    assert fw.ler()["situacao"] == "liberado"


def test_a_regra_do_python_so_conta_com_o_protocolo_e_a_porta_certos(tmp_path):
    for r in (regra("só UDP", programa=REAL, protocolo=17), regra("outra porta", programa=REAL, portas="9000")):
        assert Fw(tmp_path, regras=[r]).ler()["situacao"] == "fechado", r
    for r in (regra("TCP", programa=REAL), regra("qualquer", programa=EXE, protocolo=256), regra("faixa", programa=REAL, portas="8700-8800")):
        assert Fw(tmp_path, regras=[r]).ler()["por"] == "programa", r


def test_o_bloqueio_do_python_so_do_perfil_publico_nao_e_desligado(tmp_path):
    # duas regras de mesmo nome, programa e protocolo: uma do perfil privado, outra só do público (como o Windows cria)
    fw = Fw(tmp_path, admin=True, regras=[regra("python.exe", permite=False, programa=REAL, perfis=2),
                                          regra("python.exe", permite=False, programa=REAL, perfis=4)])  # fmt: skip
    assert fw.rodar("liberar", raiz=r"C:\proj\a")[0] == 0
    ligadas = {r["Perfis"]: r["Ligada"] for r in fw.estado["regras"] if not r["Permite"]}
    assert ligadas == {2: False, 4: True}, ligadas
    assert fw.rodar("desfazer", raiz=r"C:\proj\a")[0] == 0
    assert {r["Perfis"]: r["Ligada"] for r in fw.estado["regras"] if not r["Permite"]} == {2: True, 4: True}


def test_dois_bloqueios_de_perfis_diferentes_sao_anotados_e_religados_os_dois(tmp_path):
    # mesmo nome, programa e protocolo; perfis 2 e 7, os dois com o privado: os dois desligados, anotados e religados
    fw = Fw(tmp_path, admin=True, regras=[regra("python.exe", permite=False, programa=REAL, perfis=2),
                                          regra("python.exe", permite=False, programa=REAL, perfis=7)])  # fmt: skip
    assert fw.rodar("liberar", raiz=r"C:\proj\a")[0] == 0
    assert {r["Perfis"]: r["Ligada"] for r in fw.estado["regras"] if not r["Permite"]} == {2: False, 7: False}
    assert sorted(d["perfis"] for d in fw.registro()["desligadas"]) == [2, 7]
    assert fw.rodar("liberar", raiz=r"C:\proj\a")[0] == 0  # de novo: não anota repetido
    assert sorted(d["perfis"] for d in fw.registro()["desligadas"]) == [2, 7]
    assert fw.rodar("desfazer", raiz=r"C:\proj\a")[0] == 0
    assert {r["Perfis"]: r["Ligada"] for r in fw.estado["regras"] if not r["Permite"]} == {2: True, 7: True}
    assert fw.resultado()["religadas"] == 2


def test_o_registro_antigo_sem_perfis_continua_valendo(tmp_path):
    # anotado antes de o perfil contar: não anota de novo e o desfazer religa todas as do mesmo nome, programa e protocolo
    fw = Fw(tmp_path, admin=True, regras=[regra("python.exe", permite=False, programa=REAL, perfis=2, ligada=False),
                                          regra("python.exe", permite=False, programa=REAL, perfis=7, ligada=False)])  # fmt: skip
    fw.pasta.mkdir(parents=True)
    antigo = {"porta": 8790, "raiz": r"C:\proj\a", "regra": "observa auto-bridge 8790", "criada": False, "programa": EXE,
              "caminhos": [EXE, REAL], "desligadas": [{"nome": "python.exe", "programa": REAL, "protocolo": 6}]}  # fmt: skip
    (fw.pasta / "firewall-8790.json").write_text(json.dumps(antigo), encoding="utf-8")
    e = fw.estado
    e["regras"][0]["Ligada"] = True  # o Windows religou uma delas
    fw.arq.write_text(json.dumps(e), encoding="utf-8")
    assert fw.rodar("liberar", raiz=r"C:\proj\a")[0] == 0
    assert [d.get("perfis") for d in fw.registro()["desligadas"]] == [None]
    assert fw.rodar("desfazer", raiz=r"C:\proj\a")[0] == 0
    assert {r["Perfis"]: r["Ligada"] for r in fw.estado["regras"] if not r["Permite"]} == {2: True, 7: True}


def test_a_recusa_com_o_1223_dentro_de_outro_erro_tambem_e_recusa(tmp_path):
    fw = Fw(tmp_path, recusar=True, recusar_forma="dentro")
    c, out, _ = fw.rodar("pedir-liberar", raiz=r"C:\proj\a")
    assert c == 1223 and "recusado na janela do Windows" in out and (fw.pasta / "firewall-8790-recusado.json").is_file()


def test_erro_ao_abrir_a_janela_e_falha_com_o_motivo_e_nao_guarda_recusa(tmp_path):
    fw = Fw(tmp_path, erro_janela="O sistema não pode encontrar o arquivo especificado")
    c, out, _ = fw.rodar("pedir-liberar", raiz=r"C:\proj\a")
    assert c == 1 and "não abriu" in out, out
    res = fw.resultado()
    assert res["acao"] == "liberar" and res["codigo"] == 1 and "O sistema não pode encontrar o arquivo" in res["motivo"], res
    assert not (fw.pasta / "firewall-8790-recusado.json").exists() and fw.estado["regras"] == []


def test_liberar_sem_administrador_nada_muda(tmp_path):
    fw = Fw(tmp_path)
    c, _, _ = fw.rodar("liberar", raiz=r"C:\proj\a")
    assert c == 1 and fw.resultado()["motivo"] == "sem administrador: nada foi mudado" and fw.estado["regras"] == []


def test_liberar_cria_a_regra_sem_duplicar_e_desliga_o_bloqueio_do_python_exato(tmp_path):
    outro = r"C:\outro\python.exe"
    fw = Fw(tmp_path, admin=True, regras=[regra("python.exe", permite=False, programa=REAL, protocolo=6),
                                          regra("python.exe", permite=False, programa=REAL, protocolo=17),
                                          regra("python.exe", permite=False, programa=outro)])  # fmt: skip
    (fw.pasta).mkdir(parents=True)
    (fw.pasta / "firewall-8790-recusado.json").write_text("{}", encoding="utf-8")
    c, out, err = fw.rodar("liberar", raiz=r"C:\proj\a")
    assert c == 0, (out, err)
    e = fw.estado
    nova = [r for r in e["regras"] if r["Nome"] == "observa auto-bridge 8790"]
    assert len(nova) == 1 and nova[0]["Perfis"] == 2 and nova[0]["Portas"] == "8790" and nova[0]["Protocolo"] == 6, nova
    ligadas = {(r["Programa"], r["Protocolo"]): r["Ligada"] for r in e["regras"] if not r["Permite"]}
    assert ligadas == {(REAL, 6): False, (REAL, 17): True, (outro, 6): True}, ligadas  # só a do TCP, do Python exato
    reg = fw.registro()
    assert reg["criada"] is True and reg["programa"] == EXE and reg["raiz"] == r"C:\proj\a", reg
    assert [(d["nome"], d["programa"], d["protocolo"]) for d in reg["desligadas"]] == [("python.exe", REAL, 6)], reg
    res = fw.resultado()
    assert res["codigo"] == 0 and res["criada"] is True and res["desligadas"] == 1 and res["privada"] is False, res
    assert not (fw.pasta / "firewall-8790-recusado.json").exists()
    # de novo: não duplica, e o registro guarda que foi o auto-bridge quem criou
    assert fw.rodar("liberar", raiz=r"C:\proj\a")[0] == 0
    assert len([r for r in fw.estado["regras"] if r["Nome"] == "observa auto-bridge 8790"]) == 1
    assert fw.resultado()["ja_havia"] is True and fw.registro()["criada"] is True
    assert fw.ler()["situacao"] == "liberado"


def test_liberar_com_privada_marca_a_rede_so_quando_pedido(tmp_path):
    fw = Fw(tmp_path, admin=True, rede={"Indice": 7, "Categoria": 0, "Nome": "Café"})
    assert fw.rodar("liberar", raiz=r"C:\proj\a")[0] == 0
    assert fw.estado["rede"]["Categoria"] == 0 and fw.ler()["situacao"] == "rede_publica"  # sem o clique, não marca
    assert fw.rodar("liberar", raiz=r"C:\proj\a", privada=True)[0] == 0
    assert fw.estado["rede"]["Categoria"] == 1 and fw.resultado()["privada"] is True and fw.ler()["situacao"] == "liberado"


def test_pedir_recusado_nao_muda_nada_e_guarda_a_recusa(tmp_path):
    # a forma de verdade do Windows PowerShell 5.1: só a mensagem, com o texto do Windows para o erro 1223, sem nada dentro
    fw = Fw(tmp_path, recusar=True)
    c, out, _ = fw.rodar("pedir-liberar", raiz=r"C:\proj\a")
    assert c == 1223 and "recusado na janela do Windows" in out and fw.estado["regras"] == []
    assert (fw.pasta / "firewall-8790-recusado.json").is_file()
    assert any(x.startswith("janela ") and " liberar -Porta 8790 -Processo 4242" in x for x in fw.estado["chamadas"])


def test_pedir_aceito_libera_numa_janela_so(tmp_path):
    fw = Fw(tmp_path)  # sem administrador aqui; a janela (de mentira) roda o liberar como administrador
    c, out, err = fw.rodar("pedir-liberar", raiz=r"C:\proj\a")
    assert c == 0, (out, err)
    assert len([x for x in fw.estado["chamadas"] if x.startswith("janela ")]) == 1
    assert fw.ler()["situacao"] == "liberado" and fw.resultado()["acao"] == "liberar"


def test_desfazer_apaga_o_que_criou_e_religa_o_python_sem_mexer_no_outro_projeto(tmp_path):
    fw = Fw(tmp_path, admin=True, regras=[regra("python.exe", permite=False, programa=REAL),
                                          regra("observa auto-bridge 8791", portas="8791")])  # fmt: skip
    assert fw.rodar("liberar", 8790, raiz=r"C:\proj\a")[0] == 0
    assert fw.rodar("liberar", 8791, raiz=r"C:\proj\b")[0] == 0  # a regra do b já existia: não é do auto-bridge
    assert fw.registro(8791)["criada"] is False
    # o b usa o mesmo Python: ao desfazer o a, a regra do Python fica desligada e passa para o registro do b
    c, out, err = fw.rodar("desfazer", raiz=r"C:\proj\a")
    assert c == 0, (out, err)
    nomes = [r["Nome"] for r in fw.estado["regras"]]
    assert "observa auto-bridge 8790" not in nomes and "observa auto-bridge 8791" in nomes, nomes
    assert [r["Ligada"] for r in fw.estado["regras"] if not r["Permite"]] == [False]
    assert not (fw.pasta / "firewall-8790.json").exists() and len(fw.registro(8791)["desligadas"]) == 1
    assert fw.resultado()["passadas"] == 1 and fw.resultado()["religadas"] == 0
    # desfazendo o b: a regra dele fica (não foi o auto-bridge que criou) e o Python volta a ser bloqueado
    assert fw.rodar("desfazer", raiz=r"C:\proj\b")[0] == 0
    assert "observa auto-bridge 8791" in [r["Nome"] for r in fw.estado["regras"]]
    assert [r["Ligada"] for r in fw.estado["regras"] if not r["Permite"]] == [True]
    assert fw.resultado()["religadas"] == 1 and fw.resultado()["regras"] == 0


def test_desfazer_sem_registro_nao_pede_nada(tmp_path):
    fw = Fw(tmp_path)
    c, out, _ = fw.rodar("desfazer", raiz=r"C:\proj\a")
    assert c == 0 and "nada a desfazer" in out and fw.resultado()["motivo"].startswith("nada a desfazer")


def test_acoes_e_numeros_invalidos_dao_uso(tmp_path):
    fw = Fw(tmp_path)
    assert fw.rodar("apagar")[0] == 2
    assert fw.rodar("ler", porta=0)[0] == 2
    assert fw.rodar("liberar")[0] == 2  # sem -Raiz


# ── O observa: a rota do botão Liberar e o pedido ao salvar a rede ligada, pelo mesmo firewall.ps1 ─────────────

sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))
import firewall as firewall_mod  # noqa: E402
import observa  # noqa: E402
from test_ajustes import MESMA, _cab, _pedido, _pedir, _yaml_temp  # noqa: E402,F401


@pytest.fixture()
def falso(tmp_path, monkeypatch):
    """O observa numa porta livre com o firewall de mentira: a leitura e o pedido passam pelo firewall.ps1 de verdade."""
    fw = Fw(tmp_path, exe=EXE)
    monkeypatch.setenv("AUTO_BRIDGE_FIREWALL_FALSO", str(FALSO))
    monkeypatch.setenv("AUTO_BRIDGE_FIREWALL_ESTADO", str(fw.arq))
    monkeypatch.setenv("AUTO_BRIDGE_FIREWALL_PASTA", str(fw.pasta))
    monkeypatch.setattr(observa, "ler_firewall", firewall_mod.ler)  # a leitura de mentira do conftest sai: vale o script
    arq = _yaml_temp(tmp_path)
    ob = observa.Observa(arq.parent / "bridge-notes", b"<!DOCTYPE html>", bridge_yaml=arq)
    s = observa.criar_servidor(ob, 0)
    import threading

    threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    s.arq, s.fw = arq, fw
    yield s
    s.shutdown()
    s.server_close()


def _esperar_op(ob, prazo: float = 60.0) -> dict:
    import time

    fim = time.monotonic() + prazo
    while ob.liberacao.ocupado():
        assert time.monotonic() < fim, ob.liberacao.op
        time.sleep(0.05)
    return ob.liberacao.op


def test_o_botao_liberar_pede_numa_janela_so_e_le_de_novo(falso):
    s = falso
    status, _, corpo = _pedir(s, "POST", "/api/firewall", b'{"acao": "liberar"}', _cab(s))
    assert status == 200 and json.loads(corpo)["firewall_op"]["origem"] == "botão", corpo
    op = _esperar_op(s.observa)
    assert op["etapa"] == "feito" and op["depois"]["situacao"] == "liberado" and op["criada"] is True, op
    janelas = [x for x in s.fw.estado["chamadas"] if x.startswith("janela ")]
    assert len(janelas) == 1 and f"-Porta {s.server_port} " in janelas[0] and "-Privada" not in janelas[0], janelas
    d = json.loads(_pedir(s, "GET", "/api/configuracoes")[2])
    assert d["firewall"]["situacao"] == "liberado" and d["firewall_op"]["etapa"] == "feito"


def test_recusado_no_botao_nada_muda_e_a_recusa_fica_guardada(falso):
    s = falso
    e = s.fw.estado
    e["recusar"] = True
    s.fw.arq.write_text(json.dumps(e), encoding="utf-8")
    assert _pedir(s, "POST", "/api/firewall", b'{"acao": "liberar"}', _cab(s))[0] == 200
    op = _esperar_op(s.observa)
    assert op["etapa"] == "recusado" and op["depois"]["situacao"] == "fechado" and s.fw.estado["regras"] == [], op
    assert json.loads(_pedir(s, "GET", "/api/configuracoes")[2])["firewall_op"]["recusado_antes"] is True


def test_a_rede_publica_so_vira_privada_no_clique(falso):
    s = falso
    e = s.fw.estado
    e["rede"]["Categoria"] = 0
    s.fw.arq.write_text(json.dumps(e), encoding="utf-8")
    assert _pedir(s, "POST", "/api/firewall", b'{"acao": "liberar_e_marcar_privada"}', _cab(s))[0] == 200
    op = _esperar_op(s.observa)
    assert op["etapa"] == "feito" and op["marcou_privada"] is True and s.fw.estado["rede"]["Categoria"] == 1, op


def test_a_rota_so_deste_computador_com_origin_e_o_corpo_exato(falso, monkeypatch):
    s = falso
    assert _pedir(s, "POST", "/api/firewall", b'{"acao": "liberar"}', {"Content-Type": "application/json"})[0] == 403
    assert _pedir(s, "POST", "/api/firewall", b'{"acao": "liberar", "porta": 1}', _cab(s))[0] == 400
    assert _pedir(s, "POST", "/api/firewall", b'{"acao": "apagar"}', _cab(s))[0] == 400
    assert _pedir(s, "PUT", "/api/firewall", b"{}", _cab(s))[0] == 405
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    assert _pedir(s, "POST", "/api/firewall", b'{"acao": "liberar"}', _cab(s))[0] == 403
    assert s.fw.estado["chamadas"] == []


def test_ao_salvar_a_rede_ligada_pede_so_com_a_porta_fechada_e_sem_recusa(falso):
    s = falso
    s.observa.pedir_firewall = True  # o observa de verdade (main) liga isto
    corpo = json.dumps({"sha256": json.loads(_pedir(s, "GET", "/api/configuracoes")[2])["sha256"], "rede": True}).encode()
    assert _pedir(s, "POST", "/api/configuracoes", corpo, _cab(s))[0] == 200
    op = _esperar_op(s.observa)
    assert op["origem"] == "ao salvar" and op["etapa"] == "feito" and op["depois"]["situacao"] == "liberado", op
    assert len([x for x in s.fw.estado["chamadas"] if x.startswith("janela ")]) == 1
    # já liberado: salvar de novo não pede
    s.observa.liberacao.iniciar("ao salvar", so_se_fechado=True)
    assert _esperar_op(s.observa)["etapa"] == "sem_pedido"
    # recusado antes: não pede de novo sozinho
    e = s.fw.estado
    e["regras"] = []
    s.fw.arq.write_text(json.dumps(e), encoding="utf-8")
    (s.fw.pasta / f"firewall-{s.server_port}-recusado.json").write_text("{}", encoding="utf-8")
    s.observa.liberacao.iniciar("ao salvar", so_se_fechado=True)
    op = _esperar_op(s.observa)
    assert op["etapa"] == "sem_pedido" and "recusado antes" in op["motivo"], op
    assert len([x for x in s.fw.estado["chamadas"] if x.startswith("janela ")]) == 1


def test_sem_pedir_firewall_salvar_a_rede_nao_pede(falso):
    s = falso  # pedir_firewall desligado (o de fábrica da classe, o dos testes)
    corpo = json.dumps({"sha256": json.loads(_pedir(s, "GET", "/api/configuracoes")[2])["sha256"], "rede": True}).encode()
    assert _pedir(s, "POST", "/api/configuracoes", corpo, _cab(s))[0] == 200
    assert s.observa.liberacao.op is None and s.fw.estado["chamadas"] == []


# ── O reinício ao salvar a rede (o observa reinicia sozinho, pelo caminho da aba Upgrade) ─────────────────────────


def _com_reinicio(s, lancar=None):
    """Liga o reinício ao salvar, com o lançador de mentira (nenhum teste reinicia observa nenhum) e o start.ps1 na pasta."""
    (s.arq.parent / "start.ps1").write_text("# de mentira\n", encoding="utf-8")
    chamadas: list = []

    def anota(raiz, saida):
        chamadas.append({"raiz": raiz, "saida": saida, "janelas": len([x for x in s.fw.estado["chamadas"] if x.startswith("janela ")])})
        return 4321

    s.observa.reiniciar_ao_salvar = True
    s.observa.lancar_reinicio = lancar or anota
    return chamadas


def _salvar_rede(s, valor: bool, cab=None):
    corpo = json.dumps({"sha256": json.loads(_pedir(s, "GET", "/api/configuracoes")[2])["sha256"], "rede": valor}).encode()
    st, _, b = _pedir(s, "POST", "/api/configuracoes", corpo, cab if cab is not None else _cab(s))
    return st, (json.loads(b) if b else {})


def _esperar_reinicio(ob, prazo: float = 60.0) -> dict:
    import time

    fim = time.monotonic() + prazo
    while (ob.reinicio or {}).get("etapa") == "conferindo_firewall" or ((ob.reinicio or {}).get("etapa") == "reiniciando" and ob.reinicio.get("pid") is None):
        assert time.monotonic() < fim, ob.reinicio
        time.sleep(0.05)
    return ob.reinicio


def test_salvar_a_rede_desligada_para_ligada_reinicia_sozinho(falso):
    s = falso
    chamadas = _com_reinicio(s)
    st, d = _salvar_rede(s, True)
    assert st == 200 and d["reinicio"]["etapa"] == "reiniciando" and d["reinicio"]["rede"] is True, d
    op = _esperar_reinicio(s.observa)
    assert op["etapa"] == "reiniciando" and op["pid"] == 4321, op
    assert len(chamadas) == 1 and chamadas[0]["raiz"] == s.arq.parent.resolve(), chamadas
    assert chamadas[0]["saida"] == s.arq.parent.resolve() / "x_backup" / "observa" / "reinicio.log"
    g = json.loads(_pedir(s, "GET", "/api/configuracoes")[2])
    assert g["reinicio"]["etapa"] == "reiniciando" and g["iniciado_em"] == s.observa.iniciado_em, g
    assert s.fw.estado["chamadas"] == []  # sem pedir_firewall, nenhuma janela


def test_ligada_com_a_porta_fechada_primeiro_a_janela_depois_o_reinicio(falso):
    s = falso
    s.observa.pedir_firewall = True
    chamadas = _com_reinicio(s)
    st, d = _salvar_rede(s, True)
    assert st == 200 and d["reinicio"]["etapa"] == "conferindo_firewall", d
    op = _esperar_reinicio(s.observa)
    assert op["etapa"] == "reiniciando" and s.observa.liberacao.op["etapa"] == "feito", (op, s.observa.liberacao.op)
    assert len(chamadas) == 1 and chamadas[0]["janelas"] == 1, chamadas  # a janela veio antes do reinício


def test_recusada_na_janela_o_observa_reinicia_do_mesmo_jeito(falso):
    s = falso
    e = s.fw.estado
    e["recusar"] = True
    s.fw.arq.write_text(json.dumps(e), encoding="utf-8")
    s.observa.pedir_firewall = True
    chamadas = _com_reinicio(s)
    _salvar_rede(s, True)
    op = _esperar_reinicio(s.observa)
    assert op["etapa"] == "reiniciando" and s.observa.liberacao.op["etapa"] == "recusado" and len(chamadas) == 1, op


def test_desligar_a_rede_reinicia_e_a_mesma_rede_de_agora_nao(falso):
    s = falso
    chamadas = _com_reinicio(s)
    st, d = _salvar_rede(s, False)  # o observa está sem a rede, e a opção fica desligada: nada a reiniciar
    assert st == 200 and d["reinicio"] is None and chamadas == [], d
    s.observa.rede = True  # no ar com a rede: desligar reinicia
    st, d = _salvar_rede(s, False)
    assert st == 200 and d["reinicio"]["etapa"] == "reiniciando" and d["reinicio"]["rede"] is False, d
    _esperar_reinicio(s.observa)
    assert len(chamadas) == 1


def test_aparelho_de_fora_nunca_causa_o_reinicio(falso, monkeypatch):
    s = falso
    chamadas = _com_reinicio(s)
    assert _salvar_rede(s, True, {"Content-Type": "application/json"})[0] == 403  # sem Origin
    monkeypatch.setattr(observa, "cliente_deste_computador", lambda c: False)
    assert _salvar_rede(s, True)[0] == 403
    assert json.loads(_pedir(s, "GET", "/api/configuracoes")[2])["reinicio"] is None
    assert chamadas == [] and s.observa.reinicio is None


def test_o_reinicio_que_nao_derruba_o_observa_vence_no_prazo_e_libera_outro(falso):
    import time

    s = falso
    chamadas = _com_reinicio(s)  # o lançador de mentira não derruba nada: o observa segue o mesmo
    s.observa.prazo_reinicio_s = 0.5
    _salvar_rede(s, True)
    assert _esperar_reinicio(s.observa)["etapa"] == "reiniciando"
    st, d = _salvar_rede(s, True)  # dentro do prazo: devolve o mesmo, nada lançado de novo
    assert d["reinicio"]["etapa"] == "reiniciando" and len(chamadas) == 1, d
    time.sleep(0.8)
    g = json.loads(_pedir(s, "GET", "/api/configuracoes")[2])
    assert g["reinicio"]["etapa"] == "falhou", g
    assert g["reinicio"]["motivo"].startswith("passaram 0 s e este observa seguiu no ar, o mesmo; a saída está em "), g
    assert g["reinicio"]["motivo"].endswith("reinicio.log"), g
    # vencido: o próximo salvar lança outro
    st, d = _salvar_rede(s, True)
    assert st == 200 and d["reinicio"]["etapa"] == "reiniciando", d
    _esperar_reinicio(s.observa)
    assert len(chamadas) == 2


def test_o_reinicio_que_nao_comeca_diz_o_motivo(falso):
    s = falso

    def quebra(raiz, saida):
        raise OSError("o Windows recusou")

    _com_reinicio(s, quebra)
    _salvar_rede(s, True)
    op = _esperar_reinicio(s.observa)
    assert op["etapa"] == "falhou" and op["motivo"] == "o reinício não começou (OSError: o Windows recusou)", op
    # sem o start.ps1: também falha, com o motivo, e nada é lançado
    s.observa.reinicio = None
    (s.arq.parent / "start.ps1").unlink()
    s.observa.rede = True
    st, d = _salvar_rede(s, False)
    assert d["reinicio"]["etapa"] == "falhou" and "start.ps1" in d["reinicio"]["motivo"], d


def test_o_lancador_usa_o_restart_fora_do_observa_sem_pedir_a_janela_e_tenta_de_novo(tmp_path, monkeypatch):
    import grupo

    visto = {}

    class R:
        pid = 99

    def iniciar(linha, pasta, amb):
        visto.update(linha=linha, pasta=pasta, amb=amb)
        return R()

    monkeypatch.setattr(grupo, "iniciar", iniciar)
    assert observa.lancar_reinicio(tmp_path, tmp_path / "reinicio.log") == 99
    linha = visto["linha"]
    assert f'-File "{tmp_path / "start.ps1"}" restart --sem-navegador > "{tmp_path / "reinicio.log"}" 2>&1' in linha, linha
    assert linha.count("start --sem-navegador >>") == 2 and linha.count("ping -n 4 127.0.0.1") == 2, linha  # a porta pode demorar a soltar
    assert visto["amb"]["AUTO_BRIDGE_FORA_DO_GRUPO"] == "1" and visto["amb"]["AUTO_BRIDGE_SEM_PEDIDO_ADMIN"] == "1"
    assert visto["pasta"] == tmp_path
