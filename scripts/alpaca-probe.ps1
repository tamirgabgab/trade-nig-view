<#
.SYNOPSIS
    Phase A probe (docs/ALPACA_PLAN.md): what can these Alpaca keys read? Asks AAPL 1-minute bars on the
    'iex' and 'sip' feeds from data.alpaca.markets only (no trading host, no account call) and prints one
    line per question: depth since 2016, IEX vs SIP over the same 30 minutes, SIP inside and outside the
    15-minute delay, and the rate limit. Reads the keys from .env and never prints them. The report is also
    saved to data\alpaca-probe.txt. Run lines 5-7 during US market hours (16:30-23:00 Israel time).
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

function Probe([string]$Name, [string]$Feed, [string]$Start, [string]$End, [int]$Limit) {
    $url = 'https://data.alpaca.markets/v2/stocks/AAPL/bars?timeframe=1Min&adjustment=split' +
        "&feed=$Feed&start=$Start&end=$End&limit=$Limit"
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Headers $headers -Uri $url
        $bars = @(($r.Content | ConvertFrom-Json).bars | Where-Object { $_ })
        $vol = 0
        foreach ($b in $bars) { $vol += [double]$b.v }
        $first = '-'
        if ($bars.Count) {
            $t = $bars[0].t
            $first = if ($t -is [string]) { $t } else { ([DateTimeOffset]$t).UtcDateTime.ToString('u', $inv) }
        }
        $rl = ($r.Headers.GetEnumerator() | Where-Object { $_.Key -like '*ratelimit-limit' } |
            ForEach-Object { $_.Value }) -join ''
        '{0,-30} 200  bars={1,-4} volume={2,-12:N0} first={3}  rate-limit={4}' -f $Name, $bars.Count, $vol, $first, $rl
    } catch {
        $code = if ($_.Exception.Response) { [int]($_.Exception.Response.StatusCode) } else { 'no-response' }
        $msg = if ($_.ErrorDetails.Message) { $_.ErrorDetails.Message } else { $_.Exception.Message }
        '{0,-30} {1}  {2}' -f $Name, $code, $msg
    }
}

$since = '2016-01-01T00:00:00Z'
$yday = Utc $now.AddDays(-1)
$report = @(
    "Alpaca probe, $(Utc $now) (no keys in this report)"
    Probe '1 iex: first bar since 2016' 'iex' $since $yday 1
    Probe '2 sip: first bar since 2016' 'sip' $since $yday 1
    Probe '3 iex: 24 Nov 10:00-10:30 ET' 'iex' '2026-11-24T15:00:00Z' '2026-11-24T15:30:00Z' 100
    Probe '4 sip: 24 Nov 10:00-10:30 ET' 'sip' '2026-11-24T15:00:00Z' '2026-11-24T15:30:00Z' 100
    Probe '5 sip: ended 20 min ago' 'sip' (Utc $now.AddMinutes(-50)) (Utc $now.AddMinutes(-20)) 100
    Probe '6 sip: up to now' 'sip' (Utc $now.AddMinutes(-30)) (Utc $now) 100
    Probe '7 iex: up to now' 'iex' (Utc $now.AddMinutes(-30)) (Utc $now) 100
)
$report | Out-Host
$out = Join-Path $RepoRoot 'data\alpaca-probe.txt'
New-Item -ItemType Directory -Force -Path (Split-Path $out) | Out-Null
[IO.File]::WriteAllLines($out, [string[]]$report)
Write-Host "Saved to $out"
