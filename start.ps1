# start.ps1 · sobe, para e mostra o observa deste projeto
#
# Uso, na raiz do auto-bridge (no modelo ou na subpasta auto-bridge do projeto):
#     powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 [start|stop|restart|status|logs] [--rede] [--sem-navegador] [-n <linhas>]
# Sem comando = start. Aceita também -Rede e -SemNavegador. Opção desconhecida → erro com o uso, sem fazer nada.
#
#   start    sobe o observa em segundo plano, sem janela (continua no ar com o terminal ou o Claude Desktop
#            fechados), e só diz que subiu depois de o /api/saude responder; se não subir, mostra o fim do log.
#            Já no ar: não sobe outro; mostra os endereços. Abre o navegador só se a página não pediu dados
#            desta máquina nos últimos 90 s (pagina_vista_ha_s do /api/saude) e sem --sem-navegador.
#   stop     encerra só o pid que o /api/saude devolveu, com app "observa" e o observa.py desta pasta.
#   restart  stop e start (use restart --rede para passar a aceitar a rede).
#   status   no ar ou parado, com o pid, os endereços e a última visita da página.
#   logs     o fim de tools-bridge\observa\.observa.log (-n linhas; padrão 40). O log é deste script.
#
# Porta: execucao.porta_observa do bridge.yaml; null ou ausente → 8701. Porta com outro programa ou com o
# observa de outro projeto → erro com o dono da porta e o que fazer; nunca encerra nada que não seja o
# observa deste projeto. Com --rede: mostra os endereços e lê o firewall (só leitura); sem regra para a
# porta, mostra o comando de administrador para o dono decidir. Nunca altera o firewall.
# Roda no Windows PowerShell 5.1 (salvo em UTF-8 com BOM e CRLF). Saída: 0 feito; 1 recusado ou falhou; 2 uso.

$ErrorActionPreference = 'Stop'
$Raiz = $PSScriptRoot
$Yaml = Join-Path $Raiz 'bridge.yaml'
$Python = Join-Path $Raiz 'tools-bridge\.venv\Scripts\python.exe'
$Observa = Join-Path $Raiz 'tools-bridge\observa\observa.py'
$Log = Join-Path $Raiz 'tools-bridge\observa\.observa.log'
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
        $ip = Get-IpDaRede
        Write-Linha "   pelo nome:        http://$($env:COMPUTERNAME):$Porta/"
        if ($ip) { Write-Linha "   pelo IP:          http://${ip}:$Porta/" } else { Write-Linha '   pelo IP:          sem rota padrão agora' }
        Write-Linha '   rede local ligada: quem estiver na mesma rede vê a tela (só leitura, sem senha)'
    }
}

function Write-Firewall([int]$Porta, $Saude) {
    # Só leitura: procura regra de entrada ligada que libere a porta TCP ou o programa python do observa.
    try {
        $regras = @(Get-NetFirewallRule -Direction Inbound -Enabled True -Action Allow -ErrorAction Stop)
        $porPorta = @($regras | Get-NetFirewallPortFilter -ErrorAction SilentlyContinue |
            Where-Object { $_.Protocol -eq 'TCP' -and (@($_.LocalPort) -contains "$Porta") })
        $exe = ''
        try { $exe = "$((Get-Process -Id ([int]$Saude.pid) -ErrorAction Stop).Path)" } catch { }
        $porPrograma = @()
        if ($exe) {
            $porPrograma = @($regras | Get-NetFirewallApplicationFilter -ErrorAction SilentlyContinue |
                Where-Object { "$($_.Program)" -ieq $exe })
        }
        if ($porPorta.Count -gt 0) { Write-Linha "   firewall: há regra de entrada para a porta TCP $Porta"; return }
        if ($porPrograma.Count -gt 0) { Write-Linha "   firewall: há regra de entrada para o programa $exe"; return }
        Write-Linha "   firewall: nenhuma regra de entrada libera a porta TCP $Porta nem o programa do observa; outro computador não alcança a página."
        Write-Linha '   → se decidir liberar (só na rede privada), num PowerShell de administrador:'
        Write-Linha "     New-NetFirewallRule -DisplayName 'observa auto-bridge $Porta' -Direction Inbound -Protocol TCP -LocalPort $Porta -Action Allow -Profile Private"
        Write-Linha '     Este script nunca altera o firewall.'
    } catch {
        Write-Linha "   firewall: não consegui ler as regras ($($_.Exception.Message)); confira à mão em Firewall do Windows > Regras de Entrada"
    }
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

# ── Comandos ────────────────────────────────────────────────────────────────
function Invoke-Start([int]$Porta) {
    $sit = Get-Situacao $Porta
    if ($sit.Tipo -eq 'outro-observa' -or $sit.Tipo -eq 'outro-programa') { Exit-PortaDeOutro $sit $Porta }
    if ($sit.Tipo -eq 'nosso') {
        $s = $sit.Saude
        if ($Rede -and -not $s.rede) {
            Write-Linha "O observa já está no ar sem a rede (pid $($s.pid), porta $Porta). Nada foi mudado."
            Exit-Com 1 '   → para aceitar a rede: .\start.ps1 restart --rede'
        }
        Write-Linha "O observa já está no ar (pid $($s.pid), desde $("$($s.iniciado_em)".Substring(11, 5))): não subi outro."
        Write-Enderecos $s $Porta
        if ($s.rede) { Write-Firewall $Porta $s }
        Open-Pagina $s $Porta
        return
    }
    if (-not (Test-Path -LiteralPath $Python)) { Exit-Com 1 "ERRO  $Python não existe → na raiz do auto-bridge: uv sync --project tools-bridge" }
    $agora = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    [IO.File]::AppendAllText($Log, "── start.ps1 · $agora · porta $Porta$(if ($Rede) { ' · --rede' }) ──`r`n", (New-Object Text.UTF8Encoding $false))
    $py = @("`"$Python`"", "`"$Observa`"", '--bridge-yaml', "`"$Yaml`"", '--porta', "$Porta")
    if ($Rede) { $py += '--rede' }
    # cmd /c só para juntar stdout e stderr no log; janela escondida e console próprio (fecha o terminal, o observa fica)
    $linha = "/d /s /c `"set PYTHONUTF8=1&& set PYTHONIOENCODING=utf-8&& $($py -join ' ') >> `"$Log`" 2>&1`""
    $proc = Start-Process -FilePath $env:ComSpec -ArgumentList $linha -WindowStyle Hidden -WorkingDirectory $Raiz -PassThru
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
        if ($proc.HasExited) { break }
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
        }
        default { Exit-PortaDeOutro $sit $Porta }
    }
    Write-Linha "   log: $Log"
}

try {
    $porta = Read-PortaObserva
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
