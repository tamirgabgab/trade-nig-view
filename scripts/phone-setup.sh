#!/usr/bin/env bash
# Open ChartLab's way in for the phone (PH1, ADR 0320) on a private network of your own devices
# (Tailscale, signed in on both with one account), or check it; --remove closes it and forgets every
# paired phone. Open ChartLab again afterwards, then Settings > Phone, Show a code.
. "$(dirname "$0")/_common.sh"
require uv 'Run ./scripts/setup.sh first.'
cd "$BACKEND_DIR" && uv run python ../scripts/phone_setup.py "$@" || [ $? -eq 10 ]
