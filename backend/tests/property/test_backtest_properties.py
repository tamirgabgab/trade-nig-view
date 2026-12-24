"""B1 properties of the engine: no lookahead, compounding, determinism, a strategy that never
trades (ADR 0037; with B3's sizing and costs, ADR 0046), on market and on priced entry orders
(AG1a, ADR 0088: the cases draw the order's kind and its time in force)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.backtest.cash import idle
from app.backtest.engine import Entry, Market, Run, Settings, run
from app.backtest.signals import Signals
from app.backtest.strategy import Sizing
from app.models.calc import Calc
from tests.golden.test_backtest_golden import cases


def _prefix(case: dict[str, object], k: int) -> dict[str, object]:
    m = case["market"]
    s = case["signals"]
    assert isinstance(m, Market)
    assert isinstance(s, Signals)
    cut = Market(
        frame=m.frame.take(slice(0, k)),
        atr=m.atr[:k],
        period=m.period[:k],
        session_end=m.session_end[:k],
        no_entry=m.no_entry[:k],
        session_open=m.session_open[:k],
        bars_per_year=m.bars_per_year,
        whole_units=m.whole_units,
        vol=None if m.vol is None else m.vol[:k],
        var_long=None if m.var_long is None else m.var_long[:k],
        var_short=None if m.var_short is None else m.var_short[:k],
        half_spread=None if m.half_spread is None else (m.half_spread[0][:k], m.half_spread[1][:k]),
    )
    sig = Signals(s.long_entry[:k], s.long_exit[:k], s.short_entry[:k], s.short_exit[:k])
    e = case["entry"]
    if isinstance(e, Entry):  # the prices of the orders made up to the cut (AG1a)
        e = replace(
            e,
            long=e.long[:k],
            short=e.short[:k],
            long_limit=None if e.long_limit is None else e.long_limit[:k],
            short_limit=None if e.short_limit is None else e.short_limit[:k],
        )
    return {**case, "market": cut, "signals": sig, "hindsight": False, "entry": e}


@settings(max_examples=150, deadline=None)
@given(case=cases(), cut=st.floats(0.3, 0.95))
def test_a_run_to_a_bar_is_the_prefix_of_the_full_run(case: dict[str, object], cut: float) -> None:
    """Bars after k change nothing before k (the last bar of a cut run closes what is open)."""
    full = run(**{**case, "hindsight": False})  # type: ignore[arg-type]
    m = case["market"]
    assert isinstance(m, Market)
    k = int(len(m.frame) * cut)
    start = int(case["start"])  # type: ignore[call-overload]
    if k <= start + 2:
        return
    part = run(**_prefix(case, k))  # type: ignore[arg-type]
    upto = k - 1 - start  # bars before the cut run's last bar
    np.testing.assert_array_equal(part.equity[:upto], full.equity[:upto])
    closed = [t for t in full.trades if t.exit_index < k - 1]
    assert part.trades[: len(closed)] == closed


@settings(max_examples=150, deadline=None)
@given(case=cases(), cut=st.floats(0.3, 0.95))
def test_a_run_deciding_its_last_close_is_the_full_run_to_there(
    case: dict[str, object], cut: float
) -> None:
    """AG0: a run to bar k that decides at its last close orders and fills as the full run did to
    k, marks k's close as the full run's equity there, and orders there what the full run did."""
    full = run(**{**case, "hindsight": False, "decide_last": False})  # type: ignore[arg-type]
    m = case["market"]
    assert isinstance(m, Market)
    k = int(len(m.frame) * cut)
    start = int(case["start"])  # type: ignore[call-overload]
    if k <= start + 2 or any(t.reason == "ruin" for t in full.trades):
        return
    part = run(**{**_prefix(case, k), "decide_last": True})  # type: ignore[arg-type]
    last = k - 1
    assert part.marked == full.equity[last - start]
    assert part.orders == [o for o in full.orders if o.index <= last]
    fills = [e for e in full.executions if e.index <= last]
    assert [e for e in part.executions if e.reason != "end"] == fills
    if not part.open_at_end:
        assert part.marked == part.equity[-1]


def _compounded(r: Run, capital: float) -> float:
    return capital * float(np.prod([1 + t.ret for t in r.trades]))


@settings(max_examples=150, deadline=None)
@given(case=cases())
def test_the_final_equity_compounds_the_trades(case: dict[str, object]) -> None:
    """All in or all out: the equity between trades is cash, so it is the product of the trades
    (a trade's return is on its traded value: the whole equity, in fractions of a unit, B3), with
    no interest on that cash (BT1)."""
    m, s = case["market"], case["settings"]
    assert isinstance(m, Market)
    assert isinstance(s, Settings)
    s = replace(s, calc=Calc())
    case = {**case, "sizing": Sizing(), "market": replace(m, whole_units=False), "settings": s}
    r = run(**case)  # type: ignore[arg-type]
    if any(t.reason == "ruin" for t in r.trades):
        return
    np.testing.assert_allclose(r.equity[-1], _compounded(r, s.capital), rtol=1e-9)
    again = run(**case)  # type: ignore[arg-type]
    np.testing.assert_array_equal(again.equity, r.equity)
    assert again.trades == r.trades


@settings(max_examples=30, deadline=None)
@given(case=cases())
def test_a_strategy_that_never_trades_keeps_its_cash(case: dict[str, object]) -> None:
    m = case["market"]
    assert isinstance(m, Market)
    n = len(m.frame)
    none = Signals(*(np.zeros(n, dtype=np.bool_) for _ in range(4)))
    r = run(**{**case, "signals": none})  # type: ignore[arg-type]
    s, start = case["settings"], case["start"]
    assert isinstance(s, Settings)
    assert isinstance(start, int)
    assert r.trades == []
    # And the interest on it (BT1), when it is paid: the rate over the time that passed.
    grown = idle(m.frame.time, start, s.calc)
    assert (grown is None) == (not s.calc.cash_interest or s.calc.risk_free_pct == 0)
    np.testing.assert_allclose(r.equity, s.capital * (1.0 if grown is None else grown), rtol=1e-12)
    assert not r.in_market.any()
