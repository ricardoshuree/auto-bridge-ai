# start.ps1 · sobe, para e mostra o observa deste projeto
#
# Uso, na raiz do auto-bridge (no modelo ou na subpasta auto-bridge do projeto):
#     powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 [start|stop|restart|status|logs] [--rede] [--sem-navegador] [-n <linhas>]
# Sem comando = start. Aceita também -Rede e -SemNavegador. Opção desconhecida → erro com o uso, sem fazer nada.
#
#   start    sobe o observa em segundo plano, sem janela (continua no ar com o terminal ou o Claude Desktop
#            fechados), e só diz que subiu depois de o /api/saude responder; se não subir, mostra o fim do log.
#            Já no ar: não sobe outro; mostra os endereços (com a rede só no bridge.yaml e o observa no ar sem ela,
#            avisa que falta reiniciar e segue; com --rede, recusa com 1). Abre o navegador só se a página não pediu dados
#            desta máquina nos últimos 90 s (pagina_vista_ha_s do /api/saude) e sem --sem-navegador.
#   stop     encerra só o pid que o /api/saude devolveu, com app "observa" e o observa.py desta pasta.
#   restart  stop e start (lê de novo o execucao.rede_observa; restart --rede aceita a rede só nesta subida).
#   status   no ar ou parado, com o pid, os endereços (com a rede, se está acessível, só lendo), a última visita da
#            página e a opção guardada da rede.
#   logs     o fim de tools-bridge\observa\.observa.log (-n linhas; padrão 40). O log é deste script.
#
# Porta: execucao.porta_observa do bridge.yaml; null ou ausente → 8701. Porta com outro programa ou com o
# observa de outro projeto → erro com o dono da porta e o que fazer; nunca encerra nada que não seja o
# observa deste projeto. Rede: execucao.rede_observa do bridge.yaml (true ou false; ausente ou null, false; outro
# valor, false com aviso), a opção que a aba Configurações do observa grava; --rede liga só nesta subida, sem mudar
# o arquivo. Com a rede: mostra os endereços e se está acessível pela rede (o firewall, pelo tools-bridge\observa\
# firewall.ps1); com a porta fechada, no start ou no restart à mão, pede a liberação numa janela de administrador do
# Windows (a regra da porta no perfil privado); numa entrega da ponte, nunca pede (fica o botão Liberar do observa).
# Roda no Windows PowerShell 5.1 (salvo em UTF-8 com BOM e CRLF). Saída: 0 feito; 1 recusado ou falhou; 2 uso.

$ErrorActionPreference = 'Stop'
$Raiz = $PSScriptRoot
$Yaml = Join-Path $Raiz 'bridge.yaml'
$Python = Join-Path $Raiz 'tools-bridge\.venv\Scripts\python.exe'
$Observa = Join-Path $Raiz 'tools-bridge\observa\observa.py'
$Log = Join-Path $Raiz 'tools-bridge\observa\.observa.log'
$Firewall = Join-Path $Raiz 'tools-bridge\observa\firewall.ps1'
$PortaPadrao = 8701
$EsperaSubirS = 10
$PaginaVistaS = 90
$Uso = 'uso: .\start.ps1 [start|stop|restart|status|logs] [--rede] [--sem-navegador] [-n <linhas>]'

# Direto no console (nunca no retorno de uma função, que $x = f() engoliria), na codificação UTF-8 ligada abaixo
function Write-Linha([string]$Texto) { [Console]::Out.WriteLine($Texto) }

function Exit-Com([int]$Codigo, [string]$Texto) {
    if ($Texto) { Write-Linha $Texto }
    try { [Console]::OutputEncoding = $codificacaoAntes } catch { }
    exit $Codigo
}

$codificacaoAntes = [Console]::OutputEncoding
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }

