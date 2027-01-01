# 03 · O dia a dia: do pedido às Métricas

Para quem já tem um projeto ligado ao método (guia `02-primeiro-projeto.md`). Este guia mostra o caminho de toda Sprint,
como ler o que volta, como abrir o observa e o que nunca fazer com uma Sprint rodando.

## Como ler este guia

Mesmo formato dos guias 01 e 02: cada passo diz **quem faz** ("pessoa ou Claude Code", ou "só pessoa"), **onde**
(PowerShell, chat ou tela do Claude Desktop), o bloco completo, o que esperar, o que fazer se der errado e o próximo
passo. Cada bloco de comando vem com a marca 🟢 logo acima e termina com `#pronto`; os blocos sem a marca são
mensagens para colar no chat.

Os blocos de PowerShell usam as variáveis do guia 02, passo 1. **Num terminal novo, cole antes aquele bloco** (com os
valores do seu projeto). Os nomes de tool usam `<prefixo>` no lugar do prefixo do projeto (ex.: `ponte_mp_`).

## Passo 1 · Do pedido às Métricas

- **Quem faz:** o pedido e os três "sim" são **só pessoa** (com a autonomia ligada, o seu sim à fila de Sprints vale
  para o bilhete de cada Sprint dela, e o da entrega pode ficar com a revisão do chat); o resto é do chat, do Claude Code
  (o desenvolvedor) e, com o tester ligado, de um programa que roda os testes (o tester). **Onde:** chat do
  Project.

O ciclo tem 7 etapas e **3 Gates**; nos Gates, só o Product Owner decide; com a autonomia ligada, o sim dele à fila vale para os bilhetes dela (Gate 2) e a
revisão do chat pode valer como o sim no Gate 3 (`knowledge-bridge\ciclo\ciclo.md`):

