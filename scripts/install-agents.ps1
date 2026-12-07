<#
.SYNOPSIS
    Schedule the live paper accounts' background backend in market hours (Windows Task Scheduler).
.DESCRIPTION
    Creates (or replaces) the "ChartLab agents" task for the current user: on Monday to Friday
    from -At, every 15 minutes for -Hours hours, it runs agents-background.ps1, which keeps a
    hidden backend running while ChartLab is not open, so the accounts (AG2) decide at each bar's
    close. A run already going is left alone; a backend that fell is started again.
.PARAMETER At
    Local time the window starts. Default: Settings > Agents' (15:00 until changed; Israel: before
    the New York open in both summer time regimes). Pick a time before 09:30 New York in your own
    time zone. After a change in Settings, run this script again.
.PARAMETER Hours
    The window's length. Default: Settings > Agents' (9 until changed: to 00:00 Israel, after the
    16:00 New York close).
.PARAMETER Remove
    Delete the scheduled task instead (and stop the background backend).
.EXAMPLE
    .\scripts\install-agents.ps1
.EXAMPLE
    .\scripts\install-agents.ps1 -Remove
#>
param(
    [string]$At,
    [int]$Hours,
    [switch]$Remove
)
. "$PSScriptRoot\_common.ps1"

$name = 'ChartLab agents'
if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
    Stop-BackgroundBackend
    Write-Host "Removed the '$name' task (if it existed)." -ForegroundColor Green
    exit 0
}

if (-not $At -or -not $Hours) {
    # Settings > Agents' window, from app.db (DEF7); an explicit -At or -Hours wins.
    Assert-Command 'uv' 'Run .\scripts\setup.ps1 first.'
    Push-Location $BackendDir
    try {
        # 'python -m', never the uv launcher .exe (blocked by Smart App Control).
        $saved = (uv run python -m app.agent.hours) -split ' '
    } finally {
        Pop-Location
    }
    if ($LASTEXITCODE -ne 0 -or $saved.Count -ne 2) {
        Write-Host 'Could not read the hours from Settings: pass -At and -Hours.' -ForegroundColor Red
        exit 1
    }
    if (-not $At) { $At = $saved[0] }
    if (-not $Hours) { $Hours = [int]$saved[1] }
}

$psExe = (Get-Process -Id $PID).Path
$script = Join-Path $PSScriptRoot 'agents-background.ps1'
$action = New-ScheduledTaskAction -Execute $psExe `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`" -From $At -Hours $Hours" `
    -WorkingDirectory $RepoRoot
$days = 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $days -At $At
# A weekly trigger takes its repetition from a one-time trigger's (PowerShell 5.1 has no switch).
$repeat = New-ScheduledTaskTrigger -Once -At $At -RepetitionInterval (New-TimeSpan -Minutes 15) `
    -RepetitionDuration (New-TimeSpan -Hours $Hours)
$trigger.Repetition = $repeat.Repetition
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours ($Hours + 1))
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings `
    -Description 'Keep the ChartLab backend running in market hours for the paper accounts' `
    -Force | Out-Null

Write-Host "Scheduled '$name' on weekdays from $At for $Hours hours, every 15 minutes." -ForegroundColor Green
Write-Host 'Its log:     data\agents-background.log'
Write-Host 'Remove it:   .\scripts\install-agents.ps1 -Remove'
