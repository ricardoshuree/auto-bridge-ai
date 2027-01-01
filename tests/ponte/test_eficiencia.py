"""O modo de eficiência do Windows 11 desligado em quem a ponte faz rodar (tools-bridge/ponte/eficiencia.py).

Num outro computador, o que nascia pela ponte rodava até 3 vezes mais lento que no PowerShell da pessoa. Aqui:
a velocidade dos dois caminhos (o da ponte, Win32_Process.Create com o modo desligado, e o de antes, Popen), com
limite folgado e a ordem alternada; e, sem tempo, o tester e um filho dele com o modo desligado (o executor, em
tests/ponte/test_ponte.py, no executor destacado de verdade). Fora do Windows, só o que não muda nada."""

from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PONTE = RAIZ / "tools-bridge" / "ponte"
sys.path.insert(0, str(PONTE))
sys.path.insert(0, str(RAIZ / "tools-bridge" / "tester"))

import configuracao  # noqa: E402
import eficiencia  # noqa: E402
import grupo  # noqa: E402

so_windows = pytest.mark.skipif(sys.platform != "win32", reason="o modo de eficiência só existe no Windows")

# o trabalho curto, só de processador; com "1", desliga o modo como o executor e o tester fazem ao começar
TRABALHO = r"""
import json, sys, time
sys.path.insert(0, sys.argv[3])
if sys.argv[2] == "1":
    import eficiencia
    eficiencia.ao_comecar()
t0 = time.perf_counter(); x = 0
for i in range(4_000_000):
    x += i * i % 7
s = time.perf_counter() - t0
open(sys.argv[1] + ".tmp", "w").write(json.dumps({"s": s}))
import os; os.replace(sys.argv[1] + ".tmp", sys.argv[1])
"""

# a parte de testes do tester: espera a Vigia passar (no máximo a cada 2 s) e grava o próprio estado
SONDA = r"""
import json, sys, time
sys.path.insert(0, sys.argv[2])
import eficiencia
time.sleep(eficiencia.INTERVALO_MAXIMO_S * 2 + 1)
open(sys.argv[1], "w").write(json.dumps(eficiencia.ler()))
print("1 passed in 0.10s")
"""


def test_fora_do_windows_nada_muda(monkeypatch):
    monkeypatch.setattr(eficiencia, "no_windows", lambda: False)
    assert eficiencia.ler() == {"lido": False, "motivo": "fora do Windows"}
    assert eficiencia.desligar()[0] is False
    assert eficiencia.ao_comecar() == {"fora_do_windows": True}


def test_a_linha_do_log_diz_o_que_aconteceu():
    import executor

    ok = executor.texto_eficiencia({"antes": {"lido": True, "controle": 0, "estado": 0}, "desligou": True, "vigia": 2.0})
    assert "desligado neste processo (antes: controle 0, estado 0)" in ok and "a cada 2 s no começo" in ok
    falhou = executor.texto_eficiencia({"antes": {"lido": False, "motivo": "x"}, "desligou": False, "motivo": "recusou"})
    assert "não consegui desligar (recusou" in falhou and "a execução segue" in falhou
    assert "fora do Windows" in executor.texto_eficiencia({"fora_do_windows": True})


def test_o_executor_e_o_tester_chamam_ao_comecar():
    """O conserto está no caminho dos dois: o main do executor e os modos testar e vigiar do tester."""
    exe = (PONTE / "executor.py").read_text(encoding="utf-8")
    tes = (RAIZ / "tools-bridge" / "tester" / "tester.py").read_text(encoding="utf-8")
    corpo_main = exe.split("def main(argv: list[str]) -> int:", 1)[1]
    assert "desligar_eficiencia(pasta)" in corpo_main.split("asyncio.run(", 1)[0]
    assert tes.count('t.estado["eficiencia"] = eficiencia.ao_comecar()') == 2


