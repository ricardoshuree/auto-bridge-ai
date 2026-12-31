r"""
tools-bridge/ponte/configuracao.py — a configuração da ponte, lida do bridge.yaml.

O bridge.yaml fica na raiz do auto-bridge (a pasta acima de tools-bridge\). Dele saem:
  - a raiz do projeto, onde o Claude Code roda (projeto.pasta, resolvida a partir da pasta do
    bridge.yaml: "." é o próprio auto-bridge; ".." é o projeto que tem o auto-bridge como subpasta);
  - a pasta de notas do método: <raiz do auto-bridge>\bridge-notes\ (ponte.md, andamento.md e
    execucoes\, esta fora do git);
  - o nome do servidor MCP (mcp.servidor) e os nomes das tools (mcp.prefixo_tools + a ação);
  - o aviso de custo do lote (custo.teto_lote_usd): nunca para nada; o painel da aba Ao vivo avisa ao
    passar dele e o placar marca (teto_do_lote; inválido → LimiteInvalido, que o executor registra como
    aviso sem derrubar o lote). A regra do valor (motivo_limite_invalido) é usada também pela aba
    Configurações do observa;
  - a parada automática do lote (custo.parada_lote_usd): null ou ausente,
    desligada (o padrão); número maior que zero, o limite em dólares: ao chegar nele, o executor pede a
    parada no fim do item, pelo mesmo caminho do botão Parar (parada_do_lote; inválido → LimiteInvalido,
    que o executor registra como aviso, e o lote segue sem parada automática);
  - o quadro do Backlog.md: kanban.pasta (null ou ausente: o quadro do
    auto-bridge, <raiz do auto-bridge>\bridge-notes\backlog; senão, o caminho relativo à raiz do projeto,
    nunca fora dela) e kanban.etapas (etapa do método → nome da coluna; ausente: as colunas do método,
    A fazer, Especificar, Em execução, Em teste e Entregue). achar_quadro procura o quadro que o projeto
    já tem (backlog.config.yml com backlog_directory, backlog\config.yml, .backlog\config.yml) e
    casar_etapas liga as etapas às colunas de nome igual; os dois só leem;
  - a autonomia do chat (autonomia, no primeiro nível; true de fábrica no templates\bridge.yaml):
    true, a revisão do chat vale como o "Entregue" do dono e o chat entrega o próximo lote da fila que o
    dono aprovou; false, o chat só confere e conta. Ausente (cópia instalada antes do campo) vale false,
    sem aviso; outro valor vale false, com o campo, o valor e o motivo no aviso (autonomia_do_projeto).
    autonomia() lê do disco a cada chamada e nunca levanta: nunca derruba a ponte nem a entrega.

Sem escolha do operador, nada para sozinho: a parada automática só existe quando ligada. O campo custo.freio_lote_usd foi
aposentado: ele não entra na Configuracao e não derruba o carregamento, seja qual for o valor. Com valor
(qualquer um que não seja null), freio_aposentado devolve o aviso que o doctor mostra e o executor
registra no começo do lote.

PONTE_BRIDGE_YAML no ambiente aponta outro bridge.yaml (testes; o executor destacado recebe o
mesmo caminho do servidor). Sem bridge.yaml, ou com campo faltando, a ponte recusa com o motivo
e o nome do campo (erro visível).
"""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

RAIZ_AUTO_BRIDGE = Path(__file__).resolve().parents[2]
ARQUIVO = "bridge.yaml"
NOTAS = "bridge-notes"
VARIAVEL = "PONTE_BRIDGE_YAML"

ACOES = ("entregar", "andamento", "bilhete", "responder", "parar", "placar", "checar")
OBRIGATORIOS = ("projeto.nome", "projeto.pasta", "mcp.servidor", "mcp.prefixo_tools")

