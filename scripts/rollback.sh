#!/usr/bin/env bash
# Put app.db back as it was before the last upgrade of its schema (the newest
# data/backups/app-v<from>-to-v<to>-<time>.db), then check the code out at the commit that last
# opened it. --yes skips the confirmation. ChartLab must be stopped; the current file is moved
# aside as data/app-replaced-<time>.db, never deleted. Back to the newest version: git switch main.
. "$(dirname "$0")/_common.sh"
if curl -fs --max-time 2 http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
  echo "A backend still answers on port 8000: stop ChartLab, then run this again." >&2
  exit 1
fi
cd "$BACKEND_DIR" && uv run python -m app.storage.backup rollback "$@"
