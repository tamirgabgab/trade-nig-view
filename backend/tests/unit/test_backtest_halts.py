"""E8: nothing fills during a trading halt (ADR 0078), every number computed by hand. The engine on
a hand-built ``BarFrame.halt``; a halt column that holds nothing changes nothing."""

from __future__ import annotations

import math
import random
from dataclasses import replace

import numpy as np
import pytest

from app.backtest.engine import Entry, Fills, Market, Settings, run
from app.backtest.strategy import Exits, Level, Sizing
from tests.unit.test_backtest_engine import flat, market, signals

NAN = math.nan
NO_COST = Settings(cost=0)
STOP_5 = Exits(stop=Level(kind="percent", value=5))


def halted(m: Market, **bars: tuple[float, float, float, float]) -> Market:
    """``m`` with ``BarFrame.halt``: ``b3=(frozen, held close, before, after)`` for bar 3."""
    column = np.zeros((len(m.frame), 4))
    column[:, 2:] = NAN
    for name, values in bars.items():
        column[int(name[1:])] = values
    return replace(m, frame=replace(m.frame, halt=column))


def test_an_order_waits_over_a_bar_wholly_in_a_halt_and_fills_at_the_next_open() -> None:
    m = halted(market([flat(10), flat(10), flat(10), flat(12), flat(12)]), b2=(1, 1, NAN, NAN))
    r = run(m, signals(5, long_entry=[1], long_exit=[3]), Exits(), 10, NO_COST)
    (t,) = r.trades
    assert (t.entry_index, t.entry_price, t.exit_index, t.exit_price) == (3, 12, 4, 12)
    assert r.decisions.halted == 1
    assert r.equity[2] == 100_000  # flat while it waited
    assert not r.in_market[2]


def test_a_stop_does_not_fire_in_a_halt_it_gaps_at_the_first_price_after() -> None:
    # Long at 100, stop 5 % below (95). Bar 2 lies wholly in a halt (its range is not traded);
    # bar 3 opens at 80, the first trade after it.
    rows = [flat(100), flat(100), (100, 100, 90, 90), (80, 82, 79, 81), flat(81)]
    m = halted(market(rows), b2=(1, 1, NAN, NAN))
    r = run(m, signals(5, long_entry=[0]), STOP_5, 10, NO_COST)
    (t,) = r.trades
    assert (t.entry_price, t.exit_index, t.exit_price, t.reason) == (100, 3, 80, "stop")
    assert r.decisions.halted == 0  # no order was pending: the stop gapped as at any open
    assert r.equity[2] == pytest.approx(100_000 * 0.90)  # marked at the halted close


@pytest.mark.parametrize(
    ("before", "after", "fill", "moved"),
    [
        (97.0, 89.0, 89.0, 1),  # jumped down over 95: the first price after the halt
        (94.0, 89.0, 95.0, 0),  # reached 95 before the halt, trading: the level
        (97.0, NAN, 95.0, 0),  # no price known after it: the level
        (90.0, 96.0, 95.0, 0),  # a jump up never stops a long
    ],
)
def test_a_long_stop_jumped_over_by_a_halt_inside_the_bar_fills_after_it(
    before: float, after: float, fill: float, moved: int
) -> None:
    rows = [flat(100), flat(100), (100, 101, 85, 88), flat(88)]
    m = halted(market(rows), b2=(0, 0, before, after))
    r = run(m, signals(4, long_entry=[0]), STOP_5, 10, NO_COST)
    (t,) = r.trades
    assert (t.exit_index, t.exit_price, t.reason) == (2, fill, "stop")
    assert r.decisions.halted == moved


def test_a_target_jumped_over_fills_at_the_better_first_price_after() -> None:
    target = Exits(target=Level(kind="percent", value=10))  # 110
    rows = [flat(100), flat(100), (100, 115, 99, 113), flat(113)]
    m = halted(market(rows), b2=(0, 0, 105, 112))
    r = run(m, signals(4, long_entry=[0]), target, 10, NO_COST)
    (t,) = r.trades
    assert (t.exit_price, t.reason, r.decisions.halted) == (112, "target", 1)


def test_a_short_stop_jumped_up_over_fills_after_the_halt() -> None:
    rows = [flat(100), flat(100), (100, 112, 99, 110), flat(110)]
    m = halted(market(rows), b2=(0, 0, 103, 108))
    r = run(m, signals(4, short_entry=[0]), STOP_5, 10, NO_COST)  # stop at 105
    (t,) = r.trades
    assert (t.side, t.exit_price, t.reason, r.decisions.halted) == (-1, 108, "stop", 1)


def test_a_session_that_ends_halted_closes_at_the_next_open() -> None:
    # The Day profile closes at bar 1's close, the session's end; it ended halted at 9 (its
    # close, the last price before the halt): the position closes at bar 2's open, 7.
    m = halted(
        market([flat(10), (10, 10, 9, 9), flat(7), flat(7)], session_end=[1]), b1=(0, 1, NAN, NAN)
    )
    r = run(m, signals(4, long_entry=[0]), Exits(on_opposite=False), 10, NO_COST)
    (t,) = r.trades
    assert (t.exit_index, t.exit_price, t.reason, r.decisions.halted) == (2, 7, "session", 1)


