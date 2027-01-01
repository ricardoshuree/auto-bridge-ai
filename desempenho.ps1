# desempenho.ps1 · mede e ajusta a velocidade do que a ponte inicia neste Windows
#
# Por quê: num computador com Windows 11, o que nascia pela ponte rodava perto de 8 vezes mais lento que o mesmo
# trabalho no PowerShell da pessoa: o Windows põe no modo de eficiência (EcoQoS) o programa sem janela que não nasce
# dela. A ponte já desliga o modo em quem ela inicia; o ajuste tira do freio, de uma vez, os programas que ela usa.
#
# Uso, na raiz do auto-bridge (no modelo ou na subpasta auto-bridge do projeto):
#     powershell -NoProfile -ExecutionPolicy Bypass -File .\desempenho.ps1 [medir|ajustar|desfazer]
# Sem comando = medir. Opção desconhecida → erro com o uso, sem fazer nada.
#
#   medir     só lê: o mesmo trabalho curto, só de processador, por cinco caminhos, em 3 rodadas com a ordem
#             alternada, e a mediana de cada: direto (como no PowerShell da pessoa) e pela ponte (Win32_Process.Create,
#             como a Sprint nasce), cada um sem mexer no modo e com o modo desligado no próprio programa, e pelo
#             explorer (o explorer.exe da sessão como pai: o caminho candidato). Mostra a razão (pela ponte sobre
#             direto), se está na tomada e o plano de energia. Nada muda no computador; os arquivos da medida ficam
#             numa pasta temporária, apagada no fim.
#   ajustar   powercfg /powerthrottling disable /path <programa> em cada programa que a ponte usa, achados sem nome de
#             computador nem pasta fixa: os do PATH (python, node, git, uv, powershell, pwsh, cmd, bash e claude), o Git
#             por dentro, o Python dos ambientes desta cópia e do projeto dela, o Python de base de cada um e o Claude
#             Code que vem no Agent SDK, e os das outras cópias registradas no Claude Desktop. Mostra a lista antes.
#             Pede administrador: sem ele, diz como abrir e não muda nada. Guarda a lista do que mudou neste
#             computador em %LOCALAPPDATA%\auto-bridge\desempenho-ajustados.txt (fora do git), para o desfazer.
#             Vale para o que abrir depois; não reinicia nada. Ambiente Python novo pede rodar de novo.
#   desfazer  powercfg /powerthrottling reset /path nos programas da lista guardada (os mesmos do ajustar). Sem a
#             lista, nada a desfazer. Pede administrador, como o ajustar.
#
# Nos testes (nunca mexer no Windows de verdade): AUTO_BRIDGE_POWERCFG troca o powercfg.exe (um programa que não
# existe recusa, sem cair no de verdade); AUTO_BRIDGE_ADMIN = 1 ou 0 troca a conferência de administrador;
# AUTO_BRIDGE_DESEMPENHO_LISTA troca o arquivo da lista; AUTO_BRIDGE_CONFIG_DESKTOP, a configuração do Claude Desktop;
# AUTO_BRIDGE_DESEMPENHO_RESULTADO, o arquivo do resultado.
# O resultado do ajustar e do desfazer (acao, hora, programas, falhas, codigo e motivo) fica também em
# %LOCALAPPDATA%\auto-bridge\desempenho-resultado.json: o observa (botão Ajustar da aba Ciclo) roda este arquivo pela
# janela de administrador do Windows, onde não vê a saída, e lê o resultado ali.
# Roda no Windows PowerShell 5.1 (salvo em UTF-8 com BOM e CRLF). Saída: 0 feito; 1 recusado ou falhou; 2 uso.

$ErrorActionPreference = 'Stop'
$Raiz = $PSScriptRoot
$Uso = 'uso: .\desempenho.ps1 [medir|ajustar|desfazer]'
$Rodadas = 3
$Carga = 25000000          # o trabalho do medir: 40 x 25 milhões de contas (uns 0,7 s num computador rápido)
$EsperaS = 120             # um caminho que não responde nisso conta como sem resposta
$RazaoAviso = 1.5

