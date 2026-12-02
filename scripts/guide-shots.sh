#!/usr/bin/env bash
# Retake the user guide's screenshots (docs/guide/img/*.png) on the E2E test data, with the same
# servers as the E2E tests (frontend/e2e/guide-shots.spec.ts). Commit the pictures that changed.
. "$(dirname "$0")/_common.sh"
step "frontend: guide screenshots"
(cd "$FRONTEND_DIR" && GUIDE_SHOTS=1 npm run --silent e2e -- --trace off e2e/guide-shots.spec.ts)
echo "Done. Commit the changed pictures in docs/guide/img."
