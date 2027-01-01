"""desempenho.ps1: medir, ajustar e desfazer, sempre com um powercfg de mentira (nunca o do Windows).

O powercfg de mentira anota cada chamada num arquivo e falha no programa cujo caminho tem "falha". O ajustar mostra a
lista antes, pede administrador (sem ele, nada muda) e guarda a lista do que mudou; o desfazer usa a mesma. Os
programas são achados sem nome de computador nem pasta fixa: aqui, também os de uma cópia registrada num Claude
Desktop de teste. O medir roda de verdade à mão (leva perto de meio minuto): aqui, só a leitura do arquivo."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "desempenho.ps1"

pytestmark = pytest.mark.skipif(shutil.which("powershell") is None, reason="precisa do Windows PowerShell")

POWERCFG_DE_MENTIRA = ('@echo off\r\necho %*>>"%POWERCFG_LOG%"\r\n'
                       # a lista do ajustar como estava na hora desta chamada (prova que foi gravada antes de mudar)
                       'if defined POWERCFG_FOTO if exist "%AUTO_BRIDGE_DESEMPENHO_LISTA%" '
                       '(echo ---%*>>"%POWERCFG_FOTO%" & type "%AUTO_BRIDGE_DESEMPENHO_LISTA%">>"%POWERCFG_FOTO%")\r\n'
                       # um powercfg que escreve no stderr não pode parar o script
                       'if defined POWERCFG_STDERR echo aviso do powercfg de mentira 1>&2\r\n'
                       'echo %* | findstr /c:"falha" >nul && exit /b 1\r\nexit /b 0\r\n')


@pytest.fixture()
def amb(tmp_path):
    """O ambiente dos testes: o powercfg de mentira, a lista numa pasta temporária e um Claude Desktop de teste com
    uma outra cópia registrada (um ambiente Python de mentira: os arquivos existem, vazios)."""
    pc = tmp_path / "powercfg.cmd"
    pc.write_text(POWERCFG_DE_MENTIRA, encoding="ascii")
    outra = tmp_path / "outra-copia" / "tools-bridge" / ".venv"
    (outra / "Scripts").mkdir(parents=True)
    (outra / "Scripts" / "python.exe").write_bytes(b"")
    base = tmp_path / "python-de-base"
    base.mkdir()
    (base / "python.exe").write_bytes(b"")
    (outra / "pyvenv.cfg").write_text(f"home = {base}\n", encoding="utf-8")
    sdk = outra / "Lib" / "site-packages" / "claude_agent_sdk" / "_bundled"
    sdk.mkdir(parents=True)
    (sdk / "claude.exe").write_bytes(b"")
    # um servidor de outro programa, também com \\Scripts\\python.exe: fica de fora do ajuste
    alheio = tmp_path / "outro-programa" / ".venv" / "Scripts"
    alheio.mkdir(parents=True)
    (alheio / "python.exe").write_bytes(b"")
    config = tmp_path / "claude_desktop_config.json"
    config.write_text(json.dumps({"mcpServers": {
        "ponte-outra": {"command": str(outra / "Scripts" / "python.exe"),
                        "args": [str(tmp_path / "outra-copia" / "tools-bridge" / "ponte" / "servidor.py")]},
        "outro-programa": {"command": str(alheio / "python.exe"), "args": ["-m", "servidor_de_outro"]},
    }}), encoding="utf-8")  # fmt: skip
    return {
        "env": {"AUTO_BRIDGE_POWERCFG": str(pc), "POWERCFG_LOG": str(tmp_path / "chamadas.txt"),
                "AUTO_BRIDGE_DESEMPENHO_LISTA": str(tmp_path / "lista" / "ajustados.txt"),
                "AUTO_BRIDGE_CONFIG_DESKTOP": str(config),
                "AUTO_BRIDGE_DESEMPENHO_RESULTADO": str(tmp_path / "resultado" / "resultado.json")},  # fmt: skip
        "log": tmp_path / "chamadas.txt",
        "lista": tmp_path / "lista" / "ajustados.txt",
        "resultado": tmp_path / "resultado" / "resultado.json",
        "outra": [outra / "Scripts" / "python.exe", base / "python.exe", sdk / "claude.exe"],
        "alheio": alheio / "python.exe",
        "config": config,
        "tmp": tmp_path,
    }


def _rodar(amb, *args, admin: str | None = "1") -> tuple[int, str]:
    import os

    env = {**os.environ, **amb["env"]}
    env.pop("AUTO_BRIDGE_ADMIN", None)
    if admin is not None:
        env["AUTO_BRIDGE_ADMIN"] = admin
    assert env["AUTO_BRIDGE_POWERCFG"] != "" and "System32" not in env["AUTO_BRIDGE_POWERCFG"]  # nunca o de verdade
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT), *args],
                       cwd=RAIZ, env=env, capture_output=True, timeout=180)  # fmt: skip
    return r.returncode, r.stdout.decode("utf-8", errors="replace") + r.stderr.decode("utf-8", errors="replace")


def _chamadas(amb) -> list[str]:
    return amb["log"].read_text(encoding="mbcs").splitlines() if amb["log"].exists() else []


def test_sem_administrador_mostra_a_lista_e_nao_muda_nada(amb):
    cod, saida = _rodar(amb, "ajustar", admin="0")
    assert cod == 1 and "PARE: o ajuste pede administrador" in saida and "Nada foi mudado." in saida, saida
    assert "Os programas que a ponte usa neste computador" in saida and str(amb["outra"][0]) in saida
    assert _chamadas(amb) == [] and not amb["lista"].exists()


def test_ajustar_muda_cada_programa_da_lista_e_guarda_a_lista(amb):
    cod, saida = _rodar(amb, "ajustar")
    assert cod == 0, saida
    chamadas = _chamadas(amb)
    assert chamadas and all(c.startswith("/powerthrottling disable /path ") for c in chamadas), chamadas
    mudados = [c.split("/path ", 1)[1].strip().strip('"') for c in chamadas]
    for p in amb["outra"]:  # a outra cópia registrada no Claude Desktop: o Python, o de base e o Claude Code do SDK
        assert str(p) in mudados, (p, mudados)
    assert any(m.lower().endswith("\\tools-bridge\\.venv\\scripts\\python.exe") and str(RAIZ).lower() in m.lower()
               for m in mudados), mudados  # o ambiente desta cópia
    assert any(m.lower().endswith(("\\git.exe", "\\powershell.exe")) for m in mudados), mudados  # os do PATH
    assert str(amb["alheio"]) not in mudados and "outro-programa" not in saida  # o servidor de outro programa
    assert not [m for m in mudados if "\\windowsapps\\" in m.lower()]
    guardada = amb["lista"].read_text(encoding="utf-8-sig").splitlines()
    assert sorted(guardada) == sorted(set(mudados)), (guardada, mudados)
    assert f"disable em {len(mudados)} de {len(mudados)} programas; 0 falha(s)" in saida, saida


def test_desfazer_usa_a_mesma_lista_e_apaga_no_fim(amb):
    assert _rodar(amb, "ajustar")[0] == 0
    guardada = amb["lista"].read_text(encoding="utf-8-sig").splitlines()
    amb["log"].unlink()
    cod, saida = _rodar(amb, "desfazer")
    assert cod == 0, saida
    chamadas = _chamadas(amb)
    assert all(c.startswith("/powerthrottling reset /path ") for c in chamadas)
    assert sorted(c.split("/path ", 1)[1].strip().strip('"') for c in chamadas) == sorted(guardada)
    assert not amb["lista"].exists()


def test_desfazer_sem_lista_nao_faz_nada_e_sem_administrador_recusa(amb):
    cod, saida = _rodar(amb, "desfazer")
    assert cod == 0 and "Nada a desfazer" in saida and _chamadas(amb) == [], saida
    amb["lista"].parent.mkdir(parents=True)
    amb["lista"].write_text("C:\\um\\programa.exe\n", encoding="utf-8")
    cod, saida = _rodar(amb, "desfazer", admin="0")
    assert cod == 1 and "PARE: desfazer pede administrador" in saida and _chamadas(amb) == [] and amb["lista"].exists()


def test_a_falha_de_um_programa_aparece_e_a_lista_fica_para_tentar_de_novo(amb):
    amb["lista"].parent.mkdir(parents=True)
    amb["lista"].write_text("C:\\x\\falha.exe\nC:\\x\\bom.exe\n", encoding="utf-8")
    cod, saida = _rodar(amb, "desfazer")
    assert cod == 1 and "FALHA  C:\\x\\falha.exe" in saida and "ok     C:\\x\\bom.exe" in saida, saida
    assert "reset em 1 de 2 programas; 1 falha(s)" in saida and amb["lista"].exists()


def test_powercfg_que_nao_existe_recusa_sem_cair_no_do_windows(amb):
    amb["env"]["AUTO_BRIDGE_POWERCFG"] = str(amb["tmp"] / "nao-existe.exe")
    cod, saida = _rodar(amb, "ajustar")
    assert cod == 1 and "não achei o powercfg" in saida and "Nada foi mudado." in saida and not amb["lista"].exists()


def test_opcao_desconhecida_e_uso(amb):
    cod, saida = _rodar(amb, "acelerar")
    assert cod == 2 and "opção desconhecida: acelerar" in saida and "uso: .\\desempenho.ps1" in saida


def test_o_arquivo_serve_em_qualquer_windows_e_segue_os_vizinhos():
    dados = SCRIPT.read_bytes()
    assert dados.startswith(b"\xef\xbb\xbf") and b"\r\n" in dados and b"\n" not in dados.replace(b"\r\n", b"")
    texto = dados.decode("utf-8-sig")
    assert "COMPUTERNAME" not in texto and "C:\\project" not in texto.replace("\\\\", "\\")  # nada de computador nem pasta fixa
    for comando in ("medir", "ajustar", "desfazer"):
        assert f"#   {comando}" in texto
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"$e=$null; [void][System.Management.Automation.Language.Parser]::ParseFile('{SCRIPT}', [ref]$null, [ref]$e); $e.Count"],
                       capture_output=True, text=True, timeout=60)  # fmt: skip
    assert r.stdout.strip() == "0", r.stdout + r.stderr


def test_so_as_copias_do_auto_bridge_entram_do_registro(amb):
    """Um registro com o Python de uma cópia do auto-bridge, mas com outro servidor nos argumentos, também fica de
    fora: só conta o servidor da ponte (tools-bridge\\ponte\\servidor.py) da mesma pasta tools-bridge."""
    cfg = json.loads(amb["config"].read_text(encoding="utf-8"))
    cfg["mcpServers"]["ponte-outra"]["args"] = [str(amb["tmp"] / "outra-copia" / "tools-bridge" / "outro" / "x.py")]
    amb["config"].write_text(json.dumps(cfg), encoding="utf-8")
    cod, saida = _rodar(amb, "ajustar", admin="0")
    assert cod == 1 and str(amb["outra"][0]) not in saida and str(amb["alheio"]) not in saida, saida


def test_a_lista_e_gravada_antes_de_mudar_e_a_falha_sai_dela(amb):
    """Parado no meio, o desfazer alcança o que mudou: na primeira chamada ao powercfg a lista já tem todos os
    programas. O programa que falhou (não mudou) e não estava na lista antes sai dela. O stderr não para o script."""
    falha = amb["tmp"] / "copia-falha" / "tools-bridge" / ".venv" / "Scripts"
    falha.mkdir(parents=True)
    (falha / "python.exe").write_bytes(b"")
    cfg = json.loads(amb["config"].read_text(encoding="utf-8"))
    cfg["mcpServers"]["ponte-falha"] = {"command": str(falha / "python.exe"),
                                        "args": [str(amb["tmp"] / "copia-falha" / "tools-bridge" / "ponte" / "servidor.py")]}  # fmt: skip
    amb["config"].write_text(json.dumps(cfg), encoding="utf-8")
    foto = amb["tmp"] / "foto.txt"
    amb["env"].update({"POWERCFG_FOTO": str(foto), "POWERCFG_STDERR": "1"})
    cod, saida = _rodar(amb, "ajustar")
    assert cod == 1 and f"FALHA  {falha / 'python.exe'}" in saida and "1 falha(s)" in saida, saida
    mudados = [c.split("/path ", 1)[1].strip().strip('"') for c in _chamadas(amb)]
    primeira = foto.read_text(encoding="utf-8-sig", errors="replace").split("---")[1].splitlines()[1:]
    assert sorted(p.lstrip("\ufeff") for p in primeira if p) == sorted(set(mudados)), (primeira, mudados)
    guardada = amb["lista"].read_text(encoding="utf-8-sig").splitlines()
    assert str(falha / "python.exe") not in guardada and str(amb["outra"][0]) in guardada
    assert len(guardada) == len(set(mudados)) - 1


def test_o_resultado_fica_no_arquivo_para_o_observa(amb):
    """O observa roda o ajustar pela janela de administrador, onde não vê a saída: o resultado fica num arquivo."""
    assert _rodar(amb, "ajustar", admin="0")[0] == 1
    r = json.loads(amb["resultado"].read_text(encoding="utf-8"))
    assert r["acao"] == "ajustar" and r["codigo"] == 1 and r["falhas"] == 0 and "sem administrador" in r["motivo"], r
    cod, saida = _rodar(amb, "ajustar")
    r = json.loads(amb["resultado"].read_text(encoding="utf-8"))
    n = len([c for c in _chamadas(amb)])
    assert cod == 0 and r["codigo"] == 0 and r["programas"] == n and r["falhas"] == 0 and r["motivo"] is None, (r, saida)
    assert re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$", r["hora"]), r
    cod, _ = _rodar(amb, "desfazer")
    r = json.loads(amb["resultado"].read_text(encoding="utf-8"))
    assert cod == 0 and r["acao"] == "desfazer" and r["programas"] == n and r["codigo"] == 0, r
