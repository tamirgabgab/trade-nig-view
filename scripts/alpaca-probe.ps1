<#
.SYNOPSIS
    Phase A probe (docs/ALPACA_PLAN.md): what Alpaca's market data looks like for these keys. Calls
    data.alpaca.markets only (no trading host, no account call), reads the keys from .env and never
    prints them. One line per question:
      1-7   feeds and depth: IEX vs SIP since 2016, the same 30 minutes on both, the 15-minute rule
      8-9   where 1Hour and 30Min bars start (on the clock hour or at 09:30)
      10-11 a 5Min bar cut by 'end' in the middle vs after it (partial or whole?)
      12    the half day 2026-11-27: which 1Min bars exist after the 13:00 ET close
      13    a full page of 10,000 bars and its next_page_token
      14-15 NVDA around its 10:1 split (2024-06-10): adjustment raw vs split, volume included
      16-17 one second of SIP trades and quotes (fields, conditions)
      18-19 the multi-symbol snapshot on iex and on delayed_sip
      20    extended hours: 1Min bars at 04:00 ET
    The report is saved to data\alpaca-probe.txt. Lines 5-7 mean most during US market hours
    (16:30-23:00 Israel time).
.EXAMPLE
    .\scripts\alpaca-probe.ps1
#>
. "$PSScriptRoot\_common.ps1"
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$kv = @{}
foreach ($line in (Get-Content (Join-Path $RepoRoot '.env') -ErrorAction SilentlyContinue)) {
    if ($line -match '^\s*(ALPACA_API_\w+)\s*=\s*(.*?)\s*$') { $kv[$Matches[1]] = $Matches[2] -replace '^[''"]|[''"]$' }
}
if (-not $kv['ALPACA_API_KEY_ID'] -or -not $kv['ALPACA_API_SECRET_KEY']) {
    throw 'ALPACA_API_KEY_ID / ALPACA_API_SECRET_KEY are empty in .env: run .\scripts\alpaca-keys.ps1 first.'
}
$headers = @{ 'APCA-API-KEY-ID' = $kv['ALPACA_API_KEY_ID']; 'APCA-API-SECRET-KEY' = $kv['ALPACA_API_SECRET_KEY'] }
$inv = [Globalization.CultureInfo]::InvariantCulture
$now = [DateTime]::UtcNow

function Utc([DateTime]$d) { $d.ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", $inv) }

# A JSON time as text: Windows PowerShell keeps the string, PowerShell 7 parses it to a date.
function Ts($t) {
    if ($t -is [string]) { return $t }
    ([DateTimeOffset]$t).UtcDateTime.ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", $inv)
}

function Call([string]$PathAndQuery) {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Headers $headers -Uri ('https://data.alpaca.markets' + $PathAndQuery)
        $rl = ($r.Headers.GetEnumerator() | Where-Object { $_.Key -like '*ratelimit-limit' } |
            ForEach-Object { $_.Value }) -join ''
        return [pscustomobject]@{ Code = 200; Json = ($r.Content | ConvertFrom-Json); Error = ''; RateLimit = $rl }
    } catch {
        $code = if ($_.Exception.Response) { [int]($_.Exception.Response.StatusCode) } else { 'no-response' }
        $msg = if ($_.ErrorDetails.Message) { $_.ErrorDetails.Message } else { $_.Exception.Message }
        return [pscustomobject]@{ Code = $code; Json = $null; Error = $msg; RateLimit = '' }
    }
}

function Bars([string]$Symbol, [string]$Timeframe, [string]$Feed, [string]$Start, [string]$End,
    [int]$Limit, [string]$Adjustment = 'split', [string]$Token = '') {
    $q = "/v2/stocks/$Symbol/bars?timeframe=$Timeframe&adjustment=$Adjustment&feed=$Feed" +
        "&start=$Start&end=$End&limit=$Limit"
    if ($Token) { $q += '&page_token=' + [Uri]::EscapeDataString($Token) }
    $res = Call $q
    $list = @()
    $next = ''
    if ($res.Json) {
        $list = @($res.Json.bars | Where-Object { $_ })
        $next = [string]$res.Json.next_page_token
    }
    [pscustomobject]@{ Code = $res.Code; Bars = $list; Token = $next; Error = $res.Error; RateLimit = $res.RateLimit }
}

