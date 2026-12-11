"""/chartlab-why: the "why" cards (DT12, the ``explain`` of ``POST /odds`` and of
``POST /trade-plan/size``): each source's share of the log-odds, the threshold and what would
change the decision; each limit's arithmetic, the stop where another limit binds, and every rule's
margin. Read only."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {
    "GET /settings",
    "GET /symbols",
    "GET /drawings/{symbol}",
    "GET /strategies",
    "POST /odds",
    "POST /trade-plan/size",
}
WRITES: set[str] = set()


def odds_lines(
    f: ca.Formatter, e: dict[str, Any] | None, why: str | None, d: int | None
) -> list[str]:
    if e is None:
        return [f"No odds card: {why or 'no probability now'}."]
    return [
        f"log-odds {f(e['log_odds'], 'ratio', signed=True)} = intercept "
        f"{f(e['intercept'], 'ratio', signed=True)} + the terms; before calibration "
        f"{f(e['p_raw'], 'fraction')}, calibrated ({e['calibration']['kind']}) "
        f"{f(e['p'], 'fraction')}.",
        ca.table(
            ["Source", "Input", "Now", "β", "Term"],
            [
                [
                    t["source"],
                    t["column"],
                    by_kind(f, t["value"], t["shown"], d),
                    f(t["beta"], "ratio", signed=True),
                    f(t["term"], "ratio", signed=True),
                ]
                for t in e["terms"]
            ]
            + [
                [
                    g["source"],
                    "unknown" if g["unknown"] else "known",
                    "",
                    "",
                    f(g["term"], "ratio", signed=True),
                ]
                for g in e["flags"]
            ],
        ),
        f"Threshold, break-even before costs: {f(e['threshold'], 'fraction')}: p "
        + ("reaches it." if e["reaches"] else "does not reach it.")
        + f" (crossing: {e['crossing']})",
        "What would change it:",
        ca.table(
            ["Input", "Now", "Status", "Where p meets the threshold"],
            [
                [
                    i["column"],
                    by_kind(f, i["value"], i["shown"], d),
                    i["status"] + (f": {i['why']}" if i["why"] else ""),
                    ", ".join(
                        f"{by_kind(f, b['lo'], i['shown'], d)} to "
                        f"{by_kind(f, b['hi'], i['shown'], d)}"
                        for b in i["bands"]
                    ),
                ]
                for i in e["inputs"]
            ],
        ),
    ]


def size_lines(f: ca.Formatter, e: dict[str, Any], d: int | None) -> list[str]:
    flip = e["stop_flip"]
    lines = [
        f"Sized at {f(e['price'], 'price', decimals=d)}, risk a unit "
        f"{f(e['risk'], 'money', currency='$')}; the limit that decided: {e['binding'] or 'none'}.",
        ca.table(
            ["Limit", "Money", "Divided by", "Units before rounding", "Units"],
            [
                [
                    m["id"],
                    f(m["money"], "money", currency="$"),
                    m["per"],
                    f(m["units_raw"], "number"),
                    ca.units(f, m["units"]),
                ]
                for m in e["limits"]
            ],
        ),
    ]
    if flip["stop"] is not None:
        lines.append(
            f"With the stop at {f(flip['stop'], 'price', decimals=d)} another kind of limit binds"
            + (f" ({flip['why']})" if flip["why"] else "")
            + "."
        )
    if e["stop_reward_risk"] is not None:
        lines.append(
            f"Farther than {f(e['stop_reward_risk'], 'price', decimals=d)}, reward:risk falls "
            "under "
            "your minimum and the check blocks."
        )
    lines += [
        "The rules:",
        ca.table(
            ["Rule", "State", "Now", "Threshold", "Room left"],
            [
                [
                    r["code"],
                    r["state"] + (f": {r['note']}" if r["note"] else ""),
                    by_kind(f, r["value"], r["kind"], d),
                    by_kind(f, r["threshold"], r["kind"], d),
                    by_kind(f, r["margin"], r["kind"], d, signed=True),
                ]
                for r in e["rules"]
            ],
        ),
    ]
    return lines


def by_kind(
    f: ca.Formatter, value: float | None, kind: str, d: int | None, *, signed: bool = False
) -> str:
    """A rule's number by the kind the API gave it (its money in dollars, as the card)."""
    if kind == "money":
        return f(value, "money", currency="$", signed=signed)
    if kind == "price":
        return f(value, "price", decimals=d, signed=signed)
    # "flag" (a 0/1 input, "Fired here") and "none" have no digits of their own.
    shown = {"none": "number", "flag": "count"}.get(kind, kind)
    return f(value, shown, signed=signed)


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    plan = ca.drawn_plan(api, args)
    f = ca.formatter(api)
    d = ca.decimals_of(api, args.symbol)
    settings = api.settings()
    o = api.call("POST /odds", body=ca.odds_body(api, args, plan, d))
    # The Size & check tab after this Odds Run: its probability joins the check (DT14), only from
    # an origin on the last closed bar, as the journal keeps it (`oddsFor`).
    p = o["p"] if o["origin_last_closed"] else None
    body = ca.size_body(args, plan, settings, trade=ca.trade_span(args, plan), odds_p=p)
    s = api.call("POST /trade-plan/size", body=body)
    return [
        f"Why, on {args.symbol} ({args.interval}, at most {f(args.h, 'count')} bars), "
        f"{o['side']}, from "
        f"{plan['source']}.",
        "",
        "## The odds",
        *odds_lines(f, o["explain"], o["why"], d),
        "",
        "## The size",
        *size_lines(f, s["explain"], d),
        "",
        "Every number is the computation's; none is Claude's. Not a recommendation.",
        ca.NOT_ADVICE,
    ]


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    ca.plan_arguments(p)
    ca.size_arguments(p)
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
