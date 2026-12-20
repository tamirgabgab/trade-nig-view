#!/usr/bin/env bash
# Run every quality gate; exits non-zero if any gate fails. --static: only the 8 static gates (no
# pytest, no vitest), CI's static job, whose tests run in shards.
. "$(dirname "$0")/_common.sh"
set +e
failed=()
ran=0
static=0
[ "${1:-}" = "--static" ] && static=1
run() { local name="$1" dir="$2"; shift 2; step "$name"; (cd "$dir" && "$@") || failed+=("$name"); ran=$((ran + 1)); }
tests() { [ "$static" = 1 ] || run "$@"; }
run "backend: ruff check"          "$BACKEND_DIR"  uv run python -m ruff check . ../.claude/skills --config pyproject.toml
run "backend: ruff format --check" "$BACKEND_DIR"  uv run python -m ruff format --check . ../.claude/skills --config pyproject.toml
run "backend: pyright"             "$BACKEND_DIR"  uv run python -m pyright
run "docs: links"                  "$BACKEND_DIR"  uv run python ../scripts/check_links.py
tests "backend: pytest"            "$BACKEND_DIR"  uv run python -m pytest --cov --cov-report=term-missing:skip-covered
run "frontend: eslint"             "$FRONTEND_DIR" npm run --silent lint
run "frontend: prettier"           "$FRONTEND_DIR" npm run --silent format:check
run "frontend: api types"       "$FRONTEND_DIR" npm run --silent check:api
run "frontend: tsc"                "$FRONTEND_DIR" npm run --silent typecheck
tests "frontend: vitest"           "$FRONTEND_DIR" npm run --silent test
echo
if [ ${#failed[@]} -gt 0 ]; then echo "FAILED: ${failed[*]}"; exit 1; fi
echo "All $ran gates passed."
