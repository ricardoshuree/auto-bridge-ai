# install.ps1 · prepara esta máquina Windows para o auto-bridge
#
# Idempotente. Para cada peça, nesta ordem: existe → mostra a versão e segue; falta → instala,
# confere de novo e mostra o resultado. Nunca reinstala, atualiza nem reinicia nada.
#   a. Windows 10 1809+ e PowerShell 5.1+: só confere; abaixo do mínimo, ❌ e para antes de instalar.
#   b. Git            winget install --id Git.Git -e
#   c. Node           winget install --id OpenJS.NodeJS.LTS -e
#   d. Backlog.md     npm i -g backlog.md (depois do Node)
#   e. uv             instalador oficial (irm https://astral.sh/uv/install.ps1 | iex); o uv do pip conta
#   f. Python 3.11+   procurado pelo uv (uv python find ">=3.11"); sem nenhum, uv python install 3.11
#   g. tools-bridge\.venv   só se faltar o python.exe dele: uv sync --project tools-bridge --locked
#   h. Claude Code    instalador oficial (irm https://claude.ai/install.ps1 | iex)
#   i. Claude Desktop só confere; se faltar, ⚠️ com o link (a instalação pede administrador e login)
#
# Claude Code e uv, pelo instalador oficial, ficam em %USERPROFILE%\.local\bin. Sem o comando no
# PATH, o script procura claude.exe e uv.exe nessa pasta: achou → ⚠️ "instalado em <caminho>, fora do
# PATH", com o comando que acrescenta a pasta ao PATH do usuário (o script não muda esse PATH); não
# instala de novo e acrescenta a pasta só a esta sessão, para as peças seguintes e o doctor.
#
# Depois de cada instalação, relê o PATH da máquina e do usuário e acrescenta à sessão o que faltar
# (nunca substitui: entradas só da sessão ficam). Sem winget, Git ou Node que faltar viram ❌ com o
# link oficial. Falha de uma peça: ❌ com o erro; pula só o que depende dela e segue. No fim, chama o
# doctor.ps1 e mostra o comando do desempenho.ps1, para quando a ponte ficar lenta neste computador. Saída 0 sem ❌;
# 1 com algum ❌ (do install.ps1 ou do doctor). Na instalação num projeto, com o ajuste do desempenho.ps1 já feito
# neste computador, lembra de rodá-lo de novo para o ambiente Python da cópia nova.
#
# -SoConferir: as mesmas conferências, com "instalaria: <comando>" no que falta; não instala nem
# chama o doctor.
#
# O winget pode pedir aceite de termos ou elevação: o pedido aparece para o dono, que decide (nada é
# aceito por ele). Os instaladores "irm ... | iex" rodam em processo filho: um exit deles não encerra
# este script; o código de saída e a peça são conferidos depois.
#
# Roda no Windows PowerShell 5.1 (salvo em UTF-8 com BOM e CRLF). Uso, na raiz do auto-bridge:
#     powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -SoConferir
#     powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
#
# Carregado com ". .\install.ps1" (os testes), só define as funções: não confere nem instala nada.
# As que conferem (Get-*, Test-Winget) e as que instalam (Install-*) ficam separadas.
#
# -Projeto: instala o auto-bridge numa pasta de projeto, com um
# comando só. Opções: -Projeto <pasta> -Nome <nome> -Servidor <ponte-x> -Prefixo <ponte_x_>
# -Regra '<regra 1>|<regra 2>' [-ComCodigo] [-Testes '<comando de testes>'] [-Autonomia ligada|desligada]
# [-Tester ligado|desligado] [-Revisor ligado|desligado] [-Fila ligada|desligada].
# -Autonomia vai para o campo autonomia do bridge.yaml da cópia (sem ela, ligada: true; desligada: false);
# -Tester, para o campo tester (sem ela, ligado: true, um programa roda os testes numa cópia a cada commit;
# desligado: false, o desenvolvedor roda os testes); -Revisor, para o campo revisor (sem ela, ligado: true, outro
# Claude só de leitura revisa a entrega no fim do lote e grava um parecer; desligado: false, sem revisor); -Fila,
# para o campo fila (sem ela, ligada: true, até 3 lotes aprovados rodam um depois do outro e param ao primeiro sinal
# ruim; desligada: false, cada lote espera o chat entregar); outro valor, nas quatro, recusa antes de gravar. Numa cópia
# que já existe, o valor escrito no bridge.yaml fica. Sem
# -Projeto, faz o que está acima. Ordem: confere os valores; confere a pasta (com código e sem -ComCodigo: recusa antes de
# gravar, com os arquivos que provam; a varredura que chega a 20.000 itens sem achar código também
# recusa, salvo com -ComCodigo); com -ComCodigo, o git do projeto: instala no branch em
# que a pasta está, sem trocar de branch; trabalho por guardar vira aviso; para antes de gravar se o
# CLAUDE.md ou o .gitignore da raiz têm mudanças por guardar (as linhas que a própria instalação
# acrescentou numa rodada interrompida não contam) ou com merge, rebase ou cherry-pick pela metade;
# sem -ComCodigo, numa pasta que já tem git, o CLAUDE.md e o .gitignore por guardar também param;
# pasta sem git ganha git init e o commit só da instalação, com aviso; as peças da máquina, como acima;
# git init, se faltar; iniciar.py (com a primeira porta livre do observa a partir da 8702); a porta
# livre; uv sync da cópia; registrar.py (a configuração do Claude Desktop, com backup); o doctor da
# cópia; o commit só do que a instalação gravou (auto-bridge, CLAUDE.md e .gitignore). Rodar de novo
# não refaz o que está pronto; com a auto-bridge já completa, só confere; pela metade, ela vai para
# z_quarentena\ do projeto e a cópia recomeça. Sem user.name ou user.email no git, o commit fica em
# "falta", com a ação. Grava <projeto>\auto-bridge\bridge-notes\instalacao.json (fora do git) com
# hora, projeto, pasta, ponte, prefixo, porta, os passos (feito, já estava ou falta, com a ação de
# cada falta) e pronto (sim ou não). Última linha: "INSTALAÇÃO PRONTA" ou "FALTA RESOLVER: N".
# Nunca reinicia nem fecha o Claude Desktop; avisa se há lote rodando noutra ponte que a configuração
# dele conhece. Uso (o bloco da etapa 5 do docs\instalacao\prompt-de-instalacao.md):
#     powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Projeto 'C:\projetos\x' -Nome 'X'
#         -Servidor 'ponte-x' -Prefixo 'ponte_x_' -Regra 'regra 1|regra 2'

param([switch]$SoConferir, [string]$Projeto, [string]$Nome, [string]$Servidor, [string]$Prefixo, [string]$Regra,
      [string]$Testes, [switch]$ComCodigo, [string]$Autonomia, [string]$Tester, [string]$Revisor,
      [string]$Fila)

$Raiz = $PSScriptRoot
$OK = [string][char]0x2705
$AVISO = [string][char]0x26A0 + [char]0xFE0F
$ERRO = [string][char]0x274C

$LinkDesktop = 'https://claude.com/download'

# Peças b a h, na ordem. Depende: peças que precisam estar prontas antes (falhou → esta é pulada).
$Pecas = @(
    @{ Chave = 'git'; Nome = 'Git'; Conferir = 'Get-VersaoGit'; Instalar = 'Install-Git'; Depende = @()
       Comando = 'winget install --id Git.Git -e'; Winget = $true; Link = 'https://git-scm.com/download/win' }
    @{ Chave = 'node'; Nome = 'Node'; Conferir = 'Get-VersaoNode'; Instalar = 'Install-Node'; Depende = @()
       Comando = 'winget install --id OpenJS.NodeJS.LTS -e'; Winget = $true; Link = 'https://nodejs.org/' }
    @{ Chave = 'backlog'; Nome = 'Backlog.md'; Conferir = 'Get-VersaoBacklog'; Instalar = 'Install-Backlog'; Depende = @('node')
       Comando = 'npm i -g backlog.md'; Winget = $false; Link = '' }
    @{ Chave = 'uv'; Nome = 'uv'; Conferir = 'Get-VersaoUv'; Instalar = 'Install-Uv'; Depende = @()
       Comando = 'powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"'; Winget = $false; Link = ''
       Exe = 'uv.exe' }
    @{ Chave = 'python'; Nome = 'Python 3.11 ou mais novo'; Conferir = 'Get-PythonDoUv'; Instalar = 'Install-Python'; Depende = @('uv')
       Comando = 'uv python install 3.11'; Winget = $false; Link = '' }
    @{ Chave = 'venv'; Nome = 'tools-bridge\.venv'; Conferir = 'Get-PythonDoVenv'; Instalar = 'Install-Venv'; Depende = @('uv', 'python')
       Comando = 'uv sync --project tools-bridge --locked'; Winget = $false; Link = '' }
    @{ Chave = 'claude'; Nome = 'Claude Code'; Conferir = 'Get-VersaoClaude'; Instalar = 'Install-ClaudeCode'; Depende = @()
       Comando = 'powershell -ExecutionPolicy ByPass -c "irm https://claude.ai/install.ps1 | iex"'; Winget = $false; Link = ''
       Exe = 'claude.exe' }
)

# ── Saída (mesmo formato do doctor.ps1) ──────────────────────────────────────

function Write-Conferencia([string]$Nivel, [string]$Texto, [string]$Acao = '') {
    $script:Contagem[$Nivel] += 1
    if ($Nivel -eq $ERRO -and $null -ne $script:Erros) { [void]$script:Erros.Add([pscustomobject]@{ Texto = $Texto; Acao = $Acao }) }
    Write-Output "$Nivel $Texto"
    if ($Acao -and $Nivel -ne $OK) { Write-Output "   → $Acao" }
}

