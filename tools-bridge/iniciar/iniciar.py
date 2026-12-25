r"""
tools-bridge/iniciar/iniciar.py — prepara um projeto para o método: copia o modelo para
<destino>\auto-bridge\ e gera a configuração e as instruções do projeto.

Uso, na raiz do modelo:
    tools-bridge\.venv\Scripts\python.exe tools-bridge\iniciar\iniciar.py --destino <pasta do projeto>
        --nome "<nome>" --servidor <ponte-x> --prefixo <ponte_x_> [--kanban "<nome do quadro>"]
        [--testes "<comando de testes>"] [--regra "<regra do domínio>" ...] [--sem-quadro]
        [--porta-observa <porta>|auto] [--pelo-install] [--sem-perguntas]

Campo obrigatório que faltar nos argumentos é perguntado no terminal; com --sem-perguntas, a falta
é erro com o nome do campo. O --kanban é opcional: sem ele, o quadro se chama "<nome> · auto-bridge".
--sem-quadro, para projeto que já tem o seu quadro: não cria o quadro do Backlog.md, não pergunta o
nome dele e não avisa que faltou (o kanban.nome do bridge.yaml segue preenchido); junto com --kanban
é erro, sem gravar nada.
--testes e --regra (repetível) preenchem execucao.comando_testes e regras_do_dominio do bridge.yaml
antes de gerar o soul.md e o CLAUDE.md. Sem elas, o terminal pergunta (Enter deixa para
depois); com --sem-perguntas, fica o valor-modelo entre <sinais> e o AVISO.
--porta-observa preenche execucao.porta_observa: um número (recusado se for a
porta do observa de outro auto-bridge registrado no Claude Desktop) ou "auto", a primeira porta livre
a partir da 8702 que nenhum outro projeto registrado usa. Sem ela, fica null (o start.ps1 usa 8701).
--pelo-install: chamado pelo install.ps1 -Projeto, que já faz o uv sync, o registro, o doctor e o
commit; a lista final traz só o que ainda é do dono.

O que faz, nesta ordem (as recusas vêm antes de qualquer gravação):
  1. Recusa, com o motivo e sem gravar nada: destino inexistente; <destino>\auto-bridge\ já
     existente; destino dentro do modelo; nome vazio; servidor ou prefixo inválidos (mesmas regras
     do configuracao.py); servidor ou prefixo iguais aos do modelo (ponte-autobridge, ponte_ab_);
     --testes ou --regra vazios ou com caractere de controle; --sem-quadro junto com --kanban;
     --porta-observa que não é número de porta nem "auto", ou igual à de outro projeto registrado.
  2. Copia o modelo para <destino>\auto-bridge\, sem: .git, bridge.yaml, bridge-notes\ (com o
     quadro do Backlog.md do modelo, bridge-notes\backlog\, citado à parte), docs\planejamento\,
     x_backup\, Claude outputs\, tools-bridge\.venv\, tests\, __pycache__\ e .pytest_cache\ (cache,
     estado, cartões e os testes do próprio modelo não vão para o projeto).
  3. Gera, a partir de templates\: auto-bridge\bridge.yaml (projeto.pasta ".."), e
     auto-bridge\bridge-notes\ com ponte.md, andamento.md, soul.md e CLAUDE.md (base do método +
     bloco do projeto, variáveis {{campo}} preenchidas pelo bridge.yaml gerado).
  4. CLAUDE.md da raiz do projeto: cria só com a linha de import, ou faz backup e acrescenta a
     linha no fim (não duplica).
  5. .gitignore da raiz do projeto: backup e acréscimo das linhas que faltarem (não duplica).
     Nos passos 4 e 5, o arquivo que já existe é conservado byte a byte (BOM incluído) e só ganha
     as linhas no fim, com o fim de linha do próprio arquivo (misturado: o mais usado; sem
     nenhuma quebra: CRLF). O backup é igual ao original.
     Os backups dos passos 4 e 5 vão para <destino>\auto-bridge\x_backup\iniciar\ (fora do git pela
     linha x_backup/ do .gitignore), nunca soltos na raiz do projeto.
  6. Kanban: procura, antes de gravar qualquer coisa, um quadro do
     Backlog.md na raiz do projeto (backlog.config.yml com backlog_directory; backlog\config.yml;
     .backlog\config.yml). Achou: usa o quadro onde está, preenche kanban.pasta (relativo à raiz do
     projeto) e kanban.etapas (só as etapas com coluna de nome igual, sem diferença de maiúscula; as
     outras ficam null e são avisadas), não cria outro e não grava nada no quadro. Não achou: se o
     comando backlog existir, cria o quadro em auto-bridge\bridge-notes\ com as cinco colunas do
     método (A fazer, Especificar, Em execução, Em teste, Entregue; "A fazer" como padrão); sem ele,
     ou se falhar, avisa e segue. Com --sem-quadro, não cria nem avisa (o quadro achado segue valendo).
  7. Imprime a lista final, na ordem de execução e com os comandos completos: preencher os
     <sinais> (só se sobrou algum); uv sync; registrar.py; doctor.ps1 da cópia; commit da cópia;
     conferir se as pontes de todos os projetos estão livres (cita as registradas no Claude
     Desktop); reiniciar o Claude Desktop; criar o Project, colar o soul.md e ligar a pasta no chat.
     Com --pelo-install, só o que ainda é do dono: os <sinais>, a conferência das pontes, o reinício
     e o soul.md no Project.
     NÃO registra no Claude Desktop, NÃO roda o uv sync e NÃO faz commit.

Tudo o que o iniciar cria sai em CRLF; o CLAUDE.md e o .gitignore que já existiam mantêm o fim de
linha deles.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PASTA_PONTE = Path(__file__).resolve().parents[1] / "ponte"
sys.path.insert(0, str(PASTA_PONTE))

import configuracao  # noqa: E402
import registrar  # noqa: E402
import yaml  # noqa: E402

MODELO = Path(__file__).resolve().parents[2]  # raiz do auto-bridge modelo
TEMPLATES = MODELO / "templates"
PASTA_COPIA = "auto-bridge"

SERVIDOR_DO_MODELO = "ponte-autobridge"
PREFIXO_DO_MODELO = "ponte_ab_"
VERSAO_PADRAO = "0.3.0"

# Caminhos (relativos à raiz do modelo, barra normal) que a cópia deixa de fora; __pycache__ em
# qualquer nível.
EXCLUIDOS = (
    ".git",
    "bridge.yaml",
    "bridge-notes",
    "bridge-notes/backlog",  # o quadro do modelo: os cartões dele nunca vão para um projeto
    "docs/planejamento",
    "x_backup",
    "Claude outputs",
    "tools-bridge/.venv",
    "tools-bridge/observa/.observa.log",  # o log do start.ps1
    ".pytest_cache",
    "tests",  # os testes da própria fábrica: o comando de testes do projeto não os encontra
)
EXCLUIDOS_EM_QUALQUER_NIVEL = ("__pycache__",)

PASTA_BACKUP = "x_backup"  # dentro da cópia: <destino>\auto-bridge\x_backup\
SUBPASTA_BACKUP = "iniciar"  # por quem gravou: chat\, claude-code\ e iniciar\
LINHA_IMPORT = "@auto-bridge/bridge-notes/CLAUDE.md"
LINHAS_GITIGNORE = (
    "auto-bridge/tools-bridge/.venv/",
    "auto-bridge/bridge-notes/execucoes/",
    "auto-bridge/tools-bridge/observa/.observa.log",
    "__pycache__/",
    "x_backup/",
    "auto-bridge/bridge-notes/instalacao.json",  # o resultado do install.ps1 -Projeto
)

CAMPOS = (  # (campo, opção, pergunta)
    ("destino", "--destino", "Pasta do projeto (onde nasce a subpasta auto-bridge)"),
    ("nome", "--nome", "Nome do projeto"),
    ("servidor", "--servidor", "Nome do servidor MCP (ex.: ponte-marketing)"),
    ("prefixo", "--prefixo", "Prefixo das tools (ex.: ponte_mkt_)"),
)

_RX_VARIAVEL = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")


class ErroIniciar(RuntimeError):
    """Iniciar recusado ou interrompido, com o motivo."""


SINAL_TESTES = '"<comando de testes do projeto>"'
SINAL_REGRA = '  - "<regra do domínio, escrita pelo dono>"'


def _com_controle(valor: str) -> bool:
    return any(ord(c) < 32 or c in "\x7f\u2028\u2029" for c in valor)


def conferir_opcoes(testes: str | None, regras: list[str] | None) -> None:
    """--testes e --regra: recusa valor vazio ou com caractere de controle (quebra de linha, tab)."""
    pares = [] if testes is None else [("--testes", testes)]
    pares += [("--regra", r) for r in (regras or [])]
    for opcao, valor in pares:
        if not valor.strip():
            raise ErroIniciar(f"{opcao} vazio.")
        if _com_controle(valor):
            raise ErroIniciar(f"{opcao} com caractere de controle (quebra de linha, tab?): {valor!r}")


# ── Porta do observa ─────────────────────────────────────────────────────────

PORTA_INICIAL = 8702  # a 8701 é a do modelo
PORTA_FINAL = 8999


def porta_em_uso(porta: int) -> bool:
    """Algum programa ouve na porta em 127.0.0.1? (tenta ocupar e solta na hora)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", porta))
        except OSError:
            return True
    return False


