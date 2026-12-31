# tools-bridge\ponte · a ponte entre o Claude do chat e o Claude Code

## 1. O que é

Um servidor MCP pequeno (stdio) ligado ao Claude Desktop do dono. Com ele, o Claude do chat entrega o bilhete ao
Claude Code, acompanha o lote, lê o bilhete de volta, responde no meio do lote e interrompe, sem o dono carregar
bilhetes de uma janela para a outra.

O trabalho roda num **executor destacado** (`executor.py`): um processo à parte, que no Windows nasce fora do grupo
de processos do Claude Desktop (`grupo.py`, pelo `Win32_Process.Create`) e segue rodando com o Claude Desktop fechado.
**Quando o Claude Desktop se atualiza sozinho, a Sprint segue rodando** (provado numa reencenação da atualização, com o Claude Desktop fechado à força e um programa de teste iniciado do mesmo jeito que a Sprint). Se o caminho novo não der (um antivírus ou uma política que barra o WMI), a Sprint nasce como antes, dentro do grupo, e cai numa atualização: a resposta da
entrega diz isso em `aviso_atualizacao`, e o doctor mostra o motivo. Se ela nasce pelo caminho novo, mas a ponte não
consegue ler o grupo para conferir, segue assim, e o `aviso_atualizacao` diz que não deu para confirmar, com o motivo. Ele roda o Claude Code pelo Agent SDK, com o login do dono (assinatura, nunca a API), em
modo automático, na raiz do projeto, com o `CLAUDE.md`, a memória e as permissões do projeto valendo.

Tudo o que é do projeto vem do **`bridge.yaml`** na raiz do auto-bridge:

| Campo | Para quê |
|---|---|
| `projeto.nome` | aparece nas instruções do servidor |
| `projeto.pasta` | raiz onde o Claude Code roda, a partir da pasta do `bridge.yaml` (`"."` no próprio modelo; `".."` quando o auto-bridge é subpasta do projeto) |
| `mcp.servidor` | nome do servidor no `claude_desktop_config.json`; único por projeto |
| `mcp.prefixo_tools` | prefixo das tools (ex.: `ponte_ab_` → `ponte_ab_entregar`); dois projetos no mesmo Desktop não colidem |

Sem `bridge.yaml`, ou com um desses campos faltando, a ponte recusa e diz o arquivo e o campo.

Arquivos:

| Arquivo | Para quê |
|---|---|
| `configuracao.py` | lê e confere o `bridge.yaml`; entrega raiz, pasta de notas e nomes |
| `servidor.py` | o servidor MCP com as sete ações |
| `ponte.py` | registro das execuções, uma por vez, leitura do bilhete e do andamento |
| `executor.py` | roda o Claude Code pelo Agent SDK e grava os eventos |
| `grupo.py` | no Windows, inicia o executor (e o observa da entrega) fora do grupo de processos do Claude Desktop, pelo `Win32_Process.Create`, e confere se saiu |
| `acompanhar.ps1` | a janela ao vivo |
| `registrar.py` | registra (ou remove) a ponte no Claude Desktop |
| `diagnostico.py` | as conferências em Python do doctor (seção 3.1); só lê |

Com `tester: true`, o executor sobe o tester (`tools-bridge\tester\tester.py`, um programa que não gasta modelo),
entrega ao Claude Code os recados dele e só fecha a Sprint com o último commit de código passando. Com
`execucao.suite_completa: no_fim`, cada commit roda só as partes rápidas, e o fechamento pede a suíte inteira no
último commit de código, se ninguém pediu: só ela fecha. O tester que ainda não gravou o primeiro estado ganha alguns
segundos antes de "não rodou"; o tester que morre no meio deixa a Sprint esperando resposta, sem veredicto. O guia 03
("O tester mais econômico") e o `knowledge-bridge\regras\trabalho.md` (§10.1) contam a regra.

## 2. As ações

Os nomes abaixo usam `<p>` para o `mcp.prefixo_tools` do projeto.

