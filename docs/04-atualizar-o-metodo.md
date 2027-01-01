# 04 · Atualizar o método num projeto

Quando o modelo do auto-bridge ganha uma versão nova, a cópia dentro do projeto (`<projeto>\auto-bridge\`) não muda
sozinha. A partir da 0.8.0, o caminho de **um botão** é a aba **Upgrade** do observa do projeto, logo abaixo: ela avisa
quando há versão nova, e um clique confere, troca e reinicia. Por baixo, ela roda o **`update.ps1`**, o caminho curto
pelo terminal: um comando confere, mostra o que muda, pergunta e troca a **base** do método num branch próprio, sem
nunca sobrescrever o que é do projeto. Os passos 1 a 7 ficam como o **caminho manual**, o mesmo trabalho bloco a
bloco. Com o método como subpasta do projeto, atualizar é raro.

## Como ler este guia

Mesmo formato dos guias 01 a 03: cada passo diz **quem faz**, **onde**, o bloco completo, o que esperar, o que fazer
se der errado e o próximo passo. Cada bloco de comando vem com a marca 🟢 logo acima e termina com `#pronto`.

Os blocos usam as variáveis do guia 02, passo 1 (`$modelo` e `$projeto`). **Num terminal novo, cole antes aquele
bloco** com os valores do projeto.

## O caminho de um botão: a aba Upgrade

- **Quem faz:** só pessoa (o clique), no computador onde o observa roda. **Onde:** o observa do projeto, aba
  **Upgrade**, a última do menu. De outro aparelho (o celular, pela rede), a aba só mostra: o botão não aparece.
- **Desde quando:** a aba chega com a 0.8.0, com o nome **Update**; da 0.9.0 em diante, ela se chama **Upgrade**.
  Quem está numa versão anterior à 0.8.0 atualiza **uma vez** pelo comando (o caminho curto, abaixo); da 0.8.0 em
  diante, pelo botão.
- **Testado:** em cópias, com um Claude Desktop de mentira, e depois, em 01/01/2027, com o de verdade: 51 segundos do
  clique ao fim, com o Claude Desktop fechado e aberto de novo e a ponte do projeto de volta com o código novo.
- **Como ela sabe:** o observa lê a versão publicada no GitHub público no máximo uma vez por dia (dois arquivos
  públicos; nada do projeto vai junto). Quando há versão nova, um 🔔 aparece ao lado de **Upgrade** no menu, e a aba
  mostra as novidades e o botão **Atualizar para a <versão>**. O **Conferir de novo** pede outra leitura agora (uma
  por minuto, no máximo). Sem internet, com resposta estranha ou com a versão publicada menor que a sua, a aba diz o
  que houve e a hora da última conferência certa; nunca diz "em dia" sem ter conferido. Para não consultar nunca:
  aba **Configurações**, caixa **Conferir sozinho**, desmarcada (a escolha fica em `x_backup\observa\`, fora do git;
  desligado, nenhuma consulta sai, nem a do botão).
- **Antes de clicar:** nenhuma Sprint rodando neste computador, em nenhum projeto. Com uma rodando, o botão fica
  desligado e a aba diz qual. O Claude Desktop vai fechar e abrir sozinho no fim: salve o que estiver escrevendo nele.
- **O que o clique faz:** um processo só, fora do observa e do Claude Desktop, corre a lista e grava cada etapa ao
  começar e ao terminar; a aba só lê. Fechar a página ou reiniciar o observa não o para, e a página volta a acompanhar
  ao abrir. Dois cliques não iniciam dois processos. As etapas, em três grupos:
  - **Conferir:** nenhuma Sprint rodando; baixar a versão nova (o `git pull` da pasta do modelo, ou o clone, se a
    pasta não existe); conferir a pasta e o git do projeto (o `update.ps1 -SoConferir`); guardar a mudança do
    `bridge.yaml`, se houver: um commit só desse arquivo, e a aba mostra as linhas que mudaram. Outra mudança por
    guardar (ou outra recusa do `update.ps1`) para a lista antes de mudar qualquer coisa, com o motivo e o que fazer.
  - **Atualizar:** as etapas do próprio `update.ps1 -Sim`, contadas na hora (branch, cópia de segurança, troca, as
    Instruções do Project, a versão, as ferramentas, o doctor e o commit, sem enviar nada).
  - **Reiniciar:** o observa (a página recarrega sozinha); fechar o Claude Desktop; abrir de novo, pelo que está
    instalado na hora; esperar a ponte deste projeto subir com o código novo. Logo antes de fechar, a lista confere de
    novo se há Sprint rodando em algum projeto: se há, não fecha. A versão nova fica instalada, e a aba mostra o botão
    **Reiniciar o Claude Desktop agora** para quando ela terminar.
- **O que esperar:** cada etapa com ✓ quando aconteceu (a que não se aplica diz isso, com "–") e, no fim, **Falta só
  você**: (1) as Instruções do Project: se o texto mudou, o caminho no Claude, o texto inteiro na caixa e o **Copiar**;
  se não mudou, a linha que diz isso; (2) uma conversa nova: o **Copiar** do pedido de handoff, que você cola na
  conversa de hoje (ele só cita opções novas quando a versão instalada as traz). Sem área de transferência (a página
  aberta pela rede), o Copiar seleciona o texto para você copiar com Ctrl+C.
- **Se der errado:** a aba diz em que etapa parou, o motivo e o que fazer. Antes do commit, **tudo volta como estava**
  (o próprio `update.ps1` desfaz), e o botão é **Tentar de novo**. Depois do commit, a versão nova fica instalada (nada
  é desfeito), e o botão é **Continuar de onde parou**, que refaz só o reinício. O processo que terminou no meio (o
  computador desligou) aparece como "parou", com a hora; confira o projeto com `git status` (guia 05, "A atualização
  parou no meio").
- **Na oficina e no modelo:** a aba diz que ali não se atualiza por esse caminho; no modelo, a versão nova chega pelo
  `git pull`.
- **O próximo é** o guia `03-dia-a-dia.md`.

## O caminho curto: o update.ps1

- **Quem faz:** pessoa ou Claude Code; ou o chat, pelo prompt de instalação (`docs\instalacao\prompt-de-instalacao.md`):
  numa pasta que já tem o auto-bridge, ele segue pela atualização e monta a caixa com `-Sim`. **Onde:** PowerShell.
- **De uma versão anterior à 0.8.0:** este é o caminho, uma vez. A aba Configurações da 0.7.0 mostra o comando pronto,
  com a pasta do projeto e o **Copiar**: cole no PowerShell e responda S. Da 0.8.0 em diante, a aba Upgrade faz o mesmo
  com um clique (o bloco do comando saiu das Configurações).

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd $modelo
powershell -NoProfile -ExecutionPolicy Bypass -File .\update.ps1 -Projeto $projeto
#pronto
```

- **O que faz:** um `git fetch` na pasta do modelo e a versão nova (a maior entre a da pasta e a do GitHub, comparadas
  por números). Mostra o projeto, a versão de hoje e a nova, o branch de hoje e o novo (`auto-bridge-<versão com
  hífens>`), o que troca, o que não troca e os campos novos do `bridge.yaml`, e pergunta uma vez `Atualizar agora?
  (S/N)`: só `s` ou `sim` atualiza (a linha `#pronto` da caixa não vale como resposta). Com o sim: o `git pull
  --ff-only` da pasta do modelo, se o GitHub tem a versão mais nova; o branch novo; a cópia de segurança em
  `x_backup\update\<data>\` da cópia; os passos 4 a 6 deste guia; um commit só da `auto-bridge` (os registros de
  `bridge-notes\` por guardar ficam fora). Nada é enviado.
- **O que esperar:** a última linha `ATUALIZAÇÃO PRONTA`, com "O que é seu" logo acima (colar de novo as Instruções do
  Project, se a base do `soul.md` mudou; reiniciar o Claude Desktop; os campos novos, desligados; juntar o branch). O
  resultado fica em `bridge-notes\instalacao.json` da cópia, com `"tipo": "atualizacao"`.
- **Opções:** `-SoConferir` (tudo, menos mudar); `-Sim` (não pergunta: o sim já foi dado no chat; nunca passa por
  cima de uma recusa). Sem `-Projeto`, na pasta do modelo, ele lista os projetos com auto-bridge registrados no Claude
  Desktop, com a versão de cada um, e você escolhe pelo número. Dentro da cópia (`<projeto>\auto-bridge`), o
  `update.ps1` dela chama o do modelo para o próprio projeto.
- **Se der errado:** `NADA A ATUALIZAR` → o projeto já está na versão mais nova (nada mudou). `❌ recusado: …` e
  `FALTA RESOLVER: N` → Sprint rodando, pasta fora do git ou de um branch, merge pela metade, mudança por guardar na
  base da cópia (inclusive no `bridge.yaml`, no `soul.md` ou no `CLAUDE.md` dela) ou branch novo que já existe: a
  linha de baixo diz o que fazer; nada foi mudado. `NÃO ATUALIZEI: o passo "…" falhou (…)` → o projeto voltou ao
  branch e aos arquivos de antes; resolva o que a linha diz e rode de novo. Com o `python.exe` da cópia preso pela
  ponte aberta, a linha diz que falta reiniciar o Claude Desktop.
- **O próximo é** o reinício (passo 7, a parte do reinício) e, se a ponte não responder, o guia 05 ("A ponte não
  responde depois de atualizar").

## O que se troca e o que nunca se sobrescreve

| Troca-se (a base, vinda do modelo) | Nunca se sobrescreve (é do projeto) |
|---|---|
| `knowledge-bridge\`, `tools-bridge\` (sem o `.venv`), `templates\`, `docs\` (sem `docs\planejamento\`, que só existe no modelo) | `bridge.yaml` (só a linha `versao_metodo` muda, no passo 6) |
| `install.ps1`, `doctor.ps1`, `start.ps1`, `ajuda.py`, `README.md`, `NOTICE.md`, `.gitattributes` | `bridge-notes\` inteiro: bilhetes, andamento, Métricas, quadro e execuções |
| A **base** do `bridge-notes\soul.md` e do `bridge-notes\CLAUDE.md`: o trecho entre `<!-- auto-bridge:base:inicio -->` e `<!-- auto-bridge:base:fim -->` | O **bloco do projeto** do `soul.md` e do `CLAUDE.md`: o trecho entre `<!-- auto-bridge:projeto:inicio -->` e `<!-- auto-bridge:projeto:fim -->` |
| | `x_backup\` e `z_quarentena\` da cópia; o `CLAUDE.md` e o `.gitignore` da raiz do projeto |

Arquivo que saiu do modelo continua na cópia (nada se apaga); se o modelo aposentou um arquivo, o aviso vem na versão
nova.

A pasta `tests\` do modelo não vai para a cópia: são os testes do próprio auto-bridge, e o comando de testes do projeto
não deve encontrá-los. Uma cópia antiga que ainda tem `<projeto>\auto-bridge\tests\` segue
funcionando, e o doctor não reclama dela; a pasta pode sair: mova-a para `z_quarentena\` da cópia e faça o commit.

Os passos 1 a 7, daqui em diante, são o **caminho manual**: o mesmo trabalho do `update.ps1`, bloco a bloco, no
branch em que a pasta está.

## Passo 1 · Conferir as versões

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
git -C $modelo pull
Select-String -Path (Join-Path $modelo 'bridge.yaml'), (Join-Path $projeto 'auto-bridge\bridge.yaml') -Pattern '^versao_metodo:' | ForEach-Object { "$($_.Path): $($_.Line)" }
#pronto
```

- **O que esperar:** o `git pull` traz o modelo novo (ou `Already up to date.`); depois, duas linhas
  `versao_metodo: …`: a do modelo e a da cópia.
- **Se der errado:** as duas versões iguais → não há o que atualizar: pare aqui.
- **O próximo é** o passo 2.

## Passo 2 · Projeto sem mudança pendente e ponte livre

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell.

A atualização troca arquivos que o Claude Code usa: nenhuma Sprint pode estar rodando neste projeto, e o git do projeto
precisa estar limpo (o commit anterior é o ponto de volta).

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
git -C $projeto status --short
$rodando = @(Get-ChildItem -Path (Join-Path $projeto 'auto-bridge\bridge-notes\execucoes\*\estado.json') -ErrorAction SilentlyContinue | Select-String -Pattern '"estado":\s*"rodando"' -List)
if ($rodando.Count -eq 0) { 'Ponte deste projeto livre.' } else { $rodando | ForEach-Object { "RODANDO: $($_.Path)" } }
#pronto
```

- **O que esperar:** nenhuma linha do `git status` e `Ponte deste projeto livre.`
- **Se der errado:** há arquivos alterados → faça o commit deles (ou peça ao chat) antes; `RODANDO: …` → espere a
  Sprint terminar.
- **O próximo é** o passo 3.

## Passo 3 · Backup das instruções e do bridge.yaml

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
$copia = Join-Path $projeto 'auto-bridge'
$pasta = Join-Path $copia ('x_backup\claude-code\atualizacao_' + (Get-Date -Format 'yyyyMMdd_HHmmss'))
New-Item -ItemType Directory -Force $pasta | Out-Null
Copy-Item (Join-Path $copia 'bridge-notes\soul.md'), (Join-Path $copia 'bridge-notes\CLAUDE.md'), (Join-Path $copia 'bridge.yaml') $pasta
"Backup em $pasta"
#pronto
```

- **O que esperar:** `Backup em …\auto-bridge\x_backup\claude-code\atualizacao_<data>`.
- **O próximo é** o passo 4.

## Passo 4 · Trocar a base

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell. **Roda:** `robocopy` (vem no Windows).

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
$copia = Join-Path $projeto 'auto-bridge'
robocopy $modelo $copia /E /XD (Join-Path $modelo '.git') (Join-Path $modelo 'bridge-notes') (Join-Path $modelo 'x_backup') (Join-Path $modelo 'z_quarentena') (Join-Path $modelo 'Claude outputs') (Join-Path $modelo 'docs\planejamento') (Join-Path $modelo 'tools-bridge\.venv') (Join-Path $modelo 'tests') __pycache__ .pytest_cache /XF (Join-Path $modelo '.git') (Join-Path $modelo 'bridge.yaml') (Join-Path $modelo 'tools-bridge\observa\.observa.log') /NFL /NDL /NJH /NP
if ($LASTEXITCODE -ge 8) { "ERRO: o robocopy terminou com o código $LASTEXITCODE" } else { "Base copiada (código $LASTEXITCODE do robocopy; de 0 a 7 é sucesso)." }
#pronto
```

- **O que esperar:** o resumo do robocopy (diretórios e arquivos copiados) e `Base copiada …`. O `bridge.yaml` e o
  `bridge-notes\` da cópia não são tocados. O `.git` fica de fora como pasta e também como arquivo (num modelo tirado
  por `git worktree`, ele é um arquivo).
- **Se der errado:** `ERRO: … código 8` ou mais → arquivo em uso ou sem permissão: feche o que estiver aberto na
  cópia e rode de novo (o backup do passo 3 e o commit anterior continuam lá).
- **O próximo é** o passo 5.

## Passo 5 · A base do soul.md e do CLAUDE.md

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell, na pasta da cópia.

Gera a base nova a partir dos `templates\` já atualizados, com os valores do `bridge.yaml` da cópia, e troca **só** o
trecho entre os marcadores `base:inicio` e `base:fim`. No bloco do projeto, só as linhas que vêm do `bridge.yaml`
(nome, comando de testes, tempo, ponte, quadro e a lista de regras do domínio) são geradas de novo; o que foi escrito
à mão no bloco fica. A mesma opção serve depois de editar o `bridge.yaml` da cópia.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
& .\tools-bridge\.venv\Scripts\python.exe .\tools-bridge\iniciar\iniciar.py --regerar
#pronto
```

- **O que esperar:** para cada arquivo, `OK    bridge-notes\soul.md: N linha(s) mudaram (backup: …)` com as linhas
  que saíram (`-`) e as que entraram (`+`), ou `sem mudança`. Se o `soul.md` mudou, um `AVISO` lembra de colar de
  novo as Instruções do Project (passo 7). O backup fica em `x_backup\iniciar\bridge-notes\` da cópia.
- **Se der errado:** `ERRO  … o marcador … aparece 0 vez(es)` (ou 2) → o arquivo perdeu ou repetiu um marcador
  (editado à mão): nada foi gravado em nenhum dos dois; recoloque o marcador a partir do backup do passo 3 e rode de
  novo. `variável {{…}} … não existe no bridge.yaml` → a versão nova pede um campo novo no `bridge.yaml`: o aviso da
  versão diz qual. `ERRO  campo obrigatório …` → o `bridge.yaml` da cópia não carrega: corrija o que a linha diz.
- **O próximo é** o passo 6.

## Passo 6 · Versão, ferramentas e doctor

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell, na pasta da cópia.

Troca só a linha `versao_metodo` do `bridge.yaml` da cópia pela versão do modelo (o resto do arquivo fica igual) e
atualiza as ferramentas:

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
$nova = (Select-String -Path (Join-Path $modelo 'bridge.yaml') -Pattern '^versao_metodo:\s*(\S+)').Matches[0].Groups[1].Value
$arq = Join-Path (Get-Location) 'bridge.yaml'
$texto = [IO.File]::ReadAllText($arq, [Text.Encoding]::UTF8)
[IO.File]::WriteAllText($arq, [regex]::Replace($texto, '(?m)^versao_metodo:[ \t]*\S+', "versao_metodo: $nova"), (New-Object Text.UTF8Encoding $false))
"versao_metodo da cópia: $nova"
#pronto
```

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
uv sync --project tools-bridge
powershell -NoProfile -ExecutionPolicy Bypass -File .\doctor.ps1
#pronto
```

- **O que esperar:** `versao_metodo da cópia: <versão>`; o `uv sync` termina sem erro; o doctor sem ❌.
- **Se der errado:** ❌ no doctor → guia 01 (tabela) ou guia 05.
- **O próximo é** o passo 7.

## Passo 7 · Commit e reinício

- **Quem faz:** o commit, pessoa ou Claude Code; o reinício, **só pessoa** (pela bandeja ou pelo botão da aba Upgrade;
  o chat e o Claude Code não reiniciam). **Onde:** PowerShell e a bandeja.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
git -C $projeto add auto-bridge
git -C $projeto commit -m "auto-bridge: método atualizado"
git -C $projeto status --short
#pronto
```

- **O que esperar:** o resumo do commit e, depois, nenhuma linha com `auto-bridge`.
- **Reinício:** a ponte que já está no ar segue com o código antigo até o Claude Desktop ser reiniciado. Confira as
  pontes de todos os projetos (guia 02, passo 8a) e reinicie pela bandeja (Sair, e abra de novo).
- **Se as instruções do Project mudaram** (a base do `soul.md`): copie o `soul.md` de novo para as Instruções do
  Project (guia 02, passo 9).
- **O próximo é** o guia `03-dia-a-dia.md`.

## Nomes que mudaram

O método, as telas e as mensagens passaram a usar os nomes do Scrum. Só o texto mudou: os campos do `bridge.yaml`
(como `teto_lote_usd`), as colunas do quadro (`kanban.etapas`, com "Especificar" e as outras), os nomes de arquivo e
de pasta, as ferramentas da ponte e os dados gravados seguem como eram. O bilhete com a linha antiga
(`Fase: F · Lote: L`) e a seção REGRAS DO LOTE seguem valendo.

| Antes | Agora |
|---|---|
| Portão | Gate |
| Lote | Sprint |
| Item do lote | Tarefa |
| Card | Item do Backlog |
| Onda | Release |
| Entrada · Especificar · Desenhar o lote | Backlog · Refinamento · Sprint Planning |
| Executar · Bilhete de volta · Revisar · Fechar a onda | Sprint · Incremento · Sprint Review · Retrospectiva |
| Placar (e a aba Placar) | Métricas (e a aba Métricas) |
| Dono | Product Owner |

Ficam: Fase (só a etapa grande do plano), DET, Bilhete, Ponte, Tester e Revisor. Os passos do ciclo são etapas, e a
nossa Sprint é diferente da do Scrum: dura horas e fecha por escopo, não por calendário.

## Da 0.8.0 para a 0.9.0

Desta vez, pelo botão. O que você faz, nesta ordem:

1. **Nenhuma Sprint rodando**, neste projeto e nos outros desta máquina.
2. **O clique:** no observa do projeto, a última aba do menu. Na 0.8.0 ela ainda se chama **Update**; depois da
   atualização, aparece como **Upgrade**. Clique em **Atualizar para a 0.9.0** (o caminho de um botão, no começo deste
   guia, conta cada etapa). O observa e o Claude Desktop reiniciam sozinhos.
3. **Falta só você**, no fim da aba: as Instruções do Project, com o **Copiar** (a base do `soul.md` mudou numa
   palavra: o nome da aba), e a conversa nova, com o **Copiar** do pedido.

**Da 0.7.0 ou de antes:** uma vez pelo comando, com os passos de "Da 0.7.0 para a 0.8.0", abaixo (o comando pronto
está na aba Configurações da 0.7.0). O comando já traz a 0.9.0; da próxima vez, pelo botão.

- **As instruções:** a base do `soul.md` mudou numa palavra (a aba Update virou Upgrade). O bloco do projeto fica
  como está.
- **O `bridge.yaml`:** só a linha `versao_metodo` muda. Nenhum campo novo.
- **O que chega à cópia:** na aba Ao vivo, a previsão de cada tarefa; a aba Ciclo nova, com o gráfico das Sprints e o
  cartão **Este computador** (o botão **Ajustar**, quando a ponte está lenta aqui); a aba Upgrade com o nome novo; o
  acesso pela rede num passo (ao salvar, o Windows pede uma vez a liberação do firewall, e o observa reinicia
  sozinho); o `desempenho.ps1` (medir, ajustar e desfazer o freio de energia do Windows nos programas da ponte); o
  `doctor.ps1` com a linha da rede; e o `uninstall.ps1`, que desfaz a liberação do firewall.
- **Com o acesso pela rede ligado:** depois do reinício, a aba Configurações diz se a página abre pela rede. Se não
  abre, o botão **Liberar** pede a liberação (numa rede pública, **Liberar e marcar esta rede como privada**).
- **Se este computador já tem o ajuste do `desempenho.ps1`:** a atualização lembra, no fim, de rodá-lo de novo para o
  ambiente Python da cópia.
- **O que não muda:** os campos que você já tem no `bridge.yaml`, as colunas do quadro, os nomes de arquivo e de pasta,
  as ferramentas da ponte e os dados gravados; os bilhetes, o quadro, o andamento e as Métricas da cópia ficam como
  estão.

## Da 0.7.0 para a 0.8.0

Esta é a última vez pelo comando: da 0.8.0 em diante, a aba Upgrade faz o mesmo com um clique. O que você faz, nesta
ordem:

1. **Nenhuma Sprint rodando**, neste projeto e nos outros desta máquina.
2. **A mudança do `bridge.yaml` guardada** num commit, como na 0.7.0 (o bloco de "Da 0.6.1 para a 0.7.0", passo 2).
3. **O `update.ps1`**, com o comando pronto da aba Configurações da 0.7.0 (o bloco **Atualizar o auto-bridge deste
   projeto**, com o Copiar) ou o do caminho curto, e o S.
4. **O reinício do Claude Desktop** pela bandeja (Sair, e abra de novo) e **o do observa** da cópia
   (`start.ps1 restart`, na pasta `auto-bridge`, e Ctrl+F5 na página).
5. **O `soul.md` colado de novo** nas Instruções do Project (guia 02, passo 9): a base dele mudou numa linha (quem
   reinicia o Claude Desktop é a pessoa, pelo botão da aba Upgrade ou à mão). O `update.ps1` lembra disso em "O que é
   seu".

- **As instruções:** a base do `soul.md` mudou numa linha (acima). O bloco do projeto fica como está.
- **O `bridge.yaml`:** só a linha `versao_metodo` muda. A escolha de conferir sozinho fica em `x_backup\observa\`, fora
  do git, e não no `bridge.yaml`. Três campos novos, opcionais, do tester mais econômico (`execucao.suite_completa`,
  `execucao.partes_rapidas` e `execucao.pastas_de_registro`): o `update.ps1` os lista entre os campos novos e não os
  acrescenta; ausentes, o tester é o de sempre. Para ligar: guia 03, "O tester mais econômico".
- **O que chega à cópia:** a aba Upgrade (a última do menu); na aba Configurações, a caixa Conferir sozinho no lugar do
  bloco do comando de atualização; o `update.ps1` com a opção `-Andamento` (uma linha por passo, na hora, para a aba
  acompanhar); o aviso do observa também quando não conferiu o grupo do Claude Desktop; o `start.ps1` com o endereço
  pelo IP antes do nome; e o tester com o pedido da suíte inteira (`tester.py suite`, também para testar de novo o
  mesmo commit) e, se você ligar, o modo econômico.
- **Depois do reinício**, a aba Upgrade confere a versão publicada sozinha, uma vez por dia. Nenhuma consulta sai com
  Conferir sozinho desmarcado.
- **Da próxima vez:** aba **Upgrade**, botão **Atualizar para a <versão>** (o caminho de um botão, no começo deste guia).
- **O que não muda:** os campos que você já tem no `bridge.yaml` (o tester segue o mesmo sem os três novos), as colunas
  do quadro, os nomes de arquivo e de pasta, as ferramentas da ponte e os dados gravados; os bilhetes, o quadro, o
  andamento e as Métricas da cópia ficam como estão.

## Da 0.6.1 para a 0.7.0

O `update.ps1` (o caminho curto, acima) faz a troca; os passos 1 a 7 também servem. O que você faz, nesta ordem:

1. **Nenhuma Sprint rodando**, neste projeto e nos outros desta máquina. Neste, o `update.ps1` recusa; noutro, ele
   avisa para não reiniciar o Claude Desktop até a Sprint de lá terminar.
2. **A mudança do `bridge.yaml` guardada.** O que você mudou na aba Configurações (ou à mão) fica no `bridge.yaml` da
   cópia, por guardar no git, e o `update.ps1` recusa enquanto houver mudança por guardar. Guarde num commit:

   🟢 **Terminal (PowerShell) · copie e cole:**
   ```powershell
   git -C $projeto add auto-bridge\bridge.yaml
   git -C $projeto commit -m "auto-bridge: bridge.yaml guardado antes de atualizar"
   #pronto
   ```

   Sem mudança, o `git commit` diz `nothing to commit`: siga.
3. **O `update.ps1`**, com o comando pronto da aba Configurações ou o do caminho curto, e o S.
4. **O reinício do Claude Desktop** pela bandeja (Sair, e abra de novo) e **o do observa** da cópia
   (`start.ps1 restart`, na pasta `auto-bridge`, e Ctrl+F5 na página).
5. **O `soul.md` colado de novo** nas Instruções do Project (guia 02, passo 9): a base dele mudou, porque os nomes
   mudaram nele. O `update.ps1` lembra disso em "O que é seu".

- **As instruções:** a base do `soul.md` e a do `CLAUDE.md` mudaram (os nomes do Scrum, na seção acima). O bloco do
  projeto de cada um fica como está.
- **O `bridge.yaml`:** a linha `versao_metodo` muda. O campo novo é `execucao.rede_observa` (o acesso pela rede, mais
  abaixo): o `update.ps1` o lista entre os campos novos e não o acrescenta; sem ele, vale desligado. Os outros campos,
  e o nome de cada um, seguem como eram.
- **O que chega à cópia:** os nomes do Scrum nas telas, nas mensagens e nos guias; na aba Configurações, Tester,
  Revisor, Fila e Autonomia por caixa de marcar, o comando de atualização com o Copiar e o acesso pela rede (desligado
  de fábrica e sem senha: quem estiver no mesmo Wi-Fi vê a tela); o `start.ps1` mais rápido; e a Sprint que nasce fora
  do grupo de processos do Claude Desktop.
- **Depois do reinício do Claude Desktop**, a ponte nova inicia cada Sprint fora do grupo de processos dele: fechar o
  Claude Desktop não a para, **e quando ele se atualiza sozinho, a Sprint segue rodando** (provado numa reencenação da
  atualização, com o Claude Desktop fechado à força e um programa de teste iniciado do mesmo jeito que a Sprint). O doctor diz se é assim nesta máquina; se não der, a resposta da entrega avisa.
- **O que não muda:** os campos do `bridge.yaml`, as colunas do quadro, os nomes de arquivo e de pasta, as ferramentas
  da ponte e os dados gravados; os bilhetes, o quadro, o andamento e as Métricas da cópia ficam como estão, e os
  pedidos e bilhetes com os nomes antigos seguem valendo.

## Da 0.6.0 para a 0.6.1

O `update.ps1` (o caminho curto, acima) faz tudo; os passos 1 a 7 também servem, sem nada a mais:

- **As instruções:** os modelos das instruções não mudaram na 0.6.1: o passo 5 diz `sem mudança` nos dois arquivos, e
  as Instruções do Project não precisam ser coladas de novo.
- **O `bridge.yaml`:** só a linha `versao_metodo` muda. A 0.6.1 não pede campo novo.
- **O que chega à cópia:** o observa com a ponte e o bondinho na aba Terminal e com o menu de abas que quebra em linhas
  em tela estreita, e a tela de exemplo da aba Terminal (`docs\telas`), que os README mostram.
- **O que não muda:** o código da ponte, do tester, do revisor, do doctor e do `update.ps1` é o da 0.6.0; os bilhetes,
  o quadro, o andamento e os placares da cópia ficam como estão.
- **O reinício:** o reinício do Claude Desktop pela bandeja, que o `update.ps1` pede em toda atualização, segue
  valendo. O observa que já está aberto segue com a tela antiga até o `start.ps1 restart`, na pasta `auto-bridge`, e
  um Ctrl+F5 na página.

## Da 0.5.1 para a 0.6.0

O `update.ps1` (o caminho curto, acima) faz tudo; os passos 1 a 7 também servem, sem nada a mais:

- **Quem está numa versão sem o `update.ps1`** (a 0.5.1 e as anteriores): a cópia ainda não tem o comando. Comece pelo
  prompt de instalação, numa sessão nova (ele baixa ou atualiza a pasta do modelo e roda o `update.ps1` dela), ou
  rode o `update.ps1` da pasta do modelo com `-Projeto`, como na caixa do caminho curto. Depois da 0.6.0, o
  `update.ps1` da cópia também serve.
- **As instruções:** os modelos das instruções não mudaram na 0.6.0: o passo 5 diz `sem mudança` nos dois arquivos, e
  as Instruções do Project não precisam ser coladas de novo.
- **O `bridge.yaml`:** só a linha `versao_metodo` muda. A 0.6.0 não pede campo novo.
- **O que chega à cópia:** o `update.ps1`, o observa com o bilhete no passo 2 do ciclo (o resumo no mouse e o bilhete
  inteiro no clique) e o prompt de instalação que segue pela atualização.
- **O reinício:** o código da ponte não mudou na 0.6.0; o reinício do Claude Desktop pela bandeja, que o `update.ps1`
  pede em toda atualização, deixa a ponte com os arquivos novos. O observa que já está aberto segue com a tela antiga
  até o `start.ps1 restart`, na pasta `auto-bridge`, e um Ctrl+F5 na página.

## Da 0.5.0 para a 0.5.1

Os passos 1 a 7, nesta ordem, sem nada a mais:

- **Passo 5:** os modelos das instruções não mudaram na 0.5.1: o passo 5 diz `sem mudança` nos dois arquivos, e as
  Instruções do Project não precisam ser coladas de novo.
- **O `bridge.yaml`:** só a linha `versao_metodo` muda (passo 6). A 0.5.1 não pede campo novo.
- **O que chega à cópia:** o doctor que avisa de arquivo de teste fora das partes do tester, o tester que avisa quando
  as partes mudam no meio do lote, e o observa e a ponte que recusam números inválidos com um aviso claro.
- **Passo 7:** a ponte nova só vale depois do reinício do Claude Desktop; até lá, a que está no ar segue com o código
  da 0.5.0. O observa que já está aberto também segue com o código antigo até o `start.ps1 restart`, na pasta
  `auto-bridge`.

## Da 0.4.0 para a 0.5.0

Os passos 1 a 7, nesta ordem; depois, as seções de baixo, para ligar o que é novo:

- **Passo 5:** os modelos das instruções mudaram na 0.5.0 (a autonomia, o tester e o revisor): o passo 5 mostra as
  linhas que mudaram na base do `soul.md` e do `CLAUDE.md`, e as Instruções do Project precisam ser coladas de novo
  (passo 7). As variáveis dos modelos são as mesmas da 0.4.0: o `bridge.yaml` da cópia serve como está.
- **O `bridge.yaml`:** só a linha `versao_metodo` muda (passo 6). Sem os campos novos, a cópia fica com a autonomia,
  o tester, o revisor e a fila **desligados**, e os lotes andam como na 0.4.0; o doctor diz isso em quatro linhas ✅,
  com o modo de ligar. Para ligar cada um: as quatro seções de baixo (a fila só anda com o tester e o revisor ligados).
- **O que chega à cópia:** a aba Terminal e o bloco Onde estamos no observa, e o programa do lote sem a janela preta
  (guia 05).
- **Passo 7:** a ponte nova só vale depois do reinício do Claude Desktop. Até lá, a que está no ar segue com o código
  da 0.4.0, e a janela preta continua a abrir.

## Da 0.3.0 para a 0.4.0

Os passos 1 a 7, nesta ordem, sem nada a mais:

- **Passo 5:** a cópia 0.3.0 não tem o `iniciar.py --regerar`; ele chega com a base nova no passo 4. Por isso o passo
  4 vem antes. Os modelos das instruções não mudaram na 0.4.0: o passo 5 diz `sem mudança` nos dois arquivos, e as
  Instruções do Project não precisam ser coladas de novo.
- **O `bridge.yaml`:** só a linha `versao_metodo` muda (passo 6). A 0.4.0 não pede campo novo.
- **O que chega à cópia:** o `uninstall.ps1` (quem desfaz a instalação é o do modelo; o da cópia recusa e diz isso),
  o doctor que sobe a ponte e conta as ferramentas, e a ponte que recusa a entrega com o `bridge.yaml` inválido.
- **Passo 7:** a ponte nova só vale depois do reinício do Claude Desktop. Até lá, a que está no ar segue com o código
  da 0.3.0.

## Uma cópia antiga com `custo.freio_lote_usd`

O freio automático de custo saiu do método (interrompia a Sprint sem conclusão): a Sprint não para sozinho por custo,
a não ser pela parada automática, opcional e no fim da tarefa, que você liga na aba Configurações; quem para é o
operador, no botão **Parar** da aba Ao vivo (guia 03, passo 3). Uma cópia de antes disso pode ter a linha
`freio_lote_usd` na seção `custo:` do `bridge.yaml`, que a atualização não muda (o `bridge.yaml` nunca é sobrescrito).

- **O que acontece com ela:** nada para. Com um número (ou outro valor) na linha, o doctor mostra
  `⚠️ bridge.yaml: custo.freio_lote_usd: … não tem efeito: o campo foi aposentado …`, e cada Sprint registra um evento
  "aviso" com o mesmo texto. Com `null`, ou sem a linha, nada aparece. A aba Configurações não mostra nem grava o campo.
- **O que fazer (pessoa ou Claude Code):** tirar a linha `freio_lote_usd` (e os comentários dela) do `bridge.yaml` da
  cópia, com backup antes, e conferir no doctor que o ⚠️ sumiu. O commit vai com a Sprint seguinte.
- **A linha `parada_lote_usd`:** uma cópia de antes da parada automática não a tem. Sem ela, a parada automática fica
  desligada; a aba Configurações insere a linha ao salvar, e o doctor não reclama da falta.
- **As execuções antigas** paradas pelo freio seguem com o texto delas ("freio de custo de US$ N atingido") na aba
  Ao vivo e nas Métricas.

## A autonomia do chat numa cópia já instalada

O campo `autonomia` do `bridge.yaml` (no primeiro nível, logo depois do bloco `projeto:`) decide se a revisão do
chat vale como o seu "Entregue" e se ele entrega a próxima Sprint da fila que você aprovou (guia 03, passo 1). Uma
instalação nova já nasce com `autonomia: true`. A atualização nunca sobrescreve o `bridge.yaml` da cópia, e o
`iniciar.py --regerar` (passo 5) também não acrescenta o campo.

- **Sem o campo, vale desligada:** o chat só confere e conta, como antes. O doctor mostra
  `✅ bridge.yaml: autonomia do chat desligada (campo autonomia ausente …)`, com o modo de ligar.
- **Para ligar (pessoa ou Claude Code, sem Sprint rodando):** com backup do `bridge.yaml`, acrescente logo depois do
  bloco `projeto:` as duas linhas do modelo (`templates\bridge.yaml`), a do valor e a do comentário:

  ```yaml
  autonomia: true                     # true: a revisão do chat vale como o "Entregue" do Product Owner, e o chat entrega a próxima Sprint da fila que o Product Owner aprovou
                                      # false: o chat só confere e conta; "Entregue", junção e próxima Sprint esperam o Product Owner
  ```

  O doctor passa a mostrar `✅ bridge.yaml: autonomia do chat ligada (true) …`. O commit vai com a Sprint seguinte.
- **Quando vale:** a ponte lê o campo a cada chamada, sem reiniciar o Claude Desktop. Só na primeira vez, depois de
  atualizar, é preciso o reinício do passo 7: a ponte que estava no ar ainda é a de antes, que não conhece o campo.
  As instruções novas do Project (a base do `soul.md`, passo 5) explicam os dois valores ao chat.

## O tester numa cópia já instalada

O campo `tester` do `bridge.yaml` (no primeiro nível, logo depois de `autonomia`) liga o tester: um programa, que não
gasta modelo, roda os testes numa cópia do projeto a cada commit, e a Sprint só fecha com o último commit de código
passando (guia 03, passo 1). Uma instalação nova já nasce com `tester: true`. A atualização nunca sobrescreve o
`bridge.yaml` da cópia, e o `iniciar.py --regerar` também não acrescenta o campo.

- **Sem o campo, vale desligado:** o desenvolvedor roda os testes, como antes. O doctor mostra
  `✅ bridge.yaml: tester desligado (campo tester ausente …)`, com o modo de ligar.
- **Para ligar (pessoa ou Claude Code, sem Sprint rodando):** com backup do `bridge.yaml`, acrescente logo depois das
  linhas do `autonomia` as duas linhas do modelo (`templates\bridge.yaml`), a do valor e a do comentário, e, no
  bloco `execucao:`, as linhas `partes_testes`, `partes_juntas` e `preparo_testes`:

  ```yaml
  tester: true                        # true: um programa roda os testes numa cópia do projeto, a cada commit, enquanto o desenvolvedor segue, e a Sprint só fecha com o último commit passando
                                      # false: o desenvolvedor roda os testes, como antes
  ```

  ```yaml
    partes_testes: []                 # lista de comandos, um por parte (o tester roda cada um à parte); vazia: o comando_testes é a parte única
    partes_juntas: 1                  # quantas partes o tester roda ao mesmo tempo (1 de fábrica)
    preparo_testes: null              # null, ou o comando que o tester roda uma vez na cópia antes dos testes (ex.: uv sync)
  ```

  O doctor passa a mostrar `✅ bridge.yaml: tester ligado (true) …`, com os comandos. Vale na Sprint seguinte, depois
  do reinício do passo 7 (a ponte que estava no ar ainda é a de antes, sem o tester).

**O tester mais econômico** (da 0.8.0, opcional). A atualização lista `execucao.suite_completa`,
`execucao.partes_rapidas` e `execucao.pastas_de_registro` entre os campos novos e não os acrescenta: sem eles, o tester
segue o de sempre, com a suíte inteira a cada commit. Para ligar, o passo a passo do guia 03 ("O tester mais
econômico"): medir, escolher as partes rápidas, escrever as linhas em `execucao`, conferir no doctor e, se quiser,
desligar.

## O revisor numa cópia já instalada

O campo `revisor` do `bridge.yaml` (no primeiro nível, logo depois de `tester`) liga o revisor: no fim da Sprint, outro
Claude, numa sessão nova e só de leitura, revisa a entrega e grava um parecer, que é apoio (guia 03, passo 1). Uma
instalação nova já nasce com `revisor: true`. A atualização nunca sobrescreve o `bridge.yaml` da cópia, e o
`iniciar.py --regerar` também não acrescenta o campo.

- **Sem o campo, vale desligado:** a Sprint fecha como antes, sem parecer. O doctor mostra
  `✅ bridge.yaml: revisor desligado (campo revisor ausente …)`, com o modo de ligar.
- **Para ligar (pessoa ou Claude Code, sem Sprint rodando):** com backup do `bridge.yaml`, acrescente logo depois das
  linhas do `tester` as duas linhas do modelo (`templates\bridge.yaml`), a do valor e a do comentário:

  ```yaml
  revisor: true                       # true: no fim da Sprint, depois do tester, outro Claude, numa sessão nova e só de leitura, revisa a entrega e grava um parecer, que é apoio: não muda a Sprint nem aprova nada
                                      # false: sem revisor; a revisão do chat segue como antes
  ```

  O doctor passa a mostrar `✅ bridge.yaml: revisor ligado (true) …`. Vale na Sprint seguinte, depois do reinício do
  passo 7 (a ponte que estava no ar ainda é a de antes, sem o revisor).

## A fila de bilhetes numa cópia já instalada

O campo `fila` do `bridge.yaml` (no primeiro nível, logo depois de `revisor`) liga a fila: até 3 Sprints aprovadas, do
mesmo Item do Backlog e do mesmo branch, rodam um depois do outro e param sozinhos ao primeiro sinal ruim (guia 03, passo 1).
Uma instalação nova já nasce com `fila: true`. A atualização nunca sobrescreve o `bridge.yaml` da cópia, e o
`iniciar.py --regerar` também não acrescenta o campo. A fila só anda com o tester e o revisor ligados.

- **Sem o campo, vale desligado:** cada Sprint espera o chat entregar, como antes. O doctor mostra
  `✅ bridge.yaml: fila de bilhetes desligada (campo fila ausente …)`, com o modo de ligar.
- **Para ligar (pessoa ou Claude Code, sem Sprint rodando):** com backup do `bridge.yaml`, acrescente logo depois das
  linhas do `revisor` as duas linhas do modelo (`templates\bridge.yaml`), a do valor e a do comentário:

  ```yaml
  fila: true                          # true: até 3 Sprints aprovadas, do mesmo Item do Backlog e do mesmo branch, rodam uma depois da outra (as que esperam ficam em bridge-notes\fila\); a fila para sozinha ao primeiro sinal ruim
                                      # false: cada Sprint espera o chat entregar, como antes
  ```

  O doctor passa a mostrar `✅ bridge.yaml: fila de bilhetes ligada (true) …`, com quantos bilhetes esperam. Vale no
  fim da Sprint seguinte, depois do reinício do passo 7 (o executor que estava no ar ainda é o de antes, sem a fila).

## O acesso pela rede numa cópia já instalada

O campo `execucao.rede_observa` do `bridge.yaml` (logo depois de `porta_observa`) guarda se o observa abre também
pela rede local, para o celular ou outro computador do mesmo Wi-Fi (guia 03, passo 3). Sem o campo, vale desligado:
a página só abre neste computador, como antes. O `update.ps1` lista o campo entre os campos novos e não o acrescenta.

- **Para ligar:** na aba Configurações, bloco **Acesso pela rede**, marque **Permitir abrir pela rede** e clique em
  **Salvar** (a linha entra no `bridge.yaml`, com backup); o observa reinicia sozinho, e a página volta sozinha.
  À mão, a linha do modelo (`templates\bridge.yaml`):

  ```yaml
    rede_observa: false               # true: o observa abre também pela rede local (celular no mesmo Wi-Fi, só olhar), ao reiniciar; muda na aba Configurações
  ```

  com `true` no lugar de `false`. Vale quando o observa reinicia (`start.ps1 restart`, que lê o campo).

## Não verificado

- O caminho todo (passos 1 a 7, sem o `git pull` e sem o reinício) rodou numa pasta temporária, com uma
  cópia feita pelo iniciar e "envelhecida" à mão (um arquivo da base alterado, a base e o bloco do projeto do
  `soul.md` marcados, `versao_metodo` trocada): a base voltou à do modelo, o bloco do projeto, o `bridge.yaml` (salvo a
  versão) e o `bridge-notes\ponte.md` ficaram iguais. Ainda não houve uma versão nova de verdade do método para
  atualizar um projeto real.
- O passo 5 passou a usar o `iniciar.py --regerar`: numa cópia "envelhecida" à mão (uma linha a mais na base e uma
  nota do Product Owner no bloco do projeto), o resultado foi o mesmo do trecho de Python que o passo usava antes, byte a byte.
- Da 0.3.0 para a 0.4.0: numa pasta temporária, um projeto instalado com a 0.3.0 publicada passou pelos blocos dos
  passos 1 a 7 deste guia, tirados do próprio texto (sem o `git pull` e sem o reinício), com um modelo 0.4.0 montado
  com os arquivos que vão para o GitHub público e o Claude Desktop de mentira: o passo 5 disse `sem mudança`, a
  cópia ficou com `versao_metodo: 0.4.0`, o doctor saiu sem ❌ (a ponte respondeu com as 7 ferramentas), o commit
  levou só a pasta `auto-bridge` e o `bridge-notes\` não mudou. A 0.4.0 foi publicada depois desse ensaio.