def portas_dos_outros(config: Path | None, propria: Path | None = None) -> dict[int, str]:
    """porta_observa → servidor, dos outros auto-bridges registrados no Claude Desktop."""
    saida: dict[int, str] = {}
    for p in registrar.outros_projetos(config, propria):
        if isinstance(p["porta_observa"], int) and not isinstance(p["porta_observa"], bool):
            saida.setdefault(p["porta_observa"], p["servidor"])
    return saida


def escolher_porta(valor: str | None, config: Path | None, propria: Path | None = None,
                   em_uso=None) -> int | None:  # fmt: skip
    """--porta-observa: None → None (fica null); "auto" → a primeira livre a partir da 8702 que
    nenhum outro projeto registrado usa; número → ele, recusado se for de outro projeto.
    em_uso: sem valor, porta_em_uso, lida na hora da chamada (não no valor padrão do argumento)."""
    if valor is None:
        return None
    em_uso = em_uso or porta_em_uso
    outros = portas_dos_outros(config, propria)
    if valor.strip().lower() == "auto":
        for porta in range(PORTA_INICIAL, PORTA_FINAL + 1):
            if porta not in outros and not em_uso(porta):
                return porta
        raise ErroIniciar(f"nenhuma porta livre entre {PORTA_INICIAL} e {PORTA_FINAL} para o observa. Nada foi gravado.")
    if not re.fullmatch(r"\d{1,5}", valor.strip()) or not 1 <= int(valor) <= 65535:
        raise ErroIniciar(f'--porta-observa inválida: {valor!r} (um número de porta, ou "auto"). Nada foi gravado.')
    porta = int(valor)
    if porta in outros:
        raise ErroIniciar(
            f"--porta-observa {porta} é a do observa de {outros[porta]}, outro projeto registrado no Claude "
            'Desktop: escolha outra, ou use "auto". Nada foi gravado.'
        )
    return porta