function Write-Linha([string]$Texto) { [Console]::Out.WriteLine($Texto) }

function Exit-Com([int]$Codigo, [string]$Texto) {
    if ($Texto) { Write-Linha $Texto }
    try { [Console]::OutputEncoding = $codificacaoAntes } catch { }
    exit $Codigo
}

$codificacaoAntes = [Console]::OutputEncoding
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }

# ── Argumentos ────────────────────────────────────────────────────────────────
$Comando = $null
foreach ($a in @($args | ForEach-Object { "$_" })) {
    if ($a.ToLower() -in @('medir', 'ajustar', 'desfazer') -and -not $Comando) { $Comando = $a.ToLower() }
    else { Exit-Com 2 "opção desconhecida: $a`n$Uso" }
}
if (-not $Comando) { $Comando = 'medir' }

# ── O que os três comandos usam ──────────────────────────────────────────────

function Test-Administrador {
    if ($env:AUTO_BRIDGE_ADMIN -eq '1') { return $true }
    if ($env:AUTO_BRIDGE_ADMIN -eq '0') { return $false }
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    return ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Get-ArquivoDaLista {
    if ($env:AUTO_BRIDGE_DESEMPENHO_LISTA) { return $env:AUTO_BRIDGE_DESEMPENHO_LISTA }
    return (Join-Path $env:LOCALAPPDATA 'auto-bridge\desempenho-ajustados.txt')
}

function Get-ArquivoDoResultado {
    if ($env:AUTO_BRIDGE_DESEMPENHO_RESULTADO) { return $env:AUTO_BRIDGE_DESEMPENHO_RESULTADO }
    return (Join-Path $env:LOCALAPPDATA 'auto-bridge\desempenho-resultado.json')
}

function Write-Resultado([string]$Acao, [int]$Codigo, [int]$Programas, [int]$Falhas, [string]$Motivo) {
    # Nunca para o script: sem gravar o resultado, o observa diz que não leu.
    try {
        $arq = Get-ArquivoDoResultado
        New-Item -ItemType Directory -Force (Split-Path $arq -Parent) | Out-Null
        $dados = [ordered]@{ acao = $Acao; hora = (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz'); codigo = $Codigo
                             programas = $Programas; falhas = $Falhas; motivo = $(if ($Motivo) { $Motivo } else { $null }) }
        [IO.File]::WriteAllText($arq, ($dados | ConvertTo-Json -Compress), (New-Object Text.UTF8Encoding($false)))
    } catch { }
}

function Get-Powercfg {
    if ($env:AUTO_BRIDGE_POWERCFG) { return $env:AUTO_BRIDGE_POWERCFG }
    return (Join-Path $env:SystemRoot 'System32\powercfg.exe')
}

function Get-Energia {
    $bat = Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue | Select-Object -First 1
    $tomada = if (-not $bat) { 'sem bateria' } elseif ($bat.BatteryStatus -eq 2) { 'na tomada' } else { "na bateria (status $($bat.BatteryStatus), carga $($bat.EstimatedChargeRemaining)%)" }
    $plano = ''
    try { $plano = ((& powercfg.exe /getactivescheme) -join ' ').Trim() } catch { $plano = 'não lido' }
    if ($plano -match '\(([^)]+)\)\s*$') { $plano = $Matches[1] }
    return [pscustomobject]@{ Tomada = $tomada; Plano = $plano }
}

# ── medir ─────────────────────────────────────────────────────────────────────

$CodigoEco = @'
using System; using System.Diagnostics; using System.Runtime.InteropServices; using System.Text;
public static class EcoAB {
  [StructLayout(LayoutKind.Sequential)] struct PPT { public uint V; public uint C; public uint S; }
  [DllImport("kernel32.dll")] static extern IntPtr GetCurrentProcess();
  [DllImport("kernel32.dll", SetLastError=true)] static extern bool SetProcessInformation(IntPtr h, int c, ref PPT i, int n);
  [DllImport("kernel32.dll", SetLastError=true)] static extern bool GetProcessInformation(IntPtr h, int c, ref PPT i, int n);
  public static bool Desligar() { var p = new PPT { V = 1, C = 1, S = 0 }; return SetProcessInformation(GetCurrentProcess(), 4, ref p, 12); }
  public static string Ler() { var p = new PPT { V = 1 }; return GetProcessInformation(GetCurrentProcess(), 4, ref p, 12) ? ("c" + p.C + "/e" + p.S) : "nao lido"; }
  public static double Carga(int n) { var t = Stopwatch.StartNew(); long x = 0; for (int r = 0; r < 40; r++) for (int i = 0; i < n; i++) x += (long)i * i % 7; t.Stop(); return t.Elapsed.TotalSeconds + (x == -1 ? 1 : 0); }

  [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)] struct SI {
    public int cb; public string r; public string d; public string t; public int x, y, xs, ys, xc, yc, fa, flags;
    public short show, r2; public IntPtr r3, hin, hout, herr; }
  [StructLayout(LayoutKind.Sequential)] struct SIEX { public SI si; public IntPtr lista; }
  [StructLayout(LayoutKind.Sequential)] struct PI { public IntPtr hp, ht; public int pid, tid; }
  [DllImport("kernel32.dll", SetLastError=true)] static extern IntPtr OpenProcess(int a, bool h, int pid);
  [DllImport("kernel32.dll", SetLastError=true)] static extern bool CloseHandle(IntPtr h);
  [DllImport("kernel32.dll", SetLastError=true)] static extern bool InitializeProcThreadAttributeList(IntPtr l, int n, int f, ref IntPtr t);
  [DllImport("kernel32.dll", SetLastError=true)] static extern bool UpdateProcThreadAttribute(IntPtr l, int f, IntPtr a, IntPtr v, IntPtr t, IntPtr p, IntPtr r);
  [DllImport("kernel32.dll")] static extern void DeleteProcThreadAttributeList(IntPtr l);
  [DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)] static extern bool CreateProcessW(string app, StringBuilder linha,
    IntPtr pa, IntPtr ta, bool herda, int flags, IntPtr amb, string pasta, ref SIEX si, out PI pi);
  public static int ExplorerDaSessao() {
    int sessao = Process.GetCurrentProcess().SessionId; int achado = 0; DateTime cedo = DateTime.MaxValue;
    foreach (var p in Process.GetProcessesByName("explorer")) {
      try { if (p.SessionId == sessao && p.StartTime < cedo) { cedo = p.StartTime; achado = p.Id; } } catch { }
    }
    return achado;
  }
  // Inicia a linha de comando como filho do explorer.exe da sessão, sem janela; devolve o pid ou lança o motivo
  public static int PeloExplorer(string linha, string pasta) {
    int pai = ExplorerDaSessao();
    if (pai == 0) throw new Exception("sem o explorer.exe nesta sessão");
    IntPtr hPai = OpenProcess(0x0080, false, pai);
    if (hPai == IntPtr.Zero) throw new Exception("não abri o explorer.exe (erro " + Marshal.GetLastWin32Error() + ")");
    IntPtr tam = IntPtr.Zero; InitializeProcThreadAttributeList(IntPtr.Zero, 1, 0, ref tam);
    IntPtr lista = Marshal.AllocHGlobal(tam); IntPtr valor = Marshal.AllocHGlobal(IntPtr.Size);
    try {
      if (!InitializeProcThreadAttributeList(lista, 1, 0, ref tam)) throw new Exception("lista de atributos (erro " + Marshal.GetLastWin32Error() + ")");
      Marshal.WriteIntPtr(valor, hPai);
      if (!UpdateProcThreadAttribute(lista, 0, (IntPtr)0x00020000, valor, (IntPtr)IntPtr.Size, IntPtr.Zero, IntPtr.Zero))
        throw new Exception("o Windows recusou o pai (erro " + Marshal.GetLastWin32Error() + ")");
      var si = new SIEX(); si.si.cb = Marshal.SizeOf(typeof(SIEX)); si.si.flags = 1; si.si.show = 0; si.lista = lista;
      PI pi;
      if (!CreateProcessW(null, new StringBuilder(linha), IntPtr.Zero, IntPtr.Zero, false, 0x00080000 | 0x08000000 | 0x00000200,
                          IntPtr.Zero, pasta, ref si, out pi))
        throw new Exception("o Windows recusou iniciar (erro " + Marshal.GetLastWin32Error() + ")");
      CloseHandle(pi.ht); CloseHandle(pi.hp); DeleteProcThreadAttributeList(lista);
      return pi.pid;
    } finally { Marshal.FreeHGlobal(valor); Marshal.FreeHGlobal(lista); CloseHandle(hPai); }
  }
}
'@

