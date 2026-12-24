# Origem · Maestri e Orca

| Campo | Valor |
|---|---|
| Versão | 0.1 |
| Data | 21/12/2026 |
| Links | Maestri: https://www.themaestri.app/pt-br · Orca: https://orca.dev/ · https://orca.dev/docs · https://orca.dev/docs/cli/orchestration · https://github.com/stablyai/orca |
| Versão fixada | Só referência, nada adotado como código. Páginas consultadas em 20/12/2026. |

## O que são

- **Maestri** (Evercraft Labs): canvas infinito em que cada terminal é um nó; agentes ligados por uma linha conversam
  "digitando" no terminal do outro (orquestração por PTY, sem protocolo); papéis reutilizáveis; notas em Markdown;
  cópias isoladas do workspace.
- **Orca** (Stably AI, licença MIT): "Agent Development Environment"; cada agente num git worktree isolado; revisão de
  diff com comentário em linha que volta ao agente; orquestração experimental por CLI (Run, Task, Dispatch, Message,
  `worker_done` com taskId e dispatchId, "decision gate", `--retry-of`).

## Conclusão da comparação

Eles resolvem rodar vários agentes ao mesmo tempo e enxergar o que fazem. O método resolve decidir, conferir e guardar
a memória do projeto. São camadas diferentes. Ficam abaixo, no método, o paralelismo e a visibilidade ao vivo.

## O que adotamos (só como ideia)

| Código | Elemento | Onde entra |
|---|---|---|
| Paralelismo (referência) | O protocolo do Orca (id da execução contra resposta velha, decision gate, retry-of) como referência para uma ponte com pistas | Fora do plano atual |
| Máquina remota (talvez) | Orca como casa das pistas ou máquina remota, só se o paralelismo provar valor, com medida | Fora do plano atual |

## O que recusamos, e por quê

| Recusado | Por quê |
|---|---|
| Troca por terminal entre agentes (Maestri) e agent teams | Agentes combinariam trabalho entre si fora do bilhete. Anti-objetivo do método. |
| Orca agora | Paralelismo de escrita é não-objetivo; antes dele vêm a medição de cada lote e a fila de bilhetes. |