function Get-PrimeiraLinha($Saida) {
    $linhas = @($Saida | ForEach-Object { "$_".Trim() } | Where-Object { $_ })
    if ($linhas.Count -gt 0) { return $linhas[0] } else { return '' }
}

# ── Conferências (só leem) ───────────────────────────────────────────────────

function Get-InfoWindows {
    $so = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
    [pscustomobject]@{ Build = [int]$so.BuildNumber; Texto = "$($so.Caption) (versão $($so.Version))" }
}

function Get-VersaoPowerShell { $PSVersionTable.PSVersion }

function Test-Winget { [bool](Get-Command winget -ErrorAction SilentlyContinue) }

function Get-VersaoDoComando([string]$Nome) {
    # "<versão> (<caminho>)" do comando no PATH; ausente → $null.
    $cmd = Get-Command $Nome -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $cmd) { return $null }
    $versao = Get-PrimeiraLinha (& $cmd --version 2>$null)
    if (-not $versao) { $versao = 'versão não lida' }
    return "$versao ($($cmd.Source))"
}

function Get-VersaoGit { Get-VersaoDoComando 'git' }
function Get-VersaoNode { Get-VersaoDoComando 'node' }
function Get-VersaoBacklog { Get-VersaoDoComando 'backlog' }
function Get-VersaoUv { Get-VersaoDoComando 'uv' }  # o uv do pip do usuário também conta
function Get-VersaoClaude { Get-VersaoDoComando 'claude' }

function Get-PythonDoUv {
    # O Python 3.11 ou mais novo que o uv acha (instalado pelo uv ou não). Sem uv ou sem Python → $null.
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { return $null }
    $caminho = Get-PrimeiraLinha (& uv python find '>=3.11' 2>$null)
    if ($LASTEXITCODE -ne 0 -or -not $caminho) { return $null }
    return "$(Get-PrimeiraLinha (& $caminho --version 2>$null)) ($caminho)"
}

function Get-PythonDoVenv {
    $py = Join-Path $Raiz 'tools-bridge\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $py)) { return $null }
    return "$(Get-PrimeiraLinha (& $py --version 2>$null)) ($py)"
}

function Get-PastaLocalBin { Join-Path $env:USERPROFILE '.local\bin' }

function Get-PathDoUsuario { [Environment]::GetEnvironmentVariable('Path', 'User') }

function Get-ExeForaDoPath([string]$Exe) {
    # Caminho de <exe> em %USERPROFILE%\.local\bin (onde os instaladores oficiais do Claude Code e do
    # uv o põem); sem o arquivo → $null. Só é chamada quando o comando não está no PATH.
    if (-not $Exe -or -not $env:USERPROFILE) { return $null }
    $caminho = Join-Path (Get-PastaLocalBin) $Exe
    if (Test-Path -LiteralPath $caminho -PathType Leaf) { return $caminho }
    return $null
}