$Trabalho = @'
param($saida, $desligar, $dll, $carga)
Add-Type -Path $dll
$ok = if ($desligar -eq '1') { [EcoAB]::Desligar() } else { $null }
$s = [EcoAB]::Carga([int]$carga)
"{0}|{1}" -f $s.ToString([Globalization.CultureInfo]::InvariantCulture), [EcoAB]::Ler() | Set-Content "$saida.tmp"
Move-Item "$saida.tmp" $saida
'@

function Invoke-Medir {
    $d = Join-Path $env:TEMP ("auto-bridge-desempenho-" + [guid]::NewGuid().ToString('N').Substring(0, 8))
    New-Item -ItemType Directory $d | Out-Null
    try {
        $dll = Join-Path $d 'EcoAB.dll'
        Add-Type -OutputAssembly $dll -TypeDefinition $CodigoEco
        Add-Type -Path $dll
        $trab = Join-Path $d 'trabalho.ps1'
        Set-Content -LiteralPath $trab -Value $Trabalho -Encoding UTF8
        $ps = Join-Path $PSHOME 'powershell.exe'
        if (-not (Test-Path -LiteralPath $ps)) { $ps = 'powershell.exe' }
        $combos = @(@('direto', '0'), @('ponte', '0'), @('explorer', '0'), @('direto', '1'), @('ponte', '1'))
        $res = @{}; foreach ($c in $combos) { $res["$($c[0])-$($c[1])"] = @() }
        $motivoExplorer = $null
        $t0 = Get-Date
        Write-Linha "medindo: 5 caminhos, $Rodadas rodadas (no computador lento, perto de 1 minuto)..."
        for ($n = 0; $n -lt $Rodadas; $n++) {
            $ordem = if ($n % 2 -eq 0) { $combos } else { $combos[($combos.Count - 1)..0] }
            foreach ($c in $ordem) {
                $caminho = $c[0]; $desligar = $c[1]
                if ($caminho -eq 'explorer' -and $motivoExplorer) { continue }
                $saida = Join-Path $d "r-$caminho-$desligar-$n.txt"
                $argumentos = "-NoProfile -ExecutionPolicy Bypass -File `"$trab`" `"$saida`" $desligar `"$dll`" $Carga"
                try {
                    if ($caminho -eq 'ponte') {
                        $si = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0; CreateFlags = [uint32]0x08000200 }
                        $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = "`"$ps`" $argumentos"; CurrentDirectory = $d; ProcessStartupInformation = $si }
                        if ($r.ReturnValue -ne 0) { throw "Win32_Process.Create recusou (código $($r.ReturnValue))" }
                    }
                    elseif ($caminho -eq 'explorer') { [void][EcoAB]::PeloExplorer("`"$ps`" $argumentos", $d) }
                    else { Start-Process -FilePath $ps -ArgumentList $argumentos -WindowStyle Hidden -Wait }
                }
                catch {
                    if ($caminho -eq 'explorer') { $motivoExplorer = "$($_.Exception.Message)"; continue }
                    throw
                }
                $fim = (Get-Date).AddSeconds($EsperaS)
                while (-not (Test-Path -LiteralPath $saida) -and (Get-Date) -lt $fim) { Start-Sleep -Milliseconds 100 }
                if (Test-Path -LiteralPath $saida) {
                    $partes = (Get-Content -LiteralPath $saida -Raw).Trim().Split('|')
                    $res["$caminho-$desligar"] += , [pscustomobject]@{ s = [double]::Parse($partes[0], [Globalization.CultureInfo]::InvariantCulture); eco = $partes[1] }
                }
            }
        }
        $nomes = @{ 'direto' = 'direto (como no PowerShell da pessoa)'; 'ponte' = 'pela ponte (Win32_Process.Create)'; 'explorer' = 'pelo explorer (o candidato)' }
        $medianas = @{}
        $tabela = foreach ($c in $combos) {
            $k = "$($c[0])-$($c[1])"; $v = @($res[$k])
            $ts = @($v | ForEach-Object { $_.s } | Sort-Object)
            $med = if ($ts.Count) { $ts[[int][math]::Floor(($ts.Count - 1) / 2)] } else { $null }
            if ($ts.Count -eq 2) { $med = ($ts[0] + $ts[1]) / 2 }
            $medianas[$k] = $med
            [pscustomobject]@{
                caminho   = $nomes[$c[0]]
                modo      = if ($c[1] -eq '1') { 'desligado no programa' } else { 'sem mexer' }
                mediana_s = if ($null -ne $med) { [math]::Round($med, 2) } else { 'sem resposta' }
                tempos_s  = ($v | ForEach-Object { [math]::Round($_.s, 2) }) -join ' '
                estado    = ($v | ForEach-Object { $_.eco } | Select-Object -Unique) -join ','
            }
        }
        Write-Linha (($tabela | Format-Table -AutoSize | Out-String -Width 200).TrimEnd())
        Write-Linha ''
        $direto = $medianas['direto-0']; $ponte = $medianas['ponte-0']; $exp = $medianas['explorer-0']
        $razao = $null
        if ($direto -and $ponte) {
            $razao = [math]::Round($ponte / $direto, 2)
            Write-Linha ("razão pela ponte sobre direto: {0}" -f $razao)
        }
        if ($direto -and $exp) { Write-Linha ("razão pelo explorer sobre direto: {0}" -f [math]::Round($exp / $direto, 2)) }
        if ($motivoExplorer) { Write-Linha "pelo explorer: não medido ($motivoExplorer)" }
        $e = Get-Energia
        Write-Linha "energia: $($e.Tomada); plano: $($e.Plano)"
        Write-Linha ("tempo total: {0:n0} s; estado c0/e0 = o Windows decide; c1/e0 = desligado; c1/e1 = ligado" -f ((Get-Date) - $t0).TotalSeconds)
        if ($null -ne $razao -and $razao -ge $RazaoAviso) {
            Write-Linha ''
            Write-Linha "A ponte está $razao vezes mais lenta que o direto neste computador. Para ajustar, num PowerShell de administrador, nesta pasta:"
            Write-Linha '    powershell -NoProfile -ExecutionPolicy Bypass -File .\desempenho.ps1 ajustar'
        }
        Write-Linha 'Nada mudou neste computador.'
        return 0
    }
    catch {
        Write-Linha "a medida falhou: $($_.Exception.Message). Nada mudou neste computador."
        return 1
    }
    finally {
        Remove-Item -LiteralPath $d -Recurse -Force -ErrorAction SilentlyContinue
    }
}

