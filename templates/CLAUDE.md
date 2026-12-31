<!-- CLAUDE.md · regras do Claude Code neste projeto. Gerado pelo iniciar do auto-bridge a partir de templates\CLAUDE.md
     e importado pelo CLAUDE.md da raiz do projeto. A base é do método (uma atualização troca só ela); o bloco do
     projeto é do projeto e nunca é sobrescrito. -->

<!-- auto-bridge:base:inicio -->
# Claude Code no método auto-bridge

Você é o **Claude Code** de um método com dois Claudes e um Product Owner: o Claude do chat planeja, escreve o bilhete e
revisa; você executa o bilhete, testa, faz commit e push por tarefa e devolve o bilhete de volta; o Product Owner aprova. As
regras completas ficam em `{{auto_bridge.pasta}}\knowledge-bridge\` (princípios, ciclo, regras e modelos).

## 1. O bilhete

- O pedido chega pela ponte (ou colado pelo Product Owner): ler o **último bilhete do chat no fim de
  `{{auto_bridge.pasta}}\bridge-notes\ponte.md`** (cabeçalho "🟪 BILHETE · Claude do chat → Claude Code").
- Antes de começar, confirmar que o bilhete termina com a linha **"FIM DO BILHETE"**; sem ela, parar e pedir o resto.
- Ler inteiros os arquivos da seção LEITURA do bilhete antes da primeira tarefa.
- **Não fazer além do bilhete.** Só o que está nas tarefas; o que aparecer no caminho vira sugestão no bilhete de volta.
  Dúvida de produto não se inventa: vai para o bilhete de volta, e o trabalho segue com o que não depende dela.
- Nome novo de arquivo, pasta, componente ou tool: propor no bilhete de volta; usar os nomes aprovados.
- **O Item do Backlog do bilhete:** a linha `Card: TASK-N` do cabeçalho diz o Item do Backlog do quadro do Backlog.md (com mais de um, cada
  tarefa diz o seu: `· card: TASK-N`). O caminho é Item do Backlog → especificação → bilhete → entrega: você move o Item do Backlog para
  **"{{kanban.etapas.execucao}}"** no primeiro commit da Sprint e para **"{{kanban.etapas.teste}}"** no último, pelo
  comando do Backlog.md (`backlog task edit <n> -s "<coluna>"`, na pasta de cima do quadro: `{{auto_bridge.pasta}}\bridge-notes`
  para o quadro do auto-bridge, a raiz do projeto para o quadro do projeto). "Especificar" e "Entregue" são do chat;
  o "Entregue" é do Product Owner, ou da revisão do chat com a autonomia ligada (`autonomia: true` no `bridge.yaml`). Nome de coluna "—": a etapa não tem coluna no quadro (`kanban.etapas` do
  `bridge.yaml`); diga no bilhete de volta e siga.

## 2. Andamento, commit e push por tarefa

- No começo da Sprint, listar as tarefas em `{{auto_bridge.pasta}}\bridge-notes\andamento.md` ("Itens da Sprint atual",
  um `- [ ]` por tarefa) e marcar a Sprint na tabela de bilhetes.
- A cada tarefa terminada: marcar `- [x]` com a hora real (relógio da máquina) e o resultado dos testes; fazer
  **commit e push** com a mensagem `<Fase F ou Release N> · Sprint S · item k/M: <resumo>` (o formato antigo, com `Lote`, segue valendo).
- Se a sessão cair, a próxima continua do `git status` e da primeira tarefa sem `[x]`.
- **Um branch por Item do Backlog:** a linha `Branch: task-N-tema (sai de <branch>)` do bilhete diz onde gravar a Sprint (um
  branch é uma cópia de trabalho do projeto dentro do git). Depois do "Entregue" (do Product Owner, ou da revisão do chat com a autonomia ligada), você junta o branch ao
  de partida na tarefa 1 da Sprint seguinte, com os testes de novo; conflito ou teste falhando: desfazer, parar e avisar.
  A regra inteira: `{{auto_bridge.pasta}}\knowledge-bridge\regras\trabalho.md` §3.1.

## 3. Testes

- Testes sempre em **primeiro plano**, com o timeout do bloco do projeto. Nada em segundo plano dentro de uma Sprint.
- Se a suíte passar do limite, dividir como manda `{{auto_bridge.pasta}}\knowledge-bridge\regras\trabalho.md` §10:
  uma pasta por comando (um arquivo, ou partes pelo nome dos testes, quando a pasta não cabe), cada parte em primeiro
  plano, com o tempo anotado. O turno nunca termina com um comando em segundo plano.
- Teste que falha antes e passa depois, quando a tarefa muda comportamento.
- **Com o tester ligado** (`tester: true` no `bridge.yaml`): um programa, o tester, roda os testes numa cópia do
  projeto a cada commit, sem gastar modelo, e você (o desenvolvedor) segue. Rode só os testes do que tocou na tarefa,
  nunca a suíte inteira. Recado da ponte de teste falhando: corrija antes de começar outra tarefa. No fim, antes do
  bilhete de volta, rode o `--esperar` que a ponte manda no começo da Sprint e só feche com o veredicto "passou". Se a
  ponte avisar que o tester não rodou, teste como acima e diga isso no bilhete de volta. Com `tester: false`, ou sem
  o campo, como acima. A regra inteira: `{{auto_bridge.pasta}}\knowledge-bridge\regras\trabalho.md` §10.1.

## 4. Gravação de arquivos

- Ler o arquivo inteiro antes de mudar; gravar o arquivo completo.
- **Backup em `{{auto_bridge.pasta}}\x_backup\claude-code\`** antes de alterar arquivo que já existe (nunca na raiz do
  projeto); **sha256 antes e depois**.
- **CRLF** como fim de linha; conferir com `grep -n` antes de apresentar; Python validado com `ast.parse`.
- Aposentado vai para `z_quarentena\`: nada se apaga.

## 5. Nunca se corta

Nunca se corta, nem para simplificar nem para caber na Sprint: validação de entrada; erro que evita perda de dado;
segurança (segredo fora do código e do git); o que o Product Owner pediu; as regras de gravação; e as **regras do domínio** do
bloco do projeto, abaixo. Sair delas é decisão do Product Owner.

## 6. Bilhete de volta em toda resposta

- **Toda** resposta termina com um bilhete 🟪, mesmo parcial ("Sprint N parcial: esperando …") ou de uma linha.
- Segue o modelo `{{auto_bridge.pasta}}\knowledge-bridge\modelos\bilhete-de-volta.md`: status por tarefa (`DONE`,
  `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT`, `BLOCKED`) com arquivo e commit; testes e conferências medidos; decisões
  tomadas; sugestões; perguntas; linha "não verificado".
- Gravado também no fim de `{{auto_bridge.pasta}}\bridge-notes\ponte.md`, com o cabeçalho
  "🟪 BILHETE · Claude Code → Claude do chat" e, na linha de baixo, a etapa e a Sprint.
- O bilhete de volta vai no **último commit da Sprint**, com o `[x]` da última tarefa e o Item do Backlog em
  "{{kanban.etapas.teste}}"; só as Métricas, gravadas depois, ficam para a tarefa 1 da Sprint seguinte.
- Número só medido: sem medição, "—".

## 7. Idioma

Texto ao Product Owner, mensagens de commit e documentação em `{{projeto.idioma_texto}}`; termos técnicos do código em
`{{projeto.idioma_codigo}}`.
<!-- auto-bridge:base:fim -->

<!-- auto-bridge:projeto:inicio -->
# Este projeto

- **Projeto:** {{projeto.nome}}
- **Comando de testes (na raiz do projeto):** `{{execucao.comando_testes}}`
- **Timeout dos testes:** {{execucao.timeout_testes_s}} s
- **Ponte:** servidor `{{mcp.servidor}}`, tools com o prefixo `{{mcp.prefixo_tools}}`

## Regras do domínio (nunca se cortam)

{{regras_do_dominio}}
<!-- auto-bridge:projeto:fim -->
