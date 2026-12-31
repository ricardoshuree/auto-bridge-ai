# Ciclo do método: 7 etapas, 3 Gates

| Campo | Valor |
|---|---|
| Versão | 0.14 |
| Data | 30/12/2026 |
| Fonte | `knowledge-bridge\principios\principios.md` |
| Escopo | Genérico. O detalhe dos indicadores O0 a O6 (escopo, cuidados, o que fica de fora) está em `knowledge-bridge\observabilidade\indicadores.md`. |

O ciclo vale para o projeto inteiro, do primeiro Item do Backlog do Kanban até o fechamento da Release. Os princípios que o
sustentam estão em `knowledge-bridge\principios\principios.md`.

**Os nomes.** O método usa os nomes do Scrum: Backlog, Item do Backlog, Sprint, tarefa, Gate, Release, Métricas e
Product Owner (o dono do projeto). "Fase" é só a etapa grande do plano (a linha `Fase: F` do bilhete); os passos do
ciclo são **etapas**. A nossa Sprint é diferente da do Scrum: dura horas e fecha por escopo, quando as tarefas do
bilhete terminam, não por calendário.

---

## 1. As etapas e os Gates

| Etapa | Onde | O que já temos | O que entra | Observabilidade |
|---|---|---|---|---|
| 0 · Backlog | Kanban | Item do Backlog; "descrição de backlog não é ordem" | E5 trilha curta ou completa; E1 nível ultra ("isto precisa existir?") | O0 · Saúde da fila |
| 1 · Refinamento | Chat · DET | Requisitos; opções com recomendação | E1 anti-objetivos; E2 autoria; E3 leitura a frio; E4 nunca se corta; delta de requisitos | O1 · Maturidade da especificação |
| **Gate 1** | Product Owner | Sim do DET | — | — |
| 2 · Sprint Planning | Chat · bilhete | Tarefas; regra de parada; trava de custo | D1 escada; D2 pontos tocados; D3 molde da tarefa; D4 onde pode quebrar; D5 teste por risco; checagem cruzada | O2 · Orçamento da Sprint |
| **Gate 2** | Product Owner (com a autonomia ligada, o sim à fila escrita no plano vale para o bilhete de cada Sprint dela) | Sim do bilhete → entrega pela ponte | — | — |
| 3 · Sprint | Claude Code pela ponte | Commit e push por tarefa; o chat agenda a volta e acompanha; com o tester ligado, um programa testa cada commit numa cópia | Teste que falha antes e passa depois; X2 `shortcut:`; X3 bug pela causa raiz | O3 · Ao vivo, por tarefa |
| 4 · Incremento | Ponte | Resumo; perguntas; no último commit da Sprint; o chat volta sozinho para ler | X1 status por tarefa e "não verificado" | O4 · Métricas da Sprint |
| 5 · Sprint Review | Chat · repositório | Arquivo inteiro; sha256; CRLF; testes | R1 dois veredictos e formato Must/Should/Nice; R2 limite de rodadas e dívida | O5 · Qualidade da entrega |
| **Gate 3** | Product Owner (ou a revisão do chat, com a autonomia ligada) | Aprovado → Entregue | — | — |
| 6 · Retrospectiva | Chat · handoff | Handoff; lições; pendências | F1 auditoria de excesso; registro de dívida; F2 método medido; arquivar o delta | O6 · Board da Release |

O O6 de uma Release alimenta o O0 e o O2 da seguinte: o teto de custo da próxima Sprint nasce de custo medido.

**Os papéis da etapa 3.** O **desenvolvedor** (o Claude Code) programa; o **tester**, um programa que não gasta modelo,
roda os testes numa cópia do projeto a cada commit, enquanto o desenvolvedor segue (campo `tester` do `bridge.yaml`,
ligado de fábrica numa instalação nova); o **revisor**, outro Claude numa sessão nova e só de leitura, revisa a
entrega no fim da Sprint, depois do veredicto do tester, e grava um parecer (campo `revisor`, também ligado de fábrica).
Com o tester ligado, a Sprint só fecha com o último commit de código passando, e o que ele não testou nunca conta como
passou. O parecer do revisor é apoio: a revisão do chat (etapa 5) continua sendo a que vale
(`knowledge-bridge\regras\trabalho.md` §10.1). Origem: decisão do Product Owner, 26/12/2026; o revisor, 27/12/2026.

