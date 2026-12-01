<#
.SYNOPSIS
    Download every symbol's history into the local cache without the app: the backfill queue.
.DESCRIPTION
    Runs the same queue as the app's Data quality tab (E1, ADR 0066) until nothing is left:
    daily bars of every symbol, the corporate-actions check of every US stock and ETF, then 1h
    and 5m bars back to 2016 for every symbol Alpaca serves, and 1m bars for the symbols marked
    (in the app, or with -Minute here; about 100 MB a symbol). Last, the order flow of the
    symbols marked for it (in the app, or with -Flow here; E10, ADR 0072): the trades and quotes
    of their 20 most recent sessions, minutes of calls a session. Ctrl+C stops it; the next run
    continues where it ended. It refuses to start while the app is backfilling (pause it there
    first): two processes together would pass Alpaca's rate limit.
.EXAMPLE
    .\scripts\backfill.ps1
.EXAMPLE
    .\scripts\backfill.ps1 -Minute AAPL,SPY
.EXAMPLE
    .\scripts\backfill.ps1 -Flow AAPL
#>
param(
    [string[]]$Minute = @(),
    [string[]]$Flow = @()
)
. "$PSScriptRoot\_common.ps1"
Assert-Command 'uv' 'Run .\scripts\setup.ps1 first.'

$marks = @()
if ($Minute.Count -gt 0) { $marks += @('--minute') + $Minute }
if ($Flow.Count -gt 0) { $marks += @('--flow') + $Flow }
Push-Location $BackendDir
try {
    # 'python -m', never the uv launcher .exe (blocked by Smart App Control).
    uv run python -m app.data.backfill @marks
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
