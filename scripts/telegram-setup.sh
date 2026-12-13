#!/usr/bin/env bash
# Set up ChartLab's Telegram bot for alerts (NT1, ADR 0161), or check it when it is set up: put the
# token from Telegram's @BotFather after TELEGRAM_BOT_TOKEN= in .env (the editor opens), send any
# message to the bot, and the chat id is read once and saved. Never prints either. Restart ChartLab.
. "$(dirname "$0")/_common.sh"
ENV_FILE="$REPO_ROOT/.env"
[ -f "$ENV_FILE" ] || cp "$REPO_ROOT/.env.example" "$ENV_FILE"
for name in TELEGRAM_BOT_TOKEN TELEGRAM_CHAT_ID; do
  grep -qE "^\s*$name\s*=" "$ENV_FILE" || printf '%s=\n' "$name" >>"$ENV_FILE"
done
has() { grep -qE "^\s*$1\s*=\s*\S" "$ENV_FILE"; }
require uv "Run ./scripts/setup.sh first."
if has TELEGRAM_BOT_TOKEN && has TELEGRAM_CHAT_ID; then
  step_name=check
else
  step_name=setup
  if ! has TELEGRAM_BOT_TOKEN; then
    echo "1. In Telegram, open @BotFather, send /newbot and follow its two questions."
    echo "2. Paste the token right after TELEGRAM_BOT_TOKEN= in .env, save and close the editor."
    "${EDITOR:-nano}" "$ENV_FILE"
  fi
fi
cd "$BACKEND_DIR" && uv run python -m app.notify.telegram "$step_name"