# ── Argumentos (no 5.1, "--rede" chega como texto solto em $args) ─────────────
$Comando = $null; $Rede = $false; $SemNavegador = $false; $Linhas = 40
$lista = @($args | ForEach-Object { "$_" })
$i = 0
while ($i -lt $lista.Count) {
    $a = $lista[$i]
    if ($a -in @('start', 'stop', 'restart', 'status', 'logs') -and -not $Comando) { $Comando = $a.ToLower() }
    elseif ($a -in @('--rede', '-Rede', '-rede')) { $Rede = $true }
    elseif ($a -in @('--sem-navegador', '-SemNavegador', '-semnavegador')) { $SemNavegador = $true }
    elseif ($a -in @('-n', '--n') -and ($i + 1) -lt $lista.Count -and $lista[$i + 1] -match '^\d{1,6}$' -and [int]$lista[$i + 1] -gt 0) {
        $Linhas = [int]$lista[$i + 1]; $i += 1
    }
    else {
        Write-Linha "ERRO  opção desconhecida ou incompleta: $a"
        Exit-Com 2 $Uso
    }
    $i += 1
}
if (-not $Comando) { $Comando = 'start' }

# ── Porta do bridge.yaml ────────────────────────────────────────────────────
function Read-PortaObserva {
    if (-not (Test-Path -LiteralPath $Yaml)) { Exit-Com 1 "ERRO  bridge.yaml não encontrado em $Raiz" }
    foreach ($linha in [IO.File]::ReadAllLines($Yaml, [Text.Encoding]::UTF8)) {
        if ($linha -match '^\s*porta_observa\s*:\s*([^#]*)') {
            $valor = $Matches[1].Trim().Trim('"').Trim("'")
            if ($valor -in @('', 'null', '~', 'Null', 'NULL')) { return $PortaPadrao }
            if ($valor -match '^\d{1,5}$' -and [int]$valor -gt 0 -and [int]$valor -lt 65536) { return [int]$valor }
            Exit-Com 1 "ERRO  execucao.porta_observa do bridge.yaml é '$valor': ponha um número de porta (ex.: 8701) ou null"
        }
    }
    return $PortaPadrao
}

# ── A rede guardada no bridge.yaml (execucao.rede_observa) ──────────────────
function Read-RedeObserva {
    # true → $true; false, null, vazio ou ausente → $false; outro valor → $false, com aviso.
    # Só vale dentro da seção execucao (recuado, abaixo de "execucao:"), como o ajustes.py lê: a chave em outra
    # seção ou no primeiro nível não conta.
    if (-not (Test-Path -LiteralPath $Yaml)) { return $false }
    $secao = ''
    foreach ($linha in [IO.File]::ReadAllLines($Yaml, [Text.Encoding]::UTF8)) {
        if ($linha -match '^([^\s#][^:]*):') { $secao = $Matches[1].Trim().Trim('"').Trim("'"); continue }
        if ($secao -ne 'execucao') { continue }
        if ($linha -match '^\s+rede_observa\s*:\s*([^#]*)') {
            $valor = $Matches[1].Trim()
            if ($valor -cin @('true', 'True', 'TRUE')) { return $true }
            if ($valor -cin @('false', 'False', 'FALSE', '', 'null', '~', 'Null', 'NULL')) { return $false }
            Write-Linha "AVISO  execucao.rede_observa do bridge.yaml é '$valor': vale false (só neste computador). Escreva true ou false."
            return $false
        }
    }
    return $false
}

# ── Quem está na porta ──────────────────────────────────────────────────────
function Get-Saude([int]$Porta) {
    # GET /api/saude sem proxy, 2 s no máximo; sem resposta do observa → $null
    try {
        $req = [Net.HttpWebRequest]::Create("http://127.0.0.1:$Porta/api/saude")
        $req.Proxy = $null; $req.Timeout = 2000; $req.ReadWriteTimeout = 2000
        $resp = $req.GetResponse()
        try {
            $leitor = New-Object IO.StreamReader($resp.GetResponseStream(), [Text.Encoding]::UTF8)
            $d = $leitor.ReadToEnd() | ConvertFrom-Json
        } finally { $resp.Close() }
        if ($d -and $d.app -eq 'observa' -and $d.pid) { return $d }
    } catch { }
    return $null
}

function Get-LinhaDeComando([int]$Id) {
    try { return "$((Get-CimInstance Win32_Process -Filter "ProcessId=$Id" -ErrorAction Stop).CommandLine)" } catch { return '' }
}

function Get-DonoDaPorta([int]$Porta) {
    $escuta = @(Get-NetTCPConnection -State Listen -LocalPort $Porta -ErrorAction SilentlyContinue)
    if ($escuta.Count -eq 0) { return $null }
    $id = $escuta[0].OwningProcess
    $p = Get-Process -Id $id -ErrorAction SilentlyContinue
    if ($p) { return "$($p.ProcessName) (pid $id)" } else { return "pid $id" }
}

