# Shared helpers for ChartLab PowerShell scripts. Dot-source: . "$PSScriptRoot\_common.ps1"
$ErrorActionPreference = 'Stop'
# Show UTF-8 output (e.g. vitest check marks) correctly in Windows PowerShell 5.1 consoles.
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$script:RepoRoot = Split-Path -Parent $PSScriptRoot
$script:BackendDir = Join-Path $RepoRoot 'backend'
$script:FrontendDir = Join-Path $RepoRoot 'frontend'

function Assert-Command([string]$Name, [string]$Hint) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "'$Name' was not found on PATH. $Hint"
    }
}

function Invoke-Step([string]$Title, [string]$Directory, [scriptblock]$Command) {
    Write-Host "==> $Title" -ForegroundColor Cyan
    Push-Location $Directory
    try {
        & $Command | Out-Host
        $code = $LASTEXITCODE
    } finally {
        Pop-Location
    }
    return ($code -eq 0 -or $null -eq $code)
}

# An install leaves a stamp of its lock files' hashes in the folder it fills (.venv, node_modules),
# written only once it succeeds: update.ps1 installs again whenever the stamp is missing or stale,
# so a failed or interrupted install is tried again on the next start.
$script:BackendLocks = @('uv.lock', 'pyproject.toml', '.python-version')
$script:FrontendLocks = @('package-lock.json', 'package.json')

function Get-LockStamp([string]$Dir, [string[]]$Files) {
    $hashes = foreach ($file in $Files) {
        $path = Join-Path $Dir $file
        if (Test-Path $path) { (Get-FileHash $path -Algorithm SHA256).Hash } else { '-' }
    }
    return ($hashes -join ' ')
}

function Test-Installed([string]$Dir, [string]$Into, [string[]]$Files) {
    $stamp = Join-Path (Join-Path $Dir $Into) '.chartlab-lock'
    if (-not (Test-Path $stamp)) { return $false }
    return "$(Get-Content $stamp -Raw)".Trim() -eq (Get-LockStamp $Dir $Files)
}

function Save-Installed([string]$Dir, [string]$Into, [string[]]$Files) {
    $stamp = Join-Path (Join-Path $Dir $Into) '.chartlab-lock'
    Set-Content -Path $stamp -Value (Get-LockStamp $Dir $Files) -Encoding ascii
}
