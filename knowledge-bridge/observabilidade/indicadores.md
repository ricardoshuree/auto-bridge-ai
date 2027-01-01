# Observabilidade · indicadores O0 a O6

| Campo | Valor |
|---|---|
| Versão | 0.13 |
| Data | 26/12/2026 |
| Fonte | `knowledge-bridge\ciclo\ciclo.md`; `knowledge-bridge\origens\telemetria-claude-code.md` |
| Origem | Ponytail (ideia da band e do board local: custo, tokens, tempo, testes) + telemetria nativa do Claude Code + nosso método (número medido, nunca estimado) |
| Escopo | Genérico. Os tetos de custo de cada projeto ficam no `bridge.yaml` (`custo.teto_lote_usd`, `custo.teto_onda_usd`). |

Cada etapa do ciclo (`knowledge-bridge\ciclo\ciclo.md`) tem um bloco de indicadores. O O6 de uma Release alimenta o O0 e o
O2 da seguinte: o teto de custo da próxima Sprint nasce de custo medido.

---

## 1. Indicadores por etapa

| Bloco | Etapa | Indicadores | Fonte | Escopo |
|---|---|---|---|---|
| **O0 · Saúde da fila** | 0 · Backlog | Idade de cada Item do Backlog; Sprints gastos por tema contra o limite da regra de parada; custo acumulado da Release contra o teto | Backlog.md, `andamento.md`, Métricas | Release, tema, Item do Backlog |
| **O1 · Maturidade da especificação** | 1 · Refinamento | Versões do DET até o sim; dias da v0.1 à aprovação; perguntas abertas contra respondidas; achados da leitura a frio por tipo | Cabeçalho do DET, git log, seção de decisões | DET |
| **O2 · Orçamento da Sprint** | 2 · Sprint Planning | Teto de custo declarado; histórico medido das Sprints anteriores (quantos Métricas, mediana e maior da duração e do custo equivalente); tarefas por degrau da escada; pontos tocados por tarefa; achados do molde do bilhete (falta, sobra, fora do molde) e da checagem cruzada (tarefa sem requisito, requisito fora do DET) | Bilhete, histórico das Métricas, `molde.py` e `cruzada.py` (aviso no `entregar`, tool `<prefixo>checar`) | Sprint, tarefa |
| **O3 · Ao vivo, por tarefa** | 3 · Sprint | Tarefa N de M. **Por Sprint** (o SDK mede a execução inteira): custo equivalente, tokens, turnos, tempo, modelo; custo contra o teto e, com a parada automática ligada, contra o limite dela (parada no fim da tarefa, por escolha do operador). **Por tarefa** (git): commits, arquivos, linhas +/-. Testes: os da execução | Retorno do SDK (gravado no `estado.json` da execução), eventos da execução, git | Sprint (SDK, testes); tarefa (git) |
| **O4 · Métricas da Sprint** | 4 · Incremento | Custo equivalente da Sprint (US$), tokens, turnos, tempo e modelo; uma tarefa por commit, com arquivos, linhas +/- e o custo da tarefa; o custo do fechamento (depois da última tarefa) e o percentual de cada etapa na Sprint; testes da execução; contagem por status; tarefas com "não verificado" | Métricas gravadas pela ponte ao fim de cada execução em `bridge-notes\placares\<id>.json` (versionado), mostrado pela tool `<prefixo>placar` | Sprint; tarefa (git) |
| **O5 · Qualidade da entrega** | 5 · Sprint Review | Idas e voltas; achados por severidade; rodadas usadas contra o limite; tempo do bilhete de volta ao aprovado; tarefas do bilhete de volta por status e sem "não verificado" | Resposta ao bilhete pela ponte, Kanban, revisão gravada, `cruzada.py` no bilhete de volta (tool `<prefixo>checar`) | Sprint |
| **O6 · Board da Release** | 6 · Retrospectiva | Custo e tempo totais; Sprints; tarefas reabertas; dívida `shortcut:` aberta (arquivo:linha, motivo, Item do Backlog; fora do formato à parte); cortes da auditoria; comparação com a Release anterior | O0 a O5 somados; dívida pelo `atalhos.py` (tool `<prefixo>checar`) | Release |

