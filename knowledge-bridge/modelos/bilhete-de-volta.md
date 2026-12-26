# Modelo · bilhete de volta (Claude Code → chat)

| Campo | Valor |
|---|---|
| Versão do modelo | 0.5 |
| Data | 25/12/2026 |
| Fonte | `knowledge-bridge\regras\formato-de-resposta.md` §3 |
| Origem | Nosso método + Superpowers (X1 status) + Ponytail (X1 "não verificado") |
| Uso | Fim de **toda** resposta do Claude Code, no bloco 🟪, também parcial. Gravado no fim do `ponte.md`, depois de uma linha `---`. Copiar e trocar cada `<campo>`. A ponte e a `cruzada.py` acham a volta pelo cabeçalho e pela linha Fase/Lote exatamente como abaixo; a hora vem do relógio da máquina. Vai no **último commit do lote** (só o placar fica para o item 1 do seguinte); o chat volta sozinho para ler, na volta agendada na entrega (`knowledge-bridge\regras\trabalho.md` §9). |

---

```markdown
🟪 BILHETE · Claude Code → Claude do chat · <dd/mm/aaaa hh:mm>
<Fase: F | Onda: N> · Lote: <L> · <completo | parcial: motivo>

Recebi o bilhete inteiro, até a linha "FIM DO BILHETE".
Branch: <task-N-tema> (saiu de <branch de partida>) · junção: <commit de junção <hash> no <branch de partida> | parou: <conflito em … | teste falhando: …>, desfeita | sem junção neste lote>

STATUS POR ITEM
| Item | Status | Arquivo | Commit |
|---|---|---|---|
| <k>/<M> | <DONE · DONE_WITH_CONCERNS · NEEDS_CONTEXT · BLOCKED> | <caminho> | <hash curto> |
- <item com DONE_WITH_CONCERNS ou BLOCKED: a ressalva ou o bloqueio, em uma linha>

TESTES E CONFERÊNCIAS (medidos)
- <comando> → <resultado: N passaram, N falharam, tempo>
- <conferência: sha256, fim de linha, grep> → <resultado>

DECISÕES TOMADAS SEM O CHAT (para aprovação)
- <decisão> · <por quê>

SUGESTÕES PARA O PRÓXIMO LOTE
- <o que não coube ou apareceu no caminho>

PERGUNTAS
- Ao chat: <pergunta>
- Ao dono: <pergunta>

NÃO VERIFICADO
- <o que não foi possível conferir, e por quê | "Tudo conferido.">

PLACAR DO LOTE (O4, quando o placar existir)
| Item | Status | Custo equiv. (US$) | Tokens | Tempo | Testes | Não verificado |
|---|---|---|---|---|---|---|
| <k> | <status> | <—> | <—> | <—> | <—> | <—> |
| Total | <contagem por status> | <—> | <—> | <—> | | <N itens> |

FIM DO BILHETE
```

---

## Origem de cada seção

| Seção | Origem |
|---|---|
| Bilhete sempre, mesmo parcial | Nosso método (lição: resposta sem bilhete para o fluxo) |
| Linha Branch, com a junção | Nosso método (um branch por card): onde o lote foi gravado e, se houve, a junção ao branch principal; num bilhete só de junção, a linha repete a do card juntado |
| Cabeçalho, linha Fase/Lote e FIM DO BILHETE | Nosso método: o formato que a ponte grava e a `cruzada.py` lê |
| Status por item | Superpowers, X1. Vai em todo bilhete de volta, também no só de junção, com uma linha só (a da junção) |
| Testes e conferências medidos | Nosso método (número medido, nunca estimado) |
| Decisões, sugestões, perguntas | Nosso método |
| Não verificado | Ponytail, X1 |
| Placar do lote | Ideia do Ponytail (placar) + telemetria nativa do Claude Code; valores "—" até a ponte gravar o placar |
