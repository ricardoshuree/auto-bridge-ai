r"""
tools-bridge/checagens/atalhos.py — lista os atalhos declarados no código. Origem do
marcador: Ponytail, R2 (registro de dívida).

Só lê: nunca altera arquivo nenhum.

Procura o marcador numa linha de comentário (a linha começa, depois dos espaços, por #, //, --,
;, <!--, /* ou *) nos arquivos de texto versionados da raiz do projeto (git ls-files). Formato,
depois do sinal de comentário:

    shortcut: <motivo> · <cartão do backlog>

Cada atalho sai com arquivo:linha, o motivo e o cartão; sem motivo ou sem cartão, fica marcado
como fora do formato. O marcador no meio de uma linha de código (texto, fim de linha) não conta.

Ficam de fora:
  - arquivos .md: são documentação; os do método descrevem o marcador (regras, modelos, bilhetes)
    e citariam exemplos como se fossem dívida;
  - arquivos binários (byte nulo no começo) e os que não estão em UTF-8;
  - o que não é versionado (git ls-files): cache, .venv, bridge-notes\execucoes\.

Uso, na raiz do auto-bridge (sem --raiz, a raiz do projeto do bridge.yaml):
    uv run --project tools-bridge python tools-bridge\checagens\atalhos.py [--raiz <pasta>]
Saída 0 com todos os atalhos no formato (ou nenhum); 1 com algum fora do formato; 2 se não deu
para ler o git.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ponte"))

MARCADOR = "shortcut:"
EXTENSOES_FORA = (".md",)
TIMEOUT_GIT_S = 30
_AMOSTRA_BINARIO = 8192

_RX_MARCADOR = re.compile(r"^\s*(?:#+|//+|--|;+|<!--|/\*+|\*)\s*shortcut:(.*)$")
_RX_FORMATO = re.compile(r"^(?P<motivo>.*?\S.*?)\s+·\s+(?P<cartao>\S.*)$")
_RX_FECHO = re.compile(r"\s*(?:-->|\*/)\s*$")


class ErroAtalhos(RuntimeError):
    """git indisponível ou pasta fora de um repositório, com o motivo."""


@dataclass(frozen=True)
class Atalho:
    arquivo: str  # relativo à raiz, barra normal
    linha: int
    texto: str  # o que vem depois de "shortcut:"
    motivo: str | None
    cartao: str | None

    @property
    def no_formato(self) -> bool:
        return bool(self.motivo and self.cartao)

    def __str__(self) -> str:
        if self.no_formato:
            return f"{self.arquivo}:{self.linha} · {self.motivo} · cartão {self.cartao}"
        falta = "motivo e cartão" if not self.motivo and not self.cartao else ("cartão" if self.motivo else "motivo")  # fmt: skip
        return f"{self.arquivo}:{self.linha} · fora do formato (sem {falta}): {self.texto or '(vazio)'}"

    def como_dict(self) -> dict:
        return {
            "arquivo": self.arquivo,
            "linha": self.linha,
            "motivo": self.motivo,
            "cartao": self.cartao,
            "no_formato": self.no_formato,
            "texto": self.texto,
        }


def ler_marcador(linha: str) -> tuple[str, str | None, str | None] | None:
    """(texto, motivo, cartão) se a linha é um comentário com o marcador; senão None."""
    m = _RX_MARCADOR.match(linha)
    if not m:
        return None
    texto = _RX_FECHO.sub("", m.group(1)).strip()
    f = _RX_FORMATO.match(texto)
    if f:
        return texto, f.group("motivo").strip(), f.group("cartao").strip()
    if texto.startswith("·"):  # sem motivo, só o cartão
        return texto, None, texto.lstrip("· ").strip() or None
    return texto, (texto.rstrip("· ").strip() or None), None


def arquivos_versionados(raiz: Path) -> list[str]:
    try:
        r = subprocess.run(
            ["git", "-c", "core.quotepath=off", "ls-files", "-z"],
            cwd=str(raiz), capture_output=True, timeout=TIMEOUT_GIT_S, check=False,
        )  # fmt: skip
    except (OSError, subprocess.SubprocessError) as e:
        raise ErroAtalhos(f"git ls-files não rodou: {type(e).__name__}: {e}") from e
    if r.returncode != 0:
        erro = r.stderr.decode("utf-8", errors="replace").strip()[:300]
        raise ErroAtalhos(f"git ls-files falhou em {raiz}: {erro}")
    return [p for p in r.stdout.decode("utf-8", errors="replace").split("\0") if p]


def _texto(arq: Path) -> str | None:
    """O texto do arquivo; binário, fora de UTF-8 ou ausente → None."""
    try:
        dados = arq.read_bytes()
    except OSError:
        return None
    if b"\0" in dados[:_AMOSTRA_BINARIO]:
        return None
    try:
        return dados.decode("utf-8")
    except UnicodeDecodeError:
        return None


def procurar(raiz: Path) -> list[Atalho]:
    """Os atalhos declarados nos arquivos de texto versionados de `raiz`, na ordem do git."""
    raiz = Path(raiz)
    atalhos: list[Atalho] = []
    for rel in arquivos_versionados(raiz):
        if rel.lower().endswith(EXTENSOES_FORA):
            continue
        texto = _texto(raiz / rel)
        if texto is None or MARCADOR not in texto:
            continue
        for n, linha in enumerate(texto.splitlines(), start=1):
            lido = ler_marcador(linha)
            if lido:
                atalhos.append(Atalho(rel, n, *lido))
    return atalhos


def relatorio(raiz: Path) -> dict:
    atalhos = procurar(raiz)
    return {
        "atalhos": [a.como_dict() for a in atalhos],
        "total": len(atalhos),
        "fora_do_formato": sum(not a.no_formato for a in atalhos),
        "de_fora": f"arquivos {', '.join(EXTENSOES_FORA)}, binários e não versionados",
    }


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    p = argparse.ArgumentParser(prog="atalhos.py", description="Lista os atalhos declarados no código (só lê).")  # fmt: skip
    p.add_argument("--raiz", help="raiz do projeto (padrão: a do bridge.yaml)")
    args = p.parse_args(argv)
    try:
        if args.raiz:
            raiz = Path(args.raiz)
        else:
            import configuracao

            raiz = configuracao.carregar().raiz_projeto
        atalhos = procurar(raiz)
    except Exception as e:  # noqa: BLE001 (checagem só de leitura: o motivo vai na saída)
        print(f"ERRO  {type(e).__name__}: {e}")
        return 2
    print(f"atalhos · {raiz} (de fora: arquivos {', '.join(EXTENSOES_FORA)}, binários e não versionados)")
    if not atalhos:
        print("OK    nenhum atalho declarado")
        return 0
    fora = 0
    for a in atalhos:
        fora += not a.no_formato
        print(f"{'ATALHO' if a.no_formato else 'ACHADO'} {a}")
    print(f"Resumo: {len(atalhos)} atalho(s), {fora} fora do formato")
    return 1 if fora else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
