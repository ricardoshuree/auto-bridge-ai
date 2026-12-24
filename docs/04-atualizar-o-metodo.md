# 04 · Atualizar o método num projeto

Quando o modelo do auto-bridge ganha uma versão nova, a cópia dentro do projeto (`<projeto>\auto-bridge\`) não muda
sozinha. Este guia é o **caminho manual**: troca a **base** do método e nunca sobrescreve o que é do
projeto. Com o método como subpasta do projeto, atualizar é raro.

## Como ler este guia

Mesmo formato dos guias 01 a 03: cada passo diz **quem faz**, **onde**, o bloco completo, o que esperar, o que fazer
se der errado e o próximo passo. Cada bloco de comando vem com a marca 🟢 logo acima e termina com `#pronto`.

Os blocos usam as variáveis do guia 02, passo 1 (`$modelo` e `$projeto`). **Num terminal novo, cole antes aquele
bloco** com os valores do projeto.

## O que se troca e o que nunca se sobrescreve

| Troca-se (a base, vinda do modelo) | Nunca se sobrescreve (é do projeto) |
|---|---|
| `knowledge-bridge\`, `tools-bridge\` (sem o `.venv`), `templates\`, `docs\` (sem `docs\planejamento\`, que só existe no modelo) | `bridge.yaml` (só a linha `versao_metodo` muda, no passo 6) |
| `install.ps1`, `doctor.ps1`, `start.ps1`, `ajuda.py`, `README.md`, `NOTICE.md`, `.gitattributes` | `bridge-notes\` inteiro: bilhetes, andamento, placares, quadro e execuções |
| A **base** do `bridge-notes\soul.md` e do `bridge-notes\CLAUDE.md`: o trecho entre `<!-- auto-bridge:base:inicio -->` e `<!-- auto-bridge:base:fim -->` | O **bloco do projeto** do `soul.md` e do `CLAUDE.md`: o trecho entre `<!-- auto-bridge:projeto:inicio -->` e `<!-- auto-bridge:projeto:fim -->` |
| | `x_backup\` e `z_quarentena\` da cópia; o `CLAUDE.md` e o `.gitignore` da raiz do projeto |

Arquivo que saiu do modelo continua na cópia (nada se apaga); se o modelo aposentou um arquivo, o aviso vem na versão
nova.

A pasta `tests\` do modelo não vai para a cópia: são os testes do próprio auto-bridge, e o comando de testes do projeto
não deve encontrá-los. Uma cópia antiga que ainda tem `<projeto>\auto-bridge\tests\` segue
funcionando, e o doctor não reclama dela; a pasta pode sair: mova-a para `z_quarentena\` da cópia e faça o commit.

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

A atualização troca arquivos que o Claude Code usa: nenhum lote pode estar rodando neste projeto, e o git do projeto
precisa estar limpo (o commit anterior é o ponto de volta).

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
git -C $projeto status --short
$rodando = @(Get-ChildItem -Path (Join-Path $projeto 'auto-bridge\bridge-notes\execucoes\*\estado.json') -ErrorAction SilentlyContinue | Select-String -Pattern '"estado":\s*"rodando"' -List)
if ($rodando.Count -eq 0) { 'Ponte deste projeto livre.' } else { $rodando | ForEach-Object { "RODANDO: $($_.Path)" } }
#pronto
```

- **O que esperar:** nenhuma linha do `git status` e `Ponte deste projeto livre.`
- **Se der errado:** há arquivos alterados → faça o commit deles (ou peça ao chat) antes; `RODANDO: …` → espere o
  lote terminar.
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
robocopy $modelo $copia /E /XD (Join-Path $modelo '.git') (Join-Path $modelo 'bridge-notes') (Join-Path $modelo 'x_backup') (Join-Path $modelo 'z_quarentena') (Join-Path $modelo 'Claude outputs') (Join-Path $modelo 'docs\planejamento') (Join-Path $modelo 'tools-bridge\.venv') (Join-Path $modelo 'tests') __pycache__ .pytest_cache /XF (Join-Path $modelo 'bridge.yaml') /NFL /NDL /NJH /NP
if ($LASTEXITCODE -ge 8) { "ERRO: o robocopy terminou com o código $LASTEXITCODE" } else { "Base copiada (código $LASTEXITCODE do robocopy; de 0 a 7 é sucesso)." }
#pronto
```

- **O que esperar:** o resumo do robocopy (diretórios e arquivos copiados) e `Base copiada …`. O `bridge.yaml` e o
  `bridge-notes\` da cópia não são tocados.
- **Se der errado:** `ERRO: … código 8` ou mais → arquivo em uso ou sem permissão: feche o que estiver aberto na
  cópia e rode de novo (o backup do passo 3 e o commit anterior continuam lá).
- **O próximo é** o passo 5.

## Passo 5 · A base do soul.md e do CLAUDE.md

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell, na pasta da cópia.

Gera a base nova a partir dos `templates\` já atualizados, com os valores do `bridge.yaml` da cópia, e troca **só** o
trecho entre os marcadores `base:inicio` e `base:fim`; o bloco do projeto fica como está.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
& .\tools-bridge\.venv\Scripts\python.exe -c "
import sys
sys.path[:0] = ['tools-bridge/iniciar']
import iniciar
from pathlib import Path
valores = iniciar.valores_das_variaveis(Path('bridge.yaml').resolve())
a, b = '<!-- auto-bridge:base:inicio -->', '<!-- auto-bridge:base:fim -->'
for nome in ('soul.md', 'CLAUDE.md'):
    novo = iniciar.renderizar(iniciar.ler_texto(iniciar.TEMPLATES / nome), valores)
    arq = Path('bridge-notes') / nome
    velho = iniciar.ler_texto(arq)
    iniciar.gravar_crlf(arq, velho[:velho.index(a)] + novo[novo.index(a):novo.index(b)] + velho[velho.index(b):])
    print('OK    base trocada em', arq)
"
#pronto
```

- **O que esperar:** `OK    base trocada em bridge-notes\soul.md` e o mesmo para o `CLAUDE.md`.
- **Se der errado:** `ValueError: substring not found` → o arquivo perdeu um marcador (editado à mão): nada foi
  gravado nele; recoloque o marcador a partir do backup do passo 3 e rode de novo. `variável {{…}} … não existe no
  bridge.yaml` → a versão nova pede um campo novo no `bridge.yaml`: o aviso da versão diz qual.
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

- **Quem faz:** o commit, pessoa ou Claude Code; o reinício, **só pessoa**. **Onde:** PowerShell e a bandeja.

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

## Uma cópia antiga com `custo.freio_lote_usd`

O freio automático de custo saiu do método (interrompia o lote sem conclusão): o lote não para sozinho por custo,
a não ser pela parada automática, opcional e no fim do item, que você liga na aba Configurações; quem para é o
operador, no botão **Parar** da aba Ao vivo (guia 03, passo 3). Uma cópia de antes disso pode ter a linha
`freio_lote_usd` na seção `custo:` do `bridge.yaml`, que a atualização não muda (o `bridge.yaml` nunca é sobrescrito).

- **O que acontece com ela:** nada para. Com um número (ou outro valor) na linha, o doctor mostra
  `⚠️ bridge.yaml: custo.freio_lote_usd: … não tem efeito: o campo foi aposentado …`, e cada lote registra um evento
  "aviso" com o mesmo texto. Com `null`, ou sem a linha, nada aparece. A aba Configurações não mostra nem grava o campo.
- **O que fazer (pessoa ou Claude Code):** tirar a linha `freio_lote_usd` (e os comentários dela) do `bridge.yaml` da
  cópia, com backup antes, e conferir no doctor que o ⚠️ sumiu. O commit vai com o lote seguinte.
- **A linha `parada_lote_usd`:** uma cópia de antes da parada automática não a tem. Sem ela, a parada automática fica
  desligada; a aba Configurações insere a linha ao salvar, e o doctor não reclama da falta.
- **As execuções antigas** paradas pelo freio seguem com o texto delas ("freio de custo de US$ N atingido") na aba
  Ao vivo e no placar.

## Não verificado

- O caminho todo (passos 1 a 7, sem o `git pull` e sem o reinício) rodou numa pasta temporária, com uma
  cópia feita pelo iniciar e "envelhecida" à mão (um arquivo da base alterado, a base e o bloco do projeto do
  `soul.md` marcados, `versao_metodo` trocada): a base voltou à do modelo, o bloco do projeto, o `bridge.yaml` (salvo a
  versão) e o `bridge-notes\ponte.md` ficaram iguais. Ainda não houve uma versão nova de verdade do método para
  atualizar um projeto real.
