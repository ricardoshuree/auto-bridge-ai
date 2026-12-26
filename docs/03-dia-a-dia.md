# 03 · O dia a dia: do pedido ao placar

Para quem já tem um projeto ligado ao método (guia `02-primeiro-projeto.md`). Este guia mostra o caminho de todo lote,
como ler o que volta, como abrir o observa e o que nunca fazer com um lote rodando.

## Como ler este guia

Mesmo formato dos guias 01 e 02: cada passo diz **quem faz** ("pessoa ou Claude Code", ou "só pessoa"), **onde**
(PowerShell, chat ou tela do Claude Desktop), o bloco completo, o que esperar, o que fazer se der errado e o próximo
passo. Cada bloco de comando vem com a marca 🟢 logo acima e termina com `#pronto`; os blocos sem a marca são
mensagens para colar no chat.

Os blocos de PowerShell usam as variáveis do guia 02, passo 1. **Num terminal novo, cole antes aquele bloco** (com os
valores do seu projeto). Os nomes de tool usam `<prefixo>` no lugar do prefixo do projeto (ex.: `ponte_mp_`).

## Passo 1 · Do pedido ao placar

- **Quem faz:** o pedido e os três "sim" são **só pessoa**; o resto é do chat e do Claude Code. **Onde:** chat do
  Project.

O ciclo tem 7 fases e **3 portões**; nos portões, só o dono decide (`knowledge-bridge\ciclo\ciclo.md`):

| Momento | Quem | O que acontece |
|---|---|---|
| Pedido | Dono | Você descreve o que quer no chat do Project. |
| Especificar | Chat | O chat escreve o DET (ou a ficha curta, num ajuste de 1 lote): requisitos, opções e recomendação. |
| **Portão 1** | Dono | Você aprova o DET. Sem o sim, nenhum bilhete é escrito. |
| Desenhar o lote | Chat | O chat grava o bilhete no fim de `auto-bridge\bridge-notes\ponte.md` e mostra no bloco 🟪. |
| **Portão 2** | Dono | Você aprova o bilhete. Sem o sim, nada é entregue pela ponte. |
| Executar | Claude Code | O chat entrega pela `<prefixo>entregar`; o Claude Code faz os itens, com commit e push por item, e marca cada um no `andamento.md`. Na mesma resposta da entrega, o chat agenda uma volta à conversa e diz a hora. |
| Bilhete de volta | Claude Code | Gravado no fim do `ponte.md`, no último commit do lote; ao terminar a execução, a ponte grava o placar. O chat volta sozinho, sem você perguntar. |
| Revisar | Chat | O chat lê o bilhete de volta (`<prefixo>bilhete`), o placar (`<prefixo>placar`) e o repositório, e mostra a revisão. |
| **Portão 3** | Dono | Você aprova a entrega revisada. Sem o sim, o lote fica em teste. Com o sim, o trabalho do card entra no branch principal no lote seguinte (abaixo). |

**O card no quadro.** Todo pedido vira um card do quadro do Backlog.md, e o caminho é sempre card → especificação →
bilhete → entrega. O bilhete cita o seu card na linha `Card: TASK-N`. O card anda pelas colunas assim: **A fazer**
(card novo) → **Especificar** (o chat, ao começar o DET ou a ficha curta) → **Em execução** (o Claude Code, no
primeiro commit do lote) → **Em teste** (o Claude Code, no último commit; aqui entram a revisão do chat e o seu teste)
→ **Entregue** (o chat, só com o seu sim). O chat abre cada resposta dizendo a etapa (ex.: `Etapa: Especificar ·
TASK-7`). Num quadro que já tinha as suas colunas, os nomes estão em `kanban.etapas` do `bridge.yaml`. Bilhete sem a
linha `Card` ou com um card que não existe no quadro: as checagens avisam, sem impedir a entrega.

**O branch do card.** Um branch é uma cópia de trabalho do projeto dentro do git: o que se grava nele não muda o
branch principal (o `main`, na maioria dos projetos) até alguém juntar os dois. Cada card é feito no seu branch, que o
bilhete diz na linha `Branch: task-N-tema (sai de main)`. Enquanto o card não é aprovado, o branch principal fica
como estava. Com o seu sim em "Entregue", o Claude Code junta o branch do card ao principal no item 1 do lote seguinte
(sem lote à vista, o chat manda um bilhete curto só para isso), rodando os testes de novo antes de gravar. Se der
conflito ou um teste falhar, ele desfaz a junção, para e avisa (guia 05). Um card aberto por vez: o próximo só começa
depois de o anterior ser juntado ou recusado. Card recusado: o código fica no branch dele, e só os registros do método
voltam ao principal. A regra inteira está em `knowledge-bridge\regras\trabalho.md`, seção 3.1.

