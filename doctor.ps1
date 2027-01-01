# doctor.ps1 · diagnóstico do auto-bridge nesta máquina
#
# Só lê: não instala, não registra, não altera nenhum arquivo nem a configuração do Claude Desktop.
# Uma linha por conferência com ✅, ⚠️ ou ❌; em cada ⚠️ ou ❌, a linha seguinte ("   → …") traz o
# comando ou a ação que resolve. Código de saída 0 sem ❌; 1 com algum ❌.
#
# Roda no Windows PowerShell 5.1 (salvo em UTF-8 com BOM e CRLF; sem o BOM, o 5.1 estraga os acentos).
# Uso, na raiz do auto-bridge (no modelo ou na subpasta auto-bridge do projeto):
#     powershell -NoProfile -ExecutionPolicy Bypass -File .\doctor.ps1
#
# Conferências daqui (funcionam mesmo sem o .venv): Windows e PowerShell; git, user.name e
# user.email; .gitattributes com eol=crlf; uv; tools-bridge\.venv; claude (Claude Code); Node e
# backlog; o aplicativo Claude Desktop (pacote MSIX ou instalação antiga por usuário); ANTHROPIC_API_KEY
# ausente; portas porta_reservada e porta_observa do bridge.yaml (porta_observa com o observa deste projeto no
# ar, conferido pelo /api/saude e pela linha de comando do pid, é ✅). Claude Code e uv fora do PATH, mas em
# %USERPROFILE%\.local\bin (onde os instaladores oficiais os põem): ⚠️ com o comando que acrescenta a
# pasta ao PATH do usuário, em vez do ❌ "não encontrado".
# Com o .venv, chama tools-bridge\ponte\diagnostico.py (bridge.yaml, <sinais>, {{ }} nas
# instruções, projeto do cliente, registro e colisão no Claude Desktop, a ponte que responde (o servidor.py
# pelo stdio, as sete ferramentas com o prefixo e o andamento), porta_observa igual à de outro
# projeto registrado (⚠️), a última medida da velocidade da ponte (⚠️ com a razão de 1,5 ou mais, e o comando do
# desempenho.ps1 ajustar), CRLF) e a linha com o resumo das
# checagens (molde e cruzada do último par de bilhetes; atalhos): ✅ sem achado, ⚠️ com achado, nunca ❌.

$ErrorActionPreference = 'Continue'
$Raiz = $PSScriptRoot
$OK = [string][char]0x2705
$AVISO = [string][char]0x26A0 + [char]0xFE0F
$ERRO = [string][char]0x274C
$script:Contagem = @{ $OK = 0; $AVISO = 0; $ERRO = 0 }

function Write-Conferencia([string]$Nivel, [string]$Texto, [string]$Acao = '') {
    $script:Contagem[$Nivel] += 1
    Write-Output "$Nivel $Texto"
    if ($Acao -and $Nivel -ne $OK) { Write-Output "   → $Acao" }
}

function Get-PrimeiraLinha($Saida) {
    $linhas = @($Saida | ForEach-Object { "$_".Trim() } | Where-Object { $_ })
    if ($linhas.Count -gt 0) { return $linhas[0] } else { return '' }
}

function Invoke-Conferencia([string]$Nome, [scriptblock]$Bloco) {
    try { & $Bloco }
    catch { Write-Conferencia $ERRO "$Nome`: a conferência falhou ($($_.Exception.Message))" 'rode o doctor de novo; se repetir, leve esta linha ao bilhete' }
}

function Get-ExeForaDoPath([string]$Exe) {
    # <exe> em %USERPROFILE%\.local\bin, quando o comando não está no PATH; sem o arquivo → $null.
    if (-not $env:USERPROFILE) { return $null }
    $caminho = Join-Path $env:USERPROFILE ".local\bin\$Exe"
    if (Test-Path -LiteralPath $caminho -PathType Leaf) { return $caminho }
    return $null
}

