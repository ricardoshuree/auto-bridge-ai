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

Os ajudantes (bloco "Quem trabalha em cada Sprint"): autonomia, tester, revisor e fila, no primeiro nível,
true ou false (a regra do campo autonomia, configuracao.motivo_autonomia_invalida, a mesma que a ponte usa
para os quatro; ausente vale false). O corpo do POST é exatamente {sha256, tester, revisor, fila,
autonomia}, os quatro booleanos. Pelo mesmo caminho: sha256, troca só do valor (o comentário da linha e as
linhas de comentário de baixo ficam), conferência, backup e trava. Só muda a linha cujo valor mudou; campo
ausente pedido false fica ausente (já vale false); ausente pedido true entra logo depois do ajudante anterior
na ordem do modelo (autonomia, tester, revisor, fila), ou antes do seguinte, ou no fim da seção projeto.
Valor escrito à mão que não é true nem false → a leitura devolve o erro do bloco (os outros blocos seguem)
e a gravação recusa com 422, o campo e o motivo. O tester não liga sem comando de testes: a regra do
tester.py (config_do_projeto, com o campo ligado), a mesma da ponte e do doctor; pedir true nesse caso →
422 com o motivo (um true que já está no arquivo fica como está). Fila ligada sem tester ou sem revisor
é aceita (a página avisa). A autonomia vale na consulta seguinte (configuracao.autonomia lê do disco a
cada chamada); tester e revisor são lidos uma vez no começo da Sprint; a fila decide no fim da Sprint.

O acesso pela rede (execucao.rede_observa, true ou false; ausente, false): o corpo é exatamente {sha256,
rede}. A linha troca como a do aviso (dentro da seção execucao); ausente pedido true entra logo depois do
porta_observa, ou no fim da seção execucao. Vale ao reiniciar o observa (o start.ps1 lê o campo).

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
AJUDANTES = ("autonomia", "tester", "revisor", "fila")  # no primeiro nível, na ordem do modelo
SECAO_REDE, CAMPO_REDE = "execucao", "rede_observa"  # execucao.rede_observa: o acesso pela rede
TXT_SEM_COMANDO = "Não dá para ligar ainda: falta o comando de testes no bridge.yaml. Peça ao chat para preencher."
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


def _tester():
    """O módulo do tester (importado no uso): a regra de quando ele liga, a mesma da ponte e do doctor."""
    pasta = str(Path(__file__).resolve().parents[1] / "tester")
    if pasta not in sys.path:
        sys.path.insert(0, pasta)
    import tester

    return tester


def _booleano(dados: dict, caminho: tuple[str, ...]) -> tuple[bool, bool, str | None]:
    """(valor em vigor, ausente, motivo do valor inválido) de um campo true ou false; ausente vale false."""
    atual = dados
    for parte in caminho[:-1]:
        atual = atual.get(parte) if isinstance(atual, dict) else None
    if not isinstance(atual, dict) or caminho[-1] not in atual:
        return False, True, None
    valor = atual[caminho[-1]]
    motivo = configuracao.motivo_autonomia_invalida(valor)
    if motivo is not None:
        return False, False, f"{'.'.join(caminho)} inválido no bridge.yaml: {valor!r} ({motivo})"
    return valor, False, None


def _nao_liga_o_tester(dados: dict) -> str | None:
    """O motivo de o tester não ligar neste projeto (sem comando de testes, partes ou preparo inválidos), pela
    regra do tester.py com o campo ligado; None se ele liga."""
    try:
        t = _tester().config_do_projeto({**dados, "tester": True})
    except Exception as e:  # noqa: BLE001 (a tela diz o motivo em vez de cair)
        return f"Não dá para ligar ainda: a regra do tester não leu o bridge.yaml ({type(e).__name__}: {e})."
    if t.sem_testes:
        return TXT_SEM_COMANDO
    if t.invalido or not t.ligado:
        return f"Não dá para ligar ainda: {t.invalido or 'o tester não liga com este bridge.yaml'}"
    return None


def _comando_testes(dados: dict) -> str | None:
    """O que a tela mostra como comando do tester: o comando, ou quantas partes (execucao.partes_testes)."""
    try:
        t = _tester().config_do_projeto({**dados, "tester": True})
    except Exception:  # noqa: BLE001
        return None
    if not t.ligado or not t.partes:
        return None
    return t.partes[0] if len(t.partes) == 1 else f"{len(t.partes)} partes (execucao.partes_testes)"