# ── ajustar e desfazer: os programas que a ponte usa ─────────────────────────

function Get-ConfigsDoDesktop {
    if ($env:AUTO_BRIDGE_CONFIG_DESKTOP) { return @($env:AUTO_BRIDGE_CONFIG_DESKTOP) }
    $c = @()
    $dados = Join-Path $env:LOCALAPPDATA 'Claude-Data'
    if (Test-Path -LiteralPath $dados) { $c += @(Get-ChildItem -LiteralPath $dados -Directory -Filter 'claude_*' -ErrorAction SilentlyContinue | ForEach-Object { Join-Path $_.FullName 'claude_desktop_config.json' }) }
    $pacotes = Join-Path $env:LOCALAPPDATA 'Packages'
    if (Test-Path -LiteralPath $pacotes) { $c += @(Get-ChildItem -LiteralPath $pacotes -Directory -Filter 'Claude_*' -ErrorAction SilentlyContinue | ForEach-Object { Join-Path $_.FullName 'LocalCache\Roaming\Claude\claude_desktop_config.json' }) }
    $c += (Join-Path $env:APPDATA 'Claude\claude_desktop_config.json')
    $c += (Join-Path $env:LOCALAPPDATA 'Claude\claude_desktop_config.json')
    return @($c | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf })
}

