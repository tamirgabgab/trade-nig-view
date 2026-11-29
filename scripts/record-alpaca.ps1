<#
.SYNOPSIS
    Record real Alpaca market-data responses (bodies only, no headers) into data\alpaca-recordings\
    on this machine. The folder is gitignored: the repository is public and holds only hand-made
    payloads of the same shape (ADR 0040). The backend's tests read these recordings when they are
    present and skip them otherwise. Refuses to save anything if a key appears in a response.
    A2a: also SIP trades (read by 'uv run python -m app.data.trade_rules'): the windows the rules
    are fitted on (2026-11-24: three-minute windows on each tape, AAPL's whole session, timed, an
    hour of SPY and of BRK.B; an hour of each on 2026-11-25), an hour of each on 2026-11-23 that only
    checks them, and whether trades take adjustment=split. A2b: SIP quotes of the same windows
    (read by 'uv run python -m app.data.quote_rules'), each with the quotes before it, and three
    minutes of 2016 for the depth. A window saved whole is not downloaded again.
.EXAMPLE
    .\scripts\record-alpaca.ps1
#>
. "$PSScriptRoot\_common.ps1"
. "$PSScriptRoot\_alpaca.ps1"

$dir = Join-Path $RepoRoot 'data\alpaca-recordings'
New-Item -ItemType Directory -Force -Path $dir | Out-Null

function Bars-Path([string]$Symbol, [string]$Timeframe, [string]$Start, [string]$End, [int]$Limit, [string]$Adjustment = 'split') {
    "/v2/stocks/$Symbol/bars?timeframe=$Timeframe&adjustment=$Adjustment&feed=sip&start=$Start&end=$End&limit=$Limit"
}

# 2026-11-24: a regular Tuesday (EST); 2026-11-27: the half day after Thanksgiving (13:00 ET close).
# 09:00-01:00 UTC covers the whole extended session (04:00-20:00 ET).
$day = '2026-11-24T09:00:00Z', '2026-11-25T01:00:00Z'
$half = '2026-11-27T09:00:00Z', '2026-11-28T01:00:00Z'
$nvda = '2024-06-06T08:00:00Z', '2024-06-12T00:00:00Z'  # NVDA's 10:1 split, effective 2024-06-10
$check = '2026-11-25T09:00:00Z', '2026-11-26T01:00:00Z'  # fitted too since the third run
$confirm = '2026-11-23T09:00:00Z', '2026-11-24T01:00:00Z'  # the day the trade rules are checked on
$requests = [ordered]@{
    'bars_AAPL_1Min_2026-11-24.json'           = (Bars-Path 'AAPL' '1Min' $day[0] $day[1] 10000)
    'bars_AAPL_1Min_2026-11-27_half_day.json'  = (Bars-Path 'AAPL' '1Min' $half[0] $half[1] 10000)
    'bars_AAPL_5Min_2026-11-24.json'           = (Bars-Path 'AAPL' '5Min' $day[0] $day[1] 10000)
    'bars_AAPL_30Min_2026-11-24.json'          = (Bars-Path 'AAPL' '30Min' $day[0] $day[1] 10000)
    'bars_AAPL_1Hour_2026-11-24.json'          = (Bars-Path 'AAPL' '1Hour' $day[0] $day[1] 10000)
    'bars_SPY_1Min_2026-11-24.json'            = (Bars-Path 'SPY' '1Min' $day[0] $day[1] 10000)
    'bars_BRK.B_1Min_2026-11-24.json'          = (Bars-Path 'BRK.B' '1Min' $day[0] $day[1] 10000)
    'bars_AAPL_1Min_2026-11-25.json'           = (Bars-Path 'AAPL' '1Min' $check[0] $check[1] 10000)
    'bars_SPY_1Min_2026-11-25.json'            = (Bars-Path 'SPY' '1Min' $check[0] $check[1] 10000)
    'bars_BRK.B_1Min_2026-11-25.json'          = (Bars-Path 'BRK.B' '1Min' $check[0] $check[1] 10000)
    'bars_AAPL_1Min_2026-11-23.json'           = (Bars-Path 'AAPL' '1Min' $confirm[0] $confirm[1] 10000)
    'bars_SPY_1Min_2026-11-23.json'            = (Bars-Path 'SPY' '1Min' $confirm[0] $confirm[1] 10000)
    'bars_BRK.B_1Min_2026-11-23.json'          = (Bars-Path 'BRK.B' '1Min' $confirm[0] $confirm[1] 10000)
    'bars_NVDA_30Min_2024-06-06_11_split.json' = (Bars-Path 'NVDA' '30Min' $nvda[0] $nvda[1] 10000)
    'bars_NVDA_30Min_2024-06-06_11_raw.json'   = (Bars-Path 'NVDA' '30Min' $nvda[0] $nvda[1] 10000 'raw')
    'bars_AAPL_1Min_2026-11-24_page1.json'     = (Bars-Path 'AAPL' '1Min' $day[0] $day[1] 400)
    'error_sip_recent.json'                    = (Bars-Path 'AAPL' '1Min' ([DateTime]::UtcNow.AddMinutes(-10).ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", $Inv)) ([DateTime]::UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", $Inv)) 10)
}

