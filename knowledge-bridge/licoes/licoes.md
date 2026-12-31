# Lições

| Campo | Valor |
|---|---|
| Versão | 0.13 |
| Data | 25/12/2026 |
| Origem | Nosso método: lições do primeiro projeto que usou o método, escritas de forma genérica |
| Uso | Cada lição nova entra no fim, com "o que aconteceu" e "a regra que nasceu". Nada se apaga: lição superada ganha uma linha "superada por <lição N>". |

---

## L-01 · Sprint real maior que a amostra

- **O que aconteceu:** a Sprint real de dados foi muitas vezes maior que a amostra usada para testar; uma carga de uma vez
  só não cabia numa execução.
- **A regra que nasceu:** processamento longo roda por etapas, com retomada do ponto onde parou; o teste inclui um
  volume próximo do real.

## L-02 · Aviso sem ação vira ruído

- **O que aconteceu (reconstruída a partir da regra):** avisos que não pediam nenhuma ação se misturavam aos que pediam.
- **A regra que nasceu:** cada aviso pede uma ação; o que não pede ação vai para uma lista à parte.

## L-03 · Resposta sem bilhete para o fluxo

- **O que aconteceu:** uma resposta do Claude Code terminou sem bilhete, e o ciclo parou: o chat não tinha o que
  revisar nem o que responder.
- **A regra que nasceu:** toda resposta do Claude Code termina com um bilhete 🟪, mesmo parcial ou de uma linha
  (`knowledge-bridge\regras\formato-de-resposta.md` §3).

## L-04 · Tema sem limite cresce sozinho

- **O que aconteceu:** um tema que não era o objetivo da Release consumiu quatro Sprints seguidas, buscando precisão num
  ponto que o objetivo não usava.
- **A regra que nasceu:** regra de parada: todo tema fora do objetivo da Release ganha, desde o primeiro bilhete, limite
  de Sprints; atingido o limite, o que sobrar vira pendência (`knowledge-bridge\regras\trabalho.md` §6).

## L-05 · Instrução ambígua no bilhete custa caro

- **O que aconteceu (reconstruída a partir da regra):** um pedido do tipo "faça todos de novo" não foi seguido à risca; o executor interpretou o
  alcance de outro jeito.
- **A regra que nasceu:** cada tarefa do bilhete diz arquivos, comando, saída esperada e ponto de parada (molde D3); o
  que é "todos" se escreve como lista.

## L-06 · Requisito que some entre especificação e código

- **O que aconteceu:** uma tarefa que o processamento cortava aparecia como "ok" no acompanhamento; o requisito existia
  na especificação, mas nenhuma tarefa da Sprint o cobria.
- **A regra que nasceu:** checagem cruzada antes do Gate 2: todo requisito tem tarefa, toda tarefa aponta para um
  requisito (GitHub Spec Kit); teste do caso que falha.

## L-07 · Atualização automática do Claude Desktop mata a execução da ponte

- **O que aconteceu:** execuções pela ponte caíram no meio quando o Claude Desktop foi reiniciado ou se atualizou
  sozinho; retomar a sessão antiga não funcionou.
- **A regra que nasceu:** não reiniciar o Claude Desktop com Sprint rodando (reinício pela bandeja, só com a ponte
  livre); se cair, abre-se sessão nova a partir do estado do repositório e do `andamento.md`, da primeira tarefa sem
  `[x]`. A fila de bilhetes precisa saber retomar.
- **O que mudou depois:** a medição mostrou que a execução ficava no grupo de processos do Windows do Claude Desktop,
  que não deixa sair. A ponte passou a iniciar a Sprint fora desse grupo: fechar o Claude Desktop não a para, **e
  quando o Claude Desktop se atualiza sozinho, a Sprint segue rodando**. A regra
  de não reiniciar vale para a Sprint que nasceu como antes (a resposta da
  entrega avisa, e o doctor mostra o motivo).
- **A prova (31/12/2026):** dois programas de teste nasceram pela ponte, um do jeito antigo, dentro do grupo do Claude
  Desktop, e um pelo caminho novo, fora dele. O Claude Desktop foi fechado à força, como uma atualização faz: o antigo
  parou, o novo seguiu rodando. Foi uma reencenação, pelo comando do Windows; a primeira atualização automática com
  uma Sprint rodando é a confirmação final.

