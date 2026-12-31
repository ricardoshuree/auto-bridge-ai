# Roteiro A · projeto sem código

| Campo | Valor |
|---|---|
| Versão | 0.3 |
| Data | 28/12/2026 |
| Quem lê | O Claude do chat, depois da etapa 8 do `prompt-de-instalacao.md` |
| Resultado | A concepção aprovada pelo Product Owner, os Itens do Backlog no quadro e o primeiro bilhete entregue e devolvido |

O auto-bridge já está instalado, e a ponte responde. Falta transformar a ideia em algo que o Claude Code possa construir. Siga os passos na ordem, um
por resposta, abrindo cada uma com a linha `Etapa:`. Nenhum código nasce antes do sim do Product Owner na concepção.

## Passo 1 · Reunir o que já existe

Procure, nesta ordem, e diga o que achou e o que não conseguiu abrir:

1. as instruções e os documentos deste Project;
2. as conversas anteriores do Project, se você tiver como pesquisá-las;
3. os arquivos da pasta do projeto (textos, planilhas, apresentações, desenhos).

Mostre um resumo curto: o objetivo, quem vai usar, o que já foi decidido, o que ainda está em aberto e o que se contradiz. Marque cada ponto com a origem
dele. O que foi sugestão sua numa conversa antiga não é decisão do Product Owner: trate como dúvida. Pergunte se o resumo está certo.

**Sem contexto nenhum:** pule o resumo e comece pelo passo 2.

## Passo 2 · Perguntar o que falta

Uma pergunta por vez, com a sua sugestão. Só o que muda o que será construído:

- Que problema isto resolve, e para quem?
- Qual é a primeira coisa que precisa funcionar para já ser útil?
- O que **não** faz parte, agora ou nunca?
- Que dados entram, e algum deles não pode sair desta máquina nem ir para o git?
- Alguém já espera uma data, uma tecnologia ou uma integração?

Pare quando as respostas bastarem para a primeira entrega. O resto vira pergunta em aberto na concepção.

## Passo 3 · Escrever a concepção

Use o modelo `auto-bridge\knowledge-bridge\modelos\det.md` e grave em `docs\concepcao.md`, na pasta do projeto. Além do que o modelo pede:

- **a primeira entrega útil**, pequena, e as seguintes em ordem;
- **a tecnologia proposta**, com o motivo em uma linha e a alternativa que você descartou;
- **cada decisão com o autor:** `[R]` do Product Owner, `[C]` proposta sua, à espera dele;
- **o que está em aberto.**

Mostre ao Product Owner um resumo de uma tela, não o documento inteiro, e diga onde ele está. **Espere o sim 1.** Mudanças pedidas entram no documento antes de
seguir.

## Passo 4 · Encher o quadro

Com o sim, proponha os Itens do Backlog da primeira entrega: título, por que existe e como saber que ficou pronto. Poucos e pequenos: cada um cabe numa Sprint. As
entregas seguintes viram um Item do Backlog cada, sem detalhar. Os Itens do Backlog entram no quadro pela primeira Sprint, com o `backlog task create`, feito pelo Claude Code.

## Passo 5 · O primeiro bilhete

Escreva o bilhete pelo modelo `auto-bridge\knowledge-bridge\modelos\bilhete.md`, com duas tarefas só:

1. criar os Itens do Backlog aprovados no quadro e gravar a concepção no git;
2. o esqueleto do projeto: as pastas, o arquivo de dependências e um teste que passa, com o comando de testes gravado no `auto-bridge\bridge.yaml`;
   no mesmo arquivo, quando a concepção as definir, a `porta_reservada` (a porta do programa) e a `pasta_fora_do_git` (a pasta de dados que
   não vai para o git).

É pequeno de propósito: prova o caminho inteiro antes do trabalho de verdade. Se o bilhete envia o projeto a um repositório remoto, e ninguém
perguntou ainda, pergunte se ele é público. Se for, ou se o Product Owner não souber, avise que qualquer pessoa verá a pasta `auto-bridge` inteira. Sem
resposta clara, não envia. Mostre o bilhete e **espere o sim 2**. Depois grave no fim do `ponte.md`, entregue pela ponte e diga ao Product Owner como
acompanhar: na pasta `auto-bridge`, o `start.ps1` abre a tela **observa**, com a Sprint ao vivo, o custo, o quadro e o botão Parar.
Na mesma resposta da entrega, agende uma volta a esta conversa para daqui a 10 minutos e diga a hora ao Product Owner; sem
como agendar, diga isso e peça para ele escrever "terminou" quando o observa mostrar o fim.

## Passo 6 · Fechar

Na volta agendada, sem esperar o Product Owner perguntar, consulte o andamento. Ainda rodando: uma linha ao Product Owner e outra volta,
com a hora. Terminado: leia o bilhete de volta, confira os arquivos e o git, e diga ao Product Owner o que ficou pronto, quanto custou e o que não foi verificado. Com o **sim 3**, leve os
Itens do Backlog a "Entregue". Proponha o próximo Item do Backlog. A instalação terminou, e o projeto segue pelo ciclo normal.

## Se algo der errado

- **A ponte não responde:** o Claude Desktop não foi reiniciado pelo ícone perto do relógio, ou o `instalacao.json` tem algo em "falta".
- **A Sprint parou no meio:** consulte o andamento e siga `auto-bridge\docs\05-problemas-comuns.md`.
- **O Product Owner quer desistir:** uma caixa com o `uninstall.ps1 -Projeto <pasta> -SoConferir`, na pasta do modelo; lido o resultado com o Product Owner, a mesma caixa sem `-SoConferir`. Ele guarda uma cópia de segurança, tira o registro da ponte, a pasta `auto-bridge` e as linhas da instalação e faz um commit sem envio (`auto-bridge\docs\05-problemas-comuns.md`, "Tirar um projeto do método"). Com `FALTA REINICIAR` na última linha (só falta o que a ponte aberta prende), o Product Owner sai do Claude Desktop pelo ícone perto do relógio, abre de novo e cola a mesma caixa; com `FALTA RESOLVER`, vale a ação da linha com ❌. No fim, ele devolve as Instruções do Project e confere: "procure por <prefixo da ponte>; se aparecer, o texto do auto-bridge ainda está lá: apague-o e deixe o que for seu". O reinício só entra se a saída pedir. A concepção e o código ficam.