**O chat volta sozinho.** O Claude Code não consegue chamar o chat. Por isso, na resposta da entrega, o chat agenda
uma volta a esta conversa para daqui a 10 minutos e diz a hora. Na volta, ele consulta o andamento: se o lote ainda
roda, diz em uma linha onde está e agenda outra volta; se terminou, lê o bilhete de volta, confere e responde sem
você perguntar; se parou ou espera você, explica e diz o que você decide. Se ele disser que não consegue agendar,
escreva `terminou` no chat quando o observa mostrar o fim. A volta só confere e conta: nela, o chat não entrega outro
lote, não junta branch e não publica, mesmo que você já tenha dito sim; o que depende de você fica preparado, à espera
da sua resposta. A volta não aprova nada: os portões continuam seus.

Mensagens prontas para colar no chat, nesta ordem (uma por momento):

```text
Sim, aprovo o DET. Escreva o bilhete do primeiro lote.
```

```text
Sim. Entregue o bilhete pela ponte e me diga o id da execução.
```

```text
Como está o andamento da ponte?
```

```text
O lote terminou: leia o bilhete de volta e o placar e faça a revisão.
```

Sem volta agendada (o chat disse que não consegue agendar), quando o observa mostrar o fim:

```text
terminou
```

- **Se der errado:** a ponte recusa a entrega porque já há uma execução rodando → espere ela terminar (andamento); a
  execução parou no meio → guia 05.
- **O próximo é** o passo 2.

## Passo 2 · Ler o bilhete de volta e o placar

- **Quem faz:** pessoa (o chat lê e resume para você). **Onde:** chat, ou o arquivo `ponte.md`.

O bilhete de volta (cabeçalho `🟪 BILHETE · Claude Code → Claude do chat`) traz, nesta ordem:

- **Status por item**: `DONE`, `DONE_WITH_CONCERNS` (feito, com ressalva escrita), `NEEDS_CONTEXT` (faltou
  informação) ou `BLOCKED` (não deu para fazer), com o arquivo e o commit de cada item.
- **Testes e conferências**, com o resultado medido (número de testes, tempo, saída).
- **Decisões tomadas** sem o chat, para você aprovar; **sugestões**; **perguntas**.
- **Não verificado**: o que não foi possível conferir. Leia sempre esta linha.

O placar (`auto-bridge\bridge-notes\placares\<id>.json`; no chat, `<prefixo>placar`) traz o custo equivalente, os
tokens, os turnos, o tempo e o modelo do lote, um item por commit (arquivos e linhas +/-) e os testes vistos na
execução. O placar fica fora do commit do lote: entra no item 1 do lote seguinte.

- **Custo de cada item e do fechamento:** na aba **Placar** do observa (passo 3), a tabela "O4 · Placar do lote, por
  item" tem a coluna **Custo · % do lote**: quanto custou cada item, do commit anterior até o commit dele, e a parte do
  lote. A linha **Fechamento** é o que veio depois do último item (andamento, suíte, doctor, checagens e bilhete de
  volta): é o peso do método naquele lote. Item + fechamento = o custo final do lote (o do contador). Um commit sem
  número de item (ex.: só o andamento) mostra "—", e o custo dele entra no item seguinte; passe o mouse no "—" para
  ver o motivo. Placar de uma versão antiga do método: "—" em toda a coluna, porque o executor ainda não gravava o custo
  no commit. No arquivo do placar: `itens[].custo_usd` e `lote.custo_fechamento_usd`. A fronteira entre dois itens
  pode variar uns centavos (o custo chega em lotes de segundos); o total não muda.

- **O próximo é** o passo 3.

## Passo 3 · Abrir o observa e a aba Ao vivo

- **Quem faz:** pessoa ou Claude Code. **Onde:** qualquer PowerShell (o `start.ps1` devolve o terminal; o observa
  fica no ar sozinho, sem janela, mesmo com o terminal fechado) e o navegador.

O observa é uma página local com seis abas: **Ao vivo** (o lote rodando agora: itens, relógio com a
faixa medida e, por agente, o que está fazendo, a última fala e o passo a passo), **Ciclo** (em que fase está o lote e
os 3 portões), **Trilha** (as execuções, as durações medidas e a projeção), **Placar** (o placar de cada lote, com o custo de cada item e o do fechamento), **Backlog** (o quadro do
projeto, só leitura) e **Configurações** (o aviso de custo por lote, o único valor que a página grava). Na
entrega de um bilhete, a ponte já roda o `start.ps1` sozinha e abre a aba Ao vivo; se a página já está aberta, não
abre outra: a aba se destaca (título com o item em curso; no ícone, um olho que pisca e olha para os lados, na cor
do estado; e, se você permitir no botão **Avisar neste navegador**, uma notificação quando o lote espera você, para
ou termina).

