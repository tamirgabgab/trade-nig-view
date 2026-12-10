"""/chartlab-alerts: the alerts (G8, DT7, ``/alerts``): list them with what fired, or add, pause,
resume or delete one. Every write is sent only with ``--yes``. The app checks the alerts while it
runs; an alert is a notice, never an order."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, cast

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {
    "GET /settings",
    "GET /symbols",
    "GET /alerts",
    "POST /alerts",
    "PUT /alerts/{alert_id}",
    "DELETE /alerts/{alert_id}",
}
WRITES = {"POST /alerts", "PUT /alerts/{alert_id}", "DELETE /alerts/{alert_id}"}


def listing(args: argparse.Namespace, api: ca.Api) -> list[str]:
    f = ca.formatter(api)
    a = api.call("GET /alerts")
    tick = ca.ticks(api)
    rows = [
        [
            x["id"],
            x["symbol"],
            x["title"],
            x["trigger"],
            "active" if x["active"] else "paused",
            f(x["fired"], "count"),
            ca.when(x["fired_at"]),
            "expired" if x["expired"] else (x["note"] or ""),
        ]
        for x in a["alerts"]
    ]
    log = [
        [
            ca.when(e["time"]),
            e["symbol"],
            e["title"],
            f(e["price"], "price", decimals=tick.get(e["symbol"].upper())),
            "rang late (the app was closed)" if e["late"] else "",
        ]
        for e in a["log"][: args.limit]
    ]
    return [
        f"Alerts: {f(len(a['alerts']), 'count')} (newest first).",
        ca.table(["Id", "Symbol", "Alert", "Trigger", "State", "Fired", "Last fired", ""], rows),
        "",
        f"What fired, newest {f(len(log), 'count')}:",
        ca.table(["When", "Symbol", "Alert", "Price", ""], log),
        "",
        "Alerts ring only while ChartLab runs. An alert is a notice, not an order.",
    ]


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    if args.action == "list":
        return listing(args, api)
    if args.action == "add":
        if not args.body:
            raise ca.RefusedError(
                "add needs --body: the alert as JSON (symbol, title, trigger, rule), by the "
                "OpenAPI schema's AlertIn."
            )
        body = ca.json_arg(args.body)
        if isinstance(body, dict):
            body = cast("dict[str, Any]", body)
            if body.get("trigger") == "rearm":  # the Alert form's rearm %; a typed one wins
                body = {**ca.screen_parts(api.settings(), "alert"), **body}
        saved = api.write("POST /alerts", body=body)
        return (
            [] if saved is None else [f"Added {saved['id']}: {saved['symbol']}, {saved['title']}."]
        )
    if args.ref is None:
        raise ca.RefusedError(f"{args.action} needs the alert's id (list shows them).")
    path = {"alert_id": args.ref}
    if args.action == "delete":
        api.write("DELETE /alerts/{alert_id}", path)
        return [f"Deleted {args.ref}."] if api.yes else []
    saved = api.write("PUT /alerts/{alert_id}", path, {"active": args.action == "resume"})
    if saved is None:
        return []
    return [f"{'Resumed' if saved['active'] else 'Paused'} {saved['id']}: {saved['title']}."]


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "", writes=True)
    p.add_argument("action", choices=["list", "add", "pause", "resume", "delete"])
    p.add_argument("ref", nargs="?", help="pause, resume, delete: the alert's id")
    p.add_argument("--body", help="add: the AlertIn JSON, or a file holding it")
    p.add_argument("--limit", type=int, default=10, help="list: the newest firings shown")
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
