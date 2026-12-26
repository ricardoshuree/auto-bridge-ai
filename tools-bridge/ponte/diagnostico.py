r"""
tools-bridge/ponte/diagnostico.py — as conferências em Python do doctor. Só lê.

Chamado pelo doctor.ps1 (na raiz do auto-bridge) quando o tools-bridge\.venv existe; também roda
sozinho:
    tools-bridge\.venv\Scripts\python.exe tools-bridge\ponte\diagnostico.py

Uma linha por conferência, com ✅, ⚠️ ou ❌; em cada ⚠️ ou ❌, a linha seguinte ("   → …") diz o
comando ou a ação que resolve. Código de saída 0 sem ❌; 1 com algum ❌.

Conferências:
  - bridge.yaml carrega (configuracao.carregar) e não tem valor-modelo entre <sinais> (⚠️, com o
    campo); custo.freio_lote_usd com valor (campo aposentado) → ⚠️ dizendo que não
    tem efeito e que se para pelo botão Parar (null ou ausente: nada); custo.teto_lote_usd (o
    aviso) inválido → ❌ com o campo, o valor e o motivo; custo.parada_lote_usd (a
    parada automática) inválida → ❌, menor ou igual ao aviso → ⚠️, ligada → ✅ (a regra única
    de configuracao.py, a mesma que a entrega usa para recusar);
  - o quadro do Backlog.md: ✅ com o caminho do quadro e as etapas com coluna;
    ⚠️ com etapa sem coluna (kanban.etapas null, ou nome que o quadro não tem) ou sem configuração
    legível; kanban.pasta com valor e pasta que não existe → ❌; kanban.pasta null e o quadro do
    auto-bridge ainda não criado → ⚠️ (com o comando backlog init);
  - bridge-notes\soul.md e bridge-notes\CLAUDE.md sem {{ }} sobrando (quando existem);
  - no projeto do cliente (projeto.pasta ".."): a linha de import no CLAUDE.md da raiz e as linhas
    do método no .gitignore da raiz;
  - porta_observa (null: 8701) igual à de outro auto-bridge registrado no Claude Desktop (⚠️);
  - registro no Claude Desktop (registrar.situacao_registro): registrado ✅, ausente ⚠️ (com o
    comando do registrar.py), diferente ❌ (apontando para outro servidor.py: só a linha de colisão,
    uma linha para a mesma causa);
  - colisão: outro servidor do Desktop com o mesmo nome apontando para outro servidor.py, ou outro
    auto-bridge registrado com o mesmo prefixo de tools (❌);
  - a ponte responde: sobe o servidor.py da cópia pelo stdio, como o Claude Desktop (com este Python e
    o bridge.yaml da raiz), lista as ferramentas, confere as sete com o prefixo do bridge.yaml, chama
    só a do andamento e encerra o processo, com limite de tempo curto; ✅ com o número de
    ferramentas, ❌ com o motivo (não subiu, não respondeu no limite, prefixo trocado, andamento
    com erro). Nunca entrega, para nem grava nada (o andamento, como no chat, só registra o PAROU
    de uma execução "rodando" cujo processo já morreu);
  - CRLF nos arquivos de texto versionados de knowledge-bridge\, templates\, docs\, no doctor.ps1
    e no install.ps1 (e BOM nos .ps1, que rodam no Windows PowerShell 5.1);
  - resumo das checagens numa linha (tools-bridge\checagens\): molde e cruzada do último par de
    bilhetes do ponte.md e atalhos na raiz do projeto; ✅ sem achado, ⚠️ com achado ou com
    checagem que não rodou (com a tool <prefixo>checar na ação); nunca ❌.

Lê sempre o bridge.yaml da raiz do auto-bridge (ou de --raiz), nunca o de PONTE_BRIDGE_YAML. Nada é
gravado: nem o bridge.yaml, nem as notas, nem a configuração do Claude Desktop.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import configuracao  # noqa: E402
import registrar  # noqa: E402
import yaml  # noqa: E402

OK, AVISO, ERRO = "✅", "⚠️", "❌"

LINHA_IMPORT = "@{pasta}/bridge-notes/CLAUDE.md"
LINHAS_GITIGNORE = (
    "{pasta}/tools-bridge/.venv/",
    "{pasta}/bridge-notes/execucoes/",
    "__pycache__/",
    "x_backup/",
)
INSTRUCOES = ("soul.md", "CLAUDE.md")
AMOSTRA_CRLF = ("knowledge-bridge", "templates", "docs", "doctor.ps1", "install.ps1")
EXTENSOES_TEXTO = {".md", ".yaml", ".yml", ".ps1", ".py", ".txt", ".toml", ".json", ".cfg"}
COM_BOM = {".ps1"}

_RX_VARIAVEL = re.compile(r"\{\{\s*([^{}]*?)\s*\}\}")
REGISTRAR = r"tools-bridge\.venv\Scripts\python.exe tools-bridge\ponte\registrar.py"


@dataclass(frozen=True)
class Conferencia:
    nivel: str  # OK, AVISO ou ERRO
    texto: str
    acao: str = ""  # o que resolve (só em AVISO e ERRO)

    def linhas(self) -> list[str]:
        saida = [f"{self.nivel} {self.texto}"]
        if self.acao and self.nivel != OK:
            saida.append(f"   → {self.acao}")
        return saida


# ── bridge.yaml ──────────────────────────────────────────────────────────────


def _achatar(dados, prefixo: str = "") -> dict[str, object]:
    planos: dict[str, object] = {}
    if isinstance(dados, dict):
        for k, v in dados.items():
            planos.update(_achatar(v, f"{prefixo}{k}."))
    else:
        planos[prefixo[:-1]] = dados
    return planos


def sinais_pendentes(arquivo: Path) -> dict[str, str]:
    """Campos do bridge.yaml com valor-modelo entre <sinais> (campo → valor)."""
    dados = yaml.safe_load(Path(arquivo).read_text(encoding="utf-8")) or {}
    pendentes = {}
    for campo, valor in _achatar(dados).items():
        for item in valor if isinstance(valor, list) else [valor]:
            if isinstance(item, str) and item.strip().startswith("<") and item.strip().endswith(">"):
                pendentes[campo] = item.strip()
                break
    return pendentes


def conferir_teto(dados: dict, arquivo: Path) -> list[Conferencia]:
    """O aviso de custo (custo.teto_lote_usd): null, ausente ou válido → nada (o valor aparece na aba
    Configurações); inválido → ❌ com o campo, o valor e o motivo (configuracao.motivo_limite_invalido,
    a mesma regra da entrega: lá o lote segue sem o aviso, e o chat conta ao dono)."""
    try:
        configuracao.teto_do_lote(dados, arquivo)
    except configuracao.LimiteInvalido as e:
        return [Conferencia(ERRO, f"bridge.yaml: {e.campo} inválido: {e.valor!r} ({e.motivo}); o lote seguiria sem o aviso de custo",
                            f"troque {e.campo} por um número em dólares maior que zero, ou null para lote sem aviso "
                            "(aba Configurações do observa)")]  # fmt: skip
    except configuracao.ErroConfiguracao as e:
        return [Conferencia(ERRO, f"bridge.yaml: {e}", "corrija a seção custo do bridge.yaml (campo: valor)")]
    return []


def conferir_parada(dados: dict, arquivo: Path) -> list[Conferencia]:
    """A parada automática (custo.parada_lote_usd): desligada (null ou ausente) → nada; inválida
    → ❌ com o motivo (o lote seguiria sem ela); menor ou igual ao aviso (custo.teto_lote_usd) → ⚠️
    (para antes do aviso ou junto com ele); ligada → ✅ com o valor."""
    campo = f"custo.{configuracao.CAMPO_PARADA}"
    try:
        parada = configuracao.parada_do_lote(dados, arquivo)
    except configuracao.ErroConfiguracao as e:
        return [Conferencia(ERRO, f"bridge.yaml: {e}",
                            f"troque {campo} por um número em dólares maior que zero, ou null para desligar "
                            "(aba Configurações do observa)")]  # fmt: skip
    if parada is None:
        return []
    try:
        teto = configuracao.teto_do_lote(dados, arquivo)
    except configuracao.ErroConfiguracao:
        teto = None
    if teto is not None and parada <= teto:
        return [Conferencia(
            AVISO, f"bridge.yaml: {campo} ({configuracao.dinheiro(parada)}) menor ou igual ao aviso "
                   f"custo.teto_lote_usd ({configuracao.dinheiro(teto)}): o lote para antes de passar do aviso",
            "suba a parada acima do aviso, ou baixe o aviso, na aba Configurações do observa",
        )]  # fmt: skip
    return [Conferencia(OK, f"bridge.yaml: parada automática ligada em {configuracao.dinheiro(parada)} "
                            "(no fim do item)")]  # fmt: skip


def conferir_bridge_yaml(raiz: Path) -> tuple[list[Conferencia], configuracao.Configuracao | None]:
    arquivo = Path(raiz) / configuracao.ARQUIVO
    try:
        cfg = configuracao.carregar(arquivo)
    except configuracao.ErroConfiguracao as e:
        return [Conferencia(ERRO, f"bridge.yaml não carrega: {e}",
                            "corrija o bridge.yaml (modelo em templates\\bridge.yaml)")], None  # fmt: skip
    saida = [Conferencia(OK, f"bridge.yaml carrega: projeto {cfg.nome_projeto!r}, servidor "
                             f"{cfg.servidor}, prefixo {cfg.prefixo}")]  # fmt: skip
    pendentes = sinais_pendentes(arquivo)
    if not pendentes:
        saida.append(Conferencia(OK, "bridge.yaml sem valor-modelo entre <sinais>"))
    for campo, valor in pendentes.items():
        saida.append(Conferencia(
            AVISO, f"bridge.yaml: {campo} ainda com o valor-modelo {valor}",
            f"troque {campo} pelo valor do projeto no bridge.yaml e no bloco do projeto do "
            "bridge-notes\\soul.md e do bridge-notes\\CLAUDE.md",
        ))  # fmt: skip
    dados = configuracao.ler_dados(arquivo)
    saida.extend(conferir_teto(dados, arquivo))
    saida.extend(conferir_parada(dados, arquivo))
    aposentado = configuracao.freio_aposentado(dados, arquivo)
    if aposentado:
        saida.append(Conferencia(
            AVISO, f"bridge.yaml: {aposentado}",
            f"tire a linha custo.{configuracao.CAMPO_APOSENTADO} do bridge.yaml; para parar um lote, use o "
            "botão Parar da aba Ao vivo do observa",
        ))  # fmt: skip
    return saida, cfg


# ── O quadro do Backlog.md ───────────────────────────────────────────────────


def conferir_quadro(cfg: configuracao.Configuracao) -> list[Conferencia]:
    """O quadro do Backlog.md: a pasta existe, a configuração lê e cada etapa do método
    tem uma coluna de nome igual no quadro (o nome que o comando do Backlog.md usa ao mover o card)."""
    pasta = cfg.kanban_pasta
    if pasta is None:
        return []
    if not pasta.is_dir():
        if cfg.kanban_pasta_definida:
            return [Conferencia(ERRO, f"quadro: kanban.pasta aponta para {pasta}, que não existe",
                                "corrija kanban.pasta no bridge.yaml (relativo à raiz do projeto), ou null para "
                                "o quadro do auto-bridge")]  # fmt: skip
        return [Conferencia(AVISO, f"quadro do auto-bridge ainda não criado ({pasta})",
                            f'na pasta {pasta.parent}: backlog init "{cfg.nome_projeto}" --defaults '
                            "--integration-mode none --no-git; depois, as cinco colunas do método no config.yml "
                            "(docs\\03)")]  # fmt: skip
    config = configuracao.config_do_quadro(pasta, cfg.raiz_projeto)
    if config is None:
        return [Conferencia(AVISO, f"quadro em {pasta} sem configuração (config.yml): as etapas não foram conferidas",
                            "confira a pasta do quadro em kanban.pasta do bridge.yaml")]  # fmt: skip
    try:
        colunas = configuracao.colunas_do_quadro(config)
    except configuracao.ErroConfiguracao as e:
        return [Conferencia(AVISO, f"quadro em {pasta}: {e}", "corrija a configuração do quadro pelo Backlog.md")]
    etapas = cfg.kanban_etapas or {}
    sem = [f"{e} (sem coluna)" if etapas.get(e) is None else f"{e} ({etapas[e]!r} não é coluna do quadro)"
           for e in configuracao.ETAPAS if etapas.get(e) not in colunas]  # fmt: skip
    if sem:
        return [Conferencia(
            AVISO, f"quadro em {pasta}: etapa sem coluna: {'; '.join(sem)}. Colunas do quadro: {', '.join(colunas)}",
            "preencha kanban.etapas no bridge.yaml com o nome da coluna que faz o papel de cada etapa",
        )]  # fmt: skip
    return [Conferencia(OK, f"quadro em {pasta}: {len(colunas)} colunas, as cinco etapas do método com coluna")]


# ── Instruções geradas (soul.md e CLAUDE.md) ─────────────────────────────────


def variaveis_sobrando(texto: str) -> list[str]:
    vistas: list[str] = []
    for m in _RX_VARIAVEL.finditer(texto):
        if m.group(0) not in vistas:
            vistas.append(m.group(0))
    return vistas


def conferir_instrucoes(cfg: configuracao.Configuracao) -> list[Conferencia]:
    saida = []
    no_modelo = cfg.raiz_projeto == cfg.raiz_auto_bridge
    for nome in INSTRUCOES:
        arq = cfg.notas / nome
        rotulo = f"bridge-notes\\{nome}"
        if not arq.is_file():
            if no_modelo:
                saida.append(Conferencia(OK, f"{rotulo}: não se aplica ao modelo (pasta \".\")"))
            else:
                saida.append(Conferencia(
                    AVISO, f"{rotulo} não existe",
                    f"gere a partir de templates\\{nome}, preenchendo as variáveis pelo bridge.yaml",
                ))  # fmt: skip
            continue
        try:
            sobrando = variaveis_sobrando(arq.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as e:
            saida.append(Conferencia(ERRO, f"{rotulo} ilegível: {e}", "regrave em UTF-8"))
            continue
        if sobrando:
            saida.append(Conferencia(
                ERRO, f"{rotulo} com variável sem preencher: {', '.join(sobrando)}",
                f"troque cada {{{{ }}}} pelo valor do projeto (campos do bridge.yaml) em {arq}",
            ))  # fmt: skip
        else:
            saida.append(Conferencia(OK, f"{rotulo} sem {{{{ }}}} sobrando"))
    return saida


# ── Projeto do cliente (pasta "..") ──────────────────────────────────────────


def _linhas_do_arquivo(arq: Path) -> set[str]:
    return {linha.strip() for linha in arq.read_text(encoding="utf-8").splitlines()}


def conferir_projeto_do_cliente(cfg: configuracao.Configuracao) -> list[Conferencia]:
    if cfg.raiz_projeto == cfg.raiz_auto_bridge:
        return [Conferencia(OK, "projeto do cliente: não se aplica ao modelo (pasta \".\")")]
    pasta = Path(os.path.relpath(cfg.raiz_auto_bridge, cfg.raiz_projeto)).as_posix()
    saida = []
    claude = cfg.raiz_projeto / "CLAUDE.md"
    linha = LINHA_IMPORT.format(pasta=pasta)
    try:
        tem = claude.is_file() and linha in _linhas_do_arquivo(claude)
    except (OSError, UnicodeDecodeError) as e:
        saida.append(Conferencia(ERRO, f"CLAUDE.md da raiz do projeto ilegível: {e}", "regrave em UTF-8"))
    else:
        if tem:
            saida.append(Conferencia(OK, f"CLAUDE.md da raiz do projeto tem {linha}"))
        else:
            saida.append(Conferencia(
                ERRO, f"CLAUDE.md da raiz do projeto sem a linha {linha}",
                f"acrescente a linha {linha} no fim de {claude} (o Claude Code lê as regras por ela)",
            ))  # fmt: skip
    gitignore = cfg.raiz_projeto / ".gitignore"
    esperadas = [x.format(pasta=pasta) for x in LINHAS_GITIGNORE]
    try:
        existentes = _linhas_do_arquivo(gitignore) if gitignore.is_file() else set()
    except (OSError, UnicodeDecodeError) as e:
        saida.append(Conferencia(ERRO, f".gitignore da raiz do projeto ilegível: {e}", "regrave em UTF-8"))
        return saida
    faltam = [x for x in esperadas if x not in existentes]
    if faltam:
        saida.append(Conferencia(
            AVISO, f".gitignore da raiz do projeto sem: {', '.join(faltam)}",
            f"acrescente essas linhas em {gitignore}",
        ))  # fmt: skip
    else:
        saida.append(Conferencia(OK, ".gitignore da raiz do projeto com as linhas do método"))
    return saida


# ── Claude Desktop: registro e colisão ───────────────────────────────────────


def _servidor_py(entrada: dict) -> str | None:
    args = entrada.get("args") if isinstance(entrada, dict) else None
    return str(args[0]) if args else None


def _mesmo_caminho(a: str | None, b: str | Path) -> bool:
    if a is None:
        return False
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(str(b)))


def _prefixo_de(servidor_py: str) -> str | None:
    """O prefixo de tools de outro auto-bridge, pelo bridge.yaml acima do servidor.py dele."""
    try:
        arq = Path(servidor_py).resolve().parents[2] / configuracao.ARQUIVO
        dados = yaml.safe_load(arq.read_text(encoding="utf-8")) or {}
        return str(((dados.get("mcp") or {}).get("prefixo_tools")) or "") or None
    except (OSError, IndexError, yaml.YAMLError, UnicodeDecodeError, AttributeError):
        return None


def conferir_desktop(cfg: configuracao.Configuracao, config: Path | None) -> list[Conferencia]:
    tools = cfg.raiz_auto_bridge / "tools-bridge"
    nosso = tools / "ponte" / "servidor.py"
    try:
        situacao = registrar.situacao_registro(config, cfg.servidor, tools)
        servidores = (registrar.ler_config_desktop(config).get("mcpServers") or {}) if config else {}
    except registrar.ErroRegistro as e:
        return [Conferencia(ERRO, f"configuração do Claude Desktop: {e}",
                            "corrija o claude_desktop_config.json à mão (o doctor só lê)")]  # fmt: skip
    saida = []
    atual = servidores.get(cfg.servidor)
    outro_py = _servidor_py(atual) if atual is not None else None
    if situacao == "sem desktop":
        saida.append(Conferencia(AVISO, "Claude Desktop não encontrado neste usuário",
                                 "instale o Claude Desktop e abra uma vez; depois rode o doctor de novo"))  # fmt: skip
    elif situacao == "registrado":
        saida.append(Conferencia(OK, f"ponte {cfg.servidor} registrada no Claude Desktop ({config})"))
    elif situacao == "ausente":
        saida.append(Conferencia(
            AVISO, f"ponte {cfg.servidor} não registrada no Claude Desktop",
            f"na raiz do auto-bridge: {REGISTRAR} ; depois reinicie o Claude Desktop pela bandeja",
        ))  # fmt: skip
    elif _mesmo_caminho(outro_py, nosso):
        saida.append(Conferencia(
            ERRO, f"ponte {cfg.servidor} registrada no Claude Desktop com outro Python ou ambiente",
            f"na raiz do auto-bridge: {REGISTRAR} (regrava com backup) ; depois reinicie o Claude "
            "Desktop pela bandeja",
        ))  # fmt: skip
    elif outro_py is None:
        saida.append(Conferencia(
            ERRO, f"ponte {cfg.servidor} registrada no Claude Desktop sem servidor.py nos args",
            f"na raiz do auto-bridge: {REGISTRAR} (regrava com backup) ; depois reinicie o Claude "
            "Desktop pela bandeja",
        ))  # fmt: skip
    # registro apontando para outro servidor.py: a mesma causa da colisão, dita só na linha dela

    colisoes = []
    if atual is not None and outro_py is not None and not _mesmo_caminho(outro_py, nosso):
        colisoes.append(Conferencia(
            ERRO, f"colisão: o servidor {cfg.servidor!r} do Claude Desktop aponta para {outro_py}",
            "troque mcp.servidor no bridge.yaml por um nome único (e o prefixo_tools), ou remova "
            "o outro registro com o registrar.py --remover da outra cópia",
        ))  # fmt: skip
    for nome, entrada in servidores.items():
        py = _servidor_py(entrada)
        if nome == cfg.servidor or py is None or _mesmo_caminho(py, nosso):
            continue
        if Path(py).name == "servidor.py" and _prefixo_de(py) == cfg.prefixo:
            colisoes.append(Conferencia(
                ERRO, f"colisão: o servidor {nome!r} do Claude Desktop ({py}) usa o mesmo prefixo "
                f"de tools {cfg.prefixo}",
                "troque mcp.prefixo_tools no bridge.yaml por um prefixo único",
            ))  # fmt: skip
    if not colisoes and situacao != "sem desktop":
        colisoes.append(Conferencia(OK, f"sem colisão de nome ({cfg.servidor}) nem de prefixo "
                                        f"({cfg.prefixo}) no Claude Desktop"))  # fmt: skip
    return saida + colisoes


# ── A ponte responde (o servidor.py pelo stdio) ─────────────────────────────

LIMITE_PONTE_S = 20  # subir o Python, ler o bridge.yaml, listar e chamar o andamento leva ~2 s


async def _conversa_com_a_ponte(python: str, servidor: Path, env: dict, andamento: str, erros) -> tuple[list, object]:
    """Sobe o servidor.py pelo stdio, lista as ferramentas e chama a do andamento (se existir)."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=python, args=[str(servidor)], env=env, cwd=str(servidor.parent))
    async with stdio_client(params, errlog=erros) as (ler, escrever), ClientSession(ler, escrever) as s:
        await s.initialize()
        nomes = sorted(t.name for t in (await s.list_tools()).tools)
        resposta = await s.call_tool(andamento, {}) if andamento in nomes else None
        return nomes, resposta


