<#
.SYNOPSIS
    Record the demo walkthroughs (frontend/e2e/demo-<phase>.spec.ts) on the E2E test data, one video
    per walkthrough, into data\demo-videos, and open the page that lists them with their steps
    (OP3). The numbers on the screen are the steps of HANDOFF.md. No network.
.PARAMETER Phase
    One phase only (e.g. TY or UT); all of them without it.
.EXAMPLE
    .\scripts\demo-videos.ps1 TY
#>
param([string]$Phase = '')
. "$PSScriptRoot\_common.ps1"

$out = Join-Path $RepoRoot 'data\demo-videos'
$spec = if ($Phase) { "e2e/demo-$($Phase.ToLower()).spec.ts" } else { 'e2e/demo-' }
# The phase's old videos go, so the page lists only this run's.
if (Test-Path $out) {
    $old = if ($Phase) { "$($Phase.ToLower())-*" } else { '*' }
    Get-ChildItem $out -Filter $old | Remove-Item -Force
}
$env:DEMO_VIDEO = '1'
try {
    $ok = Invoke-Step 'frontend: demo videos' $FrontendDir { npm run --silent e2e -- --trace off $spec }
} finally {
    Remove-Item Env:DEMO_VIDEO
}
$index = Join-Path $out 'index.html'
if (Test-Path $index) { Invoke-Item $index }
if (-not $ok) {
    Write-Host 'A walkthrough failed: its video shows where (marked "failed" on the page).' -ForegroundColor Yellow
    exit 1
}
Write-Host "Done: $index" -ForegroundColor Green
