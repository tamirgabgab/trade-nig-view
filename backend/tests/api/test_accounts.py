"""``/api/accounts`` and ``AgentService`` (AG2): a live account on a fake clock, its bars served one
by one; no decision on a bar still open, nothing twice across a restart, its equity the engine's
on the same bars, its shekels, pause, retire, the notes, the late summary and the board."""

from __future__ import annotations

import json
import threading
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.agent import accounts as acc
from app.agent import service as service_module
from app.agent.definition import AgentDefinition
from app.agent.journal import JournalRow
from app.agent.runner import run_agent
from app.agent.service import AgentService, board_change, describe
from app.api import accounts as accounts_api
from app.api import agents as agents_api
from app.api.agents import Desk, started_of
from app.api.leaderboard import DEFAULTS
from app.backtest.profiles import ProfileId
from app.data.bar_service import BarService, BarsResult
from app.data.trading_calendar import nyse_hours
from app.errors import DataUnavailableError
from app.macro.series import MacroSeries
from app.storage.documents import SCHEMA_VERSION, DocumentStore
from tests.api.test_agents import first_reads
from tests.api.test_strategies import SMA_CROSS

MODEL = "Position — v1 · long+short"
SYMBOLS = ["AAPL", "SPY", "MSFT"]
START = datetime(2026, 10, 30, 21, 0, tzinfo=UTC)  # Friday 17:00 New York: Monday starts
RTOL = 1e-12
WHY = {"reason": "it follows the market and no more"}
#: The rows a run decides: its limits' too (AG4)
DECIDED = ("order", "fill", "block", "kill")


class Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def _state(api: TestClient) -> Any:
    return cast(FastAPI, api.app).state


def _service(api: TestClient, clock: Clock) -> AgentService:
    """A new service on the app's stores (a restart), stepped by hand on ``clock``."""
    s = _state(api)
    desk = Desk(
        s.agents, s.agent_journal, s.strategies, s.bar_service, s.python_strategies,
        s.spread_profiles,
    )  # fmt: skip
    s.agent_service = AgentService(desk, s.agent_notes, s.agent_boards, clock=clock, thread=False)
    return s.agent_service


@pytest.fixture
def clock(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> Clock:
    """The app's clock, and its provider serving only the bars that have opened by it (the one
    still open with them)."""
    now = Clock(START)
    cast(FastAPI, api.app).dependency_overrides[agents_api.clock] = now
    service = cast(BarService, _state(api).bar_service)
    real = service.get_bars

    def served(symbol: str, interval: Any, **kwargs: Any) -> BarsResult:
        if kwargs.get("until") is None:  # the provider has nothing after today
            kwargs["until"] = now().date()
        limit = kwargs.pop("limit", 5000)  # the newest of those opened by now
        bars = real(symbol, interval, **kwargs)
        opened = int(np.searchsorted(bars.frame.time, now().timestamp(), side="right"))
        return replace(bars, frame=bars.frame.take(slice(max(opened - limit, 0), opened)))

    monkeypatch.setattr(service, "get_bars", served)
    return now


@pytest.fixture
def model(api: TestClient) -> str:
    store = cast(DocumentStore, _state(api).strategies)
    document: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "strategy": SMA_CROSS,
        "model": {"data_until": "2026-06-01", "symbols": SYMBOLS},
    }
    store.put(MODEL, 0, document)
    return MODEL


def _open(api: TestClient, capital: float = 100_000, **rest: Any) -> dict[str, Any]:
    body = {"profile": "position", "model": MODEL, "capital": capital, **rest}
    r = api.post("/api/accounts", json=body)
    assert r.status_code == 200, r.text
    return cast(dict[str, Any], r.json())


def _closes(first: date, last: date) -> list[int]:
    """The NYSE sessions' closes from ``first`` to ``last``."""
    days, _, closes = nyse_hours()
    lo = (first - date(1970, 1, 1)).days
    hi = (last - date(1970, 1, 1)).days
    return [int(c) for d, c in zip(days, closes, strict=True) if lo <= d <= hi]


def _at(t: int) -> datetime:
    return datetime.fromtimestamp(t, UTC)


def _journal(api: TestClient, account: str) -> list[dict[str, Any]]:
    return list(api.get(f"/api/agents/{account}/journal").json())


def _key(row: dict[str, Any]) -> tuple[Any, ...]:
    keys = ("kind", "known_at", "bar_time", "strategy", "symbol", "action", "side", "reason")
    return tuple(row[k] for k in (*keys, "units", "price", "at"))


def _events(rows: list[dict[str, Any]]) -> list[tuple[Any, ...]]:
    return [_key(r) for r in rows if r["kind"] in DECIDED]