| Ação | O que faz |
|---|---|
| `<p>entregar(mensagem, liberar, janela)` | Entrega o pedido (ex.: "Leia o último bilhete no fim de bridge-notes/ponte.md e execute o lote 3.") e devolve na hora o id da execução. Recusa se já houver uma rodando. Antes de criar a execução, confere o `bridge.yaml` que está no disco: se ele não carrega ou a parada automática (`custo.parada_lote_usd`) é inválida, recusa com o campo, o valor, o motivo e o que fazer, sem criar nada; aviso de custo (`custo.teto_lote_usd`) inválido não recusa e volta em `avisos_configuracao`. Confere o último bilhete do chat contra o molde e devolve os achados em `avisos_molde` (só avisa, nunca bloqueia). O campo `proximo` diz ao chat o que fazer em seguida (seção 2.1). |
| `<p>andamento()` | Estado da última execução, início, fim, custo, últimos eventos e os itens do lote no `andamento.md`. Acusa **PAROU** quando o processo morreu com o estado "rodando" (e grava no estado; no processo que o doctor sobe, só conta). Com `vazia: true`, a execução voltou vazia: zero turnos, sem erro e sem bilhete novo, nada feito. `tokens` e `modelo` vêm do `estado.json`: o modelo desde o começo da sessão; os tokens só no fim (o Agent SDK só os manda no resultado final). Sem fonte, `null` com o motivo em `tokens_motivo` e `modelo_motivo`; nunca estimados. `arquivo_revisao` é o caminho onde o chat grava o resultado da revisão desta execução (`bridge-notes\revisoes\<id>.json`), e `revisao_gravada` diz se ele já existe. O campo `proximo` muda com o estado (seção 2.1). |
| `<p>bilhete()` | O último bilhete Claude Code → Claude do chat do `bridge-notes\ponte.md`, inteiro. |
| `<p>responder(mensagem, liberar, janela)` | Continua a mesma sessão do Claude Code (quando o lote parou esperando o dono). Recusa se a execução ainda estiver rodando. O `proximo` é o mesmo do `<p>entregar`. |
| `<p>parar()` | Interrompe a execução em curso. Devolve a hora da parada, o último item feito e o primeiro sem `[x]` do andamento, e se a trava ficou livre. A sessão continua disponível para o `<p>responder`. |
| `<p>placar(execucao)` | O placar gravado de uma execução (`bridge-notes\placares\<id>.json`), ou o mais recente sem `execucao`: custo equivalente, tokens, turnos, tempo e modelo do lote; um item por commit, com arquivos e linhas +/-; testes vistos nos eventos. Sem placar gravado, diz isso e o comando que gera. Só lê. |
| `<p>checar()` | Roda as checagens de `tools-bridge\checagens\` no último par de bilhetes do `ponte.md` e no código versionado: molde, cruzada (itens, tabela, requisitos no DET, bilhete de volta) e atalhos (`shortcut:`). Devolve o relatório com cada achado e a linha. Só lê. |

Parâmetros:

- **`liberar`** (padrão: nada). Tudo o que o lote não usa fica bloqueado: perguntas na tela, planos, agendamentos,
  busca na web, navegador e os conectores da conta. Com o aval do dono, por lote: `"web"` libera WebSearch e
  WebFetch; `"navegador"` liga o Claude in Chrome. Sem `liberar`, o `<p>responder` herda o da execução de origem.
- **`janela`** (padrão falso: a tela padrão é a página Ao vivo do observa). `janela=True` abre também a janela do PowerShell com a
  execução ao vivo (seção 4). Se a janela não abrir, a entrega segue e a resposta traz o motivo e o comando para
  abrir à mão.
- **`pagina`** (na resposta, sempre). Depois de lançar o executor, entregar e responder rodam o `start.ps1` da raiz
  do auto-bridge: ele sobe o observa se preciso e abre a página **Ao vivo** no navegador; se a página já está
  aberta (pediu dados nos últimos 90 s), não abre outra, e a própria aba se destaca. O campo traz o endereço
  (`http://127.0.0.1:<porta>/ · navegador: …`) ou o motivo de não ter aberto. Espera no máximo 15 s, sem herdar o
  stdout do servidor MCP, e nunca derruba nem atrasa a entrega além disso.

Proteção: se a variável `ANTHROPIC_API_KEY` estiver definida no ambiente, entregar, responder e o executor
**recusam**, com o motivo: o Claude Code cobraria pela API em vez da assinatura. A ponte nunca apaga a variável.

### 2.1 O chat volta sozinho (`proximo`)

O Claude Code não consegue chamar o chat: quem volta para buscar o resultado é o chat. Por isso a resposta do
`<p>entregar` e do `<p>responder` traz, no campo `proximo`, nesta ordem: agende agora, nesta mesma resposta, uma volta a
esta conversa para daqui a 10 minutos e diga a hora ao dono, e a mensagem agendada pede só conferir e contar o
resultado; na volta, `<p>andamento`; terminado, `<p>bilhete`, confira e responda sem esperar a pergunta; na volta, o
chat não entrega outro lote, não junta branch e não publica, mesmo com um sim dado antes (o que depende do dono fica
preparado, à espera da resposta dele); sem ferramenta de agendar, diga isso e peça ao dono para escrever
"terminou" quando o observa mostrar o fim. O texto nunca cita o nome de uma ferramenta de agendar: ele muda com a
versão do Claude Desktop. Esse é o texto com a autonomia desligada (abaixo).

