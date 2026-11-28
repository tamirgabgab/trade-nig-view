<#
.SYNOPSIS
    Record real Alpaca market-data responses (bodies only, no headers) into data\alpaca-recordings\
    on this machine. The folder is gitignored: the repository is public and holds only hand-made
    payloads of the same shape (ADR 0040). The backend's tests read these recordings when they are
    present and skip them otherwise. Refuses to save anything if a key appears in a response.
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
$requests = [ordered]@{
    'bars_AAPL_1Min_2026-11-24.json'           = (Bars-Path 'AAPL' '1Min' $day[0] $day[1] 10000)
    'bars_AAPL_1Min_2026-11-27_half_day.json'  = (Bars-Path 'AAPL' '1Min' $half[0] $half[1] 10000)
    'bars_AAPL_5Min_2026-11-24.json'           = (Bars-Path 'AAPL' '5Min' $day[0] $day[1] 10000)
    'bars_AAPL_30Min_2026-11-24.json'          = (Bars-Path 'AAPL' '30Min' $day[0] $day[1] 10000)
    'bars_AAPL_1Hour_2026-11-24.json'          = (Bars-Path 'AAPL' '1Hour' $day[0] $day[1] 10000)
    'bars_SPY_1Min_2026-11-24.json'            = (Bars-Path 'SPY' '1Min' $day[0] $day[1] 10000)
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
