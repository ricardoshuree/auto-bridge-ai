# firewall.ps1 · o caminho único para o observa abrir nos outros aparelhos: lê e libera o firewall do Windows
#
# Quem chama: o start.ps1 (start e restart à mão), o observa (aba Configurações: ao salvar a rede ligada e no botão
# Liberar) e o uninstall.ps1 (desfazer). Nada vem da página: a porta e o processo são os do observa, a pasta é a dos
# dados locais do auto-bridge neste computador.
#
#   ler              só lê: a porta está liberada para a rede de agora? {"situacao": liberado | fechado |
#                    python_bloqueado | rede_publica | rede_dominio | nao_li, ...} numa linha JSON. Sem administrador.
#   liberar          com administrador: a regra de entrada TCP da porta, no perfil privado ("observa auto-bridge
#                    <porta>"; sem duplicar), e desliga (não apaga) as regras que BLOQUEIAM o programa exato do processo
#                    do observa no perfil privado, guardando quais foram; com -Privada, marca antes a rede de agora como
#                    privada (só no clique do botão). Grava o que fez em <pasta>\firewall-<porta>.json.
#   desfazer         com administrador: para cada registro deste projeto (-Raiz), apaga a regra que o auto-bridge criou e
#                    religa as que ele desligou (a que outro projeto ainda usa passa para o registro dele, ligada não).
#   pedir-liberar    abre a janela de administrador do Windows com "liberar" e espera (uma janela só); recusado: 1223
#                    (só o cancelamento na janela; outro erro ao abrir a janela é falha, 1, com o motivo no resultado).
#   pedir-desfazer   o mesmo, com "desfazer".
#
# O resultado de liberar e desfazer vai também para <pasta>\firewall-resultado.json (quem pediu não vê a janela).
# Tudo por propriedade (Direction, Action, Profiles, Protocol, NetworkCategory), nunca pelo texto: o Windows em
# português e em inglês escreve nomes diferentes. Nos testes, AUTO_BRIDGE_FIREWALL_FALSO aponta um .ps1 que troca as
# funções do firewall e da janela de administrador: nenhum teste muda o firewall nem abre a janela.
# Roda no Windows PowerShell 5.1 (UTF-8 com BOM e CRLF). Saída: 0 feito; 1 falhou (o motivo no resultado); 2 uso;
# 1223 recusado na janela do Windows.
param(
    [Parameter(Position = 0)][string]$Acao = '',
    [int]$Porta = 0,
    [int]$Processo = 0,
    [string]$Raiz = '',
    [string]$Pasta = '',
    [switch]$Privada
)

$ErrorActionPreference = 'Stop'
$Uso = 'uso: firewall.ps1 ler|liberar|desfazer|pedir-liberar|pedir-desfazer -Porta <n> -Processo <pid> -Raiz <pasta do auto-bridge> -Pasta <dados locais> [-Privada]'
$Recusado = 1223
$PerfilPrivado = 2      # Profiles: 1 domínio, 2 privado, 4 público
$Tcp = 6; $QualquerProtocolo = 256

function Write-Linha([string]$Texto) { [Console]::Out.WriteLine($Texto) }
$codificacaoAntes = [Console]::OutputEncoding
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }
function Exit-Com([int]$Codigo, [string]$Texto) {
    if ($Texto) { Write-Linha $Texto }
    try { [Console]::OutputEncoding = $codificacaoAntes } catch { }
    exit $Codigo
}

function Get-NomeDaRegra([int]$P) { return "observa auto-bridge $P" }
function Get-PastaLocal { if ($Pasta) { return $Pasta } return (Join-Path $env:LOCALAPPDATA 'auto-bridge') }

