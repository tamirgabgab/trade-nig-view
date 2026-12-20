#!/usr/bin/env bash
# Record the demo walkthroughs (frontend/e2e/demo-<phase>.spec.ts) on the E2E test data, one video per
# walkthrough, into data/demo-videos, with a page that lists them and their steps (OP3). The numbers
# on the screen are the steps of HANDOFF.md. No network. Usage: ./scripts/demo-videos.sh [PHASE]
. "$(dirname "$0")/_common.sh"
phase=$(printf '%s' "${1:-}" | tr '[:upper:]' '[:lower:]')
out="$REPO_ROOT/data/demo-videos"
spec="e2e/demo-${phase:+$phase.spec.ts}"
# The phase's old videos go, so the page lists only this run's.
mkdir -p "$out" && find "$out" -maxdepth 1 -type f -name "${phase:+$phase-}*" -delete
step "frontend: demo videos"
status=0
(cd "$FRONTEND_DIR" && DEMO_VIDEO=1 npm run --silent e2e -- --trace off "$spec") || status=$?
echo "Videos: $out/index.html"
[ "$status" = 0 ] || echo "A walkthrough failed: its video shows where (marked \"failed\" on the page)."
exit "$status"
