"""/chartlab-agents: the paper agents, read only: each paper account's equity and what the trading
and the dollar's move made (``GET /accounts``), and a profile's board of tickets
(``GET /recommendations/{profile}``). Never runs, pauses or changes an agent or an account."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {"GET /settings", "GET /symbols", "GET /accounts", "GET /recommendations/{profile}"}
WRITES: set[str] = set()
PROFILES = ("day", "swing", "position", "long_term")


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    f = ca.formatter(api)
    tick = ca.ticks(api)

    def shekels(x: float | None, rate: float | None) -> str:
        return f(x, "money", currency="₪", rate=rate, brackets=True)

    accounts = api.call("GET /accounts")
    out = [
        "Paper accounts (shekels; the profit split into the trading and the dollar's move):",
        ca.table(
            [
                "Account",
                "Profile",
                "Status",
                "Started",
                "Capital",
                "Equity",
                "Profit",
                "Trading",
                "Dollar",
                "Last run",
            ],
            [
                [
                    a["name"],
                    a["profile"],
                    a["status"],
                    a["start"],
                    shekels(a["capital"], a["rate"]),
                    shekels(a["equity"], a["rate"]),
                    shekels(a["profit"], a["rate"]),
                    shekels(a["trading"], a["rate"]),
                    shekels(a["dollar"], a["rate"]),
                    ca.when(a["cursor"]),
                ]
                for a in accounts
            ],
        ),
    ]
    for profile in [args.profile] if args.profile else PROFILES:
        board = api.call("GET /recommendations/{profile}", {"profile": profile})
        out += [
            "",
            f"## The {profile} board ({board['interval']} bars, model {board['model'] or 'none'})",
        ]
        if board["model"] is None:
            out.append("No saved model for this profile.")
            continue
        if not board["edge"]:
            # The model's name ends with what it does not do, by the role it was run for (BT1).
            lacks = "cut risk" if "does not cut risk" in board["model"] else "beat buy-and-hold"
            out.append(f"The model does not {lacks} out of sample: no ticket, only the evidence.")
        rows: list[list[str]] = []
        for t in board["tickets"]:
            d = tick.get(t["symbol"].upper())
            order = t["order"]
            rows.append(
                [
                    t["symbol"],
                    t["action"],
                    ca.when(t["time"]) + (" (provisional)" if t["provisional"] else ""),
                    f(t["close"], "price", decimals=d),
                    "—"
                    if order is None
                    else f"{order['kind']} "
                    + ("" if order["price"] is None else f(order["price"], "price", decimals=d)),
                    "—" if t["size"] is None else ca.units(f, t["size"]["units"]),
                    f(t["expected_value"], "percent", signed=True),
                    "in sample" if t["in_sample"] else "",
                ]
            )
        out.append(
            ca.table(
                ["Symbol", "Action", "Bar", "Close", "Order", "Units", "E[V] after costs", ""], rows
            )
            if rows
            else "No ticket now."
        )
        if board["more"]:
            out.append(f"{f(board['more'], 'count')} more beyond the board's count.")
    out += [
        "",
        "The agents trade paper only; a ticket is the model's rule matching, not a buy.",
        ca.NOT_ADVICE,
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "")
    p.add_argument("profile", nargs="?", choices=PROFILES, help="one board (default: all four)")
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
