"""The engine against its golden model (ADR 0037, 0046): every bar of the equity, every trade, every
decision count, every order and fill (AG0, ADR 0086), on random signals, exits, sizing, costs
(commission, slippage, borrow), interest on idle cash (BT1), whole units, caps, session flags, both
decision modes and a last close that decides or not; and (AG1a, ADR 0088) every priced entry order
with each time in force, the break-even stop and the scale out."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis.synthetic import Scenario, synthetic_bars
from app.backtest.engine import AT_CLOSE, AT_OPEN, INSIDE, Entry, Fills, Market, Run, Settings, run
from app.backtest.market import cap_periods
from app.backtest.signals import Signals
from app.backtest.strategy import Exits, Fill, Level, OrderKind, Sizing, SizingKind
from app.indicators.catalog import get_spec
from app.models.bars import BarFrame, Interval
from app.models.calc import Calc
from tests.golden.backtest_model import golden_run

RTOL, ATOL = 1e-9, 1e-12

FILLS: st.SearchStrategy[Fill] = st.sampled_from(["next_open", "next_open", "open", "close"])
levels = st.one_of(
    st.none(),
    st.builds(Level, kind=st.just("percent"), value=st.floats(0.5, 15)),
    st.builds(Level, kind=st.just("atr"), value=st.floats(0.5, 5)),
)
ORDERS: list[OrderKind] = ["limit", "stop", "stop_limit", "limit_on_open", "limit_on_close"]


def entry_orders(draw: st.DrawFn, frame: BarFrame, atr: np.ndarray) -> Entry:
    """A priced entry order of any kind: its prices a small way from each close (so that some
    fill at the open, some inside a bar and some never), NaN while the ATR warms up."""
    kind = draw(st.sampled_from(ORDERS))
    away = draw(st.floats(0, 1.5)) * atr + draw(st.floats(0, 0.02)) * frame.close
    better = -1 if kind.startswith("limit") else 1  # a limit under a buy's close, a stop over
    long, short = frame.close + better * away, frame.close - better * away
    holes = np.random.default_rng(draw(st.integers(0, 2**31))).random((2, len(frame))) < 0.05
    long[holes[0]], short[holes[1]] = np.nan, np.nan  # a base with no value yet: no order
    beyond = draw(st.floats(0, 0.5)) * atr if kind == "stop_limit" else None
    life = draw(st.sampled_from(["day", "day", "bars", "gtc"]))
    return Entry(
        kind,
        long,
        short,
        None if beyond is None else long + beyond,
        None if beyond is None else short - beyond,
        bars=draw(st.integers(1, 6)) if life == "bars" else None,
        day=life == "day",
    )


@st.composite
def cases(draw: st.DrawFn) -> dict[str, object]:
    n = draw(st.integers(40, 260))
    frame = synthetic_bars(draw(st.sampled_from(list(Scenario))), draw(st.integers(0, 9999)), n)
    rng = np.random.default_rng(draw(st.integers(0, 2**31)))
    if draw(st.booleans()):  # intraday bars: sessions of a few bars (a day order's life)
        frame = frame.with_session(np.cumsum(rng.random(n) < 0.2))
    density = draw(st.floats(0.02, 0.3))
    sig = Signals(*(rng.random(n) < density for _ in range(4)))
    flags = draw(st.floats(0, 0.1))

    def per_bar(low: float, high: float) -> np.ndarray:  # with a gap of NaN before it is known
        values = rng.uniform(low, high, n)
        values[: draw(st.integers(0, n // 3))] = np.nan
        return values

    market = Market(
        frame=frame,
        atr=get_spec("atr").run(frame, {"length": draw(st.integers(1, 20))})["atr"],
        period=cap_periods(frame, Interval.D1, draw(st.sampled_from(["day", "week", "month"]))),
        session_end=rng.random(n) < flags,
        no_entry=rng.random(n) < flags,
        session_open=rng.random(n) < flags,
        bars_per_year=252.0,
        whole_units=draw(st.booleans()),
        vol=per_bar(0.05, 0.6),
        var_long=per_bar(0.005, 0.08),
        var_short=per_bar(0.005, 0.08),
        # Half a measured spread at each bar's open and close, up to 30 bps (A4b), or none.
        half_spread=draw(
            st.one_of(st.none(), st.just((rng.uniform(0, 0.003, n), rng.uniform(0, 0.003, n))))
        ),
    )
    kinds: list[SizingKind] = ["equity", "equity", "units", "money", "risk", "volatility"]
    kind = draw(st.sampled_from(kinds))
    value = {
        "equity": draw(st.floats(1, 100)),
        "units": draw(st.floats(0.5, 2_000)),
        "money": draw(st.floats(100, 2e6)),
        "risk": draw(st.floats(0.1, 10)),
        "volatility": draw(st.floats(2, 60)),
    }[kind]
    sizing = Sizing(kind=kind, value=value, var_cap=draw(st.one_of(st.none(), st.floats(0.2, 5))))
    target = draw(levels)
    scale = target is not None and draw(st.booleans())

    def valid_second(x: Level | None) -> bool:  # what the strategy model accepts
        assert target is not None
        return x is not None and (x.kind != target.kind or x.value > target.value)

    exits = Exits(
        on_opposite=draw(st.booleans()),
        stop=draw(levels),
        target=target,
        trailing=draw(levels),
        time_stop_bars=draw(st.one_of(st.none(), st.integers(1, 30))),
        break_even=draw(levels),
        # A second target of the other kind may lie nearer than the first: then no scale out.
        second_target=draw(levels.filter(valid_second)) if scale else None,
        first_share=draw(st.floats(1, 99)) if scale else None,
    )
    return {
        "market": market,
        "signals": sig,
        "exits": exits,
        "max_trades": draw(st.integers(1, 6)),
        "settings": Settings(
            capital=draw(st.floats(1_000, 1e6)),
            cost=draw(st.sampled_from([0.0, 0.0005, 0.003])),
            decide_after=draw(st.integers(1, 6)),
            reversal_window=draw(st.integers(1, 30)),
            per_unit=draw(st.sampled_from([0.0, 0.0, 0.01])),
            per_fill=draw(st.sampled_from([0.0, 0.0, 1.0, 20.0])),
            slippage=draw(st.sampled_from([0.0, 0.0, 0.0005, 0.002])),
            slippage_range=draw(st.sampled_from([0.0, 0.0, 0.05])),
            borrow=draw(st.sampled_from([0.0, 0.0, 0.03])),
            calc=Calc(
                risk_free_pct=draw(st.sampled_from([0.0, 2.0, 5.0])),
                cash_interest=draw(st.booleans()),  # BT1: paid, or a rate that only measures
            ),
        ),
        "start": draw(st.integers(0, 20)),
        "fills": Fills(draw(FILLS), draw(FILLS), draw(FILLS), draw(FILLS)),
        "hindsight": draw(st.booleans()),
        "sizing": sizing,
        "stops": draw(st.one_of(st.none(), st.just(per_bar(0.5, 12)))),  # a stop for each entry
        "decide_last": draw(st.booleans()),
        "entry": entry_orders(draw, frame, market.atr) if draw(st.booleans()) else None,
    }


def assert_same_run(got: Run, want: dict[str, Any]) -> None:
    """The engine's run is its golden model's: equity, trades, decisions, orders and fills."""
    np.testing.assert_allclose(got.equity, want["equity"], rtol=RTOL, atol=ATOL)
    assert got.in_market.tolist() == want["held"]
    assert got.open_at_end == want["open_at_end"]
    np.testing.assert_allclose(got.marked, want["marked"], rtol=RTOL, atol=ATOL)
    assert len(got.trades) == len(want["trades"])
    # A trade's pnl is the difference of two equities (cash at the exit less the equity before the
    # entry): its rounding is the equities' ULPs, not its own, so it is held to the equities'
    # absolute tolerance (the nightly search, 2026-12-18: 0.0047 off by 7.3e-12 on 3e4, FLAKES.md).
    pnl_atol = max(ATOL, RTOL * float(np.max(np.abs(want["equity"]))))
    for mine, theirs in zip(got.trades, want["trades"], strict=True):
        a = asdict(mine)
        for key, value in theirs.items():
            if isinstance(value, float):
                atol = pnl_atol if key == "pnl" else ATOL
                np.testing.assert_allclose(a[key], value, rtol=RTOL, atol=atol, err_msg=key)
            else:
                assert a[key] == value, key
    d, c = got.decisions, want["counts"]
    assert (d.skipped_by_cap, d.conflicts, d.conflict_long, d.conflict_short, d.conflict_none) == (
        c["skipped"],
        c["conflicts"],
        c["c_long"],
        c["c_short"],
        c["c_none"],
    )
    assert (d.opposite, d.reversed, d.closed, d.held) == (c["opp"], c["rev"], c["close"], c["hold"])
    assert d.unsized == c["unsized"]
    assert (d.expired, d.cancelled) == (c["expired"], c["cancelled"])
    assert [(o.index, o.action, o.side, o.reason) for o in got.orders] == want["orders"]
    for mine, (kind, price, limit) in zip(got.orders, want["priced"], strict=True):
        assert mine.kind == kind
        for a, b in ((mine.price, price), (mine.limit, limit)):
            assert (a is None) == (b is None)
            if a is not None:
                np.testing.assert_allclose(a, b, rtol=RTOL, atol=ATOL)
    where = {AT_OPEN: "open", AT_CLOSE: "close", INSIDE: "inside"}
    assert len(got.executions) == len(want["executions"])
    for mine, theirs in zip(got.executions, want["executions"], strict=True):
        assert (where[mine.at], mine.index, mine.side, mine.opening, mine.reason) == (
            theirs["at"],
            theirs["index"],
            theirs["side"],
            theirs["opening"],
            theirs["reason"],
        )
        np.testing.assert_allclose(mine.units, theirs["units"], rtol=RTOL, atol=ATOL)
        np.testing.assert_allclose(mine.price, theirs["price"], rtol=RTOL, atol=ATOL)


@settings(max_examples=400, deadline=None)
@given(case=cases())
def test_the_engine_equals_its_golden_model(case: dict[str, object]) -> None:
    assert_same_run(run(**case), golden_run(**case))  # type: ignore[arg-type]
