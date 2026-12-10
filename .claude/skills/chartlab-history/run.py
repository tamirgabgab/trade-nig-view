"""/chartlab-history: the setup's own history (DT1, ``POST /setup-history``): every past firing of
the setup played through the drawing's exits and costs, the hit rate against the net break-even
with its widened Wilson interval, the verdict, and the random bar. The Run counts a trial on the
symbol, as the History tab's Run does (a configuration tried before is not counted again)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {"GET /settings", "GET /symbols", "GET /drawings/{symbol}", "POST /setup-history"}
WRITES: set[str] = set()


def setup_of(args: argparse.Namespace, minutes: int) -> dict[str, Any]:
    """The History form's setup: every key, the opening range's minutes with each kind."""
    setup: dict[str, Any] = {
        "kind": args.setup,
        "minutes": minutes,
        "level": None,
        "strategy": None,
    }
    if args.setup == "level":
        if args.level is None:
            raise ca.RefusedError("The level setup needs --level PRICE.")
        setup["level"] = args.level
    elif args.setup == "strategy":
        if args.strategy is None:
            raise ca.RefusedError(
                "The strategy setup needs --strategy NAME (a saved one or a Python file)."
            )
        source = "python" if args.python else "saved"
        setup["strategy"] = {"source": source, "name": args.strategy}
    return setup


def group_row(f: ca.Formatter, name: str, g: dict[str, Any]) -> list[str]:
    low, high = (g["ci"] + [None, None])[:2]
    return [
        name,
        f(g["n"], "count"),
        f"{f(g['target'], 'count')} / {f(g['stop'], 'count')} / {f(g['neither'], 'count')}",
        f(g["hit"], "fraction"),
        f"{f(low, 'fraction')} to {f(high, 'fraction')}",
        f(g["break_even"], "fraction"),
        g["verdict"],
        f(g["mean_gross"], "ratio", signed=True),
        f(g["mean_net"], "ratio", signed=True),
    ]


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    plan = ca.drawn_plan(api, args)
    f = ca.formatter(api)
    d = ca.decimals_of(api, args.symbol)
    settings = api.settings()
    minutes = ca.setup_form(settings)["minutes"] if args.minutes is None else args.minutes
    body: dict[str, Any] = {
        **ca.plan_request(args, plan),
        "setup": setup_of(args, minutes),
        **ca.screen_parts(settings, "setup-history", args.interval),
    }
    for key in ("flat_by", "cost_pct", "slippage_bps"):  # a typed value wins
        if getattr(args, key) is not None:
            body[key] = getattr(args, key)
    r = api.call("POST /setup-history", body=body)
    out = [
        f"Setup history on {r['symbol']} ({r['interval']}, at most {f(r['h'], 'count')} bars), "
        f"{r['side']}, "
        f"from {plan['source']}: entry {f(plan['entry'], 'price', decimals=d)}, target "
        f"{f(plan['target'], 'price', decimals=d)} ({f(r['target_sigmas'], 'number')} sigma), stop "
        f"{f(plan['stop'], 'price', decimals=d)} ({f(r['stop_sigmas'], 'number')} sigma).",
        "",
        ca.table(
            [
                "Firings",
                "n",
                "Target / stop / neither",
                "Hit",
                f"Interval ({f(r['confidence'], 'fraction')} after Šidák)",
                "Break-even (net)",
                "Verdict",
                "Mean R gross",
                "Mean R net",
            ],
            [
                group_row(f, "All", r["all"]),
                group_row(f, f"Recent (from {ca.when(r['recent_from'])})", r["recent"]),
                group_row(f, "Random bar (all)", r["baseline"]),
                group_row(f, "Random bar (recent)", r["baseline_recent"]),
            ],
        ),
        "",
        f"Lift over the random bar: {f(r['all']['lift'], 'ratio', signed=True)} R net "
        f"(t {f(r['all']['t'], 'stat')}). With each two-level bar split by the bridge: hit "
        f"{f(r['all']['bridge_hit'], 'fraction')}, mean net "
        f"{f(r['all']['bridge_mean_net'], 'ratio', signed=True)} R.",
        f"Spread: {r['spread']}" + (f" ({r['spread_note']})." if r["spread_note"] else "."),
        f"Skipped firings {f(r['skipped'], 'count')}; one still open at the origin not counted: "
        f"{f(r['open'], 'count')}.",
        "Counted among the trials (a configuration tried before is not counted again): m = "
        f"{f(r['trials'], 'count')} configurations tried on "
        f"{r['symbol']}, and the interval is widened for them (Šidák).",
        "",
        "A firing is a past bar that matched the setup's rule, not a buy. Survivorship: the "
        "symbols are today's, so the ones that failed are missing. Past firings are not a "
        "prediction; a stop is a plan, not a guarantee.",
        ca.NOT_ADVICE,
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    ca.plan_arguments(p)
    p.add_argument("--setup", choices=["orb", "level", "strategy"], required=True)
    p.add_argument(
        "--minutes", type=int, help="the opening range's length (default: the History tab's)"
    )
    p.add_argument("--level", type=float, help="the level a close crosses")
    p.add_argument("--strategy", help="a saved strategy's name, or a Python file's module")
    p.add_argument("--python", action="store_true", help="--strategy is a Python file")
    p.add_argument(
        "--flat-by", dest="flat_by", help="HH:MM on the exchange's clock (default: Settings')"
    )
    p.add_argument("--cost-pct", dest="cost_pct", type=float, help="default: the History tab's")
    p.add_argument(
        "--slippage-bps", dest="slippage_bps", type=float, help="default: the History tab's"
    )
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