CAMPO_APOSENTADO = "freio_lote_usd"  # custo.freio_lote_usd: aposentado, sem efeito
CAMPO_PARADA = "parada_lote_usd"  # custo.parada_lote_usd: a parada automática, opcional
CAMPO_AUTONOMIA = "autonomia"  # autonomia, no primeiro nível: a revisão do chat vale como o Entregue

_RX_SERVIDOR = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_RX_PREFIXO = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


class ErroConfiguracao(RuntimeError):
    """bridge.yaml ausente, ilegível ou incompleto (o motivo diz o arquivo e o campo)."""


class LimiteInvalido(ErroConfiguracao):
    """Um limite de custo (custo.teto_lote_usd, o aviso, ou custo.parada_lote_usd, a parada automática)
    com valor que não vale como dinheiro: guarda o campo, o
    valor lido e o motivo, para o aviso e para a tela."""

    def __init__(self, campo: str, valor, motivo: str, arquivo: Path, uso: str):
        self.campo, self.valor, self.motivo = campo, valor, motivo
        super().__init__(
            f"{campo} inválido no {ARQUIVO} ({arquivo}): {valor!r} ({motivo}). Corrija no {ARQUIVO}: "
            f"um número em dólares maior que zero (ex.: 12), ou null para {uso}."
        )


@dataclass(frozen=True)
class Configuracao:
    arquivo: Path  # o bridge.yaml lido
    nome_projeto: str
    raiz_projeto: Path  # cwd do Claude Code
    notas: Path  # bridge-notes\
    servidor: str
    prefixo: str
    kanban_pasta: Path | None = None  # a pasta do quadro (kanban.pasta resolvida; null: bridge-notes\backlog)
    kanban_pasta_definida: bool = False  # kanban.pasta com valor (o quadro do projeto) ou null (o do auto-bridge)
    kanban_etapas: dict | None = None  # etapa do método → nome da coluna (None: sem coluna)

    @property
    def raiz_auto_bridge(self) -> Path:
        return self.arquivo.parent

    @property
    def execucoes(self) -> Path:
        return self.notas / "execucoes"

    @property
    def ponte_md(self) -> Path:
        return self.notas / "ponte.md"

    @property
    def andamento_md(self) -> Path:
        return self.notas / "andamento.md"

    def tool(self, acao: str) -> str:
        """Nome da tool de uma ação (ex.: ponte_ab_ + entregar)."""
        if acao not in ACOES:
            raise ErroConfiguracao(f"ação desconhecida: {acao} (aceito {', '.join(ACOES)})")
        return f"{self.prefixo}{acao}"

    @property
    def tools(self) -> dict[str, str]:
        return {acao: self.tool(acao) for acao in ACOES}

    def relativo(self, caminho: Path) -> str:
        """Caminho como o Claude Code o vê, a partir da raiz do projeto (barra normal)."""
        try:
            return Path(os.path.relpath(caminho, self.raiz_projeto)).as_posix()
        except ValueError:  # outro disco no Windows
            return str(caminho)


def _campo(dados: dict, caminho: str):
    atual = dados
    for parte in caminho.split("."):
        if not isinstance(atual, dict) or parte not in atual:
            return None
        atual = atual[parte]
    return atual


def motivo_limite_invalido(valor) -> str | None:
    """A regra do limite de custo (o aviso): None (null) ou número maior que zero e finito valem; o
    resto devolve o motivo (texto, booleano, zero, negativo, infinito, NaN). Campo ausente é decidido
    por quem chama. Única cópia desta regra: ponte, executor e aba Configurações usam esta função."""
    if valor is None:
        return None
    if isinstance(valor, bool):
        return "é um booleano, não um número"
    if not isinstance(valor, int | float):
        return "não é um número"
    if valor != valor or valor in (math.inf, -math.inf):
        return "não é um número finito"
    if valor <= 0:
        return "precisa ser maior que zero"
    return None


def _custo(dados: dict, arquivo: Path) -> dict | None:
    custo = dados.get("custo")
    if custo is None:
        return None
    if not isinstance(custo, dict):
        raise ErroConfiguracao(f"custo do {ARQUIVO} ({arquivo}) não é um mapa (campo: valor): {custo!r}")
    return custo


