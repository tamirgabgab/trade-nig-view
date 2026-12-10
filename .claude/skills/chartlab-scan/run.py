"""/chartlab-scan: the screener (B5, ``POST /watchlist/screen``): one strategy's rules on the last
closed bar of every symbol of a watchlist, as the Strategy watchlist shows them: which rule
matched, how many bars ago the last entry was, the regime and the volatility's percentile. Read
only."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {
    "GET /settings",
    "GET /watchlists",
    "GET /strategies",
    "GET /strategies/{name}",
    "POST /watchlist/screen",
}
WRITES: set[str] = set()
RULES = (
    ("long_entry", "long entry"),
    ("long_exit", "long exit"),
    ("short_entry", "short entry"),
    ("short_exit", "short exit"),
)


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    f = ca.formatter(api)
    name, symbols = ca.watchlist_symbols(api, args.watchlist)
    strategy = ca.strategy_of(api, args.strategy, args.profile)
    body = {
        "symbols": symbols,
        "strategy": strategy,
        "interval": args.interval,
        "forecast": args.forecast,
    }
    r = api.call("POST /watchlist/screen", body=body)
    rows: list[list[str]] = []
    for x in r["rows"]:
        matched = [label for key, label in RULES if x[key]]
        last = x["last_entry"]
        rows.append(
            [
                x["symbol"],
                ca.when(x["time"]),
                ", ".join(matched) or "nothing",
                "—" if last is None else f"{last['side']}, {f(last['bars_ago'], 'count')} bars ago",
                x["regime"] or "—",
                f(x["volatility_percentile"], "count"),
                f(x["p_up"], "fraction"),
                x["note"] or "",
            ]
        )
    return [
        f"Screen of {name} with {args.strategy} on {r['interval']} bars (the last closed bar).",
        "",
        ca.table(
            [
                "Symbol",
                "Bar",
                "Matched a rule",
                "Last entry",
                "Regime",
                "Vol. percentile",
                "P(up)",
                "",
            ],
            rows,
        ),
        "",
        '"Matched a rule" is the strategy\'s condition on a closed bar, not a buy.',
        ca.NOT_ADVICE,
    ]


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    p.add_argument("strategy", help="a saved strategy, an example, or a Python file's module")
    p.add_argument("--watchlist", help="a saved watchlist (default: the newest)")
    p.add_argument("--interval", help="the bars (default: the strategy profile's)")
    p.add_argument("--profile", default="swing", help="a Python file's trader profile")
    p.add_argument("--forecast", action="store_true", help="add P(up) for the next bar (slow)")
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
