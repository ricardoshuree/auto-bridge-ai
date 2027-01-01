# 01 · Instalar o auto-bridge numa máquina Windows

> **O caminho curto é o prompt.** Abra o [`instalacao\guia-ilustrado.html`](instalacao/guia-ilustrado.html): três
> perguntas dizem o seu caso, e o texto para colar no Claude Desktop conduz a instalação inteira, com um comando só no
> PowerShell (`install.ps1 -Projeto`). Este guia continua valendo, passo a passo, para quem prefere fazer à mão.

No fim deste guia, a máquina tem tudo o que o auto-bridge usa (Git, Node, Backlog.md, uv, Python, as ferramentas do
`tools-bridge`, Claude Code e Claude Desktop), com login feito, e o `doctor.ps1` sem ❌. O guia seguinte,
`02-primeiro-projeto.md`, liga um projeto ao método e entrega o primeiro bilhete.

## Como ler este guia

Serve a dois leitores: uma pessoa (um consultor, por exemplo) e o Claude Code, lendo esta pasta. Cada passo diz:

- **Quem faz:** "pessoa ou Claude Code" (qualquer um dos dois) ou "só pessoa" (login, reinício do Claude Desktop,
  Project, Add folder e aprovações: o Claude Code não faz). O reinício do Claude Desktop é da pessoa, pelo botão da aba
  Upgrade do observa ou à mão; o chat e o Claude Code continuam sem poder.
- **Onde:** no Windows PowerShell (menu Iniciar → digite "PowerShell" → Windows PowerShell), no chat ou na tela do
  Claude Desktop.
- **O bloco completo**, o que esperar, o que fazer se der errado e qual é o próximo passo.

Cada bloco de comando vem com a marca 🟢 logo acima: copie o bloco **inteiro** e cole no PowerShell. A última linha,
`#pronto`, é um comentário que garante que a linha de cima rode ao colar.

Rodado nesta forma numa máquina Windows 11 Pro que já tinha todas as peças (ver "Não verificado", no
fim).

## O que é preciso antes

- Windows 10 versão 1809 ou mais novo (de preferência o Windows 11) e o Windows PowerShell 5.1, que já vem nele.
- Uma conta Claude com assinatura (o Claude Code e o Claude Desktop usam a mesma conta).

## Passo 1 · Git, para baixar o modelo

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell, em qualquer pasta.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
git --version
#pronto
```

- **O que esperar:** `git version …`. Então o próximo é o passo 2.
- **Se der errado** (`git` não é reconhecido): instale pelo winget, o instalador do Windows. Se ele pedir para aceitar
  os termos ou permissão de administrador, a resposta é **só pessoa**.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
winget install --id Git.Git -e
#pronto
```

  Depois, **feche o PowerShell e abra um novo** (só o terminal novo enxerga o Git) e rode o primeiro bloco de novo.
  Sem winget na máquina: instale por https://git-scm.com/download/win.
- **O próximo é** o passo 2.

## Passo 2 · Baixar o modelo

- **Quem faz:** pessoa ou Claude Code.
- **Onde:** PowerShell. O modelo fica em `C:\project-claude\auto-bridge-ai`.

Primeiro, confira se o modelo já está na máquina:

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
Test-Path C:\project-claude\auto-bridge-ai\.git
#pronto
```

- **O que esperar:** `True` → o modelo já está aqui: pule para o fim deste passo (entrar na pasta). `False` → baixe.

Para baixar, cole o bloco:

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
$repositorio = 'https://github.com/ricardoshuree/auto-bridge-ai.git'
New-Item -ItemType Directory -Force C:\project-claude | Out-Null
git clone $repositorio C:\project-claude\auto-bridge-ai
#pronto
```

- **O que esperar:** `Cloning into 'C:\project-claude\auto-bridge-ai'...` e, no fim, `done`.
- **Se der errado:** `Repository not found` → o endereço da primeira linha do bloco foi alterado (copie o
  bloco de novo); `already exists and is not an empty directory` → o modelo já está aí (o
  `Test-Path` acima dá `True`).

Entre na pasta do modelo. **Todos os comandos seguintes deste guia rodam nela:**

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd C:\project-claude\auto-bridge-ai
#pronto
```

- **O próximo é** o passo 3.

## Passo 3 · Ver o que falta, sem instalar nada

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell, na pasta do modelo. **Roda:** `install.ps1 -SoConferir`.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd C:\project-claude\auto-bridge-ai
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -SoConferir
#pronto
```

- **O que esperar:** uma linha por peça, nesta ordem: Windows, PowerShell, Git, Node, Backlog.md, uv, Python 3.11 ou
  mais novo, `tools-bridge\.venv`, Claude Code e Claude Desktop. No fim, `Resumo do install: N ✅ · N ⚠️ · N ❌`.
  Nada é instalado neste passo.
  - `✅ <peça>: <versão>`: já existe; nada a fazer.
  - `⚠️ <peça> não encontrado` e, embaixo, `→ instalaria: <comando>`: é o que o passo 4 vai instalar.
  - `⚠️ <peça> instalado em <caminho>, fora do PATH`: a peça existe, mas o terminal não a acha; o passo 4 não a
    instala de novo. Rode o comando da linha `→` (acrescenta a pasta ao PATH do usuário) e abra um terminal novo.