# O lançador que sai logo: o processo que ele abre fica sem pai vivo e, com ele, tudo o que abrir deixa de ser
# descendente de quem roda o teste (o executor e o tester têm a Vigia, que desligaria o filho no meio da espera)
LANCADOR = r"""
import os, subprocess, sys
subprocess.Popen([sys.executable, "-c", sys.argv[1], *sys.argv[2:], str(os.getpid())], stdin=subprocess.DEVNULL,
                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
"""


@so_windows
def test_desligar_num_processo_e_a_escolha_nao_passa_ao_filho_sem_a_vigia(tmp_path):
    """Medido em 31/12/2026: desligado num processo, o filho dele volta a "o Windows decide". Por isso a Vigia.
    O processo que desliga e abre o filho nasce pelo LANCADOR e só abre o filho depois que o lançador saiu: nenhuma
    Vigia de fora (a do executor ou a do tester, acima de quem roda o teste) alcança o filho. A conferência é a mesma,
    rode quem rodar (antes, debaixo do executor, passava 5 vezes em 20)."""
    arq = tmp_path / "r.json"
    codigo = (
        "import json, subprocess, sys, time; sys.path.insert(0, sys.argv[2]); import eficiencia, psutil\n"
        "lancador = int(sys.argv[3]); fim = time.monotonic() + 30\n"
        "while psutil.pid_exists(lancador) and time.monotonic() < fim: time.sleep(0.05)\n"
        "orfao = not psutil.pid_exists(lancador)\n"
        "ok, _ = eficiencia.desligar()\n"
        "f = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
        "time.sleep(0.5); filho = eficiencia.ler(f.pid)\n"
        "v = eficiencia.Vigia(); v.uma_volta(); depois = eficiencia.ler(f.pid); f.kill()\n"
        "open(sys.argv[1] + '.tmp', 'w').write(json.dumps({'ok': ok, 'eu': eficiencia.ler(), 'filho': filho,"
        " 'depois': depois, 'vigia': v.resumo(), 'orfao': orfao}))\n"
        "import os; os.replace(sys.argv[1] + '.tmp', sys.argv[1])\n"
    )
    subprocess.run([sys.executable, "-c", LANCADOR, codigo, str(arq), str(PONTE)], check=True, timeout=60)
    fim = time.monotonic() + 60
    while not arq.exists() and time.monotonic() < fim:
        time.sleep(0.1)
    r = json.loads(arq.read_text(encoding="utf-8"))
    assert r["orfao"], r  # o lançador saiu antes de o filho nascer
    assert r["ok"] and r["eu"]["desligado"], r
    assert r["filho"]["lido"] and not r["filho"]["desligado"], r  # não passou sozinho
    assert r["depois"]["desligado"] and r["vigia"]["descendentes_desligados"] >= 1, r


def _rodar(caminho: str, pasta: Path, n: int) -> float:
    saida = pasta / f"{caminho}-{n}.json"
    script = pasta / "trabalho.py"
    if caminho == "ponte":  # o caminho da ponte: Win32_Process.Create e o modo desligado ao começar
        cmd = [grupo.python_de_base(), "-I", str(script), str(saida), "1", str(PONTE)]
        grupo.iniciar(subprocess.list2cmdline(cmd), pasta, dict(os.environ))
    else:  # o de antes, como no PowerShell da pessoa
        cmd = [sys.executable, "-I", str(script), str(saida), "0", str(PONTE)]
        subprocess.run(cmd, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW)
    fim = time.monotonic() + 120
    while not saida.exists() and time.monotonic() < fim:
        time.sleep(0.1)
    return json.loads(saida.read_text(encoding="utf-8"))["s"]


@so_windows
def test_o_caminho_da_ponte_nao_e_mais_lento_que_o_de_antes(tmp_path):
    """Três rodadas, a ordem alternada; limite folgado (o dobro, mais meio segundo), para não falhar por carga da
    máquina. No outro computador, o caminho da ponte levava mais de 3 vezes o do PowerShell."""
    (tmp_path / "trabalho.py").write_text(TRABALHO, encoding="utf-8")
    tempos: dict[str, list[float]] = {"ponte": [], "antes": []}
    for n in range(3):
        for caminho in (("ponte", "antes") if n % 2 == 0 else ("antes", "ponte")):
            tempos[caminho].append(_rodar(caminho, tmp_path, n))
    ponte_, antes = statistics.median(tempos["ponte"]), statistics.median(tempos["antes"])
    assert ponte_ <= 2 * antes + 0.5, tempos