**De onde vem `$projeto`:** é a pasta do projeto, definida no bloco do guia 02, passo 1. Num terminal novo, cole
aquele bloco antes; ou troque `(Join-Path $projeto 'auto-bridge')` pelo caminho da cópia (ex.:
`cd C:\project-claude\meu-projeto\auto-bridge`). No próprio modelo do auto-bridge, a pasta é a raiz dele (`cd $modelo`).

Neste computador:

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
#pronto
```

- **O que esperar:** `Subiu o observa · <projeto> (pid N, porta P).` e `neste computador: http://127.0.0.1:P/`, e uma
  linha sobre o navegador. Se já estava no ar: `O observa já está no ar … não subi outro.`
- **A linha do navegador:**
  - `navegador: abri http://127.0.0.1:P/` → abriu a aba Ao vivo.
  - `navegador: não abri (a página pediu dados há N s: já está aberta; a aba se destaca sozinha)` → uma aba da página
    já está aberta neste computador (pediu dados nos últimos 90 s); procure-a no navegador.
  - `navegador: não abri (--sem-navegador)` → foi pedido assim.
  - `navegador: não consegui abrir (…)` → abra à mão o endereço da linha.
- **"Página vista há N s"** (no `start.ps1 status`): há quantos segundos uma aba deste computador pediu dados ao observa
  (a página aberta pede a cada 2 s). `nunca` → nenhuma aba aberta desde que o observa subiu. Acima de 90 s, o
  `start.ps1` volta a abrir o navegador.
- **Conferir pela rota de saúde** (sem navegador; troque 8701 pela porta do `bridge.yaml`, se for outra):

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
$porta = 8701
Invoke-RestMethod "http://127.0.0.1:$porta/api/saude"
#pronto
```

- **O que esperar:** `app: observa`, o `projeto`, o `pid`, a `porta`, `rede` (`True` ou `False`) e
  `pagina_vista_ha_s` (o mesmo "página vista há N s"; vazio = nunca). Sem resposta → o observa não está no ar nessa
  porta: rode o `start.ps1`.
- **A porta:** `execucao.porta_observa` do `bridge.yaml`; `null` ou ausente → 8701. Com dois projetos no ar ao mesmo
  tempo, ponha uma porta por projeto (ex.: 8702) no `bridge.yaml` de cada um.
- **Ver, parar e ler o log:**

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 status
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 logs -n 80
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 stop
#pronto
```

- **Na rede (celular ou outro computador da mesma rede):** ⚠️ **quem estiver na mesma rede vê a tela** (só leitura,
  sem senha: de outro aparelho, a aba Configurações mostra os valores sem os botões). O `start.ps1` mostra os endereços pelo nome e pelo IP e lê o firewall; se não houver regra para a porta,
  mostra o comando de administrador para você decidir (ele nunca altera o firewall).