**A autonomia do chat.** `<p>entregar`, `<p>responder` e `<p>andamento` devolvem `autonomia` (true ou false): o campo
`autonomia` do `bridge.yaml`, lido do disco a cada chamada (mudar o valor vale na consulta seguinte, sem reiniciar o
Claude Desktop). Ausente vale false; outro valor vale false, com o aviso em `avisos_configuracao` (entregar e
responder) e em `aviso_autonomia` (andamento). Com false, o `proximo` é o de sempre. Com true, a mensagem agendada pede
conferir, revisar e, passando em todos os critérios, seguir a fila: terminado, revisar pelos critérios do
`trabalho.md` §9, gravar a revisão, levar o card a Entregue e entregar o próximo lote da fila aprovada pelo dono, com a
junção no item 1, contando ao dono o que aprovou; falhando um, ou sem próximo lote, parar e contar. Com os dois
valores, nunca: publicar no GitHub público, reiniciar programa, aprovar pedido de permissão, contornar passo barrado,
seguir lote parado, com erro, vazio ou esperando.

O `proximo` do `<p>andamento`, conforme o estado (com true, só rodando e terminado mudam):

| Estado | `proximo` |
|---|---|
| rodando | uma linha ao dono e outra volta agendada, para daqui a 10 minutos, com a hora (com true, a mensagem agendada pede conferir, revisar e seguir a fila) |
| terminado | ler o bilhete com `<p>bilhete`, conferir os arquivos e o git e responder sem esperar a pergunta; voltar não é aprovar: nada de outro lote, junção ou publicação (com true: revisar pelos critérios e, passando em todos, seguir a fila aprovada) |
| esperando resposta | ler o bilhete parcial, explicar o que ele pede e dizer o que o dono decide; a resposta vai com `<p>responder` |
| esperando, com `vazia` | contar ao dono que a execução voltou vazia e nada foi feito (não é uma pergunta do Claude Code); reenviar a mesma mensagem com `<p>responder` só com o sim do dono; a volta agendada nunca reenvia sozinha |
| parado | explicar onde parou e dizer o que o dono decide |
| PAROU | explicar o último evento e o primeiro item sem `[x]` e dizer o que o dono decide |
| erro | explicar o motivo e dizer o que o dono decide |
| sem execução | nada a acompanhar |

As instruções do servidor e a descrição do `<p>entregar` dizem o mesmo em uma frase: o que a volta faz depende do
campo `autonomia` (false, só confere e conta o resultado; true, revisa e segue a fila aprovada).

## 3. Instalar e desfazer

Ambiente (uma vez, na raiz do auto-bridge):

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
uv sync --project tools-bridge
#pronto
```

Registrar a ponte no `claude_desktop_config.json` (Python de `tools-bridge\.venv` e `servidor.py` em caminho
completo, com o nome do `bridge.yaml`), com backup do arquivo antes de mudar. Rodar de novo não duplica nada:

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
tools-bridge\.venv\Scripts\python.exe tools-bridge\ponte\registrar.py
#pronto
```

Depois, **reinicie o Claude Desktop** (pela bandeja: Sair, e abra de novo). Toda mudança em `tools-bridge\ponte\`
só vale depois desse reinício.

Desfazer (tira só este servidor do config, com backup ao lado; só se o `servidor.py` registrado com esse nome
for o desta cópia: o de outra pasta fica, com um aviso). Para tirar o método inteiro de um projeto, use o
`uninstall.ps1` do modelo, que roda este passo com `--remover --raiz <cópia>`:

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
tools-bridge\.venv\Scripts\python.exe tools-bridge\ponte\registrar.py --remover
#pronto
```

### 3.1 Conferir a instalação: o doctor e o diagnostico.py