| Momento | Quem | O que acontece |
|---|---|---|
| Pedido | Product Owner | Você descreve o que quer no chat do Project. |
| Refinamento | Chat | O chat escreve o DET (ou a ficha curta, num ajuste de 1 Sprint): requisitos, opções e recomendação. |
| **Gate 1** | Product Owner | Você aprova o DET. Sem o sim, nenhum bilhete é escrito. |
| Sprint Planning | Chat | O chat grava o bilhete no fim de `auto-bridge\bridge-notes\ponte.md` e mostra no bloco 🟪. |
| **Gate 2** | Product Owner | Você aprova o bilhete. Sem o sim, nada é entregue pela ponte. Com a autonomia ligada, o seu sim à fila escrita no plano vale para o bilhete de cada Sprint dela, dentro do assunto que a fila descreve; o que sair desse assunto espera o seu sim ao bilhete. |
| Sprint | Claude Code | O chat entrega pela `<prefixo>entregar`; o Claude Code faz as tarefas, com commit e push por tarefa, e marca cada um no `andamento.md`. Na mesma resposta da entrega, o chat agenda uma volta à conversa e diz a hora. |
| Incremento | Claude Code | Gravado no fim do `ponte.md`, no último commit da Sprint; ao terminar a execução, a ponte grava as Métricas. O chat volta sozinho, sem você perguntar. |
| Sprint Review | Chat | O chat lê o bilhete de volta (`<prefixo>bilhete`), as Métricas (`<prefixo>placar`) e o repositório, mostra a revisão e grava o resultado em `auto-bridge\bridge-notes\revisoes\` (quantas correções obrigatórias e quantas sugestões), que o observa mostra. Gravar não aprova nada. |
| **Gate 3** | Product Owner, ou a revisão do chat com a autonomia ligada | Você aprova a entrega revisada; com a autonomia ligada (abaixo), a revisão do chat que passa nos cinco critérios vale como o seu sim. Sem o sim, a Sprint fica em teste. Com o sim, o trabalho do Item do Backlog entra no branch principal na Sprint seguinte (abaixo). No observa, o Gate 3 fica âmbar quando a revisão gravada não achou correção obrigatória (a vez é sua) e verde quando o Item do Backlog está em "Entregue". |

**O Item do Backlog no quadro.** Todo pedido vira um Item do Backlog do quadro do Backlog.md, e o caminho é sempre Item do Backlog → especificação →
bilhete → entrega. O bilhete cita o seu Item do Backlog na linha `Card: TASK-N`. O Item do Backlog anda pelas colunas assim: **A fazer**
(Item do Backlog novo) → **Especificar** (o chat, ao começar o DET ou a ficha curta) → **Em execução** (o Claude Code, no
primeiro commit da Sprint) → **Em teste** (o Claude Code, no último commit; aqui entram a revisão do chat e o seu teste)
→ **Entregue** (o chat, só com o seu sim, ou com a revisão dele, com a autonomia ligada). O chat abre cada resposta dizendo a etapa (ex.: `Etapa: Especificar ·
TASK-7`). Num quadro que já tinha as suas colunas, os nomes estão em `kanban.etapas` do `bridge.yaml`. Bilhete sem a
linha `Card` ou com um Item do Backlog que não existe no quadro: as checagens avisam, sem impedir a entrega.

**O branch do Item do Backlog.** Um branch é uma cópia de trabalho do projeto dentro do git: o que se grava nele não muda o
branch principal (o `main`, na maioria dos projetos) até alguém juntar os dois. Cada Item do Backlog é feito no seu branch, que o
bilhete diz na linha `Branch: task-N-tema (sai de main)`. Enquanto o Item do Backlog não é aprovado, o branch principal fica
como estava. Com o Item do Backlog em "Entregue" (o seu sim, ou a revisão do chat com a autonomia ligada), o Claude Code junta o branch do Item do Backlog ao principal na tarefa 1 da Sprint seguinte
(sem Sprint à vista, o chat manda um bilhete curto só para isso), rodando os testes de novo antes de gravar. Se der
conflito ou um teste falhar, ele desfaz a junção, para e avisa (guia 05). Um Item do Backlog aberto por vez: o próximo só começa
depois de o anterior ser juntado ou recusado. Item do Backlog recusado: o código fica no branch dele, e só os registros do método
voltam ao principal. A regra inteira está em `knowledge-bridge\regras\trabalho.md`, seção 3.1.

**O chat volta sozinho.** O Claude Code não consegue chamar o chat. Por isso, na resposta da entrega, o chat agenda
uma volta a esta conversa para daqui a 10 minutos e diz a hora. Na volta, ele consulta o andamento: se a Sprint ainda
roda, diz em uma linha onde está e agenda outra volta; se terminou, lê o bilhete de volta, confere e responde sem
você perguntar; se parou ou espera você, explica e diz o que você decide. Se ele disser que não consegue agendar,
escreva `terminou` no chat quando o observa mostrar o fim. Com a autonomia desligada, a volta só confere e conta:
nela, o chat não entrega outra Sprint, não junta branch e não publica, mesmo que você já tenha dito sim; o que depende
de você fica preparado, à espera da sua resposta. A volta não aprova nada: os Gates continuam seus.

**A autonomia do chat.** O campo `autonomia` do `bridge.yaml` da cópia decide o que a volta pode fazer. Com `true` (o
valor de uma instalação nova), a revisão do chat vale como o seu "Entregue" quando os cinco critérios passam: tarefas
DONE sem ressalva; testes sem falha nem erro; mudança lida, cópia rodada e nenhuma correção obrigatória; nada além
do bilhete, e tudo desfeito pelo git; a próxima Sprint na fila que você aprovou, escrita no plano. Aí o chat grava a
revisão, leva o Item do Backlog a "Entregue" e entrega a próxima Sprint da fila, com a junção na tarefa 1, e conta o que aprovou,
por quê e o que vale você olhar. Falhando um critério, ou sem fila escrita, ele para e conta. Com `false`, a volta
só confere e conta, como acima. Com os dois valores, ficam com você: a fila, o envio ao GitHub público, o desenho de
tela, nomes novos, o escopo, Sprint parada ou com erro e o reinício de programa; e o chat nunca aprova pedido de
permissão nem contorna passo barrado. A regra inteira está em `knowledge-bridge\regras\trabalho.md`, seção 9.

**Ligar e desligar a autonomia** (pessoa ou chat, sem Sprint rodando). Abra `auto-bridge\bridge.yaml` e troque a linha
`autonomia: true` por `autonomia: false` para desligar (para ligar, o contrário). Sem a linha, como numa cópia
instalada antes dela, vale desligada; um valor que não é `true` nem `false` também vale desligada, e o doctor e a
ponte avisam o campo, o valor e o motivo. A mudança vale na consulta seguinte da ponte, sem reiniciar o Claude
Desktop e sem colar de novo as instruções do Project: a ponte devolve o valor em vigor a cada resposta, e o chat
segue esse valor. O `doctor.ps1` mostra numa linha se ela está ligada ou desligada. Se preferir, peça ao chat: ele
troca a linha, com backup, e o commit vai com a Sprint seguinte.

**O tester.** Na Sprint trabalham três papéis: o **desenvolvedor** (o Claude Code, que programa), o **tester** (um
**programa**, que não gasta modelo: a cada commit com código, roda os testes numa cópia do projeto, fora da pasta dele,
enquanto o desenvolvedor segue) e o **revisor** (outro Claude, numa sessão nova e só de leitura, que revisa a entrega
no fim da Sprint). Com o tester ligado
(`tester: true` no `bridge.yaml`, o padrão de uma instalação nova), o desenvolvedor roda só os testes do que tocou;
teste que falha vira recado a ele, que corrige antes da tarefa seguinte; e **a Sprint só fecha com o último commit de
código passando**: com falha, ou sem veredicto, ele fica esperando a sua resposta, com o motivo. O que o tester não
testou nunca aparece como "passou": a faixa do tester, no painel do desenvolvedor da aba Ao vivo, diz quando nada foi
testado. Se o tester não rodar (projeto sem comando de testes, preparo que falhou), o desenvolvedor testa como antes
e diz isso no bilhete de volta. A regra inteira: `knowledge-bridge\regras\trabalho.md`, seção 10.1.

**Ligar e desligar o tester** (pessoa ou chat, sem Sprint rodando). Troque `tester: true` por `tester: false` no
`auto-bridge\bridge.yaml` (para ligar, o contrário); vale na Sprint seguinte. Os comandos ficam em `execucao`:
`partes_testes` (um comando por parte; vazia, o `comando_testes`), `partes_juntas` (quantas ao mesmo tempo) e
`preparo_testes` (o comando que prepara a cópia, como instalar as dependências). O `doctor.ps1` mostra numa linha o
valor em vigor, os comandos e as partes juntas, e avisa se sobrou uma cópia de outra execução.

**O tester mais econômico** (opcional; quem não liga nada tem o tester de sempre). Com a suíte inteira a cada commit,
uma Sprint de muitos commits gasta muito tempo de máquina. Três campos de `execucao` mudam **quando** se testa, nunca
**o que** se testa: nenhuma Sprint fecha sem a suíte inteira passar no último commit de código.

- `suite_completa: no_fim`: a cada commit, só as partes rápidas; a suíte inteira roda quando o desenvolvedor pede e,
  sempre, no último commit de código, antes de a Sprint fechar. Só ela dá o "passou" que fecha. Uma parte que passa do
  tempo limite roda mais uma vez, sozinha e com o dobro do limite, antes de contar como falha (por tempo, dita assim).
  Código igual ao de um commit que já passou na suíte inteira (uma junção, por exemplo) aproveita o resultado, e a
  tela diz de onde ele veio.
- `partes_rapidas`: as partes que rodam a cada commit, escritas igual às de `partes_testes`.
- `pastas_de_registro`: pastas que são só registro (um plano, rascunhos), além do `bridge-notes`: commit só nelas não
  se testa. Nunca ponha aqui uma pasta que um teste lê. O tester recusa, com aviso, a pasta que uma parte dos
  testes cita e a que fica dentro de uma pasta que eles rodam (`tests/unit` com `pytest tests`). Se uma parte não
  diz pasta nenhuma (`pytest`, `npm test`, um script), não dá para saber o que ela lê: a pasta vale, com um aviso no
  doctor e no começo da Sprint. A raiz, escrita de qualquer jeito (`pytest .`, `pytest .\`, `go test ./...`,
  `pytest **/test_*.py`), roda o projeto inteiro: nenhuma pasta vale. Uma variável, um caminho absoluto ou `..`
  (`$PWD`, `C:\projeto`) podem ser o projeto inteiro: contam como parte que não diz pasta, com o aviso.

Passo a passo, para um projeto que já usa o método (sem Sprint rodando):

1. **Meça.** Abra o `tester.json` da última Sprint com o tester ligado (`auto-bridge\bridge-notes\execucoes\<a
   execução>\tester.json`): cada parte tem `duracao_s`. Uma Sprint de verdade já basta; prefira uma em que a suíte
   inteira passou.
2. **Escolha as partes rápidas.** As de poucos segundos, que pegam o erro mais comum do projeto (a lógica, os
   textos), e nenhuma que abra navegador, instale coisas ou espere a rede. Uma regra simples: as que levam até cerca de
   1/40 do tempo limite (`timeout_testes_s`). Some as durações delas: é o tempo de cada commit no modo novo.
3. **Escreva no `bridge.yaml`**, em `execucao`, logo depois de `timeout_testes_s` (o modelo traz as três linhas
   comentadas, com o valor de fábrica):

   ```yaml
     suite_completa: no_fim
     partes_rapidas:
       - 'uv run pytest tests/logica -q'      # copie o comando igual ao de partes_testes
     pastas_de_registro:
       - 'docs/plano'                          # só se nenhum teste lê esta pasta
   ```

4. **Confira.** Rode o `doctor.ps1`: a linha do tester diz `suite_completa: no_fim` e quantas partes rápidas; parte
   rápida escrita diferente da de `partes_testes`, ou pasta de registro recusada (a raiz, fora do projeto, citada por
   uma parte dos testes), vira aviso, com o motivo. Para ver o tempo das partes rápidas sem esperar uma Sprint:
   `uv run --project tools-bridge python tools-bridge\tester\tester.py testar --rapidas` (dentro de `auto-bridge`).
   Vale na Sprint seguinte.
5. **Na Sprint**, a faixa do tester na aba Ao vivo diz "As partes rápidas passaram" (isto ainda não é o "passou" que
   fecha), "Testando a suíte inteira do commit …" e, no fim, "Passou". O desenvolvedor pede a suíte inteira com
   `tester.py suite`, também para testar de novo o mesmo commit.
6. **Para desligar**, apague as linhas (ou escreva `suite_completa: a_cada_commit`): volta a suíte inteira a cada
   commit. As pastas de registro valem nos dois modos; para tirar, apague a linha da pasta.

**O revisor.** Com `revisor: true` no `bridge.yaml` (o padrão de uma instalação nova), quando a Sprint termina, depois
do veredicto do tester, outro Claude lê o bilhete, a mudança da Sprint e o resultado dos testes, numa sessão nova, sem a
conversa do desenvolvedor e **sem poder gravar nada**, e grava um **parecer**: tarefa a tarefa, o que foi cumprido, as
correções obrigatórias, as sugestões e o que não deu para verificar. Enquanto ele lê, a Sprint aparece rodando, e o
bloco Revisor da aba Ao vivo mostra o que ele faz. **O parecer é apoio:** não muda a Sprint nem aprova nada, e a revisão
do chat continua sendo a que vale. Se ele não terminar (erro, Parar, tempo máximo de 20 minutos), o bloco diz "Não
revisou", que nunca quer dizer que está certo. O custo dele aparece à parte do custo da Sprint, nas Métricas. Para
desligar, troque `revisor: true` por `revisor: false` (vale na Sprint seguinte); o `doctor.ps1` mostra o valor em vigor.

**A fila de bilhetes.** Com `fila: true` no `bridge.yaml` (o padrão de uma instalação nova), você pode aprovar até 3
Sprints do mesmo Item do Backlog de uma vez: o chat entrega a primeira e guarda os outros bilhetes em `bridge-notes\fila\` (no máximo 2). No
fim de cada Sprint, a ponte confere tudo (tarefas prontas sem ressalva, checagens sem achado, o tester com "passou", o
revisor com "sem correção", nenhum Parar) e só então começa a próxima, sem esperar o chat. Ao primeiro sinal ruim, a
fila **para sozinha**, e o cartão da Sprint na aba Ao vivo mostra "A fila parou: <motivo>", com quantos bilhetes esperam;
em curso, mostra "Fila: Sprint 2 de 3 · próxima: …"; com bilhetes guardados antes de a primeira Sprint começar, mostra
"N bilhete(s) esperando; a fila começa quando a primeira Sprint for entregue". O Parar também para a fila, inclusive
entre uma Sprint e a outra. **Nada chega à `main` pela fila:** quando
ela termina ou para, o chat revisa todas as Sprints dela, da primeira à última, e só então o seu sim (ou a autonomia)
leva o Item do Backlog a "Entregue". Se algo cair no meio, nada recomeça sozinho: o chat conta onde ficou e você decide. Para
desligar, troque `fila: true` por `fila: false`; o `doctor.ps1` mostra o valor e quantos bilhetes esperam.

Mensagens prontas para colar no chat, nesta ordem (uma por momento):

```text
Sim, aprovo o DET. Escreva o bilhete da primeira Sprint.
```

```text
Sim. Entregue o bilhete pela ponte e me diga o id da execução.
```

```text
Como está o andamento da ponte?
```

```text
A Sprint terminou: leia o bilhete de volta e as Métricas e faça a revisão.
```

Sem volta agendada (o chat disse que não consegue agendar), quando o observa mostrar o fim:

```text
terminou
```

- **Se der errado:** a ponte recusa a entrega porque já há uma execução rodando → espere ela terminar (andamento); a
  execução parou no meio → guia 05.
- **O próximo é** o passo 2.

## Passo 2 · Ler o bilhete de volta e as Métricas

- **Quem faz:** pessoa (o chat lê e resume para você). **Onde:** chat, ou o arquivo `ponte.md`.

O bilhete de volta (cabeçalho `🟪 BILHETE · Claude Code → Claude do chat`) traz, nesta ordem:

- **Status por tarefa**: `DONE`, `DONE_WITH_CONCERNS` (feito, com ressalva escrita), `NEEDS_CONTEXT` (faltou
  informação) ou `BLOCKED` (não deu para fazer), com o arquivo e o commit de cada tarefa.
- **Testes e conferências**, com o resultado medido (número de testes, tempo, saída).
- **Decisões tomadas** sem o chat, para você aprovar; **sugestões**; **perguntas**.
- **Não verificado**: o que não foi possível conferir. Leia sempre esta linha.

As Métricas (`auto-bridge\bridge-notes\placares\<id>.json`; no chat, `<prefixo>placar`) trazem o custo equivalente, os
tokens, os turnos, o tempo e o modelo da Sprint, uma tarefa por commit (arquivos e linhas +/-) e os testes vistos na
execução. As Métricas ficam fora do commit da Sprint: entra na tarefa 1 da Sprint seguinte.

- **Custo de cada tarefa e do fechamento:** na aba **Métricas** do observa (passo 3), a tabela "O4 · Métricas da Sprint, por
  tarefa" tem a coluna **Custo · % da Sprint**: quanto custou cada tarefa, do commit anterior até o commit dele, e a parte da
  Sprint. A linha **Fechamento** é o que veio depois da última tarefa (andamento, suíte, doctor, checagens e bilhete de
  volta): é o peso do método naquela Sprint. Tarefa + fechamento = o custo final da Sprint (o do contador). Um commit sem
  número de tarefa (ex.: só o andamento) mostra "—", e o custo dele entra na tarefa seguinte; passe o mouse no "—" para
  ver o motivo. Métricas de uma versão antiga do método: "—" em toda a coluna, porque o executor ainda não gravava o custo
  no commit. No arquivo das Métricas: `itens[].custo_usd` e `lote.custo_fechamento_usd`. A fronteira entre duas tarefas
  pode variar uns centavos (o custo chega em blocos de segundos); o total não muda.

- **O próximo é** o passo 3.

## Passo 3 · Abrir o observa e a aba Ao vivo

- **Quem faz:** pessoa ou Claude Code. **Onde:** qualquer PowerShell (o `start.ps1` devolve o terminal; o observa
  fica no ar sozinho, sem janela, mesmo com o terminal fechado) e o navegador.

O observa é uma página local com oito abas: **Ao vivo** (a Sprint rodando agora: o bloco **Onde estamos**, tarefas,
relógio com a faixa medida, a previsão de cada tarefa e, por agente, o que está fazendo, a última fala e o passo a passo), **Ciclo** (a
velocidade deste computador com o botão Ajustar, o esperado e o realizado de cada Sprint e as listas), **Terminal** (a conversa corrida do Claude Code, abaixo), **Trilha** (as execuções, as durações medidas e a projeção), **Métricas** (as Métricas de cada Sprint, com o custo de cada tarefa e o do fechamento), **Backlog** (o quadro do
projeto, só leitura), **Configurações** (o custo por Sprint, quem trabalha em cada Sprint, a conferência da versão
nova e o acesso pela rede: o único lugar em que a página grava no `bridge.yaml`) e **Upgrade** (a versão nova e o botão
que atualiza o projeto, abaixo). Na
entrega de um bilhete, a ponte já roda o `start.ps1` sozinha e abre a aba Ao vivo; se a página já está aberta, não
abre outra: a aba se destaca (título com a tarefa em curso; no ícone, um olho que pisca e olha para os lados, na cor
do estado; e, se você permitir no botão **Avisar neste navegador**, uma notificação quando a Sprint espera você, para
ou termina).

**A aba Terminal** mostra a Sprint como uma conversa corrida, num fundo escuro: o pedido que abriu a sessão, cada fala
inteira do Claude Code e cada ação (comando, leitura, edição, busca, commit), com o resumo do resultado logo embaixo.
Os botões **Desenvolvedor** e **Revisor** trocam de agente. **Seguir o fim** vem ligado e leva a lista junto com as
linhas novas; rolar para cima desliga, para ler com calma, e chegar de novo ao fim liga outra vez. O rodapé diz há quanto
tempo a Sprint roda e qual é. **O que não mostra:** o conteúdo dos arquivos (de uma leitura, só o nome; de uma edição, o
nome e as linhas mudadas) e a saída inteira dos comandos (só o resumo). **Só leitura:** não há onde digitar, e nada do
que se faz na aba chega ao Claude Code. Uma Sprint de antes desta aba aparece com as falas cortadas, como foram gravadas.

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

- **No celular (ou noutro computador do mesmo Wi-Fi):** na aba Configurações, bloco **Acesso pela rede**, marque
  **Permitir abrir pela rede** e clique em **Salvar**. O Windows pede uma vez, numa janela de administrador, a
  liberação do firewall para a porta do observa: aceite. Depois, o observa reinicia sozinho, e a página volta sozinha,
  na mesma aba (se ele não voltar, a aba mostra o comando para reiniciar, com o botão **Copiar**). A aba mostra então só duas coisas: o **Endereço no celular ou em outro computador**, com o
  **Copiar**, e se está acessível ("✓ Acessível pela rede."; se não, o motivo e o botão **Liberar**). Quem estiver no
  mesmo Wi-Fi abre a tela sem senha, só para olhar. A opção fica no `bridge.yaml` (`execucao.rede_observa`) e vale em
  toda subida; para desligar, desmarque e salve (o observa reinicia sozinho).
- **Só nesta subida, sem mudar a opção:**

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 restart --rede
#pronto
```

