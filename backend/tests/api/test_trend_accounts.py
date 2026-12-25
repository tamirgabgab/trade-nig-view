"""A paper account on a row of the Portfolio board (BT4, ADR 0264): opened as the row stands, run
close by close on the fake clock, read by everything that reads an account."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from typing import Any, cast

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.agent import accounts as acc
from app.agent import service as service_module
from app.agent.service import AgentService, describe
from app.agent.trend import HISTORY_LIMIT
from app.api import failures
from app.api import trend_portfolio as board
from app.api.agents import Desk
from app.backtest.market import close_times
from app.data.bar_service import BarService
from app.data.trading_calendar import nyse_hours
from app.errors import NoDataError, SymbolNotFoundError
from app.models.bars import Interval
from app.models.symbols import SymbolInfo
from app.tools import catalog
from tests.api import test_accounts as live
from tests.api.test_accounts import WHY, Clock
from tests.api.test_trend_portfolio import config, ran
from tests.skills.conftest import Ran, skill  # noqa: F401  # pyright: ignore[reportUnusedImport]
from tests.unit.test_trend_portfolio import info

_at = live._at  # pyright: ignore[reportPrivateUsage]
_journal = live._journal  # pyright: ignore[reportPrivateUsage]
_state = live._state  # pyright: ignore[reportPrivateUsage]
clock = live.clock  # the fixture

SYMBOLS = ["AAPL", "SPY", "MSFT", "JPM"]
FIRST = date(2026, 11, 2)
JPM_LAST = (date(2026, 11, 5) - date(1970, 1, 1)).days * 86_400  # the last bar of the one that ends


def _closes(first: date, last: date) -> list[int]:
    """The sessions' closes as the app reads a daily bar's: a short day's at the usual hour."""
    days = nyse_hours()[0]
    lo, hi = ((d - date(1970, 1, 1)).days for d in (first, last))
    times = days[(days >= lo) & (days <= hi)] * 86_400
    return close_times(times, Interval.D1, info("SPY")).tolist()


class Friday(date):
    @classmethod
    def today(cls) -> Friday:
        return cls(2026, 10, 30)


def _board(api: TestClient, **changes: Any) -> dict[str, Any]:
    body = config(SYMBOLS, in_sample_years=1, holdout_pct=10, cost_pct=0.1, **changes)
    out = ran(api, body)
    assert out["error"] is None, out
    return out