## L-08 · Bilhete que toca em chamada paga leva trava de custo

- **O que aconteceu (reconstruída a partir da regra):** bilhetes passaram a disparar chamadas pagas a modelos, e o gasto de uma Sprint não tinha limite
  declarado.
- **A regra que nasceu:** bilhete com chamada paga traz o teto de custo; a execução para ao atingi-lo. O teto nasce de
  custo medido de Sprints parecidas (O2).

## L-09 · Testes em primeiro plano, com timeout

- **O que aconteceu:** um comando deixado em segundo plano, esperando um monitor, ficou órfão: o turno do agente
  acabou e ninguém o chamou de volta.
- **A regra que nasceu:** nos bilhetes, testes rodam sempre em primeiro plano, com timeout (`execucao.timeout_testes_s`
  do `bridge.yaml`); se a suíte passar do limite, divide-se por pasta. Nada em segundo plano dentro de uma Sprint.

## L-10 · Durações e custos só medidos

- **O que aconteceu (reconstruída a partir da regra):** planos de tempo e custo precisavam de números confiáveis, e só os medidos pela execução eram.
- **A regra que nasceu:** duração e custo só valem medidos (ponte, SDK, git); sem medição, o valor é "—"
  (`knowledge-bridge\principios\principios.md` §2).

## L-11 · Queda de conexão no meio da tarefa

- **O que aconteceu:** a conexão com a API caiu no meio de uma tarefa de uma Sprint do próprio auto-bridge, com a tarefa
  pela metade.
- **A regra que nasceu:** commit e push por tarefa limitam a perda a uma tarefa; a retomada parte do `git status` (o que
  ficou sem commit) e da primeira tarefa sem `[x]` no `andamento.md` (`knowledge-bridge\regras\trabalho.md` §3).

## L-12 · Para tirar um projeto: registro, reinício, pasta

- **O que aconteceu:** no ensaio de dois projetos de teste no mesmo Claude Desktop (no próprio auto-bridge),
  os registros foram removidos com `registrar.py --remover` e as pastas apagadas logo depois. O Windows bloqueou a
  exclusão: o `python.exe` da cópia, aberto pelo Claude Desktop, continuava em uso.
- **A regra que nasceu:** para tirar um projeto, a ordem é (1) remover o registro (`registrar.py --remover`), (2)
  reiniciar o Claude Desktop pela bandeja e (3) só então apagar a pasta. A última linha do `registrar.py --remover`
  lembra essa ordem.

## L-13 · Bilhete longo colado chega cortado

- **O que aconteceu:** um bilhete longo, colado direto na conversa, chegou cortado ao executor: o fim (regras e
  bilhete de volta) não estava lá, e nada avisou.
- **A regra que nasceu:** o bilhete é gravado no fim do `ponte.md` e lido de lá; o executor confirma a linha
  "FIM DO BILHETE" antes de começar e, sem ela, para e pede o resto.

## L-14 · O executor de uma Sprint é o código de antes dela

- **O que aconteceu:** uma Sprint mudou o código da própria ponte; a execução em curso seguiu com o código carregado no
  início, e só o módulo carregado no fim da execução (o que grava as Métricas) já rodou com a versão nova.
- **A regra que nasceu:** mudança na ferramenta que executa a Sprint vale a partir da Sprint seguinte; módulo carregado só
  no fim vale na mesma Sprint. O bilhete diz qual dos dois casos é, e o teste do comportamento novo não depende da
  execução em curso.

## L-15 · Conferir o que existe antes de prometer no bilhete

- **O que aconteceu (reconstruída a partir da regra):** um bilhete citou como existentes um arquivo e um
  comportamento que o repositório não tinha, e o executor gastou turnos procurando.
- **A regra que nasceu:** antes de escrever o bilhete, o chat confere no repositório cada arquivo, função e comando
  que cita; o que ainda não existe aparece como "criar", com o nome aprovado.

## L-16 · Regerar dado antigo herda a configuração de hoje

- **O que aconteceu:** registros antigos, regerados pela linha de comando, ganharam um limite lido da configuração
  atual, que não era o da época em que foram gravados.
