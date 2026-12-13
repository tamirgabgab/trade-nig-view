<#
.SYNOPSIS
    Set up ChartLab's Telegram bot for alerts (NT1, ADR 0161), or check it when it is set up.
.DESCRIPTION
    First run: opens .env in Notepad for the bot's token (from Telegram's @BotFather), then asks you
    to send any message to the new bot, reads your private chat's id once and saves it in .env, and
    sends a test message. Run again with both set: it checks the token and sends a test message.
    The token and the chat id are never printed. Restart ChartLab afterwards.
.EXAMPLE
    .\scripts\telegram-setup.ps1
#>
. "$PSScriptRoot\_common.ps1"

$envFile = Join-Path $RepoRoot '.env'
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $RepoRoot '.env.example') $envFile
    Write-Host 'Created .env from .env.example.'
}

$names = 'TELEGRAM_BOT_TOKEN', 'TELEGRAM_CHAT_ID'
$lines = @([IO.File]::ReadAllLines($envFile))
$missing = $names | Where-Object { $name = $_; -not ($lines | Where-Object { $_ -match "^\s*$name\s*=" }) }
if ($missing) {
    # Append only (never rewrite): the rest of .env keeps its bytes and encoding.
    $added = @('', '# Telegram (NT1): run .\scripts\telegram-setup.ps1, it fills both.') +
        @($missing | ForEach-Object { "$_=" })
    Add-Content -Path $envFile -Value $added -Encoding ASCII
    $lines += $added
}
$set = @{}
foreach ($name in $names) { $set[$name] = [bool]($lines | Where-Object { $_ -match "^\s*$name\s*=\s*\S" }) }

Assert-Command 'uv' 'Run .\scripts\setup.ps1 first.'
$step = 'check'
if (-not ($set['TELEGRAM_BOT_TOKEN'] -and $set['TELEGRAM_CHAT_ID'])) {
    $step = 'setup'
    if (-not $set['TELEGRAM_BOT_TOKEN']) {
        Write-Host '1. In Telegram, open @BotFather, send /newbot and follow its two questions.'
        Write-Host '2. Notepad opens .env: paste the token it gives right after TELEGRAM_BOT_TOKEN=, save (Ctrl+S) and close Notepad.'
        Start-Process notepad.exe -ArgumentList "`"$envFile`"" -Wait
    }
}
Push-Location $BackendDir
try {
    # 'python -m', never the uv launcher .exe (blocked by Smart App Control).
    uv run python -m app.notify.telegram $step
} finally {
    Pop-Location
}
exit $LASTEXITCODE