# ── O firewall e a rede (as únicas funções que tocam o Windows; os testes trocam todas) ────────────
function Test-Administrador {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    return ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Get-CaminhoDoProcesso([int]$Id) {
    try { return "$((Get-Process -Id $Id -ErrorAction Stop).Path)" } catch { return '' }
}

function Get-CaminhosDoPrograma([string]$Exe) {
    # o caminho do processo e o real: o uv roda o Python por uma junção (cpython-3.14-...), e a regra que o Windows cria
    # ao perguntar leva o caminho de verdade (cpython-3.14.3-...)
    if (-not $Exe) { return @() }
    $lista = @($Exe)
    try {
        $partes = $Exe.Split('\'); $atual = $partes[0] + '\'
        for ($i = 1; $i -lt $partes.Count; $i++) {
            $atual = Join-Path $atual $partes[$i]
            $it = Get-Item -LiteralPath $atual -Force -ErrorAction Stop
            if ($it.LinkType -and $it.Target) {
                $t = "$(@($it.Target)[0])"
                if (-not [IO.Path]::IsPathRooted($t)) { $t = Join-Path (Split-Path $atual -Parent) $t }
                $atual = $t
            }
        }
        if ($atual -ine $Exe) { $lista += $atual }
    } catch { }
    return $lista
}

function Get-Regras {
    # pelo objeto COM do firewall (HNetCfg.FwPolicy2): menos de um segundo e sem administrador
    foreach ($r in (New-Object -ComObject HNetCfg.FwPolicy2).Rules) {
        [pscustomobject]@{ Nome = "$($r.Name)"; Ligada = [bool]$r.Enabled; Entrada = ($r.Direction -eq 1); Permite = ($r.Action -eq 1)
            Protocolo = [int]$r.Protocol; Portas = "$($r.LocalPorts)"; Programa = "$($r.ApplicationName)"; Servico = "$($r.ServiceName)"; Perfis = [int]$r.Profiles }
    }
}

function Add-RegraDaPorta([string]$Nome, [int]$P) {
    $r = New-Object -ComObject HNetCfg.FWRule
    $r.Name = $Nome; $r.Description = 'auto-bridge: o observa aberto nos outros aparelhos da rede privada'
    $r.Protocol = $Tcp; $r.LocalPorts = "$P"; $r.Direction = 1; $r.Action = 1; $r.Profiles = $PerfilPrivado; $r.Enabled = $true
    (New-Object -ComObject HNetCfg.FwPolicy2).Rules.Add($r)
}

function Set-RegraLigada($Regra, [bool]$Ligada) {
    # a mesma regra pelas propriedades (nome, programa, protocolo, perfis, ação e direção); devolve quantas mudaram.
    # Os perfis contam: uma regra de mesmo nome só do perfil público não é desligada junto. Sem perfis (registro antigo), não compara.
    $n = 0
    foreach ($r in (New-Object -ComObject HNetCfg.FwPolicy2).Rules) {
        if ("$($r.Name)" -ceq $Regra.Nome -and "$($r.ApplicationName)" -ieq $Regra.Programa -and [int]$r.Protocol -eq [int]$Regra.Protocolo -and
            ($null -eq $Regra.Perfis -or [int]$r.Profiles -eq [int]$Regra.Perfis) -and
            ($r.Action -eq 1) -eq [bool]$Regra.Permite -and $r.Direction -eq 1 -and [bool]$r.Enabled -ne $Ligada) { $r.Enabled = $Ligada; $n++ }
    }
    return $n
}

function Set-RegraDaPortaLigada([string]$Nome) {
    foreach ($r in (New-Object -ComObject HNetCfg.FwPolicy2).Rules) { if ("$($r.Name)" -ceq $Nome -and -not $r.Enabled) { $r.Enabled = $true } }
}

function Remove-RegraDaPorta([string]$Nome) {
    $pol = New-Object -ComObject HNetCfg.FwPolicy2
    for ($i = 0; $i -lt 20; $i++) {
        if (-not @($pol.Rules | Where-Object { "$($_.Name)" -ceq $Nome }).Count) { return }
        $pol.Rules.Remove($Nome)
    }
}

function Get-RedeAtual {
    # a rede da rota padrão: o índice, a categoria (0 pública, 1 privada, 2 domínio) e o nome; sem rede, $null
    try {
        $cfg = Get-NetIPConfiguration -ErrorAction Stop | Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq 'Up' } | Select-Object -First 1
        if (-not $cfg) { return $null }
        $p = Get-NetConnectionProfile -InterfaceIndex $cfg.InterfaceIndex -ErrorAction Stop | Select-Object -First 1
        return @{ Indice = [int]$cfg.InterfaceIndex; Categoria = [int]$p.NetworkCategory; Nome = "$($p.Name)" }
    } catch { return $null }
}

function Set-RedePrivada([int]$Indice) { Set-NetConnectionProfile -InterfaceIndex $Indice -NetworkCategory Private -ErrorAction Stop }

function Invoke-ComoAdministrador([string[]]$Argumentos) {
    # uma janela de administrador do Windows, esperando; recusada, o Windows levanta o erro 1223 (o Invoke-Pedir separa
    # a recusa dos outros erros)
    $p = Start-Process -FilePath 'powershell.exe' -Verb RunAs -PassThru -Wait -WindowStyle Hidden -ArgumentList $Argumentos
    return [int]$p.ExitCode
}

if ($env:AUTO_BRIDGE_FIREWALL_FALSO) { . $env:AUTO_BRIDGE_FIREWALL_FALSO }

# ── As contas (só propriedades) ─────────────────────────────────────────────────────────────────
function Test-PortaNaRegra([string]$Portas, [int]$P) {
    if (-not $Portas.Trim()) { return $true }  # sem porta escrita: todas
    foreach ($x in ($Portas -split ',')) {
        $x = $x.Trim()
        if ($x -eq '*' -or $x -eq "$P") { return $true }
        if ($x -match '^(\d+)-(\d+)$' -and [int]$Matches[1] -le $P -and $P -le [int]$Matches[2]) { return $true }
    }
    return $false
}

function Get-BitDaRede($Rede) {
    if (-not $Rede) { return $PerfilPrivado }
    switch ([int]$Rede.Categoria) { 0 { return 4 } 2 { return 1 } default { return $PerfilPrivado } }
}

function Get-Bloqueios($Regras, $Caminhos, [int]$Bit) {
    if (-not @($Caminhos).Count) { return @() }
    return @($Regras | Where-Object { $_.Entrada -and $_.Ligada -and -not $_.Permite -and $_.Programa -and ($_.Programa -in $Caminhos) -and
            ($_.Protocolo -eq $Tcp -or $_.Protocolo -eq $QualquerProtocolo) -and ($_.Perfis -band $Bit) })
}

function Get-Leitura {
    $exe = Get-CaminhoDoProcesso $Processo
    $caminhos = @(Get-CaminhosDoPrograma $exe)
    $rede = Get-RedeAtual
    $bit = Get-BitDaRede $rede
    $regras = @(Get-Regras)
    $entrada = @($regras | Where-Object { $_.Entrada -and $_.Ligada -and $_.Permite })
    # a regra da porta vale para qualquer programa só sem programa e sem serviço (a de um programa com a porta * libera só ele)
    $porPorta = @($entrada | Where-Object { -not $_.Programa -and (-not $_.Servico -or $_.Servico -eq '*') -and ($_.Protocolo -eq $Tcp -or $_.Protocolo -eq $QualquerProtocolo) -and
            (Test-PortaNaRegra $_.Portas $Porta) -and ($_.Perfis -band $bit) })
    # a do programa só conta com o protocolo e a porta certos (uma regra só UDP, ou só de outra porta, não abre o observa)
    $porPrograma = @(if ($exe) { $entrada | Where-Object { $_.Programa -and ($_.Programa -in $caminhos) -and ($_.Protocolo -eq $Tcp -or $_.Protocolo -eq $QualquerProtocolo) -and
                (Test-PortaNaRegra $_.Portas $Porta) -and ($_.Perfis -band $bit) } })
    $bloqueios = @(Get-Bloqueios $regras $caminhos $bit)
    $categoria = if (-not $rede) { $null } else { @{ 0 = 'publica'; 1 = 'privada'; 2 = 'dominio' }[[int]$rede.Categoria] }
    # a rede de empresa (domínio): a regra do auto-bridge vale só no perfil privado; nada é pedido sozinho, nem no start
    $situacao = if (($porPorta.Count -or $porPrograma.Count) -and -not $bloqueios.Count) { 'liberado' }
    elseif ($categoria -eq 'publica') { 'rede_publica' }
    elseif ($categoria -eq 'dominio') { 'rede_dominio' }
    elseif ($bloqueios.Count) { 'python_bloqueado' }
    else { 'fechado' }
    return [ordered]@{ situacao = $situacao; porta = $Porta; por = $(if ($porPorta.Count) { 'porta' } elseif ($porPrograma.Count) { 'programa' } else { $null })
        programa = $(if ($exe) { $exe } else { $null }); bloqueios = $bloqueios.Count; rede = $categoria
        nome_da_rede = $(if ($rede) { $rede.Nome } else { $null }); regra = (Get-NomeDaRegra $Porta) }
}

# ── Os registros (o que o auto-bridge fez neste computador, um por porta) ─────────────────────────
function Get-ArquivoDoRegistro([int]$P) { return (Join-Path (Get-PastaLocal) "firewall-$P.json") }
function Get-ArquivoDoResultado { return (Join-Path (Get-PastaLocal) 'firewall-resultado.json') }

function Read-Json([string]$Arquivo) {
    try { return ([IO.File]::ReadAllText($Arquivo, [Text.Encoding]::UTF8) | ConvertFrom-Json) } catch { return $null }
}

function Write-Json([string]$Arquivo, $Dados) {
    New-Item -ItemType Directory -Force (Split-Path $Arquivo -Parent) | Out-Null
    [IO.File]::WriteAllText($Arquivo, ($Dados | ConvertTo-Json -Depth 5 -Compress), (New-Object Text.UTF8Encoding($false)))
}

function Write-Resultado([string]$Feito, [int]$Codigo, [string]$Motivo, $Extra) {
    # nunca para o script: sem o resultado, quem pediu diz que não leu
    try {
        $d = [ordered]@{ acao = $Feito; porta = $Porta; hora = (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz'); codigo = $Codigo
            motivo = $(if ($Motivo) { $Motivo } else { $null }) }
        if ($Extra) { foreach ($k in $Extra.Keys) { $d[$k] = $Extra[$k] } }
        Write-Json (Get-ArquivoDoResultado) $d
    } catch { }
}

function Get-MesmaPasta([string]$A, [string]$B) {
    try { return ([IO.Path]::GetFullPath($A).TrimEnd('\') -ieq [IO.Path]::GetFullPath($B).TrimEnd('\')) } catch { return $false }
}

# ── Liberar ───────────────────────────────────────────────────────────────────────────────────
function Invoke-Liberar {
    if (-not (Test-Administrador)) { Write-Resultado 'liberar' 1 'sem administrador: nada foi mudado' $null; return 1 }
    $exe = Get-CaminhoDoProcesso $Processo
    if (-not $exe) { Write-Resultado 'liberar' 1 "não achei o programa do observa (processo $Processo): nada foi mudado" $null; return 1 }
    $marcou = $false
    try {
        if ($Privada) {
            $rede = Get-RedeAtual
            if ($rede -and [int]$rede.Categoria -eq 0) { Set-RedePrivada $rede.Indice; $marcou = $true }
        }
        $nome = Get-NomeDaRegra $Porta
        $arq = Get-ArquivoDoRegistro $Porta
        $antes = Read-Json $arq
        $desligadas = New-Object System.Collections.ArrayList
        if ($antes -and $antes.desligadas) { foreach ($x in @($antes.desligadas)) { [void]$desligadas.Add($x) } }
        $regras = @(Get-Regras)
        $existe = @($regras | Where-Object { $_.Nome -ceq $nome -and $_.Entrada -and $_.Permite })
        $criada = [bool]($antes -and $antes.criada)
        if ($existe.Count) { Set-RegraDaPortaLigada $nome } else { Add-RegraDaPorta $nome $Porta; $criada = $true }
        # o registro antes de mudar as do Python: parado no meio, o desfazer alcança o que pode ter mudado
        $bloqueios = @(Get-Bloqueios $regras @(Get-CaminhosDoPrograma $exe) $PerfilPrivado)
        # o perfil conta, como no desligar: duas regras de mesmo nome, programa e protocolo e perfis diferentes são
        # anotadas as duas. A anotação antiga sem perfis já cobre todas (o desfazer dela não compara o perfil).
        foreach ($b in $bloqueios) {
            if (-not @($desligadas | Where-Object { $_.nome -ceq $b.Nome -and $_.programa -ieq $b.Programa -and [int]$_.protocolo -eq $b.Protocolo -and
                        ($null -eq $_.perfis -or [int]$_.perfis -eq [int]$b.Perfis) }).Count) {
                [void]$desligadas.Add([ordered]@{ nome = $b.Nome; programa = $b.Programa; protocolo = $b.Protocolo; perfis = $b.Perfis })
            }
        }
        $registro = [ordered]@{ porta = $Porta; raiz = $Raiz; regra = $nome; criada = $criada; programa = $exe; caminhos = @(Get-CaminhosDoPrograma $exe)
            desligadas = @($desligadas)
            hora = (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz') }
        Write-Json $arq $registro
        foreach ($b in $bloqueios) { [void](Set-RegraLigada ([pscustomobject]@{ Nome = $b.Nome; Programa = $b.Programa; Protocolo = $b.Protocolo; Perfis = $b.Perfis; Permite = $false }) $false) }
        Remove-Item -LiteralPath (Join-Path (Get-PastaLocal) "firewall-$Porta-recusado.json") -Force -ErrorAction SilentlyContinue
        Write-Resultado 'liberar' 0 $null @{ criada = (-not $existe.Count); ja_havia = [bool]$existe.Count; desligadas = $bloqueios.Count; privada = $marcou; programa = $exe }
        Write-Linha "liberado: regra '$nome' $(if ($existe.Count) { 'já havia' } else { 'criada' }) (perfil privado); $($bloqueios.Count) regra(s) que bloqueavam $exe desligada(s)$(if ($marcou) { '; a rede de agora marcada como privada' })."
        return 0
    } catch {
        Write-Resultado 'liberar' 1 "o Windows recusou: $($_.Exception.Message)" @{ privada = $marcou }
        return 1
    }
}

# ── Desfazer ──────────────────────────────────────────────────────────────────────────────────
function Invoke-Desfazer {
    $pasta = Get-PastaLocal
    $todos = @(if (Test-Path -LiteralPath $pasta) { Get-ChildItem -LiteralPath $pasta -Filter 'firewall-*.json' | Where-Object { $_.Name -match '^firewall-\d+\.json$' } })
    $meus = @(); $outros = @()
    foreach ($f in $todos) {
        $d = Read-Json $f.FullName
        if (-not $d) { continue }
        if (Get-MesmaPasta "$($d.raiz)" $Raiz) { $meus += , @($f, $d) } else { $outros += , @($f, $d) }
    }
    if (-not $meus.Count) { Write-Resultado 'desfazer' 0 'nada a desfazer: o auto-bridge desta pasta não mexeu no firewall deste computador' @{ regras = 0; religadas = 0 }; Write-Linha 'nada a desfazer no firewall.'; return 0 }
    if (-not (Test-Administrador)) { Write-Resultado 'desfazer' 1 'sem administrador: nada foi mudado' $null; return 1 }
    $apagadas = 0; $religadas = 0; $passadas = 0
    try {
        foreach ($m in $meus) {
            $f, $d = $m
            if ($d.criada) { Remove-RegraDaPorta "$($d.regra)"; $apagadas++ }
            foreach ($x in @($d.desligadas)) {
                if (-not $x) { continue }
                $dono = $outros | Where-Object { "$($x.programa)" -in @(@($_[1].caminhos) + @("$($_[1].programa)")) } | Select-Object -First 1
                if ($dono) {
                    # outro projeto ainda abre pela rede com o mesmo Python: a regra fica desligada e passa para o registro dele
                    $od = $dono[1]
                    $lista = @(@($od.desligadas) | Where-Object { $_ }) + @($x)
                    $od | Add-Member -NotePropertyName desligadas -NotePropertyValue $lista -Force
                    Write-Json $dono[0].FullName $od
                    $passadas++
                } else {
                    $perfis = if ($null -ne $x.perfis) { [int]$x.perfis } else { $null }
                    [void](Set-RegraLigada ([pscustomobject]@{ Nome = "$($x.nome)"; Programa = "$($x.programa)"; Protocolo = [int]$x.protocolo; Perfis = $perfis; Permite = $false }) $true)
                    $religadas++
                }
            }
            Remove-Item -LiteralPath $f.FullName -Force
        }
    } catch {
        Write-Resultado 'desfazer' 1 "o Windows recusou: $($_.Exception.Message)" @{ regras = $apagadas; religadas = $religadas; passadas = $passadas }
        return 1
    }
    Write-Resultado 'desfazer' 0 $null @{ regras = $apagadas; religadas = $religadas; passadas = $passadas }
    Write-Linha "desfeito: $apagadas regra(s) do auto-bridge apagada(s); $religadas regra(s) do Python religada(s)$(if ($passadas) { "; $passadas seguem desligadas porque outro projeto usa o mesmo Python" })."
    return 0
}

# ── Pedir (a janela de administrador) ─────────────────────────────────────────────────────────
function Test-Cancelado($Erro) {
    # o Start-Process -Verb RunAs cancelado na janela: um Win32Exception com o código 1223, às vezes dentro de outro erro.
    # No Windows PowerShell 5.1 o Start-Process levanta um InvalidOperationException só com a mensagem, sem nada dentro
    # ("Esse comando não pode ser executado devido ao erro: <texto do Windows>."): aí vale o texto que o próprio
    # Windows dá ao erro 1223, no idioma deste computador.
    $texto = "$(([ComponentModel.Win32Exception]::new($Recusado)).Message)".Trim().TrimEnd('.')
    for ($e = $Erro; $e; $e = $e.InnerException) {
        if ($e -is [ComponentModel.Win32Exception] -and $e.NativeErrorCode -eq $Recusado) { return $true }
        if ($texto -and "$($e.Message)".IndexOf($texto, [StringComparison]::OrdinalIgnoreCase) -ge 0) { return $true }
    }
    return $false
}

function Invoke-Pedir([string]$Real) {
    $a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"", $Real, '-Porta', "$Porta", '-Processo', "$Processo",
        '-Raiz', "`"$Raiz`"", '-Pasta', "`"$(Get-PastaLocal)`"")
    if ($Privada) { $a += '-Privada' }
    try { $c = Invoke-ComoAdministrador $a }
    catch {
        # só o cancelamento na janela (erro 1223 do Windows) é recusa; outro erro é falha, com o motivo, e não fica guardado
        if (Test-Cancelado $_.Exception) { $c = $Recusado }
        else {
            $motivo = "a janela de administrador do Windows não abriu: $($_.Exception.Message)"
            Write-Resultado $Real 1 $motivo $null
            Write-Linha "$motivo. Nada mudou."
            return 1
        }
    }
    if ($c -eq $Recusado) {
        if ($Real -eq 'liberar' -and $Porta) {
            try { Write-Json (Join-Path (Get-PastaLocal) "firewall-$Porta-recusado.json") @{ hora = (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz') } } catch { }
        }
        Write-Linha 'recusado na janela do Windows: nada mudou.'
    }
    return $c
}

# ── Rodar ─────────────────────────────────────────────────────────────────────────────────────
$acao = $Acao.ToLower()
if ($acao -notin @('ler', 'liberar', 'desfazer', 'pedir-liberar', 'pedir-desfazer')) { Exit-Com 2 "ação desconhecida: '$Acao'`n$Uso" }
if ($acao -in @('ler', 'liberar', 'pedir-liberar') -and ($Porta -lt 1 -or $Porta -gt 65535)) { Exit-Com 2 "porta inválida: $Porta`n$Uso" }
if ($acao -in @('liberar', 'pedir-liberar') -and $Processo -lt 1) { Exit-Com 2 "processo inválido: $Processo`n$Uso" }
if ($acao -in @('liberar', 'desfazer', 'pedir-liberar', 'pedir-desfazer') -and -not $Raiz) { Exit-Com 2 "falta -Raiz`n$Uso" }
$codigo = switch ($acao) {
    'ler' {
        try { Write-Linha ((Get-Leitura) | ConvertTo-Json -Compress); 0 }
        catch { Write-Linha ([ordered]@{ situacao = 'nao_li'; porta = $Porta; motivo = "$($_.Exception.Message)" } | ConvertTo-Json -Compress); 1 }
    }
    'liberar' { Invoke-Liberar }
    'desfazer' { Invoke-Desfazer }
    'pedir-liberar' { Invoke-Pedir 'liberar' }
    'pedir-desfazer' { Invoke-Pedir 'desfazer' }
}
Exit-Com ([int]$codigo) ''
