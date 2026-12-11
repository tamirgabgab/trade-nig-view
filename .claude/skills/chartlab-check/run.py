"""/chartlab-check: the pre-trade check (DT5, the ``check`` of ``POST /trade-plan/size``): PASS or
BLOCK with every reason and its fix, the loss at the stop, the day's risk at the stops with this
trade, and the correlated entries counted, as the Size & check tab shows them. Read only."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {"GET /settings", "GET /symbols", "GET /drawings/{symbol}", "POST /trade-plan/size"}
WRITES: set[str] = set()


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    if (args.interval is None) != (args.h is None):
        raise ca.RefusedError(
            "--interval and --h go together: the trade's bars and its width in bars, for the "
            "earnings check (DT8)."
        )
    plan = ca.drawn_plan(api, args)
    f = ca.formatter(api)
    d = ca.decimals_of(api, args.symbol)
    trade = None if args.h is None else ca.trade_span(args, plan)  # DT8, as the Size & check tab
    s = api.call(
        "POST /trade-plan/size", body=ca.size_body(args, plan, api.settings(), trade=trade)
    )
    c = s["check"]
    verdict = "PASS" if c["passed"] else "BLOCK"
    out = [
        f"Pre-trade check on {args.symbol}, {s['side']}, from {plan['source']}: entry "
        f"{f(plan['entry'], 'price', decimals=d)}, stop {f(plan['stop'], 'price', decimals=d)}, "
        f"{ca.units(f, s['units'])} units at {f(s['price'], 'price', decimals=d)}"
        + (" (the fresh price moved it, the worse for the side)" if s["resized"] else "")
        + f"; fresh price {ca.fresh_quote(f, s['fresh'], d)}.",
        f"**{verdict}**"
        + (" (the other side of a position held: only warned)" if c["exit"] else ""),
        f"Loss at the stop {f(c['loss'], 'money', currency='$')}; today's losses at the stops with "
        f"this one {f(c['day_risk'], 'money', currency='$')}; with the correlated entries "
        f"{f(c['correlated'], 'money', currency='$')}.",
    ]
    if trade is None:
        out.append(
            "Earnings not checked: type --interval and --h (the trade's bars and its width in "
            "bars) for the warning of a report inside the trade."
        )
    if c["reasons"]:
        out += [
            "",
            ca.table(
                ["", "Reason", "Fix"],
                [["BLOCK" if r["block"] else "warn", r["text"], r["fix"]] for r in c["reasons"]],
            ),
        ]
    if s["counted"]:
        out += [
            "",
            "Counted in the day's risk:",
            ca.table(
                [
                    "Symbol",
                    "Side",
                    "Loss at the stop",
                    "Today",
                    "From",
                    "Correlation to this trade",
                ],
                [
                    [
                        e["symbol"],
                        e["side"],
                        f(e["loss"], "money", currency="$")
                        + (" (1-day 99% VaR: no stop)" if e["no_stop"] else ""),
                        ca.yes_no(e["today"]),
                        e["source"],
                        f(e["rho"], "ratio"),
                    ]
                    for e in s["counted"]
                ],
            ),
        ]
    out += [
        "",
        "PASS means no limit of yours is broken, not that the trade is good. A stop is a plan, "
        "not a guarantee.",
        ca.NOT_ADVICE,
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    ca.plan_arguments(p, horizon=False)
    p.add_argument("--interval", help="the bars, e.g. 5m (with --h: the earnings check)")
    p.add_argument("--h", type=int, help="the trade's width in bars (with --interval)")
    ca.size_arguments(p)
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