- **Se der errado:** porta ocupada por outro programa ou pelo observa de outro projeto → a mensagem diz o programa que ocupa a porta, e nada
  é encerrado; página que não abre ou outro computador que não alcança → guia 05. Todos os comandos:
  `python ajuda.py start`.
- **A janela do PowerShell** (`acompanhar.ps1`) virou opção: a ponte só a abre com `janela=true` na entrega. Quem
  pede é você, **ao chat**, na hora de aprovar a entrega (o chat passa `janela=true` para a `<prefixo>entregar`):

```text
Sim. Entregue o bilhete pela ponte com janela=true e me diga o id da execução.
```
- **Onde estamos:** logo abaixo do painel do custo, a aba Ao vivo mostra as 7 etapas do ciclo e os 3 Gates, com a
  etapa de agora em destaque e uma linha com **Agora**, **Com quem está** e **Depois** (por exemplo: "o Claude Code
  executa a tarefa 3 de 5, há 6 min" · "Desenvolvedor (Claude Code)" · "bilhete de volta"). Atualiza a cada 2 s, como o resto da aba.
  Enquanto a Sprint roda, a etapa Sprint pulsa; se a execução para no meio, ela fica
  vermelha. Com o bilhete de volta e o Item do Backlog em "Entregue" (o chat move com o seu sim, ou com a revisão dele, com a autonomia ligada), o Gate 3 fica verde e a etapa
  de agora passa a ser Retrospectiva. Na etapa Sprint Review, o resultado gravado pelo chat separa três momentos: **em
  revisão** (azul, o chat ainda revisa), **revisado** (âmbar, sem correção obrigatória: falta o seu aprovado, e o
  Gate 3 fica âmbar) e **com correção** (vermelho: o chat propõe uma Sprint de correção, com o seu sim). Passe o mouse
  numa etapa ou num Gate para ver de onde veio a cor. Na etapa **Sprint Planning**, o mouse mostra o resumo do bilhete
  do chat (o assunto e as tarefas), e um clique, um toque ou Enter abre o bilhete inteiro, só para leitura. Com o observa aberto para a rede, os outros aparelhos também leem o bilhete. Na aba Métricas, o cartão O1
  mostra a versão do plano da Sprint (a da linha `DET` do bilhete) e o O5, o resultado da revisão.
- **A previsão de cada tarefa:** embaixo de cada tarefa da aba Ao vivo, a pronta mostra a hora e quanto levou; a que
  está rodando, há quanto tempo e "deve acabar perto de" uma hora ("até" outra); a que ainda não começou, quanto
  "costuma levar". A conta vem das Sprints anteriores, pela hora de cada commit e pela posição da tarefa (a primeira,
  as do meio e a última); com menos de 8 medidas, a tela diz que não há previsão e por quê. Passou do esperado, o
  texto fica âmbar. Com a Sprint parada, esperando você ou terminada, não há previsão.
- **A aba Ciclo:** no alto, o cartão **Este computador** mostra a velocidade da ponte (o mesmo trabalho curto pela
  ponte e direto) com **Medir de novo** e, quando ela está lenta, **Ajustar** (guia 05, "A ponte está lenta").
  Embaixo, o gráfico do **esperado e do realizado** por Sprint, em Duração, Custo ou Velocidade: a faixa é a metade
  central das Sprints mostradas, o tracejado é a mais comum e o losango âmbar marca a que passou do esperado. Mostra as
  20 últimas, com as anteriores num botão; a Sprint que parou no meio ou foi continuada fica fora, e a nota embaixo diz
  qual. Um clique (ou Tab e Enter) numa Sprint mostra o que foi feito nela: o bilhete do chat, o status de cada tarefa e
  a revisão, só o que está gravado. As listas (Sprints por etapa e status das tarefas) ficam fechadas, com as 10 últimas.
- **Acompanhar o custo:** no alto da aba Ao vivo, preso ao rolar, fica o painel da Sprint: o **custo até agora**
  (equivalente, em dólares), o tempo rodando, quantas **respostas do modelo** já vieram e a hora da última. O custo
  sobe a cada resposta do modelo, subagentes incluídos; a linha do trilho é o **aviso** do `bridge.yaml`. A borda do
  painel é sempre âmbar; ao passar do aviso, o fundo também fica âmbar, aparece a mensagem, o título da aba muda e,
  se você permitiu no botão **Avisar neste navegador**, chega uma notificação (uma vez por Sprint). **A Sprint continua:** sem a parada automática (abaixo), nada para sozinho por custo; quem decide é você.
  - **O que sai do computador:** nada. O Claude Code manda os eventos da telemetria para um endereço local
    (`127.0.0.1`), que só o executor desta Sprint ouve, com um segredo no caminho. Dele, o contador lê só o custo de cada
    resposta do modelo; outros eventos que chegam ali (alguns trazem texto) são descartados sem leitura, e nenhum texto
    é guardado. A soma fica no `custo.json`, na pasta da execução (fora do git).
  - **No fim:** o painel mostra o custo final e a conferência com o custo final do Agent SDK. Diferença de zero →
    "Conferido"; outra diferença aparece com o valor (ela nunca é corrigida à mão). Sem número, o painel mostra "—"
    com o motivo (guia 05).
- **Parar a Sprint:** o botão **Parar** do painel, só **neste computador** (de outro aparelho, o painel mostra o custo
  sem o botão). Ele pergunta como parar:
  - **No fim da tarefa atual (recomendado):** o Claude Code termina a tarefa em curso, com testes, commit e push, escreve o
    bilhete de volta parcial e encerra. Nada se perde; o custo ainda sobe até lá. O recado chega a ele no retorno da
    próxima ferramenta (um comando, uma leitura): o painel diz "Esperando a próxima ferramenta" e depois "Recado
    entregue". Enquanto isso, **Parar agora** continua disponível.
  - **Agora:** interrompe na hora. As tarefas prontas já estão no git; a tarefa em curso fica pela metade.
  - **Continuar depois:** no chat, peça para continuar a Sprint (o chat usa a `<prefixo>responder`, na **mesma**
    sessão); a Sprint segue da primeira tarefa sem `[x]` do `andamento.md`.
- **Parada automática (opcional):** nasce **desligada**. Ligada na aba Configurações, com um limite em dólares, ela
  faz sozinha o mesmo que o botão **Parar** › **No fim da tarefa atual** quando o custo da Sprint chega no limite: o
  Claude Code termina a tarefa em curso, grava no git, escreve o bilhete de volta parcial e para. A Sprint nunca é
  cortado no meio, então o custo final passa um pouco do limite. O recado chega na próxima ferramenta; se o limite
  chega logo depois de uma tarefa terminar, ele para no fim da tarefa seguinte. Se a tarefa em curso é o último, a Sprint
  termina completo.
  - **No painel:** uma segunda marca no trilho, "parada US$ X"; ao chegar, a faixa "Chegou ao limite de US$ X às
    HH:MM", com **Parar agora** à mão; no fim, "Parado pelo limite de US$ X, no fim da tarefa k", com o que falta.
  - **O limite conta o custo desta execução.** Continuar uma Sprint parada pelo limite é decisão sua, no chat (a
    `<prefixo>responder`): a conta recomeça na continuação.
  - **Contador sem número** (a telemetria não chega, por exemplo): o painel diz "A parada automática não vai
    funcionar nesta Sprint", com o motivo, e a Sprint segue; quem para é você (guia 05).
  - **Você já pediu para parar:** vale o seu pedido; o limite não manda outro recado.
- **A aba Backlog** mostra o quadro do Backlog.md do projeto (o de `kanban.pasta` do `bridge.yaml`), com o nome do
  projeto no título ("<projeto> · Backlog", também na aba do navegador): as colunas na ordem do quadro (coluna que o
  quadro não declara vai para o fim, marcada "fora das colunas do quadro"), a busca por número e título e, em cada
  Item do Backlog, o número, a prioridade e os testes automáticos da última Sprint que o cita (✓ ou ✗). Clique num Item do Backlog (ou Tab e
  Enter; Esc fecha) para ver a especificação (a linha DET do bilhete), o bilhete e as tarefas, o **custo medido** e os
  testes, e a descrição como está no arquivo.
  - **Custo do Item do Backlog:** a soma das tarefas que o citam (`· card: TASK-N` no título da tarefa); com um Item do Backlog só no bilhete e
    nenhuma tarefa citando Item do Backlog, o custo da Sprint inteira; fora disso, "—" com o motivo. Nada é estimado.
  - **Só leitura:** a aba nunca muda um Item do Backlog. Para mover à mão, use a página do Backlog.md (`backlog browser`, na pasta
    de cima do quadro). Item do Backlog que não dá para ler aparece numa lista com o erro; os outros seguem.
  - **Sem quadro:** a aba diz que o projeto não tem quadro e como pedir um no chat.
- **A aba Configurações** muda o `bridge.yaml` sem abrir o arquivo, em blocos; os que gravam têm o seu **Salvar** e o seu
  **Descartar**. O primeiro, **Aviso e parada de custo por Sprint**: o **aviso** (`custo.teto_lote_usd`:
  o painel avisa ao passar, e as Métricas marcam), que pode ser desligado, e a **parada automática**
  (`custo.parada_lote_usd`): ao lado do rótulo, o combo "desligado" e "ligado"; ligado, aparece o campo do limite,
  vazio até você digitar. Parada igual ou abaixo do aviso: a aba diz, mas deixa salvar. O gráfico mostra a linha da
  parada e quantas Sprints já medidas chegariam nela (barras em vermelho). Os demais campos aparecem só para consulta,
  com o motivo.
  - **Quem pode salvar:** só quem abre a página **neste computador** (o endereço `http://127.0.0.1:P/`). De outro
    aparelho, os botões não aparecem, e o observa recusa a gravação.
  - **Quando a mudança vale:** a partir da **próxima entrega**. A Sprint que está rodando segue com os limites do
    começo dele (a faixa no alto da aba diz quais).
  - **O que é gravado:** só as linhas do aviso e da parada no `bridge.yaml` (a que faltar entra no fim da seção
    `custo:`; comentários, ordem e fim de linha ficam), com backup em
    `x_backup\observa\`. Se o arquivo mudou depois que a página o leu, nada é gravado: a aba pede para recarregar.
  - **O commit:** o `bridge.yaml` mudado fica sem commit até a **Sprint seguinte**, que o leva junto com os outros
    pendentes (avise o chat no pedido da Sprint: "o bridge.yaml mudou pela aba Configurações").
- **Quem trabalha em cada Sprint**, logo abaixo: **Tester**, **Revisor**, **Fila** e **Autonomia**, cada um com
  "ligado" ou "desligado" ao lado do nome. Tester, Revisor e Fila mudam a partir da próxima Sprint; a que estiver
  rodando termina como começou. A Fila desligada no meio de uma Sprint vale já no fim dela: a próxima já não começa
  sozinha. A Autonomia muda na hora. Sem comando de testes no `bridge.yaml`, o Tester fica
  travado: "Não dá para ligar ainda: falta o comando de testes no bridge.yaml. Peça ao chat para preencher." Fila
  ligada sem o Tester ou sem o Revisor: a aba avisa que ela fica parada, e deixa salvar. Grava só as linhas que mudam
  (`tester`, `revisor`, `fila` e `autonomia`, no primeiro nível), pelo mesmo caminho do custo, com backup.
- **Conferir instalação**, depois do "Só para consulta": o botão **Conferir agora** roda o `doctor.ps1` deste
  auto-bridge, sem janela, e mostra o mesmo resultado do terminal. Só lê: não corrige nada e não gasta modelo.
  - **O que aparece:** o resumo "N certos · N atenção · N problema", com a hora; primeiro os problemas e as atenções,
    cada um com **O que fazer** e o botão **Copiar** quando a ação é um comando; os certos ficam embaixo, recolhidos.
  - **Quando roda:** só ao clicar (abrir a aba não roda nada), uma conferência por vez, com limite de 150 s. Durante,
    o botão fica parado e diz "Conferindo…". Sem resposta no limite, a aba mostra o erro e diz como rodar no terminal.
  - **De outro aparelho:** o botão não aparece, com o motivo; a conferência só roda no computador do observa.
- **Upgrade**, depois do Conferir instalação (só numa cópia instalada num projeto; no modelo, não aparece): a caixa
  **Conferir sozinho**, marcada de fábrica. Desmarcada, o observa nunca consulta a versão publicada. Grava só em
  `x_backup\observa\` (fora do git), sem mexer no `bridge.yaml`.
- **Acesso pela rede**, por último: a opção e a situação de agora (acima, "No celular").
- **A aba Upgrade**, a última do menu: a versão de hoje e a publicada. Quando há versão nova, um 🔔 aparece ao lado do
  nome no menu, e a aba mostra as novidades, o aviso de que o Claude Desktop vai fechar e abrir sozinho e o botão
  **Atualizar para a <versão>**. O clique corre a lista inteira (conferir, atualizar e reiniciar), e a aba acompanha
  etapa por etapa até **Falta só você**: as Instruções do Project (se o texto mudou) e o pedido da conversa nova, cada
  um com o **Copiar**. Com uma Sprint rodando em qualquer projeto, o botão fica desligado e a aba diz qual; de outro
  aparelho, a aba só mostra. O guia 04 ("O caminho de um botão") conta cada etapa e o que fazer se parar.
- **O próximo é** o passo 4.

## Passo 4 · Backup

- **Quem faz:** quem grava o arquivo (o chat, o Claude Code ou o iniciar).

Antes de alterar um arquivo que já existe, faz-se backup em **um lugar só**: `auto-bridge\x_backup\`, nunca na raiz
do projeto, com uma subpasta por quem gravou: `chat\`, `claude-code\` e `iniciar\`. A pasta fica fora do git (linha
`x_backup/` do `.gitignore`) e sai junto com a pasta do método. Nada se apaga: o aposentado vai para `z_quarentena\`
(`knowledge-bridge\regras\trabalho.md`, seção 2).

- **O próximo é** o passo 5.

## Passo 5 · Handoff, quando a sessão fica longa

- **Quem faz:** o chat propõe; o Product Owner decide. **Onde:** chat.

Numa conversa longa, o chat começa a perder detalhe. Ao notar isso, ele avisa e propõe um **handoff**: um texto com o
estado real (git, `andamento.md`, último bilhete), as decisões, as pendências e o próximo passo, no modelo
`knowledge-bridge\modelos\handoff.md`. Você abre um chat novo **no mesmo Project**, liga a mesma pasta (Add folder) e
cola o handoff. Mensagem para pedir:

```text
A conversa ficou longa: escreva o handoff para um chat novo, no modelo de handoff do método.
```

- **O próximo é** o passo 6.

## Passo 6 · O que nunca fazer com uma Sprint rodando

- **Fechar o Claude Desktop não para a Sprint.** Ela roda num processo à parte, que nasce fora do grupo de processos
  do Claude Desktop. **Quando o Claude Desktop se atualiza sozinho, a Sprint segue rodando**: a prova fechou o Claude
  Desktop à força, como uma atualização faz, e um programa de teste que a ponte iniciou do mesmo jeito que inicia uma
  Sprint seguiu rodando. O chat volta a falar com a ponte quando o Claude Desktop abrir de novo.
- **Com o aviso, não reiniciar nem atualizar o Claude Desktop.** Se a resposta da entrega trouxer "Esta Sprint não
  sobrevive a uma atualização do Claude Desktop" (o computador não deixou o caminho novo; o doctor mostra o motivo), a
  Sprint nasceu como antes, dentro do grupo: o reinício ou a atualização a derrubam, e a sessão antiga não volta
  (lição L-07). Antes de qualquer reinício, confira as pontes de todos os projetos (guia 02, passo 8a).
- **Não gravar no repositório do projeto**: nem você, nem o chat. Um de cada vez: enquanto o Claude Code trabalha, o
  chat só lê (`knowledge-bridge\regras\trabalho.md`, seção 3).
- **Não trabalhar no mesmo branch em outra máquina.** Uma máquina por vez; a outra faz `git pull` antes de começar.
- **Não entregar outro bilhete** no mesmo projeto: a ponte recusa enquanto houver um rodando.
- Para interromper de propósito, peça ao chat a `<prefixo>parar`: ela devolve a última tarefa feita e o primeiro sem
  `[x]`.

- **Mudou o `bridge.yaml` da cópia** (o comando de testes, as regras do domínio, o nome)? As instruções acompanham com
  o `iniciar.py --regerar`, na pasta da cópia (guia 04, passo 5); se o `soul.md` mudar, cole de novo as Instruções do
  Project.

- **O próximo é** o guia `04-atualizar-o-metodo.md`, quando houver versão nova do método, ou o guia
  `05-problemas-comuns.md`, quando algo der errado ou para tirar o método do projeto (um comando, `uninstall.ps1`).
