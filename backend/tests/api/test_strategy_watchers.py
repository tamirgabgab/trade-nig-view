"""A Python strategy as a watcher (NT3, ADR 0166): it fires on its entry signal on a closed bar with
NT2's edge, re-arm and cooldown; both sides on one bar are two lines of one message; a file that
reads the future is refused at save; a file that fails, or runs too long, pauses its watcher with a
note while the others go on; and the signal on the tail it reads equals the one on all history."""

from __future__ import annotations

import os
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.backtest.python_loader import prefix_cuts, signals_once
from app.backtest.signals import IndicatorSource
from app.data import alerts as alerts_module
from app.data.alerts import AlertService, WatcherRule
from app.data.follow_ups import FollowUpService
from app.main import create_app
from app.models.bars import BarFrame, Interval
from tests.api.conftest import E2E_DATA, REPO_STRATEGIES
from tests.api.test_watchers import (
    _after_close,  # pyright: ignore[reportPrivateUsage]
    _check,  # pyright: ignore[reportPrivateUsage]
    _daily,  # pyright: ignore[reportPrivateUsage]
    clock,
    service,
)
from tests.conftest import IsolatedSettings

__all__ = ["clock", "service"]  # the watchers' fixtures

TREND = """
SPEC = {"lookback": 60, "params": {"length": {"type": "int", "default": 20, "min": 2, "max": 50}}}

def signals(bars, params, ind):
    ma = ind("sma", length=params["length"])["ma"]
    return {"long_entry": bars.close > ma, "short_entry": bars.close < ma}
"""
#: Both entries on the same bars: a "both" watcher's message has two lines.
SAME = """
def signals(bars, params, ind):
    up = bars.close > bars.open
    return {"long_entry": up, "short_entry": up}
"""
CHEAT = """
import numpy as np
def signals(bars, params, ind):
    return {"long_entry": np.roll(bars.close, -1) > bars.close}
"""


@pytest.fixture
def e2e_client(tmp_path: Path) -> Iterator[TestClient]:
    """The e2e universe with a strategies folder of its own (overrides the conftest's)."""
    folder = tmp_path / "strategies"
    folder.mkdir()
    shutil.copy(REPO_STRATEGIES / "breakout_weekly_trend.py", folder)
    for name, text in (("trend", TREND), ("same", SAME), ("cheat", CHEAT), ("flaky", TREND)):
        (folder / f"{name}.py").write_text(text, encoding="utf-8")
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=E2E_DATA / "universe.toml",
        fixtures_dir=E2E_DATA,
        strategies_dir=folder,
    )
    with TestClient(create_app(settings)) as client:
        yield client


def _strategy(client: TestClient, name: str, side: str = "long", **body: Any) -> Any:
    return client.post("/api/alerts", json={
        "symbol": "AAPL", "title": name, "trigger": body.pop("trigger", "rearm"),
        "rule": {"kind": "watcher", "filters": {"groups": []},
                 "strategy": {"name": name, "side": side, **body}},
    })  # fmt: skip


def _made(client: TestClient, name: str, side: str = "long", **body: Any) -> str:
    got = _strategy(client, name, side, **body)
    assert got.status_code == 201, got.text
    return got.json()["id"]


def _alert(service: AlertService, alert_id: str) -> Any:
    return next(a for a in service.snapshot().alerts if a.id == alert_id)


