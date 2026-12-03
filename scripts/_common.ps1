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

# The background backend of the live accounts (AG2, agents-background.ps1) and the app's own
# (dev.ps1): each writes its PID in data\, so the app can stop the background one and the
# background one never starts while the app runs.
$script:DataDir = Join-Path $RepoRoot 'data'
$script:BackgroundPid = Join-Path $DataDir 'backend-background.pid'
$script:ForegroundPid = Join-Path $DataDir 'backend-foreground.pid'

function Test-Url([string]$Url) {
    try {
        Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2 | Out-Null
        return $true
    } catch {
        return $false
    }
}

function Test-PidFile([string]$Path) {
    if (-not (Test-Path $Path)) { return $false }
    $id = "$(Get-Content $Path -Raw)".Trim()
    return [bool]($id -match '^\d+$' -and (Get-Process -Id ([int]$id) -ErrorAction SilentlyContinue))
}

function Stop-BackgroundBackend {
    if (-not (Test-Path $BackgroundPid)) { return }
    $id = "$(Get-Content $BackgroundPid -Raw)".Trim()
    if ($id -match '^\d+$' -and (Get-Process -Id ([int]$id) -ErrorAction SilentlyContinue)) {
        Write-Host '==> Stopping the background backend of the accounts' -ForegroundColor Cyan
        # /T: uv's python child too.
        taskkill /PID $id /T /F | Out-Null
        Start-Sleep -Seconds 1
    }
    Remove-Item $BackgroundPid -ErrorAction SilentlyContinue
}
