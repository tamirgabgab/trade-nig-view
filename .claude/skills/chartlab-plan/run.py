"""/chartlab-plan: the Trade plan's odds, E[R] and Kelly for an entry, a stop and a target
(``GET /trade-plan``), as the Trade plan's Plan tab shows them. Read only."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {"GET /settings", "GET /symbols", "GET /drawings/{symbol}", "GET /trade-plan"}
WRITES: set[str] = set()


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    plan = ca.drawn_plan(api, args)
    f = ca.formatter(api)
    d = ca.decimals_of(api, args.symbol)
    tp = api.call(
        "GET /trade-plan",
        query={
            "symbol": args.symbol,
            "interval": args.interval,
            "time": plan["time"],
            "entry": plan["entry"],
            "target": plan["target"],
            "stop": plan["stop"],
            "h": args.h,
        },
    )
    out = [
        f"Trade plan on {tp['symbol']} ({tp['interval']}, at most {tp['h']} bars), from "
        f"{plan['source']}: {tp['side']}, entry {f(plan['entry'], 'price', decimals=d)}, "
        f"target {f(plan['target'], 'price', decimals=d)}, stop "
        f"{f(plan['stop'], 'price', decimals=d)}.",
        f"Made at the bar of {ca.when(tp['origin_time'])} (close "
        f"{f(tp['origin_close'], 'price', decimals=d)}); per-bar volatility "
        f"{f(tp['sigma'], 'fraction')} (Yang-Zhang, a month).",
        "",
    ]
    s = tp["summary"]
    out.append(
        "No historical path reached the entry: no odds." if s is None else ca.plan_summary(f, s)
    )
    c = tp["calibration"]
    if c is not None:
        out.append(
            f"\nWalk-forward calibration on {f(c['n'], 'count')} forecasts: Brier "
            f"{f(c['brier'], 'stat')}, the base rate's {f(c['brier_base'], 'stat')} "
            "(lower is better)."
        )
    if tp["reference"] is not None:
        out.append(f"Brownian P(target first), no horizon: {f(tp['reference'], 'fraction')}.")
    if tp["actual"] is not None:
        out.append(
            f"What the bars after the origin did: {tp['actual']} "
            f"({f(tp['actual_r'], 'ratio', signed=True)} R)."
        )
    out += [
        "",
        "Past paths replayed at today's volatility: not a prediction. A stop is a plan, not a "
        "guarantee (a gap can fill past it).",
        ca.NOT_ADVICE,
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    ca.plan_arguments(p)
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
