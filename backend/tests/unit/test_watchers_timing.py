"""NT2's timing (ADR 0165): 100 symbols x 10 watchers on 1m bars, a check of every pair with a new
closed bar each, within a written bound on CI's ubuntu runner. The bars come from a fake service
(the cache's read is not timed here: the guide states the provider's own delay)."""

from __future__ import annotations

import itertools
import threading
import time
from functools import cache
from types import SimpleNamespace
from typing import Any, cast

import numpy as np
import pytest

from app.data import alerts as alerts_module
from app.data.alerts import AlertIn, AlertService
from app.data.bar_service import BarService, BarsResult
from app.errors import ChartLabError
from app.models.bars import BarFrame, Interval
from app.models.settings import Notifications
from app.models.symbols import SymbolInfo
from app.storage.documents import DocumentStore

#: A check of the 1,000 pairs takes about 0.6 s on a laptop; CI's runners are slower. The watchers'
#: own budget (``WATCH_BUDGET_S``, 5 s) carries what is left to the next turn.
BOUND_S = 4.0
N_SYMBOLS, N_WATCHERS = 100, 10
START = 1_765_000_000 // 60 * 60  # a minute's start


def _sma(length: int) -> dict[str, Any]:
    return {"id": "sma", "params": {"length": length}}


def _row(left: dict[str, Any], op: str, right: dict[str, Any]) -> dict[str, Any]:
    return {"left": left, "op": op, "right": right}


def _ind(i: int, output: str, ago: int = 0) -> dict[str, Any]:
    return {"indicator": i, "output": output, "ago": ago}


#: Ten rules of the kinds the templates make.
RULES: list[dict[str, Any]] = [
    {"indicators": [_sma(20), _sma(50), _sma(200)], "groups": [{"rows": [
        _row(_ind(0, "ma"), "gt", _ind(1, "ma")), _row(_ind(1, "ma"), "gt", _ind(2, "ma")),
        _row(_ind(0, "ma"), "gt", _ind(0, "ma", 5)), _row(_ind(2, "ma"), "gt", _ind(2, "ma", 5)),
    ]}]},
    {"indicators": [_sma(50), _sma(200)], "groups": [{"rows": [
        _row(_ind(0, "ma"), "crosses_above", _ind(1, "ma"))]}]},
    {"indicators": [{"id": "keltner", "params": {"mult": 1.5}}], "groups": [{"rows": [
        _row(_ind(0, "squeeze"), "crosses_below", {"value": 0.5})]}]},
    {"indicators": [{"id": "rsi", "params": {}}], "groups": [{"op": "or", "rows": [
        _row(_ind(0, "rsi"), "gt", {"value": 70}), _row(_ind(0, "rsi"), "lt", {"value": 30})]}]},
    {"indicators": [{"id": "ema", "params": {"length": 9}},
                    {"id": "ema", "params": {"length": 21}}],
     "groups": [{"rows": [_row(_ind(0, "ma"), "crosses_above", _ind(1, "ma"))]}]},
    {"indicators": [{"id": "macd", "params": {}}], "groups": [{"rows": [
        _row(_ind(0, "macd"), "crosses_above", _ind(0, "signal"))]}]},
    {"indicators": [{"id": "bb", "params": {}}], "groups": [{"rows": [
        _row({"field": "price"}, "gt", _ind(0, "upper"))]}]},
    {"indicators": [{"id": "donchian", "params": {"length": 55}}], "groups": [{"rows": [
        _row({"field": "price"}, "gt", _ind(0, "upper", 1))]}]},
    {"indicators": [{"id": "atr", "params": {}}, _sma(20)], "groups": [{"op": "xor", "rows": [
        _row(_ind(0, "atr"), "gt", {"value": 1}), _row({"field": "price"}, "gt", _ind(1, "ma"))]}]},
    {"indicators": [{"id": "stoch", "params": {}}], "groups": [{"rows": [
        _row(_ind(0, "k"), "crosses_above", _ind(0, "d"))]}]},
]  # fmt: skip


