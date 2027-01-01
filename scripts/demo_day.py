"""The demo day (OP3, ADR 0210): the demo steps that need your real data, checked through the app.

Run on your machine while ChartLab runs (the desktop shortcut or ``scripts/dev``), with
``scripts/demo-day``, or from ``backend/``::

    uv run python ../scripts/demo_day.py

Each check names its steps of ``HANDOFF.md`` and asks the app's own API at
``http://127.0.0.1:8000/api`` (no other host; the app's **Run the demo day** gives the address it
listens on, ``--api``, and where to write, ``--out``: DC1, ADR 0276); it prints PASS, FAIL or SKIP
(nothing of yours to check yet, and how to make it checkable; or, on an app that runs on test data,
what that data does not have) with a short reason. The report is saved to ``data/demo-day.txt``
(not in git) after each check, to paste into a Claude session: a reason holds counts, dates, the
universe's symbols, market prices and ratios, never an amount of yours, a holding or a key; the
checks of the ledger and the paper accounts say only a fixed phrase. Nothing of yours is written:
GETs, and POSTs that compute and keep nothing (the Odds, an indicator, the Planner skill's plan, a
mortgage repaid early, a tracked plan from today); as in the app, a read may download bars into
``bars.db``, and Track record may start its models' record walk, kept as when you open the tab.
``POST /setup-history`` is never sent: a Run counts a trial.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import re
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from urllib.parse import quote

from app.display import fmt
from app.models.calc import DEFAULT_CALC
from app.tools.catalog import NotRunningError, Send
from app.tools.http import BASE, NOT_RUNNING, TIMED_OUT, sender

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "data" / "demo-day.txt"

DAY_S = 86_400
#: A daily backup's name (not one taken before an upgrade, ``app-v1-to-v2-...``).
BACKUP_NAME = re.compile(r"^(app|bars)-\d{8}T\d{6}Z\.db$")
#: The committed research universe (QB4): its file's date, Settings > Quant's default first
#: year, and its members then (all, today's, past).
MEMBERSHIP_AS_OF, RESEARCH_SINCE, MEMBERS = "2026-08-18", "2016-01-01", (745, 503, 242)
SECTORS = 11
#: How far the breaks' measured coverage may sit from the one aimed at ("close to 95%").
COVERAGE_SLACK = 0.05
TOLERANCE = 1e-9
AGORA = 0.01
#: A screen of the portfolio asked again: its first answer took more with a few symbols (DH2).
AGAIN_S = 2.0
#: DEF6's commit (ADR 0131): a research saved before it has no "computed with" line.
DEF6 = "2026-12-07T10:13:05Z"
TASE_STOCK = "LUMI.TA"
PLAN_MOVE, PLAN_BARS = 0.05, 10
BENCHMARKED = ("beta_vs", "corr_vs", "rel_strength")
ROTATED = "XLK"
NO_BENCHMARK = ("SPY", "TEVA.TA", "BTC-USD")
#: The days of values an indicator check asks for (its start; the values are the full history's).
BENCHMARK_DAYS = 400
#: The Watch board's rows read in lanes (LK9), and the lanes an answer holds at most.
LANE_ROWS, MAX_LANES = 10, 12
#: The phase plane's grid, steps an axis (`app.analysis.plane.STEPS`).
PLANE_STEPS = 160
FUNDS_LIST = "Tel Aviv funds"
FUNDS = (
    "KSM-F74.TA",
    "HRL-F2.TA",
    "TCH-F1.TA",
    "TCH-F76.TA",
    "MTF-F23.TA",
    "HRL-F25.TA",
    "IBI-F65.TA",
    "MTF-F52.TA",
    "HRL-F4.TA",
    "MTF-F115.TA",
)
SHEKEL_FUND, BOND_FUNDS = "KSM-F74.TA", ("HRL-F4.TA", "MTF-F115.TA")
#: Shekels, wide enough for years of moves, a hundred times off either way (agorot) is outside.
SHEKEL_FUND_RANGE, BOND_FUND_RANGE = (100.0, 2000.0), (1.0, 20.0)
BOND_DECIMALS, SHARE_DECIMALS = 4, 2
BOND_FUND_NAME = "Harel Sal Tel-Bond 60"
FIRST_MONTHS = {"HRL-F4.TA": "2019-08", "MTF-F115.TA": "2023-02"}
#: Flat bars that repeat the close before, above which they are carried, not a quiet NAV.
CARRIED_SHARE = 0.02
#: AAPL's open days with no bar (about 0); TEVA.TA's before 2026 (about a fifth: no Sundays).
AAPL_GAP, TEVA_GAP = 0.005, (0.1, 0.3)
#: Oil closed below zero on 2020-04-20 and opened below zero the day after: ``validate_bars`` drops
#: both, and the MFI of the next day reads the bars ChartLab keeps.
OIL, BELOW_ZERO = "CL=F", ("2020-04-20", "2020-04-21")
MFI_DAY, MFI_VALUE = "2020-04-22", 36.31
MFI_SPAN = (1_585_699_200, 1_588_204_800)  # 2020-04-01 and 2020-04-30, UTC
FACTOR_STOCKS = ("AAPL", "MSFT", "JPM")
#: The dollar of the Bank of Israel and of Yahoo, a day or two between them, at most this apart.
RATES_APART = 0.05
#: Two returns of one formula on one symbol's bars.
SAME_RETURN = 1e-9
#: The leaderboard's profiles, and its ready list of diversified ETFs (BT1).
LEADERBOARDS, DIVERSIFIED = ("position", "long_term", "swing", "day"), 20
PLANNER = REPO / ".claude" / "skills" / "chartlab-planner" / "run.py"
#: A Market plan taxed every year, whose answer carries the model's assumptions (UT7); it starts
#: after the test data's first bar, so it runs there too.
PLAN = {
    "assets": [{"symbol": "SPY"}],
    "deposits": [{"date": "2021-03-01", "amount": 10_000}],
    "end": "2024-12-31",
    "taxes": {"timing": "yearly"},
}
#: An apartment against SPY, from the same day (CR2).
PAIR = {
    "x": {
        "home": {
            "start": "2021-03-01",
            "price": 2_000_000,
            "equity": 800_000,
            "tracks": [{"months": 240, "rate_pct": 4.5}],
            "rent": {"mode": "live", "monthly": 5_000},
        }
    },
    "y": {"market": {"assets": [{"symbol": "SPY"}]}},
    "end": "2024-12-01",
}
SKILL_TIMEOUT_S, SKILL_DOWN = 300, 3
#: ^SP500TR's display name, Returns by period's benchmark when none is asked for.
DEFAULT_BENCHMARK = "SPXTR"
ELBIT_HEBREW = "\u05d0\u05dc\u05d1\u05d9\u05d8"  # "Elbit" in Hebrew letters
ESLT_FROM = "2002"
#: The most of a share's bars the checks may drop.
SHARE_DROPPED = 0.02


class Fail(Exception):  # noqa: N818 - a check's verdict, not an error of the script
    """A check's FAIL, with its reason."""


class Skip(Exception):  # noqa: N818 - a check's verdict, not an error of the script
    """Nothing of yours to check yet: what is missing and how to make it checkable."""