**O chat acompanha a Sprint até o fim (etapas 3 e 4).** O Claude Code não consegue chamar o chat. Ao entregar, o chat
agenda na mesma resposta uma volta à conversa e diz a hora ao Product Owner; na volta, consulta o andamento: rodando, uma
linha e nova volta; terminado, lê o bilhete de volta (gravado no último commit da Sprint), confere e responde sem
esperar a pergunta; esperando, parado, PAROU ou erro, explica e diz o que o Product Owner decide. Sem como agendar, o Product Owner
escreve "terminou". Com a autonomia desligada (`autonomia: false` no `bridge.yaml`, ou sem o campo), voltar não é
aprovar. Com ela ligada (`true`, o valor de fábrica), a revisão do chat que passa nos cinco critérios vale como o
"Entregue" do Product Owner, e o chat entrega a próxima Sprint da fila que o Product Owner aprovou, escrita no plano; sem fila escrita,
não segue sozinho. A regra inteira está em `knowledge-bridge\regras\trabalho.md` §9.

### Os três Gates

| Gate | Entre | O Product Owner aprova | Sem o sim |
|---|---|---|---|
| Gate 1 | Refinamento → Sprint Planning | O DET (ou a ficha curta, na trilha curta) | Nenhum bilhete é escrito |
| Gate 2 | Sprint Planning → Sprint | O bilhete, mostrado no bloco 🟪. Com a autonomia ligada, o sim à fila escrita no plano vale para o bilhete de cada Sprint dela, dentro do assunto que a fila descreve; o que sair desse assunto espera o sim ao bilhete | Nada é entregue pela ponte |
| Gate 3 | Sprint Review → Retrospectiva | A entrega revisada; o Item do Backlog vai para Entregue, e o branch do Item do Backlog pode ser juntado ao principal. Com a autonomia ligada, a revisão do chat que passa nos cinco critérios do `trabalho.md` §9 vale como o sim | A Sprint fica em teste; o branch principal fica como estava |

Os três Gates valem sempre, nas duas trilhas. Com a autonomia ligada, o sim do Product Owner à fila escrita no plano vale
para o bilhete de cada Sprint dela, dentro do assunto que a fila descreve (Gate 2), e a revisão do chat que passa nos
cinco critérios vale como o sim no Gate 3; o plano e a fila continuam com o sim do Product Owner (Gate 1). Com ela
desligada, nada muda.

### O Item do Backlog em cada etapa

O quadro do Backlog.md faz parte do método. O caminho é sempre **Item do Backlog → especificação → bilhete → entrega**: todo
bilhete cita o seu Item do Backlog (linha `Card: TASK-N`), e o Item do Backlog anda pelas colunas assim:

| Coluna | Etapa do ciclo | Quem move | Quando |
|---|---|---|---|
| A fazer | 0 · Backlog | O chat ou o Product Owner, ao criar o Item do Backlog; o chat, no Item do Backlog recusado | Item do Backlog novo; Item do Backlog recusado volta, com o motivo escrito no Item do Backlog |
| Especificar | 1 · Refinamento | O chat, sem Sprint rodando (só a linha do status do Item do Backlog, com backup) | Ao começar a especificação |
| Em execução | 3 · Sprint | O Claude Code, pelo comando do Backlog.md | No primeiro commit da Sprint, já no branch do Item do Backlog (com junção na tarefa 1, no commit dos pendentes, que a junção leva) |
| Em teste | 4 e 5 · Incremento e Sprint Review | O Claude Code, pelo comando do Backlog.md | No último commit da Sprint; depois, revisão do chat e teste do Product Owner |
| Entregue | Gate 3 | O chat, só com o sim do Product Owner, ou com a revisão dele que passa nos cinco critérios, com a autonomia ligada | Entrega aprovada; a junção do branch ao principal é a tarefa 1 da Sprint seguinte |