## 2. Cuidados

- **Nenhum número estimado.** Cada indicador declara a fonte; sem fonte gravada, o valor é "—".
- **Número sempre com escopo:** Release, Sprint ou tarefa.
- **Custo equivalente, não fatura.** A ponte roda com o login do Claude Desktop, sem API key; o valor que o SDK devolve
  é preço de tabela, não o que se paga.
- **Nas etapas do chat (O0, O1), mede-se fluxo e decisão, não custo.**

## 3. O que fica de fora, e por quê

| Fora | Por quê |
|---|---|
| Custo das conversas do chat | Nenhuma tool expõe esse número; estimar quebraria o princípio do número medido. |
| Taxa de reuso de código | Sem fonte confiável. No lugar, o bilhete declara o degrau da escada (D1) de cada tarefa, contado no O2. |

## 4. Fonte dos números da execução

> **Decidido pelo Product Owner: (a) o retorno do Agent SDK.** A opção (b) fica de fora.
>
> **Granularidade:** o SDK mede **por execução** (uma Sprint): custo equivalente, tokens (entrada, saída, cache
> criado, cache lido), turnos, tempo (`duration_ms`, `duration_api_ms`) e modelo. **Por tarefa**, o que vem do git:
> commits, arquivos, linhas +/- (e o custo por tarefa, abaixo). Os testes são os da execução (o último resultado de cada comando de teste nos eventos).
>
> **Onde mora:** o executor da ponte grava esses números no `estado.json` da execução e, ao fim de toda
> execução, as Métricas em `bridge-notes\placares\<id-da-execução>.json` (versionado; só números, sem dado de cliente),
> com `tools-bridge\placar\placar.py`. A tool `<prefixo>placar` (no modelo, `ponte_ab_placar`) mostra as Métricas da
> última execução ou de uma indicada. Campo sem fonte fica `null` nas Métricas ("—" na tela), nunca estimado.
>
> **Custo por etapa:** quanto custou cada tarefa e quanto custou o
> fechamento (andamento, suíte, doctor, checagens e bilhete de volta, depois da última tarefa), para ver o peso do método.
> - **Fonte:** cada evento `commit` da execução leva `custo_usd`, o acumulado do contador naquele momento (sem número,
>   `null` e `custo_motivo`). As Métricas fazem a diferença: `itens[].custo_usd` = acumulado no commit da tarefa − acumulado no
>   commit de tarefa anterior (o primeiro conta desde o início da execução); `lote.custo_fechamento_usd` = custo final do
>   contador (o custo próprio, também numa continuação) − acumulado no último commit de tarefa. A soma das tarefas com o
>   fechamento é o custo final do contador. Nenhuma chamada nova ao modelo.
> - **Commit sem número de tarefa** antes da última tarefa: `null`, e o custo dele soma na tarefa seguinte; commit depois do
>   última tarefa: `null`, entra no fechamento. Sem dado (executor de antes, contador sem número, commit sem evento):
>   `null` com o motivo (`custo_motivo`, `custo_fechamento_motivo`); nunca uma média. Métricas de antes: "—" na aba Métricas.
> - **Commit nos eventos:** cada tarefa das Métricas traz `commit_nos_eventos`: `true` se o executor viu o commit (evento
>   `commit` com o mesmo hash), `false` se não viu (commit de outra pessoa no meio da Sprint, por exemplo: continua na
>   lista). Execução sem eventos: `null`, com o motivo em `commit_nos_eventos_motivo`. Métricas gravadas antes do campo
>   não o tem e segue legível.
> - **Limite:** o custo chega ao contador em blocos de alguns segundos (o Claude Code junta os eventos antes de mandar);
>   no commit, as últimas respostas podem ainda não ter chegado e entram na tarefa seguinte (ou no fechamento). A
>   fronteira entre duas tarefas pode variar uns centavos; o total da Sprint não muda.

## 4.1 Checagens