def _limite(custo: dict, campo: str, arquivo: Path, uso: str):
    valor = custo[campo]
    motivo = motivo_limite_invalido(valor)
    if motivo is not None:
        raise LimiteInvalido(f"custo.{campo}", valor, motivo, arquivo, uso)
    return valor


def freio_aposentado(dados: dict, arquivo: Path | None = None) -> str | None:
    """O aviso do campo aposentado: custo.freio_lote_usd com valor que não é null → o texto,
    com o valor lido; null, campo ausente, sem seção custo ou custo fora do formato → None. Nunca
    levanta: valor inválido no campo aposentado não derruba nada."""
    custo = dados.get("custo") if isinstance(dados, dict) else None
    if not isinstance(custo, dict) or custo.get(CAMPO_APOSENTADO) is None:
        return None
    onde = f"{ARQUIVO} ({arquivo})" if arquivo else ARQUIVO
    return (
        f"custo.{CAMPO_APOSENTADO}: {custo[CAMPO_APOSENTADO]!r} no {onde} não tem efeito: o campo foi "
        "aposentado e a Sprint não para sozinha por ele. Para parar uma Sprint, use o botão Parar da aba "
        f"Ao vivo do observa (ou ligue a parada automática, custo.{CAMPO_PARADA}, na aba Configurações). "
        f"Pode tirar a linha do {ARQUIVO}."
    )


def parada_do_lote(dados: dict, arquivo: Path) -> float | None:
    """custo.parada_lote_usd (a parada automática): ausente ou null → None (desligada); número
    maior que zero → ele; inválido → LimiteInvalido (motivo_limite_invalido, a mesma regra do aviso)."""
    custo = _custo(dados, arquivo)
    if custo is None or CAMPO_PARADA not in custo:
        return None
    return _limite(custo, CAMPO_PARADA, arquivo, "Sprint sem parada automática")


# ── A autonomia do chat ─────────────────────────────────────────────────────


def motivo_autonomia_invalida(valor) -> str | None:
    """A regra do campo autonomia: true ou false valem (o YAML aceita True e TRUE); o resto devolve o
    motivo. Campo ausente é decidido por quem chama (vale false, sem aviso)."""
    if isinstance(valor, bool):
        return None
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return "está vazio"
    if isinstance(valor, str):
        return "é um texto, não true nem false"
    if isinstance(valor, int | float):
        return "é um número, não true nem false"
    return "não é true nem false"


def _aviso_autonomia(arquivo, valor, motivo: str) -> str:
    onde = f"{ARQUIVO} ({arquivo})" if arquivo else ARQUIVO
    return (
        f"{CAMPO_AUTONOMIA} inválido no {onde}: {valor!r} ({motivo}). Vale false até corrigir: escreva "
        f"{CAMPO_AUTONOMIA}: true (a revisão do chat vale como o Entregue do Product Owner e o chat entrega a próxima "
        f"Sprint da fila aprovada) ou {CAMPO_AUTONOMIA}: false (o chat só confere e conta), no primeiro nível do "
        f"{ARQUIVO}."
    )


def autonomia_do_projeto(dados: dict, arquivo: Path | None = None) -> tuple[bool, str | None]:
    """O campo autonomia (primeiro nível): ausente → (False, None), a cópia instalada antes dele;
    true ou false → (o valor, None); outro valor → (False, o aviso com o campo, o valor e o motivo).
    Nunca levanta."""
    if not isinstance(dados, dict) or CAMPO_AUTONOMIA not in dados:
        return False, None
    valor = dados[CAMPO_AUTONOMIA]
    motivo = motivo_autonomia_invalida(valor)
    if motivo is not None:
        return False, _aviso_autonomia(arquivo, valor, motivo)
    return valor, None