def test_an_account_starts_flat_at_the_next_session_in_shekels(
    api: TestClient, clock: Clock, model: str
) -> None:
    choices = api.get("/api/accounts/models/position").json()
    assert choices == [{"name": MODEL, "edge": True, "side": "both", "passport": None}]
    account = _open(api)
    assert (account["start"], account["status"], account["side"]) == ("2026-11-02", "live", "both")
    assert account["rate0_day"] == "2026-10-30"  # the BoI's last rate before the start
    assert account["dollars"] == pytest.approx(100_000 / account["rate0"], rel=RTOL)
    assert account["cursor"] is None
    assert account["equity"] is None
    again = api.post("/api/accounts", json={"profile": "position", "model": MODEL})
    assert (again.status_code, again.json()["code"]) == (409, "account_exists")
    # A forward agent of AG0 on the same model hashes as before AG2: no account block.
    definition = AgentDefinition.model_validate(
        {"profile": "position", "strategies": [{"strategy": MODEL, "symbols": ["AAPL"]}],
         "start": "2026-11-02", "mode": "forward"}
    )  # fmt: skip
    assert "account" not in definition.model_dump(mode="json", exclude_none=True)


def test_a_new_account_runs_bar_by_bar_as_one_run_and_a_restart_takes_nothing_twice(
    api: TestClient, clock: Clock, model: str
) -> None:
    account = _open(api)["id"]
    service = _service(api, clock)
    closes = _closes(date(2026, 11, 2), date(2026, 11, 20))
    runs = 0
    for k, close in enumerate(closes):
        clock.now = _at(close + acc.FINAL_S - 60)  # the final bar is not in yet: no decision
        assert service.step().accounts == 0
        clock.now = _at(close + acc.FINAL_S)
        assert service.step().accounts == 1
        runs += 1
        if k == len(closes) // 2:
            service = _service(api, clock)  # a restart
            assert service.step().accounts == 0  # nothing new: nothing twice
        rows = _journal(api, account)
        cursor = close  # the account's cursor now: its wait before
        assert rows[-1]["kind"] == "run"
        assert rows[-1]["known_at"] == cursor
        # Nothing decided on a bar not closed by the cursor it was written at.
        assert all(r["known_at"] <= cursor for r in rows if r["kind"] in DECIDED)
    rows = _journal(api, account)
    assert sum(r["kind"] == "run" for r in rows) == runs
    events = _events(rows)
    assert len(events) == len(set(events))  # nothing twice
    # The same account run once to the last cursor: the same events, the same equity.
    state = _state(api)
    found = state.agents.get(account)
    started = started_of(found[1])
    assert started is not None
    definition = AgentDefinition.model_validate(found[1]["definition"])
    whole = run_agent(
        definition, started.strategies, closes[-1], True, state.bar_service,
        state.python_strategies, state.spread_profiles, [],
    )  # fmt: skip
    assert sorted(events) == sorted(_key(e.model_dump()) for e in whole.events)
    last = rows[-1]["detail"]["equity"]
    np.testing.assert_allclose(last, whole.account.equity[-1], rtol=RTOL)
    # Its shekels: E_t X_t, and the profit's two parts add up.
    view = api.get(f"/api/accounts/{account}").json()
    assert view["cursor"] == closes[-1]
    np.testing.assert_allclose(view["equity"], last * view["rate"], rtol=RTOL)
    np.testing.assert_allclose(
        view["trading"] + view["dollar"], view["equity"] - 100_000, rtol=1e-9
    )
    np.testing.assert_allclose(view["curve"][-1], last * view["rate"], rtol=RTOL)
    assert len(view["curve"]) == len(view["held"]) == len(view["time"])


