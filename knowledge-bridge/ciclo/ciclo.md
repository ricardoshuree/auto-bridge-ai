# Ciclo do método: 7 fases, 3 portões

| Campo | Valor |
|---|---|
| Versão | 0.6 |
| Data | 25/12/2026 |
| Fonte | `knowledge-bridge\principios\principios.md` |
| Escopo | Genérico. O detalhe dos indicadores O0 a O6 (escopo, cuidados, o que fica de fora) está em `knowledge-bridge\observabilidade\indicadores.md`. |

O ciclo vale para o projeto inteiro, do primeiro cartão do Kanban até o fechamento da onda. Os princípios que o
sustentam estão em `knowledge-bridge\principios\principios.md`.

---

## 1. As fases e os portões

| Fase | Onde | O que já temos | O que entra | Observabilidade |
|---|---|---|---|---|
| 0 · Entrada | Kanban | Cartão; "descrição de backlog não é ordem" | E5 trilha curta ou completa; E1 nível ultra ("isto precisa existir?") | O0 · Saúde da fila |
| 1 · Especificar | Chat · DET | Requisitos; opções com recomendação | E1 anti-objetivos; E2 autoria; E3 leitura a frio; E4 nunca se corta; delta de requisitos | O1 · Maturidade da especificação |
| **Portão 1** | Dono | Sim do DET | — | — |
| 2 · Desenhar o lote | Chat · bilhete | Itens; regra de parada; trava de custo | D1 escada; D2 pontos tocados; D3 molde do item; D4 onde pode quebrar; D5 teste por risco; checagem cruzada | O2 · Orçamento do lote |
| **Portão 2** | Dono | Sim do bilhete → entrega pela ponte | — | — |
| 3 · Executar | Claude Code pela ponte | Commit e push por item; o chat agenda a volta e acompanha | Teste que falha antes e passa depois; X2 `shortcut:`; X3 bug pela causa raiz | O3 · Ao vivo, por item |
| 4 · Bilhete de volta | Ponte | Resumo; perguntas; no último commit do lote; o chat volta sozinho para ler | X1 status por item e "não verificado" | O4 · Placar do lote |
| 5 · Revisar | Chat · repositório | Arquivo inteiro; sha256; CRLF; testes | R1 dois veredictos e formato Must/Should/Nice; R2 limite de rodadas e dívida | O5 · Qualidade da entrega |
| **Portão 3** | Dono | Aprovado → Entregue | — | — |
| 6 · Fechar a onda | Chat · handoff | Handoff; lições; pendências | F1 auditoria de excesso; registro de dívida; F2 método medido; arquivar o delta | O6 · Board da onda |

O O6 de uma onda alimenta o O0 e o O2 da seguinte: o teto de custo do próximo lote nasce de custo medido.

**O chat acompanha o lote até o fim (fases 3 e 4).** O Claude Code não consegue chamar o chat. Ao entregar, o chat
agenda na mesma resposta uma volta à conversa e diz a hora ao dono; na volta, consulta o andamento: rodando, uma
linha e nova volta; terminado, lê o bilhete de volta (gravado no último commit do lote), confere e responde sem
esperar a pergunta; esperando, parado, PAROU ou erro, explica e diz o que o dono decide. Sem como agendar, o dono
escreve "terminou". Voltar não é aprovar. A regra inteira está em `knowledge-bridge\regras\trabalho.md` §9.

### Os três portões

| Portão | Entre | O dono aprova | Sem o sim |
|---|---|---|---|
| Portão 1 | Especificar → Desenhar o lote | O DET (ou a ficha curta, na trilha curta) | Nenhum bilhete é escrito |
| Portão 2 | Desenhar o lote → Executar | O bilhete, mostrado no bloco 🟪 | Nada é entregue pela ponte |
| Portão 3 | Revisar → Fechar | A entrega revisada; o cartão vai para Entregue, e o branch do card pode ser juntado ao principal | O lote fica em teste; o branch principal fica como estava |

Os três portões valem sempre, nas duas trilhas.

### O card em cada etapa

O quadro do Backlog.md faz parte do método. O caminho é sempre **card → especificação → bilhete → entrega**: todo
bilhete cita o seu card (linha `Card: TASK-N`), e o card anda pelas colunas assim:

| Coluna | Etapa do ciclo | Quem move | Quando |
|---|---|---|---|
| A fazer | 0 · Entrada | O chat ou o dono, ao criar o card; o chat, no card recusado | Card novo; card recusado volta, com o motivo escrito no card |
| Especificar | 1 · Especificar | O chat, sem lote rodando (só a linha do status do card, com backup) | Ao começar a especificação |
| Em execução | 3 · Executar | O Claude Code, pelo comando do Backlog.md | No primeiro commit do lote, já no branch do card (com junção no item 1, no commit dos pendentes, que a junção leva) |
| Em teste | 4 e 5 · Bilhete de volta e revisar | O Claude Code, pelo comando do Backlog.md | No último commit do lote; depois, revisão do chat e teste do dono |
| Entregue | Portão 3 | O chat, só com o sim do dono | Entrega aprovada; a junção do branch ao principal é o item 1 do lote seguinte |

Num quadro que já tinha as suas colunas, o nome de cada uma está em `kanban.etapas` do `bridge.yaml`. O chat abre
cada resposta dizendo a etapa em que está (ex.: "Etapa: Especificar · TASK-7"). Os testes automáticos aparecem no
card pela aba Backlog do observa; "Em teste" é a revisão do chat e o teste do dono.

**Um branch por card.** Cada card é feito no seu branch (uma cópia de trabalho do projeto dentro do git), dito no
bilhete na linha `Branch: task-N-tema (sai de <branch>)`; um card aberto por vez. Com o sim do Portão 3, o Claude
Code junta o branch ao principal, com os testes de novo; com conflito ou teste falhando, desfaz, para e avisa. Card
recusado: só os registros voltam. A regra inteira está em `knowledge-bridge\regras\trabalho.md` §3.1.

---

## 2. Duas regras para não pesar

### 2.1 Nenhum rito sem casa

Nenhum elemento do ciclo cria documento novo. Cada rito entra num artefato que já existe: DET, bilhete, bilhete de
volta, revisão, handoff, Kanban ou placar. Rito que não cabe em nenhum deles não entra no método.

### 2.2 Duas trilhas

| Rito | Trilha curta (ajuste, 1 lote) | Trilha completa (onda) |
|---|---|---|
| E1, E2, E3 | Só a linha "isto precisa existir?" | Todos |
| E4 nunca se corta | Sempre | Sempre |
| D1 a D5 | Escada, pontos tocados, teste por risco | Todos, mais "onde pode quebrar" |
| X1 status e "não verificado" | Sempre | Sempre |
| R1 dois veredictos | Sempre | Sempre |
| F1 auditoria, O6 board | Não | No fim da onda |
| Os três portões do dono | Sempre | Sempre |

A cerimônia cresce com o tamanho do trabalho; a aprovação nunca diminui (E5).

---

## 3. Códigos por fase

| Fase | Códigos | O que cada um é | Origem |
|---|---|---|---|
| 0 · Entrada | E5 | Trilha curta ou completa conforme o tamanho | Superpowers |
| 0 · Entrada | E1 (ultra) | "Isto precisa existir?" antes de especificar | Ponytail (nível ultra) |
| 1 · Especificar | E1 | Intenção, objetivos, não-objetivos e anti-objetivos | Superpowers |
| 1 · Especificar | E2 | Decisão marcada por autor: [R] dono, [C] chat | Superpowers |
| 1 · Especificar | E3 | Leitura a frio do DET por um revisor antes do sim; perguntas separadas em respondidas, menores e do dono | Superpowers |
| 1 · Especificar | E4 | Lista "nunca se corta" (genérica + do projeto) | Ponytail + nosso método |
| 1 · Especificar | delta | Requisitos em delta (acrescentado, modificado, removido) | OpenSpec |
| 2 · Desenhar o lote | D1 | Escada antes de escrever | Ponytail |
| 2 · Desenhar o lote | D2 | Mapa de pontos tocados (chamadores, testes, fixtures, configs, exports) | Ponytail |
| 2 · Desenhar o lote | D3 | Molde do item: arquivos, teste que falha, comando, saída esperada, ponto de parada | Superpowers |
| 2 · Desenhar o lote | D4 | Onde pode quebrar: condições de falha que os testes ainda não cobrem | Superpowers |
| 2 · Desenhar o lote | D5 | Teste antes e teste por risco (obrigatório em desvio, laço, parser, dinheiro, segurança) | Superpowers + Ponytail |
| 2 · Desenhar o lote | checagem cruzada | Todo requisito do DET tem item no bilhete e todo item aponta para um requisito | GitHub Spec Kit |
| 3 · Executar | X2 | `shortcut: <limite>, <quando rever>` em todo atalho deliberado | Ponytail |
| 3 · Executar | X3 | Correção de bug: todos os chamadores, causa raiz corrigida uma vez, validações mantidas | Ponytail |
| 4 · Bilhete de volta | X1 | Status por item (DONE, DONE_WITH_CONCERNS, NEEDS_CONTEXT, BLOCKED) e linha "não verificado" | Superpowers + Ponytail |
| 5 · Revisar | R1 | Dois veredictos (conformidade com a especificação e qualidade); achados em Must fix, Should fix, Nice to have | Superpowers + Ponytail |
| 5 · Revisar | R2 | Limite de rodadas; registro do que fica para depois; os `shortcut:` viram cartões de dívida | Superpowers + Ponytail |
| 6 · Fechar a onda | F1 | Auditoria de excesso com etiquetas (`delete:`, `stdlib:`, `native:`, `reuse:`, `yagni:`, `shrink:`); o que sai vai para `z_quarentena/` | Ponytail |
| 6 · Fechar a onda | F2 | O método se mede (comparação com a onda anterior) | Ponytail |
| 6 · Fechar a onda | arquivar | O delta de requisitos é juntado à fonte de verdade | OpenSpec |