def autonomia(arquivo: Path | None = None) -> tuple[bool, str | None]:
    """A autonomia em vigor, lida do disco a cada chamada (mudar o bridge.yaml vale na consulta seguinte,
    sem reiniciar o Claude Desktop). bridge.yaml que não se lê → (False, o aviso com o motivo). Nunca
    levanta: a autonomia nunca derruba a ponte nem a entrega."""
    arquivo = Path(arquivo or arquivo_padrao())
    try:
        dados = ler_dados(arquivo)
    except ErroConfiguracao as e:
        return False, f"{CAMPO_AUTONOMIA} vale false: o {ARQUIVO} não se lê agora ({str(e).rstrip('.')})."
    return autonomia_do_projeto(dados, arquivo)


def dinheiro(valor: float) -> str:
    """US$ no texto ao operador: inteiro sem casas (US$ 5), senão duas casas com vírgula (US$ 2,50)."""
    v = float(valor)
    return f"US$ {int(v)}" if v == int(v) else "US$ " + f"{v:.2f}".replace(".", ",")


def teto_do_lote(dados: dict, arquivo: Path) -> float | None:
    """custo.teto_lote_usd (o aviso do placar): ausente ou null → None (sem aviso); número maior que
    zero → ele; inválido → LimiteInvalido (motivo_limite_invalido)."""
    custo = _custo(dados, arquivo)
    if custo is None or "teto_lote_usd" not in custo:
        return None
    return _limite(custo, "teto_lote_usd", arquivo, "Sprint sem aviso")


# ── O quadro do Backlog.md ──────────────────────────────────────────────────

ETAPAS = ("especificar", "execucao", "teste", "entregue", "a_fazer")  # as etapas do método (kanban.etapas)
COLUNAS_DO_METODO = {  # as colunas do quadro novo, na ordem do quadro
    "a_fazer": "A fazer",
    "especificar": "Especificar",
    "execucao": "Em execução",
    "teste": "Em teste",
    "entregue": "Entregue",
}
PASTA_QUADRO_PADRAO = "backlog"  # null em kanban.pasta: <raiz do auto-bridge>\bridge-notes\backlog
CONFIG_NA_RAIZ = "backlog.config.yml"  # quadro com a configuração na raiz (backlog_directory)
PASTAS_DE_QUADRO = ("backlog", ".backlog")  # quadro com config.yml dentro da pasta


@dataclass(frozen=True)
class Quadro:
    """Um quadro do Backlog.md achado na raiz do projeto: a pasta (com tasks\\), o arquivo de
    configuração (statuses, default_status, task_prefix) e o formato em que foi achado."""

    pasta: Path
    config: Path
    formato: str  # "backlog.config.yml", "backlog\\config.yml" ou ".backlog\\config.yml"


def _dentro(caminho: Path, raiz: Path) -> bool:
    try:
        Path(caminho).resolve().relative_to(Path(raiz).resolve())
        return True
    except ValueError:
        return False


def pasta_do_kanban(dados: dict, arquivo: Path, raiz_projeto: Path) -> tuple[Path, bool]:
    """kanban.pasta: ausente ou null → (<raiz do auto-bridge>\\bridge-notes\\backlog, False);
    texto → (o caminho, relativo à raiz do projeto, resolvido; True). Não texto, vazio ou fora da raiz
    do projeto (também por atalho do sistema) → ErroConfiguracao com o campo. Não confere se a pasta
    existe: isso é do doctor."""
    kanban = dados.get("kanban")
    valor = kanban.get("pasta") if isinstance(kanban, dict) else None
    if valor is None:
        return Path(arquivo).resolve().parent / NOTAS / PASTA_QUADRO_PADRAO, False
    if not isinstance(valor, str) or not valor.strip():
        raise ErroConfiguracao(
            f"kanban.pasta inválido no {ARQUIVO} ({arquivo}): {valor!r}. Use null (o quadro do auto-bridge) ou o "
            "caminho do quadro, relativo à raiz do projeto (ex.: \"backlog\")."
        )
    raiz = Path(raiz_projeto).resolve()
    pasta = (raiz / valor.strip()).resolve()
    if not _dentro(pasta, raiz):
        raise ErroConfiguracao(
            f"kanban.pasta do {ARQUIVO} ({arquivo}) aponta para {pasta}, fora da raiz do projeto ({raiz}). "
            "O quadro fica dentro do projeto: use um caminho relativo à raiz dele."
        )
    return pasta, True