def test_an_account_from_before_keeps_its_first_bars_from_its_next_run_on(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AG9: an account opened before has none saved. Showing it saves nothing; its next run saves
    them beside its hash, and every view and the reconciliation read from them."""
    first_reads(monkeypatch, 30)
    account = _open(api)["id"]
    service = _service(api, clock)
    closes = _closes(date(2026, 11, 2), date(2026, 11, 20))
    agents = _state(api).agents

    def saved() -> dict[str, int]:
        return agents.get(account)[1]["frozen"]["firsts"]

    def step(close: int) -> None:
        clock.now = _at(close + acc.FINAL_S)
        assert service.step().accounts == 1

    step(closes[0])
    assert sorted(saved()) == ["AAPL 1D", "MSFT 1D", "SPY 1D"]
    revision, document, *_ = agents.get(account)
    hashed = document["frozen"].pop("hash")
    agents.put(account, revision, document | {"frozen": {
        "hash": hashed, "strategies": document["frozen"]["strategies"],
    }})  # fmt: skip
    assert api.get(f"/api/accounts/{account}").status_code == 200
    assert "firsts" not in agents.get(account)[1]["frozen"]
    step(closes[1])
    kept = saved()
    # A window of 2 bars: by count nothing but the last two sessions would be left.
    first_reads(monkeypatch, 2)
    for close in closes[2:]:
        step(close)
    assert saved() == kept
    assert agents.get(account)[1]["frozen"]["hash"] == hashed
    rows = _journal(api, account)
    runs = [r["detail"] for r in rows if r["kind"] == "run"]
    assert all((d["late"], d["gone"]) == (0, []) for d in runs)
    view = api.get(f"/api/accounts/{account}").json()
    assert len(view["curve"]) == len(closes)
    np.testing.assert_allclose(view["equity"], runs[-1]["equity"] * view["rate"], rtol=RTOL)
    book = accounts_api.account_book(service._desk, account)  # pyright: ignore[reportPrivateUsage]
    assert book is not None
    assert book.equity == runs[-1]["equity"]
    clock.now = _at(closes[-1] + 3 * 3600)
    assert api.post(f"/api/agents/{account}/reconcile").json()["differences"] == []


def test_swing_decides_at_each_close_on_the_newest_bars_never_on_one_still_open(
    api: TestClient, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = cast(DocumentStore, _state(api).strategies)
    swing = "Swing — v1 · long+short"
    document: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "strategy": {**SMA_CROSS, "profile": "swing"},
        "model": {"data_until": "2026-06-01", "symbols": ["AAPL"]},
    }
    store.put(swing, 0, document)
    clock.now = datetime(2026, 11, 6, 21, 0, tzinfo=UTC)  # Friday's close: Monday starts
    body = {"profile": "swing", "model": swing, "capital": 50_000}
    account = api.post("/api/accounts", json=body).json()["id"]
    service = _service(api, clock)
    bar_service = cast(BarService, _state(api).bar_service)
    real = bar_service.history
    refreshed: list[float] = []  # the moments a step needed bars fetched after

    def history(info: Any, base: Any, extended: bool = False, fresh_after: Any = None) -> Any:
        if fresh_after is not None:
            refreshed.append(fresh_after)
        return real(info, base, extended, fresh_after)

    monkeypatch.setattr(bar_service, "history", history)
    days, opens, closes = nyse_hours()
    week = [
        i for i, d in enumerate(days) if date(2026, 11, 9) <= _date(int(d)) <= date(2026, 11, 13)
    ]
    ends: list[int] = []  # each 1h bar's close: on the hour from the open's half, the last at 16:00
    for i in week:
        ends += [*range(int(opens[i]) + 3600, int(closes[i]), 3600), int(closes[i])]
    for t in range(int(opens[week[0]]), int(closes[week[-1]]) + 1, 1800):
        clock.now = _at(t)
        assert service.step().accounts == (1 if t in ends else 0)  # a bar closed by now, or none
    rows = _journal(api, account)
    assert [r["known_at"] for r in rows if r["kind"] == "run"] == ends  # at once, Swing waits 0
    # Each on bars fetched after its close (the board's too), not the cache's of 15 minutes.
    assert set(ends) <= set(refreshed)
    # Each decision is on a bar closed by its moment: the bar's open an hour before at least
    # (the last of a session, half an hour).
    decided = [r for r in rows if r["kind"] in ("order", "fill")]
    assert decided
    assert all(r["bar_time"] + 1800 <= r["known_at"] for r in rows if r["kind"] == "order")
    state = _state(api)
    found = state.agents.get(account)
    started = started_of(found[1])
    assert started is not None
    whole = run_agent(
        AgentDefinition.model_validate(found[1]["definition"]), started.strategies, ends[-1],
        True, state.bar_service, state.python_strategies, state.spread_profiles, [],
    )  # fmt: skip
    assert sorted(_events(rows)) == sorted(_key(e.model_dump()) for e in whole.events)
    np.testing.assert_allclose(rows[-1]["detail"]["equity"], whole.account.equity[-1], rtol=RTOL)


def _date(number: int) -> date:
    return date(1970, 1, 1) + timedelta(days=number)


def test_a_pause_opens_nothing_and_keeps_the_exits(
    api: TestClient, clock: Clock, model: str
) -> None:
    account = _open(api)["id"]
    service = _service(api, clock)
    closes = _closes(date(2026, 11, 2), date(2026, 11, 20))
    clock.now = _at(closes[0] + acc.FINAL_S)
    service.step()
    paused = api.post(f"/api/accounts/{account}/pause")
    assert paused.json()["status"] == "paused"
    assert api.post(f"/api/accounts/{account}/pause").status_code == 409
    pause_cursor = _journal(api, account)[-1]["known_at"]
    for close in closes[1:10]:
        clock.now = _at(close + acc.FINAL_S)
        service.step()  # a paused account runs: its exits
    assert api.post(f"/api/accounts/{account}/resume").json()["status"] == "live"
    resume_cursor = _journal(api, account)[-1]["known_at"]
    for close in closes[10:]:
        clock.now = _at(close + acc.FINAL_S)
        service.step()
    rows = _journal(api, account)
    opened = [
        r
        for r in rows
        if r["kind"] == "order" and r["action"] in ("open", "reverse")
        and pause_cursor < r["known_at"] <= resume_cursor
    ]  # fmt: skip
    assert opened == []
    # The pause is part of the run: run once with it, the same events.
    state = _state(api)
    found = state.agents.get(account)
    started = started_of(found[1])
    assert started is not None
    whole = run_agent(
        AgentDefinition.model_validate(found[1]["definition"]), started.strategies, closes[-1],
        True, state.bar_service, state.python_strategies, state.spread_profiles,
        [(pause_cursor, resume_cursor)],
    )  # fmt: skip
    assert sorted(_events(rows)) == sorted(_key(e.model_dump()) for e in whole.events)
    # Without the pause, the same bars open something then: the pause did block it.
    free = run_agent(
        AgentDefinition.model_validate(found[1]["definition"]), started.strategies, closes[-1],
        True, state.bar_service, state.python_strategies, state.spread_profiles, [],
    )  # fmt: skip
    assert any(
        e.kind == "order" and e.action in ("open", "reverse")
        and pause_cursor < (e.known_at or 0) <= resume_cursor
        for e in free.events
    )  # fmt: skip


def test_retire_sells_at_that_moment_and_stops_for_good(
    api: TestClient, clock: Clock, model: str
) -> None:
    account = _open(api)["id"]
    service = _service(api, clock)
    closes = _closes(date(2026, 11, 2), date(2026, 11, 13))
    for close in closes:
        clock.now = _at(close + acc.FINAL_S)
        service.step()
    clock.now = _at(closes[-1] + acc.FINAL_S + 3600)
    for nothing in ({}, {"reason": "  "}):  # why is asked, always (BT4)
        assert api.post(f"/api/accounts/{account}/retire", json=nothing).status_code == 422
    retired = api.post(f"/api/accounts/{account}/retire", json=WHY).json()
    assert (retired["status"], retired["retired_why"]) == ("retired", WHY["reason"])
    rows = _journal(api, account)
    assert [r["kind"] for r in rows[-2:]] == ["run", "retire"]
    before = api.get(f"/api/agents/{account}/run", params={"cursor": rows[-2]["known_at"]}).json()
    assert before["positions"]  # held until the retire: then sold
    view = api.get(f"/api/accounts/{account}").json()
    assert (view["positions"], view["pending"]) == ([], [])
    assert view["trades"]
    assert not any(t["open"] for t in view["trades"])
    clock.now = _at(closes[-1] + 5 * 86_400)
    assert service.step().accounts == 0
    assert api.post(f"/api/accounts/{account}/resume").status_code == 409
    # A reset: a new account of the profile; the retired one stays in the history.
    fresh = _open(api)
    listed = [a["id"] for a in api.get("/api/accounts").json()]
    assert listed == [fresh["id"], account]


def test_two_starts_at_once_make_one_account(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = accounts_api.start_agent
    others: list[threading.Thread] = []
    codes: list[int] = []

    def racing(*args: Any) -> Any:
        if not others:  # the first start: another one meanwhile
            body = {"profile": "position", "model": MODEL}
            others.append(threading.Thread(target=lambda: codes.append(
                api.post("/api/accounts", json=body).status_code
            )))  # fmt: skip
            others[0].start()
            others[0].join(1.0)  # it waits for this one (without the lock: a second account)
        return real(*args)

    monkeypatch.setattr(accounts_api, "start_agent", racing)
    _open(api)
    others[0].join()
    assert codes == [409]
    assert len(api.get("/api/accounts").json()) == 1


def test_a_long_absence_is_one_summary_and_each_step_a_note_an_account(
    api: TestClient, clock: Clock, model: str
) -> None:
    account = _open(api)["id"]
    service = _service(api, clock)
    closes = _closes(date(2026, 11, 2), date(2026, 11, 20))
    clock.now = _at(closes[-1] + acc.FINAL_S)  # the app was closed for three weeks
    service.step()
    notes = api.get("/api/accounts/notes").json()["log"]
    summaries = [n for n in notes if n["kind"] == "summary"]
    assert len(summaries) == 1
    assert summaries[0]["title"] == "While ChartLab was closed"
    assert "Position account" in summaries[0]["body"]
    # A decision on the last bar is in time (before the next open): a note of its own.
    seqs = api.get(f"/api/accounts/{account}").json()["late"]
    late = [r for r in _journal(api, account) if r["seq"] in seqs]
    assert late
    assert all(r["known_at"] < closes[-1] for r in late)
    seq = api.get("/api/accounts/notes").json()["seq"]
    assert api.get("/api/accounts/notes", params={"since": seq}).json()["log"] == []


def test_update_now_is_the_step_and_the_board_is_stored(
    api: TestClient, clock: Clock, model: str
) -> None:
    account = _open(api)["id"]
    _service(api, clock)
    clock.now = _at(_closes(date(2026, 11, 2), date(2026, 11, 2))[0] + acc.FINAL_S)
    first = api.post("/api/accounts/update").json()
    assert (first["accounts"], first["boards"]) == (1, 1)
    again = api.post("/api/accounts/update").json()
    assert (again["accounts"], again["boards"]) == (0, 0)  # nothing new closed
    stored = api.get("/api/accounts/boards/position").json()
    assert stored["board"]["model"] == MODEL
    assert stored["board"]["cursor"] == int(clock.now.timestamp()) - acc.FINAL_S
    assert api.get("/api/accounts/boards/day").json() is None  # no model of the Day profile
    # Its documents as before AG6: no meta-label line kept with a ticket.
    found = _state(api).agent_boards.get("position")
    assert found is not None
    assert all("filter" not in t for t in found[1]["board"]["tickets"])
    # A board stored before AG13 holds one limit's name, or null: it is read still.
    old = json.loads(json.dumps(found[1]))
    (split,) = (p for p in old["board"]["portfolios"] if p["weighting"] == "equal")
    line = {"symbol": "A", "asked_pct": 30, "amount": 1, "units": None}
    split["allocations"] = [line | {"cut": "max_symbol"}, line | {"cut": None}]
    _state(api).agent_boards.put("position", found[0], old)
    stored = api.get("/api/accounts/boards/position").json()["board"]["portfolios"][0]
    assert [a["cut"] for a in stored["allocations"]] == [["max_symbol"], []]
    # A newer model: the account's is still the one read; once retired, the newest is, and the
    # stored board is not served until a step makes it again.
    found = _state(api).strategies.get(MODEL)
    _state(api).strategies.put("Position — v2 · long+short", 0, found[1])
    assert api.get("/api/accounts/boards/position").json()["board"]["model"] == MODEL
    api.post(f"/api/accounts/{account}/retire", json=WHY)
    assert api.get("/api/accounts/boards/position").json() is None
    assert api.post("/api/accounts/update").json()["boards"] == 1
    stored = api.get("/api/accounts/boards/position").json()
    assert stored["board"]["model"] == "Position — v2 · long+short"


def test_a_board_that_cannot_be_made_is_named(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*args: Any, **kwargs: Any) -> Any:
        raise ValueError("The strategy file cannot be read")

    _open(api)
    service = _service(api, clock)
    clock.now = _at(_closes(date(2026, 11, 2), date(2026, 11, 2))[0] + acc.FINAL_S)
    monkeypatch.setattr(service_module, "get_recommendations", broken)
    assert service.step().boards == 0
    assert service.stuck == {"The Position board": "The strategy file cannot be read"}


def test_shekels_and_late_by_hand() -> None:
    e0, x0, et, xt = 30_000.0, 3.5, 33_000.0, 3.3
    trading, dollar = acc.parts(e0, x0, et, xt)
    assert (trading, dollar) == pytest.approx((3_000 * 3.3, 30_000 * -0.2), rel=1e-12)
    assert trading + dollar == pytest.approx(et * xt - e0 * x0, rel=1e-12)
    rates = MacroSeries.from_pairs({(date(2026, 11, 2) - date(1970, 1, 1)).days: 3.7})
    assert acc.rate_before(rates, date(2026, 11, 3)) == (3.7, date(2026, 11, 2))
    with pytest.raises(DataUnavailableError):  # a 503 the panel shows, not a 500
        acc.rate_before(rates, date(2026, 11, 2))
    # A Friday close decided on Saturday: in time for Monday's open; on Monday at 10:00, late.
    friday = int(datetime(2026, 11, 20, 21, tzinfo=UTC).timestamp())
    row = describe_row(friday)
    assert not acc.late(row, datetime(2026, 11, 21, 12, tzinfo=UTC))
    assert acc.late(row, datetime(2026, 11, 23, 15, tzinfo=UTC))
    assert acc.next_open(friday) == int(datetime(2026, 11, 23, 14, 30, tzinfo=UTC).timestamp())


def describe_row(known_at: int) -> JournalRow:
    return JournalRow(kind="order", known_at=known_at, symbol="AAPL", action="open", side=1)


def test_words() -> None:
    assert describe(describe_row(0)) == "buy AAPL at the next open"

    def board(*tickets: tuple[str, str]) -> Any:
        return SimpleNamespace(tickets=[SimpleNamespace(symbol=s, action=a) for s, a in tickets])

    before = board(("AAPL", "hold"), ("SPY", "buy"))
    assert board_change(before, before) is None
    after = board(("AAPL", "sell"), ("MSFT", "buy"))
    assert board_change(before, after) == "In: MSFT (buy). Out: SPY. Now: AAPL sell."


def _swing_model(api: TestClient) -> str:
    """A saved model of the Swing profile, on AAPL (its 1h bars are in the fixtures)."""
    store = cast(DocumentStore, _state(api).strategies)
    swing = "Swing — v1 · long+short"
    document: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "strategy": {**SMA_CROSS, "profile": "swing"},
        "model": {"data_until": "2026-06-01", "symbols": ["AAPL"]},
    }
    store.put(swing, 0, document)
    return swing


def test_an_account_has_its_profile_s_limits_and_a_portfolio_the_strictest(
    api: TestClient, clock: Clock, model: str
) -> None:
    position = acc.LIMITS[ProfileId.POSITION].model_dump()
    assert _open(api)["limits"] == position
    both = api.get("/api/accounts/limits", params={"profile": ["day", "position"]}).json()
    assert both == {
        "max_exposure_pct": 100, "max_symbol_pct": 25, "max_positions": 8,
        "daily_loss_pct": 2, "kill_drawdown_pct": 10,
    }  # fmt: skip
    assert api.get("/api/accounts/limits").status_code == 422  # a profile at least
    swing = _swing_model(api)
    body: dict[str, Any] = {
        "name": "Core",
        "models": [{"profile": "position", "model": MODEL}, {"profile": "swing", "model": swing}],
        "capital": 50_000,
    }
    r = api.post("/api/accounts/portfolio", json=body)
    assert r.status_code == 200, r.text
    core = r.json()
    # Beside the Position account; the Swing profile's cursor (the quicker), both profiles' limits.
    assert (core["name"], core["portfolio"], core["profile"]) == ("Core", True, "swing")
    assert core["models"] == [MODEL, swing]
    assert core["symbols"] == SYMBOLS  # AAPL once
    assert core["limits"] == acc.strictest([ProfileId.POSITION, ProfileId.SWING]).model_dump()
    assert core["limits"]["daily_loss_pct"] == 3  # the Swing profile's: Position has none
    # Both models trade in an account: neither waits for one (BT4).
    assert {b["stage"] for b in api.get("/api/lifecycle").json()["bots"]} == {"paper"}
    again = api.post("/api/accounts/portfolio", json=body)
    assert (again.status_code, again.json()["code"]) == (409, "account_exists")
    twice = body | {"name": "Twice", "models": [body["models"][0], body["models"][0]]}
    assert api.post("/api/accounts/portfolio", json=twice).status_code == 422
    # Fixed weights, its limits all off: none.
    fixed: dict[str, Any] = body | {
        "name": "Fixed",
        "weighting": "fixed",
        "models": [m | {"weight": 40} for m in body["models"]],
        "limits": {},
    }
    r = api.post("/api/accounts/portfolio", json=fixed)
    assert r.status_code == 200, r.text
    assert (r.json()["weighting"], r.json()["limits"]) == ("fixed", None)
    found = _state(api).agents.get(r.json()["id"])
    assert [s["weight"] for s in found[1]["definition"]["strategies"]] == [40, 40]
    listed = api.get("/api/accounts").json()
    assert sorted(a["portfolio"] for a in listed) == [False, True, True]


def test_an_account_trades_at_its_run_s_costs_and_interest(
    api: TestClient, clock: Clock, model: str
) -> None:
    """Its band is computed at them (ADR 0271): not at today's Settings, nor at the profile's
    defaults. A portfolio's are its costliest model's."""
    swing = _swing_model(api)
    store = cast(DocumentStore, _state(api).strategies)

    def saved(**costs: Any) -> None:
        config = DEFAULTS[ProfileId.POSITION].model_dump(mode="json")
        config["settings"] |= costs
        found = store.get(model)
        assert found is not None
        walk = {"family": "ma_trend", "symbols": SYMBOLS, "config": config, "holdout": 0}
        block = {**cast("dict[str, object]", found[1]["model"]), "walk": walk}
        store.put(model, found[0], {**found[1], "model": block})

    def settings(account: dict[str, Any]) -> dict[str, Any]:
        found = _state(api).agents.get(account["id"])
        return cast(dict[str, Any], found[1]["definition"]["settings"])

    def portfolio(name: str) -> dict[str, Any]:
        models = [{"profile": "position", "model": model}, {"profile": "swing", "model": swing}]
        r = api.post("/api/accounts/portfolio", json={"name": name, "models": models})
        assert r.status_code == 200, r.text
        return settings(r.json())

    calc = {"cash_interest": True, "risk_free_pct": 3.5}
    saved(cost_pct=0.3, slippage_bps=40, calc=calc)
    for got in (settings(_open(api)), portfolio("Dear")):
        assert (got["cost_pct"], got["slippage_bps"]) == (0.3, 40)
        assert got["calc"]["risk_free_pct"] == 3.5
    saved(cost_pct=0.3, slippage_bps=0, calc=calc)
    today = api.get("/api/settings").json()["settings"]["calculations"]["risk_free_pct"]
    got = portfolio("Cheap")
    assert got["slippage_bps"] == DEFAULTS[ProfileId.SWING].settings.slippage_bps > 0
    assert got["calc"]["risk_free_pct"] == today != 3.5


def test_a_model_an_account_trades_is_neither_deleted_nor_changed(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its band and its stop rule read the model (BT6); its record is asked for at the start."""
    asked: list[str] = []
    monkeypatch.setattr(_state(api).records, "get", asked.append)
    account = _open(api)
    assert asked == [MODEL]
    url = f"/api/strategies/{MODEL}"
    saved = api.get(url).json()
    other = {**saved["strategy"], "max_trades": 3}
    for answer in (
        api.delete(url, params={"revision": saved["revision"]}),
        api.put(url, json={"revision": saved["revision"], "strategy": other}),
    ):
        assert (answer.status_code, answer.json()["code"]) == (409, "model_in_use")
        assert "Position account trades" in answer.json()["detail"]
    same = {**saved["strategy"], "description": "mine"}
    kept = api.put(url, json={"revision": saved["revision"], "strategy": same})
    assert (kept.status_code, kept.json()["model"]) == (200, saved["model"])
    assert api.post(f"/api/accounts/{account['id']}/retire", json=WHY).status_code == 200
    assert api.delete(url, params={"revision": kept.json()["revision"]}).status_code == 204


def test_an_account_that_fails_stops_no_other(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An error of any kind in one account's run or judgement is its own (BT6)."""
    body = {"name": "Second", "models": [{"profile": "position", "model": MODEL}]}
    ids = sorted([_open(api)["id"], api.post("/api/accounts/portfolio", json=body).json()["id"]])

    def broken(real: Any) -> Any:
        def run(desk: Desk, agent_id: str, *rest: Any) -> Any:
            if agent_id == ids[0]:
                raise ZeroDivisionError
            return real(desk, agent_id, *rest)

        return run

    def ran() -> list[int]:
        return [sum(r["kind"] == "run" for r in _journal(api, i)) for i in ids]

    service = _service(api, clock)
    first, second = _closes(date(2026, 11, 2), date(2026, 11, 3))
    clock.now = _at(first + acc.FINAL_S)
    with monkeypatch.context() as m:
        m.setattr(service_module, "advance", broken(service_module.advance))
        assert service.step().accounts == 1
    assert ran() == [0, 1]
    assert list(service.stuck.values()) == ["ZeroDivisionError"]  # the Status page names it (DH8)
    clock.now = _at(second + acc.FINAL_S)
    assert service.step().accounts == 2
    assert service.stuck == {}
    judged: list[str] = []
    band = service_module.band_state

    def seen(desk: Desk, agent_id: str, now: datetime) -> Any:
        judged.append(agent_id)
        return band(desk, agent_id, now)

    with monkeypatch.context() as m:
        m.setattr(service_module, "reconcile", broken(service_module.reconcile))
        m.setattr(service_module, "band_state", seen)
        assert service.reconcile_due() == 1
    assert judged == ids  # its band is judged all the same
    assert service.reconcile_due() == 0  # it waits for the next session, not for the next poll
    assert ran() == [1, 2]


def test_the_kill_switch_stops_an_account_for_good(
    api: TestClient, clock: Clock, model: str
) -> None:
    body = {"profile": "position", "model": MODEL, "limits": {"kill_drawdown_pct": 0.5}}
    r = api.post("/api/accounts", json=body)
    assert r.status_code == 200, r.text
    account = r.json()["id"]
    service = _service(api, clock)
    for close in _closes(date(2026, 11, 2), date(2026, 11, 20)):
        clock.now = _at(close + acc.FINAL_S)
        service.step()
    rows = _journal(api, account)
    (kill,) = [r for r in rows if r["kind"] == "kill"]
    assert kill["detail"]["drawdown_pct"] <= -0.5
    view = api.get(f"/api/accounts/{account}").json()
    assert view["status"] == "stopped"
    assert (view["positions"], view["pending"]) == ([], [])
    assert view["risk"]["killed"] == kill["known_at"]
    assert api.post(f"/api/accounts/{account}/pause").status_code == 409
    (bot,) = api.get("/api/lifecycle").json()["bots"]
    assert bot["needs"] == ["Stopped by its kill switch: retire it, or reset it"]
    assert (bot["waiting"], bot["left"]) == (True, None)
    notes = api.get("/api/accounts/notes").json()["log"]
    (note,) = [n for n in notes if n["title"] == "Position account: kill switch"]
    day = _at(kill["known_at"]).date()
    assert f"at a close of {day}: each holding is sold at its next open after that" in note["body"]
    # A reset: retire it, then a new account of the profile.
    assert api.post(f"/api/accounts/{account}/retire", json=WHY).json()["status"] == "retired"
    assert _open(api)["status"] == "live"


def test_an_account_is_retired_before_it_is_deleted(
    api: TestClient, clock: Clock, model: str
) -> None:
    """``DELETE /agents/{id}`` refuses a live account until it is retired (the view never deletes
    one); its journal stays until then."""
    account = _open(api)["id"]

    def delete() -> Any:  # the test client's response
        revision = api.get(f"/api/agents/{account}").json()["revision"]
        return api.delete(f"/api/agents/{account}", params={"revision": revision})

    r = delete()
    assert (r.status_code, r.json()["code"]) == (409, "account_kept")
    assert r.headers["content-type"].startswith("application/problem+json")
    assert _journal(api, account)
    assert api.post(f"/api/accounts/{account}/retire", json=WHY).json()["status"] == "retired"
    assert delete().status_code == 204
    assert api.get(f"/api/agents/{account}").status_code == 404


def test_sizing_reads_an_accounts_dollars_and_positions_and_writes_nothing(
    api: TestClient, clock: Clock, model: str
) -> None:
    """DT4, DT5: the account a ticket is sized against is its last run's, read only."""
    account = _open(api)["id"]
    service = _service(api, clock)
    closes = _closes(date(2026, 11, 2), date(2026, 11, 20))
    for close in closes:
        clock.now = _at(close + acc.FINAL_S)
        service.step()
    rows = _journal(api, account)
    view = api.get(f"/api/accounts/{account}").json()
    s = _state(api)
    desk = Desk(
        s.agents, s.agent_journal, s.strategies, s.bar_service, s.python_strategies,
        s.spread_profiles,
    )  # fmt: skip
    book = accounts_api.account_book(desk, account)
    assert book is not None
    np.testing.assert_allclose(book.equity, rows[-1]["detail"]["equity"], rtol=RTOL)
    assert 0 <= book.cash <= book.equity * (1 + 1e-9)
    mine = sorted((p.symbol, p.side, p.units) for p in book.positions)
    theirs = sorted(
        (p["symbol"], 1 if p["side"] == "long" else -1, p["units"]) for p in view["positions"]
    )
    assert mine  # the model holds something by the 20th
    assert [m[:2] for m in mine] == [t[:2] for t in theirs]
    np.testing.assert_allclose([m[2] for m in mine], [t[2] for t in theirs], rtol=1e-9)
    # the trades it closed lately: today's count in the day's trades and risk
    closed = [t["symbol"] for t in view["trades"] if not t["open"]]
    assert book.closed  # the model closed some in its last days
    assert {c.symbol for c in book.closed} <= set(closed)
    assert len(book.closed) <= len(closed)
    assert all(c.loss >= 0 for c in book.closed)
    body = {"symbol": "AAPL", "entry": 100.0, "stop": 98.0, "target": 104.0, "immediate": False,
            "account_id": account}  # fmt: skip
    r = api.post("/api/trade-plan/size", json=body)
    assert r.status_code == 200, r.text
    got = r.json()
    assert got["account"]["source"] == "paper"
    np.testing.assert_allclose(got["account"]["equity"], book.equity, rtol=RTOL)
    assert {c["source"] for c in got["counted"]} == {"account"}
    assert len(got["counted"]) >= len(book.positions)
    assert _journal(api, account) == rows  # nothing written


def test_the_fills_of_a_symbol_are_the_journals(api: TestClient, clock: Clock, model: str) -> None:
    """LP2's markers: ``/api/accounts/fills`` lists the journal's fills of the symbol, no more."""
    account = _open(api)
    service = _service(api, clock)
    for close in _closes(date(2026, 11, 2), date(2026, 11, 20)):
        clock.now = _at(close + acc.FINAL_S)
        service.step()
    rows = _journal(api, account["id"])
    for symbol in SYMBOLS:
        fills = api.get("/api/accounts/fills", params={"symbol": symbol}).json()
        taken = [r for r in rows if r["kind"] == "fill" and r["symbol"] == symbol and r["units"]]
        assert [(f["seq"], f["time"], f["price"]) for f in fills] == [
            (r["seq"], r["bar_time"], r["price"]) for r in taken
        ]
        assert {f["account"] for f in fills} <= {account["id"]}
    assert sum(r["kind"] == "fill" for r in rows) > 0  # the walk traded


def test_the_lessons_by_strategy_are_the_journals_trades(
    api: TestClient, clock: Clock, model: str
) -> None:
    """LP4: ``/api/accounts/lessons`` pairs each strategy's entries and exits of the journal."""
    account = _open(api)
    service = _service(api, clock)
    for close in _closes(date(2026, 11, 2), date(2026, 11, 20)):
        clock.now = _at(close + acc.FINAL_S)
        service.step()
    r = api.get("/api/accounts/lessons", params={"min_tag": 1, "draws": 200})
    assert r.status_code == 200, r.text
    got = r.json()
    rows = [JournalRow.model_validate(x) for x in _journal(api, account["id"])]
    trades = accounts_api.paper_trades(rows)
    assert got["trades"] == len(trades) > 0
    assert [s["strategy"] for s in got["strategies"]] == sorted({t.strategy for t in trades})
    assert sum(s["count"] for s in got["strategies"]) == len(trades)
    assert api.get("/api/accounts/lessons", params={"min_tag": 0}).status_code == 422


def test_today_shows_each_account_with_its_fills_and_change_after_since(
    api: TestClient, clock: Clock, model: str
) -> None:
    """UT5 (ADR 0192): Today's accounts block reads the journal, never runs the engine."""
    account = _open(api)["id"]
    service = _service(api, clock)
    closes = _closes(date(2026, 11, 2), date(2026, 11, 20))
    for close in closes:
        clock.now = _at(close + acc.FINAL_S)
        service.step()
    rows = _journal(api, account)
    fills = [r for r in rows if r["kind"] == "fill" and r["units"]]
    runs = [r for r in rows if r["kind"] == "run"]
    # The boundary is a wall time, as the page's Mark all as seen.
    walls = [datetime.fromisoformat(r["wall"]).timestamp() for r in runs]
    middle = walls[len(walls) // 2]

    (day,) = api.get("/api/today", params={"since": 0}).json()["accounts"]
    assert (day["id"], day["status"]) == (account, "live")
    (listed,) = api.get("/api/accounts").json()
    assert day["equity"] == pytest.approx(listed["equity"], rel=RTOL)
    assert len(day["fills"]) == len(fills)
    assert day["change_pct"] is None  # no run before the boundary

    (later,) = api.get("/api/today", params={"since": middle}).json()["accounts"]
    e = [float(r["detail"]["equity"]) for r in runs]
    before = e[max(i for i, w in enumerate(walls) if w <= middle)]
    assert later["change_pct"] == pytest.approx((e[-1] / before - 1) * 100, rel=RTOL)

    (none,) = api.get("/api/today", params={"since": 4e9}).json()["accounts"]
    assert none["fills"] == []