O **`doctor.ps1`**, na raiz do auto-bridge, confere a máquina e a cópia e só lê: Windows, PowerShell, git, uv, o
`tools-bridge\.venv`, Claude Code, Node, Backlog.md, Claude Desktop e a `ANTHROPIC_API_KEY`. Quando o `.venv`
existe, ele chama o **`diagnostico.py`** (esta pasta), que faz as conferências em Python: o `bridge.yaml` carrega
e os limites de custo valem (a mesma regra que a entrega usa para recusar: limite inválido sai em ❌ com o campo,
o valor e o motivo), o quadro do Backlog.md, as instruções sem `{{ }}` sobrando, as linhas do método no
`CLAUDE.md` e no `.gitignore` do projeto, o registro no Claude Desktop sem colisão de nome nem de prefixo, a porta
do observa, as revisões do chat em `bridge-notes\revisoes\` (a mesma regra da página: arquivo com defeito
sai em ⚠️, com o arquivo e o motivo), o CRLF e as checagens. Cada linha sai com ✅, ⚠️ ou ❌; em cada ⚠️ ou ❌, a linha de baixo diz o que
fazer. O botão **Conferir instalação**, na aba Configurações do observa, roda o mesmo doctor.

**A prova pelo stdio:** o diagnóstico sobe o `servidor.py` desta cópia como o Claude Desktop faria (com o Python do
`.venv` e o `bridge.yaml` da raiz), lista as ferramentas, confere as sete com o prefixo do `bridge.yaml`, chama só a
do andamento e encerra o processo, com limite de 60 s. Sai ✅ com o número de ferramentas, ou ❌ com o motivo (não
subiu, não respondeu no limite, prefixo trocado, andamento com erro). Nunca entrega, para nem grava nada: o processo
sobe com `PONTE_SO_LEITURA=1`, e o andamento conta o **PAROU** de uma execução com o processo morto sem gravá-lo na
execução (no chat, o andamento segue gravando).

**Quando usar:** depois de instalar ou de mudar o `bridge.yaml`; antes de entregar o primeiro lote numa máquina; e
quando a ponte não aparece no chat ou uma entrega é recusada pela configuração. Na raiz do auto-bridge:

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\doctor.ps1
#pronto
```

Saída 0 sem ❌; 1 com algum ❌. O `diagnostico.py` também roda sozinho:
`tools-bridge\.venv\Scripts\python.exe tools-bridge\ponte\diagnostico.py`.

## 4. Acompanhar ao vivo

A tela padrão é a página **Ao vivo** do observa (`.\start.ps1`, campo `pagina` acima). A aba **Terminal** do observa
mostra o lote como conversa corrida do Desenvolvedor ou do Revisor: o pedido, as falas inteiras (o executor grava a
fala inteira, com um teto de 20 mil caracteres, ao lado do resumo de 300 que o resto usa) e cada ação com o resumo do
resultado. Ela não mostra conteúdo de arquivo nem a saída inteira dos comandos, só o resumo que o `eventos.jsonl` já
guarda; o status da ponte segue devolvendo o resumo. Só lê: a rota `GET /api/terminal` só aceita GET, com as mesmas
guardas das outras rotas do observa, também com `--rede`, e a página só pede o que ainda não tem. Com `janela=True`, a cada
entrega e resposta abre também a janela **Ponte ao vivo · Fase N · Lote M** (ou **Onda N · Lote M**) com a
execução certa. A etapa e o lote vêm da linha `Fase: N · Lote: M` (ou `Onda: N · Lote: M`) logo abaixo do cabeçalho
do último bilhete do chat no `bridge-notes\ponte.md`, lida na entrega e gravada no `pedido.json` (sem a linha:
`? · Lote ?`). Toda linha começa com a data e a hora do computador:

```text
03/05 12:20:04  Início     Fase 2 · Lote 1 · sessão 5f2c…
03/05 12:20:05  Claude     Vou começar pelo item 1.
03/05 12:20:07  Leitura    tools-bridge/ponte/ponte.py
03/05 12:20:31  Edição     tools-bridge/ponte/ponte.py (+42 -10)
03/05 12:21:02  Comando    uv run --project tools-bridge pytest tests/ponte -q
03/05 12:23:40  Resultado  112 passed
03/05 12:23:45  Commit     a1b2c3d Fase 2 · Lote 1 · item 1/6: ...
03/05 12:26:31  ...        ainda rodando · sem novidade há 2 min · último: pytest
03/05 12:31:10  PAROU      o processo não existe mais · último evento 12:24:31 · item 2 sem [x]
```

