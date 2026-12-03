<#
.SYNOPSIS
    Schedule the live paper accounts' background backend in market hours (Windows Task Scheduler).
.DESCRIPTION
    Creates (or replaces) the "ChartLab agents" task for the current user: on Monday to Friday
    from -At, every 15 minutes for -Hours hours, it runs agents-background.ps1, which keeps a
    hidden backend running while ChartLab is not open, so the accounts (AG2) decide at each bar's
    close. A run already going is left alone; a backend that fell is started again.
.PARAMETER At
    Local time the window starts. Default 15:00 (Israel: before the New York open in both summer
    time regimes). Pick a time before 09:30 New York in your own time zone.
.PARAMETER Hours
    The window's length. Default 9 (to 00:00 Israel: after the 16:00 New York close).
.PARAMETER Remove
    Delete the scheduled task instead (and stop the background backend).
.EXAMPLE
    .\scripts\install-agents.ps1
.EXAMPLE
    .\scripts\install-agents.ps1 -Remove
#>
param(
    [string]$At = '15:00',
    [int]$Hours = 9,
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
