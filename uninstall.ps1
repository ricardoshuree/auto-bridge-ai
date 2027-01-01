# uninstall.ps1 · tira o auto-bridge de um projeto (o contrário do install.ps1 -Projeto)
#
# Uso, na pasta do modelo (nunca na cópia que está dentro do projeto):
#     powershell -NoProfile -ExecutionPolicy Bypass -File .\uninstall.ps1 -Projeto 'C:\projetos\x' -SoConferir
#     powershell -NoProfile -ExecutionPolicy Bypass -File .\uninstall.ps1 -Projeto 'C:\projetos\x'
#
# Não pergunta nada no terminal (o bloco colado termina em #pronto, que viraria a resposta).
# -SoConferir: as mesmas conferências e a lista do que faria; não muda nada.
#
# Recusa, antes de mudar qualquer coisa, com o motivo e a ação: pasta sem o auto-bridge instalado;
# o próprio modelo; chamado de dentro da cópia (use o do modelo); lote rodando na ponte da cópia;
# merge, rebase ou cherry-pick pela metade; CLAUDE.md, .gitignore ou auto-bridge\ com mudança por
# guardar que não seja do método (no CLAUDE.md e no .gitignore, só as linhas da instalação contam
# como do método; na auto-bridge\, só os registros de bridge-notes\: placar, cards, bilhetes).
#
# O que faz, nesta ordem:
#   a. cópia de segurança da auto-bridge (sem tools-bridge\.venv, __pycache__ e .pytest_cache), do
#      CLAUDE.md e do .gitignore em <modelo>\x_backup\uninstall\<projeto>.<data>\, com a contagem de
#      arquivos conferida; falhou: para, sem mudar nada no projeto;
#   b. para o observa da cópia, pela identidade dele (a linha de comando com o observa.py desta
#      cópia), nunca outro programa; e desfaz o que o acesso pela rede dessa cópia fez no firewall (os registros
#      firewall-<porta>.json de %LOCALAPPDATA%\auto-bridge com a raiz da cópia): apaga a regra que ele criou e religa as
#      do Python que ele desligou, pelo tools-bridge\observa\firewall.ps1 do modelo, numa janela de administrador;
#      recusado ou sem administrador, diz o que ficou (⚠️) e segue; a regra de outro projeto não é tocada;
#   c. registrar.py --remover do modelo, com a cópia como alvo (--raiz): só tira a ponte se o servidor.py
#      registrado for o desta cópia; o de outra pasta fica, com um aviso (uma cópia antiga ainda tem o
#      registrar.py sem essa regra). A configuração do Claude Desktop ganha backup na mesma pasta;
#   d. tira do CLAUDE.md e do .gitignore só as linhas que a instalação pôs, com o fim de linha e o
#      BOM de cada um; o arquivo que a instalação criou e ficou vazio sai. A linha __pycache__/ fica
#      quando o projeto tem uma pasta __pycache__ fora da auto-bridge, do .venv e do .git (o projeto
#      passou a depender dela), e a saída diz por quê;
#   e. git rm da auto-bridge e um commit só dessas mudanças, no branch em que a pasta está, sem
#      envio ao GitHub (sem a auto-bridge no git, o git fica de fora). A retirada vale só nesse
#      branch: se outro branch local ainda tem a auto-bridge, sai um aviso com os nomes (também com
#      -SoConferir);
#   f. apaga o que sobrou da auto-bridge fora do git, já copiado em (a), sem seguir atalhos de pasta.
#
# A ponte aberta pelo Claude Desktop prende o python.exe da cópia. Se (f) não terminar, o Windows diz
# quem prende cada item (Restart Manager): só a ponte desta cópia (o processo com o servidor.py dela
# na linha de comando) dá ⚠️ "falta reiniciar" e a última linha "FALTA REINICIAR: reinicie o Claude
# Desktop e rode o mesmo comando de novo"; outro programa, ou quem prende sem resposta, dá ❌. A
# segunda rodada só termina o que falta; numa pasta já limpa, diz que não há nada a fazer, com saída 0.
#
# Fica como está: o código, o quadro que já era do projeto (kanban.pasta), o que o método gerou em
# docs\, os branches e o GitHub. Última linha: "DESINSTALAÇÃO PRONTA", "FALTA REINICIAR: …" (saída 1)
# ou "FALTA RESOLVER: N" (com -SoConferir: "SÓ CONFERI: nada foi mudado" ou "FALTA RESOLVER: N").
# "O que é seu" pede o reinício só com a ponte desta cópia aberta, e diz a palavra a procurar nas
# Instruções do Project (o prefixo das ferramentas da ponte).
#
# Reusa as funções do install.ps1 (carregado com ".", só define as funções). Carregado com
# ". .\uninstall.ps1" (os testes), também só define as funções. Só as funções Invoke-Retirada*
# gravam, apagam ou param programas.
#
# Roda no Windows PowerShell 5.1 (salvo em UTF-8 com BOM e CRLF).

param([string]$Projeto, [switch]$SoConferir)

$ArgumentoProjeto = $Projeto
$ArgumentoSoConferir = $SoConferir.IsPresent
$UninstallCarregado = ($MyInvocation.InvocationName -eq '.')
. (Join-Path $PSScriptRoot 'install.ps1')   # o param() dele zera $Projeto e $SoConferir: os valores voltam abaixo
$Projeto = $ArgumentoProjeto
$SoConferir = $ArgumentoSoConferir

$PastaDosBackups = Join-Path $Raiz 'x_backup\uninstall'
$MensagemDaRetirada = 'auto-bridge: método retirado do projeto'
$PastasForaDaCopiaDeSeguranca = @('__pycache__', '.pytest_cache')   # em qualquer nível
$VenvDaCopia = 'tools-bridge\.venv'
$ArquivoDoManifesto = 'uninstall.json'

# ── Caminhos ─────────────────────────────────────────────────────────────────

