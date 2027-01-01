"""The demo day (OP3, ADR 0210): ``scripts/demo_day.py``'s checks, run on a fake API."""

from __future__ import annotations

import importlib.util
import itertools
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Mapping
from copy import deepcopy
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from app.config import REPO_ROOT
from app.demo.steps import read
from app.models.calc import DEFAULT_CALC
from app.tools.catalog import NotRunningError
from app.tools.http import TIMED_OUT


def _module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("demo_day", REPO_ROOT / "scripts" / "demo_day.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # the dataclasses look their module up
    spec.loader.exec_module(module)
    return module


demo_day: Any = _module()
q: Callable[[str], str] = demo_day.q

#: Values of the user's planted in the answers: no line of the report may show one.
SECRET_NAME, SECRET_SYMBOL, SECRET_AMOUNT = "My Secret Account", "ZZPRIV", 987_654.32
GOAL = "/planner/market/goal"
HINDSIGHT = "/planner/hindsight"
COMPARED = "/planner/hindsight/compare"
PERIODS = "/planner/hindsight/periods"
PERIOD = "/planner/hindsight/period"
KNOWN = "/planner/hindsight/known"
LISTS = "/planner/hindsight/lists"
FUND = "/planner/hindsight/fund"
SECRETS = (SECRET_NAME, SECRET_SYMBOL, "987654", "987,654")
#: A running paper account (its id may hold anything: it is never printed) and a retired one.
RUNNING, RETIRED = f"20261201120000-{SECRET_SYMBOL}", "20261101120000-abcdef"
EVALUATION = f"/agents/{RUNNING}/evaluation"
COMPARE = f"{EVALUATION}?compare={RETIRED}"
SYMBOLS = (
    "AAPL",
    "MSFT",
    "JPM",
    "SPY",
    "TEVA.TA",
    "LUMI.TA",
    "ESLT.TA",
    "CL=F",
    "QQQ",
    *demo_day.FUNDS,
)
QUOTES = f"/quotes?symbols={q('KSM-F74.TA,HRL-F4.TA,MTF-F115.TA')}"
LUMI_BARS = "/bars?symbol=LUMI.TA&interval=1D&limit=50000"
HRL_BARS = "/bars?symbol=HRL-F4.TA&interval=1D&limit=50000"
MTF_BARS = "/bars?symbol=MTF-F115.TA&interval=1D&limit=50000"
HEBREW = f"/symbols/tase?query={q(demo_day.ELBIT_HEBREW)}"
#: A research's name is yours too (it may name a holding): never printed.
OLD_NAME = f"{SECRET_SYMBOL} before DEF6"
OLD_RESEARCH = f"/research/{q(OLD_NAME)}"
RANKING, UNIVERSE, RELATIONS = "/ranking", "/research-universe", "/relations"
#: A tracked plan's name is yours: never printed.
YAHOO_DOLLAR = "/settings/status?fx_source=yahoo"
PHONE = {"id": "a1", "name": "Android", "paired": time.time() - 86_400, "seen": time.time()}
WALL = f"/wall?symbols={q('AAPL,MSFT,NEW')}&range=1Y&points=false"
TRACKED = f"/planner/tracked/{q(SECRET_NAME)}"
TODAY = f"{TRACKED}/today"
STRESS = "/ledger/stress?spy_pct=-20"
DECISIONS = "/ledger/decisions"
WORTH = "/ledger/net-worth"
BY_DAY = "/ledger/allocation/days?dimension=holding"
GROWN = "/ledger/performance?benchmark="
A_DAY = "/ledger/day?day=2026-01-06"
MONTH = "/ledger/month?month=2026-01&benchmark="
DAY_PAGE = "/day?day=2026-01-06"
SYMBOL_PAGE = "/symbol-page?symbol=CHARTED"
EXPLAINED = "/ledger/explain?number=value"
VAR = "/ledger/var"
SALES = "/ledger/sales"
MORTGAGE, FROM_HOLDING = "/planner/mortgage", "/ledger/repay-mortgage"
STARTS, FROM_START = "/planner/mortgage/history", "/ledger/mortgage-history"
REFINANCE, SINCE = "/planner/mortgage/refinance", "/planner/mortgage/refinance/history"
COSTS = "/ledger/costs"
RULES = "/ledger/rules"
EMPLOYER, GOALS = "/ledger/employer", "/ledger/goals"
OVERVIEW = "/ledger/overview"
STRIP = "/quotes?symbols=AAPL%2CSPY"


#: The leaderboard's boards and its 20 diversified ETFs (BT1).
BOARDS = "/leaderboard"
BOARD = f"{BOARDS}/position"
TREND = "/trend-portfolio"
LIFE = "/lifecycle"
ETFS = [f"E{k}" for k in range(20)]


def _board(role: str | None, account: Any, *, passes: bool | None) -> dict[str, Any]:
    """A leaderboard whose last run has one row."""
    row = {"name": SECRET_NAME, "account": account, "passes": passes, "passport": None}
    return {"diversified": list(ETFS), "run": {"config": {"role": role}, "rows": [row]}}


def _portfolio_board() -> dict[str, Any]:
    """The Portfolio board with one row, checked: one test by its Sharpe, one by another rule."""
    tests = [
        {"id": "costs", "passed": True, "kept": 0.5},
        {"id": "shuffled", "passed": False, "kept": None},
    ]
    shares = [{"symbol": "SPY", "share": 0.6}, {"symbol": "IEF", "share": 0.4}]
    row = {"way": "fixed", "shares": shares, "passport": {"keep_pct": 50, "tests": tests}}
    return {"defaults": {"symbols": list(ETFS)}, "run": {"rows": [row]}}


def _paper(account: str, status: str, trend: Any, rule: Any) -> dict[str, Any]:
    """A paper account; one with a stop rule is paused by it."""
    row = {"id": account, "name": SECRET_NAME, "cursor": 1, "status": status, "trend": trend}
    return row | {"stop_rule": rule, "paused_by_rule": rule is not None}


def _life() -> dict[str, Any]:
    """Agents' Home: an idea, the two accounts and a rule that fell."""
    bots: list[dict[str, Any]] = [
        {"id": SECRET_NAME, "name": SECRET_NAME, "kind": kind, "stage": stage}
        | {"waiting": stage != "retired", "needs": [SECRET_NAME], "left": None}
        for kind, stage in (("proposal", "idea"), ("account", "paper"), ("account", "retired"))
    ]
    bots[1]["left"] = 0
    bots[1]["id"], bots[2]["id"] = RUNNING, RETIRED
    fall = {"name": SECRET_NAME, "stage": "holdout", "why": f"Lost {SECRET_AMOUNT}"}
    return {"bots": bots, "failures": [fall]}


def _tested(ahead: str, periods: int, broken: int, verdict: str) -> dict[str, Any]:
    """A walk of the Risk tab's tests, by one method."""
    tested = {"method": "normal", "periods": periods, "broken": broken, "expected": periods / 20}
    return {"ahead": ahead, "start": "2000-01-03", "tested": [tested | {"verdict": verdict}]}


def _row(account: int, value: float, weight: float | None, gain: float | None) -> dict[str, Any]:
    """A holding of the Portfolio's overview."""
    row = {"account_id": account, "symbol": SECRET_SYMBOL, "value": value}
    return row | {"weight_pct": weight, "gain": gain}


def _explanations() -> dict[str, tuple[int, Any]]:
    """Where each number of the overview below comes from (WV8): a step, a rule and sources."""

    def fact(value: float, **more: Any) -> dict[str, Any]:
        return {"label": SECRET_SYMBOL, "value": value} | more

    def summed(value: float) -> tuple[int, Any]:
        half = fact(value / 2, mark="Old: there is no newer close")
        ruled = fact(value / 2, how="rule", parts=[fact(3.0), fact(4.0)])
        return 200, fact(value, how="sum", parts=[half, ruled])

    part = {1: 0.6 * SECRET_AMOUNT, 2: 0.3 * SECRET_AMOUNT, 3: 5.0}
    of = {i: f"&account_id={i}&symbol={q(SECRET_SYMBOL)}" for i in part}
    base = "/ledger/explain?number="
    return {
        EXPLAINED: summed(SECRET_AMOUNT),
        f"{base}day": summed(30.0),
        f"{base}profit": summed(SECRET_AMOUNT - 100.0),
        f"{base}gain": summed(700.0),
        f"{base}gain{of[1]}": summed(700.0),
        f"{base}gain{of[3]}": summed(9.0),
    } | {f"{base}value{of[i]}": summed(value) for i, value in part.items()}


def _tax_year() -> dict[str, tuple[int, Any]]:
    """The tax page of one year (TX2), whose row is the income page's."""
    days = {"safe": "2026-12-30", "safe_settles": "2026-12-31", "trade": "2026-12-31"}
    page: dict[str, Any] = {
        "year": 2026,
        "years": [2026],
        "of": {"year": 2026},
        "due": 0.5 * SECRET_AMOUNT,
        "banks": [{"name": SECRET_NAME, "tax": 0.7 * SECRET_AMOUNT}],
        "own": {"tax": 0.0},
        "between": -0.2 * SECRET_AMOUNT,
        "bank_year": "unknown",
        "venues": [{"days": days, "symbols": [SECRET_SYMBOL]}, {"days": None, "symbols": []}],
    }
    return {
        "/ledger/tax-year": (200, page),
        "/ledger/tax-year?year=2026": (200, page),
        "/ledger/explain?number=year_tax&year=2026": (200, {"value": 0.5 * SECRET_AMOUNT}),
    }


def _wait() -> tuple[int, Any]:
    """Now, or wait (TX3): a holding that saves 500 now and nothing in January."""

    def side(tax: float) -> dict[str, float]:
        return {"gross": SECRET_AMOUNT, "fee": 5.0, "tax": tax, "stays": SECRET_AMOUNT - 5.0 - tax}

    line: dict[str, Any] = {
        "account_id": 1,
        "symbol": SECRET_SYMBOL,
        "units": 5.0,
        "now": side(500.0),
        "now_refused": 1.0,
        "days": [{"turn": "year", "later": side(200.0), "worth": 300.0}],
    }
    return 200, {"lines": [line], "next_income": None, "inflation_pct": 0.0}


def _goal_odds(reached: float, deposit: float) -> dict[str, Any]:
    """A goal's odds, with the deposit it needs."""
    ends = {"low": 0.8 * SECRET_AMOUNT, "median": SECRET_AMOUNT, "high": 2 * SECRET_AMOUNT}
    return {"reached": reached, "deposit": deposit} | ends


def _goal_way(reached: float) -> dict[str, Any]:
    """The way to a goal of today and its day, which ends at ``_goal_odds``."""
    ends = _goal_odds(reached, 0.0)
    ways = {k: [SECRET_AMOUNT, ends[k]] for k in ("low", "median", "high")}
    return {"days": ["2026-12-18", "2036-12-18"]} | ways


def _moved(change: float) -> dict[str, Any]:
    """The Stress tab's answer of one holding that moved by ``change``, all of it measured."""
    line = {"name": SECRET_SYMBOL, "value": SECRET_AMOUNT, "change": change}
    return {"covered": SECRET_AMOUNT, "change": change, "lines": [line]}


def _model_risk() -> dict[str, Any]:
    """Model risk on the tracked plan: five methods ran, two could not (a fresh copy)."""
    return {
        "rows": [
            {"method": "windows", "lasts": 0.9, "error": None},
            *({"method": "x", "lasts": lasts, "error": None} for lasts in (0.75, 0.8, 0.7, 0.6)),
            *({"method": "x", "lasts": None, "error": "cannot run"} for _ in range(2)),
        ],
        "spread": {"lasts": 0.3},
        "depends": True,
    }


ASSUMED = "\nWarnings:\n- a warning\n\nAssumptions:\n- Taxed every year\n"


def _send(answers: Mapping[str, Any]) -> Any:
    """A fake API: the answer of the full URL, else of its path, as ``(status, json)`` or a
    function of the body giving it; anything else is a 404."""

    def send(method: str, url: str, body: Any) -> tuple[int, Any]:
        for key in (url, url.split("?", maxsplit=1)[0]):
            if key in answers:
                answer: Callable[[Any], tuple[int, Any]] | tuple[int, Any] = answers[key]
                return answer(body) if callable(answer) else answer
        return 404, {"title": "Not Found"}

    return send


def _health(api: Any) -> str:
    return str(api.get("/health")["status"])


def _short(api: Any) -> str:
    demo_day.need(False, "too few bars")
    return ""


def _error(api: Any) -> str:
    return str(api.get("/x?symbol=SPY"))


def _bug(api: Any) -> str:
    return {"a": "b"}["key 123456.78"]


def _nothing_yet(api: Any) -> str:
    raise demo_day.Skip("nothing to check yet")


def test_each_check_is_one_line_with_its_verdict() -> None:
    api = demo_day.Api(_send({"/health": (200, {"status": "ok"}), "/x": (500, {"title": "Oops"})}))
    checks = [
        demo_day.Check("1 [A1]", "health", _health),
        demo_day.Check("2 [A2]", "a need", _short),
        demo_day.Check("3 [A3]", "an error", _error),
        demo_day.Check("4 [A4]", "a bug", _bug),
    ]

    lines = demo_day.run(checks, api)

    assert [line.split(" (")[0] for line in lines] == [
        "PASS  1 [A1]  health: ok",
        "FAIL  2 [A2]  a need: too few bars",
        "FAIL  3 [A3]  an error: GET /x: HTTP 500 Oops",
        # A check's bug names its type only: its message may hold a value of yours.
        "FAIL  4 [A4]  a bug: the check stopped: KeyError",
    ]


def test_a_skip_is_a_verdict_of_its_own() -> None:
    check = demo_day.Check("5 [A5]", "a skip", _nothing_yet)

    [line] = demo_day.run([check], demo_day.Api(_send({})))

    assert line.split(" (")[0] == "SKIP  5 [A5]  a skip: nothing to check yet"


def test_a_stopped_app_stops_the_run() -> None:
    def send(method: str, url: str, body: Any) -> tuple[int, Any]:
        raise NotRunningError("not running")

    check = demo_day.Check("1 [A1]", "health", _health)
    with pytest.raises(NotRunningError):
        demo_day.run([check], demo_day.Api(send))


def test_a_slow_answer_fails_its_check_only() -> None:
    def send(method: str, url: str, body: Any) -> tuple[int, Any]:
        raise NotRunningError(TIMED_OUT)

    check = demo_day.Check("1 [A1]", "health", _health)
    [line] = demo_day.run([check], demo_day.Api(send))

    assert line.startswith("FAIL  1 [A1]  health: ChartLab did not answer in time")


def test_a_screen_asked_again_that_takes_long_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(demo_day, "AGAIN_S", -1.0)
    line = _line("2339 [DH2]", _good())
    assert line.startswith("FAIL"), line
    assert "s when it is asked again" in line


def test_a_fund_nav_that_stays_put_a_day_is_not_carried() -> None:
    bars = [_bar(f"2019-08-{d:02d}", 4.0, 4.1, 3.9, 4.0 + d / 1000) for d in range(1, 29)]
    bars += [_bar(f"2019-09-{d:02d}", 4.0, 4.1, 3.9, 4.0 + d / 1000) for d in range(1, 29)]
    bars.append(_bar("2019-09-30", 4.028, 4.028, 4.028, 4.028))  # 1 of 57: the NAV did not move
    line = _line("1250 [AB4]", {**_good(), HRL_BARS: (200, {"bars": bars})})

    assert line.startswith("PASS"), line
    assert "HRL-F4.TA 1, MTF-F115.TA 0" in line


def test_every_check_names_its_steps() -> None:
    for check in demo_day.CHECKS:
        number, _, tag = check.steps.partition(" ")
        assert number.replace(",", "").replace("-", "").isdigit(), check.steps
        assert tag.startswith("["), check.steps
        assert tag.endswith("]"), check.steps


def test_the_checks_go_in_step_order_each_step_numbered_and_tagged() -> None:
    for check in demo_day.CHECKS:
        for step in check.steps.split(", "):
            number, _, tag = step.partition(" ")
            assert number.isdigit(), check.steps
            assert tag.startswith("["), check.steps
            assert tag.endswith("]"), check.steps
    numbers = [int(check.steps.split(" ", 1)[0]) for check in demo_day.CHECKS]
    assert numbers == sorted(numbers)


def test_the_summary_counts_a_skip_apart_and_it_fails_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    answers = {"/health": (200, {"status": "ok"})}
    checks = [
        demo_day.Check("1 [A1]", "health", _health),
        demo_day.Check("2 [A2]", "a skip", _nothing_yet),
    ]
    monkeypatch.setattr(demo_day, "CHECKS", checks)

    def sender(_api: str) -> Any:
        return _send(answers)

    monkeypatch.setattr(demo_day, "sender", sender)
    monkeypatch.setattr(demo_day, "OUT", tmp_path / "demo-day.txt")

    assert demo_day.main() == 0
    assert "1 PASS, 0 FAIL, 1 SKIP of 2 checks." in (tmp_path / "demo-day.txt").read_text("utf-8")

    monkeypatch.setattr(demo_day, "CHECKS", [*checks, demo_day.Check("3 [A3]", "x", _short)])
    assert demo_day.main() == 1
    assert "1 PASS, 1 FAIL, 1 SKIP of 3 checks." in (tmp_path / "demo-day.txt").read_text("utf-8")


def test_the_report_is_written_after_each_check_where_the_app_asks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """DC1: the app reads it while the run goes on, and gives the address and the file."""
    out = tmp_path / "deep" / "day.txt"
    asked: list[str] = []
    seen: list[str | None] = []

    def look(_api: Any) -> str:
        seen.append(out.read_text("utf-8") if out.exists() else None)
        return "looked"

    def sender(api: str) -> Any:
        asked.append(api)
        return _send({})

    monkeypatch.setattr(demo_day, "sender", sender)
    checks = [demo_day.Check(f"{n} [A{n}]", "x", look) for n in (1, 2)]
    monkeypatch.setattr(demo_day, "CHECKS", checks)
    assert demo_day.main(["--api", "http://127.0.0.1:8010/api", "--out", str(out)]) == 0
    assert asked == ["http://127.0.0.1:8010/api"]
    assert seen == [None, "PASS  1 [A1]  x: looked (0 s)\n\n1 of 2 checks so far.\n"]
    assert "2 PASS, 0 FAIL, 0 SKIP of 2 checks." in out.read_text("utf-8")


# --------------------------------------------------------------------------- the real checks


def _odds(body: Any) -> tuple[int, Any]:
    if body["interval"] == "1h":
        detail = "Tel Aviv's sessions are UTC days, not this exchange's: use daily bars"
        return 422, {"title": "Unprocessable Entity", "detail": detail}
    return 200, {"p": 0.5}


def _odds_always(body: Any) -> tuple[int, Any]:
    return 200, {"p": 0.5}


#: XLK's last two points of the map; the check reads the one before the last.
ROTATION_TRAIL = [
    {"time": "2026-12-11", "x": 101.0, "y": 99.0},
    {"time": "2026-12-18", "x": 102.0, "y": 100.5},
]


#: AAPL's RSI on five days (the last, today's, is not compared) and its band of 45 to 55.
BAND_RSI = [None, 40.0, 50.0, 60.0, 50.0, 40.0]
BAND = (None, 1.0, 1.0, 0.0, 0.0, 1.0)


#: Up on the third day, down on the sixth; before the first one the state is the chart's own.
UP, DOWN = "rose(close > sma(50))", "fell(close > sma(50))"
LATCHED, HIGHEST = f"latch({UP}, {DOWN})", f"highest_since({UP}, high)"
MEMORY: dict[str, list[float | None]] = {
    UP: [None, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0],
    DOWN: [None, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0],
    "high": [5.0, 6.0, 7.0, 9.0, 8.0, 7.0, 4.0],
    LATCHED: [0.0, 0.0, 1.0, 1.0, 1.0, 0.0, 0.0],
    HIGHEST: [3.0, 6.0, 7.0, 9.0, 9.0, 9.0, 9.0],
}


def _compute(
    spy: tuple[float | None, ...] = (None, 0.9, 1.0),
    mfi: float = 36.31,
    oil: tuple[str, str] = ("2020-04-17", "2020-04-22"),
    band: tuple[float | None, ...] = BAND,
    rsi: list[float | None] = BAND_RSI,
    memory: dict[str, list[float | None]] | None = None,
) -> Any:
    """``POST /indicators/compute``: AAPL's benchmark lines, none on the others; MFI on oil; the
    RSI and its band; the memories (LK11) and what they read."""
    expressions = {"rsi(14)": rsi, **MEMORY, **(memory or {})}

    def compute(body: Any) -> tuple[int, Any]:
        if body["id"] == "mfi":
            return 200, {"time": list(oil), "outputs": {"mfi": [45.0, mfi]}}
        if body["id"] == "rsi":
            time = [f"2026-12-{day:02}" for day in range(1, 7)]
            return 200, {"time": time, "outputs": {"rsi": [None, 31.0, 29.0, 28.0, 30.0, 25.0]}}
        if body["id"] == "expr":
            values = expressions.get(body["params"]["expression"], list(band))
            time = [f"2026-12-{day:02}" for day in range(1, len(values) + 1)]
            return 200, {"time": time, "outputs": {"value": values}}
        if body["id"] == "rotation":
            time = [p["time"] for p in ROTATION_TRAIL]
            lines = {"strength": [101.0, 102.0], "momentum": [99.0, 100.5]}
            return 200, {"time": time, "outputs": lines}
        lines = {"auto": [None, 1.1, 1.2], "XLK": [None, 1.1, 1.2], "SPY": list(spy)}
        values = lines[body["params"]["benchmark"]] if body["symbol"] == "AAPL" else [None] * 3
        return 200, {"time": [1, 2, 3], "outputs": {body["id"]: values}}

    return compute


def _planned(stdout: str = ASSUMED, code: int = 0) -> Any:
    def planned(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, code, stdout=stdout, stderr="")

    return planned


def _bar(day: str, o: float, h: float, low: float, c: float) -> dict[str, Any]:
    return {"time": day, "open": o, "high": h, "low": low, "close": c, "volume": 0}


def _quality(unpriced: int, open_days: int) -> tuple[int, Any]:
    series = [
        {"series": "1D", "unpriced_days": unpriced, "open_days": open_days},
        {"series": "1h", "unpriced_days": None, "open_days": None},
    ]
    return 200, {"series": series}


def _factors(symbol: str, sentence: str, t: float = 3.1) -> tuple[int, Any]:
    """A factor card, its labels and sentence worded as ``app.analysis.factors``'s."""
    rows = [
        {"factor": "alpha", "label": "Alpha", "t": 4.0},
        {"factor": "market", "label": "The market", "t": t},
        {"factor": "size", "label": "Size (small caps)", "t": 0.5},
    ]
    return 200, {"subject": symbol, "significant": 2.0, "sentence": sentence, "rows": rows}


def _test(feature: str, gross: list[float], net: list[float]) -> dict[str, Any]:
    return {"feature": feature, "h": 20, "gross": gross, "net": net}


def _candidate(symbol: str, levels: tuple[float, float, float], passed: bool) -> dict[str, Any]:
    stop, entry, target = levels
    odds = {"p": 0.55, "e_r": 0.2, "e_r_low": 0.1, "e_r_high": 0.3} if passed else {}
    return {
        "symbol": symbol,
        "stop": stop,
        "entry": entry,
        "target": target,
        "p": None,
        "e_r": None,
        "e_r_low": None,
        "e_r_high": None,
        **odds,
        "units": 10 if passed else 0,
        "check": {"passed": passed, "loss": SECRET_AMOUNT},
        "labelled": 120 if passed else 80,
        "beats_constant": True if passed else None,
    }


def _good() -> dict[str, Any]:
    """Every path the checks read, answered so that each check passes, the user's values planted."""
    quant = {
        "relations_window": 250,
        "fdr_method": "bh",
        "fdr_q": 0.1,
        "break_coverage": 0.95,
        "factor_t": 2.0,
    }
    backups = [
        {"name": "app-20261219T120000Z.db", "kind": "app", "time": 1_797_681_600},
        {"name": "app-20261218T120000Z.db", "kind": "app", "time": 1_797_595_200},
        {"name": "bars-20261214T120000Z.db", "kind": "bars", "time": 1_797_249_600},
        {"name": "app-v1-to-v2-20261101T120000Z.db", "kind": "app", "time": 1_900_000_000},
    ]
    now = {"legs": [{"target": 0.6}, {"target": 0.4}]}
    risk = {
        "exposure_pct": 0.4,
        "drawdown_pct": -0.02,
        "largest_pct": 0.2,
        "largest_symbol": SECRET_SYMBOL,
        "positions": 3,
        "blocked": {SECRET_SYMBOL: SECRET_AMOUNT},
        "trimmed": {},
    }
    compare = {
        "note": None,
        "enough": {"ok": True},
        "mine": SECRET_AMOUNT,
        "theirs": 0.05,
        "mine_sharpe": 1.2,
        "theirs_sharpe": 0.8,
        "psr": 0.9,
    }
    universe = {
        "members": 745,
        "current": 503,
        "past": 242,
        "sectors": [{"name": f"S{i}", "members": 45} for i in range(11)],
        "unknown_sector": 250,
        "as_of": "2026-08-18",
        "since": "2016-01-01",
        "etfs": 11,
        "etfs_loaded": 11,
        "loading": True,
        "queued": 0,
        "loaded": 744,
        "from_alpaca": 12,
        "missing": 1,
        "missing_members": [{"symbol": "ABC", "reason": "Yahoo has no bars"}],
        "past_missing_share": 0.05,
        "failing": 0,
    }
    relations = {
        "as_of": "2026-12-18",
        "stocks": 500,
        "members": 503,
        "window": 250,
        "fdr_method": "bh",
        "fdr_q": 0.1,
        "coverage": 0.95,
        "measured": 400,
        "covered": 378,
        "signals": 3,
        "edge": 2.1,
        "left_out": [{"count": 5, "reason": "too few days"}],
        "breaks": [{"symbol": "AAPL"}, {"symbol": "ZTS"}],
    }
    ranking = {
        "gate": True,
        "horizon": 20,
        "board_note": "",
        "board": [
            _candidate("AAPL", (190.0, 200.0, 220.0), passed=True),
            _candidate("MSFT", (400.0, 410.0, 430.0), passed=False),
        ],
        "skipped": [{"symbol": "JPM", "why": "no odds"}],
        "regime": [{"name": "trend", "kept": 300, "scored": 400}],
        "features": [{"id": "momentum", "sign": 1}, {"id": "vol", "sign": -1}],
        "composite": [_test("composite", [-0.01, 0.0, 0.02], [-0.012, -0.001, 0.017])],
        "tests": [_test("vol", [0.02, 0.0, -0.01], [0.018, -0.001, -0.012])],
        "cost_bps": 10,
    }
    symbols = [
        {
            "symbol": s,
            "name": demo_day.BOND_FUND_NAME if s == "HRL-F4.TA" else f"{s} Ltd",
            "decimals": 4 if s in demo_day.BOND_FUNDS else 2,
        }
        for s in SYMBOLS
    ]
    funds = demo_day.FUNDS
    watchlists = [
        {"name": "Mine", "sections": [{"symbols": [SECRET_SYMBOL]}]},
        {
            "name": demo_day.FUNDS_LIST,
            "sections": [{"symbols": list(funds[:5])}, {"symbols": list(funds[5:])}],
        },
    ]
    eslt = {
        "info": {"name": "Elbit Systems", "decimals": 2},
        "first": "2002-01-02",
        "bars": 5215,
        "dropped": 44,
        "unpriced_days": 300,
        "open_days": 6000,
    }
    bond = {
        "info": {"name": demo_day.BOND_FUND_NAME, "decimals": 4},
        "first": "2019-08-01",
        "dropped": 3,
        "unpriced_days": 40,
        "open_days": 1800,
    }
    held = {"account_id": SECRET_NAME, "symbol": SECRET_SYMBOL, "amount": SECRET_AMOUNT}
    split = {"account_id": SECRET_NAME, "symbol": SECRET_SYMBOL, "day": "2024-06-10"}
    performance = {
        "days": ["2024-01-02", "2024-01-03"],
        "periods": [
            {"name": "Since start", "twr": 0.1, "twr_yearly": 0.08},
            {"name": "Year to date", "twr": SECRET_AMOUNT, "twr_yearly": None},
        ],
        # The first buy cost its fee: the growth starts at 100 and that day's return.
        "value": [995.0, 1100.0],
        "invested": [1000.0, 1000.0],
        "growth": [0.995, 1.1],
        "benchmark": "SPXTR",
        "benchmark_growth": [1.0, 1.02],
    }
    answers: dict[str, Any] = {
        "/backups": (
            200,
            {
                "backups": backups,
                "warning": None,
                "mirror": f"C:/Users/{SECRET_NAME}",
                "encrypts": True,
                "plain": 0,
            },
        ),
        "/accounts": (
            200,
            [
                _paper(RUNNING, "paused", {"way": "fixed"}, {"sessions": 60, "need": 60}),
                _paper(RETIRED, "retired", None, None),
            ],
        ),
        f"/accounts/{RUNNING}": (200, {"name": SECRET_NAME, "risk": risk, "now": now}),
        LIFE: (200, _life()),
        EVALUATION: (
            200,
            {
                "band": {"status": "ready", "p50": [SECRET_AMOUNT]},
                "candidates": [{"id": RETIRED, "name": SECRET_NAME}],
                "compare": None,
            },
        ),
        COMPARE: (200, {"compare": compare}),
        "/bars?symbol=LUMI.TA&interval=1h&limit=1": (
            200,
            {"bars": [{"time": 1_797_584_400, "close": 3500.0}]},
        ),
        "/bars?symbol=LUMI.TA&interval=1D&limit=1": (
            200,
            {"bars": [{"time": "2026-12-18", "close": 3500.0}]},
        ),
        "/odds": _odds,
        "/settings": (
            200,
            {
                "revision": 7,
                "settings": {
                    "quant": quant,
                    "portfolio": {"goal_odds_pct": 80.0},
                    "general": {"strip": {"show": True, "symbols": ["AAPL", "SPY", "GONE"]}},
                    "planner": {"gains_tax_pct": 25.0, "dividend_tax_pct": 25.0},
                    "calculations": {"risk_free_pct": 2.0, "cash_interest": True},
                    "market_data": {"fx_source": "boi"},
                },
            },
        ),
        "/settings/status?fx_source=boi": (200, {"usd_ils": {"day": "2026-12-23", "rate": 3.2}}),
        YAHOO_DOLLAR: (200, {"usd_ils": {"day": "2026-12-24", "rate": 3.216}}),
        "/sectors/returns?basis=total": (
            200,
            {
                "groups": [
                    {
                        "members": [
                            {"symbol": "AAPL", "returns": {"1Y": 0.12}},
                            {"symbol": "MSFT", "returns": {"1Y": -0.03}},
                            {"symbol": "NEW", "returns": {"1Y": None}},
                        ]
                    }
                ]
            },
        ),
        WALL: (
            200,
            [
                {"symbol": "AAPL", "change": 0.12},
                {"symbol": "MSFT", "change": -0.03},
                {"symbol": "NEW", "change": None},
            ],
        ),
        BOARD: (200, _board("beat", {"strategy": {}}, passes=False)),
        f"{BOARDS}/long_term": (200, _board(None, None, passes=None)),
        f"{BOARDS}/swing": (200, {"run": None}),
        f"{BOARDS}/day": (200, {"run": None}),
        TREND: (200, _portfolio_board()),
        **{f"/bars?symbol={s}&interval=1D&limit=1": (200, {"bars": [{}]}) for s in ETFS},
        "/research": (
            200,
            [
                {"name": OLD_NAME, "updated_at": "2026-12-01T00:00:00Z"},
                {"name": "after DEF6", "updated_at": "2026-12-10T00:00:00Z"},
            ],
        ),
        OLD_RESEARCH: (
            200,
            {"research": {"result": {"calc": DEFAULT_CALC.model_dump(mode="json")}}},
        ),
        UNIVERSE: (200, universe),
        RELATIONS: (200, {"result": relations, "stale": False}),
        RANKING: (200, {"result": ranking, "stale": False}),
        "/indicators/compute": _compute(),
        # The newest day may be forming: Find leaves it out, the RSI's line does not.
        "/occurrences": (200, {"time": ["2026-12-03"], "bars": 5, "extended": False}),
        "/sectors/rotation": (
            200,
            {
                "points": [
                    {"symbol": "XLK", "quadrant": "leading", "trail": ROTATION_TRAIL},
                    {"symbol": SECRET_SYMBOL, "quadrant": None, "trail": []},
                ],
                "converted": [SECRET_SYMBOL],
            },
        ),
        "/board": (200, {"rows": _board_rows()}),
        "/alerts": (
            200,
            {
                "log": [
                    {"alert_id": "w1", "symbol": "AAPL", "bar": "2026-12-11"},
                    {"alert_id": "w1", "symbol": "AAPL", "bar": "2019-01-02"},  # long before
                    {"alert_id": "w1", "symbol": SECRET_SYMBOL, "bar": "2026-12-10"},
                ],
                "alerts": [
                    {
                        "id": "m1",
                        "rule": {
                            "machine": {
                                "states": [{"name": "Pullback", "limit": 20, "after": "Idle"}]
                            }
                        },
                    }
                ],
            },
        ),
        "/lanes": (
            200,
            {
                "time": ["2026-12-09", "2026-12-10", "2026-12-11"],
                "closed": 3,
                "lanes": [{"states": "101"}],
                "marks": [{"at": 0, "kind": "swallowed"}, {"at": 2, "kind": "fired"}],
            },
        ),
        "/machine": (200, _over_history()),
        "/plane": (200, _plane()),
        "/schematic": (
            200,
            {
                "time": ["2026-12-10", "2026-12-11"],
                "root": 1,
                "blocks": [
                    {"op": "close", "states": None, "pins": []},
                    {"op": ">", "states": "01", "pins": [{"block": 0}, {"block": None}]},
                ],
            },
        ),
        "/symbols": (200, symbols),
        "/relations/factors?symbol=ZTS": _factors(
            "ZTS", "ZTS's return is mostly the market: 60% of it."
        ),
        "/relations/factors?symbol=AAPL": _factors(
            "AAPL", "AAPL's return is mostly the market: 70% of it."
        ),
        "/relations/factors?symbol=MSFT": _factors(
            "MSFT", "MSFT leans to the market, but they explain less than half of its return."
        ),
        "/relations/factors?symbol=JPM": _factors(
            "JPM",
            "No factor is significant for JPM (|t| under 2.00): the regression cannot tell where "
            "its return comes from.",
            t=1.0,
        ),
        "/health": (200, {"offline": False, "attention": 0}),
        "/phone": (200, {"address": SECRET_NAME, "open": True, "code": None, "phones": [PHONE]}),
        "/status": (
            200,
            {
                "services": [
                    {"name": "News", "state": "working"},
                    {"name": "Telegram", "state": "off"},
                ]
            },
        ),
        MONTH: (
            200,
            {
                "end": "2026-01-06",
                "way": {"start": 100.0, "value": SECRET_AMOUNT},
                "value": [100.0, SECRET_AMOUNT],
                "profit": SECRET_AMOUNT - 100.0,
                "lines": [{"total": SECRET_AMOUNT - 100.0}],
                "transactions": [{"day": "2026-01-05"}, {"day": "2026-01-06"}],
            },
        ),
        "/watchlists": (200, {"watchlists": watchlists}),
        QUOTES: (
            200,
            [
                {"symbol": "KSM-F74.TA", "last": 412.3},
                {"symbol": "HRL-F4.TA", "last": 4.1234},
                {"symbol": "MTF-F115.TA", "last": 3.9876},
            ],
        ),
        "/calendar": (
            200,
            {
                "events": [
                    {"date": "2026-04-22", "source": "tase", "symbol": None},
                    {"date": "2026-07-03", "source": "nyse", "symbol": None},
                ],
                "known": {"us_macro": {"start": "2027-01-01", "end": "2999-12-31"}},
            },
        ),
        "/today": (
            200,
            {
                "upcoming": {
                    "start": "2026-04-20",
                    "end": "2026-07-04",
                    "events": [
                        {"date": "2026-04-22", "source": "tase", "symbol": None},
                        {"date": "2026-05-01", "source": "yahoo", "symbol": SECRET_SYMBOL},
                        {"date": "2026-07-03", "source": "nyse", "symbol": None},
                    ],
                }
            },
        ),
        LUMI_BARS: (
            200,
            {
                "bars": [
                    {"time": "2026-04-21", "volume": 9},
                    {"time": "2026-04-22", "volume": 0},
                    {"time": "2026-07-03", "volume": 9},
                ]
            },
        ),
        HRL_BARS: (
            200,
            {
                "bars": [
                    _bar("2019-08-01", 4.0, 4.1, 3.9, 4.05),
                    _bar("2019-08-02", 4.05, 4.06, 4.0, 4.02),
                ]
            },
        ),
        MTF_BARS: (200, {"bars": [_bar("2023-02-01", 3.0, 3.1, 2.9, 3.05)]}),
        "/data-quality?symbol=HRL-F4.TA": _quality(40, 1800),
        "/data-quality?symbol=AAPL": _quality(1, 2500),
        "/data-quality?symbol=TEVA.TA": _quality(500, 2500),
        "/learn/mfi": (200, {"markdown": "## Limits\n\nA price below zero, as oil's in 2020."}),
        "/symbols/tase?query=Elbit": (
            200,
            [
                {"symbol": "ESLT.TA", "name": "Elbit Systems", "type": "stock", "known": True},
                {"symbol": "ELRL.TA", "name": "Elbit Imaging", "type": "stock", "known": False},
            ],
        ),
        "/symbols/tase?query=1146356": (200, []),
        HEBREW: (200, []),
        "/symbols/tase?query=TA-125": (
            200,
            [{"symbol": "KSM-F74.TA", "name": "KSM TA-125", "type": "fund", "known": True}],
        ),
        "/symbols/tase/ESLT.TA": (200, eslt),
        "/symbols/tase/HRL-F4.TA": (200, bond),
        "/ledger/transactions": (200, [{**held, "day": "2024-01-02", "kind": "buy"}]),
        "/ledger/splits": (
            200,
            {
                "proposals": [{**split, "ratio": 10.0, "currency": "USD"}],
                "employer": [],
                "warnings": [],
            },
        ),
        "/ledger/performance": (200, performance),
        "/ledger/income": (
            200,
            {
                "losses": {"set_off": True, "carry": True, "pro_rata_credit": False},
                "securities": [{"symbol": SECRET_NAME, "checked": False}],
                "years": [
                    {
                        "year": 2025,
                        "net": -SECRET_AMOUNT,
                        "against_dividends": 100.0,
                        "foreign_left": 25.0,
                        "carried_in": 0.0,
                        "taxable": 0.0,
                        "tax": 0.0,
                        "carried_out": SECRET_AMOUNT - 100.0,
                    }
                ],
            },
        ),
        "/ledger/if-sold": (
            200,
            {
                "value": SECRET_AMOUNT,
                "fees": 10.0,
                "tax": 500.0,
                "after_tax": SECRET_AMOUNT - 510.0,
                "holdings": [
                    {"account_id": 1, "symbol": SECRET_SYMBOL, "tax": 500.0, "value": SECRET_AMOUNT}
                ],
            },
        ),
        "/ledger/allocation": (
            200,
            {
                "total": SECRET_AMOUNT,
                "dimensions": {"holding": [{"name": SECRET_SYMBOL, "value": SECRET_AMOUNT - 5.0}]},
            },
        ),
        BY_DAY: (
            200,
            {
                "days": ["2026-01-06"],
                "groups": [{"name": SECRET_SYMBOL, "values": [SECRET_AMOUNT - 5.0]}],
                "rest": {"name": "2 others", "values": [5.0]},
            },
        ),
        "/ledger/holdings": (
            200,
            {
                "holdings": [
                    {
                        "account_id": 1,
                        "symbol": SECRET_SYMBOL,
                        "units": 5.0,
                        "has_bars": True,
                        "chart_symbol": "CHARTED",
                    }
                ]
            },
        ),
        SYMBOL_PAGE: (
            200,
            {
                "names": ["OTHER", SECRET_SYMBOL],
                "fired": [{}],
                "fired_count": 3,
                "watched": [{"symbol": "CHARTED"}],
            },
        ),
        **_explanations(),
        **_tax_year(),
        "/ledger/wait": _wait(),
        "/ledger/sale": (200, {"now": {"tax": 500.0}, "january": {"tax": 200.0}}),
        "/ledger/year-end": (
            200,
            {
                "lines": [
                    {
                        "account_id": 1,
                        "symbol": SECRET_SYMBOL,
                        "units": 5.0,
                        "saving": -500.0,
                        "at_risk": SECRET_AMOUNT,
                    }
                ],
                "nothing": [],
                "together": {"loss": SECRET_AMOUNT, "used": SECRET_AMOUNT - 10.0, "left": 10.0},
            },
        ),
        "/ledger/risk": (
            200,
            {
                "checks": [
                    {
                        "rule": "holding",
                        "name": SECRET_SYMBOL,
                        "value": 0.7,
                        "threshold": 0.2,
                        "again_below": 0.19,
                        "fired": True,
                        "speaks": True,
                        "told": "2026-12-18",
                    },
                    {
                        "rule": "us_assets",
                        "name": "",
                        "value": SECRET_AMOUNT,
                        "threshold": 60_000.0,
                        "again_below": 57_000.0,
                        "fired": True,
                        "speaks": False,
                        "told": None,
                    },
                ],
                "checked": "2026-12-18",
                "us_assets": {
                    "lines": [{"symbol": SECRET_SYMBOL, "value": SECRET_AMOUNT, "checked": False}],
                    "total": SECRET_AMOUNT,
                },
                "idle_cash": {"ils": SECRET_AMOUNT, "rate": 0.04, "earns": SECRET_AMOUNT * 0.04},
            },
        ),
        STRESS: (
            200,
            {
                "holdings": [
                    {"symbol": SECRET_SYMBOL, "parts": [{"how": None}, {"how": "beta"}]},
                ],
                "episodes": [
                    {"id": "us-1973", "played": None},
                    {"id": "us-2022", "played": _moved(-0.1) | {"low": -0.2}},
                ],
                "shock": _moved(-0.15),
                "hedge": {"none": 0.15, "full": 0.17, "least": 0.14},
                "excluded": [{"name": SECRET_NAME, "value": SECRET_AMOUNT}],
            },
        ),
        VAR: (
            200,
            {
                "level": 0.95,
                "today": [_tested("day", 1000, 52, "holds"), _tested("week", 400, 33, "low")],
                "was": [_tested("day", 100, 2, "holds")],
            },
        ),
        "/ledger/stress": (
            200,
            {"reverse": _moved(-0.2) | {"loss": 0.2}, "reverse_note": None},
        ),
        DECISIONS: (
            200,
            {
                "days": ["2026-01-05", "2026-01-06"],
                "contributions": [
                    {
                        "kind": "holding",
                        "name": SECRET_SYMBOL,
                        "total": SECRET_AMOUNT,
                        "fees": -SECRET_AMOUNT / 100,
                    },
                    {"kind": "fund", "name": SECRET_NAME, "total": -100.0, "fees": -9.0},
                ],
                "profit": SECRET_AMOUNT - 100.0,
                "way": {
                    "start": 0.0,
                    "put_in": 100.0,
                    "prices": SECRET_AMOUNT - 60.0,
                    "dollar": -30.0,
                    "dividends": 20.0,
                    "interest": 0.0,
                    "fees": -25.0,
                    "tax": -5.0,
                    "value": SECRET_AMOUNT,
                    "sale_tax": -500.0,
                    "sale_fees": -10.0,
                },
                "to_index": {"mine": SECRET_AMOUNT, "theirs": 50.0},
                "ahead_index": [0.0, SECRET_AMOUNT - 50.0],
                "evidence_index": {"months": 24, "low": -0.1, "high": 0.2, "told": False},
                "years": [{"year": 2026}],
                "after_tax": None,
            },
        ),
        SALES: (
            200,
            {
                "min_sales": 2,
                "sales": [
                    {
                        "symbol": SECRET_SYMBOL,
                        "amount": SECRET_AMOUNT,
                        "back": back,
                        "after": [
                            {"months": 1, "sold": sold, "into": 0.03, "index": 0.04},
                            {"months": 12, "sold": sold, "into": None, "index": None},
                        ],
                    }
                    for back, sold in ((False, 0.01), (False, 0.02), (True, 0.5))
                ],
                "means": [
                    {"months": 1, "against": "into", "n": 2, "windows": 2, "mean": 0.015},
                    {"months": 1, "against": "index", "n": 2, "windows": 2, "mean": 0.025},
                    {"months": 12, "against": "into", "n": 0, "windows": 0, "mean": None},
                    {"months": 12, "against": "index", "n": 0, "windows": 0, "mean": None},
                ],
            },
        ),
        "/ledger/theses": (
            200,
            {
                "symbols": [
                    {"symbol": SECRET_SYMBOL, "held": True, "versions": [{"why": "Cheap"}]},
                    {"symbol": SECRET_SYMBOL, "held": True, "versions": []},
                    {"symbol": SECRET_SYMBOL, "held": False, "versions": [{"why": "Cheap"}]},
                ]
            },
        ),
        RULES: (
            200,
            {
                "rules": [
                    {
                        "rule": rule,
                        "value": value,
                        "since": {"kept": since, "broke": 1, "unread": 0},
                        "before": {"kept": 4 - since, "broke": 0, "unread": unread},
                    }
                    for rule, value, since, unread in (
                        ("weight", 20.0, 1, 2),
                        ("pace", 3.0, 2, 2),
                        ("held", 90.0, 1, 0),
                        ("fall", None, 9, 0),
                    )
                ],
                "breaches": [
                    {
                        "symbol": SECRET_SYMBOL,
                        "reason": reason,
                        "broken": [{"rule": rule, "since": True} for rule in rules],
                    }
                    for reason, rules in (("Sure of it", ("weight", "pace")), ("", ("held",)))
                ],
            },
        ),
        EMPLOYER: (
            200,
            {
                "awards": [
                    {
                        "symbol": SECRET_SYMBOL,
                        "units": 160,
                        "sold": 10,
                        "held": 90,
                        "unvested": 60,
                        "value": SECRET_AMOUNT,
                        "unvested_value": 100.0,
                    }
                ],
                "value": SECRET_AMOUNT,
                "unvested_value": 100.0,
                "tax": 7654.32,
                "after_tax": 980000.0,
                "income_known": True,
                "exposure": [
                    {
                        "kind": "employer",
                        "name": SECRET_SYMBOL,
                        "cells": [None, {"share": 0.3}, {"share": 0.4}],
                    }
                ],
            },
        ),
        GOALS: (
            200,
            {
                "goals": [
                    {
                        "id": 7,
                        "name": SECRET_NAME,
                        "deposit": 2000.0,
                        "outlook": {
                            "months": 120,
                            "past": 312,
                            "history": _goal_odds(0.86, 1500.0),
                            "cautious": _goal_odds(0.7, 2600.0),
                        },
                    },
                    {"name": SECRET_NAME, "deposit": 0.0, "outlook": None},
                ]
            },
        ),
        **{
            f"{GOALS}/7/path?cautious={flag}": (200, _goal_way(reached))
            for flag, reached in (("false", 0.86), ("true", 0.7))
        },
        COSTS: (
            200,
            {
                "years": [
                    {
                        "commissions": SECRET_AMOUNT / 100,
                        "conversions": None,
                        "account_fees": 5.0,
                        "fund_fees": 7.0,
                        "management": 0.0,
                        "total": SECRET_AMOUNT / 100 + 12.0,
                    }
                ],
                "funds": [
                    {"symbol": SECRET_SYMBOL, "fee_pct": 0.03, "checked": True},
                    {"symbol": SECRET_SYMBOL, "fee_pct": None, "checked": False},
                ],
                "no_fee": [SECRET_NAME],
            },
        ),
        "/ledger/health": (200, {"issues": [{"kind": "no_price", "symbol": SECRET_SYMBOL}]}),
        "/ledger/tax-papers": (
            200,
            {
                "rate_pct": 25.0,
                "abroad": {
                    "lines": [
                        {
                            "kind": kind,
                            "income_field": field,
                            "country": country,
                            "symbols": [SECRET_SYMBOL],
                            "gross": SECRET_AMOUNT,
                            "set_off": 0.0,
                            "income": SECRET_AMOUNT,
                        }
                        for kind, field, country in (
                            ("dividends", 462, "US"),
                            ("interest", 457, None),
                            ("sales", 439, "US"),
                        )
                    ],
                    "income": 2 * SECRET_AMOUNT,
                },
                "accounts": [{"account_id": 1, "withholds": False, "assumed": True}],
                "tables": [
                    {
                        "half": 1,
                        "gain": 2 * SECRET_AMOUNT,
                        "rows": [
                            {
                                "symbol": SECRET_SYMBOL,
                                "cost": 10 * SECRET_AMOUNT,
                                "rise": 1.2,
                                "adjusted": 12 * SECRET_AMOUNT,
                                "proceeds": 14 * SECRET_AMOUNT,
                                "gain": 2 * SECRET_AMOUNT,
                                "loss": 0.0,
                            }
                        ],
                    }
                ],
                "halves": [
                    {
                        "half": 1,
                        "gains": 2 * SECRET_AMOUNT,
                        "used": SECRET_AMOUNT,
                        "net": SECRET_AMOUNT,
                        "advance": SECRET_AMOUNT / 4,
                    }
                ],
            },
        ),
        "/planner/tracked": (200, {"plans": [{"name": SECRET_NAME}]}),
        TRACKED: (
            200,
            {
                "months": 120,
                "plan": {"capital": SECRET_AMOUNT},
                "bands": {
                    "p5": [SECRET_AMOUNT, 0.0],
                    "p50": [SECRET_AMOUNT, 10.0],
                    "p95": [SECRET_AMOUNT, 20.0],
                },
                "balances": [
                    {"month": 1, "balance": SECRET_AMOUNT, "percentile": 40.0},
                    {"month": 12, "balance": SECRET_AMOUNT, "percentile": 55.5},
                ],
            },
        ),
        TODAY: (200, {"month": 12, "percentile": 55.5, "months_left": 108, "survival_now": 0.9}),
        "/planner/withdraw/model-risk": (200, _model_risk()),
        "/planner/run": (200, {"difference": -7_000.0, "breakeven": {"price": None}}),
        "/planner/market": _market,
        GOAL: _reaches(),
        "/planner/withdraw": _withdrawal(),
        MORTGAGE: _repaid(),
        FROM_HOLDING: (
            200,
            {
                "sales": [{"units": 5.0, "tax": 500.0, "net": 40_060.0}],
                "options": [{"fee": {"total": 60.0}}],
            },
        ),
        STARTS: (200, {"sweeps": _sweeps()}),
        REFINANCE: _refinanced(),
        SINCE: (200, {"sweeps": [{"starts": [{}, {}]}, {"starts": [{}]}]}),
        f"{FROM_START}/job": (200, {"id": "sweep"}),
        "/planner/jobs/sweep": (200, {"state": "done"}),
        f"{FROM_START}/jobs/sweep": (
            200,
            {
                "sweeps": _sweeps(),
                "mix": [
                    {"symbol": SECRET_SYMBOL, "weight_pct": 60.0},
                    {"symbol": "AAPL", "weight_pct": 40.0},
                ],
            },
        ),
        "/planner/constant": (200, _constant()),
        HINDSIGHT: _best(),
        COMPARED: _compared(),
        "/planner/hindsight/deposits": _drawn(),
        PERIODS: _periods(),
        PERIOD: _period(),
        KNOWN: _without_the_future(),
        FUND: _fund(),
        LISTS: (200, [{"name": "S&P 500", "members": [{"symbol": "AAPL"}]}]),
        GROWN: (
            200,
            {
                "days": ["2026-01-06"],
                "benchmark": None,
                "benchmark_growth": [],
                "periods": [{"name": "Since start", "profit": SECRET_AMOUNT - 100.0}],
                "value": [SECRET_AMOUNT],
                "invested": [100.0],
                "growth": [1.0, 0.8, 0.9],
                "falls": [{"depth": -0.2}],
                "below_peak": -0.1,
            },
        ),
        WORTH: (
            200,
            {
                "days": ["2026-01-06"],
                "parts": [
                    {"group": "portfolio", "values": [SECRET_AMOUNT]},
                    {"group": "vehicle", "values": [500.0]},
                    {"group": "loans", "values": [-300.0]},
                ],
                "assets": [{"name": SECRET_NAME, "now": 500.0}],
                "loans": [{"name": SECRET_NAME, "now": 300.0}, {"name": "Unread", "now": None}],
            },
        ),
        A_DAY: (
            200,
            {
                "made": SECRET_AMOUNT - 100.0,
                "causes": [{"amount": SECRET_AMOUNT - 100.0}],
                "made_of": {
                    "value": SECRET_AMOUNT - 100.0,
                    "how": "difference",
                    "parts": [{"value": SECRET_AMOUNT}, {"value": 100.0}],
                },
            },
        ),
        DAY_PAGE: (
            200,
            {
                "previous": "2026-01-05",
                "next": None,
                "watched": 6,
                "with_bar": 5,
                "later": [{"day": "2026-01-09", "symbol": SECRET_SYMBOL}],
            },
        ),
        STRIP: (200, [{"symbol": s, "last": 5.0, "change_pct": 1.0} for s in ("AAPL", "SPY")]),
        OVERVIEW: (
            200,
            {
                "total": {
                    "value": SECRET_AMOUNT,
                    "day": {"amount": 30.0, "prices": 45.0, "dollar": -15.0},
                    "closes_from": "2024-01-01",
                    "closes_to": "2024-01-02",
                    "still": [SECRET_SYMBOL],
                    "start": "2024-01-01",
                    "profit": SECRET_AMOUNT - 100.0,
                    "gain": 700.0,
                },
                "accounts": {
                    "1": {"value": 0.6 * SECRET_AMOUNT},
                    "2": {"value": 0.4 * SECRET_AMOUNT},
                    "3": {"value": 5.0},
                },
                "holdings": [
                    _row(1, 0.6 * SECRET_AMOUNT, 60.0, 700.0),
                    _row(2, 0.3 * SECRET_AMOUNT, 30.0, None),
                    _row(3, 5.0, None, 9.0),
                ],
            },
        ),
        "/ledger/accounts": (
            200,
            [
                {"id": 1, "kind": "brokerage", "name": SECRET_NAME},
                {"id": 2, "kind": "brokerage", "name": SECRET_NAME},
                {"id": 3, "kind": "model", "name": SECRET_NAME},
            ],
        ),
        "/ledger/performance?benchmark=SPY": (
            200,
            {"days": ["2024-01-02"], "benchmark": "SPY", "benchmark_growth": [1.0, 1.03]},
        ),
    }
    for s in SYMBOLS:
        answers[f"/drawings/{q(s)}"] = (200, {"drawings": []})
    profiles: list[dict[str, Any]] = [
        {"type": "volume_profile", "props": {"note": SECRET_NAME}},  # drawn before DEF12
        {"type": "volume_profile", "props": {"rows": 48}},
        {"type": "trend_line", "props": {}},
    ]
    answers["/drawings/AAPL"] = (200, {"drawings": profiles})
    return answers


BY_STEPS: dict[str, Any] = {check.steps: check for check in demo_day.CHECKS}


def _line(steps: str, answers: Mapping[str, Any]) -> str:
    [line] = demo_day.run([BY_STEPS[steps]], demo_day.Api(_send(answers)))
    return line


@pytest.fixture(autouse=True)
def _planner(monkeypatch: pytest.MonkeyPatch) -> None:
    """The Planner skill's run, never a real process."""
    monkeypatch.setattr(demo_day.subprocess, "run", _planned())


def test_every_check_passes_on_good_answers() -> None:
    answers = _good()
    for steps in BY_STEPS:
        line = _line(steps, answers)
        assert line.startswith(f"PASS  {steps}  "), line


@pytest.mark.parametrize(
    ("steps", "reported"),
    [
        ("2 [M0]", "2 app.db and 1 bars.db backups; the newest of app.db 2026-12-19 12:00 UTC"),
        ("870 [QB4]", "745 members (503 today, 242 past) since 2016-01-01"),
        ("876 [QB5+QB9]", "coverage 94.50% aimed at 95.00%"),
        ("904 [QB8]", "2 on the board (1 PASS, 1 BLOCK), 1 not on it"),
        ("928 [QB10]", "2 tests, Spread, net below gross in each"),
        ("931 [QB10]", "ZTS, in the research universe only"),
        ("944 [QB10c]", "over the later 80 to 120 past plays, 1 not yet"),
        ("1249 [AB4]", "HRL-F4.TA 4.1234"),
        ("1251 [AB4]", "TEVA.TA 500 of 2,500 (20.00%)"),
        ("1358 [DEF12]", "1 volume profiles drawn before DEF12"),
        ("1363 [DEF13]", "the sentences of AAPL, MSFT, JPM"),
        ("1697 [TY10]", "1 tracked plans, 2 balances"),
        ("1701 [TY11]", "5 of 7 methods ran, a spread of 30.00 points"),
        ("1724 [LK5]", "on 2026-12-11 (101.00, 99.00); your 2 watchlists: 2 of 4 symbols placed"),
        ("1740 [LK7]", "a plain loop's on 5 days; on 2 of them RSI was between"),
        ("1756 [LK8]", "4 rows read: 1 hold, 3 with the condition that blocks, 2 of them measured"),
        ("1756 [LK8]", "in sigma; 1 not read since the update"),
        ("1899 [LK14]", "3 rows of state machines: 1 in Idle, 1 on their way with 1 remembered"),
        ("1899 [LK14]", "1 not known yet"),
        ("1923 [LK15]", "2 state machines over 800 bars: 18 entries, each left once; 2 states n"),
        ("1933 [RM10]", "1 awards, 1 still vesting; taxed with a yearly income"),
        ("1934 [RM10]", "1 of 2 goals computed; the fewest separate spans of the past 2.6"),
        ("1975 [RM11]", "3 lines add up; 1 with a country for you to fill"),
        ("1976 [RM11]", "2 days, and the last is the odds' row"),
        (
            "2028 [QW4]",
            "value, gains and day agree; closes of 2024-01-01 to 2024-01-02; 2 rows, 1 with no "
            "session to count",
        ),
        ("2037 [QW5]", "2 holdings and the rest of 2 accounts make the whole"),
        ("1765 [LK9]", "1 of 1 rows in lanes: 1 firings in the log, 0 would have fired, 1 became"),
        ("1803 [LK10]", "1 of 1 rows on a plane: 1 in the region, 0 blocked by a condition"),
        ("1733 [RM0]", "the tax years add up, every loss set off or carried once; some securities"),
        ("1750 [RM1]", "less the fees and the tax; a holding's tax is the simulator's"),
        ("1825 [LK11]", "on AAPL are a plain loop's on 6 days, with 2 crosses"),
        ("1812 [RM4]", "2 of 2 rules above, 1 send a message; last daily check: 2026-12-18; 1 th"),
        (
            "1868 [RM6]",
            "2 lengths on today's holdings since 2000-01-03, 1 on the portfolio as it was",
        ),
        ("1868 [RM6]", "today, a week (normal) too low: 33 of 400; the reverse stress loses its"),
        ("1839 [RM5]", "1 of 2 episodes computed, each the sum of its holdings; 1 of 1 holdings"),
    ],
)
def test_a_pass_reports_what_it_read(steps: str, reported: str) -> None:
    assert reported in _line(steps, _good())


Change = Callable[[dict[str, Any]], None]


def _crisis_first(answers: dict[str, Any]) -> None:
    answers[TRACKED][1]["plan"]["stress"] = {"start": "2008-01-01", "months": 12}


def _crisis_first_spread(answers: dict[str, Any]) -> None:
    _crisis_first(answers)
    answers["/planner/withdraw/model-risk"][1]["spread"]["lasts"] = 0.2


def _board_rows() -> list[dict[str, Any]]:
    """Two watchers' rows: one holds, one waits for its price; one was stored before LK8."""

    def row(needed: int | None, *conditions: dict[str, Any], **more: Any) -> dict[str, Any]:
        held = all(c["met"] for c in conditions)
        return {
            "symbol": "AAPL", "interval": "1D", "needed": needed, "conditions": list(conditions),
            "deciding": None if held else 1, "groups": [{"met": held}],
            "alert_id": "w1", "bar": None, **more,
        }  # fmt: skip

    above = {"met": True, "left": 102.0, "right": 100.0, "gap": -2.0, "sigma": -1.0, "pct": -2.0}
    below = {"met": False, "left": 0.5, "right": 0.0, "gap": 0.5, "sigma": 1.5, "pct": None}
    then = {"met": False, "left": None, "right": None, "gap": None, "sigma": None, "pct": None}
    return [
        row(0, above, bar=1_796_947_200),
        row(1, above, below),
        row(1, above, then),
        row(None, above, groups=[]),
        {"symbol": "AAPL", "interval": "1D", "conditions": [], "groups": []},  # a strategy's
        # State machines' (LK14): the lanes, the plane and the schematic are not asked for them.
        row(1, above, below, alert_id="m1", bar=1_796_947_200, machine=_stands()),
        row(None, alert_id="m1", bar=None, groups=[], machine={"state": "Idle"}),
        row(None, alert_id="m1", bar=1_796_947_200, groups=[], machine={"state": None}),
    ]


def _stands() -> dict[str, Any]:
    level = {"name": "level", "value": 101.5, "price": True}
    return {
        "state": "Pullback", "bars": 3, "left": 17, "after": "Idle", "remembered": [level],
    }  # fmt: skip


def _over_history() -> dict[str, Any]:
    """That state machine's 400 bars, the newest two of them drawn: Idle, Pullback (in it since the
    last bar) and one it never reached."""
    none = {"bars": 0, "entries": 0, "moves": [0], "cancelled": 0, "timed_out": 0, "here": 0}
    return {
        "time": ["2026-12-10", "2026-12-11"],
        "states": "01",
        "steps": [{"remembered": [{"name": "level", "value": 101.5, "price": True}]}],
        "coverage": {
            "bars": 400, "unknown": 10,
            "states": [
                {**none, "name": "Idle", "bars": 330, "entries": 8, "moves": [9]},
                {**none, "name": "Pullback", "bars": 60, "entries": 9, "moves": [0, 2],
                 "cancelled": 1, "timed_out": 5, "here": 1},
                {**none, "name": "Continuation"},
            ],
        },
    }  # fmt: skip


def _plane() -> dict[str, Any]:
    """RSI 40 and a price 2% over its average, in the region of a rule that holds."""
    return {
        "met": "01",
        "x": {"values": [55.0, 40.0], "lo": 0.0, "hi": 160.0},
        "y": {"values": [-1.0, 2.0], "lo": -8.0, "hi": 8.0},
        "region": [[0.0, 40.0, 0.0, 8.0]],
        "held": [{"label": "close > open", "met": True, "blocks": False}],
    }


def _restless() -> Callable[[Any], tuple[int, Any]]:
    """An answer that is another one each time."""
    times = itertools.count()
    return lambda _: (200, {"was": next(times)})


def _set(key: str, *path: str | int, to: Any) -> Change:
    """Set one field of ``key``'s answer (``path`` into its JSON; none replaces the answer)."""

    def change(answers: dict[str, Any]) -> None:
        if not path:
            answers[key] = to
            return
        node = answers[key][1]
        for step in path[:-1]:
            node = node[step]
        node[path[-1]] = to

    return change


def _best(
    per: float = 1.5, even: float = 1.2, surcharge: float = 0.1, **more: Any
) -> Callable[[Any], tuple[int, Any]]:
    """The best route in hindsight: ``per`` times what is put in, whatever it is; with limits,
    ``_limited`` of it."""

    def answer(body: Any) -> tuple[int, Any]:
        put = body["deposits"][0]["amount"] + 10 * body["recurring"][0]["amount"]
        if "limits" in body:
            return _limited()(body)
        surtax = surcharge * put if body.get("taxes", {}).get("surtax") else 0.0
        if surtax:
            return 200, {
                "route": {"final": per * put - surtax},
                "steps": [{"key": "surtax", "amount": -surtax}],
            }
        return 200, {
            "first": "2022-01-03",
            "end": "2026-12-11",
            "exact": True,
            "route": {"deposited": put, "final": per * put, "profit": (per - 1) * put},
            "even": {"final": even * put},
            "index": None,
            "steps": [{"key": "price", "amount": 0.5 * put}],
            "actions": [{"date": "2026-12-11", "net": 1.5 * put}],
            "warnings": [],
            "line": {
                "dates": ["2022-01-03", "2026-12-11"],
                "net": [put, 1.5 * put],
                "holdings": [{"values": [put, 0.0]}, {"values": [0.0, 1.6 * put]}],
            },
            "between": {
                "deposits": [{"profit": 0.7 * put}, {"profit": -0.2 * put}],
                "year": [{"profit": 0.5 * put}],
            },
            **more,
        }

    return answer


def _limited(
    free: float = 2.0, bound: float = 1.6, share: float = 0.5, best: float = 1.5
) -> Callable[[Any], tuple[int, Any]]:
    """The same with a limit on: what the plan without it leaves, the bound, the first stock's share
    after a sale, and what the best weights leave, in times what is put in."""

    def answer(body: Any) -> tuple[int, Any]:
        if "limits" not in body:
            return _best()(body)
        put = body["deposits"][0]["amount"] + 10 * body["recurring"][0]["amount"]
        split = body["limits"].get("split", "one")
        per = best if split == "best" else 1.5
        return 200, {
            "end": "2026-12-11",
            "exact": False,
            "bound": None if split in ("fixed", "best") else bound * put,
            "route": {"deposited": put, "final": per * put},
            "without": {"final": free * put},
            "steps": [{"key": "price", "amount": (per - 1.0) * put}],
            "actions": [
                {"date": "2024-01-02", "kind": "sell"},
                {"date": "2026-12-11", "kind": "sell"},
            ],
            "line": {
                "dates": ["2022-01-03", "2024-01-02", "2026-12-11"],
                "holdings": [
                    {"name": "AAPL", "values": [put, share * put, put]},
                    {"name": "Cash", "values": [put, (1.0 - share) * put, put]},
                ],
            },
        }

    return answer


def _put(body: Any) -> float:
    return body["deposits"][0]["amount"] + 10 * body["recurring"][0]["amount"]


def _compared(
    rung: float = 1.9, own: float = 1.5, untaxed: float = 1.7, once: float = 1.0
) -> Callable[[Any], tuple[int, Any]]:
    """The comparisons of ``_best``: what the best stock for each deposit leaves, the plan itself,
    the plan without its tax, and what is put in at once, in times what the plan puts in."""

    def answer(body: Any) -> tuple[int, Any]:
        put = _put(body)
        finals = {
            "ladder": {"equal": 1.2, "one_stock": 1.1, "each_deposit": rung, "switches": 2.0},
            "costs": {"plan": own, "taxes": untaxed, "dollar": 1.3},
            "schedules": {"0": 2.0, "1": 1.4},
        }[body["of"]]
        return 200, {
            "rows": [
                {
                    "key": key,
                    "side": {"final": per * put, "deposited": (once if key == "0" else 1.0) * put},
                }
                for key, per in finals.items()
            ]
        }

    return answer


def _fund(
    account: float = 1.5, both: float = 1.6, tax: float = 0.0
) -> Callable[[Any], tuple[int, Any]]:
    """``_best`` with a fifth of its money in a study fund, in times what the plan puts in."""

    def answer(body: Any) -> tuple[int, Any]:
        put = _put(body)
        return 200, {
            "account": {"final": account * put},
            "both": {"deposited": put, "final": both * put},
            "fund": {"deposited": 0.2 * put, "final": 0.4 * put, "taxes": tax},
            "rest": {"deposited": 0.8 * put, "final": 1.2 * put, "taxes": 0.1 * put},
        }

    return answer


def _drawn(per: float = 1.0) -> Callable[[Any], tuple[int, Any]]:
    return lambda body: (200, {"total": per * _put(body)})


def _periods(years: int = 3, even: float = 1.2) -> Callable[[Any], tuple[int, Any]]:
    """The map of ``_best``: another period and the plan's own, in times what it puts in."""

    def answer(body: Any) -> tuple[int, Any]:
        put = _put(body)
        own = {"route": {"final": 1.5 * put}, "even": {"final": even * put}}
        return 200, {
            "periods": [{"shift": 12, "years": 1}, {"shift": 0, "years": years, **own}],
        }

    return answer


def _period(own: float = 1.5, best: float = 1.6) -> Callable[[Any], tuple[int, Any]]:
    def answer(body: Any) -> tuple[int, Any]:
        put = _put(body)
        finals = {"yours": own, "each_best": best, "one_best": 1.7}
        return 200, {
            "timing": [{"key": k, "side": {"final": per * put}} for k, per in finals.items()]
        }

    return answer


def _without_the_future(
    winner: float = 0.6, even: float = 1.2, pick: str | None = "MSFT", counts: int = 10
) -> Callable[[Any], tuple[int, Any]]:
    """The ways that know nothing beside ``_best``: the last winner's share of the most, the equal
    split in times what the plan puts in, a pick, and the bars of ten random routes."""

    def answer(body: Any) -> tuple[int, Any]:
        put = _put(body)
        return 200, {
            "ways": [
                {"key": "winner", "of_ceiling": winner, "left": {"final": put}},
                {"key": "loser", "of_ceiling": 0.3, "left": {"final": put}},
                {"key": "even", "of_ceiling": 0.5, "left": {"final": even * put}},
            ],
            "picks": [{"winner": pick, "loser": None}],
            "routes": {"count": 10, "counts": [counts]},
        }

    return answer


def _constant(difference: float = 0.0) -> dict[str, Any]:
    """The pair at constant rates, at a market return that is called equal."""
    return {
        "parts": [{"value": 5_000.0}, {"value": difference - 5_000.0}],
        "difference": difference,
        "plain": difference,
        "engine": difference + 300.0,
        "own": -7_000.0,
        "x": {"wealth": 900_000.0 + difference},
        "y": {"wealth": 900_000.0},
        "solutions": [0.05],
    }


def _market(body: Any) -> tuple[int, Any]:
    """A Market plan worth twice its deposits, and 60% of that before its last day."""
    put_in = sum(d["amount"] for d in body["deposits"])
    put_in += sum(r["amount"] * r["count"] for r in body["recurring"])
    share = 1.0 if body["end"] == "2024-12-01" else 0.6
    return 200, {"summary": {"net_value_real": 2.0 * share * put_in}}


def _reaches(off: float = 1.0, **changes: Any) -> Callable[[Any], tuple[int, Any]]:
    """What reaches a goal of `_market`'s plan (50,000 once and 40 of 1,000), ``off`` times it."""

    def answer(body: Any) -> tuple[int, Any]:
        half = body["goal"] / 2.0
        found = {
            "net": _market(body)[1]["summary"]["net_value_real"],
            "recurring": {"solutions": [off * (half - 50_000.0) / 40_000.0]},
            "one_off": {"solutions": [(half - 40_000.0) / 50_000.0]},
            "reached": "2023-06-01",
        }
        return 200, {**found, **changes}

    return answer


def _withdrawal(
    solutions: tuple[float, ...] = (0.04,), lasts_from: float = 4.0, since: float = 100.0
) -> Callable[[Any], tuple[int, Any]]:
    """A withdrawal that lasts from a yearly return on, its tax lower with a purchase date."""

    def answer(body: Any) -> tuple[int, Any]:
        ends = body["returns"]["yearly_pct"] < lasts_from
        tax = since if body["bought"] else 200.0
        summary = {"depleted_month": 100 if ends else None, "tax": tax}
        return 200, {"needed_return": {"solutions": list(solutions)}, "summary": summary}

    return answer


def _sweeps() -> list[dict[str, Any]]:
    """A repayment from two starts of a short loan, and from none of a long one."""
    window = {"rate_pct": 4.5, "ways": [{"fee": 60.0}, {"fee": 0.0}]}
    return [{"windows": [deepcopy(window) for _ in range(count)]} for count in (2, 0)]


def _repaid(bar: float | None = 5.0, off: float = 0.0) -> Callable[[Any], tuple[int, Any]]:
    """A mortgage repaid early: investing is ahead by the return above the one that decides."""

    def answer(body: Any) -> tuple[int, Any]:
        ahead = body.get("return_pct", 6.0) - (bar or 0.0) + off
        decides = None if bar is None else {"nominal_pct": bar}
        return 200, {"options": [{"bar": decides, "ahead": ahead}] * 2}

    return answer


def _refinanced(decides: float | None = 4.0, off: float = 0.0) -> Callable[[Any], tuple[int, Any]]:
    """A mortgage refinanced: what is gained by the new rate below the one that decides."""

    def answer(body: Any) -> tuple[int, Any]:
        below = (decides or 0.0) - body["new"][0].get("rate_pct", 3.9)
        track = {"above": 100.0, "below": below, "fee": {"total": 100.0}, "gain": below + off}
        return 200, {"gain": below + off, "tracks": [{**track, "pays_below_pct": decides}]}

    return answer


def _held() -> Change:
    """The watcher must hold for 2 bars and has not yet: the board is of the rule under it."""

    def change(answers: dict[str, Any]) -> None:
        drawn = answers["/schematic"][1]
        drawn["blocks"].append({"op": "held", "states": "00", "pins": [{"block": drawn["root"]}]})
        drawn["root"] = len(drawn["blocks"]) - 1

    return change


#: Where the Watch board's first state machine stands.
MACHINE = ("/board", "rows", 5, "machine")
#: How often it was in each of its states (LK15).
COUNTED = ("/machine", "coverage")
#: The tax papers' one row.
PAPER_ROW = ("/ledger/tax-papers", "tables", 0, "rows", 0)


def _drop(key: str) -> Change:
    def change(answers: dict[str, Any]) -> None:
        del answers[key]

    return change


def _added_and_failing(answers: dict[str, Any]) -> None:
    """A symbol you added (it may be one you hold) whose drawings do not answer."""
    answers["/symbols"][1].append({"symbol": SECRET_SYMBOL, "name": SECRET_NAME, "decimals": 2})
    answers[f"/drawings/{SECRET_SYMBOL}"] = (500, {"title": SECRET_NAME, "detail": SECRET_NAME})


CASES: list[tuple[str, Change, str, str]] = [
    (
        "2 [M0]",
        _set("/backups", "warning", to=f"C:/Users/{SECRET_NAME}: no room"),
        "FAIL",
        "backup warning",
    ),
    ("65 [AG4]", _set("/accounts", to=(200, [])), "SKIP", "no paper account"),
    ("65 [AG4]", _set(f"/accounts/{RUNNING}", "risk", to=None), "FAIL", "before AG4"),
    ("65 [AG4]", _set(f"/accounts/{RUNNING}", "risk", "largest_pct", to=0.9), "FAIL", "agree"),
    ("78 [AG5]", _set(EVALUATION, "band", "status", to="computing"), "SKIP", "walked again"),
    ("78 [AG5]", _set(EVALUATION, "band", "status", to="none"), "SKIP", "fewer than two"),
    ("78 [AG5]", _set(EVALUATION, "band", "status", to="failed"), "FAIL", "has no band"),
    ("80 [AG5]", _set(COMPARE, "compare", "enough", "ok", to=False), "SKIP", "(60)"),
    ("80 [AG5]", _set(COMPARE, "compare", "psr", to=None), "FAIL", "no PSR"),
    ("544 [DT16]", _set("/odds", to=_odds_always), "FAIL", "HTTP 200, expected 422"),
    (
        "544 [DT16]",
        _set("/bars?symbol=LUMI.TA&interval=1h&limit=1", "bars", to=[]),
        "SKIP",
        "no 1h bars",
    ),
    (
        "544 [DT16]",
        _set("/bars?symbol=LUMI.TA&interval=1h&limit=1", to=(503, {"title": "Unavailable"})),
        "SKIP",
        "(HTTP 503)",
    ),
    (
        "686 [DEF1-DEF11]",
        _set(
            OLD_RESEARCH,
            "research",
            "result",
            "calc",
            to={**DEFAULT_CALC.model_dump(mode="json"), "risk_free_pct": 4.0},
        ),
        "FAIL",
        "computed with",
    ),
    (
        "686 [DEF1-DEF11]",
        _set(OLD_RESEARCH, to=(500, {"title": SECRET_NAME, "detail": SECRET_NAME})),
        "FAIL",
        "a research saved before DEF6: HTTP 500",
    ),
    ("870 [QB4]", _set(UNIVERSE, "current", to=502), "FAIL", "502 today"),
    ("870 [QB4]", _set(UNIVERSE, "sectors", to=[]), "FAIL", "do not add up"),
    ("872 [QB4]", _set(UNIVERSE, "loading", to=False), "SKIP", "Load was not pressed"),
    ("872 [QB4]", _set(UNIVERSE, "queued", to=30), "SKIP", "30 members queued"),
    ("872 [QB4]", _set(UNIVERSE, "missing", to=2), "FAIL", "2 missing, but 1"),
    ("876 [QB5+QB9]", _set(RELATIONS, "result", to=None), "SKIP", "no Relations run"),
    ("876 [QB5+QB9]", _set(RELATIONS, "stale", to=True), "SKIP", "marked changed"),
    ("876 [QB5+QB9]", _set(RELATIONS, "result", "covered", to=300), "FAIL", "Coverage 75.00%"),
    ("876 [QB5+QB9]", _set(RELATIONS, "result", "window", to=60), "FAIL", "over 60 days"),
    ("904 [QB8]", _set(RANKING, "result", "gate", to=False), "SKIP", "did not pass"),
    ("904 [QB8]", _set(RANKING, "stale", to=True), "SKIP", "Recompute"),
    ("904 [QB8]", _set(RANKING, "result", "board", 0, "stop", to=205.0), "FAIL", "unordered"),
    ("910 [QB6]", _set("/indicators/compute", to=_compute(spy=(None, 1.1, 1.2))), "FAIL", "SPY"),
    (
        "910 [QB6]",
        _set("/indicators/compute", to=_compute(spy=(None, None, None))),
        "FAIL",
        "with SPY: no line",
    ),
    (
        "928 [QB10]",
        _set(RANKING, "result", "tests", 0, "net", to=[0.03, 0.0, 0.0]),
        "FAIL",
        "is not below",
    ),
    ("928 [QB10]", _drop(RANKING), "FAIL", "GET /ranking: HTTP 404"),
    (
        "931 [QB10]",
        _set("/relations/factors?symbol=ZTS", to=(404, {"title": "Not Found"})),
        "FAIL",
        "404",
    ),
    ("931 [QB10]", _set(RELATIONS, "result", "breaks", to=[{"symbol": "AAPL"}]), "SKIP", "only"),
    ("944 [QB10c]", _set(RANKING, "result", "board", 1, "labelled", to=0), "FAIL", "no past"),
    ("944 [QB10c]", _set(RANKING, "result", "board", to=[]), "SKIP", "no board"),
    ("1249 [AB4]", _set("/watchlists", "watchlists", to=[]), "SKIP", "no watchlist"),
    (
        "1249 [AB4]",
        _set("/watchlists", "watchlists", 1, "sections", 0, "symbols", to=[SECRET_SYMBOL]),
        "FAIL",
        "has no HRL-F2.TA, KSM-F74.TA, MTF-F23.TA, TCH-F1.TA, TCH-F76.TA (",
    ),
    (
        "1249 [AB4]",
        _set(
            "/watchlists",
            "watchlists",
            1,
            "sections",
            0,
            "symbols",
            to=[*demo_day.FUNDS[:5], SECRET_SYMBOL],
        ),
        "PASS",
        "the ten funds and 1 you added",
    ),
    ("1249 [AB4]", _set(QUOTES, 0, "last", to=41_230.0), "FAIL", "41,230.00: not in shekels"),
    (
        "1250 [AB4]",
        _set(
            HRL_BARS,
            "bars",
            to=[
                _bar("2019-08-01", 4.0, 4.1, 3.9, 4.05),
                _bar("2019-08-02", 4.05, 4.06, 4.0, 4.02),
                _bar("2019-08-05", 4.02, 4.02, 4.02, 4.02),
            ],
        ),
        "FAIL",
        "1 flat bars",
    ),
    ("1251 [AB4]", _set("/data-quality?symbol=TEVA.TA", to=_quality(1250, 2500)), "FAIL", "fifth"),
    (
        "1251 [AB4]",
        _set("/data-quality?symbol=AAPL", "series", to=[]),
        "SKIP",
        "no daily bars of AAPL kept here",
    ),
    ("1254 [AB5]", _set("/indicators/compute", to=_compute(mfi=40.5)), "FAIL", "expected 36.31"),
    (
        "1254 [AB5]",
        _set("/indicators/compute", to=_compute(oil=("2020-04-20", "2020-04-22"))),
        "FAIL",
        "a price below zero is dropped",
    ),
    ("1254 [AB5]", _set("/learn/mfi", "markdown", to="## Limits"), "FAIL", "A price below zero"),
    (
        "1358 [DEF12]",
        _set("/drawings/AAPL", "drawings", 0, "props", to={"rows": 24}),
        "SKIP",
        "old",
    ),
    ("1358 [DEF12]", _added_and_failing, "FAIL", "a symbol's drawings: HTTP 500"),
    (
        "1363 [DEF13]",
        _set("/relations/factors?symbol=MSFT", "rows", 2, "t", to=2.5),
        "FAIL",
        "MSFT's sentence",
    ),
    ("1363 [DEF13]", _set("/relations/factors?symbol=AAPL", "significant", to=3.0), "FAIL", "|t|"),
    (
        "1363 [DEF13]",
        _set("/relations/factors?symbol=JPM", "sentence", to="Too few days"),
        "PASS",
        "AAPL, MSFT name",
    ),
    ("1519 [XY11b]", _set(HEBREW, to=(200, [{"symbol": "ESLT.TA"}])), "FAIL", "Hebrew finds"),
    (
        "1520 [XY11b]",
        _set("/symbols/tase/ESLT.TA", "dropped", to=900),
        "FAIL",
        "900 bars dropped of 5215",
    ),
    ("1528 [XY12]", _set("/ledger/transactions", to=(200, [])), "SKIP", "the ledger is empty"),
    ("1528 [XY12]", _set("/ledger/splits", "proposals", 0, "ratio", to=0), "FAIL", "no ratio"),
    ("1530 [XY13]", _set("/ledger/performance", "days", to=[]), "SKIP", "no transactions"),
    ("1530 [XY13]", _set("/ledger/performance", "growth", to=[1.0, 1.1]), "FAIL", "first day's"),
    ("1697 [TY10]", _set("/planner/tracked", "plans", to=[]), "SKIP", "no plan is tracked"),
    ("1697 [TY10]", _set(TRACKED, to=(404, {})), "FAIL", "a tracked plan: HTTP 404"),
    ("1697 [TY10]", _set(TRACKED, "bands", "p5", 1, to=15.0), "FAIL", "above its median"),
    ("1697 [TY10]", _set(TRACKED, "balances", 1, "percentile", to=101.0), "FAIL", "0 and 100"),
    ("1697 [TY10]", _set(TODAY, to=(422, {"title": SECRET_NAME})), "FAIL", "(HTTP 422)"),
    ("1697 [TY10]", _set(TODAY, "month", to=1), "FAIL", "the last balance put down"),
    ("1697 [TY10]", _set(TODAY, "percentile", to=None), "FAIL", "the last balance put down"),
    ("1697 [TY10]", _set(TODAY, "months_left", to=120), "FAIL", "months left"),
    ("1697 [TY10]", _set(TODAY, "survival_now", to=1.5), "FAIL", "share lasting"),
    ("1701 [TY11]", _set("/planner/tracked", "plans", to=[]), "SKIP", "no plan is tracked"),
    (
        "1701 [TY11]",
        _set("/planner/withdraw/model-risk", to=(422, {"title": SECRET_NAME})),
        "FAIL",
        "HTTP 422",
    ),
    (
        "1701 [TY11]",
        _set("/planner/withdraw/model-risk", "spread", "lasts", to=0.2),
        "FAIL",
        "less",
    ),
    ("1701 [TY11]", _set("/planner/withdraw/model-risk", "depends", to=False), "FAIL", "verdict"),
    # A crisis first: every start of history (0.9) is out of the spread, 0.8 less 0.6.
    ("1701 [TY11]", _crisis_first, "FAIL", "not the largest P(success) less the smallest"),
    ("1701 [TY11]", _crisis_first_spread, "PASS", "a spread of 20.00 points"),
    (
        "1701 [TY11]",
        _set("/planner/withdraw/model-risk", "rows", 0, "lasts", to=1.5),
        "FAIL",
        "0 and 1",
    ),
    (
        "1740 [LK7]",
        _set("/indicators/compute", to=_compute(band=(None, 1.0, 0.0, 0.0, 0.0, 1.0))),
        "FAIL",
        "not the loop's on 2026-12-03",
    ),
    (
        "1740 [LK7]",
        _set("/indicators/compute", to=_compute(band=(None,), rsi=[None])),
        "SKIP",
        "too few daily bars",
    ),
    (
        # The state came from a bar before the days asked for.
        "1740 [LK7]",
        _set("/indicators/compute", to=_compute(band=(1.0, 0.0, 0.0, 9.0), rsi=[50, 60, 50, 50])),
        "PASS",
        "on 3 days; on 1 of them",
    ),
    (
        "1825 [LK11]",
        _set("/indicators/compute", to=_compute(memory={LATCHED: [0, 0, 1, 1, 0, 0, 0]})),
        "FAIL",
        "the latch on AAPL is not the loop's on 2026-12-05",
    ),
    (
        "1825 [LK11]",
        _set("/indicators/compute", to=_compute(memory={HIGHEST: [3, 6, 7, 9, 8, 9, 9]})),
        "FAIL",
        "highest_since on AAPL is not the loop's on 2026-12-05",
    ),
    (
        "1825 [LK11]",
        _set("/indicators/compute", to=_compute(memory={UP: [0.0] * 7, DOWN: [0.0] * 7})),
        "SKIP",
        "too few daily bars",
    ),
    (
        "1825 [LK11]",
        _set("/indicators/compute", to=_compute(memory={"high": [1.0, 2.0]})),
        "FAIL",
        "not on the same days",
    ),
    ("1756 [LK8]", _set("/board", "rows", to=[]), "SKIP", "no watcher's row was read"),
    ("1756 [LK8]", _set("/board", "rows", 1, "needed", to=0), "FAIL", "needed and groups"),
    (
        "1756 [LK8]",
        _set("/board", "rows", 1, "conditions", 1, "gap", to=-0.5),
        "FAIL",
        "on the wrong side",
    ),
    ("1756 [LK8]", _set("/board", "rows", 1, "conditions", 1, "gap", to=0.6), "FAIL", "its sides'"),
    (
        "1756 [LK8]",
        _set("/board", "rows", 0, "conditions", 0, "pct", to=-3),
        "FAIL",
        "distance's %",
    ),
    ("1756 [LK8]", _set("/board", "rows", 0, "deciding", to=0), "FAIL", "holds and a condition"),
    ("1803 [LK10]", _set("/board", "rows", to=[]), "SKIP", "no watcher's row was read"),
    (
        "1803 [LK10]",
        _set("/board", "rows", 0, "conditions", to=[{"label": "Age (days) < 5.00", "met": True}]),
        "SKIP",
        "but those by the age of a bar",
    ),
    ("1803 [LK10]", _set("/plane", "met", to="00"), "FAIL", "verdict is not the board's"),
    ("1803 [LK10]", _set("/plane", "region", to=[]), "FAIL", "disagree on the last bar"),
    ("1803 [LK10]", _set("/plane", to=(422, {})), "PASS", "0 of 1 rows on a plane"),
    ("1803 [LK10]", _set("/plane", to=(404, {})), "FAIL", "HTTP 404"),
    ("1846 [LK12]", _set("/board", "rows", to=[]), "SKIP", "no watcher's row was read"),
    ("1846 [LK12]", _set("/board", "rows", 0, "needed", to=1), "FAIL", "is not the board's"),
    (
        "1846 [LK12]",
        _set("/schematic", "blocks", 1, "states", to="11"),
        "FAIL",
        "is not the rule's lane",
    ),
    ("1846 [LK12]", _set("/schematic", "time", to=["a", "b"]), "FAIL", "share no bar"),
    ("1846 [LK12]", _held(), "PASS", "the whole rule is its lane on 2 bars"),
    ("1899 [LK14]", _set("/board", "rows", to=_board_rows()[:5]), "SKIP", "no watcher with a sta"),
    ("1899 [LK14]", _set(*MACHINE, "state", to="Gone"), "FAIL", "its watcher does not have"),
    ("1899 [LK14]", _set(*MACHINE, "left", to=16), "FAIL", "are not its time limit"),
    ("1899 [LK14]", _set(*MACHINE, "after", to="Gone"), "FAIL", "leads elsewhere"),
    ("1923 [LK15]", _set("/board", "rows", to=_board_rows()[:5]), "SKIP", "no watcher with a sta"),
    ("1923 [LK15]", _set("/machine", "states", to="100"), "FAIL", "its state is not the board's"),
    ("1923 [LK15]", _set("/machine", "states", to="10-"), "FAIL", "its state is not the board's"),
    ("1923 [LK15]", _set(*MACHINE, "remembered", 0, "value", to=None), "FAIL", "value is missing"),
    ("1923 [LK15]", _set(*COUNTED, "unknown", to=9), "FAIL", "a bar was not counted once"),
    ("1923 [LK15]", _set(*COUNTED, "states", 1, "here", to=0), "FAIL", "are not its exits"),
    ("1923 [LK15]", _set("/machine", "states", to="11"), "FAIL", "the lane is not the drawing's"),
    ("1765 [LK9]", _set("/board", "rows", to=[]), "SKIP", "no watcher's row was read"),
    ("1765 [LK9]", _set("/board", "rows", 0, "needed", to=1), "FAIL", "not the board's verdict"),
    ("1765 [LK9]", _set("/lanes", "marks", to=[]), "FAIL", "are not the log's bars"),
    ("1765 [LK9]", _set("/lanes", "lanes", to=[{"states": "1"}] * 13), "FAIL", "more than 12"),
    ("1733 [RM0]", _set("/ledger/income", "securities", to=[]), "SKIP", "traded nothing yet"),
    ("1733 [RM0]", _set("/ledger/income", "years", 0, "tax", to=5.0), "FAIL", "2025: the tax"),
    ("1733 [RM0]", _set("/ledger/income", "years", 0, "carried_out", to=1.0), "FAIL", "add up"),
    (
        "1733 [RM0]",
        _set("/ledger/income", "years", 0, "foreign_left", to=30.0),
        "FAIL",
        "left does",
    ),
    (
        "1733 [RM0]",
        _set("/ledger/income", "losses", "pro_rata_credit", to=True),
        "FAIL",
        "left does",
    ),
    ("1750 [RM1]", _set("/ledger/if-sold", "holdings", to=[]), "SKIP", "nothing to sell"),
    ("1750 [RM1]", _set("/ledger/if-sold", to=(422, {})), "SKIP", "dollar rate"),
    ("1750 [RM1]", _set("/ledger/if-sold", "after_tax", to=1.0), "FAIL", "less the fees"),
    ("1750 [RM1]", _set("/ledger/allocation", "total", to=1.0), "FAIL", "Allocation's total"),
    ("1750 [RM1]", _set("/ledger/sale", "now", "tax", to=1.0), "FAIL", "the simulator's tax"),
    (
        "1750 [RM1]",
        _set("/ledger/if-sold", "holdings", 0, "tax", to=None),
        "PASS",
        "1 holdings with a lot of no shekel cost",
    ),
    ("1773 [RM2]", _set("/ledger/year-end", to=(422, {})), "SKIP", "dollar rate"),
    ("1773 [RM2]", _set("/ledger/year-end", "lines", to=[]), "SKIP", "below its cost"),
    ("1773 [RM2]", _set("/ledger/year-end", "together", "left", to=1.0), "FAIL", "loss left"),
    ("1773 [RM2]", _set("/ledger/sale", "now", "tax", to=1.0), "FAIL", "the simulator's"),
    (
        "2457 [TX2]",
        _set("/ledger/tax-year", to=(422, {"detail": "No Bank of Israel dollar rate"})),
        "SKIP",
        "dollar rate",
    ),
    (
        "2457 [TX2]",
        _set("/ledger/tax-year?year=2026", "between", to=0.0),
        "FAIL",
        "parts are not its tax",
    ),
    (
        "2457 [TX2]",
        _set("/ledger/tax-year?year=2026", "due", to=1.0),
        "FAIL",
        "parts are not its tax",
    ),
    (
        "2457 [TX2]",
        _set("/ledger/explain?number=year_tax&year=2026", "value", to=1.0),
        "FAIL",
        "not as explained",
    ),
    ("2457 [TX2]", _set("/ledger/income", "years", 0, to={"year": 2026}), "PASS", "1 tax years"),
    ("2457 [TX2]", _set("/ledger/income", "years", 0, "year", to=2026), "FAIL", "Tax by year's"),
    (
        "2457 [TX2]",
        _set("/ledger/tax-year", "venues", 0, "days", "safe", to="2027-01-04"),
        "FAIL",
        "not in the year",
    ),
    ("2457 [TX2]", _set("/ledger/tax-year", "bank_year", to="trade"), "PASS", "answer: set"),
    ("2466 [TX3]", _set("/ledger/wait", to=(422, {})), "SKIP", "dollar rate"),
    ("2466 [TX3]", _set("/ledger/wait", "lines", to=[]), "PASS", "no day changes"),
    (
        "2466 [TX3]",
        _set("/ledger/wait", "lines", 0, "days", 0, "worth", to=1.0),
        "FAIL",
        "difference of its two sides",
    ),
    (
        "2466 [TX3]",
        _set("/ledger/wait", "lines", 0, "days", 0, "turn", to="bought_back"),
        "FAIL",  # held against what stays if the loss is refused
        "difference of its two sides",
    ),
    (
        "2466 [TX3]",
        _set("/ledger/wait", "lines", 0, "days", 0, "later", "fee", to=9.0),
        "FAIL",
        "does not add up",
    ),
    ("2466 [TX3]", _set("/ledger/sale", "january", "tax", to=1.0), "FAIL", "the simulator's"),
    ("1789 [RM3]", _set("/ledger/tax-papers", to=(422, {})), "SKIP", "dollar rate"),
    ("1789 [RM3]", _set("/ledger/tax-papers", "tables", to=[]), "SKIP", "no Israeli tax withheld"),
    ("1789 [RM3]", _set(*PAPER_ROW, "adjusted", to=1.0), "FAIL", "A times B"),
    ("1789 [RM3]", _set(*PAPER_ROW, "gain", to=1.0), "FAIL", "D less C"),
    ("1789 [RM3]", _set(*PAPER_ROW, "loss", to=1.0), "FAIL", "more than A less D"),
    ("1789 [RM3]", _set(*PAPER_ROW, "gain", to=None), "PASS", "0 of them with a known cost"),
    ("1789 [RM3]", _set("/ledger/tax-papers", "halves", 0, "advance", to=1.0), "FAIL", "add up"),
    ("1812 [RM4]", _set("/ledger/risk", to=(422, {})), "SKIP", "dollar rate"),
    ("1812 [RM4]", _set("/ledger/holdings", "holdings", to=[]), "SKIP", "holds no security"),
    ("1812 [RM4]", _set("/ledger/risk", "checks", 0, "fired", to=False), "FAIL", "holding: Above"),
    ("1812 [RM4]", _set("/ledger/risk", "checks", 0, "again_below", to=0.3), "FAIL", "armed"),
    ("1812 [RM4]", _set("/ledger/risk", "us_assets", "total", to=1.0), "FAIL", "add up"),
    ("1812 [RM4]", _set("/ledger/risk", "idle_cash", "earns", to=1.0), "FAIL", "at the rate"),
    ("1812 [RM4]", _set("/ledger/risk", "us_assets", to=None), "PASS", "0 US securities"),
    ("1812 [RM4]", _set("/ledger/risk", "checked", to=None), "PASS", "daily check: not yet"),
    ("1839 [RM5]", _set(STRESS, "holdings", to=[]), "SKIP", "holds no security"),
    ("1839 [RM5]", _set(STRESS, "shock", to=None), "SKIP", "too little history"),
    ("1839 [RM5]", _set(STRESS, "shock", "change", to=-0.5), "FAIL", "the shock: the holdings"),
    ("1839 [RM5]", _set(STRESS, "episodes", 1, "played", "low", to=-0.05), "FAIL", "us-2022: its"),
    ("1839 [RM5]", _set(STRESS, "hedge", "least", to=0.16), "FAIL", "than none or all"),
    ("1839 [RM5]", _set(STRESS, "hedge", to=None), "PASS", "1 left out"),
    ("1868 [RM6]", _set(VAR, "today", to=[]), "SKIP", "too little history"),
    ("1868 [RM6]", _set("/ledger/stress", "reverse", to=None), "SKIP", "the VaR's tests agree"),
    ("1868 [RM6]", _set("/ledger/stress", "reverse", "loss", to=0.3), "FAIL", "does not lose"),
    ("1868 [RM6]", _set(VAR, "level", to=0.99), "FAIL", "the expected breaks"),
    ("1883 [RM8]", _set(SALES, "sales", to=[]), "SKIP", "no sale"),
    ("1883 [RM8]", _set(SALES, "sales", 0, "back", to=True), "FAIL", "counts other sales"),
    ("1883 [RM8]", _set(SALES, "means", 0, "mean", to=0.02), "FAIL", "not the list's"),
    ("1884 [RM8]", _set(COSTS, "years", to=[]), "SKIP", "nothing to add up"),
    ("1884 [RM8]", _set(COSTS, "years", 0, "total", to=1.0), "FAIL", "do not add up"),
    ("1884 [RM8]", _set(DECISIONS, "contributions", 0, "fees", to=-1.0), "FAIL", "of Decisions"),
    ("1933 [RM10]", _set(EMPLOYER, "awards", to=[]), "SKIP", "no grant or purchase"),
    ("1933 [RM10]", _set(EMPLOYER, "awards", 0, "held", to=91), "FAIL", "units do not add up"),
    ("1933 [RM10]", _set(EMPLOYER, "unvested_value", to=1.0), "FAIL", "awards do not add up"),
    ("1933 [RM10]", _set(EMPLOYER, "after_tax", to=1.0), "FAIL", "not less the tax"),
    ("1933 [RM10]", _set(EMPLOYER, "exposure", 0, "cells", 2, to=None), "FAIL", "share falls"),
    ("1934 [RM10]", _set(GOALS, "goals", to=[]), "SKIP", "no goal is typed"),
    (
        "1934 [RM10]",
        _set(GOALS, "goals", 0, "outlook", "cautious", "reached", to=0.9),
        "FAIL",
        "cautious odds are better",
    ),
    ("1934 [RM10]", _set(GOALS, "goals", 0, "deposit", to=1400.0), "FAIL", "odds disagree"),
    (
        "1934 [RM10]",
        _set(GOALS, "goals", 0, "outlook", "history", "high", to=0.0),
        "FAIL",
        "out of order",
    ),
    ("1934 [RM10]", _set(GOALS, "goals", 0, "outlook", to=None), "PASS", "0 of 2 goals"),
    ("1976 [RM11]", _set(GOALS, "goals", 0, "outlook", to=None), "SKIP", "no goal with odds"),
    ("1976 [RM11]", _set(f"{GOALS}/7/path?cautious=true", "low", 1, to=0.0), "FAIL", "not end at"),
    (
        "1976 [RM11]",
        _set(f"{GOALS}/7/path?cautious=false", "low", 0, to=1e9),
        "FAIL",
        "out of order",
    ),
    ("1975 [RM11]", _set("/ledger/tax-papers", "abroad", "lines", to=[]), "SKIP", "from abroad"),
    ("1975 [RM11]", _set("/ledger/tax-papers", to=(422, {})), "SKIP", "dollar rate"),
    (
        "1975 [RM11]",
        _set("/ledger/tax-papers", "abroad", "lines", 0, "set_off", to=5.0),
        "FAIL",
        "field 462",
    ),
    ("1975 [RM11]", _set("/ledger/tax-papers", "abroad", "income", to=1.0), "FAIL", "the total"),
    ("2028 [QW4]", _set(OVERVIEW, to=(422, {})), "SKIP", "dollar rate"),
    ("2028 [QW4]", _set(OVERVIEW, "total", "start", to=None), "SKIP", "the ledger is empty"),
    ("2028 [QW4]", _set(OVERVIEW, "total", "value", to=1.0), "FAIL", "the value is not"),
    ("2028 [QW4]", _set(OVERVIEW, "total", "profit", to=1.0), "FAIL", "gain since the start"),
    ("2028 [QW4]", _set(OVERVIEW, "total", "day", "dollar", to=1.0), "FAIL", "the day's parts"),
    ("2028 [QW4]", _set(OVERVIEW, "holdings", 0, "gain", to=1.0), "FAIL", "do not add up"),
    ("2037 [QW5]", _set(OVERVIEW, to=(422, {})), "SKIP", "dollar rate"),
    ("2037 [QW5]", _set("/ledger/accounts", to=(200, [])), "SKIP", "no real account"),
    ("2037 [QW5]", _set(OVERVIEW, "accounts", "2", "value", to=1.0), "FAIL", "do not add up"),
    ("2037 [QW5]", _set(OVERVIEW, "holdings", 0, "value", to=1.0), "FAIL", "not its weight"),
    ("2069 [QW6]", _set(STRIP, 0, "change_pct", to=None), "FAIL", "1 of 2 have a price"),
    (
        "2069 [QW6]",
        _set("/settings", "settings", "general", "strip", "show", to=False),
        "SKIP",
        "the strip is off",
    ),
    ("2080 [WV1]", _set("/occurrences", "time", to=["2026-12-04"]), "FAIL", "crosses 30 on 2"),
    (
        "2092 [BT1]",
        _set("/bars?symbol=E7&interval=1D&limit=1", "bars", to=[]),
        "FAIL",
        "no daily bars yet: E7",
    ),
    ("2092 [BT1]", _set(BOARD, "run", "rows", 0, "passes", to=None), "FAIL", "a row's judgement"),
    ("2092 [BT1]", _set(BOARD, "run", to=None), "PASS", "last runs read: 1; idle cash earns 2%"),
    ("2122 [WV3]", _set(YAHOO_DOLLAR, "usd_ils", to=None), "FAIL", "no dollar rate yet from yahoo"),
    ("2122 [WV3]", _set(YAHOO_DOLLAR, "usd_ils", "rate", to=0.32), "FAIL", "90.00% apart"),
    ("2143 [WV4]", _set(WALL, 1, "change", to=0.03), "FAIL", "over 1Y: MSFT"),
    (
        "2143 [WV4]",
        _set(WALL, to=(200, [{"symbol": "AAPL", "change": None}])),
        "SKIP",
        "a year of daily",
    ),
    ("2153 [WV5]", _set(DECISIONS, "way", to=None), "SKIP", "no way to show"),
    (
        "2153 [WV5]",
        _set(DECISIONS, to=(422, {"detail": "No Bank of Israel dollar rate: the value"})),
        "SKIP",
        "dollar rate",
    ),
    ("2153 [WV5]", _set(DECISIONS, "way", "fees", to=0.0), "FAIL", "do not make the profit"),
    ("2153 [WV5]", _set(DECISIONS, "way", "put_in", to=0.0), "FAIL", "do not end at the value"),
    ("2153 [WV5]", _set(DECISIONS, "way", "sale_tax", to=-1.0), "FAIL", "not Net worth's tax"),
    ("2153 [WV5]", _set(DECISIONS, "way", "sale_tax", to=None), "PASS", "no dollar rate"),
    (
        "2153 [WV5]",
        _set("/ledger/performance?benchmark=", "invested", to=[0.0]),
        "FAIL",
        "the days do not add up",
    ),
    (
        "2153 [WV5]",
        _set("/ledger/performance?benchmark=", "days", to=["2026-01-06", "2026-02-01"]),
        "PASS",
        "a row typed ahead",
    ),
    ("2172 [WV6]", _set(A_DAY, "made", to=1.0), "FAIL", "not its square's amount"),
    ("2172 [WV6]", _set(A_DAY, "causes", to=[]), "FAIL", "do not make the day"),
    ("2172 [WV6]", _set(A_DAY, "made_of", "value", to=1.0), "FAIL", "the day's explanation"),
    ("2172 [WV6]", _set(A_DAY, "made_of", "parts", 1, "value", to=1.0), "FAIL", "its own number"),
    ("2172 [WV6]", _set(DAY_PAGE, "next", to="2026-01-06"), "FAIL", "the arrows"),
    ("2172 [WV6]", _set(DAY_PAGE, "later", 0, "day", to="2026-01-06"), "FAIL", "Known later"),
    ("2172 [WV6]", _set(DAY_PAGE, "previous", to=None), "PASS", "5 of 6 symbols"),
    ("2188 [WV7]", _set(SYMBOL_PAGE, "fired_count", to=4), "PASS", "1 of them written another way"),
    ("2188 [WV7]", _set("/ledger/holdings", "holdings", 0, "has_bars", to=False), "SKIP", "bars"),
    ("2188 [WV7]", _set(SYMBOL_PAGE, "names", to=["OTHER"]), "FAIL", "is not found"),
    ("2188 [WV7]", _set(SYMBOL_PAGE, "watched", 0, "symbol", to="X"), "FAIL", "another symbol"),
    ("2188 [WV7]", _set(SYMBOL_PAGE, "fired_count", to=0), "FAIL", "more fired"),
    ("2197 [WV8]", _set(OVERVIEW, to=(422, {})), "SKIP", "dollar rate"),
    ("2197 [WV8]", _set(OVERVIEW, "total", "start", to=None), "SKIP", "the ledger is empty"),
    ("2197 [WV8]", _set(EXPLAINED, "value", to=1.0), "FAIL", "is not the page's"),
    ("2197 [WV8]", _set(EXPLAINED, "parts", 0, "value", to=1.0), "FAIL", "its own number"),
    ("2197 [WV8]", _set(EXPLAINED, to=(500, {})), "FAIL", "Where a value comes from: HTTP 500"),
    ("2238 [CR2]", _set("/planner/constant", "parts", 0, "value", to=1.0), "FAIL", "do not add"),
    ("2238 [CR2]", _set("/planner/constant", "engine", to=9_000.0), "FAIL", "over 0.5%"),
    ("2238 [CR2]", _set("/planner/run", "difference", to=1.0), "FAIL", "the one Compare shows"),
    ("2238 [CR2]", _set("/planner/constant", to=(200, _constant(40.0))), "FAIL", "called equal"),
    ("2247 [CR3]", _set(GOAL, to=_reaches(net=1.0)), "FAIL", "not the plan that Run shows"),
    ("2247 [CR3]", _set(GOAL, to=_reaches(one_off={"solutions": []})), "FAIL", "no single amount"),
    ("2247 [CR3]", _set(GOAL, to=_reaches(1.1)), "FAIL", "do not end at the goal"),
    ("2247 [CR3]", _set(GOAL, to=_reaches(reached=None)), "FAIL", "never reached"),
    ("2247 [CR3]", _set("/planner/run", "breakeven", "price", to=1e6), "FAIL", "is not equal"),
    ("2248 [CR4]", _set("/planner/withdraw", to=_withdrawal(())), "FAIL", "no single return"),
    (
        "2248 [CR4]",
        _set("/planner/withdraw", to=_withdrawal(lasts_from=5.0)),
        "FAIL",
        "they end at that return",
    ),
    (
        "2248 [CR4]",
        _set("/planner/withdraw", to=_withdrawal(lasts_from=3.0)),
        "FAIL",
        "less is enough too",
    ),
    (
        "2248 [CR4]",
        _set("/planner/withdraw", to=_withdrawal(since=200.0)),
        "FAIL",
        "did not lower its tax",
    ),
    ("2258 [MX3a]", _set(HINDSIGHT, to=_best(per=1.6)), "FAIL", "the steps do not add up"),
    ("2258 [MX3a]", _set(HINDSIGHT, to=_best(even=1.7)), "FAIL", "even passes the best"),
    ("2258 [MX3a]", _set(HINDSIGHT, to=_best(actions=[{"net": 1.0}])), "FAIL", "the last row"),
    ("2258 [MX3a]", _set(HINDSIGHT, to=_best(warnings=["they disagree"])), "FAIL", "disagree"),
    ("2267 [MX3b]", _set(HINDSIGHT, to=_best(per=1.6)), "FAIL", "does not end at the final sum"),
    ("2277 [MX4]", _set(HINDSIGHT, to=_limited(free=1.4)), "FAIL", "leaves more than none"),
    ("2277 [MX4]", _set(HINDSIGHT, to=_limited(bound=1.4)), "FAIL", "passes its bound"),
    ("2277 [MX4]", _set(HINDSIGHT, to=_limited(share=0.6)), "FAIL", "a weight is not kept"),
    ("2277 [MX4]", _set(HINDSIGHT, to=_limited(best=1.3)), "FAIL", "less than half and half"),
    ("2302 [MX7]", _set(KNOWN, to=_without_the_future(winner=1.1)), "FAIL", "passes the most"),
    ("2302 [MX7]", _set(KNOWN, to=_without_the_future(even=1.3)), "FAIL", "is not the run's"),
    ("2302 [MX7]", _set(KNOWN, to=_without_the_future(pick="X")), "FAIL", "not in the plan"),
    ("2302 [MX7]", _set(KNOWN, to=_without_the_future(counts=9)), "FAIL", "do not add up"),
    ("2302 [MX7]", _set(LISTS, to=(200, [])), "FAIL", "no list of the S&P 500"),
    ("2335 [DH1]", _set("/backups", "mirror", to=None), "SKIP", "no second backup folder"),
    ("2335 [DH1]", _set("/backups", "encrypts", to=False), "SKIP", "no BACKUP_PASSWORD"),
    ("2335 [DH1]", _set("/backups", "plain", to=3), "FAIL", "3 older copies are not encrypted"),
    ("2344 [DH3]", _set(LUMI_BARS, "bars", 1, "volume", to=5), "FAIL", "traded on 2026-04-22"),
    ("2344 [DH3]", _set("/calendar", "events", to=[]), "FAIL", "no holiday of Tel Aviv"),
    (
        "2344 [DH3]",
        _set("/calendar", "known", "us_macro", "end", to="2026-01-01"),
        "FAIL",
        "only up to",
    ),
    ("2344 [DH3]", _set(LUMI_BARS, to=(404, {})), "SKIP", "no daily bars of LUMI.TA"),
    ("2506 [PH1]", _set("/phone", "address", to=None), "SKIP", "run scripts/phone-setup"),
    ("2506 [PH1]", _set("/phone", "open", to=False), "FAIL", "open it again"),
    ("2506 [PH1]", _set("/phone", "phones", 0, "seen", to=0.0), "FAIL", "past its 90 days"),
    ("2506 [PH1]", _set("/phone", "phones", to=[]), "PASS", "open; 0 paired"),
    ("2372 [DH8]", _set("/status", "services", 0, "state", to="late"), "FAIL", "News: not working"),
    ("2372 [DH8]", _set("/health", "attention", to=1), "FAIL", "dot does not agree"),
    ("2373 [DH8]", _set(GROWN, "days", to=[]), "SKIP", "no transactions"),
    ("2373 [DH8]", _set(MONTH, "way", "value", to=1.0), "FAIL", "ends at another value"),
    ("2373 [DH8]", _set(MONTH, "way", "start", to=1.0), "FAIL", "than its chart"),
    ("2373 [DH8]", _set(MONTH, "lines", to=[]), "FAIL", "do not add up"),
    (
        "2373 [DH8]",
        _set(MONTH, "transactions", 0, "day", to="2026-01-09"),
        "FAIL",
        "out of order",
    ),
    ("2387 [MG2]", _set(MORTGAGE, to=_repaid(bar=None)), "FAIL", "no return makes"),
    ("2387 [MG2]", _set(MORTGAGE, to=_repaid(off=2.0)), "FAIL", "do not leave the same"),
    ("2387 [MG2]", _set(FROM_HOLDING, to=(422, {})), "FAIL", "HTTP 422"),
    ("2387 [MG2]", _set(FROM_HOLDING, "sales", 0, "tax", to=1.0), "FAIL", "the simulator's"),
    ("2387 [MG2]", _set(FROM_HOLDING, "sales", 0, "net", to=1.0), "FAIL", "do not leave the rep"),
    ("2387 [MG2]", _set("/ledger/if-sold", to=(422, {})), "PASS", "no holding with a known tax"),
    ("2399 [MG3]", _set(STARTS, "sweeps", 0, "windows", to=[]), "FAIL", "no start of the short"),
    ("2399 [MG3]", _set(STARTS, "sweeps", 0, "windows", 0, "ways", to=[]), "FAIL", "two ways"),
    ("2399 [MG3]", _set(STARTS, to=(422, {})), "FAIL", "HTTP 422"),
    ("2399 [MG3]", _set(f"{FROM_START}/job", to=(409, {})), "PASS", "has no start to run it"),
    ("2399 [MG3]", _set(f"{FROM_START}/job", to=(500, {})), "FAIL", "portfolio: HTTP 500"),
    ("2399 [MG3]", _set(f"{FROM_START}/jobs/sweep", to=(422, {})), "PASS", "has no start to run"),
    ("2399 [MG3]", _set(f"{FROM_START}/jobs/sweep", "mix", to=[]), "FAIL", "are not all of it"),
    ("2409 [MG4]", _set(REFINANCE, to=_refinanced(off=2.0)), "FAIL", "do not add up"),
    ("2409 [MG4]", _set(REFINANCE, to=_refinanced(decides=None)), "FAIL", "no new rate"),
    ("2409 [MG4]", _set(SINCE, "sweeps", to=[]), "FAIL", "no month of history"),
    ("2409 [MG4]", _set(SINCE, "sweeps", 0, "starts", to=[]), "FAIL", "more months of history"),
    ("2362 [DH6]", _set(OVERVIEW, "accounts", to={}), "SKIP", "the ledger has no account"),
    ("2362 [DH6]", _set("/today", "upcoming", "end", to="2026-06-01"), "FAIL", "out of place"),
    ("2362 [DH6]", _set("/calendar", "events", to=[]), "FAIL", "are not the calendar's"),
    ("2362 [DH6]", _set(GROWN, "value", to=[1.0]), "FAIL", "ends at another value"),
    ("2357 [DH5]", _set(GROWN, "days", to=[]), "SKIP", "no transactions"),
    ("2357 [DH5]", _set(BY_DAY, "days", to=[]), "FAIL", "not Performance's days"),
    ("2357 [DH5]", _set(BY_DAY, "rest", to=None), "FAIL", "does not add up"),
    ("2357 [DH5]", _set("/ledger/allocation", "dimensions", "holding", to=[]), "FAIL", "table's"),
    ("2351 [DH4]", _set(WORTH, "parts", to=[]), "SKIP", "has a value yet"),
    ("2351 [DH4]", _set(WORTH, "parts", 0, "values", to=[1.0]), "FAIL", "not Performance's value"),
    ("2351 [DH4]", _set(WORTH, "assets", to=[]), "FAIL", "are not the assets"),
    ("2351 [DH4]", _set(WORTH, "loans", to=[]), "FAIL", "is not the loans"),
    ("2351 [DH4]", _set(WORTH, to=(500, {})), "FAIL", "Net worth: HTTP 500"),
    ("2339 [DH2]", _set(OVERVIEW, "accounts", to={}), "SKIP", "the ledger has no account"),
    ("2339 [DH2]", _set(VAR, to=_restless()), "FAIL", "another answer each time"),
    ("2329 [DH0]", _set(GROWN, "days", to=[]), "SKIP", "no transactions"),
    ("2329 [DH0]", _set(GROWN, "falls", to=[{"depth": -0.1}]), "FAIL", "is not the growth's"),
    ("2329 [DH0]", _set(GROWN, "below_peak", to=0.0), "FAIL", "the last day's fall"),
    ("2329 [DH0]", _set(GROWN, "falls", to=[{"depth": -0.2}] * 6), "FAIL", "five deepest"),
    ("2311 [MX9]", _set(HINDSIGHT, to=_best(surcharge=-0.1)), "FAIL", "more with the surtax"),
    ("2311 [MX9]", _set(FUND, to=_fund(account=1.4)), "FAIL", "is not the run"),
    ("2311 [MX9]", _set(FUND, to=_fund(both=1.7)), "FAIL", "do not add up"),
    ("2311 [MX9]", _set(FUND, to=_fund(tax=5.0)), "FAIL", "paid a tax"),
    ("2294 [MX6]", _set(PERIODS, to=_periods(years=2)), "FAIL", "is not on the map"),
    ("2294 [MX6]", _set(PERIODS, to=_periods(even=1.3)), "FAIL", "its even is not the run's"),
    ("2294 [MX6]", _set(PERIOD, to=_period(own=1.4)), "FAIL", "a period is not its run"),
    ("2294 [MX6]", _set(PERIOD, to=_period(best=1.4)), "FAIL", "each_best leaves less"),
    ("2286 [MX5]", _set(COMPARED, to=_compared(rung=1.1)), "FAIL", "less than the one under it"),
    ("2286 [MX5]", _set(HINDSIGHT, to=_best(even=1.3)), "FAIL", "is not the equal split"),
    ("2286 [MX5]", _set(COMPARED, to=_compared(own=1.4)), "FAIL", "is not the plan that ran"),
    (
        "2286 [MX5]",
        _set(COMPARED, to=_compared(untaxed=1.4)),
        "FAIL",
        "without taxes there is less",
    ),
    ("2286 [MX5]", _set(COMPARED, to=_compared(once=1.1)), "FAIL", "puts in another sum"),
    (
        "2286 [MX5]",
        _set("/planner/hindsight/deposits", to=_drawn(1.1)),
        "FAIL",
        "are not the run's",
    ),
    (
        "2267 [MX3b]",
        _set(HINDSIGHT, to=_best(actions=[{"date": "2026-12-11", "net": 1.0}])),
        "FAIL",
        "the line and the table differ",
    ),
    (
        "2267 [MX3b]",
        _set(HINDSIGHT, to=_best(actions=[{"date": "2025-01-01", "net": 1.0}])),
        "FAIL",
        "the line and the table differ",
    ),
    (
        "2267 [MX3b]",
        _set(HINDSIGHT, to=_best(between={"year": [{"profit": 1.0}]})),
        "FAIL",
        "by year do not add up",
    ),
    ("2111 [BT3]", _set(TREND, "run", to=None), "SKIP", "no Portfolio run yet"),
    ("2111 [BT3]", _set(TREND, "defaults", "symbols", to=[]), "FAIL", "on the 20 ETFs"),
    (
        "2111 [BT3]",
        _set(TREND, "run", "rows", 0, "shares", 0, "share", to=0.7),
        "FAIL",
        "more than the account",
    ),
    (
        "2111 [BT3]",
        _set(TREND, "run", "rows", 0, "passport", "tests", 0, "kept", to=0.4),
        "FAIL",
        "not its threshold's",
    ),
    (
        "2132 [BT4]",
        _set(LIFE, "failures", to=[]),
        "PASS",
        "ideas 1, tested 0, on paper 1, retired 1; lines in the failure log: 0",
    ),
    ("2162 [BT5]", _set(LIFE, "bots", 1, "waiting", to=False), "FAIL", "does not wait"),
    ("2162 [BT5]", _set(LIFE, "bots", 1, "left", to=None), "FAIL", "that goes on"),
    ("2162 [BT5]", _set(LIFE, "bots", 0, "needs", to=[]), "FAIL", "for what"),
    ("2132 [BT4]", _set(LIFE, "bots", 1, "stage", to="retired"), "FAIL", "not those of Accounts"),
    ("2132 [BT4]", _set(LIFE, "failures", 0, "why", to=""), "FAIL", "says no reason"),
    (
        "2132 [BT4]",
        _set("/accounts", 0, "stop_rule", "sessions", to=59),
        "FAIL",
        "before it had its sessions",
    ),
    (
        "2132 [BT4]",
        _set(f"/accounts/{RUNNING}", "now", "legs", 0, "target", to=1.1),
        "FAIL",
        "more than the account",
    ),
    ("1913 [RM9]", _set("/ledger/theses", "symbols", to=[]), "SKIP", "nothing is held"),
    (
        "1913 [RM9]",
        _set(RULES, "rules", to=[]),
        "SKIP",
        "no rule is switched on yet (Portfolio > Decisions > My rules); 1 of 2 held",
    ),
    ("1913 [RM9]", _set(RULES, "breaches", 1, "broken", to=[]), "FAIL", "than the list"),
    ("1913 [RM9]", _set(RULES, "rules", 0, "since", "kept", to=5), "FAIL", "different trades"),
    ("1913 [RM9]", _set(RULES, "breaches", 0, "reason", to=""), "PASS", "3 rules on; 2 trades"),
    ("1854 [RM7]", _set(DECISIONS, "days", to=[]), "SKIP", "nothing to compare"),
    ("1854 [RM7]", _set(DECISIONS, "to_index", to=None), "SKIP", "SPY has no price"),
    ("1854 [RM7]", _set(DECISIONS, "contributions", 1, "total", to=0.0), "FAIL", "to the profit"),
    ("1854 [RM7]", _set(DECISIONS, "ahead_index", 1, to=0.0), "FAIL", "the table's gap"),
    ("1854 [RM7]", _set(DECISIONS, "evidence_index", "told", to=True), "FAIL", "luck and"),
    ("1854 [RM7]", _set(DECISIONS, "evidence_index", "months", to=3), "PASS", "3 full months"),
    (
        "1724 [LK5]",
        _set("/sectors/rotation", "points", 0, "trail", 0, "x", to=101.1),
        "FAIL",
        "not the map's point on 2026-12-11",
    ),
    ("1724 [LK5]", _set("/sectors/rotation", "points", 0, "trail", to=[]), "SKIP", "too few bars"),
    (
        "1724 [LK5]",
        _set(
            "/sectors/rotation?watchlist=Mine&normalized=true",
            to=(200, {"points": [{"quadrant": "lagging"}], "converted": []}),
        ),
        "FAIL",
        "changed a quadrant",
    ),
]


def test_every_check_has_a_case_that_does_not_pass() -> None:
    # The Planner skill's: test_the_planner_skill_prints_its_assumptions_after_its_warnings.
    assert set(BY_STEPS) - {"1449 [UT7]"} <= {steps for steps, *_ in CASES}


@pytest.mark.parametrize(("steps", "change", "verdict", "reason"), CASES)
def test_a_check_on_changed_answers(steps: str, change: Change, verdict: str, reason: str) -> None:
    answers = _good()
    change(answers)

    line = _line(steps, answers)

    assert line.startswith(f"{verdict}  {steps}  "), line
    assert reason in line, line
    for secret in SECRETS:
        assert secret not in line, line


def _without(answers: dict[str, Any], symbol: str) -> None:
    status, known = answers["/symbols"]
    answers["/symbols"] = (status, [s for s in known if s["symbol"] != symbol])


def _no_oil(answers: dict[str, Any]) -> None:
    _without(answers, "CL=F")


#: What every real app has and the test data may not: a FAIL on yours, a SKIP on an app that runs on
#: test data.
NO_DATA: list[tuple[str, Change, str]] = [
    ("2 [M0]", _set("/backups", "backups", to=[]), "no app-"),
    (
        "2 [M0]",
        _set("/backups", "backups", to=[{"name": "app-20261219T120000Z.db", "kind": "app"}]),
        "no bars-",
    ),
    ("686 [DEF1-DEF11]", _set("/settings", "revision", to=0), "never saved"),
    ("870 [QB4]", _set(UNIVERSE, "sectors", to=[{"members": 495}]), "1 sectors, expected 11"),
    (
        "1249 [AB4]",
        _set("/watchlists", "watchlists", 1, "sections", 0, "symbols", to=["HRL-F4.TA"]),
        "has no ",
    ),
    ("1250 [AB4]", _set(MTF_BARS, "bars", 0, "time", to="2024-01-02"), "expected 2023-02"),
    (
        "1251 [AB4]",
        _set("/data-quality?symbol=TEVA.TA", to=_quality(0, 1_127)),
        "expected about a fifth",
    ),
    ("1254 [AB5]", _no_oil, "CL=F is not in the universe"),
    ("1519 [XY11b]", _set("/symbols/tase?query=TA-125", to=(200, [])), "TA-125 does not show"),
    ("1520 [XY11b]", _set("/symbols/tase/ESLT.TA", "first", to="2024-08-05"), "from 2024-08-05"),
    ("1530 [XY13]", _set("/ledger/performance", "benchmark", to=None), "not SPXTR"),
    ("2092 [BT1]", _set(BOARD, "diversified", to=ETFS[:1]), "1 of 20 diversified"),
]


@pytest.mark.parametrize(("steps", "change", "reason"), NO_DATA)
def test_what_the_test_data_does_not_have_fails_on_real_data_only(
    steps: str, change: Change, reason: str
) -> None:
    answers = _good()
    change(answers)
    real = _line(steps, answers)
    assert real.startswith(f"FAIL  {steps}  "), real
    assert reason in real

    answers["/health"] = (200, {"offline": True})  # Settings > Market data > Offline: yours still
    assert _line(steps, answers).split(" (")[0] == real.split(" (")[0]

    _without(answers, "QQQ")
    on_test_data = _line(steps, answers)
    assert on_test_data.startswith(f"SKIP  {steps}  "), on_test_data
    assert reason in on_test_data
    assert "(this app runs on test data)" in on_test_data


def _failed_backup(answers: dict[str, Any]) -> None:
    answers["/backups"][1].update(backups=[], warning=SECRET_NAME)


@pytest.mark.parametrize(
    ("steps", "change", "reason"),
    [
        ("2 [M0]", _failed_backup, "backup warning"),
        ("870 [QB4]", _set(UNIVERSE, "sectors", to=[]), "do not add up"),
        ("1251 [AB4]", _set("/data-quality?symbol=TEVA.TA", to=_quality(1250, 2500)), "fifth"),
        ("1530 [XY13]", _set("/ledger/performance", "benchmark_growth", to=[0.97]), "not SPXTR"),
    ],
)
def test_a_wrong_answer_on_the_test_data_still_fails(
    steps: str, change: Change, reason: str
) -> None:
    answers = {**_good(), "/health": (200, {"offline": True})}
    _without(answers, "QQQ")
    change(answers)
    line = _line(steps, answers)
    assert line.startswith(f"FAIL  {steps}  "), line
    assert reason in line


def test_check_splits_reads_the_ledger_and_changes_nothing() -> None:
    answers = _good()
    empty: tuple[int, Any] = (200, [])
    reads: Iterator[tuple[int, Any]] = iter([answers["/ledger/transactions"], empty])

    def transactions(body: Any) -> tuple[int, Any]:
        return next(reads)

    answers["/ledger/transactions"] = transactions

    line = _line("1528 [XY12]", answers)

    assert line.startswith("FAIL  1528 [XY12]  Check splits: the ledger changed"), line


def test_the_planner_skill_prints_its_assumptions_after_its_warnings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers = _good()
    commands: list[Any] = []

    def planned(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        commands.append(args[0])
        return _planned()(*args, **kwargs)

    monkeypatch.setattr(demo_day.subprocess, "run", planned)
    assert _line("1449 [UT7]", answers).startswith("PASS  1449 [UT7]  ")
    [command] = commands
    assert command[1:3] == [str(demo_day.PLANNER), "market"]
    # DC1: run by an app on another port, the skill is not sent to 8000.
    [check] = [c for c in demo_day.CHECKS if c.steps == "1449 [UT7]"]
    [line] = demo_day.run([check], demo_day.Api(_send(answers), "http://127.0.0.1:8010/api"))
    assert line.startswith("SKIP  1449 [UT7]  ")
    assert len(commands) == 1

    monkeypatch.setattr(demo_day.subprocess, "run", _planned("Totals\n"))
    assert "no 'Assumptions:' line" in _line("1449 [UT7]", answers)
    monkeypatch.setattr(demo_day.subprocess, "run", _planned("\nAssumptions:\n\nWarnings:\n"))
    assert "before 'Warnings:'" in _line("1449 [UT7]", answers)
    # A failure is its exit code only: the skill's output is not copied into the report.
    monkeypatch.setattr(demo_day.subprocess, "run", _planned(f"{SECRET_NAME}\n", code=1))
    line = _line("1449 [UT7]", answers)
    assert "FAIL  1449 [UT7]" in line
    assert "the skill exited 1" in line
    assert "chartlab-planner's Market plan with the body {" in line
    assert SECRET_NAME not in line
    monkeypatch.setattr(demo_day.subprocess, "run", _planned(code=3))
    with pytest.raises(NotRunningError):
        _line("1449 [UT7]", answers)


def _broken(method: str, url: str, body: Any) -> tuple[int, Any]:
    """Every path an error whose problem holds the user's values (a private path's title too)."""
    personal = url.startswith(("/accounts", "/agents", "/ledger"))
    detail = f"{SECRET_NAME} holds {SECRET_SYMBOL} worth {SECRET_AMOUNT}"
    return 500, {"title": detail if personal else "Internal Server Error", "detail": detail}


def _shapeless(method: str, url: str, body: Any) -> tuple[int, Any]:
    """Every path a JSON of an unexpected shape, made of the user's values."""
    return 200, {SECRET_SYMBOL: SECRET_AMOUNT, SECRET_NAME: [SECRET_AMOUNT]}


@pytest.mark.parametrize("answers", ["good", "broken", "shapeless"])
def test_no_line_shows_a_value_of_yours(answers: str) -> None:
    sends = {"good": _send(_good()), "broken": _broken, "shapeless": _shapeless}

    lines = demo_day.run(demo_day.CHECKS, demo_day.Api(sends[answers]))

    assert len(lines) == len(demo_day.CHECKS)
    for line in lines:
        for secret in SECRETS:
            assert secret not in line, line


def test_a_private_read_says_what_failed_and_its_status_only() -> None:
    lines = demo_day.run(demo_day.CHECKS, demo_day.Api(_broken))
    reasons = {line.split("  ")[1]: line.split(": ", 1)[1] for line in lines}

    assert reasons["65 [AG4]"].startswith("the paper accounts: HTTP 500 (")
    assert reasons["1528 [XY12]"].startswith("the ledger: HTTP 500 (")
    assert reasons["2 [M0]"].startswith("GET /backups: HTTP 500 Internal Server Error (")


def test_every_step_of_the_demo_day_has_a_check_of_its_name() -> None:
    """The app shows a check's result beside its step (DC1)."""
    named = {check.steps for check in demo_day.CHECKS}
    steps = read(REPO_ROOT / "HANDOFF.md")
    assert [s.id for s in steps if s.kind == "demo_day" and s.id not in named] == []
