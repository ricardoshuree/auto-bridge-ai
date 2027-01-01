# 02 · Primeiro projeto: do iniciar ao primeiro bilhete devolvido

> **O caminho curto é o prompt.** Abra o [`instalacao\guia-ilustrado.html`](instalacao/guia-ilustrado.html): três
> perguntas dizem o seu caso, e o texto para colar no Claude Desktop conduz a instalação inteira (máquina, cópia, registro, doctor e commit), com um comando só no
> PowerShell (`install.ps1 -Projeto`). Este guia continua valendo, passo a passo, para quem prefere fazer à mão.

Para quem já seguiu o `01-instalar-maquina-nova.md` (máquina com o `doctor.ps1` sem ❌). Neste guia, um projeto ganha
a sua cópia do auto-bridge, a sua ponte no Claude Desktop e o seu Project no chat, e recebe o primeiro bilhete: uma
Sprint de 1 tarefa que cria um arquivo de texto.

## Como ler este guia

Serve a dois leitores: uma pessoa (um consultor, por exemplo) e o Claude Code, lendo esta pasta. Cada passo diz
**quem faz** ("pessoa ou Claude Code", ou "só pessoa": login, reinício do Claude Desktop, pelo botão da aba Upgrade
ou à mão, Project, Add folder e aprovações), **onde** (PowerShell, chat ou tela do Claude Desktop), o bloco completo, o que esperar, o que fazer se
der errado e qual é o próximo passo.

Cada bloco de comando vem com a marca 🟢 logo acima: copie o bloco **inteiro** e cole no Windows PowerShell. A última
linha, `#pronto`, é um comentário que garante que a linha de cima rode ao colar. Os blocos **sem** a marca são
mensagens para colar no chat.

Rodado de ponta a ponta (registro da ponte, 1 reinício do Claude Desktop, Project, Add folder e o
primeiro bilhete devolvido em 58 s). O que mudou depois disso está em "Não verificado", no fim.

## Como as peças se ligam

- O **Product Owner** (você) decide e aprova.
- O **Claude do chat** (um Project no Claude Desktop) entende o pedido, escreve o bilhete e revisa a entrega.
- O **Claude Code** executa o bilhete na pasta do projeto, testa, faz commit por tarefa e devolve o bilhete de volta.
- A **ponte** é um servidor MCP registrado no Claude Desktop, um por projeto, que deixa o chat entregar o bilhete ao
  Claude Code e acompanhar a execução. As tools dela têm o prefixo do projeto (ex.: `ponte_mp_entregar`).
- A cópia do método fica dentro do projeto, na subpasta `auto-bridge\`; bilhetes, andamento e Métricas ficam em
  `auto-bridge\bridge-notes\`.

## Passo 1 · Os valores do projeto

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell.

Troque os valores entre aspas simples pelos do seu projeto e cole o bloco. Os blocos seguintes usam estas variáveis:
nada mais precisa ser editado. **Num terminal novo** (depois de fechar o PowerShell, por exemplo), cole este bloco de
novo antes de continuar.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
$modelo   = 'C:\project-claude\auto-bridge-ai'
$projeto  = 'C:\project-claude\meu-projeto'
$nome     = 'Meu projeto'
$servidor = 'ponte-meu-projeto'
$prefixo  = 'ponte_mp_'
$testes   = 'sem testes ainda'
$regra    = @('Dados de cliente nunca entram no git.')
"Projeto $nome em $projeto · ponte $servidor · tools $($prefixo)entregar..."
#pronto
```

- `$modelo`: onde o guia 01 pôs o modelo. `$projeto`: a pasta do projeto (existente ou nova).
- `$servidor`: o nome da ponte no Claude Desktop; único por projeto (letras, números, `-`, `_` e `.`).
- `$prefixo`: o começo do nome das tools; único por projeto (começa com letra; letras, números e `_`).
- `$testes`: o comando que roda os testes do projeto, na raiz dele (ex.: `poetry run pytest`). O Claude Code o roda
  em cada Sprint, então ele precisa funcionar ali; nenhum passo deste guia o executa. Sem testes ainda, deixe
  `'sem testes ainda'`.