def test_a_calendar_fill_at_a_halted_close_moves_to_the_next_open() -> None:
    fills = Fills(long_entry="close", long_exit="close")
    m = halted(market([flat(10), flat(11), flat(12), flat(13)]), b1=(0, 1, NAN, NAN))
    r = run(m, signals(4, long_entry=[1], long_exit=[2]), Exits(), 10, NO_COST, fills=fills)
    (t,) = r.trades
    # Bought at bar 2's open (12), not bar 1's halted close; sold at bar 2's close (12).
    assert (t.entry_index, t.entry_price, t.exit_index, t.exit_price) == (2, 12, 2, 12)
    assert r.decisions.halted == 1


def test_an_order_decided_at_a_held_close_is_no_fill_a_halt_moved() -> None:
    # Bar 1 ends halted with no calendar rule: its next-open order fills at bar 2's open, as it
    # would without the halt.
    m = halted(market([flat(10), flat(10), flat(12), flat(12)]), b1=(0, 1, NAN, NAN))
    r = run(m, signals(4, long_entry=[1]), Exits(), 10, NO_COST)
    (t,) = r.trades
    assert (t.entry_index, t.entry_price, r.decisions.halted) == (2, 12, 0)


def test_an_order_decided_flat_at_a_held_close_opens_nothing_over_the_moved_entry() -> None:
    # Bar 1 ends halted: its close's long entry moves to bar 2's open; the next-open short
    # decided flat at that close does not open over it (half the equity each: both could).
    m = halted(market([flat(10), flat(10), flat(12), flat(12)]), b1=(0, 1, NAN, NAN))
    r = run(
        m,
        signals(4, long_entry=[1], short_entry=[1]),
        Exits(),
        10,
        NO_COST,
        fills=Fills(long_entry="close"),
        sizing=Sizing(kind="equity", value=50),
    )
    (t,) = r.trades
    assert (t.side, t.entry_index, t.entry_price, t.reason) == (1, 2, 12, "end")
    assert r.decisions.halted == 1
    assert r.equity[-1] == pytest.approx(100_000)  # bought at 12, marked at 12: nothing lost


def test_a_halt_column_that_holds_nothing_changes_nothing() -> None:
    rng = random.Random(3)
    price = 100.0
    rows: list[tuple[float, float, float, float]] = []
    for _ in range(300):
        o = price * (1 + rng.gauss(0, 0.01))
        c = o * (1 + rng.gauss(0, 0.02))
        rows.append((o, max(o, c) * 1.01, min(o, c) * 0.99, c))
        price = c
    m = market(rows, session_end=range(5, 300, 7))
    sig = signals(
        300,
        long_entry=rng.sample(range(300), 30),
        long_exit=rng.sample(range(300), 30),
        short_entry=rng.sample(range(300), 30),
    )
    exits = Exits(stop=Level(kind="percent", value=3), target=Level(kind="percent", value=4))
    plain = run(m, sig, exits, 10, Settings(cost=0.001))
    empty = run(halted(m), sig, exits, 10, Settings(cost=0.001))
    assert empty.trades == plain.trades
    np.testing.assert_array_equal(empty.equity, plain.equity)
    assert empty.decisions.halted == 0


def test_a_priced_entry_order_does_not_fill_in_a_halt() -> None:
    """AG1a: a buy stop at 105 waits over a bar wholly in a halt (its range of 104-108 is not
    traded); in the next bar a halt jumps the price over the stop, from 104 to 107: filled at
    107, the first price after it. A limit the same halt jumped keeps its own price."""
    rows = [flat(100), (104, 108, 104, 106), (103, 108, 103, 107.5), flat(107.5)]
    m = halted(market(rows), b1=(1, 1, NAN, NAN), b2=(0, 0, 104.0, 107.0))
    order = Entry("stop", np.full(4, 105.0), np.full(4, NAN), bars=5)
    r = run(m, signals(4, long_entry=[0]), Exits(), 10, NO_COST, entry=order)
    (t,) = r.trades
    assert (t.entry_index, t.entry_price) == (2, 107)
    assert r.decisions.halted == 1
    sell = Entry("limit", np.full(4, NAN), np.full(4, 105.0), bars=5)  # a short's limit above
    r = run(m, signals(4, short_entry=[0]), Exits(), 10, NO_COST, entry=sell)
    assert (r.trades[0].entry_index, r.trades[0].entry_price) == (2, 105)


def test_a_day_order_does_not_outlive_a_day_wholly_in_a_halt() -> None:
    """A day order is for the bar after its close. That bar is wholly in a halt: the order
    expires at the next bar that trades, though this one trades through its limit."""
    m = halted(market([flat(10), flat(10), (10, 10, 8, 9), flat(9)]), b1=(1, 1, NAN, NAN))
    order = Entry("limit", np.full(4, 9.0), np.full(4, NAN), day=True)
    r = run(m, signals(4, long_entry=[0]), Exits(), 10, NO_COST, entry=order)
    assert r.trades == []
    assert [(o.index, o.action, o.reason) for o in r.orders] == [
        (0, "open", ""),
        (2, "expire", "day"),
    ]