function Get-AcaoForaDoPath([string]$Pasta) {
    # O comando que o dono roda (o script não muda o PATH do usuário); se a pasta já está nele, só
    # falta abrir um terminal novo.
    $usuario = @("$(Get-PathDoUsuario)" -split ';' | ForEach-Object { $_.TrimEnd('\') })
    if ($usuario -contains $Pasta.TrimEnd('\')) { return "a pasta já está no PATH do usuário: abra um terminal novo" }
    return "para acrescentar a pasta ao PATH do usuário: [Environment]::SetEnvironmentVariable('Path', [Environment]::GetEnvironmentVariable('Path', 'User') + ';$Pasta', 'User') ; depois abra um terminal novo"
}

function Add-PastaNaSessao([string]$Pasta) {
    # Só esta sessão (e os processos filhos, como o doctor); nunca o PATH do usuário nem o da máquina.
    $atuais = @($env:Path -split ';' | Where-Object { $_ } | ForEach-Object { $_.TrimEnd('\') })
    if ($atuais -notcontains $Pasta.TrimEnd('\')) { $env:Path = "$env:Path;$Pasta" }
}

function Get-ClaudeDesktop {
    # Pacote MSIX (Get-AppxPackage -Name Claude); sem ele, a instalação antiga por usuário.
    $pacote = @(Get-AppxPackage -Name Claude -ErrorAction SilentlyContinue)
    if ($pacote.Count -gt 0) { return "Claude Desktop $($pacote[0].Version) (pacote MSIX $($pacote[0].PackageFamilyName))" }
    $exe = Join-Path $env:LOCALAPPDATA 'AnthropicClaude\claude.exe'
    if (Test-Path -LiteralPath $exe) {
        return "Claude Desktop $((Get-Item -LiteralPath $exe).VersionInfo.ProductVersion) (instalação por usuário, $exe)"
    }
    return $null
}

# ── Instalações (só estas funções instalam; os testes trocam todas por falsas) ─

function Invoke-Processo([string]$Arquivo, [string]$Argumentos) {
    # Processo filho na mesma janela (pedidos de aceite ou de elevação aparecem para o dono); devolve
    # o código de saída.
    $exe = Get-Command $Arquivo -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $exe) { throw "$Arquivo não encontrado no PATH" }
    $p = Start-Process -FilePath $exe.Source -ArgumentList $Argumentos -NoNewWindow -PassThru
    $null = $p.Handle  # sem isto, o ExitCode pode vir vazio no Windows PowerShell 5.1
    $p.WaitForExit()
    return $p.ExitCode
}

function Invoke-InstaladorOficial([string]$Url) {
    Invoke-Processo 'powershell.exe' "-NoProfile -ExecutionPolicy Bypass -Command `"irm $Url | iex`""
}

function Install-Git { Invoke-Processo 'winget' 'install --id Git.Git -e' }
function Install-Node { Invoke-Processo 'winget' 'install --id OpenJS.NodeJS.LTS -e' }
function Install-Backlog { Invoke-Processo 'cmd.exe' '/d /c npm i -g backlog.md' }
function Install-Uv { Invoke-InstaladorOficial 'https://astral.sh/uv/install.ps1' }
function Install-Python { Invoke-Processo 'uv' 'python install 3.11' }
function Install-Venv { Invoke-Processo 'uv' "sync --project `"$(Join-Path $Raiz 'tools-bridge')`" --locked" }
function Install-ClaudeCode { Invoke-InstaladorOficial 'https://claude.ai/install.ps1' }

function Update-PathDaSessao {
    # Acrescenta à sessão as entradas do PATH da máquina e do usuário que faltarem; nunca substitui.
    $atuais = @($env:Path -split ';' | Where-Object { $_ })
    $registro = foreach ($alvo in 'Machine', 'User') {
        [Environment]::GetEnvironmentVariable('Path', $alvo) -split ';' | Where-Object { $_ }
    }
    $faltam = @($registro | Where-Object { $atuais -notcontains $_ } | Select-Object -Unique)
    if ($faltam.Count -gt 0) { $env:Path = (@($atuais) + $faltam) -join ';' }
}

function Invoke-Doctor {
    # Em processo filho (o exit do doctor não encerra este script); o código fica em $script:CodigoDoctor.
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Raiz 'doctor.ps1')
    $script:CodigoDoctor = $LASTEXITCODE
}

# O desempenho.ps1 (medir, ajustar e desfazer o freio de energia do Windows nos programas da ponte): a lista do que
# o ajustar mudou neste computador fica fora do git, uma por computador (a mesma do desempenho.ps1).
$ComandoDesempenho = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\desempenho.ps1'

function Get-ListaDoDesempenho {
    if ($env:AUTO_BRIDGE_DESEMPENHO_LISTA) { return $env:AUTO_BRIDGE_DESEMPENHO_LISTA }
    return (Join-Path $env:LOCALAPPDATA 'auto-bridge\desempenho-ajustados.txt')
}

function Write-AjusteDeNovo([string]$Pasta) {
    # Só neste computador com o ajuste feito: o ambiente Python novo (ou trocado) ainda não foi tirado do freio.
    if (-not (Test-Path -LiteralPath (Get-ListaDoDesempenho))) { return }
    Write-Output "Este computador tem o ajuste de energia do desempenho.ps1: para o ambiente Python desta cópia entrar nele, rode de novo, num PowerShell de administrador, na pasta $($Pasta): $ComandoDesempenho ajustar"
}

# ── Fluxo ────────────────────────────────────────────────────────────────────

function Invoke-Peca($Peca, [hashtable]$Falhou, [switch]$SoConferir) {
    $nome = $Peca.Nome
    try { $versao = & $Peca.Conferir }
    catch {
        Write-Conferencia $ERRO "$nome`: a conferência falhou ($($_.Exception.Message))" 'rode o install.ps1 de novo; se repetir, leve esta linha ao bilhete'
        $Falhou[$Peca.Chave] = 'conferência'
        return
    }
    if ($versao) { Write-Conferencia $OK "$nome`: $versao"; return }

    $fora = Get-ExeForaDoPath $Peca.Exe
    if ($fora) {
        $pasta = Split-Path -Parent $fora
        Write-Conferencia $AVISO "$nome instalado em $fora, fora do PATH" (Get-AcaoForaDoPath $pasta)
        Add-PastaNaSessao $pasta
        return
    }

    $semWinget = $Peca.Winget -and -not (Test-Winget)
    if ($semWinget) {
        Write-Conferencia $ERRO "$nome não encontrado, e o winget não existe nesta máquina" "instale pelo link oficial ($($Peca.Link)), abra um terminal novo e rode o install.ps1 de novo"
        $Falhou[$Peca.Chave] = 'sem winget'
        return
    }
    if ($SoConferir) { Write-Conferencia $AVISO "$nome não encontrado" "instalaria: $($Peca.Comando)"; return }

    $pendentes = @($Peca.Depende | Where-Object { $Falhou.ContainsKey($_) })
    if ($pendentes.Count -gt 0) {
        $nomes = ($Pecas | Where-Object { $pendentes -contains $_.Chave } | ForEach-Object { $_.Nome }) -join ' e '
        $ficou = if ($pendentes.Count -gt 1) { 'que não ficaram prontos' } else { 'que não ficou pronto' }
        Write-Conferencia $AVISO "$nome não encontrado: pulado (depende de $nomes, $ficou)" "resolva $nomes e rode o install.ps1 de novo"
        $Falhou[$Peca.Chave] = 'pulado'
        return
    }

    Write-Conferencia $AVISO "$nome não encontrado" "instalando: $($Peca.Comando)"
    try { $codigo = @(& $Peca.Instalar)[-1] }
    catch {
        Update-PathDaSessao
        Write-Conferencia $ERRO "$nome`: a instalação falhou ($($_.Exception.Message))" "rode à mão: $($Peca.Comando)"
        $Falhou[$Peca.Chave] = 'falhou'
        return
    }
    Update-PathDaSessao
    if ($codigo -ne 0) {
        Write-Conferencia $ERRO "$nome`: a instalação terminou com código $codigo" "rode à mão para ver o erro: $($Peca.Comando)"
        $Falhou[$Peca.Chave] = 'falhou'
        return
    }
    try { $versao = & $Peca.Conferir } catch { $versao = $null }
    if ($versao) { Write-Conferencia $OK "$nome instalado: $versao"; $script:Instalou = $true }
    else {
        Write-Conferencia $ERRO "$nome`: o instalador terminou, mas a peça não foi encontrada" 'abra um terminal novo e rode o install.ps1 de novo'
        $Falhou[$Peca.Chave] = 'não encontrado depois'
    }
}

function Write-Resumo([string]$Rotulo) {
    Write-Output ''
    Write-Output "Resumo do $($Rotulo): $($script:Contagem[$OK]) $OK · $($script:Contagem[$AVISO]) $AVISO · $($script:Contagem[$ERRO]) $ERRO"
}

function Invoke-Maquina([switch]$SoConferir) {
    # As peças a a i. Em $script:Minimo, se Windows e PowerShell passaram; em $script:Falhou, as
    # peças que não ficaram prontas; em $script:Instalou, se algo foi instalado agora.
    $script:Minimo = $true
    $script:Instalou = $false
    $script:Falhou = @{}

    # a. Windows e PowerShell: abaixo do mínimo, para antes de instalar qualquer coisa
    $minimo = $true
    try {
        $w = Get-InfoWindows
        if ($w.Build -ge 17763) { Write-Conferencia $OK $w.Texto }
        else {
            Write-Conferencia $ERRO "$($w.Texto): o mínimo é o Windows 10 1809 (página do Claude Code)" 'atualize para o Windows 10 1809 ou mais novo (de preferência o Windows 11)'
            $minimo = $false
        }
    } catch {
        Write-Conferencia $ERRO "Windows: a conferência falhou ($($_.Exception.Message))" 'rode o install.ps1 de novo; se repetir, leve esta linha ao bilhete'
        $minimo = $false
    }
    $v = Get-VersaoPowerShell
    if ($v.Major -gt 5 -or ($v.Major -eq 5 -and $v.Minor -ge 1)) { Write-Conferencia $OK "PowerShell $v" }
    else {
        Write-Conferencia $ERRO "PowerShell $($v): o método precisa do 5.1 ou mais novo" 'instale o Windows Management Framework 5.1'
        $minimo = $false
    }
    if (-not $minimo) {
        Write-Output ''
        Write-Output 'Parado antes de instalar qualquer coisa.'
        $script:Minimo = $false
        return
    }

    # b a h
    foreach ($peca in $Pecas) { Invoke-Peca $peca $script:Falhou -SoConferir:$SoConferir }

    # i. Claude Desktop: só confere
    try { $desktop = Get-ClaudeDesktop } catch { $desktop = $null }
    if ($desktop) { Write-Conferencia $OK $desktop }
    else {
        Write-Conferencia $AVISO 'Claude Desktop não encontrado (o install.ps1 não instala: pede administrador e login)' "baixe e instale por $LinkDesktop ; abra uma vez e faça login"
    }
}

function Invoke-Instalacao([switch]$SoConferir) {
    # Saída em $script:CodigoSaida: 0 sem ❌; 1 com algum ❌ (do install.ps1 ou do doctor).
    $script:Contagem = @{ $OK = 0; $AVISO = 0; $ERRO = 0 }
    $script:Erros = $null
    $script:CodigoSaida = 0
    $script:CodigoDoctor = 0
    $modo = if ($SoConferir) { ' (só conferir: nada é instalado)' } else { '' }
    Write-Output "install · auto-bridge em $Raiz$modo"
    Write-Output ''

    Invoke-Maquina -SoConferir:$SoConferir
    if (-not $script:Minimo) {
        Write-Resumo 'install'
        $script:CodigoSaida = 1
        return
    }

    Write-Resumo 'install'
    $erros = $script:Contagem[$ERRO]
    if (-not $SoConferir) {
        Write-Output ''
        Invoke-Doctor
        Write-Output ''
        Write-Output "Se a ponte ficar lenta neste computador (o doctor avisa): $ComandoDesempenho medir ; o que fazer: docs\05-problemas-comuns.md, A ponte está lenta."
    }
    if ($erros -gt 0 -or $script:CodigoDoctor -ne 0) { $script:CodigoSaida = 1 }
}

# ── Instalação num projeto (-Projeto) ────────────────────────────────────────
#
# Só as funções Invoke-Projeto* gravam ou rodam programas no projeto (os testes trocam todas por
# falsas); as Get-*/Test-*/Read-* daqui só leem.

$RxServidor = '^[A-Za-z0-9][A-Za-z0-9_.-]*$'   # as mesmas regras do configuracao.py
$RxPrefixo = '^[A-Za-z][A-Za-z0-9_]*$'
$TextoRoteiroB = 'projeto com código só instala com -ComCodigo, e falta combinar o roteiro B com o chat'
$AcaoRoteiroB = 'nada foi gravado; volte ao chat: ele mostra o que muda (etapa 4) e, com o seu sim, põe -ComCodigo na caixa da etapa 5'
$LimiteDaVarredura = 20000
$LinhasDaInstalacao = @{  # o que o iniciar.py acrescenta no fim de cada arquivo da raiz
    'CLAUDE.md' = @('@auto-bridge/bridge-notes/CLAUDE.md')
    '.gitignore' = @('auto-bridge/tools-bridge/.venv/', 'auto-bridge/bridge-notes/execucoes/', 'auto-bridge/tools-bridge/observa/.observa.log',
                     '__pycache__/', 'x_backup/', 'auto-bridge/bridge-notes/instalacao.json')
}
$MensagemCommit = 'auto-bridge: instalação do método'
$CaminhosDoCommit = @('auto-bridge', 'CLAUDE.md', '.gitignore')
$ArquivoDoResultado = 'auto-bridge/bridge-notes/instalacao.json'  # nunca vai para o git (cópia antiga sem a linha no .gitignore também)
$PastasForaDaVarredura = @('.git', 'auto-bridge', 'z_quarentena', 'x_backup')
$ArquivosDeDependencia = @('package.json', 'pyproject.toml', 'requirements.txt', 'setup.py', 'setup.cfg', 'Pipfile',
    'poetry.lock', 'uv.lock', 'Cargo.toml', 'go.mod', 'pom.xml', 'build.gradle', 'build.gradle.kts', 'Gemfile',
    'composer.json', 'mix.exs', 'deno.json', 'pubspec.yaml', 'CMakeLists.txt', 'Makefile')
$PadroesDeDependencia = @('*.csproj', '*.fsproj', '*.vbproj', '*.sln', 'requirements*.txt')
$ExtensoesDeFonte = @('.py', '.js', '.mjs', '.cjs', '.ts', '.tsx', '.jsx', '.vue', '.svelte', '.cs', '.fs', '.vb',
    '.java', '.kt', '.scala', '.go', '.rs', '.rb', '.php', '.c', '.h', '.cpp', '.hpp', '.cc', '.swift', '.dart',
    '.lua', '.r', '.pl', '.ps1', '.psm1', '.sh', '.bat', '.cmd', '.sql', '.ipynb')

function Test-Controle([string]$Valor) { $Valor -match '[\x00-\x1f\x7f\u2028\u2029]' }

function ConvertTo-ArgumentoNativo([string]$Valor) {
    # O Windows PowerShell 5.1 põe entre aspas o argumento com espaço, mas não dobra a barra do fim:
    # "C:\a b\" chega ao outro programa como C:\a b" e embaralha os seguintes. Dobrada, chega certa.
    if ($Valor -match '\s' -and $Valor -match '(\\+)$') { return $Valor + $Matches[1] }
    return $Valor
}

function Read-CampoYaml([string]$Arquivo, [string]$Secao, [string]$Campo) {
    # "<secao>:" e, dentro dela, "  <campo>: valor  # comentário"; valor entre aspas duplas lido como
    # JSON (é como o iniciar.py grava). Sem o arquivo ou o campo → $null.
    if (-not (Test-Path -LiteralPath $Arquivo -PathType Leaf)) { return $null }
    $dentro = $false
    foreach ($linha in [IO.File]::ReadAllLines($Arquivo, [Text.Encoding]::UTF8)) {
        if ($linha -match '^([^\s#][^:]*):') { $dentro = ($Matches[1].Trim() -eq $Secao); continue }
        if ($dentro -and $linha -match ('^\s+' + [regex]::Escape($Campo) + '\s*:\s*("(?:[^"\\]|\\.)*"|[^#]*)')) {
            $v = $Matches[1].Trim()
            if ($v.StartsWith('"')) { try { return [string](ConvertFrom-Json $v) } catch { return $v.Trim('"') } }
            return $v.Trim("'")
        }
    }
    return $null
}

function Get-NomesDoModelo {
    # Servidor e prefixo que um projeto não pode usar: os fixos do modelo e os do bridge.yaml dele.
    $arq = Join-Path $Raiz 'bridge.yaml'
    [pscustomobject]@{
        Servidores = @(@('ponte-autobridge', (Read-CampoYaml $arq 'mcp' 'servidor')) | Where-Object { $_ })
        Prefixos = @(@('ponte_ab_', (Read-CampoYaml $arq 'mcp' 'prefixo_tools')) | Where-Object { $_ })
    }
}

function Get-ProblemasDosValores($V) {
    # Os problemas, um por item; normaliza $V.Projeto (caminho completo, sem a barra do fim).
    $p = New-Object System.Collections.ArrayList
    if ($V.SoConferir) { [void]$p.Add('-SoConferir não vale junto com -Projeto') }
    foreach ($c in 'Projeto', 'Nome', 'Servidor', 'Prefixo', 'Testes') {
        if ("$($V[$c])".Contains('"')) {
            if ($c -eq 'Projeto') {
                [void]$p.Add("o caminho de -Projeto chegou partido ($($V.Projeto)): aspas duplas no caminho (como vem do Copiar como caminho do Explorador de Arquivos) ou a barra \ no fim de um caminho com espaço; deixe em `$projeto só o caminho, entre aspas simples e sem a barra do fim, e cole a caixa de novo")
            } else { [void]$p.Add("-$c com aspas duplas: troque por aspas simples dobradas ('') ou tire as aspas") }
        }
    }
    foreach ($r in $V.Regras) { if ($r.Contains('"')) { [void]$p.Add("-Regra com aspas duplas ($r): troque por aspas simples dobradas ('') ou tire as aspas") } }
    if ($p.Count -gt 0) { return @($p) }

    $proj = "$($V.Projeto)".Trim()
    if (-not $proj) { [void]$p.Add('falta -Projeto (a pasta do projeto)') }
    elseif ($proj -notmatch '^[A-Za-z]:\\' -and $proj -notmatch '^\\\\[^\\]') { [void]$p.Add("-Projeto precisa do caminho completo, como C:\pasta\projeto (veio: $proj)") }
    else {
        try {
            $proj = [IO.Path]::GetFullPath($proj)
            if ($proj -match '^[A-Za-z]:\\?$') { [void]$p.Add("-Projeto é a raiz do disco ($proj): escolha a pasta do projeto") }
            else {
                $proj = $proj.TrimEnd('\')
                $m = $Raiz.TrimEnd('\')
                if ($proj -ieq $m -or $proj.StartsWith("$m\", [StringComparison]::OrdinalIgnoreCase)) {
                    [void]$p.Add("-Projeto fica dentro do modelo ($m): escolha a pasta do projeto")
                }
                $V.Projeto = $proj
            }
        } catch { [void]$p.Add("-Projeto não é um caminho válido ($proj): $($_.Exception.Message)") }
    }
    $nomes = Get-NomesDoModelo
    if (-not "$($V.Nome)".Trim()) { [void]$p.Add('falta -Nome (o nome do projeto)') }
    elseif (Test-Controle $V.Nome) { [void]$p.Add('-Nome com quebra de linha ou tab') }
    if (-not $V.Servidor) { [void]$p.Add('falta -Servidor (o nome da ponte, como ponte-meuprojeto)') }
    elseif ($V.Servidor -notmatch $RxServidor) { [void]$p.Add("-Servidor inválido ($($V.Servidor)): letras, números, '-', '_' e '.'") }
    elseif ($nomes.Servidores -contains $V.Servidor) { [void]$p.Add("-Servidor $($V.Servidor) é o do modelo: escolha um nome próprio do projeto") }
    if (-not $V.Prefixo) { [void]$p.Add('falta -Prefixo (o prefixo das ferramentas, como ponte_mp_)') }
    elseif ($V.Prefixo -notmatch $RxPrefixo) { [void]$p.Add("-Prefixo inválido ($($V.Prefixo)): começa com letra; só letras, números e '_'") }
    elseif ($nomes.Prefixos -contains $V.Prefixo) { [void]$p.Add("-Prefixo $($V.Prefixo) é o do modelo: escolha um prefixo próprio do projeto") }
    foreach ($r in $V.Regras) { if (Test-Controle $r) { [void]$p.Add("-Regra com quebra de linha ou tab: $r") } }
    if ($null -ne $V.Testes -and (-not "$($V.Testes)".Trim() -or (Test-Controle $V.Testes))) { [void]$p.Add('-Testes vazio ou com quebra de linha') }
    if ($V.Autonomia -notin @('ligada', 'desligada')) { [void]$p.Add("-Autonomia aceita ligada ou desligada (veio: $($V.AutonomiaLida))") }
    if ($V.Tester -notin @('ligado', 'desligado')) { [void]$p.Add("-Tester aceita ligado ou desligado (veio: $($V.TesterLido))") }
    if ($V.Revisor -notin @('ligado', 'desligado')) { [void]$p.Add("-Revisor aceita ligado ou desligado (veio: $($V.RevisorLido))") }
    if ($V.Fila -notin @('ligada', 'desligada')) { [void]$p.Add("-Fila aceita ligada ou desligada (veio: $($V.FilaLida))") }
    return @($p)
}

function Test-ArquivoDeCodigo([string]$Nome) {
    $base = Split-Path -Leaf $Nome
    if ($ArquivosDeDependencia -contains $base) { return 'dependências' }
    foreach ($padrao in $PadroesDeDependencia) { if ($base -like $padrao) { return 'dependências' } }
    if ($ExtensoesDeFonte -contains [IO.Path]::GetExtension($base).ToLower()) { return 'fontes' }
    return $null
}

function Get-GitTopo([string]$Pasta) {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { return $null }
    $topo = Get-PrimeiraLinha (& git -C $Pasta rev-parse --show-toplevel 2>$null)
    if ($LASTEXITCODE -ne 0 -or -not $topo) { return $null }
    return ($topo -replace '/', '\').TrimEnd('\')
}

function Get-ProvasDeCodigo([string]$Pasta) {
    # Os arquivos que provam que a pasta já tem código: dependências, fontes ou commits com eles. Fora
    # da varredura: .git, auto-bridge, z_quarentena e x_backup; atalhos de pasta não são seguidos.
    $achados = @{ 'dependências' = New-Object System.Collections.ArrayList; 'fontes' = New-Object System.Collections.ArrayList }
    $pilha = New-Object System.Collections.Stack
    $pilha.Push($Pasta)
    $vistos = 0
    $script:VarreduraNoLimite = $false  # chegou ao limite com pasta por ver: "sem código" não está provado
    while ($pilha.Count -gt 0 -and $vistos -lt $LimiteDaVarredura) {
        $atual = $pilha.Pop()
        foreach ($item in @(Get-ChildItem -LiteralPath $atual -Force -ErrorAction SilentlyContinue)) {
            $vistos += 1
            if ($item.PSIsContainer) {
                $ehAtalho = [bool]($item.Attributes -band [IO.FileAttributes]::ReparsePoint)
                $fora = ($item.Name -eq '.git') -or ($atual -eq $Pasta -and $PastasForaDaVarredura -contains $item.Name)
                if (-not $ehAtalho -and -not $fora) { $pilha.Push($item.FullName) }
                continue
            }
            $tipo = Test-ArquivoDeCodigo $item.Name
            if ($tipo -and $achados[$tipo].Count -lt 5) { [void]$achados[$tipo].Add($item.FullName.Substring($Pasta.Length).TrimStart('\')) }
        }
    }
    if ($vistos -ge $LimiteDaVarredura) { $script:VarreduraNoLimite = $true }
    $provas = New-Object System.Collections.ArrayList
    foreach ($tipo in 'dependências', 'fontes') {
        if ($achados[$tipo].Count -gt 0) { [void]$provas.Add("$tipo`: $($achados[$tipo] -join ', ')") }
    }
    if ((Get-GitTopo $Pasta) -ieq $Pasta) {
        $historico = @(& git -C $Pasta log --all --name-only --format= 2>$null | Where-Object { $_ } | Select-Object -Unique)
        $doCodigo = @($historico | Where-Object { $_ -notmatch '^auto-bridge/' -and (Test-ArquivoDeCodigo $_) } | Select-Object -First 5)
        if ($doCodigo.Count -gt 0) { [void]$provas.Add("commits: $($doCodigo -join ', ')") }
    }
    return @($provas)
}

function Test-CopiaCompleta([string]$Copia) {
    foreach ($rel in 'bridge.yaml', 'doctor.ps1', 'bridge-notes\soul.md', 'bridge-notes\CLAUDE.md', 'tools-bridge\ponte\servidor.py') {
        if (-not (Test-Path -LiteralPath (Join-Path $Copia $rel) -PathType Leaf)) { return $false }
    }
    return $true
}

function Get-GitIdentidade([string]$Pasta) {
    # Os nomes das chaves que faltam (user.name, user.email); os valores nunca aparecem.
    @('user.name', 'user.email' | Where-Object { -not (Get-PrimeiraLinha (& git -C $Pasta config $_ 2>$null)) })
}

function Get-GitPendentes([string]$Pasta) {
    @(& git -C $Pasta status --porcelain -- ($CaminhosDoCommit + ":(exclude)$ArquivoDoResultado") 2>$null | Where-Object { $_ })
}

function Test-GitTemCommit([string]$Pasta) {
    $null = & git -C $Pasta rev-parse -q --verify HEAD 2>$null
    return ($LASTEXITCODE -eq 0)
}

function Get-CaminhoGit([string]$Pasta, [string]$Nome) {
    # O caminho de <git-dir>\<Nome> (vale também com .git em arquivo: worktree e submódulo).
    $c = Get-PrimeiraLinha (& git -C $Pasta rev-parse --git-path $Nome 2>$null)
    if ($LASTEXITCODE -ne 0 -or -not $c) { return $null }
    $c = $c -replace '/', '\'
    if (-not [IO.Path]::IsPathRooted($c)) { $c = Join-Path $Pasta $c }
    return $c
}

function Get-OperacaoPelaMetade([string]$Pasta) {
    # Merge, rebase ou cherry-pick começado e não terminado: o nome e o comando que encerra.
    foreach ($o in @(@('MERGE_HEAD', 'merge', 'git merge --continue (ou git merge --abort)'),
                     @('rebase-merge', 'rebase', 'git rebase --continue (ou git rebase --abort)'),
                     @('rebase-apply', 'rebase', 'git rebase --continue (ou git rebase --abort)'),
                     @('CHERRY_PICK_HEAD', 'cherry-pick', 'git cherry-pick --continue (ou git cherry-pick --abort)'))) {
        $c = Get-CaminhoGit $Pasta $o[0]
        if ($c -and (Test-Path -LiteralPath $c)) { return [pscustomobject]@{ Nome = $o[1]; Comando = $o[2] } }
    }
    return $null
}

function Test-SoLinhasDaInstalacao([string]$Pasta, [string]$Arquivo) {
    # O CLAUDE.md ou o .gitignore da raiz com mudança por guardar: $true se a mudança é só das linhas
    # que a instalação acrescenta no fim (rodada interrompida antes do commit). Pela comparação do git
    # (git diff), que não se engana com fim de linha convertido (autocrlf).
    $nossas = @($LinhasDaInstalacao[$Arquivo])
    $null = & git -C $Pasta ls-files --error-unmatch -- $Arquivo 2>$null
    if ($LASTEXITCODE -ne 0 -or -not (Test-GitTemCommit $Pasta)) {
        # fora do git: só é nosso se todas as linhas com texto forem da instalação
        $linhas = @([IO.File]::ReadAllLines((Join-Path $Pasta $Arquivo), [Text.Encoding]::UTF8) | ForEach-Object { $_.Trim([char]0xFEFF).Trim() } | Where-Object { $_ })
        return (@($linhas | Where-Object { $nossas -notcontains $_ }).Count -eq 0)
    }
    $diff = @(& git -C $Pasta -c core.quotepath=off diff HEAD --no-color -U0 --no-ext-diff -- $Arquivo 2>$null)
    if ($LASTEXITCODE -ne 0) { return $false }
    $tiradas = New-Object System.Collections.ArrayList
    $postas = New-Object System.Collections.ArrayList
    foreach ($l in $diff) {
        if ($l -match '^(\+\+\+|---) ') { continue }
        if ($l.StartsWith('-')) { [void]$tiradas.Add($l.Substring(1).TrimEnd("`r")) }
        elseif ($l.StartsWith('+')) { [void]$postas.Add($l.Substring(1).TrimEnd("`r")) }
    }
    # a última linha sem quebra aparece como tirada e posta de novo: as duas se anulam
    foreach ($t in @($tiradas)) { $i = $postas.IndexOf($t); if ($i -ge 0) { $postas.RemoveAt($i); [void]$tiradas.Remove($t) } }
    if ($tiradas.Count -gt 0) { return $false }
    return (@($postas | Where-Object { $_.Trim() -and $nossas -notcontains $_.Trim() }).Count -eq 0)
}

function Get-EstadoGit([string]$Pasta) {
    # Só lê. O branch (ou o commit, com o HEAD solto), o trabalho por guardar fora da instalação e o
    # que impede a instalação de gravar: mudança por guardar no CLAUDE.md ou no .gitignore da raiz
    # que não é da instalação, e merge, rebase ou cherry-pick pela metade.
    $estado = [pscustomobject]@{ Ramo = $null; Solto = $null; Pendentes = @(); Bloqueios = @() }
    $bloqueios = New-Object System.Collections.ArrayList
    $ramo = Get-PrimeiraLinha (& git -C $Pasta symbolic-ref --short -q HEAD 2>$null)
    if ($LASTEXITCODE -eq 0 -and $ramo) { $estado.Ramo = $ramo }
    else { $estado.Solto = Get-PrimeiraLinha (& git -C $Pasta rev-parse --short HEAD 2>$null) }
    $op = Get-OperacaoPelaMetade $Pasta
    if ($op) { [void]$bloqueios.Add([pscustomobject]@{ Texto = "há um $($op.Nome) pela metade no git"; Acao = "termine ou desfaça antes: $($op.Comando); depois cole a caixa de novo" }) }
    $linhas = @(& git -C $Pasta -c core.quotepath=off status --porcelain --untracked-files=normal -- . 2>$null | Where-Object { $_ })
    $pendentes = New-Object System.Collections.ArrayList
    $prefixo = "$(Get-PrimeiraLinha (& git -C $Pasta rev-parse --show-prefix 2>$null))"  # pasta dentro de outro repositório
    foreach ($l in $linhas) {
        $caminho = $l.Substring(3).Trim('"')
        if ($caminho -match ' -> ') { $caminho = ($caminho -split ' -> ')[-1].Trim('"') }
        if ($prefixo -and $caminho.StartsWith($prefixo)) { $caminho = $caminho.Substring($prefixo.Length) }
        if ($caminho -like 'auto-bridge/*' -or $caminho -eq 'auto-bridge/' -or $caminho -like 'z_quarentena/*' -or $caminho -eq 'z_quarentena/') { continue }
        if ($LinhasDaInstalacao.ContainsKey($caminho)) {
            if (-not (Test-Path -LiteralPath (Join-Path $Pasta $caminho) -PathType Leaf) -or -not (Test-SoLinhasDaInstalacao $Pasta $caminho)) {
                [void]$bloqueios.Add([pscustomobject]@{ Arquivo = $caminho; Texto = "o $caminho da raiz tem mudanças por guardar, que iriam junto no commit da instalação"; Acao = "guarde num commit seu (git add $caminho ; git commit -m `"...`") ou desfaça a mudança; depois cole a caixa de novo" })
            }
            continue
        }
        [void]$pendentes.Add($caminho)
    }
    $estado.Pendentes = @($pendentes)
    $estado.Bloqueios = @($bloqueios)
    return $estado
}

function Get-ListaCurta($Itens, [int]$Maximo = 5) {
    $itens = @($Itens)
    $txt = ($itens | Select-Object -First $Maximo) -join ', '
    if ($itens.Count -gt $Maximo) { $txt += " e mais $($itens.Count - $Maximo)" }
    return $txt
}

function Get-OutrosProjetos([string]$Copia) {
    # Os outros auto-bridges registrados no Claude Desktop (registrar.py --outros, só lê).
    $py = Join-Path $Raiz 'tools-bridge\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $py)) { return @() }
    try {
        $json = (& $py (Join-Path $Raiz 'tools-bridge\ponte\registrar.py') --outros --raiz (ConvertTo-ArgumentoNativo $Copia) 2>$null) -join ''
        if ($LASTEXITCODE -ne 0 -or -not $json) { return @() }
        return @(ConvertFrom-Json $json | ForEach-Object { $_ })  # no 5.1, a lista vem como um item só
    } catch { return @() }
}

function Get-PortaOcupada([int]$Porta, [string]$Copia) {
    # Quem ouve na porta ("<processo> (pid N)"), ou $null se livre ou se é o observa desta cópia.
    $ouvindo = @(Get-NetTCPConnection -State Listen -LocalPort $Porta -ErrorAction SilentlyContinue)
    if ($ouvindo.Count -eq 0) { return $null }
    $donoPid = $ouvindo[0].OwningProcess
    try {
        $cmd = "$((Get-CimInstance Win32_Process -Filter "ProcessId=$donoPid" -ErrorAction Stop).CommandLine)"
        if ($cmd.ToLower().Contains((Join-Path $Copia 'tools-bridge\observa\observa.py').ToLower())) { return $null }
    } catch { }
    $dono = Get-Process -Id $donoPid -ErrorAction SilentlyContinue
    if ($dono) { return "$($dono.ProcessName) (pid $donoPid)" } else { return "pid $donoPid" }
}

function Invoke-Nativo([string]$Exe, [string[]]$Argumentos) {
    # Roda um programa e devolve o código e as linhas (saída e erro juntos), sem mostrar nada.
    $a = @($Argumentos | ForEach-Object { ConvertTo-ArgumentoNativo $_ })
    $utf8Antes = $env:PYTHONUTF8
    $env:PYTHONUTF8 = '1'
    try { $linhas = @(& $Exe @a 2>&1 | ForEach-Object { "$_" }); $codigo = $LASTEXITCODE }
    finally { $env:PYTHONUTF8 = $utf8Antes }
    [pscustomobject]@{ Codigo = $codigo; Linhas = $linhas }
}

function Invoke-ProjetoQuarentena([string]$Projeto) {
    # Nada se apaga: a auto-bridge pela metade vai para z_quarentena\ do projeto (fora do commit).
    $destino = Join-Path $Projeto ("z_quarentena\auto-bridge.incompleta_" + (Get-Date -Format 'yyyyMMdd_HHmmss'))
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destino) | Out-Null
    Move-Item -LiteralPath (Join-Path $Projeto 'auto-bridge') -Destination $destino -ErrorAction Stop
    return $destino
}

function Invoke-ProjetoGitInit([string]$Pasta) { Invoke-Nativo 'git' @('-C', $Pasta, 'init', '-q') }

function Invoke-ProjetoIniciar($V) {
    # Valores no formato --opção=valor: um valor que começa com "-" não vira opção.
    $a = @((Join-Path $Raiz 'tools-bridge\iniciar\iniciar.py'), "--destino=$($V.Projeto)", "--nome=$($V.Nome)",
        "--servidor=$($V.Servidor)", "--prefixo=$($V.Prefixo)", '--porta-observa=auto', "--autonomia=$($V.Autonomia)",
        "--tester=$($V.Tester)", "--revisor=$($V.Revisor)", "--fila=$($V.Fila)", '--pelo-install', '--sem-perguntas')
    if ($null -ne $V.Testes) { $a += "--testes=$($V.Testes)" }
    foreach ($r in $V.Regras) { $a += "--regra=$r" }
    Invoke-Nativo (Join-Path $Raiz 'tools-bridge\.venv\Scripts\python.exe') $a
}

function Invoke-ProjetoUvSync([string]$Copia) { Invoke-Nativo 'uv' @('sync', '--project', (Join-Path $Copia 'tools-bridge'), '--locked') }

function Invoke-ProjetoRegistrar([string]$Copia) {
    Invoke-Nativo (Join-Path $Copia 'tools-bridge\.venv\Scripts\python.exe') @((Join-Path $Copia 'tools-bridge\ponte\registrar.py'))
}

function Invoke-ProjetoDoctor([string]$Copia) {
    Invoke-Nativo 'powershell.exe' @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $Copia 'doctor.ps1'))
}

function Invoke-ProjetoCommit([string]$Pasta) {
    $add = Invoke-Nativo 'git' (@('-C', $Pasta, 'add', '-A', '--') + $CaminhosDoCommit)
    if ($add.Codigo -ne 0) { return $add }
    $null = Invoke-Nativo 'git' @('-C', $Pasta, 'rm', '-q', '--cached', '--ignore-unmatch', '--', $ArquivoDoResultado)
    Invoke-Nativo 'git' (@('-C', $Pasta, 'commit', '-q', '-m', $MensagemCommit, '--') + $CaminhosDoCommit)
}

function Save-Instalacao {
    # bridge-notes\instalacao.json da cópia (fora do git), regravado a cada passo; sem a pasta, nada.
    if (-not $script:Copia) { return }
    $notas = Join-Path $script:Copia 'bridge-notes'
    if (-not (Test-Path -LiteralPath $notas -PathType Container)) { return }
    $faltas = @($script:Passos | Where-Object { $_.situacao -eq 'falta' }).Count
    $obj = [ordered]@{
        hora = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
        projeto = "$($script:Valores.Nome)".Trim()
        pasta = $script:Valores.Projeto
        ponte = $script:Valores.Servidor
        prefixo = $script:Valores.Prefixo
        porta = $script:Porta
        passos = @($script:Passos)
        avisos = @($script:Avisos)
        faltas = $faltas
        pronto = $(if ($script:Terminou -and $faltas -eq 0) { 'sim' } else { 'não' })
    }
    try {
        $json = ConvertTo-Json -InputObject $obj -Depth 6
        [IO.File]::WriteAllText((Join-Path $notas 'instalacao.json'), $json, (New-Object Text.UTF8Encoding($false)))
    } catch { Write-Output "$AVISO não deu para gravar o instalacao.json ($($_.Exception.Message))" }
}

function Add-Passo([string]$Chave, [string]$Texto, [string]$Situacao, [string]$Detalhe = '', [string]$Acao = '') {
    [void]$script:Passos.Add([ordered]@{ chave = $Chave; passo = $Texto; situacao = $Situacao; detalhe = $Detalhe; acao = $Acao })
    $nivel = if ($Situacao -eq 'falta') { $ERRO } else { $OK }
    $extra = if ($Detalhe) { " · $Detalhe" } else { '' }
    Write-Conferencia $nivel "$Texto`: $Situacao$extra" $Acao
    Save-Instalacao
}

function Add-Aviso([string]$Texto, [string]$Acao = '') {
    [void]$script:Avisos.Add($Texto)
    Write-Conferencia $AVISO $Texto $Acao
}

function Write-Linhas($Resultado) {
    foreach ($l in @($Resultado.Linhas)) { Write-Output "   │ $l" }
}

function Get-LinhaDeErro($Resultado) {
    $l = @($Resultado.Linhas | Where-Object { "$_" -match '^(ERRO|AVISO|error|fatal)' } | Select-Object -First 1)
    if ($l.Count -gt 0) { return "$($l[0])".Trim() }
    $u = @($Resultado.Linhas | Where-Object { "$_".Trim() } | Select-Object -Last 1)
    if ($u.Count -gt 0) { return "$($u[0])".Trim() } else { return "terminou com código $($Resultado.Codigo)" }
}

function Confirm-GitDoProjeto([string]$Proj, [switch]$SoArquivos) {
    # Com -ComCodigo, antes de gravar: $script:GitLiberado = $false (com o passo 'git' em falta) se
    # algo impede (as linhas da saída saem pelo pipeline; por isso o resultado vai na variável); senão
    # guarda o branch para o passo do git e avisa o trabalho por guardar. Pasta sem git: segue (o git
    # init vem no passo do git). -SoArquivos (sem -ComCodigo, numa pasta que já tem git): só o
    # CLAUDE.md e o .gitignore da raiz com mudança por guardar impedem, porque iriam junto no commit
    # da instalação; nada de branch nem de aviso.
    $script:GitLiberado = $true
    if (-not (Get-GitTopo $Proj)) { return }
    $e = Get-EstadoGit $Proj
    if ($SoArquivos) { $e.Bloqueios = @($e.Bloqueios | Where-Object { $_.PSObject.Properties['Arquivo'] }) }
    if (@($e.Bloqueios).Count -gt 0) {
        Add-Passo 'git' 'o repositório git do projeto' 'falta' (($e.Bloqueios | ForEach-Object { $_.Texto }) -join '; ') ((($e.Bloqueios | ForEach-Object { $_.Acao }) -join '; ') + '; nada foi gravado')
        $script:GitLiberado = $false
        return
    }
    if ($SoArquivos) { return }
    if ($e.Ramo) { $script:RamoDoProjeto = "no branch $($e.Ramo) (a instalação fica nele; nenhum branch é trocado)" }
    elseif ($e.Solto) {
        $script:RamoDoProjeto = "fora de um branch (HEAD solto no commit $($e.Solto))"
        Add-Aviso "o git está fora de um branch (HEAD solto no commit $($e.Solto)): o commit da instalação fica fora de qualquer branch" 'para guardá-lo num branch, depois da instalação: git switch -c <nome do branch>'
    }
    if (@($e.Pendentes).Count -gt 0) {
        Add-Aviso "trabalho por guardar no git ($(@($e.Pendentes).Count)): $(Get-ListaCurta $e.Pendentes); fica fora do commit da instalação, que leva só auto-bridge, CLAUDE.md e .gitignore" 'nada a fazer agora; guarde o seu trabalho quando quiser, como sempre'
    }
}

function Complete-InstalacaoProjeto {
    $script:Terminou = $true
    Save-Instalacao
    $faltas = @($script:Passos | Where-Object { $_.situacao -eq 'falta' }).Count
    Write-Output ''
    if ($script:Copia) { Write-AjusteDeNovo $script:Copia }
    Write-Output "Resumo da instalação: $($script:Contagem[$OK]) $OK · $($script:Contagem[$AVISO]) $AVISO · $($script:Contagem[$ERRO]) $ERRO"
    if ($script:Copia -and (Test-Path -LiteralPath (Join-Path $script:Copia 'bridge-notes'))) {
        Write-Output "Resultado gravado em $(Join-Path $script:Copia 'bridge-notes\instalacao.json')"
    }
    Write-Output ''
    if ($faltas -eq 0) { Write-Output 'INSTALAÇÃO PRONTA'; $script:CodigoSaida = 0 }
    else { Write-Output "FALTA RESOLVER: $faltas"; $script:CodigoSaida = 1 }
}

function Invoke-InstalacaoProjeto($V) {
    # Ordem: valores; pasta; peças da máquina; git init; iniciar.py; porta do observa; uv sync da
    # cópia; registrar.py; doctor da cópia; commit. Rodar de novo não refaz o que está pronto. Nunca
    # reinicia nem fecha o Claude Desktop. Cada passo confere por conta própria o que precisa (o
    # terminal colado roda linha a linha: a linha anterior pode ter falhado).
    $script:Contagem = @{ $OK = 0; $AVISO = 0; $ERRO = 0 }
    $script:Erros = New-Object System.Collections.ArrayList
    $script:Passos = New-Object System.Collections.ArrayList
    $script:Avisos = New-Object System.Collections.ArrayList
    $script:Valores = $V
    $script:Copia = $null
    $script:Porta = $null
    $script:Terminou = $false
    $script:CodigoSaida = 1
    $script:RamoDoProjeto = $null
    $script:VarreduraNoLimite = $false
    Write-Output "install · auto-bridge em $Raiz · instalação no projeto $($V.Projeto)"
    Write-Output ''

    # 1. Os valores
    $problemas = @(Get-ProblemasDosValores $V)
    $semAspas = "$($V.Projeto)" -and -not "$($V.Projeto)".Contains('"')
    if ($semAspas -and (Test-Path -LiteralPath "$($V.Projeto)" -PathType Container -ErrorAction SilentlyContinue)) {
        $script:Copia = Join-Path $V.Projeto 'auto-bridge'
    }
    if ($problemas.Count -gt 0) {
        Add-Passo 'valores' 'os valores' 'falta' ($problemas -join '; ') 'confira os valores na caixa da etapa 5 e cole a caixa de novo; nada foi gravado'
        Complete-InstalacaoProjeto; return
    }
    $proj = $V.Projeto
    $copia = Join-Path $proj 'auto-bridge'
    $regras = @($V.Regras).Count
    $comTestes = if ($null -ne $V.Testes) { ' · com o comando de testes' } else { '' }
    Add-Passo 'valores' 'os valores' 'feito' "projeto $($V.Nome.Trim()) · ponte $($V.Servidor) · prefixo $($V.Prefixo) · $regras regra(s)$comTestes · autonomia $($V.Autonomia) · tester $($V.Tester) · revisor $($V.Revisor) · fila $($V.Fila)"

    # 2. A pasta
    if (-not (Test-Path -LiteralPath $proj -PathType Container)) {
        Add-Passo 'pasta' 'a pasta do projeto' 'falta' "$proj não existe" 'confira o caminho em $projeto (é a pasta ligada no Add folder) e cole a caixa de novo'
        Complete-InstalacaoProjeto; return
    }
    $script:Copia = $copia
    $completa = Test-CopiaCompleta $copia
    $comCodigo = [bool]$V.ComCodigo
    if ($completa) { Add-Passo 'pasta' 'a pasta do projeto' 'já estava' 'auto-bridge já instalada: esta rodada só confere e completa o que faltar' }
    else {
        $provas = @(Get-ProvasDeCodigo $proj)
        if ($provas.Count -gt 0 -and -not $comCodigo) {
            Add-Passo 'pasta' 'a pasta do projeto' 'falta' "pasta com código ($($provas -join '; ')): $TextoRoteiroB" $AcaoRoteiroB
            Complete-InstalacaoProjeto; return
        }
        if ($provas.Count -eq 0 -and $script:VarreduraNoLimite -and -not $comCodigo) {
            Add-Passo 'pasta' 'a pasta do projeto' 'falta' "a pasta tem mais de $LimiteDaVarredura itens, e a procura por código parou antes de ver tudo: sem ver a pasta inteira, não dá para dizer que ela não tem código" 'nada foi gravado; confira se é mesmo a pasta do projeto; se for e tiver código, volte ao chat para combinar o roteiro B (-ComCodigo na caixa da etapa 5)'
            Complete-InstalacaoProjeto; return
        }
        if ($comCodigo -and $provas.Count -gt 0) { $detalhe = "com código ($($provas -join '; '))" }
        elseif ($comCodigo -and $script:VarreduraNoLimite) { $detalhe = "com -ComCodigo (mais de $LimiteDaVarredura itens: a procura por código parou antes de ver tudo)" }
        else {
            $qtd = @(Get-ChildItem -LiteralPath $proj -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne '.git' }).Count
            $detalhe = if ($qtd -eq 0) { 'vazia' } else { 'sem código' }
            if ($comCodigo) { Add-Aviso '-ComCodigo numa pasta sem código: a instalação segue como num projeto sem código (roteiro A)' 'confira com o chat se é mesmo a pasta do projeto' }
        }
        Add-Passo 'pasta' 'a pasta do projeto' 'feito' $detalhe
    }

    # 2b. O git do projeto, antes de gravar qualquer coisa na pasta (sem o Git ainda, fica para depois
    # das peças da máquina, ainda antes de gravar). Com -ComCodigo, a conferência inteira; sem ela, só
    # o CLAUDE.md e o .gitignore da raiz com mudança por guardar.
    $gitConferido = $false
    if (Get-Command git -ErrorAction SilentlyContinue) {
        Confirm-GitDoProjeto $proj -SoArquivos:(-not $comCodigo)
        if (-not $script:GitLiberado) { Complete-InstalacaoProjeto; return }
        $gitConferido = $true
    }

    # 2c. A cópia pela metade (de uma rodada interrompida), só depois das recusas: nada se apaga.
    if (-not $completa -and (Test-Path -LiteralPath $copia)) {
        try {
            $guardada = Invoke-ProjetoQuarentena $proj
            Add-Aviso "a pasta auto-bridge estava pela metade (de uma rodada interrompida): guardada em $guardada, e a instalação recomeça"
        } catch {
            Add-Passo 'pasta' 'a pasta do projeto' 'falta' "a pasta auto-bridge está pela metade e não deu para guardá-la em z_quarentena ($($_.Exception.Message))" 'feche o que estiver usando a pasta auto-bridge (terminais, o observa) e cole a caixa de novo'
            Complete-InstalacaoProjeto; return
        }
    }

    # 3. As peças da máquina, como no install.ps1 sem -Projeto
    $errosAntes = $script:Erros.Count
    Invoke-Maquina
    if (-not $script:Minimo) {
        Add-Passo 'maquina' 'as peças da máquina' 'falta' 'Windows ou PowerShell abaixo do mínimo' 'veja a linha ❌ acima'
        Complete-InstalacaoProjeto; return
    }
    $errosMaquina = @($script:Erros | Select-Object -Skip $errosAntes)
    if ($errosMaquina.Count -gt 0) {
        Add-Passo 'maquina' 'as peças da máquina' 'falta' (($errosMaquina | ForEach-Object { $_.Texto }) -join '; ') (($errosMaquina | ForEach-Object { $_.Acao } | Where-Object { $_ } | Select-Object -Unique) -join '; ')
    } elseif ($script:Instalou) { Add-Passo 'maquina' 'as peças da máquina' 'feito' 'o que faltava foi instalado' }
    else { Add-Passo 'maquina' 'as peças da máquina' 'já estava' }
    $falhou = $script:Falhou
    $semGit = $falhou.ContainsKey('git')
    $semPython = $falhou.ContainsKey('venv') -or $falhou.ContainsKey('python') -or $falhou.ContainsKey('uv')

    if (-not $gitConferido -and -not $semGit) {
        Update-PathDaSessao
        Confirm-GitDoProjeto $proj -SoArquivos:(-not $comCodigo)
        if (-not $script:GitLiberado) { Complete-InstalacaoProjeto; return }
    }

    $outros = @(Get-OutrosProjetos $copia)
    foreach ($o in $outros) {
        if ($o.rodando) { Add-Aviso "há uma Sprint rodando na ponte $($o.servidor) ($($o.raiz), execução $($o.rodando))" 'não reinicie o Claude Desktop até essa Sprint terminar' }
    }

    # 4. git init
    $temGit = $false
    if ($semGit) { Add-Passo 'git' 'o repositório git do projeto' 'falta' 'depende do Git, que não ficou pronto' 'resolva o Git (linha ❌ acima) e cole a caixa de novo' }
    else {
        $topo = Get-GitTopo $proj
        $ramoTxt = if ($script:RamoDoProjeto) { $script:RamoDoProjeto } else { '' }
        if ($topo -ieq $proj) { Add-Passo 'git' 'o repositório git do projeto' 'já estava' $ramoTxt; $temGit = $true }
        elseif ($topo) { Add-Passo 'git' 'o repositório git do projeto' 'já estava' ((@("a pasta fica dentro do repositório $topo", $ramoTxt) | Where-Object { $_ }) -join ' · '); $temGit = $true }
        else {
            $r = Invoke-ProjetoGitInit $proj
            if ($r.Codigo -eq 0) {
                Add-Passo 'git' 'o repositório git do projeto' 'feito' 'git init'; $temGit = $true
                if ($comCodigo) { Add-Aviso 'a pasta não tinha git: ele foi iniciado, e o commit leva só a instalação; o código do projeto continua fora do git' 'quando quiser guardar o código no git, peça ao chat' }
            }
            else { Write-Linhas $r; Add-Passo 'git' 'o repositório git do projeto' 'falta' (Get-LinhaDeErro $r) 'rode à mão, na pasta do projeto: git init ; depois cole a caixa de novo' }
        }
    }

    # 5. iniciar.py
    $temCopia = $false
    if ($completa) {
        $arq = Join-Path $copia 'bridge.yaml'
        $difere = @()
        foreach ($t in @(@('projeto', 'nome', $V.Nome.Trim(), '-Nome'), @('mcp', 'servidor', $V.Servidor, '-Servidor'), @('mcp', 'prefixo_tools', $V.Prefixo, '-Prefixo'))) {
            $atual = Read-CampoYaml $arq $t[0] $t[1]
            if ($atual -cne $t[2]) { $difere += "$($t[3]) '$($t[2])', mas a cópia tem '$atual'" }
        }
        if ($difere.Count -gt 0) {
            Add-Passo 'iniciar' 'a cópia do método (iniciar.py)' 'falta' ($difere -join '; ') 'use na caixa os mesmos valores da instalação anterior; para mudar, peça ao chat (o lugar é o bridge.yaml da cópia)'
        } else { Add-Passo 'iniciar' 'a cópia do método (iniciar.py)' 'já estava'; $temCopia = $true }
    } elseif ($semPython) {
        Add-Passo 'iniciar' 'a cópia do método (iniciar.py)' 'falta' 'depende do tools-bridge\.venv do modelo, que não ficou pronto' 'resolva o uv e o Python (linhas ❌ acima) e cole a caixa de novo'
    } else {
        $r = Invoke-ProjetoIniciar $V
        Write-Linhas $r
        if ($r.Codigo -eq 0 -and (Test-CopiaCompleta $copia)) {
            foreach ($l in @($r.Linhas | Where-Object { "$_" -like 'AVISO *' })) { [void]$script:Avisos.Add("$l".Substring(6).Trim()) }
            Add-Passo 'iniciar' 'a cópia do método (iniciar.py)' 'feito' 'auto-bridge, CLAUDE.md e .gitignore da raiz'
            $temCopia = $true
        } else {
            Add-Passo 'iniciar' 'a cópia do método (iniciar.py)' 'falta' (Get-LinhaDeErro $r) 'corrija o que a linha diz e cole a caixa de novo (a parte já gravada vai para z_quarentena e é refeita)'
        }
    }

    # 6. A porta do observa
    if (-not $temCopia) { Add-Passo 'porta' 'a porta do observa' 'falta' 'depende da cópia do método' 'resolva o passo da cópia e cole a caixa de novo' }
    else {
        $valor = Read-CampoYaml (Join-Path $copia 'bridge.yaml') 'execucao' 'porta_observa'
        if ("$valor" -notmatch '^\d+$') {
            Add-Passo 'porta' 'a porta do observa' 'falta' "execucao.porta_observa é '$valor'" 'ponha em execucao.porta_observa, no bridge.yaml da cópia, uma porta livre a partir da 8702 e cole a caixa de novo'
        } else {
            $script:Porta = [int]$valor
            $deOutro = @($outros | Where-Object { "$($_.porta_observa)" -eq "$valor" } | Select-Object -First 1)
            $ocupada = if ($deOutro.Count -eq 0) { Get-PortaOcupada $script:Porta $copia } else { $null }
            if ($deOutro.Count -gt 0) {
                Add-Passo 'porta' 'a porta do observa' 'falta' "$valor é a do observa de $($deOutro[0].servidor)" 'troque execucao.porta_observa no bridge.yaml da cópia por uma porta livre a partir da 8702 e cole a caixa de novo'
            } elseif ($ocupada) {
                Add-Passo 'porta' 'a porta do observa' 'falta' "$valor ocupada por $ocupada" 'feche esse programa, ou troque execucao.porta_observa no bridge.yaml da cópia por outra porta livre, e cole a caixa de novo'
            } else { Add-Passo 'porta' 'a porta do observa' $(if ($completa) { 'já estava' } else { 'feito' }) "$valor livre" }
        }
    }

    # 7. uv sync da cópia
    $pyCopia = Join-Path $copia 'tools-bridge\.venv\Scripts\python.exe'
    if (-not $temCopia) { Add-Passo 'uv' 'as ferramentas da cópia (uv sync)' 'falta' 'depende da cópia do método' 'resolva o passo da cópia e cole a caixa de novo' }
    elseif (Test-Path -LiteralPath $pyCopia) { Add-Passo 'uv' 'as ferramentas da cópia (uv sync)' 'já estava' }
    elseif ($falhou.ContainsKey('uv')) { Add-Passo 'uv' 'as ferramentas da cópia (uv sync)' 'falta' 'depende do uv, que não ficou pronto' 'resolva o uv (linha ❌ acima) e cole a caixa de novo' }
    else {
        $r = Invoke-ProjetoUvSync $copia
        if ($r.Codigo -eq 0 -and (Test-Path -LiteralPath $pyCopia)) { Add-Passo 'uv' 'as ferramentas da cópia (uv sync)' 'feito' }
        else { Write-Linhas $r; Add-Passo 'uv' 'as ferramentas da cópia (uv sync)' 'falta' (Get-LinhaDeErro $r) "rode à mão, em $copia : uv sync --project tools-bridge --locked ; depois cole a caixa de novo" }
    }

    # 8. registrar.py (a configuração do Claude Desktop, com backup; nunca o reinicia)
    if (-not $temCopia -or -not (Test-Path -LiteralPath $pyCopia)) { Add-Passo 'registrar' 'o registro da ponte no Claude Desktop' 'falta' 'depende das ferramentas da cópia' 'resolva o uv sync e cole a caixa de novo' }
    else {
        $r = Invoke-ProjetoRegistrar $copia
        Write-Linhas $r
        if ($r.Codigo -eq 0 -and @($r.Linhas | Where-Object { "$_" -match 'já estava registrado' }).Count -gt 0) { Add-Passo 'registrar' 'o registro da ponte no Claude Desktop' 'já estava' }
        elseif ($r.Codigo -eq 0) { Add-Passo 'registrar' 'o registro da ponte no Claude Desktop' 'feito' 'com backup da configuração; vale depois do reinício do Claude Desktop (etapa 8)' }
        else {
            $linha = Get-LinhaDeErro $r
            $acao = if ($linha -match 'não encontrado neste usuário') { 'instale o Claude Desktop, abra uma vez, faça login e cole a caixa de novo' } else { 'resolva o que a linha diz e cole a caixa de novo' }
            Add-Passo 'registrar' 'o registro da ponte no Claude Desktop' 'falta' $linha $acao
        }
    }

    # 9. doctor da cópia
    if (-not $temCopia) { Add-Passo 'doctor' 'o doctor da cópia' 'falta' 'depende da cópia do método' 'resolva o passo da cópia e cole a caixa de novo' }
    else {
        $r = Invoke-ProjetoDoctor $copia
        Write-Linhas $r
        $erros = @($r.Linhas | Where-Object { "$_".StartsWith("$ERRO ") } | ForEach-Object { "$_".Substring($ERRO.Length).Trim() })
        if ($r.Codigo -eq 0) { Add-Passo 'doctor' 'o doctor da cópia' 'feito' 'nenhum ❌' }
        else {
            $detalhe = if ($erros.Count -gt 0) { $erros -join '; ' } else { Get-LinhaDeErro $r }
            Add-Passo 'doctor' 'o doctor da cópia' 'falta' $detalhe "em $copia, rode: powershell -NoProfile -ExecutionPolicy Bypass -File .\doctor.ps1 ; resolva cada ❌ pela linha → de baixo e cole a caixa de novo"
        }
    }

    # 10. commit só do que a instalação gravou
    if (-not $temGit -or -not $temCopia) { Add-Passo 'commit' 'o commit da instalação' 'falta' 'depende do repositório git e da cópia do método' 'resolva os passos acima e cole a caixa de novo' }
    else {
        $faltam = @(Get-GitIdentidade $proj)
        if ($faltam.Count -gt 0) {
            Add-Passo 'commit' 'o commit da instalação' 'falta' "o git não tem $($faltam -join ' nem ') (quem assina o commit)" 'git config --global user.name "<seu nome>" ; git config --global user.email "<seu e-mail>" ; depois cole a caixa de novo (o resto não é refeito)'
        } elseif (@(Get-GitPendentes $proj).Count -eq 0 -and (Test-GitTemCommit $proj)) { Add-Passo 'commit' 'o commit da instalação' 'já estava' }
        else {
            $r = Invoke-ProjetoCommit $proj
            $ramo = Get-PrimeiraLinha (& git -C $proj symbolic-ref --short -q HEAD 2>$null)
            $noRamo = if ($ramo) { " · no branch $ramo" } else { '' }
            if ($r.Codigo -eq 0) { Add-Passo 'commit' 'o commit da instalação' 'feito' "auto-bridge, CLAUDE.md e .gitignore ($MensagemCommit)$noRamo" }
            else { Write-Linhas $r; Add-Passo 'commit' 'o commit da instalação' 'falta' (Get-LinhaDeErro $r) "rode à mão, na pasta do projeto: git add -A -- auto-bridge CLAUDE.md .gitignore ; git commit -m `"$MensagemCommit`"" }
        }
    }

    Complete-InstalacaoProjeto
}

function New-ValoresDoProjeto([string]$Projeto, [string]$Nome, [string]$Servidor, [string]$Prefixo, [string]$Regra,
                              [string]$Testes, [bool]$ComTestes, [bool]$SoConferir, [bool]$ComCodigo = $false,
                              [string]$Autonomia = $null, [bool]$ComAutonomia = $false,
                              [string]$Tester = $null, [bool]$ComTester = $false,
                              [string]$Revisor = $null, [bool]$ComRevisor = $false,
                              [string]$Fila = $null, [bool]$ComFila = $false) {
    # -Regra: várias, separadas por |; as vazias (como um | no fim) são ignoradas.
    # -Autonomia: sem ela, ligada; com ela, ligada ou desligada, sem diferença de maiúscula (outro valor é conferido
    # em Get-ProblemasDosValores, com o valor lido). -Tester e -Revisor: sem elas, ligado; com elas, ligado ou desligado,
    # igual. -Fila: sem ela, ligada; com ela, ligada ou desligada, igual.
    @{
        Projeto = $Projeto; Nome = $Nome; Servidor = "$Servidor".Trim(); Prefixo = "$Prefixo".Trim()
        Regras = @("$Regra" -split '\|' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
        Testes = $(if ($ComTestes) { $Testes } else { $null }); SoConferir = $SoConferir; ComCodigo = $ComCodigo
        Autonomia = $(if ($ComAutonomia) { "$Autonomia".Trim().ToLowerInvariant() } else { 'ligada' }); AutonomiaLida = $Autonomia
        Tester = $(if ($ComTester) { "$Tester".Trim().ToLowerInvariant() } else { 'ligado' }); TesterLido = $Tester
        Revisor = $(if ($ComRevisor) { "$Revisor".Trim().ToLowerInvariant() } else { 'ligado' }); RevisorLido = $Revisor
        Fila = $(if ($ComFila) { "$Fila".Trim().ToLowerInvariant() } else { 'ligada' }); FilaLida = $Fila
    }
}

if ($MyInvocation.InvocationName -ne '.') {
    $codificacaoAntes = [Console]::OutputEncoding
    try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }
    $doProjeto = @('Projeto', 'Nome', 'Servidor', 'Prefixo', 'Regra', 'Testes', 'ComCodigo', 'Autonomia', 'Tester', 'Revisor', 'Fila' | Where-Object { $PSBoundParameters.ContainsKey($_) })
    try {
        if ($doProjeto.Count -gt 0) {
            Invoke-InstalacaoProjeto (New-ValoresDoProjeto $Projeto $Nome $Servidor $Prefixo $Regra $Testes `
                $PSBoundParameters.ContainsKey('Testes') $SoConferir.IsPresent $ComCodigo.IsPresent `
                $Autonomia $PSBoundParameters.ContainsKey('Autonomia') $Tester $PSBoundParameters.ContainsKey('Tester') `
                $Revisor $PSBoundParameters.ContainsKey('Revisor') $Fila $PSBoundParameters.ContainsKey('Fila'))
        } else { Invoke-Instalacao -SoConferir:$SoConferir }
    }
    finally { try { [Console]::OutputEncoding = $codificacaoAntes } catch { } }
    exit $script:CodigoSaida
}
