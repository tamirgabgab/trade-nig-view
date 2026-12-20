<#
.SYNOPSIS
    The demo day (OP3): every demo step that needs your real data, checked through ChartLab's API
    while it runs, PASS, FAIL or SKIP by step number. Saves data\demo-day.txt (no amounts, holdings or
    keys): paste it into the Claude session.
.EXAMPLE
    .\scripts\demo-day.ps1
#>
. "$PSScriptRoot\_common.ps1"
$ok = Invoke-Step 'demo day' $BackendDir { uv run python ..\scripts\demo_day.py }
if (-not $ok) { exit 1 }
