<#
.SYNOPSIS
    Back app.db up now (and bars.db with -Bars), into data\backups and BACKUP_DIR.
.DESCRIPTION
    The backend does this by itself (app.db once a day, bars.db once a week, M0). This script is
    for a backup by hand, e.g. before a big change. It is safe while ChartLab runs: SQLite's
    online backup copies a consistent database. The copy is checked before it counts.
.PARAMETER Bars
    Back bars.db up too (it can be large).
.EXAMPLE
    .\scripts\backup.ps1
#>
param([switch]$Bars)
. "$PSScriptRoot\_common.ps1"
Assert-Command 'uv' 'Run .\scripts\setup.ps1 first.'
$backupArgs = @('now')
if ($Bars) { $backupArgs += '--bars' }
Push-Location $BackendDir
try {
    # 'python -m', never the uv launcher .exe (blocked by Smart App Control).
    uv run python -m app.storage.backup @backupArgs
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
