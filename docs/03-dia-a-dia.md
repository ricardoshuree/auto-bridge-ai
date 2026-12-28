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

- **Quem faz:** o pedido e os três "sim" são **só pessoa** (com a autonomia ligada, o seu sim à fila de lotes vale
  para o bilhete de cada lote dela, e o da entrega pode ficar com a revisão do chat); o resto é do chat, do Claude Code
  (o desenvolvedor) e, com o tester ligado, de um programa que roda os testes (o tester). **Onde:** chat do
  Project.

O ciclo tem 7 fases e **3 portões**; nos portões, só o dono decide; com a autonomia ligada, o sim dele à fila vale para os bilhetes dela (Portão 2) e a
revisão do chat pode valer como o sim no Portão 3 (`knowledge-bridge\ciclo\ciclo.md`):

| Momento | Quem | O que acontece |
|---|---|---|
| Pedido | Dono | Você descreve o que quer no chat do Project. |
| Especificar | Chat | O chat escreve o DET (ou a ficha curta, num ajuste de 1 lote): requisitos, opções e recomendação. |
| **Portão 1** | Dono | Você aprova o DET. Sem o sim, nenhum bilhete é escrito. |
| Desenhar o lote | Chat | O chat grava o bilhete no fim de `auto-bridge\bridge-notes\ponte.md` e mostra no bloco 🟪. |
| **Portão 2** | Dono | Você aprova o bilhete. Sem o sim, nada é entregue pela ponte. Com a autonomia ligada, o seu sim à fila escrita no plano vale para o bilhete de cada lote dela, dentro do assunto que a fila descreve; o que sair desse assunto espera o seu sim ao bilhete. |
| Executar | Claude Code | O chat entrega pela `<prefixo>entregar`; o Claude Code faz os itens, com commit e push por item, e marca cada um no `andamento.md`. Na mesma resposta da entrega, o chat agenda uma volta à conversa e diz a hora. |
| Bilhete de volta | Claude Code | Gravado no fim do `ponte.md`, no último commit do lote; ao terminar a execução, a ponte grava o placar. O chat volta sozinho, sem você perguntar. |
| Revisar | Chat | O chat lê o bilhete de volta (`<prefixo>bilhete`), o placar (`<prefixo>placar`) e o repositório, mostra a revisão e grava o resultado em `auto-bridge\bridge-notes\revisoes\` (quantas correções obrigatórias e quantas sugestões), que o observa mostra. Gravar não aprova nada. |
| **Portão 3** | Dono, ou a revisão do chat com a autonomia ligada | Você aprova a entrega revisada; com a autonomia ligada (abaixo), a revisão do chat que passa nos cinco critérios vale como o seu sim. Sem o sim, o lote fica em teste. Com o sim, o trabalho do card entra no branch principal no lote seguinte (abaixo). No observa, o Portão 3 fica âmbar quando a revisão gravada não achou correção obrigatória (a vez é sua) e verde quando o card está em "Entregue". |

**O card no quadro.** Todo pedido vira um card do quadro do Backlog.md, e o caminho é sempre card → especificação →
bilhete → entrega. O bilhete cita o seu card na linha `Card: TASK-N`. O card anda pelas colunas assim: **A fazer**
(card novo) → **Especificar** (o chat, ao começar o DET ou a ficha curta) → **Em execução** (o Claude Code, no
primeiro commit do lote) → **Em teste** (o Claude Code, no último commit; aqui entram a revisão do chat e o seu teste)
→ **Entregue** (o chat, só com o seu sim, ou com a revisão dele, com a autonomia ligada). O chat abre cada resposta dizendo a etapa (ex.: `Etapa: Especificar ·
TASK-7`). Num quadro que já tinha as suas colunas, os nomes estão em `kanban.etapas` do `bridge.yaml`. Bilhete sem a
linha `Card` ou com um card que não existe no quadro: as checagens avisam, sem impedir a entrega.

**O branch do card.** Um branch é uma cópia de trabalho do projeto dentro do git: o que se grava nele não muda o
branch principal (o `main`, na maioria dos projetos) até alguém juntar os dois. Cada card é feito no seu branch, que o
bilhete diz na linha `Branch: task-N-tema (sai de main)`. Enquanto o card não é aprovado, o branch principal fica
como estava. Com o card em "Entregue" (o seu sim, ou a revisão do chat com a autonomia ligada), o Claude Code junta o branch do card ao principal no item 1 do lote seguinte
(sem lote à vista, o chat manda um bilhete curto só para isso), rodando os testes de novo antes de gravar. Se der
conflito ou um teste falhar, ele desfaz a junção, para e avisa (guia 05). Um card aberto por vez: o próximo só começa
depois de o anterior ser juntado ou recusado. Card recusado: o código fica no branch dele, e só os registros do método
voltam ao principal. A regra inteira está em `knowledge-bridge\regras\trabalho.md`, seção 3.1.

**O chat volta sozinho.** O Claude Code não consegue chamar o chat. Por isso, na resposta da entrega, o chat agenda
uma volta a esta conversa para daqui a 10 minutos e diz a hora. Na volta, ele consulta o andamento: se o lote ainda
roda, diz em uma linha onde está e agenda outra volta; se terminou, lê o bilhete de volta, confere e responde sem
você perguntar; se parou ou espera você, explica e diz o que você decide. Se ele disser que não consegue agendar,
escreva `terminou` no chat quando o observa mostrar o fim. Com a autonomia desligada, a volta só confere e conta:
nela, o chat não entrega outro lote, não junta branch e não publica, mesmo que você já tenha dito sim; o que depende
de você fica preparado, à espera da sua resposta. A volta não aprova nada: os portões continuam seus.

**A autonomia do chat.** O campo `autonomia` do `bridge.yaml` da cópia decide o que a volta pode fazer. Com `true` (o
valor de uma instalação nova), a revisão do chat vale como o seu "Entregue" quando os cinco critérios passam: itens
DONE sem ressalva; testes sem falha nem erro; mudança lida, cópia rodada e nenhuma correção obrigatória; nada além
do bilhete, e tudo desfeito pelo git; o próximo lote na fila que você aprovou, escrita no plano. Aí o chat grava a
revisão, leva o card a "Entregue" e entrega o próximo lote da fila, com a junção no item 1, e conta o que aprovou,
por quê e o que vale você olhar. Falhando um critério, ou sem fila escrita, ele para e conta. Com `false`, a volta
só confere e conta, como acima. Com os dois valores, ficam com você: a fila, o envio ao GitHub público, o desenho de
tela, nomes novos, o escopo, lote parado ou com erro e o reinício de programa; e o chat nunca aprova pedido de
permissão nem contorna passo barrado. A regra inteira está em `knowledge-bridge\regras\trabalho.md`, seção 9.

**Ligar e desligar a autonomia** (pessoa ou chat, sem lote rodando). Abra `auto-bridge\bridge.yaml` e troque a linha
`autonomia: true` por `autonomia: false` para desligar (para ligar, o contrário). Sem a linha, como numa cópia
instalada antes dela, vale desligada; um valor que não é `true` nem `false` também vale desligada, e o doctor e a
ponte avisam o campo, o valor e o motivo. A mudança vale na consulta seguinte da ponte, sem reiniciar o Claude
Desktop e sem colar de novo as instruções do Project: a ponte devolve o valor em vigor a cada resposta, e o chat
segue esse valor. O `doctor.ps1` mostra numa linha se ela está ligada ou desligada. Se preferir, peça ao chat: ele
troca a linha, com backup, e o commit vai com o lote seguinte.

**O tester.** No lote trabalham três papéis: o **desenvolvedor** (o Claude Code, que programa), o **tester** (um
**programa**, que não gasta modelo: a cada commit com código, roda os testes numa cópia do projeto, fora da pasta dele,
enquanto o desenvolvedor segue) e o **revisor** (outro Claude, numa sessão nova e só de leitura, que revisa a entrega
no fim do lote). Com o tester ligado
(`tester: true` no `bridge.yaml`, o padrão de uma instalação nova), o desenvolvedor roda só os testes do que tocou;
teste que falha vira recado a ele, que corrige antes do item seguinte; e **o lote só fecha com o último commit de
código passando**: com falha, ou sem veredicto, ele fica esperando a sua resposta, com o motivo. O que o tester não
testou nunca aparece como "passou": a faixa do tester, no painel do desenvolvedor da aba Ao vivo, diz quando nada foi
testado. Se o tester não rodar (projeto sem comando de testes, preparo que falhou), o desenvolvedor testa como antes
e diz isso no bilhete de volta. A regra inteira: `knowledge-bridge\regras\trabalho.md`, seção 10.1.

**Ligar e desligar o tester** (pessoa ou chat, sem lote rodando). Troque `tester: true` por `tester: false` no
`auto-bridge\bridge.yaml` (para ligar, o contrário); vale no lote seguinte. Os comandos ficam em `execucao`:
`partes_testes` (um comando por parte; vazia, o `comando_testes`), `partes_juntas` (quantas ao mesmo tempo) e
`preparo_testes` (o comando que prepara a cópia, como instalar as dependências). O `doctor.ps1` mostra numa linha o
valor em vigor, os comandos e as partes juntas, e avisa se sobrou uma cópia de outra execução.

**O revisor.** Com `revisor: true` no `bridge.yaml` (o padrão de uma instalação nova), quando o lote termina, depois
do veredicto do tester, outro Claude lê o bilhete, a mudança do lote e o resultado dos testes, numa sessão nova, sem a
conversa do desenvolvedor e **sem poder gravar nada**, e grava um **parecer**: item a item, o que foi cumprido, as
correções obrigatórias, as sugestões e o que não deu para verificar. Enquanto ele lê, o lote aparece rodando, e o
bloco Revisor da aba Ao vivo mostra o que ele faz. **O parecer é apoio:** não muda o lote nem aprova nada, e a revisão
do chat continua sendo a que vale. Se ele não terminar (erro, Parar, tempo máximo de 20 minutos), o bloco diz "Não
revisou", que nunca quer dizer que está certo. O custo dele aparece à parte do custo do lote, no placar. Para
desligar, troque `revisor: true` por `revisor: false` (vale no lote seguinte); o `doctor.ps1` mostra o valor em vigor.

**A fila de bilhetes.** Com `fila: true` no `bridge.yaml` (o padrão de uma instalação nova), você pode aprovar até 3
lotes do mesmo card de uma vez: o chat entrega o primeiro e guarda os outros em `bridge-notes\fila\` (no máximo 2). No
fim de cada lote, a ponte confere tudo (itens prontos sem ressalva, checagens sem achado, o tester com "passou", o
revisor com "sem correção", nenhum Parar) e só então começa o próximo, sem esperar o chat. Ao primeiro sinal ruim, a
fila **para sozinha**, e o cartão do lote na aba Ao vivo mostra "A fila parou: <motivo>", com quantos bilhetes esperam;
em curso, mostra "Fila: lote 2 de 3 · próximo: …"; com bilhetes guardados antes de o primeiro lote começar, mostra
"N bilhete(s) esperando; a fila começa quando o primeiro lote for entregue". O Parar também para a fila, inclusive
entre um lote e o outro. **Nada chega à `main` pela fila:** quando
ela termina ou para, o chat revisa todos os lotes dela, do primeiro ao último, e só então o seu sim (ou a autonomia)
leva o card a "Entregue". Se algo cair no meio, nada recomeça sozinho: o chat conta onde ficou e você decide. Para
desligar, troque `fila: true` por `fila: false`; o `doctor.ps1` mostra o valor e quantos bilhetes esperam.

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

O observa é uma página local com sete abas: **Ao vivo** (o lote rodando agora: o bloco **Onde estamos**, itens,
relógio com a faixa medida e, por agente, o que está fazendo, a última fala e o passo a passo), **Ciclo** (em que fase está o lote e
os 3 portões), **Terminal** (a conversa corrida do Claude Code, abaixo), **Trilha** (as execuções, as durações medidas e a projeção), **Placar** (o placar de cada lote, com o custo de cada item e o do fechamento), **Backlog** (o quadro do
projeto, só leitura) e **Configurações** (o aviso de custo por lote, o único valor que a página grava). Na
entrega de um bilhete, a ponte já roda o `start.ps1` sozinha e abre a aba Ao vivo; se a página já está aberta, não
abre outra: a aba se destaca (título com o item em curso; no ícone, um olho que pisca e olha para os lados, na cor
do estado; e, se você permitir no botão **Avisar neste navegador**, uma notificação quando o lote espera você, para
ou termina).

**A aba Terminal** mostra o lote como uma conversa corrida, num fundo escuro: o pedido que abriu a sessão, cada fala
inteira do Claude Code e cada ação (comando, leitura, edição, busca, commit), com o resumo do resultado logo embaixo.
Os botões **Desenvolvedor** e **Revisor** trocam de agente. **Seguir o fim** vem ligado e leva a lista junto com as
linhas novas; rolar para cima desliga, para ler com calma, e chegar de novo ao fim liga outra vez. O rodapé diz há quanto
tempo o lote roda e qual é. **O que não mostra:** o conteúdo dos arquivos (de uma leitura, só o nome; de uma edição, o
nome e as linhas mudadas) e a saída inteira dos comandos (só o resumo). **Só leitura:** não há onde digitar, e nada do
que se faz na aba chega ao Claude Code. Um lote de antes desta aba aparece com as falas cortadas, como foram gravadas.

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
- **Onde estamos:** logo abaixo do painel do custo, a aba Ao vivo mostra as 7 etapas do ciclo e os 3 portões, com a
  etapa de agora em destaque e uma linha com **Agora**, **Com quem está** e **Depois** (por exemplo: "o Claude Code
  executa o item 3 de 5, há 6 min" · "Claude Code" · "bilhete de volta"). Atualiza a cada 2 s, como o resto da aba, e
  segue a mesma regra da aba Ciclo. Enquanto o lote roda, a etapa Executar pulsa; se a execução para no meio, ela fica
  vermelha. Com o bilhete de volta e o card em "Entregue" (o chat move com o seu sim, ou com a revisão dele, com a autonomia ligada), o Portão 3 fica verde e a etapa
  de agora passa a ser Fechar a onda. Na etapa Revisar, o resultado gravado pelo chat separa três momentos: **em
  revisão** (azul, o chat ainda revisa), **revisado** (âmbar, sem correção obrigatória: falta o seu aprovado, e o
  Portão 3 fica âmbar) e **com correção** (vermelho: o chat propõe um lote de correção, com o seu sim). Passe o mouse
  numa etapa ou num portão para ver de onde veio a cor. Na etapa **Desenhar o lote**, o mouse mostra o resumo do bilhete
  do chat (o assunto e os itens), e um clique, um toque ou Enter abre o bilhete inteiro, só para leitura; a aba Ciclo faz
  o mesmo. Com o observa aberto para a rede, os outros aparelhos também leem o bilhete. Na aba Placar, o cartão O1
  mostra a versão do plano do lote (a da linha `DET` do bilhete) e o O5, o resultado da revisão.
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
  - **Quando roda:** só ao clicar (abrir a aba não roda nada), uma conferência por vez, com limite de 150 s. Durante,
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
