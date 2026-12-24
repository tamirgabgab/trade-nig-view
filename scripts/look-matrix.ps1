<#
.SYNOPSIS
    The look matrix (ER0): every theme with every chart background, every view in Dark and Light,
    the page backgrounds, Terminal mode, the Portfolio with a sample ledger and My colors in every
    theme, at 1440 x 900 on the E2E data
    (frontend/e2e/look-matrix.spec.ts), into data/look-matrix/<label>/ (not in git).
.EXAMPLE
    .\scripts\look-matrix.ps1 before-er1
#>
param([string]$Label = (Get-Date -Format 'yyyyMMdd-HHmm'))
. "$PSScriptRoot\_common.ps1"

$env:LOOK_MATRIX = $Label
try {
    if (-not (Invoke-Step "frontend: look matrix ($Label)" $FrontendDir { npm run --silent e2e -- --trace off e2e/look-matrix.spec.ts })) { exit 1 }
} finally {
    Remove-Item Env:LOOK_MATRIX
}
Write-Host "Done. The pictures are in data/look-matrix/$Label." -ForegroundColor Green