function Get-PastaDoProjeto {
    $yaml = Join-Path $Raiz 'bridge.yaml'
    $pasta = '.'
    if (Test-Path -LiteralPath $yaml) {
        $dentro = $false
        foreach ($l in Get-Content -LiteralPath $yaml -Encoding UTF8) {
            if ($l -match '^projeto:') { $dentro = $true; continue }
            if ($dentro -and $l -match '^\S') { break }
            if ($dentro -and $l -match '^\s+pasta:\s*["'']?([^"''#]+?)["'']?\s*(#.*)?$') { $pasta = $Matches[1].Trim(); break }
        }
    }
    try { return (Resolve-Path -LiteralPath (Join-Path $Raiz $pasta)).ProviderPath } catch { return $Raiz }
}

function Get-ToolsDaPonte($Servidor) {
    # A pasta tools-bridge de uma cópia do auto-bridge, se $Servidor (uma entrada de mcpServers) for a ponte dela; senão, $null.
    $cmd = "$($Servidor.command)"
    $primeiro = @($Servidor.args) | Select-Object -First 1
    if (-not $cmd -or -not $primeiro) { return $null }
    $primeiro = "$primeiro"
    if ($primeiro -notmatch '(?i)^(.+\\tools-bridge)\\ponte\\servidor\.py$') { return $null }
    $tools = $Matches[1]
    if ($cmd -notmatch '(?i)^(.+\\tools-bridge)\\\.venv\\Scripts\\python(w)?\.exe$') { return $null }
    if ($Matches[1] -ne $tools) { return $null }
    return $tools
}

