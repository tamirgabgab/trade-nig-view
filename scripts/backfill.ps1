<#
.SYNOPSIS
    Download every symbol's history into the local cache without the app: the backfill queue.
.DESCRIPTION
    Runs the same queue as the app's Data quality tab (E1, ADR 0066) until nothing is left:
    daily bars of every symbol, the corporate-actions check of every US stock and ETF, then 1h
    and 5m bars back to 2016 for every symbol Alpaca serves, and 1m bars for the symbols marked
    (in the app, or with -Minute here; about 100 MB a symbol). Ctrl+C stops it; the next run
    continues where it ended. It refuses to start while the app is backfilling (pause it there
    first): two processes together would pass Alpaca's rate limit.
.EXAMPLE
    .\scripts\backfill.ps1
.EXAMPLE
    .\scripts\backfill.ps1 -Minute AAPL,SPY
#>
param(
    [string[]]$Minute = @()
)
. "$PSScriptRoot\_common.ps1"
Assert-Command 'uv' 'Run .\scripts\setup.ps1 first.'

$marks = if ($Minute.Count -gt 0) { @('--minute') + $Minute } else { @() }
Push-Location $BackendDir
try {
    # 'python -m', never the uv launcher .exe (blocked by Smart App Control).
    uv run python -m app.data.backfill @marks
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