As checagens de `tools-bridge\checagens\` só leem e alimentam O2, O5 e O6:

| Checagem | O que confere | Indicador |
|---|---|---|
| `molde.py` | O bilhete do chat segue o molde: cabeçalho da ponte, linha Fase/Sprint (ou Fase/Lote), seções na ordem, tarefas numeradas contra o M do padrão de commit, `FIM DO BILHETE` | O2 |
| `cruzada.py` | Tarefa contra a tabela CHECAGEM CRUZADA; requisito citado contra o DET; no bilhete de volta, STATUS POR ITEM de 1 a M e a seção NÃO VERIFICADO | O2, O5 |
| `atalhos.py` | Marcadores `shortcut: <motivo> · <cartão>` em linha de comentário nos arquivos versionados | O6 |

O `entregar` roda o `molde.py` e devolve os achados em `avisos_molde`, sem bloquear. A tool `<prefixo>checar`
(no modelo, `ponte_ab_checar`) roda as três no último par de bilhetes e devolve o relatório, cada achado com a linha.

| Opção | Como funciona | Instala algo? | Situação |
|---|---|---|---|
| **(a) Retorno do SDK** · **escolhida** | A ponte lê custo, tokens e turnos direto da mensagem de resultado do Agent SDK e grava nas Métricas da Sprint | Não | Viável: a ponte do projeto de origem já grava custo e turnos por execução |
| (b) Telemetria OpenTelemetry nativa | `CLAUDE_CODE_ENABLE_TELEMETRY` e exportadores OTLP para um coletor local; Langfuse ou Grafana como painel | Sim (coletor e painel) | Fora (decisão do Product Owner). Só se o histórico em arquivo não bastar; painel externo é não-objetivo agora |

## 5. Onde os indicadores aparecem: módulo `tools-bridge\observa\`

Web local, **só de leitura**, na `execucao.porta_observa` do `bridge.yaml` (no modelo, 8701). Não grava nada: nem
Métricas, nem cache, nem log em arquivo. Feito uma tela por vez, com rascunho HTML
aprovado antes. **As três abas estão prontas**.

**Como sobe**, na raiz do auto-bridge (fica no ar até Ctrl+C; imprime o endereço):

```powershell
uv run --project tools-bridge python tools-bridge/observa/observa.py
```

`--porta` troca a porta só naquela vez; `--bridge-yaml` aponta outro `bridge.yaml`. O servidor (`http.server` da
biblioteca padrão) ouve só em `127.0.0.1`. Porta ocupada: erro visível com o processo que ocupa a porta, sem tentar outra porta.

**Rotas** (só GET; outro método → 405; id fora de letras, números, `-` e `_` → 400; id sem Métricas → 404; caminho
desconhecido → 404). As rotas só leem `bridge-notes\placares\*.json`, `bridge-notes\ponte.md`,
`bridge-notes\andamento.md` e, de cada `bridge-notes\execucoes\<id>\` com id válido, o `estado.json` e o
`eventos.jsonl` (este só pela rota `/api/ao-vivo`; `pedido.json`, `saida.md` e `stderr.log` continuam recusados; os dois
só lidos: o observa nunca os confere nem os regrava, como a ponte faz); dos Itens do Backlog do Backlog.md contam só os nomes em `bridge-notes\backlog\tasks\` (nenhum é
aberto):

| Rota | Devolve |
|---|---|
| `/` | A página (`observa.html`, sem dependência externa) |
| `/api/placares` | A lista das Métricas gravadas: id, etapa, Sprint (campo `lote`), início, fim, estado, custo, turnos, `duration_ms` |
| `/api/placar/<id>` | As Métricas gravadas, como está no arquivo |
| `/api/etapas/<id>` | Os pontos das 7 etapas da Sprint e o histórico do O2 |
| `/api/ciclo` | A aba Ciclo: a Sprint mais recente com os 7 pontos, o "agora", os 3 Gates e a linha O de cada etapa; Sprints por etapa; status das tarefas por Sprint |
| `/api/trilha` | A aba Trilha: uma linha por execução, as durações medidas, a projeção, a execução rodando e o intervalo entre Sprints |
| `/api/ao-vivo` | Os dados da aba Ao vivo (a primeira aba, a que abre em `/`; pedida a cada 2 s), da execução mais recente: tabela abaixo. A página mostra só o que a rota devolve: sem resposta, avisa a hora do último dado e esmaece a tela. O ícone da aba do navegador é um olho que pisca e olha para os lados, na cor da situação da Sprint (azul rodando, verde terminou, âmbar precisa de você, vermelho parou ou erro, cinza sem Sprint) |
| `/api/backlog` | A aba Backlog (cálculo em `tools-bridge\observa\quadro.py`, só leitura): o quadro de `kanban.pasta` (colunas na ordem dele; a desconhecida no fim) e os Itens do Backlog (id do cabeçalho, título, coluna, prioridade, responsável, descrição); por Item do Backlog, os bilhetes que o citam, com a especificação (linha DET), as tarefas, o **custo** (a soma das tarefas que citam o Item do Backlog; com um Item do Backlog só no bilhete e nenhuma tarefa citando Item do Backlog, o custo próprio das execuções da Sprint; senão `null` com o motivo) e a última rodada de testes da Sprint. Só abre arquivos dentro da pasta do quadro (e o `backlog.config.yml` da raiz que aponta para ela), nunca por atalho do sistema |
| `/api/saude` | A identidade do servidor, que o lançador confere antes de parar o processo: `app` ("observa"), `projeto` (do `bridge.yaml`), `pid` e `iniciado_em` (do próprio processo), `porta` e `rede` (da escuta) e `pagina_vista_ha_s` (segundos desde o último `/api/ao-vivo` pedido desta máquina, só em memória; null se nunca: o `start.ps1` só abre o navegador acima de 90 s); não lê arquivo nenhum. O `start.ps1` da raiz sobe, para e mostra o observa por ela (log em `tools-bridge\observa\.observa.log`, do próprio start) |

**Rede e guarda:** sem `--rede`, o observa ouve só em `127.0.0.1`; com `--rede`, ouve em
`0.0.0.0` e imprime os endereços (neste computador, pelo nome da máquina e pelo IP da rota padrão). Sem chave, senha
nem token (decisão do Product Owner); a liberação do firewall do Windows passa pelo `tools-bridge\observa\firewall.ps1`
(a regra da porta no perfil privado, numa janela de administrador: ao salvar a rede ligada e no `start.ps1` à mão). Em toda resposta (página, rotas, 404 e 405), conferido
a cada pedido: o cabeçalho `Host` (um só, `<nome>:<porta>`; aceita `127.0.0.1` e `localhost` e, só com `--rede`, o nome
e os IPv4 da máquina; ausente ou repetido → 400, desconhecido → 421) e o cliente (só rede privada: 127.0.0.0/8, 10/8,
172.16/12, 192.168/16, 169.254/16; fora → 403).

**`/api/ao-vivo`, a fonte de cada dado** (cálculo em `tools-bridge\observa\ao_vivo.py`; nada estimado; toda hora é a
gravada pela ponte, relógio da máquina):

| Dado | Fonte |
|---|---|
| Sprint, estado, início, fim | `estado.json` da execução mais recente (ordem do id) |
| `parou` | Estado `rodando` com o processo morto (o mesmo teste da ponte; o observa não regrava) |
| Agora e decorrido | Relógio da máquina do observa; decorrido = (fim, ou agora, ou o último evento se PAROU) − início |
| Tarefas com hora e estado | Seção "Itens do lote atual" (ou "Itens da Sprint atual") do `andamento.md` (hora = o HH:MM escrito na tarefa feita); a primeira sem `[x]` fica em curso, esperando ou parou, pelo estado da execução |
| Faixa medida | Execuções terminadas antes desta, com início e fim (Métricas e `estado.json`): mínimo, mediana, máximo e quantos; com menos de 2, `null` |
| Agentes | `eventos.jsonl`: o campo `agente` (o `parent_tool_use_id` do SDK) separa os subagentes; nome, papel e modelo vêm do evento `subagente` (a chamada da Agent); o fim, do `subagente_fim`. Sem o campo (execução antiga): tudo no principal |
| Trechos de atividade | `eventos.jsonl`: comando da hora do `comando` à do `retorno` com o mesmo `cmd`; testar (pytest ou ruff), git, ler e comando pelo texto do comando; leitura e edição com duração zero (o retorno não é gravado); pensar = o tempo entre um retorno e a ação seguinte do mesmo agente; esperar = o principal com subagente rodando |
| Resultado do teste | O resumo do retorno: falhou (erro, `failed` ou `error`), passou (`passed`) ou sem resultado |
| Passos | Cada fala (evento `texto`) com os eventos que vieram depois dela |
| Alerta | `estado.json`: esperando resposta (o motivo), PAROU, erro (o motivo); freio (`parado` com o motivo "freio de custo de US$ N atingido") só em execução antiga: o freio automático saiu do método, porque interrompia a Sprint sem conclusão |
| Custo final | `custo_usd` do `estado.json` só com a execução terminada (o Agent SDK só traz o custo no fim) |
| Custo correndo (painel) | `custo.json` da execução (o contador soma o `cost_usd` de cada evento `api_request` do Claude Code, recebido em 127.0.0.1): custo até agora, respostas do modelo, hora da última; o aviso é o `custo.teto_lote_usd` gravado no início da Sprint (`limites_lote`), e "passou" = custo ≥ aviso; a parada automática é o `custo.parada_lote_usd` gravado ali (desligada: `null`), e "chegou" = custo ≥ parada. Sem `custo.json` ou sem número: "—" com o motivo. No fim, a `comparacao` do `custo.json` (contador × custo final do SDK, numa continuação o custo próprio) e a diferença, sem correção |
| Parada (painel) | Pedidos na pasta da execução (`parar_no_item`, `parar`) e o `estado.json` (`recado_entregue_em`, `parado`, motivo; `parada_origem` operador ou limite, `limite_atingido_em` e `parada_inativa_motivo`, gravados pelo executor): nenhuma, pedida, recado entregue ou parado; o botão só para o cliente deste computador (`pode_parar`) |
| Linhas ilegíveis | Linhas do `eventos.jsonl` que não são JSON (a última pode vir pela metade enquanto o executor grava): ficam de fora e são contadas |

**Abas:**

| Aba | O que mostra |
|---|---|
| **Ciclo** | As 7 etapas e os 3 Gates do `ciclo.md`, da Sprint mais recente (a do último bilhete do chat no `ponte.md`): um ponto por etapa, o marcador "agora", a linha O de cada etapa com a fonte (medido, parcial ou "—" com a razão); tabelas "Sprints por etapa" (pela ponte, colados, com Métricas) e "Status das tarefas por Sprint" (STATUS POR ITEM de cada bilhete de volta). |
| **Trilha** | Cartões (Sprints medidas, duração mediana, faixa mín–máx, próxima Sprint); uma barra por execução, agrupadas por dia (duração = fim − início, relógio da ponte; custo ao lado); a linha da execução em curso ou da próxima Sprint com a projeção; o intervalo entre Sprints em tabela. |
| **Backlog** | "<projeto> · Backlog" no título e na aba do navegador; as colunas do quadro, a busca, cada Item do Backlog com número, prioridade e os testes da última Sprint que o cita (✓ ou ✗); detalhe ao clicar com especificação, bilhete, custo medido, testes e a descrição; Itens do Backlog ilegíveis listados com o erro; sem quadro, como pedir um. Atualiza a cada 5 s com a aba aberta. |
| **Métricas** | Seletores de etapa e Sprint (vindos da lista de Métricas); faixa das 7 etapas com um ponto por etapa; cartões O0 e O1 ("antes da Sprint · no chat · sem custo medido"); O2 (custo contra o teto gravado nas Métricas e a linha "Sprints anteriores"), O3 (tarefas, turnos, tempo, modelo), tokens e a última rodada de testes; tabela O4 por tarefa com o custo de cada tarefa (e o percentual da Sprint), a linha do fechamento e a de total; rodadas de testes; O5 e O6. Sem Métricas gravadas, um aviso e os valores "—". |

**Cores dos pontos** (aprovadas pelo Product Owner): verde feito; azul em curso; âmbar feito com ressalva ou acima
do teto; vermelho erro ou parado; cinza sem dado. Claro e escuro pelo sistema. Cada ponto só com fonte:

| Etapa | Ponto |
|---|---|
| 0 Backlog, 1 Refinamento, 2 Sprint Planning | Verde quando o `ponte.md` tem o bilhete do chat daquela Sprint; senão cinza |
| 3 Sprint | Pelo estado das Métricas: terminado verde (âmbar se acima do teto), rodando azul, esperando resposta âmbar, erro ou parado vermelho |
| 4 Incremento | Verde quando existe a volta da Sprint; âmbar se alguma tarefa de 1 a M não está DONE em STATUS POR ITEM; sem volta, cinza |
| 5 Revisar | Pelo resultado da revisão gravado pelo chat (`bridge-notes\revisoes\<id da execução>.json`, da execução mais recente da Sprint): sem correção obrigatória verde; com correção âmbar; sem o arquivo ou com defeito, cinza, com o motivo |
| 6 Retrospectiva | Cinza: sem fonte gravada |

**O2, histórico medido** (aprovado pelo Product Owner): a linha "Sprints anteriores" mostra quantos Métricas
gravados vêm antes da Sprint mostrada (ordem do id da execução) e, com 2 ou mais, a mediana e o maior valor da duração
(fim − início da execução, relógio da ponte; existe em todas as Métricas, ao contrário de `duration_ms`) e do custo
equivalente. Com menos de 2 Métricas anteriores, "—". Só números de Métricas gravadas; previsão de horário é da aba
Trilha.

**O que segue "—" na aba Métricas, e por quê:**

| Valor | Por quê |
|---|---|
| Itens do Backlog abertos (O0) | A aba Métricas ainda não conta os Itens do Backlog; o quadro inteiro aparece na aba Backlog (`/api/backlog`) |
| DET (O1), quando o bilhete do chat da Sprint não tem a linha `DET` com a versão | A versão vem só da linha `DET` do bilhete; sem ela, "—" com o motivo |
| Perguntas abertas (O1) | Sem fonte gravada |
| Revisão da Sprint (O5), sem o arquivo ou com defeito | O resultado vem só de `bridge-notes\revisoes\<id da execução>.json`, gravado pelo chat; sem ele, ou com defeito, "—" com o motivo |
| Ponto 6 | Sem fonte gravada do fechamento da Release |
| Dívida `shortcut:` (O6) | O `atalhos.py` lê o código, fora das fontes do observa; aparece pela tool `<prefixo>checar` e pelo doctor |
| Teto, tokens, tempo do SDK e modelo de Métricas antigas | As Métricas foram gravadas antes desses campos existirem (fica `null`, nunca estimado) |
| Sprints anteriores com menos de 2 Métricas | Mediana de um valor só não diz nada |

**Cores do Product Owner na aba Métricas** (aprovadas pelo Product Owner), como variáveis do CSS com um valor para cada tema
(o claro mais escuro, legível em fundo branco; contraste medido de 5:1 ou mais nos dois):

| Onde | Cor | Claro | Escuro |
|---|---|---|---|
| Valores de "Sprints da fase" (O0) e "Tarefas" (O3) | âmbar (`--warn`, o já aprovado) | `#c98a14` | `#c98a14` |
| Resultado de testes com falha ("failed", "FAILED", "error"), na última rodada e em cada rodada da Sprint | laranja (`--laranja`) | `#c2410c` | `#ff9a3c` |
| Resultado de testes aprovado ("passed" sem falha) | verde terminal (`--fosforo`) | `#15803d` | `#3dff6e` |
| Texto de Tarefa, Commit e Resumo da tabela O4 (tarefas e total; as colunas +/− ficam como estavam) | verde fósforo (`--fosforo`, o mesmo do verde terminal) | `#15803d` | `#3dff6e` |
| Custo total da fase (O6) | verde (`--ok`, o já aprovado) | `#2f9e5b` | `#2f9e5b` |