def ajudantes(dados: dict) -> dict:
    """O bloco "Quem trabalha em cada Sprint": o valor de cada ajudante no arquivo (ausente, false), os
    ausentes, o erro do bloco (valor inválido escrito à mão: o bloco não salva até corrigir), o motivo de o
    tester não ligar e o comando dele."""
    valores_, ausentes, erros = {}, [], []
    for campo in AJUDANTES:
        v, ausente, motivo = _booleano(dados, (campo,))
        valores_[campo] = v
        if ausente:
            ausentes.append(campo)
        if motivo:
            erros.append(motivo)
    erro = None
    if erros:
        erro = "; ".join(erros) + ". Corrija no bridge.yaml: true ou false. Até lá, este bloco não salva."
    return {"valores": valores_, "ausentes": ausentes, "erro": erro, "tester_nao_liga": _nao_liga_o_tester(dados),
            "comando_testes": _comando_testes(dados)}  # fmt: skip


def rede(dados: dict) -> dict:
    """O acesso pela rede guardado no arquivo: execucao.rede_observa (ausente, false) e o erro do bloco."""
    v, ausente, motivo = _booleano(dados, (SECAO_REDE, CAMPO_REDE))
    erro = f"{motivo}. Corrija no bridge.yaml: true ou false. Até lá, este bloco não salva." if motivo else None
    return {"guardada": v, "ausente": ausente, "erro": erro}


def _aspas_simples(texto: str) -> str:
    """Entre aspas simples do PowerShell: a aspa simples de dentro vai dobrada."""
    return "'" + texto.replace("'", "''") + "'"


def comando_na_pasta(arq: Path, linha: str) -> str:
    """O bloco para colar no PowerShell: entrar na pasta do auto-bridge (a do bridge.yaml), a linha e #pronto."""
    return f"cd {_aspas_simples(str(Path(arq).resolve().parent))}\npowershell -NoProfile -ExecutionPolicy Bypass -File {linha}\n#pronto"


def atualizacao(arq: Path, dados: dict) -> dict:
    """O bloco "Atualizar o auto-bridge deste projeto": só numa cópia instalada num projeto, pela regra do
    update.ps1 (projeto.pasta ".." no bridge.yaml; "." é o modelo ou a oficina, que o update.ps1 recusa). A versão
    de hoje (versao_metodo) e o comando, já com a pasta deste auto-bridge."""
    projeto = dados.get("projeto") if isinstance(dados.get("projeto"), dict) else {}
    versao = dados.get("versao_metodo")
    return {"mostrar": projeto.get("pasta") == "..", "versao": None if versao is None else str(versao),
            "comando": comando_na_pasta(arq, r".\update.ps1")}  # fmt: skip


