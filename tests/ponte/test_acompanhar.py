"""tools-bridge/ponte/acompanhar.ps1: a ponte ao vivo, com eventos falsos numa pasta temporária.
Formatação das linhas (data e hora na frente, rótulo, comando cortado), batimento, PAROU e fim.
Adaptado dos testes da ponte do primeiro projeto do método."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import PASTA_PONTE

SCRIPT = PASTA_PONTE / "acompanhar.ps1"
PS = shutil.which("powershell") or shutil.which("pwsh")
pytestmark = pytest.mark.skipif(PS is None, reason="PowerShell não encontrado")

ANDAMENTO = """\
# Andamento

## Itens do lote atual (14.1)

- [x] Documentação do chat
- [ ] Item 2 · Proteções
- [ ] Item 3 · README
"""

PID_MORTO = 4_000_000  # pid que não existe no Windows


def _execucao(tmp_path: Path, eventos: list[dict], estado: dict, ident="20261206-122000-aaaaaa"):
    base = tmp_path / "execucoes"
    pasta = base / ident
    pasta.mkdir(parents=True)
    with (pasta / "eventos.jsonl").open("w", encoding="utf-8") as f:
        for ev in eventos:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    (pasta / "estado.json").write_text(json.dumps(estado, ensure_ascii=False), encoding="utf-8")
    and_md = tmp_path / "andamento.md"
    and_md.write_text(ANDAMENTO, encoding="utf-8")
    return base, and_md


def _rodar(base: Path, and_md: Path, *extra: str) -> subprocess.CompletedProcess:
    cmd = [PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
           "-Execucoes", str(base), "-Andamento", str(and_md), "-SemCor", *extra]  # fmt: skip
    return subprocess.run(
        cmd, check=False, capture_output=True, timeout=90, encoding="utf-8", errors="replace"
    )


EVENTOS = [
    {"hora": "2026-12-06T12:20:05-03:00", "tipo": "texto", "texto": "Vou começar pelo item 1."},
    {"hora": "2026-12-06T12:20:07-03:00", "tipo": "leitura", "texto": "src/app/carga/etapas.py"},
    {"hora": "2026-12-06T12:20:31-03:00", "tipo": "edicao", "texto": "carga.py (+42 -10)"},
    {"hora": "2026-12-06T12:21:02-03:00", "tipo": "comando", "texto": "uv run pytest -q tests/carga\nsegunda linha " + "x" * 150},
    {"hora": "2026-12-06T12:23:40-03:00", "tipo": "retorno", "texto": "112 passed", "erro": False},
    {"hora": "2026-12-06T12:23:45-03:00", "tipo": "commit", "texto": "a1b2c3d Lote 14.1 · item 1/4: x"},
]  # fmt: skip


def _hora(iso: str) -> str:
    from datetime import datetime

    return datetime.fromisoformat(iso).astimezone().strftime("%d/%m %H:%M:%S")


def test_formata_as_linhas_com_data_e_hora(tmp_path):
    base, and_md = _execucao(tmp_path, EVENTOS, {"estado": "rodando", "pid": os.getpid()})
    r = _rodar(base, and_md, "-UmaVez")
    assert r.returncode == 0, r.stderr
    linhas = r.stdout.splitlines()
    assert "20261206-122000-aaaaaa" in linhas[0]
    h = [_hora(e["hora"]) for e in EVENTOS]
    assert linhas[1] == f"{h[0]}  Claude     Vou começar pelo item 1."
    assert linhas[2] == f"{h[1]}  Leitura    src/app/carga/etapas.py"
    assert linhas[3] == f"{h[2]}  Edição     carga.py (+42 -10)"
    assert linhas[4] == f"{h[3]}  Comando    uv run pytest -q tests/carga …"  # só a primeira
    assert linhas[5] == f"{h[4]}  Resultado  112 passed"
    assert linhas[6] == f"{h[5]}  Commit     a1b2c3d Lote 14.1 · item 1/4: x"
    assert len(linhas) == 7  # processo vivo: nem PAROU nem fim


def test_comando_longo_cortado_em_cerca_de_100(tmp_path):
    ev = {"hora": "2026-12-06T12:21:02-03:00", "tipo": "comando", "texto": "echo " + "a" * 300}
    base, and_md = _execucao(tmp_path, [ev], {"estado": "rodando", "pid": os.getpid()})
    linha = _rodar(base, and_md, "-UmaVez").stdout.splitlines()[1]
    texto = linha.split("Comando    ", 1)[1]
    assert len(texto) == 100 and texto.endswith("…")


def test_parou_com_ultimo_evento_e_primeiro_item_sem_x(tmp_path):
    base, and_md = _execucao(
        tmp_path,
        EVENTOS,
        {"estado": "rodando", "pid": PID_MORTO, "inicio": "2026-12-06T12:20:00-03:00"},
    )
    r = _rodar(base, and_md, "-UmaVez")
    assert r.returncode == 2
    ultima = r.stdout.splitlines()[-1]
    assert "  PAROU      o processo não existe mais · último evento " in ultima
    assert _hora(EVENTOS[-1]["hora"])[6:] in ultima
    assert ultima.endswith("Item 2 · Proteções sem [x]")


def test_parou_gravado_pela_acao_andamento(tmp_path):
    estado = {"estado": "erro", "pid": PID_MORTO,
              "parou": {"ultimo_evento": "12:24:31", "primeiro_pendente": "Item 2 · Proteções"}}  # fmt: skip
    base, and_md = _execucao(tmp_path, EVENTOS[:1], estado)
    r = _rodar(base, and_md, "-UmaVez")
    assert r.returncode == 2
    assert r.stdout.splitlines()[-1].endswith("último evento 12:24:31 · Item 2 · Proteções sem [x]")


def test_terminou_com_custo_e_duracao(tmp_path):
    estado = {"estado": "terminado", "pid": PID_MORTO, "custo_usd": 1.234,
              "inicio": "2026-12-06T12:00:00-03:00", "fim": "2026-12-06T13:05:00-03:00"}  # fmt: skip
    base, and_md = _execucao(tmp_path, EVENTOS, estado)
    r = _rodar(base, and_md, "-UmaVez")
    assert r.returncode == 0
    assert "terminou (custo US$ 1,23, 1 h 05 min) · estado terminado" in r.stdout.splitlines()[-1]


def test_batimento_sem_novidade(tmp_path):
    base, and_md = _execucao(tmp_path, EVENTOS[3:4], {"estado": "rodando", "pid": os.getpid()})
    r = _rodar(base, and_md, "-BatimentoSeg", "1", "-IntervaloSeg", "0.3", "-MaxSeg", "2.5")
    assert r.returncode == 0, r.stderr
    bat = [x for x in r.stdout.splitlines() if "ainda rodando" in x]
    assert bat and "sem novidade há 0 min · último: uv run pytest -q tests/carga" in bat[0]


def test_escolhe_a_mais_recente_ou_o_id(tmp_path):
    base, and_md = _execucao(tmp_path, EVENTOS[:1], {"estado": "rodando", "pid": os.getpid()})
    (base / "20261206-130000-bbbbbb").mkdir()
    r = _rodar(base, and_md, "-UmaVez")
    assert "20261206-130000-bbbbbb" in r.stdout.splitlines()[0]
    r = _rodar(base, and_md, "-UmaVez", "-Id", "20261206-122000-aaaaaa")
    assert "Claude     Vou começar" in r.stdout
    r = _rodar(base, and_md, "-UmaVez", "-Id", "nao-existe")
    assert r.returncode == 1 and "não encontrada" in r.stdout


def test_sem_parametros_procura_no_bridge_notes_da_raiz(tmp_path):
    """Sem -Execucoes: <raiz do auto-bridge>\\bridge-notes\\execucoes (duas pastas acima do .ps1)."""
    copia = tmp_path / "ab" / "tools-bridge" / "ponte" / "acompanhar.ps1"
    copia.parent.mkdir(parents=True)
    shutil.copyfile(SCRIPT, copia)
    cmd = [PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(copia), "-SemCor", "-UmaVez"]
    r = subprocess.run(cmd, check=False, capture_output=True, timeout=90, encoding="utf-8")
    assert r.returncode == 1
    assert str(tmp_path / "ab" / "bridge-notes" / "execucoes") in r.stdout


# ── Data e hora em toda linha, hora real do fim, sem "Final" repetido ─────────

DATA_HORA = re.compile(r"^\d{2}/\d{2} \d{2}:\d{2}:\d{2}  ")


def test_toda_linha_comeca_com_data_e_hora(tmp_path):
    estado = {"estado": "terminado", "pid": PID_MORTO, "custo_usd": 0.5,
              "inicio": "2026-12-06T12:20:00-03:00", "fim": "2026-12-06T12:24:00-03:00"}  # fmt: skip
    base, and_md = _execucao(
        tmp_path, [*EVENTOS, {"hora": "", "tipo": "aviso", "texto": "sem hora"}], estado
    )
    r = _rodar(base, and_md, "-UmaVez")
    assert r.returncode == 0, r.stderr
    linhas = r.stdout.splitlines()
    assert len(linhas) == len(EVENTOS) + 3  # cabeçalho, eventos, aviso, terminou
    for linha in linhas:
        assert DATA_HORA.match(linha), linha
    assert linhas[0][16:].startswith("Ponte      ao vivo · execução 20261206-122000-aaaaaa")


def test_execucao_ja_terminada_aberta_depois_mostra_a_hora_real_do_fim(tmp_path):
    fim = "2026-12-06T13:13:27-03:00"
    estado = {"estado": "terminado", "pid": PID_MORTO, "custo_usd": 2.5,
              "inicio": "2026-12-06T12:48:00-03:00", "fim": fim}  # fmt: skip
    base, and_md = _execucao(tmp_path, EVENTOS, estado)
    ultima = _rodar(base, and_md, "-UmaVez").stdout.splitlines()[-1]
    assert ultima.startswith(f"{_hora(fim)}  ...        terminou (custo US$ 2,50, 25 min)")


def test_parou_gravado_usa_a_hora_gravada(tmp_path):
    estado = {"estado": "erro", "pid": PID_MORTO,
              "parou": {"hora": "2026-12-06T12:30:00-03:00", "ultimo_evento": "12:24:31",
                        "primeiro_pendente": "Item 2 · Proteções"}}  # fmt: skip
    base, and_md = _execucao(tmp_path, EVENTOS[:1], estado)
    ultima = _rodar(base, and_md, "-UmaVez").stdout.splitlines()[-1]
    assert ultima.startswith(f"{_hora('2026-12-06T12:30:00-03:00')}  PAROU ")


def test_texto_final_igual_ao_ultimo_texto_aparece_uma_vez(tmp_path):
    final = "Lote 15 terminado.\nVolte ao Claude do chat e cole este bilhete."
    eventos = [
        *EVENTOS,
        {"hora": "2026-12-06T12:30:00-03:00", "tipo": "texto", "texto": final},
        {"hora": "2026-12-06T12:30:01-03:00", "tipo": "resultado", "texto": final},
        {"hora": "2026-12-06T12:30:02-03:00", "tipo": "fim", "texto": "terminado"},
    ]
    estado = {"estado": "terminado", "pid": PID_MORTO, "fim": "2026-12-06T12:30:02-03:00"}
    base, and_md = _execucao(tmp_path, eventos, estado)
    saida = _rodar(base, and_md, "-UmaVez").stdout
    assert saida.count("Lote 15 terminado.") == 1
    assert "Final" not in saida
    assert "Claude     Lote 15 terminado. …" in saida


def test_texto_final_diferente_continua_aparecendo(tmp_path):
    eventos = [
        {"hora": "2026-12-06T12:30:00-03:00", "tipo": "texto", "texto": "Rodando os testes."},
        {"hora": "2026-12-06T12:30:01-03:00", "tipo": "resultado", "texto": "Tudo pronto."},
    ]
    estado = {"estado": "terminado", "pid": PID_MORTO, "fim": "2026-12-06T12:30:01-03:00"}
    base, and_md = _execucao(tmp_path, eventos, estado)
    saida = _rodar(base, and_md, "-UmaVez").stdout
    assert "Final      Tudo pronto." in saida


# ── Etapa e lote em laranja, Bash antigo como Comando ────────────────────────

INICIO = {"hora": "2026-12-06T14:20:04-03:00", "tipo": "inicio", "texto": "sessão abc-123", "modelo": "claude-opus-5-5"}


def _com_pedido(base: Path, pedido: dict, ident="20261206-122000-aaaaaa") -> None:
    (base / ident / "pedido.json").write_text(json.dumps(pedido, ensure_ascii=False), "utf-8")


def test_inicio_com_etapa_e_lote_do_pedido(tmp_path):
    base, and_md = _execucao(tmp_path, [INICIO], {"estado": "rodando", "pid": os.getpid()})
    _com_pedido(base, {"mensagem": "x", "etapa": "Fase 2", "lote": "1"})
    linhas = _rodar(base, and_md, "-UmaVez").stdout.splitlines()
    assert linhas[1] == f"{_hora(INICIO['hora'])}  Início     Fase 2 · Sprint 1 · sessão abc-123 · modelo claude-opus-5-5"


def test_inicio_sem_etapa_e_lote_mostra_interrogacao(tmp_path):
    base, and_md = _execucao(tmp_path, [INICIO], {"estado": "rodando", "pid": os.getpid()})
    linhas = _rodar(base, and_md, "-UmaVez").stdout.splitlines()  # execução sem pedido
    assert linhas[1].endswith("Início     ? · Sprint ? · sessão abc-123 · modelo claude-opus-5-5")


def _rodar_com_cor(base: Path, and_md: Path, cor24: str) -> str:
    cmd = [PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
           "-Execucoes", str(base), "-Andamento", str(and_md), "-UmaVez", "-Cor24", cor24]  # fmt: skip
    r = subprocess.run(cmd, check=False, capture_output=True, timeout=90, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_inicio_em_laranja_24_bits_ou_sem_escape(tmp_path):
    base, and_md = _execucao(tmp_path, [INICIO], {"estado": "rodando", "pid": os.getpid()})
    _com_pedido(base, {"etapa": "Onda 1", "lote": "16"})
    com = _rodar_com_cor(base, and_md, "sim")
    assert "\x1b[38;2;217;119;87m" in com and "Release 1 · Sprint 16 · sessão abc-123 · modelo claude-opus-5-5\x1b[0m" in com
    sem = _rodar_com_cor(base, and_md, "nao")  # DarkYellow: sem sequência de escape
    assert "\x1b[" not in sem and "Início     Release 1 · Sprint 16" in sem


def test_bash_antigo_como_ferramenta_aparece_como_comando(tmp_path):
    eventos = [
        {"hora": "2026-12-06T11:56:51-03:00", "tipo": "ferramenta",
         "texto": "Bash: python - <<'EOF' p='bridge-notes/andamento.md' s=open(p).read()"},
        {"hora": "2026-12-06T11:56:52-03:00", "tipo": "ferramenta", "texto": "Bash: git status --short"},
        {"hora": "2026-12-06T11:56:53-03:00", "tipo": "ferramenta", "texto": "TodoWrite: lista"},
    ]  # fmt: skip
    base, and_md = _execucao(tmp_path, eventos, {"estado": "rodando", "pid": os.getpid()})
    linhas = _rodar(base, and_md, "-UmaVez").stdout.splitlines()
    assert linhas[1].endswith("Comando    python - <<'EOF' …")
    assert linhas[2].endswith("Comando    git status --short")
    assert linhas[3].endswith("Ferramenta TodoWrite: lista")


PWSH = shutil.which("pwsh")


@pytest.mark.skipif(PWSH is None, reason="PowerShell 7 (pwsh) não encontrado")
def test_pwsh_7_mostra_dia_e_mes_na_ordem_certa(tmp_path):
    # no pwsh 7 o ConvertFrom-Json devolve DateTime: a data não pode sair MM/dd
    estado = {"estado": "terminado", "pid": PID_MORTO, "custo_usd": 1,
              "inicio": "2026-12-06T12:00:00-03:00", "fim": "2026-12-06T13:05:00-03:00"}  # fmt: skip
    base, and_md = _execucao(tmp_path, EVENTOS[:1], estado)
    cmd = [PWSH, "-NoProfile", "-File", str(SCRIPT), "-Execucoes", str(base),
           "-Andamento", str(and_md), "-SemCor", "-UmaVez"]  # fmt: skip
    r = subprocess.run(cmd, check=False, capture_output=True, timeout=90, encoding="utf-8")
    linhas = r.stdout.splitlines()
    assert linhas[1].startswith(_hora(EVENTOS[0]["hora"]) + "  Claude")
    assert linhas[-1].startswith(
        _hora(estado["fim"]) + "  ...        terminou (custo US$ 1,00, 1 h 05 min)"
    )


def test_campos_do_subagente_nao_mudam_a_saida(tmp_path):
    """Agente e cmd são lidos sem mudar nada; a chamada do subagente sai como a linha
    Ferramenta de antes e o fim dele não aparece."""
    antigos = [
        {"hora": "2026-12-06T12:20:05-03:00", "tipo": "ferramenta", "texto": "Agent: Leitor dos guias"},
        {"hora": "2026-12-06T12:20:06-03:00", "tipo": "comando", "texto": "uv run pytest tests/b -q"},
        {"hora": "2026-12-06T12:20:07-03:00", "tipo": "retorno", "texto": "3 passed", "erro": False},
    ]  # fmt: skip
    novos = [
        {**antigos[0], "tipo": "subagente", "id": "ag1", "nome": "Leitor dos guias"},
        {**antigos[1], "agente": "ag1", "cmd": "s1"},
        {**antigos[2], "agente": "ag1", "cmd": "s1"},
        {"hora": "2026-12-06T12:20:08-03:00", "tipo": "subagente_fim", "texto": "ok", "id": "ag1", "erro": False},
    ]  # fmt: skip
    estado = {"estado": "rodando", "pid": os.getpid()}
    base_a, md_a = _execucao(tmp_path / "a", antigos, estado)
    base_n, md_n = _execucao(tmp_path / "n", novos, estado)
    saida_a = _rodar(base_a, md_a, "-UmaVez").stdout.splitlines()[1:]
    saida_n = _rodar(base_n, md_n, "-UmaVez").stdout.splitlines()[1:]
    assert saida_n == saida_a and len(saida_a) == 3
    assert saida_a[0].endswith("Ferramenta Agent: Leitor dos guias")


# ── Retorno de teste com falha nunca em verde ───────────────────────────────


@pytest.mark.parametrize(
    ("texto", "erro", "cor"),
    [("112 passed in 3.1s", False, "Green"), ("Found 0 errors.", False, "Green"), ("no errors, 3 passed", False, "Green"),
     ("1 failed, 10 passed in 60s", False, "Red"), ("2 passed, 1 error in 3.1s", False, "Red"),
     ("ERROR collecting tests/x.py", False, "Red"), ("Found 3 errors.", False, "Red"), ("ok", True, "Red")],
)  # fmt: skip
def test_cor_do_retorno_de_teste_com_falha(texto, erro, cor):
    """Retorno com "N failed" (N > 0) ou "error(s)" (fora de "0 errors" e "no errors") sai em vermelho
    mesmo com erro=False (pytest num pipe sai com 0): nunca verde."""
    fonte = SCRIPT.read_text(encoding="utf-8-sig")
    m = re.search(r"^function Cor-Do-Retorno\b.*?^}", fonte, flags=re.M | re.S)
    assert m, "acompanhar.ps1 sem a função Cor-Do-Retorno"
    ev = "[pscustomobject]@{ texto = '%s'; erro = $%s }" % (texto.replace("'", "''"), "true" if erro else "false")
    r = subprocess.run([PS, "-NoProfile", "-Command", m.group(0) + f"\nCor-Do-Retorno ({ev})"],
                       capture_output=True, text=True, timeout=60, check=False)  # fmt: skip
    assert r.stdout.strip() == cor, r.stderr
    assert 'if ($tipo -eq "retorno") { $cor = Cor-Do-Retorno $ev }' in fonte


# ── Tokens e modelo: só com fonte; sem ela, "—" com o motivo ─────────────────


def test_inicio_sem_modelo_mostra_traco_com_o_motivo(tmp_path):
    sem = {k: v for k, v in INICIO.items() if k != "modelo"}
    base, and_md = _execucao(tmp_path, [sem], {"estado": "rodando", "pid": os.getpid()})
    linhas = _rodar(base, and_md, "-UmaVez").stdout.splitlines()
    assert linhas[1].endswith("sessão abc-123 · modelo — (a sessão não mandou o modelo no evento inicio)")


def test_terminou_com_tokens_e_modelo_do_estado(tmp_path):
    estado = {"estado": "terminado", "pid": PID_MORTO, "custo_usd": 10.44, "turnos": 157, "modelo": "claude-opus-5-5",
              "tokens": {"entrada": 298, "saida": 122344, "cache_criado": 294042, "cache_lido": 28206411},
              "inicio": "2026-12-06T12:00:00-03:00", "fim": "2026-12-06T13:05:00-03:00"}  # fmt: skip
    base, and_md = _execucao(tmp_path, EVENTOS, estado)
    ultima = _rodar(base, and_md, "-UmaVez").stdout.splitlines()[-1]
    assert ultima.endswith("terminou (custo US$ 10,44, 1 h 05 min) · estado terminado · modelo claude-opus-5-5 · "
                           "tokens entrada 298, saída 122.344, cache criado 294.042, cache lido 28.206.411")  # fmt: skip


@pytest.mark.parametrize(
    ("estado", "fim_esperado"),
    [
        ({"estado": "terminado", "custo_usd": 1.0, "turnos": 3},  # execução antiga: sem tokens nem modelo
         "modelo — (o estado.json não tem o modelo) · tokens — (execução antiga: o estado.json dela não guarda os tokens)"),
        ({"estado": "erro", "erro": "RuntimeError: x", "modelo": "m-1"},  # acabou sem o resultado do SDK
         "modelo m-1 · tokens — (a execução acabou sem o resultado final do Agent SDK)"),
        ({"estado": "terminado", "custo_usd": 1.0, "tokens": None, "modelo": "m-1"},
         "modelo m-1 · tokens — (o resultado final do Agent SDK veio sem os tokens)"),
        ({"estado": "terminado", "custo_usd": 1.0, "modelo": "m-1",
          "tokens": {"entrada": 1, "saida": None, "cache_criado": 0, "cache_lido": 2}},
         "modelo m-1 · tokens entrada 1, saída —, cache criado 0, cache lido 2"),
    ],
)  # fmt: skip
def test_terminou_sem_tokens_mostra_traco_com_o_motivo(tmp_path, estado, fim_esperado):
    estado = {"pid": PID_MORTO, "inicio": "2026-12-06T12:00:00-03:00", "fim": "2026-12-06T12:10:00-03:00", **estado}
    base, and_md = _execucao(tmp_path, EVENTOS, estado)
    assert _rodar(base, and_md, "-UmaVez").stdout.splitlines()[-1].endswith(fim_esperado)


def test_batimento_rodando_diz_que_os_tokens_so_chegam_no_fim(tmp_path):
    base, and_md = _execucao(tmp_path, EVENTOS[3:4], {"estado": "rodando", "pid": os.getpid(), "modelo": "m-1"})
    r = _rodar(base, and_md, "-BatimentoSeg", "1", "-IntervaloSeg", "0.3", "-MaxSeg", "2.5")
    bat = [x for x in r.stdout.splitlines() if "ainda rodando" in x]
    assert bat and bat[0].endswith("· tokens — (só no fim: o Agent SDK manda os tokens no resultado final)")


def test_parou_le_a_secao_itens_da_sprint_atual(tmp_path):
    """O andamento com "## Itens da Sprint atual": o primeiro item sem [x] aparece no PAROU, como
    com "## Itens do lote atual". Antes, a seção não era achada e o item sumia da linha."""
    base, and_md = _execucao(
        tmp_path,
        EVENTOS,
        {"estado": "rodando", "pid": PID_MORTO, "inicio": "2026-12-06T12:20:00-03:00"},
    )
    and_md.write_text(ANDAMENTO.replace("## Itens do lote atual (14.1)", "## Itens da Sprint atual (Fase 1 · Sprint 2)"), encoding="utf-8")
    r = _rodar(base, and_md, "-UmaVez")
    assert r.returncode == 2
    assert r.stdout.splitlines()[-1].endswith("Item 2 · Proteções sem [x]")
