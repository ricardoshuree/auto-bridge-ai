"""O executor nasce fora do grupo de processos do Claude Desktop (grupo.py e ponte.lancar_executor).

Com processos de verdade no Windows: o Win32_Process.Create com uma sonda no lugar do executor.py (pasta com
espaço, acento e aspa simples; o ambiente igual ao do jeito antigo, com valores difíceis), a conferência do
grupo (fora pelo caminho novo, dentro pelo antigo, quando os testes rodam abaixo do Claude Desktop) e o Parar
nos dois caminhos. Com trocas: o CIM que falha, que demora (e o executor que nasce atrasado) e que não sai do
grupo, sempre com um executor só; o pid reaproveitado; e fora do Windows, como antes.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import configuracao
import pytest
from conftest import escrever_bridge_yaml

import grupo
import ponte

SO_WINDOWS = pytest.mark.skipif(sys.platform != "win32", reason="o grupo de processos e o CIM são do Windows")

# a sonda: grava em <pasta>/sonda.json o ambiente, a pasta e os argumentos; com "esperar", fica viva até "sair"
SONDA = r'''
import json, os, sys, time
from pathlib import Path
pasta = Path(sys.argv[1])
dados = {"pid": os.getpid(), "pai": os.getppid(), "pasta": os.getcwd(), "argv": sys.argv[1:], "env": dict(os.environ)}
(pasta / "sonda.json").write_text(json.dumps(dados), encoding="utf-8")
while (pasta / "esperar").exists() and not (pasta / "sair").exists():
    time.sleep(0.2)
'''

DIFICEIS = {"S48_ACENTO": "ação çé ü", "S48_ASPA": "a'b\"c", "S48_LINHA": "um\ndois", "S48_VAZIA": "",
            "S48_PCT": "%PATH% $x `y"}  # fmt: skip


@pytest.fixture()
def repo(tmp_path, monkeypatch):
    """Um auto-bridge numa pasta com espaço, acento e aspa simples; a sonda no lugar do executor.py."""
    raiz = tmp_path / "pasta com espaço ação 'aspa'" / "ab"
    arq = escrever_bridge_yaml(raiz)
    monkeypatch.setenv(configuracao.VARIAVEL, str(arq))
    monkeypatch.setattr(ponte, "_config", configuracao.carregar(arq))
    sonda = tmp_path / "sonda.py"
    sonda.write_text(SONDA, encoding="utf-8")
    monkeypatch.setattr(ponte, "EXECUTOR", sonda)
    return raiz


def _pasta(repo: Path, nome: str = "execução 'um'") -> Path:
    pasta = ponte.config().execucoes / nome
    pasta.mkdir(parents=True)
    return pasta


def _esperar(arq: Path, prazo_s: float = 30) -> dict:
    fim = time.monotonic() + prazo_s
    while time.monotonic() < fim:
        try:
            return json.loads(arq.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            time.sleep(0.1)
    raise AssertionError(f"{arq.name} não apareceu em {prazo_s:g} s")


def _morre(pids, prazo_s: float = 15) -> bool:
    fim = time.monotonic() + prazo_s
    while time.monotonic() < fim:
        if not any(grupo.vivo(p) for p in pids):
            return True
        time.sleep(0.1)
    return False


def _marcado(pasta: Path) -> subprocess.Popen:
    """Um processo com a linha de comando do executor do caminho novo (a pasta e a marca): o que nasceu atrasado."""
    return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", str(pasta), ponte.MARCA_CIM],
                            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)  # fmt: skip


# ── De verdade, no Windows ──────────────────────────────────────────────────


@SO_WINDOWS
def test_o_caminho_novo_tem_a_pasta_os_argumentos_e_o_ambiente_do_jeito_antigo(repo, monkeypatch):
    for k, v in DIFICEIS.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("PATH", os.environ["PATH"] + ";" + ";".join(f"C:\\nao\\existe\\{i:04d}" for i in range(400)))
    novo, antigo = _pasta(repo, "nova 'ç'"), _pasta(repo, "antiga 'ç'")
    pid = ponte.lancar_executor(novo)
    lanc = ponte.ler_json(novo / "estado.json")["lancamento"]
    assert lanc["caminho"] == ponte.CAMINHO_NOVO and lanc["pid"] == pid and "aviso" not in lanc, lanc
    assert lanc["conferencia"] in (grupo.FORA, grupo.SEM_GRUPO, grupo.ACABOU), lanc
    d = _esperar(novo / "sonda.json")
    # o jeito antigo, pelo mesmo código da reserva (Popen com as flags de sempre e o mesmo ambiente)
    ponte._lancar_como_antes([sys.executable, str(ponte.EXECUTOR), str(antigo)], ponte.config(),
                             {**os.environ, configuracao.VARIAVEL: str(ponte.config().arquivo)})  # fmt: skip
    a = _esperar(antigo / "sonda.json")
    assert Path(d["pasta"]) == Path(a["pasta"]) == ponte.config().raiz_projeto
    assert d["argv"] == [str(novo), ponte.MARCA_CIM] and a["argv"] == [str(antigo)]
    assert d["env"] == a["env"], sorted(k for k in set(d["env"]) | set(a["env"]) if d["env"].get(k) != a["env"].get(k))
    for k, v in DIFICEIS.items():
        assert d["env"][k] == v
    assert d["env"][configuracao.VARIAVEL] == str(ponte.config().arquivo)


@SO_WINDOWS
def test_o_grupo_de_verdade_fora_pelo_caminho_novo_dentro_pelo_antigo(tmp_path):
    marca = f"s48-teste-{os.getpid()}"
    cmd = [sys.executable, "-c", "import time; time.sleep(60)", marca]
    novo = grupo.iniciar(subprocess.list2cmdline(cmd), tmp_path, dict(os.environ))
    antigo = subprocess.Popen(cmd, creationflags=ponte.flags_destacado())
    try:
        assert novo.inicio and novo.segundos < grupo.LIMITE_CIM_S
        r_novo, _ = grupo.conferir(novo.pid, novo.inicio)
        r_antigo, motivo = grupo.conferir(antigo.pid)
        if grupo.grupo_do_desktop().pids is None:  # os testes não rodam abaixo do Claude Desktop: nada a deixar
            assert r_novo == r_antigo == grupo.SEM_GRUPO, motivo
        else:  # abaixo do Claude Desktop (a ponte, o tester): o antigo fica, o novo sai
            assert (r_novo, r_antigo) == (grupo.FORA, grupo.DENTRO), motivo
    finally:
        grupo.encerrar_marcados([marca])
    assert _morre([novo.pid, antigo.pid])


@SO_WINDOWS
def test_a_lista_do_job_roda_no_python_de_base_so_com_a_biblioteca_padrao():
    r = subprocess.run([grupo.python_de_base(), "-I", str(grupo.ARQUIVO), "lista"], capture_output=True, text=True,
                       timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)  # fmt: skip
    dados = json.loads(r.stdout)
    assert r.returncode == 0 and (dados["pids"] is None or dados["pid"] in dados["pids"]), r.stderr


@SO_WINDOWS
@pytest.mark.parametrize("caminho", ["novo", "antigo"])
def test_o_parar_encerra_a_arvore_nos_dois_caminhos(repo, monkeypatch, caminho):
    ponte.config().execucoes.mkdir(parents=True, exist_ok=True)
    if caminho == "antigo":
        monkeypatch.setattr(grupo, "iniciar", _falha("o Windows recusou iniciar o programa (código 2: acesso negado)"))

    def lancador(pasta: Path) -> int:
        (pasta / "esperar").write_text("", encoding="utf-8")
        return ponte.lancar_executor(pasta)

    r = ponte.entregar("execute a Sprint", lancador=lancador, checar_molde=False, avisos_configuracao=[])
    pasta = ponte.config().execucoes / r["id"]
    d = _esperar(pasta / "sonda.json")
    est = ponte.ler_json(pasta / "estado.json")
    assert est["pid_inicio"] and est["lancamento"]["caminho"] == (ponte.CAMINHO_NOVO if caminho == "novo" else ponte.CAMINHO_ANTIGO)
    assert ("aviso_atualizacao" in r) == (caminho == "antigo"), r
    try:
        with pytest.raises(ponte.ErroPonte, match="em curso"):
            ponte.entregar("outra", lancador=lancador, checar_molde=False, avisos_configuracao=[])  # a recusa de duas
        p = ponte.parar(espera_s=0.5)
        assert p["estado"] == ponte.PARADO and p["trava_livre"], p
        assert _morre([r["pid"], d["pid"]]), d
    finally:
        (pasta / "sair").write_text("", encoding="utf-8")


# ── Com trocas: o CIM que falha, demora ou não sai do grupo ─────────────────


def _falha(motivo: str):
    def iniciar(*a, **k):
        raise grupo.FalhaCim(motivo)

    return iniciar


@pytest.fixture()
def antigo(monkeypatch):
    """O jeito antigo trocado: anota a chamada e devolve o pid deste processo (vivo)."""
    chamadas: list[list[str]] = []

    def lancar(cmd, cfg, env):
        chamadas.append(cmd)
        return os.getpid()

    monkeypatch.setattr(ponte, "_lancar_como_antes", lancar)
    monkeypatch.setattr(sys, "platform", "win32")
    return chamadas


def test_cim_que_falha_inicia_como_antes_com_o_aviso_na_resposta(repo, antigo):
    ponte.config().execucoes.mkdir(parents=True, exist_ok=True)
    falha = _falha("o Windows recusou iniciar o programa (código 2: acesso negado)")
    r = ponte.entregar("Sprint", lancador=lambda p: ponte.lancar_executor(p, iniciar=falha), checar_molde=False,
                       avisos_configuracao=[])  # fmt: skip
    pasta = ponte.config().execucoes / r["id"]
    lanc = ponte.ler_json(pasta / "estado.json")["lancamento"]
    assert len(antigo) == 1 and ponte.MARCA_CIM not in antigo[0]
    assert lanc["caminho"] == ponte.CAMINHO_ANTIGO and "acesso negado" in lanc["motivo"]
    assert r["caminho"] == ponte.CAMINHO_ANTIGO and r["pid"] == os.getpid()
    assert r["aviso_atualizacao"].startswith("Esta Sprint não sobrevive a uma atualização do Claude Desktop")
    assert "acesso negado" in r["aviso_atualizacao"]
    assert (pasta / ponte.CIM_CANCELADO).is_file()
    est = ponte.ler_json(pasta / "estado.json")
    assert est["pid"] == os.getpid() and est["pid_inicio"] == pytest.approx(grupo.inicio_do_processo(os.getpid()))


def test_cim_que_demora_encerra_o_que_nasceu_atrasado_e_fica_um_executor_so(repo, antigo):
    pasta = _pasta(repo)
    atrasado: list[subprocess.Popen] = []

    def demora(comando, pasta_, ambiente, **k):
        atrasado.append(_marcado(pasta))  # o Windows criou o processo, mas a resposta não veio a tempo
        time.sleep(0.5)
        raise grupo.FalhaCim(f"o Windows não respondeu em {grupo.LIMITE_CIM_S:g} s")

    try:
        pid = ponte.lancar_executor(pasta, iniciar=demora)
        assert pid == os.getpid() and len(antigo) == 1
        assert atrasado[0].wait(15) is not None  # o do caminho novo foi encerrado
        lanc = ponte.ler_json(pasta / "estado.json")["lancamento"]
        assert atrasado[0].pid in lanc["encerrados"] and "não respondeu" in lanc["aviso"]
    finally:
        for p in atrasado:
            p.kill()


def test_cim_que_nao_sai_do_grupo_encerra_e_inicia_como_antes(repo, antigo):
    pasta = _pasta(repo)
    nascido: list[subprocess.Popen] = []

    def iniciar(comando, pasta_, ambiente, **k):
        assert comando.endswith(ponte.MARCA_CIM) and str(pasta) in comando
        nascido.append(_marcado(pasta))
        return grupo.Inicio(nascido[0].pid, grupo.inicio_do_processo(nascido[0].pid), 0.4)

    def conferir(pid, inicio):
        return grupo.DENTRO, "o processo ficou no grupo do Claude Desktop (teste)"

    try:
        pid = ponte.lancar_executor(pasta, iniciar=iniciar, conferir=conferir)
        assert pid == os.getpid() and len(antigo) == 1
        assert nascido[0].wait(15) is not None
        assert "ficou no grupo" in ponte.ler_json(pasta / "estado.json")["lancamento"]["aviso"]
    finally:
        for p in nascido:
            p.kill()


def test_cim_que_quebra_de_outro_jeito_tambem_cai_no_caminho_antigo(repo, antigo):
    def quebra(*a, **k):
        raise ValueError("inesperado")

    pasta = _pasta(repo)
    assert ponte.lancar_executor(pasta, iniciar=quebra) == os.getpid()
    assert "ValueError: inesperado" in ponte.ler_json(pasta / "estado.json")["lancamento"]["motivo"]


def test_caminho_novo_que_deu_certo_nao_chama_o_antigo(repo, antigo):
    pasta = _pasta(repo)
    inicio = grupo.inicio_do_processo(os.getpid())
    pid = ponte.lancar_executor(pasta, iniciar=lambda *a, **k: grupo.Inicio(os.getpid(), inicio, 0.5),
                                conferir=lambda pid, ini: (grupo.FORA, "não está no grupo (teste)"))  # fmt: skip
    lanc = ponte.ler_json(pasta / "estado.json")["lancamento"]
    assert pid == os.getpid() and antigo == [] and not (pasta / ponte.CIM_CANCELADO).exists()
    assert lanc["caminho"] == ponte.CAMINHO_NOVO and lanc["conferencia"] == grupo.FORA and lanc["pid_inicio"] == inicio


def test_o_executor_do_caminho_novo_que_nasce_depois_da_desistencia_sai_sem_tocar_em_nada(repo):
    import executor

    pasta = _pasta(repo)
    (pasta / ponte.CIM_CANCELADO).write_text("x", encoding="utf-8")
    assert executor.main([str(pasta), ponte.MARCA_CIM]) == 0
    assert sorted(p.name for p in pasta.iterdir()) == [ponte.CIM_CANCELADO]
    assert executor.main([str(pasta), "--outra"]) == 2


def test_fora_do_windows_como_antes_sem_cim_e_sem_aviso(repo, antigo, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    pasta = _pasta(repo)
    assert ponte.lancar_executor(pasta, iniciar=_falha("não devia ser chamado")) == os.getpid()
    lanc = ponte.ler_json(pasta / "estado.json")["lancamento"]
    assert lanc["caminho"] == ponte.CAMINHO_ANTIGO and "aviso" not in lanc and len(antigo) == 1


def test_iniciar_que_demora_vira_falha_com_o_motivo(tmp_path):
    if sys.platform != "win32":
        with pytest.raises(grupo.FalhaCim, match="só existe no Windows"):
            grupo.iniciar("x", tmp_path, {})
        return
    with pytest.raises(grupo.FalhaCim, match="não respondeu em"):
        grupo.iniciar("cmd /c exit", tmp_path, dict(os.environ), limite_s=0.01)


@SO_WINDOWS
def test_iniciar_recusado_pelo_windows_vira_falha_com_o_codigo(tmp_path):
    with pytest.raises(grupo.FalhaCim, match="código 9|código 2|recusou"):
        grupo.iniciar('"C:\\nao\\existe\\programa.exe"', tmp_path, dict(os.environ))


def test_o_ambiente_vai_pela_entrada_padrao_e_nunca_na_linha_de_comando(tmp_path, monkeypatch):
    vistos: dict = {}

    def run(cmd, input=None, **k):  # noqa: A002
        vistos["cmd"], vistos["entrada"] = cmd, input
        return subprocess.CompletedProcess(cmd, 0, b"retorno=0 pid=4242\r\n", b"")

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(grupo.subprocess, "run", run)
    r = grupo.iniciar("prog", tmp_path, {"SEGREDO_S48": "valor-secreto-ç", "=C:": "x"}, powershell="ps")
    assert r.pid == 4242
    assert not any("valor-secreto" in str(x) for x in vistos["cmd"])
    pedido = json.loads(vistos["entrada"].decode("ascii"))
    assert pedido["ambiente"] == ["SEGREDO_S48=valor-secreto-ç"] and pedido["flags"] == grupo.FLAGS_CIM


# ── O pid com a hora de início ──────────────────────────────────────────────


def _estado(repo: Path, **campos) -> Path:
    pasta = _pasta(repo, "20990101-000000-000001")
    ponte.atualizar_estado(pasta, id=pasta.name, estado=ponte.RODANDO, inicio=ponte.agora(), **campos)
    return pasta


def test_pid_reaproveitado_nao_conta_como_vivo_nem_trava_a_entrega(repo):
    inicio = grupo.inicio_do_processo(os.getpid())
    pasta = _estado(repo, pid=os.getpid(), pid_inicio=inicio - 100)  # o pid vivo é de outro programa
    assert not ponte.rodando_agora(pasta)
    assert ponte.em_curso() is None
    assert ponte.conferir_estado(pasta)["estado"] == ponte.ERRO


def test_o_mesmo_pid_com_a_mesma_hora_de_inicio_segue_rodando(repo):
    pasta = _estado(repo, pid=os.getpid(), pid_inicio=grupo.inicio_do_processo(os.getpid()))
    assert ponte.rodando_agora(pasta) and ponte.em_curso() == pasta
    assert ponte.ha_execucao_em_curso()["pid_inicio"] is not None


def test_execucao_antiga_sem_a_hora_de_inicio_segue_lida_pelo_pid(repo):
    pasta = _estado(repo, pid=os.getpid())
    assert ponte.rodando_agora(pasta) and ponte.em_curso() == pasta
    assert ponte.pid_do_estado({"pid": 7}) == (7,) and ponte.pid_do_estado({"pid": 7, "pid_inicio": 1.5}) == (7, 1.5)


def test_parar_nao_encerra_o_pid_reaproveitado(repo, monkeypatch):
    outro = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        ponte.encerrar_arvore(outro.pid, grupo.inicio_do_processo(outro.pid) - 100)
        time.sleep(0.3)
        assert outro.poll() is None  # outro programa com o mesmo pid: nunca encerrado
        ponte.encerrar_arvore(outro.pid, grupo.inicio_do_processo(outro.pid))
        assert outro.wait(15) is not None
    finally:
        outro.kill()


def test_parar_agora_com_pid_reaproveitado_diz_que_nao_ha_o_que_parar(repo):
    pasta = _estado(repo, pid=os.getpid(), pid_inicio=grupo.inicio_do_processo(os.getpid()) - 100)
    with pytest.raises(ponte.ErroPonte, match="não está rodando"):
        ponte.pedir_parada_agora(pasta.name)
    assert not (pasta / ponte.ARQUIVO_PARAR).exists()


def test_encerrar_marcados_so_com_a_marca_inteira_como_argumento(tmp_path):
    marca = f"s48-marca-{os.getpid()}"
    inteiro = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", marca])
    pedaco = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", f"texto {marca} no meio"])
    try:
        time.sleep(0.3)
        assert inteiro.pid in grupo.encerrar_marcados([marca])
        assert inteiro.wait(15) is not None and pedaco.poll() is None
        assert grupo.encerrar_marcados([]) == []
    finally:
        inteiro.kill()
        pedaco.kill()


def test_aviso_do_observa_quando_ficou_no_grupo_ou_quando_nao_conferiu():
    assert "ficou no grupo do Claude Desktop" in ponte.aviso_do_observa(1, conferir=lambda pid: (grupo.DENTRO, ""))
    for r in (grupo.FORA, grupo.ACABOU, grupo.SEM_GRUPO):
        assert ponte.aviso_do_observa(1, conferir=lambda pid, r=r: (r, "")) is None
    aviso = ponte.aviso_do_observa(1, conferir=lambda pid: (grupo.NAO_CONFERIDO, "a lista do grupo não se leu"))
    assert aviso.startswith("AVISO  não deu para conferir se o observa ficou fora do grupo") and "a lista do grupo não se leu" in aviso

    def quebra(pid):
        raise OSError("x")

    aviso = ponte.aviso_do_observa(1, conferir=quebra)
    assert aviso.startswith("AVISO  não deu para conferir") and "OSError: x" in aviso


# ── "Não há grupo a deixar" e "não consegui ler o grupo" são dois resultados (Sprint 49) ──


def _vivo_sem_pai_desktop():
    return os.getpid(), grupo.inicio_do_processo(os.getpid())


def test_lista_que_nao_vem_com_o_claude_desktop_acima_nao_e_sem_grupo(monkeypatch):
    """O Claude Desktop está acima e a lista não veio: "não conferido", nunca "sem grupo"."""
    monkeypatch.setattr(grupo, "no_windows", lambda: True)
    monkeypatch.setattr(grupo, "descende_do_desktop", lambda pid=None: True)

    def demora(*a, **k):
        raise subprocess.TimeoutExpired("lista", 5)

    monkeypatch.setattr(grupo.subprocess, "run", demora)
    g = grupo.grupo_do_desktop()
    assert g.pids is None and not g.lido and "não veio" in g.motivo
    pid, inicio = _vivo_sem_pai_desktop()
    assert grupo.conferir(pid, inicio)[0] == grupo.NAO_CONFERIDO


@pytest.mark.parametrize("saida, trecho", [({"pid": 1, "pids": None}, "grupo nenhum"),
                                           ({"pid": 1, "pids": [1, 2, 3]}, "não tem o Claude Desktop")])  # fmt: skip
def test_lista_sem_o_claude_desktop_acima_dele_nao_conferida(monkeypatch, saida, trecho):
    monkeypatch.setattr(grupo, "no_windows", lambda: True)
    monkeypatch.setattr(grupo, "descende_do_desktop", lambda pid=None: True)
    monkeypatch.setattr(grupo, "e_do_desktop", lambda pid: False)
    monkeypatch.setattr(grupo.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, json.dumps(saida).encode(), b""))
    g = grupo.grupo_do_desktop()
    assert g.pids is None and not g.lido and trecho in g.motivo
    assert grupo.conferir(*_vivo_sem_pai_desktop())[0] == grupo.NAO_CONFERIDO


def test_sem_o_claude_desktop_acima_segue_sem_grupo_a_deixar(monkeypatch):
    monkeypatch.setattr(grupo, "no_windows", lambda: True)
    monkeypatch.setattr(grupo, "descende_do_desktop", lambda pid=None: False)
    g = grupo.grupo_do_desktop()
    assert g.pids is None and g.lido
    assert grupo.conferir(*_vivo_sem_pai_desktop())[0] == grupo.SEM_GRUPO


def test_grupo_nao_conferido_segue_pelo_caminho_novo_com_o_aviso_e_o_motivo(repo, antigo):
    """Sem iniciar outra: a Sprint fica no caminho novo, a resposta avisa e o estado.json guarda o motivo."""
    ponte.config().execucoes.mkdir(parents=True, exist_ok=True)
    inicio = grupo.inicio_do_processo(os.getpid())

    def lancador(p):
        return ponte.lancar_executor(p, iniciar=lambda *a, **k: grupo.Inicio(os.getpid(), inicio, 0.5),
                                     conferir=lambda pid, ini: (grupo.NAO_CONFERIDO, "a lista do grupo não veio (teste)"))  # fmt: skip

    r = ponte.entregar("Sprint", lancador=lancador, checar_molde=False, avisos_configuracao=[])
    pasta = ponte.config().execucoes / r["id"]
    lanc = ponte.ler_json(pasta / "estado.json")["lancamento"]
    assert antigo == [] and not (pasta / ponte.CIM_CANCELADO).exists()
    assert lanc["caminho"] == ponte.CAMINHO_NOVO and lanc["conferencia"] == grupo.NAO_CONFERIDO
    assert "não veio" in lanc["motivo"]
    assert r["caminho"] == ponte.CAMINHO_NOVO
    assert r["aviso_atualizacao"].startswith("Não deu para confirmar que esta Sprint sobrevive a uma atualização")
    assert "não veio" in r["aviso_atualizacao"]


# ── O doctor só diz "fora" depois de conferir (Sprint 49) ──────────────────


DESKTOP, VELHO, NOVO_ = 501, 502, 503  # pids de mentira: um do Claude Desktop, um mais antigo que ele, um mais novo


@pytest.fixture()
def sonda_de_mentira(monkeypatch):
    """O teste do doctor com o CIM trocado: a sonda "grava" os dados pedidos; o pai, o grupo da ponte, o pacote e
    as horas de início vêm dos parâmetros."""
    monkeypatch.setattr(grupo, "no_windows", lambda: True)
    horas = {DESKTOP: 1000.0, VELHO: 10.0, NOVO_: 2000.0}
    monkeypatch.setattr(grupo, "e_do_desktop", lambda pid: pid == DESKTOP)
    monkeypatch.setattr(grupo, "inicio_do_processo", lambda pid: horas.get(pid))

    def rodar(*, pai="WmiPrvSE.exe", job=None, lista=grupo.Grupo(None, "sem grupo (teste)")):
        monkeypatch.setattr(grupo, "_nome_do_pai", lambda pid: pai)

        def iniciar(comando, pasta, ambiente, **k):
            arq = comando.split('"')[-2] if comando.endswith('"') else comando.split()[-1]
            amb = grupo.linhas_do_ambiente(ambiente)
            Path(arq).write_text(json.dumps({"pid": 999_999, "variaveis": len(amb), "job": job,
                                             "marca": ambiente[grupo.VARIAVEL_SONDA]}), encoding="utf-8")  # fmt: skip
            return grupo.Inicio(999_999, None, 0.4)

        return grupo.testar_caminho_novo(iniciar_=iniciar, lista=lambda: lista)

    return rodar


def test_doctor_nao_afirma_fora_sem_conferir_o_grupo(sonda_de_mentira):
    """O grupo da sonda tem o Claude Desktop e nada mais antigo que ele, e a ponte não leu grupo: não conferido."""
    r = sonda_de_mentira(job=[999_999, DESKTOP, NOVO_])
    assert r["ok"] is True and r["conferido"] is False and "não deu para separar" in r["como"]


def test_doctor_nao_afirma_fora_sem_o_pai_wmiprvse(sonda_de_mentira):
    r = sonda_de_mentira(pai="python.exe", job=[999_999, DESKTOP, VELHO])
    assert r["conferido"] is False and "python.exe" in r["como"] and "WmiPrvSE.exe" in r["como"]


def test_doctor_com_a_sonda_no_grupo_do_claude_desktop_nao_da(sonda_de_mentira):
    r = sonda_de_mentira(job=[999_999, DESKTOP], lista=grupo.Grupo(frozenset({999_999, DESKTOP}), "o grupo (teste)"))
    assert r["ok"] is False and "ficou no grupo do Claude Desktop" in r["motivo"]


@pytest.mark.parametrize("job, lista, trecho", [
    (None, grupo.Grupo(None, "sem grupo (teste)"), "grupo nenhum"),
    ([999_999, NOVO_], grupo.Grupo(None, "sem grupo (teste)"), "não tem processo do Claude Desktop"),
    ([999_999, DESKTOP, VELHO, NOVO_], grupo.Grupo(None, "sem grupo (teste)"), "mais antigos que o Claude Desktop"),
    ([999_999, DESKTOP], grupo.Grupo(frozenset({DESKTOP, NOVO_}), "o grupo (teste)"), "fora da lista do grupo"),
])  # fmt: skip
def test_doctor_confere_fora_pelo_grupo_da_ponte_ou_pelo_da_sonda(sonda_de_mentira, job, lista, trecho):
    r = sonda_de_mentira(job=job, lista=lista)
    assert r["ok"] is True and r["conferido"] is True and trecho in r["como"], r