- **A regra que nasceu:** ao regerar dado antigo, campo que dependia da configuração da época e não tem fonte dela
  sai null, com o motivo gravado junto; a tela mostra o motivo.

## L-17 · Rascunho visual obedece à regra de fonte

- **O que aconteceu (reconstruída a partir da regra):** um rascunho de tela mostrava números de exemplo que pareciam
  medidos.
- **A regra que nasceu:** no rascunho, como na tela final, todo número tem fonte; sem fonte, "—" com a razão. Exemplo
  inventado não entra nem como enfeite.

## L-18 · O custo sobe com tarefas e turnos

- **O que aconteceu:** as Sprints medidas custaram mais à medida que tiveram mais tarefas e mais turnos (três Sprints
  seguidos: US$ 3,24, 5,11 e 6,85 equivalentes).
- **A regra que nasceu:** cada projeto tem teto por Sprint, tirado de Sprints medidas (`custo.teto_lote_usd`), e o
  bilhete traz a trava: passou do teto, termina a tarefa em curso e devolve bilhete parcial, com a ordem de corte.

## L-19 · Ensaio real pega o que o teste não pega

- **O que aconteceu:** com todos os testes verdes, o primeiro ensaio de ponta a ponta por uma pessoa funcionou, mas
  mostrou o que faltava: comandos prontos, os valores do projeto num lugar só e o passo seguinte.
- **A regra que nasceu:** entrega que uma pessoa vai seguir tem um ensaio real antes de ser dada como pronta, com uma
  Sprint reservada depois dele para as correções.

## L-20 · Só projetar com medições suficientes

- **O que aconteceu (reconstruída a partir da regra):** uma projeção de duração feita com uma medição só pareceu
  precisa e não era.
- **A regra que nasceu:** projeção só com duas ou mais medições (mediana, mínimo e máximo); com menos, "—" e o motivo.

## L-21 · Guia só está pronto quando outro o executa sem ajuda

- **O que aconteceu:** os guias de instalação e de primeiro projeto foram escritos por quem já sabia o caminho; no
  ensaio, quem os seguiu precisou de ajuda em vários passos.
- **A regra que nasceu:** cada passo de um guia diz quem faz, onde, o comando completo, o que esperar, o que fazer se
  der errado e o próximo passo; o guia é conferido por quem não tem o contexto (outra pessoa, ou um agente sem a
  conversa, lendo só o guia).

## L-22 · Antes de reiniciar o Claude Desktop, conferir a ponte de todos os projetos

- **O que aconteceu:** o reinício pedido para um projeto novo aparecer derruba as pontes de todos os projetos
  registrados, não só a dele.
- **A regra que nasceu:** antes de qualquer reinício do Claude Desktop, confere-se se há execução rodando em
  **qualquer** projeto; com uma rodando, espera-se ela terminar.

## L-23 · Regra de pasta sem caminho completo vira duas pastas

- **O que aconteceu:** a regra "backup em `x_backup\`", sem dizer de qual raiz, foi seguida de dois jeitos num
  projeto em que o método é subpasta: backups na raiz do projeto e dentro da pasta do método.
- **A regra que nasceu:** regra que cita pasta traz o caminho completo a partir de uma raiz nomeada (ex.: a raiz do
  auto-bridge) e diz onde ela **nunca** fica.

## L-24 · Limite que só se mede no fim não segura a Sprint

- **O que aconteceu:** uma Sprint passou do teto de custo gravado no projeto. O custo só existe no fim da execução,
  quando o resultado chega: o teto virou um aviso nas Métricas, depois do gasto.
- **A regra que nasceu:** um limite que deve segurar a Sprint é aplicado por quem executa, durante a execução (no
  auto-bridge, o freio de custo vai para o executor, que interrompe ao atingi-lo); o que só se mede no fim fica como
  aviso, com outro nome. O freio age entre uma chamada ao modelo e a seguinte: a última chamada passa do valor.
- Superada por L-27: o freio automático saiu; o custo passou a correr durante a Sprint, e quem para é o
  operador.

## L-25 · Arquivos de mesmo nome pedem backups de nomes diferentes

