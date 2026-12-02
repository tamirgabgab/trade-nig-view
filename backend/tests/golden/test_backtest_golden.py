"""The engine against its golden model (ADR 0037, 0046): every bar of the equity, every trade, every
decision count, every order and fill (AG0, ADR 0086), on random signals, exits, sizing, costs
(commission, slippage, borrow), whole units, caps, session flags, both decision modes and a last
close that decides or not."""

from __future__ import annotations

from dataclasses import asdict

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis.synthetic import Scenario, synthetic_bars
from app.backtest.engine import AT_CLOSE, AT_OPEN, INSIDE, Fills, Market, Settings, run
from app.backtest.market import cap_periods
from app.backtest.signals import Signals
from app.backtest.strategy import Exits, Fill, Level, Sizing, SizingKind
from app.indicators.catalog import get_spec
from app.models.bars import Interval
from tests.golden.backtest_model import golden_run

RTOL, ATOL = 1e-9, 1e-12

FILLS: st.SearchStrategy[Fill] = st.sampled_from(["next_open", "next_open", "open", "close"])
levels = st.one_of(
    st.none(),
    st.builds(Level, kind=st.just("percent"), value=st.floats(0.5, 15)),
    st.builds(Level, kind=st.just("atr"), value=st.floats(0.5, 5)),
)


@st.composite
def cases(draw: st.DrawFn) -> dict[str, object]:
    n = draw(st.integers(40, 260))
    frame = synthetic_bars(draw(st.sampled_from(list(Scenario))), draw(st.integers(0, 9999)), n)
    rng = np.random.default_rng(draw(st.integers(0, 2**31)))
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
    exits = Exits(
        on_opposite=draw(st.booleans()),
        stop=draw(levels),
        target=draw(levels),
        trailing=draw(levels),
        time_stop_bars=draw(st.one_of(st.none(), st.integers(1, 30))),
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
        ),
        "start": draw(st.integers(0, 20)),
        "fills": Fills(draw(FILLS), draw(FILLS), draw(FILLS), draw(FILLS)),
        "hindsight": draw(st.booleans()),
        "sizing": sizing,
        "stops": draw(st.one_of(st.none(), st.just(per_bar(0.5, 12)))),  # a stop for each entry
        "decide_last": draw(st.booleans()),
    }


@settings(max_examples=400, deadline=None)
@given(case=cases())
def test_the_engine_equals_its_golden_model(case: dict[str, object]) -> None:
    got = run(**case)  # type: ignore[arg-type]
    want = golden_run(**case)  # type: ignore[arg-type]
    np.testing.assert_allclose(got.equity, want["equity"], rtol=RTOL, atol=ATOL)
    assert got.in_market.tolist() == want["held"]
    assert got.open_at_end == want["open_at_end"]
    np.testing.assert_allclose(got.marked, want["marked"], rtol=RTOL, atol=ATOL)
    assert len(got.trades) == len(want["trades"])
    for mine, theirs in zip(got.trades, want["trades"], strict=True):
        a = asdict(mine)
        for key, value in theirs.items():
            if isinstance(value, float):
                np.testing.assert_allclose(a[key], value, rtol=RTOL, atol=ATOL, err_msg=key)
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
    assert [(o.index, o.action, o.side, o.reason) for o in got.orders] == want["orders"]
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
