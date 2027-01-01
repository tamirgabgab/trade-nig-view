"""``/api/agents`` (AG0): the account against ``/backtest`` and a watchlist's portfolio (rtol
1e-12), no lookahead at any cursor (bars of several lengths and markets), determinism, the hash's
refusals, the in-sample marks, the journal's appends and look-backs, a forward agent's clock."""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from app.agent import runner
from app.agent.runner import cursor_of
from app.api import agents as agents_api
from app.api.strategies import source_of
from app.api.trials import counted
from app.backtest.market import close_times
from app.backtest.profiles import PROFILES
from app.backtest.python_loader import PythonStrategies
from app.data import bar_service
from app.data.adjust import dividend_adjust
from app.data.spread_profile import Column, SpreadCurve, SpreadProfiles
from app.models.bars import SECONDS_PER_DAY, BarFrame, Interval
from app.models.symbols import SymbolInfo
from app.storage.documents import DocumentStore
from tests.api.test_strategies import SMA_CROSS

SWING: dict[str, Any] = SMA_CROSS | {
    "profile": "swing",
    "indicators": [{"id": "sma", "params": {"length": 10}}],
}
WINDOW = {"start": "2020-01-02", "mode": "replay", "end": "2021-12-31"}
#: Two profiles, bars of a day and of an hour, a market that never closes.
MIXED: dict[str, Any] = {
    "profile": "position",
    "strategies": [
        {"strategy": "cross", "symbols": ["AAPL", "SPY"]},
        {"strategy": "swing", "symbols": ["AAPL", "BTC-USD"]},
    ],
    "start": "2026-10-01",
    "mode": "replay",
    "end": "2026-11-20",
}
RTOL = 1e-12


def _state(api: TestClient) -> Any:
    """The app's stores: a test reaching past the API."""
    return cast(FastAPI, api.app).state


def _overrides(api: TestClient) -> dict[Any, Any]:
    return cast(FastAPI, api.app).dependency_overrides


def _save(api: TestClient, name: str, strategy: dict[str, Any]) -> None:
    r = api.put(f"/api/strategies/{name}", json={"revision": 0, "strategy": strategy})
    assert r.status_code == 200, r.text


def _agent(api: TestClient, definition: dict[str, Any], name: str = "agent") -> str:
    r = api.post("/api/agents", json={"name": name, "definition": definition})
    assert r.status_code == 200, r.text
    return str(r.json()["id"])


def _run(api: TestClient, agent: str, cursor: str | int | None = None) -> Any:
    r = api.post(f"/api/agents/{agent}/run", json={"cursor": cursor})
    assert r.status_code == 200, r.text
    return r.json()


def _single(symbols: list[str], **window: Any) -> dict[str, Any]:
    return {
        "profile": "position",
        "strategies": [{"strategy": "cross", "symbols": symbols}],
        **(WINDOW | window),
    }


def _key(row: dict[str, Any]) -> tuple[Any, ...]:
    keys = ("kind", "known_at", "bar_time", "strategy", "symbol", "interval", "action", "side")
    return tuple(row[k] for k in (*keys, "reason", "units", "price", "at"))


def _events(rows: list[dict[str, Any]], upto: int | None = None) -> list[tuple[Any, ...]]:
    return [
        _key(r)
        for r in rows
        if r["kind"] in ("order", "fill") and (upto is None or r["known_at"] <= upto)
    ]


def _journal(api: TestClient, agent: str) -> list[dict[str, Any]]:
    r = api.get(f"/api/agents/{agent}/journal")
    assert r.status_code == 200, r.text
    return list(r.json())


@pytest.fixture
def saved(api: TestClient) -> TestClient:
    _save(api, "cross", SMA_CROSS)
    _save(api, "swing", SWING)
    return api


def test_an_agent_on_one_symbol_is_its_backtest(saved: TestClient) -> None:
    ran = _run(saved, _agent(saved, _single(["AAPL"])))
    body = {"symbol": "AAPL", "strategy": SMA_CROSS, "start": WINDOW["start"]}
    bt = saved.post("/api/backtest", json=body | {"until": WINDOW["end"]}).json()
    np.testing.assert_allclose(ran["equity"], bt["equity"], rtol=RTOL)
    fills = [r for r in ran["appended"] if r["kind"] == "fill"]
    entries = [f["price"] for f in fills if f["action"] == "entry"]
    exits = [f["price"] for f in fills if f["action"] == "exit"]
    assert entries == pytest.approx([t["entry_price"] for t in bt["trades"]], rel=RTOL)
    closed = [t for t in bt["trades"] if t["reason"] != "end"]
    assert exits == pytest.approx([t["exit_price"] for t in closed], rel=RTOL)
    held = [t for t in bt["trades"] if t["reason"] == "end"]
    assert [p["entry_price"] for p in ran["positions"]] == [t["entry_price"] for t in held]
    assert ran["metrics"]["total_return"] == pytest.approx(bt["strategy"]["total_return"], rel=RTOL)
    # AG1b: its trades, as the chart draws them, are the backtest's.
    trades = ran["trades"]
    assert [(t["entry_time"], t["exit_time"], t["side"], t["reason"]) for t in trades] == [
        (t["entry_time"], t["exit_time"], t["side"], t["reason"]) for t in bt["trades"]
    ]
    assert [t["ret"] for t in trades] == pytest.approx([t["ret"] for t in bt["trades"]], rel=RTOL)
    assert {(t["strategy"], t["symbol"], t["interval"]) for t in trades} == {
        ("cross", "AAPL", "1D")
    }
    assert [t["open"] for t in trades] == [t["reason"] == "end" for t in bt["trades"]]