- `$regra`: o que **nunca se corta** neste projeto, uma regra por item: `@('Regra um.', 'Regra dois.')`.
- Valores com acento, espaço e dois-pontos funcionam. **Não use aspas duplas dentro dos valores** (o PowerShell 5.1
  as perde ao passar para o Python); para uma aspa simples dentro do valor, escreva duas (`'d''água'`).
- **O que esperar:** a linha `Projeto … · ponte … · tools …entregar...` com os seus valores.
- **O próximo é** o passo 2.

## Passo 2 · A pasta do projeto, num repositório git

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
New-Item -ItemType Directory -Force $projeto | Out-Null
if (Test-Path (Join-Path $projeto '.git')) { git -C $projeto status --short; 'Já é um repositório git.' } else { git -C $projeto init }
#pronto
```

- **O que esperar:** projeto novo → `Initialized empty Git repository in …`; projeto que já usa git → a lista de
  arquivos alterados (pode ser vazia) e `Já é um repositório git.`
- **Se der errado:** `git` não é reconhecido → volte ao guia 01, passo 1.
- **O próximo é** o passo 3.

## Passo 3 · Copiar o método para o projeto (iniciar)

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell. **Roda:** `tools-bridge\iniciar\iniciar.py` do modelo.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd $modelo
& .\tools-bridge\.venv\Scripts\python.exe .\tools-bridge\iniciar\iniciar.py --destino $projeto --nome $nome --servidor $servidor --prefixo $prefixo --testes $testes @($regra | ForEach-Object { '--regra'; $_ }) --sem-perguntas
#pronto
```

- **O que esperar:** linhas `OK` com a cópia em `<projeto>\auto-bridge`, o `bridge.yaml`, as notas (`ponte.md`,
  `andamento.md`, `soul.md`, `CLAUDE.md`), o `CLAUDE.md` e o `.gitignore` da raiz do projeto e o quadro do
  Backlog.md, com as cinco colunas do método (**A fazer, Especificar, Em execução, Em teste, Entregue**; "A fazer" é a
  dos Itens do Backlog novos); nenhuma linha `AVISO` sobre `<sinais>` (o comando de testes e as regras já entraram no `bridge.yaml`, no
  `soul.md` e no `CLAUDE.md`); no fim, `Próximos passos, nesta ordem:`, um resumo dos passos 4 a 10 deste guia (lá
  as pontes se conferem no chat, e o Project e o Add folder vêm numa tarefa só). **Siga este guia**, que traz os blocos
  completos; a lista do iniciar serve para quem não o tem à mão. O iniciar
  **não** registra nada no Claude Desktop, não roda o `uv sync` e não faz commit.
- **Projeto que já existe:** o `CLAUDE.md` e o `.gitignore` da raiz que já existem ficam como estão, byte a byte; só
  ganham no fim as linhas que faltam, com o fim de linha do próprio arquivo (LF ou CRLF; misturado, o mais usado). O
  backup do original fica em `auto-bridge\x_backup\iniciar\`.
- **Projeto que já tem um quadro do Backlog.md:** o mesmo bloco de cima serve. Antes de gravar qualquer coisa, o
  iniciar procura o quadro na raiz do projeto (`backlog.config.yml` com `backlog_directory`, `backlog\config.yml` ou
  `.backlog\config.yml`). Achou: usa o quadro **onde está**, com os números e as colunas dele; não cria outro e não
  grava nada nele. No `bridge.yaml` da cópia, `kanban.pasta` sai com o caminho do quadro (relativo à raiz do projeto) e
  `kanban.etapas` com a coluna de cada etapa do método, só quando o quadro tem uma coluna de nome igual (sem diferença
  de maiúscula: "em teste" casa com "Em teste"). Etapa sem coluna fica `null`, e o iniciar avisa (`AVISO … não tem
  coluna de nome igual para: …`): troque o `null` pelo nome da coluna que faz o papel dela (ex.: `execucao: "Doing"`).
  O `doctor.ps1` mostra o quadro com ✅, ⚠️ se alguma etapa ficou sem coluna e ❌ se `kanban.pasta` aponta para uma
  pasta que não existe. `kanban.pasta` fora da raiz do projeto é erro do `bridge.yaml`.
- **Projeto com outro tipo de lista** (planilha, outro quadro): ela vira Itens do Backlog só com o seu sim, depois, no chat. Para
  não criar o quadro do auto-bridge agora, use o bloco abaixo no lugar do de cima. Com `--sem-quadro`, o iniciar não
  cria o quadro em `auto-bridge\bridge-notes\backlog\`, não pergunta o nome dele e não avisa que faltou; o
  `kanban.nome` do `bridge.yaml` sai preenchido com `<nome> · auto-bridge`. `--sem-quadro` junto com `--kanban` é
  erro, e nada é gravado. Sem quadro, o `doctor.ps1` mostra ⚠️ com o comando para criar.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd $modelo
& .\tools-bridge\.venv\Scripts\python.exe .\tools-bridge\iniciar\iniciar.py --destino $projeto --nome $nome --servidor $servidor --prefixo $prefixo --testes $testes @($regra | ForEach-Object { '--regra'; $_ }) --sem-quadro --sem-perguntas
#pronto
```

