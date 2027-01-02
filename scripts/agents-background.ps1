<#
.SYNOPSIS
    Keep a hidden backend running, so the live paper accounts (AG2) see every bar and the alerts
    reach Telegram (NT1). It serves the page too, on http://localhost:5173 (app.serve, OP1).
.DESCRIPTION
    Started by the "ChartLab agents" scheduled task (install-agents.ps1) every 15 minutes in its
    window. It watches every minute until the window ends: when no backend answers and ChartLab is
    not open, it starts one hidden (no reload, its output in data\agents-background.log), not
    while a restore or a rollback of app.db runs, and at
    the window's end it stops the one it started. The desktop shortcut (dev.ps1) takes over: it
    stops the hidden backend and starts its own; when its window closes, the hidden one is back
    within a minute, and the bars closed meanwhile are decided at once (marked late).
.PARAMETER From
    Local time the window starts. Default 15:00 (Israel: before the New York open in both summer
    time regimes).
.PARAMETER Hours
    The window's length. Default 9 (to 00:00 Israel: after the New York close).
.PARAMETER Always
    No window: watch until the task is stopped (Settings > Agents' "Background always").
.EXAMPLE
    .\scripts\agents-background.ps1
#>
param(
    [string]$From = '15:00',
    [int]$Hours = 9,
    [switch]$Always
)
. "$PSScriptRoot\_common.ps1"

$HealthUrl = 'http://127.0.0.1:8000/api/health'
$log = Join-Path $DataDir 'agents-background.log'

# The window this run belongs to: the last start at or before now, and its end (none: Always).
$start = [datetime]::Today.Add([TimeSpan]::Parse($From))
if ($start -gt (Get-Date)) { $start = $start.AddDays(-1) }
$stop = if ($Always) { [datetime]::MaxValue } else { $start.AddHours($Hours) }
if ((Get-Date) -ge $stop) {
    Write-Host "Outside the window ($From for $Hours hours): nothing to do."
    exit 0
}
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

while ((Get-Date) -lt $stop) {
    $open = (Get-PidFile $ForegroundPid) -or (Get-PidFile $RestorePid)
    if (-not $open -and -not (Get-PidFile $BackgroundPid) -and -not (Test-Url $HealthUrl)) {
        # 'python -m', not an .exe: Smart App Control blocks uv's launchers.
        $serveArgs = @('run', 'python', '-m', 'app.serve')
        $backend = Start-Process -FilePath 'uv' -ArgumentList $serveArgs -PassThru `
            -WorkingDirectory $BackendDir -WindowStyle Hidden `
            -RedirectStandardOutput $log -RedirectStandardError "$log.err"
        Write-PidFile $BackgroundPid $backend
        # A ChartLab opened or a restore begun meanwhile looked for this PID too early.
        if ((Get-PidFile $ForegroundPid) -or (Get-PidFile $RestorePid)) { Stop-BackgroundBackend }
    }
    Start-Sleep -Seconds 60
}
Stop-BackgroundBackend
