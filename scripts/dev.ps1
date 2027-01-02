<#
.SYNOPSIS
    Development: the backend (http://127.0.0.1:8000, reloading on every change) and Vite's
    frontend (http://localhost:5173) together. Press Ctrl+C (or close the window) to stop both.
.PARAMETER Open
    The app as the desktop shortcut runs it (see install-shortcut.ps1): one process (app.serve,
    OP1) with the API on 8000 and the built page on http://localhost:5173, rebuilt first when its
    code changed. The page opens in its own window (Edge, Chrome or Brave; another default browser
    opens a tab). If ChartLab already runs, only one more window opens on it. The latest version is
    downloaded first (update.ps1) unless -NoUpdate is given.
.PARAMETER NoUpdate
    With -Open: skip the automatic update and start the version already on disk.
.EXAMPLE
    .\scripts\dev.ps1
.EXAMPLE
    .\scripts\dev.ps1 -Open
#>
param([switch]$Open, [switch]$NoUpdate)

. "$PSScriptRoot\_common.ps1"

$AppUrl = 'http://localhost:5173'
$HealthUrl = 'http://127.0.0.1:8000/api/health'

function Start-ChartLab {
    $Host.UI.RawUI.WindowTitle = 'ChartLab - close this window to stop'

    # Another ChartLab window (its PID file): show it. Not by the addresses: the hidden backend
    # serves them too, and it gives way to this window (below).
    if (Get-PidFile $ForegroundPid) {
        Write-Host "ChartLab is already open at $AppUrl" -ForegroundColor Green
        if ($Open) { Open-Page $AppUrl }
        return
    }

    # The live accounts' hidden backend (agents-background.ps1) gives way to this one: it is
    # stopped, and it stays off while this window is open (its PID file).
    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
    Write-PidFile $ForegroundPid (Get-Process -Id $PID)
    if (Get-PidFile $RestorePid) {
        throw 'A backup is being put back in another window. Finish it there, then open ChartLab again.'
    }
    Stop-BackgroundBackend

    # A ChartLab started another way (python -m app.serve in a terminal) answers still: use it.
    if ((Test-Url $AppUrl) -and (Test-Url $HealthUrl)) {
        Write-Host "ChartLab is already running at $AppUrl" -ForegroundColor Green
        if ($Open) { Open-Page $AppUrl }
        return
    }

    if ($Open -and -not $NoUpdate) {
        # Desktop shortcut: fetch the latest version and reinstall libraries if they changed.
        & "$PSScriptRoot\update.ps1"
        if ($LASTEXITCODE -ne 0) { throw 'Installing the updated libraries failed. Run .\scripts\setup.ps1 and read its error.' }
    }

    Assert-Command 'uv' 'Run .\scripts\setup.ps1 first.'
    # 'python -m ...' instead of the .exe launchers: Windows Smart App Control / Application
    # Control blocks the unsigned launcher .exe files that uv generates in .venv.
    if ($Open) {
        # One process (OP1): the API and the built page, rebuilt first when its code changed. No
        # reload: on Windows the uvicorn reloader restarts the server with a console Ctrl+C
        # event, which also reached this window and closed it without any error message.
        Write-Host "==> ChartLab on $AppUrl (API on http://127.0.0.1:8000)" -ForegroundColor Cyan
        $backendArgs = @('run', 'python', '-m', 'app.serve')
    } else {
        Assert-Command 'npm' 'Run .\scripts\setup.ps1 first.'
        Write-Host '==> Backend on http://127.0.0.1:8000 (API docs: /api/docs)' -ForegroundColor Cyan
        # --timeout-graceful-shutdown: an open page holds the live-price stream (/api/live)
        # forever, and without a limit the server would wait for it on every stop and reload.
        $backendArgs = @('run', 'python', '-m', 'uvicorn', '--factory', 'app.main:create_app', '--host', '127.0.0.1', '--port', '8000', '--timeout-graceful-shutdown', '3', '--reload')
    }
    $backend = Start-Process -FilePath 'uv' -NoNewWindow -PassThru -WorkingDirectory $BackendDir `
        -ArgumentList $backendArgs
    $null = $backend.Handle  # Windows PowerShell 5.1 gives the exit code only after this

    # Wait until the API answers, and stop early with a clear message if the backend dies.
    # The first start after an update can take a minute: Windows Defender scans pandas/numpy, and
    # with -Open the page is built first when its code changed (longer on a slow machine).
    $started = Get-Date
    $deadline = $started.AddSeconds($(if ($Open) { 600 } else { 180 }))
    $nextNote = $started.AddSeconds(15)
    $ready = $false
    while ((Get-Date) -lt $deadline -and -not $backend.HasExited) {
        if (Test-Url $HealthUrl) {
            $ready = $true
            break
        }
        if ((Get-Date) -gt $nextNote) {
            $waited = [int]((Get-Date) - $started).TotalSeconds
            Write-Host "    still starting ($waited s)... the first start after an update can take a minute" -ForegroundColor DarkGray
            $nextNote = (Get-Date).AddSeconds(15)
        }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) {
        if (-not $backend.HasExited) { taskkill /PID $backend.Id /T /F | Out-Null }
        throw 'Backend did not start (see the error above).'
    }
    Write-Host '==> Backend is up' -ForegroundColor Green

    try {
        if ($Open) {
            Write-Host '==> Opening ChartLab in its own window... (close this black window to stop ChartLab)' -ForegroundColor Cyan
            Open-Page $AppUrl
            while (-not $backend.HasExited) { Start-Sleep -Milliseconds 500 }
            # 0xC000013A: stopped by Ctrl+C or by closing the window.
            if ($backend.ExitCode -notin @(0, -1073741510)) {
                throw "ChartLab stopped with exit code $($backend.ExitCode) (see the error above)."
            }
        } else {
            Write-Host "==> Frontend on $AppUrl" -ForegroundColor Cyan
            Push-Location $FrontendDir
            try {
                npm run dev
                if ($LASTEXITCODE -ne 0) {
                    throw "Frontend stopped with exit code $LASTEXITCODE (see the error above)."
                }
            } finally {
                Pop-Location
            }
        }
    } finally {
        if (-not $backend.HasExited) {
            Write-Host '==> Stopping backend' -ForegroundColor Cyan
            if ($IsWindows -or $env:OS -eq 'Windows_NT') {
                # /T kills the uvicorn reloader's child process too.
                taskkill /PID $backend.Id /T /F | Out-Null
            } else {
                Stop-Process -Id $backend.Id -Force
            }
        }
    }
}

try {
    try {
        Start-ChartLab
    } finally {
        # Before the error below waits to be read: a window that only shows one is no open ChartLab.
        # Ours only: a second window that found ChartLab running wrote none. A file left behind (the
        # window closed) names a process that is gone: the background backend reads it as none.
        $own = Get-PidFile $ForegroundPid
        if ($own -and $own.Id -eq $PID) {
            Remove-Item $ForegroundPid -ErrorAction SilentlyContinue
        }
    }
} catch {
    Write-Host ''
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    if ($Open) {
        # Started from the desktop shortcut: keep the window open so the error can be read.
        Read-Host 'Press Enter to close this window'
    }
    exit 1
}