Na rede:

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 restart --rede
#pronto
```

- **Se der errado:** porta ocupada por outro programa ou pelo observa de outro projeto → a mensagem diz o dono, e nada
  é encerrado; página que não abre ou outro computador que não alcança → guia 05. Todos os comandos:
  `python ajuda.py start`.
- **A janela do PowerShell** (`acompanhar.ps1`) virou opção: a ponte só a abre com `janela=true` na entrega. Quem
  pede é você, **ao chat**, na hora de aprovar a entrega (o chat passa `janela=true` para a `<prefixo>entregar`):

```text
Sim. Entregue o bilhete pela ponte com janela=true e me diga o id da execução.
```
- **Acompanhar o custo:** no alto da aba Ao vivo, preso ao rolar, fica o painel do lote: o **custo até agora**
  (equivalente, em dólares), o tempo rodando, quantas **respostas do modelo** já vieram e a hora da última. O custo
  sobe a cada resposta do modelo, subagentes incluídos; a linha do trilho é o **aviso** do `bridge.yaml`. A borda do
  painel é sempre âmbar; ao passar do aviso, o fundo também fica âmbar, aparece a mensagem, o título da aba muda e,
  se você permitiu no botão **Avisar neste navegador**, chega uma notificação (uma vez por lote). **O lote continua:** sem a parada automática (abaixo), nada para sozinho por custo; quem decide é você.
  - **O que sai do computador:** nada. O Claude Code manda os eventos da telemetria para um endereço local
    (`127.0.0.1`), que só o executor deste lote ouve, com um segredo no caminho. Dele, o contador lê só o custo de cada
    resposta do modelo; outros eventos que chegam ali (alguns trazem texto) são descartados sem leitura, e nenhum texto
    é guardado. A soma fica no `custo.json`, na pasta da execução (fora do git).
  - **No fim:** o painel mostra o custo final e a conferência com o custo final do Agent SDK. Diferença de zero →
    "Conferido"; outra diferença aparece com o valor (ela nunca é corrigida à mão). Sem número, o painel mostra "—"
    com o motivo (guia 05).
- **Parar o lote:** o botão **Parar** do painel, só **neste computador** (de outro aparelho, o painel mostra o custo
  sem o botão). Ele pergunta como parar:
  - **No fim do item atual (recomendado):** o Claude Code termina o item em curso, com testes, commit e push, escreve o
    bilhete de volta parcial e encerra. Nada se perde; o custo ainda sobe até lá. O recado chega a ele no retorno da
    próxima ferramenta (um comando, uma leitura): o painel diz "Esperando a próxima ferramenta" e depois "Recado
    entregue". Enquanto isso, **Parar agora** continua disponível.
  - **Agora:** interrompe na hora. Os itens prontos já estão no git; o item em curso fica pela metade.
  - **Continuar depois:** no chat, peça para continuar o lote (o chat usa a `<prefixo>responder`, na **mesma**
    sessão); o lote segue do primeiro item sem `[x]` do `andamento.md`.
- **Parada automática (opcional):** nasce **desligada**. Ligada na aba Configurações, com um limite em dólares, ela
  faz sozinha o mesmo que o botão **Parar** › **No fim do item atual** quando o custo do lote chega no limite: o
  Claude Code termina o item em curso, grava no git, escreve o bilhete de volta parcial e para. O lote nunca é
  cortado no meio, então o custo final passa um pouco do limite. O recado chega na próxima ferramenta; se o limite
  chega logo depois de um item terminar, ele para no fim do item seguinte. Se o item em curso é o último, o lote
  termina completo.
  - **No painel:** uma segunda marca no trilho, "parada US$ X"; ao chegar, a faixa "Chegou ao limite de US$ X às
    HH:MM", com **Parar agora** à mão; no fim, "Parado pelo limite de US$ X, no fim do item k", com o que falta.
  - **O limite conta o custo desta execução.** Continuar um lote parado pelo limite é decisão sua, no chat (a
    `<prefixo>responder`): a conta recomeça na continuação.
  - **Contador sem número** (a telemetria não chega, por exemplo): o painel diz "A parada automática não vai
    funcionar neste lote", com o motivo, e o lote segue; quem para é você (guia 05).
  - **Você já pediu para parar:** vale o seu pedido; o limite não manda outro recado.
- **A aba Backlog** mostra o quadro do Backlog.md do projeto (o de `kanban.pasta` do `bridge.yaml`), com o nome do
  projeto no título ("<projeto> · Backlog", também na aba do navegador): as colunas na ordem do quadro (coluna que o
  quadro não declara vai para o fim, marcada "fora das colunas do quadro"), a busca por número e título e, em cada
  card, o número, a prioridade e os testes automáticos do último lote que o cita (✓ ou ✗). Clique num card (ou Tab e
  Enter; Esc fecha) para ver a especificação (a linha DET do bilhete), o bilhete e os itens, o **custo medido** e os
  testes, e a descrição como está no arquivo.
  - **Custo do card:** a soma dos itens que o citam (`· card: TASK-N` no título do item); com um card só no bilhete e
    nenhum item citando card, o custo do lote inteiro; fora disso, "—" com o motivo. Nada é estimado.
  - **Só leitura:** a aba nunca muda um card. Para mover à mão, use a página do Backlog.md (`backlog browser`, na pasta
    de cima do quadro). Card que não dá para ler aparece numa lista com o erro; os outros seguem.
  - **Sem quadro:** a aba diz que o projeto não tem quadro e como pedir um no chat.
- **A aba Configurações** muda dois valores do `bridge.yaml` sem abrir o arquivo: o **aviso** (`custo.teto_lote_usd`:
  o painel avisa ao passar, e o placar marca), que pode ser desligado, e a **parada automática**
  (`custo.parada_lote_usd`): ao lado do rótulo, o combo "desligado" e "ligado"; ligado, aparece o campo do limite,
  vazio até você digitar. Parada igual ou abaixo do aviso: a aba diz, mas deixa salvar. O gráfico mostra a linha da
  parada e quantos lotes já medidos chegariam nela (barras em vermelho). Os demais campos aparecem só para consulta,
  com o motivo.
  - **Quem pode salvar:** só quem abre a página **neste computador** (o endereço `http://127.0.0.1:P/`). De outro
    aparelho, os botões não aparecem, e o observa recusa a gravação.
  - **Quando a mudança vale:** a partir da **próxima entrega**. O lote que está rodando segue com os limites do
    começo dele (a faixa no alto da aba diz quais).
  - **O que é gravado:** só as linhas do aviso e da parada no `bridge.yaml` (a que faltar entra no fim da seção
    `custo:`; comentários, ordem e fim de linha ficam), com backup em
    `x_backup\observa\`. Se o arquivo mudou depois que a página o leu, nada é gravado: a aba pede para recarregar.
  - **O commit:** o `bridge.yaml` mudado fica sem commit até o **lote seguinte**, que o leva junto com os outros
    pendentes (avise o chat no pedido do lote: "o bridge.yaml mudou pela aba Configurações").
- **Conferir instalação**, no fim da aba Configurações: o botão **Conferir agora** roda o `doctor.ps1` deste
  auto-bridge, sem janela, e mostra o mesmo resultado do terminal. Só lê: não corrige nada e não gasta modelo.
  - **O que aparece:** o resumo "N certos · N atenção · N problema", com a hora; primeiro os problemas e as atenções,
    cada um com **O que fazer** e o botão **Copiar** quando a ação é um comando; os certos ficam embaixo, recolhidos.
  - **Quando roda:** só ao clicar (abrir a aba não roda nada), uma conferência por vez, com limite de 90 s. Durante,
    o botão fica parado e diz "Conferindo…". Sem resposta no limite, a aba mostra o erro e diz como rodar no terminal.
  - **De outro aparelho:** o botão não aparece, com o motivo; a conferência só roda no computador do observa.
- **O próximo é** o passo 4.

## Passo 4 · Backup

- **Quem faz:** quem grava o arquivo (o chat, o Claude Code ou o iniciar).

Antes de alterar um arquivo que já existe, faz-se backup em **um lugar só**: `auto-bridge\x_backup\`, nunca na raiz
do projeto, com uma subpasta por quem gravou: `chat\`, `claude-code\` e `iniciar\`. A pasta fica fora do git (linha
`x_backup/` do `.gitignore`) e sai junto com a pasta do método. Nada se apaga: o aposentado vai para `z_quarentena\`
(`knowledge-bridge\regras\trabalho.md`, seção 2).

- **O próximo é** o passo 5.

## Passo 5 · Handoff, quando a sessão fica longa

- **Quem faz:** o chat propõe; o dono decide. **Onde:** chat.

Numa conversa longa, o chat começa a perder detalhe. Ao notar isso, ele avisa e propõe um **handoff**: um texto com o
estado real (git, `andamento.md`, último bilhete), as decisões, as pendências e o próximo passo, no modelo
`knowledge-bridge\modelos\handoff.md`. Você abre um chat novo **no mesmo Project**, liga a mesma pasta (Add folder) e
cola o handoff. Mensagem para pedir:

```text
A conversa ficou longa: escreva o handoff para um chat novo, no modelo de handoff do método.
```

- **O próximo é** o passo 6.

## Passo 6 · O que nunca fazer com um lote rodando

- **Não reiniciar nem atualizar o Claude Desktop.** O reinício derruba a execução, e a sessão antiga não volta
  (lição L-07). Antes de qualquer reinício, confira as pontes de todos os projetos (guia 02, passo 8a).
- **Não gravar no repositório do projeto**: nem você, nem o chat. Um de cada vez: enquanto o Claude Code trabalha, o
  chat só lê (`knowledge-bridge\regras\trabalho.md`, seção 3).
- **Não trabalhar no mesmo branch em outra máquina.** Uma máquina por vez; a outra faz `git pull` antes de começar.
- **Não entregar outro bilhete** no mesmo projeto: a ponte recusa enquanto houver um rodando.
- Para interromper de propósito, peça ao chat a `<prefixo>parar`: ela devolve o último item feito e o primeiro sem
  `[x]`.

- **Mudou o `bridge.yaml` da cópia** (o comando de testes, as regras do domínio, o nome)? As instruções acompanham com
  o `iniciar.py --regerar`, na pasta da cópia (guia 04, passo 5); se o `soul.md` mudar, cole de novo as Instruções do
  Project.

- **O próximo é** o guia `04-atualizar-o-metodo.md`, quando houver versão nova do método, ou o guia
  `05-problemas-comuns.md`, quando algo der errado ou para tirar o método do projeto (um comando, `uninstall.ps1`).
