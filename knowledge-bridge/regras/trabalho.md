# Regra · trabalho

| Campo | Valor |
|---|---|
| Versão | 0.16 |
| Data | 27/12/2026 |
| Fonte | `knowledge-bridge\principios\principios.md`; método de parceria do projeto de origem (seções 1 e 3.3) |
| Origem | Nosso método, salvo onde indicado |
| Escopo | Genérico. Caminhos e comandos do projeto (pasta, comando de testes, timeout) vêm do `bridge.yaml`. |

---

## 1. Nomes alinhados com o dono

Nunca criar nem nomear arquivo, pasta, componente ou tool sem alinhar o nome com o dono. O chat propõe os nomes no DET
ou no bilhete; o Claude Code usa os nomes aprovados e, se precisar de um nome novo, propõe no bilhete de volta e
segue com o que não depende dele.

- **Origem:** nosso método.

## 2. Gravação de arquivos

1. **Ler o arquivo inteiro** antes de propor ou fazer mudança.
2. **Arquivo completo:** grava-se o arquivo inteiro no destino, nunca um trecho solto para o dono copiar.
3. **Backup em `x_backup\`** antes de alterar um arquivo que já existe. **Um lugar só:** a pasta
   `x_backup\` fica na raiz do auto-bridge (no modelo, `auto-bridge\x_backup\`; num projeto, a cópia
   `<projeto>\auto-bridge\x_backup\`), **nunca na raiz do projeto do cliente**, para sair junto com a pasta do método.
   Subpastas por quem gravou: `chat\` (Claude do chat), `claude-code\` (Claude Code) e `iniciar\` (o `iniciar.py`).
   Backups antigos ficam onde estão: não se movem nem se apagam.
4. **sha256 antes e depois** da gravação, para provar o que mudou.
5. **Preservar CRLF** como fim de linha. **Exceção:** os cartões do Backlog.md
   (`bridge-notes\backlog\`) ficam em LF, como a ferramenta grava: ela regrava os cartões a cada mudança.
6. **Conferir com `grep -n`** antes de apresentar.
7. **Python:** validar com `ast.parse` e rodar os testes.
8. **Validar em cópia** antes de gravar no projeto; teste que falha no código antigo e passa no novo.
9. **Aposentado vai para `z_quarentena/`:** nada se apaga.

- **Origem:** nosso método; o teste que falha antes e passa depois também é Superpowers, elemento D5.

## 3. Git é do Claude Code

- O Claude Code faz **commit e push a cada item** do lote, no branch do card (abaixo), com a mensagem no padrão
  `<Fase F ou Onda N> · Lote L · item k/M: <resumo>` (ex.: `Fase 1 · Lote 2 · item 3/6: modelos`).
- No começo do lote, o Claude Code lista os itens no `andamento.md`; a cada item terminado, marca `- [x]` com hora e
  testes. Se a sessão cair, a próxima continua do primeiro item sem `[x]`.
- O chat **não faz commit**: o que ele gravar sobe no commit seguinte do Claude Code, citado no bilhete.
- **Um de cada vez no repositório:** enquanto o Claude Code trabalha, o chat só lê. Ninguém grava no repositório com
  uma execução em curso.
- **Uma máquina por vez** no mesmo branch; a outra faz `git pull` antes de começar.
- **Placares pendentes no item 1:** o executor grava o placar do lote (`bridge-notes\placares\<id>.json`, versionado)
  depois do bilhete de volta, quando o Claude Code já terminou e não pode mais fazer o commit. Por isso o **item 1 de
  todo lote** faz o commit dos placares que ficaram fora do git; sem placar pendente, o bilhete de volta diz isso.
- **O bilhete de volta vai no último commit do lote**, junto com o `[x]` do último item e o card em "Em teste": o
  chat lê no git o que o Claude Code entregou. Só o placar, gravado depois, fica para o item 1 do lote seguinte.

- **O card anda com o lote:** todo bilhete cita o seu card do quadro do Backlog.md (linha `Card: TASK-N`; com mais
  de um, `· card: TASK-N` em cada item). O caminho é card → especificação → bilhete → entrega. O Claude Code move o
  card para "Em execução" no primeiro commit do lote e para "Em teste" no último, pelo comando do Backlog.md
  (`backlog task edit <n> -s "<coluna>"`, com o nome da coluna em `kanban.etapas` do `bridge.yaml`). O chat move para
  "Especificar" e, com o sim do dono (ou com a revisão do chat, com a autonomia ligada: §9, item 6), para "Entregue",
  sem lote rodando: só a linha do status do card, com backup.
  O chat abre cada resposta dizendo a etapa em que está.

### 3.1 Um branch por card

Um **branch** é uma cópia de trabalho do projeto dentro do git: o que se grava nele não muda o branch principal até
alguém juntar os dois. No método, **cada card tem o seu branch**, e o branch principal só recebe o trabalho de um card
depois do "Entregue": do dono, ou da revisão do chat com a autonomia ligada (§9, item 6).

- **O nome:** `task-N-tema`, com o número do card e um tema de 2 a 4 palavras, em minúsculas, sem acento e sem
  espaço, separadas por hífen (ex.: `task-26-olho-animado`).
- **A linha do bilhete:** logo abaixo da linha `Card`, o bilhete diz `Branch: task-N-tema (sai de <branch>)`. O
  branch de partida é o principal do projeto, com o nome que ele tem (`main`, `master` ou outro: vale o que o bilhete
  diz, nunca um nome suposto); num projeto que já estava em andamento, aquele em que a instalação ficou.
- **No começo do lote:** o Claude Code confere o branch em que está (`git branch --show-current`). Primeiro lote do
  card: sai do branch de partida com `git switch -c task-N-tema` e envia com `git push -u origin task-N-tema`. Lote
  seguinte do mesmo card: `git switch task-N-tema`. Um card pode levar mais de um lote no mesmo branch. Todos os
  commits e pushes do lote vão para o branch do card. O que está sem commit (o placar pendente, o card, o bilhete e
  o andamento do lote) vai junto para o branch novo no `git switch -c` e entra no commit do item 1.
- **Um card aberto por vez:** o próximo card só começa depois de o anterior ser juntado ou recusado. Os bilhetes, o
  andamento e os placares também estão no git: dois branches abertos mudariam o fim do mesmo `ponte.md`, e toda junção
  daria conflito.
- **Quem junta:** o Claude Code, porque o git é dele. O chat e o dono nunca juntam à mão.
- **Quando juntar:** o "Entregue" autoriza (o sim do dono, ou a revisão do chat com a autonomia ligada, §9 item 6);
  sem ele, o branch principal fica como estava. Depois dele, a junção é o **item 1 do lote seguinte**, antes de
  qualquer outra coisa. Sem lote à vista, o chat manda um
  bilhete curto, só para juntar.
- **Como juntar**, nesta ordem:
  1. No branch do card, gravar os pendentes (placar, card em "Entregue", textos do chat e o andamento do lote novo)
     num commit, com push. O card do bilhete novo vai neste commit para "Em execução": é o primeiro commit do lote,
     e o card chega ao branch novo pela junção. Arquivos fora do git (o estado e o custo da execução, em
     `bridge-notes\execucoes\`) não entram e atravessam a troca de branch sem mudar.
  2. Voltar ao branch de partida (`git switch <branch>`), trazer o que houver no remoto (`git pull`, se o projeto tem
     remoto) e anotar onde ele está (`git rev-parse HEAD`).
  3. Juntar sem gravar: `git merge --no-ff --no-commit task-N-tema`.
  4. Rodar os testes do projeto (o comando do `bridge.yaml`), com a junção ainda sem gravar.
  5. Tudo certo: gravar o commit de junção (`git commit`, com a mensagem do item) e enviar (`git push`). Daí o lote
     segue: o branch do card do bilhete sai do branch de partida, já com a junção. O `[x]` do item 1 no
     `andamento.md` vai num commit à parte, já no branch novo: o commit de junção leva só o que veio do branch do
     card.
  6. **Conflito ou teste falhando:** desfazer a junção (`git merge --abort`), conferir que o branch de partida voltou
     ao que era (o mesmo `git rev-parse HEAD` do passo 2, `git status` sem mudança), **parar e avisar** no bilhete de
     volta parcial, com o item `BLOCKED`, os arquivos em conflito ou o teste que falhou. Nada se resolve sem o chat;
     nenhum teste muda para passar. A correção vem num lote do mesmo card, no branch dele: com conflito, esse lote
     começa trazendo o branch de partida para o branch do card (`git merge <branch>`) e resolve o conflito ali; depois,
     a junção de novo, do passo 1.
  7. O branch do card **não se apaga**, nem nesta máquina nem no GitHub.
- **Bilhete só de junção** (o bilhete curto, sem lote à vista): o card juntado já está em "Entregue" e não se move;
  a linha `Branch` do bilhete repete a do card juntado. Não nasce branch novo: depois da junção, o andamento e o
  bilhete de volta vão num commit no próprio branch de partida, onde a pasta fica até o próximo card. O placar desse
  lote segue fora do git e entra no item 1 do próximo card, já no branch dele. O bilhete de volta dele também traz a
  seção STATUS POR ITEM, com uma linha só: a da junção.
- **Card recusado:** o card volta para a coluna "A fazer" (o nome vem de `kanban.etapas.a_fazer` do `bridge.yaml`),
  com o motivo escrito no card; quem move é o chat, como nas outras colunas dele. O código fica no branch dele, que
  não se apaga e não se junta. Só os registros voltam ao branch de partida, também no item 1 do lote seguinte:
  primeiro, os pendentes gravados no branch do card (como no passo 1 da junção); depois, no branch de partida,
  `git checkout task-N-tema -- <pasta bridge-notes>` (no modelo, `bridge-notes`; num projeto,
  `auto-bridge/bridge-notes`), um commit e push. Nenhum outro arquivo do branch volta.

- **Origem:** nosso método (o placar versionado, o item 1, o card no bilhete e o branch por card); a ideia de um
  branch por tarefa é do Superpowers, sem o pedido de junção (PR).

## 4. Conduta antes de executar

- **Confirmar a abordagem antes de codificar:** opções com recomendação ("Minha sugestão é: …"), esperar aprovação.
- **Descrição de backlog não é ordem:** avaliar e criticar antes de executar.
- **Antes de desenhar uma tela:** explicar de onde ela vem e esperar o "sim"; depois de desenhar, esperar o
  "aprovado".
- **Dúvida de produto não se inventa:** vai para o bilhete de volta, e o trabalho segue com o que não depende dela.

- **Origem:** nosso método; Superpowers (plano antes da execução).

## 5. Comandos de terminal para o dono

Cada comando numa caixa de código própria, com a marca logo acima e a última linha literal `#pronto` (garante que a
linha anterior rode ao colar no PowerShell):

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
<comando>
#pronto
```

- Python e git em caixas separadas.
- Dizer **o que rodar, onde e o que esperar**.
- Comando que sobe servidor prende o terminal: preferir um lançador `iniciar | parar | status` em segundo plano.

- **Origem:** nosso método.

## 6. Regra de parada

Todo tema que não é o objetivo da onda ganha, **desde o primeiro bilhete**, limite de lotes e regra de parada escrita.
Atingido o limite, o que sobrar vira pendência (cartão) e o trabalho segue. Dentro de um lote, o bilhete lista os
itens: o que não couber vira sugestão para o próximo lote no bilhete de volta.

- **Origem:** nosso método (lição: tema sem limite cresce sozinho).

## 7. Sessão longa → handoff

Em sessão longa, ao começar a perder detalhe, avisar o dono e propor um handoff para uma sessão nova. O handoff traz o
estado real (git, andamento, último bilhete), as decisões, as pendências e o próximo passo.

- **Origem:** nosso método.

## 8. Atalho declarado (`shortcut:`)

Atalho que fica no código (solução provisória, caso não tratado, teste que falta) é dívida declarada, nunca
escondida. Vai numa **linha de comentário** própria, com o motivo e o cartão do backlog que paga a dívida:

```text
# shortcut: <motivo> · <cartão do backlog>
```

- O sinal de comentário é o da linguagem (`#`, `//`, `--`, `;`, `<!--`, `/*`); o marcador no meio de uma linha de
  código não conta.
