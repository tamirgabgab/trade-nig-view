#!/usr/bin/env bash
# Make the password that encrypts the backups copied to the second folder (DH1), or check it. The
# first run saves a random one in .env as BACKUP_PASSWORD and shows it once: keep it in a password
# manager. Run again, it checks that it opens the newest copy, and never shows it. Restart ChartLab.
. "$(dirname "$0")/_common.sh"
require uv "Run ./scripts/setup.sh first."
ENV_FILE="$REPO_ROOT/.env"
[ -f "$ENV_FILE" ] || cp "$REPO_ROOT/.env.example" "$ENV_FILE"
cd "$BACKEND_DIR" && uv run python -m app.storage.backup password --env "$ENV_FILE"