def etapas_do_kanban(dados: dict, arquivo: Path) -> dict[str, str | None]:
    """kanban.etapas: etapa do método → nome da coluna. Ausente (ou null): as colunas do método
    do quadro novo; etapa que falta no mapa: a coluna do método; etapa com null ou "": sem coluna (None).
    Etapa desconhecida, mapa fora do formato ou nome que não é texto → ErroConfiguracao com o campo."""
    kanban = dados.get("kanban")
    etapas = kanban.get("etapas") if isinstance(kanban, dict) else None
    saida: dict[str, str | None] = {e: COLUNAS_DO_METODO[e] for e in ETAPAS}
    if etapas is None:
        return saida
    if not isinstance(etapas, dict):
        raise ErroConfiguracao(
            f"kanban.etapas do {ARQUIVO} ({arquivo}) não é um mapa (etapa: coluna): {etapas!r}"
        )
    for etapa, coluna in etapas.items():
        if etapa not in saida:
            raise ErroConfiguracao(
                f"kanban.etapas.{etapa} desconhecida no {ARQUIVO} ({arquivo}); as etapas são {', '.join(ETAPAS)}."
            )
        if coluna is None or (isinstance(coluna, str) and not coluna.strip()):
            saida[etapa] = None
        elif isinstance(coluna, str):
            saida[etapa] = coluna.strip()
        else:
            raise ErroConfiguracao(
                f"kanban.etapas.{etapa} inválido no {ARQUIVO} ({arquivo}): {coluna!r} (o nome da coluna, entre aspas)."
            )
    return saida


