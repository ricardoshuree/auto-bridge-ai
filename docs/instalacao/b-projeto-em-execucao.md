# Roteiro B · projeto com código

| Campo | Valor |
|---|---|
| Versão | 0.5 |
| Data | 28/12/2026 |
| Quem lê | O Claude do chat, depois da etapa 8 do `prompt-de-instalacao.md` |
| Resultado | O retrato do projeto conferido pelo Product Owner, as regras dele no método, o quadro em dia e a primeira mudança pequena entregue |

O auto-bridge já está instalado, e a ponte responde. O projeto já funciona, e a primeira obrigação é não quebrar nada. Siga os passos na ordem, um por
resposta, abrindo cada uma com a linha `Etapa:`. Nenhum código do projeto muda antes do passo 5.

## Passo 1 · Conhecer o projeto

**Com conversas anteriores:** procure nas instruções, nos documentos e nas conversas deste Project o objetivo, o que está em andamento, o que já foi
decidido e o que foi recusado. Compare com os arquivos da pasta. Onde a conversa e o código discordam, vale o código, e a diferença vira pergunta.

**Sem conversas anteriores:** leia o README, a documentação, a lista de dependências e o ponto de entrada do programa. Conte o que o projeto faz como
você entendeu, dizendo de que arquivo tirou cada coisa.

Mostre um resumo de uma tela e pergunte o que está errado ou faltando.

## Passo 2 · O raio-X do código

Escreva o primeiro bilhete pelo modelo `auto-bridge\knowledge-bridge\modelos\bilhete.md`. Ele **não muda nada do que existe**: o Claude Code lê o
projeto e grava um único arquivo novo, `docs\raio-x-do-projeto.md`. O raio-X traz:

- como instalar, rodar e testar, com os comandos que funcionaram de verdade;
- **o ponto de partida dos testes:** quantos passam, falham e são pulados hoje, antes de qualquer mudança; sem testes, dizer isso e propor os
  primeiros, para as partes mais importantes;
- as partes do sistema, o que cada uma faz e quem depende de quem;
- os dados que entram e saem, e onde ficam (a pasta de dados que não vai para o git, se houver);
- a porta em que o programa roda, se houver;
- o que parece frágil, com o arquivo e a linha;
- senha ou chave guardada no código: só o caminho do arquivo, nunca o valor.

Rodar os testes pode gravar dados, gastar dinheiro ou chamar sistemas de verdade. Se houver esse risco, pergunte ao Product Owner antes de pôr no bilhete.

O bilhete diz se o branch será enviado ao repositório remoto. Se ele for público, ou se o Product Owner não souber, avise que o raio-X lista as fragilidades
do código e pergunte: enviar, ou deixar só neste computador. Sem resposta clara, não envia.

Mostre o bilhete e **espere o sim 1**. Depois grave no fim do `ponte.md` e entregue pela ponte (a
ferramenta que começa com o prefixo do projeto e termina em `entregar`).
Na mesma resposta da entrega, agende uma volta a esta conversa para daqui a 10 minutos e diga a hora ao Product Owner; sem
como agendar, diga isso e peça para ele escrever "terminou" quando o observa mostrar o fim.

## Passo 3 · Conferir o retrato

Na volta agendada, sem esperar o Product Owner perguntar, consulte o andamento; ainda rodando, uma linha ao Product Owner e outra volta. Terminado,
leia o raio-X inteiro e confira por amostra contra os arquivos. Mostre ao Product Owner, em linguagem simples:

- o que o projeto é hoje, e o ponto de partida dos testes;
- **o que não pode ser quebrado:** as regras do negócio que você encontrou, uma por linha, para ele confirmar, corrigir ou acrescentar;
- o que você não conseguiu saber.

**Espere o sim 2.** As regras confirmadas e o comando de testes que funcionou entram no `auto-bridge\bridge.yaml` pela próxima Sprint,
e passam a valer em todo bilhete.

## Passo 4 · O quadro

