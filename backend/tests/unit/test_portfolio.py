"""The portfolio of a strategy's runs on one capital (B5): hand vectors, and one symbol at full
weight reproducing its own run exactly (the golden property)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from app.analysis.synthetic import Scenario, synthetic_bars
from app.api.strategies import signals_of
from app.backtest.engine import Settings, Trade
from app.backtest.portfolio import Sleeve, combine, held_equally
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.python_loader import PythonStrategies
from app.backtest.runs import trade
from app.backtest.signals import IndicatorSource
from app.backtest.strategy import RulesStrategy
from app.data.resample import resample
from app.models.bars import Interval
from app.models.symbols import SymbolInfo

REPO = Path(__file__).resolve().parents[3]


def _trade(entry: int, exit_: int, side: int = 1) -> Trade:
    return Trade(
        side=side,
        entry_index=entry,
        entry_price=1.0,
        exit_index=exit_,
        exit_price=1.0,
        reason="exit",
        bars=exit_ - entry + 1,
        pnl=0.0,
        ret=0.0,
        r_multiple=None,
        mae=0.0,
        mfe=0.0,
    )


def _sleeve(times: list[int], equity: list[float], trades: list[Trade]) -> Sleeve:
    return Sleeve(np.array(times, dtype=np.int64), np.array(equity), trades)


def test_two_symbols_share_one_capital() -> None:
    # A enters at its bar 1 (time 1), holds through bar 2, leaves at the open of bar 3, +10 %.
    a = _sleeve([0, 1, 2, 3], [100, 100, 110, 110], [_trade(1, 3)])
    # B starts later, enters on its first bar (time 1) and leaves at the open of its next, -20 %.
    b = _sleeve([1, 2, 3, 4], [100, 80, 80, 80], [_trade(0, 1, side=-1)])
    c = combine([a, b], 100.0, lambda _i, _k: 0.5)
    assert c.times.tolist() == [0, 1, 2, 3, 4]
    # Time 1: each takes half of 100. Time 2: B is back with 40, A marks 55. Time 3: A is back.
    assert c.equity.tolist() == pytest.approx([100, 100, 95, 95, 95])
    assert c.in_market.tolist() == [False, True, True, False, False]
    assert [(t.side, t.entry_index, t.exit_index) for t in c.trades] == [(-1, 1, 2), (1, 1, 3)]
    assert [t.pnl for t in c.trades] == pytest.approx([-10, 5])
    assert [t.ret for t in c.trades] == pytest.approx([-0.2, 0.1])
    assert c.skipped.sum() == 0
    # E4: each sleeve's part, and the parts add up to the whole.
    assert c.added.tolist() == pytest.approx([5, -10])
    assert c.taken.tolist() == [1, 1]
    assert c.added.sum() == pytest.approx(c.equity[-1] - 100)
    # AG0: each holds half of its sleeve, from its entry's bar to its exit's.
    assert [x.tolist() for x in c.scale] == [[0, 0.5, 0.5, 0.5], [0.5, 0.5, 0, 0]]


def test_an_allocation_still_open_at_the_end_is_in_its_sleeve_s_part() -> None:
    held = _sleeve([0, 1, 2], [100, 100, 130], [_trade(1, 3)])  # never flat again
    done = _sleeve([0, 1, 2], [100, 90, 90], [_trade(0, 1)])
    c = combine([held, done], 100.0, lambda _i, _k: 0.25)
    assert len(c.trades) == 1  # the open one is not a trade yet
    assert c.taken.tolist() == [1, 1]
    assert c.added.tolist() == pytest.approx([25 * 0.3, -2.5])
    assert c.added.sum() == pytest.approx(c.equity[-1] - 100)


def test_no_leverage_an_entry_without_cash_is_skipped() -> None:
    sleeves = [_sleeve([0, 1, 2], [100, 100, 110], [_trade(1, 2)]) for _ in range(3)]
    c = combine(sleeves, 100.0, lambda _i, _k: 0.6)
    assert c.skipped.tolist() == [0, 0, 1]  # 60, then the 40 left, then nothing
    assert len(c.trades) == 2
    assert c.equity.tolist() == pytest.approx([100, 100, 110])  # 100 at work, never 120
    none = combine(sleeves, 100.0, lambda _i, _k: None)  # no size (no forecast yet)
    assert (none.skipped.sum(), none.trades, none.equity.tolist()) == (3, [], [100, 100, 100])


def test_an_entry_is_sized_on_the_equity_at_the_last_close() -> None:
    first = _sleeve([0, 1, 2, 3, 4], [100, 100, 120, 120, 120], [_trade(1, 2)])
    later = _sleeve([0, 1, 2, 3, 4], [100, 100, 100, 100, 110], [_trade(3, 4)])
    c = combine([first, later], 100.0, lambda _i, _k: 0.5)
    # 50 earns 20 %: 110; then half of 110 earns 10 %.
    assert c.equity.tolist() == pytest.approx([100, 100, 110, 110, 115.5])
    # The second takes 55 of a sleeve worth 100 before it: its fills at 0.55 of their units.
    assert c.scale[1].tolist() == pytest.approx([0, 0, 0, 0.55, 0.55])


def test_a_reversal_keeps_its_allocation() -> None:
    # Long from bar 1, reversed to short at the open of bar 3, out at the open of bar 5.
    s = _sleeve([0, 1, 2, 3, 4, 5], [100, 100, 110, 99, 90, 90], [_trade(1, 3), _trade(3, 5, -1)])
    c = combine([s], 100.0, lambda _i, _k: 0.5)
    assert len(c.trades) == 1  # one allocation, two trades
    assert c.trades[0].pnl == pytest.approx(50 * 0.9 - 50)
    assert c.equity.tolist() == pytest.approx([100, 100, 105, 99.5, 95, 95])


def test_buy_and_hold_in_equal_weight_holds_cash_before_a_symbol_starts() -> None:
    first = (np.array([0, 1, 2]), np.array([100.0, 110, 120]))
    later = (np.array([1, 2, 3]), np.array([100.0, 90, 80]))
    assert held_equally([first, later], 100.0).tolist() == pytest.approx(
        [(100 + 100) / 2, (110 + 100) / 2, (120 + 90) / 2, (120 + 80) / 2]
    )


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_one_symbol_at_full_weight_is_its_own_run(seed: int) -> None:
    info = SymbolInfo.model_validate(
        {
            "symbol": "RW",
            "display": "RW",
            "name": "RW",
            "type": "stock",
            "group": "G",
            "exchange": "NYSE",
        }
    )
    profile = PROFILES[ProfileId.POSITION]
    cross = {"indicator": 0, "output": "ma"}
    strategy = RulesStrategy.model_validate(
        {
            "profile": "position",
            "indicators": [{"id": "sma", "params": {"length": 15}}],
            "long": {
                "entry": [[{"left": {"price": "close"}, "op": "crosses_above", "right": cross}]]
            },
            "short": {
                "entry": [[{"left": {"price": "close"}, "op": "crosses_below", "right": cross}]]
            },
            "exits": {"stop": {"kind": "percent", "value": 4}},
        }
    )
    daily = synthetic_bars(Scenario.RANDOM_WALK, seed, 700)
    source = IndicatorSource(daily, Interval.D1, lambda iv: resample(daily, iv), (), info)
    signals = signals_of(strategy, source, PythonStrategies(REPO / "strategies"))
    settings = Settings(capital=1e5, cost=0.001, decide_after=5, reversal_window=20)
    start = 50
    run = trade(daily, Interval.D1, profile, info, signals, strategy, settings, start).result
    sleeve = Sleeve(
        daily.time[start:],
        run.equity,
        [
            replace(t, entry_index=t.entry_index - start, exit_index=t.exit_index - start)
            for t in run.trades
        ],
    )
    c = combine([sleeve], 1e5, lambda _i, _k: 1.0)
    assert len(run.trades) > 5
    np.testing.assert_allclose(c.equity, run.equity, rtol=1e-12)
    held = c.scale[0][c.scale[0] > 0]  # every episode holds the whole sleeve
    np.testing.assert_allclose(held, 1.0, rtol=1e-12)
    assert c.skipped.sum() == 0
    assert sum(t.pnl for t in c.trades) == pytest.approx(run.equity[-1] - 1e5)


def test_an_agents_longer_bar_is_sized_at_its_open_and_sold_at_the_end() -> None:
    """AG0: bars on the grid at their closes. B (short bars) gains 50 % and hands back 75 before A's
    one long bar closes; A's entry at its open is sized on the equity then (100: none closed yet,
    not 125). A is still open at the end: the account sells it at what its run would sell it for."""
    b = Sleeve(np.array([2, 5]), np.array([100.0, 150.0]), [_trade(0, 1)], opens=np.array([1, 4]))
    held = replace(_trade(0, 1), reason="end", exit_price=1.05)  # open past its last bar
    a = Sleeve(np.array([10]), np.array([110.0]), [held], opens=np.array([0]), sold=105.0)
    c = combine([b, a], 100.0, lambda _i, _k: 0.5)
    assert c.times.tolist() == [2, 5, 10]
    assert c.scale[1].tolist() == [0.5]  # 50 of 100, its run's equity before
    # 50 cash + 75 back from B, A's 50 marked at 55, then sold at 52.5.
    assert c.equity.tolist() == pytest.approx([100, 125, 127.5])
    assert c.in_market.tolist() == [True, False, False]
    assert [(t.entry_index, t.exit_index, t.reason) for t in c.trades] == [
        (0, 1, "exit"),
        (2, 2, "end"),
    ]
    assert c.added.tolist() == pytest.approx([25, 2.5])
    # Without its sale the account marks A at the end; without its opens A takes half of 125.
    marked = combine([b, replace(a, sold=None)], 100.0, lambda _i, _k: 0.5)
    assert (marked.equity[-1], marked.in_market[-1]) == (pytest.approx(130), True)
    late = combine([b, replace(a, opens=None)], 100.0, lambda _i, _k: 0.5)
    assert late.scale[1].tolist() == [0.625]
