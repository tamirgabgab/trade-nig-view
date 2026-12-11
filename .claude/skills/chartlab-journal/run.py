"""/chartlab-journal: the decision journal (DT13, ``/journal``): list the decisions with their
outcomes and the calibration of the user's confidence beside DT11's, or record a decision, append
a note, or void one with its reason. The journal is append-only and written only through
``POST /journal`` and its note and void; every write is sent only with ``--yes``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chartlab-common"))
import chartlab_api as ca

ENDPOINTS = {
    "GET /settings",
    "GET /symbols",
    "GET /drawings/{symbol}",
    "GET /strategies",
    "GET /journal",
    "POST /odds",
    "POST /journal",
    "POST /journal/{decision_id}/note",
    "POST /journal/{decision_id}/void",
}
WRITES = {"POST /journal", "POST /journal/{decision_id}/note", "POST /journal/{decision_id}/void"}


def diagram(f: ca.Formatter, name: str, g: dict[str, Any]) -> list[str]:
    return [
        name,
        f(g["n"], "count"),
        f(g["brier"], "stat") if g["brier"] is not None else "not enough yet",
        f(g["brier_constant"], "stat"),
    ]


def group(f: ca.Formatter, name: str, g: dict[str, Any]) -> list[str]:
    return [
        name,
        f(g["decisions"], "count"),
        f"{f(g['target'], 'count')} / {f(g['stop'], 'count')} / {f(g['neither'], 'count')}",
        f"{f(g['not_filled'], 'count')} / {f(g['open'], 'count')}",
        f(g["hit"], "fraction"),
        f"{f(g['low'], 'fraction')} to {f(g['high'], 'fraction')}",
        f(g["mean_r"], "ratio", signed=True),
    ]


def listing(args: argparse.Namespace, api: ca.Api) -> list[str]:
    f = ca.formatter(api)
    j = api.call("GET /journal", query=ca.screen_parts(api.settings(), "journal-list"))
    rows: list[list[str]] = []
    for e in j["entries"][: args.limit]:
        d, o = e["decision"], e["outcome"]
        rows.append(
            [
                e["id"],
                ca.when(d["time"]),
                d["symbol"],
                d["side"],
                "entered" if d["entered"] else "skipped",
                f"{f(d['confidence'], 'count')}%",
                f(d["odds"]["p"], "fraction") if d["odds"] else f"none ({d['odds_missing']})",
                "open" if o is None else o["code"],
                "—" if o is None else f(o["r"], "ratio", signed=True),
                f"void: {e['void']['text']}" if e["void"] else "",
            ]
        )
    return [
        f"Decision journal: {f(len(j['entries']), 'count')} decisions (newest first, "
        f"{f(min(args.limit, len(j['entries'])), 'count')} shown).",
        "",
        ca.table(
            ["Id", "Recorded", "Symbol", "Side", "", "Yours", "DT11", "Outcome", "R", ""], rows
        ),
        "",
        "Calibration on the closed decisions (Brier, lower is better):",
        ca.table(
            ["Whose", "n", "Brier", "The constant's"],
            [
                diagram(f, "Yours, every decision", j["user"]),
                diagram(f, "Yours, where DT11 had one", j["paired_user"]),
                diagram(f, "DT11's, the same decisions", j["model"]),
            ],
        ),
        "",
        ca.table(
            [
                "Group",
                "Decisions",
                "Target / stop / neither",
                "Not filled / open",
                "Hit",
                "Interval",
                "Mean R",
            ],
            [
                group(f, "Entered against a BLOCK or over the size", j["broke"]),
                group(f, "Entered within the limits", j["kept"]),
                group(f, "Skipped", j["skipped"]),
            ],
        ),
        "",
        ca.NOT_ADVICE,
    ]


def record(args: argparse.Namespace, api: ca.Api) -> list[str]:
    if args.ref is None or args.interval is None or args.h is None:
        raise ca.RefusedError("record needs SYMBOL, --interval and --h.")
    if args.entered == args.skipped:
        raise ca.RefusedError("Say what was decided: --entered or --skipped.")
    if args.confidence is None:
        raise ca.RefusedError("Type your probability: --confidence, a whole percent from 1 to 99.")
    args.symbol = args.ref
    plan = ca.drawn_plan(api, args)
    settings = api.settings()
    d = ca.decimals_of(api, args.symbol)
    odds: dict[str, Any] | None = None
    if args.with_odds:  # the Odds tab's Run, on this drawing and this bar
        o = api.call("POST /odds", body=ca.odds_body(api, args, plan, d))
        keys = ("p", "why", "origin_time", "beats_constant", "brier", "brier_constant")
        # Frozen only from an origin on the last closed bar, as the Size & check tab sends it.
        odds = {k: o[k] for k in keys} if o["origin_last_closed"] else None
    flat_by = ca.screen_parts(settings, "journal", args.interval)["flat_by"]
    body: dict[str, Any] = {
        "size": ca.size_body(
            args,
            plan,
            settings,
            trade=ca.trade_span(args, plan),
            odds_p=None if odds is None else odds["p"],
        ),
        "interval": args.interval,
        "adjusted": True,
        "h": args.h,
        "flat_by": flat_by if args.flat_by is None else args.flat_by,
        "entered": args.entered,
        "confidence": args.confidence,
        "units": None,
        "note": args.note or "",
        "odds": odds,
        "odds_missing": None
        if odds is not None
        else "the drawing's entry is not the last closed bar"
        if args.with_odds
        else "not run on this drawing",
        "setup": ca.form_setup(api, args, plan, d),  # the History tab's, as the Odds tab
    }
    saved = api.write("POST /journal", body=body)
    if saved is None:
        return []
    f = ca.formatter(api)
    check = saved["check"]
    return [
        f"Recorded at {ca.when(saved['time'])}: {saved['symbol']} {saved['side']}, "
        f"{'entered' if saved['entered'] else 'skipped'}, your P(target before stop) "
        f"{f(saved['confidence'], 'count')}%; entry {f(saved['entry'], 'price', decimals=d)}, stop "
        f"{f(saved['stop'], 'price', decimals=d)}, target "
        f"{f(saved['target'], 'price', decimals=d)}, "
        f"{ca.units(f, saved['units'])} units.",
        f"The check then: {'PASS' if check['passed'] else 'BLOCK'}"
        + "".join(f"; {r['text']}" for r in check["reasons"])
        + (f". Broke: {', '.join(saved['broke'])}." if saved["broke"] else "."),
        "DT11's probability frozen with it: "
        + (
            f(saved["odds"]["p"], "fraction")
            if saved["odds"] and saved["odds"]["p"] is not None
            else f"none ({saved['odds_missing'] or (saved['odds'] or dict[str, Any]()).get('why')})"
        )
        + ".",
        "A recorded decision never changes: a mistake is voided with its reason and stays visible.",
    ]


def append(args: argparse.Namespace, api: ca.Api, kind: str) -> list[str]:
    if args.ref is None or not args.text:
        raise ca.RefusedError(f"{kind} needs the decision's id and --text.")
    saved = api.write(
        f"POST /journal/{{decision_id}}/{kind}", {"decision_id": args.ref}, {"text": args.text}
    )
    if saved is None:
        return []
    return [f"{'Note appended to' if kind == 'note' else 'Voided'} {args.ref}: {args.text}"]


def run(args: argparse.Namespace, api: ca.Api) -> list[str]:
    if args.action == "list":
        return listing(args, api)
    if args.action == "record":
        return record(args, api)
    return append(args, api, args.action)


def main(argv: list[str] | None = None) -> int:
    p = ca.parser(__doc__ or "", writes=True)
    p.add_argument("action", choices=["list", "record", "note", "void"])
    p.add_argument("ref", nargs="?", help="record: the symbol; note, void: the decision's id")
    p.add_argument("--limit", type=int, default=20, help="list: the newest so many")
    p.add_argument("--interval")
    p.add_argument("--h", type=int)
    p.add_argument("--entry", type=float)
    p.add_argument("--stop", type=float)
    p.add_argument("--target", type=float)
    p.add_argument("--time")
    ca.size_arguments(p)
    p.add_argument("--flat-by", dest="flat_by", help="HH:MM, intraday (default: Settings')")
    p.add_argument("--entered", action="store_true")
    p.add_argument("--skipped", action="store_true")
    p.add_argument("--confidence", type=int, help="your P(target before stop), 1 to 99")
    p.add_argument("--note")
    p.add_argument(
        "--with-odds",
        dest="with_odds",
        action="store_true",
        help="attach DT11's probability (an Odds Run on this drawing now)",
    )
    p.add_argument("--text", help="note, void: the text, or the reason")
    return ca.main(p, run, ENDPOINTS, WRITES, argv)


if __name__ == "__main__":
    sys.exit(main())
