"""A trend portfolio's paper account (BT4, ADR 0263), run one close after another: its events and
its equity are the walk's own, whatever the day it is asked on."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast

import numpy as np
import pytest

from app.agent.definition import AgentDefinition, digest
from app.agent.runner import AgentRun, run_agent
from app.backtest import trend_portfolio as tp
from app.backtest.engine import Settings
from app.backtest.market import close_times
from app.backtest.python_loader import PythonStrategies
from app.backtest.runs import TooFewBarsError
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadProfiles
from app.data.trading_calendar import nyse_hours
from app.models.bars import BarFrame, Interval
from app.models.calc import Calc
from tests.unit.test_trend_portfolio import info

DAY = 86_400
CALC = Calc(risk_free_pct=2, cash_interest=True)
N = 520
START = 400  # the bar of its first session


def _days() -> Any:
    days, _, _ = nyse_hours()
    at = int(np.searchsorted(days, (date(2022, 1, 3) - date(1970, 1, 1)).days))
    times = days[at : at + N] * DAY
    return times, close_times(times, Interval.D1, info("S0"))


TIMES, CLOSES = _days()


def _frames(seed: int = 3) -> dict[str, BarFrame]:
    rng = np.random.default_rng(seed)
    out: dict[str, BarFrame] = {}
    for k in range(4):
        sd = 0.004 * (k + 1)
        close = 50 * np.exp(np.cumsum(rng.normal(0.0004, sd, N)))
        opens = close * np.exp(rng.normal(0, sd / 3, N))
        high, low = np.maximum(opens, close) * 1.002, np.minimum(opens, close) * 0.998
        out[f"S{k}"] = BarFrame.from_columns(TIMES, opens, high, low, close, close, np.ones(N))
    return out


def _service(frames: dict[str, BarFrame]) -> BarService:
    def get_bars(symbol: str, interval: Any, **_: Any) -> Any:
        return SimpleNamespace(
            symbol=info(symbol), frame=frames[symbol], source="fixture", provisional_from=None
        )

    return cast(BarService, SimpleNamespace(resolve=info, get_bars=get_bars))


def _definition(lines: list[tuple[list[int], str]], start: int = START) -> AgentDefinition:
    first = date(1970, 1, 1) + timedelta(days=int(TIMES[start]) // DAY)
    return AgentDefinition.model_validate(
        {
            "profile": "position",
            "strategies": [],
            "trend": {
                "way": "average" if len(lines) > 1 else "fixed",
                "symbols": ["S0", "S1", "S2", "S3"],
                "lines": [{"times": t, "rhythm": r} for t, r in lines],
                "until": (first - timedelta(days=5)).isoformat(),
                "record": "trend-x",
            },
            "settings": {
                "capital": 50_000, "cost_pct": 0.05, "slippage_bps": 2,
                "calc": CALC.model_dump(),
            },
            "start": first.isoformat(),
            "mode": "forward",
            "account": {
                "capital": 180_000, "rate": 3.6, "rate_day": "2023-01-02", "portfolio": True
            },
        }
    )  # fmt: skip


def _run(
    definition: AgentDefinition,
    k: int,
    frames: dict[str, BarFrame] | None = None,
    paused: list[tuple[int, int]] | None = None,
) -> AgentRun:
    """The account at bar ``k``'s close."""
    return run_agent(
        definition, [], int(CLOSES[k]), True, _service(frames or _frames()),
        cast(PythonStrategies, None), cast(SpreadProfiles, None), paused or [],
    )  # fmt: skip


ONE = [([21, 63, 126], "month")]
SEVERAL = [([10, 63], "week"), ([10, 63], "month"), ([10, 63], "quarter")]


@pytest.mark.parametrize("lines", [ONE, SEVERAL])
def test_each_close_adds_to_the_last_ones_events_and_the_equity_is_the_walks(
    lines: list[tuple[list[int], str]],
) -> None:
    definition = _definition(lines)
    frames = _frames()
    a = tp.assets_of([(info(s), f) for s, f in frames.items()])
    costs = Settings(capital=50_000, cost=0.0005, slippage=0.0002, calc=CALC)
    points = [tp.Point(tuple(t), cast(tp.Rhythm, r)) for t, r in lines]
    half = replace(costs, capital=costs.capital / len(points))
    whole = tp.together([tp.walked(a, "search", [p], [p], [START], N, half) for p in points])
    held: list[Any] = []
    for k in range(START - 1, N):
        ran = _run(definition, k, frames)
        assert ran.events[: len(held)] == held
        assert all(e.known_at == CLOSES[k] for e in ran.events[len(held) :])
        held = ran.events
        equity = ran.account.equity
        if k >= START:
            np.testing.assert_allclose(equity[:-1], whole.equity[: k - START, 0], rtol=1e-9)
            assert ran.trend is not None
            if k < N - 1:  # nothing sold: the walk's own close
                held_share = sum(x.share for x in ran.trend.legs)
                assert ran.trend.worth == pytest.approx(whole.equity[k - START, 0], rel=1e-9)
                assert held_share == pytest.approx(whole.held[k - START, 0], rel=1e-9)
    np.testing.assert_allclose(_run(definition, N - 1).account.equity, whole.equity[:, 0])
    # Every order is filled at the next open (the last bar's wait), on the same assets or fewer.
    orders = {(e.bar_time, e.symbol) for e in held if e.kind == "order"}
    before = dict(zip(TIMES[1:].tolist(), TIMES[:-1].tolist(), strict=True))
    fills = {(before[cast(int, e.bar_time)], e.symbol) for e in held if e.kind == "fill"}
    assert fills == {o for o in orders if o[0] != TIMES[-1]}


