# Ciclo do método: 7 fases, 3 portões

| Campo | Valor |
|---|---|
| Versão | 0.13 |
| Data | 27/12/2026 |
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
| **Portão 2** | Dono (com a autonomia ligada, o sim à fila escrita no plano vale para o bilhete de cada lote dela) | Sim do bilhete → entrega pela ponte | — | — |
| 3 · Executar | Claude Code pela ponte | Commit e push por item; o chat agenda a volta e acompanha; com o tester ligado, um programa testa cada commit numa cópia | Teste que falha antes e passa depois; X2 `shortcut:`; X3 bug pela causa raiz | O3 · Ao vivo, por item |
| 4 · Bilhete de volta | Ponte | Resumo; perguntas; no último commit do lote; o chat volta sozinho para ler | X1 status por item e "não verificado" | O4 · Placar do lote |
| 5 · Revisar | Chat · repositório | Arquivo inteiro; sha256; CRLF; testes | R1 dois veredictos e formato Must/Should/Nice; R2 limite de rodadas e dívida | O5 · Qualidade da entrega |
| **Portão 3** | Dono (ou a revisão do chat, com a autonomia ligada) | Aprovado → Entregue | — | — |
| 6 · Fechar a onda | Chat · handoff | Handoff; lições; pendências | F1 auditoria de excesso; registro de dívida; F2 método medido; arquivar o delta | O6 · Board da onda |

O O6 de uma onda alimenta o O0 e o O2 da seguinte: o teto de custo do próximo lote nasce de custo medido.

**Os papéis da fase 3.** O **desenvolvedor** (o Claude Code) programa; o **tester**, um programa que não gasta modelo,
roda os testes numa cópia do projeto a cada commit, enquanto o desenvolvedor segue (campo `tester` do `bridge.yaml`,
ligado de fábrica numa instalação nova); o **revisor**, outro Claude numa sessão nova e só de leitura, revisa a
entrega no fim do lote, depois do veredicto do tester, e grava um parecer (campo `revisor`, também ligado de fábrica).
Com o tester ligado, o lote só fecha com o último commit de código passando, e o que ele não testou nunca conta como
passou. O parecer do revisor é apoio: a revisão do chat (fase 5) continua sendo a que vale
(`knowledge-bridge\regras\trabalho.md` §10.1). Origem: decisão do dono, 26/12/2026; o revisor, 27/12/2026.

**O chat acompanha o lote até o fim (fases 3 e 4).** O Claude Code não consegue chamar o chat. Ao entregar, o chat
agenda na mesma resposta uma volta à conversa e diz a hora ao dono; na volta, consulta o andamento: rodando, uma
linha e nova volta; terminado, lê o bilhete de volta (gravado no último commit do lote), confere e responde sem
esperar a pergunta; esperando, parado, PAROU ou erro, explica e diz o que o dono decide. Sem como agendar, o dono
escreve "terminou". Com a autonomia desligada (`autonomia: false` no `bridge.yaml`, ou sem o campo), voltar não é
aprovar. Com ela ligada (`true`, o valor de fábrica), a revisão do chat que passa nos cinco critérios vale como o
"Entregue" do dono, e o chat entrega o próximo lote da fila que o dono aprovou, escrita no plano; sem fila escrita,
não segue sozinho. A regra inteira está em `knowledge-bridge\regras\trabalho.md` §9.

### Os três portões

| Portão | Entre | O dono aprova | Sem o sim |
|---|---|---|---|
| Portão 1 | Especificar → Desenhar o lote | O DET (ou a ficha curta, na trilha curta) | Nenhum bilhete é escrito |
| Portão 2 | Desenhar o lote → Executar | O bilhete, mostrado no bloco 🟪. Com a autonomia ligada, o sim à fila escrita no plano vale para o bilhete de cada lote dela, dentro do assunto que a fila descreve; o que sair desse assunto espera o sim ao bilhete | Nada é entregue pela ponte |
| Portão 3 | Revisar → Fechar | A entrega revisada; o cartão vai para Entregue, e o branch do card pode ser juntado ao principal. Com a autonomia ligada, a revisão do chat que passa nos cinco critérios do `trabalho.md` §9 vale como o sim | O lote fica em teste; o branch principal fica como estava |

