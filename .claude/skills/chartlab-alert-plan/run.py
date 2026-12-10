"""/chartlab-alert-plan: three alerts from a Trade plan in one go (DT7, ``POST /alerts/plan``): the
stop, the target and "flat by", on the plan's day, as the Trade plan's "Alert my plan" button
makes them. Sent only with ``--yes``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {"GET /settings", "GET /symbols", "GET /drawings/{symbol}", "POST /alerts/plan"}
WRITES = {"POST /alerts/plan"}


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    plan = ca.drawn_plan(api, args)
    if not isinstance(plan["time"], int):
        raise ca.RefusedError(
            "Alert my plan works on an intraday drawing (its entry's time in UTC s)."
        )
    f = ca.formatter(api)
    d = ca.decimals_of(api, args.symbol)
    body: dict[str, Any] = {
        "symbol": args.symbol,
        "side": "long" if plan["target"] > plan["entry"] else "short",
        "stop": plan["stop"],
        "target": plan["target"],
        "entry_time": plan["time"],
        **ca.screen_parts(api.settings(), "alerts-plan"),
        "stop_text": f(plan["stop"], "price", decimals=d),
        "target_text": f(plan["target"], "price", decimals=d),
    }
    if args.flat_by_time:
        body |= {"flat_by": "time", "flat_by_time": args.flat_by_time}
    if args.lead_min is not None:
        body["lead_min"] = args.lead_min
    saved = api.write("POST /alerts/plan", body=body)
    if saved is None:
        return []
    return [
        f"Three alerts on {args.symbol}, watched on {saved['day']}:",
        ca.table(
            ["Id", "Alert", "Trigger"],
            [[a["id"], a["title"], a["trigger"]] for a in saved["alerts"]],
        ),
        *saved["notes"],
        "",
        "A stop alert is a notice, not an order: a gap can pass the stop before it rings. Alerts "
        "ring only while ChartLab runs.",
    ]


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "", writes=True)
    ca.plan_arguments(p, horizon=False)
    p.add_argument(
        "--flat-by-time", dest="flat_by_time", help="HH:MM (default: Settings' session clock)"
    )
    p.add_argument(
        "--lead-min",
        dest="lead_min",
        type=int,
        help="the flat-by alert rings so early (default: Settings')",
    )
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
