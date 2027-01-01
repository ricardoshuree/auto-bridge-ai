# firewall_falso.ps1 · troca, nos testes, as funções do firewall.ps1 que tocam o Windows (AUTO_BRIDGE_FIREWALL_FALSO).
# O estado fica no JSON de AUTO_BRIDGE_FIREWALL_ESTADO: admin, exe, caminho_real, regras, rede, recusar e chamadas.
# Nenhum teste muda o firewall nem abre a janela de administrador.

function Read-Falso { return ([IO.File]::ReadAllText($env:AUTO_BRIDGE_FIREWALL_ESTADO, [Text.Encoding]::UTF8) | ConvertFrom-Json) }
function Save-Falso($E) { [IO.File]::WriteAllText($env:AUTO_BRIDGE_FIREWALL_ESTADO, ($E | ConvertTo-Json -Depth 6), (New-Object Text.UTF8Encoding($false))) }
function Add-Chamada([string]$T) { $e = Read-Falso; $e.chamadas = @(@($e.chamadas) | Where-Object { $_ }) + @($T); Save-Falso $e }

function Test-Administrador { if ($env:AUTO_BRIDGE_FIREWALL_ELEVADO -eq '1') { return $true } return [bool](Read-Falso).admin }
function Get-CaminhoDoProcesso([int]$Id) { $e = Read-Falso; if ($e.exe) { return "$($e.exe)" } return '' }
function Get-CaminhosDoPrograma([string]$Exe) { $e = Read-Falso; $l = @(); if ($Exe) { $l += $Exe }; if ($e.caminho_real) { $l += "$($e.caminho_real)" }; return $l }
function Get-Regras {
    foreach ($r in @((Read-Falso).regras)) {
        if (-not $r) { continue }
        [pscustomobject]@{ Nome = "$($r.Nome)"; Ligada = [bool]$r.Ligada; Entrada = [bool]$r.Entrada; Permite = [bool]$r.Permite; Protocolo = [int]$r.Protocolo
            Portas = "$($r.Portas)"; Programa = "$($r.Programa)"; Servico = "$($r.Servico)"; Perfis = [int]$r.Perfis }
    }
}
function Add-RegraDaPorta([string]$Nome, [int]$P) {
    $e = Read-Falso
    $e.regras = @(@($e.regras) | Where-Object { $_ }) + @([pscustomobject]@{ Nome = $Nome; Ligada = $true; Entrada = $true; Permite = $true; Protocolo = 6; Portas = "$P"; Programa = ''; Servico = ''; Perfis = 2 })
    Save-Falso $e; Add-Chamada "criou $Nome"
}
function Set-RegraLigada($Regra, [bool]$Ligada) {
    $e = Read-Falso; $n = 0
    foreach ($r in @($e.regras)) {
        if ($r -and "$($r.Nome)" -ceq $Regra.Nome -and "$($r.Programa)" -ieq $Regra.Programa -and [int]$r.Protocolo -eq [int]$Regra.Protocolo -and
            ($null -eq $Regra.Perfis -or [int]$r.Perfis -eq [int]$Regra.Perfis) -and [bool]$r.Permite -eq [bool]$Regra.Permite -and [bool]$r.Ligada -ne $Ligada) { $r.Ligada = $Ligada; $n++ }
    }
    Save-Falso $e; Add-Chamada "$(if ($Ligada) { 'ligou' } else { 'desligou' }) $($Regra.Nome) $($Regra.Protocolo)"
    return $n
}
function Set-RegraDaPortaLigada([string]$Nome) { $e = Read-Falso; foreach ($r in @($e.regras)) { if ($r -and "$($r.Nome)" -ceq $Nome) { $r.Ligada = $true } }; Save-Falso $e }
function Remove-RegraDaPorta([string]$Nome) { $e = Read-Falso; $e.regras = @(@($e.regras) | Where-Object { $_ -and "$($_.Nome)" -cne $Nome }); Save-Falso $e; Add-Chamada "apagou $Nome" }
function Get-RedeAtual { $e = Read-Falso; if (-not $e.rede) { return $null }; return @{ Indice = [int]$e.rede.Indice; Categoria = [int]$e.rede.Categoria; Nome = "$($e.rede.Nome)" } }
function Set-RedePrivada([int]$Indice) { $e = Read-Falso; $e.rede.Categoria = 1; Save-Falso $e; Add-Chamada "rede $Indice privada" }
function Invoke-ComoAdministrador([string[]]$Argumentos) {
    Add-Chamada ("janela " + (($Argumentos | ForEach-Object { $_.Trim('"') }) -join ' '))
    # como o Start-Process do Windows PowerShell 5.1: a recusa na janela e o erro ao abrir chegam como um
    # InvalidOperationException só com a mensagem, sem nada dentro, com o texto que o Windows dá ao erro (no idioma
    # deste computador). recusar_forma "dentro": a outra forma, com o Win32Exception 1223 dentro.
    $f = Read-Falso
    if ($f.recusar) {
        if ("$($f.recusar_forma)" -eq 'dentro') { throw [InvalidOperationException]::new('cancelado', [ComponentModel.Win32Exception]::new(1223)) }
        throw [InvalidOperationException]::new("Esse comando não pode ser executado devido ao erro: $(([ComponentModel.Win32Exception]::new(1223)).Message).")
    }
    if ($f.erro_janela) { throw [InvalidOperationException]::new("Esse comando não pode ser executado devido ao erro: $($f.erro_janela).") }
    $a = @($Argumentos | ForEach-Object { $_.Trim('"') })
    $env:AUTO_BRIDGE_FIREWALL_ELEVADO = '1'
    try { & powershell.exe @a | Out-Null; return [int]$LASTEXITCODE } finally { Remove-Item Env:\AUTO_BRIDGE_FIREWALL_ELEVADO -ErrorAction SilentlyContinue }
}