def _git(raiz: Path, *args: str) -> None:
    amb = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}  # fmt: skip
    subprocess.run(["git", *args], cwd=raiz, env=amb, capture_output=True, text=True, check=True)


@so_windows
def test_o_tester_e_um_filho_dele_ficam_com_o_modo_desligado(tmp_path):
    """Sem tempo: o tester de verdade (tester.py testar), num repositório temporário, com uma parte que espera a
    Vigia passar e lê o próprio estado. O tester grava o dele no tester.json (campo eficiencia)."""
    raiz = tmp_path / "projeto"
    raiz.mkdir()
    _git(raiz, "init", "-q", "-b", "main")
    (raiz / "sonda.py").write_text(SONDA, encoding="utf-8")
    (raiz / "bridge-notes").mkdir()
    (raiz / "bridge-notes" / "ponte.md").write_text("notas\n", encoding="utf-8")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", "Fase 1 · Lote 1 · item 1/1: começo")
    ab = raiz / "auto-bridge"
    (ab / "bridge-notes").mkdir(parents=True)
    filho = tmp_path / "filho.json"
    parte = subprocess.list2cmdline([sys.executable, "sonda.py", str(filho), str(PONTE)])
    (ab / "bridge.yaml").write_text(
        'projeto:\n  nome: "t"\n  pasta: ".."\nmcp:\n  servidor: "s"\n  prefixo_tools: "p_"\n'
        f"tester: false\nexecucao:\n  partes_testes: ['{parte}']\n", encoding="utf-8")  # fmt: skip
    amb = {**os.environ, configuracao.VARIAVEL: str(ab / "bridge.yaml")}
    estado = tmp_path / "e"
    r = subprocess.run([sys.executable, str(RAIZ / "tools-bridge" / "tester" / "tester.py"), "testar", "--pasta", str(estado)],
                       cwd=raiz, env=amb, capture_output=True, text=True, encoding="utf-8", timeout=300)  # fmt: skip
    assert r.returncode == 0, r.stdout + r.stderr
    tj = json.loads((estado / "tester.json").read_text(encoding="utf-8"))
    ef = tj["eficiencia"]
    assert ef["desligou"] and ef["depois"]["desligado"], ef
    assert tj["vigia"]["descendentes_desligados"] >= 1 and tj["vigia"]["falhas"] == 0, tj["vigia"]  # a conta da Vigia
    assert json.loads(filho.read_text(encoding="utf-8"))["desligado"], filho.read_text(encoding="utf-8")


# ── A Vigia que se ajusta ao custo e a conta dela ───────────────────────────


def test_o_intervalo_e_o_menor_que_cabe_em_2_por_cento_de_um_nucleo():
    assert eficiencia.intervalo_pelo_custo(0.0) == eficiencia.INTERVALO_MINIMO_S == 0.5
    assert eficiencia.intervalo_pelo_custo(0.0127) == 0.64  # a volta mais cara medida aqui: 12,7 ms
    assert eficiencia.intervalo_pelo_custo(0.5) == eficiencia.INTERVALO_MAXIMO_S == 2.0
    assert eficiencia.CUSTO_MAXIMO == 0.02


def test_a_vigia_mede_cada_volta_e_conta_as_falhas(monkeypatch):
    v = eficiencia.Vigia()
    monkeypatch.setattr(v, "_volta", lambda: time.sleep(0.0) or 0)
    v.uma_volta()
    r = v.resumo()
    assert r["voltas"] == 1 and r["custo_volta_ms"] is not None and 0.5 <= r["intervalo_s"] <= 2.0
    assert r["descendentes_desligados"] == 0 and r["falhas"] == 0 and "ultima_falha" not in r
    fixa = eficiencia.Vigia(2.0)
    monkeypatch.setattr(fixa, "_volta", lambda: 0)
    fixa.uma_volta()
    assert fixa.resumo()["intervalo_s"] == 2.0  # com um número, o intervalo não se ajusta
    assert eficiencia.Vigia().resumo()["custo_volta_ms"] is None  # sem volta, sem custo (nunca 0)


