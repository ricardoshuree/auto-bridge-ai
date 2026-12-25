# Origem · Superpowers

| Campo | Valor |
|---|---|
| Versão | 0.2 |
| Data | 24/12/2026 |
| Repositório | https://github.com/obra/superpowers · licença MIT |
| Versão fixada | branch `main`, commit `522986dabe61efd8bee711a6ffe30df679cf6195` (de 12/12/2026), consultado em 21/12/2026 |

## O que é

Metodologia com skills que o agente aciona sozinho, como fluxos obrigatórios: brainstorming → writing-plans →
worktree → execução por subagente (com revisão a cada tarefa) ou na própria sessão → TDD → code review → fechar a
branch. Skills lidas no benchmark: `brainstorming`, `writing-plans`, `subagent-driven-development`,
`dispatching-parallel-agents`.

## O que adotamos (copiado como texto, sem instalar)

| Código | Elemento | Onde entra |
|---|---|---|
| E1 | Design com intenção, objetivos, não-objetivos e anti-objetivos | DET |
| E2 | Decisões marcadas por autor ([R] dono / [C] chat) | DET |
| E3 | Leitura a frio do DET por um revisor antes do sim; perguntas separadas em respondidas, menores e do dono | Antes do Portão 1 |
| E5 | A cerimônia cresce com o tamanho; a aprovação nunca diminui | Trilha curta e completa |
| D3 | Molde do item: arquivos, teste que falha, comando, saída esperada, ponto de parada | Bilhete |
| D4 | Onde pode quebrar (Review Focus): condições de falha que os testes ainda não cobrem | Bilhete e DET |
| D5 | Teste antes (junto com o teste por risco do Ponytail) | Bilhete |
| X1 | Status por item: DONE, DONE_WITH_CONCERNS, NEEDS_CONTEXT, BLOCKED | Bilhete de volta |
| R1 | Dois veredictos na revisão: conformidade com a especificação e qualidade | Revisão |
| R2 | Limite de rodadas e registro do que fica para depois (ledger) | Revisão |
| — | Playback por parte (200 a 300 palavras) e uma pergunta por vez na especificação | Especificar |
| — | Paralelismo só de tarefas independentes, sem estado compartilhado; implementadores nunca em paralelo | Leitura em paralelo |
| — | Branch por tarefa: um branch por card (uma cópia de trabalho do projeto dentro do git), juntado ao principal pelo Claude Code depois do sim do dono, com os testes de novo; só o branch, sem o pedido de junção (PR) | Regra de trabalho, seção 3.1 |

## O que recusamos, e por quê

| Recusado | Por quê |
|---|---|
| O plugin (skills automáticas no Claude Code) | Briga com o bilhete e com "não fazer além do pedido": o agente dispararia fluxos que o dono não aprovou. Anti-objetivo do método. |
| Pedido de junção (PR) para levar o branch ao principal | A aprovação é do dono, no chat (Portão 3), e a junção é do Claude Code, pelo git, com os testes de novo; um PR seria uma segunda revisão fora do método. |
| Pastas fixas `docs/superpowers/...` | Nenhum rito sem casa: cada elemento entra num artefato que já existe. |
| Telemetria do companheiro visual | A observabilidade do método vem do retorno do SDK e do placar em arquivo. |
