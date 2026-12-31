# auto-bridge

**Português** · [English](README.en.md)

**Uma fábrica de software com dois Claudes e um Product Owner.** Você conversa com o Claude no chat. Ele especifica, revisa e escreve o pedido. O Claude Code
programa, testa e guarda tudo no git. Nada começa sem o seu sim; com a autonomia ligada, a revisão do chat pode valer por ele na entrega.

![Você aprova, o Claude no chat especifica e revisa, e o Claude Code programa e testa, ligados por uma ponte](docs/imagens/papeis.svg)

## Para quem

Para quem quer levar um projeto do primeiro requisito até a entrega, no Windows, sem virar carteiro entre dois agentes: um consultor, um analista, um
desenvolvedor sozinho. Não é preciso saber programar para aprovar: cada resposta diz, em linguagem simples, o que precisa da sua decisão.

## Instalar

Abra o **[guia ilustrado](https://ricardoshuree.github.io/auto-bridge-ai/docs/instalacao/guia-ilustrado.html)**. Três perguntas dizem o seu caso, e um
texto para colar no Claude Desktop conduz o resto, uma etapa por vez.

![A pasta tem código? Sem código, roteiro A. Com código, roteiro B](docs/imagens/instalacao.svg)

| | Roteiro A · sem código | Roteiro B · com código |
|---|---|---|
| **Quando** | A ideia existe, o sistema ainda não | O sistema já existe |
| **Primeiro** | O Claude reúne as conversas e escreve a concepção | O Claude Code faz um raio-X, sem mudar nada |
| **Proteção** | Nenhum código antes do seu sim | Nenhum teste que passava pode falhar |

A instalação cria a pasta `auto-bridge` dentro do seu projeto e acrescenta linhas no fim do `CLAUDE.md` e do `.gitignore`. O seu código não muda. Se
quiser sair, um comando desfaz a instalação, com cópia de segurança (`uninstall.ps1`).

**O que é preciso:** Windows 10 (1809) ou mais novo, o Claude Desktop e uma assinatura do Claude com o Claude Code. O instalador confere e instala o
resto: Git, Node, Backlog.md, uv e Python.

## Como funciona

O trabalho anda em Sprints pequenas (o nome vem do Scrum, mas a nossa Sprint dura horas e fecha por escopo, não por calendário). Cada Sprint começa num Item do Backlog do quadro e termina com o seu sim, ou com a revisão do chat, se a autonomia estiver ligada.

![Backlog, Refinamento, Sprint Planning, Sprint, Incremento, Sprint Review e Retrospectiva, com três Gates do Product Owner](docs/imagens/ciclo.svg)

1. **Backlog.** O Item do Backlog diz o que se quer. A primeira pergunta é se aquilo precisa existir.
2. **Refinamento.** O Claude no chat pergunta, uma coisa por vez, e escreve objetivos, limites e decisões. **Gate 1: o seu sim.**
3. **Sprint Planning.** A especificação vira um *bilhete*: poucas tarefas, com o que fazer, como testar e quando parar. **Gate 2: o seu sim** (com a autonomia ligada, o sim à fila de Sprints escrita no plano vale para o bilhete de cada Sprint dela).
4. **Sprint.** O Claude Code (o *desenvolvedor*) recebe o bilhete pela ponte e trabalha tarefa por tarefa, com teste, commit e push em cada uma. Com o *tester* ligado (o padrão de uma instalação nova), um programa, que não gasta modelo, roda os testes numa cópia do projeto a cada commit, enquanto ele segue, e a Sprint só fecha com o último commit passando; para desligar, `tester: false` no `bridge.yaml` da cópia. Com o *revisor* ligado (também o padrão), outro Claude, numa sessão nova e só de leitura, revisa a entrega no fim da Sprint e grava um parecer, que é apoio: a revisão do chat continua sendo a que vale; para desligar, `revisor: false`. A Sprint roda num processo à parte, que nasce fora do grupo de processos do Claude Desktop: fechar o Claude Desktop não a para. **Quando ele se atualiza sozinho, ela segue rodando** (provado com o Claude Desktop fechado à força, como numa atualização). Se o computador não deixar iniciar assim (um antivírus, por exemplo), ela nasce como antes, e a resposta da entrega avisa que não sobrevive a uma atualização do Claude Desktop.
5. **Incremento.** Ele devolve, no bilhete de volta, o que fez, o que decidiu e o que **não** verificou.
6. **Sprint Review.** O Claude no chat confere os arquivos e os números, e explica o que ficou pronto. **Gate 3: o seu sim leva o Item do Backlog a "Entregue".** Com a autonomia ligada (o padrão de uma instalação nova), a revisão do chat que passa em todos os critérios do método vale como esse sim, e ele entrega a próxima Sprint da fila que você aprovou; para desligar, `autonomia: false` no `bridge.yaml` da cópia.
7. **Retrospectiva.** Lições, sobras e custo medido alimentam a próxima Sprint.

**A fila de bilhetes.** Com a fila ligada (o padrão de uma instalação nova), até três Sprints aprovadas, do mesmo Item do Backlog e do mesmo branch, rodam uma depois da outra, sem esperar o chat entre elas: a primeira é entregue como sempre, e os bilhetes das outras esperam em `bridge-notes\fila\`. A fila para sozinha ao primeiro sinal ruim (uma tarefa com ressalva, um teste falhando, uma correção do revisor, um bilhete fora do molde) e com o botão Parar, até no intervalo entre duas Sprints; o que não rodou continua esperando. Nada chega à `main` pela fila: as Sprints dela não juntam branch, e o chat revisa todas no fim. Ela só anda com o tester e o revisor ligados; para desligar, `fila: false` no `bridge.yaml` da cópia.

Quem conduz os rituais é o Claude no chat: em cada resposta, ele diz em que etapa vocês estão e o que falta decidir. No roteiro B há um sim a mais,
para conferir o retrato do projeto antes da primeira mudança.

## As palavras do método

| Palavra | O que quer dizer |
|---|---|
| Item do Backlog | Um pedido no quadro do projeto (o antigo card) |
| DET | O documento com o que será construído e as decisões tomadas |
| Sprint | Um conjunto pequeno de tarefas que o Claude Code faz de uma vez; dura horas e fecha por escopo |
| Tarefa | Um passo do bilhete, com teste, commit e push |
| Bilhete | O pedido escrito de uma Sprint, e também a resposta que volta |
| Ponte | O programa que leva o bilhete ao Claude Code e traz a resposta |
| Gate | O momento em que tudo espera o seu sim (no Gate 3, com a autonomia ligada, a revisão do chat vale por ele) |
| Release | Várias Sprints com o mesmo objetivo |
| Métricas | Os números medidos de uma Sprint |
| Product Owner | Você, o dono do projeto, que dá o sim nos Gates |
| Roteiro | O passo a passo depois de instalar: A, sem código, ou B, com código |

## O que você acompanha

O **observa** é uma página local que mostra o trabalho sem gastar modelo. Abre com o `start.ps1`.

| Aba | O que mostra |
|---|---|
| Ao vivo | O que o Claude Code faz agora, o custo correndo e o botão Parar |
| Ciclo | Em que etapa a Sprint está |
| Terminal | A conversa corrida do Claude Code, só de leitura: o pedido, as falas e cada ação com o resumo do resultado |
| Trilha | Quanto cada Sprint demorou |
| Métricas | Custo, tempo, testes e tarefas de cada Sprint |
| Backlog | O quadro do projeto, com o custo e os testes de cada Item do Backlog |
| Configurações | O aviso de custo, a parada automática opcional, os ajudantes (Tester, Revisor, Fila e Autonomia), a conferência da instalação, se o observa confere a versão nova e o acesso pela rede |
| Update | A versão nova, com as novidades, e o botão que atualiza o projeto: confere, troca, reinicia o Claude Desktop e acompanha cada etapa até o que falta você fazer |

[![A aba Terminal do observa: a conversa do Claude Code rola por trás de uma faixa desfocada, onde um bondinho laranja atravessa uma ponte da esquerda para a direita](docs/telas/terminal.svg)](https://ricardoshuree.github.io/auto-bridge-ai/docs/telas/terminal.html)

A imagem é um exemplo da aba Terminal; o clique abre a página, para rolar a conversa.

## Os princípios

- **Gates do Product Owner.** O tamanho do trabalho muda a cerimônia, nunca a aprovação.
- **Número medido, nunca estimado.** Sem medição, aparece "—".
- **Erro visível.** O que não foi conferido é dito como "não verificado".
- **Nada se apaga.** O que sai de uso vai para a quarentena, com cópia de segurança.
- **Não fazer além do pedido.** Ideia extra volta como sugestão, não como código.
- **Confirmar antes de codificar.** Opções, uma recomendação, e a decisão é sua.

O porquê de cada um está em [principios.md](knowledge-bridge/principios/principios.md), e o ciclo completo, em [ciclo.md](knowledge-bridge/ciclo/ciclo.md).

## De onde vieram os rituais

O método junta a nossa prática a ideias de projetos abertos, adaptadas em texto. **Nenhum plugin deles é instalado, e nenhum código foi copiado.**

| Projeto | O que adotamos |
|---|---|
| [Superpowers](https://github.com/obra/superpowers) | Especificar antes de programar, com uma pergunta por vez; decisões marcadas por autor; leitura a frio por quem não viu a conversa; teste antes do código; situação de cada tarefa; dois veredictos na revisão |
| [Ponytail](https://github.com/DietrichGebert/ponytail) | "Isto precisa existir?"; o mínimo de código que resolve; teste conforme o risco; a lista do que nunca se corta; dívida registrada; o método que se mede |
| [OpenSpec](https://github.com/Fission-AI/OpenSpec) | Requisitos escritos como mudança: o que entra, o que muda e o que sai |
| [GitHub Spec Kit](https://github.com/github/spec-kit) | Conferência cruzada: todo requisito tem uma tarefa, e toda tarefa tem um requisito |

O que foi adotado e recusado de cada um, com a versão consultada, está em [origens](knowledge-bridge/origens). Os créditos estão no [NOTICE.md](NOTICE.md).

## O que há aqui

| Pasta | Conteúdo |
|---|---|
| [docs](docs) | O guia de instalação e cinco guias de uso |
| [knowledge-bridge](knowledge-bridge) | O método: princípios, ciclo, modelos, regras, lições e origens |
| [tools-bridge](tools-bridge) | A ponte, o observa, as Métricas, as checagens, o tester e o revisor |
| [templates](templates) | O que cada projeto recebe |
| [tests](tests) | Os testes do próprio auto-bridge, que não vão para o seu projeto |

## Novidades

Da mais nova para a mais antiga. Para trazer uma versão nova a um projeto que já usa o método, veja o
[guia 04](docs/04-atualizar-o-metodo.md).

### 0.8.0

- A aba **Update** do observa avisa quando há versão nova (um 🔔 no menu) e atualiza o projeto com um clique: confere,
  troca os arquivos, reinicia o observa e o Claude Desktop e acompanha cada etapa até o que falta você fazer, com o
  Copiar das Instruções do Project e do pedido da conversa nova. O
  [guia 04](docs/04-atualizar-o-metodo.md#o-caminho-de-um-botão-a-aba-update) conta cada etapa.
- O observa confere a versão publicada no máximo uma vez por dia, sem levar nada do projeto. Na aba Configurações, a
  caixa **Conferir sozinho** desliga toda consulta.
- Quem está numa versão anterior atualiza para a 0.8.0 **uma vez pelo comando** (o `update.ps1`, com o comando pronto
  da aba Configurações); dali em diante, pelo botão.
- O botão foi testado em cópias, com um Claude Desktop de mentira; o primeiro teste com o de verdade ainda não foi
  feito. Até lá, o comando (`update.ps1`) é o caminho recomendado.
- **O tester mais econômico**, opcional: com `suite_completa: no_fim`, cada commit roda só as partes rápidas, e a suíte
  inteira roda a pedido e sempre no último commit de código, que é o único "passou" que fecha a Sprint. Uma parte que
  só passa do tempo limite roda mais uma vez, sozinha e com o dobro do tempo; código igual ao de um commit que já passou
  na suíte inteira aproveita o resultado; `pastas_de_registro` diz o que é só registro. Sem ligar nada, o tester é o de
  sempre. O [guia 03](docs/03-dia-a-dia.md) tem o passo a passo para escolher as partes rápidas.
- A prova de que a Sprint sobrevive à atualização do Claude Desktop: numa reencenação, com o Claude Desktop fechado à
  força como numa atualização, um programa de teste iniciado pela ponte do mesmo jeito que a Sprint seguiu rodando.

### 0.7.0

- O método, as telas e as mensagens usam os nomes do Scrum: Sprint, Tarefa, Item do Backlog, Métricas, Product Owner
  e os outros, no quadro de antes e depois do [guia 04](docs/04-atualizar-o-metodo.md#nomes-que-mudaram). Os pedidos e
  os bilhetes com os nomes antigos seguem valendo.
- Na aba Configurações do observa, Tester, Revisor, Fila e Autonomia ligam e desligam com uma caixa de marcar.
- O observa pode abrir no celular, pela rede local. Vem desligado; ligado, quem estiver no mesmo Wi-Fi vê a tela, sem
  senha.
- O comando que atualiza o auto-bridge do projeto aparece pronto na aba Configurações, com o botão de copiar.
- O `start.ps1` sobe o observa mais rápido: confere o firewall em menos de um segundo.
- A Sprint nasce fora do grupo de processos do Claude Desktop: fechar o Claude Desktop não a para, **e quando ele se
  atualiza sozinho, ela segue rodando** (provado depois numa reencenação da atualização, com um programa de teste
  iniciado do mesmo jeito que a Sprint).
- Para atualizar: nenhuma Sprint rodando, a mudança do `bridge.yaml` guardada num commit, o `update.ps1`, o reinício do
  Claude Desktop e do observa e o `soul.md` colado de novo nas Instruções do Project, porque os nomes mudaram nele.

### 0.6.1

- Na aba Terminal do observa, uma ponte com um bondinho andando fica fixa no alto, e a conversa passa por trás dela.
- Em tela estreita, o menu de abas do observa quebra em linhas, sem rolar a página para o lado.
- O README mostra uma tela de exemplo da aba Terminal; o clique abre a página, para rolar a conversa.

### 0.6.0

- Um comando atualiza o auto-bridge de um projeto (`update.ps1`): confere, mostra o que muda, pergunta e faz tudo num
  branch à parte, com cópia de segurança e um commit; se algo falhar, o projeto volta ao que era.
- O prompt de instalação reconhece o auto-bridge já instalado e conduz a atualização, do seu sim ao reinício.
- No observa, passar o mouse no passo 2 do ciclo mostra o resumo do bilhete do lote, e o clique abre o bilhete
  inteiro, só para leitura.

### 0.5.1

- A instalação pergunta se o repositório do projeto é público e avisa, antes do primeiro envio, o que todos poderão ver.
- O doctor avisa de um arquivo de teste fora das partes do tester, e o tester avisa quando as partes mudam no meio do lote.
- O desenho do ciclo e o guia ilustrado contam a autonomia: no Portão 3, a revisão do chat pode valer como o seu sim.
- Números inválidos que chegam ao observa e à ponte (porta, tamanho, pid) são recusados com um aviso claro, nunca com
  erro interno.

### 0.5.0

- A autonomia do chat: a revisão dele que passa nos critérios do método vale como o seu sim na entrega.
- O tester, um programa que não gasta modelo, roda os testes a cada commit; o lote só fecha com o último passando.
- O revisor, outro Claude só de leitura, revisa o lote no fim e grava um parecer, que é apoio.
- A fila de bilhetes roda até três lotes aprovados em seguida e para sozinha ao primeiro sinal ruim.
- Os quatro vêm ligados numa instalação nova e se desligam no `bridge.yaml`; quem atualiza fica com os quatro
  desligados até ligar cada um, como diz o guia 04.
- Na aba Ao vivo, o bloco "Onde estamos" diz a etapa e o passo seguinte, os blocos se movem e o Passo a passo recolhe.
- A aba Terminal mostra a conversa corrida do Claude Code, só de leitura.
- A janela preta vazia que se abria a cada lote não aparece mais.

### 0.4.0

- Um comando desfaz a instalação (`uninstall.ps1`): primeiro só confere, depois tira a ponte, a pasta `auto-bridge` e
  as linhas que ela pôs, com cópia de segurança, e avisa quando outro branch ainda tem o método.
- O `doctor.ps1` prova que a ponte responde: sobe a ponte como o Claude Desktop sobe e conta as ferramentas.
- Com um erro no `bridge.yaml`, a entrega recusa antes de começar e diz o campo, o valor e o que corrigir.
- Ao atualizar o método, o `iniciar.py --regerar` gera de novo as instruções e mantém o que você escreveu à mão.
- No observa, os números das tabelas ficam no centro, todo lote aparece na tabela de status e "0 errors" deixa de
  contar como falha.
- O guia ilustrado explica que o chat volta sozinho para buscar o resultado, e o primeiro bilhete do guia 02 já sai
  com o branch principal do seu projeto.
- Os testes que não cabem no tempo de um comando se dividem, para o lote não parar sem resposta.

### 0.3.0

- O chat acompanha o lote até o fim: ao entregar, marca uma volta à conversa e busca o resultado sem você perguntar.
- A volta só confere e conta: outro lote, a junção e a publicação esperam o seu sim.

### 0.2.0

- Cada card trabalha no seu branch, e o branch principal só recebe o trabalho depois do seu sim.
- No observa, o ícone da aba ganhou um olho que pisca, na cor do estado do lote.
- Na página pública, os links do guia ilustrado abrem os textos formatados no GitHub.

## Limites de hoje

- Funciona no Windows. Não há suporte a macOS nem Linux.
- Uma Sprint por vez em cada projeto.
- O custo mostrado é equivalente, pelo preço de tabela. Não é a sua fatura.

## Licença

[MIT](LICENSE) · criado por [@ricardoshuree](https://github.com/ricardoshuree)
