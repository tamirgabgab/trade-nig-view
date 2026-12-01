#!/usr/bin/env bash
# Download every symbol's history into the local cache without the app: the backfill queue (E1,
# ADR 0066). Daily bars, the corporate-actions checks, then 1h and 5m bars back to 2016 (and 1m
# for the symbols marked: "--minute AAPL SPY" marks more). Ctrl+C stops it; run again to continue.
. "$(dirname "$0")/_common.sh"
cd "$BACKEND_DIR" && uv run python -m app.data.backfill "$@"
