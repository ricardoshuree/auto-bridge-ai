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
    de configuracao.py, a mesma que a entrega usa para recusar); a autonomia do chat (autonomia)
    sempre numa linha com o valor em vigor: ✅ ligada ou desligada (ausente: desligada, com o modo de
    ligar), ⚠️ com valor inválido (vale false);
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
    com erro). Nunca entrega, para nem grava nada: o processo sobe com PONTE_SO_LEITURA=1, e o
    andamento conta o PAROU de uma execução "rodando" cujo processo já morreu, sem gravá-lo (no
    chat, o andamento segue gravando);
  - a Sprint fora do grupo do Claude Desktop (grupo.py): inicia pelo caminho novo (Win32_Process.Create) um
    programa inofensivo numa pasta temporária, confere de quem ele é filho e se recebeu o ambiente inteiro, e o
    encerra; ✅ deu, ⚠️ não deu (a Sprint nasce do jeito antigo e cai numa atualização do Claude Desktop); e a
    última Sprint, quando ela guarda o caminho usado: ✅ fora do grupo, ⚠️ como antes, com o motivo;
  - a última medida da velocidade da ponte (campo velocidade do estado.json, gravado no começo de cada Sprint):
    ✅ com os tempos e a razão; ⚠️ com razão de 1,5 ou mais, com o comando do desempenho.ps1 ajustar;
  - CRLF nos arquivos de texto versionados de knowledge-bridge\, templates\, docs\, no doctor.ps1
    e no install.ps1 (e BOM nos .ps1, que rodam no Windows PowerShell 5.1);
  - as revisões do chat (bridge-notes\revisoes\, quando a pasta existe), com a regra do observa
    (defeito_da_revisao, importada dele no uso): ✅ sem defeito, ⚠️ por arquivo com defeito, com o
    arquivo e o motivo; nunca ❌;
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
import shlex
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import comum  # noqa: E402
import configuracao  # noqa: E402
import linha_fixa  # noqa: E402
import registrar  # noqa: E402
import yaml  # noqa: E402

OK, AVISO, ERRO = "✅", "⚠️", "❌"

INSTRUCOES = comum.INSTRUCOES
SO_LEITURA = "PONTE_SO_LEITURA"  # o mesmo nome de ponte.SO_LEITURA (o diagnóstico não importa a ponte)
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


def sinais_pendentes(arquivo: Path) -> dict[str, str]:
    """Campos do bridge.yaml com valor-modelo entre <sinais> (campo → valor). Apara os espaços em
    volta antes de olhar (o iniciar não apara; diferença conservada)."""
    return comum.sinais_pendentes(arquivo, aparar=True)


def conferir_teto(dados: dict, arquivo: Path) -> list[Conferencia]:
    """O aviso de custo (custo.teto_lote_usd): null, ausente ou válido → nada (o valor aparece na aba
    Configurações); inválido → ❌ com o campo, o valor e o motivo (configuracao.motivo_limite_invalido,
    a mesma regra da entrega: lá o lote segue sem o aviso, e o chat conta ao dono)."""
    try:
        configuracao.teto_do_lote(dados, arquivo)
    except configuracao.LimiteInvalido as e:
        return [Conferencia(ERRO, f"bridge.yaml: {e.campo} inválido: {e.valor!r} ({e.motivo}); a Sprint seguiria sem o aviso de custo",
                            f"troque {e.campo} por um número em dólares maior que zero, ou null para Sprint sem aviso "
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
                   f"custo.teto_lote_usd ({configuracao.dinheiro(teto)}): a Sprint para antes de passar do aviso",
            "suba a parada acima do aviso, ou baixe o aviso, na aba Configurações do observa",
        )]  # fmt: skip
    return [Conferencia(OK, f"bridge.yaml: parada automática ligada em {configuracao.dinheiro(parada)} "
                            "(no fim da tarefa)")]  # fmt: skip