function Get-ProgramasDaPonte {
    $achados = New-Object System.Collections.Generic.List[string]
    function Add-Programa($caminho) {
        if ($caminho -and (Test-Path -LiteralPath $caminho -PathType Leaf)) { $achados.Add((Resolve-Path -LiteralPath $caminho).ProviderPath) }
    }
    function Add-Ambiente($pastaAmbiente) {
        Add-Programa (Join-Path $pastaAmbiente 'Scripts\python.exe')
        Add-Programa (Join-Path $pastaAmbiente 'Lib\site-packages\claude_agent_sdk\_bundled\claude.exe')
        $cfg = Join-Path $pastaAmbiente 'pyvenv.cfg'
        if (Test-Path -LiteralPath $cfg) {
            $linha = Get-Content -LiteralPath $cfg | Where-Object { $_ -match '^\s*home\s*=' } | Select-Object -First 1
            if ($linha) { Add-Programa (Join-Path (($linha -split '=', 2)[1].Trim()) 'python.exe') }
        }
    }
    # 1. os do PATH
    foreach ($nome in 'python', 'node', 'git', 'uv', 'powershell', 'pwsh', 'cmd', 'bash', 'claude') {
        Get-Command "$nome.exe" -All -CommandType Application -ErrorAction SilentlyContinue | ForEach-Object { Add-Programa $_.Source }
    }
    # 2. o Git por dentro (a pasta dele, pelo git do PATH ou a de fábrica)
    $raizesGit = @()
    $git = Get-Command 'git.exe' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($git) { $raizesGit += (Split-Path (Split-Path $git.Source -Parent) -Parent) }
    if ($env:ProgramFiles) { $raizesGit += (Join-Path $env:ProgramFiles 'Git') }
    foreach ($rg in $raizesGit | Select-Object -Unique) {
        foreach ($p in 'bin\git.exe', 'cmd\git.exe', 'mingw64\bin\git.exe', 'bin\bash.exe', 'usr\bin\bash.exe') { Add-Programa (Join-Path $rg $p) }
    }
    # 3. os ambientes desta cópia e do projeto dela
    Add-Ambiente (Join-Path $Raiz 'tools-bridge\.venv')
    $projeto = Get-PastaDoProjeto
    Get-ChildItem -LiteralPath $projeto -Filter 'pyvenv.cfg' -Recurse -Depth 3 -File -Force -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch '\\node_modules\\' } | ForEach-Object { Add-Ambiente $_.DirectoryName }
    # 4. as outras cópias do auto-bridge registradas no Claude Desktop (o python.exe do ambiente de cada uma).
    #    Só entra o servidor da ponte: o primeiro argumento é <cópia>\tools-bridge\ponte\servidor.py e o comando é
    #    o Python do .venv dessa mesma pasta tools-bridge. Servidor de outro programa fica de fora.
    foreach ($arq in Get-ConfigsDoDesktop) {
        try { $cfgDesktop = Get-Content -LiteralPath $arq -Raw -Encoding UTF8 | ConvertFrom-Json } catch { continue }
        if (-not $cfgDesktop.mcpServers) { continue }
        foreach ($s in $cfgDesktop.mcpServers.PSObject.Properties) {
            $pasta = Get-ToolsDaPonte $s.Value
            if ($pasta) { Add-Ambiente (Join-Path $pasta '.venv') }
        }
    }
    return @($achados | Where-Object { $_ -notlike '*\WindowsApps\*' } | Sort-Object -Unique)
}

