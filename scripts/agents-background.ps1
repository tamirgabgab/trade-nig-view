<#
.SYNOPSIS
    Keep a hidden backend running in market hours, so the live paper accounts (AG2) see every bar.
.DESCRIPTION
    Started by the "ChartLab agents" scheduled task (install-agents.ps1) every 15 minutes in its
    window. It watches every minute until the window ends: when no backend answers and ChartLab is
    not open, it starts one hidden (no reload, its output in data\agents-background.log), and at
    the window's end it stops the one it started. The desktop shortcut (dev.ps1) takes over: it
    stops the hidden backend and starts its own; when its window closes, the hidden one is back
    within a minute, and the bars closed meanwhile are decided at once (marked late).
.PARAMETER From
    Local time the window starts. Default 15:00 (Israel: before the New York open in both summer
    time regimes).
.PARAMETER Hours
    The window's length. Default 9 (to 00:00 Israel: after the New York close).
.EXAMPLE
    .\scripts\agents-background.ps1
#>
param(
    [string]$From = '15:00',
    [int]$Hours = 9
)
. "$PSScriptRoot\_common.ps1"

$HealthUrl = 'http://127.0.0.1:8000/api/health'
$log = Join-Path $DataDir 'agents-background.log'

function Test-Backend {
    try {
        Invoke-WebRequest -Uri $HealthUrl -UseBasicParsing -TimeoutSec 2 | Out-Null
        return $true
    } catch {
        return $false
    }
}

# The window this run belongs to: the last start at or before now, and its end.
$start = [datetime]::Today.Add([TimeSpan]::Parse($From))
if ($start -gt (Get-Date)) { $start = $start.AddDays(-1) }
$stop = $start.AddHours($Hours)
if ((Get-Date) -ge $stop) {
    Write-Host "Outside the window ($From for $Hours hours): nothing to do."
    exit 0
}
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

while ((Get-Date) -lt $stop) {
    $open = Test-PidFile $ForegroundPid
    if (-not $open -and -not (Test-PidFile $BackgroundPid) -and -not (Test-Backend)) {
        # 'python -m uvicorn', not uvicorn.exe: Smart App Control blocks uv's launchers.
        $uvicornArgs = @('run', 'python', '-m', 'uvicorn', '--factory', 'app.main:create_app',
            '--host', '127.0.0.1', '--port', '8000', '--timeout-graceful-shutdown', '3')
        $backend = Start-Process -FilePath 'uv' -ArgumentList $uvicornArgs -PassThru `
            -WorkingDirectory $BackendDir -WindowStyle Hidden `
            -RedirectStandardOutput $log -RedirectStandardError "$log.err"
        Set-Content -Path $BackgroundPid -Value $backend.Id -Encoding ascii
    }
    Start-Sleep -Seconds 60
}
Stop-BackgroundBackend
