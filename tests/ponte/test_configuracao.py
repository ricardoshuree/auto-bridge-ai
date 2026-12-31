"""configuracao.py: o bridge.yaml decide a raiz do Claude Code, a pasta de notas, o nome do servidor
e os nomes das tools; sem ele, ou incompleto, a ponte recusa com o motivo e o campo."""

from __future__ import annotations

import asyncio
import os
import sys

import pytest
from conftest import PASTA_PONTE, escrever_bridge_yaml

import configuracao

# ── a) nomes do servidor e das tools vêm do bridge.yaml ─────────────────────


def test_a_servidor_pelo_stdio_usa_os_nomes_do_bridge_yaml(tmp_path):
    """Sobe o servidor.py de verdade (stdio) com um bridge.yaml de servidor e prefixo próprios:
    o nome anunciado e as seis tools vêm dele. Na ponte copiada sem mudança (item 1), os nomes
    eram fixos (ponte-code, ponte_*) e este teste falhava."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    arq = escrever_bridge_yaml(tmp_path / "ab", servidor="ponte-xyz", prefixo="ponte_xyz_")

    async def conversa():
        params = StdioServerParameters(
            command=sys.executable,
            args=[str(PASTA_PONTE / "servidor.py")],
            env={**os.environ, configuracao.VARIAVEL: str(arq)},
        )
        async with stdio_client(params) as (ler, escrever), ClientSession(ler, escrever) as s:
            inicio = await s.initialize()
            return inicio.serverInfo.name, {t.name for t in (await s.list_tools()).tools}

    nome, tools = asyncio.run(conversa())
    assert nome == "ponte-xyz"
    assert tools == {f"ponte_xyz_{a}" for a in ("entregar", "andamento", "bilhete", "responder", "parar", "placar", "checar")}


def test_a_nomes_das_tools_pela_configuracao(tmp_path):
    cfg = configuracao.carregar(escrever_bridge_yaml(tmp_path, prefixo="ponte_ab_"))
    assert cfg.tools == {
        "entregar": "ponte_ab_entregar",
        "andamento": "ponte_ab_andamento",
        "bilhete": "ponte_ab_bilhete",
        "responder": "ponte_ab_responder",
        "parar": "ponte_ab_parar",
        "placar": "ponte_ab_placar",
        "checar": "ponte_ab_checar",
    }
    with pytest.raises(configuracao.ErroConfiguracao, match="ação desconhecida"):
        cfg.tool("apagar")


# ── b) dois projetos no mesmo Claude Desktop não colidem ─────────────────────


def test_b_dois_bridge_yaml_geram_nomes_que_nao_colidem(tmp_path):
    a = configuracao.carregar(escrever_bridge_yaml(tmp_path / "a", "ponte-autobridge", "ponte_ab_"))
    b = configuracao.carregar(escrever_bridge_yaml(tmp_path / "b", "ponte-marketing", "ponte_mkt_"))
    assert a.servidor != b.servidor
    assert not set(a.tools.values()) & set(b.tools.values())
    # e nenhuma colide com a ponte antiga, de nomes fixos (ponte_entregar…)
    antigas = {f"ponte_{x}" for x in configuracao.ACOES}
    assert not (set(a.tools.values()) | set(b.tools.values())) & antigas


# ── c) raiz do Claude Code a partir de projeto.pasta ─────────────────────────


def test_c_pasta_ponto_e_o_proprio_auto_bridge(tmp_path):
    cfg = configuracao.carregar(escrever_bridge_yaml(tmp_path / "modelo", pasta="."))
    raiz = (tmp_path / "modelo").resolve()
    assert cfg.raiz_projeto == raiz == cfg.raiz_auto_bridge
    assert cfg.notas == raiz / "bridge-notes"
    assert cfg.relativo(cfg.ponte_md) == "bridge-notes/ponte.md"


def test_c_pasta_ponto_ponto_e_o_projeto_que_tem_o_auto_bridge(tmp_path):
    projeto = tmp_path / "projeto-com-auto-bridge"
    cfg = configuracao.carregar(escrever_bridge_yaml(projeto / "auto-bridge", pasta=".."))
    assert cfg.raiz_projeto == projeto.resolve()
    assert cfg.notas == (projeto / "auto-bridge" / "bridge-notes").resolve()
    assert cfg.execucoes == cfg.notas / "execucoes"
    assert cfg.relativo(cfg.andamento_md) == "auto-bridge/bridge-notes/andamento.md"


# ── d) bridge.yaml ausente ou incompleto: recusa com motivo ──────────────────


def test_d_sem_bridge_yaml_recusa(tmp_path):
    with pytest.raises(configuracao.ErroConfiguracao, match="bridge.yaml não encontrado"):
        configuracao.carregar(tmp_path / "bridge.yaml")


def test_d_variavel_de_ambiente_aponta_o_arquivo(tmp_path, monkeypatch):
    arq = escrever_bridge_yaml(tmp_path, servidor="ponte-var")
    monkeypatch.setenv(configuracao.VARIAVEL, str(arq))
    assert configuracao.carregar().servidor == "ponte-var"


@pytest.mark.parametrize("campo", list(configuracao.OBRIGATORIOS))
def test_d_campo_faltando_recusa_com_o_nome_do_campo(tmp_path, campo):
    secao, chave = campo.split(".")
    dados = {"projeto": {"nome": "x", "pasta": "."}, "mcp": {"servidor": "s", "prefixo_tools": "p_"}}
    del dados[secao][chave]
    linhas = [f"{s}:\n" + "".join(f'  {k}: "{v}"\n' for k, v in d.items()) for s, d in dados.items()]
    arq = tmp_path / "bridge.yaml"
    arq.write_text("".join(linhas), encoding="utf-8")
    with pytest.raises(configuracao.ErroConfiguracao, match=f"ausente ou vazio.*{campo}"):
        configuracao.carregar(arq)


def test_d_campo_vazio_ilegivel_e_nomes_invalidos(tmp_path):
    arq = tmp_path / "bridge.yaml"
    arq.write_text('projeto:\n  nome: ""\n  pasta: "."\nmcp:\n  servidor: "s"\n  prefixo_tools: "p_"\n',
                   encoding="utf-8")  # fmt: skip
    with pytest.raises(configuracao.ErroConfiguracao, match="projeto.nome"):
        configuracao.carregar(arq)
    arq.write_text("projeto: [sem: fechar\n", encoding="utf-8")
    with pytest.raises(configuracao.ErroConfiguracao, match="ilegível"):
        configuracao.carregar(arq)
    arq.write_text("- uma lista\n", encoding="utf-8")
    with pytest.raises(configuracao.ErroConfiguracao, match="não é um mapa"):
        configuracao.carregar(arq)
    with pytest.raises(configuracao.ErroConfiguracao, match="mcp.prefixo_tools inválido"):
        configuracao.carregar(escrever_bridge_yaml(tmp_path / "p", prefixo="ponte-ab"))
    with pytest.raises(configuracao.ErroConfiguracao, match="mcp.servidor inválido"):
        configuracao.carregar(escrever_bridge_yaml(tmp_path / "s", servidor="ponte ab"))


def test_d_pasta_do_projeto_que_nao_existe(tmp_path):
    with pytest.raises(configuracao.ErroConfiguracao, match="não existe"):
        configuracao.carregar(escrever_bridge_yaml(tmp_path / "ab", pasta="../nao-existe"))


# ── e) o freio aposentado (teste por risco: dinheiro) ──


def _com_custo(tmp_path, custo: str | None):
    arq = escrever_bridge_yaml(tmp_path / "ab")
    if custo is not None:
        with arq.open("a", encoding="utf-8") as f:
            f.write(custo)
    return arq


def test_e_configuracao_nao_tem_mais_freio():
    assert not hasattr(configuracao, "FREIO_PADRAO_USD") and not hasattr(configuracao, "freio_do_lote")
    assert "freio_lote_usd" not in configuracao.Configuracao.__dataclass_fields__


@pytest.mark.parametrize(
    "custo",
    [None, "custo:\n  teto_lote_usd: 8\n", "custo:\n  freio_lote_usd: null\n", "custo:\n  freio_lote_usd:\n", "custo: 12\n"],
)
def test_e_sem_freio_com_valor_nao_ha_aviso(tmp_path, custo):
    arq = _com_custo(tmp_path, custo)
    configuracao.carregar(arq)  # carrega
    assert configuracao.freio_aposentado(configuracao.ler_dados(arq), arq) is None


@pytest.mark.parametrize("valor", ["12", "5.5", "0", "-1", '"doze"', "doze", "true", ".inf", ".nan", "[12]"])
def test_e_freio_com_valor_carrega_e_avisa_que_foi_aposentado(tmp_path, valor):
    """Número ou valor inválido no campo aposentado: carrega igual (nada derruba) e o aviso diz que o
    campo não tem efeito e que se para pelo botão."""
    arq = _com_custo(tmp_path, f"custo:\n  teto_lote_usd: 8\n  freio_lote_usd: {valor}\n")
    cfg = configuracao.carregar(arq)
    assert cfg.nome_projeto
    aviso = configuracao.freio_aposentado(configuracao.ler_dados(arq), arq)
    assert "custo.freio_lote_usd" in aviso and "aposentado" in aviso and "botão Parar" in aviso
    assert configuracao.teto_do_lote(configuracao.ler_dados(arq), arq) == 8


def test_e_freio_aposentado_nunca_levanta():
    for dados in ({}, {"custo": None}, {"custo": [1]}, {"custo": {"freio_lote_usd": object()}}, None):
        configuracao.freio_aposentado(dados)


def test_modelo_e_template_sem_freio():
    """O freio saiu do bridge.yaml do modelo e do templates\\bridge.yaml; o aviso fica."""
    raiz = PASTA_PONTE.parents[1]
    for arq in (raiz / "bridge.yaml", raiz / "templates" / "bridge.yaml"):
        texto = arq.read_text(encoding="utf-8")
        assert "freio" not in texto and "max_budget" not in texto, arq
        assert "  teto_lote_usd:" in texto, arq
        assert configuracao.freio_aposentado(configuracao.ler_dados(arq), arq) is None
    assert configuracao.carregar(raiz / "bridge.yaml").nome_projeto == "auto-bridge"


# ── Parada automática ────────────────────────────────────────────────────────


@pytest.mark.parametrize(("custo", "esperado"), [(None, None), ("custo:\n  teto_lote_usd: 8\n", None),
                                                 ("custo:\n  parada_lote_usd: null\n", None),
                                                 ("custo:\n  parada_lote_usd:\n", None),
                                                 ("custo:\n  parada_lote_usd: 12\n", 12),
                                                 ("custo:\n  parada_lote_usd: 2.5\n", 2.5)])  # fmt: skip
def test_parada_desligada_por_padrao_e_numero_quando_ligada(tmp_path, custo, esperado):
    arq = _com_custo(tmp_path, custo)
    configuracao.carregar(arq)
    assert configuracao.parada_do_lote(configuracao.ler_dados(arq), arq) == esperado


@pytest.mark.parametrize(("valor", "motivo"), [("0", "precisa ser maior que zero"), ("-1", "precisa ser maior que zero"),
                                               ("doze", "não é um número"), ("true", "é um booleano, não um número"),
                                               (".inf", "não é um número finito")])  # fmt: skip
def test_parada_invalida_nao_derruba_o_carregamento_e_levanta_so_ao_ler(tmp_path, valor, motivo):
    arq = _com_custo(tmp_path, f"custo:\n  teto_lote_usd: 8\n  parada_lote_usd: {valor}\n")
    assert configuracao.carregar(arq).nome_projeto  # carrega
    with pytest.raises(configuracao.LimiteInvalido) as e:
        configuracao.parada_do_lote(configuracao.ler_dados(arq), arq)
    assert e.value.campo == "custo.parada_lote_usd" and e.value.motivo == motivo
    assert "null para Sprint sem parada automática" in str(e.value)
    assert configuracao.teto_do_lote(configuracao.ler_dados(arq), arq) == 8


def test_modelo_e_template_com_a_parada_desligada():
    """O bridge.yaml do modelo e o templates\\bridge.yaml têm a linha, com null e o comentário."""
    raiz = PASTA_PONTE.parents[1]
    for arq in (raiz / "bridge.yaml", raiz / "templates" / "bridge.yaml"):
        linha = next(x for x in arq.read_text(encoding="utf-8").splitlines() if "parada_lote_usd:" in x)
        # o comentário do modelo da instalação já diz "tarefa" (os nomes do Scrum); o da oficina ainda diz "item"
        assert linha.startswith("  parada_lote_usd: null") and "#" in linha and ("fim do item" in linha or "fim da tarefa" in linha), arq
        assert configuracao.parada_do_lote(configuracao.ler_dados(arq), arq) is None


# ── f) o quadro do Backlog.md: kanban.pasta e kanban.etapas ──


def _com_kanban(tmp_path, kanban: str, pasta: str = ".."):
    projeto = tmp_path / "projeto"
    arq = escrever_bridge_yaml(projeto / "auto-bridge", pasta=pasta)
    arq.write_text(arq.read_text(encoding="utf-8") + kanban, encoding="utf-8")
    return projeto.resolve(), arq


def test_kanban_ausente_e_o_quadro_do_auto_bridge_com_as_colunas_do_metodo(tmp_path):
    projeto, arq = _com_kanban(tmp_path, "")
    cfg = configuracao.carregar(arq)
    assert cfg.kanban_pasta == projeto / "auto-bridge" / "bridge-notes" / "backlog"
    assert cfg.kanban_pasta_definida is False
    assert cfg.kanban_etapas == {"especificar": "Especificar", "execucao": "Em execução", "teste": "Em teste",
                                 "entregue": "Entregue", "a_fazer": "A fazer"}  # fmt: skip


def test_kanban_pasta_null_e_relativa_a_raiz_do_projeto(tmp_path):
    projeto, arq = _com_kanban(tmp_path, "kanban:\n  pasta: null\n")
    assert configuracao.carregar(arq).kanban_pasta == projeto / "auto-bridge" / "bridge-notes" / "backlog"
    projeto, arq = _com_kanban(tmp_path, 'kanban:\n  pasta: "docs/quadro"\n')
    cfg = configuracao.carregar(arq)
    assert cfg.kanban_pasta == projeto / "docs" / "quadro" and cfg.kanban_pasta_definida is True


@pytest.mark.parametrize("pasta", ['"../fora"', '"backlog/../../fora"', "ABS"])
def test_kanban_pasta_fora_da_raiz_do_projeto_e_erro_com_o_campo(tmp_path, pasta):
    if pasta == "ABS":
        pasta = '"' + str(tmp_path / "outro").replace("\\", "/") + '"'
    _projeto, arq = _com_kanban(tmp_path, f"kanban:\n  pasta: {pasta}\n")
    with pytest.raises(configuracao.ErroConfiguracao, match="kanban.pasta.*fora da raiz do projeto"):
        configuracao.carregar(arq)


@pytest.mark.parametrize("pasta", ['""', "12", "[a, b]", "true"])
def test_kanban_pasta_que_nao_e_caminho_e_erro_com_o_campo(tmp_path, pasta):
    _projeto, arq = _com_kanban(tmp_path, f"kanban:\n  pasta: {pasta}\n")
    with pytest.raises(configuracao.ErroConfiguracao, match="kanban.pasta inválido"):
        configuracao.carregar(arq)


def test_kanban_pasta_por_atalho_do_sistema_para_fora_e_erro(tmp_path):
    projeto, arq = _com_kanban(tmp_path, 'kanban:\n  pasta: "atalho"\n')
    fora = tmp_path / "fora"
    fora.mkdir()
    _atalho(projeto / "atalho", fora)
    with pytest.raises(configuracao.ErroConfiguracao, match="fora da raiz do projeto"):
        configuracao.carregar(arq)


def _atalho(atalho, alvo):
    """Atalho do sistema para uma pasta: link simbólico; sem permissão, junção do Windows."""
    try:
        os.symlink(alvo, atalho, target_is_directory=True)
        return
    except OSError:
        pass
    try:
        import _winapi

        _winapi.CreateJunction(str(alvo), str(atalho))
    except (ImportError, OSError):
        pytest.skip("sem como criar atalho do sistema nesta máquina")


def test_kanban_etapas_parciais_null_e_proprias(tmp_path):
    _projeto, arq = _com_kanban(
        tmp_path, 'kanban:\n  etapas:\n    execucao: "Doing"\n    teste: null\n    entregue: ""\n')
    etapas = configuracao.carregar(arq).kanban_etapas
    assert etapas == {"especificar": "Especificar", "execucao": "Doing", "teste": None, "entregue": None,
                      "a_fazer": "A fazer"}  # fmt: skip


@pytest.mark.parametrize("etapas, trecho", [
    ('  etapas:\n    revisar: "R"\n', "kanban.etapas.revisar desconhecida"),
    ("  etapas: [a, b]\n", "kanban.etapas .*não é um mapa"),
    ("  etapas:\n    teste: 3\n", "kanban.etapas.teste inválido"),
])  # fmt: skip
def test_kanban_etapas_invalidas_sao_erro_com_o_campo(tmp_path, etapas, trecho):
    _projeto, arq = _com_kanban(tmp_path, "kanban:\n" + etapas)
    with pytest.raises(configuracao.ErroConfiguracao, match=trecho):
        configuracao.carregar(arq)


def test_modelo_e_template_com_pasta_null_e_as_cinco_etapas():
    raiz = PASTA_PONTE.parents[1]
    for arq in (raiz / "bridge.yaml", raiz / "templates" / "bridge.yaml"):
        dados = configuracao.ler_dados(arq)
        assert dados["kanban"]["pasta"] is None, arq
        assert configuracao.etapas_do_kanban(dados, arq) == {
            e: configuracao.COLUNAS_DO_METODO[e] for e in configuracao.ETAPAS}, arq


def _escrever(arq, texto):
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(texto, encoding="utf-8")


def test_achar_quadro_nos_tres_formatos_e_sem_quadro(tmp_path):
    raiz = tmp_path / "p1"
    raiz.mkdir()
    assert configuracao.achar_quadro(raiz) == (None, [])
    _escrever(raiz / ".backlog" / "config.yml", 'statuses: ["A", "B"]\n')
    q, _ = configuracao.achar_quadro(raiz)
    assert q.pasta == (raiz / ".backlog").resolve() and q.formato == ".backlog\\config.yml"
    _escrever(raiz / "backlog" / "config.yml", 'statuses: ["A"]\n')
    q, _ = configuracao.achar_quadro(raiz)
    assert q.pasta == (raiz / "backlog").resolve() and q.formato == "backlog\\config.yml"
    (raiz / "trabalho" / "quadro").mkdir(parents=True)
    _escrever(raiz / "backlog.config.yml", 'backlog_directory: "trabalho/quadro"\nstatuses: ["X"]\n')
    q, avisos = configuracao.achar_quadro(raiz)
    assert q.pasta == (raiz / "trabalho" / "quadro").resolve() and q.config == (raiz / "backlog.config.yml").resolve()
    assert avisos == []
    assert configuracao.config_do_quadro(q.pasta, raiz) == (raiz / "backlog.config.yml").resolve()
    assert configuracao.colunas_do_quadro(q.config) == ["X"]


@pytest.mark.parametrize("conteudo, trecho", [
    ("statuses: []\n", "sem backlog_directory"),
    ('backlog_directory: "../fora"\n', "fora da raiz"),
    ('backlog_directory: "nao-existe"\n', "não existe"),
    ("backlog_directory: [\n", "ilegível"),
])  # fmt: skip
def test_backlog_config_na_raiz_que_nao_serve_avisa_e_segue_para_as_pastas(tmp_path, conteudo, trecho):
    raiz = tmp_path / "p"
    _escrever(raiz / "backlog.config.yml", conteudo)
    q, avisos = configuracao.achar_quadro(raiz)
    assert q is None and any(trecho in a for a in avisos), avisos
    _escrever(raiz / "backlog" / "config.yml", "statuses: []\n")
    q, _ = configuracao.achar_quadro(raiz)
    assert q.formato == "backlog\\config.yml"


def test_casar_etapas_sem_diferenca_de_maiuscula_e_com_o_nome_do_quadro():
    etapas, sem = configuracao.casar_etapas(["a FAZER", "Em Execução", "Revisão", "entregue"])
    assert etapas == {"especificar": None, "execucao": "Em Execução", "teste": None, "entregue": "entregue",
                      "a_fazer": "a FAZER"}  # fmt: skip
    assert sem == ["especificar", "teste"]
    assert configuracao.casar_etapas(["To Do", "In Progress", "Done"])[1] == list(configuracao.ETAPAS)


def test_colunas_do_quadro_sem_statuses_e_as_do_backlog_md(tmp_path):
    arq = tmp_path / "config.yml"
    _escrever(arq, "project_name: x\n")
    assert configuracao.colunas_do_quadro(arq) == ["To Do", "In Progress", "Done"]
    _escrever(arq, "statuses: texto\n")
    with pytest.raises(configuracao.ErroConfiguracao, match="não é uma lista"):
        configuracao.colunas_do_quadro(arq)


# ── A autonomia do chat (autonomia, no primeiro nível) ───────────────────────


def _com_autonomia(tmp_path, linha: str | None):
    arq = escrever_bridge_yaml(tmp_path / "ab")
    if linha is not None:
        with arq.open("a", encoding="utf-8") as f:
            f.write(linha)
    return arq


def test_autonomia_no_modelo_e_no_template_logo_depois_do_bloco_projeto():
    """O campo fica no primeiro nível, logo depois do bloco projeto, true de fábrica, com o comentário
    que explica os dois valores; os dois arquivos seguem em CRLF."""
    raiz = PASTA_PONTE.parents[1]
    for arq in (raiz / "bridge.yaml", raiz / "templates" / "bridge.yaml"):
        dados = configuracao.ler_dados(arq)
        chaves = list(dados)
        assert chaves[chaves.index("projeto") + 1] == "autonomia", arq
        assert dados["autonomia"] is True
        linhas = arq.read_bytes().decode("utf-8").split("\r\n")
        k = next(i for i, x in enumerate(linhas) if x.startswith("autonomia:"))
        assert linhas[k].startswith("autonomia: true ") and "# true:" in linhas[k] and "Entregue" in linhas[k], arq
        assert linhas[k + 1].lstrip().startswith("# false:") and ("esperam o dono" in linhas[k + 1] or "esperam o Product Owner" in linhas[k + 1]), arq
        assert linhas[k + 1].index("#") == linhas[k].index("#"), arq
        assert linhas[k - 1].startswith("  "), arq  # a última linha do bloco projeto
        assert b"\n" not in arq.read_bytes().replace(b"\r\n", b""), arq
        assert configuracao.autonomia_do_projeto(dados, arq) == (True, None)


def test_autonomia_ausente_vale_false_sem_aviso(tmp_path):
    """Cópia já instalada, sem o campo: desligada, sem aviso."""
    arq = _com_autonomia(tmp_path, None)
    assert configuracao.autonomia_do_projeto(configuracao.ler_dados(arq), arq) == (False, None)
    assert configuracao.autonomia(arq) == (False, None)


@pytest.mark.parametrize(("linha", "esperado"), [("autonomia: true\n", True), ("autonomia: True\n", True),
                                                 ("autonomia: TRUE\n", True), ("autonomia: false\n", False),
                                                 ("autonomia: False  # comentário\n", False)])  # fmt: skip
def test_autonomia_true_ou_false_tambem_com_maiuscula(tmp_path, linha, esperado):
    arq = _com_autonomia(tmp_path, linha)
    assert configuracao.autonomia(arq) == (esperado, None)


@pytest.mark.parametrize(("linha", "valor", "motivo"), [
    ("autonomia: sim\n", "'sim'", "é um texto, não true nem false"),
    ('autonomia: "true"\n', "'true'", "é um texto, não true nem false"),
    ("autonomia: 1\n", "1", "é um número, não true nem false"),
    ("autonomia: 0\n", "0", "é um número, não true nem false"),
    ("autonomia:\n", "None", "está vazio"),
    ('autonomia: ""\n', "''", "está vazio"),
    ("autonomia: [true]\n", "[True]", "não é true nem false"),
])  # fmt: skip
def test_autonomia_invalida_vale_false_com_campo_valor_e_motivo(tmp_path, linha, valor, motivo):
    """Outro valor: vale false e o aviso diz o campo, o valor e o motivo; carregar nunca cai por ele."""
    arq = _com_autonomia(tmp_path, linha)
    assert configuracao.carregar(arq).nome_projeto  # nunca derruba a ponte
    ligada, aviso = configuracao.autonomia(arq)
    assert ligada is False
    assert aviso.startswith(f"autonomia inválido no bridge.yaml ({arq}): {valor} ({motivo}).")
    assert "Vale false até corrigir" in aviso and "autonomia: true" in aviso and "autonomia: false" in aviso


def test_autonomia_lida_do_disco_a_cada_chamada(tmp_path):
    """Mudar o valor vale na consulta seguinte, sem reiniciar nada."""
    arq = _com_autonomia(tmp_path, "autonomia: true\n")
    assert configuracao.autonomia(arq) == (True, None)
    arq.write_text(arq.read_text(encoding="utf-8").replace("autonomia: true", "autonomia: false"), encoding="utf-8")
    assert configuracao.autonomia(arq) == (False, None)
    arq.write_text(arq.read_text(encoding="utf-8").replace("autonomia: false", "autonomia: sim"), encoding="utf-8")
    assert configuracao.autonomia(arq)[0] is False and configuracao.autonomia(arq)[1]
    arq.write_text(arq.read_text(encoding="utf-8").replace("autonomia: sim", "autonomia: true"), encoding="utf-8")
    assert configuracao.autonomia(arq) == (True, None)


def test_autonomia_com_bridge_yaml_ilegivel_vale_false_com_aviso_sem_levantar(tmp_path):
    arq = tmp_path / "bridge.yaml"
    arq.write_text("projeto: [\n", encoding="utf-8")
    ligada, aviso = configuracao.autonomia(arq)
    assert ligada is False and "autonomia" in aviso and "ilegível" in aviso
    ligada, aviso = configuracao.autonomia(tmp_path / "nao-existe.yaml")
    assert ligada is False and aviso