def ler(arq: Path) -> dict:
    """O que a aba mostra do bridge.yaml: o aviso, a parada, os ajudantes, a rede guardada, a atualização, os
    campos de consulta e o sha256."""
    arq = Path(arq)
    try:
        dados = arq.read_bytes()
    except OSError as e:
        raise ErroAjuste(500, f"não consegui ler o {arq.name}: {e}") from e
    lido = _yaml(dados, arq)
    r = {**rede(lido), "reinicio": comando_na_pasta(arq, r".\start.ps1 restart")}
    return {**valores(lido), "ajudantes": ajudantes(lido), "rede": r, "atualizar": atualizacao(arq, lido),
            "consulta": consulta(lido), "sha256": sha256(dados), "arquivo": str(arq)}  # fmt: skip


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
    """O corpo do POST, exatamente um destes: {"sha256", "aviso": n|null, "parada": n|null} (um "freio",
    ou um corpo sem a parada, é recusado); {"sha256", "tester", "revisor", "fila", "autonomia"}, os quatro
    true ou false; {"sha256", "rede": true|false}."""
    try:
        dados = json.loads(corpo.decode("utf-8"), parse_constant=_sem_constante)
    except (UnicodeDecodeError, ValueError) as e:
        raise ErroAjuste(400, f"corpo não é um JSON válido: {e}") from e
    if not isinstance(dados, dict):
        raise ErroAjuste(400, "corpo não é um objeto JSON")
    chaves = set(dados)
    if chaves not in ({"sha256", *CAMPOS}, {"sha256", *AJUDANTES}, {"sha256", "rede"}):
        raise ErroAjuste(400, "campos esperados: sha256, aviso e parada; ou sha256, tester, revisor, fila e autonomia; "
                              f"ou sha256 e rede (veio: {', '.join(sorted(map(str, dados))) or 'nada'})")  # fmt: skip
    if not isinstance(dados["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", dados["sha256"]):
        raise ErroAjuste(400, "sha256 inválido")
    if chaves == {"sha256", *CAMPOS}:
        return {"sha256": dados["sha256"], **{k: valor_valido(k, dados[k]) for k in CAMPOS}}
    for k in chaves - {"sha256"}:
        if not isinstance(dados[k], bool):
            raise ErroAjuste(400, f"{k}: {dados[k]!r} não é true nem false")
    return dict(dados)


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


_RX_BOOL = re.compile(r"^(?:true|false|True|False|TRUE|FALSE)$")


def _escrito_bool(valor: bool) -> str:
    return "true" if valor else "false"


def _quebra(linhas: list[str]) -> str:
    """O fim de linha do arquivo (o da primeira linha que tem um)."""
    return next((_fim(x) for x in linhas if _fim(x)), "\n")


def _trocar_valor(linhas: list[str], j: int, rx: re.Pattern, campo: str, novo: bool, bom: str = "") -> None:
    """Troca só o valor true/false da linha j (o comentário da linha fica, na mesma coluna quando cabe)."""
    m = rx.match(linhas[j].rstrip("\r\n")[len(bom):])
    if not _RX_BOOL.match(m["valor"]):
        raise ErroAjuste(422, f"{campo} tem o valor {m['valor'] or '(vazio)'!r}, que não dá para trocar com segurança: troque à mão")
    texto = _escrito_bool(novo)
    resto = m["resto"]
    if resto.strip():
        folga = len(m["valor"]) - len(texto)
        brancos = len(resto) - len(resto.lstrip())
        resto = " " * max(1, brancos + folga) + resto.lstrip()
    linhas[j] = f"{bom}{m['pre']}{campo}:{m['esp'] or ' '}{texto}{resto}{_fim(linhas[j])}"


def _linha_raiz(campo: str) -> re.Pattern:
    return re.compile(rf"^(?P<pre>){campo}:(?P<esp>[ \t]*)(?P<valor>[^\s#]*)(?P<resto>[ \t]*(?:#.*)?)$")


def _achar_raiz(linhas: list[str], campo: str) -> int | None:
    """A linha do campo no primeiro nível (None se ausente). Formato que não dá para trocar → ErroAjuste."""
    rx = _linha_raiz(campo)
    soltas = [j for j, x in enumerate(linhas) if re.match(rf"^\ufeff?{campo}\s*:", x)]
    achadas = [j for j in soltas if rx.match(linhas[j].lstrip("\ufeff").rstrip("\r\n"))]
    if len(soltas) > 1:
        raise ErroAjuste(422, f"{campo} aparece mais de uma vez no primeiro nível do bridge.yaml: troque à mão")
    if soltas and not achadas:
        raise ErroAjuste(422, f"{campo} em formato que não dá para trocar com segurança (linha {soltas[0] + 1}): troque à mão")
    return achadas[0] if achadas else None


def _fim_do_bloco(linhas: list[str], j: int) -> int:
    """Depois da linha j e das linhas de comentário recuadas logo abaixo dela (a continuação do comentário)."""
    k = j + 1
    while k < len(linhas) and linhas[k][:1] in (" ", "\t") and linhas[k].lstrip().startswith("#"):
        k += 1
    return k


def _secao(linhas: list[str], nome: str) -> tuple[int, int, str] | None:
    """(linha "nome:", fim da seção sem as linhas em branco do fim, indentação) de uma seção do primeiro nível;
    None se ausente. Repetida ou numa linha só → ErroAjuste."""
    achadas = [i for i, x in enumerate(linhas) if re.match(rf"^\ufeff?{nome}\s*:", x)]
    if not achadas:
        return None
    if len(achadas) > 1:
        raise ErroAjuste(422, f"a seção {nome} aparece mais de uma vez no bridge.yaml: troque à mão")
    i = achadas[0]
    if not re.match(rf"^{nome}:[ \t]*(#.*)?$", linhas[i].lstrip("\ufeff").rstrip("\r\n")):
        raise ErroAjuste(422, f"a seção {nome} está numa linha só ({nome}: {{…}}): troque à mão")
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


def _inserir(linhas: list[str], pos: int, linha: str) -> None:
    """Insere a linha (sem fim) na posição, com o fim de linha do arquivo. A linha de antes sem quebra → ErroAjuste."""
    if pos > 0 and not _fim(linhas[pos - 1]):
        raise ErroAjuste(422, "o bridge.yaml termina sem quebra de linha logo onde a linha nova entraria: troque à mão")
    linhas[pos:pos] = [linha + _quebra(linhas)]


def trocar_ajudantes(texto: str, novos: dict) -> str:
    """O texto com os ajudantes pedidos (novos: campo → true/false). Muda só a linha cujo valor mudou; ausente
    pedido false fica ausente; ausente pedido true entra depois do ajudante anterior (na ordem de AJUDANTES), ou
    antes do seguinte, ou no fim da seção projeto, ou no fim do arquivo. Formato inseguro → ErroAjuste."""
    linhas = texto.splitlines(keepends=True)
    for campo in AJUDANTES:
        if campo not in novos:
            continue
        j = _achar_raiz(linhas, campo)
        if j is not None:
            bom = "\ufeff" if j == 0 and linhas[0].startswith("\ufeff") else ""
            m = _linha_raiz(campo).match(linhas[j].rstrip("\r\n")[len(bom):])
            if _RX_BOOL.match(m["valor"]) and (m["valor"].lower() == "true") == novos[campo]:
                continue  # o valor já é o pedido: a linha fica como está
            _trocar_valor(linhas, j, _linha_raiz(campo), campo, novos[campo], bom)
            continue
        if not novos[campo]:
            continue  # ausente já vale false
        k = AJUDANTES.index(campo)
        pos = None
        for anterior in reversed(AJUDANTES[:k]):
            a = _achar_raiz(linhas, anterior)
            if a is not None:
                pos = _fim_do_bloco(linhas, a)
                break
        if pos is None:
            for seguinte in AJUDANTES[k + 1 :]:
                s = _achar_raiz(linhas, seguinte)
                if s is not None:
                    pos = s
                    break
        if pos is None:
            sec = _secao(linhas, "projeto")
            pos = sec[1] if sec else len(linhas)
        _inserir(linhas, pos, f"{campo}: true")
    return "".join(linhas)


def trocar_rede(texto: str, novo: bool) -> str:
    """O texto com execucao.rede_observa pedido. Muda só o valor; ausente pedido false fica ausente; ausente
    pedido true entra logo depois do porta_observa, ou no fim da seção execucao. Sem seção execucao → ErroAjuste."""
    linhas = texto.splitlines(keepends=True)
    sec = _secao(linhas, SECAO_REDE)
    if sec is None:
        raise ErroAjuste(422, f"o bridge.yaml não tem a seção {SECAO_REDE}: ponha \"{SECAO_REDE}:\" no arquivo à mão para mudar o acesso pela rede por aqui")
    inicio, fim, indent = sec
    rx = re.compile(rf"^(?P<pre>{re.escape(indent)}){CAMPO_REDE}:(?P<esp>[ \t]*)(?P<valor>[^\s#]*)(?P<resto>[ \t]*(?:#.*)?)$")
    achadas = [j for j in range(inicio + 1, fim) if rx.match(linhas[j].rstrip("\r\n"))]
    soltas = [j for j in range(len(linhas)) if re.match(rf"^\s*{CAMPO_REDE}\s*:", linhas[j]) and j not in achadas]
    if soltas:
        raise ErroAjuste(422, f"{SECAO_REDE}.{CAMPO_REDE} em formato que não dá para trocar com segurança (linha {soltas[0] + 1}): troque à mão")
    if len(achadas) > 1:
        raise ErroAjuste(422, f"{SECAO_REDE}.{CAMPO_REDE} aparece mais de uma vez: troque à mão")
    if achadas:
        j = achadas[0]
        m = rx.match(linhas[j].rstrip("\r\n"))
        if not (_RX_BOOL.match(m["valor"]) and (m["valor"].lower() == "true") == novo):
            _trocar_valor(linhas, j, rx, CAMPO_REDE, novo)
        return "".join(linhas)
    if not novo:
        return texto
    porta = [j for j in range(inicio + 1, fim) if re.match(rf"^{re.escape(indent)}porta_observa\s*:", linhas[j])]
    pos = _fim_do_bloco(linhas, porta[0]) if porta else fim
    _inserir(linhas, pos, f"{indent}{CAMPO_REDE}: true")
    return "".join(linhas)


def _conferir_campos(antigo: str, novo: str, pedidos: dict[tuple[str, ...], bool], rx_linhas: re.Pattern) -> None:
    """Relê o texto novo: cada campo pedido tem o valor (ausente vale false); fora deles, o YAML e as linhas
    (as que não casam com rx_linhas) ficam iguais."""
    a, b = _yaml(antigo.encode("utf-8"), Path("bridge.yaml")), _yaml(novo.encode("utf-8"), Path("bridge.yaml"))
    for caminho, valor in pedidos.items():
        v, _ausente, motivo = _booleano(b, caminho)
        if motivo or v is not valor:
            raise ErroAjuste(500, f"conferência falhou: {'.'.join(caminho)} não ficou com o valor pedido; nada gravado")

    def sem_os_campos(d: dict) -> dict:
        d = json.loads(json.dumps(d, default=str))
        for caminho in pedidos:
            atual = d
            for parte in caminho[:-1]:
                atual = atual.get(parte) if isinstance(atual, dict) else None
            if isinstance(atual, dict):
                atual.pop(caminho[-1], None)
        return d

    if sem_os_campos(a) != sem_os_campos(b):
        raise ErroAjuste(500, "conferência falhou: o texto novo muda outro campo além dos pedidos; nada gravado")
    fora_a = [x for x in antigo.splitlines(keepends=True) if not rx_linhas.match(x.lstrip("\ufeff"))]
    fora_b = [x for x in novo.splitlines(keepends=True) if not rx_linhas.match(x.lstrip("\ufeff"))]
    if fora_a != fora_b:
        raise ErroAjuste(500, "conferência falhou: outra linha mudou além das pedidas; nada gravado")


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
    """Grava no bridge.yaml o aviso e a parada, os ajudantes ou a rede (pedido já validado por pedido_valido).
    Devolve {"de": {...}, "para": {...}, "sha256": novo, "backup": caminho (None se nada mudou), "campos":
    nome no pedido → campo no arquivo}."""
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
        lido = _yaml(dados, arq)
        if "tester" in pedido or "rede" in pedido:
            return _gravar_booleanos(arq, dados, antigo, lido, pedido)
        de = valores(lido)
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
            "campos": {k: f"custo.{c}" for k, c in CAMPOS.items()},
        }


