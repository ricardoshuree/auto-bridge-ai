# acompanhar.ps1 · a ponte ao vivo
#
# Mostra, com cores, o que o Claude Code da ponte está fazendo: lê o eventos.jsonl da execução
# mais recente (ou a de -Id) e mostra cada linha nova assim que chega. Toda linha começa com data
# e hora (dd/MM HH:mm:ss), inclusive cabeçalho, batimento, PAROU e fim: a do evento, a
# do fim gravada no estado.json ou, sem ela, a do computador. O texto final ("Final") só aparece
# se for diferente do último texto do Claude. Sem evento novo há 2 min: linha de batimento (confere se o processo está
# vivo). Processo morto com estado "rodando": linha PAROU, com o último evento e o primeiro item
# sem [x] do bridge-notes\andamento.md. No fim: "terminou (custo, duração)" e espera uma tecla.
# Etapa e lote: gravados pela ponte no pedido.json no momento da entrega (linha
# "Fase: N · Lote: M" ou "Onda: N · Lote: M" do último bilhete do chat); vão no título da janela e
# na linha Início, em laranja #D97757 (sem cor de 24 bits no console: DarkYellow). Sem o dado:
# "? · Lote ?".
# Comando Bash gravado como "Ferramenta Bash: …" (execuções antigas) aparece como Comando, só até
# o heredoc.
# Campos a mais dos eventos (agente do subagente, cmd do comando e do retorno) são
# lidos e não mudam a saída: a chamada de um subagente (tipo subagente) aparece como a linha
# "Ferramenta" de antes, e o fim dele (subagente_fim) não aparece, como antes.
# Retorno de teste com falha ("N failed", "error") sai em vermelho mesmo sem erro gravado; nunca em verde.
# Tokens e modelo, só com fonte: o modelo na linha Início (do evento inicio da sessão); rodando, o
# batimento diz que os tokens só chegam no fim; no fim, a linha "terminou" traz o modelo e os tokens do
# estado.json. O que falta sai "—", com o motivo entre parênteses. Nada é estimado.
# Esta janela é opção (janela=true no entregar e no responder): a tela padrão
# é a página Ao vivo do observa, que a ponte abre pelo start.ps1.
# Fechar esta janela não para nada: o executor da ponte segue sozinho.
#
# Uso, na raiz do auto-bridge (a ponte passa -Execucoes e -Andamento lidos do bridge.yaml):
#   .\tools-bridge\ponte\acompanhar.ps1                 (execução mais recente)
#   .\tools-bridge\ponte\acompanhar.ps1 -Id 20261206-124858-046cd0
# Sem -Execucoes e -Andamento: <raiz do auto-bridge>\bridge-notes\execucoes e \andamento.md.
#
# Parâmetros para os testes: -Execucoes (pasta das execuções), -Andamento (andamento.md),
# -UmaVez (mostra o que há, confere e sai sem esperar), -BatimentoSeg, -IntervaloSeg, -MaxSeg,
# -SemCor, -Cor24 (auto, sim ou nao: força a cor de 24 bits ligada ou desligada).

param(
    [string]$Id = "",
    [string]$Execucoes = "",
    [string]$Andamento = "",
    [switch]$UmaVez,
    [double]$BatimentoSeg = 120,
    [double]$IntervaloSeg = 1,
    [double]$MaxSeg = 0,
    [switch]$SemCor,
    [ValidateSet("auto", "sim", "nao")]
    [string]$Cor24 = "auto"
)

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
$utf8 = New-Object System.Text.UTF8Encoding($false)

$Notas = Join-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) "bridge-notes"
if (-not $Execucoes) { $Execucoes = Join-Path $Notas "execucoes" }
if (-not $Andamento) { $Andamento = Join-Path $Notas "andamento.md" }