def _ultima_linha(erros) -> str:
    try:
        erros.seek(0)
        linhas = [x.strip() for x in erros.read().decode("utf-8", "replace").splitlines() if x.strip()]
    except (OSError, ValueError):
        return ""
    return linhas[-1][:200] if linhas else ""


def conferir_ponte(cfg: configuracao.Configuracao, python: str | None = None, servidor: Path | None = None,
                   limite_s: float = LIMITE_PONTE_S) -> list[Conferencia]:  # fmt: skip
    """A ponte responde: o servidor.py pelo stdio, as sete ferramentas com o prefixo do bridge.yaml e
    o andamento. Encerra o processo ao sair (também no limite de tempo)."""
    servidor = Path(servidor or cfg.raiz_auto_bridge / "tools-bridge" / "ponte" / "servidor.py")
    acao_reinicio = "depois de corrigir, reinicie o Claude Desktop pela bandeja"
    if not servidor.is_file():
        return [Conferencia(ERRO, f"a ponte não sobe: {servidor} não existe",
                            f"a cópia está incompleta: refaça pelo install.ps1 do modelo; {acao_reinicio}")]  # fmt: skip
    esperadas = sorted(cfg.tools.values())
    andamento = cfg.tool("andamento")
    env = {k: v for k, v in os.environ.items() if k != configuracao.VARIAVEL}
    env[configuracao.VARIAVEL] = str(cfg.arquivo)  # o mesmo bridge.yaml que o doctor leu
    env["PYTHONUTF8"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"  # nem o cache de bytecode da cópia é gravado
    rodar = f"{python or sys.executable} {servidor}"
    with tempfile.TemporaryFile() as erros:
        try:
            nomes, resposta = asyncio.run(asyncio.wait_for(
                _conversa_com_a_ponte(python or sys.executable, servidor, env, andamento, erros), limite_s))  # fmt: skip
        except TimeoutError:
            return [Conferencia(ERRO, f"a ponte não respondeu em {limite_s:g} s (subiu o servidor.py, mas ficou muda; o processo foi encerrado)",
                                f"rode à mão, na raiz do auto-bridge, para ver onde para: {rodar} ; {acao_reinicio}")]  # fmt: skip
        except Exception as e:  # noqa: BLE001 (servidor que cai na subida: o motivo está na saída de erro dele)
            motivo = _ultima_linha(erros) or f"{type(e).__name__}: {str(e)[:160]}"
            return [Conferencia(ERRO, f"a ponte não subiu pelo stdio: {motivo}",
                                f"corrija o que a linha diz (no bridge.yaml ou na cópia); para ver a saída inteira: {rodar} ; {acao_reinicio}")]  # fmt: skip
    faltam = [n for n in esperadas if n not in nomes]
    if faltam:
        outras = [n for n in nomes if n not in esperadas]
        return [Conferencia(
            ERRO, f"a ponte respondeu sem as ferramentas {', '.join(faltam)} (prefixo do bridge.yaml: {cfg.prefixo}; "
                  f"vieram: {', '.join(outras or nomes) or 'nenhuma'})",
            f"o servidor.py da cópia não bate com o bridge.yaml: atualize a cópia (docs\\04) ou confira mcp.prefixo_tools; {acao_reinicio}",
        )]  # fmt: skip
    texto = resposta.content[0].text if resposta is not None and resposta.content else ""
    if resposta is None or resposta.isError:
        return [Conferencia(ERRO, f"a ponte respondeu, mas {andamento} deu erro: {texto[:200] or 'sem texto'}",
                            f"para ver a saída inteira: {rodar} ; {acao_reinicio}")]  # fmt: skip
    try:
        json.loads(texto)
    except (TypeError, ValueError):
        return [Conferencia(ERRO, f"a ponte respondeu, mas {andamento} não devolveu JSON: {texto[:200]}",
                            f"atualize a cópia (docs\\04); {acao_reinicio}")]  # fmt: skip
    return [Conferencia(OK, f"a ponte responde pelo stdio: {len(esperadas)} ferramentas com o prefixo {cfg.prefixo}, "
                            f"e {andamento} respondeu")]  # fmt: skip


# ── Porta do observa repetida entre projetos ────────────────────────────────

PORTA_PADRAO_OBSERVA = 8701  # null ou ausente: a porta que o start.ps1 usa


def _porta_efetiva(valor):
    if valor is None:
        return PORTA_PADRAO_OBSERVA
    if isinstance(valor, int) and not isinstance(valor, bool):
        return valor
    return None  # valor inválido: o doctor.ps1 já avisa


def conferir_porta_observa(cfg: configuracao.Configuracao, config: Path | None) -> list[Conferencia]:
    """⚠️ quando execucao.porta_observa (null: 8701) é a mesma de outro auto-bridge registrado no
    Claude Desktop: os dois observas não sobem juntos. Sem repetição, nenhuma linha."""
    minha = _porta_efetiva(registrar._porta_do_yaml(cfg.arquivo))
    if minha is None:
        return []
    saida = []
    for outro in registrar.outros_projetos(config, cfg.raiz_auto_bridge):
        if _porta_efetiva(outro["porta_observa"]) == minha:
            nula = " (null: o start.ps1 usa 8701)" if outro["porta_observa"] is None else ""
            saida.append(Conferencia(
                AVISO, f"porta_observa {minha} é também a do observa de {outro['servidor']} ({outro['raiz']}){nula}",
                "troque execucao.porta_observa no bridge.yaml por uma porta livre a partir da 8702: os dois "
                "observas não sobem juntos",
            ))  # fmt: skip
    return saida


# ── CRLF (e BOM nos .ps1) ────────────────────────────────────────────────────


def arquivos_da_amostra(raiz: Path) -> list[Path]:
    """Os arquivos de texto versionados da amostra (git ls-files); sem git ou fora de um
    repositório, os que existem nas pastas da amostra."""
    raiz = Path(raiz)
    nomes: list[str] = []
    try:
        r = subprocess.run(
            ["git", "ls-files", "-z", "--", *AMOSTRA_CRLF], cwd=str(raiz), capture_output=True,
            timeout=30, check=False,
        )  # fmt: skip
        if r.returncode == 0:
            nomes = [n for n in r.stdout.decode("utf-8", "replace").split("\0") if n]
    except (OSError, subprocess.SubprocessError):
        nomes = []
    if nomes:
        arquivos = [raiz / n for n in nomes]
    else:
        arquivos = []
        for item in AMOSTRA_CRLF:
            p = raiz / item
            arquivos += [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())
    return [a for a in arquivos if a.is_file() and a.suffix.lower() in EXTENSOES_TEXTO]


def tem_lf_solto(dados: bytes) -> bool:
    """Alguma quebra de linha sem o \\r antes?"""
    return dados.count(b"\n") != dados.count(b"\r\n")


def conferir_crlf(raiz: Path) -> list[Conferencia]:
    raiz = Path(raiz)
    arquivos = arquivos_da_amostra(raiz)
    if not arquivos:
        return [Conferencia(AVISO, "CRLF: nenhum arquivo da amostra encontrado "
                                   f"({', '.join(AMOSTRA_CRLF)})", "confira a cópia do auto-bridge")]  # fmt: skip
    em_lf, sem_bom = [], []
    for a in arquivos:
        dados = a.read_bytes()
        rel = a.relative_to(raiz).as_posix()
        if tem_lf_solto(dados):
            em_lf.append(rel)
        if a.suffix.lower() in COM_BOM and not dados.startswith(b"\xef\xbb\xbf"):
            sem_bom.append(rel)
    saida = []
    if em_lf:
        saida.append(Conferencia(
            ERRO, f"fim de linha LF (esperado CRLF) em: {', '.join(em_lf)}",
            "regrave esses arquivos com fim de linha CRLF (o .gitattributes com eol=crlf cuida "
            "das próximas cópias)",
        ))  # fmt: skip
    else:
        saida.append(Conferencia(OK, f"CRLF em {len(arquivos)} arquivos de texto da amostra"))
    if sem_bom:
        saida.append(Conferencia(
            ERRO, f"sem BOM (o Windows PowerShell 5.1 estraga os acentos): {', '.join(sem_bom)}",
            "regrave em UTF-8 com BOM",
        ))  # fmt: skip
    return saida


# ── Resumo das checagens ─────────────────────────────────────────────────────


def _checagens():
    """Os módulos molde, cruzada e atalhos (importados só no uso; os testes trocam esta função)."""
    pasta = str(Path(__file__).resolve().parents[1] / "checagens")
    if pasta not in sys.path:
        sys.path.insert(0, pasta)
    import atalhos
    import cruzada
    import molde

    return molde, cruzada, atalhos


def _falhou(nome: str, e: Exception) -> str:
    return f"{nome} não rodou ({type(e).__name__}: {str(e)[:120]})"


def conferir_checagens(cfg: configuracao.Configuracao) -> list[Conferencia]:
    """Uma linha com o resumo das checagens. Só lê. ✅ sem achado; ⚠️ com achado ou com checagem
    que não rodou; nunca ❌ (as checagens avisam, não bloqueiam)."""
    acao = (
        f"para ver cada achado com a linha: tool {cfg.tool('checar')} no chat, ou na raiz do "
        "auto-bridge: uv run --project tools-bridge python tools-bridge/checagens/<molde|cruzada|atalhos>.py"
    )
    try:
        molde, cruzada, atalhos = _checagens()
    except Exception as e:  # noqa: BLE001 (checagem quebrada vira aviso, nunca erro)
        return [Conferencia(AVISO, f"checagens não rodaram ({type(e).__name__}: {e})", acao)]
    partes: list[str] = []
    achou = False
    try:
        texto = cfg.ponte_md.read_text(encoding="utf-8")
    except FileNotFoundError:
        texto = None
    except (OSError, UnicodeDecodeError) as e:
        texto, achou = None, True
        partes.append(_falhou("ponte.md", e))
    if texto is not None and molde.ultimo_do_chat(texto) is not None:
        lote = ""
        try:
            b, achados = molde.conferir_texto(texto)
            el = b.etapa_lote()
            lote = f" ({el[0]} · Lote {el[1]})" if el else ""
            partes.append(f"molde {len(achados)}")
            achou = achou or bool(achados)
        except Exception as e:  # noqa: BLE001
            partes.append(_falhou("molde", e))
            achou = True
        try:
            achados = cruzada.conferir_texto(texto, cfg.raiz_projeto, cfg.kanban_pasta)["achados"]
            partes.append(f"cruzada {len(achados)}{lote}")
            achou = achou or bool(achados)
        except Exception as e:  # noqa: BLE001
            partes.append(_falhou("cruzada", e))
            achou = True
    elif not partes:
        partes.append("molde e cruzada: sem bilhete do chat no ponte.md")
    try:
        r = atalhos.relatorio(cfg.raiz_projeto)
        partes.append(f"atalhos {r['total']} ({r['fora_do_formato']} fora do formato)")
        achou = achou or bool(r["fora_do_formato"])
    except Exception as e:  # noqa: BLE001
        partes.append(_falhou("atalhos", e))
        achou = True
    texto_linha = " · ".join(partes)
    if achou:
        return [Conferencia(AVISO, f"checagens com achado: {texto_linha}", acao)]
    return [Conferencia(OK, f"checagens sem achado: {texto_linha}")]


# ── Tudo ─────────────────────────────────────────────────────────────────────


def diagnosticar(raiz: Path, config: Path | None) -> list[Conferencia]:
    raiz = Path(raiz).resolve()
    saida, cfg = conferir_bridge_yaml(raiz)
    if cfg is not None:
        saida += conferir_quadro(cfg)
        saida += conferir_instrucoes(cfg)
        saida += conferir_projeto_do_cliente(cfg)
        saida += conferir_desktop(cfg, config)
        saida += conferir_ponte(cfg)
        saida += conferir_porta_observa(cfg, config)
    saida += conferir_crlf(raiz)
    if cfg is not None:
        saida += conferir_checagens(cfg)
    return saida


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    p = argparse.ArgumentParser(prog="diagnostico.py", description="Conferências do doctor (só lê).")
    p.add_argument("--raiz", default=str(configuracao.RAIZ_AUTO_BRIDGE), help="raiz do auto-bridge")
    p.add_argument("--config-desktop", help="claude_desktop_config.json (padrão: o do usuário)")
    args = p.parse_args(argv)
    config = Path(args.config_desktop) if args.config_desktop else registrar.config_do_desktop()
    conferencias = diagnosticar(Path(args.raiz), config)
    for c in conferencias:
        for linha in c.linhas():
            print(linha)
    return 1 if any(c.nivel == ERRO for c in conferencias) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