$saved = [ordered]@{}
foreach ($name in $requests.Keys) {
    $res = Invoke-AlpacaData $requests[$name]
    Assert-NoAlpacaKeys $res.Content
    $saved[$name] = $res
    if ($name -eq 'bars_AAPL_1Min_2026-11-24_page1.json' -and $res.Json -and $res.Json.next_page_token) {
        $page2 = $requests[$name] + '&page_token=' + [Uri]::EscapeDataString([string]$res.Json.next_page_token)
        $next = Invoke-AlpacaData $page2
        Assert-NoAlpacaKeys $next.Content
        $saved['bars_AAPL_1Min_2026-11-24_page2.json'] = $next
    }
}

foreach ($name in $saved.Keys) {
    $res = $saved[$name]
    [IO.File]::WriteAllText((Join-Path $dir $name), [string]$res.Content)
    Write-Host ('{0,-44} HTTP {1,-4} {2,9:N0} bytes' -f $name, $res.Code, ([string]$res.Content).Length)
}
Write-Host "Saved $($saved.Count) responses to $dir (not in git)."

# One window of SIP trades or quotes ($What), every page saved as it comes: a window holds tens of
# thousands of rows. Quotes also save the 1,000 quotes before the window (_prev.json): the latest
# quote of each exchange, to rebuild the best bid and ask at the window's start.
function Save-Pages([string]$What, [string]$Symbol, [string]$Day, [string]$Label, [string]$From, [string]$To) {
    $name = "${What}_${Symbol}_${Day}_${Label}"
    $done = Join-Path $dir "$name.done"  # written once every page is saved; holds the window's bounds
    if (Test-Path $done) { Write-Host ('{0,-44} already saved' -f $name); return }
    $start = "${Day}T${From}Z"
    $end = "${Day}T${To}Z"
    $clock = [Diagnostics.Stopwatch]::StartNew()
    if ($What -eq 'quotes') {
        $before = [DateTimeOffset]::Parse($start, $Inv).AddMilliseconds(-1).UtcDateTime.ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", $Inv)
        $res = Invoke-AlpacaData "/v2/stocks/$Symbol/quotes?feed=sip&limit=1000&sort=desc&start=${Day}T00:00:00Z&end=$before"
        Assert-NoAlpacaKeys $res.Content
        if ($res.Code -eq 200 -and $res.Json) { [IO.File]::WriteAllText((Join-Path $dir "${name}_prev.json"), [string]$res.Content) }
        else { Write-Host "$name, the quotes before the window: HTTP $($res.Code) $($res.Error)" }
    }
    $base = "/v2/stocks/$Symbol/${What}?feed=sip&limit=10000&start=$start&end=$end"
    $token = ''
    $n = 0
    $count = 0
    do {
        $path = if ($token) { $base + '&page_token=' + [Uri]::EscapeDataString($token) } else { $base }
        $res = Invoke-AlpacaData $path
        for ($try = 1; $res.Code -eq 429 -and $try -lt 5; $try++) {
            Start-Sleep -Seconds 15  # 200 calls a minute: let the limit refill
            $res = Invoke-AlpacaData $path
        }
        Assert-NoAlpacaKeys $res.Content
        if ($res.Code -ne 200 -or $null -eq $res.Json) { Write-Host "${name}: HTTP $($res.Code) $($res.Error)"; return }
        $n++
        [IO.File]::WriteAllText((Join-Path $dir "${name}_p$n.json"), [string]$res.Content)
        $count += @($res.Json.$What).Count
        $token = [string]$res.Json.next_page_token
        if ($token -and $n % 25 -eq 0) { Write-Host ('  {0}: {1} pages, {2:N0} s so far' -f $name, $n, $clock.Elapsed.TotalSeconds) }
    } while ($token)
    [IO.File]::WriteAllText($done, "$start $end")
    Write-Host ('{0,-44} {1,3} pages {2,9:N0} rows {3,5:N0} s' -f $name, $n, $count, $clock.Elapsed.TotalSeconds)
}