function Vol($list) { $v = 0; foreach ($x in $list) { $v += [double]$x.v }; '{0:N0}' -f $v }
function Starts($list, [int]$n) { (@($list | Select-Object -First $n) | ForEach-Object { (Ts $_.t).Substring(11, 5) }) -join ' ' }
function First($list) { if ($list.Count) { Ts $list[0].t } else { '-' } }
function Last($list) { if ($list.Count) { Ts $list[$list.Count - 1].t } else { '-' } }

function Line([string]$Name, $res, [string]$Detail) {
    if ($res.Code -ne 200) { return '{0,-34} {1}  {2}' -f $Name, $res.Code, $res.Error }
    '{0,-34} 200  {1}' -f $Name, $Detail
}

$report = New-Object System.Collections.Generic.List[string]
$report.Add("Alpaca probe v2, $(Utc $now) (no keys in this report)")

# 1-7: feeds, depth, the 15-minute rule.
$since = '2016-01-01T00:00:00Z'
$yday = Utc $now.AddDays(-1)
$b = Bars 'AAPL' '1Min' 'iex' $since $yday 1
$report.Add((Line '1 iex: first 1m bar since 2016' $b "first=$(First $b.Bars)  rate-limit=$($b.RateLimit)"))
$b = Bars 'AAPL' '1Min' 'sip' $since $yday 1
$report.Add((Line '2 sip: first 1m bar since 2016' $b "first=$(First $b.Bars)"))
foreach ($feed in 'iex', 'sip') {
    $n = if ($feed -eq 'iex') { 3 } else { 4 }
    $b = Bars 'AAPL' '1Min' $feed '2026-11-24T15:00:00Z' '2026-11-24T15:30:00Z' 100
    $report.Add((Line "$n ${feed}: 24 Nov 10:00-10:30 ET" $b "bars=$($b.Bars.Count) volume=$(Vol $b.Bars)"))
}
$b = Bars 'AAPL' '1Min' 'sip' (Utc $now.AddMinutes(-50)) (Utc $now.AddMinutes(-20)) 100
$report.Add((Line '5 sip: ended 20 min ago' $b "bars=$($b.Bars.Count)"))
$b = Bars 'AAPL' '1Min' 'sip' (Utc $now.AddMinutes(-30)) (Utc $now) 100
$report.Add((Line '6 sip: up to now' $b "bars=$($b.Bars.Count)"))
$b = Bars 'AAPL' '1Min' 'iex' (Utc $now.AddMinutes(-30)) (Utc $now) 100
$report.Add((Line '7 iex: up to now' $b "bars=$($b.Bars.Count)"))

# 8-9: bar anchoring (24 Nov 2026 is EST: 09:30 ET = 14:30 UTC).
foreach ($tf in '1Hour', '30Min') {
    $n = if ($tf -eq '1Hour') { 8 } else { 9 }
    $b = Bars 'AAPL' $tf 'sip' '2026-11-24T13:00:00Z' '2026-11-24T18:00:00Z' 20
    $report.Add((Line "$n ${tf}: bar starts (UTC)" $b (Starts $b.Bars 10)))
}

# 10-11: a 5Min bar cut by 'end' in its middle vs after it.
foreach ($end in '15:02', '15:05') {
    $n = if ($end -eq '15:02') { 10 } else { 11 }
    $b = Bars 'AAPL' '5Min' 'sip' '2026-11-24T14:55:00Z' "2026-11-24T${end}:00Z" 10
    $lastV = if ($b.Bars.Count) { '{0:N0}' -f [double]$b.Bars[$b.Bars.Count - 1].v } else { '-' }
    $report.Add((Line "$n 5Min end=$end UTC" $b "starts=$(Starts $b.Bars 5) last-bar-volume=$lastV"))
}

# 12: the half day (Friday 2026-11-27 closes at 13:00 ET = 18:00 UTC).
$b = Bars 'AAPL' '1Min' 'sip' '2026-11-27T17:55:00Z' '2026-11-27T22:00:00Z' 1000
$after = @($b.Bars | Where-Object { (Ts $_.t) -ge '2026-11-27T18:00:00Z' })
$report.Add((Line '12 half day 27 Nov, 17:55-22:00Z' $b "bars=$($b.Bars.Count) after-18:00Z=$($after.Count) first-after=$(First $after) last=$(Last $b.Bars) volume-after=$(Vol $after)"))