function Get-CaminhoLongo([string]$Caminho) {
    # O prefixo \\?\ deixa o .NET passar dos 260 caracteres (o .venv chega perto).
    if ($Caminho.StartsWith('\\?\')) { return $Caminho }
    if ($Caminho.StartsWith('\\')) { return '\\?\UNC\' + $Caminho.Substring(2) }
    return '\\?\' + $Caminho
}

function Get-CaminhoCurto([string]$Caminho) {
    if ($Caminho.StartsWith('\\?\UNC\')) { return '\\' + $Caminho.Substring(8) }
    if ($Caminho.StartsWith('\\?\')) { return $Caminho.Substring(4) }
    return $Caminho
}

function Test-Dentro([string]$Caminho, [string]$Pasta) {
    # $Caminho é $Pasta ou fica dentro dela (sem diferença de maiúscula).
    $c = $Caminho.TrimEnd('\'); $p = $Pasta.TrimEnd('\')
    return ($c -ieq $p -or $c.StartsWith("$p\", [StringComparison]::OrdinalIgnoreCase))
}

function Get-ProblemaDoCaminho([string]$Bruto) {
    # O caminho completo da pasta do projeto, ou o problema (texto que começa com "!").
    if (-not "$Bruto".Trim()) { return '!falta -Projeto (a pasta do projeto)' }
    if ($Bruto.Contains('"')) { return "!o caminho de -Projeto chegou partido ($Bruto): aspas duplas no caminho ou a barra \ no fim de um caminho com espaço; deixe em `$projeto só o caminho, entre aspas simples e sem a barra do fim" }
    $p = $Bruto.Trim()
    if ($p -notmatch '^[A-Za-z]:\\' -and $p -notmatch '^\\\\[^\\]') { return "!-Projeto precisa do caminho completo, como C:\pasta\projeto (veio: $p)" }
    try { $p = [IO.Path]::GetFullPath($p) } catch { return "!-Projeto não é um caminho válido ($p): $($_.Exception.Message)" }
    if ($p -match '^[A-Za-z]:\\?$' -or $p -match '^\\\\[^\\]+\\[^\\]+\\?$') { return "!-Projeto é a raiz do disco ($p): escolha a pasta do projeto" }
    $p = $p.TrimEnd('\')
    if (-not (Test-Path -LiteralPath $p -PathType Container)) { return "!$p não existe (ou não é uma pasta)" }
    return $p
}

function Test-CaminhoSeguro([string]$Alvo, [string]$Proj) {
    # Antes de cada retirada: o alvo é a auto-bridge, o CLAUDE.md ou o .gitignore da raiz do projeto,
    # nunca vazio, a raiz do projeto, a do disco ou o modelo.
    if (-not $Alvo -or -not $Proj) { return $false }
    $a = [IO.Path]::GetFullPath($Alvo).TrimEnd('\')
    $p = [IO.Path]::GetFullPath($Proj).TrimEnd('\')
    if ($p -match '^[A-Za-z]:$' -or $a -ieq $p) { return $false }
    $permitidos = @('auto-bridge', 'CLAUDE.md', '.gitignore' | ForEach-Object { "$p\$_" })
    if (-not ($permitidos | Where-Object { $_ -ieq $a })) { return $false }
    $m = $Raiz.TrimEnd('\')
    if ((Test-Dentro $a $m) -or (Test-Dentro $m $a)) { return $false }
    return $true
}

# ── O que só lê ──────────────────────────────────────────────────────────────

function Get-ManifestosDoProjeto([string]$Proj) {
    # As cópias de segurança de retiradas anteriores deste projeto (a mais nova primeiro).
    if (-not (Test-Path -LiteralPath $PastaDosBackups -PathType Container)) { return @() }
    $achados = foreach ($d in @(Get-ChildItem -LiteralPath $PastaDosBackups -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending)) {
        $arq = Join-Path $d.FullName $ArquivoDoManifesto
        if (-not (Test-Path -LiteralPath $arq -PathType Leaf)) { continue }
        try { $m = [IO.File]::ReadAllText($arq, [Text.Encoding]::UTF8) | ConvertFrom-Json } catch { continue }
        if ("$($m.projeto)" -ieq $Proj) { [pscustomobject]@{ Pasta = $d.FullName; Dados = $m } }
    }
    return @($achados)
}

function Get-LoteRodando([string]$Copia) {
    # O id da execução "rodando" da ponte da cópia, com o processo vivo ou ainda sem pid.
    $pasta = Join-Path $Copia 'bridge-notes\execucoes'
    if (-not (Test-Path -LiteralPath $pasta -PathType Container)) { return $null }
    foreach ($d in @(Get-ChildItem -LiteralPath $pasta -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending)) {
        $arq = Join-Path $d.FullName 'estado.json'
        if (-not (Test-Path -LiteralPath $arq -PathType Leaf)) { continue }
        try { $e = [IO.File]::ReadAllText($arq, [Text.Encoding]::UTF8) | ConvertFrom-Json } catch { continue }
        if ("$($e.estado)" -ne 'rodando') { continue }
        if (-not $e.pid -or (Get-Process -Id ([int]$e.pid) -ErrorAction SilentlyContinue)) { return $d.Name }
    }
    return $null
}

function Get-ObservasDaCopia([string]$Copia) {
    # Os processos cuja linha de comando traz o observa.py desta cópia (o python e o cmd que o abriu).
    $alvo = (Join-Path $Copia 'tools-bridge\observa\observa.py').ToLower()
    @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object { $_.ProcessId -ne $PID -and "$($_.CommandLine)".ToLower().Contains($alvo) })
}

function Get-PontesDaCopia([string]$Copia) {
    # Os processos da ponte desta cópia: a linha de comando traz o servidor.py dela (o python.exe do
    # .venv e o Python que ele abre). Só lê: a ponte é do Claude Desktop e nunca é parada aqui.
    $alvo = (Join-Path $Copia 'tools-bridge\ponte\servidor.py').ToLower()
    @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object { $_.ProcessId -ne $PID -and "$($_.CommandLine)".Replace('/', '\').ToLower().Contains($alvo) })
}

$CodigoDasTravas = @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public static class AutoBridgeTravas {
    [StructLayout(LayoutKind.Sequential)]
    struct RM_UNIQUE_PROCESS { public int dwProcessId; public System.Runtime.InteropServices.ComTypes.FILETIME ProcessStartTime; }
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct RM_PROCESS_INFO {
        public RM_UNIQUE_PROCESS Process;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 256)] public string strAppName;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 64)] public string strServiceShortName;
        public int ApplicationType; public uint AppStatus; public uint TSSessionId;
        [MarshalAs(UnmanagedType.Bool)] public bool bRestartable;
    }
    [DllImport("rstrtmgr.dll", CharSet = CharSet.Unicode)] static extern int RmStartSession(out uint h, int flags, StringBuilder key);
    [DllImport("rstrtmgr.dll")] static extern int RmEndSession(uint h);
    [DllImport("rstrtmgr.dll", CharSet = CharSet.Unicode)] static extern int RmRegisterResources(uint h, uint nFiles, string[] files, uint nApps, RM_UNIQUE_PROCESS[] apps, uint nSvc, string[] svcs);
    [DllImport("rstrtmgr.dll")] static extern int RmGetList(uint h, out uint needed, ref uint n, [In, Out] RM_PROCESS_INFO[] info, ref uint reasons);
    // Os pids que prendem o arquivo; null se o Windows não respondeu.
    public static int[] Quem(string arquivo) {
        uint h; StringBuilder chave = new StringBuilder(64);
        if (RmStartSession(out h, 0, chave) != 0) return null;
        try {
            if (RmRegisterResources(h, 1, new string[] { arquivo }, 0, null, 0, null) != 0) return null;
            uint precisa = 0, n = 0, motivos = 0;
            int r = RmGetList(h, out precisa, ref n, null, ref motivos);
            if (r == 0) return new int[0];
            if (r != 234) return null;
            RM_PROCESS_INFO[] info = new RM_PROCESS_INFO[precisa + 4]; n = (uint)info.Length;
            if (RmGetList(h, out precisa, ref n, info, ref motivos) != 0) return null;
            List<int> pids = new List<int>();
            for (int i = 0; i < n; i++) pids.Add(info[i].Process.dwProcessId);
            return pids.ToArray();
        } finally { RmEndSession(h); }
    }
}
'@

function Get-QuemPrende([string]$Arquivo) {
    # Os pids que prendem o arquivo, pelo Restart Manager do Windows; $null = sem resposta (uma pasta,
    # ou o Windows não disse).
    if (-not (Test-Path -LiteralPath $Arquivo -PathType Leaf)) { return $null }
    try {
        if (-not ('AutoBridgeTravas' -as [type])) { Add-Type -TypeDefinition $CodigoDasTravas -ErrorAction Stop }
        $r = [AutoBridgeTravas]::Quem($Arquivo)
        if ($null -eq $r) { return $null }
        return , ([int[]]$r)
    } catch { return $null }
}

function Get-NomeDoProcesso([int]$Id) {
    $p = Get-Process -Id $Id -ErrorAction SilentlyContinue
    if ($p) { return "$($p.ProcessName).exe (pid $Id)" }
    return "pid $Id"
}

function Get-CausaDasSobras($Itens, [string]$Copia) {
    # Quem prende o que sobrou: SoPonte (só a ponte desta cópia, aberta), Ponte (os pids dela que
    # prendem algo), Outros (os outros programas) e SemResposta (itens sem quem prende conhecido).
    $pontes = @(Get-PontesDaCopia $Copia | ForEach-Object { [int]$_.ProcessId })
    $daPonte = New-Object System.Collections.ArrayList
    $outros = New-Object System.Collections.ArrayList
    $semResposta = 0
    foreach ($item in @($Itens)) {
        $pids = Get-QuemPrende $item
        if ($null -eq $pids -or @($pids).Count -eq 0) { $semResposta += 1; continue }
        foreach ($id in @($pids)) {
            if ($pontes -contains $id) { if (-not $daPonte.Contains($id)) { [void]$daPonte.Add($id) } }
            elseif (-not $outros.Contains($id)) { [void]$outros.Add($id) }
        }
    }
    [pscustomobject]@{
        SoPonte = ($daPonte.Count -gt 0 -and $outros.Count -eq 0 -and $semResposta -eq 0)
        Ponte = @($daPonte)
        Outros = @($outros)
        SemResposta = $semResposta
        PonteAberta = ($pontes.Count -gt 0)
    }
}

function Get-ArquivosDaPasta([string]$Pasta, [switch]$ComExclusoes) {
    # Os arquivos (caminho relativo) sem seguir atalhos de pasta; com -ComExclusoes, sem o .venv da
    # cópia, __pycache__ e .pytest_cache. Atalhos: a lista à parte.
    $arquivos = New-Object System.Collections.ArrayList
    $atalhos = New-Object System.Collections.ArrayList
    $pilha = New-Object System.Collections.Stack
    $pilha.Push('')
    while ($pilha.Count -gt 0) {
        $rel = $pilha.Pop()
        $dir = New-Object IO.DirectoryInfo (Get-CaminhoLongo $(if ($rel) { "$Pasta\$rel" } else { $Pasta }))
        foreach ($i in $dir.GetFileSystemInfos()) {
            $r = if ($rel) { "$rel\$($i.Name)" } else { $i.Name }
            if ($i.Attributes -band [IO.FileAttributes]::Directory) {
                if ($i.Attributes -band [IO.FileAttributes]::ReparsePoint) { [void]$atalhos.Add($r); continue }
                if ($ComExclusoes -and ($PastasForaDaCopiaDeSeguranca -contains $i.Name -or $r -ieq $VenvDaCopia)) { continue }
                $pilha.Push($r)
            } else { [void]$arquivos.Add($r) }
        }
    }
    [pscustomobject]@{ Arquivos = @($arquivos); Atalhos = @($atalhos) }
}

function Test-GitConhece([string]$Proj, [string]$Rel) {
    # O caminho está no índice do git (arquivo, ou algum arquivo dentro da pasta).
    return (@(& git -C $Proj ls-files -- $Rel 2>$null | Where-Object { $_ }).Count -gt 0)
}

function Get-OutrosBranchesComACopia([string]$Proj) {
    # Os branches locais, fora o atual, que ainda têm a pasta auto-bridge no último commit deles.
    $atual = Get-PrimeiraLinha (& git -C $Proj symbolic-ref --short -q HEAD 2>$null)
    $ramos = @(& git -C $Proj for-each-ref '--format=%(refname:short)' refs/heads 2>$null | Where-Object { $_ })
    $com = foreach ($b in $ramos) {
        if ($b -ceq $atual) { continue }
        if (@(& git -C $Proj ls-tree --name-only $b -- auto-bridge 2>$null | Where-Object { $_ }).Count -gt 0) { $b }
    }
    return @($com)
}

function Get-PycacheDoProjeto([string]$Proj) {
    # Uma pasta __pycache__ do projeto (caminho relativo) fora da auto-bridge, de qualquer .venv e do
    # .git, sem seguir atalhos de pasta; nenhuma: $null.
    $pilha = New-Object System.Collections.Stack
    $pilha.Push('')
    while ($pilha.Count -gt 0) {
        $rel = $pilha.Pop()
        try { $itens = (New-Object IO.DirectoryInfo (Get-CaminhoLongo $(if ($rel) { "$Proj\$rel" } else { $Proj }))).GetDirectories() } catch { continue }
        foreach ($d in $itens) {
            if ($d.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
            if (@('.git', '.venv') -contains $d.Name -or (-not $rel -and $d.Name -ieq 'auto-bridge')) { continue }
            $r = if ($rel) { "$rel\$($d.Name)" } else { $d.Name }
            if ($d.Name -ieq '__pycache__') { return $r }
            $pilha.Push($r)
        }
    }
    return $null
}

function Get-PendentesDaCopia([string]$Proj) {
    # Mudanças por guardar na auto-bridge\ fora dos registros de bridge-notes\ (o que o método grava).
    $prefixo = "$(Get-PrimeiraLinha (& git -C $Proj rev-parse --show-prefix 2>$null))"
    $fora = foreach ($l in @(& git -C $Proj -c core.quotepath=off status --porcelain --untracked-files=all -- auto-bridge 2>$null | Where-Object { $_ })) {
        $c = $l.Substring(3).Trim('"')
        if ($c -match ' -> ') { $c = ($c -split ' -> ')[-1].Trim('"') }
        if ($prefixo -and $c.StartsWith($prefixo)) { $c = $c.Substring($prefixo.Length) }
        if ($c -notlike 'auto-bridge/bridge-notes/*') { $c }
    }
    return @($fora)
}

# ── As linhas da instalação no CLAUDE.md e no .gitignore ────────────────────

$Latin1 = [Text.Encoding]::GetEncoding(28591)   # um caractere por byte: os bytes voltam iguais
$BomLatin1 = $Latin1.GetString([byte[]](0xEF, 0xBB, 0xBF))

function Split-LinhasComFim([string]$Texto) {
    # As linhas com o fim de linha de cada uma (o texto é o arquivo lido em Latin-1).
    @([regex]::Split($Texto, '(?<=\n)') | Where-Object { $_ -ne '' })
}

function Get-TextoDaLinha([string]$Linha) { $Linha.TrimEnd("`r", "`n").Replace($BomLatin1, '').Trim() }

function Get-ComAcrescimo([string]$Original, $Linhas) {
    # O que o iniciar.py grava ao acrescentar $Linhas no fim de $Original (os dois em Latin-1).
    $crlf = ([regex]::Matches($Original, "`r`n")).Count
    $lf = ([regex]::Matches($Original, "`n")).Count - $crlf
    $eol = if ($lf -gt $crlf) { "`n" } else { "`r`n" }
    $novo = $Original
    if ($novo -and -not ($novo.EndsWith("`n") -or $novo.EndsWith("`r"))) { $novo += $eol }
    return $novo + (@($Linhas) -join $eol) + $eol
}

function Get-InstalacaoNoArquivo([string]$Proj, [string]$Copia, [string]$Arquivo) {
    # Quais linhas a instalação pôs no arquivo da raiz e se foi ela que o criou. Fonte, nesta ordem:
    # o backup do iniciar (x_backup\iniciar\ da cópia, o original byte a byte); o pai do commit da
    # instalação no git; sem os dois, o arquivo que começa com as linhas da instalação foi criado por ela.
    $nossas = @($LinhasDaInstalacao[$Arquivo])
    $r = [pscustomobject]@{ Postas = @(); Criado = $false; Original = $null; Fonte = ''; Duvida = $false; Fica = '' }
    $arq = Join-Path $Proj $Arquivo
    $pastaIniciar = Join-Path $Copia 'x_backup\iniciar'
    $filtro = if ($Arquivo -eq 'CLAUDE.md') { 'CLAUDE.backup_*.md' } else { '.gitignore.backup_*' }
    $backup = @(Get-ChildItem -LiteralPath $pastaIniciar -File -Filter $filtro -ErrorAction SilentlyContinue | Sort-Object Name | Select-Object -First 1)
    if ($backup.Count -gt 0) {
        $r.Original = $Latin1.GetString([IO.File]::ReadAllBytes($backup[0].FullName))
        $antes = @(Split-LinhasComFim $r.Original | ForEach-Object { Get-TextoDaLinha $_ })
        $r.Postas = @($nossas | Where-Object { $antes -notcontains $_ })
        $r.Fonte = "o backup do iniciar ($($backup[0].Name))"
        return $r
    }
    if ((Get-GitTopo $Proj) -and (Test-GitTemCommit $Proj)) {
        $commits = @(& git -C $Proj log --format=%H '--grep=^auto-bridge: instala' -- $Arquivo 2>$null | Where-Object { $_ })
        $algum = @(& git -C $Proj log --format=%H '--grep=^auto-bridge: instala' 2>$null | Where-Object { $_ })
        if ($commits.Count -gt 0) {
            $c = $commits[-1]
            $null = & git -C $Proj rev-parse -q --verify "$c^" 2>$null
            $temPai = ($LASTEXITCODE -eq 0)
            if ($temPai) { $null = & git -C $Proj cat-file -e "$c^:./$Arquivo" 2>$null; $existia = ($LASTEXITCODE -eq 0) } else { $existia = $false }
            if ($existia) {
                $antes = @(& git -C $Proj show "$c^:./$Arquivo" 2>$null | ForEach-Object { "$_".Replace([string][char]0xFEFF, '').Trim() })
                $r.Postas = @($nossas | Where-Object { $antes -notcontains $_ })
            } else { $r.Postas = $nossas; $r.Criado = $true }
            $r.Fonte = "o commit da instalação ($($c.Substring(0, 7)))"
            return $r
        }
        if ($algum.Count -gt 0) { $r.Fonte = 'o commit da instalação, que não mudou este arquivo'; return $r }
    }
    if (Test-Path -LiteralPath $arq -PathType Leaf) {
        $linhas = @(Split-LinhasComFim ($Latin1.GetString([IO.File]::ReadAllBytes($arq))) | ForEach-Object { Get-TextoDaLinha $_ } | Where-Object { $_ })
        $inicio = @($linhas | Select-Object -First $nossas.Count)
        if ($inicio.Count -eq $nossas.Count -and -not (Compare-Object $inicio $nossas -SyncWindow 0)) {
            $r.Postas = $nossas; $r.Criado = $true; $r.Fonte = 'suposição: o arquivo começa com as linhas da instalação'
        } else {
            $r.Duvida = $true; $r.Fonte = 'sem o backup do iniciar e sem o commit da instalação'
        }
    }
    return $r
}

function Get-ArquivoSemAsLinhas([string]$Atual, $Info) {
    # O arquivo (Latin-1) sem as linhas da instalação; $null = sai (criado por ela e ficou vazio).
    if ($null -ne $Info.Original -and $Atual -ceq (Get-ComAcrescimo $Info.Original $Info.Postas)) { return $Info.Original }
    $linhas = New-Object System.Collections.ArrayList
    foreach ($l in (Split-LinhasComFim $Atual)) { [void]$linhas.Add($l) }
    foreach ($nossa in @($Info.Postas)) {
        for ($i = $linhas.Count - 1; $i -ge 0; $i--) {
            if ((Get-TextoDaLinha $linhas[$i]) -ceq $nossa) {
                $bom = $linhas[$i].StartsWith($BomLatin1)
                $linhas.RemoveAt($i)
                if ($bom -and $i -lt $linhas.Count -and -not $linhas[$i].StartsWith($BomLatin1)) { $linhas[$i] = $BomLatin1 + $linhas[$i] }
                elseif ($bom -and $linhas.Count -eq 0) { [void]$linhas.Add($BomLatin1) }
                break
            }
        }
    }
    $novo = $linhas -join ''
    if ($Info.Criado -and -not $novo.Replace($BomLatin1, '').Trim()) { return $null }
    return $novo
}

# ── O que grava, apaga ou para (os testes trocam por falsas quando precisam) ─

function Invoke-RetiradaCopiaDeSeguranca([string]$Proj, [string]$Copia, $Lista, $Dados) {
    # Copia a auto-bridge (lista já filtrada), o CLAUDE.md e o .gitignore; confere a contagem.
    New-Item -ItemType Directory -Force -Path $PastaDosBackups -ErrorAction Stop | Out-Null
    $base = Join-Path $PastaDosBackups ((Split-Path -Leaf $Proj) + '.' + (Get-Date -Format 'yyyyMMdd_HHmmss'))
    $destino = $base; $n = 2
    while (Test-Path -LiteralPath $destino) { $destino = "${base}_$n"; $n += 1 }
    New-Item -ItemType Directory -Path $destino -ErrorAction Stop | Out-Null
    $copiaDestino = Join-Path $destino 'auto-bridge'
    foreach ($rel in $Lista) {
        $alvo = "$copiaDestino\$rel"
        [void][IO.Directory]::CreateDirectory((Get-CaminhoLongo (Split-Path -Parent $alvo)))
        [IO.File]::Copy((Get-CaminhoLongo "$Copia\$rel"), (Get-CaminhoLongo $alvo), $false)
    }
    $daRaiz = 0
    foreach ($a in 'CLAUDE.md', '.gitignore') {
        if (Test-Path -LiteralPath (Join-Path $Proj $a) -PathType Leaf) { Copy-Item -LiteralPath (Join-Path $Proj $a) -Destination (Join-Path $destino $a) -ErrorAction Stop; $daRaiz += 1 }
    }
    $copiados = if (Test-Path -LiteralPath $copiaDestino) { @((Get-ArquivosDaPasta $copiaDestino).Arquivos).Count } else { 0 }
    if ($copiados -ne @($Lista).Count) { throw "a cópia tem $copiados arquivos, e a auto-bridge tem $(@($Lista).Count) (sem o .venv e os caches)" }
    $Dados['arquivos'] = $copiados
    $Dados['da_raiz'] = $daRaiz
    $Dados['hora'] = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
    [IO.File]::WriteAllText((Join-Path $destino $ArquivoDoManifesto), (ConvertTo-Json -InputObject $Dados -Depth 4), (New-Object Text.UTF8Encoding($false)))
    return $destino
}

function Invoke-RetiradaObserva([string]$Copia) {
    # Para só os processos do observa desta cópia; devolve os parados e os que ficaram.
    $parados = New-Object System.Collections.ArrayList
    $ficaram = New-Object System.Collections.ArrayList
    foreach ($p in (Get-ObservasDaCopia $Copia)) {
        $nome = "$($p.Name) (pid $($p.ProcessId))"
        Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
        [void]$parados.Add($nome)
    }
    if ($parados.Count -gt 0) {
        for ($k = 0; $k -lt 20 -and @(Get-ObservasDaCopia $Copia).Count -gt 0; $k++) { Start-Sleep -Milliseconds 250 }
        foreach ($p in (Get-ObservasDaCopia $Copia)) { [void]$ficaram.Add("$($p.Name) (pid $($p.ProcessId))") }
    }
    [pscustomobject]@{ Parados = @($parados); Ficaram = @($ficaram) }
}

function Get-PastaDoFirewall {
    if ($env:AUTO_BRIDGE_FIREWALL_PASTA) { return $env:AUTO_BRIDGE_FIREWALL_PASTA }
    return (Join-Path $env:LOCALAPPDATA 'auto-bridge')
}

function Get-FirewallDaCopia([string]$Copia) {
    # Os registros do que o acesso pela rede desta cópia fez no firewall deste computador (firewall-<porta>.json, do
    # tools-bridge\observa\firewall.ps1): a regra da porta que ele criou e as do Python que ele desligou. Só lê.
    $pasta = Get-PastaDoFirewall
    if (-not (Test-Path -LiteralPath $pasta)) { return @() }
    $lista = @()
    foreach ($f in @(Get-ChildItem -LiteralPath $pasta -Filter 'firewall-*.json' -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^firewall-\d+\.json$' })) {
        try { $d = [IO.File]::ReadAllText($f.FullName, [Text.Encoding]::UTF8) | ConvertFrom-Json } catch { continue }
        $mesma = $false
        try { $mesma = ([IO.Path]::GetFullPath("$($d.raiz)").TrimEnd('\') -ieq [IO.Path]::GetFullPath($Copia).TrimEnd('\')) } catch { }
        if ($mesma) { $lista += $d }
    }
    return $lista
}

function Get-TextoDoFirewall($Registros) {
    $partes = @()
    foreach ($d in @($Registros)) {
        if ($d.criada) { $partes += "a regra '$($d.regra)'" }
        $n = @(@($d.desligadas) | Where-Object { $_ }).Count
        if ($n) { $partes += "$n regra(s) que bloqueavam o Python $(@(@($d.desligadas) | Where-Object { $_ })[0].programa), desligadas" }
    }
    if (-not $partes.Count) { return 'nada que o auto-bridge tenha criado' }
    return ($partes -join '; ')
}

function Invoke-RetiradaFirewall([string]$Copia) {
    # O firewall.ps1 do modelo (o da cópia pode faltar ou ser antigo), pela janela de administrador do Windows: apaga a
    # regra que o auto-bridge desta cópia criou e religa as do Python que ele desligou. Devolve o código (1223 recusado).
    $ps1 = Join-Path $Raiz 'tools-bridge\observa\firewall.ps1'
    & powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $ps1 pedir-desfazer -Raiz $Copia -Pasta (Get-PastaDoFirewall) 2>&1 | Out-Null
    return [int]$LASTEXITCODE
}

function Remove-FirewallComEtapa([string]$Copia) {
    $regs = @(Get-FirewallDaCopia $Copia)
    if (-not $regs.Count) { Add-Etapa '(b) o firewall do observa' 'já estava' 'o acesso pela rede desta cópia não mexeu no firewall deste computador'; return }
    $oQue = Get-TextoDoFirewall $regs
    $c = Invoke-RetiradaFirewall $Copia
    $res = $null
    try { $res = [IO.File]::ReadAllText((Join-Path (Get-PastaDoFirewall) 'firewall-resultado.json'), [Text.Encoding]::UTF8) | ConvertFrom-Json } catch { }
    if ($c -eq 0 -and -not @(Get-FirewallDaCopia $Copia).Count) {
        $extra = if ($res -and $res.passadas) { "; $($res.passadas) seguem desligadas porque outro projeto deste computador usa o mesmo Python" } else { '' }
        Add-Etapa '(b) o firewall do observa' 'feito' "desfeito: $oQue (apagada, e as do Python religadas)$extra"
        return
    }
    $porque = if ($c -eq 1223) { 'recusado na janela do Windows' } elseif ($res -and $res.motivo) { "$($res.motivo)" } else { "o firewall.ps1 saiu com $c" }
    # o resto da desinstalação segue: o firewall não prende a pasta
    Write-Conferencia $AVISO "(b) o firewall do observa: ficou · $porque; ficou: $oQue" "para desfazer depois, num PowerShell de administrador, na pasta do modelo: powershell -NoProfile -ExecutionPolicy Bypass -File .\tools-bridge\observa\firewall.ps1 desfazer -Raiz '$Copia'"
}

function Invoke-RetiradaRegistro([string]$Copia) {
    # O registrar.py do modelo, com a cópia como alvo e o Python do modelo (o da cópia pode estar preso
    # ou faltar; o registrar.py de uma cópia antiga tiraria a ponte de outra pasta com o mesmo nome).
    Invoke-Nativo (Join-Path $Raiz 'tools-bridge\.venv\Scripts\python.exe') @((Join-Path $Raiz 'tools-bridge\ponte\registrar.py'), '--remover', '--raiz', $Copia)
}

function Invoke-RetiradaArquivo([string]$Proj, [string]$Arquivo, $Novo) {
    $alvo = Join-Path $Proj $Arquivo
    if (-not (Test-CaminhoSeguro $alvo $Proj)) { throw "caminho fora do esperado: $alvo" }
    if ($null -eq $Novo) { [IO.File]::Delete($alvo) }
    else { [IO.File]::WriteAllBytes($alvo, $Latin1.GetBytes($Novo)) }
}

function Invoke-RetiradaGit([string]$Proj, $Caminhos) {
    $copia = Join-Path $Proj 'auto-bridge'
    if (-not (Test-CaminhoSeguro $copia $Proj)) { throw "caminho fora do esperado: $copia" }
    if (Test-GitConhece $Proj 'auto-bridge') {
        $rm = Invoke-Nativo 'git' @('-C', $Proj, 'rm', '-r', '-q', '-f', '--', 'auto-bridge')
        if ($rm.Codigo -ne 0) { return $rm }
    }
    Invoke-Nativo 'git' (@('-C', $Proj, 'commit', '-q', '-m', $MensagemDaRetirada, '--') + @($Caminhos))
}

function Invoke-RetiradaPasta([string]$Copia, [string]$Proj) {
    # Apaga sem seguir atalhos de pasta (o atalho sai, o destino dele fica); devolve o que ficou.
    if (-not (Test-CaminhoSeguro $Copia $Proj)) { throw "caminho fora do esperado: $Copia" }
    $falhas = New-Object System.Collections.ArrayList
    Remove-PastaSemSeguir (New-Object IO.DirectoryInfo (Get-CaminhoLongo $Copia)) $falhas
    return @($falhas | ForEach-Object { Get-CaminhoCurto $_ })
}

function Remove-PastaSemSeguir([IO.DirectoryInfo]$Dir, $Falhas) {
    $antes = $Falhas.Count
    try { $itens = $Dir.GetFileSystemInfos() } catch { [void]$Falhas.Add($Dir.FullName); return }
    foreach ($i in $itens) {
        if ($i.Attributes -band [IO.FileAttributes]::Directory) {
            if ($i.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                try { [IO.Directory]::Delete($i.FullName, $false) } catch { [void]$Falhas.Add($i.FullName) }
            } else { Remove-PastaSemSeguir ([IO.DirectoryInfo]$i) $Falhas }
        } else {
            try {
                if ($i.Attributes -band [IO.FileAttributes]::ReadOnly) { $i.Attributes = $i.Attributes -band (-bnot [IO.FileAttributes]::ReadOnly) }
                $i.Delete()
            } catch { [void]$Falhas.Add($i.FullName) }
        }
    }
    try { $Dir.Delete($false) } catch { if ($Falhas.Count -eq $antes) { [void]$Falhas.Add($Dir.FullName) } }
}

# ── A saída ──────────────────────────────────────────────────────────────────

function Add-Etapa([string]$Texto, [string]$Situacao, [string]$Detalhe = '', [string]$Acao = '') {
    $nivel = if ($Situacao -eq 'falta') { $ERRO } else { $OK }
    if ($Situacao -eq 'falta') { $script:Faltas += 1 }
    $extra = if ($Detalhe) { " · $Detalhe" } else { '' }
    Write-Conferencia $nivel "$Texto`: $Situacao$extra" $Acao
}

function Add-Recusa([string]$Texto, [string]$Acao) {
    $script:Faltas += 1
    Write-Conferencia $ERRO "recusado: $Texto" "$Acao; nada foi mudado"
}

function Write-OQueFica($Info) {
    Write-Output ''
    Write-Output 'Fica como está:'
    Write-Output '  - o código e os outros arquivos do projeto;'
    if ($Info.Quadro) { Write-Output "  - o quadro do projeto, em $($Info.Quadro) (kanban.pasta);" }
    else { Write-Output '  - os Itens do Backlog do quadro do método, que ficava dentro da auto-bridge: estão na cópia de segurança e no histórico do git;' }
    Write-Output '  - o que o método gerou em docs\ do projeto;'
    Write-Output '  - os branches, aqui e no GitHub (o commit da retirada fica só nesta máquina até o seu próximo git push).'
    if ($Info.Backup) { Write-Output "Cópia de segurança: $($Info.Backup)" }
    Write-Output ''
    Write-Output 'O que é seu, nesta ordem:'
    $conferir = if ($Info.Prefixo) { " Para conferir, procure por $($Info.Prefixo); se aparecer, o texto do auto-bridge ainda está lá: apague-o e deixe o que for seu." } else { '' }
    Write-Output "  1. No Project deste projeto no Claude Desktop, devolva as Instruções que ele tinha antes (o soul.md colado na instalação sai).$conferir"
    $nome = if ($Info.Servidor) { "a ponte $($Info.Servidor) desta cópia" } else { 'a ponte desta cópia' }
    $abertas = if ($Info.Copia) { @(Get-PontesDaCopia $Info.Copia) } else { @() }
    if ($abertas.Count -gt 0) {
        $depois = if ($script:FaltaReiniciar) { ' e rode o mesmo comando de novo' } else { '' }
        Write-Output "  2. Reinicie o Claude Desktop pela bandeja (Sair, e abra de novo)$depois`: $nome ainda está aberta (pid $(($abertas | ForEach-Object { $_.ProcessId }) -join ', ')) e some das ferramentas depois do reinício."
    } else {
        Write-Output "  2. Não precisa reiniciar o Claude Desktop: $nome não está aberta."
    }
}

function Complete-Retirada($Info) {
    if ($Info) { Write-OQueFica $Info }
    Write-Output ''
    Write-Output "Resumo: $($script:Contagem[$OK]) $OK · $($script:Contagem[$AVISO]) $AVISO · $($script:Contagem[$ERRO]) $ERRO"
    Write-Output ''
    if ($script:Faltas -gt 0) { Write-Output "FALTA RESOLVER: $($script:Faltas)"; $script:CodigoSaida = 1 }
    elseif ($script:FaltaReiniciar) { Write-Output 'FALTA REINICIAR: reinicie o Claude Desktop e rode o mesmo comando de novo'; $script:CodigoSaida = 1 }
    elseif ($script:SoConferindo) { Write-Output 'SÓ CONFERI: nada foi mudado'; $script:CodigoSaida = 0 }
    else { Write-Output 'DESINSTALAÇÃO PRONTA'; $script:CodigoSaida = 0 }
}

# ── O fluxo ──────────────────────────────────────────────────────────────────

function Invoke-Desinstalacao([string]$ProjetoBruto, [switch]$SoConferir) {
    $script:Contagem = @{ $OK = 0; $AVISO = 0; $ERRO = 0 }
    $script:Erros = New-Object System.Collections.ArrayList
    $script:Faltas = 0
    $script:FaltaReiniciar = $false
    $script:CodigoSaida = 1
    $script:SoConferindo = [bool]$SoConferir
    $modo = if ($SoConferir) { ' · só conferir (-SoConferir): nada muda' } else { '' }
    Write-Output "uninstall · auto-bridge em $Raiz · projeto $ProjetoBruto$modo"
    Write-Output ''

    # 1. De onde foi chamado e a pasta
    if ((Read-CampoYaml (Join-Path $Raiz 'bridge.yaml') 'projeto' 'pasta') -eq '..') {
        Add-Recusa "este uninstall.ps1 é o da cópia que está dentro de um projeto ($Raiz)" 'rode o uninstall.ps1 da pasta do modelo (a pasta de onde você instalou), com -Projeto apontando para o projeto'
        Complete-Retirada $null; return
    }
    $proj = Get-ProblemaDoCaminho $ProjetoBruto
    if ($proj.StartsWith('!')) { Add-Recusa $proj.Substring(1) 'confira o caminho em $projeto e cole a caixa de novo'; Complete-Retirada $null; return }
    $copia = Join-Path $proj 'auto-bridge'
    $m = $Raiz.TrimEnd('\')
    if ((Test-Dentro $proj $m) -or (Test-Dentro $copia $m) -or (Test-Dentro $m $copia)) {
        Add-Recusa "-Projeto aponta para o próprio modelo ($m)" 'o modelo não se desinstala; escolha a pasta de um projeto'
        Complete-Retirada $null; return
    }
    $temCopia = Test-Path -LiteralPath $copia
    if ($temCopia -and ((Get-Item -LiteralPath $copia -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        Add-Recusa "$copia é um atalho de pasta, não a cópia do método" 'confira a pasta à mão'
        Complete-Retirada $null; return
    }
    $manifestos = @(Get-ManifestosDoProjeto $proj)
    $yaml = Join-Path $copia 'bridge.yaml'
    if (-not $temCopia) {
        if ($manifestos.Count -gt 0) {
            Add-Etapa 'a pasta do projeto' 'já estava' "não há nada a fazer: o auto-bridge já foi tirado desta pasta (cópia de segurança em $($manifestos[0].Pasta))"
            Complete-Retirada $null; return
        }
        Add-Recusa "a pasta $proj não tem o auto-bridge instalado (falta a pasta auto-bridge)" 'confira o caminho em $projeto'
        Complete-Retirada $null; return
    }
    if (-not (Test-Path -LiteralPath $yaml -PathType Leaf)) {
        if ($manifestos.Count -eq 0) {
            Add-Recusa "$copia não tem o bridge.yaml e não há cópia de segurança de uma retirada dela" 'não parece uma cópia do método: confira a pasta à mão'
            Complete-Retirada $null; return
        }
        Invoke-TerminarRetirada $proj $copia $manifestos[0] -SoConferir:$SoConferir
        return
    }
    if ((Read-CampoYaml $yaml 'projeto' 'pasta') -ne '..') {
        Add-Recusa "$copia não é uma cópia instalada num projeto (projeto.pasta do bridge.yaml não é '..')" 'confira a pasta à mão'
        Complete-Retirada $null; return
    }
    $info = [pscustomobject]@{
        Servidor = Read-CampoYaml $yaml 'mcp' 'servidor'
        Prefixo = Read-CampoYaml $yaml 'mcp' 'prefixo_tools'
        Quadro = $null
        Backup = $null
        Copia = $copia
    }
    $quadro = Read-CampoYaml $yaml 'kanban' 'pasta'
    if ($quadro -and $quadro -ne 'null') { $info.Quadro = $quadro }
    Add-Etapa 'a pasta do projeto' 'conferida' "auto-bridge da ponte $($info.Servidor)"

    # 2. As recusas que dependem do estado (todas de uma vez)
    $antes = $script:Faltas
    $lote = Get-LoteRodando $copia
    if ($lote) { Add-Recusa "há uma Sprint rodando na ponte $($info.Servidor) (execução $lote)" 'espere a Sprint terminar (ou pare pelo observa) e rode de novo' }
    $noGit = [bool](Get-GitTopo $proj)
    $versionada = $false
    $caminhosDoCommit = @()
    if ($noGit) {
        $op = Get-OperacaoPelaMetade $proj
        if ($op) { Add-Recusa "há um $($op.Nome) pela metade no git" "termine ou desfaça antes: $($op.Comando); depois rode de novo" }
        $versionada = (Test-GitTemCommit $proj) -and (Test-GitConhece $proj 'auto-bridge')
        foreach ($a in 'CLAUDE.md', '.gitignore') {
            $pend = @(& git -C $proj status --porcelain -- $a 2>$null | Where-Object { $_ })
            if ($pend.Count -gt 0 -and (-not (Test-Path -LiteralPath (Join-Path $proj $a) -PathType Leaf) -or -not (Test-SoLinhasDaInstalacao $proj $a))) {
                Add-Recusa "o $a da raiz tem mudanças por guardar que não são da instalação" "guarde num commit seu (git add $a ; git commit -m `"...`") ou desfaça a mudança; depois rode de novo"
            }
        }
        if ($versionada) {
            $fora = @(Get-PendentesDaCopia $proj)
            if ($fora.Count -gt 0) { Add-Recusa "a auto-bridge tem mudanças por guardar fora dos registros do método: $(Get-ListaCurta $fora)" 'guarde num commit seu ou desfaça a mudança; depois rode de novo' }
            $faltam = @(Get-GitIdentidade $proj)
            if ($faltam.Count -gt 0) { Add-Recusa "o git não tem $($faltam -join ' nem ') (quem assina o commit da retirada)" 'git config --global user.name "<seu nome>" ; git config --global user.email "<seu e-mail>" ; depois rode de novo' }
            $caminhosDoCommit = @('auto-bridge') + @('CLAUDE.md', '.gitignore' | Where-Object { Test-GitConhece $proj $_ })
        }
    }
    $pyModelo = Join-Path $Raiz 'tools-bridge\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $pyModelo -PathType Leaf)) { Add-Recusa "falta o Python do modelo ($pyModelo), que tira o registro da ponte" 'rode no modelo: powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 ; depois rode de novo' }
    $lista = $null
    try { $lista = Get-ArquivosDaPasta $copia -ComExclusoes } catch { Add-Recusa "não deu para ler a pasta auto-bridge ($($_.Exception.Message))" 'feche o que estiver usando a pasta e rode de novo' }
    if ($script:Faltas -gt $antes) { Complete-Retirada $null; return }
    foreach ($at in $lista.Atalhos) { Write-Conferencia $AVISO "auto-bridge\$at é um atalho de pasta: sai só o atalho, o destino dele fica e não entra na cópia de segurança" }

    $planos = [ordered]@{}
    foreach ($a in 'CLAUDE.md', '.gitignore') {
        $planos[$a] = Get-InstalacaoNoArquivo $proj $copia $a
        if ($planos[$a].Duvida) { Write-Conferencia $AVISO "não deu para saber quais linhas a instalação pôs no $a ($($planos[$a].Fonte)): ele fica como está" "confira à mão e tire as linhas do método que sobrarem: $(@($LinhasDaInstalacao[$a]) -join ', ')" }
    }
    $gi = $planos['.gitignore']
    if (@($gi.Postas) -contains '__pycache__/') {
        $pyc = Get-PycacheDoProjeto $proj
        if ($pyc) {
            $gi.Postas = @($gi.Postas | Where-Object { $_ -ne '__pycache__/' })
            $gi.Fica = "fica __pycache__/: o projeto tem a pasta $pyc, fora da auto-bridge; sem a linha, o cache do Python entraria no git"
        }
    }
    if ($noGit -and (Test-GitTemCommit $proj)) {
        $outros = @(Get-OutrosBranchesComACopia $proj)
        if ($outros.Count -gt 0) {
            Write-Conferencia $AVISO "a retirada vale só no $(Get-RamoDoProjeto $proj): outros branches locais ainda têm a auto-bridge: $($outros -join ', ')" "junte ao branch principal o que falta desses branches e rode o uninstall no principal (um branch juntado depois da retirada traz a auto-bridge de volta)"
        }
    }
    $observas = @(Get-ObservasDaCopia $copia)

    if ($SoConferir) {
        Add-Etapa '(a) a cópia de segurança' 'faria' "$(@($lista.Arquivos).Count) arquivos da auto-bridge (sem o .venv e os caches), o CLAUDE.md e o .gitignore, em $PastaDosBackups\$(Split-Path -Leaf $proj).<data>"
        Add-Etapa '(b) o observa da cópia' 'faria' $(if ($observas.Count -gt 0) { "pararia $(($observas | ForEach-Object { "$($_.Name) (pid $($_.ProcessId))" }) -join ', ')" } else { 'não está no ar: nada a parar' })
        $regs = @(Get-FirewallDaCopia $copia)
        Add-Etapa '(b) o firewall do observa' 'faria' $(if ($regs.Count) { "desfaria, numa janela de administrador do Windows: $(Get-TextoDoFirewall $regs)" } else { 'nada: o acesso pela rede desta cópia não mexeu no firewall deste computador' })
        Add-Etapa '(c) o registro da ponte no Claude Desktop' 'faria' "registrar.py --remover ($($info.Servidor)), só se o registro for o desta cópia"
        foreach ($a in $planos.Keys) {
            $p = $planos[$a]
            $txt = if (@($p.Postas).Count -eq 0) { 'nada a tirar' } elseif ($p.Criado) { "tiraria $(@($p.Postas) -join ', '); criado pela instalação: sai se ficar vazio" } else { "tiraria $(@($p.Postas) -join ', ')" }
            if ($p.Fonte) { $txt += " (pela fonte: $($p.Fonte))" }
            if ($p.Fica) { $txt += "; $($p.Fica)" }
            Add-Etapa "(d) o $a da raiz" 'faria' $txt
        }
        $gitTxt = if ($versionada) { "git rm da auto-bridge e o commit `"$MensagemDaRetirada`" no $(Get-RamoDoProjeto $proj), sem envio" } elseif ($noGit) { 'a auto-bridge nunca foi para o git: sem commit' } else { 'a pasta não tem git: sem commit' }
        Add-Etapa '(e) o git' 'faria' $gitTxt
        Add-Etapa '(f) o que sobra da auto-bridge' 'faria' "apagaria a pasta auto-bridge$(Get-AvisoDaPonteAberta $copia $info.Servidor)"
        Complete-Retirada $info; return
    }

    # a. A cópia de segurança
    $dados = [ordered]@{ projeto = $proj; copia = $copia; servidor = $info.Servidor; prefixo = $info.Prefixo; arquivos = 0; da_raiz = 0; hora = '' }
    try {
        $info.Backup = Invoke-RetiradaCopiaDeSeguranca $proj $copia $lista.Arquivos $dados
        Add-Etapa '(a) a cópia de segurança' 'feito' "$($dados.arquivos) arquivos da auto-bridge conferidos e $($dados.da_raiz) da raiz, em $($info.Backup)"
    } catch {
        Add-Etapa '(a) a cópia de segurança' 'falta' "falhou ($($_.Exception.Message)); nada foi mudado no projeto" "confira o espaço em disco e a pasta $PastaDosBackups e rode de novo (a cópia pela metade, se houver, fica onde está)"
        Complete-Retirada $null; return
    }

    # b. O observa e o que o acesso pela rede dele fez no firewall
    Stop-ObservaComEtapa $copia
    if (-not $script:ObservaParou) { Complete-Retirada $info; return }
    Remove-FirewallComEtapa $copia

    # c. O registro da ponte
    $r = Invoke-RetiradaRegistro $copia
    # o pedido de reinício do registrar.py não se repete: "O que é seu" diz se precisa, pela ponte aberta
    foreach ($l in @($r.Linhas | Where-Object { "$_" -notmatch '^AVISO Reinicie o Claude Desktop' })) { Write-Output "   │ $l" }
    $deOutra = @($r.Linhas | Where-Object { "$_" -match 'aponta para outro servidor\.py' })
    if ($r.Codigo -eq 0 -and $deOutra.Count -gt 0) {
        $outroPy = if ("$($deOutra[0])" -match 'outro servidor\.py \((.+?)\), não para') { $Matches[1] } else { '?' }
        Write-Conferencia $AVISO "(c) o registro da ponte no Claude Desktop: ficou · a ponte $($info.Servidor) registrada é a de outra pasta ($outroPy), não a desta cópia: ficou como está"
    }
    elseif ($r.Codigo -eq 0 -and @($r.Linhas | Where-Object { "$_" -match 'não estava registrado' }).Count -gt 0) { Add-Etapa '(c) o registro da ponte no Claude Desktop' 'já estava' 'não estava registrada' }
    elseif ($r.Codigo -eq 0) { Add-Etapa '(c) o registro da ponte no Claude Desktop' 'feito' "$($info.Servidor) removida, com backup da configuração; vale depois do reinício" }
    elseif (@($r.Linhas | Where-Object { "$_" -match 'não encontrado neste usuário' }).Count -gt 0) { Add-Etapa '(c) o registro da ponte no Claude Desktop' 'já estava' 'o Claude Desktop não foi encontrado neste usuário: não há registro a tirar' }
    else {
        Add-Etapa '(c) o registro da ponte no Claude Desktop' 'falta' (Get-LinhaDeErro $r) 'resolva o que a linha diz e rode de novo (o projeto ainda não mudou; só o observa parou)'
        Complete-Retirada $info; return
    }

    # d. As linhas da instalação
    foreach ($a in $planos.Keys) {
        $p = $planos[$a]
        $arq = Join-Path $proj $a
        $fica = if ($p.Fica) { "; $($p.Fica)" } else { '' }
        if (@($p.Postas).Count -eq 0 -or -not (Test-Path -LiteralPath $arq -PathType Leaf)) { Add-Etapa "(d) o $a da raiz" 'já estava' "nenhuma linha da instalação a tirar$fica"; continue }
        $atual = $Latin1.GetString([IO.File]::ReadAllBytes($arq))
        $novo = Get-ArquivoSemAsLinhas $atual $p
        if ($null -ne $novo -and $novo -ceq $atual) { Add-Etapa "(d) o $a da raiz" 'já estava' "nenhuma linha da instalação a tirar$fica"; continue }
        try {
            Invoke-RetiradaArquivo $proj $a $novo
            $txt = if ($null -eq $novo) { 'criado pela instalação e vazio sem as linhas dela: saiu' } else { "tiradas $(@($p.Postas) -join ', ')" }
            Add-Etapa "(d) o $a da raiz" 'feito' "$txt$fica"
        } catch {
            Add-Etapa "(d) o $a da raiz" 'falta' $_.Exception.Message 'feche o que estiver usando o arquivo e rode de novo'
            Complete-Retirada $info; return
        }
    }

    # e. O git
    if (-not $noGit) { Add-Etapa '(e) o git' 'pulado' 'a pasta não tem git' }
    elseif (-not $versionada) { Add-Etapa '(e) o git' 'pulado' 'a auto-bridge nunca foi para o git (sem o commit da instalação)' }
    else {
        $ramo = Get-RamoDoProjeto $proj
        $r = Invoke-RetiradaGit $proj $caminhosDoCommit
        if ($r.Codigo -eq 0) { Add-Etapa '(e) o git' 'feito' "commit `"$MensagemDaRetirada`" no $ramo, sem envio" }
        else {
            Write-Linhas $r
            Add-Etapa '(e) o git' 'falta' (Get-LinhaDeErro $r) "rode à mão, na pasta do projeto: git commit -m `"$MensagemDaRetirada`" -- $($caminhosDoCommit -join ' ') ; depois rode este comando de novo"
            Complete-Retirada $info; return
        }
    }

    # f. O que sobrou
    Remove-SobraComEtapa $copia $proj $info.Servidor
    Complete-Retirada $info
}

function Get-RamoDoProjeto([string]$Proj) {
    $ramo = Get-PrimeiraLinha (& git -C $Proj symbolic-ref --short -q HEAD 2>$null)
    if ($ramo) { return "branch $ramo" }
    return "commit solto $(Get-PrimeiraLinha (& git -C $Proj rev-parse --short HEAD 2>$null)) (HEAD fora de um branch)"
}

function Stop-ObservaComEtapa([string]$Copia) {
    # As linhas saem pelo pipeline; o resultado vai em $script:ObservaParou.
    $script:ObservaParou = $false
    $r = Invoke-RetiradaObserva $Copia
    if (@($r.Ficaram).Count -gt 0) {
        Add-Etapa '(b) o observa da cópia' 'falta' "não parou: $(@($r.Ficaram) -join ', ')" 'feche o observa (start.ps1 stop, na cópia) e rode de novo'
        return
    }
    $script:ObservaParou = $true
    if (@($r.Parados).Count -gt 0) { Add-Etapa '(b) o observa da cópia' 'feito' "parado: $(@($r.Parados) -join ', ')" }
    else { Add-Etapa '(b) o observa da cópia' 'já estava' 'não estava no ar' }
}

function Get-AvisoDaPonteAberta([string]$Copia, [string]$Servidor) {
    # Para o -SoConferir: o trecho que diz que a ponte desta cópia está aberta (vazio, se não está).
    $abertas = @(Get-PontesDaCopia $Copia)
    if ($abertas.Count -eq 0) { return '' }
    return "; a ponte $Servidor desta cópia está aberta (pid $(($abertas | ForEach-Object { $_.ProcessId }) -join ', ')): o que ela prende só sai depois do reinício do Claude Desktop"
}

function Remove-SobraComEtapa([string]$Copia, [string]$Proj, [string]$Servidor) {
    $etapa = '(f) o que sobra da auto-bridge'
    if (-not (Test-Path -LiteralPath $Copia)) { Add-Etapa $etapa 'já estava' 'a pasta já tinha saído'; return }
    try { $ficou = @(Invoke-RetiradaPasta $Copia $Proj) }
    catch { $ficou = @("$Copia ($($_.Exception.Message))") }
    if ($ficou.Count -eq 0 -and -not (Test-Path -LiteralPath $Copia)) { Add-Etapa $etapa 'feito' 'a pasta auto-bridge saiu'; return }
    $lista = "o Windows não deixou apagar $($ficou.Count) item(ns): $(Get-ListaCurta $ficou 3)"
    $causa = Get-CausaDasSobras $ficou $Copia
    $ponte = "a ponte $Servidor desta cópia, aberta pelo Claude Desktop (pid $($causa.Ponte -join ', '))"
    if ($causa.SoPonte) {
        $script:FaltaReiniciar = $true
        Write-Conferencia $AVISO "$etapa`: falta reiniciar · $lista; quem prende é $ponte" 'reinicie o Claude Desktop pela bandeja (Sair, e abra de novo) e rode o mesmo comando de novo'
        return
    }
    $quem = @()
    if ($causa.Ponte.Count -gt 0) { $quem += $ponte }
    if ($causa.Outros.Count -gt 0) { $quem += "outro programa: $(($causa.Outros | ForEach-Object { Get-NomeDoProcesso $_ }) -join ', ')" }
    if ($causa.SemResposta -gt 0) { $quem += "$($causa.SemResposta) item(ns) sem resposta do Windows sobre quem prende" }
    $acoes = @()
    if ($causa.Outros.Count -gt 0 -or $causa.SemResposta -gt 0) { $acoes += 'feche o programa que usa a pasta auto-bridge (um terminal, editor ou explorador aberto nela)' }
    if ($causa.Ponte.Count -gt 0 -or ($causa.PonteAberta -and $causa.SemResposta -gt 0)) { $acoes += 'reinicie o Claude Desktop pela bandeja (Sair, e abra de novo)' }
    Add-Etapa $etapa 'falta' "$lista; quem prende: $($quem -join '; ')" "$($acoes -join '; ') e rode o mesmo comando de novo"
}

function Invoke-TerminarRetirada([string]$Proj, [string]$Copia, $Manifesto, [switch]$SoConferir) {
    # A segunda rodada: a retirada já passou do commit; só falta o que sobrou da pasta.
    $info = [pscustomobject]@{ Servidor = "$($Manifesto.Dados.servidor)"; Prefixo = "$($Manifesto.Dados.prefixo)"; Quadro = $null; Backup = $Manifesto.Pasta; Copia = $Copia }
    Add-Etapa 'a pasta do projeto' 'conferida' "a retirada já foi feita até o commit (cópia de segurança em $($Manifesto.Pasta)); falta só o que sobrou da auto-bridge"
    if ($SoConferir) {
        Add-Etapa '(f) o que sobra da auto-bridge' 'faria' "apagaria a pasta auto-bridge$(Get-AvisoDaPonteAberta $Copia $info.Servidor)"
        Complete-Retirada $info; return
    }
    Add-Etapa '(a) a cópia de segurança' 'já estava' 'feita na rodada anterior'
    Stop-ObservaComEtapa $Copia
    if (-not $script:ObservaParou) { Complete-Retirada $info; return }
    foreach ($e in '(c) o registro da ponte no Claude Desktop', '(d) o CLAUDE.md e o .gitignore da raiz') { Add-Etapa $e 'já estava' 'feito na rodada anterior' }
    # o commit da rodada anterior pode ter falhado depois do git rm: a auto-bridge ainda no último commit
    $noHead = (Get-GitTopo $Proj) -and (Test-GitTemCommit $Proj) -and @(& git -C $Proj ls-tree -r --name-only HEAD -- auto-bridge 2>$null | Where-Object { $_ }).Count -gt 0
    if ($noHead) {
        $faltam = @(Get-GitIdentidade $Proj)
        if ($faltam.Count -gt 0) {
            Add-Etapa '(e) o git' 'falta' "o git não tem $($faltam -join ' nem ') (quem assina o commit da retirada)" 'git config --global user.name "<seu nome>" ; git config --global user.email "<seu e-mail>" ; depois rode de novo'
            Complete-Retirada $info; return
        }
        $caminhos = @('auto-bridge') + @('CLAUDE.md', '.gitignore' | Where-Object { (Test-GitConhece $Proj $_) -or @(& git -C $Proj ls-tree --name-only HEAD -- $_ 2>$null | Where-Object { $_ }).Count -gt 0 })
        $ramo = Get-RamoDoProjeto $Proj
        $r = Invoke-RetiradaGit $Proj $caminhos
        if ($r.Codigo -ne 0) {
            Write-Linhas $r
            Add-Etapa '(e) o git' 'falta' (Get-LinhaDeErro $r) "rode à mão, na pasta do projeto: git commit -m `"$MensagemDaRetirada`" -- $($caminhos -join ' ') ; depois rode este comando de novo"
            Complete-Retirada $info; return
        }
        Add-Etapa '(e) o git' 'feito' "commit `"$MensagemDaRetirada`" no $ramo, sem envio"
    } else { Add-Etapa '(e) o git' 'já estava' 'feito na rodada anterior' }
    Remove-SobraComEtapa $Copia $Proj $info.Servidor
    Complete-Retirada $info
}

if (-not $UninstallCarregado) {
    $codificacaoAntes = [Console]::OutputEncoding
    try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }
    try { Invoke-Desinstalacao $Projeto -SoConferir:$SoConferir }
    finally { try { [Console]::OutputEncoding = $codificacaoAntes } catch { } }
    exit $script:CodigoSaida
}
