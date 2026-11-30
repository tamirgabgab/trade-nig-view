<#
.SYNOPSIS
    Auto-fix lint and formatting issues (ruff --fix, ruff format, eslint --fix, prettier --write).
.EXAMPLE
    .\scripts\lint.ps1
#>
. "$PSScriptRoot\_common.ps1"

$steps = @(
    @{ Name = 'backend: ruff check --fix'; Dir = $BackendDir; Cmd = { uv run python -m ruff check --fix . } },
    @{ Name = 'backend: ruff format'; Dir = $BackendDir; Cmd = { uv run python -m ruff format . } },
    @{ Name = 'frontend: eslint --fix'; Dir = $FrontendDir; Cmd = { npx eslint . --fix } },
    @{ Name = 'frontend: prettier --write'; Dir = $FrontendDir; Cmd = { npm run --silent format } }
)

# What a fixer cannot fix fails its step: say so and exit 1, as test.ps1 does.
$failed = @()
foreach ($step in $steps) {
    if (-not (Invoke-Step $step.Name $step.Dir $step.Cmd)) { $failed += $step.Name }
}
if ($failed.Count -gt 0) {
    Write-Host "FAILED (fix by hand): $($failed -join ', ')" -ForegroundColor Red
    exit 1
}
Write-Host 'Done. Run .\scripts\test.ps1 to verify.' -ForegroundColor Green