- **O que aconteceu:** dois arquivos com o mesmo nome, em pastas diferentes (o `bridge.yaml` da raiz e o do
  modelo em `templates\`), foram copiados para a pasta de backup com o nome do arquivo mais a data. A segunda
  cópia sobrescreveu a primeira, e a restauração usou o backup errado: por cerca de 2 minutos, o arquivo da raiz
  ficou com o conteúdo do modelo, até ser restaurado do git.
- **A regra que nasceu:** o nome do backup leva o caminho de origem (ex.: `bridge.yaml-raiz.<data>` e
  `bridge.yaml-templates.<data>`), e antes de restaurar confere-se o conteúdo do backup, não só o nome.

## L-26 · O teste que guarda um arquivo pode morar noutra pasta

- **O que aconteceu:** um guia do `docs\` mudou numa tarefa, e o commit saiu com os testes das pastas que pareciam
  ligadas a ele (ajuda, iniciar, ponte) passando. A regra dos blocos de comando dos guias fica em
  `tests\install\`; ela só falhou na suíte inteira, na tarefa seguinte, e a correção precisou de mais um commit.
- **A regra que nasceu:** antes do commit de uma tarefa, rodar os testes que leem os arquivos mudados, achados pelo
  nome do arquivo (ex.: `grep -rl "docs" tests`), não pela pasta; na dúvida, a suíte inteira.

## L-27 · O freio automático interrompe sem conclusão; quem para é o operador

- **O que aconteceu:** noutro projeto, o freio automático de custo interrompeu uma Sprint, e a execução se perdeu sem
  conclusão (motivo do Product Owner).
- **A regra que nasceu:** nenhuma Sprint para sozinha por custo. O custo corre na tela durante a Sprint, o aviso só muda a
  cor e avisa, e quem decide parar é o operador, de preferência **no fim da tarefa em curso** (termina a tarefa, grava no
  git e escreve o bilhete parcial); "agora" fica para a pressa. O número da tela é conferido no fim com o custo final.
- **Nota:** a parada automática voltou, mas só por escolha do operador e só no fim da tarefa:
  nasce desligada, liga-se na aba Configurações com um limite em dólares, e ao chegar nele faz o mesmo caminho do botão
  Parar no fim da tarefa (termina a tarefa, grava no git, bilhete parcial). Nunca corta a Sprint no meio; sem número do
  contador, avisa e não age.

## L-28 · O chat entregou e não voltou

- **O que aconteceu:** num projeto novo, a primeira Sprint terminou em poucos minutos, mas o chat não voltou para buscar
  o bilhete de volta: o Product Owner precisou perguntar. O método dizia "entregar e consultar depois", sem dizer quem nem
  quando, e o Claude Code não consegue chamar o chat.
- **A regra que nasceu:** o chat acompanha a Sprint até o fim. Ao entregar, agenda na mesma resposta uma volta à
  conversa e diz a hora ao Product Owner; na volta, consulta o andamento e, terminado, lê o bilhete, confere e responde sem
  esperar a pergunta. Sem como agendar, diz isso e o Product Owner escreve "terminou". A regra vem pronta nas instruções de
  toda instalação e a ponte a lembra em cada resposta (`knowledge-bridge\regras\trabalho.md` §9).
- **O que se somou depois:** uma volta agendada mandava publicar, com base num sim dado antes, e o modo automático do
  Claude a barrou. A volta passou a só conferir e contar: a mensagem agendada pede só isso, e na volta o chat não
  entrega outra Sprint, não junta branch e não publica, mesmo com um sim dado antes. O que depende do Product Owner fica
  preparado, à espera da resposta dele.

## L-29 · A suíte que não coube num comando parou a Sprint

- **O que aconteceu:** numa Sprint curta, a suíte inteira passou do tempo de um comando. O comando foi para segundo
  plano, à espera do aviso de fim, e o turno do Claude Code terminou. Numa execução pela ponte o aviso não chega: a
  Sprint parou sem bilhete de volta e precisou ser entregue de novo.
- **A regra que nasceu:** a suíte que não cabe se divide em comandos que cabem (uma pasta por comando; a pasta que
  passa do limite, um arquivo por comando; o arquivo que passa, em partes), cada um em primeiro plano e com o tempo
  medido; o turno nunca termina com comando em segundo plano (`knowledge-bridge\regras\trabalho.md` §10). Completa a
  L-09.