- Sem motivo ou sem cartão, o atalho está fora do formato: criar o cartão antes do commit.
- `tools-bridge\checagens\atalhos.py` lista os atalhos dos arquivos versionados (arquivo:linha, motivo, cartão) e
  marca os que estão fora do formato; a revisão leva cada um para "Para depois" (modelo de revisão).

- **Origem:** Ponytail, R2 (registro de dívida); o formato do marcador é do nosso método.

## 9. O chat acompanha o lote até o fim

O Claude Code não consegue chamar o chat: quando o lote termina, ninguém avisa a conversa. Por isso **quem volta para
buscar o resultado é o chat**, sem esperar o dono perguntar.

1. **Ao entregar** (a tool de entregar, ou a de responder, que continua o lote), o chat agenda, na mesma resposta, uma
   volta a esta conversa para daqui a 10 minutos e diz a hora ao dono.
2. **Na volta**, consulta o andamento:
   - **rodando:** uma linha ao dono (em que item está) e uma nova volta agendada, com a hora;
   - **terminado:** lê o bilhete de volta, confere os arquivos e o git e responde ao dono, na revisão de sempre (com a
     autonomia ligada, segue o item 6);
   - **esperando, parado, PAROU ou erro:** explica o que aconteceu e diz o que o dono decide.
