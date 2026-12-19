"""/chartlab-planner: a Planner run from a request built from the user's words: a Market plan
(``POST /planner/market``), a Withdraw plan (``POST /planner/withdraw``) or the Equity tab's plan
(``POST /planner/equity-plan``), its totals and warnings as the Planner shows them. Read only:
nothing is saved."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {
    "GET /settings",
    "POST /planner/market",
    "POST /planner/withdraw",
    "POST /planner/equity-plan",
}
WRITES: set[str] = set()
PATHS = {
    "market": "/planner/market",
    "withdraw": "/planner/withdraw",
    "equity-plan": "/planner/equity-plan",
}
FRACTIONS = ("xirr", "rate", "cost_share", "inflation_yearly")
COUNTS = ("month", "months", "deposits", "shares", "unvested")


def value(f: ca.Formatter, key: str, x: float | str | None, fx: float | None) -> str:
    """A total by its name: a rate as a percent, a count or a month as a count, else shekels."""
    if x is None or isinstance(x, str):
        return "—" if x is None else str(x)
    if any(key.startswith(p) or key.endswith(p) for p in FRACTIONS):
        return f(x, "fraction")
    if key.endswith(COUNTS) or key.startswith("months"):
        return f(x, "count") if float(x).is_integer() else f(x, "quantity", crypto=True)
    return f(x, "money", currency="₪", rate=fx, brackets=True)


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    body = ca.json_arg(args.body)
    f = ca.formatter(api)
    r = api.call(f"POST {PATHS[args.kind]}", body=body)
    fx = r.get("usd_ils_last")
    summary: dict[str, Any] = r["summary"]
    out = [
        f"{args.kind.capitalize()} plan"
        + (f", {r['start']} to {r['end']}" if "start" in r else "")
        + (f", against {r['index_symbol']}" if "index_symbol" in r else "")
        + ":",
        "",
        ca.table(
            ["Total", "Value"],
            [[k, value(f, k, x, fx)] for k, x in summary.items() if not isinstance(x, dict)],
        ),
    ]
    if r.get("fx_source"):
        out.append(f"The dollar's rate from {r['fx_source']}.")
    if "verified" in r and not r["verified"]:
        out.append("The tax rules here are the user's choices, not confirmed officially.")
    if r["warnings"]:
        out += ["", "Warnings:", *[f"- {w}" for w in r["warnings"]]]
    if r.get("assumptions"):
        out += ["", "Assumptions:", *[f"- {a}" for a in r["assumptions"]]]
    out += [
        "",
        "A plan on past prices and the stated rules: not a forecast, and not tax or investment "
        "advice.",
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    p.add_argument("kind", choices=sorted(PATHS))
    p.add_argument(
        "--body",
        required=True,
        help="the request as JSON, or a file holding it (the OpenAPI schema's)",
    )
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