@pytest.fixture
def run(api: TestClient, clock: Clock, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """The board's run of that Friday."""

    def then() -> str:
        return "2026-10-30T20:00:00+00:00"

    monkeypatch.setattr(board, "date", Friday)
    monkeypatch.setattr(failures, "now_text", then)
    return _board(api)


def _start(api: TestClient, way: str = "fixed", **rest: Any) -> dict[str, Any]:
    body = {"name": f"Trend {way}", "way": way, "capital": 100_000, **rest}
    answer = api.post("/api/accounts/trend", json=body)
    assert answer.status_code == 200, answer.text
    return cast(dict[str, Any], answer.json())


def _service(api: TestClient, clock: Clock) -> AgentService:
    s = _state(api)
    desk = Desk(
        s.agents, s.agent_journal, s.strategies, s.bar_service, s.python_strategies,
        s.spread_profiles, None, s.records,
    )  # fmt: skip
    return AgentService(desk, s.agent_notes, s.agent_boards, clock=clock, thread=False)


def _step(service: AgentService, clock: Clock, close: int) -> int:
    clock.now = _at(close + acc.FINAL_S)
    done = service.step().accounts
    service.reconcile_due()
    return done


def test_it_opens_on_the_row_as_it_stands_and_buys_at_its_first_open(
    api: TestClient, clock: Clock, run: dict[str, Any]
) -> None:
    rows = {r["way"]: r for r in run["rows"]}
    account = _start(api, "average")
    plan = account["trend"]
    assert plan["lines"] == rows["average"]["model"]
    assert plan["symbols"] == SYMBOLS
    assert (plan["until"], plan["role"]) == ("2026-10-29", "risk")
    assert (plan["passes"], plan["robust"]) == (rows["average"]["passes"], None)
    assert (account["portfolio"], account["limits"], account["side"]) == (True, None, "long")
    assert account["models"] == [account["model"]] == ["Trend portfolio · Average"]
    assert account["start"] == FIRST.isoformat()
    # Its costs are the run's, not the profile's.
    definition = _state(api).agents.get(account["id"])[1]["definition"]
    assert definition["settings"]["cost_pct"] == 0.1
    assert definition["settings"]["calc"]["cash_interest"]

    # Friday's close decided: the orders are there before Monday's open.
    service = _service(api, clock)
    assert service.step().accounts == 1
    assert service.step().accounts == 0
    orders = [r for r in _journal(api, account["id"]) if r["kind"] == "order"]
    assert {r["action"] for r in orders} == {"buy"}
    view = api.get(f"/api/accounts/{account['id']}").json()
    assert view["late"] == []
    assert (view["positions"], view["equity"]) == ([], pytest.approx(100_000))
    assert {p["symbol"] for p in view["pending"]} == {r["symbol"] for r in orders}
    assert {p["action"] for p in view["pending"]} == {"buy"}
    now = view["now"]
    assert (now["decided"], now["next"]) == ("2026-10-30", "2026-11-30")
    wanted = {x["symbol"]: x["target"] for x in now["legs"]}
    assert {r["symbol"]: r["detail"]["to_pct"] for r in orders} == pytest.approx(
        {s: t for s, t in wanted.items() if t}
    )
    assert "buy" in service.notes().log[-1].body.lower()

    # Monday fills them.
    monday = _closes(FIRST, FIRST)[0]
    assert _step(service, clock, monday) == 1
    view = api.get(f"/api/accounts/{account['id']}").json()
    assert {p["symbol"] for p in view["positions"]} == {r["symbol"] for r in orders}
    assert view["pending"] == view["trades"] == []
    # Today says Buy of them, not Entry (BT6).
    (day,) = api.get("/api/today", params={"since": 0}).json()["accounts"]
    assert {(f["symbol"], f["part"]) for f in day["fills"]} == {(r["symbol"], True) for r in orders}
    invested = sum(x["share"] for x in view["now"]["legs"])
    assert invested == pytest.approx(sum(t or 0 for t in wanted.values()), abs=2)
    assert _step(service, clock, monday + 60) == 0


def test_a_restart_and_every_reader(
    api: TestClient,
    clock: Clock,
    monkeypatch: pytest.MonkeyPatch,
    skill: Callable[..., Ran],  # noqa: F811
) -> None:
    monkeypatch.setattr(board, "date", Friday)
    _board(api, rhythms=["week"])
    account = _start(api, "average")["id"]
    service = _service(api, clock)
    service.step()
    closes = _closes(FIRST, date(2026, 11, 20))
    for i, close in enumerate(closes):
        if i == 10:
            service = _service(api, clock)  # a restart
        assert _step(service, clock, close) == 1
    rows = _journal(api, account)
    runs = [r for r in rows if r["kind"] == "run"]
    assert not any(r["detail"]["diverged"] for r in runs)
    assert len(runs) == len(closes) + 1
    seen = [(r["kind"], r["known_at"], r["symbol"]) for r in rows if r["kind"] in ("order", "fill")]
    assert len(set(seen)) == len(seen)
    decided = {r["known_at"] for r in rows if r["kind"] == "order"}
    fridays = [t for t in _closes(date(2026, 10, 30), date(2026, 11, 20)) if _at(t).weekday() == 4]
    assert decided == set(fridays)

    # Its band: its row's own record, frozen as it opened.
    e = api.get(f"/api/agents/{account}/evaluation").json()
    assert e["band"]["status"] == "ready"
    assert e["band"]["exact"]
    assert (e["sessions"], e["band"]["state"]) == (len(closes), None)
    assert (e["trades"]["enough"]["have"], e["calibration"]["n"], e["by_symbol"]) == (0, 0, [])
    assert e["track"]["needed"] is None or e["track"]["needed"] > 0
    # Nothing to reconcile: it reads final daily bars only.
    assert api.get(f"/api/agents/{account}/reconcile").json() is None
    refused = api.post(f"/api/agents/{account}/reconcile")
    assert refused.status_code == 422
    assert "final daily bars" in refused.json()["detail"]
    # The chart's marks: parts of a position, never a win or a loss; no paper trade in the lessons.
    symbol = next(r["symbol"] for r in rows if r["kind"] == "fill")
    marks = api.get("/api/accounts/fills", params={"symbol": symbol}).json()
    assert marks
    assert {m["win"] for m in marks} == {None}
    assert api.get("/api/accounts/lessons").json()["trades"] == 0
    # Sizing reads its dollars and positions.
    sized = live.accounts_api.account_book(_desk(api), account)
    assert sized is not None
    assert sized.equity == pytest.approx(
        sized.cash + sum(p.units * p.price for p in sized.positions), rel=1e-3
    )
    assert api.get(f"/api/accounts/{account}/factors").status_code == 200
    # Not one of the profile's own accounts, nor of its Claude reviews.
    assert api.get("/api/recommendations/position/calibration").json()["since"] is None

    # Claude's two readers of the accounts: the tool and the skill.
    def send(method: str, url: str, body: Any) -> tuple[int, Any]:
        r = api.request(method, f"/api{url}", json=body)
        return r.status_code, r.json()

    [row] = catalog.call("paper_accounts", {}, send)["answer"]
    assert row["display"]["equity"].startswith("₪")
    said = skill(api, "chartlab-agents", "position")
    assert said.code == 0, said.out
    assert row["display"]["equity"].split(" ")[0] in said.out


def _desk(api: TestClient) -> Desk:
    s = _state(api)
    return Desk(
        s.agents, s.agent_journal, s.strategies, s.bar_service, s.python_strategies,
        s.spread_profiles, None, s.records,
    )  # fmt: skip


def test_a_dividend_since_is_no_divergence(
    api: TestClient, clock: Clock, run: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The adjusted bars before a dividend move by a factor: the units and prices of the journal's
    rows do too, their shares do not."""
    account = _start(api)["id"]
    service = _service(api, clock)
    service.step()
    closes = _closes(FIRST, date(2026, 11, 6))
    for close in closes[:3]:
        _step(service, clock, close)
    bars = cast(BarService, _state(api).bar_service)
    real = bars.get_bars

    def paid(symbol: str, interval: Any, **kwargs: Any) -> Any:
        out = real(symbol, interval, **kwargs)
        f = out.frame
        k = np.where(f.time < (date(2026, 11, 5) - date(1970, 1, 1)).days * 86_400, 0.99, 1.0)
        scaled = f.from_columns(
            f.time, f.open * k, f.high * k, f.low * k, f.close * k, f.close * k, f.volume
        )
        return live.replace(out, frame=scaled)

    monkeypatch.setattr(bars, "get_bars", paid)
    for close in closes[3:]:
        _step(service, clock, close)
    runs = [r for r in _journal(api, account) if r["kind"] == "run"]
    assert [r["detail"]["late"] + len(r["detail"]["gone"]) for r in runs] == [0] * len(runs)


def test_it_waits_for_every_asset_s_bar(
    api: TestClient, clock: Clock, run: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    account = _start(api)
    service = _service(api, clock)
    service.step()
    monday, tuesday = _closes(FIRST, FIRST + timedelta(days=1))
    bars = cast(BarService, _state(api).bar_service)
    real, short = bars.get_bars, True

    def late(symbol: str, interval: Any, **kwargs: Any) -> Any:
        out = real(symbol, interval, **kwargs)
        if symbol != "JPM" or not short:
            return out
        n = int(np.searchsorted(out.frame.time, (FIRST - date(1970, 1, 1)).days * 86_400))
        return live.replace(out, frame=out.frame.take(slice(0, n)))

    monkeypatch.setattr(bars, "get_bars", late)
    assert _step(service, clock, monday) == 0
    waits = [n for n in service.notes().log if "waits" in n.title]
    assert waits == []  # not at once: a bar may come a little late
    for later in (7200, 9000):
        clock.now = _at(monday + later)
        assert service.step().accounts == 0
    waits = [n for n in service.notes().log if "waits" in n.title]
    assert len(waits) == 1  # said once
    assert "2026-11-02 for JPM" in waits[0].body
    short = False
    assert _step(service, clock, tuesday) == 1
    rows = _journal(api, account["id"])
    fills = [r for r in rows if r["kind"] == "fill"]
    assert {r["known_at"] for r in fills} == {monday}  # Monday's, once its last bar came


def test_an_account_keeps_whether_its_row_passed_on_the_holdout(
    api: TestClient, clock: Clock, run: dict[str, Any]
) -> None:
    held = {r["way"]: r["holdout"] and r["holdout"]["passes"] for r in run["rows"]}
    assert {way: _start(api, way)["trend"]["holdout"] for way in held} == held
    assert [v is not None for v in held.values()].count(True) == 1  # only the top row is run on it


def _upto(out: Any) -> Any:
    n = int(np.searchsorted(out.frame.time, JPM_LAST, side="right"))
    return live.replace(out, frame=out.frame.take(slice(0, n)))


def _end_jpm(bars: BarService, monkeypatch: pytest.MonkeyPatch) -> None:
    real = bars.get_bars

    def ended(symbol: str, interval: Any, limit: int = 1, **kwargs: Any) -> Any:
        if symbol != "JPM":
            return real(symbol, interval, limit=limit, **kwargs)
        out = _upto(real(symbol, interval, limit=HISTORY_LIMIT, **kwargs))
        return live.replace(out, frame=out.frame.take(slice(-limit, None)))

    monkeypatch.setattr(bars, "get_bars", ended)


def test_an_asset_whose_downloads_fail_is_not_sold_as_one_that_stopped(
    api: TestClient, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR 0271: a download that failed says nothing about it. The account waits, and Retire sells
    at the last close its assets share."""
    monkeypatch.setattr(board, "date", Friday)
    _board(api, rhythms=["week"])
    account = _start(api, "average")["id"]
    service = _service(api, clock)
    service.step()
    bars = cast(BarService, _state(api).bar_service)
    coverage, history = bars.coverage, bars.history

    def failing(symbol: SymbolInfo, base: Interval) -> Any:
        held = coverage(symbol, base)
        assert held is not None
        return live.replace(held, fetched_at=JPM_LAST + 86_000) if symbol.symbol == "JPM" else held

    def unread(symbol: SymbolInfo, *args: Any, **kwargs: Any) -> Any:
        if symbol.symbol == "JPM":
            raise NoDataError("No 1D data for JPM")
        return history(symbol, *args, **kwargs)

    _end_jpm(bars, monkeypatch)
    monkeypatch.setattr(bars, "coverage", failing)
    closes = _closes(FIRST, date(2026, 11, 20))
    assert sum(_step(service, clock, close) for close in closes[:-1]) == 4  # to the 5th
    clock.now = _at(closes[-1] + 7 * 3600)
    with monkeypatch.context() as m:
        m.setattr(bars, "history", unread)  # not one bar of it: the account says it waits
        assert service.step().accounts == 0
    said = [n for n in service.notes().log if "JPM" in n.body]
    assert {n.title for n in said} == {"Trend average: waits for an asset"}
    assert "2026-11-20" in said[-1].body
    legs = api.get(f"/api/accounts/{account}").json()["now"]["legs"]
    assert all(x["ended"] is None for x in legs)
    done = api.post(f"/api/accounts/{account}/retire", json=WHY)
    assert (done.status_code, done.json()["status"]) == (200, "retired")
    rows = [r for r in _journal(api, account) if r["kind"] in ("order", "fill")]
    assert max(r["known_at"] for r in rows) <= closes[3]


def test_an_asset_that_stopped_trading_does_not_stop_the_account(
    api: TestClient, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR 0271: ten days with no bar, and the account goes on without it; the page and Retire read
    it also once the universe no longer has it."""
    monkeypatch.setattr(board, "date", Friday)
    _board(api, rhythms=["week"])
    account = _start(api, "average")["id"]
    service = _service(api, clock)
    service.step()
    closes = _closes(FIRST, date(2026, 11, 20))  # the fixtures' last
    bars = cast(BarService, _state(api).bar_service)
    resolve, cached = bars.resolve, bars.cached

    def unknown(symbol: str) -> Any:
        if symbol == "JPM":
            raise SymbolNotFoundError("Unknown symbol 'JPM' (not in the universe)")
        return resolve(symbol)

    _end_jpm(bars, monkeypatch)
    advance, tries = service_module.advance, list[int]()

    def flaky(*args: Any) -> Any:
        if args[-1] >= _at(closes[-5]) and len(tries) < 2:
            tries.append(1)
            raise ZeroDivisionError  # the first two runs without it
        return advance(*args)

    monkeypatch.setattr(service_module, "advance", flaky)
    ran = [_step(service, clock, close) for close in closes[:-1]]
    days = [_at(c).date().isoformat() for c, n in zip(closes, ran, strict=False) if n == 0]
    assert (days[0], days[-1]) == ("2026-11-06", "2026-11-17")  # the 16th: eleven days
    said = [n for n in service.notes().log if "stopped trading" in n.title]
    assert len(said) == 1  # once, with the run that sells it; a restart or not
    assert "JPM (last bar 2026-11-05)" in said[0].body
    rows = _journal(api, account)
    assert not any(r["detail"]["diverged"] for r in rows if r["kind"] == "run")
    view = api.get(f"/api/accounts/{account}").json()
    assert {x["symbol"]: x["ended"] for x in view["now"]["legs"] if x["ended"]} == {
        "JPM": "2026-11-05"
    }
    assert "JPM" not in {p["symbol"] for p in view["positions"]}  # a Friday sold it

    monkeypatch.setattr(bars, "resolve", unknown)

    def kept(info: SymbolInfo, base: Interval) -> Any:
        return _upto(cached(info, base))

    monkeypatch.setattr(bars, "cached", kept)
    again = api.get(f"/api/accounts/{account}")
    assert again.status_code == 200, again.text
    assert again.json()["curve"] == pytest.approx(view["curve"])
    assert _step(_service(api, clock), clock, closes[-1]) == 1
    assert len([n for n in service.notes().log if "stopped trading" in n.title]) == 1
    done = api.post(f"/api/accounts/{account}/retire", json=WHY)
    assert (done.status_code, done.json()["status"]) == (200, "retired")
    assert api.get(f"/api/accounts/{account}").status_code == 200


def test_retired_it_is_sold_and_says_why(
    api: TestClient, clock: Clock, run: dict[str, Any]
) -> None:
    account = _start(api)["id"]
    service = _service(api, clock)
    service.step()
    for close in _closes(FIRST, date(2026, 11, 4)):
        _step(service, clock, close)
    done = api.post(f"/api/accounts/{account}/retire", json=WHY).json()
    assert (done["status"], done["retired_why"]) == ("retired", WHY["reason"])
    view = api.get(f"/api/accounts/{account}").json()
    assert (view["positions"], view["pending"], view["now"]) == ([], [], None)


def test_what_is_refused(api: TestClient, clock: Clock, run: dict[str, Any]) -> None:
    first = _start(api)
    same = api.post("/api/accounts/trend", json={"name": first["name"], "way": "search"})
    assert (same.status_code, same.json()["code"]) == (409, "account_exists")
    _start(api, "search")  # several at once, one a row or more
    store = _state(api).leaderboard
    revision, document = board.read_run(store)
    assert document is not None
    store.put(board.NAME, revision, document | {"rows": {}})
    gone = api.post("/api/accounts/trend", json={"name": "x", "way": "average"})
    assert gone.status_code == 404


def test_words() -> None:
    row = live.JournalRow(
        kind="order",
        symbol="SPY",
        action="buy",
        units=3.2,
        detail={"from_pct": 0.0, "to_pct": 12.5},
    )
    assert describe(row) == "buy SPY at the next open, 0.00% to 12.50% of the account"
    sold = row.model_copy(update={"kind": "fill", "action": "sell", "price": 500.0})
    assert describe(sold) == "sold SPY at 500.00, 0.00% to 12.50% of the account"