function Get-Situacao([int]$Porta) {
    # livre | nosso (o observa deste projeto) | outro-observa | outro-programa
    $s = Get-Saude $Porta
    if ($s) {
        $cmd = Get-LinhaDeComando ([int]$s.pid)
        if ($cmd.ToLower().Contains($Observa.ToLower())) { return @{ Tipo = 'nosso'; Saude = $s } }
        $onde = if ($cmd -match '"?([^"]*observa\.py)') { $Matches[1] } else { 'pasta não identificada' }
        return @{ Tipo = 'outro-observa'; Saude = $s; Dono = "observa do projeto '$($s.projeto)' (pid $($s.pid), $onde)" }
    }
    $dono = Get-DonoDaPorta $Porta
    if ($dono) { return @{ Tipo = 'outro-programa'; Dono = $dono } }
    return @{ Tipo = 'livre' }
}

function Exit-PortaDeOutro($Sit, [int]$Porta) {
    Write-Linha "ERRO  porta $Porta ocupada por $($Sit.Dono). Nada foi encerrado."
    Exit-Com 1 "   → troque execucao.porta_observa no bridge.yaml deste projeto, ou feche você mesmo esse programa, e rode .\start.ps1 de novo"
}

# ── Endereços, firewall e navegador ─────────────────────────────────────────
function Get-IpDaRede {
    try {
        $cfg = Get-NetIPConfiguration -ErrorAction Stop | Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq 'Up' } | Select-Object -First 1
        if ($cfg) { return "$(@($cfg.IPv4Address)[0].IPAddress)" }
    } catch { }
    return $null
}

function Write-Enderecos($Saude, [int]$Porta) {
    Write-Linha "   neste computador: http://127.0.0.1:$Porta/"
    if ($Saude.rede) {
        # com a rede ligada, só duas coisas: o endereço (o IP, que abre em qualquer aparelho; sem IP, o nome) e se está
        # acessível (Write-Firewall), como na aba Configurações
        $ip = Get-IpDaRede
        if ($ip) { Write-Linha "   pela rede:        http://${ip}:$Porta/" } else { Write-Linha "   pela rede:        http://$($env:COMPUTERNAME):$Porta/ (sem rota padrão agora)" }
    }
}

# O firewall, pelo caminho único tools-bridge\observa\firewall.ps1 (o mesmo do observa e do uninstall.ps1): lê e,
# com a porta fechada, pede a liberação numa janela de administrador do Windows. Só quando alguém rodou o start ou o
# restart à mão: numa entrega da ponte ou na aba Upgrade (AUTO_BRIDGE_SEM_PEDIDO_ADMIN ou AUTO_BRIDGE_FORA_DO_GRUPO no
# ambiente), ninguém está ali para clicar, e a tela do observa mostra o botão Liberar. Recusado na janela: não pede de
# novo sozinho. Rede pública: só pelo botão da aba Configurações, que marca a rede como privada no mesmo clique. Rede de
# empresa (domínio): nada é pedido; a liberação do auto-bridge vale só na rede privada.
function Get-PastaLocal {
    if ($env:AUTO_BRIDGE_FIREWALL_PASTA) { return $env:AUTO_BRIDGE_FIREWALL_PASTA }
    return (Join-Path $env:LOCALAPPDATA 'auto-bridge')
}

function Invoke-FirewallPs1([string[]]$Argumentos) {
    $saida = @(& powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $Firewall @Argumentos 2>$null)
    return @{ Codigo = $LASTEXITCODE; Saida = $saida }
}

function Read-Firewall([int]$Porta, [int]$Id) {
    $r = Invoke-FirewallPs1 @('ler', '-Porta', "$Porta", '-Processo', "$Id", '-Pasta', (Get-PastaLocal))
    try { return (@($r.Saida | Where-Object { "$_".Trim() })[-1] | ConvertFrom-Json) } catch { return $null }
}