def test_an_agent_is_shown_as_its_last_run_left_it_and_nothing_is_written(
    saved: TestClient,
) -> None:
    agent = _agent(saved, _single(["AAPL", "SPY"]))
    r = saved.get(f"/api/agents/{agent}/run")
    assert (r.status_code, r.json()["code"]) == (409, "agent_not_started")
    ran = _run(saved, agent, "2021-06-30")
    rows = _journal(saved, agent)
    shown = saved.get(f"/api/agents/{agent}/run")
    assert shown.status_code == 200, shown.text
    assert shown.json() == ran | {"appended": [], "diverged": False}
    assert _journal(saved, agent) == rows


def test_an_agent_on_symbols_is_their_watchlist_portfolio(saved: TestClient) -> None:
    symbols = ["AAPL", "SPY", "MSFT"]
    ran = _run(saved, _agent(saved, _single(symbols)))
    body = {"strategy": SMA_CROSS, "symbols": symbols, "start": WINDOW["start"]}
    portfolio = saved.post("/api/watchlist/run", json=body | {"until": WINDOW["end"]}).json()
    equal = portfolio["portfolios"][0]
    assert equal["weighting"] == "equal"
    np.testing.assert_allclose(ran["equity"], equal["equity"], rtol=RTOL)
    np.testing.assert_allclose(ran["buy_and_hold_equity"], equal["buy_and_hold_equity"], rtol=RTOL)
    for name, value in equal["strategy"].items():
        expected = value if value is None else pytest.approx(value, rel=RTOL, nan_ok=True)
        assert ran["metrics"][name] == expected, name


def test_each_sleeve_of_two_profiles_trades_as_its_strategy_alone(saved: TestClient) -> None:
    ran = _run(saved, _agent(saved, MIXED))
    fills = [r for r in ran["appended"] if r["kind"] == "fill"]
    assert {r["interval"] for r in fills} == {"1D", "1h"}
    for name, strategy in (("cross", SMA_CROSS), ("swing", SWING)):
        for symbol in next(s["symbols"] for s in MIXED["strategies"] if s["strategy"] == name):
            body = {"symbol": symbol, "strategy": strategy, "start": MIXED["start"]}
            bt = saved.post("/api/backtest", json=body | {"until": MIXED["end"]}).json()
            mine = [f for f in fills if (f["strategy"], f["symbol"]) == (name, symbol)]
            assert [f["price"] for f in mine if f["action"] == "entry"] == pytest.approx(
                [t["entry_price"] for t in bt["trades"]], rel=RTOL
            )
    # One capital: a third of it a sleeve at most (four sleeves, one with no bar yet at first).
    assert all(f["units"] >= 0 for f in fills)
    assert ran["equity"][-1] > 0