function Invoke-Powercfg([string]$Acao, [string[]]$Lista, [scriptblock]$DepoisDeCada = $null) {
    $pc = Get-Powercfg
    if (-not (Test-Path -LiteralPath $pc -PathType Leaf)) { Write-Linha "não achei o powercfg ($pc). Nada foi mudado."; return -1 }
    $falhas = 0
    foreach ($exe in $Lista) {
        # O que o powercfg escreve no stderr não pode parar o script (com Stop, o 2>&1 do PowerShell 5.1 viraria erro).
        $antesEAP = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try { $saida = & $pc /powerthrottling $Acao /path "$exe" 2>&1; $codigo = $LASTEXITCODE }
        catch { $saida = "$_"; $codigo = -1 }
        finally { $ErrorActionPreference = $antesEAP }
        $texto = (@($saida) | ForEach-Object { "$_" }) -join ' '
        if ($codigo -eq 0) { Write-Linha "ok     $exe" } else { $falhas++; Write-Linha "FALHA  $exe : $($texto.Trim())" }
        if ($DepoisDeCada) { & $DepoisDeCada $exe ($codigo -eq 0) }
    }
    return $falhas
}

function Invoke-Ajustar {
    $lista = @(Get-ProgramasDaPonte)
    Write-Linha "Os programas que a ponte usa neste computador ($($lista.Count)):"
    $lista | ForEach-Object { Write-Linha "  $_" }
    if (-not $lista.Count) { Write-Resultado 'ajustar' 1 0 0 'nenhum programa da ponte achado'; return 1 }
    if (-not (Test-Administrador)) {
        Write-Resultado 'ajustar' 1 $lista.Count 0 'sem administrador: nada foi mudado'
        Write-Linha ''
        Write-Linha 'PARE: o ajuste pede administrador. Abra o PowerShell como administrador (clique direito, "Executar como administrador"), volte a esta pasta e rode de novo:'
        Write-Linha '    powershell -NoProfile -ExecutionPolicy Bypass -File .\desempenho.ps1 ajustar'
        Write-Linha 'Nada foi mudado.'
        return 1
    }
    if (-not (Test-Path -LiteralPath (Get-Powercfg) -PathType Leaf)) { Write-Resultado 'ajustar' 1 $lista.Count 0 'não achei o powercfg: nada foi mudado'; Write-Linha "não achei o powercfg ($(Get-Powercfg)). Nada foi mudado."; return 1 }
    # A lista é gravada antes de mudar (com tudo o que vai mudar) e atualizada a cada programa: o que falhou e não estava
    # nela antes sai. Parado no meio, o desfazer alcança tudo o que pode ter mudado.
    $arq = Get-ArquivoDaLista
    $antes = if (Test-Path -LiteralPath $arq) { @(Get-Content -LiteralPath $arq -Encoding UTF8 | Where-Object { $_ }) } else { @() }
    New-Item -ItemType Directory -Force (Split-Path $arq -Parent) | Out-Null
    $script:naLista = New-Object System.Collections.Generic.List[string]
    @($antes + $lista) | Sort-Object -Unique | ForEach-Object { $script:naLista.Add($_) }
    $script:naLista | Set-Content -LiteralPath $arq -Encoding UTF8
    $atualizar = {
        param($exe, $mudou)
        if (-not $mudou -and $antes -notcontains $exe) {
            [void]$script:naLista.Remove($exe)
            $script:naLista | Set-Content -LiteralPath $arq -Encoding UTF8
        }
    }
    $falhas = Invoke-Powercfg 'disable' $lista $atualizar
    if ($falhas -lt 0) { Write-Resultado 'ajustar' 1 $lista.Count 0 'não achei o powercfg: nada foi mudado'; return 1 }
    Write-Resultado 'ajustar' $(if ($falhas) { 1 } else { 0 }) $lista.Count $falhas $null
    if (-not $script:naLista.Count) { Remove-Item -LiteralPath $arq -Force -ErrorAction SilentlyContinue }
    Write-Linha ''
    Write-Linha "disable em $($lista.Count - $falhas) de $($lista.Count) programas; $falhas falha(s). Vale para o que abrir a partir de agora."
    Write-Linha "A lista ficou em $arq (o desfazer usa a mesma)."
    if ($falhas) { return 1 } else { return 0 }
}