# 13: one full page and the next one.
$b = Bars 'AAPL' '1Min' 'sip' '2026-09-01T00:00:00Z' '2026-11-20T23:59:59Z' 10000
$tokenState = if ($b.Token) { "yes ($($b.Token.Length) chars)" } else { 'no' }
$report.Add((Line '13 page of 10,000 (1Min)' $b "bars=$($b.Bars.Count) first=$(First $b.Bars) last=$(Last $b.Bars) next-token=$tokenState"))
if ($b.Token) {
    $p = Bars 'AAPL' '1Min' 'sip' '2026-09-01T00:00:00Z' '2026-11-20T23:59:59Z' 10000 'split' $b.Token
    $report.Add((Line '13b the next page' $p "bars=$($p.Bars.Count) first=$(First $p.Bars)"))
}

# 14-15: NVDA's 10:1 split, effective 2024-06-10.
foreach ($adj in 'raw', 'split') {
    $n = if ($adj -eq 'raw') { 14 } else { 15 }
    $b = Bars 'NVDA' '1Day' 'sip' '2024-06-06T00:00:00Z' '2024-06-11T23:59:59Z' 10 $adj
    $days = (@($b.Bars) | ForEach-Object { '{0} c={1} v={2:N0}' -f (Ts $_.t).Substring(5, 5), $_.c, [double]$_.v }) -join ' | '
    $report.Add((Line "$n NVDA 1Day $adj" $b $days))
}

# 16-17: one second of SIP trades and quotes.
$q = Call '/v2/stocks/AAPL/trades?feed=sip&start=2026-11-24T15:00:00Z&end=2026-11-24T15:00:01Z&limit=1000'
$detail = '-'
if ($q.Json) {
    $tr = @($q.Json.trades | Where-Object { $_ })
    if ($tr.Count) { $detail = 'trades={0} first: t={1} p={2} s={3} x={4} c=[{5}] fields={6}' -f $tr.Count, (Ts $tr[0].t), $tr[0].p, $tr[0].s, $tr[0].x, (@($tr[0].c) -join ','), (($tr[0].PSObject.Properties | ForEach-Object { $_.Name }) -join ',') }
}
$report.Add((Line '16 sip trades, 1 second' $q $detail))
$q = Call '/v2/stocks/AAPL/quotes?feed=sip&start=2026-11-24T15:00:00Z&end=2026-11-24T15:00:01Z&limit=1000'
$detail = '-'
if ($q.Json) {
    $qu = @($q.Json.quotes | Where-Object { $_ })
    if ($qu.Count) { $detail = 'quotes={0} first: bp={1} ap={2} bs={3} as={4} c=[{5}] fields={6}' -f $qu.Count, $qu[0].bp, $qu[0].ap, $qu[0].bs, $qu[0].as, (@($qu[0].c) -join ','), (($qu[0].PSObject.Properties | ForEach-Object { $_.Name }) -join ',') }
}
$report.Add((Line '17 sip quotes, 1 second' $q $detail))

# 18-19: the multi-symbol snapshot.
foreach ($feed in 'iex', 'delayed_sip') {
    $n = if ($feed -eq 'iex') { 18 } else { 19 }
    $q = Call "/v2/stocks/snapshots?symbols=AAPL,SPY&feed=$feed"
    $detail = '-'
    if ($q.Json) {
        $map = if ($q.Json.snapshots) { $q.Json.snapshots } else { $q.Json }
        $names = @($map.PSObject.Properties | ForEach-Object { $_.Name })
        $aapl = $map.AAPL
        $fields = if ($aapl) { ($aapl.PSObject.Properties | ForEach-Object { $_.Name }) -join ',' } else { '-' }
        $trade = if ($aapl -and $aapl.latestTrade) { "last-trade p=$($aapl.latestTrade.p) t=$(Ts $aapl.latestTrade.t)" } else { '' }
        $detail = "symbols=$($names -join ',') fields=$fields $trade"
    }
    $report.Add((Line "$n snapshots $feed" $q $detail))
}

# 20: extended hours (04:00-04:10 ET = 09:00-09:10 UTC).
$b = Bars 'AAPL' '1Min' 'sip' '2026-11-24T09:00:00Z' '2026-11-24T09:10:00Z' 100
$report.Add((Line '20 sip 1Min at 04:00-04:10 ET' $b "bars=$($b.Bars.Count) volume=$(Vol $b.Bars)"))

$text = $report -join [Environment]::NewLine
foreach ($key in $kv.Values) {
    if ($key -and $text.Contains($key)) { throw 'A key appeared in the report: nothing printed or saved.' }
}
$report | Out-Host
$out = Join-Path $RepoRoot 'data\alpaca-probe.txt'
New-Item -ItemType Directory -Force -Path (Split-Path $out) | Out-Null
[IO.File]::WriteAllLines($out, [string[]]$report)
Write-Host "Saved to $out"