# ---- A2a: trades, for the rules that build bars to the second (app.data.trade_rules) ----
# Three-minute windows at the open, midday and close of 2026-11-24 (EST: the session is 14:30-21:00
# UTC) on each tape (AAPL: Nasdaq, C; SPY: NYSE Arca, B; BRK.B: NYSE, A), and the half day's close.
foreach ($symbol in 'AAPL', 'SPY', 'BRK.B') {
    Save-Pages 'trades' $symbol '2026-11-24' 'open' '14:30:00' '14:32:59.999'
    Save-Pages 'trades' $symbol '2026-11-24' 'mid' '17:00:00' '17:02:59.999'
    Save-Pages 'trades' $symbol '2026-11-24' 'close' '20:58:00' '21:00:59.999'
}
Save-Pages 'trades' 'AAPL' '2026-11-27' 'halfclose' '17:58:00' '18:00:59.999'
# Fitted too: an hour of the other two tapes (10:00-11:00 New York).
foreach ($symbol in 'SPY', 'BRK.B') { Save-Pages 'trades' $symbol '2026-11-24' 'hour' '15:00:00' '15:59:59.999' }
# 10:00-11:00 New York of 2026-11-25 on each tape: the first check day, fitted since the third run.
foreach ($symbol in 'AAPL', 'SPY', 'BRK.B') { Save-Pages 'trades' $symbol '2026-11-25' 'check' '15:00:00' '15:59:59.999' }
# Checked only, on a day the rules never see: 10:00-11:00 New York of 2026-11-23 on each tape.
foreach ($symbol in 'AAPL', 'SPY', 'BRK.B') { Save-Pages 'trades' $symbol '2026-11-23' 'confirm' '15:00:00' '15:59:59.999' }

# ---- A2b: quotes, to measure what a SIP quote row is before the spread is built (quote_rules) ----
# The three-minute windows whose trades are saved above, so each quote can be checked against the
# trades of its time; then three minutes of 2016 for the depth of the history. Longer windows come
# once these show how many quotes a minute holds.
foreach ($symbol in 'AAPL', 'SPY', 'BRK.B') {
    Save-Pages 'quotes' $symbol '2026-11-24' 'open' '14:30:00' '14:32:59.999'
    Save-Pages 'quotes' $symbol '2026-11-24' 'mid' '17:00:00' '17:02:59.999'
    Save-Pages 'quotes' $symbol '2026-11-24' 'close' '20:58:00' '21:00:59.999'
}
Save-Pages 'quotes' 'AAPL' '2026-11-27' 'halfclose' '17:58:00' '18:00:59.999'
Save-Pages 'quotes' 'AAPL' '2016-01-05' 'old' '15:00:00' '15:02:59.999'

# Alpaca's own lists of trade and quote conditions, if the data host serves them.
foreach ($kind in 'trade', 'quote') {
    foreach ($tape in 'A', 'B', 'C') {
        $res = Invoke-AlpacaData "/v2/stocks/meta/conditions/${kind}?tape=$tape"
        Assert-NoAlpacaKeys $res.Content
        if ($res.Code -eq 200) { [IO.File]::WriteAllText((Join-Path $dir "meta_conditions_${kind}_$tape.json"), [string]$res.Content) }
        Write-Host "$kind conditions meta, tape ${tape}: HTTP $($res.Code)"
    }
}

# Do trades accept adjustment=split? NVDA's 10:1 split took effect on 2024-06-10.
foreach ($adj in '', '&adjustment=split') {
    $res = Invoke-AlpacaData "/v2/stocks/NVDA/trades?feed=sip&limit=3&start=2024-06-07T15:00:00Z&end=2024-06-07T15:00:00.999Z$adj"
    $first = if ($res.Json -and @($res.Json.trades).Count) { @($res.Json.trades)[0].p } else { '-' }
    Write-Host "NVDA trade on 2024-06-07 ($(if ($adj) { 'split' } else { 'raw' })): HTTP $($res.Code) first price $first"
}

# How long does one whole AAPL session of trades take? Saved too: the rules are fitted on it.
$sessionDone = Join-Path $dir 'trades_AAPL_2026-11-24_session.done'
if (Test-Path $sessionDone) { Write-Host 'AAPL 2026-11-24 session: already saved'; return }
$clock = [Diagnostics.Stopwatch]::StartNew()
$base = '/v2/stocks/AAPL/trades?feed=sip&limit=10000&start=2026-11-24T14:30:00Z&end=2026-11-24T20:59:59.999Z'
$token = ''
$pages = 0
$trades = 0
do {
    $path = if ($token) { $base + '&page_token=' + [Uri]::EscapeDataString($token) } else { $base }
    $r = $null
    for ($try = 1; $null -eq $r; $try++) {
        try {
            $r = Invoke-WebRequest -UseBasicParsing -Headers $AlpacaHeaders -Uri ('https://data.alpaca.markets' + $path)
        } catch {
            if ($try -ge 5) { throw 'The session count failed 5 times in a row (rate limit or network).' }
            Start-Sleep -Seconds 15  # 200 calls a minute: let the limit refill
        }
    }
    Assert-NoAlpacaKeys $r.Content
    $pages++
    [IO.File]::WriteAllText((Join-Path $dir "trades_AAPL_2026-11-24_session_p$pages.json"), [string]$r.Content)
    $trades += ([regex]::Matches($r.Content, '"t":')).Count
    $m = [regex]::Match($r.Content, '"next_page_token":"([^"]+)"')
    $token = if ($m.Success) { $m.Groups[1].Value } else { '' }
} while ($token)
[IO.File]::WriteAllText($sessionDone, '')
Write-Host ('AAPL 2026-11-24 session: {0} pages, {1:N0} trades, {2:N0} seconds' -f $pages, $trades, $clock.Elapsed.TotalSeconds)
