"""/chartlab-news: the news before the trade (DT8, ``GET /news``): the newest headlines with their
tags, which are new since the News tab last showed them, the move of each headline's day from the
previous close, and the earnings date entered by hand (``GET /earnings/{symbol}``). Read only: the
"seen" mark stays the screen's."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {"GET /settings", "GET /news", "GET /earnings/{symbol}"}
WRITES: set[str] = set()
DAY_S = 86_400


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    f = ca.formatter(api)
    n = api.call(
        "GET /news",
        query={
            "symbol": args.symbol,
            "interval": args.interval,
            **ca.screen_parts(api.settings(), "news"),  # Settings > Day trading > News' bars
            **({} if args.limit is None else {"limit": args.limit}),
        },
    )
    report = api.call("GET /earnings/{symbol}", {"symbol": args.symbol})["report"]
    out = [f"News on {n['symbol']} ({n['interval']} bars)."]
    if not n["offered"]:
        out.append("No news here: headlines come from Alpaca, for US stocks and ETFs.")
    moves = {m["day"]: m for m in n["moves"]}
    seen = n["seen"]
    # The screen's isNew: after the newest headline shown before, and within the days back.
    recent = ca.NOW[0]() - api.settings()["day_trading"]["news"]["days_back"] * DAY_S
    rows: list[list[str]] = []
    for bar in n["bars"]:
        for h in bar["headlines"]:
            m = moves.get(h["day"] or "")
            move = (
                "—"
                if m is None
                else (
                    f(m["move"], "percent", signed=True)
                    + (f" (live, {ca.age_s(f, m['age_s'])})" if m["state"] == "live" else "")
                    if m["move"] is not None
                    else m["state"]
                )
            )
            rows.append(
                [
                    ca.when(h["time"]),
                    "new" if (seen is None or h["time"] > seen) and h["time"] > recent else "",
                    h["headline"],
                    ", ".join(h["tags"]),
                    h["source"],
                    move,
                ]
            )
    out += [
        f"Downloaded from {n['since'] or '—'}; the News tab last showed up to {ca.when(seen)}.",
        "",
        ca.table(["Written", "", "Headline", "Tags", "Source", "Day's move"], rows),
        "",
        "Earnings: "
        + (
            f"{report['date']} ({report['when']}), entered by hand."
            if report
            else "no date entered (set it in the News tab): unknown is not none."
        ),
        "",
        "Tags come from keywords, not from reading the article. A move is from the previous "
        "close, unadjusted.",
        ca.NOT_ADVICE,
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    p.add_argument("symbol")
    p.add_argument("--interval", default="1D")
    p.add_argument("--limit", type=int, help="bars with headlines (default: Settings')")
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
