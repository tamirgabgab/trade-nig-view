<#
.SYNOPSIS
    Run every quality gate: backend (ruff, ruff format, pyright, pytest), the documents'
    links and frontend (eslint, prettier, api types, tsc, vitest). Exits non-zero if any gate fails.
.PARAMETER Static
    Only the 8 static gates (no pytest, no vitest): CI's static job, whose tests run in shards.
.EXAMPLE
    .\scripts\test.ps1
#>
param([switch]$Static)
. "$PSScriptRoot\_common.ps1"

$steps = @(
    @{ Name = 'backend: ruff check'; Dir = $BackendDir; Cmd = { uv run python -m ruff check . ../.claude/skills --config pyproject.toml } },
    @{ Name = 'backend: ruff format --check'; Dir = $BackendDir; Cmd = { uv run python -m ruff format --check . ../.claude/skills --config pyproject.toml } },
    @{ Name = 'backend: pyright'; Dir = $BackendDir; Cmd = { uv run python -m pyright } },
    @{ Name = 'docs: links'; Dir = $BackendDir; Cmd = { uv run python ../scripts/check_links.py } },
    # No coverage here: it costs a third of pytest's time; CI's nightly coverage job reports it.
    @{ Name = 'backend: pytest'; Dir = $BackendDir; Cmd = { uv run python -m pytest }; Tests = $true },
    @{ Name = 'frontend: eslint'; Dir = $FrontendDir; Cmd = { npm run --silent lint } },
    @{ Name = 'frontend: prettier'; Dir = $FrontendDir; Cmd = { npm run --silent format:check } },
    @{ Name = 'frontend: api types'; Dir = $FrontendDir; Cmd = { npm run --silent check:api } },
    @{ Name = 'frontend: tsc'; Dir = $FrontendDir; Cmd = { npm run --silent typecheck } },
    @{ Name = 'frontend: vitest'; Dir = $FrontendDir; Cmd = { npm run --silent test }; Tests = $true }
)
if ($Static) { $steps = @($steps | Where-Object { -not $_.Tests }) }

$failed = @()
foreach ($step in $steps) {
    if (-not (Invoke-Step $step.Name $step.Dir $step.Cmd)) { $failed += $step.Name }
}

Write-Host ''
if ($failed.Count -gt 0) {
    Write-Host "FAILED: $($failed -join ', ')" -ForegroundColor Red
    exit 1
}
Write-Host "All $($steps.Count) gates passed." -ForegroundColor Green