def ler_config_quadro(config: Path) -> dict:
    """A configuração de um quadro do Backlog.md (config.yml ou backlog.config.yml) como mapa;
    ilegível ou fora do formato → ErroConfiguracao com o motivo. Só lê."""
    try:
        dados = yaml.safe_load(Path(config).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        raise ErroConfiguracao(f"configuração do quadro ilegível ({config}): {e}") from e
    if not isinstance(dados, dict):
        raise ErroConfiguracao(f"configuração do quadro ({config}) não é um mapa YAML (campo: valor).")
    return dados


def colunas_do_quadro(config: Path) -> list[str]:
    """As colunas (statuses) do quadro, na ordem dele; sem statuses → as três do Backlog.md."""
    statuses = ler_config_quadro(config).get("statuses")
    if statuses is None:
        return ["To Do", "In Progress", "Done"]
    if not isinstance(statuses, list):
        raise ErroConfiguracao(f"statuses da configuração do quadro ({config}) não é uma lista: {statuses!r}")
    return [str(s) for s in statuses]


def achar_quadro(raiz: Path) -> tuple[Quadro | None, list[str]]:
    """Procura um quadro do Backlog.md na raiz do projeto, nesta ordem: backlog.config.yml
    com backlog_directory; backlog\\config.yml; .backlog\\config.yml. Devolve (o quadro ou None, os
    avisos do que foi visto e não serve). Só lê: nada é criado nem gravado."""
    raiz = Path(raiz).resolve()
    avisos: list[str] = []
    na_raiz = raiz / CONFIG_NA_RAIZ
    if na_raiz.is_file():
        try:
            diretorio = ler_config_quadro(na_raiz).get("backlog_directory")
        except ErroConfiguracao as e:
            avisos.append(str(e))
            diretorio = None
        else:
            if not isinstance(diretorio, str) or not diretorio.strip():
                avisos.append(f"{na_raiz} sem backlog_directory: não foi usado como quadro.")
                diretorio = None
        if diretorio:
            pasta = (raiz / diretorio.strip()).resolve()
            if not _dentro(pasta, raiz):
                avisos.append(f"{na_raiz}: backlog_directory aponta para {pasta}, fora da raiz do projeto.")
            elif not pasta.is_dir():
                avisos.append(f"{na_raiz}: backlog_directory aponta para {pasta}, que não existe.")
            else:
                return Quadro(pasta, na_raiz, CONFIG_NA_RAIZ), avisos
    for nome in PASTAS_DE_QUADRO:
        config = raiz / nome / "config.yml"
        if config.is_file() and _dentro(config, raiz):
            return Quadro((raiz / nome).resolve(), config, f"{nome}\\config.yml"), avisos
    return None, avisos


def config_do_quadro(pasta: Path, raiz_projeto: Path) -> Path | None:
    """O arquivo de configuração do quadro de uma pasta: <pasta>\\config.yml; senão, o
    backlog.config.yml da raiz do projeto cujo backlog_directory é esta pasta; senão None."""
    pasta = Path(pasta).resolve()
    if (pasta / "config.yml").is_file():
        return pasta / "config.yml"
    na_raiz = Path(raiz_projeto).resolve() / CONFIG_NA_RAIZ
    if na_raiz.is_file():
        try:
            diretorio = ler_config_quadro(na_raiz).get("backlog_directory")
        except ErroConfiguracao:
            return None
        if isinstance(diretorio, str) and (Path(raiz_projeto).resolve() / diretorio.strip()).resolve() == pasta:
            return na_raiz
    return None


def casar_etapas(colunas: list[str]) -> tuple[dict[str, str | None], list[str]]:
    """As etapas do método num quadro que já tem as suas colunas: cada etapa fica com a coluna
    de nome igual ao da coluna do método, sem diferença de maiúscula (com o nome como o quadro o
    escreve); sem coluna igual, None. Devolve (etapas, etapas sem coluna)."""
    por_nome = {c.strip().casefold(): c for c in colunas}
    etapas = {e: por_nome.get(COLUNAS_DO_METODO[e].casefold()) for e in ETAPAS}
    return etapas, [e for e in ETAPAS if etapas[e] is None]


PASTAS_DE_CARDS = ("tasks", "completed", os.path.join("archive", "tasks"))  # onde o Backlog.md guarda cards


def ler_card(texto: str) -> tuple[dict, str]:
    """(cabeçalho, corpo) de um card do Backlog.md: o cabeçalho entre as linhas "---" lido como YAML
    (título com dois-pontos ou aspas sai inteiro); sem cabeçalho legível → ErroConfiguracao."""
    linhas = texto.replace("\r\n", "\n").lstrip("\ufeff").split("\n")
    if not linhas or linhas[0].strip() != "---":
        raise ErroConfiguracao("Item do Backlog sem o cabeçalho entre linhas ---")
    try:
        fim = next(i for i in range(1, len(linhas)) if linhas[i].strip() == "---")
    except StopIteration as e:
        raise ErroConfiguracao("Item do Backlog com o cabeçalho sem a linha --- do fim") from e
    try:
        cabecalho = yaml.safe_load("\n".join(linhas[1:fim])) or {}
    except yaml.YAMLError as e:
        raise ErroConfiguracao(f"cabeçalho do Item do Backlog ilegível: {e}") from e
    if not isinstance(cabecalho, dict):
        raise ErroConfiguracao("cabeçalho do Item do Backlog não é um mapa YAML (campo: valor)")
    return cabecalho, "\n".join(linhas[fim + 1:])


def arquivos_de_cards(pasta: Path) -> list[Path]:
    """Os arquivos .md dos cards do quadro (tasks\\, completed\\ e archive\\tasks\\), sem seguir atalho
    do sistema para fora da pasta do quadro."""
    pasta = Path(pasta).resolve()
    saida = []
    for sub in PASTAS_DE_CARDS:
        d = pasta / sub
        if not d.is_dir() or not _dentro(d, pasta):
            continue
        saida += [a for a in sorted(d.glob("*.md")) if a.is_file() and _dentro(a, pasta)]
    return saida


def ids_do_quadro(pasta: Path) -> set[str] | None:
    """Os ids dos cards do quadro (campo id do cabeçalho, em maiúsculas; nunca o nome do arquivo);
    pasta que não existe → None. Card ilegível fica de fora."""
    if not Path(pasta).is_dir():
        return None
    ids = set()
    for arq in arquivos_de_cards(pasta):
        try:
            cabecalho, _ = ler_card(arq.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ErroConfiguracao):
            continue
        if cabecalho.get("id") not in (None, ""):
            ids.add(str(cabecalho["id"]).strip().upper())
    return ids


def ler_dados(arquivo: Path) -> dict:
    """O bridge.yaml como mapa; ilegível ou fora do formato → ErroConfiguracao com o motivo."""
    try:
        dados = yaml.safe_load(Path(arquivo).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        raise ErroConfiguracao(f"{arquivo} ilegível: {e}") from e
    if not isinstance(dados, dict):
        raise ErroConfiguracao(f"{arquivo} não é um mapa YAML (campo: valor).")
    return dados


def arquivo_padrao() -> Path:
    return Path(os.environ[VARIAVEL]) if os.environ.get(VARIAVEL) else RAIZ_AUTO_BRIDGE / ARQUIVO


def carregar(arquivo: Path | None = None) -> Configuracao:
    """Lê e confere o bridge.yaml. Recusa com o motivo: arquivo ausente ou ilegível, campo
    obrigatório faltando ou vazio, nome inválido, projeto.pasta que não existe."""
    arquivo = Path(arquivo or arquivo_padrao()).resolve()
    if not arquivo.is_file():
        raise ErroConfiguracao(
            f"{ARQUIVO} não encontrado em {arquivo}. A ponte precisa dele para saber a pasta do "
            "projeto e os nomes do servidor e das tools."
        )
    dados = ler_dados(arquivo)

    faltando = [c for c in OBRIGATORIOS if _campo(dados, c) in (None, "")]
    if faltando:
        raise ErroConfiguracao(
            f"campo obrigatório ausente ou vazio no {ARQUIVO} ({arquivo}): {', '.join(faltando)}"
        )
    servidor = str(_campo(dados, "mcp.servidor")).strip()
    prefixo = str(_campo(dados, "mcp.prefixo_tools")).strip()
    if not _RX_SERVIDOR.match(servidor):
        raise ErroConfiguracao(
            f"mcp.servidor inválido no {ARQUIVO}: {servidor!r} (letras, números, '-', '_' e '.')"
        )
    if not _RX_PREFIXO.match(prefixo):
        raise ErroConfiguracao(
            f"mcp.prefixo_tools inválido no {ARQUIVO}: {prefixo!r} "
            "(começa com letra; só letras, números e '_')"
        )
    raiz_projeto = (arquivo.parent / str(_campo(dados, "projeto.pasta"))).resolve()
    if not raiz_projeto.is_dir():
        raise ErroConfiguracao(
            f"projeto.pasta do {ARQUIVO} aponta para {raiz_projeto}, que não existe."
        )
    kanban_pasta, kanban_definida = pasta_do_kanban(dados, arquivo, raiz_projeto)
    return Configuracao(
        kanban_pasta=kanban_pasta,
        kanban_pasta_definida=kanban_definida,
        kanban_etapas=etapas_do_kanban(dados, arquivo),
        arquivo=arquivo,
        nome_projeto=str(_campo(dados, "projeto.nome")).strip(),
        raiz_projeto=raiz_projeto,
        notas=arquivo.parent / NOTAS,
        servidor=servidor,
        prefixo=prefixo,
    )