- **O que esperar (com `--sem-quadro`):** as mesmas linhas `OK`, sem a do quadro e sem `AVISO` sobre o Backlog.md
  (com um quadro achado na raiz, a linha `OK    quadro do projeto em …` aparece mesmo assim).
- **Se der errado:** `ERRO` → nada foi gravado; a linha diz o motivo. Os mais comuns: a pasta do projeto já tem um
  `auto-bridge\` (o projeto já foi iniciado); servidor ou prefixo inválidos ou iguais aos do modelo
  (`ponte-auto-bridge-ai`, `ponte_abai_`); `--testes` ou `--regra` vazios. Corrija o valor no bloco do passo 1, cole-o de
  novo e repita este passo. `AVISO … backlog … não encontrado`: o quadro não foi criado; o resto segue (guia 01).
- **O próximo é** o passo 4.

## Passo 4 · As ferramentas da cópia

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell, na pasta da cópia.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
uv sync --project tools-bridge
#pronto
```

- **O que esperar:** o uv cria `tools-bridge\.venv` e instala os pacotes (termina com `Installed N packages`).
- **Se der errado:** `uv` não é reconhecido → guia 01, passos 3 e 4.
- **O próximo é** o passo 5.

## Passo 5 · Registrar a ponte no Claude Desktop

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell, na pasta da cópia. **Roda:** `registrar.py` da cópia.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
& .\tools-bridge\.venv\Scripts\python.exe .\tools-bridge\ponte\registrar.py
#pronto
```

- **O que esperar:** `OK    <servidor> registrado em …\claude_desktop_config.json`, a linha do backup do arquivo
  anterior e `AVISO Reinicie o Claude Desktop (pela bandeja: Sair, e abra de novo).` Rodar de novo não muda nada
  (`já estava registrado`).
- **Se der errado:** recusa porque já existe um servidor com esse nome → outro projeto usa o mesmo `$servidor`: troque
  `mcp.servidor` no `auto-bridge\bridge.yaml` da cópia por um nome único e rode de novo.
- **O próximo é** o passo 6 (o reinício pedido pelo `AVISO` fica para o passo 8).

## Passo 6 · Conferir a cópia com o doctor

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell, na pasta da cópia. **Roda:** `doctor.ps1` da cópia.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
powershell -NoProfile -ExecutionPolicy Bypass -File .\doctor.ps1
#pronto
```

- **O que esperar:** nenhum ❌; entre os ✅, `bridge.yaml sem valor-modelo entre <sinais>`, `CLAUDE.md da raiz do
  projeto tem @auto-bridge/bridge-notes/CLAUDE.md`, `.gitignore da raiz do projeto com as linhas do método`,
  `ponte <servidor> registrada no Claude Desktop` e `a ponte responde pelo stdio: 7 ferramentas com o prefixo <prefixo>`
  (o doctor sobe a ponte como o Claude Desktop sobe, lista as ferramentas e encerra).
- **Se der errado:** cada ⚠️ e ❌ traz na linha de baixo o que resolve; a tabela do guia 01 explica cada um.
- **Depois, sem terminal:** com o observa no ar (guia 03, passo 3), o bloco **Conferir instalação**, no fim da aba
  Configurações, roda este mesmo doctor por um botão e mostra primeiro o que precisa de atenção.
- **O próximo é** o passo 7.

## Passo 7 · Commit da cópia no projeto

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell.

