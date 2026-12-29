<#
.SYNOPSIS
    Make the password that encrypts the backups copied to the second folder (DH1), or check it.
.DESCRIPTION
    The second folder is set first (Settings > Storage, or BACKUP_DIR in .env).
    First run: makes a random password, saves it in .env as BACKUP_PASSWORD and shows it once in this
    window, for you to keep in a password manager. On a new computer whose second folder holds
    encrypted copies already, it asks for their password first. Run again: it checks that the
    password opens the newest copy, and never shows it. Restart ChartLab afterwards.
.EXAMPLE
    .\scripts\backup-password.ps1
#>
. "$PSScriptRoot\_common.ps1"
Assert-Command 'uv' 'Run .\scripts\setup.ps1 first.'

$envFile = Join-Path $RepoRoot '.env'
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $RepoRoot '.env.example') $envFile
    Write-Host 'Created .env from .env.example.'
}
Push-Location $BackendDir
try {
    # 'python -m', never the uv launcher .exe (blocked by Smart App Control).
    uv run python -m app.storage.backup password --env $envFile
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
