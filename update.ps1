# update.ps1 · atualiza o auto-bridge de um projeto para a versão mais nova do modelo
#
# Uso, na pasta do modelo (a pasta de onde você instalou):
#     powershell -NoProfile -ExecutionPolicy Bypass -File .\update.ps1
#     powershell -NoProfile -ExecutionPolicy Bypass -File .\update.ps1 -Projeto 'C:\projetos\x' [-SoConferir] [-Sim] [-Andamento <arquivo>]
# ou dentro da cópia (<projeto>\auto-bridge), que cuida do próprio projeto:
#     powershell -NoProfile -ExecutionPolicy Bypass -File .\update.ps1 [-SoConferir] [-Sim]
#
# Onde roda:
#   - dentro de uma cópia (projeto.pasta ".." no bridge.yaml): acha o modelo (a pasta padrão do prompt de
#     instalação; se faltar, git clone do endereço público) e chama o update.ps1 dele com este projeto.
#     Quem faz o trabalho é sempre o do modelo, porque o da cópia é trocado no caminho;
#   - na pasta do modelo, sem -Projeto: lista os projetos com auto-bridge registrados no Claude Desktop
#     (registrar.py --outros), com nome, pasta, versão de hoje e versão nova; com um só, já oferece; com
#     vários, você digita o número. O próprio modelo não entra na lista.
#
# A versão nova: git fetch na pasta do modelo e a maior entre a dela e a do origin, comparadas por números
# (0.10.0 é maior que 0.9.0). A do origin maior: git pull --ff-only, só depois do sim. Sem internet, usa a
# da pasta e diz isso. Nunca volta para uma versão mais antiga: projeto igual ou mais novo, "NADA A
# ATUALIZAR", sem mudar nada.
#
# Antes de perguntar, mostra: projeto, versão de hoje e nova, branch de hoje e novo, o que troca e o que não
# troca. Pergunta uma vez, "Atualizar agora? (S/N)": só s ou sim (sem diferença de maiúscula) atualiza. Uma
# resposta que começa com # (a linha #pronto do bloco colado) ou vazia não vale, e a pergunta se repete. Sem
# terminal para responder (entrada fechada): não atualiza e diz para usar -Sim.
#   -SoConferir  tudo, menos mudar (nem o git pull do modelo; dentro de uma cópia sem a pasta do modelo, não
#                baixa: diz que falta e qual comando baixa);
#   -Sim         não pergunta (o sim já foi dado no chat). Nunca passa por cima de uma recusa.
#   -Andamento   conta cada passo na hora, num arquivo (uma linha JSON por evento: hora, chave, situacao, detalhe,
#                acao; "rodando" ao começar cada passo da atualização, a situação do passo ao terminar, cada recusa
#                com a chave "recusa" (a das mudanças por guardar, com a lista em pendentes) e a última linha com a
#                chave "fim"). É o que a aba Update do observa lê enquanto a atualização roda. Não muda nada do
#                que o update.ps1 faz, das recusas nem da volta; a cópia passa a opção ao update.ps1 do modelo.
#
# Recusa antes de mudar qualquer coisa, com o motivo e a ação: pasta sem auto-bridge; o próprio modelo ou
# uma pasta que não é cópia instalada (a oficina); lote rodando nessa ponte; pasta fora do git ou fora de um
# branch; merge, rebase ou cherry-pick pela metade; mudança por guardar na auto-bridge\ que não seja registro
# de bridge-notes\ (o soul.md, o CLAUDE.md dela e o bridge.yaml por guardar também recusam); branch novo
# que já existe; git sem quem assina o commit; bridge.yaml da cópia sem a linha versao_metodo. Trabalho do dono por guardar fora da auto-bridge\: só avisa,
# e fica fora do commit.
#
# O que faz, nesta ordem: branch novo auto-bridge-<versão com hífens> a partir do atual; cópia de segurança
# em x_backup\update\<data>\ da cópia; troca da base (a mesma lista do docs\04: o que é do projeto nunca é
# sobrescrito; arquivo que saiu do modelo fica); iniciar.py --regerar; a linha versao_metodo do bridge.yaml
# (o resto do arquivo fica igual); uv sync; doctor da cópia; um commit só da auto-bridge, sem os registros
# de bridge-notes\ que já estavam por guardar. Nada é enviado. Falhou um passo antes do commit: volta ao
# branch de antes com os arquivos de antes (inclusive os registros por guardar), diz o passo e o motivo e
# termina com erro. Nunca com git reset, nunca apagando trabalho do dono.
#
# Campos que a versão nova tem no bridge.yaml e a cópia não saem numa lista: ficam desligados (ou no valor
# de fábrica) até você ligar. Resultado em bridge-notes\instalacao.json da cópia (fora do git), com
# "tipo": "atualizacao"; o instalacao.json que já existia vai antes para a cópia de segurança (x_backup\update\<data>\
# da cópia; numa recusa, uma pasta só com ele). Última linha: "ATUALIZAÇÃO PRONTA", "NADA A ATUALIZAR", "SÓ CONFERI: nada foi
# mudado", "NÃO ATUALIZEI: …" ou "FALTA RESOLVER: N". Saída 0 nas três primeiras; 1 nas outras. Nunca
# reinicia nem fecha o Claude Desktop; com lote rodando noutra ponte, avisa para não reiniciar ainda.
#
# Reusa as funções do install.ps1 e do uninstall.ps1 (carregados com ".", só definem as funções).
# Carregado com ". .\update.ps1" (os testes), também só define as funções. Só as funções
# Invoke-Atualizacao* gravam, trocam de branch ou rodam programas que mudam algo.
#
# Roda no Windows PowerShell 5.1 (salvo em UTF-8 com BOM e CRLF).

param([string]$Projeto, [switch]$SoConferir, [switch]$Sim, [string]$Andamento)

# Nomes só do update.ps1: o uninstall.ps1, carregado com ".", usa $ArgumentoProjeto e $ArgumentoSoConferir e os
# zeraria (e o param() dele e o do install.ps1 zeram $Projeto e $SoConferir).
$UpdateArgumentoProjeto = $Projeto
$UpdateArgumentoSoConferir = $SoConferir.IsPresent
$UpdateArgumentoSim = $Sim.IsPresent
$UpdateArgumentoAndamento = $Andamento
$UpdateComProjeto = $PSBoundParameters.ContainsKey('Projeto')
$UpdateCarregado = ($MyInvocation.InvocationName -eq '.')
. (Join-Path $PSScriptRoot 'uninstall.ps1')   # carrega também o install.ps1
$Projeto = $UpdateArgumentoProjeto
$SoConferir = $UpdateArgumentoSoConferir
$Sim = $UpdateArgumentoSim
$ComProjeto = $UpdateComProjeto
$ArquivoDoAndamento = $UpdateArgumentoAndamento   # -Andamento (vazio: nada é contado em arquivo)

$PastaPadraoDoModelo = 'C:\project-claude\auto-bridge-ai'   # a do prompt de instalação ($modelo)
$OrigemPublica = 'https://github.com/ricardoshuree/auto-bridge-ai.git'
$PrefixoDoBranch = 'auto-bridge-'
$SubpastaDoBackup = 'x_backup\update'
# A base que se troca: tudo do modelo, menos estas pastas e arquivos (relativos à raiz do modelo) e as
# pastas __pycache__ e .pytest_cache em qualquer nível. A mesma lista do docs\04, passo 4. O .git também como arquivo:
# num modelo tirado por git worktree (a cópia do tester, por exemplo), ele é um arquivo que aponta para outro repositório.
$PastasForaDaBase = @('.git', 'bridge-notes', 'x_backup', 'z_quarentena', 'Claude outputs', 'docs\planejamento', 'tools-bridge\.venv', 'tests')
$PastasForaEmQualquerNivel = @('__pycache__', '.pytest_cache')
$ArquivosForaDaBase = @('.git', 'bridge.yaml', 'tools-bridge\observa\.observa.log')
$InstrucoesDaCopia = @('bridge-notes\soul.md', 'bridge-notes\CLAUDE.md')
$MaximoDeTentativas = 20

# ── Versões ──────────────────────────────────────────────────────────────────

