"""/chartlab-risk: a symbol's volatility and tail risk, as the Volatility and Risk cards show them:
the volatility cone and its forecast (``GET /volatility``), VaR and ES by method with their
out-of-sample backtests (``GET /risk``). Read only."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {"GET /settings", "GET /symbols", "GET /volatility", "GET /risk"}
WRITES: set[str] = set()


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    f = ca.formatter(api)
    d = ca.decimals_of(api, args.symbol)
    v = api.call("GET /volatility", query={"symbol": args.symbol, "interval": args.interval})
    r = api.call(
        "GET /risk",
        query={
            "symbol": args.symbol,
            "interval": args.interval,
            "adjusted": True,
            **ca.screen_parts(api.settings(), "risk"),  # Settings > Calculations' VaR levels
        },
    )
    cone = [
        [
            h["label"],
            f(h["current"], "fraction"),
            f"{f(h['ci'][0], 'fraction')} to {f(h['ci'][1], 'fraction')}",
            f(h["rank"], "percent"),
            "—"
            if h["forecast"] is None
            else f"{f(h['forecast']['low'], 'fraction')} / "
            f"{f(h['forecast']['median'], 'fraction')} / {f(h['forecast']['high'], 'fraction')}",
        ]
        for h in v["horizons"]
    ]
    out = [
        f"Volatility of {v['symbol']} ({v['interval']}, to {ca.when(v['last_time'])}), per bar, "
        f"{v['estimator']}:",
        ca.table(
            ["Horizon", "Now", "95% interval", "Rank in history", "Forecast 10% / 50% / 90%"], cone
        ),
    ]
    sq = v["squeeze"]
    if sq is not None:
        out.append(
            f"Squeeze ({sq['horizon']}): {'on' if sq['active'] else 'off'}, rank "
            f"{f(sq['rank'], 'percent')}; P(expansion | squeeze) {f(sq['p'], 'fraction')} "
            f"({f(sq['ci'][0], 'fraction')} to {f(sq['ci'][1], 'fraction')}, "
            f"{f(sq['independent'], 'count')} independent events) against "
            f"{f(sq['base_rate'], 'fraction')} after any bar."
        )
    out += [
        "",
        f"Risk of {r['symbol']} at the close {f(r['last_close'], 'price', decimals=d)} "
        f"({ca.when(r['last_time'])}), as a fraction of the price:",
        ca.table(
            ["Horizon", "Method", "Level", "Tail", "VaR", "ES"],
            [
                [
                    e["horizon"],
                    e["method"],
                    f(e["level"], "fraction"),
                    e["tail"],
                    f(e["var"], "fraction"),
                    f(e["es"], "fraction"),
                ]
                for e in r["estimates"]
            ],
        ),
        "",
        "Out-of-sample backtests of the 1-bar forecasts:",
        ca.table(
            [
                "Method",
                "Level",
                "Tail",
                "n",
                "Breaches",
                "Expected",
                "Kupiec p",
                "Christoffersen p",
                "Z2",
                "Z2 p",
            ],
            [
                [
                    b["method"],
                    f(b["level"], "fraction"),
                    b["tail"],
                    f(b["n"], "count"),
                    f(b["breaches"], "count"),
                    f(b["expected"], "number"),
                    f(b["kupiec"], "stat"),
                    f(b["christoffersen"], "stat"),
                    f(b["z2"], "stat"),
                    f(b["z2_p"], "stat"),
                ]
                for b in r["backtests"]
            ],
        ),
        "",
        "VaR is a loss exceeded on (1 - level) of the bars, not the worst case; ES is the mean "
        "beyond it.",
        ca.NOT_ADVICE,
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    p.add_argument("symbol")
    p.add_argument("--interval", default="1D")
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