function Write-Firewall([int]$Porta, $Saude, [switch]$SoLer) {
    $f = Read-Firewall $Porta ([int]$Saude.pid)
    if (-not $f -or $f.situacao -eq 'nao_li') {
        Write-Linha "   acessível pela rede: não sei (não consegui ler o firewall do Windows$(if ($f -and $f.motivo) { ": $($f.motivo)" }))"
        return
    }
    if ($f.situacao -eq 'liberado') { Write-Linha '   acessível pela rede: sim'; return }
    $porque = switch ($f.situacao) {
        'rede_publica' { "o Windows marca esta rede$(if ($f.nome_da_rede) { " ($($f.nome_da_rede))" }) como pública" }
        'rede_dominio' { "o Windows marca esta rede$(if ($f.nome_da_rede) { " ($($f.nome_da_rede))" }) como de empresa (domínio)" }
        'python_bloqueado' { 'uma regra do firewall do Windows bloqueia o Python que roda o observa' }
        default { "o firewall do Windows fecha a porta $Porta" }
    }
    Write-Linha "   acessível pela rede: ainda não ($porque)"
    $botao = '   → para liberar: o botão "Liberar" no bloco Acesso pela rede, na aba Configurações do observa'
    if ($f.situacao -eq 'rede_publica') { Write-Linha '   → para liberar: o botão "Liberar e marcar esta rede como privada", na aba Configurações do observa'; return }
    if ($f.situacao -eq 'rede_dominio') { Write-Linha "   → a liberação do auto-bridge vale só na rede privada; nesta, quem libera a porta $Porta é quem cuida da rede"; return }
    if ($SoLer -or $env:AUTO_BRIDGE_SEM_PEDIDO_ADMIN -eq '1' -or $env:AUTO_BRIDGE_FORA_DO_GRUPO -eq '1') { Write-Linha $botao; return }
    if (Test-Path -LiteralPath (Join-Path (Get-PastaLocal) "firewall-$Porta-recusado.json")) {
        Write-Linha '   recusado antes na janela do Windows: não peço de novo sozinho.'
        Write-Linha $botao
        return
    }
    Write-Linha '   pedindo a liberação ao Windows: confirme na janela de administrador que vai abrir.'
    $r = Invoke-FirewallPs1 @('pedir-liberar', '-Porta', "$Porta", '-Processo', "$($Saude.pid)", '-Raiz', $Raiz, '-Pasta', (Get-PastaLocal))
    if ($r.Codigo -eq 1223) {
        Write-Linha '   recusado na janela do Windows: nada mudou. O observa segue no ar, só neste computador.'
        Write-Linha $botao
        return
    }
    $depois = Read-Firewall $Porta ([int]$Saude.pid)
    if ($depois -and $depois.situacao -eq 'liberado') {
        $ip = Get-IpDaRede
        Write-Linha "   acessível pela rede: sim (liberado agora)$(if ($ip) { "; no outro aparelho: http://${ip}:$Porta/" })"
        return
    }
    $motivo = ''
    try { $motivo = "$(([IO.File]::ReadAllText((Join-Path (Get-PastaLocal) 'firewall-resultado.json'), [Text.Encoding]::UTF8) | ConvertFrom-Json).motivo)" } catch { }
    Write-Linha "   acessível pela rede: ainda não (a liberação não terminou$(if ($motivo) { ": $motivo" }))"
    Write-Linha $botao
}

function Open-Pagina($Saude, [int]$Porta) {
    if ($SemNavegador) { Write-Linha '   navegador: não abri (--sem-navegador)'; return }
    $vista = $Saude.pagina_vista_ha_s
    if ($null -ne $vista -and [int]$vista -le $PaginaVistaS) {
        Write-Linha "   navegador: não abri (a página pediu dados há $vista s: já está aberta; a aba se destaca sozinha)"
        return
    }
    try {
        Start-Process "http://127.0.0.1:$Porta/" | Out-Null
        Write-Linha "   navegador: abri http://127.0.0.1:$Porta/"
    } catch { Write-Linha "   navegador: não consegui abrir ($($_.Exception.Message)); abra à mão http://127.0.0.1:$Porta/" }
}

function Write-Fim-Do-Log([int]$N) {
    if (-not (Test-Path -LiteralPath $Log)) { Write-Linha "   (sem log em $Log)"; return }
    Get-Content -LiteralPath $Log -Encoding UTF8 -Tail $N | ForEach-Object { Write-Linha "   | $_" }
}