def test_a_vigia_conta_como_falha_nao_listar_os_processos(monkeypatch):
    import psutil

    def quebra(*_a, **_k):
        raise psutil.AccessDenied(os.getpid())

    monkeypatch.setattr(psutil.Process, "children", quebra)
    v = eficiencia.Vigia()
    assert v.uma_volta() == 0
    r = v.resumo()
    assert r["falhas"] == 1 and r["ultima_falha"].startswith("não consegui listar os processos: AccessDenied"), r


def test_a_vigia_nao_conta_como_falha_o_processo_que_acabou_antes_de_ela_abrir(monkeypatch):
    import psutil

    class Filho:
        def __init__(self, pid, vivo):
            self.pid, self.vivo = pid, vivo

        def create_time(self):
            return 1.0

        def is_running(self):
            return self.vivo

    filhos = [Filho(101, True), Filho(102, True), Filho(103, False)]
    monkeypatch.setattr(psutil.Process, "children", lambda *_a, **_k: filhos)
    respostas = {101: (False, "não abri o processo (erro 87)"), 102: (False, "o Windows recusou (erro 5)"),
                 103: (False, "não abri o processo (erro 5)")}  # fmt: skip
    monkeypatch.setattr(eficiencia, "desligar", lambda pid: respostas[pid])
    v = eficiencia.Vigia()
    assert v.uma_volta() == 0
    r = v.resumo()
    assert r["falhas"] == 1 and r["ultima_falha"] == "o Windows recusou (erro 5)" and r["acabaram_antes"] == 2, r


def test_o_intervalo_da_vigia_usa_a_media_das_voltas(monkeypatch):
    v = eficiencia.Vigia()
    monkeypatch.setattr(v, "_volta", lambda: 0)
    v.voltas, v.custo_total_s = 9, 9 * 0.005  # 9 voltas baratas (5 ms)
    relogio = iter([0.0, 0.2])  # uma volta cara sozinha (200 ms)
    monkeypatch.setattr(eficiencia.time, "thread_time", lambda: next(relogio))
    v.uma_volta()
    media = (9 * 0.005 + 0.2) / 10
    assert v.intervalo_s == eficiencia.intervalo_pelo_custo(media) < eficiencia.intervalo_pelo_custo(0.2)


def test_a_conta_da_vigia_vai_para_o_estado_e_para_um_evento_na_primeira_falha_e_no_fim(tmp_path, monkeypatch):
    import asyncio

    import executor
    import ponte

    registros = []
    monkeypatch.setattr(ponte, "registrar_evento", lambda pasta, tipo, texto="", **x: registros.append((tipo, texto, x)))
    monkeypatch.setattr(ponte, "atualizar_estado", lambda pasta, **c: registros.append(("estado", "", c)))
    monkeypatch.setattr(executor, "INTERVALO_CONTA_VIGIA_S", 0.01)
    assert executor.registrar_a_vigia(tmp_path, executor.NO_FIM) is None and registros == []  # sem Vigia: nada
    v = eficiencia.Vigia()
    v.desligados, v.voltas, v.custo_total_s = 3, 2, 0.024

    async def falhar_depois():
        tarefa = asyncio.create_task(executor._vigiar_a_vigia(tmp_path, v))
        await asyncio.sleep(0.05)
        assert registros == []  # sem falha, nada gravado ainda
        v.falhas, v.ultima_falha = 1, "não abri o processo (erro 5)"
        await asyncio.wait_for(tarefa, 2)

    asyncio.run(falhar_depois())
    (tipo, texto, x), (_, _, campos) = registros
    assert tipo == "eficiencia" and "primeira falha" in texto and "erro 5" in texto and "12,0 ms" in texto
    assert campos["vigia"] == {**v.resumo(), "quando": "primeira falha"} and x["vigia"]["falhas"] == 1
    registros.clear()
    r = executor.registrar_a_vigia(tmp_path, executor.NO_FIM, v)
    assert r["quando"] == "fim" and registros[1][2]["vigia"]["descendentes_desligados"] == 3