def test_the_opening_purchases_are_known_before_the_first_session() -> None:
    definition = _definition(ONE)
    with pytest.raises(TooFewBarsError, match="first decision"):
        _run(definition, START - 2)
    ran = _run(definition, START - 1)
    assert {e.kind for e in ran.events} == {"order"}
    assert ran.account.equity.tolist() == [50_000]
    assert ran.trend is not None
    wanted = {x.info.symbol: x.target for x in ran.trend.legs}
    assert {e.symbol: cast(Any, e.detail)["to_pct"] / 100 for e in ran.events} == pytest.approx(
        {k: v for k, v in wanted.items() if v}
    )
    for e in ran.events:
        assert e.action == "buy"
        bar = _frames()[cast(str, e.symbol)].close[START - 1]
        assert e.units == pytest.approx(50_000 * cast(float, wanted[cast(str, e.symbol)]) / bar)
    # The next session fills them, each at its open with the slippage, and holds them since.
    after = _run(definition, START)
    fills = [e for e in after.events if e.kind == "fill"]
    assert {e.symbol for e in fills} == {e.symbol for e in ran.events}
    for e in fills:
        assert e.price == pytest.approx(_frames()[cast(str, e.symbol)].open[START] * 1.0002)
        assert cast(Any, e.detail)["from_pct"] == 0
    assert after.trend is not None
    assert {x.info.symbol: x.since for x in after.trend.legs if x.units} == {
        e.symbol: TIMES[START] for e in fills
    }


def test_a_paused_account_sells_and_never_buys_until_it_is_resumed() -> None:
    definition = _definition([([10, 21], "week")])
    paused = [(int(CLOSES[430]), int(CLOSES[460]))]
    ran = _run(definition, N - 1, paused=paused)
    free = _run(definition, N - 1)
    rows = [(e, int(np.searchsorted(TIMES, cast(int, e.bar_time)))) for e in ran.events]
    inside = [e for e, t in rows if (e.kind == "order" and 430 < t <= 460)]
    assert inside
    assert {e.action for e in inside} == {"sell"}
    fills = [e for e, t in rows if e.kind == "fill" and 431 < t <= 461]
    assert {e.action for e in fills} == {"sell"}
    assert any(e.action == "buy" for e, t in rows if e.kind == "order" and t > 460)
    # What was decided before the pause is the free account's.
    upto = CLOSES[431]
    assert [e for e in ran.events if cast(int, e.known_at) <= upto] == [
        e for e in free.events if cast(int, e.known_at) <= upto
    ]


def test_a_dividend_moves_prices_and_units_and_no_share() -> None:
    """A dividend at bar 450 rescales every bar before it: the same decisions, their shares to the
    arithmetic."""
    frames, factor = _frames(), np.where(np.arange(N) < 450, 0.97, 1.0)
    scaled = {
        s: f
        if s != "S1"
        else BarFrame.from_columns(
            f.time, f.open * factor, f.high * factor, f.low * factor, f.close * factor,
            f.close * factor, f.volume,
        )
        for s, f in frames.items()
    }  # fmt: skip
    # The drop itself is no longer a loss: the holder got the dividend. Up to it, nothing moves.
    before, after = (_run(_definition(ONE), 449, x) for x in (frames, scaled))
    assert len(before.events) == len(after.events)
    moved = 0
    for x, y in zip(before.events, after.events, strict=True):
        assert (x.kind, x.known_at, x.symbol, x.action) == (y.kind, y.known_at, y.symbol, y.action)
        assert x.detail == pytest.approx(y.detail, abs=1e-9)
        moved += x.units != pytest.approx(y.units, rel=1e-6)
    assert moved > 0
    np.testing.assert_allclose(before.account.equity, after.account.equity, rtol=1e-12)


def test_a_day_waits_for_every_asset() -> None:
    frames = _frames()
    frames["S2"] = frames["S2"].take(slice(0, 451))
    ran = _run(_definition(ONE), 451, frames)
    assert ran.trend is not None
    assert ran.trend.waits_for == ["S2"]
    assert ran.account.times[-1] == CLOSES[450]


def test_the_next_rebalance_is_the_calendars() -> None:
    ran = _run(_definition(SEVERAL), 430)
    assert ran.trend is not None
    today = datetime.fromtimestamp(int(TIMES[430]), UTC).date()
    friday = today + timedelta(days=(4 - today.weekday()) % 7 or 7)
    assert friday - timedelta(days=1) <= ran.trend.next <= friday  # a holiday: the day before


def test_a_definition_is_strategies_or_a_trend_and_hashes_as_before_it() -> None:
    good = _definition(ONE).model_dump(mode="json")
    for change, why in (
        ({"trend": None}, "one of the two"),
        ({"strategies": [{"strategy": "x", "symbols": ["S0"]}]}, "one of the two"),
        ({"account": None}, "is a live account"),
        ({"limits": {"max_positions": 3}}, "without risk limits"),
    ):
        with pytest.raises(ValueError, match=why):
            AgentDefinition.model_validate(good | change)
    old = {
        "profile": "position",
        "strategies": [{"strategy": "x", "symbols": ["S0"]}],
        "start": "2026-01-05",
        "mode": "forward",
    }
    # The hash of a definition from before BT4 (computed on the commit before it).
    assert digest(AgentDefinition.model_validate(old), []) == OLD_HASH


OLD_HASH = "7f48b1322dd6d6634946c055b37c92ec2371ab7d4fe458b78bba3309177ee7e5"