A cópia do método e os arquivos que o iniciar gravou na raiz precisam estar no git antes do primeiro bilhete; daí em
diante, os commits são do Claude Code.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
git -C $projeto add -A auto-bridge CLAUDE.md .gitignore
git -C $projeto commit -m "auto-bridge: cópia do método"
git -C $projeto status --short
#pronto
```

- **O que esperar:** o resumo do commit, com os arquivos criados; depois, nenhuma linha com `auto-bridge`,
  `CLAUDE.md` ou `.gitignore`. O `.venv`, as execuções e os backups ficam de fora, pelo `.gitignore`. Avisos sobre
  troca de `LF` e `CRLF` não impedem nada.
- **Se der errado:** `Please tell me who you are` → falta o `user.name` ou o `user.email` do git (guia 01, tabela do
  doctor).
- **O próximo é** o passo 8.

## Passo 8 · Conferir as pontes de todos os projetos e reiniciar o Claude Desktop

O Claude Desktop só enxerga a ponte nova depois de reiniciado, e o reinício derruba **todas** as pontes: uma Sprint
rodando em qualquer projeto seria interrompido. Por isso, antes, confira as pontes de **todos** os projetos, não só a
deste.

**8a · Pontes livres.** **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell. Procura execução rodando nos
projetos com auto-bridge da mesma pasta-mãe do projeto:

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
$pai = Split-Path -Parent $projeto
$rodando = @(Get-ChildItem -Path "$pai\*\bridge-notes\execucoes\*\estado.json", "$pai\*\auto-bridge\bridge-notes\execucoes\*\estado.json" -ErrorAction SilentlyContinue | Select-String -Pattern '"estado":\s*"rodando"' -List)
if ($rodando.Count -eq 0) { "Nenhuma ponte rodando nos projetos de $pai" } else { $rodando | ForEach-Object { "RODANDO: $($_.Path)" } }
#pronto
```

- **O que esperar:** `Nenhuma ponte rodando nos projetos de …`. A lista final do iniciar (passo 3) cita as pontes
  registradas no Claude Desktop: para uma ponte de projeto fora dessa pasta-mãe, ou que não seja do auto-bridge,
  confira no chat daquele projeto (só pessoa) com a tool de andamento dele (`<prefixo>andamento`).
- **Se der errado:** `RODANDO: …` → uma Sprint está em curso naquele projeto: espere terminar (o andamento dele mostra
  quando) e rode este bloco de novo. Se o processo já morreu, o andamento daquele projeto mostra **PAROU**.

**8b · Reinício.** **Quem faz:** **só pessoa**. **Onde:** bandeja do Windows. Fechar a janela não basta: na bandeja
(perto do relógio), clique com o botão direito no ícone do Claude → **Sair**. Depois, abra o Claude Desktop de novo
pelo menu Iniciar.

- **O próximo é** o passo 9.

## Passo 9 · O Project no Claude Desktop

- **Quem faz:** **só pessoa** (o bloco abaixo, que copia as instruções, pode ser do Claude Code). **Onde:** tela do
  Claude Desktop e PowerShell.

1. No Claude Desktop, crie um **Project** com o nome do projeto.
2. Copie as instruções do projeto para a área de transferência:

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
Get-Content -Raw -Encoding UTF8 (Join-Path $projeto 'auto-bridge\bridge-notes\soul.md') | Set-Clipboard
'soul.md copiado: cole nas Instruções do Project.'
#pronto
```

3. Cole nas **Instruções** do Project e salve. A pasta **não** se liga no Project: ela vai no chat, no passo 10.

- **O que esperar:** o Project com as instruções, que citam a ponte do projeto e as tools com o prefixo dele.
- **O próximo é** o passo 10.

## Passo 10 · O chat novo, a pasta e as tools

- **Quem faz:** **só pessoa** (o bloco que prepara a mensagem pode ser do Claude Code). **Onde:** tela do Claude
  Desktop.

1. Dentro do Project, abra um **chat novo** (depois do reinício do passo 8).
2. Ligue a pasta do projeto ao chat: **Add folder** → a pasta de `$projeto`. É por ela que o chat lê o repositório e
   grava o bilhete no `ponte.md`.
3. Prepare a mensagem de conferência:

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
$acoes = 'entregar', 'andamento', 'bilhete', 'responder', 'parar', 'placar', 'checar'
$tools = ($acoes | ForEach-Object { "$prefixo$_" }) -join ', '
"Confira duas coisas e responda só com o que encontrou: 1) você enxerga a pasta $projeto (liste a raiz e auto-bridge\bridge-notes\); 2) as tools da ponte aparecem: $tools." | Set-Clipboard
'Mensagem de conferência copiada: cole no chat.'
#pronto
```

