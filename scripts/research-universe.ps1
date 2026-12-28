<#
.SYNOPSIS
    Refresh the research universe's membership files (QB4, ADR 0148): backend\config\research.
.DESCRIPTION
    Downloads the S&P 500's membership since 2016 and today's list from fja05680/sp500 (MIT, built
    from Wikipedia), today's Nasdaq-100 from Wikipedia (MX7), and, with Alpaca keys in .env, the
    renamed tickers of the past members from
    Alpaca's corporate actions (market data only; the keys are never printed). Review the diff,
    then commit backend\config\research; the app reads the new files on its next start.
.EXAMPLE
    .\scripts\research-universe.ps1
#>
. "$PSScriptRoot\_common.ps1"
Assert-Command 'uv' 'Run .\scripts\setup.ps1 first.'

Push-Location $BackendDir
try {
    # 'python -m' style: never the uv launcher .exe (blocked by Smart App Control).
    uv run python ..\scripts\research_universe.py
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