function ConvertTo-NumerosDaVersao([string]$Versao) {
    # "0.10.0" → 0, 10, 0; o que não for número com pontos → $null.
    $v = "$Versao".Trim().Trim('"').Trim("'")
    if ($v -notmatch '^\d+(\.\d+)*$') { return $null }
    return , ([int[]]@($v.Split('.') | ForEach-Object { [int]$_ }))
}

function Compare-Versao([string]$A, [string]$B) {
    # -1, 0 ou 1, número a número (0.10.0 é maior que 0.9.0; 0.6 é igual a 0.6.0); versão inválida é a menor.
    $na = ConvertTo-NumerosDaVersao $A
    $nb = ConvertTo-NumerosDaVersao $B
    if ($null -eq $na -and $null -eq $nb) { return 0 }
    if ($null -eq $na) { return -1 }
    if ($null -eq $nb) { return 1 }
    $n = [Math]::Max($na.Count, $nb.Count)
    for ($i = 0; $i -lt $n; $i++) {
        $x = if ($i -lt $na.Count) { $na[$i] } else { 0 }
        $y = if ($i -lt $nb.Count) { $nb[$i] } else { 0 }
        if ($x -lt $y) { return -1 }
        if ($x -gt $y) { return 1 }
    }
    return 0
}

function Get-VersaoDoTexto([string]$Texto) {
    $m = [regex]::Match("$Texto", '(?m)^versao_metodo:[ \t]*"?([^"\s#]+)')
    if ($m.Success) { return $m.Groups[1].Value }
    return $null
}

function Get-VersaoDoYaml([string]$Arquivo) {
    if (-not (Test-Path -LiteralPath $Arquivo -PathType Leaf)) { return $null }
    return Get-VersaoDoTexto ([IO.File]::ReadAllText($Arquivo, [Text.Encoding]::UTF8))
}

function Get-NomeDoBranch([string]$Versao) { $PrefixoDoBranch + ("$Versao".Trim() -replace '[^0-9A-Za-z]+', '-') }

function Get-VersaoNova([string]$Modelo) {
    # A versão da pasta do modelo e a do origin (depois do git fetch); a maior vale. Pull: a do origin é
    # maior (o git pull --ff-only vem só depois do sim). Texto: de onde veio, em linguagem simples.
    $daPasta = Get-VersaoDoYaml (Join-Path $Modelo 'bridge.yaml')
    $r = [pscustomobject]@{ Versao = $daPasta; DaPasta = $daPasta; DoOrigin = $null; Ref = $null; Pull = $false; Texto = '' }
    if (-not (Test-Path -LiteralPath (Join-Path $Modelo '.git'))) { $r.Texto = "a da pasta do modelo ($daPasta); a pasta não é um clone do git, sem conferir o GitHub"; return $r }
    $ref = Get-PrimeiraLinha (& git -C $Modelo rev-parse --abbrev-ref --symbolic-full-name '@{u}' 2>$null)
    if ($LASTEXITCODE -ne 0 -or -not $ref) { $r.Texto = "a da pasta do modelo ($daPasta); o branch dela não acompanha um remoto"; return $r }
    $remoto = ($ref -split '/')[0]
    $antes = $env:GIT_TERMINAL_PROMPT
    $env:GIT_TERMINAL_PROMPT = '0'
    try { $f = Invoke-Nativo 'git' @('-C', $Modelo, 'fetch', '-q', $remoto) } finally { $env:GIT_TERMINAL_PROMPT = $antes }
    if ($f.Codigo -ne 0) { $r.Texto = "a da pasta do modelo ($daPasta): sem internet (ou sem acesso ao GitHub), o git fetch não respondeu ($(Get-LinhaDeErro $f))"; return $r }
    $texto = (& git -C $Modelo show "${ref}:bridge.yaml" 2>$null) -join "`n"
    $doOrigin = Get-VersaoDoTexto $texto
    $r.Ref = $ref
    $r.DoOrigin = $doOrigin
    if ($doOrigin -and (Compare-Versao $doOrigin $daPasta) -gt 0) {
        $r.Versao = $doOrigin; $r.Pull = $true
        $r.Texto = "a do GitHub ($doOrigin, em $ref), mais nova que a da pasta do modelo ($daPasta): a pasta recebe a $doOrigin pelo git pull --ff-only, só depois do sim"
    } elseif ($doOrigin -and (Compare-Versao $doOrigin $daPasta) -lt 0) {
        $r.Texto = "a da pasta do modelo ($daPasta), mais nova que a do GitHub ($doOrigin): sem git pull"
    } else { $r.Texto = "a da pasta do modelo ($daPasta), a mesma do GitHub" }
    return $r
}

# ── A base do modelo e o que muda na cópia ───────────────────────────────────

function Test-ForaDaBase([string]$Rel, [bool]$EhPasta) {
    $nome = Split-Path -Leaf $Rel
    if ($EhPasta) { return (@($PastasForaDaBase | Where-Object { $_ -ieq $Rel }).Count -gt 0) -or ($PastasForaEmQualquerNivel -contains $nome) }
    return (@($ArquivosForaDaBase | Where-Object { $_ -ieq $Rel }).Count -gt 0)
}

