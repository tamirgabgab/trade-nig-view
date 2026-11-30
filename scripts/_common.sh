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

# An install leaves a stamp of its lock files' hashes in the folder it fills (.venv,
# node_modules), written only once it succeeds: update.sh installs again whenever the stamp is
# missing or stale, so a failed or interrupted install is tried again. The same stamp as
# _common.ps1's (upper-case SHA-256s, '-' for a missing file), so either shell reads the other's.
BACKEND_LOCKS=(uv.lock pyproject.toml .python-version)
FRONTEND_LOCKS=(package-lock.json package.json)
sha256() { if command -v sha256sum >/dev/null; then sha256sum; else shasum -a 256; fi; }
lock_stamp() { # DIR FILE...
  local dir="$1" f hashes=()
  shift
  for f in "$@"; do
    if [ -f "$dir/$f" ]; then hashes+=("$(sha256 <"$dir/$f" | cut -c1-64 | tr a-f A-F)"); else hashes+=(-); fi
  done
  echo "${hashes[*]}"
}
installed() { # DIR INTO FILE...
  local dir="$1" into="$2"; shift 2
  [ -f "$dir/$into/.chartlab-lock" ] &&
    [ "$(tr -d '\r' <"$dir/$into/.chartlab-lock")" = "$(lock_stamp "$dir" "$@")" ]
}
save_installed() { # DIR INTO FILE...
  local dir="$1" into="$2"; shift 2
  lock_stamp "$dir" "$@" >"$dir/$into/.chartlab-lock"
}
