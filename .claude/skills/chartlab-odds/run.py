"""/chartlab-odds: one calibrated probability (DT11, ``POST /odds``): P(target before stop) from the
stacked sources, whether it beats the constant base rate out of sample, each source's status, and
the conformal ranges, as the Trade plan's Odds tab shows them. Read only (a Run counts no trial)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {
    "GET /settings",
    "GET /symbols",
    "GET /drawings/{symbol}",
    "GET /strategies",
    "POST /odds",
}
WRITES: set[str] = set()


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    plan = ca.drawn_plan(api, args)
    f = ca.formatter(api)
    d = ca.decimals_of(api, args.symbol)
    o = api.call("POST /odds", body=ca.odds_body(api, args, plan, d))
    out = [
        f"Odds on {o['symbol']} ({o['interval']}, at most {f(o['h'], 'count')} bars), "
        f"{o['side']}, from "
        f"{plan['source']}, at the bar of {ca.when(o['origin_time'])} (close "
        f"{f(o['origin_close'], 'price', decimals=d)}).",
    ]
    if o["p"] is None:
        out.append(f"No probability now: {o['why']}")
    else:
        beats = o["beats_constant"]
        out.append(
            f"P(target before stop), calibrated: {f(o['p'], 'fraction')} (before calibration "
            f"{f(o['p_raw'], 'fraction')}; {o['calibration']}). "
            + (
                "It beats the constant out of sample."
                if beats
                else "It does not beat the constant: read it as the base rate, not an edge."
                if beats is False
                else "Cannot tell yet whether it beats the constant: better on the scored bars, "
                "but the skill's lower bound is not above 0."
            )
        )
    out += [
        f"Break-even before costs, 1 / (1 + R): {f(o['break_even'], 'fraction')}.",
        f"Out of sample: Brier {f(o['brier'], 'stat')} against the constant's "
        f"{f(o['brier_constant'], 'stat')} (skill {f(o['skill'], 'stat')}, its lower bound "
        f"{f(o['skill_low'], 'stat')}) on "
        f"{f(o['scored'], 'count')} bars; events now {f(o['events'], 'count')}; labelled "
        f"{f(o['labelled'], 'count')}, neither {f(o['neither'], 'count')}.",
        "",
        "The sources:",
        ca.table(
            [
                "Source",
                "Status",
                "Brier alone",
                "Constant, same bars",
                "Skill",
                "Kept in refits",
                "n",
            ],
            [
                [
                    s["name"],
                    s["status"] + (f": {s['why']}" if s["why"] else ""),
                    f(s["brier"], "stat"),
                    f(s["brier_constant"], "stat"),
                    f(s["skill"], "stat"),
                    f(s["kept_share"], "fraction"),
                    f(s["n"], "count"),
                ]
                for s in o["sources"]
            ],
        ),
        "",
        "The ranges (conformal):",
        ca.table(
            ["Centre", "Method", "Stated", "Measured", "Now, %", "Now, prices"],
            [
                [
                    r["centre"],
                    r["method"],
                    f(r["coverage"], "fraction"),
                    f(r["measured"], "fraction") + f" of {f(r['tested'], 'count')}",
                    r["why"]
                    or f"{f(r['low_pct'], 'percent', signed=True)} to "
                    f"{f(r['high_pct'], 'percent', signed=True)}",
                    ""
                    if r["why"]
                    else f"{f(r['low'], 'price', decimals=d)} to "
                    f"{f(r['high'], 'price', decimals=d)}",
                ]
                for r in o["ranges"]
            ],
        ),
        "",
        "A probability is not a promise, and not a buy: it is how often bars like this one went "
        "to the target first.",
        ca.NOT_ADVICE,
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    ca.plan_arguments(p)
    p.add_argument(
        "--meta-model", dest="meta_model", help="a saved model for the meta-label source"
    )
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