function Get-ArquivosDaBase([string]$Modelo) {
    # Os arquivos da base (caminho relativo), sem seguir atalhos de pasta.
    $saida = New-Object System.Collections.ArrayList
    $pilha = New-Object System.Collections.Stack
    $pilha.Push('')
    while ($pilha.Count -gt 0) {
        $rel = $pilha.Pop()
        $dir = New-Object IO.DirectoryInfo (Get-CaminhoLongo $(if ($rel) { "$Modelo\$rel" } else { $Modelo }))
        foreach ($i in $dir.GetFileSystemInfos()) {
            $r = if ($rel) { "$rel\$($i.Name)" } else { $i.Name }
            if ($i.Attributes -band [IO.FileAttributes]::Directory) {
                if ($i.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
                if (-not (Test-ForaDaBase $r $true)) { $pilha.Push($r) }
            } elseif (-not (Test-ForaDaBase $r $false)) { [void]$saida.Add($r) }
        }
    }
    return @($saida | Sort-Object)
}

function Test-MesmoConteudo([string]$A, [string]$B) {
    $fa = New-Object IO.FileInfo (Get-CaminhoLongo $A)
    $fb = New-Object IO.FileInfo (Get-CaminhoLongo $B)
    if ($fa.Length -ne $fb.Length) { return $false }
    return [Linq.Enumerable]::SequenceEqual([byte[]][IO.File]::ReadAllBytes($fa.FullName), [byte[]][IO.File]::ReadAllBytes($fb.FullName))
}

function Get-MudancasDaBase([string]$Modelo, [string]$Copia) {
    # Mudam: na cópia com outro conteúdo; Entram: não estão na cópia; Iguais: quantos ficam como estão.
    $mudam = New-Object System.Collections.ArrayList
    $entram = New-Object System.Collections.ArrayList
    $iguais = 0
    foreach ($rel in (Get-ArquivosDaBase $Modelo)) {
        $c = Join-Path $Copia $rel
        if (-not [IO.File]::Exists((Get-CaminhoLongo $c))) { [void]$entram.Add($rel) }
        elseif (Test-MesmoConteudo (Join-Path $Modelo $rel) $c) { $iguais += 1 }
        else { [void]$mudam.Add($rel) }
    }
    [pscustomobject]@{ Mudam = @($mudam); Entram = @($entram); Iguais = $iguais }
}

function Get-CamposDoYaml([string]$Arquivo) {
    # Os campos do primeiro nível e os de dentro de cada seção ("secao.campo"), sem os itens de lista. O campo de
    # seção comentado com o valor de fábrica ("  # campo: valor", como os do tester mais econômico no modelo) conta.
    if (-not (Test-Path -LiteralPath $Arquivo -PathType Leaf)) { return @() }
    $campos = New-Object System.Collections.ArrayList
    $secao = $null
    foreach ($l in [IO.File]::ReadAllLines($Arquivo, [Text.Encoding]::UTF8)) {
        $l = $l.TrimStart([char]0xFEFF)
        if ($l -match '^([A-Za-z_][A-Za-z0-9_]*)\s*:') { $secao = $Matches[1]; [void]$campos.Add($secao); continue }
        if ($secao -and $l -match '^  ([A-Za-z_][A-Za-z0-9_]*)\s*:') { [void]$campos.Add("$secao.$($Matches[1])") }
        elseif ($secao -and $l -cmatch '^  #\s?([a-z_][a-z0-9_]*): \S') { [void]$campos.Add("$secao.$($Matches[1])") }
    }
    return @($campos)
}

function Get-CamposNovos([string]$Modelo, [string]$Copia) {
    # Os campos do templates\bridge.yaml do modelo que o bridge.yaml da cópia não tem.
    $daCopia = @(Get-CamposDoYaml (Join-Path $Copia 'bridge.yaml'))
    @(Get-CamposDoYaml (Join-Path $Modelo 'templates\bridge.yaml') | Where-Object { $daCopia -notcontains $_ })
}

# ── O projeto ────────────────────────────────────────────────────────────────

function Get-StatusDoProjeto([string]$Proj) {
    # Cada mudança por guardar (caminho relativo à pasta do projeto, com "/"), com os arquivos um a um.
    $prefixo = "$(Get-PrimeiraLinha (& git -C $Proj rev-parse --show-prefix 2>$null))"
    foreach ($l in @(& git -C $Proj -c core.quotepath=off status --porcelain --untracked-files=all -- . 2>$null | Where-Object { $_ })) {
        $c = $l.Substring(3).Trim('"')
        if ($c -match ' -> ') { $c = ($c -split ' -> ')[-1].Trim('"') }
        if ($prefixo -and $c.StartsWith($prefixo)) { $c = $c.Substring($prefixo.Length) }
        $c
    }
}

function Get-RegistrosPorGuardar([string]$Proj) {
    # Os registros de bridge-notes\ da cópia por guardar (ficam fora do commit da atualização).
    @(Get-StatusDoProjeto $Proj | Where-Object { $_ -like 'auto-bridge/bridge-notes/*' })
}

function Get-TrabalhoForaDaCopia([string]$Proj) {
    @(Get-StatusDoProjeto $Proj | Where-Object { $_ -notlike 'auto-bridge/*' })
}

function Get-ProjetosRegistrados {
    # Os projetos com auto-bridge registrados no Claude Desktop, sem o próprio modelo: as cópias com
    # projeto.pasta "..", com nome, pasta, versão e ponte.
    $lista = foreach ($o in @(Get-OutrosProjetos $Raiz)) {
        $copia = "$($o.raiz)".TrimEnd('\')
        $yaml = Join-Path $copia 'bridge.yaml'
        if ((Test-Dentro $copia $Raiz) -or (Test-Dentro $Raiz $copia)) { continue }
        if ((Read-CampoYaml $yaml 'projeto' 'pasta') -ne '..') { continue }
        [pscustomobject]@{
            Nome = "$(Read-CampoYaml $yaml 'projeto' 'nome')"
            Pasta = (Split-Path -Parent $copia)
            Copia = $copia
            Versao = Get-VersaoDoYaml $yaml
            Servidor = "$($o.servidor)"
        }
    }
    return @($lista)
}

function Read-Resposta {
    # Uma linha do terminal; $null se não há terminal para responder (entrada fechada).
    try {
        if ([Console]::IsInputRedirected) { return [Console]::In.ReadLine() }
        return Read-Host
    } catch { return $null }
}

function Read-RespostaValida([string]$Pergunta) {
    # A pergunta até vir uma resposta que valha: começar com # (a linha #pronto do bloco colado) ou vir
    # vazia não vale. $null: sem terminal para responder. A pergunta vai direto ao terminal (Write-Host):
    # o que a função devolve é só a resposta.
    for ($k = 0; $k -lt $MaximoDeTentativas; $k++) {
        Write-Host $Pergunta
        $r = Read-Resposta
        if ($null -eq $r) { return $null }
        $r = "$r".Trim()
        if (-not $r -or $r.StartsWith('#')) { continue }
        return $r
    }
    return $null
}

function Test-RespostaSim([string]$Resposta) { @('s', 'sim') -contains "$Resposta".Trim().ToLowerInvariant() }

# ── O que grava, troca de branch ou roda programas (os testes trocam por falsas) ─

function Invoke-AtualizacaoClone([string]$Pasta) { Invoke-Nativo 'git' @('clone', '-q', $OrigemPublica, $Pasta) }

function Invoke-AtualizacaoDoModelo([string]$Modelo, [string]$Proj, [bool]$SoConferir, [bool]$Sim) {
    # A cópia chama o update.ps1 do modelo no mesmo terminal, sem passar a saída por aqui (a pergunta e a
    # resposta vão direto entre você e ele); devolve o código de saída.
    $a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $Modelo 'update.ps1'), '-Projeto', $Proj)
    if ($SoConferir) { $a += '-SoConferir' }
    if ($Sim) { $a += '-Sim' }
    if ($ArquivoDoAndamento) { $a += @('-Andamento', $ArquivoDoAndamento) }
    $linha = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + (ConvertTo-ArgumentoNativo $_) + '"' } else { $_ } }) -join ' '
    $p = Start-Process -FilePath 'powershell.exe' -ArgumentList $linha -NoNewWindow -PassThru
    $null = $p.Handle   # no 5.1, sem guardar o Handle antes, o ExitCode volta vazio
    $p.WaitForExit()
    return $p.ExitCode
}

function Invoke-AtualizacaoPull([string]$Modelo) {
    $antes = $env:GIT_TERMINAL_PROMPT
    $env:GIT_TERMINAL_PROMPT = '0'
    try { Invoke-Nativo 'git' @('-C', $Modelo, 'pull', '-q', '--ff-only') } finally { $env:GIT_TERMINAL_PROMPT = $antes }
}

function Invoke-AtualizacaoBranch([string]$Proj, [string]$Novo) { Invoke-Nativo 'git' @('-C', $Proj, 'checkout', '-q', '-b', $Novo) }

function New-PastaDoBackup([string]$Copia) {
    # x_backup\update\<data>\ da cópia, nova (com _2, _3… se a da mesma hora já existe); devolve a pasta.
    $base = Join-Path $Copia "$SubpastaDoBackup\$(Get-Date -Format 'yyyyMMdd_HHmmss')"
    $destino = $base; $n = 2
    while (Test-Path -LiteralPath $destino) { $destino = "${base}_$n"; $n += 1 }
    New-Item -ItemType Directory -Force -Path $destino -ErrorAction Stop | Out-Null
    return $destino
}

