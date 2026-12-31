# Modelo · bilhete de volta (Claude Code → chat)

| Campo | Valor |
|---|---|
| Versão do modelo | 0.6 |
| Data | 30/12/2026 |
| Fonte | `knowledge-bridge\regras\formato-de-resposta.md` §3 |
| Origem | Nosso método + Superpowers (X1 status) + Ponytail (X1 "não verificado") |
| Uso | Fim de **toda** resposta do Claude Code, no bloco 🟪, também parcial. Gravado no fim do `ponte.md`, depois de uma linha `---`. Copiar e trocar cada `<campo>`. A ponte e a `cruzada.py` acham a volta pelo cabeçalho e pela linha Fase/Sprint exatamente como abaixo (a linha antiga, com `Lote` ou `Onda`, segue valendo); a hora vem do relógio da máquina. Vai no **último commit da Sprint** (só as Métricas ficam para a tarefa 1 da seguinte); o chat volta sozinho para ler, na volta agendada na entrega (`knowledge-bridge\regras\trabalho.md` §9). |

---

```markdown
🟪 BILHETE · Claude Code → Claude do chat · <dd/mm/aaaa hh:mm>
<Fase: F | Release: N> · Sprint: <S> · <completo | parcial: motivo>

Recebi o bilhete inteiro, até a linha "FIM DO BILHETE".
Branch: <task-N-tema> (saiu de <branch de partida>) · junção: <commit de junção <hash> no <branch de partida> | parou: <conflito em … | teste falhando: …>, desfeita | sem junção nesta Sprint>

STATUS POR ITEM
| Item | Status | Arquivo | Commit |
|---|---|---|---|
| <k>/<M> | <DONE · DONE_WITH_CONCERNS · NEEDS_CONTEXT · BLOCKED> | <caminho> | <hash curto> |
- <tarefa com DONE_WITH_CONCERNS ou BLOCKED: a ressalva ou o bloqueio, em uma linha>

TESTES E CONFERÊNCIAS (medidos)
- <comando> → <resultado: N passaram, N falharam, tempo>
- <conferência: sha256, fim de linha, grep> → <resultado>

DECISÕES TOMADAS SEM O CHAT (para aprovação)
- <decisão> · <por quê>

SUGESTÕES PARA A PRÓXIMA SPRINT
- <o que não coube ou apareceu no caminho>

PERGUNTAS
- Ao chat: <pergunta>
- Ao Product Owner: <pergunta>

NÃO VERIFICADO
- <o que não foi possível conferir, e por quê | "Tudo conferido.">

MÉTRICAS DA SPRINT (O4, quando as Métricas existirem)
| Item | Status | Custo equiv. (US$) | Tokens | Tempo | Testes | Não verificado |
|---|---|---|---|---|---|---|
| <k> | <status> | <—> | <—> | <—> | <—> | <—> |
| Total | <contagem por status> | <—> | <—> | <—> | | <N tarefas> |

FIM DO BILHETE
```

---

## Origem de cada seção

| Seção | Origem |
|---|---|
| Bilhete sempre, mesmo parcial | Nosso método (lição: resposta sem bilhete para o fluxo) |
| Linha Branch, com a junção | Nosso método (um branch por Item do Backlog): onde a Sprint foi gravada e, se houve, a junção ao branch principal; num bilhete só de junção, a linha repete a do Item do Backlog juntado |
| Cabeçalho, linha Fase/Sprint e FIM DO BILHETE | Nosso método: o formato que a ponte grava e a `cruzada.py` lê |
| Status por tarefa | Superpowers, X1. Vai em todo bilhete de volta, também no só de junção, com uma linha só (a da junção) |
| Testes e conferências medidos | Nosso método (número medido, nunca estimado) |
| Decisões, sugestões, perguntas | Nosso método |
| Não verificado | Ponytail, X1 |
| Métricas da Sprint | Ideia do Ponytail (Métricas) + telemetria nativa do Claude Code; valores "—" até a ponte gravar as Métricas |