class Minutes:
    """1m bars of every symbol, a random walk, revealed up to the clock."""

    def __init__(self, clock: list[float]) -> None:
        self.clock = clock
        self.extended: dict[str, bool] = {}
        rng = np.random.default_rng(7)
        n = 8000
        close = 100 * np.exp(np.cumsum(rng.normal(0, 1e-3, n)))
        self.frame = BarFrame.from_columns(
            time=START + 60 * np.arange(n), open=close, high=close * 1.001, low=close * 0.999,
            close=close, volume=rng.integers(1, 1000, n).astype(np.float64),
        )  # fmt: skip

    @cache  # noqa: B019 - one fake per test
    def resolve(self, symbol: str) -> SymbolInfo:
        return SymbolInfo(
            symbol=symbol, display=symbol, name=symbol, type="crypto", group="C", exchange="X",
            timezone="UTC",
        )  # fmt: skip

    def has_extended_hours(self, info: SymbolInfo) -> bool:
        return info.symbol == "S000"  # one US stock among the coins

    def get_bars(
        self,
        symbol: str,
        interval: Interval,
        *,
        limit: int = 5000,
        extended: bool = False,
        **_: Any,
    ) -> Any:
        self.extended[symbol] = extended
        frame = self.frame.take(self.frame.time < self.clock[0])
        return BarsResult(
            symbol=self.resolve(symbol), interval=interval, adjusted=True,
            frame=frame.take(slice(-limit, None)), has_more_before=False, source="fake",
            stale=False,
        )  # fmt: skip


def _service(tmp_path: Any, clock: list[float], symbols: list[str]) -> tuple[AlertService, Minutes]:
    bars = Minutes(clock)
    service = AlertService(
        DocumentStore(tmp_path / "app.db", "alerts", ChartLabError),
        cast(BarService, bars),
        None,
        clock=lambda: clock[0],
        notifications=Notifications,
        scope=lambda _: symbols,
    )
    service._start = lambda: None  # pyright: ignore[reportPrivateUsage]
    return service, bars


def _watch(service: AlertService, i: int, rule: dict[str, Any], **more: Any) -> None:
    body = {
        "symbol": "*", "title": f"W{i}", "trigger": "every",
        "rule": {"kind": "watcher", "interval": "1m", "filters": rule,
                 "scope": {"universe": "trading"}, **more},
    }  # fmt: skip
    service.create(AlertIn.model_validate(body))


def test_a_thousand_pairs_on_1m_are_checked_within_the_bound(tmp_path: Any) -> None:
    clock = [float(START + 60 * 7000 + 5)]
    symbols = [f"S{i:03d}" for i in range(N_SYMBOLS)]
    service, _ = _service(tmp_path, clock, symbols)
    for i, rule in enumerate(RULES):
        _watch(service, i, rule)
    service._check()  # pyright: ignore[reportPrivateUsage]  # the first takes the states
    assert all(len(a.states) == N_SYMBOLS for a in service.snapshot().alerts)
    clock[0] += 60  # one new closed bar each
    began = time.perf_counter()
    service._check()  # pyright: ignore[reportPrivateUsage]
    took = time.perf_counter() - began
    held = service.snapshot().alerts
    assert all(s.checked == int(START + 60 * 7000) for a in held for s in a.states.values())
    assert took < BOUND_S, f"{took:.2f} s for {N_SYMBOLS * N_WATCHERS} pairs"
    service.stop()


def test_a_watcher_past_its_budget_goes_on_where_it_stopped(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Five symbols a turn (each look at the clock is a second, the budget five): a new bar every
    turn would bring the first five back for ever if each turn began at the top."""
    ticks, mine, real = itertools.count(), threading.get_ident(), time.monotonic
    # only this test's looks count: the patch is the module's, which other threads share
    tick = lambda: next(ticks) if threading.get_ident() == mine else real()  # noqa: E731
    monkeypatch.setattr(alerts_module, "time", SimpleNamespace(monotonic=tick))
    clock = [float(START + 60 * 7000 + 5)]
    service, bars = _service(tmp_path, clock, [f"S{i:03d}" for i in range(N_SYMBOLS)])
    read = bars.get_bars

    def busy(*args: Any, **kwargs: Any) -> Any:
        """Another service's thread (the session's app on CI) looks at the clock meanwhile."""
        other = threading.Thread(target=alerts_module.time.monotonic)
        other.start()
        other.join()
        return read(*args, **kwargs)

    monkeypatch.setattr(bars, "get_bars", busy)
    _watch(service, 0, RULES[1])
    for _ in range(N_SYMBOLS // 5):
        service._check()  # pyright: ignore[reportPrivateUsage]
        clock[0] += 60
    held = service.snapshot().alerts[0]
    assert len(held.states) == N_SYMBOLS
    assert held.checked is not None  # the whole scope, over twenty turns
    service.stop()


def test_extended_hours_reach_only_the_symbols_that_have_them(tmp_path: Any) -> None:
    clock = [float(START + 60 * 7000 + 5)]
    service, bars = _service(tmp_path, clock, ["S000", "S001"])
    _watch(service, 0, RULES[1], extended=True)
    service._check()  # pyright: ignore[reportPrivateUsage]
    assert bars.extended == {"S000": True, "S001": False}
    service.stop()
