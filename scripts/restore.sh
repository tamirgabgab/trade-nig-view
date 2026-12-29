#!/usr/bin/env bash
# Put a backup of app.db (or bars.db) back: a numbered list, then a confirmation
# (--from NAME and --yes skip them); --folder DIR (a full path) lists another folder, the second one
# also on a new computer, whose encrypted copies ask for their password (DH1). ChartLab must be stopped; the current file is moved aside as
# data/app-replaced-<time>.db, never deleted.
. "$(dirname "$0")/_common.sh"
if curl -fs --max-time 2 http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
  echo "A backend still answers on port 8000: stop ChartLab, then run this again." >&2
  exit 1
fi
cd "$BACKEND_DIR" && uv run python -m app.storage.backup restore "$@"