@settings(
    max_examples=12, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
@given(cursor=st.integers(cursor_of(date(2026, 10, 2)), cursor_of(date(2026, 11, 19))))
@example(cursor=1_794_358_800)  # a sleeve with one bar to the cursor (its buy-and-hold failed)
def test_an_agent_at_a_cursor_is_the_agent_to_the_end_cut_there(
    saved: TestClient, cursor: int
) -> None:
    """No lookahead: what an agent wrote to a moment (its orders, its fills, its account before
    the sale at the cursor) is what an agent to the end wrote to that moment."""
    full = getattr(saved, "full", None)
    if full is None:
        agent = _agent(saved, MIXED)
        full = (_run(saved, agent), _journal(saved, agent))
        saved.full = full  # type: ignore[attr-defined] - one full run for every example
    ran, rows = full
    part = _run(saved, _agent(saved, MIXED), cursor)
    assert _events(part["appended"]) == _events(rows, cursor)
    n = len(part["time"])
    assert part["time"] == ran["time"][:n]
    assert part["equity"][:-1] == ran["equity"][: n - 1]
    assert max(part["time"]) <= cursor


def test_the_same_agent_writes_the_same_journal(saved: TestClient) -> None:
    first, second = _agent(saved, MIXED, "one"), _agent(saved, MIXED, "two")
    for agent in (first, second):
        _run(saved, agent, "2026-10-20")
        _run(saved, agent)
    a, b = _journal(saved, first), _journal(saved, second)
    assert [_key(r) for r in a] == [_key(r) for r in b]
    assert [r["detail"] for r in a] == [r["detail"] for r in b]  # the hash, each run's equity
    assert saved.get(f"/api/agents/{first}").json()["hash"] == a[0]["detail"]["hash"]


def test_a_run_appends_what_became_known_and_a_look_back_nothing(saved: TestClient) -> None:
    agent = _agent(saved, _single(["AAPL", "SPY"]))
    first = _run(saved, agent, "2020-12-31")
    assert [r["kind"] for r in first["appended"]][:1] == ["start"]
    assert first["appended"][-1]["kind"] == "run"
    assert first["appended"][-1]["known_at"] == cursor_of(date(2020, 12, 31))
    later = _run(saved, agent)
    assert later["diverged"] is False
    assert all(r["known_at"] > cursor_of(date(2020, 12, 31)) for r in later["appended"])
    back = _run(saved, agent, "2021-06-30")
    assert (back["appended"], back["diverged"]) == ([], False)
    rows = _journal(saved, agent)
    assert [r["seq"] for r in rows] == list(range(1, len(rows) + 1))
    assert len(rows) == len(first["appended"]) + len(later["appended"])
    # The full run's events are the two runs' together.
    whole = _run(saved, _agent(saved, _single(["AAPL", "SPY"])))
    assert _events(whole["appended"]) == _events(rows)


def first_reads(monkeypatch: pytest.MonkeyPatch, limit: int) -> None:
    """An agent's first read of a series takes its newest ``limit`` bars, not 250,000."""
    real = source_of

    def newest(*a: Any, **k: Any) -> Any:
        return real(*a, **k, limit=limit)

    monkeypatch.setattr(runner, "source_of", newest)


@pytest.mark.parametrize("later", [300, 3_000], ids=["the window moves on", "older bars arrive"])
def test_an_agents_bars_start_where_its_first_run_read_them(
    api: TestClient, monkeypatch: pytest.MonkeyPatch, later: int
) -> None:
    """AG9: the OBV counts from the first bar it reads, so a first bar that moves changes every
    decision; and a window that moves past the agent's start takes its first trades with it."""
    above, below = SMA_CROSS["long"]["entry"][0], SMA_CROSS["short"]["entry"][0]
    # Between AAPL's OBV from the first read's bar (163M to 606M at its crosses) and from 3,000
    # bars back (835M and up): a first bar that moved lets every cross in.
    obv = {"left": {"indicator": 1, "output": "obv"}, "op": "gt", "right": {"value": 400e6}}
    indicators: list[Any] = [{"id": "sma", "params": {"length": 5}}, {"id": "obv", "params": {}}]
    sides: dict[str, Any] = {
        "long": {"entry": [[*above, obv]], "exit": [below]},
        "short": {"entry": []},
    }
    _save(api, "cross", SMA_CROSS | {"indicators": indicators} | sides)
    agent = _agent(api, _single(["AAPL"]))  # 505 sessions, first read from 300 bars
    first_reads(monkeypatch, 300)
    first = _run(api, agent, "2020-06-30")
    assert len([r for r in first["appended"] if r["kind"] == "fill"]) > 2
    hashed = api.get(f"/api/agents/{agent}").json()["hash"]
    first_reads(monkeypatch, later)
    whole = _run(api, agent)
    assert whole["diverged"] is False
    n = len(first["time"])
    assert whole["time"][:n] == first["time"]
    assert whole["equity"][: n - 1] == first["equity"][:-1]  # the last: before the sale
    assert whole["trades"][0]["entry_time"] == first["trades"][0]["entry_time"]
    assert api.get(f"/api/agents/{agent}/run").json()["equity"] == whole["equity"]
    assert api.get(f"/api/agents/{agent}").json()["hash"] == hashed


def test_a_look_back_is_the_agent_as_it_ran_from_its_first_bar(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AG9: a replay longer than its first read trades from that read's first bar; a look back is
    the same run to an earlier day, and a day before that bar says so."""
    _save(api, "cross", SMA_CROSS)
    agent = _agent(api, _single(["AAPL"]))
    first_reads(monkeypatch, 300)  # of 505 sessions: from October 2020
    whole = _run(api, agent)
    back = _run(api, agent, "2021-06-30")
    n = len(back["time"])
    assert (back["diverged"], back["appended"]) == (False, [])
    assert back["time"] == whole["time"][:n]
    assert back["equity"][:-1] == whole["equity"][: n - 1]
    r = api.post(f"/api/agents/{agent}/run", json={"cursor": "2020-06-30"})
    assert (r.status_code, r.json()["code"]) == (422, "too_few_bars")


def _firsts(api: TestClient, agent: str) -> dict[str, int] | None:
    return _state(api).agents.get(agent)[1]["frozen"].get("firsts")


def _from_before(api: TestClient, agent: str) -> None:
    """``agent`` as one that ran before AG9: no first bars saved."""
    agents = _state(api).agents
    revision, document, *_ = agents.get(agent)
    block = {k: v for k, v in document["frozen"].items() if k != "firsts"}
    agents.put(agent, revision, document | {"frozen": block})


@pytest.mark.parametrize("profile", ["position", "swing"])
def test_a_finished_agent_from_before_gets_its_first_bars_when_run_again(
    api: TestClient, monkeypatch: pytest.MonkeyPatch, profile: str
) -> None:
    """AG9: a replay that ended runs to the same moment again. Bars that do not reach its start
    day (a cleared cache) are not saved as its first; once they are back, they are."""
    _save(api, "cross", SMA_CROSS | {"profile": profile})
    # Swing's start here is the first hourly bar's own day: 09:30, not its midnight.
    hourly = _state(api).bar_service.get_bars("AAPL", Interval.H1, limit=10**9).frame.time
    opened = datetime.fromtimestamp(int(hourly[0]), UTC).date().isoformat()
    window = {} if profile == "position" else {"start": opened, "end": "2030-01-01"}
    agent = _agent(api, _single(["aapl"], **window) | {"profile": profile})
    whole = _run(api, agent)
    kept = _firsts(api, agent)
    assert kept
    _from_before(api, agent)
    with monkeypatch.context() as cleared:
        first_reads(cleared, 50)
        assert _run(api, agent)["diverged"] is True
        assert _firsts(api, agent) is None
    _run(api, agent, whole["time"][len(whole["time"]) // 2])  # a look back writes nothing
    assert _firsts(api, agent) is None
    assert _run(api, agent)["equity"] == whole["equity"]
    assert _firsts(api, agent) == kept


def test_a_symbol_listed_after_the_first_run_keeps_its_first_bar_from_then_on(
    api: TestClient,
) -> None:
    """AG9: SPY's bars here begin in 2021, after the agent's start and its first run. One from
    before waits for them: a symbol with no bar may be one whose cache was cleared."""
    _save(api, "cross", SMA_CROSS)
    agent = _agent(api, _single(["AAPL", "SPY"]))
    _run(api, agent, "2020-12-31")
    assert sorted(_firsts(api, agent) or {}) == ["AAPL 1D"]
    kept = _state(api).agents.get(agent)
    _from_before(api, agent)
    _run(api, agent, "2020-12-31")
    assert _firsts(api, agent) is None
    _state(api).agents.put(agent, kept[0] + 1, kept[1])
    _run(api, agent)
    assert sorted(_firsts(api, agent) or {}) == ["AAPL 1D", "SPY 1D"]


def test_every_series_an_agent_reads_keeps_its_own_first_bar(api: TestClient) -> None:
    """Its decision bars, a longer interval's and another symbol's (AG9)."""
    service = _state(api).bar_service
    firsts: dict[str, int] = {}
    profile = next(p for p in PROFILES.values() if p.id == "swing")

    def read(limit: int, kept: dict[str, int] | None) -> list[int]:
        bars, source = source_of("AAPL", profile, None, None, service, limit=limit, firsts=kept)
        source("corr_vs", Interval.D1, {"benchmark": "SPY"})
        return [int(t) for t in bars.frame.time]

    times = read(50, firsts)
    assert sorted(firsts) == ["AAPL 1D", "AAPL 1h", "SPY 1D"]
    assert firsts["AAPL 1h"] == times[0]
    kept = dict(firsts)
    for limit in (20, 200):
        assert read(limit, firsts) == times
        assert firsts == kept
        assert len(read(limit, None)) == limit  # a backtest's: by count, as before


def test_a_strategy_that_peeks_ahead_is_refused_before_it_starts(saved: TestClient) -> None:
    _save(saved, "peek", {"kind": "python", "profile": "position", "module": "cheat"})
    peek = {**_single(["AAPL"]), "strategies": [{"strategy": "peek", "symbols": ["AAPL"]}]}
    agent = _agent(saved, peek)
    r = saved.post(f"/api/agents/{agent}/run", json={"cursor": "2020-06-30"})
    assert (r.status_code, r.json()["code"]) == (422, "strategy_lookahead")
    assert saved.get(f"/api/agents/{agent}").json()["hash"] is None
    assert _journal(saved, agent) == []


def test_bars_that_changed_since_a_run_show_as_diverged(
    saved: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new dividend rescales the history before it (the cache is downloaded again): the
    journal keeps the prices as they were known, the run says they changed."""
    agent = _agent(saved, _single(["AAPL"]))
    kept = _run(saved, agent, "2020-12-31")["appended"]

    def rescaled(frame: BarFrame) -> BarFrame:
        f = dividend_adjust(frame)
        return replace(
            f, open=f.open * 0.99, high=f.high * 0.99, low=f.low * 0.99, close=f.close * 0.99
        )

    monkeypatch.setattr(bar_service, "dividend_adjust", rescaled)
    later = _run(saved, agent, "2021-06-30")
    assert later["diverged"] is True
    rows = _journal(saved, agent)
    assert rows[: len(kept)] == kept
    gone = rows[-1]["detail"]["gone"]
    fills = [r["seq"] for r in kept if r["kind"] == "fill"]
    assert rows[-1]["detail"]["diverged"] is True
    assert gone == fills  # every price changed: each fill again, at the new prices (late)
    assert rows[-1]["detail"]["late"] == len(fills)
    # Once: the next run finds the journal as it computes it.
    assert _run(saved, agent)["diverged"] is False


def test_bars_that_came_after_a_run_are_journaled_late(
    saved: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A forward run before the provider served the last bars: the next run writes their events,
    known before its cursor, and says the run diverged."""
    seen = cursor_of(date(2020, 12, 31))
    hidden = seen - 60 * SECONDS_PER_DAY

    def lagging(times: Any, interval: Any, info: Any) -> Any:
        real = close_times(times, interval, info)
        return np.where(real > hidden, real + 10**9, real)  # not served yet: never closed

    agent = _agent(saved, _single(["AAPL"]))
    with monkeypatch.context() as m:
        m.setattr(runner, "close_times", lagging)
        _run(saved, agent, seen)
    later = _run(saved, agent)
    late = [r for r in later["appended"] if r["kind"] != "run" and r["known_at"] <= seen]
    assert late
    assert all(r["known_at"] > hidden for r in late)
    assert later["diverged"] is True
    whole = _run(saved, _agent(saved, _single(["AAPL"])))
    assert sorted(_events(_journal(saved, agent))) == sorted(_events(whole["appended"]))


def test_a_first_run_whose_journal_was_not_written_runs_again(
    saved: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    agent = _agent(saved, _single(["AAPL"]))
    journal = _state(saved).agent_journal

    def fails(*_: object) -> None:
        raise sqlite3.OperationalError("disk I/O error")

    with monkeypatch.context() as m:
        m.setattr(journal, "append", fails)
        with pytest.raises(sqlite3.OperationalError):
            _run(saved, agent, "2020-06-30")
    assert saved.get(f"/api/agents/{agent}").json()["hash"] is not None  # frozen, no journal
    ran = _run(saved, agent, "2020-06-30")
    assert ran["appended"][0]["kind"] == "start"
    assert ran["appended"][0]["detail"]["hash"] == saved.get(f"/api/agents/{agent}").json()["hash"]


def test_a_started_agent_refuses_any_change(saved: TestClient) -> None:
    definition = _single(["AAPL"])
    agent = _agent(saved, definition)
    edited = saved.put(
        f"/api/agents/{agent}?revision=1",
        json={"name": "renamed", "definition": {**definition, "start": "2020-02-03"}},
    )
    assert edited.status_code == 200  # a draft
    _run(saved, agent, "2020-06-30")
    started = saved.get(f"/api/agents/{agent}").json()
    assert started["hash"] is not None
    assert started["frozen"][0]["name"] == "cross"
    r = saved.put(f"/api/agents/{agent}?revision=3", json={"name": "x", "definition": definition})
    assert (r.status_code, r.json()["code"]) == (409, "agent_started")
    # The saved strategy changes: the agent keeps its copy.
    saved.put("/api/strategies/cross", json={"revision": 1, "strategy": SWING})
    assert _run(saved, agent, "2020-12-31")["diverged"] is False
    # Someone edits the stored definition: the hash refuses it.
    store: DocumentStore = _state(saved).agents
    found = store.get(agent)
    assert found is not None
    revision, document, _ = found
    changed = cast(dict[str, Any], document["definition"]) | {"settings": {"capital": 1_000_000}}
    store.put(agent, revision, document | {"definition": changed})
    r = saved.post(f"/api/agents/{agent}/run", json={})
    assert (r.status_code, r.json()["code"]) == (409, "agent_started")


def test_a_python_file_changed_since_the_start_is_refused(saved: TestClient) -> None:
    module = {"kind": "python", "profile": "position", "module": "breakout_weekly_trend"}
    _save(saved, "weekly", module)
    agent = _agent(
        saved, {**_single(["AAPL"]), "strategies": [{"strategy": "weekly", "symbols": ["AAPL"]}]}
    )
    _run(saved, agent, "2020-06-30")
    files: PythonStrategies = _state(saved).python_strategies
    path = files.load("breakout_weekly_trend").path
    path.write_text(path.read_text(encoding="utf-8") + "\n# tuned\n", encoding="utf-8")
    r = saved.post(f"/api/agents/{agent}/run", json={})
    assert r.status_code == 409
    assert "Python file changed" in r.json()["detail"]


@pytest.mark.parametrize(
    ("window", "sample"),
    [
        ({"start": "2020-01-02", "end": "2020-12-31"}, "in_sample"),
        ({"start": "2020-06-01", "end": "2021-12-31"}, "partly"),
        ({"start": "2021-02-01", "end": "2021-12-31"}, "out_of_sample"),
    ],
)
def test_bars_up_to_the_models_data_are_in_sample(
    saved: TestClient, window: dict[str, str], sample: str
) -> None:
    model = {"data_until": "2021-01-01", "symbols": ["AAPL"], "holdout_from": None}
    store: DocumentStore = _state(saved).strategies
    store.put("model", 0, {"schema_version": 1, "strategy": SMA_CROSS, "model": model})
    definition = {
        **_single(["AAPL"], **window),
        "strategies": [{"strategy": "model", "symbols": ["AAPL"]}],
    }
    ran = _run(saved, _agent(saved, definition))
    assert ran["samples"] == [{"strategy": "model", "data_until": "2021-01-01", "sample": sample}]
    limit = cursor_of(date(2021, 1, 1)) - 86_400
    for r in ran["appended"]:
        if r["kind"] in ("order", "fill"):
            assert r["in_sample"] is (r["bar_time"] <= limit)


def test_a_strategy_of_the_users_own_is_in_sample_until_it_was_saved(saved: TestClient) -> None:
    ran = _run(saved, _agent(saved, _single(["AAPL"])))
    [sample] = ran["samples"]
    assert sample["data_until"] == datetime.now(UTC).date().isoformat()  # saved by the fixture
    assert sample["sample"] == "in_sample"


def test_a_forward_agent_runs_to_the_clock(saved: TestClient) -> None:
    friday = datetime(2026, 11, 20, 20, 30, tzinfo=UTC)  # 15:30 in New York: the day not closed
    _overrides(saved)[agents_api.clock] = lambda: friday
    definition = _single(["AAPL"], mode="forward", start="2026-06-01", end=None)
    agent = _agent(saved, definition)
    ran = _run(saved, agent)
    assert ran["cursor"] == int(friday.timestamp())
    assert ran["time"][-1] < int(friday.timestamp())  # Thursday's close
    r = saved.post(f"/api/agents/{agent}/run", json={"cursor": "2026-11-19"})
    assert (r.status_code, r.json()["code"]) == (422, "invalid_agent")
    after = datetime(2026, 11, 21, tzinfo=UTC)
    _overrides(saved)[agents_api.clock] = lambda: after
    later = _run(saved, agent)
    assert later["time"][-1] > ran["time"][-1]
    assert later["diverged"] is False


def test_what_an_agent_cannot_run_is_refused_and_leaves_a_draft(saved: TestClient) -> None:
    r = saved.post(
        "/api/agents",
        json={"name": "x", "definition": _single(["AAPL", "TEVA.TA"])},
    )
    assert (r.status_code, r.json()["code"]) == (422, "invalid_agent")  # shekels: AG2
    agent = _agent(saved, _single(["AAPL"]))
    after = saved.post(f"/api/agents/{agent}/run", json={"cursor": "2022-01-03"})
    assert (after.status_code, after.json()["code"]) == (422, "invalid_agent")
    before = saved.post(f"/api/agents/{agent}/run", json={"cursor": "2019-12-31"})
    assert (before.status_code, before.json()["code"]) == (422, "too_few_bars")
    assert saved.get(f"/api/agents/{agent}").json()["hash"] is None
    assert _journal(saved, agent) == []


def test_deleting_an_agent_deletes_its_journal(saved: TestClient) -> None:
    agent = _agent(saved, _single(["AAPL"]))
    _run(saved, agent, "2020-06-30")
    revision = saved.get(f"/api/agents/{agent}").json()["revision"]
    assert saved.delete(f"/api/agents/{agent}?revision={revision}").status_code == 204
    assert saved.get(f"/api/agents/{agent}/journal").status_code == 404
    assert _state(saved).agent_journal.rows(agent) == []
    assert saved.get("/api/agents").json() == []


#: AG1a: the cross entered by a limit 1 % under the signal day's close, good for two days.
LIMIT_CROSS: dict[str, Any] = SMA_CROSS | {
    "entry": {
        "kind": "limit",
        "offset": {"kind": "percent", "value": 1},
        "time_in_force": "bars",
        "bars": 2,
    }
}


def test_a_priced_order_waits_fills_or_expires_in_the_journal(saved: TestClient) -> None:
    """AG1a: the journal has every limit order the strategy placed, with its kind and price,
    each fill at that price or better, and each order that expired unfilled; with no accounting
    of the agent's own, the account is the backtest's."""
    _save(saved, "limit", LIMIT_CROSS)
    definition = _single(["AAPL"]) | {"strategies": [{"strategy": "limit", "symbols": ["AAPL"]}]}
    agent = _agent(saved, definition)
    ran = _run(saved, agent)
    body = {"symbol": "AAPL", "strategy": LIMIT_CROSS, "start": WINDOW["start"]}
    bt = saved.post("/api/backtest", json=body | {"until": WINDOW["end"]}).json()
    np.testing.assert_allclose(ran["equity"], bt["equity"], rtol=RTOL)
    rows = [r for r in ran["appended"] if r["kind"] == "order"]
    placed = [r for r in rows if r["action"] in ("open", "reverse")]
    expired = [r for r in rows if r["action"] == "expire"]
    assert placed
    assert all(r["detail"] == {"order": "limit", "limit": None} for r in placed + expired)
    assert all(r["price"] > 0 for r in placed + expired)
    assert len(expired) == bt["decisions"]["expired"] > 0
    assert {r["reason"] for r in expired} == {"bars"}
    # An order's row comes before its fill's, and the fill is at its price or better.
    entries = [r for r in ran["appended"] if r["kind"] == "fill" and r["action"] == "entry"]
    assert entries
    for fill in entries:
        before = [
            r for r in placed if r["known_at"] < fill["known_at"] and r["side"] == fill["side"]
        ]
        assert fill["side"] * (fill["price"] - before[-1]["price"]) <= 1e-9
    assert len(entries) + len(expired) + bt["decisions"]["cancelled"] <= len(placed)


def test_an_order_resting_at_the_cursor_is_the_agents_pending_one(saved: TestClient) -> None:
    """At a cursor between an order and its fill or its end, the agent has it pending, with its
    price; the market strategy's pending orders stay as they were (no price)."""
    _save(saved, "limit", LIMIT_CROSS)
    definition = _single(["AAPL"]) | {"strategies": [{"strategy": "limit", "symbols": ["AAPL"]}]}
    whole = _run(saved, _agent(saved, definition))
    order = next(
        r for r in whole["appended"] if r["kind"] == "order" and r["action"] in ("open", "reverse")
    )
    at = _run(saved, _agent(saved, definition, "second"), order["known_at"])
    (pending,) = at["pending"]
    assert (pending["order"], pending["price"]) == ("limit", order["price"])
    assert pending["decided_at"] == order["bar_time"]
    plain = _run(saved, _agent(saved, _single(["AAPL"]), "third"))
    assert all(
        (p["order"], p["price"], p["limit"]) == ("market", None, None) for p in plain["pending"]
    )


def test_the_spread_table_rolling_on_leaves_the_past_fills_as_they_were(
    saved: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AG8: the measured spread's curve moves with the clock (its recent sessions); an agent
    freezes each intraday symbol's at its first run, so the next run computes the same fills and
    is not diverged. A new agent reads the table as it is now (the curve does matter)."""
    bps = {"v": 10.0}

    def curve(_: SpreadProfiles, info: SymbolInfo, column: Column) -> SpreadCurve:
        flat = np.array([bps["v"], bps["v"]])
        days = 20_000  # any day: the curve's age is not read by a fill
        return SpreadCurve(
            column, np.array([0.0, 30_000.0]), flat, np.array([2026]), np.ones(1), 20, days
        )

    def request(_: SpreadProfiles, info: SymbolInfo) -> None:
        """Nothing sampled: the table is the curve above."""

    monkeypatch.setattr(SpreadProfiles, "request", request)
    monkeypatch.setattr(SpreadProfiles, "curve", curve)
    definition = {
        "profile": "swing",
        "strategies": [{"strategy": "swing", "symbols": ["AAPL"]}],
        "start": "2026-10-01",
        "mode": "replay",
        "end": "2026-11-20",
        "settings": {"spread": "quoted"},
    }
    agent = _agent(saved, definition)
    _run(saved, agent, "2026-11-10")
    before = _journal(saved, agent)
    bps["v"] = 20.0  # the recent sessions rolled on: the same bars, another curve
    later = _run(saved, agent)
    assert later["diverged"] is False
    run = later["appended"][-1]
    assert (run["detail"]["late"], run["detail"]["gone"]) == (0, [])
    assert _journal(saved, agent)[: len(before)] == before
    fills = [r for r in _journal(saved, agent) if r["kind"] == "fill"]
    assert fills
    fresh = _run(saved, _agent(saved, definition, "now"))
    fresh_fills = [r for r in fresh["appended"] if r["kind"] == "fill"]
    assert [r["price"] for r in fresh_fills] != [r["price"] for r in fills]


def test_a_symbol_with_no_spread_table_at_the_start_pays_it_once_there_is_one(
    saved: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AG8: a symbol whose table is not sampled at the first run is not frozen at no spread: a
    later run reads the table, so its fills then pay it (as before AG8)."""
    table: dict[str, SpreadCurve | None] = {"curve": None}

    def curve(_: SpreadProfiles, info: SymbolInfo, column: Column) -> SpreadCurve | None:
        return table["curve"]

    def request(_: SpreadProfiles, info: SymbolInfo) -> None:
        """Nothing sampled."""

    monkeypatch.setattr(SpreadProfiles, "request", request)
    monkeypatch.setattr(SpreadProfiles, "curve", curve)
    definition = {
        "profile": "swing",
        "strategies": [{"strategy": "swing", "symbols": ["AAPL"]}],
        "start": "2026-10-01",
        "mode": "replay",
        "end": "2026-11-20",
        "settings": {"spread": "quoted"},
    }
    agent = _agent(saved, definition)
    _run(saved, agent, "2026-10-02")
    flat = np.array([50.0, 50.0])
    table["curve"] = SpreadCurve(
        "quoted", np.array([0.0, 30_000.0]), flat, np.array([2026]), np.ones(1), 20, 20_000
    )
    _run(saved, agent)
    off = _agent(saved, {**definition, "settings": {"spread": "off"}}, "off")
    _run(saved, off)

    def prices(a: str) -> list[float]:
        return [r["price"] for r in _journal(saved, a) if r["kind"] == "fill"]

    assert prices(agent)
    assert prices(agent) != prices(off)


def test_a_paper_account_refuses_a_pair(saved: TestClient) -> None:
    """LP7: a ratio or a spread cannot be bought."""
    opened = saved.post("/api/synthetic/pairs", json={"a": "AAPL", "b": "SPY"})
    assert opened.status_code == 200, opened.text
    r = saved.post("/api/agents", json={"name": "x", "definition": _single(["SYN:AAPL_SPY"])})
    assert (r.status_code, r.json()["code"]) == (422, "invalid_agent")
    assert "pair" in r.json()["detail"]


def test_a_variant_the_chat_proposed_is_a_trial_and_its_start_row_names_it(
    saved: TestClient,
) -> None:
    """XY11 (ADR 0185): a variant Claude proposed is created through the form's own endpoint
    with its origin: one more trial of the agent it changes (the same variant again is not), its
    first run's ``start`` row names the agent and the card, and its hash is the definition's
    alone. Undo deletes it as Delete does; its trial stays counted."""
    base = _agent(saved, _single(["AAPL"]))
    trials = _state(saved).trials
    origin = {"agent": base, "proposal": "toolu_1", "sharpe": 0.8}
    body = {"name": "variant", "definition": _single(["AAPL", "SPY"]), "origin": origin}
    made = saved.post("/api/agents", json=body)
    assert made.status_code == 200, made.text
    assert made.json()["origin"] == origin
    variant = made.json()["id"]
    assert counted(trials, agents_api.VARIANTS, base).count == 1
    _run(saved, variant)
    start = _journal(saved, variant)[0]
    assert start["kind"] == "start"
    assert start["detail"]["origin"] == origin
    plain = _agent(saved, _single(["AAPL", "SPY"]), "plain")
    _run(saved, plain)
    plain_start = _journal(saved, plain)[0]
    assert plain_start["detail"] == {"hash": start["detail"]["hash"]}  # the same definition
    again = saved.post("/api/agents", json=body)  # Redo: the same variant, counted once
    assert again.status_code == 200, again.text
    assert counted(trials, agents_api.VARIANTS, base).count == 1
    got = saved.get(f"/api/agents/{variant}").json()
    assert saved.delete(f"/api/agents/{variant}?revision={got['revision']}").status_code == 204
    assert counted(trials, agents_api.VARIANTS, base).count == 1
    gone = {**body, "origin": {**origin, "agent": "nope"}}
    assert saved.post("/api/agents", json=gone).status_code == 404
