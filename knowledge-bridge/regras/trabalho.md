# Regra · trabalho

| Campo | Valor |
|---|---|
| Versão | 0.11 |
| Data | 25/12/2026 |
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
  "Especificar" e, com o sim do dono, para "Entregue", sem lote rodando: só a linha do status do card, com backup.
  O chat abre cada resposta dizendo a etapa em que está.

### 3.1 Um branch por card

Um **branch** é uma cópia de trabalho do projeto dentro do git: o que se grava nele não muda o branch principal até
alguém juntar os dois. No método, **cada card tem o seu branch**, e o branch principal só recebe o trabalho de um card
depois do sim do dono em "Entregue".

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
- **Quando juntar:** o sim do dono em "Entregue" autoriza; sem o sim, o branch principal fica como estava. Depois do
  sim, a junção é o **item 1 do lote seguinte**, antes de qualquer outra coisa. Sem lote à vista, o chat manda um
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
   - **terminado:** lê o bilhete de volta, confere os arquivos e o git e responde ao dono, na revisão de sempre;
   - **esperando, parado, PAROU ou erro:** explica o que aconteceu e diz o que o dono decide.
3. **Sem como agendar** uma volta (a versão do Claude Desktop não oferece), o chat diz isso ao dono na entrega e pede
   para ele escrever "terminou" quando o observa mostrar o fim.
4. **A volta só confere e conta.** A mensagem agendada pede só isso: conferir e contar o resultado. Na volta, o chat
   não entrega outro lote, não junta branch e não publica, **mesmo com um sim dado antes**; o que depende do dono fica
   preparado, à espera da resposta dele. Motivo: a volta chega sem o dono na conversa, e um passo sem volta (uma
   entrega, uma junção, um envio ao GitHub público) precisa do dono presente. Voltar não é aprovar: os portões
   continuam com o dono.

A própria ponte lembra o chat: a resposta da entrega e da continuação traz o passo a passo no campo `proximo`, e o
andamento traz o `proximo` conforme o estado. O texto nunca cita o nome de uma ferramenta de agendar: ele muda com a
versão do Claude Desktop.

- **Origem:** nosso método (lição L-28: o chat entregou e não voltou; e uma volta que mandava publicar foi barrada
  pelo modo automático do Claude).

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
