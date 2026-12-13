"""One Relations run and one Ranking run on the real research universe (QB9, ``docs/QB_REVIEW.md``).

Run on the user's machine while ChartLab runs (the desktop shortcut or ``scripts/dev``), after the
research universe was loaded (Sectors > Universe > Load, QB4), from ``backend/``::

    uv run python ../scripts/qb_real_run.py

It starts both jobs through the app's own API at ``http://127.0.0.1:8000/api`` (the standard
library only, no other host), waits for each, and prints what the review checks: the universe's
load, the matrix and its breaks, the ranking's gate and its board. The report is also saved to
``data/qb-real-run.txt``. Nothing is traded: both runs are paper-only research.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

BASE = "http://127.0.0.1:8000/api"
OUT = Path(__file__).resolve().parents[1] / "data" / "qb-real-run.txt"
POLL_SECONDS = 5
TIMEOUT_SECONDS = 3600


def call(method: str, path: str) -> Any:  # noqa: ANN401 - the app's JSON
    data = b"" if method == "POST" else None
    request = urllib.request.Request(BASE + path, method=method, data=data)  # noqa: S310 - 127.0.0.1
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - 127.0.0.1 only
        return json.loads(response.read() or b"null")


def wait(job: dict[str, Any], lines: list[str], name: str, result: str) -> bool:
    """Polls the job until it ends; True when it is done, else its problem is written down."""
    started = time.monotonic()
    while job["state"] == "running":
        if time.monotonic() - started > TIMEOUT_SECONDS:
            lines.append(f"{name}: still running after {TIMEOUT_SECONDS} s, stopped waiting")
            return False
        print(f"  {name}: {job['done_pct']:.0f}% done", flush=True)
        time.sleep(POLL_SECONDS)
        job = call("GET", f"/planner/jobs/{job['id']}")
    lines.append(f"{name}: {job['state']} in {time.monotonic() - started:.0f} s")
    if job["state"] == "done":
        return True
    try:
        call("GET", f"{result}/{job['id']}")
    except urllib.error.HTTPError as error:
        lines.append(f"  {error.code}: {error.read().decode(errors='replace')}")
    return False


def num(value: float | None, digits: int = 2) -> str:
    return "none" if value is None else f"{value:.{digits}f}"


def universe(lines: list[str]) -> None:
    u = call("GET", "/research-universe")
    share = u["past_missing_share"]
    past = "not final (the queue is not empty)" if share is None else f"{share:.1%}"
    lines += [
        "== Research universe",
        f"members {u['members']} ({u['current']} today, {u['past']} past), loaded {u['loaded']}"
        f" ({u['from_alpaca']} from Alpaca), missing {u['missing']}, queued {u['queued']},"
        f" failing {u['failing']}; ETFs {u['etfs_loaded']} of {u['etfs']}; membership as of"
        f" {u['as_of']}; bars from {u['since']}",
        f"past members without bars: {past}",
    ]


def relations(lines: list[str]) -> None:
    lines.append("== Relations")
    job = call("POST", "/relations/run")
    if not wait(job, lines, "Relations", "/relations/jobs"):
        return
    r = call("GET", f"/relations/jobs/{job['id']}")
    states: dict[str, int] = {}
    for row in r["breaks"]:
        states[row["state"]] = states.get(row["state"], 0) + 1
    coverage = r["covered"] / r["measured"] if r["measured"] else None
    lines += [
        f"as of {r['as_of']}; source {r['source']}, window {r['window']}, break window"
        f" {r['break_window']}, coverage {r['coverage']}, FDR {r['fdr_method']} q {r['fdr_q']}",
        f"stocks in the matrix {r['stocks']} of {r['members']} members on that day",
        f"Marchenko-Pastur lambda+ {num(r['edge'])}, signals above it {r['signals']},"
        f" largest eigenvalues {[round(e, 2) for e in r['eigenvalues'][:5]]}",
        f"clusters {len(r['clusters'])}: "
        + "; ".join(
            f"#{c['id'] + 1} {c['size']} stocks, mean rho {num(c['mean_rho'])},"
            f" {', '.join(s['sector'] for s in c['sectors'][:2])}"
            for c in r["clusters"][:8]
        ),
        f"breaks by state {states}",
        f"days inside their own range {num(None if coverage is None else 100 * coverage)}%"
        " (expected near 95%)",
        "left out: " + "; ".join(f"{x['count']} {x['reason']}" for x in r["left_out"]),
    ]


def ranking(lines: list[str]) -> None:
    lines.append("== Ranking")
    job = call("POST", "/ranking/run")
    if not wait(job, lines, "Ranking", "/ranking/jobs"):
        return
    r = call("GET", f"/ranking/jobs/{job['id']}")
    lines += [
        f"as of {r['as_of']}; tests from {r['first_day']}, horizons {r['horizons']}, board on"
        f" {r['horizon']}, FDR {r['fdr_method']} q {r['fdr_q']}, cost {r['cost_bps']} bp a side",
        f"stocks {r['stocks']}, members on that day {r['members']}, past {r['past']}, missing"
        f" {r['missing']}",
        f"survivorship: {r['survivorship']}",
        "left out: " + "; ".join(f"{x['count']} {x['reason']}" for x in r["left_out"]),
        "composite (the gate):",
        *(
            f"  h {t['h']}: IC {num(t['ic'], 3)}, NW t {num(t['t'])}, p {num(t['p'], 3)},"
            f" q {num(t['q'], 3)}, days {t['days']}, passed {t['passed']}"
            for t in r["composite"]
        ),
        f"gate passed at the board's horizon: {r['gate']}",
        "each feature alone (information):",
        *(
            f"  {t['feature']} h {t['h']}: IC {num(t['ic'], 3)}, t {num(t['t'])},"
            f" q {num(t['q'], 3)}, passed {t['passed']}"
            for t in r["tests"]
        ),
        f"candidates {r['candidates']}, board rows {len(r['board'])}, skipped {len(r['skipped'])}",
        f"board note: {r['board_note']}",
        *(
            f"  {b['rank']}. {b['symbol']} p {num(b['p'])} E[R] {num(b['e_r'])}"
            for b in r["board"][:10]
        ),
    ]


def main() -> int:
    lines: list[str] = []
    try:
        universe(lines)
        relations(lines)
        ranking(lines)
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
