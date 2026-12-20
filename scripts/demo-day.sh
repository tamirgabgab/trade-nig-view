#!/usr/bin/env bash
# The demo day (OP3): every demo step that needs your real data, checked through ChartLab's API while
# it runs, PASS, FAIL or SKIP by step number. Saves data/demo-day.txt (no amounts, holdings or keys): paste
# it into the Claude session.
. "$(dirname "$0")/_common.sh"
step "demo day"
cd "$BACKEND_DIR" && uv run python ../scripts/demo_day.py
