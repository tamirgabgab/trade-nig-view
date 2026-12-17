"""NT2's nightly research check (ADR 0165): the research universe's watchers run once after each
NYSE session, from Settings' ``research_at`` (Dates' zone) after its close, once 95% of the loaded
members have its bar; a member still without it is left out and counted; never counted toward the
cap. The bars come from a fake feed of daily bars on the NYSE's sessions."""

from __future__ import annotations

import time
from datetime import date
from typing import Any, cast

import numpy as np
import pytest
from pydantic import ValidationError

from app.data.alerts import AlertIn, AlertRuleError, AlertService, ResearchFeed
from app.data.bar_service import BarService
from app.data.trading_calendar import nyse_hours
from app.errors import ChartLabError
from app.models.bars import BarFrame
from app.models.settings import Notifications
from app.models.symbols import SymbolInfo
from app.storage.documents import DocumentStore
from tests.conftest import Budget

DAYS, _, CLOSES = nyse_hours()
D = int(np.searchsorted(DAYS, (date(2026, 12, 8) - date(1970, 1, 1)).days))  # a Tuesday
CLOSE = float(CLOSES[D])  # 21:00 UTC
AT = (int(DAYS[D]) + 1) * 86_400 + 6 * 3600  # 06:00 UTC the day after: research_at in UTC
N = 20
#: 600 members x 4 watchers on 300 daily bars each: about 2.7 s on a laptop, CI's runners are
#: slower; past the watchers' budget (5 s) a check carries the rest to the next turn.
BOUND_S = 12.0

CROSS = {  # SMA 1 (the close) crosses above SMA 20
    "indicators": [{"id": "sma", "params": {"length": 1}}, {"id": "sma", "params": {"length": 20}}],
    "groups": [{"rows": [{
        "left": {"indicator": 0, "output": "ma"}, "op": "crosses_above",
        "right": {"indicator": 1, "output": "ma"},
    }]}],
}  # fmt: skip


def _info(symbol: str) -> SymbolInfo:
    return SymbolInfo(
        symbol=symbol, display=symbol, name=symbol, type="stock", group="R", exchange="NYSE",
        timezone="America/New_York", sector="Energy",
    )  # fmt: skip


class Feed:
    """``n`` members' daily bars on the sessions to ``D``: flat at 100, the jumpers at 110 on
    ``D``; a member not in ``fresh`` has its bars to the session before."""

    def __init__(self, n: int, jumpers: set[str]) -> None:
        self.infos = [_info(f"M{i:03d}") for i in range(n)]
        self.fresh = {i.symbol for i in self.infos}
        self.jumpers = jumpers
        self.loaded = True
        days = DAYS[D - 299 : D + 1]
        self.time = days.astype(np.int64) * 86_400

    def daily(self, info: SymbolInfo, tail: int) -> BarFrame:
        n = len(self.time) - (0 if info.symbol in self.fresh else 1)
        close = np.full(n, 100.0)
        if info.symbol in self.jumpers and n == len(self.time):
            close[-1] = 110.0
        frame = BarFrame.from_columns(
            time=self.time[:n], open=close, high=close, low=close, close=close,
            volume=np.full(n, 1e6),
        )  # fmt: skip
        return frame.take(slice(-tail, None))

    def feed(self) -> ResearchFeed:
        return ResearchFeed(lambda: self.loaded, lambda _day: list(self.infos), self.daily)


def _service(tmp_path: Any, feed: Feed, clock: list[float], cap: int = 1000) -> AlertService:
    service = AlertService(
        DocumentStore(tmp_path / "app.db", "alerts", ChartLabError),
        cast(BarService, object()),
        None,
        clock=lambda: clock[0],
        notifications=lambda: Notifications(watcher_cap=cap, research_at="06:00"),
        research=feed.feed(),
    )
    service._start = lambda: None  # pyright: ignore[reportPrivateUsage]
    return service


def _body(**rule: Any) -> AlertIn:
    return AlertIn.model_validate({
        "symbol": "*", "title": "Cross", "trigger": "rearm",
        "rule": {"kind": "watcher", "filters": CROSS, "scope": {"universe": "research"}, **rule},
    })  # fmt: skip


