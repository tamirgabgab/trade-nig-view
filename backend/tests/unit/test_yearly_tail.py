"""A watcher's Historical Volatility and Rolling Sharpe on 1h bars are the chart's (ADR 0246, 0252):
their scale is the bars a year, measured on the bars read, so every way a check reads one takes a
year of them. Through a check of the alerts' service, against the value on the whole history."""

from __future__ import annotations

from typing import Any, cast

import numpy as np
import pytest

from app.analysis.expr_eval import Context
from app.analysis.machine import compiled
from app.analysis.machine_watch import rings, walk
from app.analysis.watch import WatchState
from app.data.alerts import AlertIn, AlertService
from app.data.bar_service import BarService, BarsResult
from app.data.trading_calendar import nyse_hours
from app.errors import ChartLabError
from app.indicators.catalog import get_spec
from app.indicators.registry import resolve_params
from app.models.bars import BarFrame, Interval
from app.models.machines import StateMachine
from app.models.settings import Notifications
from app.models.symbols import SymbolInfo
from app.storage.documents import DocumentStore

INFO = SymbolInfo(
    symbol="AAPL", display="AAPL", name="AAPL", type="stock", group="S", exchange="NMS",
    timezone="America/New_York",
)  # fmt: skip


def _sessions(minutes: int) -> BarFrame:
    """The NYSE's sessions of 2019 to 2023 (its half days and holidays) in bars of ``minutes``."""
    days, opens, closes = nyse_hours()
    first, last = (int(np.datetime64(d, "D").astype(int)) for d in ("2019-01-01", "2024-01-01"))
    own = (days >= first) & (days < last)
    time = np.concatenate(
        [
            np.arange(int(o), int(c), 60 * minutes)
            for o, c in zip(opens[own], closes[own], strict=True)
        ]
    )
    close = 100 * np.exp(np.cumsum(np.random.default_rng(5).normal(0, 0.004, len(time))))
    return BarFrame.from_columns(
        time=time, open=close, high=close * 1.002, low=close * 0.998, close=close,
        volume=np.ones(len(time)),
    )  # fmt: skip


FRAMES = {Interval.H1: _sessions(60), Interval("30m"): _sessions(30)}


class Bars:
    def resolve(self, _: str) -> SymbolInfo:
        return INFO

    def has_extended_hours(self, _: SymbolInfo) -> bool:
        return False

    def get_bars(self, _: str, interval: Interval, *, limit: int = 5000, **__: Any) -> BarsResult:
        return BarsResult(
            symbol=INFO, interval=interval, adjusted=True, source="fake", stale=False,
            frame=FRAMES[interval].take(slice(-limit, None)), has_more_before=False,
        )  # fmt: skip


class Exits:
    """The follow-ups, as far as a check asks them: whether the exit held on the last bar."""

    def __init__(self) -> None:
        self.held: list[bool] = []

    def exits(self, _id: str, _symbol: str, _times: Any, flags: Any, _known: int = 0) -> None:
        self.held.append(bool(flags["long"][-1]))

    def fired(self, *_: Any) -> None: ...

    def step(self, *_: Any) -> bool:
        return False

    def has_live(self) -> bool:
        return False


@pytest.mark.parametrize(
    "way",
    ["row", "longer interval", "formula", "longer formula", "expression", "machine", "exit"],
)
@pytest.mark.parametrize(
    ("indicator", "output", "text"),
    [("hv", "hv", "hv(length=21)"), ("rolling_sharpe", "sharpe", "rolling_sharpe(63)")],
)
def test_an_hourly_check_reads_the_value_of_the_whole_history(
    tmp_path: Any, indicator: str, output: str, text: str, way: str
) -> None:
    spec = get_spec(indicator)
    # A 30m bar reads the last whole hour: the session's last 1h bar is only half of one.
    longer = way.startswith("longer")
    at = -2 if longer else -1
    whole = float(spec.run(FRAMES[Interval.H1], dict(resolve_params(spec, {})))[output][at])
    low, high = sorted((whole * (1 - 1e-6), whole * (1 + 1e-6)))
    here = f"{text} > {low!r} and {text} < {high!r}"
    rule: dict[str, Any] = {"kind": "watcher", "interval": "1h", "filters": {}}
    plan: dict[str, Any] | None = None
    match way:
        case "row" | "longer interval" | "formula" | "longer formula":
            own: dict[str, Any] = {"id": indicator}
            if "formula" in way:  # the Expression indicator
                own, output = {"id": "expr", "params": {"expression": text}}, "value"
            if longer:
                own["interval"] = "1h"
            left = {"indicator": 0, "output": output}
            rows = [
                {"left": left, "op": "gt", "right": {"value": low}},
                {"left": left, "op": "lt", "right": {"value": high}},
            ]
            rule["filters"] = {"indicators": [own], "groups": [{"rows": rows}]}
            rule["interval"] = "30m" if longer else "1h"
        case "expression":
            rule["filters"] = {"groups": [{"rows": [{"left": {"expr": here}}]}]}
        case "machine":
            move = {"when": f"not ({here})", "to": "Idle"}
            states = [{"name": "Up", "ring": True, "moves": [move]}]
            rule["machine"] = {"start": [{"when": here, "to": "Up"}], "states": states}
        case _:
            rule["filters"] = {"groups": [{"rows": [{"left": {"expr": "close > 0"}}]}]}
            plan = {"exit": "expression", "exit_expr": here}
    follow = Exits()
    now = float(FRAMES[Interval.H1].time[-1] + 86_400)
    service = AlertService(
        DocumentStore(tmp_path / "app.db", "alerts", ChartLabError),
        cast(BarService, Bars()),
        None,
        clock=lambda: now,
        notifications=Notifications,
        follow=cast(Any, follow),
    )
    service._start = lambda: None  # pyright: ignore[reportPrivateUsage]
    body = {"symbol": "AAPL", "title": "W", "trigger": "every", "rule": rule, "follow_up": plan}
    service.create(AlertIn.model_validate(body))
    service._check()  # pyright: ignore[reportPrivateUsage]
    ((state,),) = [tuple(a.states.values()) for a in service.snapshot().alerts]
    if way == "exit":
        assert follow.held == [True]
    elif way == "machine":
        assert state.since is not None
        assert state.since < state.checked  # in Up on the last bar
    else:
        assert state.met


def test_a_ring_missed_in_a_long_break_is_still_told() -> None:
    """The longer tail is not a longer warm-up: a bar of it that was not checked yet can ring."""
    states = [{"name": "Up", "ring": True, "moves": [{"when": "close < 50", "to": "Idle"}]}]
    body = {"start": [{"when": "rose(close > 100) and hv(21) > 0", "to": "Up"}], "states": states}
    m: Any = compiled(StateMachine.model_validate(body), Interval.H1)
    close = np.where(np.arange(5500) < 1500, 90.0, 110.0)
    frame = BarFrame.from_columns(
        time=FRAMES[Interval.H1].time[-5500:], open=close, high=close, low=close, close=close,
        volume=close,
    )  # fmt: skip
    ctx = Context(frame, lambda i, p: get_spec(i).run(frame, resolve_params(get_spec(i), p)))
    track = walk(m, ctx, WatchState(checked=int(frame.time[1000])), whole=False)
    assert [track.steps[k].at for k in rings(m, track, 1001)] == [1500]
