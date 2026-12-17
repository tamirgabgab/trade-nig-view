<#
.SYNOPSIS
    Add ChartLab's read-only MCP server (XY7, ADR 0178) to Claude Desktop's config
    (%APPDATA%\Claude\claude_desktop_config.json), so Claude Desktop can read the running app.
.DESCRIPTION
    Writes (or updates) the "chartlab" entry under mcpServers, keeps every other entry, and backs
    the file up first. The server runs as `uv run --directory <backend> python -m
    app.tools.mcp_server` (never a uv-made .exe: Smart App Control). Run it again to check the
    entry is there. Quit Claude Desktop fully (its tray icon too) and start it again afterwards.
.PARAMETER Remove
    Delete the "chartlab" entry (the file is backed up first).
.PARAMETER Config
    Another config file (e.g. the one Claude Desktop's Settings > Developer > Edit Config opens).
.EXAMPLE
    .\scripts\install-mcp.ps1
.EXAMPLE
    .\scripts\install-mcp.ps1 -Remove
#>
param(
    [switch]$Remove,
    [string]$Config
)
. "$PSScriptRoot\_common.ps1"
Assert-Command 'uv' 'Run .\scripts\setup.ps1 first.'

$arguments = @()
if ($Remove) { $arguments += '--remove' }
if ($Config) { $arguments += @('--config', $Config) }
Push-Location $BackendDir
try {
    # 'python -m' style: never the uv launcher .exe (blocked by Smart App Control).
    uv run python ..\scripts\install_mcp.py @arguments
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
