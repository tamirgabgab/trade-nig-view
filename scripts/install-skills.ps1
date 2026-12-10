<#
.SYNOPSIS
    Copy ChartLab's Claude skills (.claude/skills/chartlab-*, DT15) to ~\.claude\skills, so
    /chartlab-plan, /chartlab-check and the others work in Claude Code from any folder. Replaces
    only the chartlab-* folders there; run it again after an update. The skills read the running
    app at http://127.0.0.1:8000 and run their scripts with `uv run --no-project python`.
.PARAMETER Remove
    Delete the chartlab-* folders from ~\.claude\skills (the repo's own copy stays).
.EXAMPLE
    .\scripts\install-skills.ps1
.EXAMPLE
    .\scripts\install-skills.ps1 -Remove
#>
param(
    [switch]$Remove
)
. "$PSScriptRoot\_common.ps1"

$source = Join-Path $RepoRoot '.claude\skills'
$target = Join-Path $HOME '.claude\skills'

Get-ChildItem -Path $target -Directory -Filter 'chartlab-*' -ErrorAction SilentlyContinue |
    ForEach-Object { Remove-Item -Recurse -Force $_.FullName }
if ($Remove) {
    Write-Host "Removed the ChartLab skills from $target." -ForegroundColor Green
    exit 0
}

New-Item -ItemType Directory -Force -Path $target | Out-Null
$copied = 0
Get-ChildItem -Path $source -Directory -Filter 'chartlab-*' | ForEach-Object {
    Copy-Item -Recurse -Force $_.FullName (Join-Path $target $_.Name)
    Get-ChildItem -Path (Join-Path $target $_.Name) -Recurse -Directory -Filter '__pycache__' |
        Remove-Item -Recurse -Force
    $copied++
}
Write-Host "Copied $copied folders to $target (the skills and their shared helper)." -ForegroundColor Green
Write-Host 'In Claude Code, type /chartlab- to see them. ChartLab must be running for them to answer.'
