#!/usr/bin/env bash
# The look matrix (ER0): every theme with every chart background, every view in Dark and Light, the
# page backgrounds, Terminal mode, the Portfolio with a sample ledger and My colors in every theme, at
# 1440 x 900 on the E2E data (frontend/e2e/look-matrix.spec.ts), into data/look-matrix/<label>/ (not in git).
# Usage: ./scripts/look-matrix.sh [label]   (default: today's date and time)
. "$(dirname "$0")/_common.sh"
label="${1:-$(date +%Y%m%d-%H%M)}"
step "frontend: look matrix ($label)"
(cd "$FRONTEND_DIR" && LOOK_MATRIX="$label" npm run --silent e2e -- --trace off e2e/look-matrix.spec.ts)
echo "Done. The pictures are in data/look-matrix/$label."