def conferir_autonomia(dados: dict, arquivo: Path) -> list[Conferencia]:
    """A autonomia do chat (autonomia, no primeiro nível), sempre numa linha com o valor em vigor:
    true ou false → ✅ com o que ele quer dizer; ausente → ✅ desligada, dizendo como ligar; outro valor
    → ⚠️ (vale false), com o campo, o valor e o motivo (configuracao.autonomia_do_projeto, a mesma
    regra da ponte)."""
    campo = configuracao.CAMPO_AUTONOMIA
    ligada, aviso = configuracao.autonomia_do_projeto(dados, arquivo)
    if aviso:
        return [Conferencia(AVISO, f"bridge.yaml: {aviso}",
                            f"escreva {campo}: true ou {campo}: false no primeiro nível do bridge.yaml, logo depois "
                            "do bloco projeto (vale na consulta seguinte da ponte, sem reiniciar o Claude Desktop)")]  # fmt: skip
    if campo not in dados:
        return [Conferencia(OK, f"bridge.yaml: autonomia do chat desligada (campo {campo} ausente: o chat só "
                                f"confere e conta). Para ligar, acrescente a linha \"{campo}: true\" no primeiro "
                                "nível, logo depois do bloco projeto (modelo em templates\\bridge.yaml)")]  # fmt: skip
    if ligada:
        return [Conferencia(OK, "bridge.yaml: autonomia do chat ligada (true): a revisão do chat vale como o "
                                "Entregue do Product Owner, e o chat entrega a próxima Sprint da fila aprovada")]  # fmt: skip
    return [Conferencia(OK, "bridge.yaml: autonomia do chat desligada (false): o chat só confere e conta")]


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
    saida.extend(conferir_autonomia(dados, arquivo))
    aposentado = configuracao.freio_aposentado(dados, arquivo)
    if aposentado:
        saida.append(Conferencia(
            AVISO, f"bridge.yaml: {aposentado}",
            f"tire a linha custo.{configuracao.CAMPO_APOSENTADO} do bridge.yaml; para parar uma Sprint, use o "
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
    linha = comum.linha_import(pasta)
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
    esperadas = comum.linhas_gitignore(pasta, conferidas=True)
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

LIMITE_PONTE_S = 60  # subir o Python, ler o bridge.yaml, listar e chamar o andamento: ~2 s numa máquina livre, 10 s medidos com a suíte rodando ao lado, e mais de 20 s com partes juntas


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
    env[SO_LEITURA] = "1"  # o andamento conta o PAROU na resposta, mas não grava na execução (ponte.SO_LEITURA)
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


def _observa():
    """O módulo do observa (importado só no uso; os testes trocam esta função): o doctor confere as revisões
    com a mesma leitura e a mesma regra da página, sem cópia."""
    pasta = str(Path(__file__).resolve().parents[1] / "observa")
    if pasta not in sys.path:
        sys.path.insert(0, pasta)
    import observa

    return observa


ACAO_REVISAO = ("regrave o arquivo pelo molde knowledge-bridge\\modelos\\revisao.md (etapa e Sprint (campo lote) da execução, hora "
                "com fuso, correcoes_obrigatorias e sugestoes inteiros), ou peça ao chat que grave de novo")  # fmt: skip


def conferir_revisoes(cfg: configuracao.Configuracao) -> list[Conferencia]:
    """Os arquivos de bridge-notes\\revisoes\\ (o resultado da revisão do chat, um por execução), com a regra
    do observa (defeito_da_revisao, com a etapa e o lote da execução do mesmo id). Sem a pasta, nada. ⚠️ por
    arquivo com defeito, com o arquivo e o motivo; nunca ❌ (um arquivo com defeito só não conta como revisado)."""
    pasta = cfg.notas / "revisoes"
    if not pasta.is_dir():
        return []
    rotulo = "bridge-notes\\revisoes\\"
    try:
        ob = _observa()
        fontes = ob.Fontes(cfg.notas)
        execs = {x["id"]: x for x in ob.execucoes(fontes)}
        arquivos = sorted(a for a in pasta.iterdir() if a.is_file() and a.suffix.lower() == ".json")
    except Exception as e:  # noqa: BLE001 (o doctor nunca cai por uma conferência)
        return [Conferencia(AVISO, f"revisões do chat ({rotulo}) não conferidas: {_falhou('a leitura', e)}",
                            "rode o doctor de novo; se repetir, abra a aba Ciclo do observa para ver a revisão")]  # fmt: skip
    saida = []
    for arq in arquivos:
        dados = fontes.revisao(arq.stem)
        ex = execs.get(arq.stem)
        if isinstance(dados, str):
            defeito = dados
        elif ex is None:
            defeito = "a execução deste id não está nas Métricas nem nas execuções: não dá para conferir a etapa e a Sprint"
        else:
            defeito = ob.defeito_da_revisao(dados, ex.get("etapa"), ex.get("lote"))
        if defeito:
            saida.append(Conferencia(AVISO, f"{rotulo}{arq.name} com defeito (não conta como revisado): {defeito}", ACAO_REVISAO))
    if not saida:
        n = len(arquivos)
        texto = "nenhum arquivo ainda" if n == 0 else f"{n} arquivo{'s' if n != 1 else ''}, sem defeito"
        saida.append(Conferencia(OK, f"revisões do chat ({rotulo}): {texto}"))
    return saida


def _tester():
    """O módulo do tester (importado só no uso; os testes trocam esta função): a mesma regra dos campos e a
    mesma lista de cópias que o tester usa."""
    pasta = str(Path(__file__).resolve().parents[1] / "tester")
    if pasta not in sys.path:
        sys.path.insert(0, pasta)
    import tester

    return tester


PASTAS_FORA_DA_BUSCA = {".git", ".venv", "venv", "node_modules", "__pycache__", "x_backup"}  # nunca são testes do projeto


def _testes_em(pasta: Path) -> list[Path]:
    """Os test_*.py de uma pasta e das de dentro, sem as que não são do projeto (.venv, x_backup, …)."""
    achados = []
    for atual, dirs, arquivos in os.walk(pasta):
        dirs[:] = sorted(d for d in dirs if d not in PASTAS_FORA_DA_BUSCA and not d.startswith("."))
        achados += [Path(atual) / a for a in sorted(arquivos) if a.startswith("test_") and a.endswith(".py")]
    return achados


PROGRAMAS_DE_TESTE = {"pytest", "py.test"}
# opções do pytest (e dos plugins comuns) que levam um valor separado (-k nome, -p no:cacheprovider)
OPCOES_COM_VALOR = {
    "-k", "-m", "-c", "-p", "-o", "-r", "-W", "-n",
    "--rootdir", "--confcutdir", "--basetemp", "--ignore", "--ignore-glob", "--deselect", "--junitxml",
    "--junit-xml", "--junit-prefix", "--tb", "--maxfail", "--durations", "--durations-min", "--capture",
    "--import-mode", "--override-ini", "--config-file", "--log-level", "--log-format", "--log-date-format",
    "--log-cli-level", "--log-cli-format", "--log-cli-date-format", "--log-file", "--log-file-level",
    "--log-file-format", "--log-file-date-format", "--color", "--code-highlight", "--doctest-glob",
    "--verbosity", "--pythonwarnings", "--cov", "--cov-report", "--cov-config", "--cov-fail-under",
    "--dist", "--numprocesses", "--timeout", "--reruns", "--reruns-delay", "--html",
}  # fmt: skip
# opções sem valor (os curtos também juntos: -qx, -vv)
OPCOES_SEM_VALOR = {
    "-q", "-v", "-x", "-s", "-l", "-h", "-V",
    "--quiet", "--verbose", "--exitfirst", "--showlocals", "--lf", "--last-failed", "--ff", "--failed-first",
    "--nf", "--new-first", "--sw", "--stepwise", "--sw-skip", "--stepwise-skip", "--cache-clear",
    "--strict-markers", "--strict-config", "--strict", "--disable-warnings", "--disable-pytest-warnings",
    "--collect-only", "--co", "--pdb", "--trace", "--runxfail", "--doctest-modules", "--no-header",
    "--no-summary", "--setup-only", "--setup-show", "--setup-plan", "--fixtures", "--markers", "--version",
    "--help", "--full-trace", "--pyargs", "--continue-on-collection-errors", "--noconftest",
    "--keep-duplicates", "--no-cov", "--cov-append", "--cov-branch", "--forked", "--looponfail",
}  # fmt: skip


def _nome_do_programa(token: str) -> str:
    nome = token.rsplit("/", 1)[-1].lower()
    return nome[:-4] if nome.endswith(".exe") else nome


def _argumentos_do_programa(comando: str) -> list[str] | None:
    """O que vem depois do programa de testes (pytest, também python -m pytest), sem as opções e os valores
    delas. None: sem programa de testes (npm test, make test), aspas sem par, ou uma opção que não se conhece
    e pode levar valor (na dúvida, a parte vale como sem caminho). O que vem antes (uv run --project app) nunca
    conta: o valor de uma opção do lançador não é pasta de testes."""
    try:
        tokens = shlex.split(comando.replace("\\", "/"))
    except ValueError:
        return None
    candidatos = []
    for i, t in enumerate(tokens):
        if t == "pytest" and i > 0 and tokens[i - 1] == "-m":
            candidatos.append((i, True))  # python -m pytest
        elif _nome_do_programa(t) in PROGRAMAS_DE_TESTE:
            # logo depois de uma opção do lançador (uv run --with pytest …), pode ser o valor dela
            anterior = tokens[i - 1] if i > 0 else ""
            candidatos.append((i, not (anterior.startswith("-") and "=" not in anterior)))
    if not candidatos:
        return None
    inicio = next((i for i, certo in candidatos if certo), candidatos[0][0])
    args, resto, so_caminhos = [], tokens[inicio + 1:], False
    k = 0
    while k < len(resto):
        t = resto[k]
        k += 1
        if so_caminhos or not t.startswith("-") or t == "-":
            args.append(t)
        elif t == "--":
            so_caminhos = True
        elif t.startswith("--"):
            if "=" in t or t in OPCOES_SEM_VALOR:
                continue
            if t in OPCOES_COM_VALOR:
                k += 1
                continue
            return None
        elif t in OPCOES_COM_VALOR:
            k += 1
        elif t in OPCOES_SEM_VALOR:
            continue
        elif f"-{t[1]}" in OPCOES_COM_VALOR:
            continue  # o valor junto: -ra, -pno:cacheprovider
        elif all(f"-{c}" in OPCOES_SEM_VALOR for c in t[1:]):
            continue  # curtos juntos: -qx, -vv
        else:
            return None
    return args


def caminhos_de_teste(comando: str, raiz: Path) -> list[Path]:
    """Os caminhos de teste que um comando cita: o arquivo test_*.py (também com ::nome) ou a pasta com
    algum test_*.py, dentro do projeto e existentes. Só conta o que vem depois do programa de testes e não é
    valor de uma opção dele (_argumentos_do_programa); sem programa de testes, ou com uma opção que não se
    conhece, nenhum caminho. O --ignore (e o --deselect) não tira cobertura: a pasta ignorada conta como
    coberta pela parte que a cita (deixa de avisar, nunca avisa a mais)."""
    raiz = raiz.resolve()
    citados = []
    for token in _argumentos_do_programa(comando) or []:
        token = token.split("::", 1)[0]
        if not token:
            continue
        try:
            alvo = (raiz / token).resolve()
        except (OSError, ValueError):
            continue
        if alvo == raiz or not alvo.is_relative_to(raiz):
            continue  # a raiz inteira (.) ou fora do projeto: não é uma pasta de testes
        if alvo.is_file() and alvo.name.startswith("test_") and alvo.suffix == ".py":
            citados.append(alvo)
        elif alvo.is_dir() and _testes_em(alvo):
            citados.append(alvo)
    return citados


def testes_fora_das_partes(partes: list[str], raiz: Path) -> list[Path]:
    """Os test_*.py que nenhuma parte cobre (a parte cita o arquivo ou uma pasta acima dele), procurados só
    nas pastas de teste que as partes citam (a raiz comum delas). Uma parte sem caminho de teste (npm test,
    pytest sozinho) pode rodar qualquer coisa: aí não se avisa nada (aviso falso é pior que não avisar)."""
    raiz = raiz.resolve()
    por_parte = [caminhos_de_teste(c, raiz) for c in partes]
    if not por_parte or any(not c for c in por_parte):
        return []
    citados = [c for cs in por_parte for c in cs]
    comum = Path(os.path.commonpath([c if c.is_dir() else c.parent for c in citados]))
    # a raiz comum é a do projeto (partes em pastas de cima diferentes): só as pastas de cima citadas
    bases = sorted({raiz / c.relative_to(raiz).parts[0] for c in citados}) if comum == raiz else [comum]
    fora = []
    for base in bases:
        for arq in ([base] if base.is_file() else _testes_em(base)):
            if not any(arq == c or c in arq.parents for c in citados):
                fora.append(arq)
    return fora


def conferir_tester(cfg: configuracao.Configuracao) -> list[Conferencia]:
    """O tester: uma linha com o valor em vigor, os comandos e quantas partes juntas (a regra do tester.py);
    ⚠️ com campo inválido, com o projeto sem comando de testes e com cada cópia que sobrou de outra execução
    (git worktree list), dizendo o que fazer. Só lê: nunca tira cópia."""
    try:
        t = _tester()
        c = t.ler_config(cfg.arquivo)
        sobras = t.sobras(cfg.raiz_projeto, cfg.execucoes)
    except Exception as e:  # noqa: BLE001 (o doctor nunca cai por uma conferência)
        return [Conferencia(AVISO, f"tester não conferido: {_falhou('a leitura', e)}", "rode o doctor de novo")]
    saida = []
    if c.invalido:
        saida.append(Conferencia(AVISO, f"bridge.yaml: {c.invalido}",
                                 "corrija no bridge.yaml (tester: true ou false no primeiro nível; partes_testes uma lista "
                                 "de comandos; preparo_testes um comando ou null): vale na Sprint seguinte"))  # fmt: skip
    elif not c.ligado:
        try:
            dados = configuracao.ler_dados(cfg.arquivo)
        except configuracao.ErroConfiguracao:
            dados = {}
        if t.CAMPO in dados:
            saida.append(Conferencia(OK, "bridge.yaml: tester desligado (false): o desenvolvedor roda os testes, como antes"))
        else:
            saida.append(Conferencia(OK, f"bridge.yaml: tester desligado (campo {t.CAMPO} ausente: o desenvolvedor roda os "
                                         f"testes). Para ligar, acrescente a linha \"{t.CAMPO}: true\" no primeiro nível, "
                                         "logo depois do autonomia (modelo em templates\\bridge.yaml)"))  # fmt: skip
    elif c.sem_testes:
        saida.append(Conferencia(AVISO, f"bridge.yaml: tester ligado, mas {c.sem_testes}: nada será testado por ele",
                                 "escreva execucao.comando_testes (ou execucao.partes_testes, um comando por parte), ou "
                                 "desligue com tester: false"))  # fmt: skip
    else:
        cmds = "; ".join(c.partes)
        saida.append(Conferencia(OK, f"bridge.yaml: tester ligado (true): {len(c.partes)} parte{'s' if len(c.partes) != 1 else ''} "
                                     f"({cmds}), {c.partes_juntas} junta{'s' if c.partes_juntas != 1 else ''}, preparo "
                                     f"{c.preparo or 'nenhum'}, tempo limite de {c.timeout_s} s por parte"))  # fmt: skip
        saida += _economia_do_tester(c)
        saida += _testes_esquecidos(cfg)
    for aviso in c.avisos:
        if aviso != c.invalido:
            saida.append(Conferencia(AVISO, f"bridge.yaml: {aviso}", "corrija no bridge.yaml: vale na Sprint seguinte"))
    for s in sobras:
        saida.append(Conferencia(AVISO, f"cópia do tester que sobrou da execução {s['execucao']}: {s['caminho']}",
                                 f"na raiz do projeto, rode: git worktree remove --force \"{s['caminho']}\" (ou deixe: o "
                                 "tester da próxima Sprint tira as sobras ao subir)"))  # fmt: skip
    return saida


def _economia_do_tester(c) -> list[Conferencia]:
    """O tester mais econômico (suite_completa, partes_rapidas, pastas_de_registro), só quando algum está ligado:
    de fábrica, nenhuma linha a mais. Os campos inválidos já saem nos avisos do tester."""
    saida = []
    rapidas = list(getattr(c, "partes_rapidas", []) or [])
    registro = list(getattr(c, "pastas_registro", []) or [])
    if getattr(c, "no_fim", False):
        if rapidas:
            texto = (f"a cada commit, só {len(rapidas)} parte{'s' if len(rapidas) != 1 else ''} rápida{'s' if len(rapidas) != 1 else ''}; "
                     "a suíte inteira a pedido (tester.py suite) e sempre no último commit de código, e só ela fecha a Sprint")
        else:
            texto = ("nenhuma parte rápida: os commits do meio não se testam; a suíte inteira a pedido (tester.py suite) e sempre "
                     "no último commit de código, e só ela fecha a Sprint")
        saida.append(Conferencia(OK, f"bridge.yaml: tester com suite_completa: no_fim: {texto}; parte que passa do tempo "
                                     "roda mais uma vez, sozinha, com o dobro do limite; código igual ao de um commit que já "
                                     "passou na suíte inteira aproveita o resultado"))  # fmt: skip
    elif rapidas:
        saida.append(Conferencia(AVISO, f"bridge.yaml: {len(rapidas)} parte(s) rápida(s) em execucao.partes_rapidas, mas "
                                        "suite_completa vale a_cada_commit: elas não mudam nada (a suíte inteira roda a cada commit)",
                                 "escreva suite_completa: no_fim para ligar, ou tire as partes rápidas"))  # fmt: skip
    if registro:
        saida.append(Conferencia(OK, f"bridge.yaml: pastas de registro (commit só nelas não se testa): {', '.join(registro)}"))
    return saida


def _testes_esquecidos(cfg: configuracao.Configuracao) -> list[Conferencia]:
    """⚠️ para cada test_*.py fora das partes (só com execucao.partes_testes preenchidas). Nunca levanta."""
    try:
        execucao = configuracao.ler_dados(cfg.arquivo).get("execucao") or {}
        partes = execucao.get("partes_testes") if isinstance(execucao, dict) else None
        if not isinstance(partes, list) or not partes or not all(isinstance(x, str) for x in partes):
            return []
        fora = testes_fora_das_partes(partes, cfg.raiz_projeto)
    except Exception:  # noqa: BLE001 (na dúvida, não avisar: o doctor nunca cai por uma conferência)
        return []
    raiz = Path(cfg.raiz_projeto).resolve()
    return [Conferencia(AVISO, f"tester: {arq.relative_to(raiz)} não está em nenhuma parte (execucao.partes_testes): "
                               "o tester não roda este arquivo de teste",
                        "acrescente o arquivo (ou a pasta dele) a uma parte de execucao.partes_testes no bridge.yaml, "
                        "ou uma parte nova com ele: vale na Sprint seguinte") for arq in fora]  # fmt: skip


def _revisor():
    """O módulo do revisor (importado só no uso; os testes trocam esta função): a mesma regra do campo."""
    pasta = str(Path(__file__).resolve().parents[1] / "revisor")
    if pasta not in sys.path:
        sys.path.insert(0, pasta)
    import revisor

    return revisor


def conferir_revisor(cfg: configuracao.Configuracao) -> list[Conferencia]:
    """O revisor: uma linha com o valor em vigor (a regra do revisor.py); ⚠️ com campo inválido. Só lê."""
    try:
        r = _revisor()
        c = r.ler_config(cfg.arquivo)
        dados = configuracao.ler_dados(cfg.arquivo)
    except Exception as e:  # noqa: BLE001 (o doctor nunca cai por uma conferência)
        return [Conferencia(AVISO, f"revisor não conferido: {_falhou('a leitura', e)}", "rode o doctor de novo")]
    if c.avisos:
        return [Conferencia(AVISO, f"bridge.yaml: {a}", "corrija no bridge.yaml (revisor: true ou false no primeiro nível): "
                                                        "vale na Sprint seguinte") for a in c.avisos]  # fmt: skip
    if c.ligado:
        return [Conferencia(OK, "bridge.yaml: revisor ligado (true): no fim da Sprint, depois do tester, outro Claude só de "
                                "leitura revisa a entrega e grava um parecer, que é apoio (custo à parte da Sprint)")]  # fmt: skip
    if r.CAMPO in (dados if isinstance(dados, dict) else {}):
        return [Conferencia(OK, "bridge.yaml: revisor desligado (false): sem revisor; a revisão do chat segue como antes")]
    return [Conferencia(OK, f"bridge.yaml: revisor desligado (campo {r.CAMPO} ausente). Para ligar, acrescente a linha "
                            f"\"{r.CAMPO}: true\" no primeiro nível, logo depois do tester (modelo em templates\\bridge.yaml)")]  # fmt: skip


def _fila():
    """O módulo da fila de bilhetes (importado só no uso; os testes trocam esta função): a mesma regra do campo."""
    import fila

    return fila


def conferir_fila(cfg: configuracao.Configuracao) -> list[Conferencia]:
    """A fila de bilhetes: o campo (a regra do fila.py), quantos bilhetes esperam em bridge-notes\\fila\\ e cada um que
    está fora do molde (⚠️). Só lê."""
    try:
        f = _fila()
        c = f.ler_config(cfg.arquivo)
        dados = configuracao.ler_dados(cfg.arquivo)
        bilhetes = f.conferir_esperando(cfg.notas)
        situacao, motivo, comecou = f.situacao_da_ultima(cfg.execucoes, len(bilhetes)) if bilhetes else (None, None, True)
    except Exception as e:  # noqa: BLE001 (o doctor nunca cai por uma conferência)
        return [Conferencia(AVISO, f"fila não conferida: {_falhou('a leitura', e)}", "rode o doctor de novo")]
    n = len(bilhetes)
    esperam = "nenhum bilhete esperando" if n == 0 else f"{n} bilhete(s) esperando ({', '.join(b for b, _ in bilhetes)})"
    if n and not comecou:  # a mesma regra do andamento e da aba Ao vivo (fila.situacao_da_fila)
        esperam += "; aguardando: a fila começa quando a primeira Sprint for entregue"
    elif n and situacao == f.AGUARDANDO:  # um lote fora da fila rodando: ele conta como o primeiro, e a fila decide no fim
        esperam += "; a Sprint em curso é a primeira da fila: ela decide no fim dela"
    elif n and situacao not in (f.PAROU, f.CAIU):
        esperam += f"; a fila está em curso ({situacao})"
    saida = []
    if c.avisos:
        saida += [Conferencia(AVISO, f"bridge.yaml: {a} {esperam}", "corrija no bridge.yaml (fila: true ou false no primeiro "
                                                                  "nível): vale no fim da Sprint seguinte") for a in c.avisos]  # fmt: skip
    elif c.ligado:
        saida.append(Conferencia(OK, "bridge.yaml: fila de bilhetes ligada (true): até 3 Sprints aprovadas rodam uma depois da "
                                     f"outra e param ao primeiro sinal ruim; {esperam}"))  # fmt: skip
    elif f.CAMPO in (dados if isinstance(dados, dict) else {}):
        saida.append(Conferencia(OK, f"bridge.yaml: fila de bilhetes desligada (false): cada Sprint espera o chat entregar; {esperam}"))
    else:
        saida.append(Conferencia(OK, f"bridge.yaml: fila de bilhetes desligada (campo {f.CAMPO} ausente); {esperam}. Para "
                                     f"ligar, acrescente a linha \"{f.CAMPO}: true\" no primeiro nível, logo depois do "
                                     "revisor (modelo em templates\\bridge.yaml)"))  # fmt: skip
    if n and situacao in (f.PAROU, f.CAIU):
        saida.append(Conferencia(AVISO, f"fila: a fila parou: {motivo or 'sem motivo dito'}",
                                 "o chat revisa as Sprints da fila e decide com o Product Owner; nada recomeça sozinho"))  # fmt: skip
    if n > f.MAXIMO_ESPERANDO:
        saida.append(Conferencia(AVISO, f"fila: {n} bilhetes esperando, e o máximo é {f.MAXIMO_ESPERANDO} (com a primeira, "
                                        f"{f.MAXIMO_LOTES} Sprints): a fila para no fim da Sprint",
                                 "deixe no máximo 2 arquivos em bridge-notes\\fila\\"))  # fmt: skip
    for nome, achados in bilhetes:
        if achados:
            saida.append(Conferencia(AVISO, f"fila: o bilhete {nome} está fora do molde ({len(achados)} achado(s): "
                                            f"{'; '.join(achados[:3])}{' …' if len(achados) > 3 else ''}): a fila para nele",
                                     "corrija o arquivo pelo molde do bilhete (o molde.py mostra o mesmo)"))  # fmt: skip
    return saida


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
            lote = f" ({linha_fixa.nome_na_tela(el[0], el[1])})" if el else ""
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


# ── A Sprint fora do grupo do Claude Desktop (grupo.py) ──────────────────────

ACAO_GRUPO = ("um antivírus ou uma política do computador pode estar barrando o WMI (Win32_Process.Create); a Sprint "
              "funciona como antes, só não sobrevive a uma atualização do Claude Desktop")  # fmt: skip
ACAO_NAO_CONFERIDO = ("rode o doctor de novo; se seguir assim, a Sprint funciona igual, mas pode não sobreviver a uma "
                      "atualização do Claude Desktop")  # fmt: skip


def _grupo():
    import grupo

    return grupo


def conferir_grupo(cfg: configuracao.Configuracao, testar=None) -> list[Conferencia]:
    """Se aqui a Sprint nasce fora do grupo de processos do Claude Desktop. Sem mudar nada no computador: inicia
    pelo caminho novo um programa inofensivo, confere de quem ele é filho, se recebeu o ambiente inteiro e se ficou
    fora do grupo, e o encerra (grupo.testar_caminho_novo). ✅ só depois de conferir o grupo; ⚠️ não conferi (e por
    quê); ⚠️ não deu (a Sprint nasce do jeito antigo e cai numa atualização). E a última Sprint, quando ela guarda o
    caminho usado (campo lancamento do estado.json): ✅ fora; ⚠️ não conferido; ⚠️ como antes."""
    try:
        r = (testar or _grupo().testar_caminho_novo)()
    except Exception as e:  # noqa: BLE001 (a conferência quebrada vira aviso)
        r = {"ok": False, "motivo": f"{type(e).__name__}: {e}"}
    if r.get("fora_do_windows"):
        saida = [Conferencia(OK, "fora do Windows, a Sprint nasce como sempre (o grupo do Claude Desktop é do Windows)")]
    elif r.get("ok") and r.get("conferido") is True:
        pai = f", filho do {r['pai']} (não do Claude Desktop)" if r.get("pai") else ""
        saida = [Conferencia(OK, f"a Sprint nasce fora do grupo do Claude Desktop: o caminho novo iniciou um programa de teste"
                                 f"{pai}, sem janela, com o ambiente inteiro "
                                 f"({r.get('variaveis')} variáveis), conferiu o grupo (conferido: {r.get('como')}) "
                                 "e o encerrou")]  # fmt: skip
    elif r.get("ok"):
        saida = [Conferencia(AVISO, "o caminho novo iniciou um programa de teste, mas não conferi se ele ficou fora do "
                                    f"grupo do Claude Desktop ({r.get('como') or 'o teste não disse como conferir'})",
                             ACAO_NAO_CONFERIDO)]  # fmt: skip
    else:
        saida = [Conferencia(AVISO, "aqui a Sprint nasce do jeito antigo, dentro do grupo do Claude Desktop, e cai se ele se "
                                    f"atualizar: o caminho novo não deu ({r.get('motivo')})", ACAO_GRUPO)]  # fmt: skip
    return saida + _caminho_da_ultima(cfg)


def _caminho_da_ultima(cfg: configuracao.Configuracao) -> list[Conferencia]:
    base = cfg.execucoes
    pastas = sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []
    if not pastas:
        return []
    try:
        lanc = json.loads((pastas[-1] / "estado.json").read_text(encoding="utf-8")).get("lancamento")
    except (OSError, ValueError):
        return []
    if not isinstance(lanc, dict) or not lanc.get("caminho"):
        return []  # execução de antes do caminho novo: nada a dizer
    nome = pastas[-1].name
    if lanc.get("conferencia") == "não conferido":
        return [Conferencia(AVISO, f"a última Sprint ({nome}) nasceu pelo caminho novo, mas não deu para conferir se "
                                   f"ficou fora do grupo do Claude Desktop: {lanc.get('motivo')}", ACAO_NAO_CONFERIDO)]  # fmt: skip
    if lanc.get("aviso"):
        return [Conferencia(AVISO, f"a última Sprint ({nome}) nasceu como antes, dentro do grupo do Claude Desktop: "
                                   f"{lanc.get('motivo')}", ACAO_GRUPO)]  # fmt: skip
    conf = {"fora": "conferido: fora do grupo", "sem grupo": "sem grupo do Claude Desktop a deixar",
            "acabou": "terminou antes da conferência"}.get(lanc.get("conferencia"), lanc.get("conferencia") or "")  # fmt: skip
    return [Conferencia(OK, f"a última Sprint ({nome}): {lanc['caminho']}" + (f" ({conf})" if conf else ""))]


RAZAO_AVISO_VELOCIDADE = 1.5  # a mesma do velocidade.py (o diagnóstico não importa o executor)
ACAO_VELOCIDADE = ("num PowerShell de administrador, na raiz do auto-bridge: powershell -NoProfile -ExecutionPolicy "
                   "Bypass -File .\\desempenho.ps1 ajustar (o que é: docs\\05-problemas-comuns.md, A ponte está lenta)")  # fmt: skip


def _n(x) -> str:
    return str(x).replace(".", ",")


def conferir_velocidade(cfg: configuracao.Configuracao) -> list[Conferencia]:
    """A última medida da velocidade da ponte (campo velocidade do estado.json, gravado pelo executor no começo de cada
    Sprint): ✅ com os tempos e a razão; ⚠️ com razão de 1,5 ou mais, e o comando que ajusta. Só lê. Sem nenhuma
    Sprint medida: ✅ dizendo que a próxima mede."""
    base = cfg.execucoes
    pastas = sorted((p for p in base.iterdir() if p.is_dir()), reverse=True) if base.is_dir() else []
    for pasta in pastas[:50]:
        try:
            v = json.loads((pasta / "estado.json").read_text(encoding="utf-8")).get("velocidade")
        except (OSError, ValueError):
            continue
        if not isinstance(v, dict):
            continue
        onde = f"na Sprint {pasta.name}" + (f", em {v['computador']}" if v.get("computador") else "")
        if not v.get("medido") or not isinstance(v.get("razao"), int | float):
            return [Conferencia(OK, f"a velocidade da ponte não foi medida {onde}: {v.get('motivo') or 'sem motivo gravado'}")]
        texto = (f"a última medida da velocidade da ponte ({onde}): pela ponte {_n(v.get('ponte_s'))} s, direto "
                 f"{_n(v.get('direto_s'))} s, razão {_n(v['razao'])}")  # fmt: skip
        if v["razao"] >= RAZAO_AVISO_VELOCIDADE:
            return [Conferencia(AVISO, texto + ": o Windows está reduzindo o que nasce pela ponte", ACAO_VELOCIDADE)]
        return [Conferencia(OK, texto)]
    return [Conferencia(OK, "a velocidade da ponte ainda não foi medida: a próxima Sprint mede no começo")]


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
        saida += conferir_grupo(cfg)
        saida += conferir_velocidade(cfg)
    if cfg is not None:
        saida += conferir_revisoes(cfg)
        saida += conferir_tester(cfg)
        saida += conferir_revisor(cfg)
        saida += conferir_fila(cfg)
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