function Invoke-Desfazer {
    $arq = Get-ArquivoDaLista
    if (-not (Test-Path -LiteralPath $arq)) { Write-Resultado 'desfazer' 0 0 0 'nada a desfazer: não há lista do ajustar'; Write-Linha "Nada a desfazer: não há lista do ajustar neste computador ($arq). Nada foi mudado."; return 0 }
    $lista = @(Get-Content -LiteralPath $arq -Encoding UTF8 | Where-Object { $_ })
    Write-Linha "Os programas que o ajustar mudou neste computador ($($lista.Count)):"
    $lista | ForEach-Object { Write-Linha "  $_" }
    if (-not (Test-Administrador)) {
        Write-Linha ''
        Write-Resultado 'desfazer' 1 $lista.Count 0 'sem administrador: nada foi mudado'
        Write-Linha 'PARE: desfazer pede administrador. Abra o PowerShell como administrador, volte a esta pasta e rode de novo:'
        Write-Linha '    powershell -NoProfile -ExecutionPolicy Bypass -File .\desempenho.ps1 desfazer'
        Write-Linha 'Nada foi mudado.'
        return 1
    }
    $falhas = Invoke-Powercfg 'reset' $lista
    if ($falhas -lt 0) { Write-Resultado 'desfazer' 1 $lista.Count 0 'não achei o powercfg: nada foi mudado'; return 1 }
    Write-Resultado 'desfazer' $(if ($falhas) { 1 } else { 0 }) $lista.Count $falhas $null
    Write-Linha ''
    Write-Linha "reset em $($lista.Count - $falhas) de $($lista.Count) programas; $falhas falha(s)."
    if ($falhas) { Write-Linha "A lista fica em $arq para tentar de novo."; return 1 }
    Remove-Item -LiteralPath $arq -Force
    return 0
}

# ── Rodar ─────────────────────────────────────────────────────────────────────
$codigo = switch ($Comando) {
    'medir' { Invoke-Medir }
    'ajustar' { Invoke-Ajustar }
    'desfazer' { Invoke-Desfazer }
}
Exit-Com ([int]$codigo) ''