- **Se der errado:** `❌` → veja a tabela "O que fazer com cada ❌ e ⚠️", no fim; resolva antes do passo 4.
- **O próximo é** o passo 4 (com tudo ✅, ele só confere e roda o doctor).

## Passo 4 · Instalar o que falta

- **Quem faz:** pessoa ou Claude Code; os pedidos de aceite de termos e de administrador do winget são **só
  pessoa**. **Onde:** PowerShell, na pasta do modelo. **Roda:** `install.ps1`.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd C:\project-claude\auto-bridge-ai
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
#pronto
```

- **O que o `install.ps1` faz:**
  - Para cada peça que **já existe**, mostra a versão e segue. Nunca reinstala, atualiza nem reinicia nada: pode
    rodar quantas vezes quiser.
  - Para cada peça que **falta**, mostra `→ instalando: <comando>`, instala, confere de novo e mostra
    `✅ <peça> instalado: <versão>`. Git e Node vêm do winget; Backlog.md, do npm (depois do Node); uv e Claude Code,
    dos instaladores oficiais; o Python 3.11, pelo uv; o `tools-bridge\.venv`, pelo `uv sync`.
  - Claude Code ou uv já instalados em `%USERPROFILE%\.local\bin` mas fora do PATH: `⚠️ … fora do PATH`, sem
    reinstalar (o script acrescenta a pasta só a esta sessão; o PATH do usuário fica com você, pela linha `→`).
  - O **Claude Desktop** ele só confere: se faltar, `⚠️` com o link https://claude.com/download. Baixar, instalar e
    abrir uma vez é **só pessoa** (pede administrador e login).
  - Se uma peça falhar, mostra `❌` com o erro, pula só o que depende dela (o Backlog.md depende do Node; o Python, do
    uv; o `.venv`, do uv e do Python) e segue com as outras.
  - No fim, roda o `doctor.ps1` (passo 6) e termina com código 0 sem nenhum ❌, ou 1 com algum ❌.
- **O que esperar:** `Resumo do install: 10 ✅ · 0 ⚠️ · 0 ❌` com a máquina completa, e em seguida a saída do doctor.
- **Se algo foi instalado:** **feche o PowerShell e abra um novo** (o PATH novo só vale nos terminais abertos depois)
  e rode o passo 3 de novo: todas as peças devem aparecer com ✅ (o Claude Desktop, depois que você o instalar).
- **Se der errado:** tabela "O que fazer com cada ❌ e ⚠️", no fim.
- **O próximo é** o passo 5.

## Passo 5 · Login no Claude Code e no Claude Desktop

- **Quem faz:** **só pessoa**. **Onde:** PowerShell (Claude Code) e a tela do Claude Desktop.

**Claude Code.** No PowerShell, digite `claude` e tecle Enter (sem bloco para colar: o comando abre o programa, que
fica esperando você). Na primeira vez, ele pede para escolher o tema e entrar com a conta Claude (abre o navegador).
Use a conta com assinatura. Depois do login, saia digitando `/exit` e Enter.

**Claude Desktop.** Abra pelo menu Iniciar ("Claude") e entre com a mesma conta.

- **O que esperar:** o Claude Code responde no terminal; o Claude Desktop mostra a tela de chat.
- **Se der errado:** o Claude Code pede uma chave de API em vez do login → a variável `ANTHROPIC_API_KEY` está
  definida (o doctor do passo 6 mostra o comando que a remove).
- **O próximo é** o passo 6.

## Passo 6 · Conferir tudo com o doctor

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell, na pasta do modelo. **Roda:** `doctor.ps1`.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd C:\project-claude\auto-bridge-ai
powershell -NoProfile -ExecutionPolicy Bypass -File .\doctor.ps1
#pronto
```

- **O que esperar:** uma linha por conferência e, no fim, `Resumo: N ✅ · N ⚠️ · N ❌`. A máquina está pronta quando
  não há nenhum ❌. O `doctor.ps1` só lê: não instala, não registra e não altera nada; pode rodar sempre que quiser.
  Na pasta do modelo, a linha da ponte do próprio modelo (`ponte-auto-bridge-ai`, usada só para desenvolver o método)
  sai ✅ se ela estiver registrada nesta máquina, ou ⚠️ `ponte ponte-auto-bridge-ai não registrada no Claude Desktop`, se
  não estiver. Quem só usa o método registra a ponte de cada projeto (guia 02) e pode deixar este ⚠️ como está.
- **Se der errado:** em cada ⚠️ ou ❌, a linha de baixo (`→ …`) diz o que resolve; a tabela abaixo explica cada uma.
- **O próximo é** o guia `02-primeiro-projeto.md`.

## O que fazer com cada ❌ e ⚠️

Do `install.ps1`:

| Linha | O que fazer |
|---|---|
| ❌ Windows … o mínimo é o Windows 10 1809 | Atualize o Windows (de preferência para o Windows 11) e rode de novo. O `install.ps1` para antes de instalar qualquer coisa. |
| ❌ PowerShell … precisa do 5.1 ou mais novo | Instale o Windows Management Framework 5.1 e rode de novo. |
| ❌ Git (ou Node) não encontrado, e o winget não existe nesta máquina | Instale pelo link da linha `→` (Git: https://git-scm.com/download/win; Node: https://nodejs.org/, versão LTS), abra um terminal novo e rode o `install.ps1` de novo. |
| ❌ <peça>: a instalação falhou / terminou com código N | Rode à mão o comando da linha `→` para ver o erro; resolvido, rode o `install.ps1` de novo. |
| ❌ <peça>: o instalador terminou, mas a peça não foi encontrada | Abra um terminal novo e rode o `install.ps1` de novo. |
| ⚠️ <peça> instalado em <caminho>, fora do PATH | Rode o comando da linha `→` (acrescenta `%USERPROFILE%\.local\bin` ao PATH do usuário) e abra um terminal novo; se a linha diz que a pasta já está no PATH, basta o terminal novo. |
| ⚠️ <peça> não encontrado: pulado (depende de …) | Resolva primeiro a peça de que ela depende (a do ❌ acima) e rode de novo. |
| ⚠️ Claude Desktop não encontrado | Só pessoa: baixe e instale por https://claude.com/download, abra uma vez e entre com a conta. |

Do `doctor.ps1`:

| Linha | O que fazer |
|---|---|
| ⚠️ Windows … antigo para o Claude Code | Atualize o Windows. |
| ❌ git não encontrado / ❌ uv não encontrado / ❌ claude não encontrado / ❌ tools-bridge\.venv sem o Python | Rode o `install.ps1` (passo 4). |
| ⚠️ uv (ou Claude Code) instalado em <caminho>, fora do PATH | Rode o comando da linha `→` e abra um terminal novo (como na tabela do `install.ps1`). |
| ⚠️ Node não encontrado / ⚠️ comando backlog não encontrado | Rode o `install.ps1` (passo 4). Sem eles, o projeto fica sem o quadro do Backlog.md. |
| ⚠️ uv … instalado pelo pip do usuário | Funciona; nada a fazer. |
| ❌ git user.name (ou user.email) não configurado | Rode o comando da linha `→` com o seu nome (ou e-mail): `git config --global user.name "<seu nome>"`. |
| ❌ .gitattributes sem a linha "* text=auto eol=crlf" | A cópia do modelo veio incompleta: baixe de novo (passo 2). |
| ⚠️ aplicativo Claude Desktop não encontrado / ⚠️ Claude Desktop não encontrado neste usuário | Só pessoa: instale o Claude Desktop (https://claude.com/download) e abra uma vez. |
| ❌ ANTHROPIC_API_KEY definida | Rode o comando da linha `→`: com essa variável, o Claude Code cobraria pela API em vez de usar a assinatura. |
| ⚠️ porta_observa (ou porta_reservada) ocupada | Se não for o observa ou o app do próprio projeto, encerre o processo ou troque a porta no `bridge.yaml`. |
| ⚠️ ponte … não registrada no Claude Desktop | Na pasta do modelo: esperado (passo 6). Num projeto: guia 02, passo 5. |
| ❌ ponte … registrada com outro Python ou ambiente / ❌ colisão … | Siga a linha `→` (registrar de novo, ou trocar o nome do servidor ou o prefixo no `bridge.yaml`). |
| ❌ a ponte não subiu pelo stdio / não respondeu em N s / respondeu sem as ferramentas … | O doctor subiu a ponte como o Claude Desktop sobe e ela não respondeu: corrija o que a linha diz (o `bridge.yaml` ou a cópia), rode o comando da linha `→` para ver a saída inteira e reinicie o Claude Desktop pela bandeja. |
| ❌ fim de linha LF … / ❌ sem BOM … | Algum editor regravou o arquivo citado: regrave em CRLF (e, nos `.ps1`, UTF-8 com BOM) ou baixe o modelo de novo. |
| ⚠️ checagens com achado | Não impede nada: confere o último bilhete. Veja o achado com o comando da linha `→`. |
| ⚠️ conferências em Python puladas (sem tools-bridge\.venv) | Rode o `install.ps1` (passo 4) e o doctor de novo. |

## Não verificado

Estas partes **não** foram rodadas de verdade ao escrever este guia; foram conferidas só como descrito:

- **Instalação de peça ausente.** A máquina onde o guia foi rodado já tinha todas as peças: o `install.ps1` mostrou
  10 ✅ e não instalou nada. O caminho "instala o que falta" (winget, npm, instaladores oficiais, `uv python install`,
  `uv sync`) e o caso "fora do PATH" foram testados só por simulação, com cada peça dada como ausente nos testes
  (`tests\install\`).
- **Primeiro login** no Claude Code e no Claude Desktop (passo 5): as contas desta máquina já estavam conectadas.