Num quadro que já tinha as suas colunas, o nome de cada uma está em `kanban.etapas` do `bridge.yaml`. O chat abre
cada resposta dizendo a etapa em que está (ex.: "Etapa: Especificar · TASK-7"). Os testes automáticos aparecem no
Item do Backlog pela aba Backlog do observa; "Em teste" é a revisão do chat e o teste do Product Owner.

**Um branch por Item do Backlog.** Cada Item do Backlog é feito no seu branch (uma cópia de trabalho do projeto dentro do git), dito no
bilhete na linha `Branch: task-N-tema (sai de <branch>)`; um Item do Backlog aberto por vez. Com o sim do Gate 3, o Claude
Code junta o branch ao principal, com os testes de novo; com conflito ou teste falhando, desfaz, para e avisa. Item do Backlog
recusado: só os registros voltam. A regra inteira está em `knowledge-bridge\regras\trabalho.md` §3.1.

---

## 2. Duas regras para não pesar

### 2.1 Nenhum rito sem casa

Nenhum elemento do ciclo cria documento novo. Cada rito entra num artefato que já existe: DET, bilhete, bilhete de
volta, revisão, handoff, Kanban ou Métricas. Rito que não cabe em nenhum deles não entra no método.

### 2.2 Duas trilhas

| Rito | Trilha curta (ajuste, 1 Sprint) | Trilha completa (Release) |
|---|---|---|
| E1, E2, E3 | Só a linha "isto precisa existir?" | Todos |
| E4 nunca se corta | Sempre | Sempre |
| D1 a D5 | Escada, pontos tocados, teste por risco | Todos, mais "onde pode quebrar" |
| X1 status e "não verificado" | Sempre | Sempre |
| R1 dois veredictos | Sempre | Sempre |
| F1 auditoria, O6 board | Não | No fim da Release |
| Os três Gates do Product Owner | Sempre | Sempre |

A cerimônia cresce com o tamanho do trabalho; a aprovação nunca diminui (E5).

---

## 3. Códigos por etapa

| Etapa | Códigos | O que cada um é | Origem |
|---|---|---|---|
| 0 · Backlog | E5 | Trilha curta ou completa conforme o tamanho | Superpowers |
| 0 · Backlog | E1 (ultra) | "Isto precisa existir?" antes de especificar | Ponytail (nível ultra) |
| 1 · Refinamento | E1 | Intenção, objetivos, não-objetivos e anti-objetivos | Superpowers |
| 1 · Refinamento | E2 | Decisão marcada por autor: [R] Product Owner, [C] chat | Superpowers |
| 1 · Refinamento | E3 | Leitura a frio do DET por um revisor antes do sim; perguntas separadas em respondidas, menores e do Product Owner | Superpowers |
| 1 · Refinamento | E4 | Lista "nunca se corta" (genérica + do projeto) | Ponytail + nosso método |
| 1 · Refinamento | delta | Requisitos em delta (acrescentado, modificado, removido) | OpenSpec |
| 2 · Sprint Planning | D1 | Escada antes de escrever | Ponytail |
| 2 · Sprint Planning | D2 | Mapa de pontos tocados (chamadores, testes, fixtures, configs, exports) | Ponytail |
| 2 · Sprint Planning | D3 | Molde da tarefa: arquivos, teste que falha, comando, saída esperada, ponto de parada | Superpowers |
| 2 · Sprint Planning | D4 | Onde pode quebrar: condições de falha que os testes ainda não cobrem | Superpowers |
| 2 · Sprint Planning | D5 | Teste antes e teste por risco (obrigatório em desvio, laço, parser, dinheiro, segurança) | Superpowers + Ponytail |
| 2 · Sprint Planning | checagem cruzada | Todo requisito do DET tem tarefa no bilhete e toda tarefa aponta para um requisito | GitHub Spec Kit |
| 3 · Sprint | X2 | `shortcut: <limite>, <quando rever>` em todo atalho deliberado | Ponytail |
| 3 · Sprint | X3 | Correção de bug: todos os chamadores, causa raiz corrigida uma vez, validações mantidas | Ponytail |
| 4 · Incremento | X1 | Status por tarefa (DONE, DONE_WITH_CONCERNS, NEEDS_CONTEXT, BLOCKED) e linha "não verificado" | Superpowers + Ponytail |
| 5 · Sprint Review | R1 | Dois veredictos (conformidade com a especificação e qualidade); achados em Must fix, Should fix, Nice to have | Superpowers + Ponytail |
| 5 · Sprint Review | R2 | Limite de rodadas; registro do que fica para depois; os `shortcut:` viram Itens do Backlog de dívida | Superpowers + Ponytail |
| 6 · Retrospectiva | F1 | Auditoria de excesso com etiquetas (`delete:`, `stdlib:`, `native:`, `reuse:`, `yagni:`, `shrink:`); o que sai vai para `z_quarentena/` | Ponytail |
| 6 · Retrospectiva | F2 | O método se mede (comparação com a Release anterior) | Ponytail |
| 6 · Retrospectiva | arquivar | O delta de requisitos é juntado à fonte de verdade | OpenSpec |