function Get-AcaoForaDoPath([string]$Pasta) {
    $usuario = @("$([Environment]::GetEnvironmentVariable('Path', 'User'))" -split ';' | ForEach-Object { $_.TrimEnd('\') })
    if ($usuario -contains $Pasta.TrimEnd('\')) { return 'a pasta já está no PATH do usuário: abra um terminal novo' }
    return "para acrescentar a pasta ao PATH do usuário: [Environment]::SetEnvironmentVariable('Path', [Environment]::GetEnvironmentVariable('Path', 'User') + ';$Pasta', 'User') ; depois abra um terminal novo"
}

function Get-ObservaDestaPasta([int]$Porta) {
    # pid do observa deste projeto na porta (GET /api/saude com app "observa" e o observa.py desta pasta na
    # linha de comando do pid), ou $null. Só lê.
    $d = Get-SaudeDestaPasta $Porta
    if ($d) { return [int]$d.pid }
    return $null
}

function Get-SaudeDestaPasta([int]$Porta) {
    # a saúde (/api/saude: pid, rede) do observa deste projeto na porta, ou $null. Só lê.
    try {
        $req = [Net.HttpWebRequest]::Create("http://127.0.0.1:$Porta/api/saude")
        $req.Proxy = $null; $req.Timeout = 2000; $req.ReadWriteTimeout = 2000
        $resp = $req.GetResponse()
        try { $d = (New-Object IO.StreamReader($resp.GetResponseStream(), [Text.Encoding]::UTF8)).ReadToEnd() | ConvertFrom-Json }
        finally { $resp.Close() }
        if (-not $d -or $d.app -ne 'observa' -or -not $d.pid) { return $null }
        $cmd = "$((Get-CimInstance Win32_Process -Filter "ProcessId=$([int]$d.pid)" -ErrorAction Stop).CommandLine)"
        if ($cmd.ToLower().Contains((Join-Path $Raiz 'tools-bridge\observa\observa.py').ToLower())) { return $d }
    } catch { }
    return $null
}

function Write-RedeDoObserva([string]$Rede, [string]$Porta, $Saude) {
    # A linha da rede (execucao.rede_observa): acessível pelos outros aparelhos? Só lê: o firewall.ps1 ler (o mesmo
    # caminho do start.ps1 e do observa), só com o observa deste projeto no ar com a rede ($Saude de
    # Get-SaudeDestaPasta). Nunca pede a janela de administrador; para liberar, o botão da aba Configurações.
    if ($Rede -ne 'true') { Write-Conferencia $OK 'rede_observa desligada: o observa abre só neste computador'; return }
    if ($Porta -notmatch '^\d+$') { Write-Conferencia $AVISO 'rede_observa ligada, mas sem porta_observa: o observa não sobe' 'escreva execucao.porta_observa no bridge.yaml'; return }
    if (-not $Saude) { Write-Conferencia $OK "rede_observa ligada; o observa não está no ar (vale ao subir: .\start.ps1 start)"; return }
    if (-not $Saude.rede) { Write-Conferencia $AVISO "rede_observa ligada, mas o observa está no ar sem ela (pid $($Saude.pid)): falta reiniciar" '.\start.ps1 restart'; return }
    $firewall = Join-Path $Raiz 'tools-bridge\observa\firewall.ps1'
    $pastaLocal = if ($env:AUTO_BRIDGE_FIREWALL_PASTA) { $env:AUTO_BRIDGE_FIREWALL_PASTA } else { Join-Path $env:LOCALAPPDATA 'auto-bridge' }
    $f = $null
    if (Test-Path -LiteralPath $firewall) {
        try {
            $saida = @(& powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $firewall ler -Porta $Porta -Processo "$($Saude.pid)" -Pasta $pastaLocal 2>$null)
            $f = @($saida | Where-Object { "$_".Trim() })[-1] | ConvertFrom-Json
        } catch { $f = $null }
    }
    $botao = 'o botão "Liberar" no bloco Acesso pela rede, na aba Configurações do observa'
    if (-not $f -or $f.situacao -eq 'nao_li') {
        Write-Conferencia $AVISO "rede_observa ligada; acessível pela rede: não sei (não consegui ler o firewall do Windows$(if ($f -and $f.motivo) { ": $($f.motivo)" }))" 'rode o doctor de novo; se repetir, leve esta linha ao bilhete'
        return
    }
    if ($f.situacao -eq 'liberado') { Write-Conferencia $OK "rede_observa ligada e acessível pela rede (porta $Porta liberada no firewall do Windows)"; return }
    $porque = switch ($f.situacao) {
        'rede_publica' { "o Windows marca esta rede$(if ($f.nome_da_rede) { " ($($f.nome_da_rede))" }) como pública" }
        'rede_dominio' { "o Windows marca esta rede$(if ($f.nome_da_rede) { " ($($f.nome_da_rede))" }) como de empresa (domínio)" }
        'python_bloqueado' { 'uma regra do firewall do Windows bloqueia o Python que roda o observa' }
        default { "o firewall do Windows fecha a porta $Porta" }
    }
    if ($f.situacao -eq 'rede_publica') { $botao = 'o botão "Liberar e marcar esta rede como privada", na aba Configurações do observa' }
    if ($f.situacao -eq 'rede_dominio') { $botao = "a liberação do auto-bridge vale só na rede privada; nesta, quem libera a porta $Porta é quem cuida da rede" }
    Write-Conferencia $AVISO "rede_observa ligada, mas ainda não acessível pela rede: $porque" $botao
}

function Read-CampoDoBridgeYaml([string]$Campo) {
    # Leitura simples (sem módulo de YAML): "  campo: valor  # comentário"
    $arq = Join-Path $Raiz 'bridge.yaml'
    if (-not (Test-Path -LiteralPath $arq)) { return $null }
    foreach ($linha in [IO.File]::ReadAllLines($arq, [Text.Encoding]::UTF8)) {
        if ($linha -match "^\s*$([regex]::Escape($Campo))\s*:\s*([^#]*)") { return $Matches[1].Trim().Trim('"').Trim("'") }
    }
    return $null
}

$codificacaoAntes = [Console]::OutputEncoding
try {
    [Console]::OutputEncoding = [Text.Encoding]::UTF8
} catch { }

try {
    Write-Output "doctor · auto-bridge em $Raiz"
    Write-Output ''

    # ── Windows e PowerShell ─────────────────────────────────────────────────
    Invoke-Conferencia 'Windows' {
        $so = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
        $build = [int]$so.BuildNumber
        if ($build -ge 17763) { Write-Conferencia $OK "$($so.Caption) (versão $($so.Version))" }
        else { Write-Conferencia $AVISO "$($so.Caption) (versão $($so.Version)): antigo para o Claude Code" 'atualize para o Windows 10 1809 ou mais novo (de preferência o Windows 11)' }
    }
    Invoke-Conferencia 'PowerShell' {
        $v = $PSVersionTable.PSVersion
        $pwsh = if (Get-Command pwsh -ErrorAction SilentlyContinue) { 'pwsh 7 também instalado' } else { 'pwsh 7 não instalado; não é preciso' }
        if ($v.Major -gt 5 -or ($v.Major -eq 5 -and $v.Minor -ge 1)) { Write-Conferencia $OK "PowerShell $v ($pwsh)" }
        else { Write-Conferencia $ERRO "PowerShell $($v): o método precisa do 5.1 ou mais novo" 'instale o Windows Management Framework 5.1' }
    }

    # ── git ──────────────────────────────────────────────────────────────────
    $git = Get-Command git -ErrorAction SilentlyContinue
    Invoke-Conferencia 'git' {
        if ($git) { Write-Conferencia $OK "$(Get-PrimeiraLinha (& git --version)) ($($git.Source))" }
        else { Write-Conferencia $ERRO 'git não encontrado no PATH' 'instale o Git for Windows (winget install --id Git.Git -e) e abra um terminal novo' }
    }
    foreach ($chave in 'user.name', 'user.email') {
        Invoke-Conferencia "git $chave" {
            if (-not $git) { Write-Conferencia $ERRO "git $chave`: sem git, não dá para conferir" 'instale o git primeiro'; return }
            $valor = Get-PrimeiraLinha (& git -C $Raiz config $chave 2>$null)
            if ($valor) { Write-Conferencia $OK "git $chave configurado" }  # o valor não aparece: a saída vai para bilhetes
            else { Write-Conferencia $ERRO "git $chave não configurado" "git config --global $chave `"<seu $(if ($chave -eq 'user.name') { 'nome' } else { 'e-mail' })>`"" }
        }
    }
    Invoke-Conferencia '.gitattributes' {
        $arq = Join-Path $Raiz '.gitattributes'
        $tem = (Test-Path -LiteralPath $arq) -and (@([IO.File]::ReadAllLines($arq) | Where-Object { $_ -match '^\s*\*\s.*\beol=crlf\b' }).Count -gt 0)
        if ($tem) { Write-Conferencia $OK '.gitattributes com eol=crlf' }
        else { Write-Conferencia $ERRO '.gitattributes sem a linha "* text=auto eol=crlf"' "acrescente a linha * text=auto eol=crlf em $arq" }
    }

    # ── uv e .venv ───────────────────────────────────────────────────────────
    Invoke-Conferencia 'uv' {
        $uv = Get-Command uv -ErrorAction SilentlyContinue
        $instalador = 'instalador oficial: powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"'
        $fora = if (-not $uv) { Get-ExeForaDoPath 'uv.exe' } else { $null }
        if ($fora) { Write-Conferencia $AVISO "uv instalado em $fora, fora do PATH" (Get-AcaoForaDoPath (Split-Path -Parent $fora)) }
        elseif (-not $uv) { Write-Conferencia $ERRO 'uv não encontrado no PATH' "$instalador e abra um terminal novo" }
        elseif ($uv.Source -match '\\Python\\Python\d+\\Scripts\\|\\site-packages\\') {
            Write-Conferencia $AVISO "$(Get-PrimeiraLinha (& uv --version)) instalado pelo pip do usuário ($($uv.Source))" "funciona; em máquina nova, o install.ps1 usa o $instalador"
        }
        else { Write-Conferencia $OK "$(Get-PrimeiraLinha (& uv --version)) ($($uv.Source))" }
    }
    $python = Join-Path $Raiz 'tools-bridge\.venv\Scripts\python.exe'
    Invoke-Conferencia '.venv' {
        if (Test-Path -LiteralPath $python) { Write-Conferencia $OK "tools-bridge\.venv com $(Get-PrimeiraLinha (& $python --version 2>&1))" }
        else { Write-Conferencia $ERRO 'tools-bridge\.venv sem o Python' "na raiz do auto-bridge ($Raiz): uv sync --project tools-bridge" }
    }

    # ── Claude Code, Node e Backlog.md ───────────────────────────────────────
    Invoke-Conferencia 'claude' {
        $claude = Get-Command claude -ErrorAction SilentlyContinue
        $fora = if (-not $claude) { Get-ExeForaDoPath 'claude.exe' } else { $null }
        if ($claude) { Write-Conferencia $OK "Claude Code $(Get-PrimeiraLinha (& claude --version 2>$null)) ($($claude.Source))" }
        elseif ($fora) { Write-Conferencia $AVISO "Claude Code instalado em $fora, fora do PATH" (Get-AcaoForaDoPath (Split-Path -Parent $fora)) }
        else { Write-Conferencia $ERRO 'claude (Claude Code) não encontrado no PATH' 'instale o Claude Code (instalador oficial: irm https://claude.ai/install.ps1 | iex) e abra um terminal novo' }
    }
    Invoke-Conferencia 'node' {
        $node = Get-Command node -ErrorAction SilentlyContinue
        if ($node) { Write-Conferencia $OK "Node $(Get-PrimeiraLinha (& node --version)) ($($node.Source))" }
        else { Write-Conferencia $AVISO 'Node não encontrado (o Backlog.md precisa dele)' 'instale o Node.js LTS (winget install --id OpenJS.NodeJS.LTS -e)' }
    }
    Invoke-Conferencia 'backlog' {
        $backlog = Get-Command backlog -ErrorAction SilentlyContinue
        if ($backlog) { Write-Conferencia $OK "Backlog.md ($($backlog.Source))" }
        else { Write-Conferencia $AVISO 'comando backlog (Backlog.md) não encontrado: sem o quadro do projeto' 'npm i -g backlog.md' }
    }

    Invoke-Conferencia 'Claude Desktop' {
        # Pacote MSIX (Get-AppxPackage -Name Claude); sem ele, a instalação antiga por usuário.
        $pacote = @(Get-AppxPackage -Name Claude -ErrorAction SilentlyContinue)
        $antigo = Join-Path $env:LOCALAPPDATA 'AnthropicClaude\claude.exe'
        if ($pacote.Count -gt 0) { Write-Conferencia $OK "Claude Desktop $($pacote[0].Version) (pacote MSIX $($pacote[0].PackageFamilyName))" }
        elseif (Test-Path -LiteralPath $antigo) { Write-Conferencia $OK "Claude Desktop $((Get-Item -LiteralPath $antigo).VersionInfo.ProductVersion) (instalação por usuário, $antigo)" }
        else { Write-Conferencia $AVISO 'aplicativo Claude Desktop não encontrado' 'baixe e instale por https://claude.com/download ; abra uma vez e faça login' }
    }

    # ── ANTHROPIC_API_KEY ────────────────────────────────────────────────────
    Invoke-Conferencia 'ANTHROPIC_API_KEY' {
        $onde = @()
        if ($env:ANTHROPIC_API_KEY) { $onde += 'neste terminal' }
        if ([Environment]::GetEnvironmentVariable('ANTHROPIC_API_KEY', 'User')) { $onde += 'do usuário' }
        if ([Environment]::GetEnvironmentVariable('ANTHROPIC_API_KEY', 'Machine')) { $onde += 'da máquina' }
        if ($onde.Count -eq 0) { Write-Conferencia $OK 'ANTHROPIC_API_KEY ausente (o Claude Code usa a assinatura)' }
        else {
            Write-Conferencia $ERRO "ANTHROPIC_API_KEY definida ($($onde -join ', ')): cobraria pela API em vez da assinatura" "Remove-Item Env:ANTHROPIC_API_KEY ; [Environment]::SetEnvironmentVariable('ANTHROPIC_API_KEY', `$null, 'User') (a da máquina, num PowerShell de administrador, com 'Machine')"
        }
    }

    # ── Portas do bridge.yaml ────────────────────────────────────────────────
    foreach ($campo in 'porta_reservada', 'porta_observa') {
        Invoke-Conferencia $campo {
            $valor = Read-CampoDoBridgeYaml $campo
            if ($null -eq $valor) { Write-Conferencia $AVISO "$campo não encontrado no bridge.yaml" "acrescente execucao.$campo no bridge.yaml (null se não se aplica)"; return }
            if ($valor -in @('', 'null', '~', 'Null', 'NULL')) { Write-Conferencia $OK "$campo`: não se aplica (null)"; return }
            if ($valor -notmatch '^\d+$') { Write-Conferencia $AVISO "$campo com valor $valor (esperado um número ou null)" "troque execucao.$campo no bridge.yaml"; return }
            $porta = [int]$valor
            $ocupada = @(Get-NetTCPConnection -State Listen -LocalPort $porta -ErrorAction SilentlyContinue)
            if ($ocupada.Count -eq 0) { Write-Conferencia $OK "$campo $porta livre" }
            elseif ($campo -eq 'porta_observa' -and ($meu = Get-ObservaDestaPasta $porta)) {
                Write-Conferencia $OK "$campo $porta com o observa deste projeto no ar (pid $meu; .\start.ps1 status)"
            }
            else {
                $dono = Get-Process -Id $ocupada[0].OwningProcess -ErrorAction SilentlyContinue
                $quem = if ($dono) { "$($dono.ProcessName) (pid $($dono.Id))" } else { "pid $($ocupada[0].OwningProcess)" }
                Write-Conferencia $AVISO "$campo $porta ocupada por $quem" "se não for o app ou o observa deste projeto, encerre o processo ou troque execucao.$campo no bridge.yaml"
            }
        }
    }

    # ── A rede do observa (execucao.rede_observa): acessível pelos outros aparelhos? ──
    Invoke-Conferencia 'rede_observa' {
        $porta = "$(Read-CampoDoBridgeYaml 'porta_observa')"
        $saude = if ($porta -match '^\d+$') { Get-SaudeDestaPasta ([int]$porta) } else { $null }
        Write-RedeDoObserva "$(Read-CampoDoBridgeYaml 'rede_observa')" $porta $saude
    }

    # ── Conferências em Python (diagnostico.py) ──────────────────────────────
    $diagnostico = Join-Path $Raiz 'tools-bridge\ponte\diagnostico.py'
    if ((Test-Path -LiteralPath $python) -and (Test-Path -LiteralPath $diagnostico)) {
        $utf8Antes = $env:PYTHONUTF8
        $env:PYTHONUTF8 = '1'
        try {
            $saida = @(& $python $diagnostico --raiz $Raiz 2>&1 | ForEach-Object { "$_" })
            $codigo = $LASTEXITCODE
        } finally {
            $env:PYTHONUTF8 = $utf8Antes
        }
        foreach ($linha in $saida) {
            Write-Output $linha
            foreach ($nivel in $OK, $AVISO, $ERRO) {
                if ($linha.StartsWith("$nivel ")) { $script:Contagem[$nivel] += 1 }
            }
        }
        if ($codigo -ne 0 -and $codigo -ne 1) {
            Write-Conferencia $ERRO "diagnostico.py terminou com código $codigo" "rode à mão para ver o erro: $python $diagnostico"
        }
    } else {
        Write-Conferencia $AVISO 'conferências em Python puladas (sem tools-bridge\.venv)' "na raiz do auto-bridge: uv sync --project tools-bridge ; depois rode o doctor de novo"
    }

    Write-Output ''
    Write-Output "Resumo: $($script:Contagem[$OK]) $OK · $($script:Contagem[$AVISO]) $AVISO · $($script:Contagem[$ERRO]) $ERRO"
} finally {
    try { [Console]::OutputEncoding = $codificacaoAntes } catch { }
}

if ($script:Contagem[$ERRO] -gt 0) { exit 1 } else { exit 0 }
