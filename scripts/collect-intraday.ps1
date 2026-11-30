<#
.SYNOPSIS
    Download the newest 1m, 5m and 1h bars of every watchlist symbol into the local cache.
.DESCRIPTION
    Yahoo keeps 1m bars for 30 days and 5m bars for 60; ChartLab's cache keeps every bar it ever
    downloaded. Running this once a day (install-collector.ps1 schedules it) makes the minute
    history grow without gaps, even on days the app stays closed. The output, errors included, is
    also appended to data\collect-intraday.log (UTF-8): a scheduled run shows no window.
    With -Backfill, it instead extends the Alpaca series of the symbols named back to that date
    (alpaca must be in DATA_PROVIDERS; about 60-100 MB of 1m bars a symbol for ten years).
.EXAMPLE
    .\scripts\collect-intraday.ps1
.EXAMPLE
    .\scripts\collect-intraday.ps1 -Backfill 2016-01-01 AAPL SPY
#>
param(
    [string]$Backfill = '',
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Symbols = @()
)
. "$PSScriptRoot\_common.ps1"
Assert-Command 'uv' 'Run .\scripts\setup.ps1 first.'

$log = Join-Path $RepoRoot 'data\collect-intraday.log'
New-Item -ItemType Directory -Force -Path (Split-Path $log) | Out-Null
# One encoding for the whole log (Tee-Object -Append writes UTF-16 in PowerShell 5.1).
$utf8 = New-Object System.Text.UTF8Encoding $false
[IO.File]::AppendAllText($log, "`r`n=== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===`r`n", $utf8)
$collect = if ($Backfill) { @('--backfill', $Backfill) + $Symbols } else { @() }
Push-Location $BackendDir
try {
    # With 'Stop', PowerShell 5.1 makes a native command's redirected stderr a terminating error:
    # 'Continue' keeps those lines in the log, where a scheduled run's errors can be read.
    $ErrorActionPreference = 'Continue'
    $env:PYTHONUTF8 = '1'  # Python writes a pipe in the ANSI code page otherwise
    # 'python -m', never the uv launcher .exe (blocked by Smart App Control).
    uv run python -m app.data.collect @collect 2>&1 | ForEach-Object {
        $line = "$_"
        Write-Host $line
        [IO.File]::AppendAllText($log, "$line`r`n", $utf8)
    }
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