$Rotulos = @{
    "entregue"   = @("Entregue",   "DarkCyan")
    "inicio"     = @("Início",     "Laranja")
    "texto"      = @("Claude",     "White")
    "leitura"    = @("Leitura",    "Gray")
    "edicao"     = @("Edição",     "Yellow")
    "comando"    = @("Comando",    "Cyan")
    "retorno"    = @("Resultado",  "Green")
    "commit"     = @("Commit",     "Magenta")
    "ferramenta" = @("Ferramenta", "DarkGray")
    "subagente"  = @("Ferramenta", "DarkGray")
    "aviso"      = @("Aviso",      "DarkYellow")
    "erro"       = @("Erro",       "Red")
    "parar"      = @("Parada",     "DarkYellow")
    "parado"     = @("Parada",     "DarkYellow")
    "resultado"  = @("Final",      "White")
    "fim"        = @("Fim",        "Green")
}
$Finais = @("esperando resposta", "terminado", "parado", "erro")

$Esc = [char]27
$LaranjaRgb = "$Esc[38;2;217;119;87m"  # #D97757
$TemCor24 = switch ($Cor24) {
    "sim" { $true }
    "nao" { $false }
    default { try { [bool]$Host.UI.SupportsVirtualTerminal } catch { $false } }
}

function Escrever([string]$texto, [string]$cor = "Gray") {
    if ($SemCor) { Write-Output $texto; return }
    if ($cor -eq "Laranja") {
        if ($TemCor24) { Write-Host ($LaranjaRgb + $texto + "$Esc[0m"); return }
        $cor = "DarkYellow"
    }
    Write-Host $texto -ForegroundColor $cor
}

function Cor-Do-Retorno($ev) {
    # Falha nunca em verde: erro gravado, "N failed" com N > 0 ou "error(s)" fora de "0 errors" e
    # "no errors" (pytest num pipe sai com 0 e grava erro=false) → vermelho, a cor de falha.
    $t = "$($ev.texto)"
    if ($ev.erro -or $t -match '\b[1-9]\d* failed' -or $t -match '(?<!\b0 )(?<!\bno )\berrors?\b') { return "Red" }
    return "Green"
}

function Hora-Agora { (Get-Date).ToString("dd/MM HH:mm:ss") }

function Para-Data($valor) {
    # hora ISO gravada pela ponte → DateTimeOffset. O ConvertFrom-Json do PowerShell 7 já entrega
    # um DateTime (e o [string] dele sairia MM/dd): aceita os dois; texto lido sem cultura local.
    if ($valor -is [datetime]) { return [DateTimeOffset]$valor }
    return [DateTimeOffset]::Parse([string]$valor, [Globalization.CultureInfo]::InvariantCulture)
}

function Hora-De($iso) {
    # hora ISO gravada pela ponte, em dd/MM HH:mm:ss local; vazia ou ilegível: a do computador
    if (-not $iso) { return Hora-Agora }
    try { return (Para-Data $iso).LocalDateTime.ToString("dd/MM HH:mm:ss") }
    catch { return Hora-Agora }
}

function Hora-Do-Evento($ev) { return Hora-De $ev.hora }

function Linha([string]$hora, [string]$rotulo, [string]$texto) {
    return ("{0}  {1,-10} {2}" -f $hora, $rotulo, $texto)
}

function Cortar([string]$texto, [int]$n = 100) {
    $linhas = @(($texto -split "`r?`n") | Where-Object { $_.Trim() })
    if ($linhas.Count -eq 0) { return "" }
    $t = $linhas[0].Trim()
    if ($linhas.Count -gt 1) { $t += " …" }
    if ($t.Length -gt $n) { $t = $t.Substring(0, $n - 1) + "…" }
    return $t
}

$ultimoTexto = $null  # o último texto do Claude mostrado, para não repetir no "Final"
$EtapaLote = "? · Sprint ?"  # trocado pela etapa e Sprint da execução, depois de escolhê-la (o nome da tela: Sprint, Release)