---

## 4. Observabilidade por etapa (só nome e fonte)

| Etapa | Bloco | Fonte | No observa |
|---|---|---|---|
| 0 · Backlog | O0 · Saúde da fila | Backlog.md, `andamento.md`, Métricas | Ciclo: etapa 0 (parcial: Itens do Backlog e Métricas) e tabela "Sprints por etapa"; Métricas: cartão O0 |
| 1 · Refinamento | O1 · Maturidade da especificação | Cabeçalho do DET, git log, seção de decisões | Ciclo: etapa 1 e Gate 1; Métricas: cartão O1 (a versão do plano, lida da linha `DET` do bilhete do chat da Sprint) |
| 2 · Sprint Planning | O2 · Orçamento da Sprint | Bilhete, histórico das Métricas | Ciclo: etapa 2 e Gate 2; Métricas: cartão O2 (teto e Sprints anteriores); Trilha: projeção da próxima Sprint |
| 3 · Sprint | O3 · Ao vivo, por tarefa | Retorno do SDK (ou telemetria nativa), executor de testes, git | Ciclo: etapa 3 (o "agora" com a execução rodando); Métricas: O3, tokens e testes; Trilha: barra da execução em curso |
| 4 · Incremento | O4 · Métricas da Sprint | O3 gravado pela ponte | Ciclo: etapa 4 e tabela "Status das tarefas por Sprint"; Métricas: tabela O4 e rodadas de testes; Trilha: barras medidas |
| 5 · Sprint Review | O5 · Qualidade da entrega | Resposta ao bilhete pela ponte, Kanban, revisão gravada | Ciclo e Ao vivo: etapa 5 em três momentos (em revisão; revisado sem correção obrigatória, à espera do Product Owner; com correção), pelo resultado que o chat grava em `bridge-notes\revisoes\<id da execução>.json`, e o Gate 3 (cinza até a revisão sem correção obrigatória; âmbar aí, porque a vez é do Product Owner; verde quando todos os Itens do Backlog do bilhete estão na coluna de "Entregue" do quadro, com o bilhete de volta e nada rodando); Métricas: cartão O5 (o resultado da revisão) |
| 6 · Retrospectiva | O6 · Board da Release | O0 a O5 somados | Ciclo: etapa 6 (parcial: soma das Métricas); Métricas: cartão O6; Trilha: intervalo entre Sprints |