- **O projeto já tem quadro:** ele continua o único, no lugar, com os números e as colunas dele. Nada é copiado.
- **Não tem:** a instalação criou um. Proponha os primeiros Itens do Backlog a partir do que está em andamento, poucos e pequenos.
- **O trabalho está em outra lista** (planilha, arquivo de texto, outro sistema): mostre o que viraria Item do Backlog e pergunte. Só com o sim.

## Passo 5 · A primeira mudança

Escolha com o Product Owner uma mudança pequena, já desejada e fácil de desfazer. Escreva a especificação curta, com o Item do Backlog, e o bilhete com até duas tarefas: as
regras do passo 3 no `bridge.yaml` e a mudança. Na mesma tarefa das regras, quando o raio-X as mostrar, a `porta_reservada` (a porta do programa) e a
`pasta_fora_do_git` (a pasta de dados que não vai para o git) também entram no `bridge.yaml`. O bilhete cita o ponto de partida dos testes: nenhum
teste que passava pode falhar.

Mostre os dois, diga em que branch do git o trabalho fica (um branch é uma cópia de trabalho do projeto dentro do git: cada Item do Backlog tem o seu,
`task-N-tema`, saindo do branch em que a instalação ficou, e só entra nele depois do sim 4) e se ele vai para o GitHub, e **espere o sim 3**. Entregue e diga ao Product Owner como acompanhar: na pasta `auto-bridge`, o `start.ps1` abre a tela **observa**, com a Sprint
ao vivo, o custo, o quadro e o botão Parar.
Na mesma resposta da entrega, agende uma volta a esta conversa para daqui a 10 minutos e diga a hora ao Product Owner; sem
como agendar, diga isso e peça para ele escrever "terminou" quando o observa mostrar o fim.

## Passo 6 · Fechar

Na volta agendada, sem esperar o Product Owner perguntar, consulte o andamento; ainda rodando, uma linha ao Product Owner e outra volta.
Terminado, leia o bilhete de volta, confira os arquivos e o git, e compare os testes com o ponto de partida. Diga o que ficou pronto, quanto custou e o que não foi
verificado. Com o **sim 4**, leve o Item do Backlog a "Entregue" e proponha o próximo; a junção do branch do Item do Backlog vai na tarefa 1 da Sprint seguinte. A instalação terminou, e o projeto segue pelo ciclo normal.

## Se algo der errado

- **A ponte não responde:** o Claude Desktop não foi reiniciado pelo ícone perto do relógio, ou o `instalacao.json` tem algo em "falta".
- **Um teste que passava falhou:** o Claude do chat não entrega outra Sprint, e o Product Owner pode usar o botão Parar se houver um rodando. Descubra a causa antes de propor a correção, e nunca mude o teste para ele passar.
- **As ferramentas do projeto passaram a ler a pasta `auto-bridge`:** deixe a pasta de fora na configuração delas, por um bilhete.
- **O Product Owner quer desistir:** um passo por vez, cada comando numa caixa. (1) `uninstall.ps1 -Projeto <pasta> -SoConferir`, na pasta do modelo, e o
  resultado lido com o Product Owner; (2) a mesma caixa sem `-SoConferir`: cópia de segurança, registro da ponte, pasta `auto-bridge`, as linhas da instalação
  no `CLAUDE.md` e no `.gitignore` e um commit da retirada no branch em que a pasta está, sem envio (nunca `git reset`, que apagaria trabalho);
  (3) com `FALTA REINICIAR` na última linha (só falta o que a ponte aberta prende), sair do Claude Desktop pelo ícone perto do relógio, abrir de novo
  e colar a mesma caixa; com `FALTA RESOLVER`, a ação da linha com ❌; (4) o Product Owner devolve as Instruções do Project e confere:
  "procure por <prefixo da ponte>; se aparecer, o texto do auto-bridge ainda está lá: apague-o e deixe o que for seu". O reinício só entra se a saída pedir. O código do projeto não foi alterado pela
  instalação e não é tocado.
