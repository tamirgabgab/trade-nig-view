#!/usr/bin/env bash
# Add ChartLab's read-only MCP server (XY7, ADR 0178) to Claude Desktop's config, keeping every
# other entry and backing the file up first; run again to check it. --remove deletes the entry,
# --config PATH names another file. Restart Claude Desktop afterwards.
. "$(dirname "$0")/_common.sh"
cd "$BACKEND_DIR" && uv run python ../scripts/install_mcp.py "$@"
