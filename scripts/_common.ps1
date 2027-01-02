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
# background one never starts while the app runs. A restore or a rollback of app.db holds the
# app's too, and its own (Invoke-Restore): neither backend starts until it ends.
$script:DataDir = Join-Path $RepoRoot 'data'
$script:BackgroundPid = Join-Path $DataDir 'backend-background.pid'
$script:ForegroundPid = Join-Path $DataDir 'backend-foreground.pid'
$script:RestorePid = Join-Path $DataDir 'restore.pid'

function Test-Url([string]$Url) {
    try {
        Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2 | Out-Null
        return $true
    } catch {
        return $false
    }
}

# The browser that opens links, when it can show a page in a window of its own (--app: Edge,
# Chrome, Brave), else $null. The user's own one: it holds the page's stores and permissions.
function Get-AppBrowser {
    try {
        $choice = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice'
        $open = Get-ItemProperty "Registry::HKEY_CLASSES_ROOT\$($choice.ProgId)\shell\open\command"
        if ($open.'(default)' -match '^"([^"]+\\(msedge|chrome|brave)\.exe)"') { return $Matches[1] }
    } catch {
        # No choice recorded: a tab, as before.
    }
    return $null
}

# Open the page in a window of its own (FL1, ADR 0245). Whatever fails on the way, a tab opens.
function Open-Page([string]$Url) {
    try {
        $browser = Get-AppBrowser
        if ($browser) {
            Start-Process $browser "--app=$Url"
            return
        }
    } catch {
        Write-Host '    a window of its own did not open: a tab instead' -ForegroundColor DarkGray
    }
    Start-Process $Url
}

# A PID file holds "<id> <start time ticks>": Windows reuses ids, the start time tells them apart.
function Write-PidFile([string]$Path, [System.Diagnostics.Process]$Process) {
    Set-Content -Path $Path -Value "$($Process.Id) $($Process.StartTime.Ticks)" -Encoding ascii
}

# The process a PID file names while it still runs, else $null.
function Get-PidFile([string]$Path) {
    if (-not (Test-Path $Path)) { return $null }
    $id, $ticks = "$(Get-Content $Path -Raw)".Trim() -split ' '
    if ($id -notmatch '^\d+$') { return $null }
    $process = Get-Process -Id ([int]$id) -ErrorAction SilentlyContinue
    if (-not $process) { return $null }
    try {
        if ("$($process.StartTime.Ticks)" -eq $ticks) { return $process }
    } catch {
        # Another user's process (its start time is denied): the id was reused.
    }
    return $null
}

# Remove a PID file of this process only, never another's.
function Remove-OwnPidFile([string]$Path) {
    $own = Get-PidFile $Path
    if ($own -and $own.Id -eq $PID) { Remove-Item $Path -ErrorAction SilentlyContinue }
}

function Stop-BackgroundBackend {
    $process = Get-PidFile $BackgroundPid
    if ($process) {
        Write-Host '==> Stopping the background backend of the accounts' -ForegroundColor Cyan
        # /T: uv's python child too.
        taskkill /PID $process.Id /T /F | Out-Null
        Start-Sleep -Seconds 1
    }
    Remove-Item $BackgroundPid -ErrorAction SilentlyContinue
}

# 'app.storage.backup @BackupArgs' (a restore or a rollback) with no backend running, and none
# started until it ends (ADR 0334). It ends the script with its exit code: a value returned would
# be caught with the output, and the questions asked would not show.
function Invoke-Restore([string[]]$BackupArgs) {
    if (Get-PidFile $RestorePid) {
        Write-Host 'A backup is being put back in another window: finish it there first.' -ForegroundColor Yellow
        exit 1
    }
    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
    Push-Location $BackendDir
    try {
        # Written before the check: the icon looks for it again once it wrote its own.
        Write-PidFile $RestorePid (Get-Process -Id $PID)
        if (Get-PidFile $ForegroundPid) {
            Write-Host 'ChartLab is open: close its window first, then run this again.' -ForegroundColor Yellow
            exit 1
        }
        # The open app's too: the accounts' task starts nothing beside it, also a task that has run
        # since before an update brought this lock.
        Write-PidFile $ForegroundPid (Get-Process -Id $PID)
        Stop-BackgroundBackend
        if (Test-Url 'http://127.0.0.1:8000/api/health') {
            Write-Host 'A backend still answers on port 8000: stop it (Ctrl+C in its window), then run this again.' -ForegroundColor Yellow
            exit 1
        }
        uv run python -m app.storage.backup @BackupArgs
        exit $LASTEXITCODE
    } finally {
        Pop-Location
        # Last its own: without it the icon would take the other for an open ChartLab.
        Remove-OwnPidFile $ForegroundPid
        Remove-OwnPidFile $RestorePid
    }
}
