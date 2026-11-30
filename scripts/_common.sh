#!/usr/bin/env bash
# Shared helpers for ChartLab bash scripts. Source: . "$(dirname "$0")/_common.sh"
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$REPO_ROOT/backend"
FRONTEND_DIR="$REPO_ROOT/frontend"

require() {
  command -v "$1" >/dev/null 2>&1 || { echo "'$1' not found on PATH. $2" >&2; exit 1; }
}

step() { printf '\033[36m==> %s\033[0m\n' "$1"; }

# An install leaves a stamp of its lock files' checksums in the folder it fills (.venv,
# node_modules), written only once it succeeds: update.sh installs again whenever the stamp is
# missing or stale, so a failed or interrupted install is tried again. Mirrors _common.ps1.
BACKEND_LOCKS=(uv.lock pyproject.toml .python-version)
FRONTEND_LOCKS=(package-lock.json package.json)
lock_stamp() { # DIR FILE...
  local dir="$1" f; shift
  for f in "$@"; do if [ -f "$dir/$f" ]; then cksum <"$dir/$f"; else echo -; fi; done
}
installed() { # DIR INTO FILE...
  local dir="$1" into="$2"; shift 2
  [ -f "$dir/$into/.chartlab-lock" ] && [ "$(cat "$dir/$into/.chartlab-lock")" = "$(lock_stamp "$dir" "$@")" ]
}
save_installed() { # DIR INTO FILE...
  local dir="$1" into="$2"; shift 2
  lock_stamp "$dir" "$@" >"$dir/$into/.chartlab-lock"
}