**Aba Ciclo: o "agora"**, só com fonte: execução da Sprint rodando → 3 Sprint; esperando resposta → 4 Incremento; bilhete de volta da Sprint existe e não há bilhete do chat mais novo → 5 Sprint Review; o mesmo, com nada rodando nem
esperando e todos os Itens do Backlog da linha `Card` do bilhete do chat na coluna de "Entregue" (`kanban.etapas.entregue` do
`bridge.yaml`, no quadro de `kanban.pasta`) → 6 Retrospectiva, com o Gate 3 e o ponto 5 verdes (o aprovado); bilhete
do chat sem execução → 2 Sprint Planning. Fora disso (por exemplo, execução terminada sem bilhete de volta, ou PAROU),
sem marcador, com a razão. Gates 1 e 2 verdes quando há bilhete do chat da Sprint. Na etapa 5, o resultado da revisão
separa três momentos: em revisão (sem revisão que valha), revisado sem correção obrigatória (ponto 5 âmbar: a vez é
do Product Owner) e com correção obrigatória (ponto 5 vermelho). O Gate 3 fica cinza até a revisão sem correção obrigatória,
âmbar aí e verde com o aprovado, sempre com o que falta na razão (a revisão, o Item do Backlog fora da coluna, Item do Backlog não achado,
bilhete sem Item do Backlog ou etapa sem coluna). A aba **Ao vivo** mostra o mesmo "agora" e os mesmos Gates no
bloco "Onde estamos", pela mesma regra; só ali, quando a execução parou, a etapa 3 fica em destaque, vermelha. As Sprints coladas na conversa, de antes da ponte, contam pelo `andamento.md`, não pelo
`ponte.md`.

