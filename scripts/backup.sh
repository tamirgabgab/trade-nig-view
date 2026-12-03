#!/usr/bin/env bash
# Back app.db up now (bars.db too with --bars), into data/backups and BACKUP_DIR. The backend does
# this by itself (daily, weekly); safe while ChartLab runs (SQLite's online backup).
. "$(dirname "$0")/_common.sh"
cd "$BACKEND_DIR" && uv run python -m app.storage.backup now "$@"
