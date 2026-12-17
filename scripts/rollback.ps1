<#
.SYNOPSIS
    Put app.db back as it was before the last upgrade of its schema, and pin the code to the
    version that last opened it.
.DESCRIPTION
    A new version of ChartLab that changes app.db's schema backs the file up first
    (data\backups\app-v<from>-to-v<to>-<time>.db, AB3). This puts the newest of those back: the
    current file is never deleted (it is moved aside as data\app-replaced-<time>.db, with its
    -wal and -shm), then the code is checked out at the commit that last opened the old file, so
    the desktop icon and the hidden backend run a version that reads it. The desktop icon does not
    update while the code is pinned; to go back to the newest version: git switch main.
    ChartLab must be closed: the window of the desktop icon is refused, and the hidden backend of
    the live accounts is stopped (the scheduled task starts it again, on the pinned code).
.PARAMETER Yes
    Do not ask to confirm.
.EXAMPLE
    .\scripts\rollback.ps1
#>
param([switch]$Yes)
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
$rollbackArgs = @('rollback')
if ($Yes) { $rollbackArgs += '--yes' }
Push-Location $BackendDir
try {
    uv run python -m app.storage.backup @rollbackArgs
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