# Só quando a ponte roda o start na entrega (AUTO_BRIDGE_FORA_DO_GRUPO=1, no ambiente dela): o observa nasce fora do
# grupo de processos do Claude Desktop, pelo Win32_Process.Create, com o ambiente deste processo inteiro e sem janela,
# o mesmo caminho do executor (tools-bridge\ponte\grupo.py). Medido em 30/12/2026: o Start-Process daqui deixaria o
# observa no grupo do Claude Desktop, que cai numa atualização. Falhou: devolve $null, avisa, e sobe como antes.
function Start-ForaDoGrupo([string]$LinhaDeComando) {
    try {
        $amb = [string[]]@([Environment]::GetEnvironmentVariables().GetEnumerator() | Where-Object { $_.Key -and "$($_.Key)" -notmatch '=' } |
            ForEach-Object { "$($_.Key)=$($_.Value)" })
        $si = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{
            ShowWindow = [uint16]0; CreateFlags = [uint32](0x08000000 -bor 0x200); EnvironmentVariables = $amb }
        # limite próprio (o mesmo da ponte, grupo.LIMITE_CIM_S): com o WMI travado, o start não espera o abrir_pagina
        # cortar; desiste, avisa e sobe do jeito antigo
        $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -ErrorAction Stop -OperationTimeoutSec 10 -Arguments @{
            CommandLine = $LinhaDeComando; CurrentDirectory = $Raiz; ProcessStartupInformation = $si }
        if ($r.ReturnValue -eq 0 -and $r.ProcessId -gt 0) { return [int]$r.ProcessId }
        $motivo = "o Windows recusou (código $($r.ReturnValue))"
    } catch { $motivo = "$($_.Exception.Message)" }
    Write-Linha "AVISO  o observa sobe do jeito antigo, dentro do grupo do Claude Desktop, e cai se ele se atualizar: o caminho novo não deu ($motivo)"
    return $null
}

