<#
.SYNOPSIS
    Put a backup of app.db (or bars.db) back in place.
.DESCRIPTION
    Lists the backups in data\backups (date, size, and what an app.db backup holds), asks which
    one, and asks to confirm. ChartLab must be closed: the window of the desktop icon is refused,
    and the hidden backend of the live accounts is stopped (the scheduled task starts it again).
    The current file is never deleted: it is moved aside as data\app-replaced-<time>.db, with its
    -wal and -shm.
.PARAMETER From
    A backup's file name (e.g. app-20261203T120000Z.db): no list.
.PARAMETER Yes
    Do not ask to confirm.
.EXAMPLE
    .\scripts\restore.ps1
.EXAMPLE
    .\scripts\restore.ps1 -From app-20261203T120000Z.db -Yes
#>
param([string]$From = '', [switch]$Yes)
. "$PSScriptRoot\_common.ps1"
Assert-Command 'uv' 'Run .\scripts\setup.ps1 first.'

if (Get-PidFile $ForegroundPid) {
    Write-Host 'ChartLab is open: close its window first, then run this again.' -ForegroundColor Yellow
    exit 1
}
Stop-BackgroundBackend
if (Test-Url 'http://127.0.0.1:8000/api/health') {
    Write-Host 'A backend still answers on port 8000: stop it (Ctrl+C in its window), then run this again.' -ForegroundColor Yellow
    exit 1
}
$restoreArgs = @('restore')
if ($From) { $restoreArgs += @('--from', $From) }
if ($Yes) { $restoreArgs += '--yes' }
Push-Location $BackendDir
try {
    uv run python -m app.storage.backup @restoreArgs
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