3. **Sem como agendar** uma volta (a versão do Claude Desktop não oferece), o chat diz isso ao dono na entrega e pede
   para ele escrever "terminou" quando o observa mostrar o fim.
4. **Com a autonomia desligada, a volta só confere e conta.** Vale com `autonomia: false` no `bridge.yaml`, ou sem
   o campo (a cópia instalada antes dele); com `autonomia: true`, vale o item 6. A mensagem agendada pede só isso:
   conferir e contar o resultado. Na volta, o chat
   não entrega outro lote, não junta branch e não publica, **mesmo com um sim dado antes**; o que depende do dono fica
   preparado, à espera da resposta dele. Motivo: a volta chega sem o dono na conversa, e um passo sem volta (uma
   entrega, uma junção, um envio ao GitHub público) precisa do dono presente. Voltar não é aprovar: os portões
   continuam com o dono.
5. **O resultado da revisão fica gravado.** Ao terminar a revisão (também na volta agendada), o chat grava
   `bridge-notes\revisoes\<id da execução>.json` (num projeto, `auto-bridge\bridge-notes\revisoes\`), com o mesmo
   id do placar, que o andamento e o placar mostram. A pasta nasce na primeira gravação. Campos: `etapa` e `lote`
   (como no bilhete do chat), `hora` (data e hora com fuso), `correcoes_obrigatorias` e `sugestoes` (números
   inteiros, zero ou mais: os Must fix e os demais achados da revisão) e `nota` (opcional, uma linha). Exemplo:

   ```json
   {"etapa": "Fase 3", "lote": "2", "hora": "2027-03-10T15:02:00-03:00", "correcoes_obrigatorias": 0, "sugestoes": 2, "nota": "Lido e rodado numa cópia; nada obrigatório."}
   ```

   O observa só lê: sem o arquivo, a etapa 5 mostra "em revisão"; com zero correções obrigatórias, "revisado", e o
   Portão 3 fica âmbar, porque a vez é do dono; com correção, a etapa 5 fica vermelha e o próximo passo é um lote de
   correção, com o sim do dono. Arquivo com defeito (campo faltando, número negativo ou que não é inteiro, etapa ou
   lote de outro lote) não conta como revisado, e o motivo aparece na tela. Vale só o arquivo da execução mais
   recente do lote. **Nunca com um lote rodando** (o repositório é do Claude Code), e **gravar não aprova nada**: o
   aprovado é o sim do dono ou, com a autonomia ligada, a revisão que passa nos cinco critérios do item 6, sempre
   com o card em "Entregue". O arquivo sobe no git no item 1 do lote seguinte, junto com o placar.
6. **A autonomia do chat.** O campo `autonomia` do `bridge.yaml` (no primeiro nível; `true` de fábrica numa
   instalação nova) decide se a revisão do chat vale como o "Entregue" do dono. Com `true`, ela vale, também na volta
   agendada, quando os **cinco critérios** passam:
   1. todos os itens DONE, **sem ressalva**;
   2. testes **sem falha nem erro**; o que falhou e passou só conta com a causa, ou com a prova de que não vem do
      lote;
   3. a mudança **lida**, uma **cópia rodada** e **nenhuma correção obrigatória**;
   4. **nada além do bilhete**, e tudo se desfaz pelo git;
   5. o **próximo lote está na fila aprovada pelo dono**.

   Passando os cinco, o chat grava a revisão (item 5), leva o card a "Entregue" e entrega o próximo lote da fila, com
   a junção no item 1. Falhando um, ou sem próximo lote na fila, **para e conta ao dono** o que falhou.
   - **A fila aprovada fica escrita no plano** (o DET ou a ficha curta), com o sim do dono: os lotes, na ordem. Sem
     fila escrita, o chat não segue sozinho.
   - **Continua só com o dono**, com os dois valores: a fila, o envio ao GitHub público, o desenho de tela, nomes
     novos, o escopo, lote parado ou com erro e o reinício de programa (o Claude Desktop, entre outros). Com os dois
     valores, o chat também nunca aprova pedido de permissão, nunca contorna passo barrado e nunca segue lote vazio
     ou esperando resposta.
   - **Contar a cada lote:** a cada lote aprovado assim, o chat conta ao dono o que aprovou, por quê (os cinco
     critérios, com os números do bilhete de volta e da revisão) e o que vale ele olhar.
   - **O Portão 1 não muda, e o Portão 2 vale pela fila:** o plano e a fila continuam com o sim do dono. Com a
     autonomia ligada, o sim do dono à fila escrita no plano vale para o bilhete de cada lote dela, dentro do
     assunto que a fila descreve para aquele lote; o bilhete diz isso na linha Origem, com a data do sim. O que sair
     desse assunto (item de outro tema, outro card, escopo maior) espera o sim do dono ao bilhete. No Portão 3, a
     autonomia troca o sim do dono pela revisão que passa nos cinco critérios. Com a autonomia desligada, nada muda:
     cada bilhete espera o sim do dono.
   - **Mudar o valor:** o dono troca `true` por `false` (ou o contrário) no `bridge.yaml`; vale na consulta seguinte
     da ponte, sem reiniciar o Claude Desktop e sem colar de novo as instruções do Project. Valor que não é `true`
     nem `false` vale `false`, com um aviso. A ponte devolve o valor em vigor no campo `autonomia` (entregar,
     responder e andamento), e o chat segue esse campo.

A própria ponte lembra o chat: a resposta da entrega e da continuação traz o passo a passo no campo `proximo`, e o
andamento traz o `proximo` conforme o estado; os dois mudam com o campo `autonomia`. O texto nunca cita o nome de uma ferramenta de agendar: ele muda com a
versão do Claude Desktop.

- **Origem:** nosso método (lição L-28: o chat entregou e não voltou; e uma volta que mandava publicar foi barrada
  pelo modo automático do Claude; o resultado da revisão gravado, para o observa mostrar de quem é a vez); a
  autonomia do chat, por decisão do dono, 26/12/2026.

## 10. Testes que cabem no tempo de um comando

Cada comando do Claude Code tem um limite de tempo (`execucao.timeout_testes_s` do `bridge.yaml`). A suíte que não
cabe nesse tempo **se divide**, e cada parte roda **em primeiro plano**:

1. Uma pasta de testes por comando. Uma pasta que sozinha passa do limite vai um arquivo por comando; um arquivo que
   passa do limite vai em partes, escolhidas pelo nome dos testes, de modo que as partes somadas deem o arquivo
   inteiro.
2. O tempo de cada comando é medido e anotado. O que chega perto do limite se divide antes de passar dele.
3. O `execucao.comando_testes` do `bridge.yaml` diz como dividir, quando a suíte não cabe num comando só.
4. **O turno nunca termina com um comando em segundo plano.** Numa execução pela ponte, o aviso de que o comando
   terminou não chega: o turno acaba, o lote para sem bilhete de volta, e o que o comando provaria se perde.

- **Origem:** nosso método (lições L-09 e L-29).

### 10.1 Desenvolvedor, tester e revisor

No lote trabalham três papéis:

- **desenvolvedor:** o Claude Code, que programa, testa o que tocou e faz commit e push por item;
- **tester:** um **programa** (`tools-bridge\tester\tester.py`), que **não gasta modelo**. A cada commit com código, ele
  tira uma cópia do projeto naquele commit (pelo git, numa pasta fora do projeto) e roda ali os testes, divididos nas
  partes do `bridge.yaml`, enquanto o desenvolvedor segue. Teste que falha vira recado ao desenvolvedor, que corrige
  antes de começar outro item. Commit que só mexe nas notas do método não se testa;
- **revisor:** outro **Claude**, numa **sessão nova** e **só de leitura**, que revisa a entrega no fim do lote, depois
  do veredicto do tester. Recebe o bilhete, a mudança desde o começo do lote (sem as notas do método) e o resultado do
  tester, e não a conversa do desenvolvedor. Só lê (Read, Glob e Grep; um gancho nega o resto, a leitura fora do
  projeto, a pasta `.git`, as execuções gravadas e os arquivos com cara de segredo) e devolve um **parecer**
  (`revisor\parecer.json` da execução): item a item, o que foi cumprido, as correções obrigatórias, as sugestões e o
  que não deu para verificar.

O campo `tester` do `bridge.yaml` (no primeiro nível, depois de `autonomia`) liga e desliga o tester: `true` de fábrica
numa instalação nova; ausente (cópia instalada antes do campo) vale `false`, sem aviso; valor que não é `true` nem
`false` vale `false`, com aviso. Os limites são os do começo do lote. Com `true`:

1. O desenvolvedor roda só os testes do que tocou no item; **não roda a suíte inteira**.
2. **A regra de fechar:** o lote só termina com o **último commit de código passando** no tester. No fim, antes do
   bilhete de volta, o desenvolvedor espera o veredicto (`tester.py --esperar`). Com teste falhando, ou sem
   veredicto, o lote fica esperando resposta, com o motivo. **O que o tester não testou nunca conta como passou.**
3. Tester que não roda (projeto sem comando de testes, preparo que falhou, erro dele) avisa o desenvolvedor, que roda
   os testes como antes (os passos 1 a 4 acima), e o lote fecha como sempre, com isso dito no estado e no bilhete de
   volta.

Os campos de `execucao`: `partes_testes` (um comando por parte; vazia, o `comando_testes` é a parte única),
`partes_juntas` (quantas partes rodam ao mesmo tempo; 1 de fábrica) e `preparo_testes` (null, ou o comando rodado
uma vez na cópia antes dos testes). Arquivos fora do git (dependências instaladas, dados) não vão para a cópia: o
preparo cria o que os testes usarem. Com `false`, vale o que está acima, como antes.

O campo `revisor` do `bridge.yaml` (no primeiro nível, depois de `tester`) liga e desliga o revisor, pela mesma regra:
`true` de fábrica numa instalação nova; ausente vale `false`, sem aviso; valor que não é `true` nem `false` vale
`false`, com aviso. Com `true`:

1. O revisor roda só com o lote **terminado** (com o tester ligado, depois do último commit de código passando).
   Lote que acaba de outro jeito (esperando resposta, parado, erro) não se revisa: a situação é "não revisou", com o
   motivo. Enquanto o revisor lê, o lote segue rodando.
2. **O parecer é apoio.** Não muda o estado do lote nem aprova nada: a revisão do chat continua sendo a que vale
   (com a autonomia ligada, a dos cinco critérios do §9, item 6), e o "Entregue" segue com o dono ou com essa revisão,
   como antes. O chat lê o parecer como mais um olhar e confere ele mesmo cada achado. Sem parecer válido (erro, tempo
   máximo, Parar, resposta fora do formato), a situação é "não revisou", que **nunca conta como "sem correção"**.
3. O custo do revisor fica **à parte** do custo do lote (no placar, o bloco `revisor`). O Parar vale para ele, e o
   tempo máximo é de 20 minutos (provisório, até haver medida).

- **Origem:** decisão do dono, 26/12/2026; o revisor, por decisão do dono, 27/12/2026.

### 10.2 A fila de bilhetes

Até 3 lotes aprovados, do mesmo card e do mesmo branch, rodam um depois do outro (`knowledge-bridge\ciclo\ciclo.md`
§5). O campo `fila` do `bridge.yaml` (no primeiro nível, depois de `revisor`) liga e desliga, pela regra do `tester`:
`true` de fábrica numa instalação nova; ausente vale `false`, sem aviso; valor que não é `true` nem `false` vale
`false`, com aviso. Com `true`:

1. **O chat põe na fila** só bilhetes com o sim do dono (bilhete a bilhete, ou o sim à fila escrita no plano, com a
   autonomia ligada), em `bridge-notes\fila\`, um `.md` por bilhete, em ordem pelo nome, no máximo 2. O primeiro lote
   é entregue pela ponte, como sempre; nunca com um lote rodando sem fila em curso, e nunca bilhete de outro card ou
   de outro branch. Bilhetes gravados antes da entrega do primeiro lote aparecem como "aguardando" no andamento, na
   aba Ao vivo e no doctor, e não mudam o próximo passo do chat.
2. **A ponte decide no fim de cada lote** (depois do estado final e do placar) e só segue com tudo certo: itens DONE
   sem ressalva, andamento sem item aberto, cruzada sem achado, o tester com "passou", o revisor com "sem correção",
   nenhum Parar, o `bridge.yaml` que carrega, o próximo bilhete no molde, com o mesmo branch, o mesmo primeiro card e
   outro número de lote, e o git sem mudança fora de placares, revisões e fila. Qualquer outra coisa para a fila, com
   o motivo no campo `fila` do andamento; os bilhetes ficam onde estão. Tester ou revisor desligado: a fila não anda.
   O Parar vale também no intervalo entre dois lotes: o pedido fica para a fila, que o confere antes de cada passo e
   logo antes de começar o lote (ou vai para o lote seguinte, se ele já começou). O placar do lote que passa fica
   gravado antes de o próximo começar.
3. **O lote que vem da fila:** o pedido diz que é o lote k de n. No item 1, o Claude Code grava no git o que o
   anterior deixou (o placar e o bilhete que a fila pôs no `ponte.md`), no mesmo branch. **Não há junção à `main`**, e
   nenhum card vai a "Entregue" no meio da fila.
4. **No fim** (a fila terminou ou parou), o campo `proximo` do andamento manda o chat revisar todos os lotes dela, do
   primeiro ao último, com o bilhete de volta, o placar e um arquivo de revisão por lote (§9, item 5). Só então vale o
   resto do §9: o "Entregue", a junção e o próximo passo.
5. **Falha ou queda no meio:** o bilhete sai da fila antes de o lote começar, então nunca se perde nem se repete; o
   andamento diz onde ficou. Nada recomeça sozinho: quem decide é o chat ou o dono.

- **Origem:** decisão do dono, 27/12/2026 (a fila de bilhetes do ciclo, §5).