| Linha | O quê |
|---|---|
| Início | etapa, lote, sessão e modelo do Claude Code, em laranja (#D97757; sem cor de 24 bits no console: amarelo-escuro) |
| Claude | o que o Claude Code escreveu |
| Leitura | arquivo lido |
| Edição | arquivo editado, com linhas acrescentadas e tiradas (+N -M) |
| Comando | comando rodado (só a primeira linha, cortada em cerca de 100 caracteres) |
| Resultado | resumo do que o comando devolveu: a linha do pytest ou do ruff só se o comando rodou pytest ou ruff; nos outros, a última linha da saída (em vermelho se deu erro) |
| Commit | hash e mensagem de cada commit |
| Ferramenta | as outras ações (busca, agentes…) |
| ... | batimento: a cada 2 min sem evento novo, confere se o processo está vivo |
| PAROU | o processo não existe mais com o estado "rodando": último evento e primeiro item sem `[x]` |

A linha Início traz o modelo da sessão. Rodando, o batimento lembra que os tokens só chegam no fim. No fim:
"terminou (custo, duração)", com o modelo e os tokens do `estado.json`, e a janela espera uma tecla. Sem fonte, "—" com
o motivo entre parênteses. **Fechar a janela não para nada**: o executor segue
sozinho. Nada de segredo vai para o log (chaves, senhas e tokens viram `***`).

Reabrir a qualquer hora, na raiz do auto-bridge (execução mais recente, ou uma em particular com `-Id`):

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
.\tools-bridge\ponte\acompanhar.ps1
#pronto
```

## 5. Regras de uso

- **Só com o "pode mandar" do dono:** o Claude do chat só entrega um lote depois do sim do dono ao escopo.
- **Uma execução por vez.** Com uma rodando, outra entrega é recusada.
- **Com a ponte em uso, sem Claude Code à mão** no mesmo projeto.
- **Um lote por entrega.**
- **O chat acompanha até o fim:** ao entregar, agenda a volta e diz a hora ao dono; na volta, segue o `proximo`.
- **Tudo como sempre:** bilhete de volta no fim do `bridge-notes\ponte.md`, `andamento.md` com a hora real, commit e
  push a cada item.
- Dúvida no meio do lote vai num bilhete parcial ("lote N parcial: esperando …"); a resposta volta pelo
  `<p>responder`, na mesma sessão.

## 6. Onde ficam as coisas

Cada execução tem a sua pasta em `bridge-notes\execucoes\<id>\` (o id começa pela data e hora), **fora do git**:

| Arquivo | Conteúdo |
|---|---|
| `pedido.json` | a mensagem, a sessão a continuar, a execução de origem, o que foi liberado, a etapa e o lote |
| `estado.json` | estado, início, fim, pid, sessão, custo, turnos, erro, hora da parada, o PAROU e `vazia` (a execução voltou com zero turnos: nada foi feito) |
| `eventos.jsonl` | os eventos resumidos, um por linha (o que a janela mostra) |
| `saida.md` | o texto final da execução |
| `stderr.log` | a saída de erro do Claude Code |
| `parar` | o sinal da ação parar |

Estados: rodando · esperando resposta · terminado · parado · erro.

## 7. Testes

Sem chamar o modelo (cliente falso do SDK, `PONTE_SDK_FALSO=1`) e sem tocar no config real do Desktop nem na janela
de verdade. Só no modelo: a cópia de um projeto não leva a pasta `tests\`.

A suíte inteira passa do limite de um comando do Claude Code (`execucao.timeout_testes_s`, 590 s): ela roda em
partes, cada uma num comando e em primeiro plano (`knowledge-bridge\regras\trabalho.md` §10). Uma pasta por comando;
as pastas `install` e `observa`, um arquivo por comando; o `test_uninstall.py`, que sozinho chega perto do limite, em
duas partes que somadas dão o arquivo inteiro. O bloco abaixo roda as partes uma depois da outra, na raiz do modelo:

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
'ajuda', 'checagens', 'iniciar', 'placar', 'ponte', 'publicar' | ForEach-Object { uv run --project tools-bridge pytest "tests\$_" -q }
Get-ChildItem tests\install\test_*.py, tests\observa\test_*.py -Exclude test_uninstall.py | ForEach-Object { uv run --project tools-bridge pytest $_.FullName -q }
uv run --project tools-bridge pytest tests\install\test_uninstall.py -q -k "volta or recusa or conferir"
uv run --project tools-bridge pytest tests\install\test_uninstall.py -q -k "not (volta or recusa or conferir)"
#pronto
```

`tests\ponte\test_ponte.py` cobre o registro das execuções, a trava, o executor, o log detalhado, as proteções e o
servidor pelo stdio; `tests\ponte\test_acompanhar.py` roda o `acompanhar.ps1` com eventos falsos;
`tests\ponte\test_configuracao.py` cobre o `bridge.yaml`; `tests\ponte\test_registrar.py`, o registro no Desktop
com um config falso; `tests\ponte\test_diagnostico.py`, as conferências do doctor, com a prova pelo stdio.