def test_a_strategy_watcher_fires_on_its_long_entry(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    n = len(result.frame)
    clock[0] = _after_close(result, n - 300)
    _made(e2e_client, "trend", trigger="every")
    assert _check(service) == []  # history never fires
    clock[0] = _after_close(result, n - 200)
    fired = _check(service)
    assert len(fired) == 1
    assert fired[0].title == "trend: long entry rule met"
    assert fired[0].earlier > 0  # every bar above its SMA since the last check


def test_both_sides_keep_their_own_state_and_share_a_message_on_one_bar(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    frame = result.frame
    up = np.flatnonzero(frame.close > frame.open)
    k = int(up[up > len(frame) - 300][0])  # a bar where both entries hold
    clock[0] = _after_close(result, k - 1)
    alert_id = _made(e2e_client, "same", "both", trigger="every")
    _check(service)
    clock[0] = _after_close(result, k)
    fired = _check(service)
    assert [f.title for f in fired] == ["same: long entry rule met\nshort entry rule met"]
    assert fired[0].earlier == 0  # one bar, though both sides fired on it
    state = _alert(service, alert_id).states["AAPL"]
    assert state.short is not None
    assert state.short.checked == state.checked == int(frame.time[k])


def test_a_strategy_reads_a_longer_interval_and_a_file_that_reads_the_future_is_refused(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 1)
    assert _strategy(e2e_client, "breakout_weekly_trend").status_code == 201  # ind(..., "1W")
    assert service._turn == {}  # pyright: ignore[reportPrivateUsage]  # a save: not the check's
    cheat = _strategy(e2e_client, "cheat")
    assert cheat.status_code == 422
    assert "reads the future" in cheat.text
    assert _strategy(e2e_client, "trend", params={"length": 99}).status_code == 422
    assert _strategy(e2e_client, "nope").status_code == 422


def test_the_research_universe_reads_no_longer_interval(
    e2e_client: TestClient, service: AlertService
) -> None:
    """Its members' bars are daily only: a weekly read would be daily bars taken for weeks."""
    result = _daily(e2e_client)
    rule = WatcherRule.model_validate({
        "kind": "watcher", "filters": {"groups": []}, "strategy": {"name": "trend"},
        "scope": {"universe": "research"},
    })  # fmt: skip
    source = service._strategy_source(  # pyright: ignore[reportPrivateUsage]
        rule, result.frame, result.symbol, lambda _: result.frame
    )
    with pytest.raises(ValueError, match="allowed: none"):
        source("sma", Interval.W1, {"length": 10})


def test_a_failing_file_pauses_its_watcher_with_a_note_and_the_others_go_on(
    e2e_client: TestClient, service: AlertService, clock: list[float], tmp_path: Path
) -> None:
    result = _daily(e2e_client)
    n = len(result.frame)
    clock[0] = _after_close(result, n - 300)
    healthy = _made(e2e_client, "trend", trigger="every")
    flaky = _made(e2e_client, "flaky", trigger="every")
    _check(service)
    path = tmp_path / "strategies" / "flaky.py"
    path.write_text("def signals(bars, params, ind):\n    return 1 / 0\n", encoding="utf-8")
    later = path.stat().st_mtime_ns + 10**9
    os.utime(path, ns=(later, later))  # a new file: read and checked again
    clock[0] = _after_close(result, n - 200)
    fired = _check(service)
    assert [f.alert_id for f in fired] == [healthy]
    paused = _alert(service, flaky)
    assert paused.active is False
    assert "flaky.py" in paused.note
    assert "ZeroDivisionError" in paused.note
    board = e2e_client.get("/api/board").json()["rows"]
    assert {r["alert_id"] for r in board} == {healthy}  # the paused watcher's rows went


def test_a_run_over_the_budget_pauses_its_watcher(
    e2e_client: TestClient,
    service: AlertService,
    clock: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = _daily(e2e_client)
    n = len(result.frame)
    clock[0] = _after_close(result, n - 300)
    alert_id = _made(e2e_client, "trend")
    monkeypatch.setattr(alerts_module, "RUN_BUDGET_S", -1.0)  # every run is too long
    clock[0] = _after_close(result, n - 200)
    assert _check(service) == []
    paused = _alert(service, alert_id)
    assert paused.active is False
    assert "a check allows: paused" in paused.note


def test_a_symbol_with_no_extended_hours_or_no_bars_does_not_refuse_the_save(
    e2e_client: TestClient,
) -> None:
    # A watchlist's watcher (its first symbol is the sample): offline, AAPL has 5m bars but no
    # extended hours, MSFT no 5m bars. The save reads AAPL's regular hours, as the checks do, and
    # leaves MSFT to the first check, as a watcher of rows is saved.
    for first in ("AAPL", "MSFT"):
        e2e_client.put(f"/api/watchlists/{first}", json={"revision": 0, "sections": [
            {"title": "M", "symbols": [first, "SPY"]}]})  # fmt: skip
        got = e2e_client.post("/api/alerts", json={
            "symbol": "*", "title": first, "trigger": "rearm",
            "rule": {"kind": "watcher", "interval": "5m", "extended": True,
                     "filters": {"groups": []}, "strategy": {"name": "trend"},
                     "scope": {"watchlist": first}},
        })  # fmt: skip
        assert got.status_code == 201, got.text


def test_the_save_allows_the_lookahead_checks_extra_runs(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Each run "takes" 0.8 s against a 1 s budget; the check at save runs the file on the whole
    # history and again on each prefix, which is no reason to refuse it.
    now = [0.0]
    real = alerts_module.python_signals

    def slow(module: Any, params: Any, source: IndicatorSource) -> Any:
        n = len(source.frame)
        now[0] += 0.8 * (1 + sum(prefix_cuts(n)) / n)
        return real(module, params, source)

    monkeypatch.setattr(alerts_module, "RUN_BUDGET_S", 1.0)
    monkeypatch.setattr(alerts_module, "python_signals", slow)
    monkeypatch.setattr(alerts_module.time, "monotonic", lambda: now[0])
    assert _strategy(e2e_client, "trend").status_code == 201
    now[0] = 0.0
    monkeypatch.setattr(alerts_module, "RUN_BUDGET_S", 0.5)  # now one run is too long
    refused = _strategy(e2e_client, "trend")
    assert refused.status_code == 422
    assert "paused" not in refused.text  # nothing is paused at save


def test_the_signal_on_the_tail_equals_the_one_on_all_history(e2e_client: TestClient) -> None:
    full = _daily(e2e_client).frame
    module = _module(e2e_client)
    assert module.lookback == 60
    for end in range(len(full) - 40, len(full)):
        whole = full.take(slice(0, end))
        tail = whole.take(slice(end - module.lookback, end))
        on_all, on_tail = _signals(module, whole), _signals(module, tail)
        assert on_tail.long_entry[-1] == on_all.long_entry[-1]
        assert on_tail.short_entry[-1] == on_all.short_entry[-1]


def _signals(module: Any, bars: BarFrame) -> Any:
    return signals_once(module, {}, IndicatorSource(bars, Interval.D1, lambda _: bars, []))


def _module(client: TestClient) -> Any:
    app: Any = client.app
    return app.state.python_strategies.load("trend")


def test_a_strategy_watcher_without_a_follow_up_keeps_no_exits(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    n = len(result.frame)
    clock[0] = _after_close(result, n - 300)
    got = e2e_client.post("/api/alerts", json={
        "symbol": "AAPL", "title": "trend", "trigger": "every", "follow_up": {"on": False},
        "rule": {"kind": "watcher", "filters": {"groups": []},
                 "strategy": {"name": "trend", "side": "long"}},
    })  # fmt: skip
    assert got.status_code == 201, got.text
    _check(service)
    clock[0] = _after_close(result, n - 200)
    _check(service)
    follow = cast(FollowUpService, cast(FastAPI, e2e_client.app).state.follow_ups)
    assert follow._flags == {}  # pyright: ignore[reportPrivateUsage]
