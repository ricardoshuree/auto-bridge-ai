"""
tools-bridge/ponte/registrar.py — registra a ponte no Claude Desktop (ou tira, com --remover).

Grava no claude_desktop_config.json a entrada com o nome do bridge.yaml (mcp.servidor), o Python
de tools-bridge\\.venv e o servidor.py em caminho completo. Antes de mudar um arquivo que existe,
copia para claude_desktop_config.backup_AAAAMMDD_HHMMSS.json na mesma pasta. Os outros servidores
e chaves ficam como estão. Rodar de novo com tudo igual não grava nada.

Recusa, com o motivo: bridge.yaml ausente ou incompleto; Python do .venv ausente (rode
"uv sync --project tools-bridge"); outro servidor com o mesmo nome apontando para outro
servidor.py (outro projeto: troque mcp.servidor no bridge.yaml).

Uso, na raiz do auto-bridge (o dono roda; depois, reiniciar o Claude Desktop pela bandeja):
    tools-bridge\\.venv\\Scripts\\python.exe tools-bridge\\ponte\\registrar.py
    tools-bridge\\.venv\\Scripts\\python.exe tools-bridge\\ponte\\registrar.py --remover [--raiz <cópia>]
    tools-bridge\\.venv\\Scripts\\python.exe tools-bridge\\ponte\\registrar.py --outros [--raiz <cópia>]

--remover só tira a ponte se o servidor.py registrado com aquele nome for o desta cópia (ou o da
cópia de --raiz); se for o de outra pasta, deixa como está e diz qual é.

--outros só lê: imprime em JSON os outros auto-bridges registrados no Claude Desktop (servidor,
raiz, porta_observa e se há lote rodando), tirando o de --raiz. Usado pelo
install.ps1 -Projeto.

A variável de ambiente AUTO_BRIDGE_CONFIG_DESKTOP, se definida, aponta o claude_desktop_config.json
a usar (os testes e o ensaio usam uma configuração de mentira; o dono não precisa dela).
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import configuracao

TOOLS = Path(__file__).resolve().parents[1]  # tools-bridge\


class ErroRegistro(RuntimeError):
    """Registro recusado, com o motivo."""


VARIAVEL_CONFIG = "AUTO_BRIDGE_CONFIG_DESKTOP"


def config_do_desktop() -> Path | None:
    """O claude_desktop_config.json que o Claude Desktop usa: AUTO_BRIDGE_CONFIG_DESKTOP, se
    definida (testes e ensaio) → Claude-Data (o mais recente) → MSIX (Packages, pastas Claude_*) →
    Roaming → Local."""
    if os.environ.get(VARIAVEL_CONFIG):
        return Path(os.environ[VARIAVEL_CONFIG])
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    roaming = Path(os.environ.get("APPDATA", ""))
    candidatos: list[Path] = []
    dados = local / "Claude-Data"
    if dados.is_dir():
        achados = [p for p in dados.glob("claude_*/claude_desktop_config.json") if p.is_file()]
        candidatos += sorted(achados, key=lambda p: p.stat().st_mtime, reverse=True)
    pacotes = local / "Packages"
    if pacotes.is_dir():
        for pasta in pacotes.iterdir():
            if pasta.name.startswith("Claude_") and pasta.is_dir():
                candidatos.append(
                    pasta / "LocalCache" / "Roaming" / "Claude" / "claude_desktop_config.json"
                )
    candidatos += [
        roaming / "Claude" / "claude_desktop_config.json",
        local / "Claude" / "claude_desktop_config.json",
    ]
    for c in candidatos:
        if c.is_file() and c.stat().st_size > 10:
            return c
    for c in candidatos:
        if c.parent.is_dir():
            return c
    return None


def entrada_desktop(tools: Path = TOOLS) -> dict:
    """Como o Claude Desktop sobe a ponte: Python de tools-bridge\\.venv e servidor.py em caminho
    completo."""
    return {
        "command": str(tools / ".venv" / "Scripts" / "python.exe"),
        "args": [str(tools / "ponte" / "servidor.py")],
        "env": {"PYTHONUTF8": "1"},
    }


def ler_config_desktop(config: Path) -> dict:
    if not config.exists():
        return {}
    try:
        dados = json.loads(config.read_text(encoding="utf-8") or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ErroRegistro(f"{config} ilegível ({e}); corrija à mão antes de registrar") from e
    if not isinstance(dados, dict):
        raise ErroRegistro(f"{config} não é um objeto JSON; corrija à mão antes de registrar")
    return dados


def nome_backup(config: Path) -> Path:
    """claude_desktop_config.backup_AAAAMMDD_HHMMSS.json na mesma pasta; no mesmo segundo,
    _2, _3… (um backup nunca sobrescreve outro)."""
    base = f"claude_desktop_config.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    candidato = config.with_name(base + ".json")
    n = 2
    while candidato.exists():
        candidato = config.with_name(f"{base}_{n}.json")
        n += 1
    return candidato


def _gravar(config: Path, dados: dict) -> None:
    config.parent.mkdir(parents=True, exist_ok=True)
    tmp = config.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, config)


def situacao_registro(config: Path | None, nome: str, tools: Path = TOOLS) -> str:
    """ "registrado", "diferente" (outro caminho), "ausente" ou "sem desktop"."""
    if config is None:
        return "sem desktop"
    atual = (ler_config_desktop(config).get("mcpServers") or {}).get(nome)
    if atual is None:
        return "ausente"
    return "registrado" if atual == entrada_desktop(tools) else "diferente"


def registrar_no_desktop(config: Path, nome: str, tools: Path = TOOLS) -> dict:
    """Grava a ponte `nome` no config do Desktop. Idempotente: igual → não grava nada."""
    entrada = entrada_desktop(tools)
    if not Path(entrada["command"]).is_file():
        raise ErroRegistro(
            f"Python do .venv não encontrado em {entrada['command']}. Rode antes, na raiz do "
            "auto-bridge: uv sync --project tools-bridge"
        )
    dados = ler_config_desktop(config)
    servidores = dados.setdefault("mcpServers", {})
    atual = servidores.get(nome)
    if atual == entrada:
        return {"mudou": False, "backup": None}
    if atual is not None and (atual.get("args") or [None])[0] != entrada["args"][0]:
        raise ErroRegistro(
            f'Já existe um servidor "{nome}" no Claude Desktop apontando para '
            f"{(atual.get('args') or ['?'])[0]} (outro projeto?). Nada mudou. Troque mcp.servidor "
            "no bridge.yaml por um nome único, ou remova o outro antes."
        )
    backup = None
    if config.exists():
        backup = nome_backup(config)
        backup.write_bytes(config.read_bytes())
    servidores[nome] = entrada
    _gravar(config, dados)
    return {"mudou": True, "backup": backup}


def remover_do_desktop(config: Path, nome: str, tools: Path = TOOLS) -> dict:
    """Tira a ponte `nome` do config do Desktop, com backup do arquivo na mesma pasta, só quando o
    servidor.py registrado é o desta cópia (`tools`). Sem registro: não grava nada (mudou=False).
    Registro de outra pasta (o mesmo projeto noutro lugar da máquina, com o mesmo nome de ponte):
    não grava nada e devolve o servidor.py registrado em "outro". Os outros servidores e chaves
    ficam como estão."""
    dados = ler_config_desktop(config)
    servidores = dados.get("mcpServers") or {}
    if nome not in servidores:
        return {"mudou": False, "backup": None}
    atual = servidores[nome]
    registrado = (atual.get("args") or [None])[0] if isinstance(atual, dict) else None
    if not isinstance(registrado, str) or not _mesmo(Path(registrado), Path(tools) / "ponte" / "servidor.py"):
        return {"mudou": False, "backup": None, "outro": registrado if isinstance(registrado, str) else "?"}
    backup = nome_backup(config)
    backup.write_bytes(config.read_bytes())
    del servidores[nome]
    _gravar(config, dados)
    return {"mudou": True, "backup": backup}


# ── Os outros auto-bridges registrados (só leitura) ─────────────────────────


def _mesmo(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _porta_do_yaml(arq: Path):
    """execucao.porta_observa de um bridge.yaml (int, None ou o texto que estiver lá)."""
    import yaml

    try:
        dados = yaml.safe_load(arq.read_text(encoding="utf-8")) or {}
        return ((dados.get("execucao") or {}).get("porta_observa")) if isinstance(dados, dict) else None
    except (OSError, UnicodeDecodeError, yaml.YAMLError, AttributeError):
        return None


def _lote_rodando(raiz: Path) -> str | None:
    """O id da execução "rodando" (com o processo vivo, ou ainda sem pid) de outro auto-bridge."""
    pasta = raiz / configuracao.NOTAS / "execucoes"
    if not pasta.is_dir():
        return None
    for est in sorted(pasta.glob("*/estado.json"), reverse=True):
        try:
            dados = json.loads(est.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(dados, dict) and dados.get("estado") == "rodando":
            pid = dados.get("pid")
            if not pid or _vivo(pid):
                return est.parent.name
    return None


def _vivo(pid) -> bool:
    try:
        import psutil

        p = psutil.Process(int(pid))
        return p.is_running() and p.status() != psutil.STATUS_ZOMBIE
    except Exception:  # noqa: BLE001 (sem processo ou sem psutil = morto)
        return False


def outros_projetos(config: Path | None, propria: Path | None = None) -> list[dict]:
    """Os auto-bridges registrados no Claude Desktop (entrada com servidor.py nos args e bridge.yaml
    dois níveis acima), tirando a
    raiz `propria`: servidor, raiz, porta_observa e o lote rodando (id ou None). Só lê; config
    ausente ou ilegível → []."""
    if config is None or not Path(config).is_file():
        return []
    try:
        servidores = ler_config_desktop(Path(config)).get("mcpServers") or {}
    except ErroRegistro:
        return []
    saida = []
    for nome, entrada in servidores.items():
        args = entrada.get("args") if isinstance(entrada, dict) else None
        if not args or Path(str(args[0])).name != "servidor.py":
            continue
        try:
            raiz = Path(str(args[0])).parents[2]
        except IndexError:
            continue
        if propria is not None and _mesmo(raiz, Path(propria)):
            continue
        if not (raiz / configuracao.ARQUIVO).is_file():  # outro servidor MCP com um servidor.py: não é auto-bridge
            continue
        saida.append({
            "servidor": nome,
            "raiz": str(raiz),
            "porta_observa": _porta_do_yaml(raiz / configuracao.ARQUIVO),
            "rodando": _lote_rodando(raiz),
        })  # fmt: skip
    return saida


def _main_outros(argv: list[str], config: Path | None) -> int:
    raiz = None
    resto = [a for a in argv if a != "--outros"]
    if resto[:1] == ["--raiz"] and len(resto) == 2:
        raiz = Path(resto[1])
    elif resto:
        print(f"ERRO  opção desconhecida: {' '.join(resto)} (com --outros, aceito só --raiz <pasta>)")
        return 2
    config = config or config_do_desktop()
    print(json.dumps(outros_projetos(config, raiz), ensure_ascii=False))
    return 0


def main(argv: list[str], config: Path | None = None) -> int:
    if "--outros" in argv:
        return _main_outros(argv, config)
    fora = [a for a in argv if a != "--remover"]
    raiz = None
    if "--remover" in argv and fora[:1] == ["--raiz"] and len(fora) == 2:
        raiz, fora = Path(os.path.abspath(fora[1])), []  # a cópia a tirar (o uninstall usa o registrar.py do modelo)
    if fora:
        print(f"ERRO  opção desconhecida: {' '.join(fora)} (aceito só --remover [--raiz <cópia>] ou --outros)")
        return 2
    tools = raiz / "tools-bridge" if raiz else TOOLS
    try:
        nome = configuracao.carregar(raiz / configuracao.ARQUIVO if raiz else None).servidor
    except configuracao.ErroConfiguracao as e:
        print(f"ERRO  {e}")
        return 1
    config = config or config_do_desktop()
    if config is None:
        print("AVISO Claude Desktop não encontrado neste usuário: nada foi gravado. Instale o "
              "Claude Desktop, abra uma vez e rode de novo.")  # fmt: skip
        return 1
    try:
        if "--remover" in argv:
            r = remover_do_desktop(config, nome, tools)
            acao = "removido de"
        else:
            r = registrar_no_desktop(config, nome, TOOLS)
            acao = "registrado em"
    except (ErroRegistro, OSError) as e:
        print(f"ERRO  {e}")
        return 1
    if r.get("outro"):
        print(f"AVISO {nome} no {config} aponta para outro servidor.py ({r['outro']}), não para o desta "
              f"cópia ({tools / 'ponte' / 'servidor.py'}): ficou como está.")  # fmt: skip
        return 0
    if not r["mudou"]:
        situacao = "não estava registrado em" if "--remover" in argv else "já estava registrado em"
        print(f"OK    {nome} {situacao} {config}: nada mudou.")
        return 0
    print(f"OK    {nome} {acao} {config}")
    print(f"      backup: {r['backup'] or '(arquivo novo, sem backup)'}")
    if "--remover" in argv:
        # sem o reinício, o python.exe da cópia segue em uso e o Windows não apaga a pasta
        print("AVISO Reinicie o Claude Desktop (pela bandeja: Sair, e abra de novo) antes de apagar a "
              "pasta do projeto: até o reinício, o python.exe da cópia continua em uso.")  # fmt: skip
    else:
        print("AVISO Reinicie o Claude Desktop (pela bandeja: Sair, e abra de novo).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