O observa (`tools-bridge\observa\`, web local só de leitura) mostra cada etapa em três abas: **Ciclo** (onde a Sprint
está; o mesmo bloco "Onde estamos" aparece na aba **Ao vivo**, atualizado a cada 2 s), **Trilha** (quanto as execuções duram) e **Métricas** (a Sprint por dentro); a aba **Backlog** mostra o Item do Backlog de
cada Sprint na coluna dele, com o custo e os testes. Detalhe em
`knowledge-bridge\observabilidade\indicadores.md` §5.

Nas etapas do chat (O0, O1), a observabilidade mede fluxo e decisão, não custo. Nenhum número é estimado: cada indicador
declara a fonte.

---

## 5. Fila de bilhetes

- **O que é:** até **3 Sprints aprovadas**, do **mesmo Item do Backlog e do mesmo branch**, rodam uma depois da outra, sem esperar o
  chat entre eles. O primeiro é entregue pelo chat, como sempre; os outros esperam em `bridge-notes\fila\`, um arquivo
  `.md` por bilhete (o texto inteiro, do cabeçalho ao "FIM DO BILHETE"), em ordem pelo nome (`1-…`, `2-…`): no máximo
  2 esperando. Campo `fila` do `bridge.yaml` (no primeiro nível, depois do `revisor`; `true` de fábrica numa
  instalação nova; ausente vale desligado). Sem bilhete esperando, nada muda. Bilhete esperando com a última Sprint já
  encerrada sem passar pela fila é **"aguardando"**: a fila começa quando a primeira Sprint for entregue, e o próximo
  passo do chat não muda. Sprint que caiu antes de decidir, com bilhete já esperando durante ela, aparece como parada.
- **Quando segue:** no fim de cada Sprint, depois do estado final e das Métricas, a ponte (`tools-bridge\ponte\fila.py`)
  só começa a próxima com tudo certo: Sprint terminada (não uma continuação), todas as tarefas do bilhete de volta
  `DONE` (nenhum `DONE_WITH_CONCERNS`), andamento sem tarefa aberta, checagem cruzada sem achado, o tester com
  "passou" e o revisor com "sem correção", nenhum Parar pedido, o `bridge.yaml` que carrega, o próximo bilhete no
  molde, com o mesmo branch, o mesmo primeiro Item do Backlog e outro número de Sprint, e o git sem mudança fora do que o método
  deixa (Métricas, revisões e a fila). **Tester ou revisor desligado: a fila não anda.**
- **Parada automática:** qualquer outra coisa **para a fila sozinha**, com o motivo no andamento, nas Métricas e na aba Ao
  vivo; o que não rodou continua esperando, à espera do chat ou do Product Owner. O Parar, em qualquer dos dois modos, para
  também a fila, inclusive no intervalo entre duas Sprints (a fila decidindo ou passando): o pedido fica para a fila, que
  o confere antes de cada passo e logo antes de começar a Sprint; se a Sprint seguinte já começou, o pedido vai para ela.
- **A passagem:** o texto do próximo bilhete entra no fim do `ponte.md` e o arquivo vai para `bridge-notes\fila\entregues\`
  (nada se apaga) antes de a Sprint começar: um bilhete nunca se perde nem se repete. As Métricas da Sprint que passa ficam
  gravadas, com a posição na fila, antes de a próxima começar. Se a passagem ou o programa cair no
  meio, **nada recomeça sozinho**: o andamento diz onde ficou, e quem decide é o chat ou o Product Owner.
- **Gates:** cada bilhete da fila tem o sim do Product Owner (bilhete a bilhete, ou o sim dele à fila escrita no plano, com a
  autonomia ligada). **Nada chega à `main` nem a "Entregue" pela fila:** as Sprints dela não juntam branch, e o chat
  revisa todas no fim (quando ela termina ou para), da primeira à última, um arquivo de revisão por Sprint; o Gate 3
  segue Sprint a Sprint.
- **Antes do chat:** o revisor lê cada entrega no fim da Sprint; o Product Owner é avisado pelo chat quando a fila termina.
- **Só trilha curta:** o chat só põe na fila Sprints da trilha curta; Sprint da trilha completa nunca entra nela.

- **Origem:** nosso método (degrau "fila de bilhetes" da escada de paralelismo e vazão), com a ideia de parar sozinho com status
  `BLOCKED` vinda do Superpowers (X1).
