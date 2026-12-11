"""/chartlab-session: the session clock (DT2) on a Trade plan, the paths from the same time of day
each closed at flat-by (``GET /trade-plan`` with ``same_time``), as the Plan tab shows them with
"Same time of day". Intraday bars only. Read only."""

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
    clock = ca.screen_parts(api.settings(), "session", args.interval)
    typed = {k: v for k in ("k", "flat_by", "recent_days") if (v := getattr(args, k)) is not None}
    if not clock and typed:  # the screen offers no clock on daily bars: say so, never drop them
        raise ca.RefusedError(
            f"--{', --'.join(k.replace('_', '-') for k in typed)}: the session clock is for "
            "intraday bars only (the Plan tab offers Same time of day there); use 5m or 1h"
        )
    clock |= typed  # intraday bars: Same time of day, a typed value over Settings'
    tp = api.call("GET /trade-plan", query={**ca.plan_request(args, plan), **clock})
    clock = tp["clock"]
    out = [
        f"Session clock on {tp['symbol']} ({tp['interval']}, at most {f(tp['h'], 'count')} bars), "
        "from "
        f"{plan['source']}: {tp['side']}, entry {f(plan['entry'], 'price', decimals=d)}, "
        f"target {f(plan['target'], 'price', decimals=d)}, stop "
        f"{f(plan['stop'], 'price', decimals=d)}.",
    ]
    if clock is None:
        out.append("The session clock is off here (daily bars, or a calendar it does not know).")
    else:
        out.append(
            f"Paths start within {f(clock['k'], 'count')} bars of the entry's place in its "
            "session; flat-by "
            f"{ca.when(clock['flat_time'])}, {f(clock['bars_left'], 'count')} bars left after the "
            "entry."
        )
    s = tp["summary"]
    out += ["", "All the history:"]
    out.append("No path reached the entry." if s is None else ca.plan_summary(f, s))
    if s is not None and clock is not None:
        fan = s["flat_fan"]
        out.append(
            f"P(still open at flat-by), filled: {f(s['p_flat'], 'fraction')}"
            + (
                ""
                if not fan
                else "; their price at flat-by, 5% / median / 95%: "
                + ", ".join(f(x, "price", decimals=d) for x in fan)
            )
        )
    if clock is not None:
        out += [
            "",
            f"The recent window (from {ca.when(clock['recent_from'])}, "
            f"{f(clock['recent_paths'], 'count')} paths):",
        ]
        recent = clock["recent"]
        out.append(
            f"No numbers: {clock['recent_why']}." if recent is None else ca.plan_summary(f, recent)
        )
    out += [
        "",
        "Past sessions replayed from the same time of day: not a prediction. A stop is a plan, "
        "not a guarantee.",
        ca.NOT_ADVICE,
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    ca.plan_arguments(p)
    p.add_argument(
        "--k", type=int, help="paths start within k bars of the entry's place (default: Settings')"
    )
    p.add_argument("--flat-by", help="HH:MM on the exchange's clock (default: Settings')")
    p.add_argument("--recent-days", type=int, help="the recent window (default: Settings')")
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