class Api:
    """GET and POST on the app's API; an HTTP error is a FAIL with its status and title only."""

    def __init__(self, send: Send, base: str = BASE) -> None:
        self._send = send
        self.base = base

    def get(self, path: str) -> Any:  # noqa: ANN401 - JSON
        return self._call("GET", path, None)

    def post(self, path: str, body: dict[str, Any]) -> Any:  # noqa: ANN401 - JSON
        return self._call("POST", path, body)

    def answer(self, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
        """The status and the answer, an HTTP error included (a check that expects a refusal)."""
        return self._send(method, path, body)

    def _call(self, method: str, path: str, body: dict[str, Any] | None) -> Any:  # noqa: ANN401
        status, answer = self.answer(method, path, body)
        if status >= 400:  # noqa: PLR2004 - HTTP's error range
            title = (
                cast("dict[str, Any]", answer).get("title", "") if isinstance(answer, dict) else ""
            )
            raise Fail(f"{method} {path.split('?', maxsplit=1)[0]}: HTTP {status} {title}".rstrip())
        return answer


@dataclass(frozen=True)
class Check:
    """One check: ``steps`` as HANDOFF numbers them (``"1558 [XY17]"``); ``run`` returns the reason
    of a PASS or raises :class:`Fail` or :class:`Skip`."""

    steps: str
    title: str
    run: Callable[[Api], str]


def need(ok: bool, reason: str) -> None:
    """A FAIL with ``reason`` unless ``ok``."""
    if not ok:
        raise Fail(reason)


def need_data(api: Api, ok: bool, reason: str) -> None:
    """:func:`need` for what every real app has and the test data may not (a symbol, a date): on an
    app that runs on test data, a SKIP. Put what that data can answer before it, and a wrong value
    in a ``need`` of its own.

    Yours is offline too with Settings > Market data > Offline; only the test universe has no QQQ.
    """
    if not ok and api.get("/health")["offline"]:
        known = {s["symbol"] for s in api.get("/symbols")}
        if "QQQ" not in known:
            raise Skip(f"{reason} (this app runs on test data)")
    need(ok, reason)


def q(value: str) -> str:
    """A query value."""
    return quote(value, safe="")


def private(api: Api, path: str, what: str) -> Any:  # noqa: ANN401 - JSON
    """A read whose path or answer may hold something of yours (the ledger, the paper accounts, a
    research's name, a symbol you added): a failure is ``what`` and its status only."""
    status, answer = api.answer("GET", path)
    if status >= 400 and "No Bank of Israel dollar rate" in str(answer):  # noqa: PLR2004
        raise Skip("no Bank of Israel dollar rate here yet: Settings > Market data, then again")
    need(status < 400, f"{what}: HTTP {status}")  # noqa: PLR2004 - HTTP's error range
    return answer


def _running(api: Api) -> list[Any]:
    """The paper accounts that have run a session and are not retired."""
    accounts = private(api, "/accounts", "the paper accounts")
    ran = [a for a in accounts if a["cursor"] is not None and a["status"] != "retired"]
    if not ran:
        raise Skip(
            "no paper account has run a session yet: start one in Agents > Accounts, then run "
            "this after its first session"
        )
    return ran


def _quant(api: Api) -> Any:  # noqa: ANN401 - JSON
    return api.get("/settings")["settings"]["quant"]


def _relations(api: Api) -> tuple[Any, bool]:
    """The stored Relations run and whether Settings > Quant changed since."""
    lab = api.get("/relations")
    if lab["result"] is None:
        raise Skip(
            "no Relations run yet: Sectors > Relations > Recompute, or wait for its run after "
            "the next close"
        )
    return lab["result"], lab["stale"]


def _ranking(api: Api) -> Any:  # noqa: ANN401 - JSON
    """The newest Ranking run, not marked changed since."""
    board = api.get("/ranking")
    if board["result"] is None:
        raise Skip(
            "no Ranking run yet: Agents > Ranking > Recompute, or wait for its run after the "
            "next close"
        )
    if board["stale"]:
        raise Skip(
            "the stored Ranking run is marked changed since this run: Recompute in Agents > "
            "Ranking, then run this again"
        )
    return board["result"]


# --------------------------------------------------------------------------- the checks


def _backups(api: Api) -> str:
    found = api.get("/backups")
    daily = [b for b in found["backups"] if BACKUP_NAME.match(b["name"])]
    apps = [b for b in daily if b["kind"] == "app"]
    bars = [b for b in daily if b["kind"] == "bars"]
    # Not the warning's text: it may name a folder of yours.
    need(found["warning"] is None, "Settings > Data shows a backup warning: read it there")
    need_data(
        api,
        bool(apps),
        "no app-<time>Z.db in data/backups (the first is made a minute after start)",
    )
    need_data(
        api,
        bool(bars),
        "no bars-<time>Z.db in data/backups (bars.db is backed up weekly, or as Settings > "
        "Storage sets)",
    )
    newest = datetime.fromtimestamp(max(b["time"] for b in apps), UTC)
    return (
        f"{len(apps)} app.db and {len(bars)} bars.db backups; the newest of app.db "
        f"{newest:%Y-%m-%d %H:%M} UTC"
    )


def _second_copies(api: Api) -> str:
    """The second folder's copies are encrypted, none left as it was (a folder's name is not said)."""
    found = api.get("/backups")
    if found["mirror"] is None:
        raise Skip("no second backup folder: Settings > Storage")
    if not found["encrypts"]:
        raise Skip("no BACKUP_PASSWORD yet: run scripts/backup-password, then restart ChartLab")
    need(
        found["plain"] == 0,
        f"{found['plain']} older copies are not encrypted: Settings > Storage, Encrypt the old copies",
    )
    return "the second folder's copies are encrypted, none is left plain"


def _tel_aviv_closed(api: Api) -> str:
    """Tel Aviv traded on none of the days the calendar says it was closed, since its week runs
    Monday to Friday; and the US releases are known past today."""
    now = str(datetime.now(UTC).date())
    asked = f"start=2026-01-05&end={now}&symbols={q(TASE_STOCK)}&kinds=holiday&kinds=us_macro"
    found = api.get(f"/calendar?{asked}")
    until = found["known"]["us_macro"]["end"]
    need_data(api, until > now, f"the US releases are known only up to {until}: renew their file")
    status, got = api.answer("GET", f"/bars?symbol={q(TASE_STOCK)}&interval=1D&limit=50000")
    traded = {str(b["time"]) for b in got["bars"] if b["volume"] > 0} if status < 400 else set()  # noqa: PLR2004
    if not traded:
        raise Skip(f"no daily bars of {TASE_STOCK} here; US releases known up to {until}")
    closed = {e["date"] for e in found["events"] if e["source"] == "tase"}
    past = {d for d in closed if d <= max(traded)}
    need(bool(past), "the calendar has no holiday of Tel Aviv")
    wrong = sorted(past & traded)
    need(not wrong, f"{TASE_STOCK} traded on {', '.join(wrong)}, which the calendar has as closed")
    return f"no trade on {len(past)} holidays of Tel Aviv; US releases known up to {until}"


def _risk_card(api: Api) -> str:
    for account in _running(api):
        risk = private(api, f"/accounts/{q(account['id'])}", "a paper account")["risk"]
        if risk is None:
            continue
        need(
            risk["exposure_pct"] >= 0
            and risk["drawdown_pct"] <= 0
            and risk["largest_pct"] <= risk["exposure_pct"] + TOLERANCE
            and (risk["largest_symbol"] is None) == (risk["positions"] == 0)
            and isinstance(risk["blocked"], dict)
            and isinstance(risk["trimmed"], dict),
            "the Risk card's measures do not agree (exposure, largest symbol or drawdown)",
        )
        return (
            "a running account shows its Risk card: the exposure, the largest symbol, the "
            "positions, the day, the drawdown and what a limit blocked or trimmed"
        )
    raise Fail("no running account has its limits (its risk is null): one started before AG4?")


def _band(api: Api) -> str:
    for account in _running(api):
        band = private(api, f"/agents/{q(account['id'])}/evaluation", "Track record")["band"]
        if band["status"] == "computing":
            raise Skip(
                "a model's record is being walked again (the band follows in a minute or two): "
                "run this again"
            )
        if band["status"] == "none":
            raise Skip("a running account's record has fewer than two returns yet: run this later")
        need(band["status"] == "ready", "a running account's Track record has no band")
        need(bool(band["p50"]), "a running account's band has no points")
    return "every running account's Track record has its band: its models' records were walked"


def _compare(api: Api) -> str:
    for account in _running(api):
        base = f"/agents/{q(account['id'])}/evaluation"
        for other in private(api, base, "Track record")["candidates"]:
            c = private(api, f"{base}?compare={q(other['id'])}", "Compare with")["compare"]
            if c is None or c["note"] is not None or not c["enough"]["ok"]:
                continue
            need(
                all(c[k] is not None for k in ("mine", "theirs", "mine_sharpe", "theirs_sharpe")),
                "Compare with: a return or a Sharpe is missing over enough common sessions",
            )
            need(c["psr"] is not None, "Compare with: no PSR of the difference")
            return (
                "two forward records compared over the sessions both have: each one's return "
                "and Sharpe, and the PSR of the difference"
            )
    raise Skip(
        "no two forward records share the sessions a comparison needs yet (60): run this again "
        "later"
    )


def _tase_intraday_odds(api: Api) -> str:
    def plan(interval: str, at: int, close: float) -> dict[str, Any]:
        return {
            "symbol": TASE_STOCK,
            "interval": interval,
            "time": at,
            "entry": close,
            "target": close * (1 + PLAN_MOVE),
            "stop": close * (1 - PLAN_MOVE),
            "h": PLAN_BARS,
        }

    status, bars = api.answer("GET", f"/bars?symbol={q(TASE_STOCK)}&interval=1h&limit=1")
    hour: list[Any] = bars["bars"] if status == 200 else []  # noqa: PLR2004 - HTTP OK
    if not hour:
        raise Skip(
            f"no 1h bars of {TASE_STOCK} here (HTTP {status}): open its 1h chart once, then run "
            "this again"
        )
    status, refused = api.answer(
        "POST", "/odds", plan("1h", int(hour[-1]["time"]), hour[-1]["close"])
    )
    detail = (
        str(cast("dict[str, Any]", refused).get("detail", "")) if isinstance(refused, dict) else ""
    )
    need(
        status == 422 and "use daily bars" in detail,  # noqa: PLR2004 - the refusal's status
        f"Odds on {TASE_STOCK} 1h: HTTP {status}, expected 422 '... use daily bars'",
    )
    days = api.get(f"/bars?symbol={q(TASE_STOCK)}&interval=1D&limit=1")["bars"]
    need(bool(days), f"no daily bars of {TASE_STOCK}")
    day = days[-1]
    end = int(datetime.fromisoformat(day["time"]).replace(tzinfo=UTC).timestamp()) + DAY_S - 1
    api.post("/odds", plan("1D", end, day["close"]))
    return (
        f"Odds on {TASE_STOCK} refuses 1h ('... use daily bars') and runs on 1D (History's Run "
        "is not sent: it counts a trial)"
    )


def _saved_settings(api: Api) -> str:
    revision = api.get("/settings")["revision"]
    old = [r["name"] for r in api.get("/research") if r["updated_at"] < DEF6]
    default = DEFAULT_CALC.model_dump(mode="json")
    for name in old:
        saved = private(api, f"/research/{q(name)}", "a research saved before DEF6")
        calc = saved["research"]["result"].get("calc")
        need(
            calc is None or calc == default,
            "a research saved before DEF6 opens with a 'computed with' line",
        )
    need_data(api, revision > 0, "Settings were never saved: nothing you changed is in app.db yet")
    return (
        f"Settings saved in app.db (revision {revision}); {len(old)} research runs saved before "
        "DEF6 open with no 'computed with' line"
    )


def _universe_facts(api: Api) -> str:
    u = api.get("/research-universe")
    members, current, past = u["members"], u["current"], u["past"]
    need(current + past == members, f"{members} members, but {current} today and {past} past")
    need(
        sum(s["members"] for s in u["sectors"]) + u["unknown_sector"] == members,
        "the sectors' rows and 'Past members, or no sector' do not add up to the members",
    )
    sectors = len(u["sectors"])
    wrong = f"{sectors} sectors, expected {SECTORS}"
    need(sectors <= SECTORS, wrong)
    need_data(api, sectors == SECTORS, wrong)
    if (u["as_of"], u["since"]) == (MEMBERSHIP_AS_OF, RESEARCH_SINCE):
        need(
            (members, current, past) == MEMBERS,
            f"{members} members ({current} today, {past} past), expected 745 (503, 242) for the "
            "file as of 2026-08-18 since 2016",
        )
    load = "Load pressed (its bars are kept current)" if u["loading"] else "Load not pressed yet"
    return (
        f"{members} members ({current} today, {past} past) since {u['since']}, the membership "
        f"file as of {u['as_of']}; {sectors} sectors and {u['unknown_sector']} past or "
        f"no sector; ETFs {u['etfs_loaded']} of {u['etfs']}; {load}, {u['loaded']} members with "
        "daily bars"
    )


def _universe_loaded(api: Api) -> str:
    u = api.get("/research-universe")
    if not u["loading"]:
        raise Skip(
            "Load was not pressed: Sectors > Universe > Load (an hour or more), then run this again"
        )
    if u["queued"]:
        raise Skip(f"the load is running ({u['queued']} members queued): run this when it ends")
    rows = u["missing_members"]
    need(len(rows) == u["missing"], f"{u['missing']} missing, but {len(rows)} rows listed")
    need(all(str(m["reason"]).strip() for m in rows), "a missing member has no reason")
    share = u["past_missing_share"]
    need(share is not None, "no share of past members missing, though nothing is queued")
    return (
        f"loaded {u['loaded']} of {u['members']} ({u['from_alpaca']} from Alpaca); {u['missing']} "
        f"missing, each with its reason; {fmt(share, 'fraction')} of the {u['past']} past members "
        f"missing; {u['failing']} failing"
    )


def _relations_run(api: Api) -> str:
    r, stale = _relations(api)
    if stale:
        raise Skip(
            "the stored Relations run is marked changed since (Settings > Quant): it runs again "
            "by itself, or Recompute"
        )
    quant = _quant(api)
    need(
        r["window"] == quant["relations_window"],
        f"the matrix over {r['window']} days, Settings > Quant has {quant['relations_window']}",
    )
    need(
        r["fdr_method"] == quant["fdr_method"] and math.isclose(r["fdr_q"], quant["fdr_q"]),
        f"Breaks with {r['fdr_method'].upper()} q ≤ {fmt(r['fdr_q'], 'stat')}, Settings > Quant "
        f"has {quant['fdr_method'].upper()} q ≤ {fmt(quant['fdr_q'], 'stat')}",
    )
    need(math.isclose(r["coverage"], quant["break_coverage"]), "Breaks' range is not Settings'")
    need(r["measured"] > 0, "no stock has a measured range yet (Coverage —)")
    measured = r["covered"] / r["measured"]
    need(
        abs(measured - r["coverage"]) <= COVERAGE_SLACK,
        f"Coverage {fmt(measured, 'fraction')}, aimed at {fmt(r['coverage'], 'fraction')}",
    )
    need(r["signals"] >= 1 and r["edge"] is not None, "no eigenvalue above λ+")
    need(all(x["reason"] for x in r["left_out"]), "a left-out row has no reason")
    u = api.get("/research-universe")
    share = u["past_missing_share"]
    survivorship = (
        "waits for the load"
        if share is None
        else f"{fmt(share, 'fraction')} of the {u['past']} past members missing"
    )
    left = "; ".join(f"{x['count']} {x['reason']}" for x in r["left_out"]) or "none"
    return (
        f"on the bars to {r['as_of']}: {r['stocks']} stocks, {r['members']} members (the file as "
        f"of {u['as_of']}); {r['window']} days, {r['signals']} eigenvalues above λ+; "
        f"{r['fdr_method'].upper()} q ≤ {fmt(r['fdr_q'], 'stat')}; coverage "
        f"{fmt(measured, 'fraction')} aimed at {fmt(r['coverage'], 'fraction')}; left out: "
        f"{left}; survivorship: {survivorship}"
    )


def _board(api: Api) -> str:
    r = _ranking(api)
    if not r["gate"]:
        raise Skip(
            f"the composite did not pass at {r['horizon']} days on the newest run, so there is "
            "no board (the step's 'if')"
        )
    rows = r["board"]
    if not rows:
        raise Skip(f"the composite passed, but the board is empty: {r['board_note']}")
    need(bool(r["regime"]), "no regime source is listed")
    # Never the size or the check's losses: they follow your account in Settings.
    for b in rows:
        need(b["stop"] < b["entry"] < b["target"], f"{b['symbol']}: stop, entry, target unordered")
        p = b["p"]
        need(p is None or 0 <= p <= 1, f"{b['symbol']}: P(target first) outside 0 to 1")
        e, low, high = b["e_r"], b["e_r_low"], b["e_r_high"]
        need(None in (e, low, high) or low <= e <= high, f"{b['symbol']}: E[R] outside its range")
        need(
            b["units"] >= 0 and isinstance(b["check"]["passed"], bool),
            f"{b['symbol']}: no size or no PASS/BLOCK",
        )
    need(all(s["why"] for s in r["skipped"]), "a candidate not on the board has no reason")
    passed = sum(1 for b in rows if b["check"]["passed"])
    regime = ", ".join(f"{x['name']} kept on {x['kept']} of {x['scored']}" for x in r["regime"])
    return (
        f"{len(rows)} on the board ({passed} PASS, {len(rows) - passed} BLOCK), "
        f"{len(r['skipped'])} not on it, each with a reason; the regime as sources: {regime}"
    )


def _benchmarks(api: Api) -> str:
    start = int(time.time()) - BENCHMARK_DAYS * DAY_S

    def values(symbol: str, indicator: str, benchmark: str) -> list[float | None]:
        params = {"benchmark": benchmark}
        body = {"symbol": symbol, "id": indicator, "params": params, "start": start}
        outputs = api.post("/indicators/compute", body)["outputs"]
        return [v for series in outputs.values() for v in series]

    def same(a: list[float | None], b: list[float | None]) -> bool:
        return len(a) == len(b) and all(
            x == y if x is None or y is None else math.isclose(x, y, rel_tol=TOLERANCE)
            for x, y in zip(a, b, strict=True)
        )

    for indicator in BENCHMARKED:
        auto = values("AAPL", indicator, "auto")
        need(any(v is not None for v in auto), f"{indicator} on AAPL with Auto: no line")
        need(same(auto, values("AAPL", indicator, "XLK")), f"{indicator} on AAPL: Auto is not XLK")
        spy = values("AAPL", indicator, "SPY")
        need(any(v is not None for v in spy), f"{indicator} on AAPL with SPY: no line")
        need(not same(auto, spy), f"{indicator} on AAPL: Benchmark SPY changes nothing")
        for symbol in NO_BENCHMARK:
            need(
                all(v is None for v in values(symbol, indicator, "auto")),
                f"{indicator} on {symbol} with Auto: a line, expected none",
            )
    return (
        "Rolling Beta, Correlation and Relative Strength on AAPL: Auto is XLK, and SPY changes "
        f"them; no line on {', '.join(NO_BENCHMARK)} with Auto"
    )


def _spreads(api: Api) -> str:
    r = _ranking(api)
    signs = {f["id"]: f["sign"] for f in r["features"]}

    def spread(test: Any, sign: int) -> tuple[float, float] | None:  # noqa: ANN401 - JSON
        """The top quantile over the bottom in the direction set before (``rankingSpread.ts``):
        gross, and net of each group's cost."""
        g, n = test["gross"], test["net"]
        if not g or not n or None in (g[0], g[-1], n[0], n[-1]):
            return None
        glo, ghi, nlo, nhi = g[0], g[-1], n[0], n[-1]
        gross = glo - ghi if sign < 0 else ghi - glo
        return gross, gross - (ghi - nhi) - (glo - nlo)

    tests = [(t, 1) for t in r["composite"]] + [(t, signs.get(t["feature"], 1)) for t in r["tests"]]
    measured = [(t, s) for t, sign in tests if (s := spread(t, sign)) is not None]
    if not measured:
        raise Skip("no test has its quantiles on the newest run (days 0): the spreads are empty")
    for t, (gross, net) in measured:
        need(
            net < gross if r["cost_bps"] > 0 else net <= gross,
            f"{t['feature']} at {t['h']} days: Spread, net {fmt(net, 'fraction')} is not below "
            f"gross {fmt(gross, 'fraction')}",
        )
    t, (gross, net) = measured[0]
    return (
        f"{len(measured)} tests, Spread, net below gross in each (e.g. {t['feature']} at "
        f"{t['h']} days: gross {fmt(gross, 'fraction')}, net {fmt(net, 'fraction')})"
    )


def _research_only_factors(api: Api) -> str:
    r, _ = _relations(api)
    trading = {s["symbol"] for s in api.get("/symbols")}
    only = [b["symbol"] for b in r["breaks"] if b["symbol"] not in trading]
    if not only:
        raise Skip("the breaks table has no stock of the research universe only")
    symbol = only[0]
    status, card = api.answer("GET", f"/relations/factors?symbol={q(symbol)}")
    need(status != 404, f"{symbol}'s factors card: 404 (its research member is not resolved)")  # noqa: PLR2004
    need(status == 200, f"{symbol}'s factors card: HTTP {status}")  # noqa: PLR2004
    need(card["subject"] == symbol, f"{symbol}'s factors card is {card['subject']}'s")
    return (
        f"{symbol}, in the research universe only, opens its factors card ({len(card['rows'])} "
        "rows); the re-read after a close is the unit tests'"
    )


def _later_half(api: Api) -> str:
    r = _ranking(api)
    rows = r["board"]
    if not rows:
        raise Skip("no board on the newest run (no composite pass, or no odds): nothing to read")
    plays = [b["labelled"] for b in rows]
    need(min(plays) > 0, "a candidate is judged on no past plays")
    not_yet = sum(1 for b in rows if b["beats_constant"] is None)
    return (
        f"the newest run is not marked changed: {len(rows)} candidates judged over the later "
        f"{min(plays)} to {max(plays)} past plays, {not_yet} not yet shown to beat (the half "
        "before is not in the API)"
    )


def _funds_watchlist(api: Api) -> str:
    lists = api.get("/watchlists")["watchlists"]
    funds = next((w for w in lists if w["name"] == FUNDS_LIST), None)
    if funds is None:
        raise Skip(f"no watchlist '{FUNDS_LIST}': it is saved once at start, and one deleted stays")
    held = set(_held(funds))
    missing = sorted(set(FUNDS) - held)
    need_data(api, not missing, f"{FUNDS_LIST} has no {', '.join(missing)}")
    # Not the symbols you added: a count only.
    added = f" and {len(held) - len(FUNDS)} you added" if len(held) > len(FUNDS) else ""
    decimals = {s["symbol"]: s["decimals"] for s in api.get("/symbols")}
    need(
        all(decimals.get(s) == BOND_DECIMALS for s in BOND_FUNDS),
        f"the bond funds do not show {BOND_DECIMALS} decimals",
    )
    asked = ",".join((SHEKEL_FUND, *BOND_FUNDS))
    last = {x["symbol"]: x["last"] for x in api.get(f"/quotes?symbols={q(asked)}")}
    need(
        all(last.get(s) is not None for s in asked.split(",")),
        "a fund has no quote yet (its bars are downloading): run this again in a minute",
    )
    price = last[SHEKEL_FUND]
    low, high = SHEKEL_FUND_RANGE
    need(low <= price <= high, f"{SHEKEL_FUND} at {fmt(price, 'number')}: not in shekels?")
    low, high = BOND_FUND_RANGE
    need(all(low <= last[s] <= high for s in BOND_FUNDS), "a bond fund is not around 4 shekels")
    bonds = ", ".join(f"{s} {fmt(last[s], 'price', decimals=BOND_DECIMALS)}" for s in BOND_FUNDS)
    return (
        f"{FUNDS_LIST}: the ten funds{added}; {SHEKEL_FUND} "
        f"{fmt(price, 'price', decimals=SHARE_DECIMALS)} and {bonds} shekels, the bond funds with "
        f"{BOND_DECIMALS} decimals"
    )


def _fund_bars(api: Api) -> str:
    names = {s["symbol"]: s["name"] for s in api.get("/symbols")}
    flat: list[str] = []
    need(names.get("HRL-F4.TA") == BOND_FUND_NAME, f"HRL-F4.TA is not named {BOND_FUND_NAME}")
    for symbol, month in FIRST_MONTHS.items():
        bars = api.get(f"/bars?symbol={q(symbol)}&interval=1D&limit=50000")["bars"]
        need(bool(bars), f"{symbol}: no daily bars")
        first = str(bars[0]["time"])
        need(
            all(b["low"] <= b["open"] <= b["high"] and b["low"] <= b["close"] <= b["high"]
                for b in bars),
            f"{symbol}: a bar's open or close outside its high-low",
        )  # fmt: skip
        carried = sum(
            1
            for a, b in itertools.pairwise(bars)
            if b["volume"] == 0 and b["open"] == b["high"] == b["low"] == b["close"] == a["close"]
        )
        # A fund's NAV may truly stay put for a day; carried bars fill every quiet day.
        need(
            carried <= CARRIED_SHARE * len(bars),
            f"{symbol}: {carried} flat bars of {len(bars)} repeat the close before (carried)",
        )
        flat.append(f"{symbol} {carried}")
        need_data(api, first.startswith(month), f"{symbol} starts {first}, expected {month}")
    return (
        f"HRL-F4.TA ({BOND_FUND_NAME}) from {FIRST_MONTHS['HRL-F4.TA']}, MTF-F115.TA from "
        f"{FIRST_MONTHS['MTF-F115.TA']}: every open and close inside its bar's range; flat bars "
        f"that repeat the close before (a NAV that did not move): {', '.join(flat)}"
    )


def _unpriced_days(api: Api) -> str:
    def daily(symbol: str) -> tuple[int, int]:
        series = api.get(f"/data-quality?symbol={q(symbol)}")["series"]
        need(
            all(s["unpriced_days"] is None for s in series if s["series"] != "1D"),
            f"{symbol}: an intraday series has a count of days with no bar",
        )
        d = next((s for s in series if s["series"] == "1D"), None)
        if d is None or not d["open_days"]:  # Data quality counts the bars kept here only
            raise Skip(f"no daily bars of {symbol} kept here: open its daily chart, then run this")
        return d["unpriced_days"], d["open_days"]

    def text(symbol: str, days: tuple[int, int]) -> str:
        return f"{symbol} {fmt(days[0], 'count')} of {fmt(days[1], 'count')}"

    hrl, aapl, teva = daily("HRL-F4.TA"), daily("AAPL"), daily("TEVA.TA")
    need(hrl[0] > 0, "HRL-F4.TA: no open day without a bar")
    need(aapl[0] <= AAPL_GAP * aapl[1], f"{text('AAPL', aapl)} open days have no bar, expected 0")
    share = teva[0] / teva[1]
    wrong = (
        f"{text('TEVA.TA', teva)} open days have no bar ({fmt(share, 'fraction')}), expected about "
        "a fifth"
    )
    need(share <= TEVA_GAP[1], wrong)
    need_data(api, share >= TEVA_GAP[0], wrong)
    return (
        f"open days with no bar: {text('HRL-F4.TA', hrl)}, {text('AAPL', aapl)}, "
        f"{text('TEVA.TA', teva)} ({fmt(share, 'fraction')}); no count on the intraday series"
    )


def _mfi_negative_oil(api: Api) -> str:
    page = api.get("/learn/mfi")["markdown"]
    need("A price below zero" in page, "Learn > MFI has no 'A price below zero' line")
    known = {s["symbol"] for s in api.get("/symbols")}
    need_data(api, OIL in known, f"{OIL} is not in the universe")
    start, end = MFI_SPAN
    body = {"symbol": OIL, "id": "mfi", "params": {"length": 14}, "start": start, "end": end}
    out = api.post("/indicators/compute", body)
    need(
        not set(BELOW_ZERO) & set(out["time"]),
        f"{OIL} has a bar on {' or '.join(BELOW_ZERO)}: a price below zero is dropped",
    )
    need(MFI_DAY in out["time"], f"{OIL} has no bar on {MFI_DAY}")
    value = out["outputs"]["mfi"][out["time"].index(MFI_DAY)]
    need(
        value is not None and abs(value - MFI_VALUE) < 0.005,  # noqa: PLR2004 - two decimals
        f"MFI (14) on {OIL} {MFI_DAY}: {fmt(value, 'number')}, expected {MFI_VALUE}",
    )
    return (
        f"{OIL} has no bar on {' and '.join(BELOW_ZERO)} (a price below zero is dropped); MFI (14) "
        f"on {MFI_DAY}: {fmt(value, 'number')}; Learn > MFI > Limits has 'A price below zero'"
    )


def _old_volume_profiles(api: Api) -> str:
    old = new = 0
    for info in api.get("/symbols"):
        # A symbol you added may be one you hold: a failure does not name it.
        drawn = private(api, f"/drawings/{q(info['symbol'])}", "a symbol's drawings")
        for drawing in drawn["drawings"]:
            if drawing["type"] == "volume_profile":
                if drawing["props"].get("rows") is None:
                    old += 1
                else:
                    new += 1
    if not old:
        raise Skip("no volume profile drawn before DEF12 in your drawings: nothing old to check")
    return (
        f"{old} volume profiles drawn before DEF12 keep no rows of their own (they draw as they "
        f"did, with 24); {new} newer ones keep their own"
    )


def _factor_threshold(api: Api) -> str:
    t = _quant(api)["factor_t"]
    checked: list[str] = []
    for symbol in FACTOR_STOCKS:
        card = api.get(f"/relations/factors?symbol={q(symbol)}")
        need(
            math.isclose(card["significant"], t),
            f"{symbol}'s card reads |t| from {fmt(card['significant'], 'number')}, Settings > "
            f"Quant has {fmt(t, 'number')}",
        )
        past = {
            row["label"].lower()
            for row in card["rows"]
            if row["factor"] != "alpha" and row["t"] is not None and abs(row["t"]) >= t
        }
        text: str = card["sentence"]
        if " is mostly " in text:
            named = {text.split(" is mostly ", 1)[1].split(":", 1)[0]}
            consistent = named <= past
        elif " leans to " in text:
            named = set(
                text.split(" leans to ", 1)[1].split(", but they explain", 1)[0].split(", ")
            )
            consistent = named == past
        elif text.startswith("No factor is significant"):
            consistent = not past
        else:  # too few days, no gain, or alpha: no factor named
            continue
        need(consistent, f"{symbol}'s sentence does not name exactly the factors past |t| {t}")
        checked.append(symbol)
    if not checked:
        raise Skip("no stock's factor sentence names a factor (too few days, or no gain)")
    return (
        f"Significant factor from |t| {fmt(t, 'number')}: the sentences of {', '.join(checked)} "
        "name only the factors past it (the threshold is left as it is)"
    )


def _planner_assumptions(api: Api) -> str:
    if api.base != BASE:  # the skill would ask another app, or none
        raise Skip("the Planner's skill asks an app on port 8000 only, and this one is on another")
    done = subprocess.run(  # noqa: S603 - this interpreter and the repo's own skill
        [sys.executable, str(PLANNER), "market", "--body", json.dumps(PLAN)],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=SKILL_TIMEOUT_S,
        check=False,
    )
    if done.returncode == SKILL_DOWN:
        raise NotRunningError(NOT_RUNNING)
    # Not its output: a failure is the exit code only, and the plan to see why.
    need(
        done.returncode == 0,
        f"the skill exited {done.returncode}: chartlab-planner's Market plan with the body "
        f"{json.dumps(PLAN)} says why",
    )
    lines = done.stdout.splitlines()
    need("Assumptions:" in lines, "the skill printed no 'Assumptions:' line")
    need(
        "Warnings:" not in lines or lines.index("Warnings:") < lines.index("Assumptions:"),
        "the skill printed 'Assumptions:' before 'Warnings:'",
    )
    return "chartlab-planner's Market plan, taxed every year, prints 'Assumptions:' after Warnings"


def _tase_search(api: Api) -> str:
    def found(query: str) -> list[Any]:
        return api.get(f"/symbols/tase?query={q(query)}")

    elbit = {f["symbol"]: f for f in found("Elbit")}
    need(
        {"ESLT.TA", "ELRL.TA"} <= set(elbit),
        f"Elbit finds {', '.join(elbit) or 'nothing'}, expected ESLT.TA and ELRL.TA",
    )
    need(
        all(elbit[s]["type"] == "stock" for s in ("ESLT.TA", "ELRL.TA")),
        "ESLT.TA or ELRL.TA is not a Share",
    )
    need("Elbit" in elbit["ESLT.TA"]["name"], "ESLT.TA is not Elbit Systems")
    for query, what in (("1146356", "a security number"), (ELBIT_HEBREW, "Elbit in Hebrew")):
        hits = [f["symbol"] for f in found(query)]
        need(not hits, f"{what} finds {', '.join(hits)}, expected nothing")
    ta125 = {f["symbol"]: f for f in found("TA-125")}
    need_data(
        api,
        "KSM-F74.TA" in ta125 and ta125["KSM-F74.TA"]["known"] is True,
        "TA-125 does not show KSM-F74.TA as In the universe",
    )
    return (
        f"Elbit finds {', '.join(elbit)} (Shares, Tel Aviv only); a security number and Hebrew "
        "find nothing; TA-125 shows KSM-F74.TA In the universe"
    )


def _tase_preview(api: Api) -> str:
    eslt = api.get("/symbols/tase/ESLT.TA")
    need("Elbit" in eslt["info"]["name"], "ESLT.TA's card is not Elbit Systems")
    need(eslt["info"]["decimals"] == SHARE_DECIMALS, "ESLT.TA is not shown with 2 decimals")
    # Yahoo repeats one open on 44 days of 2005: a share loses a few bars, a bond fund most.
    need(
        eslt["dropped"] <= SHARE_DROPPED * eslt["bars"],
        f"ESLT.TA: {eslt['dropped']} bars dropped of {eslt['bars']} kept",
    )
    need_data(
        api, eslt["first"].startswith(ESLT_FROM), f"ESLT.TA's daily bars from {eslt['first']}"
    )
    need(0 < eslt["unpriced_days"] < eslt["open_days"], "ESLT.TA: no open day without a price")
    bond = api.get(f"/symbols/tase/{BOND_FUNDS[0]}")
    need(
        bond["info"]["decimals"] == BOND_DECIMALS,
        f"{BOND_FUNDS[0]} is not shown with {BOND_DECIMALS} decimals",
    )
    need(bond["dropped"] > 0, f"{BOND_FUNDS[0]}: no bar dropped (a fund's base price)")
    return (
        f"ESLT.TA ({eslt['info']['name']}): daily from {eslt['first']}, 2 decimals, "
        f"{fmt(eslt['unpriced_days'], 'count')} of {fmt(eslt['open_days'], 'count')} open days "
        f"with no price, {fmt(eslt['dropped'], 'count')} dropped; {BOND_FUNDS[0]}: {BOND_DECIMALS} "
        f"decimals, {fmt(bond['dropped'], 'count')} bars dropped"
    )


def _splits(api: Api) -> str:
    before = private(api, "/ledger/transactions", "the ledger")
    if not before:
        raise Skip("the ledger is empty: no holding to check splits for")
    splits = private(api, "/ledger/splits", "Check splits")
    recorded = {(t["account_id"], t["symbol"], t["day"]) for t in before if t["kind"] == "split"}
    need(
        all(
            p["ratio"] > 0
            and p["currency"]
            and (p["account_id"], p["symbol"], p["day"]) not in recorded
            for p in splits["proposals"]
        ),
        "a split to confirm has no ratio or currency, or is in the ledger already",
    )
    need(private(api, "/ledger/transactions", "the ledger") == before, "the ledger changed")
    warned = (
        "; Yahoo did not answer for a holding (its warning shown)" if splits["warnings"] else ""
    )
    return (
        "Check splits answers: each split to confirm has its ratio, day and currency and is not in "
        f"the ledger yet; nothing was written{warned}"
    )


def _ledger_returns(api: Api) -> str:
    def first(values: list[float | None]) -> float | None:
        return next((v for v in values if v is not None), None)

    def starts_at_one(values: list[float | None]) -> bool:
        v = first(values)
        return v is not None and math.isclose(v, 1.0, rel_tol=TOLERANCE)

    view = private(api, "/ledger/performance", "Returns by period")
    if not view["days"]:
        raise Skip("the ledger has no transactions: nothing to measure")
    names = [p["name"] for p in view["periods"]]
    need(
        "Since start" in names and set(names) <= {"Since start", "Year to date", "1 year"},
        "the periods are not Since start, Year to date and 1 year",
    )
    need(
        all(p["twr_yearly"] is None for p in view["periods"] if p["name"] != "Since start"),
        "a period of a year or less shows a yearly return",
    )
    # The first day's own return is in it: a buy's fee and its price against the close.
    paid = view["invested"][0]
    start = view["value"][0] / paid if paid > 0 else 1.0
    need(
        math.isclose(view["growth"][0], start, rel_tol=TOLERANCE),
        "the portfolio's growth does not start at 100 and its first day's return",
    )
    none = private(api, "/ledger/performance?benchmark=", "Returns by period")
    need(
        none["benchmark"] is None and not none["benchmark_growth"],
        "an empty Benchmark still gives one",
    )
    spy = private(api, "/ledger/performance?benchmark=SPY", "Returns by period")
    need(
        spy["benchmark"] == "SPY" and starts_at_one(spy["benchmark_growth"]),
        "Benchmark SPY does not replace it",
    )
    wrong = f"the default benchmark is not {DEFAULT_BENCHMARK} from 100"
    need_data(api, view["benchmark"] is not None, wrong)
    need(view["benchmark"] == DEFAULT_BENCHMARK and starts_at_one(view["benchmark_growth"]), wrong)
    return (
        "Returns by period: Since start, Year to date and 1 year (a yearly return only over a "
        f"year); the portfolio from 100 and its first day's return, {DEFAULT_BENCHMARK} from 100; "
        "SPY replaces it, an empty field gives none"
    )


def _falls(api: Api) -> str:
    """The portfolio's falls are its growth's own, walked again here."""
    view = private(api, "/ledger/performance?benchmark=", "The Performance tab")
    if not view["days"]:
        raise Skip("the ledger has no transactions: nothing to measure")
    peak, deepest = 1.0, 0.0
    for g in view["growth"]:
        peak = max(peak, g)
        deepest = min(deepest, g / peak - 1.0)
    falls = view["falls"]
    said = falls[0]["depth"] if falls else 0.0
    need(math.isclose(said, deepest, abs_tol=TOLERANCE), "the deepest fall is not the growth's")
    now = view["growth"][-1] / peak - 1.0
    need(math.isclose(view["below_peak"], now, abs_tol=TOLERANCE), "the last day's fall is not")
    order = [f["depth"] for f in falls]
    need(order == sorted(order) and len(order) <= 5, "not the five deepest, deepest first")  # noqa: PLR2004 - the table's rows
    return f"{len(falls)} falls, the deepest the growth's own; the last day against its peak"


def _net_worth(api: Api) -> str:
    """Net worth's portfolio is Performance's on every day, and its other parts are the assets and
    the loans of its lists."""
    status, worth = api.answer("POST", "/ledger/net-worth", {})
    need(status < 400, f"Net worth: HTTP {status}")  # noqa: PLR2004 - HTTP's error range
    parts = {p["group"]: p["values"] for p in worth["parts"]}
    if not parts:
        raise Skip("no account, asset or loan has a value yet")
    view = private(api, "/ledger/performance?benchmark=", "The Performance tab")
    if view["days"]:
        same = worth["days"] == view["days"] and all(
            math.isclose(a, b, rel_tol=TOLERANCE, abs_tol=TOLERANCE)
            for a, b in zip(parts["portfolio"], view["value"], strict=True)
        )
        need(same, "the portfolio's part is not Performance's value")
    owned = sum(v[-1] for g, v in parts.items() if g not in ("portfolio", "loans"))
    listed = sum(a["now"] for a in worth["assets"])
    need(math.isclose(owned, listed, abs_tol=1), "the assets' parts are not the assets")
    owed = parts.get("loans", [0.0])[-1]
    left = sum(n["now"] or 0.0 for n in worth["loans"])
    need(math.isclose(-owed, left, abs_tol=1), "the loans' part is not the loans")
    return "the portfolio's part is Performance's, and the assets and the loans add up to theirs"


def _allocation_days(api: Api) -> str:
    """In every dimension the allocation's last day is its table, and each day adds up to
    Performance's value."""
    table = private(api, "/ledger/allocation", "Allocation")["dimensions"]
    whole = private(api, "/ledger/performance?benchmark=", "The Performance tab")
    if not whole["days"]:
        raise Skip("the ledger has no transactions: nothing to allocate")
    for dimension, rows in table.items():
        got = private(api, f"/ledger/allocation/days?dimension={dimension}", "Allocation over time")
        groups = [*got["groups"], *([got["rest"]] if got["rest"] else [])]
        need(got["days"] == whole["days"], f"by {dimension}: not Performance's days")
        sums = [sum(day) for day in zip(*(g["values"] for g in groups), strict=True)]
        need(
            all(abs(a - b) <= 1 for a, b in zip(sums, whole["value"], strict=True)),
            f"by {dimension}: a day does not add up to Performance's value",
        )
        now = {r["name"]: r["value"] for r in rows}
        need(
            all(abs(g["values"][-1] - now.get(g["name"], 0.0)) <= 1 for g in got["groups"]),
            f"by {dimension}: the last day is not the table's",
        )
    return f"{len(table)} dimensions: every day is Performance's value, the last one the table's"


def _today_home(api: Api) -> str:
    """Today's cards say what the pages say: the market's next two weeks are the calendar's, and the
    chart ends at the value above it."""
    ahead = private(api, "/today", "Today")["upcoming"]
    start, end = ahead["start"], ahead["end"]
    days = [e["date"] for e in ahead["events"]]
    need(days == sorted(days) and all(start <= d <= end for d in days), "a day is out of place")

    def market(events: list[dict[str, Any]]) -> list[tuple[str, str]]:
        return [(e["date"], e["source"]) for e in events if e["symbol"] is None]

    page = api.get(f"/calendar?start={start}&end={end}")["events"]
    need(market(ahead["events"]) == market(page), "the market's days are not the calendar's")
    now = private(api, "/ledger/overview", "The portfolio's value")
    if not now["accounts"]:
        raise Skip("the ledger has no account; the market's two weeks are the calendar's")
    whole = private(api, "/ledger/performance?benchmark=", "The Performance tab")
    # The value counts a transaction typed ahead, as Performance's last day; the card's chart stops
    # at today and says so.
    if whole["value"]:
        need(
            abs(whole["value"][-1] - now["total"]["value"]) <= 1, "the chart ends at another value"
        )
    return "the market's two weeks are the calendar's, and the chart ends at the portfolio's value"


def _services(api: Api) -> str:
    """The Status page (DH8): every background service works, waits or is off."""
    status = api.get("/status")
    by: dict[str, list[str]] = {}
    for service in status["services"]:
        by.setdefault(service["state"], []).append(service["name"])
    bad = [*by.get("failed", []), *by.get("late", [])]
    need(not bad, f"{', '.join(bad)}: not working or late; the Status page says what to do")
    need(api.get("/health")["attention"] == 0, "the top bar's dot does not agree with the page")
    counts = {k: len(by.get(k, [])) for k in ("working", "waiting", "off")}
    return "of the background services " + ", ".join(f"{n} {k}" for k, n in counts.items())


def _month_report(api: Api) -> str:
    """The monthly report (DH8) of the last month on Performance is Performance's own."""
    whole = private(api, "/ledger/performance?benchmark=", "The Performance tab")
    days = whole["days"]
    if not days:
        raise Skip("the ledger has no transactions yet")
    today = str(datetime.now().astimezone().date())
    month = max(d for d in days if d <= today)[:7] if days[0] <= today else ""
    if not month:
        raise Skip("the ledger's first transaction has not come yet")
    report = private(api, f"/ledger/month?month={month}&benchmark=", "The monthly report")
    way = report["way"]
    at = days.index(report["end"])
    need(abs(way["value"] - whole["value"][at]) <= 1, "it ends at another value")
    need(way["start"] == report["value"][0], "it starts at another value than its chart")
    made = sum(line["total"] for line in report["lines"])
    need(abs(made - report["profit"]) <= 1, "its holdings do not add up to what it made")
    dates = [t["day"] for t in report["transactions"]]
    need(dates == sorted(dates), "its transactions are out of order")
    return "the month's report ends at Performance's value, and its holdings add up"


def _tax_years(api: Api) -> str:
    view = private(api, "/ledger/income", "Income & tax")
    if not view["securities"]:
        raise Skip("the ledger has traded nothing yet: no security to classify and no tax year")
    rules = view["losses"]
    planner = api.get("/settings")["settings"]["planner"]
    rate, rate_of_dividends = planner["gains_tax_pct"] / 100, planner["dividend_tax_pct"] / 100
    for y in view["years"]:
        need(y["taxable"] >= 0 and y["carried_out"] >= 0, f"{y['year']}: a negative amount")
        need(
            math.isclose(y["tax"], rate * y["taxable"], abs_tol=AGORA),
            f"{y['year']}: the tax is not the Gains tax rate of the taxable amount",
        )
        if rules["set_off"] and rules["carry"]:
            # Every shekel of the year's results and losses is taxed, set off or carried, once.
            kept = y["net"] + y["against_dividends"] - y["carried_in"]
            need(
                math.isclose(y["taxable"] - y["carried_out"], kept, abs_tol=AGORA),
                f"{y['year']}: the losses set off and carried do not add up",
            )
        # Foreign tax is left only where a loss was set against dividends, and never by the part.
        need(
            0 <= y["foreign_left"] <= rate_of_dividends * y["against_dividends"] + AGORA
            and not (rules["pro_rata_credit"] and y["foreign_left"]),
            f"{y['year']}: the foreign tax left does not fit the dividends a loss was set against",
        )
    waiting = any(not s["checked"] for s in view["securities"])
    return "the tax years add up, every loss set off or carried once; " + (
        "some securities are Not checked yet" if waiting else "every security is checked"
    )


def _if_sold(api: Api) -> str:
    """The value if sold today adds up, and one holding's tax is the simulator's own."""
    status, view = api.answer("GET", "/ledger/if-sold")
    if status == 422:  # noqa: PLR2004 - refused: no Bank of Israel dollar rate
        raise Skip("no Bank of Israel dollar rate here yet: Settings > Market data, then again")
    need(status < 400, f"The value if sold: HTTP {status}")  # noqa: PLR2004 - HTTP's error range
    if not view["holdings"]:
        raise Skip("the ledger holds nothing with a price today: nothing to sell")
    total = private(api, "/ledger/allocation", "Allocation")["total"]
    need(
        math.isclose(view["value"], total, abs_tol=AGORA),
        "the value before the tax is not Allocation's total",
    )
    left = view["value"] - view["fees"] - max(view["tax"], 0)
    need(
        math.isclose(view["after_tax"], left, abs_tol=AGORA),
        "the value if sold is not the value less the fees and the tax",
    )
    known = [h for h in view["holdings"] if h["tax"] is not None]
    if known:
        held = {
            (h["account_id"], h["symbol"]): h["units"]
            for h in private(api, "/ledger/holdings", "Holdings")["holdings"]
        }
        one = known[0]
        body = {k: one[k] for k in ("account_id", "symbol")}
        status, sale = api.answer(
            "POST", "/ledger/sale", {**body, "units": held[one["account_id"], one["symbol"]]}
        )
        need(status < 400, f"A simulated sale: HTTP {status}")  # noqa: PLR2004 - as above
        need(
            math.isclose(sale["now"]["tax"], one["tax"], abs_tol=AGORA),
            "a holding's Tax if sold is not the simulator's tax for all of it",
        )
    unknown = len(view["holdings"]) - len(known)
    return "the value if sold is Allocation's total less the fees and the tax; " + (
        f"{unknown} holdings with a lot of no shekel cost show no tax"
        if unknown
        else "a holding's tax is the simulator's"
    )


def _year_end(api: Api) -> str:
    """The year-end list adds up, and its first line's saving is the simulator's."""
    status, view = api.answer("POST", "/ledger/year-end", {"left_out": []})
    if status == 422:  # noqa: PLR2004 - refused: no Bank of Israel dollar rate
        raise Skip("no Bank of Israel dollar rate here yet: Settings > Market data, then again")
    need(status < 400, f"The year-end list: HTTP {status}")  # noqa: PLR2004 - HTTP's error range
    lines, together = view["lines"], view["together"]
    if not lines:
        if not view["nothing"]:
            raise Skip("no real holding is below its cost today: nothing to list")
        return "nothing would lower this year's tax; every holding that is down has its reason"
    need(
        math.isclose(together["used"] + together["left"], together["loss"], abs_tol=AGORA),
        "the loss used and the loss left are not the joint loss",
    )
    one = lines[0]
    status, sale = api.answer(
        "POST", "/ledger/sale", {k: one[k] for k in ("account_id", "symbol", "units")}
    )
    need(status < 400, f"A simulated sale: HTTP {status}")  # noqa: PLR2004 - as above
    need(
        math.isclose(-sale["now"]["tax"], one["saving"], abs_tol=AGORA),
        "a line's saving is not the simulator's for the whole holding",
    )
    marked = sum(1 for x in lines if x["at_risk"] > 0)
    return (
        f"{len(lines)} holdings would lower this year's tax, {marked} of them bought again near "
        f"today; {len(view['nothing'])} more are down with a reason; a line's saving is the "
        "simulator's"
    )


def _tax_year(api: Api) -> str:
    """The tax page (TX2): each year is the income page's, its parts make its tax, and this year's
    last days are in it."""
    page = private(api, "/ledger/tax-year", "The tax year")
    rows = {y["year"]: y for y in private(api, "/ledger/income", "Income & tax")["years"]}
    for year in page["years"]:
        one = private(api, f"/ledger/tax-year?year={year}", "The tax year")
        need(year not in rows or one["of"] == rows[year], f"{year} is not Tax by year's")
        parts = sum(b["tax"] for b in one["banks"]) + one["own"]["tax"] + one["between"]
        need(math.isclose(parts, one["due"], abs_tol=AGORA), f"{year}'s parts are not its tax")
        fact = private(api, f"/ledger/explain?number=year_tax&year={year}", "Its explanation")
        need(math.isclose(fact["value"], one["due"], abs_tol=AGORA), f"{year}: not as explained")
    days = [v["days"] for v in page["venues"] if v["days"] is not None]
    last = f"{page['year']}-12-31"
    need(
        all(max(d["safe"], d["safe_settles"], d["trade"]) <= last for d in days),
        "a last day to sell is not in the year",
    )
    bank = "not known: ask it, then Settings > Tax" if page["bank_year"] == "unknown" else "set"
    return (
        f"{len(page['years'])} tax years, each as in Tax by year, its parts making its tax; "
        f"{len(days)} last days to sell; the bank's answer: {bank}"
    )


def _now_or_wait(api: Api) -> str:
    """Now, or wait (TX3): each amount is the difference of its two sides, and the first line's
    tax is the simulator's, today and in January."""
    status, view = api.answer("POST", "/ledger/wait", {})
    if status == 422:  # noqa: PLR2004 - refused: no Bank of Israel dollar rate
        raise Skip("no Bank of Israel dollar rate here yet: Settings > Market data, then again")
    need(status < 400, f"Now, or wait: HTTP {status}")  # noqa: PLR2004 - HTTP's error range
    lines = view["lines"]
    if not lines:
        return "no day changes what a whole holding leaves by the smallest saving listed"
    for x in lines:
        for d in x["days"]:
            side = d["later"]
            left = side["gross"] - side["fee"] - side["tax"]
            need(math.isclose(side["stays"], left, abs_tol=AGORA), "what stays does not add up")
            now = x["now_refused"] if d["turn"] == "bought_back" else x["now"]["stays"]
            need(
                math.isclose(d["worth"], side["stays"] - now, abs_tol=AGORA),
                "what waiting is worth is not the difference of its two sides",
            )
    one = lines[0]
    body = {k: one[k] for k in ("account_id", "symbol", "units")}
    status, sale = api.answer("POST", "/ledger/sale", body)
    need(status < 400, f"A simulated sale: HTTP {status}")  # noqa: PLR2004 - as above
    sides = [(one["now"], sale["now"])]
    # Another income or an inflation typed for the later sale is not in the simulator's January.
    if view["next_income"] is None and view["inflation_pct"] == 0:
        sides += [(d["later"], sale["january"]) for d in one["days"] if d["turn"] == "year"]
    need(
        all(math.isclose(a["tax"], b["tax"], abs_tol=AGORA) for a, b in sides),
        "a line's tax is not the simulator's",
    )
    return (
        f"{len(lines)} holdings that waiting changes, each amount the difference of its sides; "
        "a line's tax is the simulator's"
    )


def _tax_papers(api: Api) -> str:
    """Form 1325's columns agree with each other in every row, and each half-year with its rows."""
    status, view = api.answer("GET", "/ledger/tax-papers")
    if status == 422:  # noqa: PLR2004 - refused: no Bank of Israel dollar rate
        raise Skip("no Bank of Israel dollar rate here yet: Settings > Market data, then again")
    need(status < 400, f"The tax papers: HTTP {status}")  # noqa: PLR2004 - HTTP's error range
    if not view["tables"]:
        raise Skip("no sale of this tax year is in an account with no Israeli tax withheld")
    rows = [r for t in view["tables"] for r in t["rows"]]
    known = [r for r in rows if r["gain"] is not None]
    for r in known:
        a, b, c, d = (r[k] for k in ("cost", "rise", "adjusted", "proceeds"))
        need(b >= 1 and math.isclose(a * b, c, abs_tol=AGORA), "a row's C is not A times B")
        need(
            math.isclose(max(d - c, 0.0), r["gain"], abs_tol=AGORA), "a row's gain is not D less C"
        )
        need(r["loss"] <= max(a - d, 0.0) + AGORA, "a loss is more than A less D")
    for h in view["halves"]:
        of = [t for t in view["tables"] if t["half"] == h["half"]]
        need(
            math.isclose(sum(t["gain"] for t in of), h["gains"], abs_tol=AGORA)
            and math.isclose(h["gains"] - h["used"], h["net"], abs_tol=AGORA)
            and math.isclose(h["net"] * view["rate_pct"] / 100, h["advance"], abs_tol=AGORA),
            f"half-year {h['half']} does not add up",
        )
    assumed = sum(1 for a in view["accounts"] if a["assumed"])
    return (
        f"{len(rows)} rows, {len(known)} of them with a known cost, each by the form's columns; "
        f"the half-years add up; {assumed} accounts are taken by their currency: check Fees & tax"
    )


def _guard(api: Api) -> str:
    """The Risk tab's rules agree with their numbers, the US assets with their lines, the idle
    cash with the Bank of Israel's rate."""
    status, risk = api.answer("GET", "/ledger/risk")
    if status == 422:  # noqa: PLR2004 - refused: no Bank of Israel dollar rate
        raise Skip("no Bank of Israel dollar rate here yet: Settings > Market data, then again")
    need(status < 400, f"The Risk tab: HTTP {status}")  # noqa: PLR2004 - HTTP's error range
    if not private(api, "/ledger/holdings", "Holdings")["holdings"]:
        raise Skip("the ledger holds no security: nothing to check")
    for c in risk["checks"]:
        above = c["value"] is not None and c["value"] > c["threshold"]
        need(c["fired"] == above, f"{c['rule']}: Above is not its number")
        need(c["again_below"] <= c["threshold"], f"{c['rule']}: armed again above its threshold")
    us, cash = risk["us_assets"], risk["idle_cash"]
    if us is not None:
        lines = sum(x["value"] for x in us["lines"])
        need(math.isclose(lines, us["total"], abs_tol=AGORA), "the US assets do not add up")
    if cash["rate"] is not None:
        need(
            math.isclose(cash["ils"] * cash["rate"], cash["earns"], abs_tol=AGORA),
            "the idle cash's year is not the shekels at the rate",
        )
    issues = private(api, "/ledger/health", "Ledger health")["issues"]
    unconfirmed = 0 if us is None else sum(1 for x in us["lines"] if not x["checked"])
    return (
        f"{sum(1 for c in risk['checks'] if c['fired'])} of {len(risk['checks'])} rules above, "
        f"{sum(1 for c in risk['checks'] if c['speaks'])} send a message; "
        f"last daily check: {risk['checked'] or 'not yet'}; {len(issues)} things to fix in the "
        f"ledger; {unconfirmed} US securities not confirmed"
    )


def _stress(api: Api) -> str:
    """The Stress tab's episodes and shock are the sums of their holdings, and the least hedge is
    no worse than none or all."""
    path = "/ledger/stress?spy_pct=-20"
    got = private(api, path, "The Stress tab")
    if not got["holdings"]:
        raise Skip("the ledger holds no security: nothing to check")
    if got["shock"] is None:
        raise Skip("too little history of SPY or no Bank of Israel dollar rate here yet")
    played = [e for e in got["episodes"] if e["played"] is not None]
    named: list[tuple[str, Any]] = [(e["id"], e["played"]) for e in played]
    for name, x in [*named, ("the shock", got["shock"])]:
        moved = sum(line["value"] * line["change"] for line in x["lines"])
        need(
            math.isclose(moved, x["change"] * x["covered"], abs_tol=AGORA),
            f"{name}: the holdings do not add up to the portfolio",
        )
    for e in played:
        low, change = e["played"]["low"], e["played"]["change"]
        need(low <= min(change, 0.0) + 1e-9, f"{e['id']}: its end is below its deepest fall")
    if (hedge := got["hedge"]) is not None:
        need(
            hedge["least"] <= min(hedge["none"], hedge["full"]) + 1e-9,
            "the least hedge moves more than none or all",
        )
    young = sum(1 for h in got["holdings"] if any(p["how"] is not None for p in h["parts"]))
    return (
        f"{len(played)} of {len(got['episodes'])} episodes computed, each the sum of its holdings; "
        f"{young} of {len(got['holdings'])} holdings lean on a stand-in; "
        f"{len(got['excluded'])} left out"
    )


def _tested_var(api: Api) -> str:
    """The Risk tab's tests count what they say, and the likeliest way to lose 20% loses it."""
    got = private(api, "/ledger/var", "The VaR on the past")
    if not got["today"]:
        raise Skip("too little history of what you hold, or no Bank of Israel dollar rate here yet")
    verdicts: list[str] = []
    for whose in ("today", "was"):
        for walked in got[whose]:
            for t in walked["tested"]:
                name = f"{whose}, a {walked['ahead']} ({t['method']})"
                need(
                    math.isclose(t["expected"], (1 - got["level"]) * t["periods"], rel_tol=1e-9),
                    f"{name}: the expected breaks are not the level's",
                )
                need(0 <= t["broken"] <= t["periods"], f"{name}: more breaks than periods")
                if t["verdict"] in ("low", "high"):
                    verdicts.append(f"{name} too {t['verdict']}: {t['broken']} of {t['periods']}")
    stress = private(api, "/ledger/stress", "The Stress tab")
    if (reverse := stress["reverse"]) is None:
        raise Skip(f"the VaR's tests agree; the reverse stress: {stress['reverse_note']}")
    lost = sum(line["value"] * line["change"] for line in reverse["lines"])
    need(
        math.isclose(lost, -reverse["loss"] * reverse["covered"], abs_tol=AGORA),
        "the likeliest scenario does not lose what was asked",
    )
    return (
        f"{len(got['today'])} lengths on today's holdings since {got['today'][0]['start']}, "
        f"{len(got['was'])} on the portfolio as it was; "
        f"{'; '.join(verdicts) or 'no VaR failed by its count'}; the reverse stress loses its 20%"
    )


def _asked_again(api: Api) -> str:
    """The portfolio's slowest screens answer the same when they are asked again, and soon."""
    slowest = 0.0
    for path, what in (
        ("/ledger/overview", "The Holdings tab"),
        ("/ledger/decisions", "The Decisions tab"),
        ("/ledger/var", "The VaR on the past"),
    ):
        before = private(api, path, what)
        if path == "/ledger/overview" and not before["accounts"]:
            raise Skip("the ledger has no account: nothing is computed")
        for _ in range(3):  # bars refreshed in between make another answer, rightly
            started = time.monotonic()
            again = private(api, path, what)
            took = time.monotonic() - started
            if again == before:
                break
            before = again
        else:
            raise Fail(f"{what}: another answer each time it is asked")
        need(took < AGAIN_S, f"{what}: {took:.1f} s when it is asked again")
        slowest = max(slowest, took)
    return f"three screens asked again say the same, the slowest in {slowest:.2f} s"


def _decisions(api: Api) -> str:
    """The Decisions tab's lines add up to the Performance tab's profit, its gaps to their sides."""
    got = private(api, "/ledger/decisions", "The Decisions tab")
    if not got["days"]:
        raise Skip("the ledger is empty: nothing to compare")
    periods = private(api, "/ledger/performance?benchmark=", "The Performance tab")["periods"]
    profit = next(p["profit"] for p in periods if p["name"] == "Since start")
    made = sum(c["total"] for c in got["contributions"])
    need(math.isclose(made, profit, abs_tol=AGORA), "the lines do not add up to the profit")
    if (same := got["to_index"]) is None:
        raise Skip("the lines add up to the profit; SPY has no price here from the first day")
    ahead = got["ahead_index"][-1]
    need(
        math.isclose(same["mine"] - same["theirs"], ahead, abs_tol=AGORA),
        "the chart does not end at the table's gap",
    )
    evidence = got["evidence_index"]
    told = (evidence["low"] or 0.0) > 0 or (evidence["high"] or 0.0) < 0
    need(evidence["told"] == told, "luck and the 95% range do not agree")
    return (
        f"{len(got['contributions'])} lines add up to the profit; {evidence['months']} full months "
        f"against SPY; {len(got['years'])} years, after tax "
        f"{'computed' if got['after_tax'] else 'not computed'}"
    )


def _value_way(api: Api) -> str:
    """The way of the money adds up to the value, its last step is Net worth's tax, and the days of
    the calendar add up to the profit."""
    got = private(api, "/ledger/decisions", "The Decisions tab")
    if (way := got["way"]) is None:
        raise Skip("the ledger is empty: no way to show")
    causes = ("prices", "dollar", "dividends", "interest", "fees", "tax")
    made = math.fsum(way[k] or 0.0 for k in causes)
    need(math.isclose(made, got["profit"], abs_tol=AGORA), "the causes do not make the profit")
    need(
        math.isclose(way["start"] + way["put_in"] + made, way["value"], abs_tol=AGORA),
        "the steps do not end at the value",
    )
    seen = private(api, "/ledger/performance?benchmark=", "The Performance tab")
    # Performance and Net worth count a row typed ahead too; Decisions ends today.
    today = seen["days"].index(got["days"][-1])
    need(
        math.isclose(seen["value"][today] - seen["invested"][today], got["profit"], abs_tol=AGORA),
        "the days do not add up to the profit",
    )
    sold = "the sale's tax not computed (no dollar rate)"
    if today + 1 < len(seen["days"]):
        sold = "the sale's tax not compared (a row typed ahead)"
    elif way["sale_tax"] is not None:
        tax = private(api, "/ledger/if-sold", "The value if sold")["tax"]
        need(math.isclose(-way["sale_tax"], max(tax, 0), abs_tol=AGORA), "not Net worth's tax")
        sold = "the last step is Net worth's tax"
    drawn = sum(abs(way[k] or 0.0) >= AGORA / 2 for k in causes)
    return f"{drawn} causes and {today + 1} days make the profit; {sold}"


def _a_day(api: Api) -> str:
    """The page of the day that moved the portfolio most: its square's amount, made by its causes,
    and nothing in Known later that is not later."""
    seen = private(api, "/ledger/performance?benchmark=", "The Performance tab")
    rows = [
        (day, value, invested)
        for day, value, invested in zip(seen["days"], seen["value"], seen["invested"], strict=True)
        if day <= datetime.now(UTC).date().isoformat()  # a row typed ahead has no page yet
    ]
    if not rows:
        raise Skip("the ledger is empty: no day to open")
    made = [
        (value - invested) - (before[1] - before[2])
        for (_, value, invested), before in zip(rows, [("", 0.0, 0.0), *rows], strict=False)
    ]
    at = max(range(len(made)), key=lambda i: abs(made[i]))
    day = rows[at][0]
    got = private(api, f"/ledger/day?day={day}", "The portfolio on a day")
    need(math.isclose(got["made"], made[at], abs_tol=AGORA), "the day is not its square's amount")
    total = math.fsum(c["amount"] for c in got["causes"])
    need(math.isclose(total, got["made"], abs_tol=AGORA), "the causes do not make the day")
    explained = got["made_of"]["value"]
    need(
        math.isclose(explained, made[at], abs_tol=AGORA), "the day's explanation is not its amount"
    )
    _steps(got["made_of"])
    page = private(api, f"/day?day={day}", "The page of a day")
    near = (page["previous"] or "") < day < (page["next"] or "9999")
    need(near, "the arrows do not go to a day before and a day after")
    need(all(x["day"] > day for x in page["later"]), "Known later holds something of the day")
    return (
        f"{len(got['causes'])} causes make the day that moved it most; {page['with_bar']} of "
        f"{page['watched']} symbols have a close of it; {len(page['later'])} known only later"
    )


def _a_symbol(api: Api) -> str:
    """The page of each symbol held finds it by the ledger's own spelling, and nothing on it is of
    another symbol."""
    held = {
        (h["chart_symbol"], h["symbol"])
        for h in private(api, "/ledger/holdings", "Holdings")["holdings"]
        if h["has_bars"]
    }
    if not held:
        raise Skip("the ledger holds no security that has bars")
    alerts = watched = fired = 0
    for symbol in sorted({charted for charted, _ in held}):
        page = private(api, f"/symbol-page?symbol={q(symbol)}", "The page of a symbol")
        spelled = {typed for charted, typed in held if charted == symbol}
        need(spelled <= set(page["names"]), "a holding is not found on its symbol's page")
        need(all(w["symbol"] == symbol for w in page["watched"]), "a watcher of another symbol")
        need(len(page["fired"]) <= page["fired_count"], "more fired than the page counts")
        alerts += bool(page["fired_count"])
        watched += bool(page["watched"])
        fired += page["fired_count"]
    apart = sum(charted != typed for charted, typed in held)
    return (
        f"{len(held)} held, {apart} of them written another way than on the chart; {watched} "
        f"watched now, and {fired} messages kept on {alerts}"
    )


def _steps(fact: Any) -> tuple[int, int]:  # noqa: ANN401 - JSON
    """How many steps of an explanation were computed again from what they show, and how many of
    its sources are marked (old, typed by hand); a step that makes another number is a failure."""
    parts = fact.get("parts", [])
    if not parts:
        return 0, int("mark" in fact)
    first, *rest = (p["value"] for p in parts)
    match fact["how"]:
        case "sum":
            value = math.fsum([first, *rest])
        case "difference":
            value = first - math.fsum(rest)
        case "product":
            value = math.prod([first, *rest])
        case "quotient":
            value = first / rest[0]
        case "percent":
            value = 100 * first / rest[0]
        case "chain":
            value = 100 * (math.prod(1 + v / 100 for v in [first, *rest]) - 1)
        case _:  # the law's rule, in words: only its own function computes it
            value = fact["value"]
    close = math.isclose(value, fact["value"], rel_tol=1e-9, abs_tol=1e-6)
    need(close, "a step does not make its own number")
    inner = [_steps(p) for p in parts]
    return (
        sum(n for n, _ in inner) + (fact["how"] != "rule"),
        sum(m for _, m in inner) + int("mark" in fact),
    )


def _explained(api: Api) -> str:
    """Where a number comes from: the headline's numbers and each holding's value and gain, each
    step computed again from what it shows."""
    status, view = api.answer("GET", "/ledger/overview")
    if status == 422:  # noqa: PLR2004 - refused: no Bank of Israel dollar rate
        raise Skip("no Bank of Israel dollar rate here yet: Settings > Market data, then again")
    need(status < 400, f"The headline: HTTP {status}")  # noqa: PLR2004 - HTTP's error range
    head = view["total"]
    if head["start"] is None:
        raise Skip("the ledger is empty: nothing to explain")
    asked = [
        ("value", "", head["value"]),
        ("day", "", head["day"]["amount"]),
        ("profit", "", head["profit"]),
        ("gain", "", head["gain"]),
    ]
    for h in view["holdings"]:
        of = f"&account_id={h['account_id']}&symbol={q(h['symbol'])}"
        asked += [(number, of, h[number]) for number in ("value", "gain") if h[number] is not None]
    steps = marks = 0
    for number, of, shown in asked:
        fact = private(api, f"/ledger/explain?number={number}{of}", f"Where a {number} comes from")
        need(math.isclose(fact["value"], shown, abs_tol=AGORA), f"a {number} is not the page's")
        n, marked = _steps(fact)
        steps, marks = steps + n, marks + marked
    return (
        f"{len(asked)} numbers, {steps} steps computed again; {marks} sources marked as old, typed "
        "by hand or without a price"
    )


def _past_sales(api: Api) -> str:
    """Each average of After each sale is that of the sales listed under it."""
    got = private(api, "/ledger/sales", "The sales of the Decisions tab")
    if not (sales := got["sales"]):
        raise Skip("no sale in the ledger yet")
    for mean in got["means"]:
        gaps = [
            a[mean["against"]] - a["sold"]
            for s in sales
            if not s["back"]
            for a in s["after"]
            if a["months"] == mean["months"] and None not in (a["sold"], a[mean["against"]])
        ]
        need(len(gaps) == mean["n"], "an average counts other sales than the list")
        if mean["mean"] is not None:
            need(
                math.isclose(math.fsum(gaps) / len(gaps), mean["mean"], abs_tol=1e-9),
                "an average is not the list's",
            )
    long = max(got["means"], key=lambda m: m["months"])
    return (
        f"{len(sales)} sales, {sum(s['back'] for s in sales)} bought back; {long['n']} are "
        f"{long['months']} months old, {long['windows']} of them apart (an average from "
        f"{got['min_sales']})"
    )


def _costs(api: Api) -> str:
    """The commissions are the ones Decisions takes off the profit, and each year adds up."""
    got = private(api, "/ledger/costs", "What it costs")
    if not (years := got["years"]):
        raise Skip("the ledger is empty: nothing to add up")
    kinds = ("commissions", "conversions", "account_fees", "fund_fees", "management")
    for y in years:
        parts = math.fsum(y[k] or 0.0 for k in kinds)
        need(math.isclose(y["total"], parts, abs_tol=AGORA), "a year's costs do not add up")
    lines = private(api, "/ledger/decisions", "The Decisions tab")["contributions"]
    taken = -math.fsum(c["fees"] for c in lines if c["kind"] == "holding")
    paid = math.fsum(y["commissions"] for y in years)
    need(math.isclose(paid, taken, abs_tol=AGORA), "the commissions are not the ones of Decisions")
    funds = got["funds"]
    known = sum(f["fee_pct"] is not None for f in funds)
    return (
        f"{len(years)} years add up; the fee of {known} of {len(funds)} funds is known, "
        f"{sum(f['checked'] for f in funds)} confirmed; {len(got['no_fee'])} fund accounts with no "
        "management fee typed"
    )


def _own_rules(api: Api) -> str:
    """My rules counts the trades listed under it, and every rule of a side has the same trades."""
    symbols = private(api, "/ledger/theses", "The theses of the Holdings tab")["symbols"]
    held = [s for s in symbols if s["held"]]
    if not held:
        raise Skip("nothing is held: no thesis to write and no trade to judge")
    wrote = f"{sum(bool(s['versions']) for s in held)} of {len(held)} held symbols have a thesis"
    got = private(api, "/ledger/rules", "My rules")
    if not (on := [r for r in got["rules"] if r["value"] is not None]):
        raise Skip(f"no rule is switched on yet (Portfolio > Decisions > My rules); {wrote}")
    broken = [b for t in got["breaches"] for b in t["broken"]]
    sides: dict[str, set[int]] = {}
    for r in on:
        for when in ("since", "before"):
            listed = sum(b["rule"] == r["rule"] and b["since"] == (when == "since") for b in broken)
            need(r[when]["broke"] == listed, "a rule counts other trades than the list")
        side = {"held": "sales", "fall": "sales", "fee": "trades"}.get(r["rule"], "buys")
        count = sum(r[when][k] for when in ("since", "before") for k in ("kept", "broke", "unread"))
        sides.setdefault(side, set()).add(count)
    need(all(len(counts) == 1 for counts in sides.values()), "two rules judge different trades")
    said = sum(bool(t["reason"]) for t in got["breaches"])
    trades = len(got["breaches"])
    return f"{len(on)} rules on; {trades} trades broke one, {said} with a reason; {wrote}"


def _employer(api: Api) -> str:
    """The employer's shares: each award's units, the totals and the exposure's columns."""
    got = private(api, "/ledger/employer", "The employer's shares")
    if not got["awards"]:
        raise Skip("no grant or purchase is typed yet (Portfolio > Holdings > Employer's shares)")
    for a in got["awards"]:
        units = a["sold"] + a["held"] + a["unvested"]
        need(math.isclose(units, a["units"], rel_tol=1e-6), "an award's units do not add up")
    for total in ("value", "unvested_value"):
        parts = sum(a[total] or 0.0 for a in got["awards"])
        need(math.isclose(got[total], parts, abs_tol=AGORA), "the awards do not add up")
    left = got["value"] - got["tax"]
    need(math.isclose(got["after_tax"], left, abs_tol=AGORA), "what is left is not less the tax")
    need(0 <= got["tax"] <= got["value"] + AGORA, "the tax is not between nothing and all of it")
    for r in (r for r in got["exposure"] if r["kind"] == "employer"):
        shares = [0.0 if c is None else c["share"] for c in r["cells"]]
        need(shares == sorted(shares), "the employer's share falls as its shares are added")
    vesting = sum(a["unvested"] > 0 for a in got["awards"])
    known = "with" if got["income_known"] else "without"
    return f"{len(got['awards'])} awards, {vesting} still vesting; taxed {known} a yearly income"


def _goals(api: Api) -> str:
    """The goals: the cautious odds are no better, and the deposit agrees with the odds."""
    got = private(api, "/ledger/goals", "The Goals tab")
    if not got["goals"]:
        raise Skip("no goal is typed yet (Portfolio > Goals)")
    wanted = api.get("/settings")["settings"]["portfolio"]["goal_odds_pct"] / 100
    seen = [(g, g["outlook"]) for g in got["goals"] if g["outlook"] is not None]
    for g, x in seen:
        need(x["cautious"]["reached"] <= x["history"]["reached"], "the cautious odds are better")
        for odds in (x["history"], x["cautious"]):
            need(odds["low"] <= odds["median"] <= odds["high"], "the range is out of order")
            if odds["deposit"] is not None and abs(g["deposit"] - odds["deposit"]) > 1:
                enough = g["deposit"] > odds["deposit"]
                need((odds["reached"] >= wanted) == enough, "the deposit and the odds disagree")
    spans = [x["past"] / x["months"] for _, x in seen if x["months"] > 0]
    least = f"; the fewest separate spans of the past {min(spans):.1f}" if spans else ""
    return f"{len(seen)} of {len(got['goals'])} goals computed{least}"


def _form_1324(api: Api) -> str:
    """The lines of Form 1324 add up: each income is its gross less the loss set against it."""
    status, view = api.answer("GET", "/ledger/tax-papers")
    if status == 422:  # noqa: PLR2004 - refused: no Bank of Israel dollar rate
        raise Skip("no Bank of Israel dollar rate here yet: Settings > Market data, then again")
    need(status < 400, f"The tax papers: HTTP {status}")  # noqa: PLR2004 - HTTP's error range
    lines = view["abroad"]["lines"]
    if not lines:
        raise Skip("no income from abroad this tax year in an account with no Israeli tax withheld")
    for x in lines:
        need(
            x["set_off"] >= 0
            and math.isclose(x["gross"] - x["set_off"], x["income"], abs_tol=AGORA),
            f"field {x['income_field']}: the income is not the gross less the loss",
        )
    counted = [x for x in lines if x["kind"] != "sales"]
    need(
        math.isclose(sum(x["income"] for x in counted), view["abroad"]["income"], abs_tol=AGORA),
        "the total is not the sum of the dividends and the interest",
    )
    blank = sum(1 for x in lines if x["country"] is None)
    return f"{len(lines)} lines add up; {blank} with a country for you to fill"


def _goal_way(api: Api) -> str:
    """The way to the first goal that has odds: in order, and its last day is the odds' row."""
    got = private(api, "/ledger/goals", "The Goals tab")
    goal = next((g for g in got["goals"] if g["outlook"] is not None), None)
    if goal is None:
        raise Skip("no goal with odds yet (Portfolio > Goals)")
    for name in ("history", "cautious"):
        way = private(
            api,
            f"/ledger/goals/{goal['id']}/path?cautious={str(name == 'cautious').lower()}",
            "The way to a goal",
        )
        lines = [way[k] for k in ("low", "median", "high")]
        need(
            all(lo <= mid <= hi for lo, mid, hi in zip(*lines, strict=True)),
            "the range is out of order",
        )
        for line, k in zip(lines, ("low", "median", "high"), strict=True):
            need(
                math.isclose(line[-1], goal["outlook"][name][k], abs_tol=AGORA),
                "the way does not end at the odds' row",
            )
    return f"{len(way['days'])} days, and the last is the odds' row"


def _headline(api: Api) -> str:
    """The Portfolio's headline: Performance's value and profit, and a day that adds up."""
    status, view = api.answer("GET", "/ledger/overview")
    if status == 422:  # noqa: PLR2004 - refused: no Bank of Israel dollar rate
        raise Skip("no Bank of Israel dollar rate here yet: Settings > Market data, then again")
    need(status < 400, f"The headline: HTTP {status}")  # noqa: PLR2004 - HTTP's error range
    head = view["total"]
    if head["start"] is None:
        raise Skip("the ledger is empty: nothing to add up")
    seen = private(api, "/ledger/performance?benchmark=", "The Performance tab")
    profit = next(p["profit"] for p in seen["periods"] if p["name"] == "Since start")
    for mine, theirs, what in (
        (head["value"], seen["value"][-1], "the value is not Performance's"),
        (head["profit"], profit, "the gain since the start is not Performance's"),
        (head["day"]["amount"], head["day"]["prices"] + head["day"]["dollar"], "the day's parts"),
    ):
        need(math.isclose(mine, theirs, abs_tol=AGORA), what)
    held = [h for h in view["holdings"] if h["weight_pct"] is not None]  # not a Model's
    gains = math.fsum(h["gain"] for h in held if h["gain"] is not None)
    need(math.isclose(gains, head["gain"], abs_tol=AGORA), "the rows do not add up to the gain")
    return (
        f"value, gains and day agree; closes of {head['closes_from']} to {head['closes_to']}; "
        f"{len(held)} rows, {len(head['still'])} with no session to count"
    )


def _squares(api: Api) -> str:
    """The Holdings map: its squares, each account's rest included, make the whole portfolio."""
    status, view = api.answer("GET", "/ledger/overview")
    if status == 422:  # noqa: PLR2004 - refused: no Bank of Israel dollar rate
        raise Skip("no Bank of Israel dollar rate here yet: Settings > Market data, then again")
    need(status < 400, f"The map: HTTP {status}")  # noqa: PLR2004 - HTTP's error range
    real = [
        a["id"] for a in private(api, "/ledger/accounts", "The accounts") if a["kind"] != "model"
    ]
    if not real:
        raise Skip("no real account: nothing to draw")
    whole = view["total"]["value"]
    parts = math.fsum(view["accounts"][str(i)]["value"] for i in real)
    need(math.isclose(parts, whole, abs_tol=AGORA), "the accounts do not add up to the whole")
    held = [h for h in view["holdings"] if h["account_id"] in real and h["value"] is not None]
    for h in held:
        need(
            math.isclose(h["value"], whole * (h["weight_pct"] or 0) / 100, abs_tol=AGORA),
            "a square's size is not its weight",
        )
    return f"{len(held)} holdings and the rest of {len(real)} accounts make the whole"


def _strip(api: Api) -> str:
    """The market strip: a price and a day's change for each of its symbols."""
    strip = api.get("/settings")["settings"]["general"]["strip"]
    known = {s["symbol"] for s in api.get("/symbols")}
    shown = [s for s in strip["symbols"] if s in known]
    if not strip["show"] or not shown:
        raise Skip("the strip is off or empty (Settings > General > Market strip)")
    quotes = private(api, f"/quotes?symbols={q(','.join(shown))}", "the strip's quotes")
    # A symbol of yours: a count only.
    whole = sum(x["last"] is not None and x["change_pct"] is not None for x in quotes)
    need(whole == len(shown), f"{whole} of {len(shown)} have a price and a change: again later")
    return f"{whole} symbols with a price and a day's change"


def _find(api: Api) -> str:
    """Find: the days it gives for RSI below 30 are those its own line crosses 30 on."""
    of = {"kind": "expression", "text": "rsi(14) < 30", "interval": "1D"}
    found = api.post("/occurrences", {"symbol": "SPY", "of": of})
    out = api.post("/indicators/compute", {"symbol": "SPY", "id": "rsi", "params": {"length": 14}})
    points = list(zip(out["time"], out["outputs"]["rsi"], strict=True))
    crossed = [
        day
        for (_, before), (day, value) in itertools.pairwise(points)
        if value is not None and value < 30 and before is not None and before >= 30  # noqa: PLR2004
    ]
    last = points[-1][0]  # may still be forming: Find leaves it out
    need(
        [d for d in found["time"] if d != last] == [d for d in crossed if d != last],
        f"SPY: Find gives {len(found['time'])} days, the RSI line crosses 30 on {len(crossed)}",
    )
    return (
        f"rsi(14) < 30 became true on {fmt(len(found['time']), 'count')} of "
        f"{fmt(found['bars'], 'count')} days of SPY, those its RSI line crosses 30 on"
    )


def _dollar(api: Api) -> str:
    """Ctrl+K's calculator reads the dollar from the source of Settings: both sources have one and
    they agree, whichever is chosen."""
    chosen = api.get("/settings")["settings"]["market_data"]["fx_source"]
    rates = {s: api.get(f"/settings/status?fx_source={s}")["usd_ils"] for s in ("boi", "yahoo")}
    missing = [s for s, rate in rates.items() if rate is None]
    need(not missing, f"no dollar rate yet from {', '.join(missing)}: again later")
    boi, yahoo = rates["boi"]["rate"], rates["yahoo"]["rate"]
    apart = abs(yahoo / boi - 1)
    need(
        apart <= RATES_APART,
        f"the Bank of Israel's {fmt(boi, 'fx')} and Yahoo's {fmt(yahoo, 'fx')} are "
        f"{fmt(100 * apart, 'percent')} apart",
    )
    return (
        f"the calculator's dollar is {fmt(rates[chosen]['rate'], 'fx')} of {rates[chosen]['day']} "
        f"({chosen}); the two sources are {fmt(100 * apart, 'percent')} apart"
    )


def _wall(api: Api) -> str:
    """The wall's change over a year is the Sectors' own total return, stock by stock."""
    groups = api.get("/sectors/returns?basis=total")["groups"]
    returns = {m["symbol"]: m["returns"]["1Y"] for g in groups for m in g["members"]}
    asked = "&".join((f"symbols={q(','.join(returns))}", "range=1Y", "points=false"))
    charts = api.get(f"/wall?{asked}")
    ready = [c for c in charts if c["change"] is not None and returns[c["symbol"]] is not None]
    if not ready:
        raise Skip("no stock of Sectors has a year of daily bars yet: again later")
    apart = [c["symbol"] for c in ready if abs(c["change"] - returns[c["symbol"]]) > SAME_RETURN]
    need(not apart, f"not the change of Sectors over 1Y: {', '.join(apart)}")
    return f"{len(ready)} of {len(returns)} stocks: the change over 1Y is that of Sectors"


def _yardstick(api: Api) -> str:
    """The leaderboard's ready list has your bars, and each last run is read by its own yardstick:
    one from before the roles has no account, a later one is judged by its account."""
    boards = [api.get(f"/leaderboard/{p}") for p in LEADERBOARDS]
    listed = boards[0]["diversified"]
    empty = [s for s in listed if not api.get(f"/bars?symbol={q(s)}&interval=1D&limit=1")["bars"]]
    need(not empty, f"no daily bars yet: {', '.join(empty)}")
    runs = [b["run"] for b in boards if b["run"] is not None]
    for run in runs:
        role = run["config"]["role"]
        for row in run["rows"]:
            judged = row["passes"] is not None
            need(judged == (role is not None and row["account"] is not None), "a row's judgement")
    wrong = f"{len(listed)} of {DIVERSIFIED} diversified ETFs are listed"
    need(len(listed) <= DIVERSIFIED, wrong)
    need_data(api, len(listed) == DIVERSIFIED, wrong)
    calc = api.get("/settings")["settings"]["calculations"]
    paid = f"earns {calc['risk_free_pct']:g}% a year" if calc["cash_interest"] else "earns nothing"
    return f"{DIVERSIFIED} ETFs with daily bars; last runs read: {len(runs)}; idle cash {paid}"


def _portfolio_board(api: Api) -> str:
    """The Portfolio board's defaults; its last run's rows, whose newest shares never pass the
    whole account; and every robustness check kept with a row, by its own threshold."""
    board = api.get("/trend-portfolio")
    need(len(board["defaults"]["symbols"]) == DIVERSIFIED, "it does not open on the 20 ETFs")
    portfolio = (board["run"] or {}).get("rows", [])
    for row in portfolio:
        need(sum(s["share"] for s in row["shares"]) <= 1 + 1e-9, "shares of more than the account")
    runs = [api.get(f"/leaderboard/{p}")["run"] for p in LEADERBOARDS]
    rows = [*portfolio, *(row for run in runs if run is not None for row in run["rows"])]
    checks = [row["passport"] for row in rows if row["passport"] is not None]
    for check in checks:
        for test in check["tests"]:
            if test["passed"] is not None and test["kept"] is not None:
                kept = test["kept"] >= check["keep_pct"] / 100
                need(test["passed"] == kept, "a robustness test's answer is not its threshold's")
    if not portfolio:
        raise Skip("no Portfolio run yet: Strategy > Leaderboard > Portfolio > Run")
    return f"{len(portfolio)} ways ranked; robustness checks kept on the boards: {len(checks)}"


def _home(api: Api) -> str:
    """What waits on Agents' Home: each kind by its own reason, and the sessions left until an
    account can be judged only while it goes on."""
    bots = private(api, "/lifecycle", "Agents' Home")["bots"]
    accounts = {a["id"]: a for a in private(api, "/accounts", "the paper accounts")}
    waiting = [b for b in bots if b["waiting"]]
    need(all(b["needs"] for b in waiting), "a line that waits does not say for what")
    for bot in bots:
        if bot["kind"] != "account":
            continue
        account = accounts[bot["id"]]
        need(
            bot["waiting"] == (account["status"] == "stopped" or account["paused_by_rule"]),
            "an account waits without having been stopped, or was stopped and does not wait",
        )
        need(
            (bot["left"] is None) == (account["status"] in ("stopped", "retired")),
            "the sessions left are not those of an account that goes on",
        )
    if not bots:
        raise Skip("no rule yet: run a board in Strategy > Leaderboard")
    return f"{len(waiting)} waiting, beside the next opens; {len(bots)} rules"


def _stages(api: Api) -> str:
    """Every paper account once, at its own stage; a stop rule that fired only on a record long
    enough; a trend portfolio's shares within its whole; and a reason for every fall."""
    life = private(api, "/lifecycle", "Agents' Home")
    accounts = private(api, "/accounts", "the paper accounts")
    bots, failures = life["bots"], life["failures"]
    staged = sorted((b["id"], b["stage"] == "retired") for b in bots if b["kind"] == "account")
    need(
        staged == sorted((a["id"], a["status"] == "retired") for a in accounts),
        "the accounts of Home's stages are not those of Accounts",
    )
    for account in accounts:
        rule = account["stop_rule"]
        need(
            not account["paused_by_rule"] or (rule and rule["sessions"] >= rule["need"]),
            "a stop rule paused an account before it had its sessions",
        )
        if account["trend"] is not None:
            now = private(api, f"/accounts/{q(account['id'])}", "a trend portfolio")["now"]
            shares = [] if now is None else [leg["target"] for leg in now["legs"]]
            need(sum(shares) <= 1 + 1e-9, "a trend portfolio decided more than the account")
    # Not the reasons: one may hold a number of the holdout, or your words.
    need(all(f["why"] and f["stage"] for f in failures), "a line of the failure log says no reason")
    if not bots and not failures:
        raise Skip("no rule yet: run a board in Strategy > Leaderboard")
    counts = [sum(b["stage"] == s for b in bots) for s in ("idea", "tested", "paper", "retired")]
    return (
        "ideas {}, tested {}, on paper {}, retired {}".format(*counts)
        + f"; lines in the failure log: {len(failures)}"
    )


def _constant_rates(api: Api) -> str:
    """The pair at constant rates (CR1, CR2) on your bars: its parts add up, Compare's engine
    agrees at the same rates, and the market return it calls equal makes the two equal."""
    path = "/planner/constant"
    got = api.post(path, PAIR)
    ran = api.post("/planner/run", PAIR)
    need(
        abs(sum(p["value"] for p in got["parts"]) - got["difference"]) < 1.0,
        "the parts do not add up to the difference",
    )
    ends = max(abs(got[side]["wealth"]) for side in "xy")
    need(
        abs(got["engine"] - got["plain"]) < 0.005 * ends,
        "Compare's engine at the same rates is over 0.5% of the end value away",
    )
    need(
        abs(got["own"] - ran["difference"]) < 1.0,
        "the number on the plan's own paths is not the one Compare shows",
    )
    for rate in got["solutions"]:
        there = api.post(path, {**PAIR, "values": {"market": rate}})
        need(abs(there["difference"]) < 5.0, "the two are not equal at a return called equal")  # noqa: PLR2004 - shekels
    return (
        f"an apartment against SPY: {len(got['parts'])} parts add up, the engine agrees, and "
        f"{len(got['solutions'])} market returns make the two equal"
    )


#: Three stocks, a sum and a thousand a month, bought with every deposit.
HINDSIGHT_PLAN: dict[str, Any] = {
    "assets": [{"symbol": s} for s in ("AAPL", "MSFT", "SPY")],
    "deposits": [{"date": "2022-01-03", "amount": 100_000}],
    "recurring": [{"start": "2022-02-01", "amount": 1000}],
    "buy": {"every_months": 12, "deposits": True},
}
#: Of the plan until the start of 2025.
HINDSIGHT_YEARS = 3


def _hindsight(api: Api) -> str:
    """The best route in hindsight (MX3a) on your bars, buying with every deposit as the plain ways
    beside it do: its steps add up, its last row is the final sum, neither of them passes it, and
    twice the deposits leave twice the sum."""
    path, body = "/planner/hindsight", HINDSIGHT_PLAN
    got = api.post(path, body)
    route = got["route"]
    final = route["final"]
    moved = sum(step["amount"] for step in got["steps"])
    need(abs(route["deposited"] + moved - final) < AGORA, "the steps do not add up to the sum")
    need(abs(got["actions"][-1]["net"] - final) < AGORA, "the last row is not the final sum")
    need(
        not any("disagree" in warning for warning in got["warnings"]),
        "the day-by-day account and the search disagree",
    )
    for side in ("even", "index"):
        need(got[side] is None or got[side]["final"] <= final + AGORA, f"{side} passes the best")
    twice = api.post(
        path,
        {
            **body,
            "deposits": [{"date": "2022-01-03", "amount": 200_000}],
            "recurring": [{"start": "2022-02-01", "amount": 2000}],
        },
    )
    need(
        abs(twice["route"]["final"] / final - 2.0) < TOLERANCE,
        "twice the deposits do not leave twice the sum",
    )
    return (
        f"three stocks from {got['first']} to {got['end']}: {len(got['actions'])} rows add up, "
        f"{'exact' if got['exact'] else 'under its bound'}, above the equal split and SPY"
    )


def _hindsight_line(api: Api) -> str:
    """The money over time (MX3b) on your bars: the graph's line ends at the final sum, on each day
    something was done it is the table's, and however the plan is cut its net profits add up."""
    got = api.post("/planner/hindsight", HINDSIGHT_PLAN)
    line, route = got["line"], got["route"]
    need(abs(line["net"][-1] - route["final"]) < AGORA, "the line does not end at the final sum")
    net = dict(zip(line["dates"], line["net"], strict=True))
    for row in got["actions"]:
        need(
            abs(net.get(row["date"], -1.0) - row["net"]) < AGORA,
            "the line and the table differ on a day something was done",
        )
    held = [sum(values) for values in zip(*(h["values"] for h in line["holdings"]), strict=True)]
    need(min(held) > 0.0, "on some day nothing is held, not even cash")
    for cut, rows in got["between"].items():
        off = sum(row["profit"] for row in rows) - route["profit"]
        need(abs(off) < AGORA, f"the net profits by {cut} do not add up to the whole")
    return (
        f"the line has {len(line['dates'])} days and ends at the final sum, and "
        f"{len(got['between']['deposits'])} net profits between deposits add up to the whole"
    )


def _hindsight_limits(api: Api) -> str:
    """The limits (MX4) on your bars: none of them leaves more than the plan without them or passes
    its own bound, half in one stock and half in cash are kept so on every switch day, and the best
    weights leave no less."""
    plan = {**HINDSIGHT_PLAN, "switch": {"every_months": 12}}

    def run(**limits: Any) -> dict[str, Any]:
        got = api.post("/planner/hindsight", {**plan, "limits": limits})
        final, moved = got["route"]["final"], sum(step["amount"] for step in got["steps"])
        need(
            abs(got["route"]["deposited"] + moved - final) < AGORA,
            "with a limit the steps do not add up to the sum",
        )
        # The losses set off on the way may add a little to either.
        need(final <= 1.005 * got["without"]["final"], "a limit leaves more than none")
        need(got["bound"] is None or final <= got["bound"] + AGORA, "a limit passes its bound")
        return got

    ranged = run(split="range", most_pct=40)
    run(split="range", most_pct=40, keep="always")
    run(switches=1)
    first = plan["assets"][0]["symbol"]
    half = {"symbol": first, "weight_pct": 50}
    given = run(split="fixed", keep="always", shares=[half])
    line = given["line"]
    held = {x["name"]: x["values"] for x in line["holdings"]}
    for row in given["actions"]:
        if row["kind"] == "sell" and row["date"] < given["end"]:
            on = line["dates"].index(row["date"])
            share = held[first][on] / sum(values[on] for values in held.values())
            need(abs(share - 0.5) < TOLERANCE, "a weight is not kept on a switch day")
    best = run(split="best", keep="always")
    need(
        best["route"]["final"] >= given["route"]["final"] * (1.0 - TOLERANCE),
        "the best weights leave less than half and half",
    )
    return (
        "a range, one switch and weights stay under the plan without them, "
        f"{'exact' if ranged['exact'] else 'inside a range'}; the weights are kept"
    )


def _hindsight_compared(api: Api) -> str:
    """The comparisons (MX5) on your bars: a rung of the ladder never leaves less than the one
    under it (the one best stock aside), no cost left out leaves less, every way to deposit puts in
    the same sum, and the deposits drawn before a run are the ones it puts in."""
    plan = {**HINDSIGHT_PLAN, "switch": {"every_months": 12}}
    got = api.post("/planner/hindsight", plan)
    route = got["route"]

    def rows(of: str) -> dict[str, dict[str, Any]]:
        body = {**plan, "end": got["end"], "of": of}
        found = api.post("/planner/hindsight/compare", body)["rows"]
        return {row["key"]: row["side"] for row in found}

    ladder = [side["final"] for key, side in rows("ladder").items() if key != "one_stock"]
    need(ladder == sorted(ladder), "a rung of the ladder leaves less than the one under it")
    need(abs(ladder[0] - got["even"]["final"]) < AGORA, "the first rung is not the equal split")
    costs = rows("costs")
    own = costs.pop("plan")["final"]
    need(abs(own - route["final"]) < AGORA, "the plan compared is not the plan that ran")
    for key, side in costs.items():
        need(key == "dollar" or side["final"] >= own - AGORA, f"without {key} there is less")
    ways = rows("schedules")
    need(
        all(abs(side["deposited"] - route["deposited"]) < AGORA for side in ways.values()),
        "another way to deposit puts in another sum",
    )
    body = {k: plan[k] for k in ("deposits", "recurring")}
    drawn = api.post("/planner/hindsight/deposits", {**body, "end": got["end"]})
    need(abs(drawn["total"] - route["deposited"]) < AGORA, "the deposits drawn are not the run's")
    return (
        f"{len(ladder) + 1} rungs, the plan without each of {len(costs)} inputs and "
        f"{len(ways)} ways to deposit the same sum agree with the run"
    )


def _hindsight_periods(api: Api) -> str:
    """The same plan over other periods (MX6) on your bars: a cell of the map is the run of its own
    dates, and in it no better day of deposit leaves less than the plan's own dates do."""
    plan = {**HINDSIGHT_PLAN, "end": "2025-01-03"}
    got = api.post("/planner/hindsight", plan)
    cells = api.post("/planner/hindsight/periods", {**plan, "of": "map"})["periods"]
    own = [x for x in cells if x["shift"] == 0 and x["years"] == HINDSIGHT_YEARS]
    need(len(own) == 1, "the plan's own period is not on the map")
    for side in ("route", "even"):
        need(
            abs(own[0][side]["final"] - got[side]["final"]) < AGORA, f"its {side} is not the run's"
        )
    cell = api.post("/planner/hindsight/period", {**plan, "shift": 0, "until": plan["end"]})
    left = {row["key"]: row["side"] for row in cell["timing"]}
    need(abs(left["yours"]["final"] - got["route"]["final"]) < AGORA, "a period is not its run")
    for key in ("each_best", "one_best"):
        need(left[key]["final"] >= left["yours"]["final"] - AGORA, f"{key} leaves less")
    return f"{len(cells)} periods on the map, the plan's own among them; better days leave no less"


def _hindsight_known(api: Api) -> str:
    """The ways that do not see the future (MX7) on your bars: none of them passes the ladder's last
    rung, the equal split is the run's, and every decision's pick is one of its stocks or cash."""
    plan = {**HINDSIGHT_PLAN, "switch": {"every_months": 12}}
    got = api.post("/planner/hindsight/known", {**plan, "lookback_months": 12})
    run = api.post("/planner/hindsight", {**plan, "end": None})
    ways = {way["key"]: way for way in got["ways"]}
    for key in ("winner", "loser", "even"):
        need(ways[key]["of_ceiling"] <= 1.0 + TOLERANCE, f"{key} passes the most there is")
    need(
        abs(ways["even"]["left"]["final"] - run["even"]["final"]) < AGORA,
        "the equal split is not the run's",
    )
    names = {asset["symbol"] for asset in plan["assets"]} | {None}
    need(
        all({pick["winner"], pick["loser"]} <= names for pick in got["picks"]),
        "a rule bought a stock that is not in the plan",
    )
    routes = got["routes"]
    need(sum(routes["counts"]) == routes["count"], "the random routes do not add up")
    lists = {x["name"]: x["members"] for x in api.get("/planner/hindsight/lists")}
    need(len(lists.get("S&P 500", [])) > 0, "there is no list of the S&P 500 to pick from")
    return (
        f"{len(got['picks'])} decisions and {routes['count']} random routes, none past the most; "
        f"{len(lists)} lists to pick from"
    )


def _hindsight_fund(api: Api) -> str:
    """The surtax and the study fund (MX9) on your bars: a large income beside the plan costs it a
    step of its own, and the fund and the account beside it add up, with no tax in the fund."""
    path, plan = "/planner/hindsight", HINDSIGHT_PLAN
    run = api.post(path, plan)
    taxed = api.post(path, {**plan, "taxes": {"surtax": True, "other_income": 2_000_000}})
    took = sum(step["amount"] for step in taxed["steps"] if step["key"] == "surtax")
    lost = run["route"]["final"] - taxed["route"]["final"]
    need(took <= 0.0 and lost > -AGORA, "the plan leaves more with the surtax than without it")
    need((took < 0.0) == (lost > AGORA), "the surtax is not the step it says")
    got = api.post(f"{path}/fund", plan)
    need(
        abs(got["account"]["final"] - run["route"]["final"]) < AGORA,
        "the account alone is not the run",
    )
    parts = [got["fund"], *([got["rest"]] if got["rest"] else [])]
    for what in ("deposited", "final"):
        need(
            abs(sum(part[what] for part in parts) - got["both"][what]) < AGORA,
            "the fund and the account beside it do not add up",
        )
    need(abs(got["fund"]["taxes"]) < AGORA, "the study fund paid a tax on the way")
    more = got["both"]["final"] > got["account"]["final"]
    return f"both add up; with the fund the plan leaves {'more' if more else 'no more'}"


def _typed_back(api: Api) -> str:
    """What is solved, typed back (CR3): the deposits, the first day and the apartment's price."""
    path = "/planner/market"
    plan = {
        "assets": [{"symbol": "SPY"}], "use_fx": False, "end": "2024-12-01",
        "deposits": [{"date": "2021-03-01", "amount": 50_000}],
        "recurring": [{"start": "2021-04-01", "amount": 1_000, "count": 40}],
    }  # fmt: skip
    net = api.post(path, plan)["summary"]["net_value_real"]
    goal = 1.5 * net
    got = api.post(f"{path}/goal", {**plan, "goal": goal})
    need(abs(got["net"] - net) < 1.0, "the goal's plan is not the plan that Run shows")
    for key in ("recurring", "one_off"):
        times = got[key]["solutions"]
        need(len(times) == 1, "there is no single amount of the deposits that ends at the goal")
        name = {"recurring": "recurring", "one_off": "deposits"}[key]
        rows = [{**row, "amount": row["amount"] * times[0]} for row in plan[name]]
        there = api.post(path, {**plan, name: rows})["summary"]["net_value_real"]
        need(abs(there - goal) < 1.0, "the deposits found do not end at the goal")
    half = 0.5 * net
    day = api.post(f"{path}/goal", {**plan, "goal": half})["reached"]
    need(day is not None, "half of what the plan ends at is never reached")
    sold = api.post(path, {**plan, "end": day})["summary"]["net_value_real"]
    need(sold >= half - 1.0, "a sale on the first day found does not give the goal")
    price = api.post("/planner/run", PAIR)["breakeven"]["price"]
    if price is None:
        return "an SPY plan ends at its goal with the deposits found; no price makes the pair equal"
    home = PAIR["x"]["home"]
    equity = min(home["equity"], price)
    pair = {**PAIR, "x": {**PAIR["x"], "home": {**home, "price": price, "equity": equity}}}
    need(abs(api.post("/planner/run", pair)["difference"]) < 5.0, "the price found is not equal")  # noqa: PLR2004 - shekels
    return (
        "an SPY plan ends at its goal with the deposits found, and the apartment's price is equal"
    )


def _mortgage(api: Api) -> str:
    """A mortgage repaid early (MG2): at the return that decides the ways leave the same; and with
    the money of your largest holding, its sale's tax is the simulator's for the same units."""
    day = datetime.now(UTC).date()
    loan = {
        "start": day.replace(year=day.year - 4, day=min(day.day, 28)).isoformat(),
        "tracks": [{"amount": 400_000, "months": 240, "rate_pct": 4.8}],
        "amount": 40_000,
    }
    path = "/planner/mortgage"
    for i, option in enumerate(api.post(path, loan)["options"]):
        need(option["bar"] is not None, "no return makes investing equal to repaying")
        at = api.post(path, {**loan, "return_pct": option["bar"]["nominal_pct"]})["options"][i]
        need(abs(at["ahead"]) < 1.0, "at the return that decides the ways do not leave the same")
    equal = "at the return that decides the ways leave the same"
    status, view = api.answer("GET", "/ledger/if-sold")
    refused = 400
    known = [h for h in view["holdings"] if h["tax"] is not None] if status < refused else []
    if not known:
        return f"{equal}; no holding with a known tax to sell for it"
    most = max(known, key=lambda h: h["value"])
    one = {k: most[k] for k in ("account_id", "symbol")}
    amount = min(40_000.0, most["value"] / 4)
    status, paid = api.answer("POST", "/ledger/repay-mortgage", {**loan, **one, "amount": amount})
    need(status < refused, f"A mortgage repaid from a holding: HTTP {status}")
    for sale, option in zip(paid["sales"], paid["options"], strict=True):
        status, alone = api.answer("POST", "/ledger/sale", {**one, "units": sale["units"]})
        need(status < refused, f"A simulated sale: HTTP {status}")
        need(
            math.isclose(sale["tax"], alone["now"]["tax"], abs_tol=AGORA),
            "the tax of the units sold for a mortgage is not the simulator's",
        )
        need(
            sale["net"] >= amount + option["fee"]["total"] - AGORA,
            "the units sold do not leave the repayment and its fee",
        )
    return f"{equal}; what is sold for it leaves the repayment and its fee, at the simulator's tax"


def _mortgage_history(api: Api) -> str:
    """The repayment from every start (MG3): into one share, then into your portfolio."""
    day = datetime.now(UTC).date()
    loan = {
        "start": day.replace(year=day.year - 4, day=min(day.day, 28)).isoformat(),
        "tracks": [{"amount": 400_000, "months": 240, "rate_pct": 4.8}],
        "amount": 40_000,
        "step_months": 12,
    }

    def check(sweeps: list[dict[str, Any]], what: str) -> None:
        counts = [len(s["windows"]) for s in sweeps]  # the shortest loan first
        need(counts[0] > 0, f"{what}: no start of the shortest loan")
        need(counts == sorted(counts, reverse=True), f"{what}: a longer loan has more starts")
        found = [w for s in sweeps for w in s["windows"]]
        need(all(w["rate_pct"] >= 0 for w in found), f"{what}: a rate below 0")
        ways = [way for w in found for way in w["ways"]]
        need(len(ways) == 2 * len(found), f"{what}: a start without its two ways")
        need(all(way["fee"] >= 0 for way in ways), f"{what}: a fee below 0")

    path = "/planner/mortgage/history"
    check(api.post(path, {**loan, "market": {"assets": [{"symbol": "AAPL"}]}})["sweeps"], "a share")
    share = "a repayment from every start runs, the longer the loan the fewer"
    what, path = "a repayment against your portfolio", "/ledger/mortgage-history"
    status, got = api.answer("POST", f"{path}/job", loan)
    if status < 400:  # noqa: PLR2004 - HTTP's error range
        while private(api, f"/planner/jobs/{got['id']}", what)["state"] == "running":
            time.sleep(0.5)
        status, got = api.answer("GET", f"{path}/jobs/{got['id']}")
    if status in {404, 409, 422}:
        return f"{share}; your portfolio has no start to run it from"
    need(status < 400, f"{what}: HTTP {status}")  # noqa: PLR2004
    check(got["sweeps"], what)
    whole = math.fsum(part["weight_pct"] for part in got["mix"])
    need(math.isclose(whole, 100.0, abs_tol=1e-6), f"{what}: its parts are not all of it")
    return f"{share}, on your portfolio too"


def _refinance(api: Api) -> str:
    """A mortgage refinanced (MG4): the parts of the gain add up, at the rate that decides nothing
    is gained, and there are months of history to refinance from."""
    day = datetime.now(UTC).date()
    loan = {
        "start": day.replace(year=day.year - 4, day=min(day.day, 28)).isoformat(),
        "tracks": [{"amount": 400_000, "months": 240, "rate_pct": 4.8}],
    }
    path = "/planner/mortgage/refinance"
    [track] = api.post(path, {**loan, "new": [{}]})["tracks"]
    kept = track["above"] + track["below"] - track["fee"]["total"]
    need(math.isclose(track["gain"], kept, abs_tol=AGORA), "the parts of the gain do not add up")
    decides = track["pays_below_pct"]
    need(decides is not None, "no new rate makes refinancing equal to staying")
    at = api.post(path, {**loan, "new": [{"rate_pct": decides}]})
    need(abs(at["gain"]) < 1.0, "at the rate that decides something is gained")
    months = [
        len(s["starts"]) for s in api.post(f"{path}/history", {**loan, "new": [{}]})["sweeps"]
    ]
    need(bool(months) and months[-1] > 0, "no month of history to refinance from")
    need(months == sorted(months, reverse=True), "a later refinancing has more months of history")
    return "at the rate that decides nothing is gained; every month since 2013 runs"


def _return_needed(api: Api) -> str:
    """The return a withdrawal needs, by the law and with a purchase date (CR3, CR4), typed back."""
    plan = {
        "start": "2020-01-15", "months": 240, "capital": 1_000_000, "cost_share_pct": 60,
        "rule": {"kind": "fixed", "amount": 6_000},
        "market": {"taxes": {"base": "law"}}, "inflation": {"mean_pct": 2},
    }  # fmt: skip

    def at(rate: float, bought: str | None = "2010-01-15") -> dict[str, Any]:
        returns = {"mode": "assumed", "yearly_pct": rate}
        return api.post("/planner/withdraw", {**plan, "returns": returns, "bought": bought})

    rates = at(5)["needed_return"]["solutions"]
    need(len(rates) == 1, "no single return makes the withdrawals last")
    need(at(100 * rates[0] + 0.01)["summary"]["depleted_month"] is None, "they end at that return")
    need(at(100 * rates[0] - 0.01)["summary"]["depleted_month"] is not None, "less is enough too")
    since, today = at(5)["summary"]["tax"], at(5, bought=None)["summary"]["tax"]
    need(since < today, "ten years of the CPI before the plan did not lower its tax")
    return "typed back, the return just lasts; the CPI since the purchase lowers the tax"


def _tracked_plans(api: Api) -> str:
    plans = private(api, "/planner/tracked", "your tracked plans")["plans"]
    if not plans:
        raise Skip(
            "no plan is tracked yet: Track this plan in Planner > Withdraw and put down a balance "
            "in Planner > Track, then run this"
        )
    balances = 0
    for summary in plans:
        path = f"/planner/tracked/{q(summary['name'])}"
        plan = private(api, path, "a tracked plan")
        bands = plan["bands"]
        need(
            all(
                lo <= mid <= hi
                for lo, mid, hi in zip(bands["p5"], bands["p50"], bands["p95"], strict=True)
            ),
            "a saved fan's 5th percentile is above its median or its median above its 95th",
        )
        entries = plan["balances"]
        need(
            all(0 <= e["percentile"] <= 100 for e in entries),  # noqa: PLR2004 - a percentile
            "a balance's percentile is not between 0 and 100",
        )
        status, today = api.answer("POST", f"{path}/today", {})
        need(
            status < 400,  # noqa: PLR2004 - HTTP's error range
            f"a tracked plan does not rebuild from today (HTTP {status}): open it in Planner > "
            "Track to read why",
        )
        month = max((e["month"] for e in entries), default=0)
        need(
            today["month"] == month and (today["percentile"] is None) == (month == 0),
            "from today does not start at the last balance put down",
        )
        need(
            today["months_left"] == plan["months"] - month and 0 <= today["survival_now"] <= 1,
            "from today's months left or share lasting is off",
        )
        balances += len(entries)
    return (
        f"{len(plans)} tracked plans, {balances} balances: each on its saved fan (0 to 100), "
        "each plan again from its last balance with the months it has left"
    )


def _model_risk(api: Api) -> str:
    """Model risk (TY11) on the newest tracked plan's saved request, at 200 worlds (a check of its
    shape, inside the client's timeout): every method a row that ran or says why, and the spread
    the largest less the smallest of those in it (every start of history is not, with a crisis
    first or a rescale)."""
    plans = private(api, "/planner/tracked", "your tracked plans")["plans"]
    if not plans:
        raise Skip(
            "no plan is tracked: Track this plan in Planner > Withdraw (its saved plan is what "
            "Model risk runs here), then run this"
        )
    plan = private(api, f"/planner/tracked/{q(plans[0]['name'])}", "a tracked plan")["plan"]
    status, risk = api.answer("POST", "/planner/withdraw/model-risk", {**plan, "runs": 200})
    need(
        status < 400,  # noqa: PLR2004 - HTTP's error range
        f"Model risk on a tracked plan: HTTP {status}; run it in Planner > Withdraw to read why",
    )
    rows = risk["rows"]
    need(len(rows) == 7, f"{len(rows)} methods in the table, not 7")  # noqa: PLR2004
    outside = plan.get("stress") is not None or any(
        plan.get(f"rescale_{k}_pct") is not None for k in ("mean", "vol")
    )
    ran = [r["lasts"] for r in rows if r["error"] is None]
    spread_rows = [
        r["lasts"]
        for r in rows
        if r["error"] is None and not (outside and r["method"] == "windows")
    ]
    need(
        all(r["error"] is not None or 0 <= r["lasts"] <= 1 for r in rows),
        "a method that ran has no P(success) between 0 and 1",
    )
    spread = risk["spread"]["lasts"]
    expected = max(spread_rows) - min(spread_rows) if len(spread_rows) > 1 else None
    need(
        (spread is None and expected is None)
        or (spread is not None and expected is not None and abs(spread - expected) < 1e-9),  # noqa: PLR2004
        "the spread is not the largest P(success) less the smallest",
    )
    need(
        risk["depends"] == (spread is not None and spread > 0.10),  # noqa: PLR2004 - 10 points
        "the sentence's verdict does not follow the spread",
    )
    width = "no spread" if spread is None else f"a spread of {spread * 100:.2f} points"
    return f"{len(ran)} of 7 methods ran, {width}"


def _rotation(api: Api) -> str:
    def quadrants(query: str) -> tuple[list[str | None], int]:
        path = f"/sectors/rotation?{query}"
        plain = private(api, path, "a watchlist's map")
        own = private(api, f"{path}&normalized=true", "a watchlist's map in own moves")
        found = [p["quadrant"] for p in plain["points"]]
        # Not the list's name or its symbols: they are yours.
        need(
            found == [p["quadrant"] for p in own["points"]],
            "In each symbol's own moves changed a quadrant (or a price moved: run this again)",
        )
        return found, len(plain["converted"])

    placed = total = converted = 0
    lists = [w for w in api.get("/watchlists")["watchlists"] if _held(w)]
    for watchlist in lists:
        found, dollars = quadrants(f"watchlist={q(watchlist['name'])}")
        total += len(found)
        placed += sum(1 for x in found if x is not None)
        converted += dollars
    points = api.get("/sectors/rotation?basis=total")["points"]
    trail = next((p["trail"] for p in points if p["symbol"] == ROTATED), [])
    if len(trail) < 2:  # noqa: PLR2004 - today's bar still moves: the point before it is compared
        raise Skip(f"{ROTATED} or SPY has too few bars yet: open Sectors, then run this again")
    then = trail[-2]
    body = {
        "symbol": ROTATED,
        "id": "rotation",
        "params": {"benchmark": "SPY"},
        "adjusted": True,
        "start": int(time.time()) - BENCHMARK_DAYS * DAY_S,
    }
    drawn = api.post("/indicators/compute", body)
    need(then["time"] in drawn["time"], f"Rotation on {ROTATED} has no {then['time']}")
    k = drawn["time"].index(then["time"])
    x, y = drawn["outputs"]["strength"][k], drawn["outputs"]["momentum"][k]
    need(
        None not in (x, y)
        and math.isclose(x, then["x"], rel_tol=TOLERANCE)
        and math.isclose(y, then["y"], rel_tol=TOLERANCE),
        f"Rotation on {ROTATED} against SPY is not the map's point on {then['time']}",
    )
    return (
        f"Rotation on {ROTATED} against SPY is the map's point on {then['time']} "
        f"({fmt(x, 'number')}, {fmt(y, 'number')}); your {len(lists)} watchlists: {placed} of "
        f"{total} symbols placed, {converted} taken to dollars, every quadrant the same in own "
        "moves"
    )


def _expressions(api: Api, *texts: str) -> tuple[list[str], list[list[float | None]]]:
    """Expressions on AAPL's daily bars: their days, and a line each."""
    days: list[str] = []
    lines: list[list[float | None]] = []
    for text in texts:
        body = {
            "symbol": "AAPL",
            "id": "expr",
            "params": {"expression": text},
            "start": int(time.time()) - BENCHMARK_DAYS * DAY_S,
        }
        out = api.post("/indicators/compute", body)
        # Today's bar still moves between the answers.
        days, before = out["time"][:-1], days
        need(before in ([], days), "the lines are not on the same days: run this again")
        lines.append(out["outputs"]["value"][:-1])
    return days, lines


def _schmitt(api: Api) -> str:
    """``schmitt`` (LK7) on real bars against a plain loop over the RSI it reads."""
    on, off, reach = 45.0, 55.0, 100
    days, (rsi, drawn) = _expressions(api, "rsi(14)", f"schmitt(rsi(14), {on:g}, {off:g})")
    state: float | None = None
    age = kept = 0
    known = False  # a state kept from before the first day asked for: the loop has not seen it
    for day, x, got in zip(days, rsi, drawn, strict=True):
        age += 1
        if x is None or x < on or x > off:
            state, age, known = (None if x is None else float(x < on)), 0, True
        elif state is not None and age >= reach:
            state = None
        kept += state is not None and age > 0
        need(
            got == state or not known,
            f"schmitt(rsi(14), 45, 55) on AAPL is not the loop's on {day}",
        )
    if not kept:
        raise Skip("AAPL has too few daily bars yet: open its chart, then run this again")
    return (
        f"schmitt(rsi(14), 45, 55) on AAPL is a plain loop's on {fmt(len(days), 'count')} days; on "
        f"{fmt(kept, 'count')} of them RSI was between the two and the state was kept"
    )


def _memory(api: Api) -> str:
    """``latch`` and ``highest_since`` (LK11) on real bars against a plain loop over the two
    crosses and the highs they read."""
    up, down, reach = "rose(close > sma(50))", "fell(close > sma(50))", 100
    days, (ups, downs, highs, latches, tops) = _expressions(
        api, up, down, "high", f"latch({up}, {down})", f"highest_since({up}, high)"
    )
    state: float | None = None
    top: float | None = None
    since = after = crosses = 0  # the bars since the last cross, and since the last one up
    bars = zip(days, ups, downs, highs, latches, tops, strict=True)
    for day, rose, fell, high, latched, highest in bars:
        since, after = since + 1, after + 1
        if rose or fell:
            state, since, crosses = float(rose == 1), 0, crosses + 1
        if rose:
            top, after = high, 0
        elif top is not None and high is not None:
            top = max(top, high)
        state, top = state if since < reach else None, top if after < reach else None
        # Before the first cross the loop has seen, the state comes from the days before.
        need(not crosses or latched == state, f"the latch on AAPL is not the loop's on {day}")
        need(
            top is None or (highest is not None and math.isclose(highest, top, rel_tol=TOLERANCE)),
            f"highest_since on AAPL is not the loop's on {day}",
        )
    if not crosses:
        raise Skip("AAPL has too few daily bars yet: open its chart, then run this again")
    return (
        f"a latch and the high since a cross of the SMA 50 on AAPL are a plain loop's on "
        f"{fmt(len(days), 'count')} days, with {fmt(crosses, 'count')} crosses"
    )


def _watch_board(api: Api) -> str:
    """The Watch board (LK8): what each row still needs, the condition that blocks it, and every
    distance's sign and % against its two sides."""
    rows = [r for r in api.get("/board")["rows"] if r["conditions"]]
    read = [r for r in rows if r["groups"]]
    if not read:
        raise Skip("no watcher's row was read since the update: open the Watch board after a check")
    holds = blocked = measured = 0
    for r in read:
        at = f"{r['symbol']} {r['interval']}"
        need((r["needed"] == 0) == all(g["met"] for g in r["groups"]), f"{at}: needed and groups")
        for c in r["conditions"]:
            gap, left, right = c["gap"], c["left"], c["right"]
            if gap is None:
                continue
            need(gap <= 0 if c["met"] else gap >= 0, f"{at}: a distance on the wrong side")
            need(
                math.isclose(abs(gap), abs(left - right), rel_tol=TOLERANCE, abs_tol=TOLERANCE),
                f"{at}: a distance is not its sides'",
            )
            if right == 0:
                need(c["pct"] is None, f"{at}: a % of 0")
            else:
                pct = 100 * gap / abs(right)
                need(
                    math.isclose(c["pct"], pct, rel_tol=TOLERANCE, abs_tol=TOLERANCE),
                    f"{at}: a distance's %",
                )
        holds += r["needed"] == 0
        if r["deciding"] is not None:
            need(r["needed"] != 0, f"{at}: the rule holds and a condition blocks it")
            blocked += 1
            measured += r["conditions"][r["deciding"]]["sigma"] is not None
    return (
        f"{fmt(len(read), 'count')} rows read: {fmt(holds, 'count')} hold, "
        f"{fmt(blocked, 'count')} with the condition that blocks, {fmt(measured, 'count')} of them "
        f"measured in sigma; {fmt(len(rows) - len(read), 'count')} not read since the update"
    )


def _rule_rows(api: Api) -> list[dict[str, Any]]:
    """The Watch board's rows whose rule can be drawn: read, and not a state machine's (LK14)."""
    rows = [
        r
        for r in api.get("/board")["rows"]
        if r["groups"] and r["bar"] is not None and r.get("machine") is None
    ]
    if not rows:
        raise Skip("no watcher's row was read since the update: open the Watch board after a check")
    return rows


def _logic_analyzer(api: Api) -> str:
    """The Logic analyzer (LK9) on the Watch board's rows: the rule's lane on a row's last closed
    bar is the board's verdict, and a firing is marked in the log where the log has it."""
    rows = _rule_rows(api)
    log = api.get("/alerts")["log"]
    fired = would = swallowed = 0
    for r in rows[:LANE_ROWS]:
        at = f"{r['symbol']} {r['interval']}"
        of = {"kind": "watcher", "alert_id": r["alert_id"]}
        start = r["bar"] - BENCHMARK_DAYS * DAY_S
        body = {"symbol": r["symbol"], "of": of, "start": start, "end": r["bar"]}
        out = api.post("/lanes", body)
        need(bool(out["lanes"]) and out["closed"] == len(out["time"]), f"{at}: no closed lanes")
        holds = out["lanes"][0]["states"][-1] == "1"
        need(holds == (r["needed"] == 0), f"{at}: the rule's lane is not the board's verdict")
        need(len(out["lanes"]) <= MAX_LANES, f"{at}: more than {MAX_LANES} lanes")
        times = set(out["time"])
        logged = {
            f["bar"]
            for f in log
            if (f["alert_id"], f["symbol"]) == (r["alert_id"], r["symbol"]) and f["bar"] in times
        }
        marked = {out["time"][m["at"]] for m in out["marks"] if m["kind"] == "fired"}
        need(marked == logged, f"{at}: the marks of the log are not the log's bars")
        fired += len(marked)
        would += sum(m["kind"] == "would" for m in out["marks"])
        swallowed += sum(m["kind"] == "swallowed" for m in out["marks"])
    return (
        f"{fmt(min(len(rows), LANE_ROWS), 'count')} of {fmt(len(rows), 'count')} rows in lanes: "
        f"{fmt(fired, 'count')} firings in the log, {fmt(would, 'count')} would have fired, "
        f"{fmt(swallowed, 'count')} became true and did not fire"
    )


def _phase_plane(api: Api) -> str:
    """The phase plane (LK10) on the Watch board's rows: the last bar's point is in the shaded
    region when the board says that the rule holds, and only then. A rule by the age of its bar is
    left out: the board read it at the check, the plane at the bar."""
    rows = [r for r in _rule_rows(api) if "Age (days)" not in str(r["conditions"])]
    if not rows:
        raise Skip("no watcher's row was read but those by the age of a bar")
    drawn = inside = blocked = 0
    for r in rows[:LANE_ROWS]:
        at = f"{r['symbol']} {r['interval']}"
        body = {
            "symbol": r["symbol"],
            "of": {"kind": "watcher", "alert_id": r["alert_id"]},
            "at": {"time": r["bar"], "interval": r["interval"]},
        }
        status, out = api.answer("POST", "/plane", body)
        if status == 422:  # noqa: PLR2004 - a rule that compares no numbers has no plane
            continue
        need(status < 400, f"{at}: HTTP {status}")  # noqa: PLR2004 - HTTP's error range
        holds = r["needed"] == 0
        need((out["met"][-1] == "1") == holds, f"{at}: the plane's verdict is not the board's")
        (x, dx), (y, dy) = (
            (out[k]["values"][-1], (out[k]["hi"] - out[k]["lo"]) / PLANE_STEPS) for k in ("x", "y")
        )
        if None in (x, y) or out["met"][-1] == "-":
            continue
        # A slanted edge is drawn in steps: a point within one of it may be on either side.
        room = -1 if holds else 1
        shaded = any(
            a + room * dx <= x <= b - room * dx and c + room * dy <= y <= d - room * dy
            for a, b, c, d in out["region"]
        )
        need(shaded == holds, f"{at}: the rule and the region disagree on the last bar")
        drawn += 1
        inside += shaded
        blocked += any(h["blocks"] for h in out["held"])
    return (
        f"{fmt(drawn, 'count')} of {fmt(min(len(rows), LANE_ROWS), 'count')} rows on a plane: "
        f"{fmt(inside, 'count')} in the region, {fmt(blocked, 'count')} blocked by a condition "
        "that is held"
    )


def _schematic(api: Api) -> str:
    """The schematic (LK12) on the Watch board's rows: the block of the whole rule is the rule's
    lane on every bar of the drawing, and the board's verdict on the last one."""
    rows = _rule_rows(api)
    blocks = wires = bars = 0
    for r in rows[:LANE_ROWS]:
        at = f"{r['symbol']} {r['interval']}"
        rule = {"symbol": r["symbol"], "of": {"kind": "watcher", "alert_id": r["alert_id"]}}
        to = {"time": r["bar"], "interval": r["interval"]}
        start = r["bar"] - BENCHMARK_DAYS * DAY_S
        out = api.post("/schematic", {**rule, "to": to, "start": start})
        whole = out["blocks"][out["root"]]
        if whole["op"] == "held" and len(whole["pins"]) == 1:
            # The watcher's own "held for k bars" (an expression's `held(c, k)` has two pins): the
            # board and the lane are of the rule under it.
            whole = out["blocks"][whole["pins"][0]["block"]]
        states = whole["states"]
        need((states[-1] == "1") == (r["needed"] == 0), f"{at}: the drawing is not the board's")
        lanes = api.post("/lanes", {**rule, "start": start, "end": r["bar"]})
        drawn = dict(zip(out["time"], states, strict=True))
        lane = zip(lanes["time"], lanes["lanes"][0]["states"], strict=True)
        both = [(state, drawn[t]) for t, state in lane if t in drawn]
        need(bool(both), f"{at}: the drawing and the lanes share no bar")
        need(all(a == b for a, b in both), f"{at}: the drawing is not the rule's lane")
        blocks += len(out["blocks"])
        wires += sum(p["block"] is not None for b in out["blocks"] for p in b["pins"])
        bars += len(both)
    return (
        f"{fmt(min(len(rows), LANE_ROWS), 'count')} rows drawn, {fmt(blocks, 'count')} blocks and "
        f"{fmt(wires, 'count')} wires: the whole rule is its lane on {fmt(bars, 'count')} bars"
    )


def _machines(api: Api) -> str:
    """The state machines (LK14) on the Watch board: each symbol's state is one of its watcher's,
    and its bars and those left are the state's time limit."""
    rows = [r for r in api.get("/board")["rows"] if r.get("machine") is not None]
    if not rows:
        raise Skip("no watcher with a state machine was checked yet")
    rules = {a["id"]: a["rule"] for a in api.get("/alerts")["alerts"]}
    unknown = idle = remembered = 0
    for r in rows:
        at, stands = f"{r['symbol']} {r['interval']}", r["machine"]
        if stands["state"] is None:
            unknown += 1
            continue
        if stands["state"] == "Idle":
            idle += 1
            continue
        states = rules[r["alert_id"]]["machine"]["states"]
        named: dict[str, Any] = {s["name"]: s for s in states}
        need(stands["state"] in named, f"{at}: a state its watcher does not have")
        state = named[stands["state"]]
        need(
            stands["left"] >= 1 and stands["bars"] + stands["left"] == state["limit"],
            f"{at}: the bars in the state and those left are not its time limit",
        )
        need(stands["after"] == state["after"], f"{at}: the time limit leads elsewhere")
        remembered += len(stands["remembered"])
    return (
        f"{fmt(len(rows), 'count')} rows of state machines: {fmt(idle, 'count')} in Idle, "
        f"{fmt(len(rows) - idle - unknown, 'count')} on their way with "
        f"{fmt(remembered, 'count')} remembered values, {fmt(unknown, 'count')} not known yet"
    )


def _machine_history(api: Api) -> str:
    """The state machines (LK15) over their history: on a Watch board row's bar the state is the
    board's with its remembered values, each state was left as often as it was entered but for the
    stay that is still open, and the Logic analyzer's lane has the same states."""
    rows = [r for r in api.get("/board")["rows"] if r.get("machine") is not None and r["bar"]]
    if not rows:
        raise Skip("no watcher with a state machine was checked yet")
    bars = entered = never = 0
    for r in rows[:LANE_ROWS]:
        at, stands = f"{r['symbol']} {r['interval']}", r["machine"]
        rule = {"symbol": r["symbol"], "of": {"kind": "watcher", "alert_id": r["alert_id"]}}
        start = r["bar"] - BENCHMARK_DAYS * DAY_S
        to = {"time": r["bar"], "interval": r["interval"]}
        out = api.post("/machine", {**rule, "start": start, "to": to})
        counted = out["coverage"]
        if stands["state"] is not None:  # the whole history may tell a state the check could not
            on = out["states"][-1]
            is_boards = on != "-" and counted["states"][int(on)]["name"] == stands["state"]
            need(is_boards, f"{at}: its state is not the board's")
            for v in stands["remembered"]:
                kept = {k["name"]: k["value"] for k in out["steps"][-1]["remembered"]}
                missing = v["value"] is None
                need(missing == (kept[v["name"]] is None), f"{at}: a value is missing")
        told = sum(s["bars"] for s in counted["states"]) + counted["unknown"]
        need(told == counted["bars"], f"{at}: a bar was not counted once")
        for s in counted["states"][1:]:  # Idle was not entered where the history begins in it
            left = sum(s["moves"]) + s["cancelled"] + s["timed_out"]
            need(s["entries"] == left + s["here"], f"{at}: a state's entries are not its exits")
            entered += s["entries"]
            never += s["entries"] == 0
        lanes = api.post("/lanes", {**rule, "start": start, "end": r["bar"]})
        n = len(out["states"])  # the drawing has the newest 2,000 bars, the lane all of them
        lane = lanes["time"][-n:], lanes["lanes"][0]["states"][-n:]
        need(lane == (out["time"], out["states"]), f"{at}: the lane is not the drawing's states")
        bars += counted["bars"]
    return (
        f"{fmt(min(len(rows), LANE_ROWS), 'count')} state machines over {fmt(bars, 'count')} bars: "
        f"{fmt(entered, 'count')} entries, each left once; {fmt(never, 'count')} states never "
        "reached"
    )


def _held(watchlist: dict[str, Any]) -> list[str]:
    return [s for section in watchlist["sections"] for s in section["symbols"]]


def _phone(api: Api) -> str:
    """The phone's way in (PH1): open when it was set up, and every phone within its 90 days."""
    state = private(api, "/phone", "the phone's way in")
    if state["address"] is None:
        raise Skip("not set up: run scripts/phone-setup, then run this")
    need(state["open"], "set up but shut: close ChartLab and open it again")
    idle = time.time() - 90 * DAY_S
    need(
        all(p["paired"] <= p["seen"] and p["seen"] > idle for p in state["phones"]),
        "a phone past its 90 days",
    )
    return f"open; {fmt(len(state['phones']), 'count')} paired"


CHECKS: list[Check] = [
    Check("2 [M0]", "the backups of app.db and bars.db", _backups),
    Check("65 [AG4]", "a running account's Risk card", _risk_card),
    Check("78 [AG5]", "the Track record's band", _band),
    Check("80 [AG5]", "Compare with another forward record", _compare),
    Check("544 [DT16]", "Odds on a Tel Aviv symbol's intraday bars", _tase_intraday_odds),
    Check(
        "686 [DEF1-DEF11]", "the settings in app.db, a research saved before DEF6", _saved_settings
    ),
    Check("870 [QB4]", "the research universe's facts", _universe_facts),
    Check("872 [QB4]", "the research universe loaded", _universe_loaded),
    Check("876 [QB5+QB9]", "the Relations run's facts", _relations_run),
    Check("904 [QB8]", "the Ranking board", _board),
    Check("910 [QB6]", "Beta, Correlation, Relative Strength's benchmark", _benchmarks),
    Check("928 [QB10]", "Ranking's Spread, gross and net", _spreads),
    Check("931 [QB10]", "a research-only stock's factors card", _research_only_factors),
    Check("944 [QB10c]", "Ranking judged on the later plays", _later_half),
    Check("1249 [AB4]", "the Tel Aviv funds' watchlist in shekels", _funds_watchlist),
    Check("1250 [AB4]", "the funds' daily bars, nothing carried", _fund_bars),
    Check("1251 [AB4]", "Data quality's open days with no bar", _unpriced_days),
    Check("1254 [AB5]", "MFI on crude oil's negative close", _mfi_negative_oil),
    Check("1358 [DEF12]", "a volume profile drawn before DEF12", _old_volume_profiles),
    Check("1363 [DEF13]", "the factor card against Significant factor from |t|", _factor_threshold),
    Check("1449 [UT7]", "the Planner skill's Assumptions", _planner_assumptions),
    Check("1519 [XY11b]", "Find a Tel Aviv security", _tase_search),
    Check("1520 [XY11b]", "a Tel Aviv security's card", _tase_preview),
    Check("1528 [XY12]", "Check splits", _splits),
    Check("1530 [XY13]", "Returns by period and Growth", _ledger_returns),
    Check("1697 [TY10]", "your tracked plans from today", _tracked_plans),
    Check("1701 [TY11]", "Model risk on your newest tracked plan", _model_risk),
    Check("1724 [LK5]", "the Rotation indicator against the map, and your lists", _rotation),
    Check("1733 [RM0]", "Income & tax: the years add up", _tax_years),
    Check("1740 [LK7]", "a band on AAPL's RSI against a loop", _schmitt),
    Check("1750 [RM1]", "The portfolio if sold today, and a simulated sale", _if_sold),
    Check("1756 [LK8]", "the Watch board: what blocks each watcher", _watch_board),
    Check("1765 [LK9]", "the Logic analyzer against the board and the log", _logic_analyzer),
    Check("1773 [RM2]", "The year-end list, and its first line in the simulator", _year_end),
    Check("1789 [RM3]", "The tax papers: Form 1325's columns and the half-years", _tax_papers),
    Check("1803 [LK10]", "the Phase plane against the Watch board", _phase_plane),
    Check("1812 [RM4]", "the portfolio's rules, the US assets and the ledger's health", _guard),
    Check("1825 [LK11]", "a latch and the high since a cross on AAPL against a loop", _memory),
    Check("1839 [RM5]", "the Stress tab: episodes, a shock and the hedge", _stress),
    Check("1846 [LK12]", "the Schematic against the board and the lanes", _schematic),
    Check(
        "1854 [RM7]", "the Decisions tab: the profit's lines and the same money in SPY", _decisions
    ),
    Check("1868 [RM6]", "the VaR on the past and the reverse stress", _tested_var),
    Check("1883 [RM8]", "After each sale: the averages against the list", _past_sales),
    Check("1884 [RM8]", "What it costs: each year, and the commissions of Decisions", _costs),
    Check("1899 [LK14]", "the state machines on the Watch board", _machines),
    Check("1913 [RM9]", "My rules: the counts against the trades listed", _own_rules),
    Check("1923 [LK15]", "the state machines over their history", _machine_history),
    Check("1933 [RM10]", "the employer's shares: units, tax and exposure", _employer),
    Check("1934 [RM10]", "the goals: the odds and the deposit they need", _goals),
    Check("1975 [RM11]", "Form 1324: the year's income from abroad", _form_1324),
    Check("1976 [RM11]", "the way to a goal ends at its odds", _goal_way),
    Check("2028 [QW4]", "the Portfolio's headline against its tabs", _headline),
    Check("2037 [QW5]", "the Holdings map: its squares make the whole", _squares),
    Check("2069 [QW6]", "the market strip: a price and a change for each symbol", _strip),
    Check("2080 [WV1]", "Find on the chart against the RSI's own line", _find),
    Check("2092 [BT1]", "the diversified ETFs, and each last run by its own yardstick", _yardstick),
    Check("2111 [BT3]", "the Portfolio board and the robustness checks", _portfolio_board),
    Check("2122 [WV3]", "Ctrl+K's calculator: the dollar from both sources", _dollar),
    Check(
        "2132 [BT4]", "Agents' Home: the accounts, their stop rules and the failure log", _stages
    ),
    Check("2143 [WV4]", "the wall's change over a year against Sectors", _wall),
    Check("2153 [WV5]", "the way of the money, and the days, against the profit", _value_way),
    Check("2162 [BT5]", "Agents' Home: what waits for you, and why", _home),
    Check("2172 [WV6]", "the page of a day against its square and its causes", _a_day),
    Check("2188 [WV7]", "the page of each symbol held, by the ledger's own names", _a_symbol),
    Check("2197 [WV8]", "where the portfolio's numbers come from, step by step", _explained),
    Check("2238 [CR2]", "an apartment against SPY at constant rates", _constant_rates),
    Check(
        "2247 [CR3]", "what reaches a goal, and the price that is equal, typed back", _typed_back
    ),
    Check("2248 [CR4]", "the return a withdrawal needs, by the law", _return_needed),
    Check("2258 [MX3a]", "the best route in hindsight on three stocks adds up", _hindsight),
    Check(
        "2267 [MX3b]", "its money over time, and its net profit between deposits", _hindsight_line
    ),
    Check("2277 [MX4]", "its limits, and the weights of the portfolio", _hindsight_limits),
    Check("2286 [MX5]", "its ladder, what each input costs, and its deposits", _hindsight_compared),
    Check("2294 [MX6]", "the same plan over other periods, and better days", _hindsight_periods),
    Check("2302 [MX7]", "ways that do not know the future, and lists", _hindsight_known),
    Check("2311 [MX9]", "the surtax, and a study fund first", _hindsight_fund),
    Check("2329 [DH0]", "the portfolio's deepest falls", _falls),
    Check("2335 [DH1]", "the second folder's backups are encrypted", _second_copies),
    Check("2339 [DH2]", "the portfolio's screens asked again", _asked_again),
    Check("2344 [DH3]", "Tel Aviv's holidays against its bars", _tel_aviv_closed),
    Check("2351 [DH4]", "Net worth's parts against the accounts and the lists", _net_worth),
    Check("2357 [DH5]", "The allocation by day against its table", _allocation_days),
    Check("2362 [DH6]", "Today's cards against the pages they come from", _today_home),
    Check("2372 [DH8]", "every background service works, waits or is off", _services),
    Check("2373 [DH8]", "the monthly report against Performance", _month_report),
    Check("2387 [MG2]", "a mortgage repaid early, or its money invested", _mortgage),
    Check("2399 [MG3]", "a mortgage repaid early, from every start in history", _mortgage_history),
    Check("2409 [MG4]", "a mortgage refinanced, today and in every month since 2013", _refinance),
    Check("2457 [TX2]", "The tax year: who takes its tax, and the last days to sell", _tax_year),
    Check("2466 [TX3]", "Now, or wait: both sides of a sale, and the simulator", _now_or_wait),
    Check("2506 [PH1]", "The phone's way in", _phone),
]


def run(
    checks: list[Check], api: Api, after: Callable[[list[str]], None] = lambda _: None
) -> list[str]:
    """One line per check, in order: ``PASS``/``FAIL``/``SKIP``, its steps, its title and the
    reason; ``after`` gets the lines so far."""
    lines: list[str] = []
    for check in checks:
        started = time.monotonic()
        try:
            verdict, reason = "PASS", check.run(api)
        except Fail as fail:
            verdict, reason = "FAIL", str(fail)
        except Skip as skip:
            verdict, reason = "SKIP", str(skip)
        except NotRunningError as error:
            if str(error) != TIMED_OUT:
                raise
            verdict, reason = "FAIL", "ChartLab did not answer in time: it is running but busy"
        except Exception as error:
            verdict, reason = "FAIL", f"the check stopped: {type(error).__name__}"
        took = time.monotonic() - started
        lines.append(f"{verdict}  {check.steps}  {check.title}: {reason} ({took:.0f} s)")
        after(lines)
    return lines


def main(argv: Sequence[str] = ()) -> int:
    reconfigure = getattr(sys.stdout, "reconfigure", None)  # a console's TextIOWrapper
    if reconfigure is not None:
        reconfigure(encoding="utf-8")  # the minus and λ, on Windows too
    parser = argparse.ArgumentParser(description="The demo day, while ChartLab runs.")
    parser.add_argument("--api", default=BASE)
    parser.add_argument("--out", type=Path, default=OUT)
    given = parser.parse_args(argv)
    api, out = Api(sender(given.api), given.api), cast("Path", given.out)

    def save(text: str) -> None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")

    def so_far(lines: list[str]) -> None:
        save("\n".join([*lines, f"\n{len(lines)} of {len(CHECKS)} checks so far."]))

    try:
        lines = run(CHECKS, api, so_far)
    except NotRunningError:
        print(NOT_RUNNING)
        return 2
    failed = sum(line.startswith("FAIL") for line in lines)
    skipped = sum(line.startswith("SKIP") for line in lines)
    total = len(lines)
    lines.append(
        f"\n{total - failed - skipped} PASS, {failed} FAIL, {skipped} SKIP of {total} checks."
    )
    lines.append(
        "Paste this report into the Claude session. The steps for your eye are in the app: Demo "
        "steps, or HANDOFF.md's pending demo."
    )
    text = "\n".join(lines)
    print(text)
    save(text)
    print(f"Saved to {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
