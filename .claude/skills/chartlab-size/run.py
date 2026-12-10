"""/chartlab-size: the size of a trade (DT4, ``POST /trade-plan/size``): whole units as the smallest
of the limits, which limit decided, the fresh price it is sized at, and the evidence ladder, as the
Size & check tab shows them. Read only: nothing is added to today's entries."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {"GET /settings", "GET /symbols", "GET /drawings/{symbol}", "POST /trade-plan/size"}
WRITES: set[str] = set()


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    plan = ca.drawn_plan(api, args)
    f = ca.formatter(api)
    d = ca.decimals_of(api, args.symbol)
    s = api.call("POST /trade-plan/size", body=ca.size_body(args, plan, api.settings()))
    fresh = s["fresh"]
    acct = s["account"]
    out = [
        f"Size on {args.symbol}, {s['side']}, from {plan['source']}: entry "
        f"{f(plan['entry'], 'price', decimals=d)}, stop {f(plan['stop'], 'price', decimals=d)}, "
        f"target {f(plan['target'], 'price', decimals=d)}; account "
        f"{acct['name'] or acct['source']} "
        f"(equity {f(acct['equity'], 'money', currency='$')}, cash "
        f"{f(acct['cash'], 'money', currency='$')}).",
        f"Fresh price {f(fresh['price'], 'price', decimals=d)} ({fresh['source'] or 'no source'}, "
        f"{ca.age_s(f, fresh['age_s'])}{'' if fresh['fresh'] else ', too old to use'}); sized at "
        f"{f(s['price'], 'price', decimals=d)}"
        + (" (the fresh price moved it, the worse for the side)." if s["resized"] else "."),
    ]
    if s["refused"]:
        out.append(f"Refused: {s['refused']}")
    out += [
        f"Units: {ca.units(f, s['units'])}; the limit that decided: {s['binding'] or 'none'}; "
        f"reward:risk {f(s['reward_risk'], 'ratio')}.",
        "",
        ca.table(
            ["Limit", "Money", "Units"],
            [
                [r["id"], f(r["money"], "money", currency="$"), ca.units(f, r["units"])]
                for r in s["rows"]
            ],
        ),
        "",
        f"Kelly at the hit rate's lower bound: {f(s['kelly'], 'fraction')}"
        + (
            " (needs the History tab's Run on this drawing; none was sent)."
            if s["kelly"] is None
            else "."
        ),
        f"Evidence ladder: {s['ladder']['level']} (at most {f(s['ladder']['cap'], 'fraction')} of "
        "the max loss a trade).",
        "",
        "A size is the largest the limits allow, not a recommendation to trade. A stop is a plan, "
        "not a guarantee: a gap can lose more than the max loss.",
        ca.NOT_ADVICE,
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    ca.plan_arguments(p, horizon=False)
    ca.size_arguments(p)
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