Os três portões valem sempre, nas duas trilhas. Com a autonomia ligada, o sim do dono à fila escrita no plano vale
para o bilhete de cada lote dela, dentro do assunto que a fila descreve (Portão 2), e a revisão do chat que passa nos
cinco critérios vale como o sim no Portão 3; o plano e a fila continuam com o sim do dono (Portão 1). Com ela
desligada, nada muda.

### O card em cada etapa

O quadro do Backlog.md faz parte do método. O caminho é sempre **card → especificação → bilhete → entrega**: todo
bilhete cita o seu card (linha `Card: TASK-N`), e o card anda pelas colunas assim:

| Coluna | Etapa do ciclo | Quem move | Quando |
|---|---|---|---|
| A fazer | 0 · Entrada | O chat ou o dono, ao criar o card; o chat, no card recusado | Card novo; card recusado volta, com o motivo escrito no card |
| Especificar | 1 · Especificar | O chat, sem lote rodando (só a linha do status do card, com backup) | Ao começar a especificação |
| Em execução | 3 · Executar | O Claude Code, pelo comando do Backlog.md | No primeiro commit do lote, já no branch do card (com junção no item 1, no commit dos pendentes, que a junção leva) |
| Em teste | 4 e 5 · Bilhete de volta e revisar | O Claude Code, pelo comando do Backlog.md | No último commit do lote; depois, revisão do chat e teste do dono |
| Entregue | Portão 3 | O chat, só com o sim do dono, ou com a revisão dele que passa nos cinco critérios, com a autonomia ligada | Entrega aprovada; a junção do branch ao principal é o item 1 do lote seguinte |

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
| 1 · Especificar | O1 · Maturidade da especificação | Cabeçalho do DET, git log, seção de decisões | Ciclo: fase 1 e Portão 1; Placar: cartão O1 (a versão do plano, lida da linha `DET` do bilhete do chat do lote) |
| 2 · Desenhar o lote | O2 · Orçamento do lote | Bilhete, histórico dos placares | Ciclo: fase 2 e Portão 2; Placar: cartão O2 (teto e lotes anteriores); Trilha: projeção do próximo lote |
| 3 · Executar | O3 · Ao vivo, por item | Retorno do SDK (ou telemetria nativa), executor de testes, git | Ciclo: fase 3 (o "agora" com a execução rodando); Placar: O3, tokens e testes; Trilha: barra da execução em curso |
| 4 · Bilhete de volta | O4 · Placar do lote | O3 gravado pela ponte | Ciclo: fase 4 e tabela "Status dos itens por lote"; Placar: tabela O4 e rodadas de testes; Trilha: barras medidas |
| 5 · Revisar | O5 · Qualidade da entrega | Resposta ao bilhete pela ponte, Kanban, revisão gravada | Ciclo e Ao vivo: fase 5 em três momentos (em revisão; revisado sem correção obrigatória, à espera do dono; com correção), pelo resultado que o chat grava em `bridge-notes\revisoes\<id da execução>.json`, e o Portão 3 (cinza até a revisão sem correção obrigatória; âmbar aí, porque a vez é do dono; verde quando todos os cards do bilhete estão na coluna de "Entregue" do quadro, com o bilhete de volta e nada rodando); Placar: cartão O5 (o resultado da revisão) |
| 6 · Fechar a onda | O6 · Board da onda | O0 a O5 somados | Ciclo: fase 6 (parcial: soma dos placares); Placar: cartão O6; Trilha: intervalo entre lotes |

