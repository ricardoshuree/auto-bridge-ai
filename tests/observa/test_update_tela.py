"""A tela da aba Update (o trecho puro do observa.html, entre os marcadores update:puro, rodado no Node): os estados do
desenho aprovado (docs\\planejamento\\update_prototipo.html), com os textos dele. Sem navegador e sem servidor: cada
caso é a resposta do GET /api/atualizacao, e a tela é o HTML que a página põe. Sem Node, o teste é pulado."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = RAIZ / "tools-bridge" / "observa" / "observa.html"
NODE = shutil.which("node")
sys.path.insert(0, str(RAIZ / "tools-bridge" / "observa"))

pytestmark = pytest.mark.skipif(NODE is None, reason="sem Node nesta máquina")

AGORA = "2026-12-31T23:10:00-03:00"
HOJE = "2026-12-31T22:55:00-03:00"
CONSULTA = {"ligada": True, "consultando": False, "publicada": "0.8.0", "conferida_em": HOJE, "tentada_em": HOJE, "erro": None,
            "hora_no_futuro": False, "novidades": [{"versao": "0.8.0", "itens": ["A aba Update: atualizar com um clique.", "O tester mais econômico."]}]}  # fmt: skip
BASE = {"copia": True, "versao": "0.7.0", "pode_mexer": True, "iniciado_em": HOJE, "consulta": CONSULTA, "estado": "nova", "ha_nova": True, "sprints": []}


def _etapas(k: int, estado_k: str = "rodando") -> list[dict]:
    import atualizar

    saida = []
    for n, (grupo, texto) in enumerate(atualizar.textos("0.8.0")):
        e = "feito" if n < k else estado_k if n == k else "espera"
        saida.append({"grupo": grupo, "texto": texto, "estado": e, "nota": "commit abc1234" if n == 11 and e == "feito" else None})
    return saida


def _trecho() -> str:
    texto = PAGINA.read_text(encoding="utf-8")
    m = re.search(r"// update:puro:inicio[^\n]*\n(.*?)// update:puro:fim", texto, re.S)
    assert m, "faltam os marcadores update:puro na página"
    return m.group(1)


def telas(casos: list[dict]) -> list[dict]:
    """[{html, sino}] de cada caso, pelo uTela da página, no Node."""
    js = _trecho() + "\nconst casos=JSON.parse(require('fs').readFileSync(0,'utf8'));\nprocess.stdout.write(JSON.stringify(casos.map(c=>uTela(c," + json.dumps(AGORA) + "))));"
    r = subprocess.run([NODE, "-e", js], input=json.dumps(casos), capture_output=True, text=True, encoding="utf-8", timeout=60, check=False,
                       env={"TZ": "America/Sao_Paulo", "SYSTEMROOT": "C:\\Windows", "PATH": ""})  # fmt: skip
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def tela(d: dict) -> dict:
    return telas([d])[0]


def _texto(html: str) -> str:
    import html as h

    return re.sub(r"\s+", " ", h.unescape(re.sub(r"<[^>]+>", " ", html))).strip()


def _botoes(html: str) -> list[tuple[str, str, bool]]:
    """(data-u ou data-c, texto, desligado) de cada botão."""
    return [(m.group(2) or m.group(3), _texto(m.group(4)), " disabled" in m.group(1))
            for m in re.finditer(r'<button([^>]*?(?:data-u="([^"]+)"|data-c="([^"]+)")[^>]*)>(.*?)</button>', html)]  # fmt: skip


def test_versao_nova_com_o_que_mudou_o_aviso_e_um_botao():
    r = tela(BASE)
    t = _texto(r["html"])
    assert r["sino"] is True
    assert t.startswith("Há uma versão nova: 0.8.0 Você está na 0.7.0 · conferido hoje às 22:55 · conferir agora")
    assert "A aba Update: atualizar com um clique. O tester mais econômico." in t
    assert "O Claude Desktop vai fechar e abrir sozinho, em todos os projetos. Envie antes o que estiver escrevendo no chat." in t
    assert _botoes(r["html"]) == [("conferir", "conferir agora", False), ("atualizar", "Atualizar para a 0.8.0", False)]


def test_espera_com_o_botao_desligado_e_o_nome_do_projeto():
    r = tela({**BASE, "sprints": [{"projeto": "outro <b>projeto</b>", "execucao": "1"}]})
    t = _texto(r["html"])
    assert "Espere para atualizar: há uma Sprint rodando no projeto outro <b>projeto</b>." in t
    assert "<b>projeto</b>" not in r["html"]  # escapado
    assert ("atualizar", "Atualizar para a 0.8.0", True) in _botoes(r["html"])
    dois = _texto(tela({**BASE, "sprints": [{"projeto": "A", "execucao": "1"}, {"projeto": "B", "execucao": "2"}]})["html"])
    assert "há uma Sprint rodando nos projetos A e B." in dois


def test_varias_versoes_novas_cada_uma_com_o_numero():
    nov = [{"versao": "0.9.0", "itens": ["Nove."]}, {"versao": "0.8.0", "itens": ["Oito."]}]
    t = _texto(tela({**BASE, "consulta": {**CONSULTA, "publicada": "0.9.0", "novidades": nov}})["html"])
    assert "0.9.0 Nove. 0.8.0 Oito." in t


def test_na_versao_mais_nova_sem_botao_de_atualizar():
    r = tela({**BASE, "estado": "em_dia", "ha_nova": False, "consulta": {**CONSULTA, "publicada": "0.7.0"}})
    assert r["sino"] is False
    assert _texto(r["html"]) == "Você está na versão mais nova: 0.7.0 Conferido hoje às 22:55 · conferir agora"
    assert [b[0] for b in _botoes(r["html"])] == ["conferir"]


def test_nunca_diz_em_dia_sem_conferir():
    for c in ({**CONSULTA, "publicada": None, "conferida_em": None, "erro": "sem internet, ou sem acesso ao GitHub"},
              {**CONSULTA, "publicada": None, "conferida_em": None, "tentada_em": None},
              {**CONSULTA, "publicada": None, "conferida_em": None, "consultando": True},
              {**CONSULTA, "publicada": None, "conferida_em": None, "hora_no_futuro": True}):  # fmt: skip
        t = _texto(tela({**BASE, "estado": "sem_conferir", "ha_nova": False, "consulta": c})["html"])
        assert "mais nova" not in t and "em dia" not in t and t.startswith("Você está na 0.7.0"), t
    t = _texto(tela({**BASE, "estado": "sem_conferir", "ha_nova": False,
                     "consulta": {**CONSULTA, "publicada": None, "conferida_em": None, "erro": "sem internet, ou sem acesso ao GitHub"}})["html"])  # fmt: skip
    assert "Não consegui conferir hoje às 22:55: sem internet, ou sem acesso ao GitHub. Ainda não houve uma conferência certa." in t


def test_falha_da_consulta_com_a_hora_da_ultima_certa():
    c = {**CONSULTA, "conferida_em": "2026-12-30T10:00:00-03:00", "tentada_em": HOJE, "erro": "o GitHub respondeu com o erro 503"}
    t = _texto(tela({**BASE, "consulta": c})["html"])
    assert "conferido ontem às 10:00" in t
    assert "Não consegui conferir hoje às 22:55: o GitHub respondeu com o erro 503. A última conferência certa foi ontem às 10:00." in t


def test_publicada_menor_e_desligada():
    t = _texto(tela({**BASE, "estado": "publicada_menor", "ha_nova": False, "consulta": {**CONSULTA, "publicada": "0.6.1"}})["html"])
    assert "A versão publicada no GitHub é a 0.6.1, mais antiga que a sua: não há o que atualizar." in t
    r = tela({**BASE, "estado": "desligada", "ha_nova": False, "consulta": {**CONSULTA, "ligada": False}})
    assert "Conferir sozinho está desligado: nenhuma consulta ao GitHub sai deste computador" in _texto(r["html"])
    assert _botoes(r["html"]) == [] and 'href="#config"' in r["html"]


def test_de_outro_aparelho_nenhum_botao_que_mexe():
    for d in (BASE, {**BASE, "andamento": {"vale": True, "estado": "falha", "etapa": 9, "para": "0.8.0", "de": "0.7.0", "etapas": _etapas(9, "falha"),
                                           "motivo": "x", "voltou": True}}):  # fmt: skip
        r = tela({**d, "pode_mexer": False})
        assert [b for b in _botoes(r["html"]) if b[0] in ("atualizar", "reiniciar", "conferir")] == []
        assert "De outro aparelho, esta aba só mostra" in _texto(r["html"])


def test_na_oficina_e_no_modelo_diz_que_aqui_nao_se_atualiza():
    r = tela({"copia": False, "versao": "0.7.0", "pode_mexer": True, "motivo": "Esta pasta é a do próprio auto-bridge: aqui não se atualiza por esse caminho."})
    assert r["sino"] is False and "aqui não se atualiza por esse caminho" in _texto(r["html"]) and _botoes(r["html"]) == []


def test_atualizando_com_a_lista_das_16_etapas_em_tres_grupos():
    r = tela({**BASE, "andamento": {"vale": True, "estado": "rodando", "etapa": 5, "para": "0.8.0", "de": "0.7.0", "etapas": _etapas(5)}})
    t = _texto(r["html"])
    assert t.startswith("Atualizando para a 0.8.0 Etapa 6 de 16. Pode deixar esta página aberta: ela acompanha até o fim.")
    assert re.findall(r'class="u-gr">([^<]+)<', r["html"]) == ["Conferir", "Atualizar", "Reiniciar"]
    assert r["html"].count('class="u-ps u-ok"') == 5 and r["html"].count('class="u-ps u-run"') == 1 and r["html"].count("<i>○</i>") == 10
    assert "Criar o branch auto-bridge-0-8-0" in t and _botoes(r["html"]) == []


def test_falha_antes_do_commit_tudo_voltou_e_tentar_de_novo():
    a = {"vale": True, "estado": "falha", "etapa": 9, "para": "0.8.0", "de": "0.7.0", "etapas": _etapas(9, "falha"), "voltou": True,
         "motivo": "Atualizar as ferramentas: sem internet para baixar uma biblioteca.", "acao": "Confira a conexão e tente de novo."}  # fmt: skip
    r = tela({**BASE, "andamento": a})
    t = _texto(r["html"])
    assert t.startswith("Não atualizei: parou na etapa 10 de 16 Tudo voltou como estava, na 0.7.0. Atualizar as ferramentas: sem internet")
    assert _botoes(r["html"]) == [("atualizar", "Tentar de novo", False)] and r["html"].count('class="u-ps u-falha"') == 1
    assert 'class="u-f e"' in r["html"]


def test_falha_depois_do_commit_nao_diz_que_voltou():
    a = {"vale": True, "estado": "falha", "etapa": 14, "para": "0.8.0", "de": "0.7.0", "etapas": _etapas(14, "falha"), "instalada": True, "commit": "abc1234",
         "motivo": "Abrir o Claude Desktop: o Windows não abriu o aplicativo.", "acao": "Abra o Claude Desktop pelo menu Iniciar."}  # fmt: skip
    r = tela({**BASE, "andamento": a})
    t = _texto(r["html"])
    assert t.startswith("A 0.8.0 ficou instalada, mas parou na etapa 15 de 16 A atualização em si terminou (commit abc1234).")
    assert "Tudo voltou" not in t and "pelo menu Iniciar" in t
    assert _botoes(r["html"]) == [("reiniciar", "Continuar de onde parou", False)]


def test_computador_desligou_no_meio_diz_onde_parou():
    a = {"vale": True, "estado": "parou", "etapa": 6, "para": "0.8.0", "de": "0.7.0", "etapas": _etapas(6), "parou_em": HOJE,
         "motivo": "Ela parou no meio da troca dos arquivos, sem voltar atrás.", "acao": "Confira com git status."}  # fmt: skip
    r = tela({**BASE, "andamento": a})
    t = _texto(r["html"])
    assert t.startswith("A atualização parou na etapa 7 de 16 O processo que atualizava terminou antes do fim, hoje às 22:55 (o computador desligou, ou ele foi fechado).")
    assert "Atualizando" not in t


def test_falta_reiniciar_com_sprint_rodando():
    a = {"vale": True, "estado": "falta_reiniciar", "etapa": 13, "para": "0.8.0", "de": "0.7.0", "etapas": _etapas(13, "espera"),
         "motivo": "Não fechei o Claude Desktop: havia uma Sprint rodando."}  # fmt: skip
    r = tela({**BASE, "sprints": [{"projeto": "P", "execucao": "1"}], "andamento": a})
    t = _texto(r["html"])
    assert t.startswith("A 0.8.0 está instalada; falta reiniciar o Claude Desktop Não fechei o Claude Desktop")
    assert _botoes(r["html"]) == [("reiniciar", "Reiniciar o Claude Desktop agora", True)]


def test_pronto_com_o_soul_em_ambar_e_a_conversa_nova():
    fim = {"soul_mudou": True, "soul": "# Instruções <b>\n\ncorpo", "pedido": "O auto-bridge foi atualizado para a 0.8.0."}
    a = {"vale": True, "estado": "pronto", "etapa": 16, "para": "0.8.0", "de": "0.7.0", "etapas": _etapas(16), "fim_em": "2026-12-31T22:58:00-03:00", "fim": fim}
    r = tela({**BASE, "versao": "0.8.0", "estado": "em_dia", "ha_nova": False, "andamento": a})
    t = _texto(r["html"])
    assert r["sino"] is False
    assert t.startswith("Pronto: você está na 0.8.0 Atualizado hoje às 22:58. O Claude Desktop já abriu com a versão nova.")
    assert "Falta só você São duas colagens dentro do Claude, onde o observa não alcança." in t
    assert "1. Cole as Instruções do Project (soul.md) O texto mudou nesta versão." in t and "2. Comece uma conversa nova" in t
    assert '<pre class="u-sm" id="u-soul" tabindex="0"># Instruções &lt;b&gt;' in r["html"]  # a caixa âmbar, escapada
    assert "O que foi feito 16 etapas cumpridas" in t
    assert _botoes(r["html"]) == [("i", "Copiar", False), ("c", "Copiar", False)]


def test_pronto_sem_mudar_o_soul_e_com_etapas_que_nao_se_aplicavam():
    etapas = _etapas(16)
    etapas[3] = {**etapas[3], "estado": "nao_se_aplica", "nota": "não havia mudança"}
    a = {"vale": True, "estado": "pronto", "etapa": 16, "para": "0.8.0", "de": "0.7.0", "etapas": etapas, "fim_em": HOJE,
         "fim": {"soul_mudou": False, "soul": None, "pedido": "x"}}  # fmt: skip
    r = tela({**BASE, "versao": "0.8.0", "estado": "em_dia", "ha_nova": False, "andamento": a})
    t = _texto(r["html"])
    assert "É uma colagem" in t and "✓ O texto não mudou nesta versão: não precisa colar de novo." in t
    assert "15 etapas cumpridas, e 1 não se aplicava" in t and 'id="u-soul"' not in r["html"]
    assert _botoes(r["html"]) == [("c", "Copiar", False)]


def test_andamento_que_nao_vale_mais_nao_aparece():
    a = {"vale": False, "estado": "falha", "etapa": 9, "para": "0.8.0", "de": "0.7.0", "etapas": _etapas(9, "falha")}
    assert _texto(tela({**BASE, "andamento": a})["html"]).startswith("Há uma versão nova: 0.8.0")


def test_todo_texto_de_fora_e_escapado():
    mau = '<img src=x onerror="window.X=1">'
    d = {**BASE, "versao": mau, "consulta": {**CONSULTA, "publicada": "0.8.0", "erro": mau, "tentada_em": AGORA,
                                             "novidades": [{"versao": "0.8.0", "itens": [mau]}]}}  # fmt: skip
    a = {"vale": True, "estado": "falha", "etapa": 1, "para": mau, "de": mau, "voltou": True, "motivo": mau, "acao": mau,
         "etapas": [{"grupo": mau, "texto": mau, "estado": "falha", "nota": mau}]}  # fmt: skip
    for x in telas([d, {**d, "andamento": a}, {"copia": False, "versao": mau, "motivo": mau}]):
        assert "<img" not in x["html"]


def test_as_classes_da_tela_sao_so_da_aba():
    texto = PAGINA.read_text(encoding="utf-8")
    css = texto[: texto.index("</style>")]
    for classe in ("u-ps", "u-gr", "u-vc", "u-sm", "u-f", "u-nv", "u-ac"):
        regras = re.findall(r"([^{}]*\." + classe + r"\b[^{}]*)\{", css)
        assert regras and all(r.strip().startswith("#aba-update") or "#aba-update" in r for r in regras), (classe, regras)