4. Cole a mensagem no chat e envie.

- **O que esperar:** o chat lista a raiz do projeto e `auto-bridge\bridge-notes\` (`ponte.md`, `andamento.md`,
  `soul.md`, `CLAUDE.md`) e confirma as 7 tools com o prefixo do projeto.
- **Se der errado:** sem as tools → o Claude Desktop não foi reiniciado pela bandeja depois do registro (passos 5 e
  8), ou o doctor do passo 6 tem ❌ na ponte; sem a pasta → repita o Add folder neste chat.
- **O próximo é** o passo 11.

## Passo 11 · O primeiro bilhete

- **Quem faz:** o pedido e a aprovação são **só pessoa** (no chat); o resto é do chat e do Claude Code.
  **Onde:** chat do Project.

O caminho de toda Sprint, do pedido às Métricas:

1. **Pedido.** O bloco abaixo lê o bilhete de exemplo deste guia (na cópia do projeto), troca o nome, a pasta e o
   branch principal pelos do projeto e põe na área de transferência a mensagem que pede ao chat para gravá-lo:

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
$guia = [IO.File]::ReadAllText((Join-Path $projeto 'auto-bridge\docs\02-primeiro-projeto.md'), [Text.Encoding]::UTF8)
$bilhete = [regex]::Match($guia, '(?s)\x60{3}markdown\r?\n(.*?FIM DO BILHETE)').Groups[1].Value
$principal = git -C $projeto branch --show-current
$bilhete = $bilhete.Replace('C:\project-claude\meu-projeto', $projeto).Replace('Meu projeto', $nome).Replace('(sai de main)', "(sai de $principal)")
if (-not $principal) { 'ERRO: a pasta do projeto não está num branch (git branch --show-current não diz nenhum).' } elseif (-not $bilhete) { 'ERRO: bilhete de exemplo não encontrado no guia da cópia.' } else { ("Grave o bilhete abaixo, sem mudar o texto, no fim de auto-bridge\bridge-notes\ponte.md (depois de uma linha ---) e mostre-o para eu aprovar. Não entregue antes do meu sim.`r`n`r`n" + $bilhete) | Set-Clipboard; 'Pedido com o bilhete copiado: cole no chat.' }
#pronto
```

   Cole no chat e envie.
2. **Aprovação.** O chat grava o bilhete, mostra no bloco 🟪 e espera o seu "sim". Nada vai para o Claude Code sem
   ele. Para aprovar e entregar, cole no chat:

```text
Sim. Entregue o bilhete pela ponte e me diga o id da execução.
```

3. **Entrega.** O chat entrega pela tool `<prefixo>entregar` (abre uma janela do PowerShell que mostra a execução ao
   vivo). O Claude Code roda sozinho na pasta do projeto: lê o bilhete, confirma a linha `FIM DO BILHETE`, faz a tarefa
   e o commit.
4. **Acompanhamento.** Peça ao chat o andamento (`<prefixo>andamento`): as tarefas da Sprint aparecem em
   `auto-bridge\bridge-notes\andamento.md`.
5. **Bilhete de volta.** No fim, o Claude Code grava o bilhete de volta no fim do `ponte.md`
   (`🟪 BILHETE · Claude Code → Claude do chat`) e faz o commit do `ponte.md`; o chat o lê com `<prefixo>bilhete` e
   revisa a entrega para você.
6. **Métricas.** Ao terminar a execução, as Métricas da Sprint são gravadas em `auto-bridge\bridge-notes\placares\<id>.json`
   (custo equivalente, tokens, turnos, tempo, commits, linhas, testes); o chat mostra com `<prefixo>placar`. Esse
   arquivo fica fora do commit da Sprint: entra na tarefa 1 da Sprint seguinte.

