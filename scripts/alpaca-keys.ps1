<#
.SYNOPSIS
    Open .env in Notepad to paste the Alpaca market-data keys (Phase A, docs/ALPACA_PLAN.md).
    Creates .env from .env.example if needed and adds empty ALPACA_API_KEY_ID / ALPACA_API_SECRET_KEY
    lines if they are missing. Run it again after saving to check that both keys are set (never printed).
.EXAMPLE
    .\scripts\alpaca-keys.ps1
#>
. "$PSScriptRoot\_common.ps1"

$envFile = Join-Path $RepoRoot '.env'
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $RepoRoot '.env.example') $envFile
    Write-Host 'Created .env from .env.example.'
}

$lines = @([IO.File]::ReadAllLines($envFile))
$missing = @('ALPACA_API_KEY_ID', 'ALPACA_API_SECRET_KEY') |
    Where-Object { $name = $_; -not ($lines | Where-Object { $_ -match "^\s*$name\s*=" }) }
if ($missing) {
    # Append only (never rewrite): the rest of .env keeps its bytes and encoding.
    $added = @('', '# Alpaca market data (data only). Paste the keys after the = signs.') +
        @($missing | ForEach-Object { "$_=" })
    Add-Content -Path $envFile -Value $added -Encoding ASCII
    $lines += $added
}

foreach ($name in 'ALPACA_API_KEY_ID', 'ALPACA_API_SECRET_KEY') {
    $line = $lines | Where-Object { $_ -match "^\s*$name\s*=\s*\S" }
    $state = if ($line) { 'set' } else { 'empty' }
    Write-Host ("{0,-24} {1}" -f $name, $state)
}

Write-Host "Opening $envFile : paste each key right after its '=', save (Ctrl+S) and close Notepad."
Start-Process notepad.exe -ArgumentList "`"$envFile`""
