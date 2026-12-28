#!/usr/bin/env bash
# Refresh the research universe's membership files (QB4, ADR 0148): backend/config/research, from
# fja05680/sp500 (MIT, built from Wikipedia) and, with Alpaca keys in .env, Alpaca's renamed
# tickers; and today's Nasdaq-100 from Wikipedia (MX7). Review the diff, then commit backend/config/research.
. "$(dirname "$0")/_common.sh"
cd "$BACKEND_DIR" && uv run python ../scripts/research_universe.py "$@"