O bilhete de exemplo (1 tarefa; sem push, porque este projeto não tem repositório remoto). A linha `Card: TASK-1` diz o
Item do Backlog do quadro de onde o bilhete nasce: todo bilhete cita o seu (sem ela, a checagem do molde só avisa, sem impedir a
entrega). Num projeto novo, peça antes ao chat: "crie o Item do Backlog TASK-1 no quadro: primeiro bilhete pela ponte". A linha
`Branch` diz o branch do Item do Backlog e de onde ele sai: o bloco do pedido troca `main` pelo branch principal do projeto (o
que `git branch --show-current` diz na pasta do projeto), e não há nada a trocar à mão.

```markdown
🟪 BILHETE · Claude do chat → Claude Code
Fase: 1 · Sprint: 1
Card: TASK-1
Branch: task-1-primeiro-bilhete (sai de main)

Assunto: primeiro bilhete do projeto, um arquivo de texto para conferir a ponte.
Origem: chat, Project "Meu projeto", com o sim do Product Owner.
Modo: pela ponte.
Pasta: C:\project-claude\meu-projeto
DET: ficha curta do primeiro bilhete (guia docs\02-primeiro-projeto.md).

LEITURA (inteiros, antes de começar)
- auto-bridge\bridge-notes\CLAUDE.md

ITENS (um commit por tarefa, sem push: o projeto não tem remoto; mensagem "Fase 1 · Sprint 1 · item k/1: <resumo>")

1. Arquivo de texto de conferência
   - Arquivos: criar ola-auto-bridge.txt na raiz do projeto, em CRLF, com a linha "Primeiro bilhete entregue pela ponte."
   - Escada: uma linha.
   - Teste por risco: dispensado: trivial.
   - Comando: git log --oneline -1
   - Saída esperada: o commit "Fase 1 · Sprint 1 · item 1/1: arquivo de texto de conferência", sem push.
   - Ponto de parada: o projeto não é um repositório git → parar e devolver.

ONDE PODE QUEBRAR
- Fim de linha: o arquivo sai em CRLF; conferir antes do commit.

TETO DE CUSTO
- Sem teto no bridge.yaml (projeto novo, sem Sprint medida); Sprint de 1 tarefa.

CHECAGEM CRUZADA
| Requisito do DET | Item |
|---|---|
| arquivo de texto de conferência (ficha curta) | 1 |

REGRAS DA SPRINT
- Só o que está nas tarefas; o resto vira sugestão no bilhete de volta.
- Nunca se corta: lista genérica + regras_do_dominio do bridge.yaml.
- Não fazer push (o projeto não tem repositório remoto).
- O ponte.md (este bilhete e o de volta) vai no commit do bilhete de volta, depois da tarefa.

REGRA DE PARADA
- Esta Sprint tem só esta 1 tarefa.

BILHETE DE VOLTA (fim da resposta e fim do ponte.md, cabeçalho "🟪 BILHETE · Claude Code → Claude do chat")
- Status da tarefa, arquivo e commit; conferências medidas; "não verificado".

FIM DO BILHETE
```

- **O que esperar no fim:** o arquivo `ola-auto-bridge.txt` na raiz do projeto; o commit da tarefa e o do bilhete de
  volta no `git log`; o bilhete de volta no fim do `ponte.md`; a tarefa marcada `[x]` no `andamento.md`; e as Métricas novas
  em `auto-bridge\bridge-notes\placares\`. Daí em diante, toda Sprint segue o mesmo caminho (guia 03).
- **Se der errado:** o chat diz que a ponte está ocupada → outra execução deste projeto está rodando (passo 8a); a
  execução para no meio → peça o andamento: **PAROU** mostra a última tarefa feita (guia 05).
- **O próximo é** o guia `03-dia-a-dia.md`.

## Não verificado

- O caminho todo rodou com a versão anterior deste guia, em que o comando de testes e as regras eram
  editados à mão no `bridge.yaml`. Depois disso entraram: o bloco de valores do passo 1, o `--testes` e o `--regra` do
  iniciar, a lista final do iniciar e os blocos de área de transferência dos passos 9, 10 e 11. Depois, um
  Claude Code sem o contexto da Sprint, lendo só esta pasta, rodou os passos 1 a 4, 6 e 7 numa pasta temporária (sem o
  passo 5, o registro da ponte): doctor da cópia sem ❌ e commit da cópia feito. Os blocos dos passos 8a, 10 e 11
  foram rodados à parte, sem o `Set-Clipboard` e sem colar no chat. Os passos 5, 8b, 9, 10 e 11 com a versão atual
  do guia não rodaram de ponta a ponta.
