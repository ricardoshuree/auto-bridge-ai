"""O ajuda.py da raiz: todo .py e .ps1 da raiz e de tools-bridge\\ (sem .venv) tem
entrada em SCRIPTS ou está em NAO_SE_LANCA com o motivo; e toda opção citada num comando do ajuda
existe no script citado. Só lê: o ajuda.py não lança nada."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

import ajuda  # noqa: E402

PREFIXOS = (ajuda._PS, ajuda._PY, ajuda._UV)  # as opções do powershell, do uv e do python não são do script


def _lancaveis() -> set[str]:
    achados = {p.name for p in RAIZ.glob("*.py")} | {p.name for p in RAIZ.glob("*.ps1")}
    for p in (RAIZ / "tools-bridge").rglob("*"):
        rel = p.relative_to(RAIZ).as_posix()
        if p.suffix in (".py", ".ps1") and p.is_file() and "/.venv/" not in f"/{rel}/" and "__pycache__" not in rel:
            achados.add(rel)
    return achados


def test_todo_script_tem_entrada_ou_esta_na_lista_do_que_nao_se_lanca():
    com_entrada = {s["arquivo"] for s in ajuda.SCRIPTS}
    nao = ajuda.NAO_SE_LANCA
    assert not com_entrada & set(nao), "arquivo nas duas listas"
    assert all(isinstance(m, str) and len(m.strip()) > 10 for m in nao.values()), "motivo vazio"
    faltam = sorted(_lancaveis() - com_entrada - set(nao))
    assert faltam == [], f"sem explicação no ajuda.py: {faltam}"
    sobram = sorted((com_entrada | set(nao)) - _lancaveis())
    assert sobram == [], f"no ajuda.py, mas o arquivo não existe: {sobram}"


def _comandos():
    for s in ajuda.SCRIPTS:
        for _titulo, linhas in s["detalhe"]:
            for linha in linhas:
                if linha.startswith("$ "):
                    yield s, linha[2:]


@pytest.mark.parametrize(("script", "comando"), list(_comandos()), ids=lambda x: x if isinstance(x, str) else x["apelido"])
def test_toda_opcao_citada_existe_no_script(script, comando):
    nome = Path(script["arquivo"]).name
    assert nome in comando, f"o comando não cita {nome}"
    depois = comando.split(nome, 1)[1]
    fonte = (RAIZ / script["arquivo"]).read_text(encoding="utf-8-sig").lower()
    for opcao in re.findall(r"(?<!\S)(--?[A-Za-z][\w-]*)", depois):
        nua = opcao.lstrip("-").lower()
        candidatos = (f'"{opcao.lower()}"', f"'{opcao.lower()}'", f"${nua}", f"${nua.replace('-', '')}")
        assert any(c in fonte for c in candidatos), f"{opcao} citada no ajuda e ausente em {script['arquivo']}"


def test_start_no_grupo_acompanhar_e_observa_e_acompanhar_atualizados():
    por = {s["apelido"]: s for s in ajuda.SCRIPTS}
    texto = {k: " ".join(" ".join(l) for _t, l in s["detalhe"]) for k, s in por.items()}
    assert por["start"]["arquivo"] == "start.ps1" and por["start"]["grupo"] == ajuda.ACOMPANHAR
    for opcao in ("status", "stop", "restart", "logs", "--rede", "--sem-navegador"):
        assert opcao in texto["start"], opcao
    assert "--rede" in texto["observa"] and "start.ps1" in texto["observa"]
    assert "janela=true" in texto["acompanhar"] and "opção" in texto["acompanhar"]
    assert ajuda.procurar("start") == [por["start"]]


def test_porta_ocupada_fala_do_programa_que_ocupa_a_porta_e_nao_do_product_owner():
    # "dono" aqui era o dono da porta (start.ps1: "porta X ocupada por ..."), não a pessoa
    start = next(s for s in ajuda.SCRIPTS if s["apelido"] == "start")
    porta = " ".join(" ".join(l) for t, l in start["detalhe"] if t == "PORTA")
    assert "erro com o programa que ocupa a porta, e nada é encerrado" in porta
    assert "Product Owner" not in porta


# ── Entrada trazida pelo próprio script (ENTRADA_AJUDA) ─────────────────────


def _script(raiz: Path, rel: str, texto: str) -> None:
    arq = raiz / rel
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(texto, encoding="utf-8")


ENTRADA_OK = ('ENTRADA_AJUDA = {"apelido": "faxina", "grupo": "Preparar", "resumo": "Arruma a pasta",\n'
              '                 "detalhe": [["COMO LANÇAR", ["$ faxina.py --ja"]]]}\n')


def test_entrada_propria_aparece_sem_rodar_o_script(tmp_path):
    _script(tmp_path, "tools-bridge/faxina/faxina.py", "raise SystemExit('não podia rodar')\n" + ENTRADA_OK)
    _script(tmp_path, "tools-bridge/.venv/Lib/outro.py", ENTRADA_OK)  # o ambiente nunca é lido
    [e] = ajuda.entradas_proprias(tmp_path)
    assert e["arquivo"] == "tools-bridge/faxina/faxina.py" and e["apelido"] == "faxina"
    assert e["detalhe"] == [("COMO LANÇAR", ["$ faxina.py --ja"])]


def test_sem_o_script_a_ajuda_nao_o_cita(tmp_path):
    (tmp_path / "tools-bridge").mkdir()
    assert ajuda.entradas_proprias(tmp_path) == []
    assert ajuda.entradas_proprias(tmp_path / "nao-existe") == []


@pytest.mark.parametrize("texto", [
    "ENTRADA_AJUDA = dict(apelido='x')\n",  # não é literal
    ENTRADA_OK.replace('"Preparar"', '"Outro grupo"'),
    ENTRADA_OK.replace('"resumo": "Arruma a pasta",', ""),
    "ENTRADA_AJUDA = {\n",  # não compila
    "# ENTRADA_AJUDA só citada\n",
], ids=["nao_literal", "grupo", "sem_resumo", "sintaxe", "so_citada"])
def test_entrada_propria_invalida_fica_de_fora(tmp_path, texto):
    _script(tmp_path, "tools-bridge/faxina/faxina.py", texto)
    assert ajuda.entradas_proprias(tmp_path) == []


def test_script_com_lugar_em_scripts_nao_entra_duas_vezes(tmp_path):
    rel = ajuda.SCRIPTS[0]["arquivo"]
    if not rel.startswith("tools-bridge/"):
        rel = next(s["arquivo"] for s in ajuda.SCRIPTS if s["arquivo"].startswith("tools-bridge/"))
    _script(tmp_path, rel, ENTRADA_OK)
    assert ajuda.entradas_proprias(tmp_path) == []