function Invoke-AtualizacaoCopiaDeSeguranca([string]$Copia, $Mudam, $Entram) {
    # Copia os arquivos que a troca sobrescreve, o bridge.yaml e as duas instruções; grava a lista dos que
    # entram (a volta os tira). Confere a contagem; devolve a pasta.
    $destino = New-PastaDoBackup $Copia
    $lista = @(@($Mudam) + @('bridge.yaml') + $InstrucoesDaCopia | Where-Object { $_ } | Select-Object -Unique)
    $copiados = 0
    foreach ($rel in $lista) {
        $de = Join-Path $Copia $rel
        if (-not [IO.File]::Exists((Get-CaminhoLongo $de))) { continue }
        $para = Join-Path $destino "arquivos\$rel"
        [void][IO.Directory]::CreateDirectory((Get-CaminhoLongo (Split-Path -Parent $para)))
        [IO.File]::Copy((Get-CaminhoLongo $de), (Get-CaminhoLongo $para), $false)
        $copiados += 1
    }
    $guardados = if (Test-Path -LiteralPath (Join-Path $destino 'arquivos')) { @((Get-ArquivosDaPasta (Join-Path $destino 'arquivos')).Arquivos).Count } else { 0 }
    if ($guardados -ne $copiados) { throw "a cópia de segurança tem $guardados arquivos, e deveria ter $copiados" }
    $manifesto = [ordered]@{ hora = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'); guardados = @($lista); entram = @($Entram) }
    [IO.File]::WriteAllText((Join-Path $destino 'atualizacao.json'), (ConvertTo-Json -InputObject $manifesto -Depth 4), (New-Object Text.UTF8Encoding($false)))
    return $destino
}

function Invoke-AtualizacaoTroca([string]$Modelo, [string]$Copia, $Lista) {
    # Copia da base do modelo para a cópia os arquivos da lista (os que mudam e os que entram).
    foreach ($rel in @($Lista)) {
        $para = Join-Path $Copia $rel
        [void][IO.Directory]::CreateDirectory((Get-CaminhoLongo (Split-Path -Parent $para)))
        [IO.File]::Copy((Get-CaminhoLongo (Join-Path $Modelo $rel)), (Get-CaminhoLongo $para), $true)
    }
}

function Invoke-AtualizacaoRegerar([string]$Copia) {
    Invoke-Nativo (Join-Path $Copia 'tools-bridge\.venv\Scripts\python.exe') @((Join-Path $Copia 'tools-bridge\iniciar\iniciar.py'), '--regerar')
}

function Invoke-AtualizacaoVersao([string]$Copia, [string]$Versao) {
    # Só a linha versao_metodo muda; o resto do arquivo (fim de linha, BOM, comentários) fica byte a byte.
    $arq = Join-Path $Copia 'bridge.yaml'
    $texto = $Latin1.GetString([IO.File]::ReadAllBytes($arq))
    $rx = [regex]'(?m)^versao_metodo:[ \t]*[^ \t\r\n#]+'
    if (-not $rx.IsMatch($texto)) { throw 'o bridge.yaml da cópia não tem a linha versao_metodo' }
    $novo = $rx.Replace($texto, "versao_metodo: $Versao", 1)
    [IO.File]::WriteAllBytes($arq, $Latin1.GetBytes($novo))
}

function Invoke-AtualizacaoUvSync([string]$Copia) { Invoke-ProjetoUvSync $Copia }

function Invoke-AtualizacaoDoctor([string]$Copia) { Invoke-ProjetoDoctor $Copia }

function Invoke-AtualizacaoCommit([string]$Proj, $Caminhos, [string]$Mensagem) {
    $add = Invoke-Nativo 'git' (@('-C', $Proj, 'add', '-A', '--') + @($Caminhos))
    if ($add.Codigo -ne 0) { return $add }
    Invoke-Nativo 'git' (@('-C', $Proj, 'commit', '-q', '-m', $Mensagem, '--') + @($Caminhos))
}

function Invoke-AtualizacaoVolta($Estado) {
    # Volta ao que era: tira do índice o que o commit pôs, devolve os arquivos guardados, tira os que
    # entraram, volta ao branch de antes e apaga o branch novo (sem commit, ele é o mesmo commit do de
    # antes). Devolve as linhas do que fez e do que não deu.
    $linhas = New-Object System.Collections.ArrayList
    $p = $Estado.Projeto
    if ($Estado.Indexou) {
        $r = Invoke-Nativo 'git' (@('-C', $p, 'restore', '-q', '--staged', '--') + @($Estado.Caminhos))
        if ($r.Codigo -ne 0) { [void]$linhas.Add("não deu para tirar do índice: $(Get-LinhaDeErro $r)") }
    }
    if ($Estado.Backup) {
        $guardados = Join-Path $Estado.Backup 'arquivos'
        $devolvidos = 0
        if (Test-Path -LiteralPath $guardados) {
            foreach ($rel in @((Get-ArquivosDaPasta $guardados).Arquivos)) {
                try { [IO.File]::Copy((Get-CaminhoLongo "$guardados\$rel"), (Get-CaminhoLongo (Join-Path $Estado.Copia $rel)), $true); $devolvidos += 1 }
                catch { [void]$linhas.Add("não deu para devolver $rel ($($_.Exception.Message))") }
            }
        }
        $tirados = 0
        foreach ($rel in @($Estado.Entram)) {
            $alvo = Join-Path $Estado.Copia $rel
            if (-not (Test-Dentro $alvo $Estado.Copia) -or $alvo.TrimEnd('\') -ieq $Estado.Copia.TrimEnd('\')) { continue }
            try {
                if ([IO.File]::Exists((Get-CaminhoLongo $alvo))) { [IO.File]::Delete((Get-CaminhoLongo $alvo)); $tirados += 1 }
                $dir = Split-Path -Parent $alvo
                while ((Test-Dentro $dir $Estado.Copia) -and $dir.TrimEnd('\') -ine $Estado.Copia.TrimEnd('\') -and
                       [IO.Directory]::Exists((Get-CaminhoLongo $dir)) -and @([IO.Directory]::GetFileSystemEntries((Get-CaminhoLongo $dir))).Count -eq 0) {
                    [IO.Directory]::Delete((Get-CaminhoLongo $dir)); $dir = Split-Path -Parent $dir
                }
            } catch { [void]$linhas.Add("não deu para tirar $rel ($($_.Exception.Message))") }
        }
        [void]$linhas.Add("$devolvidos arquivo(s) devolvidos da cópia de segurança e $tirados que tinham entrado tirados")
    }
    if ($Estado.TrocouBranch) {
        $r = Invoke-Nativo 'git' @('-C', $p, 'checkout', '-q', $Estado.BranchAntes)
        if ($r.Codigo -ne 0) { [void]$linhas.Add("não deu para voltar ao branch $($Estado.BranchAntes): $(Get-LinhaDeErro $r)") }
        else {
            [void]$linhas.Add("de volta ao branch $($Estado.BranchAntes)")
            $r = Invoke-Nativo 'git' @('-C', $p, 'branch', '-q', '-d', $Estado.BranchNovo)
            if ($r.Codigo -eq 0) { [void]$linhas.Add("branch $($Estado.BranchNovo) apagado (não tinha commit)") }
            else { [void]$linhas.Add("o branch $($Estado.BranchNovo) ficou: $(Get-LinhaDeErro $r)") }
        }
    }
    if ($Estado.UvSincronizou) {
        $r = Invoke-AtualizacaoUvSync $Estado.Copia
        if ($r.Codigo -eq 0) { [void]$linhas.Add('ferramentas da cópia de volta às de antes (uv sync)') }
        else { [void]$linhas.Add("o uv sync de volta falhou ($(Get-LinhaDeErro $r)): rode em $($Estado.Copia): uv sync --project tools-bridge --locked") }
    }
    return @($linhas)
}

# ── A saída ──────────────────────────────────────────────────────────────────

function Write-AndamentoDoPasso([string]$Chave, [string]$Situacao, [string]$Detalhe = '', [string]$Acao = '', $Pendentes = $null) {
    # -Andamento: uma linha JSON por evento, gravada na hora (UTF-8 sem BOM). Sem -Andamento, nada; uma falha ao gravar
    # não muda a atualização.
    if (-not $ArquivoDoAndamento) { return }
    $o = [ordered]@{ hora = (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK'); chave = $Chave; situacao = $Situacao; detalhe = $Detalhe; acao = $Acao }
    if ($null -ne $Pendentes) { $o.pendentes = @($Pendentes) }
    try { [IO.File]::AppendAllText($ArquivoDoAndamento, (ConvertTo-Json -InputObject $o -Compress -Depth 3) + "`n", (New-Object Text.UTF8Encoding($false))) } catch { }
}

function Add-PassoDaAtualizacao([string]$Chave, [string]$Texto, [string]$Situacao, [string]$Detalhe = '', [string]$Acao = '') {
    [void]$script:PassosDaAtualizacao.Add([ordered]@{ chave = $Chave; passo = $Texto; situacao = $Situacao; detalhe = $Detalhe; acao = $Acao })
    Write-AndamentoDoPasso $Chave $Situacao $Detalhe $Acao
    $nivel = if ($Situacao -eq 'falta') { $ERRO } else { $OK }
    $extra = if ($Detalhe) { " · $Detalhe" } else { '' }
    Write-Conferencia $nivel "$Texto`: $Situacao$extra" $Acao
}

function Add-RecusaDaAtualizacao([string]$Texto, [string]$Acao, $Pendentes = $null) {
    $script:Faltas += 1
    [void]$script:PassosDaAtualizacao.Add([ordered]@{ chave = 'recusa'; passo = 'recusado'; situacao = 'falta'; detalhe = $Texto; acao = $Acao })
    Write-AndamentoDoPasso 'recusa' 'falta' $Texto $Acao $Pendentes
    Write-Conferencia $ERRO "recusado: $Texto" "$Acao; nada foi mudado"
}

function Add-AvisoDaAtualizacao([string]$Texto, [string]$Acao = '') {
    [void]$script:AvisosDaAtualizacao.Add($Texto)
    Write-Conferencia $AVISO $Texto $Acao
}

function Save-Atualizacao([string]$Resultado) {
    # bridge-notes\instalacao.json da cópia (fora do git), com "tipo": "atualizacao"; com -SoConferir, nada.
    $i = $script:Info
    if ($script:SoConferindo -or -not $i -or -not $i.Copia) { return }
    $notas = Join-Path $i.Copia 'bridge-notes'
    if (-not (Test-Path -LiteralPath $notas -PathType Container)) { return }
    $faltas = @($script:PassosDaAtualizacao | Where-Object { $_.situacao -eq 'falta' }).Count
    $arq = Join-Path $notas 'instalacao.json'
    if (Test-Path -LiteralPath $arq -PathType Leaf) {
        # o de antes (a instalação ou a atualização anterior) vai para a cópia de segurança antes de ser trocado;
        # sem a desta rodada (uma recusa, ou nada a atualizar), numa pasta nova, só com ele
        try {
            $pasta = if ($i.Backup -and (Test-Path -LiteralPath $i.Backup -PathType Container)) { $i.Backup } else { New-PastaDoBackup $i.Copia }
            [IO.File]::Copy($arq, (Join-Path $pasta 'instalacao.json'), $true)
            Write-Output "O instalacao.json de antes ficou guardado em $(Join-Path $pasta 'instalacao.json')"
        } catch {
            Write-Output "$AVISO não deu para guardar o instalacao.json de antes ($($_.Exception.Message)); ele não foi trocado"
            return
        }
    }
    $obj = [ordered]@{
        hora = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
        tipo = 'atualizacao'
        projeto = $i.Nome
        pasta = $i.Projeto
        ponte = $i.Servidor
        prefixo = $i.Prefixo
        porta = $i.Porta
        versao_antes = $i.VersaoAntes
        versao_depois = $i.VersaoDepois
        branch_antes = $i.BranchAntes
        branch_novo = $i.BranchNovo
        commit = $i.Commit
        passos = @($script:PassosDaAtualizacao)
        avisos = @($script:AvisosDaAtualizacao)
        campos_novos = @($i.CamposNovos)
        instrucoes_mudaram = [bool]$i.InstrucoesMudaram
        backup = $i.Backup
        faltas = $faltas
        resultado = $Resultado
        pronto = $(if ($Resultado -eq 'ATUALIZAÇÃO PRONTA' -or $Resultado -eq 'NADA A ATUALIZAR') { 'sim' } else { 'não' })
    }
    try {
        [IO.File]::WriteAllText($arq, (ConvertTo-Json -InputObject $obj -Depth 6), (New-Object Text.UTF8Encoding($false)))
        Write-Output "Resultado gravado em $arq"
    } catch { Write-Output "$AVISO não deu para gravar o instalacao.json ($($_.Exception.Message))" }
}

function Complete-Atualizacao([string]$Final, [int]$Codigo) {
    # $Final: a última linha; sem ela, "FALTA RESOLVER: N" pelas recusas.
    if (-not $Final) { $Final = "FALTA RESOLVER: $($script:Faltas)"; $Codigo = 1 }
    Write-Output ''
    Write-Output "Resumo: $($script:Contagem[$OK]) $OK · $($script:Contagem[$AVISO]) $AVISO · $($script:Contagem[$ERRO]) $ERRO"
    Save-Atualizacao $Final
    Write-AndamentoDoPasso 'fim' $Final
    Write-Output ''
    Write-Output $Final
    $script:CodigoSaida = $Codigo
}

function Write-OQueTroca($Info, $Mudancas) {
    Write-Output ''
    Write-Output "Projeto: $($Info.Nome) ($($Info.Projeto))"
    Write-Output "Versão: $($Info.VersaoAntes) hoje → $($Info.VersaoDepois)"
    Write-Output "Branch: $($Info.BranchAntes) hoje → $($Info.BranchNovo), novo, a partir dele; um commit só, sem envio"
    Write-Output 'Troca (a base, vinda do modelo): knowledge-bridge\, tools-bridge\, templates\, docs\, os .ps1, o ajuda.py, os README e o NOTICE.md; a base do soul.md e do CLAUDE.md de bridge-notes\ (entre os marcadores base) e a linha versao_metodo do bridge.yaml.'
    if ($Mudancas) { Write-Output "   arquivos da base: $(@($Mudancas.Mudam).Count) mudam, $(@($Mudancas.Entram).Count) entram, $($Mudancas.Iguais) ficam iguais" }
    else { Write-Output '   arquivos da base: contados depois do git pull da pasta do modelo' }
    Write-Output 'Não troca (é do projeto): o resto do bridge.yaml, o bridge-notes\ inteiro (bilhetes, andamento, Métricas, quadro, execuções), o bloco do projeto do soul.md e do CLAUDE.md, o x_backup\ e o z_quarentena\ da cópia, o código do projeto e o CLAUDE.md e o .gitignore da raiz. Arquivo que saiu do modelo continua na cópia.'
    if (@($Info.CamposNovos).Count -gt 0) {
        Write-Output "Campos novos da versão $($Info.VersaoDepois) que o bridge.yaml da cópia não tem (ficam desligados, ou no valor de fábrica, até você ligar): $(@($Info.CamposNovos) -join ', ')"
    }
    Write-Output ''
}

function Write-OQueESeu($Info) {
    Write-Output ''
    Write-Output 'O que é seu, nesta ordem:'
    $n = 1
    if ($Info.InstrucoesMudaram) { Write-Output "  $n. A base do soul.md mudou: cole de novo o conteúdo de $(Join-Path $Info.Copia 'bridge-notes\soul.md') nas Instruções do Project, com as suas instruções preservadas."; $n += 1 }
    if ($script:OutroRodando) { Write-Output "  $n. Não reinicie o Claude Desktop ainda: há uma Sprint rodando noutra ponte ($script:OutroRodando). Quando ela terminar, reinicie pela bandeja (Sair, e abra de novo): a ponte nova só vale depois disso." }
    else { Write-Output "  $n. Reinicie o Claude Desktop pela bandeja (Sair, e abra de novo): a ponte nova só vale depois disso. Confira antes que nenhuma Sprint está rodando." }
    $n += 1
    Write-Output "  $n. Se o observa desta cópia estiver aberto, reinicie-o, na pasta $($Info.Copia): powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 restart ; e recarregue a página com Ctrl+F5: até lá, ele segue com a tela antiga."
    $n += 1
    if (@($Info.CamposNovos).Count -gt 0) { Write-Output "  $n. Os campos novos ($(@($Info.CamposNovos) -join ', ')) estão desligados: o docs\04 diz como ligar cada um."; $n += 1 }
    if (Test-Path -LiteralPath (Get-ListaDoDesempenho)) { Write-Output "  $n. Este computador tem o ajuste de energia do desempenho.ps1: se o ambiente Python da cópia foi refeito, rode de novo, num PowerShell de administrador, na pasta $($Info.Copia): $ComandoDesempenho ajustar"; $n += 1 }
    Write-Output "  $n. O branch $($Info.BranchNovo) fica só nesta máquina: quando quiser, junte-o ao $($Info.BranchAntes) (o chat faz isso na próxima Sprint, com o seu sim)."
}

# ── O fluxo ──────────────────────────────────────────────────────────────────

function Invoke-AtualizacaoNaCopia([string]$ProjetoBruto, [bool]$ComProjeto, [switch]$SoConferir, [switch]$Sim) {
    # Dentro de uma cópia: acha o modelo e chama o update.ps1 dele com este projeto.
    $proj = Split-Path -Parent $Raiz.TrimEnd('\')
    Write-Output "update · a cópia $Raiz · projeto $proj"
    if ($ComProjeto -and $ProjetoBruto) {
        $p = Get-ProblemaDoCaminho $ProjetoBruto
        if ($p.StartsWith('!') -or $p.TrimEnd('\') -ine $proj) {
            Add-RecusaDaAtualizacao "o update.ps1 de uma cópia cuida só do projeto dela ($proj)" 'para outro projeto, rode o update.ps1 da pasta do modelo com -Projeto'
            Complete-Atualizacao '' 1; return
        }
    }
    $modelo = $PastaPadraoDoModelo
    if (-not (Test-Path -LiteralPath $modelo -PathType Container)) {
        if ($SoConferir) {
            Add-RecusaDaAtualizacao "a pasta do modelo ($modelo) não existe, e com -SoConferir nada é baixado" "para baixar: git clone $OrigemPublica '$modelo' ; depois rode de novo"
            Complete-Atualizacao '' 1; return
        }
        Write-Output "a pasta do modelo ($modelo) não existe: baixando do endereço público ($OrigemPublica)"
        $r = Invoke-AtualizacaoClone $modelo
        if ($r.Codigo -ne 0) {
            Write-Linhas $r
            Add-RecusaDaAtualizacao "não deu para baixar o modelo em $modelo ($(Get-LinhaDeErro $r))" "confira a internet e rode de novo, ou baixe à mão: git clone $OrigemPublica '$modelo'"
            Complete-Atualizacao '' 1; return
        }
    }
    if (-not (Test-Path -LiteralPath (Join-Path $modelo 'update.ps1') -PathType Leaf)) {
        Add-RecusaDaAtualizacao "a pasta do modelo ($modelo) é de uma versão sem o update.ps1" "traga a versão nova para ela: git -C '$modelo' pull --ff-only ; depois rode de novo"
        Complete-Atualizacao '' 1; return
    }
    Write-Output "quem atualiza é o update.ps1 do modelo ($modelo), porque o desta cópia é trocado no caminho"
    Write-Output ''
    $script:CodigoSaida = Invoke-AtualizacaoDoModelo $modelo $proj ([bool]$SoConferir) ([bool]$Sim)
}

function Select-ProjetoDaLista([bool]$Sim, $Nova) {
    # Na pasta do modelo, sem -Projeto: a lista e a escolha. As linhas saem pelo pipeline; a pasta escolhida
    # vai em $script:Escolhido ($null: a saída já foi dada).
    $script:Escolhido = $null
    $lista = @(Get-ProjetosRegistrados)
    if ($lista.Count -eq 0) {
        Add-RecusaDaAtualizacao 'nenhum projeto com auto-bridge registrado no Claude Desktop' 'diga qual é com -Projeto <pasta do projeto>'
        return
    }
    Write-Output 'Projetos com auto-bridge registrados no Claude Desktop:'
    for ($i = 0; $i -lt $lista.Count; $i++) {
        $x = $lista[$i]
        $situacao = if ((Compare-Versao $x.Versao $Nova.Versao) -ge 0) { 'já na mais nova' } else { "nova: $($Nova.Versao)" }
        Write-Output "  $($i + 1). $($x.Nome) · $($x.Pasta) · hoje: $($x.Versao) · $situacao"
    }
    Write-Output ''
    if ($Sim) {
        Add-RecusaDaAtualizacao '-Sim sem -Projeto: sem saber qual projeto, nada é atualizado sem perguntar' 'rode de novo com -Projeto <pasta do projeto> -Sim'
        return
    }
    if ($lista.Count -eq 1) { Write-Output "Só um projeto: $($lista[0].Nome)."; $script:Escolhido = $lista[0].Pasta; return }
    for ($k = 0; $k -lt $MaximoDeTentativas; $k++) {
        $r = Read-RespostaValida "Qual projeto? (o número, de 1 a $($lista.Count))"
        if ($null -eq $r) { $script:SemTerminal = $true; return }
        $n = 0
        if ([int]::TryParse($r, [ref]$n) -and $n -ge 1 -and $n -le $lista.Count) { $script:Escolhido = $lista[$n - 1].Pasta; return }
        Write-Output "  `"$r`" não é um número da lista."
    }
    $script:SemTerminal = $true
}

function Invoke-Atualizacao([string]$ProjetoBruto, [bool]$ComProjeto, [switch]$SoConferir, [switch]$Sim) {
    $script:Contagem = @{ $OK = 0; $AVISO = 0; $ERRO = 0 }
    $script:Erros = New-Object System.Collections.ArrayList
    $script:PassosDaAtualizacao = New-Object System.Collections.ArrayList
    $script:AvisosDaAtualizacao = New-Object System.Collections.ArrayList
    $script:Faltas = 0
    $script:CodigoSaida = 1
    $script:SoConferindo = [bool]$SoConferir
    $script:Info = $null
    $script:OutroRodando = $null
    $script:SemTerminal = $false

    # 0. Dentro de uma cópia: quem trabalha é o update.ps1 do modelo
    if ((Read-CampoYaml (Join-Path $Raiz 'bridge.yaml') 'projeto' 'pasta') -eq '..') {
        Invoke-AtualizacaoNaCopia $ProjetoBruto $ComProjeto -SoConferir:$SoConferir -Sim:$Sim
        return
    }
    $modo = if ($SoConferir) { ' · só conferir (-SoConferir): nada muda' } elseif ($Sim) { ' · -Sim: sem perguntar' } else { '' }
    Write-Output "update · auto-bridge em $Raiz$modo"
    Write-Output ''

    # 1. A versão nova (git fetch na pasta do modelo)
    $nova = Get-VersaoNova $Raiz
    if (-not $nova.Versao) {
        Add-RecusaDaAtualizacao "a pasta do modelo ($Raiz) não tem a linha versao_metodo no bridge.yaml" 'confira a pasta do modelo'
        Complete-Atualizacao '' 1; return
    }
    Write-Output "Versão nova: $($nova.Texto)"

    # 2. Qual projeto
    if (-not $ComProjeto -or -not "$ProjetoBruto".Trim()) {
        Select-ProjetoDaLista ([bool]$Sim) $nova
        $escolhido = $script:Escolhido
        if (-not $escolhido) {
            if ($script:SemTerminal) { Complete-Atualizacao 'NÃO ATUALIZEI: sem terminal para responder; diga qual projeto com -Projeto <pasta> e, com o sim dado, -Sim' 1 }
            else { Complete-Atualizacao '' 1 }
            return
        }
        $ProjetoBruto = $escolhido
    }
    $proj = Get-ProblemaDoCaminho $ProjetoBruto
    if ($proj.StartsWith('!')) { Add-RecusaDaAtualizacao $proj.Substring(1) 'confira o caminho e rode de novo'; Complete-Atualizacao '' 1; return }
    if ((Split-Path -Leaf $proj) -ieq 'auto-bridge' -and (Read-CampoYaml (Join-Path $proj 'bridge.yaml') 'projeto' 'pasta') -eq '..') { $proj = Split-Path -Parent $proj }
    $copia = Join-Path $proj 'auto-bridge'
    $m = $Raiz.TrimEnd('\')
    if ((Test-Dentro $proj $m) -or (Test-Dentro $copia $m) -or (Test-Dentro $m $proj)) {
        Add-RecusaDaAtualizacao "-Projeto aponta para o próprio modelo ($m)" 'o modelo não se atualiza por aqui (na pasta do modelo: git pull); escolha a pasta de um projeto'
        Complete-Atualizacao '' 1; return
    }
    $yaml = Join-Path $copia 'bridge.yaml'
    if (-not (Test-Path -LiteralPath $yaml -PathType Leaf)) {
        Add-RecusaDaAtualizacao "a pasta $proj não tem o auto-bridge instalado (falta auto-bridge\bridge.yaml)" 'confira o caminho; para instalar, use o prompt de instalação'
        Complete-Atualizacao '' 1; return
    }
    if ((Read-CampoYaml $yaml 'projeto' 'pasta') -ne '..') {
        Add-RecusaDaAtualizacao "$copia não é uma cópia instalada num projeto (projeto.pasta do bridge.yaml não é '..'): é um modelo ou a oficina" 'escolha a pasta de um projeto onde o auto-bridge foi instalado'
        Complete-Atualizacao '' 1; return
    }
    $info = [pscustomobject]@{
        Nome = "$(Read-CampoYaml $yaml 'projeto' 'nome')"; Projeto = $proj; Copia = $copia
        Servidor = Read-CampoYaml $yaml 'mcp' 'servidor'; Prefixo = Read-CampoYaml $yaml 'mcp' 'prefixo_tools'
        Porta = Read-CampoYaml $yaml 'execucao' 'porta_observa'
        VersaoAntes = Get-VersaoDoYaml $yaml; VersaoDepois = $nova.Versao
        BranchAntes = $null; BranchNovo = Get-NomeDoBranch $nova.Versao; Commit = $null
        CamposNovos = @(); InstrucoesMudaram = $false; Backup = $null
    }
    $script:Info = $info
    Add-PassoDaAtualizacao 'pasta' 'a pasta do projeto' 'conferida' "auto-bridge $($info.VersaoAntes) da ponte $($info.Servidor)"

    # 3. Nunca volta para uma versão mais antiga; sem a linha versao_metodo na cópia, recusa (junto com as outras, abaixo)
    if (-not $info.VersaoAntes) {
        Add-RecusaDaAtualizacao "o bridge.yaml da cópia ($yaml) não tem a linha versao_metodo, que a atualização troca" "acrescente no primeiro nível dele, logo antes da linha projeto:, a linha  versao_metodo: 0.0.0  (ou a versão de onde a cópia veio, se souber: a base é trocada inteira do mesmo jeito); depois rode de novo"
    } elseif ((Compare-Versao $info.VersaoAntes $nova.Versao) -ge 0) {
        $info.VersaoDepois = $info.VersaoAntes
        Add-PassoDaAtualizacao 'versao' 'a versão' 'já estava' "o projeto está na $($info.VersaoAntes), e a mais nova é a $($nova.Versao): já está na versão mais nova; nada foi mudado"
        Complete-Atualizacao 'NADA A ATUALIZAR' 0; return
    } else { Add-PassoDaAtualizacao 'versao' 'a versão' 'conferida' "$($info.VersaoAntes) hoje → $($nova.Versao)" }

    # 4. As recusas (todas de uma vez)
    $lote = Get-LoteRodando $copia
    if ($lote) { Add-RecusaDaAtualizacao "há uma Sprint rodando na ponte $($info.Servidor) (execução $lote)" 'espere a Sprint terminar (ou pare pelo observa) e rode de novo' }
    $noGit = [bool](Get-GitTopo $proj)
    if (-not $noGit) { Add-RecusaDaAtualizacao "a pasta $proj não está no git" 'a atualização vai num branch próprio, com um commit: guarde o projeto no git (git init, e um commit) e rode de novo' }
    else {
        $ramo = Get-PrimeiraLinha (& git -C $proj symbolic-ref --short -q HEAD 2>$null)
        if (-not $ramo) { Add-RecusaDaAtualizacao "o git está fora de um branch (HEAD solto no commit $(Get-PrimeiraLinha (& git -C $proj rev-parse --short HEAD 2>$null)))" 'volte a um branch (git switch <branch>) e rode de novo' }
        $info.BranchAntes = $ramo
        $op = Get-OperacaoPelaMetade $proj
        if ($op) { Add-RecusaDaAtualizacao "há um $($op.Nome) pela metade no git" "termine ou desfaça antes: $($op.Comando); depois rode de novo" }
        $fora = @(Get-PendentesDaCopia $proj)
        $instr = @(Get-StatusDoProjeto $proj | Where-Object { $_ -ieq 'auto-bridge/bridge-notes/soul.md' -or $_ -ieq 'auto-bridge/bridge-notes/CLAUDE.md' })
        $fora = @(@($fora) + @($instr) | Select-Object -Unique)
        if ($fora.Count -gt 0) { Add-RecusaDaAtualizacao "a auto-bridge tem mudanças por guardar que a atualização trocaria: $(Get-ListaCurta $fora)" 'guarde num commit seu (ou desfaça a mudança); depois rode de novo' $fora }
        if ($ramo) {
            $null = & git -C $proj rev-parse -q --verify "refs/heads/$($info.BranchNovo)" 2>$null
            if ($LASTEXITCODE -eq 0) { Add-RecusaDaAtualizacao "o branch $($info.BranchNovo) já existe" "se é de uma atualização anterior, junte-o ao $ramo (ou apague-o: git branch -D $($info.BranchNovo)) e rode de novo" }
        }
        $faltam = @(Get-GitIdentidade $proj)
        if ($faltam.Count -gt 0) { Add-RecusaDaAtualizacao "o git não tem $($faltam -join ' nem ') (quem assina o commit da atualização)" 'git config --global user.name "<seu nome>" ; git config --global user.email "<seu e-mail>" ; depois rode de novo' }
        $dono = @(Get-TrabalhoForaDaCopia $proj)
        if ($dono.Count -gt 0) { Add-AvisoDaAtualizacao "trabalho seu por guardar fora da auto-bridge ($($dono.Count)): $(Get-ListaCurta $dono); fica como está e fora do commit da atualização" 'nada a fazer agora' }
        $registros = @(Get-RegistrosPorGuardar $proj)
        if ($registros.Count -gt 0) { Write-Conferencia $OK "registros de bridge-notes\ por guardar ($($registros.Count)): ficam como estão e fora do commit da atualização" }
    }
    if (-not (Test-Path -LiteralPath (Join-Path $copia 'tools-bridge\.venv\Scripts\python.exe') -PathType Leaf)) {
        Add-RecusaDaAtualizacao 'falta o Python da cópia (tools-bridge\.venv), que gera de novo as instruções' "rode em ${copia}: uv sync --project tools-bridge --locked ; depois rode de novo"
    }
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { Add-RecusaDaAtualizacao 'falta o uv, que atualiza as ferramentas da cópia' 'rode o install.ps1 da pasta do modelo (sem -Projeto) e rode de novo' }
    foreach ($o in @(Get-OutrosProjetos $copia)) { if ($o.rodando) { $script:OutroRodando = "$($o.servidor), execução $($o.rodando)" } }
    if ($script:OutroRodando) { Add-AvisoDaAtualizacao "há uma Sprint rodando noutra ponte ($script:OutroRodando)" 'não reinicie o Claude Desktop até essa Sprint terminar' }
    if ($script:Faltas -gt 0) { Complete-Atualizacao '' 1; return }

    # 5. O que troca e o que não troca
    $mudancas = if ($nova.Pull) { $null } else { Get-MudancasDaBase $Raiz $copia }
    if (-not $nova.Pull) { $info.CamposNovos = @(Get-CamposNovos $Raiz $copia) }
    Write-OQueTroca $info $mudancas
    if ($SoConferir) {
        $pull = if ($nova.Pull) { "git pull --ff-only na pasta do modelo; " } else { '' }
        Add-PassoDaAtualizacao 'plano' 'o que faria' 'faria' "${pull}branch $($info.BranchNovo); cópia de segurança em $SubpastaDoBackup\; troca da base; iniciar.py --regerar; versao_metodo $($nova.Versao); uv sync; doctor; um commit, sem envio"
        Complete-Atualizacao 'SÓ CONFERI: nada foi mudado' 0; return
    }

    # 6. O sim
    if (-not $Sim) {
        $r = Read-RespostaValida 'Atualizar agora? (S/N)'
        if ($null -eq $r) { Complete-Atualizacao 'NÃO ATUALIZEI: sem terminal para responder; com o sim dado, rode de novo com -Sim' 1; return }
        if (-not (Test-RespostaSim $r)) { Complete-Atualizacao "NÃO ATUALIZEI: a resposta foi `"$r`" (só s ou sim atualiza); nada foi mudado" 1; return }
    }

    # 7. A pasta do modelo recebe a versão do GitHub (só agora, depois do sim)
    if ($nova.Pull) {
        $r = Invoke-AtualizacaoPull $Raiz
        $agora = Get-VersaoDoYaml (Join-Path $Raiz 'bridge.yaml')
        if ($r.Codigo -ne 0 -or (Compare-Versao $agora $nova.Versao) -ne 0) {
            Write-Linhas $r
            Add-PassoDaAtualizacao 'pull' 'a pasta do modelo (git pull --ff-only)' 'falta' "$(if ($r.Codigo -ne 0) { Get-LinhaDeErro $r } else { "a pasta ficou na $agora, não na $($nova.Versao)" })" "confira a pasta do modelo ($Raiz): git -C '$Raiz' status"
            Complete-Atualizacao "NÃO ATUALIZEI: o git pull da pasta do modelo falhou; o projeto não foi tocado" 1; return
        }
        Add-PassoDaAtualizacao 'pull' 'a pasta do modelo (git pull --ff-only)' 'feito' "agora na $agora"
        $mudancas = Get-MudancasDaBase $Raiz $copia
        $info.CamposNovos = @(Get-CamposNovos $Raiz $copia)
        Write-Output "   arquivos da base: $(@($mudancas.Mudam).Count) mudam, $(@($mudancas.Entram).Count) entram, $($mudancas.Iguais) ficam iguais"
    }

    # 8. Os passos; falhou um antes do commit: volta ao que era
    $estado = [pscustomobject]@{
        Projeto = $proj; Copia = $copia; BranchAntes = $info.BranchAntes; BranchNovo = $info.BranchNovo
        TrocouBranch = $false; Backup = $null; Entram = @($mudancas.Entram); Indexou = $false; Caminhos = @(); UvSincronizou = $false
    }
    $registros = @(Get-RegistrosPorGuardar $proj)
    # O que fica de fora do commit vai como :(exclude); o que o .gitignore já ignora não pode ir (o git add
    # recusa um caminho ignorado pedido pelo nome, mesmo para excluir).
    $fora = @(@($registros) + @($ArquivoDoResultado) | Where-Object { $null = & git -C $proj check-ignore -q -- $_ 2>$null; $LASTEXITCODE -ne 0 })
    $caminhos = @('auto-bridge') + @($fora | ForEach-Object { ":(exclude)$_" })
    $estado.Caminhos = $caminhos
    $falhou = $null
    try {
        Write-AndamentoDoPasso 'branch' 'rodando'
        $r = Invoke-AtualizacaoBranch $proj $info.BranchNovo
        if ($r.Codigo -ne 0) { $falhou = @('branch', 'o branch novo', (Get-LinhaDeErro $r)); throw 'passo' }
        $estado.TrocouBranch = $true
        Add-PassoDaAtualizacao 'branch' 'o branch novo' 'feito' "$($info.BranchNovo), a partir do $($info.BranchAntes)"

        Write-AndamentoDoPasso 'backup' 'rodando'
        try { $info.Backup = Invoke-AtualizacaoCopiaDeSeguranca $copia $mudancas.Mudam $mudancas.Entram; $estado.Backup = $info.Backup }
        catch { $falhou = @('backup', 'a cópia de segurança', $_.Exception.Message); throw 'passo' }
        Add-PassoDaAtualizacao 'backup' 'a cópia de segurança' 'feito' $info.Backup

        Write-AndamentoDoPasso 'troca' 'rodando'
        try { Invoke-AtualizacaoTroca $Raiz $copia (@($mudancas.Mudam) + @($mudancas.Entram)) }
        catch { $falhou = @('troca', 'a troca da base', $_.Exception.Message); throw 'passo' }
        Add-PassoDaAtualizacao 'troca' 'a troca da base' 'feito' "$(@($mudancas.Mudam).Count) mudaram, $(@($mudancas.Entram).Count) entraram, $($mudancas.Iguais) iguais"

        Write-AndamentoDoPasso 'regerar' 'rodando'
        $r = Invoke-AtualizacaoRegerar $copia
        Write-Linhas $r
        if ($r.Codigo -ne 0) { $falhou = @('regerar', 'as instruções (iniciar.py --regerar)', (Get-LinhaDeErro $r)); throw 'passo' }
        $info.InstrucoesMudaram = @($r.Linhas | Where-Object { "$_" -match '^OK\s+bridge-notes\\soul\.md: \d+ linha' }).Count -gt 0
        $txt = if ($info.InstrucoesMudaram) { 'a base do soul.md mudou: as Instruções do Project precisam ser coladas de novo' } else { 'as Instruções do Project não mudaram' }
        Add-PassoDaAtualizacao 'regerar' 'as instruções (iniciar.py --regerar)' 'feito' $txt

        Write-AndamentoDoPasso 'versao_metodo' 'rodando'
        try { Invoke-AtualizacaoVersao $copia $info.VersaoDepois }
        catch { $falhou = @('versao', 'a linha versao_metodo', $_.Exception.Message); throw 'passo' }
        Add-PassoDaAtualizacao 'versao_metodo' 'a linha versao_metodo' 'feito' "versao_metodo: $($info.VersaoDepois) (o resto do bridge.yaml igual)"

        # a volta só refaz o uv sync se a troca mudou as dependências (sem isso, ele não muda nada)
        $estado.UvSincronizou = @(@($mudancas.Mudam) + @($mudancas.Entram) | Where-Object { $_ -ieq 'tools-bridge\pyproject.toml' -or $_ -ieq 'tools-bridge\uv.lock' }).Count -gt 0
        Write-AndamentoDoPasso 'uv' 'rodando'
        $r = Invoke-AtualizacaoUvSync $copia
        if ($r.Codigo -ne 0) {
            Write-Linhas $r
            $linha = Get-LinhaDeErro $r
            $pontes = @(Get-PontesDaCopia $copia)
            if ($pontes.Count -gt 0 -and (($r.Linhas -join ' ') -match 'os error 32|used by another process|sendo usado por outro processo|Acesso negado|Access is denied')) {
                $linha = "o python.exe da cópia está preso pela ponte $($info.Servidor), aberta no Claude Desktop (pid $(($pontes | ForEach-Object { $_.ProcessId }) -join ', ')): falta reiniciar o Claude Desktop pela bandeja (Sair, e abra de novo) e rodar de novo ($linha)"
            }
            $falhou = @('uv', 'as ferramentas da cópia (uv sync)', $linha); throw 'passo'
        }
        Add-PassoDaAtualizacao 'uv' 'as ferramentas da cópia (uv sync)' 'feito'

        Write-AndamentoDoPasso 'doctor' 'rodando'
        $r = Invoke-AtualizacaoDoctor $copia
        Write-Linhas $r
        if ($r.Codigo -ne 0) {
            $erros = @($r.Linhas | Where-Object { "$_".StartsWith("$ERRO ") } | ForEach-Object { "$_".Substring($ERRO.Length).Trim() })
            $falhou = @('doctor', 'o doctor da cópia', $(if ($erros.Count -gt 0) { $erros -join '; ' } else { Get-LinhaDeErro $r })); throw 'passo'
        }
        Add-PassoDaAtualizacao 'doctor' 'o doctor da cópia' 'feito' 'nenhum ❌'

        Write-AndamentoDoPasso 'commit' 'rodando'
        $estado.Indexou = $true
        $msg = "auto-bridge: método atualizado da $($info.VersaoAntes) para a $($info.VersaoDepois)"
        $r = Invoke-AtualizacaoCommit $proj $caminhos $msg
        if ($r.Codigo -ne 0) { Write-Linhas $r; $falhou = @('commit', 'o commit da atualização', (Get-LinhaDeErro $r)); throw 'passo' }
        $info.Commit = Get-PrimeiraLinha (& git -C $proj rev-parse --short HEAD 2>$null)
        Add-PassoDaAtualizacao 'commit' 'o commit da atualização' 'feito' "$($info.Commit) `"$msg`" no branch $($info.BranchNovo), sem envio"
    } catch {
        if (-not $falhou) { $falhou = @('erro', 'a atualização', $_.Exception.Message) }
    }
    if ($falhou) {
        Add-PassoDaAtualizacao $falhou[0] $falhou[1] 'falta' $falhou[2] 'nada ficou mudado: o projeto voltou ao que era (veja a volta abaixo); resolva o que a linha diz e rode de novo'
        foreach ($l in (Invoke-AtualizacaoVolta $estado)) { Write-Output "   ↩ $l" }
        $info.VersaoDepois = $info.VersaoAntes
        Complete-Atualizacao "NÃO ATUALIZEI: o passo `"$($falhou[1])`" falhou ($($falhou[2])); o projeto voltou ao que era" 1; return
    }
    Write-OQueESeu $info
    Complete-Atualizacao 'ATUALIZAÇÃO PRONTA' 0
}

if (-not $UpdateCarregado) {
    $codificacaoAntes = [Console]::OutputEncoding
    try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }
    try { Invoke-Atualizacao $Projeto $ComProjeto -SoConferir:$SoConferir -Sim:$Sim }
    finally { try { [Console]::OutputEncoding = $codificacaoAntes } catch { } }
    exit $script:CodigoSaida
}
