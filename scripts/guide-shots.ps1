<#
.SYNOPSIS
    Retake the user guide's screenshots (docs/guide/img/*.png) on the E2E test data, with the same
    servers as the E2E tests (frontend/e2e/guide-shots.spec.ts). Commit the pictures that changed.
.EXAMPLE
    .\scripts\guide-shots.ps1
#>
. "$PSScriptRoot\_common.ps1"

$env:GUIDE_SHOTS = '1'
try {
    if (-not (Invoke-Step 'frontend: guide screenshots' $FrontendDir { npm run --silent e2e -- --trace off e2e/guide-shots.spec.ts })) { exit 1 }
} finally {
    Remove-Item Env:GUIDE_SHOTS
}
Write-Host 'Done. Commit the changed pictures in docs/guide/img.' -ForegroundColor Green
