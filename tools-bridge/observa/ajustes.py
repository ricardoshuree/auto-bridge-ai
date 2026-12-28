r"""
tools-bridge/observa/ajustes.py — a aba Configurações do observa: leitura, conferência e gravação
do bridge.yaml.

Dois campos mudam por aqui: o aviso (custo.teto_lote_usd) e a parada automática
(custo.parada_lote_usd). Cada um aceita um número maior que zero, até
9999,99, com no máximo duas casas, ou null (desligado). O aviso nunca para o lote. A parada, ligada,
faz o lote parar no fim do item em curso ao chegar no limite (o mesmo caminho do botão Parar da aba
Ao vivo); desligada (o padrão), quem para é o operador. Parada menor ou igual ao aviso é aceita (a
página diz). O campo aposentado custo.freio_lote_usd não é lido nem gravado aqui: se ainda
existir no arquivo, a linha dele fica como está.

A gravação (gravar):
  - lê o arquivo em binário (read_text traduziria o fim de linha) e confere o sha256 que a página leu:
    diferente → 409 (o arquivo mudou por fora; recarregar);
  - troca só o valor nas linhas do aviso e da parada: indentação, comentário da linha, ordem, BOM e
    fim de linha ficam. Campo ausente com a seção custo presente: acrescenta a linha no fim da seção,
    com a indentação e o fim de linha dela. Formato que não dá para trocar com segurança (sem seção custo,
    custo em uma linha só, campo repetido, valor entre aspas ou em várias linhas…) → recusa com o motivo;
  - antes de gravar, relê o texto novo: o YAML dos dois tem de ser igual fora dos dois campos, cada
    um tem de ter o valor pedido, e as demais linhas (a do freio aposentado também) têm de ser idênticas
    byte a byte;
  - backup do arquivo atual em <raiz do auto-bridge>\x_backup\observa\ (o caminho de origem no nome);
    backup que falha → não grava;
  - arquivo inteiro de uma vez (temporário na mesma pasta e troca); uma gravação por vez (trava).

Toda recusa é ErroAjuste(status, motivo) e deixa o arquivo byte a byte igual.

Limite inválido no arquivo: aviso ou parada escritos à mão com texto, booleano, zero,
negativo ou infinito → a leitura (e a gravação) recusam com 422, o campo, o valor e "corrija no
bridge.yaml". A regra é a da ponte (configuracao.motivo_limite_invalido), sem segunda cópia. Campo
ausente ou null → desligado. Valor inválido no freio aposentado não recusa nada.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import threading
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ponte"))
import configuracao  # noqa: E402  (a regra dos limites de custo, a mesma da ponte)

CAMPOS = {"aviso": "teto_lote_usd", "parada": configuracao.CAMPO_PARADA}  # nome na página → campo em custo
VALOR_MAXIMO = Decimal("9999.99")
CORPO_MAXIMO = 4096  # bytes do corpo do POST
PASTA_BACKUP = Path("x_backup") / "observa"

_trava = threading.Lock()

_RX_CUSTO = re.compile(r"^custo:[ \t]*(#.*)?$")
_RX_CHAVE_RAIZ = re.compile(r"^[^\s#]")
_RX_VALOR = re.compile(r"^(?:null|~|Null|NULL|[0-9]+(?:\.[0-9]+)?)$")


class ErroAjuste(Exception):
    """Recusa com o status HTTP e o motivo (nada gravado)."""

    def __init__(self, status: int, motivo: str):
        super().__init__(motivo)
        self.status, self.motivo = status, motivo


def sha256(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def _yaml(dados: bytes, arq: Path) -> dict:
    try:
        texto = dados.decode("utf-8-sig")
        lido = yaml.safe_load(texto) or {}
    except (UnicodeDecodeError, yaml.YAMLError) as e:
        raise ErroAjuste(500, f"{arq.name} inválido: {e}") from e
    if not isinstance(lido, dict):
        raise ErroAjuste(500, f"{arq.name} inválido: não é um mapa YAML (campo: valor)")
    return lido


def _limite_do_arquivo(custo: dict, campo: str, ausente):
    """O valor de um limite no arquivo, pela regra da ponte; inválido → ErroAjuste 422."""
    if campo not in custo:
        return ausente
    valor = custo[campo]
    motivo = configuracao.motivo_limite_invalido(valor)
    if motivo is not None:
        raise ErroAjuste(
            422,
            f"custo.{campo} inválido no bridge.yaml: {valor!r} ({motivo}). Corrija no bridge.yaml: um "
            "número em dólares maior que zero, como 12, ou null para desligar. Até lá, esta aba não salva.",
        )
    return valor


def valores(dados: dict) -> dict:
    """O aviso e a parada em vigor: ausente → None (desligado). Valor inválido escrito à mão →
    ErroAjuste 422 com o campo e o valor (nunca "desligado" por engano)."""
    custo = dados.get("custo") if isinstance(dados.get("custo"), dict) else {}
    saida = {}
    for nome, campo in CAMPOS.items():
        saida[nome] = _limite_do_arquivo(custo, campo, None)
        saida[f"{nome}_ausente"] = campo not in custo
    return saida


def _texto_curto(valor) -> str:
    if valor is None:
        return "não tem"
    if isinstance(valor, list):
        return f"{len(valor)} regra" + ("" if len(valor) == 1 else "s")
    return str(valor)


def consulta(dados: dict) -> list[dict]:
    """Os campos só para consulta, com o motivo de não mudarem ali (como no desenho aprovado)."""
    def campo(caminho: str):
        atual = dados
        for parte in caminho.split("."):
            if not isinstance(atual, dict) or parte not in atual:
                return None
            atual = atual[parte]
        return atual

    tempo = campo("execucao.timeout_testes_s")
    linhas = [
        ("Projeto", "projeto.nome", "Aparece nas instruções geradas do projeto."),
        ("Ponte no Claude Desktop", "mcp.servidor", "Mudar quebra o registro da ponte."),
        ("Prefixo dos comandos", "mcp.prefixo_tools", "Mudar quebra o registro e as instruções do Project."),
        ("Comando de testes", "execucao.comando_testes", "Também está nas instruções do Claude Code."),
        ("Tempo máximo dos testes", None, "Também está nas instruções do Claude Code."),
        ("Porta desta página", "execucao.porta_observa", "Mudaria o endereço que você está usando."),
        ("Porta do app do projeto", "execucao.porta_reservada", "É do projeto; o doctor só confere se está livre."),
        ("Pasta de dados fora do git", "dados.pasta_fora_do_git", "Mudar exige rever o .gitignore."),
        ("Regras do domínio", "regras_do_dominio", "Também estão nas instruções do projeto."),
        ("Versão do método", "versao_metodo", "Muda só ao atualizar o método."),
    ]
    saida = []
    for nome, caminho, motivo in linhas:
        if caminho is None:
            valor = f"{tempo} s" if tempo is not None else "não tem"
            caminho = "execucao.timeout_testes_s"
        else:
            valor = _texto_curto(campo(caminho))
        saida.append({"campo": nome, "chave": caminho, "valor": valor, "motivo": motivo})
    return saida


def ler(arq: Path) -> dict:
    """O que a aba mostra do bridge.yaml: o aviso, a parada, os campos de consulta e o sha256."""
    arq = Path(arq)
    try:
        dados = arq.read_bytes()
    except OSError as e:
        raise ErroAjuste(500, f"não consegui ler o {arq.name}: {e}") from e
    lido = _yaml(dados, arq)
    return {**valores(lido), "consulta": consulta(lido), "sha256": sha256(dados), "arquivo": str(arq)}


# ── O pedido ─────────────────────────────────────────────────────────────────


def _sem_constante(nome: str):
    raise ValueError(f"{nome} não é um valor aceito")


def valor_valido(nome: str, valor) -> float | int | None:
    """null, ou número maior que zero, até 9999,99, com no máximo duas casas. Texto, booleano,
    zero, negativo e infinito → ErroAjuste 400."""
    if valor is None:
        return None
    if isinstance(valor, bool) or not isinstance(valor, int | float) or not math.isfinite(valor):
        raise ErroAjuste(400, f"{nome}: {valor!r} não é um número. Use um número maior que zero, como 12 ou 12.5, ou null.")
    try:
        d = Decimal(repr(valor))
    except InvalidOperation as e:
        raise ErroAjuste(400, f"{nome}: {valor!r} não é um número") from e
    if not Decimal(0) < d <= VALOR_MAXIMO:
        raise ErroAjuste(400, f"{nome}: {valor!r} fora do intervalo (maior que zero e até 9999.99)")
    if d != d.quantize(Decimal("0.01")):
        raise ErroAjuste(400, f"{nome}: {valor!r} com mais de duas casas decimais")
    return int(valor) if float(valor).is_integer() else float(valor)


def pedido_valido(corpo: bytes) -> dict:
    """O corpo do POST: {"sha256": "...", "aviso": n|null, "parada": n|null}, exatamente (um "freio",
    ou um corpo sem a parada, é recusado)."""
    try:
        dados = json.loads(corpo.decode("utf-8"), parse_constant=_sem_constante)
    except (UnicodeDecodeError, ValueError) as e:
        raise ErroAjuste(400, f"corpo não é um JSON válido: {e}") from e
    if not isinstance(dados, dict):
        raise ErroAjuste(400, "corpo não é um objeto JSON")
    esperado = {"sha256", *CAMPOS}
    if set(dados) != esperado:
        raise ErroAjuste(400, f"campos esperados: sha256, aviso e parada (veio: {', '.join(sorted(map(str, dados))) or 'nada'})")
    if not isinstance(dados["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", dados["sha256"]):
        raise ErroAjuste(400, "sha256 inválido")
    return {"sha256": dados["sha256"], **{k: valor_valido(k, dados[k]) for k in CAMPOS}}


# ── A troca no texto ─────────────────────────────────────────────────────────


def _escrito(valor) -> str:
    if valor is None:
        return "null"
    return str(int(valor)) if float(valor).is_integer() else f"{valor:.2f}".rstrip("0")


def _fim(linha: str) -> str:
    return "\r\n" if linha.endswith("\r\n") else "\n" if linha.endswith("\n") else ""


def _secao_custo(linhas: list[str]) -> tuple[int, int, str]:
    """(índice da linha "custo:", fim da seção (exclusivo, sem as linhas em branco do fim), indentação)."""
    achadas = [i for i, x in enumerate(linhas) if x.lstrip("\ufeff").startswith("custo:")]
    if not achadas:
        raise ErroAjuste(422, "o bridge.yaml não tem a seção custo: ponha \"custo:\" no arquivo à mão para mudar os limites por aqui")
    if len(achadas) > 1:
        raise ErroAjuste(422, "a seção custo aparece mais de uma vez no bridge.yaml: troque à mão")
    i = achadas[0]
    if not _RX_CUSTO.match(linhas[i].lstrip("\ufeff").rstrip("\r\n")):
        raise ErroAjuste(422, "a seção custo está numa linha só (custo: {…}): troque à mão")
    fim, indent = i + 1, None
    for j in range(i + 1, len(linhas)):
        corpo = linhas[j].rstrip("\r\n")
        if corpo.strip() == "":
            continue
        if _RX_CHAVE_RAIZ.match(corpo):
            break
        fim = j + 1
        if indent is None and not corpo.lstrip().startswith("#"):
            indent = corpo[: len(corpo) - len(corpo.lstrip())]
    return i, fim, indent or "  "


def _linha_do_campo(campo: str, indent: str) -> re.Pattern:
    return re.compile(rf"^{re.escape(indent)}{campo}:(?P<esp>[ \t]*)(?P<valor>[^\s#]*)(?P<resto>[ \t]*(?:#.*)?)$")


def trocar(texto: str, novos: dict) -> str:
    """O texto com o aviso e a parada trocados (novos: {"aviso": v, "parada": w}); a linha que faltar
    entra no fim da seção custo. Formato inseguro → ErroAjuste."""
    linhas = texto.splitlines(keepends=True)
    inicio, fim, indent = _secao_custo(linhas)
    inserir: list[str] = []
    for nome, campo in CAMPOS.items():
        rx = _linha_do_campo(campo, indent)
        achadas = [j for j in range(inicio + 1, fim) if rx.match(linhas[j].rstrip("\r\n"))]
        soltas = [j for j in range(len(linhas)) if re.match(rf"^\s*{campo}\s*:", linhas[j]) and j not in achadas]
        if soltas:
            raise ErroAjuste(422, f"custo.{campo} em formato que não dá para trocar com segurança (linha {soltas[0] + 1}): troque à mão")
        if len(achadas) > 1:
            raise ErroAjuste(422, f"custo.{campo} aparece mais de uma vez: troque à mão")
        novo = _escrito(novos[nome])
        if not achadas:
            inserir.append(f"{indent}{campo}: {novo}")
            continue
        j = achadas[0]
        m = rx.match(linhas[j].rstrip("\r\n"))
        if not _RX_VALOR.match(m["valor"]):
            raise ErroAjuste(422, f"custo.{campo} tem o valor {m['valor'] or '(vazio)'!r}, que não dá para trocar com segurança: troque à mão")
        esp = m["esp"] or " "
        resto = m["resto"]
        if resto.strip():  # comentário na linha: mantém a coluna quando cabe
            folga = len(m["valor"]) - len(novo)
            brancos = len(resto) - len(resto.lstrip())
            resto = " " * max(1, brancos + folga) + resto.lstrip()
        linhas[j] = f"{indent}{campo}:{esp}{novo}{resto}{_fim(linhas[j])}"
    if inserir:
        anterior = linhas[fim - 1]
        quebra = _fim(anterior) or _fim(linhas[inicio])
        if not _fim(anterior):
            raise ErroAjuste(422, "o bridge.yaml termina sem quebra de linha logo na seção custo: troque à mão")
        linhas[fim:fim] = [x + quebra for x in inserir]
    return "".join(linhas)


def conferir(antigo: str, novo: str, novos: dict) -> None:
    """Relê o texto novo: fora do aviso e da parada, nada muda (YAML e linhas); os dois têm o valor pedido."""
    a, b = _yaml(antigo.encode("utf-8"), Path("bridge.yaml")), _yaml(novo.encode("utf-8"), Path("bridge.yaml"))
    custo_b = b.get("custo") if isinstance(b.get("custo"), dict) else {}
    for nome, campo in CAMPOS.items():
        if campo not in custo_b or custo_b[campo] != novos[nome]:
            raise ErroAjuste(500, f"conferência falhou: custo.{campo} não ficou com o valor pedido; nada gravado")

    def sem_os_campos(d: dict) -> dict:
        d = json.loads(json.dumps(d, default=str))
        if isinstance(d.get("custo"), dict):
            for campo in CAMPOS.values():
                d["custo"].pop(campo, None)
        return d

    if sem_os_campos(a) != sem_os_campos(b):
        raise ErroAjuste(500, "conferência falhou: o texto novo muda outro campo além do aviso e da parada; nada gravado")
    rx = re.compile(rf"^\s*(?:{'|'.join(CAMPOS.values())}):")
    fora_a = [x for x in antigo.splitlines(keepends=True) if not rx.match(x)]
    fora_b = [x for x in novo.splitlines(keepends=True) if not rx.match(x)]
    if fora_a != fora_b:
        raise ErroAjuste(500, "conferência falhou: outra linha mudou além das do aviso e da parada; nada gravado")


def _backup(arq: Path, dados: bytes) -> Path:
    pasta = arq.parent / PASTA_BACKUP
    origem = re.sub(r"[\\/:]+", "_", str(arq.resolve())).strip("_")
    carimbo = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        alvo = pasta / f"{origem}.{carimbo}"
        for n in range(2, 1000):  # o relógio pode repetir o carimbo: o nome que já existe ganha um número, e o backup anterior fica
            try:
                with open(alvo, "xb") as f:
                    f.write(dados)
                break
            except FileExistsError:
                alvo = pasta / f"{origem}.{carimbo}-{n}"
        else:
            raise OSError(f"nomes de backup esgotados para o carimbo {carimbo}")
        if alvo.read_bytes() != dados:
            raise OSError("o backup gravado não confere com o arquivo")
    except OSError as e:
        raise ErroAjuste(500, f"backup em {pasta} falhou ({e}): nada gravado") from e
    return alvo


def gravar(arq: Path, pedido: dict) -> dict:
    """Grava o aviso e a parada no bridge.yaml (pedido já validado por pedido_valido). Devolve
    {"de": {...}, "para": {...}, "sha256": novo, "backup": caminho}."""
    arq = Path(arq)
    with _trava:
        try:
            dados = arq.read_bytes()
        except OSError as e:
            raise ErroAjuste(500, f"não consegui ler o {arq.name}: {e}") from e
        if sha256(dados) != pedido["sha256"]:
            raise ErroAjuste(409, "o bridge.yaml mudou depois que esta página o leu. Recarregue para ver os valores atuais e mude de novo.")
        try:
            antigo = dados.decode("utf-8")
        except UnicodeDecodeError as e:
            raise ErroAjuste(422, f"o {arq.name} não está em UTF-8: troque à mão") from e
        de = valores(_yaml(dados, arq))
        novos = {k: pedido[k] for k in CAMPOS}
        novo = trocar(antigo, novos)
        conferir(antigo, novo, novos)
        saida = novo.encode("utf-8")
        backup = _backup(arq, dados)
        tmp = arq.with_name(f".{arq.name}.observa.tmp")
        try:
            tmp.write_bytes(saida)
            os.replace(tmp, arq)
        except OSError as e:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            raise ErroAjuste(500, f"não consegui gravar o {arq.name}: {e}") from e
        return {
            "de": {k: de[k] for k in CAMPOS},
            "para": novos,
            "sha256": sha256(saida),
            "backup": str(backup),
        }
