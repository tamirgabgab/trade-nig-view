<#
.SYNOPSIS
    Bring this ChartLab checkout up to date: fast-forward pull of the current branch, then
    reinstall dependencies only if the lock files changed since the last install that succeeded.
.DESCRIPTION
    Safe by design:
      - Only 'git pull --ff-only': never merges, never rewrites local work.
      - If the pull fails (offline, local changes in the way, no upstream), ChartLab keeps
        running the version already on disk and a warning is printed.
      - Exit code 1 only when installing dependencies fails (the app would not start); the next
        run tries that install again (the stamp of _common.ps1 is written only on success).
    The desktop shortcut runs this automatically (dev.ps1 -Open).
.EXAMPLE
    .\scripts\update.ps1
#>
. "$PSScriptRoot\_common.ps1"

function Write-Warn([string]$Text) {
    Write-Host "WARNING: $Text" -ForegroundColor Yellow
}

function Get-Head {
    $head = git -C $RepoRoot rev-parse HEAD
    if ($LASTEXITCODE -ne 0) { return $null }
    return "$head".Trim()
}

function Switch-ToMain {
    # Older installs were cloned from a work branch (claude/...). New versions are published on
    # 'main', so move the checkout to 'main' once, and only when nothing can be lost: no local
    # changes to tracked files, and every local commit is already on origin/main.
    $branch = "$(git -C $RepoRoot rev-parse --abbrev-ref HEAD)".Trim()
    if ($LASTEXITCODE -ne 0 -or $branch -eq 'main') { return }
    git -C $RepoRoot fetch --quiet origin main
    if ($LASTEXITCODE -ne 0) { return }
    git -C $RepoRoot merge-base --is-ancestor HEAD origin/main
    if ($LASTEXITCODE -ne 0) {
        Write-Warn "Staying on branch '$branch': it has commits that are not on 'main'."
        return
    }
    $dirty = @(git -C $RepoRoot status --porcelain --untracked-files=no)
    if ($dirty.Count -gt 0) {
        Write-Warn "Staying on branch '$branch': it has local changes."
        return
    }
    git -C $RepoRoot show-ref --verify --quiet refs/heads/main
    if ($LASTEXITCODE -eq 0) {
        git -C $RepoRoot merge-base --is-ancestor main origin/main
        if ($LASTEXITCODE -ne 0) {
            Write-Warn "Staying on branch '$branch': the local 'main' has commits that are not on GitHub."
            return
        }
        git -C $RepoRoot branch --force main origin/main | Out-Host
    } else {
        git -C $RepoRoot branch --track main origin/main | Out-Host
    }
    if ($LASTEXITCODE -ne 0) { return }
    git -C $RepoRoot switch main | Out-Host
    if ($LASTEXITCODE -eq 0) {
        Write-Host "==> Moved from branch '$branch' to 'main' (where new versions are published)" -ForegroundColor Green
    }
}

function Update-Code {
    if (-not (Get-Command 'git' -ErrorAction SilentlyContinue)) {
        Write-Warn 'git is not installed: skipping the update.'
        return
    }
    $before = Get-Head
    if ($null -eq $before) {
        Write-Warn 'This folder is not a git checkout: skipping the update.'
        return
    }
    # A detached HEAD is a pinned version (rollback.ps1, AB3): it stays until the user moves it.
    if ("$(git -C $RepoRoot rev-parse --abbrev-ref HEAD)".Trim() -eq 'HEAD') {
        Write-Warn "The code is pinned at $($before.Substring(0, 12)) (rollback): not updating. To go back to the newest version: git -C `"$RepoRoot`" switch main"
        return
    }

    Write-Host '==> Checking GitHub for updates...' -ForegroundColor Cyan
    $env:GIT_TERMINAL_PROMPT = '0'  # never hang on a credentials prompt
    Switch-ToMain
    git -C $RepoRoot pull --ff-only | Out-Host
    if ($LASTEXITCODE -ne 0) {
        Write-Warn 'Could not download updates (see the message above). Starting the version already on this computer.'
        return
    }

    $after = Get-Head
    if ($after -eq $before) {
        Write-Host '==> Already up to date' -ForegroundColor Green
        return
    }
    $changed = @(git -C $RepoRoot diff --name-only $before $after)
    $count = "$(git -C $RepoRoot rev-list --count "$before..$after")".Trim()
    Write-Host "==> Updated: $count new commit(s), $($changed.Count) file(s) changed" -ForegroundColor Green
    git -C $RepoRoot log --oneline --no-decorate "$before..$after" | Out-Host
}

Update-Code

if (-not (Test-Installed $BackendDir '.venv' $BackendLocks)) {
    Assert-Command 'uv' 'Run .\scripts\setup.ps1 first.'
    if (-not (Invoke-Step 'Backend libraries changed: uv sync' $BackendDir { uv sync })) {
        Write-Host 'ERROR: uv sync failed (see above).' -ForegroundColor Red
        exit 1
    }
    Save-Installed $BackendDir '.venv' $BackendLocks
}
if (-not (Test-Installed $FrontendDir 'node_modules' $FrontendLocks)) {
    Assert-Command 'npm' 'Run .\scripts\setup.ps1 first.'
    if (-not (Invoke-Step 'Frontend libraries changed: npm ci' $FrontendDir { npm ci })) {
        Write-Host 'ERROR: npm ci failed (see above).' -ForegroundColor Red
        exit 1
    }
    Save-Installed $FrontendDir 'node_modules' $FrontendLocks
}
exit 0