def _check(service: AlertService) -> list[str]:
    before = service.snapshot().seq
    service._check()  # pyright: ignore[reportPrivateUsage]
    return [f.symbol for f in service.snapshot().log if f.seq > before]


def test_it_runs_once_after_the_close_at_research_at_when_95_percent_are_in(tmp_path: Any) -> None:
    feed = Feed(N, {"M000"})
    clock = [CLOSE - 6 * 3600]  # created on the session, before its close
    service = _service(tmp_path, feed, clock, cap=10)  # 20 members: not counted toward the cap
    service.create(_body())
    clock[0] = CLOSE + 3600
    assert _check(service) == []  # before research_at
    assert service.snapshot().alerts[0].checked is None
    clock[0] = AT + 300
    feed.fresh = {i.symbol for i in feed.infos[:10]}
    assert _check(service) == []  # 10 of 20 have the session's bar: it waits
    assert service.snapshot().alerts[0].note == (
        "Waits for the research members' bars of 2026-12-08: 10 of 20 in"
    )
    feed.fresh = {i.symbol for i in feed.infos[:19]}  # 95%
    clock[0] += 120  # the watchers are checked once a minute
    assert _check(service) == ["M000"]  # the bar closed after it was created fires
    held = service.snapshot().alerts[0]
    assert held.note == "1 members without the bar of 2026-12-08: left out"
    assert set(held.states) == {i.symbol for i in feed.infos[:19]}
    assert held.checked is not None
    clock[0] += 3600
    assert _check(service) == []  # once a night
    assert service.snapshot().alerts[0].checked == held.checked


def test_the_first_night_takes_the_state_when_the_bar_closed_before_it(tmp_path: Any) -> None:
    feed = Feed(N, {"M000", "M001"})
    clock = [AT + 60.0]  # created after the session's close: its bar is history
    service = _service(tmp_path, feed, clock)
    service.create(_body())
    assert _check(service) == []
    assert len(service.snapshot().alerts[0].states) == N


def test_a_member_late_one_night_keeps_its_state(tmp_path: Any) -> None:
    feed = Feed(N, set())
    feed.time = feed.time[:-1]  # the bars to the session before D
    clock = [(int(DAYS[D - 1]) + 1) * 86_400 + 6 * 3600 + 60.0]  # that night's research_at
    service = _service(tmp_path, feed, clock)
    service.create(_body())
    _check(service)
    assert len(service.snapshot().alerts[0].states) == N
    feed.time = DAYS[D - 299 : D + 1].astype(np.int64) * 86_400
    feed.fresh -= {"M019"}  # D's bar is late for one member
    clock[0] = AT + 60
    _check(service)
    held = service.snapshot().alerts[0]
    assert held.note == "1 members without the bar of 2026-12-08: left out"
    assert len(held.states) == N  # its state waits for its bar, no new first night


def test_a_research_watcher_needs_load_and_daily_bars(tmp_path: Any) -> None:
    feed = Feed(N, set())
    feed.loaded = False
    service = _service(tmp_path, feed, [float(AT)])
    with pytest.raises(AlertRuleError, match="Load the research universe first"):
        service.create(_body())
    for rule in ({"interval": "5m"}, {"interval": "1D", "extended": True}):
        with pytest.raises(ValidationError, match="once a night on its daily bars"):
            _body(**rule)


def test_six_hundred_members_and_four_watchers_are_checked_within_the_bound(
    budget: Budget, tmp_path: Any
) -> None:
    feed = Feed(600, {"M000"})
    clock = [CLOSE - 3600]
    service = _service(tmp_path, feed, clock)
    for _ in range(4):
        service.create(_body())
    clock[0] = AT + 60.0
    rang: list[str] = []
    took = 0.0
    for _ in range(10):  # a check stops at the watchers' budget; the next one goes on
        began = time.perf_counter()
        rang += _check(service)
        took += time.perf_counter() - began
        if all(a.checked is not None for a in service.snapshot().alerts):
            break
        clock[0] += 1
    held = service.snapshot().alerts
    assert rang == ["M000"] * 4
    assert all(len(a.states) == 600 and a.checked is not None for a in held)
    budget(took, BOUND_S)
