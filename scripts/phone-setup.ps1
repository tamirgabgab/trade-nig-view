<#
.SYNOPSIS
    Open ChartLab's way in for the phone (PH1, ADR 0320) on a private network of your own devices,
    check it, or close it.
.DESCRIPTION
    Needs Tailscale on this computer and on the phone, signed in to one account of your own; this
    script signs in to nothing and keeps no key. It checks that Tailscale is connected and that
    nothing of this computer is shared with the internet, asks before the computer's name is
    published (HTTPS needs that), shares the phone's port with your own devices alone, and offers to
    keep ChartLab answering while its window is closed (install-agents.ps1). Run it again to check.
    Then, in ChartLab: Settings > Phone, Show a code.
.PARAMETER Remove
    Close the way in and forget every paired phone.
.EXAMPLE
    .\scripts\phone-setup.ps1
.EXAMPLE
    .\scripts\phone-setup.ps1 -Remove
#>
param([switch]$Remove)
. "$PSScriptRoot\_common.ps1"
Assert-Command 'uv' 'Run .\scripts\setup.ps1 first.'

$arguments = @()
if ($Remove) { $arguments += '--remove' }
Push-Location $BackendDir
try {
    # 'python -m' style: never the uv launcher .exe (blocked by Smart App Control).
    uv run python ..\scripts\phone_setup.py @arguments
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
if ($code -notin 0, 10) { exit 1 }

$task = Get-ScheduledTask -TaskName 'ChartLab agents' -ErrorAction SilentlyContinue
if (-not $Remove -and -not $task) {
    Write-Host ''
    Write-Host 'The phone is answered while ChartLab runs. A hidden ChartLab can run from the Windows'
    Write-Host 'sign-in, so that its window need not be open (also for the alerts and paper accounts).'
    if ((Read-Host 'Set that up now? [y/N]') -match '^(y|yes)$') {
        & "$PSScriptRoot\install-agents.ps1"
    }
}
if ($code -eq 10 -and (Get-PidFile $BackgroundPid)) {
    # It opened without the phone's port; its task starts it again within a minute.
    Stop-BackgroundBackend
    Write-Host 'The hidden ChartLab starts again within a minute.'
}
exit 0