def _gravar_arquivo(arq: Path, dados: bytes, saida: bytes) -> Path:
    """Backup do arquivo atual e o arquivo novo inteiro de uma vez (temporário na mesma pasta e troca)."""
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
    return backup


def _gravar_booleanos(arq: Path, dados: bytes, antigo: str, lido: dict, pedido: dict) -> dict:
    """Os ajudantes ou a rede (já dentro da trava, com o sha256 conferido). Só os campos que mudam são
    gravados; nada muda → nada gravado, sem backup."""
    if "rede" in pedido:
        r = rede(lido)
        if r["erro"]:
            raise ErroAjuste(422, r["erro"])
        de, para = {"rede": r["guardada"]}, {"rede": pedido["rede"]}
        campos = {"rede": f"{SECAO_REDE}.{CAMPO_REDE}"}
        novo = trocar_rede(antigo, pedido["rede"])
        _conferir_campos(antigo, novo, {(SECAO_REDE, CAMPO_REDE): pedido["rede"]}, re.compile(rf"^\s*{CAMPO_REDE}\s*:"))
    else:
        a = ajudantes(lido)
        if a["erro"]:
            raise ErroAjuste(422, a["erro"])
        de, para = dict(a["valores"]), {k: pedido[k] for k in AJUDANTES}
        if para["tester"] and not de["tester"] and a["tester_nao_liga"]:
            raise ErroAjuste(422, a["tester_nao_liga"])
        campos = {k: k for k in AJUDANTES}
        mudam = {k: v for k, v in para.items() if v != de[k]}
        novo = trocar_ajudantes(antigo, mudam)
        _conferir_campos(antigo, novo, {(k,): v for k, v in para.items()}, re.compile(rf"^(?:{'|'.join(AJUDANTES)})\s*:"))
    saida = novo.encode("utf-8")
    backup = None if saida == dados else str(_gravar_arquivo(arq, dados, saida))
    return {"de": de, "para": para, "sha256": sha256(saida), "backup": backup, "campos": campos}