O observa (`tools-bridge\observa\`, web local só de leitura) mostra cada fase em três abas: **Ciclo** (onde o lote
está; o mesmo bloco "Onde estamos" aparece na aba **Ao vivo**, atualizado a cada 2 s), **Trilha** (quanto as execuções duram) e **Placar** (o lote por dentro); a aba **Backlog** mostra o card de
cada lote na coluna dele, com o custo e os testes. Detalhe em
`knowledge-bridge\observabilidade\indicadores.md` §5.

Nas fases do chat (O0, O1), a observabilidade mede fluxo e decisão, não custo. Nenhum número é estimado: cada indicador
declara a fonte.

---

## 5. Fila de bilhetes

- **O que é:** até **3 lotes aprovados**, do **mesmo card e do mesmo branch**, rodam um depois do outro, sem esperar o
  chat entre eles. O primeiro é entregue pelo chat, como sempre; os outros esperam em `bridge-notes\fila\`, um arquivo
  `.md` por bilhete (o texto inteiro, do cabeçalho ao "FIM DO BILHETE"), em ordem pelo nome (`1-…`, `2-…`): no máximo
  2 esperando. Campo `fila` do `bridge.yaml` (no primeiro nível, depois do `revisor`; `true` de fábrica numa
  instalação nova; ausente vale desligado). Sem bilhete esperando, nada muda. Bilhete esperando com o último lote já
  encerrado sem passar pela fila é **"aguardando"**: a fila começa quando o primeiro lote for entregue, e o próximo
  passo do chat não muda. Lote que caiu antes de decidir, com bilhete já esperando durante ele, aparece como parada.
- **Quando segue:** no fim de cada lote, depois do estado final e do placar, a ponte (`tools-bridge\ponte\fila.py`)
  só começa o próximo com tudo certo: lote terminado (não uma continuação), todos os itens do bilhete de volta
  `DONE` (nenhum `DONE_WITH_CONCERNS`), andamento sem item aberto, checagem cruzada sem achado, o tester com
  "passou" e o revisor com "sem correção", nenhum Parar pedido, o `bridge.yaml` que carrega, o próximo bilhete no
  molde, com o mesmo branch, o mesmo primeiro card e outro número de lote, e o git sem mudança fora do que o método
  deixa (placares, revisões e a fila). **Tester ou revisor desligado: a fila não anda.**
- **Parada automática:** qualquer outra coisa **para a fila sozinha**, com o motivo no andamento, no placar e na aba Ao
  vivo; o que não rodou continua esperando, à espera do chat ou do dono. O Parar, em qualquer dos dois modos, para
  também a fila, inclusive no intervalo entre dois lotes (a fila decidindo ou passando): o pedido fica para a fila, que
  o confere antes de cada passo e logo antes de começar o lote; se o lote seguinte já começou, o pedido vai para ele.
- **A passagem:** o texto do próximo bilhete entra no fim do `ponte.md` e o arquivo vai para `bridge-notes\fila\entregues\`
  (nada se apaga) antes de o lote começar: um bilhete nunca se perde nem se repete. O placar do lote que passa fica
  gravado, com a posição na fila, antes de o próximo começar. Se a passagem ou o programa cair no
  meio, **nada recomeça sozinho**: o andamento diz onde ficou, e quem decide é o chat ou o dono.
- **Portões:** cada bilhete da fila tem o sim do dono (bilhete a bilhete, ou o sim dele à fila escrita no plano, com a
  autonomia ligada). **Nada chega à `main` nem a "Entregue" pela fila:** os lotes dela não juntam branch, e o chat
  revisa todos no fim (quando ela termina ou para), do primeiro ao último, um arquivo de revisão por lote; o Portão 3
  segue lote a lote.
- **Antes do chat:** o revisor lê cada entrega no fim do lote; o dono é avisado pelo chat quando a fila termina.
- **Só trilha curta:** o chat só põe na fila lotes da trilha curta; lote da trilha completa nunca entra nela.

- **Origem:** nosso método (degrau "fila de bilhetes" da escada de paralelismo e vazão), com a ideia de parar sozinho com status
  `BLOCKED` vinda do Superpowers (X1).