function Comando-Antigo([string]$texto) {
    # "Bash: python - <<'EOF' p=... (tudo numa linha)" → "python - <<'EOF' …"; $null se não for
    if ($texto -notmatch '^(Bash|PowerShell): (.+)$') { return $null }
    $cmd = $Matches[2]
    if ($cmd -match "^(.*?<<-?\s*['`"]?\w+['`"]?)\s+\S") { return $Matches[1] + " …" }
    return $cmd
}

function Mostrar-Evento($ev) {
    $tipo = [string]$ev.tipo
    if ($tipo -eq "subagente_fim") { return }  # o fim do subagente não tinha linha: a saída não muda
    $bruto = [string]$ev.texto
    if ($tipo -eq "ferramenta") {
        $antigo = Comando-Antigo $bruto
        if ($null -ne $antigo) { $tipo = "comando"; $bruto = $antigo }
    }
    if ($tipo -eq "inicio") { $bruto = "$EtapaLote · $bruto · $(Modelo-Do-Inicio $ev)" }
    $par = $Rotulos[$tipo]
    if (-not $par) { $par = @($tipo, "Gray") }
    $limite = 100
    if ($tipo -eq "texto" -or $tipo -eq "resultado") { $limite = 300 }
    if ($tipo -eq "inicio") { $limite = 200 }  # etapa, lote, sessão e modelo, sem corte
    $texto = Cortar $bruto $limite
    if ($tipo -eq "texto") { $script:ultimoTexto = $texto }
    if ($tipo -eq "resultado" -and $texto -eq $script:ultimoTexto) { return }  # já está na linha "Claude"
    $cor = $par[1]
    if ($tipo -eq "retorno") { $cor = Cor-Do-Retorno $ev }
    Escrever (Linha (Hora-Do-Evento $ev) $par[0] $texto) $cor
}

function Ler-Json([string]$caminho) {
    if (-not (Test-Path -LiteralPath $caminho)) { return $null }
    try { return [System.IO.File]::ReadAllText($caminho, $utf8) | ConvertFrom-Json }
    catch { return $null }
}

function Primeiro-Pendente {
    if (-not (Test-Path -LiteralPath $Andamento)) { return $null }
    $dentro = $false
    foreach ($l in [System.IO.File]::ReadAllLines($Andamento, $utf8)) {
        if ($l -match '^## ') { $dentro = $l -match '^## Itens d(o lote|a Sprint) atual'; continue }
        if ($dentro -and $l -match '^\s*[-*]\s*\[ \]\s*(.+)$') { return $Matches[1].Trim() }
    }
    return $null
}

function Processo-Vivo($processo) {
    if (-not $processo) { return $false }
    return [bool](Get-Process -Id ([int]$processo) -ErrorAction SilentlyContinue)
}

function Duracao($est) {
    try {
        $ini = Para-Data $est.inicio
        $fim = if ($est.fim) { Para-Data $est.fim } else { [DateTimeOffset]::Now }
        $min = [int][Math]::Round(($fim - $ini).TotalMinutes)
        if ($min -ge 60) { return ("{0} h {1:00} min" -f [int][Math]::Floor($min / 60), ($min % 60)) }
        return "$min min"
    } catch { return "?" }
}

$PtBr = [Globalization.CultureInfo]::GetCultureInfo("pt-BR")
$TokensSoNoFim = "tokens — (só no fim: o Agent SDK manda os tokens no resultado final)"

function Modelo-Do-Inicio($ev) {
    if ($ev.modelo) { return "modelo $($ev.modelo)" }
    return "modelo — (a sessão não mandou o modelo no evento inicio)"
}

function Tokens-E-Modelo($est) {
    # do estado.json, no fim: modelo (gravado no início) e tokens (gravados com o resultado do SDK)
    $m = if ($est.modelo) { "modelo $($est.modelo)" } else { "modelo — (o estado.json não tem o modelo)" }
    $t = $est.tokens
    if ($t) {
        $partes = @()
        foreach ($par in @(@("entrada", "entrada"), @("saida", "saída"), @("cache_criado", "cache criado"), @("cache_lido", "cache lido"))) {
            $v = $t.($par[0])
            $n = if ($null -eq $v) { "—" } else { ([double]$v).ToString("N0", $PtBr) }
            $partes += "$($par[1]) $n"
        }
        $tt = "tokens " + ($partes -join ", ")
    } elseif ($est.PSObject.Properties.Name -contains "tokens") {
        $tt = "tokens — (o resultado final do Agent SDK veio sem os tokens)"
    } elseif ($null -ne $est.custo_usd -or $null -ne $est.turnos) {
        $tt = "tokens — (execução antiga: o estado.json dela não guarda os tokens)"
    } else {
        $tt = "tokens — (a execução acabou sem o resultado final do Agent SDK)"
    }
    return "$m · $tt"
}

function Custo($est) {
    if ($null -eq $est.custo_usd) { return "custo ?" }
    return ("custo US$ {0}" -f ([double]$est.custo_usd).ToString("0.00", [Globalization.CultureInfo]::GetCultureInfo("pt-BR")))
}

# ── Qual execução ────────────────────────────────────────────────────────────
if ($Id) {
    $pasta = Join-Path $Execucoes $Id
    if (-not (Test-Path -LiteralPath $pasta)) {
        Escrever (Linha (Hora-Agora) "ERRO" "Execução $Id não encontrada em $Execucoes") "Red"
        exit 1
    }
} else {
    $ultima = Get-ChildItem -LiteralPath $Execucoes -Directory -ErrorAction SilentlyContinue |
        Sort-Object Name | Select-Object -Last 1
    if (-not $ultima) {
        Escrever (Linha (Hora-Agora) "ERRO" "Nenhuma execução da ponte em $Execucoes") "Red"
        exit 1
    }
    $pasta = $ultima.FullName
}
$execId = Split-Path $pasta -Leaf
# etapa e lote desta execução: pedido.json (gravado na entrega); sem ele, estado.json; sem os dois: ?
$fonte = Ler-Json (Join-Path $pasta "pedido.json")
if (-not ($fonte -and $fonte.lote)) { $fonte = Ler-Json (Join-Path $pasta "estado.json") }
$etapa = if ($fonte -and $fonte.etapa) { [string]$fonte.etapa } else { "?" }
$lote = if ($fonte -and $fonte.lote) { [string]$fonte.lote } else { "?" }
$EtapaLote = "$($etapa -replace '^Onda ', 'Release ') · Sprint $lote"
try { $Host.UI.RawUI.WindowTitle = "Ponte ao vivo · $EtapaLote" } catch { }
Escrever (Linha (Hora-Agora) "Ponte" ("ao vivo · execução {0} · fechar esta janela não para nada" -f $execId)) "DarkCyan"

$arquivo = Join-Path $pasta "eventos.jsonl"
$posicao = [long]0
$resto = ""
$ultimoEvento = $null
$ultimaNovidade = Get-Date
$ultimoBatimento = Get-Date
$inicioAqui = Get-Date

function Ler-Novos {
    # lê do ponto onde parou, sem travar o arquivo que o executor está gravando
    if (-not (Test-Path -LiteralPath $arquivo)) { return @() }
    $fs = [System.IO.File]::Open($arquivo, 'Open', 'Read', 'ReadWrite')
    try {
        if ($fs.Length -lt $script:posicao) { $script:posicao = 0; $script:resto = "" }
        [void]$fs.Seek($script:posicao, 'Begin')
        $sr = New-Object System.IO.StreamReader($fs, $utf8)
        $novo = $sr.ReadToEnd()
        $script:posicao = $fs.Length
    } finally { $fs.Dispose() }
    if (-not $novo) { return @() }
    $tudo = $script:resto + $novo
    $partes = $tudo -split "`n"
    $script:resto = $partes[-1]  # linha ainda incompleta fica para a próxima volta
    $eventos = @()
    foreach ($p in $partes[0..($partes.Count - 2)]) {
        if (-not $p.Trim()) { continue }
        try { $eventos += ($p | ConvertFrom-Json) }
        catch { $eventos += [pscustomobject]@{ hora = ""; tipo = "aviso"; texto = "linha ilegível no eventos.jsonl" } }
    }
    return $eventos
}

function Terminar([int]$codigo) {
    if (-not $UmaVez) {
        Escrever (Linha (Hora-Agora) "..." "Aperte uma tecla para fechar.") "DarkGray"
        try { [void][Console]::ReadKey($true) } catch { Read-Host | Out-Null }
    }
    exit $codigo
}

while ($true) {
    foreach ($ev in @(Ler-Novos)) {
        Mostrar-Evento $ev
        $ultimoEvento = $ev
        $ultimaNovidade = Get-Date
        $ultimoBatimento = Get-Date
    }

    $est = Ler-Json (Join-Path $pasta "estado.json")
    $estado = if ($est) { [string]$est.estado } else { "" }

    # PAROU: o ponte_andamento já gravou, ou "rodando" com o processo morto
    $parou = $null
    if ($est -and $est.parou) {
        $parou = $est.parou
    } elseif ($estado -eq "rodando" -and $est.pid -and -not (Processo-Vivo $est.pid)) {
        $hora = if ($ultimoEvento) { (Hora-Do-Evento $ultimoEvento).Substring(6) } else { "?" }
        $parou = [pscustomobject]@{ ultimo_evento = $hora; primeiro_pendente = (Primeiro-Pendente) }
    }
    if ($parou) {
        $pend = if ($parou.primeiro_pendente) { "$($parou.primeiro_pendente) sem [x]" } else { "nenhuma tarefa sem [x]" }
        $ult = if ($parou.ultimo_evento) { [string]$parou.ultimo_evento } else { "?" }
        $horaParou = if ($parou.hora) { Hora-De $parou.hora } else { Hora-Agora }
        Escrever (Linha $horaParou "PAROU" ("o processo não existe mais · último evento {0} · {1}" -f $ult, $pend)) "Red"
        Terminar 2
    }

    if ($Finais -contains $estado) {
        $motivo = if ($est.motivo) { " · $($est.motivo)" } elseif ($est.erro) { " · $($est.erro)" } else { "" }
        $cor = if ($estado -eq "erro") { "Red" } else { "Green" }
        # hora real do fim (estado.json), não a hora em que esta janela foi aberta
        $horaFim = if ($est.fim) { Hora-De $est.fim }
                   elseif ($est.parado_em) { Hora-De $est.parado_em }
                   elseif ($ultimoEvento) { Hora-Do-Evento $ultimoEvento }
                   else { Hora-Agora }
        Escrever (Linha $horaFim "..." ("terminou ({0}, {1}) · estado {2}{3} · {4}" -f (Custo $est), (Duracao $est), $estado, $motivo, (Tokens-E-Modelo $est))) $cor
        Terminar 0
    }

    $agora = Get-Date
    if (($agora - $ultimoBatimento).TotalSeconds -ge $BatimentoSeg) {
        $ultimoBatimento = $agora
        $min = [int][Math]::Floor(($agora - $ultimaNovidade).TotalMinutes)
        $ult = if ($ultimoEvento) { Cortar ([string]$ultimoEvento.texto) 60 } else { "nenhum evento ainda" }
        if ($estado -eq "rodando" -and $est.pid -and (Processo-Vivo $est.pid)) {
            Escrever (Linha (Hora-Agora) "..." ("ainda rodando · sem novidade há {0} min · último: {1} · {2}" -f $min, $ult, $TokensSoNoFim)) "DarkGray"
        } else {
            Escrever (Linha (Hora-Agora) "..." ("sem novidade há {0} min · estado: {1} · último: {2}" -f $min, $estado, $ult)) "DarkGray"
        }
    }

    if ($UmaVez) { exit 0 }
    if ($MaxSeg -gt 0 -and ((Get-Date) - $inicioAqui).TotalSeconds -ge $MaxSeg) { exit 0 }
    Start-Sleep -Milliseconds ([int]($IntervaloSeg * 1000))
}