---

## 4. Observabilidade por fase (só nome e fonte)

| Fase | Bloco | Fonte | No observa |
|---|---|---|---|
| 0 · Entrada | O0 · Saúde da fila | Backlog.md, `andamento.md`, placares | Ciclo: fase 0 (parcial: cartões e placares) e tabela "Lotes por etapa"; Placar: cartão O0 |
| 1 · Especificar | O1 · Maturidade da especificação | Cabeçalho do DET, git log, seção de decisões | Ciclo: fase 1 e Portão 1; Placar: cartão O1 ("—" até haver fonte numa cópia) |
| 2 · Desenhar o lote | O2 · Orçamento do lote | Bilhete, histórico dos placares | Ciclo: fase 2 e Portão 2; Placar: cartão O2 (teto e lotes anteriores); Trilha: projeção do próximo lote |
| 3 · Executar | O3 · Ao vivo, por item | Retorno do SDK (ou telemetria nativa), executor de testes, git | Ciclo: fase 3 (o "agora" com a execução rodando); Placar: O3, tokens e testes; Trilha: barra da execução em curso |
| 4 · Bilhete de volta | O4 · Placar do lote | O3 gravado pela ponte | Ciclo: fase 4 e tabela "Status dos itens por lote"; Placar: tabela O4 e rodadas de testes; Trilha: barras medidas |
| 5 · Revisar | O5 · Qualidade da entrega | Resposta ao bilhete pela ponte, Kanban, revisão gravada | Ciclo: fase 5 e Portão 3 (âmbar até haver fonte gravada do aprovado); Placar: cartão O5 |
| 6 · Fechar a onda | O6 · Board da onda | O0 a O5 somados | Ciclo: fase 6 (parcial: soma dos placares); Placar: cartão O6; Trilha: intervalo entre lotes |

O observa (`tools-bridge\observa\`, web local só de leitura) mostra cada fase em três abas: **Ciclo** (onde o lote
está), **Trilha** (quanto as execuções duram) e **Placar** (o lote por dentro); a aba **Backlog** mostra o card de
cada lote na coluna dele, com o custo e os testes. Detalhe em
`knowledge-bridge\observabilidade\indicadores.md` §5.

Nas fases do chat (O0, O1), a observabilidade mede fluxo e decisão, não custo. Nenhum número é estimado: cada indicador
declara a fonte.

---

## 5. Fila de bilhetes

> **Prevista; a ponte ainda não faz isso.** Entra quando houver lotes medidos.

- **O que é:** o dono aprova **2 ou 3 lotes da trilha curta** de uma vez; a ponte roda um depois do outro, sem esperar
  o chat entre eles.
- **Parada automática:** a fila **para sozinha** com item `BLOCKED`, teste vermelho ou a parada automática de custo,
  se o operador a ligou (`custo.parada_lote_usd`, no fim do item; o aviso `custo.teto_lote_usd` só avisa). O que não
  rodou fica na fila, à espera do dono.
- **Portões:** cada bilhete da fila passou pelo Portão 2 (sim do dono, bilhete a bilhete); o Portão 3 continua lote a
  lote, na revisão do chat.
- **Antes do chat:** um revisor a frio lê cada entrega antes da revisão do chat; o dono é avisado quando a fila termina.
- **Retomada:** se a execução cair no meio (por exemplo, numa atualização automática do Claude Desktop), a fila retoma
  do primeiro item sem `[x]` no `andamento.md`.
- **Só trilha curta:** lote da trilha completa nunca entra na fila.

- **Origem:** nosso método (degrau "fila de bilhetes" da escada de paralelismo e vazão), com a ideia de parar sozinho com status
  `BLOCKED` vinda do Superpowers (X1).