def test_o_executor_grava_a_vigia_no_fim_e_sobe_a_conta():
    exe = (PONTE / "executor.py").read_text(encoding="utf-8")
    corpo = exe.split("async def executar(pasta: Path", 1)[1].split("\ndef ", 1)[0]
    assert "asyncio.create_task(_vigiar_a_vigia(pasta))" in corpo and "registrar_a_vigia(pasta, NO_FIM)" in corpo
    assert "VIGIA_DA_EXECUCAO = eficiencia.vigia()" in exe.split("def desligar_eficiencia", 1)[1]


def test_o_tester_grava_a_conta_da_vigia_no_tester_json(tmp_path, monkeypatch):
    import tester

    v = eficiencia.Vigia()
    v.desligados, v.falhas, v.ultima_falha = 2, 1, "recusou"
    monkeypatch.setattr(eficiencia, "vigia", lambda: v)
    t = tester.Tester.__new__(tester.Tester)
    t.estado, t.copias, t.pasta = {}, [], tmp_path
    t.gravar()
    gravado = json.loads((tmp_path / "tester.json").read_text(encoding="utf-8"))["vigia"]
    assert gravado["descendentes_desligados"] == 2 and gravado["falhas"] == 1 and gravado["ultima_falha"] == "recusou"


# ── O caminho candidato, pelo explorer.exe (só para medir) ──────────────────


@so_windows
def test_pelo_explorer_nasce_fora_do_grupo_no_mesmo_usuario_com_o_ambiente_e_sem_janela(tmp_path):
    import psutil

    if grupo.explorer_da_sessao() is None:
        pytest.skip("sem o explorer.exe nesta sessão (sem área de trabalho)")
    arq = tmp_path / "sonda.json"
    marca = f"m{time.time_ns()}"
    amb = {**os.environ, grupo.VARIAVEL_SONDA: marca}
    cmd = subprocess.list2cmdline([grupo.python_de_base(), "-I", str(grupo.ARQUIVO), "sonda", str(arq)])
    ini = grupo.iniciar_pelo_explorer(cmd, tmp_path, amb)
    try:
        p = psutil.Process(ini.pid)
        assert p.parent().name().casefold() == "explorer.exe"
        assert p.username() == psutil.Process().username()
        fim = time.monotonic() + 15
        while not arq.exists() and time.monotonic() < fim:
            time.sleep(0.05)
        time.sleep(0.2)
        d = json.loads(arq.read_text(encoding="utf-8"))
        assert d["marca"] == marca and d["variaveis"] == len(grupo.linhas_do_ambiente(amb))
        assert os.path.normcase(d["pasta"]) == os.path.normcase(str(tmp_path))
        assert not [x for x in (d["job"] or []) if grupo.e_do_desktop(x)]  # fora do grupo do Claude Desktop
    finally:
        (tmp_path / "sonda.json.fim").write_text("", encoding="utf-8")


def test_pelo_explorer_sem_windows_ou_sem_explorer_diz_o_motivo(monkeypatch):
    monkeypatch.setattr(grupo, "no_windows", lambda: False)
    with pytest.raises(grupo.FalhaCim, match="só existe no Windows"):
        grupo.iniciar_pelo_explorer("x", ".", {})
    monkeypatch.setattr(grupo, "no_windows", lambda: True)
    monkeypatch.setattr(grupo, "explorer_da_sessao", lambda: None)
    with pytest.raises(grupo.FalhaCim, match="não achei o explorer.exe"):
        grupo.iniciar_pelo_explorer("x", ".", {})
