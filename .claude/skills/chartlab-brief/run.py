"""/chartlab-brief: a morning brief of a watchlist: each symbol's move from yesterday's close and
its age (``GET /quotes``), its newest headlines (``GET /news``), the trading halts recorded today
(``GET /halts``) and the regime on daily bars (``GET /regime``). Read only."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {
    "GET /settings",
    "GET /symbols",
    "GET /watchlists",
    "GET /quotes",
    "GET /news",
    "GET /halts",
    "GET /regime",
}
WRITES: set[str] = set()


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    f = ca.formatter(api)
    tick = ca.ticks(api)
    name, symbols = ca.watchlist_symbols(api, args.watchlist)
    quotes = api.call("GET /quotes", query={"symbols": ",".join(symbols)})
    rows: list[list[str]] = []
    for q in quotes:
        d = tick.get(q["symbol"].upper())
        rows.append(
            [
                q["symbol"],
                f(q["last"], "price", decimals=d),
                f(q["change"], "price", decimals=d, signed=True),
                f(q["change_pct"], "percent", signed=True),
                q["error"]
                or (
                    "waiting for its download"
                    if q["pending"] and q["time"] is None  # queued: no values yet
                    else ca.age(f, q["time"], q["stale"])
                    + (", refreshing" if q["pending"] else "")  # served while it refreshes
                ),
            ]
        )
    out = [
        f"Brief of {name}: {f(len(symbols), 'count')} symbols.",
        "",
        "Moves from yesterday's close:",
        ca.table(["Symbol", "Last", "Change", "%", "Price's age"], rows),
    ]
    if not args.no_regime:
        regimes: list[list[str]] = []
        for s in symbols:
            try:
                r = api.call("GET /regime", query={"symbol": s, "interval": "1D"})
            except ca.ProblemError as problem:
                regimes.append([s, f"none: {problem.detail or problem.title}", "", ""])
                continue
            regimes.append(
                [s, r["label"], f(r["p_bootstrap"], "stat"), ca.yes_no(r["high_volatility"])]
            )
        out += [
            "",
            "Regime on daily bars (the bootstrap test):",
            ca.table(["Symbol", "Regime", "p (bootstrap)", "High volatility"], regimes),
        ]
    heads: list[list[str]] = []
    for s in symbols:
        try:
            n = api.call("GET /news", query={"symbol": s, "limit": args.headlines})
        except ca.ProblemError:
            continue
        newest = [h for bar in n["bars"] for h in bar["headlines"]][: args.headlines]
        heads += [[s, ca.when(h["time"]), h["headline"], ", ".join(h["tags"])] for h in newest]
    out += ["", "The newest headlines:", ca.table(["Symbol", "Written", "Headline", "Tags"], heads)]
    halts = api.call("GET /halts")
    watched = {s.upper() for s in symbols}
    mine = [h for h in halts["halts"] if h["symbol"].upper() in watched]
    out += [
        "",
        f"Halts (recording {halts['state']}"
        + (f": {halts['detail']}" if halts["detail"] else "")
        + "):",
    ]
    out.append(
        ca.table(
            ["Symbol", "Kind", "Reason", "From", "To"],
            [
                [
                    h["symbol"],
                    h["kind"],
                    h["reason"],
                    ca.when(h["start"]),
                    ca.when(h["end"]) if h["end"] else "still halted",
                ]
                for h in mine
            ],
        )
        if mine
        else "None on this watchlist."
    )
    out += ["", ca.NOT_ADVICE]
    return out


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    p.add_argument("--watchlist", help="a saved watchlist (default: the newest)")
    p.add_argument("--headlines", type=int, default=3, help="the newest headlines a symbol")
    p.add_argument("--no-regime", action="store_true", help="skip the regime (it takes a while)")
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