**Aba Trilha: como projeta e o que não projeta.**

- Entram nas durações medidas só as execuções **terminadas** com início e fim (relógio da ponte). Execução com erro,
  parada ou esperando resposta aparece como barra cinza, fora da projeção.
- **Projeção só com 2 ou mais durações medidas:** mediana, mínimo e máximo. Com menos, "—".
- **Com uma execução rodando**, a linha dela mostra o tempo decorrido e o fim previsto em horário: início + mediana,
  faixa de início + mínimo a início + máximo (com o dia, se passar da meia-noite).
- **Sem execução rodando**, a linha "próximo" mostra só a duração projetada, sem horário: o início da próxima Sprint
  depende do Product Owner.
- Execução "rodando" com o processo morto aparece como **PAROU** (como a ponte mostra), sem projeção.
- **O intervalo entre Sprints** (fim de um → início do seguinte) é medido e mostrado em tabela, **nunca projetado**: inclui
  a revisão do chat, as decisões do Product Owner e as pausas.
- Se o tamanho das Sprints mudar, a projeção muda junto: ela não sabe quantas tarefas a próxima Sprint tem.

**O1 e O5 na aba Métricas.** O1: a versão do plano na linha `DET` do bilhete do chat daquela Sprint (por exemplo,
`v0.7`). O5: o resultado da revisão daquela Sprint, em verde sem correção obrigatória e em âmbar com correção ("sem
correção obrigatória · 2 sugestões · às 15:02"). Vale o arquivo da execução mais recente da Sprint, com etapa e Sprint
iguais aos dela; ilegível, campo obrigatório faltando, número negativo ou que não é inteiro: não conta como revisado,
com o motivo à vista. A nota é opcional. O observa só lê: quem grava é o chat (`knowledge-bridge\regras\trabalho.md`
§9). As linhas O1 e O5 da aba Ciclo dizem a mesma fonte.

Regras visuais: número sempre com escopo; sem visual de Kanban; valor sem fonte é "—" com a razão ao lado.

## 6. O que o método não mede

Limites já decididos; em cada um, o valor fica "—" ou fora da tela, nunca estimado.

| Não mede | Por quê |
|---|---|
| Custo e tempo do chat | Nenhuma tool expõe esses números (§3) |
| Tokens por tarefa | O SDK mede a execução inteira. O custo por tarefa vem do contador (§4); tokens por tarefa, não |
| Fatura real | O SDK devolve custo equivalente (preço de tabela), não o que se paga na assinatura (§2) |
| O que roda fora da ponte | Sem execução da ponte não há `estado.json` nem Métricas (Sprint colada à mão, trabalho no terminal) |
| Perguntas abertas do DET | Sem fonte gravada |