# ── Gravação em CRLF e backup ────────────────────────────────────────────────


def gravar_crlf(caminho: Path, texto: str) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    normal = texto.replace("\r\n", "\n")
    with open(caminho, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(normal)


def ler_texto(caminho: Path) -> str:
    return caminho.read_text(encoding="utf-8").replace("\r\n", "\n")


def fim_de_linha(dados: bytes) -> bytes:
    """O fim de linha de um arquivo que já existe: CRLF ou LF, o mais usado; empate ou nenhuma
    quebra: CRLF (o padrão do método)."""
    crlf = dados.count(b"\r\n")
    lf = dados.count(b"\n") - crlf
    return b"\n" if lf > crlf else b"\r\n"


def nome_backup(arquivo: Path, pasta: Path | None = None) -> Path:
    """<nome>.backup_AAAAMMDD_HHMMSS<sufixo> em `pasta` (sem ela, na mesma pasta do arquivo); no
    mesmo segundo, _2, _3…"""
    pasta = Path(pasta) if pasta is not None else arquivo.parent
    carimbo = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = f"{arquivo.stem}.backup_{carimbo}"
    candidato = pasta / (base + arquivo.suffix)
    n = 2
    while candidato.exists():
        candidato = pasta / f"{base}_{n}{arquivo.suffix}"
        n += 1
    return candidato


def _backup(arquivo: Path, pasta: Path | None = None) -> Path:
    if pasta is not None:
        Path(pasta).mkdir(parents=True, exist_ok=True)
    destino = nome_backup(arquivo, pasta)
    destino.write_bytes(arquivo.read_bytes())
    return destino


def pasta_backup(destino: Path) -> Path:
    """Onde ficam os backups dos arquivos da raiz do projeto: <destino>\\auto-bridge\\x_backup\\iniciar\\."""
    return Path(destino) / PASTA_COPIA / PASTA_BACKUP / SUBPASTA_BACKUP


# ── Conferência dos campos (antes de gravar qualquer coisa) ──────────────────


def nomes_do_modelo() -> tuple[set[str], set[str]]:
    """Servidor e prefixo do modelo: os fixos e os do bridge.yaml do modelo, se houver."""
    servidores, prefixos = {SERVIDOR_DO_MODELO}, {PREFIXO_DO_MODELO}
    try:
        cfg = configuracao.carregar(MODELO / configuracao.ARQUIVO)
        servidores.add(cfg.servidor)
        prefixos.add(cfg.prefixo)
    except configuracao.ErroConfiguracao:
        pass
    return servidores, prefixos


def versao_do_metodo() -> str:
    arq = MODELO / configuracao.ARQUIVO
    try:
        dados = yaml.safe_load(arq.read_text(encoding="utf-8")) or {}
        versao = dados.get("versao_metodo") if isinstance(dados, dict) else None
    except (OSError, yaml.YAMLError, UnicodeDecodeError):
        versao = None
    return str(versao) if versao not in (None, "") else VERSAO_PADRAO


def conferir(destino: Path, nome: str, servidor: str, prefixo: str, kanban: str) -> Path:
    """Recusa com o motivo; devolve a pasta da cópia (<destino>\\auto-bridge)."""
    destino = Path(destino).resolve()
    if not destino.is_dir():
        raise ErroIniciar(f"destino {destino} não existe (ou não é pasta). Crie a pasta do projeto antes.")
    alvo = destino / PASTA_COPIA
    if alvo.exists():
        raise ErroIniciar(f"{alvo} já existe: o projeto já tem um auto-bridge. Nada foi gravado.")
    if destino == MODELO or MODELO in destino.parents:
        raise ErroIniciar(f"destino {destino} fica dentro do modelo ({MODELO}): escolha a pasta do projeto.")
    for campo, valor in (("nome", nome), ("kanban", kanban)):
        if not valor.strip():
            raise ErroIniciar(f"{campo} vazio.")
        if any(ord(c) < 32 for c in valor):
            raise ErroIniciar(f"{campo} com caractere de controle (quebra de linha?): {valor!r}")
    if not configuracao._RX_SERVIDOR.match(servidor):
        raise ErroIniciar(f"servidor inválido: {servidor!r} (letras, números, '-', '_' e '.')")
    if not configuracao._RX_PREFIXO.match(prefixo):
        raise ErroIniciar(
            f"prefixo inválido: {prefixo!r} (começa com letra; só letras, números e '_')"
        )
    servidores, prefixos = nomes_do_modelo()
    if servidor in servidores:
        raise ErroIniciar(
            f"servidor {servidor!r} é o do modelo: dois projetos no mesmo Claude Desktop colidiriam. "
            "Escolha um nome próprio do projeto."
        )
    if prefixo in prefixos:
        raise ErroIniciar(
            f"prefixo {prefixo!r} é o do modelo: as tools colidiriam com as do modelo. "
            "Escolha um prefixo próprio do projeto."
        )
    for arq in (destino / "CLAUDE.md", destino / ".gitignore"):
        if arq.exists() and not arq.is_file():
            raise ErroIniciar(f"{arq} existe e não é arquivo. Nada foi gravado.")
        if arq.is_file():
            try:
                arq.read_text(encoding="utf-8")
            except UnicodeDecodeError as e:
                raise ErroIniciar(f"{arq} não está em UTF-8 ({e}). Nada foi gravado.") from e
    return alvo


# ── Cópia ────────────────────────────────────────────────────────────────────


def _ignorar(pasta: str, nomes: list[str]) -> set[str]:
    rel = Path(pasta).resolve().relative_to(MODELO)
    fora = set()
    for n in nomes:
        caminho = (rel / n).as_posix()
        if caminho in EXCLUIDOS or n in EXCLUIDOS_EM_QUALQUER_NIVEL:
            fora.add(n)
    return fora


def copiar_modelo(alvo: Path) -> None:
    shutil.copytree(MODELO, alvo, ignore=_ignorar)


# ── bridge.yaml, soul.md, CLAUDE.md e notas ─────────────────────────────────


def gerar_bridge_yaml(alvo: Path, nome: str, servidor: str, prefixo: str, kanban: str,
                      testes: str | None = None, regras: list[str] | None = None,
                      quadro: dict | None = None, porta_observa: int | None = None) -> Path:  # fmt: skip
    """Valores entre aspas duplas no formato JSON (YAML válido com aspas, dois-pontos e acentos).
    Com o quadro do projeto achado, kanban.pasta e kanban.etapas vêm dele (sem coluna: null)."""
    texto = ler_texto(TEMPLATES / "bridge.yaml")
    trocas = {
        "<versão do método>": versao_do_metodo(),
        '"<nome do projeto>"': json.dumps(nome.strip(), ensure_ascii=False),
        '"<nome do quadro>"': json.dumps(kanban.strip(), ensure_ascii=False),
        '"<ponte-nome>"': json.dumps(servidor),
        '"<ponte_prefixo_>"': json.dumps(prefixo),
    }
    if testes is not None:
        trocas[SINAL_TESTES] = json.dumps(testes.strip(), ensure_ascii=False)
    if regras:
        trocas[SINAL_REGRA] = "\n".join(f"  - {json.dumps(r.strip(), ensure_ascii=False)}" for r in regras)
    if quadro is not None:
        trocas["  pasta: null"] = "  pasta: " + json.dumps(quadro["relativo"], ensure_ascii=False)
        for etapa in configuracao.ETAPAS:
            coluna = quadro["etapas"][etapa]
            valor = "null" if coluna is None else json.dumps(coluna, ensure_ascii=False)
            trocas[f'    {etapa}: "{configuracao.COLUNAS_DO_METODO[etapa]}"'] = f"    {etapa}: {valor}"
    if porta_observa is not None:
        trocas["  porta_observa: null"] = f"  porta_observa: {porta_observa}"
    for sinal, valor in trocas.items():
        if sinal not in texto:
            raise ErroIniciar(f"templates\\bridge.yaml sem o valor-modelo {sinal}: modelo alterado?")
        texto = texto.replace(sinal, valor, 1)
    arq = alvo / configuracao.ARQUIVO
    gravar_crlf(arq, texto)
    return arq


def _achatar(dados, prefixo: str = "") -> dict[str, object]:
    planos: dict[str, object] = {}
    if isinstance(dados, dict):
        for k, v in dados.items():
            planos.update(_achatar(v, f"{prefixo}{k}."))
    else:
        planos[prefixo[:-1]] = dados
    return planos


def valores_das_variaveis(arquivo: Path) -> dict[str, str]:
    """As variáveis {{campo}} dos modelos, a partir de um bridge.yaml: os campos do arquivo
    (projeto.nome, mcp.prefixo_tools…) e quatro derivados: projeto.raiz e auto_bridge.raiz
    (caminhos completos), auto_bridge.pasta (a cópia vista da raiz do projeto) e
    regras_do_dominio (lista em tópicos)."""
    cfg = configuracao.carregar(arquivo)
    dados = yaml.safe_load(arquivo.read_text(encoding="utf-8")) or {}
    valores = {
        k: ("—" if v is None else str(v))
        for k, v in _achatar(dados).items()
        if not isinstance(v, list)
    }
    regras = dados.get("regras_do_dominio") or []
    if not isinstance(regras, list):
        regras = [regras]
    valores["regras_do_dominio"] = (
        "\n".join(f"- {r}" for r in regras) if regras else "- (nenhuma declarada no bridge.yaml)"
    )
    valores["projeto.raiz"] = str(cfg.raiz_projeto)
    valores["auto_bridge.raiz"] = str(cfg.raiz_auto_bridge)
    valores["auto_bridge.pasta"] = os.path.relpath(cfg.raiz_auto_bridge, cfg.raiz_projeto)
    return valores


def renderizar(texto: str, valores: dict[str, str], origem: str = "modelo") -> str:
    """Troca cada {{campo}}; variável desconhecida é erro (nada de {{ }} sobrando)."""

    def troca(m: re.Match) -> str:
        chave = m.group(1)
        if chave not in valores:
            raise ErroIniciar(f"variável {{{{{chave}}}}} do {origem} não existe no bridge.yaml")
        return valores[chave]

    return _RX_VARIAVEL.sub(troca, texto)


def gerar_notas(alvo: Path) -> dict[str, Path]:
    """bridge-notes\\ da cópia: ponte.md e andamento.md (de templates\\bridge-notes\\), soul.md e
    CLAUDE.md (de templates\\), todos preenchidos pelo bridge.yaml da cópia."""
    valores = valores_das_variaveis(alvo / configuracao.ARQUIVO)
    notas = alvo / configuracao.NOTAS
    fontes = {
        "ponte.md": TEMPLATES / "bridge-notes" / "ponte.md",
        "andamento.md": TEMPLATES / "bridge-notes" / "andamento.md",
        "soul.md": TEMPLATES / "soul.md",
        "CLAUDE.md": TEMPLATES / "CLAUDE.md",
    }
    gerados = {}
    for nome, fonte in fontes.items():
        texto = renderizar(ler_texto(fonte), valores, f"templates\\{fonte.relative_to(TEMPLATES)}")
        gerados[nome] = notas / nome
        gravar_crlf(gerados[nome], texto)
    return gerados


def sinais_pendentes(arquivo: Path) -> list[str]:
    """Campos do bridge.yaml que ainda têm valor-modelo entre <sinais>."""
    dados = yaml.safe_load(arquivo.read_text(encoding="utf-8")) or {}
    pendentes = []
    for k, v in _achatar(dados).items():
        itens = v if isinstance(v, list) else [v]
        if any(isinstance(i, str) and i.startswith("<") and i.endswith(">") for i in itens):
            pendentes.append(k)
    return pendentes


# ── CLAUDE.md e .gitignore da raiz do projeto ────────────────────────────────


def _acrescentar_linhas(arquivo: Path, linhas: tuple[str, ...], pasta: Path) -> dict:
    """Cria o arquivo com as linhas (CRLF), ou faz backup (em `pasta`) e acrescenta só as que
    faltam. O arquivo que existe é lido e gravado em binário: os bytes dele ficam como estão (BOM
    e fim de linha incluídos) e as linhas novas vão no fim, com o fim de linha dele.
    Rodar de novo não duplica (mudou=False)."""
    if not arquivo.exists():
        gravar_crlf(arquivo, "\n".join(linhas) + "\n")
        return {"mudou": True, "criado": True, "backup": None, "acrescentadas": list(linhas)}
    dados = arquivo.read_bytes()
    texto = dados.decode("utf-8").removeprefix("\ufeff")
    existentes = {linha.strip() for linha in texto.splitlines()}
    faltam = [linha for linha in linhas if linha not in existentes]
    if not faltam:
        return {"mudou": False, "criado": False, "backup": None, "acrescentadas": []}
    backup = _backup(arquivo, pasta)
    eol = fim_de_linha(dados)
    novo = dados
    if novo and not novo.endswith((b"\n", b"\r")):
        novo += eol
    novo += eol.join(linha.encode("utf-8") for linha in faltam) + eol
    with open(arquivo, "wb") as f:
        f.write(novo)
    return {"mudou": True, "criado": False, "backup": backup, "acrescentadas": faltam}


def ligar_claude_md(destino: Path) -> dict:
    """CLAUDE.md da raiz do projeto com a linha de import das regras geradas; backup em
    auto-bridge\\x_backup\\iniciar\\."""
    return _acrescentar_linhas(Path(destino) / "CLAUDE.md", (LINHA_IMPORT,), pasta_backup(destino))


def ajustar_gitignore(destino: Path) -> dict:
    """.gitignore da raiz do projeto com as linhas do método; backup em auto-bridge\\x_backup\\iniciar\\."""
    return _acrescentar_linhas(Path(destino) / ".gitignore", LINHAS_GITIGNORE, pasta_backup(destino))


# ── Kanban (Backlog.md) ──────────────────────────────────────────────────────


def achar_backlog() -> str | None:
    return shutil.which("backlog")


def procurar_quadro(destino: Path) -> dict | None:
    """O quadro que o projeto já tem, só lendo: None se não há; senão, a pasta (relativa à
    raiz do projeto, barra normal), o formato, as colunas, as etapas casadas (sem coluna: None), as
    etapas sem coluna e os avisos."""
    destino = Path(destino).resolve()
    quadro, avisos = configuracao.achar_quadro(destino)
    if quadro is None:
        return None
    try:
        colunas = configuracao.colunas_do_quadro(quadro.config)
    except configuracao.ErroConfiguracao as e:
        avisos.append(f"{e}: as etapas ficaram sem coluna.")
        colunas = []
    etapas, sem_coluna = configuracao.casar_etapas(colunas)
    return {
        "pasta": quadro.pasta,
        "relativo": Path(os.path.relpath(quadro.pasta, destino)).as_posix(),
        "formato": quadro.formato,
        "colunas": colunas,
        "etapas": etapas,
        "sem_coluna": sem_coluna,
        "avisos": avisos,
    }


def aviso_sem_coluna(quadro: dict) -> str | None:
    """O aviso das etapas do método que ficaram sem coluna no quadro do projeto."""
    if not quadro["sem_coluna"]:
        return None
    faltam = ", ".join(f"{e} ({configuracao.COLUNAS_DO_METODO[e]})" for e in quadro["sem_coluna"])
    colunas = ", ".join(quadro["colunas"]) or "nenhuma lida"
    return (
        f"o quadro do projeto ({quadro['pasta']}) não tem coluna de nome igual para: {faltam}. Colunas dele: "
        f"{colunas}. Essas etapas ficaram null em kanban.etapas do bridge.yaml da cópia: preencha com o nome "
        "da coluna que faz o papel de cada uma (o quadro não foi alterado)."
    )


_RX_STATUSES = re.compile(r"^statuses:[^\r\n]*", re.MULTILINE)
_RX_PADRAO = re.compile(r"^default_status:[^\r\n]*", re.MULTILINE)


def colunas_do_metodo_no_quadro(config: Path) -> None:
    """No quadro que o iniciar acabou de criar: as cinco colunas do método, "A fazer" como
    padrão. Só as linhas statuses e default_status mudam; o resto fica como o Backlog.md gravou."""
    dados = config.read_bytes()
    eol = "\r\n" if b"\r\n" in dados else "\n"
    texto = dados.decode("utf-8")
    colunas = list(configuracao.COLUNAS_DO_METODO.values())
    statuses = "statuses: [" + ", ".join(json.dumps(c, ensure_ascii=False) for c in colunas) + "]"
    padrao = "default_status: " + json.dumps(colunas[0], ensure_ascii=False)
    texto = _RX_STATUSES.sub(statuses, texto, count=1) if _RX_STATUSES.search(texto) else texto + statuses + eol
    texto = _RX_PADRAO.sub(padrao, texto, count=1) if _RX_PADRAO.search(texto) else texto + padrao + eol
    with open(config, "w", encoding="utf-8", newline="") as f:
        f.write(texto)


def criar_kanban(notas: Path, nome_quadro: str, timeout_s: int = 120) -> tuple[bool, str]:
    """Cria o quadro do Backlog.md em bridge-notes\\, sem perguntas, com as cinco colunas do método.
    Nunca interrompe o iniciar: devolve (criou?, mensagem)."""
    exe = achar_backlog()
    if exe is None:
        return False, (
            "comando backlog (Backlog.md) não encontrado: o quadro não foi criado. Depois de "
            f'instalar (npm i -g backlog.md), rode em {notas}: backlog init "{nome_quadro}" '
            "--defaults --integration-mode none --no-git"
        )
    comando = [exe, "init", nome_quadro, "--defaults", "--integration-mode", "none", "--no-git"]
    try:
        r = subprocess.run(
            comando, cwd=notas, env={**os.environ, "BACKLOG_CWD": str(notas)},
            stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=timeout_s,
        )  # fmt: skip
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"backlog init falhou ({e}); o quadro não foi criado."
    if r.returncode != 0 or not (notas / "backlog").is_dir():
        fim = (r.stdout + r.stderr).strip().splitlines()[-3:]
        return False, f"backlog init falhou (saída {r.returncode}): {' | '.join(fim)}"
    config = notas / "backlog" / "config.yml"
    if not config.is_file():
        return True, f'quadro "{nome_quadro}" criado em {notas / "backlog"} (sem config.yml: colunas do Backlog.md)'
    colunas_do_metodo_no_quadro(config)
    return True, (f'quadro "{nome_quadro}" criado em {notas / "backlog"}, com as colunas '
                  f'{", ".join(configuracao.COLUNAS_DO_METODO.values())}')  # fmt: skip


# ── Conferência do nome no Claude Desktop (só leitura) ───────────────────────


def servidor_ja_no_desktop(servidor: str, config: Path | None) -> str | None:
    """Se o Claude Desktop já tem um servidor com esse nome, o caminho do servidor.py dele."""
    if config is None or not config.is_file():
        return None
    try:
        atual = (registrar.ler_config_desktop(config).get("mcpServers") or {}).get(servidor)
    except registrar.ErroRegistro:
        return None
    if atual is None:
        return None
    return str((atual.get("args") or ["?"])[0])


# ── Fluxo ────────────────────────────────────────────────────────────────────


def iniciar(destino: Path, nome: str, servidor: str, prefixo: str, kanban: str | None = None,
            config_desktop: Path | None = None, testes: str | None = None,
            regras: list[str] | None = None, sem_quadro: bool = False,
            porta_observa: str | None = None) -> dict:  # fmt: skip
    """Prepara o projeto. Devolve o que foi gravado e os avisos. Com o quadro do projeto achado na
    raiz (quadro), ele é usado onde está e nada é criado (kanban: None). Sem ele: com sem_quadro, o
    quadro do Backlog.md não é criado e não há aviso (kanban: None); senão, o iniciar cria o do
    auto-bridge (kanban: (criou?, mensagem)). O kanban.nome do bridge.yaml segue preenchido."""
    if sem_quadro and kanban not in (None, ""):
        raise ErroIniciar("--sem-quadro e --kanban juntos: escolha um. Nada foi gravado.")
    kanban = kanban if kanban not in (None, "") else f"{nome.strip()} · auto-bridge"
    conferir_opcoes(testes, regras)
    alvo = conferir(Path(destino), nome, servidor, prefixo, kanban)
    destino = alvo.parent
    porta = escolher_porta(porta_observa, config_desktop, alvo)  # recusa antes de gravar
    avisos: list[str] = []
    existente = procurar_quadro(destino)  # só lê, antes de qualquer gravação
    if existente is not None:
        avisos += existente["avisos"]
        sem_coluna = aviso_sem_coluna(existente)
        if sem_coluna:
            avisos.append(sem_coluna)
    outro = servidor_ja_no_desktop(servidor, config_desktop)
    if outro is not None:
        avisos.append(
            f'o Claude Desktop já tem um servidor "{servidor}" ({outro}): o registrar.py da cópia vai '
            "recusar. Troque mcp.servidor no bridge.yaml da cópia antes de registrar."
        )
    copiar_modelo(alvo)
    yaml_gerado = gerar_bridge_yaml(alvo, nome, servidor, prefixo, kanban, testes, regras, existente, porta)
    configuracao.carregar(yaml_gerado)  # o gerado tem de carregar como a ponte o carrega
    notas = gerar_notas(alvo)
    claude = ligar_claude_md(destino)
    gitignore = ajustar_gitignore(destino)
    quadro = None if (sem_quadro or existente is not None) else criar_kanban(alvo / configuracao.NOTAS, kanban)
    if quadro is not None and not quadro[0]:
        avisos.append(quadro[1])
    pendentes = sinais_pendentes(yaml_gerado)
    if pendentes:
        avisos.append(
            f"bridge.yaml da cópia com valor-modelo entre <sinais> em: {', '.join(pendentes)}. "
            "Antes do primeiro bilhete, troque pelos valores do projeto ali e no bloco do projeto "
            "do bridge-notes\\soul.md e do bridge-notes\\CLAUDE.md."
        )
    return {
        "alvo": alvo,
        "bridge_yaml": yaml_gerado,
        "notas": notas,
        "claude_md": claude,
        "gitignore": gitignore,
        "kanban": quadro,
        "quadro_existente": existente,
        "pendentes": pendentes,
        "avisos": avisos,
        "pontes": pontes_registradas(config_desktop),
        "porta_observa": porta,
    }


def pontes_registradas(config: Path | None) -> list[str] | None:
    """Os servidores MCP do Claude Desktop (só leitura); config ilegível → None."""
    if config is None or not Path(config).is_file():
        return []
    try:
        return sorted((registrar.ler_config_desktop(Path(config)).get("mcpServers") or {}).keys())
    except registrar.ErroRegistro:
        return None


def comandos_para_o_dono(alvo: Path, pendentes: list[str] | tuple = (), pontes: list[str] | None = (),
                         prefixo: str = "<prefixo>", pelo_install: bool = False) -> str:  # fmt: skip
    """A lista final, na ordem de execução, com os comandos completos (PowerShell). Com
    pelo_install, sem o uv sync, o registro, o doctor e o commit (o install.ps1 -Projeto já faz)."""
    alvo = Path(alvo)
    destino = alvo.parent
    notas = alvo / configuracao.NOTAS
    passos: list[list[str]] = []
    if pendentes:
        passos.append([
            f"Preencha os <sinais> ({', '.join(pendentes)}) no {alvo / configuracao.ARQUIVO} e no bloco do "
            f"projeto do {notas / 'soul.md'} e do {notas / 'CLAUDE.md'} (entre os marcadores projeto:inicio e "
            "projeto:fim).",
        ])  # fmt: skip
    passos += [] if pelo_install else [
        ["Instale as ferramentas da cópia (PowerShell):", f"    cd {alvo}", "    uv sync --project tools-bridge"],
        ["Registre a ponte no Claude Desktop (mesma pasta):",
         "    tools-bridge\\.venv\\Scripts\\python.exe tools-bridge\\ponte\\registrar.py"],
        ["Confira a cópia (mesma pasta; esperado: nenhum ❌):",
         "    powershell -NoProfile -ExecutionPolicy Bypass -File .\\doctor.ps1"],
        ["Faça o commit da cópia, na raiz do projeto:", f"    cd {destino}",
         "    git add -A auto-bridge CLAUDE.md .gitignore",
         '    git commit -m "auto-bridge: cópia do método"'],
    ]  # fmt: skip
    if pontes is None:
        registradas = "não deu para ler o registro do Claude Desktop"
    elif pontes:
        registradas = "registradas hoje no Claude Desktop: " + ", ".join(pontes)
    else:
        registradas = "nenhuma registrada encontrada no Claude Desktop"
    passos += [
        ["Antes de reiniciar, confira se as pontes de todos os projetos estão livres: no chat de cada projeto, "
         "peça o andamento da ponte (<prefixo>andamento) e confira que nenhuma execução está \"rodando\" "
         f"({registradas}).", "    Com um lote rodando, espere ele terminar."],
        ["Reinicie o Claude Desktop pela bandeja (Sair, e abra de novo). Só pessoa."],
        [f"Crie o Project no Claude Desktop e cole o conteúdo de {notas / 'soul.md'} nas Instruções; depois do "
         f"reinício, num chat novo do Project, ligue a pasta {destino} pelo Add folder e confira as tools "
         f"{prefixo}entregar, {prefixo}andamento… Só pessoa."],
    ]  # fmt: skip
    linhas = ["O que ainda é do dono, nesta ordem (o install.ps1 faz o resto):" if pelo_install
              else "Próximos passos, nesta ordem:"]  # fmt: skip
    for k, passo in enumerate(passos, 1):
        linhas.append(f"  {k}. {passo[0]}")
        linhas += [f"   {x}" for x in passo[1:]]
    return "\n".join(linhas)


def _argumentos(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="iniciar.py", description="Prepara um projeto para o auto-bridge.")
    p.add_argument("--destino")
    p.add_argument("--nome")
    p.add_argument("--servidor")
    p.add_argument("--prefixo")
    p.add_argument("--kanban")
    p.add_argument("--testes")
    p.add_argument("--regra", action="append")
    p.add_argument("--sem-quadro", action="store_true")
    p.add_argument("--porta-observa")
    p.add_argument("--pelo-install", action="store_true")
    p.add_argument("--sem-perguntas", action="store_true")
    return p.parse_args(argv)


def completar(args: argparse.Namespace, perguntar=input) -> argparse.Namespace:
    """Pergunta no terminal o campo obrigatório que faltar; com --sem-perguntas, a falta é erro
    com o nome do campo. --sem-quadro com --kanban é erro antes de qualquer pergunta."""
    if args.sem_quadro and args.kanban:
        raise ErroIniciar("--sem-quadro e --kanban juntos: escolha um. Nada foi gravado.")
    faltando = [(c, o, q) for c, o, q in CAMPOS if not (getattr(args, c) or "").strip()]
    if faltando and args.sem_perguntas:
        raise ErroIniciar(
            "campo obrigatório faltando (--sem-perguntas): " + ", ".join(o for _, o, _ in faltando)
        )
    for campo, _opcao, pergunta in faltando:
        valor = ""
        while not valor.strip():
            valor = perguntar(f"{pergunta}: ")
        setattr(args, campo, valor.strip())
    if not args.kanban and not args.sem_perguntas and not args.sem_quadro:
        padrao = f"{args.nome.strip()} · auto-bridge"
        args.kanban = perguntar(f'Nome do quadro do Backlog.md (Enter: "{padrao}"): ').strip() or padrao
    if args.testes is None and not args.sem_perguntas:
        args.testes = perguntar("Comando de testes do projeto (Enter: deixar para depois): ").strip() or None
    if not args.regra and not args.sem_perguntas:
        regras: list[str] = []
        while True:
            fim = "terminar" if regras else "deixar para depois"
            regra = perguntar(f"Regra do domínio {len(regras) + 1} (Enter vazio: {fim}): ").strip()
            if not regra:
                break
            regras.append(regra)
        args.regra = regras or None
    return args


def main(argv: list[str], perguntar=input, config_desktop: Path | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    args = _argumentos(argv)
    try:
        args = completar(args, perguntar)
        if config_desktop is None:
            config_desktop = registrar.config_do_desktop()
        r = iniciar(Path(args.destino), args.nome, args.servidor, args.prefixo, args.kanban,
                    config_desktop=config_desktop, testes=args.testes, regras=args.regra,
                    sem_quadro=args.sem_quadro, porta_observa=args.porta_observa)  # fmt: skip
    except (ErroIniciar, configuracao.ErroConfiguracao) as e:
        print(f"ERRO  {e}")
        return 1
    except (EOFError, KeyboardInterrupt):
        print("ERRO  interrompido antes de terminar as perguntas; nada foi gravado.")
        return 1
    except OSError as e:
        print(f"ERRO  {e} (o que já foi gravado fica como está; confira {Path(args.destino)})")
        return 1
    alvo = r["alvo"]
    destino_do_projeto = alvo.parent
    print(f"OK    modelo copiado para {alvo}")
    porta = r["porta_observa"]
    print(f"OK    {r['bridge_yaml']} (projeto.pasta: ..{'' if porta is None else f'; porta_observa: {porta}'})")
    for arq in r["notas"].values():
        print(f"OK    {arq}")
    for rotulo, info in (("CLAUDE.md", r["claude_md"]), (".gitignore", r["gitignore"])):
        if info["criado"]:
            print(f"OK    {rotulo} da raiz criado")
        elif info["mudou"]:
            print(f"OK    {rotulo} da raiz: acrescentado {', '.join(info['acrescentadas'])} "
                  f"(backup: {info['backup'].relative_to(destino_do_projeto)})")  # fmt: skip
        else:
            print(f"OK    {rotulo} da raiz já estava em dia")
    if r["kanban"] and r["kanban"][0]:
        print(f"OK    {r['kanban'][1]}")
    if r["quadro_existente"]:
        q = r["quadro_existente"]
        print(f"OK    quadro do projeto em {q['pasta']} ({q['formato']}): usado onde está, sem criar outro nem "
              f"gravar nele (kanban.pasta: {q['relativo']})")  # fmt: skip
    for aviso in r["avisos"]:
        print(f"AVISO {aviso}")
    print()
    print(comandos_para_o_dono(alvo, r["pendentes"], r["pontes"], args.prefixo, args.pelo_install))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
