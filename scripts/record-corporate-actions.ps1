<#
.SYNOPSIS
    Record Alpaca's corporate actions (splits, dividends, ...) of a few symbols since 2016 into
    data\alpaca-recordings\ and print their shape (A4b). Market data only: data.alpaca.markets,
    no trading or account call. The folder is gitignored; nothing is saved if a key appears in a
    response. The printed lines are what ChartLab's reader is written from: paste them back.
.EXAMPLE
    .\scripts\record-corporate-actions.ps1
#>
. "$PSScriptRoot\_common.ps1"
. "$PSScriptRoot\_alpaca.ps1"

$dir = Join-Path $RepoRoot 'data\alpaca-recordings'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$today = [DateTime]::UtcNow.ToString('yyyy-MM-dd', $Inv)
$base = '/v1/corporate-actions'
$requests = [ordered]@{
    'corporate_actions_since_2016.json'     = "${base}?symbols=AAPL,NVDA,SPY,BRK.B&start=2016-01-01&end=$today&limit=1000"
    'corporate_actions_NVDA_split.json'     = "${base}?symbols=NVDA&types=forward_split&start=2024-06-01&end=2024-06-30"
    'corporate_actions_AAPL_dividends.json' = "${base}?symbols=AAPL&types=cash_dividend&start=2026-01-01&end=$today"
    'corporate_actions_no_dates.json'       = "${base}?symbols=AAPL"
}

foreach ($name in $requests.Keys) {
    $res = Invoke-AlpacaData $requests[$name]
    Assert-NoAlpacaKeys $res.Content
    Write-Host ''
    Write-Host "$name  HTTP $($res.Code)  $($requests[$name])"
    if ($res.Code -ne 200 -or -not $res.Json) {
        Write-Host ('  ' + ([string]$res.Content).Substring(0, [Math]::Min(300, ([string]$res.Content).Length)))
        continue
    }
    [IO.File]::WriteAllText((Join-Path $dir $name), [string]$res.Content)
    $top = @($res.Json.PSObject.Properties | ForEach-Object { $_.Name }) -join ', '
    Write-Host "  top-level keys: $top; next page: $(if ($res.Json.next_page_token) { 'yes' } else { 'no' })"
    $actions = $res.Json.corporate_actions
    if (-not $actions) { Write-Host '  no corporate_actions object'; continue }
    foreach ($kind in $actions.PSObject.Properties) {
        $items = @($kind.Value)
        Write-Host ("  {0}: {1} items" -f $kind.Name, $items.Count)
        if ($items.Count) {
            Write-Host ('    first: ' + ($items[0] | ConvertTo-Json -Compress))
            Write-Host ('    last:  ' + ($items[-1] | ConvertTo-Json -Compress))
        }
    }
}
Write-Host ''
Write-Host "Saved to $dir (not committed). Paste the lines above back."
