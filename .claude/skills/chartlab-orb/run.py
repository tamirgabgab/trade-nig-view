"""/chartlab-orb: the opening-range breakout scan (DT6, ``POST /scan/orb``) of a watchlist or the
universe, with Settings > Day trading's scan and entry window, as the Scan tab shows it: each
symbol's state today, the level, the last close and its age. Read only."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {"GET /settings", "GET /symbols", "GET /watchlists", "POST /scan/orb"}
WRITES: set[str] = set()


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    settings = api.settings()
    f = ca.Formatter(settings)
    parts = ca.screen_parts(settings, "orb")
    scan = parts["scan"]
    if args.side:
        scan["side"] = args.side
    scan["universe"] = args.universe or scan["universe"]  # Settings may already scan it all
    name, symbols = (
        ("the universe", []) if scan["universe"] else ca.watchlist_symbols(api, args.watchlist)
    )
    r = api.call(
        "POST /scan/orb",
        body={"symbols": symbols, **parts},
    )
    tick = ca.ticks(api)
    rows = [
        [
            x["display"],
            x["side"],
            x["state"] + (" (volume short)" if x["volume_low"] else ""),
            f(x["level"], "price", decimals=tick.get(x["symbol"].upper())),
            f(x["last"], "price", decimals=tick.get(x["symbol"].upper())),
            ca.age_s(f, x["age_s"])
            + ("" if x["last_time"] is None else f" (the bar of {ca.when(x['last_time'])})"),
            f(x["distance_pct"], "percent"),
            ""
            if x["trigger_time"] is None
            else f"{ca.when(x['trigger_time'])} at "
            f"{f(x['trigger_price'], 'price', decimals=tick.get(x['symbol'].upper()))}",
            f(x["relative_volume"], "ratio"),
            f(x["dollar_volume"], "money", currency="$"),
            x["note"] or "",
        ]
        for x in r["rows"]
    ]
    out = [
        f"ORB scan of {name} at {ca.when(r['as_of'])}: session of {ca.when(r['session_open'])}, "
        f"entry window to {ca.when(r['window_end'])}; {f(r['candidates'], 'count')} past stage 1.",
        "",
        ca.table(
            [
                "Symbol",
                "Side",
                "State",
                "Range level",
                "Last close",
                "Age",
                "To the level",
                "Trigger",
                "Rel. volume",
                "$ volume",
                "",
            ],
            rows,
        ),
    ]
    if r["no_data"]:
        out.append(f"\nPartial: {f(r['no_data'], 'count')} symbols could not be read.")
    if r["left_out"]:
        out.append(
            "Left out: " + "; ".join(f"{x['symbol']} ({x['reason']})" for x in r["left_out"])
        )
    out += [
        "",
        "A triggered row matched the rule on a closed bar; it is not a buy. A hit older than a "
        "bar says so in its age.",
        r["survivorship"],
        ca.NOT_ADVICE,
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    p.add_argument("--watchlist", help="a saved watchlist (default: the newest)")
    p.add_argument("--universe", action="store_true", help="scan the whole universe")
    p.add_argument("--side", choices=["long", "short", "both"])
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
