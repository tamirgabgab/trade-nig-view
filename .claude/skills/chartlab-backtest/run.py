"""/chartlab-backtest: a strategy's backtest on one symbol (B3, ``POST /backtest``) with the honest
metrics beside buy-and-hold and the hindsight ceiling, then its luck (B4, ``POST /evaluate/luck``):
the resampled spread, the probabilistic and the deflated Sharpe over the trials. Both runs count
among the trials of the rules on the symbol, as the Strategy tab's do."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {
    "GET /settings",
    "GET /strategies",
    "GET /strategies/{name}",
    "POST /backtest",
    "POST /evaluate/luck",
}
WRITES: set[str] = set()


def metrics(f: ca.Formatter, name: str, m: dict[str, Any]) -> list[str]:
    return [
        name,
        f(m["total_return"], "fraction", signed=True),
        f(m["cagr"], "fraction", signed=True),
        f(m["sharpe"], "ratio"),
        f(m["max_drawdown"], "fraction"),
        f(m["trades"], "count"),
        f(m["win_rate"], "fraction"),
        f(m["profit_factor"], "ratio"),
        f(m["exposure"], "fraction"),
    ]


def spread(f: ca.Formatter, s: dict[str, Any]) -> str:
    return f"{f(s['p5'], 'fraction')} / {f(s['p50'], 'fraction')} / {f(s['p95'], 'fraction')}"


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    f = ca.formatter(api)
    strategy = ca.strategy_of(api, args.strategy, args.profile)
    # Settings > Calculations' rate, idle cash and sigma, as the Strategy tab sends them (BT1).
    saved = api.settings()["calculations"]
    calc = {k: saved[k] for k in ("annualisation", "risk_free_pct", "sigma", "cash_interest")}
    body = {
        "symbol": args.symbol,
        "strategy": strategy,
        "interval": args.interval,
        "settings": {"calc": calc},
    }
    b = api.call("POST /backtest", body=body)
    luck = api.call("POST /evaluate/luck", body=body)
    out = [
        f"Backtest of {args.strategy} on {b['symbol']} ({b['interval']}, {f(b['bars'], 'count')} "
        f"bars from {b['source']}), with the API's default costs and sizing; annualised "
        f"{b['calc']['annualisation']}, risk-free "
        f"{f(b['calc']['risk_free_pct'], 'percent')} a year"
        + (", which idle cash earns." if b["calc"]["cash_interest"] else "."),
        "",
        ca.table(
            [
                "",
                "Total return",
                "CAGR",
                "Sharpe",
                "Max drawdown",
                "Trades",
                "Win rate",
                "Profit factor",
                "Exposure",
            ],
            [metrics(f, "Strategy", b["strategy"]), metrics(f, "Buy and hold", b["buy_and_hold"])],
        ),
        f"Hindsight ceiling (deciding with the future): total return "
        f"{f(b['hindsight']['total_return'], 'fraction', signed=True)}.",
        f"Open at the end: {ca.yes_no(b['open_at_end'])}.",
    ]
    out += [n for n in (b["volatility_note"], b["auction_note"], b["halt_note"]) if n]
    out += [
        "",
        f"Luck (seed {f(luck['seed'], 'count')}, 5% / median / 95%):",
    ]
    for name, r in (("By trade", luck["by_trade"]), ("By bar", luck["by_bar"])):
        if r is None:
            out.append(f"- {name}: none (no trades).")
            continue
        out.append(
            f"- {name} ({f(r['draws'], 'count')} draws): total return "
            f"{spread(f, r['total_return'])}; "
            f"max drawdown {spread(f, r['max_drawdown'])}; share of draws losing "
            f"{f(r['loss_share'], 'fraction')}."
        )
    out += [
        f"P(the true Sharpe is above 0): {f(luck['probabilistic_sharpe'], 'fraction')}. Deflated "
        f"Sharpe over the {f(luck['trials'], 'count')} configurations of these rules tried on "
        f"{b['symbol']}: {f(luck['deflated_sharpe'], 'ratio')}.",
        "Both runs were counted among those trials (a configuration tried before is not counted "
        "again): the more configurations tried, the likelier the best is luck.",
        "",
        "A backtest is the past, not a prediction; an entry is a rule that matched, not a buy.",
        ca.NOT_ADVICE,
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    p.add_argument("strategy", help="a saved strategy, an example, or a Python file's module")
    p.add_argument("symbol")
    p.add_argument("--interval", help="the bars (default: the strategy profile's)")
    p.add_argument("--profile", default="swing", help="a Python file's trader profile")
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
