"""One screener run on the trading universe and the watchlists' calendar, on real data (LP11).

Run on the user's machine while ChartLab runs (the desktop shortcut or ``scripts/dev``), from
``backend/``::

    uv run python ../scripts/lp_real_run.py

Through the app's own API at ``http://127.0.0.1:8000/api`` only (the standard library, no other
host), it prints what ``docs/LP_REVIEW.md``'s "Real data" section reads:

- the calendar of every watchlist's symbols for the next 90 days: the events by kind and source
  (the NYSE's calendar, the Bank of Israel's file, Alpaca's dividends and splits, Yahoo's and your
  earnings dates), the symbols still pending their first read, and the coming earnings;
- two screener runs on the trading universe: "Change % > 0" on the daily fields, and "RSI 14 on
  1W > 50" (an indicator on a longer interval, LP8): the time each took, how many passed, failed
  and were left out, and the reasons of those left out.

The report is also saved to ``data/lp-real-run.txt``. Nothing is traded or saved in the app: the
runs are not saved screens.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from typing import Any

BASE = "http://127.0.0.1:8000/api"
OUT = Path(__file__).resolve().parents[1] / "data" / "lp-real-run.txt"
DAYS_AHEAD = 90
POLL_SECONDS = 2
TIMEOUT_SECONDS = 1800


def call(method: str, path: str, body: Any = None) -> Any:  # noqa: ANN401 - the app's JSON
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(  # noqa: S310 - 127.0.0.1 only
        BASE + path, method=method, data=data, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=120) as response:  # noqa: S310 - 127.0.0.1 only
        return json.loads(response.read() or b"null")


def calendar(lines: list[str]) -> None:
    start = date.today()
    query = urllib.parse.urlencode(
        {"start": start.isoformat(), "end": (start + timedelta(days=DAYS_AHEAD)).isoformat()}
    )
    got = call("GET", f"/calendar?{query}")
    events: list[dict[str, Any]] = got["events"]
    by = Counter((e["kind"], e["source"]) for e in events)
    symbols = {k: len({e["symbol"] for e in events if e["kind"] == k} - {None}) for k, _ in by}
    lines += [
        f"== Calendar, every watchlist's symbols, {start} + {DAYS_AHEAD} days",
        f"events {len(events)}; pending their first read today: {len(got['pending'])}"
        + (f" ({', '.join(got['pending'][:20])})" if got["pending"] else ""),
        *(
            f"  {kind} from {source}: {n}"
            + (f" ({symbols[kind]} symbols)" if symbols[kind] else "")
            for (kind, source), n in sorted(by.items())
        ),
        "the next earnings:",
        *(
            f"  {e['date']} {e['symbol']} {e['source']}"
            + (" estimated" if e["estimated"] else "")
            + (f" {e['when']}" if e.get("when") else "")
            for e in [e for e in events if e["kind"] == "earnings"][:15]
        ),
    ]


def screen(lines: list[str], title: str, filters: dict[str, Any]) -> None:
    lines.append(f"== Screener: {title}, the trading universe")
    started = time.monotonic()
    job = call("POST", "/screens/run", {"filters": filters, "source": {"universe": "trading"}})
    while job["state"] == "running":
        if time.monotonic() - started > TIMEOUT_SECONDS:
            call("DELETE", f"/planner/jobs/{job['id']}")  # not left running in the app
            lines.append(f"still running after {TIMEOUT_SECONDS} s, stopped")
            return
        print(f"  {title}: {job['done_pct']:.0f}% done", flush=True)
        time.sleep(POLL_SECONDS)
        job = call("GET", f"/planner/jobs/{job['id']}")
    seconds = time.monotonic() - started
    if job["state"] != "done":
        lines.append(f"{job['state']} after {seconds:.0f} s")
        return
    r = call("GET", f"/screens/jobs/{job['id']}")
    reasons = Counter(x["reason"].split(":")[0] for x in r["left_out"])
    lines += [
        f"{seconds:.1f} s for {r['total']} symbols ({seconds / max(r['total'], 1):.2f} s each);"
        f" passed {len(r['rows'])}, failed {r['failed']}, left out {len(r['left_out'])}",
        *(f"  left out, {why}: {n}" for why, n in reasons.most_common()),
        *(f"  {x['symbol']}: {x['reason']}" for x in r["left_out"][:15]),
        "passed: " + ", ".join(h["symbol"] for h in r["rows"][:40]),
    ]


def row(left: dict[str, Any], op: str, value: float) -> dict[str, Any]:
    return {"op": "and", "rows": [{"left": left, "op": op, "right": {"value": value}}]}


def main() -> int:
    lines: list[str] = []
    try:
        calendar(lines)
        screen(lines, "Change % > 0", {"groups": [row({"field": "change_pct"}, "gt", 0)]})
        screen(
            lines,
            "RSI 14 on 1W > 50",
            {
                "indicators": [{"id": "rsi", "params": {}, "interval": "1W"}],
                "groups": [row({"indicator": 0, "output": "rsi"}, "gt", 50)],
            },
        )
    except urllib.error.HTTPError as error:  # the app answered, with a problem
        print(f"ChartLab answered {error.code}: {error.read().decode(errors='replace')}")
        return 1
    except urllib.error.URLError as error:
        print(f"ChartLab is not answering at {BASE} ({error}): start it first.", file=sys.stderr)
        return 1
    text = "\n".join(lines)
    print(text)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text + "\n", encoding="utf-8")
    print(f"\nSaved to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