# ── Comandos ────────────────────────────────────────────────────────────────
function Invoke-Start([int]$Porta) {
    $sit = Get-Situacao $Porta
    if ($sit.Tipo -eq 'outro-observa' -or $sit.Tipo -eq 'outro-programa') { Exit-PortaDeOutro $sit $Porta }
    if ($sit.Tipo -eq 'nosso') {
        $s = $sit.Saude
        if ($script:ComRede -and -not $s.rede) {
            # --rede escrito no comando: pediu a rede agora e não deu (recusado, 1). Só o bridge.yaml: é a opção salva
            # que ainda não valeu (salvou e não reiniciou); avisa e segue como "já está no ar", com a página (0),
            # porque a ponte roda o start em toda entrega e o 1 seria "não abriu".
            if ($Rede) {
                Write-Linha "O observa já está no ar sem a rede (pid $($s.pid), porta $Porta). Nada foi mudado."
                Exit-Com 1 '   → para aceitar a rede: .\start.ps1 restart --rede'
            }
            Write-Linha "AVISO  a rede está ligada no bridge.yaml (execucao.rede_observa), mas o observa está no ar sem ela (pid $($s.pid)): falta reiniciar. Vale ao reiniciar: .\start.ps1 restart"
        }
        Write-Linha "O observa já está no ar (pid $($s.pid), desde $("$($s.iniciado_em)".Substring(11, 5))): não subi outro."
        Write-Enderecos $s $Porta
        if ($s.rede) { Write-Firewall $Porta $s }
        Open-Pagina $s $Porta
        return
    }
    if (-not (Test-Path -LiteralPath $Python)) { Exit-Com 1 "ERRO  $Python não existe → na raiz do auto-bridge: uv sync --project tools-bridge" }
    $agora = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    $marca = if ($Rede) { ' · --rede' } elseif ($script:ComRede) { ' · rede (bridge.yaml)' } else { '' }
    [IO.File]::AppendAllText($Log, "── start.ps1 · $agora · porta $Porta$marca ──`r`n", (New-Object Text.UTF8Encoding $false))
    $py = @("`"$Python`"", "`"$Observa`"", '--bridge-yaml', "`"$Yaml`"", '--porta', "$Porta")
    if ($script:ComRede) { $py += '--rede' }
    # cmd /c só para juntar stdout e stderr no log; janela escondida e console próprio (fecha o terminal, o observa fica)
    $linha = "/d /s /c `"set PYTHONUTF8=1&& set PYTHONIOENCODING=utf-8&& $($py -join ' ') >> `"$Log`" 2>&1`""
    $proc = $null
    if ($env:AUTO_BRIDGE_FORA_DO_GRUPO -eq '1') { $proc = Start-ForaDoGrupo "`"$env:ComSpec`" $linha" }
    if (-not $proc) { $proc = Start-Process -FilePath $env:ComSpec -ArgumentList $linha -WindowStyle Hidden -WorkingDirectory $Raiz -PassThru }
    $limite = (Get-Date).AddSeconds($EsperaSubirS)
    while ((Get-Date) -lt $limite) {
        Start-Sleep -Milliseconds 300
        $s = Get-Saude $Porta
        if ($s -and (Get-LinhaDeComando ([int]$s.pid)).ToLower().Contains($Observa.ToLower())) {
            Write-Linha "Subiu o observa · $($s.projeto) (pid $($s.pid), porta $Porta$(if ($s.rede) { ', com a rede' }))."
            Write-Enderecos $s $Porta
            if ($s.rede) { Write-Firewall $Porta $s }
            Open-Pagina $s $Porta
            return
        }
        if ($proc.HasExited -or ($proc -is [int] -and -not (Get-Process -Id $proc -ErrorAction SilentlyContinue))) { break }
    }
    Write-Linha "ERRO  o observa não respondeu em $EsperaSubirS s na porta $Porta. Fim do log ($Log):"
    Write-Fim-Do-Log 15
    Exit-Com 1 '   → corrija o que o log diz e rode .\start.ps1 de novo'
}

function Invoke-Stop([int]$Porta) {
    $sit = Get-Situacao $Porta
    if ($sit.Tipo -eq 'livre') { Write-Linha "Nada no ar na porta ${Porta}: o observa já está parado."; return }
    if ($sit.Tipo -ne 'nosso') { Exit-PortaDeOutro $sit $Porta }
    $id = [int]$sit.Saude.pid
    Stop-Process -Id $id -Force -ErrorAction SilentlyContinue
    $limite = (Get-Date).AddSeconds(5)
    while ((Get-Date) -lt $limite -and (Get-Saude $Porta)) { Start-Sleep -Milliseconds 200 }
    if (Get-Saude $Porta) { Exit-Com 1 "ERRO  o observa (pid $id) não parou em 5 s" }
    Write-Linha "Parei o observa (pid $id, porta $Porta)."
}

function Invoke-Status([int]$Porta) {
    $sit = Get-Situacao $Porta
    switch ($sit.Tipo) {
        'livre' { Write-Linha "Parado: nada no ar na porta ${Porta}. Para subir: .\start.ps1" }
        'nosso' {
            $s = $sit.Saude
            $vista = if ($null -eq $s.pagina_vista_ha_s) { 'nunca' } else { "há $($s.pagina_vista_ha_s) s" }
            Write-Linha "No ar: observa · $($s.projeto) (pid $($s.pid), desde $("$($s.iniciado_em)".Substring(11, 5)), rede $(if ($s.rede) { 'ligada' } else { 'desligada' }); página vista $vista)."
            Write-Enderecos $s $Porta
            if ($s.rede) { Write-Firewall $Porta $s -SoLer }
        }
        default { Exit-PortaDeOutro $sit $Porta }
    }
    $guardada = if (Read-RedeObserva) { 'ligada' } else { 'desligada' }
    Write-Linha "   rede guardada no bridge.yaml (execucao.rede_observa): $guardada; vale ao subir ou reiniciar"
    Write-Linha "   log: $Log"
}

try {
    $porta = Read-PortaObserva
    # a rede desta subida: --rede (só nesta) ou a opção guardada no bridge.yaml
    $script:ComRede = $Rede -or ((@('start', 'restart') -contains $Comando) -and (Read-RedeObserva))
    switch ($Comando) {
        'start' { Invoke-Start $porta }
        'stop' { Invoke-Stop $porta }
        'restart' {
            $sit = Get-Situacao $porta
            if ($sit.Tipo -eq 'outro-observa' -or $sit.Tipo -eq 'outro-programa') { Exit-PortaDeOutro $sit $porta }
            if ($sit.Tipo -eq 'nosso') { Invoke-Stop $porta }
            Invoke-Start $porta
        }
        'status' { Invoke-Status $porta }
        'logs' { Write-Linha "Fim do log ($Linhas linhas): $Log"; Write-Fim-Do-Log $Linhas }
    }
} finally {
    try { [Console]::OutputEncoding = $codificacaoAntes } catch { }
}
exit 0
