"""AG1a (ADR 0088): directed bars for each rule of the priced entry orders, the break-even stop
and the scale out; every number computed by hand."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np
import pytest

from app.backtest.engine import (
    AT_CLOSE,
    AT_OPEN,
    INSIDE,
    AuctionFills,
    Entry,
    Order,
    Run,
    Settings,
    run,
)
from app.backtest.research import variants
from app.backtest.runs import entry_of
from app.backtest.signals import IndicatorSource, rule_signals
from app.backtest.strategy import (
    Exits,
    Level,
    OrderKind,
    PythonStrategy,
    RulesStrategy,
    Sizing,
    stable_json,
)
from app.models.bars import Interval
from tests.unit.test_backtest_engine import CAPITAL, flat, market, signals

FREE = Settings(cost=0.0)
#: Costs a limit must not pay: slippage by the price and by the range, and a measured spread.
COSTLY = Settings(cost=0.001, slippage=0.01, slippage_range=0.5)
UNITS = Sizing(kind="units", value=100)


def entry(
    n: int,
    kind: OrderKind,
    long: float = np.nan,
    short: float = np.nan,
    *,
    limit: tuple[float, float] | None = None,
    bars: int | None = None,
    day: bool = False,
) -> Entry:
    """The same order prices at every close."""
    limits = (None, None) if limit is None else (np.full(n, limit[0]), np.full(n, limit[1]))
    return Entry(kind, np.full(n, long), np.full(n, short), *limits, bars=bars, day=day)


def fills(r: Run) -> list[tuple[int, int, bool, float, str]]:
    return [(e.index, e.at, e.opening, e.price, e.reason) for e in r.executions]


def records(r: Run) -> list[tuple[int, str, int, str]]:
    return [(o.index, o.action, o.side, o.reason) for o in r.orders]


# --- limit -----------------------------------------------------------------------------------


def test_a_limit_fills_only_when_the_bar_trades_through_it() -> None:
    """Buy limit 9: a low of exactly 9 touches it and fills nothing; a low of 8.9 fills at 9."""
    m = market([flat(10), (10, 10.5, 9, 10), (10, 10.2, 8.9, 9.5), flat(9.5)])
    r = run(m, signals(4, long_entry=[0]), Exits(), 10, FREE, entry=entry(4, "limit", long=9))
    assert fills(r) == [(2, INSIDE, True, 9, ""), (3, AT_CLOSE, False, 9.5, "end")]
    assert r.in_market.tolist() == [False, False, True, True]


def test_a_limit_pays_the_commission_only() -> None:
    """With slippage and a measured spread set, the limit still fills at its price; the
    commission is paid on its traded value."""
    m = market([flat(10), (10, 10.2, 8.9, 9.5), flat(9.5)])
    m = replace(m, half_spread=(np.full(3, 0.002), np.full(3, 0.002)))
    r = run(
        m, signals(3, long_entry=[0]), Exits(), 10, COSTLY, entry=entry(3, "limit", 9), sizing=UNITS
    )
    assert r.executions[0].price == 9
    # 100 units at 9 cost 900 and 0.9 of commission; marked at the close 9.5.
    assert r.equity[1] == pytest.approx(CAPITAL - 900 - 0.9 + 950, rel=1e-12)


def test_a_bar_that_opens_beyond_a_limit_fills_at_its_open() -> None:
    """Buy limit 9, the next bar opens at 8.5: filled there, the better price."""
    m = market([flat(10), (8.5, 8.8, 8.4, 8.6), flat(8.6)])
    r = run(m, signals(3, long_entry=[0]), Exits(), 10, COSTLY, entry=entry(3, "limit", 9))
    assert fills(r)[0] == (1, AT_OPEN, True, 8.5, "")


def test_a_sell_limit_mirrors_the_buy() -> None:
    """Short limit 11: a high of 11 touches (nothing); 11.1 fills at 11; an open of 11.5 at it."""
    m = market([flat(10), (10, 11, 9.8, 10), (10, 11.1, 9.9, 10.5), flat(10.5)])
    r = run(m, signals(4, short_entry=[0]), Exits(), 10, FREE, entry=entry(4, "limit", short=11))
    assert fills(r)[0] == (2, INSIDE, True, 11, "")
    gap = market([flat(10), (11.5, 11.6, 11.4, 11.5), flat(11.5)])
    r = run(gap, signals(3, short_entry=[0]), Exits(), 10, FREE, entry=entry(3, "limit", short=11))
    assert fills(r)[0] == (1, AT_OPEN, True, 11.5, "")


# --- stop ------------------------------------------------------------------------------------


def test_a_stop_fills_at_its_level_inside_a_bar_with_the_slippage() -> None:
    """Buy stop 11: a high of exactly 11 triggers it (a trade at the stop). Slippage 1 % of the
    price and half the bar before's range (10.2 - 9.8 = 0.4): 11 * 1.01 + 0.5 * 0.4 = 11.31."""
    m = market([(10, 10.2, 9.8, 10), (10, 11, 9.9, 10.8), flat(10.8)])
    r = run(m, signals(3, long_entry=[0]), Exits(), 10, COSTLY, entry=entry(3, "stop", long=11))
    assert fills(r)[0] == (1, INSIDE, True, pytest.approx(11.31, rel=1e-12), "")


def test_a_gap_through_a_stop_fills_at_the_open() -> None:
    """Buy stop 11, the bar opens at 11.5: the worse of the level and the open, as a market
    order (its slippage: 11.5 * 1.01 + 0.5 * 0)."""
    m = market([flat(10), (11.5, 11.8, 11.4, 11.6), flat(11.6)])
    r = run(m, signals(3, long_entry=[0]), Exits(), 10, COSTLY, entry=entry(3, "stop", long=11))
    assert fills(r)[0] == (1, AT_OPEN, True, pytest.approx(11.615, rel=1e-12), "")


def test_a_stop_inside_a_bar_pays_the_wider_half_spread() -> None:
    """When inside the bar the stop was hit is not known: the wider of the bar's two ends."""
    m = market([flat(10), (10, 11, 9.9, 10.8), flat(10.8)])
    m = replace(m, half_spread=(np.full(3, 0.001), np.full(3, 0.003)))
    r = run(m, signals(3, long_entry=[0]), Exits(), 10, FREE, entry=entry(3, "stop", long=11))
    assert r.executions[0].price == pytest.approx(11 * 1.003, rel=1e-12)


def test_a_sell_stop_mirrors_the_buy() -> None:
    m = market([flat(10), (10, 10.1, 9, 9.2), flat(9.2)])
    r = run(m, signals(3, short_entry=[0]), Exits(), 10, FREE, entry=entry(3, "stop", short=9))
    assert fills(r)[0] == (1, INSIDE, True, 9, "")


# --- stop-limit ------------------------------------------------------------------------------


def test_a_stop_limit_fills_at_its_trigger_within_the_limit() -> None:
    """Stop 11, limit 11.2: triggered inside the bar, without slippage it fills at 11."""
    m = market([flat(10), (10, 11.5, 9.9, 11.4), flat(11.4)])
    order = entry(3, "stop_limit", long=11, limit=(11.2, np.nan))
    r = run(m, signals(3, long_entry=[0]), Exits(), 10, FREE, entry=order)
    assert fills(r)[0] == (1, INSIDE, True, 11, "")


def test_a_gap_beyond_a_stop_limit_rests_it_as_a_limit() -> None:
    """Stop 11, limit 11.2, the bar opens at 11.5 and never comes back under 11.2: no fill in it.
    The next bar trades down through 11.2: filled there, as a limit (no slippage)."""
    m = market([flat(10), (11.5, 11.8, 11.3, 11.6), (11.6, 11.7, 11.1, 11.4), flat(11.4)])
    order = entry(4, "stop_limit", long=11, limit=(11.2, np.nan), bars=5)
    r = run(m, signals(4, long_entry=[0]), Exits(), 10, COSTLY, entry=order)
    assert fills(r)[0] == (2, INSIDE, True, 11.2, "")


def test_a_gap_beyond_a_stop_limit_fills_in_its_bar_when_the_low_crosses_the_limit() -> None:
    """After a trigger at the open every later price is after it: a low under the limit crosses
    it, so the order fills at the limit in that bar."""
    m = market([flat(10), (11.5, 11.8, 11.0, 11.6), flat(11.6)])
    order = entry(3, "stop_limit", long=11, limit=(11.2, np.nan))
    r = run(m, signals(3, long_entry=[0]), Exits(), 10, FREE, entry=order)
    assert fills(r)[0] == (1, INSIDE, True, 11.2, "")


def test_a_stop_limit_slipped_past_its_limit_inside_a_bar_needs_the_close_under_it() -> None:
    """Stop 11, limit 11.05, slippage 1 %: the trigger's price 11.11 is past the limit, so the
    order rests at 11.05. The low came before or after the trigger (not known): only a close
    under the limit shows the price crossed it afterwards."""
    slip = Settings(cost=0.0, slippage=0.01)
    order = entry(3, "stop_limit", long=11, limit=(11.05, np.nan), bars=5)
    above = market([flat(10), (10, 11.5, 9.9, 11.4), flat(11.4)])  # closes above the limit
    r = run(above, signals(3, long_entry=[0]), Exits(), 10, slip, entry=order)
    assert r.executions == []
    under = market([flat(10), (10, 11.5, 9.9, 11.0), flat(11.0)])  # closes under it
    r = run(under, signals(3, long_entry=[0]), Exits(), 10, slip, entry=order)
    assert fills(r)[0] == (1, INSIDE, True, 11.05, "")


# --- limit-on-open, limit-on-close -----------------------------------------------------------


def test_a_limit_on_open_fills_at_the_open_at_its_limit_or_better_else_expires() -> None:
    m = market([flat(10), (9.8, 10.2, 9.7, 10), flat(10)])
    r = run(
        m, signals(3, long_entry=[0]), Exits(), 10, COSTLY, entry=entry(3, "limit_on_open", 9.8)
    )
    assert fills(r)[0] == (1, AT_OPEN, True, 9.8, "")  # at the limit: an auction's one price
    r = run(m, signals(3, long_entry=[0]), Exits(), 10, FREE, entry=entry(3, "limit_on_open", 9.7))
    assert r.executions == []  # the low of 9.7 came after the open: not its auction
    assert records(r) == [(0, "open", 1, ""), (1, "expire", 1, "unfilled")]
    assert (r.decisions.expired, r.decisions.cancelled) == (1, 0)


def test_a_limit_on_close_fills_at_the_close_and_counts_from_the_next_bar() -> None:
    """Filled at bar 1's close: the time stop of one bar counts bar 2 (a close entry)."""
    m = market([flat(10), (10.5, 10.6, 9.7, 9.9), flat(10.2), flat(10.4)])
    r = run(
        m,
        signals(4, long_entry=[0]),
        Exits(time_stop_bars=1),
        10,
        FREE,
        entry=entry(4, "limit_on_close", 9.9),
    )
    assert fills(r) == [(1, AT_CLOSE, True, 9.9, ""), (3, AT_OPEN, False, 10.4, "time")]
    missed = run(
        m, signals(4, long_entry=[0]), Exits(), 10, FREE, entry=entry(4, "limit_on_close", 9.8)
    )
    assert records(missed) == [(0, "open", 1, ""), (1, "expire", 1, "unfilled")]


def test_an_auction_order_takes_the_official_price_and_counts_a_missing_one() -> None:
    """With the auction fills (E7) the limit is held against the official open, 9.75 here (the
    bar's own first trade was 9.9); where no auction is stored the bar's open, counted."""
    m = market([flat(10), (9.9, 10.2, 9.7, 10), flat(10)])
    opens, closes = m.frame.open.copy(), m.frame.close.copy()
    opens[1] = 9.75
    stored, missing = np.array([False, True, False]), np.zeros(3, dtype=np.int64)
    official = AuctionFills(opens, closes, (stored, stored), (missing, missing))
    order = entry(3, "limit_on_open", 9.8)
    auctions = replace(FREE, auction_fills=True)
    r = run(
        replace(m, auction=official), signals(3, long_entry=[0]), Exits(), 10, auctions, entry=order
    )
    assert fills(r)[0] == (1, AT_OPEN, True, 9.75, "")
    assert r.decisions.fell_back == {}
    never, late = np.zeros(3, dtype=np.bool_), np.full(3, 3)
    none = AuctionFills(m.frame.open, closes, (never, never), (late, late))
    r = run(
        replace(m, auction=none),
        signals(3, long_entry=[0]),
        Exits(),
        10,
        auctions,
        entry=entry(3, "limit_on_open", 9.9),
    )
    assert fills(r)[0] == (1, AT_OPEN, True, 9.9, "")
    assert r.decisions.fell_back["not_downloaded"] >= 1


# --- exits in the bar an order fills inside --------------------------------------------------

BRACKET = Exits(stop=Level(kind="percent", value=5), target=Level(kind="percent", value=5))


def test_a_limit_filled_inside_a_bar_is_stopped_in_it_when_the_low_reaches_the_stop() -> None:
    """Buy limit 10 with a 5 % bracket (stop 9.5, target 10.5). The bar falls to 9.4: the price
    passed 10 on its way, so the stop was hit after the entry. The high of 10.6 came before."""
    m = market([flat(10.2), (10.4, 10.6, 9.4, 10.55), flat(10.55)])
    r = run(m, signals(3, long_entry=[0]), BRACKET, 10, FREE, entry=entry(3, "limit", 10))
    assert fills(r) == [(1, INSIDE, True, 10, ""), (1, INSIDE, False, 9.5, "stop")]


def test_a_limit_filled_inside_a_bar_takes_its_target_only_on_the_close() -> None:
    """The high of 10.6 may have come before the fill at 10: no target on it. A close of 10.55
    is after the fill and beyond the target: taken at 10.5."""
    order = entry(3, "limit", 10)
    high_first = market([flat(10.2), (10.4, 10.6, 9.9, 10.3), flat(10.3)])
    r = run(high_first, signals(3, long_entry=[0]), BRACKET, 10, FREE, entry=order)
    assert fills(r) == [(1, INSIDE, True, 10, ""), (2, AT_CLOSE, False, 10.3, "end")]
    closes_beyond = market([flat(10.2), (10.4, 10.6, 9.9, 10.55), flat(10.55)])
    r = run(closes_beyond, signals(3, long_entry=[0]), BRACKET, 10, FREE, entry=order)
    assert fills(r) == [(1, INSIDE, True, 10, ""), (1, INSIDE, False, 10.5, "target")]


def test_a_stop_entry_inside_a_bar_takes_its_target_on_the_high_and_the_stop_first() -> None:
    """Buy stop 10 with the same bracket. The price was rising to 10, so the high of 10.6 came
    after the entry: the target fills. When the low also reaches the stop (9.5), which of the
    two came first is not known: the stop."""
    order = entry(3, "stop", long=10)
    rises = market([flat(9.8), (9.8, 10.6, 9.7, 10.2), flat(10.2)])
    r = run(rises, signals(3, long_entry=[0]), BRACKET, 10, FREE, entry=order)
    assert fills(r) == [(1, INSIDE, True, 10, ""), (1, INSIDE, False, 10.5, "target")]
    both = market([flat(9.8), (9.8, 10.6, 9.4, 10.2), flat(10.2)])
    r = run(both, signals(3, long_entry=[0]), BRACKET, 10, FREE, entry=order)
    assert fills(r) == [(1, INSIDE, True, 10, ""), (1, INSIDE, False, 9.5, "stop")]


def test_an_order_filled_at_the_open_has_the_whole_bar_after_it() -> None:
    """A limit filled at the open (a gap) is held for the whole bar: its high is a target."""
    m = market([flat(10.2), (9.9, 10.5, 9.8, 10), flat(10)])
    r = run(m, signals(3, long_entry=[0]), BRACKET, 10, FREE, entry=entry(3, "limit", 10))
    target = 9.9 * 1.05
    assert fills(r) == [
        (1, AT_OPEN, True, 9.9, ""),
        (1, INSIDE, False, pytest.approx(target, rel=1e-12), "target"),
    ]


def test_a_trailing_stop_reads_the_close_of_the_bar_a_limit_filled_inside() -> None:
    """Trailing 5 %: after a limit at 10 filled inside a bar whose high was 11 (before the fill,
    for all we know) and close 10.2, the level is 10.2 - 0.5 = 9.7, not 11 - 0.5."""
    m = market([flat(10.2), (10.4, 11, 9.9, 10.2), (10.2, 10.3, 9.8, 10), flat(10)])
    trail = Exits(trailing=Level(kind="percent", value=5))
    r = run(m, signals(4, long_entry=[0]), trail, 10, FREE, entry=entry(4, "limit", 10))
    assert [e.reason for e in r.executions] == ["", "end"]  # 9.8 did not reach 9.7


# --- time in force, cancels, replacement -----------------------------------------------------


def test_an_order_expires_after_its_bars_and_is_counted() -> None:
    """Made at bar 0's close for 2 bars: it rests in bars 1 and 2 and expires at bar 2's close;
    bar 3 would have filled it."""
    m = market([flat(10), flat(10), flat(10), (10, 10, 8, 9), flat(9)])
    r = run(m, signals(5, long_entry=[0]), Exits(), 10, FREE, entry=entry(5, "limit", 9, bars=2))
    assert r.trades == []
    assert records(r) == [(0, "open", 1, ""), (2, "expire", 1, "bars")]
    assert r.orders[1] == Order(2, "expire", 1, "bars", "limit", 9.0, None)
    assert r.decisions.expired == 1


def test_a_day_order_lives_one_daily_bar() -> None:
    m = market([flat(10), flat(10), (10, 10, 8, 9), flat(9)])
    r = run(m, signals(4, long_entry=[0]), Exits(), 10, FREE, entry=entry(4, "limit", 9, day=True))
    assert records(r) == [(0, "open", 1, ""), (1, "expire", 1, "day")]


def test_a_day_order_on_intraday_bars_ends_with_its_session() -> None:
    """Sessions 0, 0, 0, 1, 1: made at bar 0's close, it rests in bars 1 and 2 and expires at
    bar 3, the next session's first bar (which would have filled it)."""
    m = market([flat(10), flat(10), flat(10), (10, 10, 8, 9), flat(9)])
    m = replace(m, frame=m.frame.with_session(np.array([0, 0, 0, 1, 1])))
    r = run(m, signals(5, long_entry=[0]), Exits(), 10, FREE, entry=entry(5, "limit", 9, day=True))
    assert r.trades == []
    assert records(r) == [(0, "open", 1, ""), (3, "expire", 1, "day")]


def test_a_new_entry_of_its_side_replaces_the_order_at_the_new_price() -> None:
    """The limit is 1 under each close: 9 after bar 0, 11 after bar 2 (close 12). Bar 3 trades
    down to 10.5: through the new limit of 11, never near the old one."""
    m = market([flat(10), flat(10), flat(12), (12, 12, 10.5, 11.5), flat(11.5)])
    order = Entry("limit", m.frame.close - 1, m.frame.close + 1)
    r = run(m, signals(5, long_entry=[0, 2]), Exits(), 10, FREE, entry=order)
    assert records(r) == [(0, "open", 1, ""), (2, "open", 1, "replace")]
    assert [o.price for o in r.orders] == [9, 11]
    assert fills(r)[0] == (3, INSIDE, True, 11, "")
    assert (r.decisions.expired, r.decisions.cancelled) == (0, 0)


def test_the_same_order_again_only_starts_its_time_again() -> None:
    """A second signal at the same price is the same order: nothing new is recorded, and its two
    bars count from the second signal (it expires at bar 4, not bar 2)."""
    m = market([flat(10)] * 6)
    order = entry(6, "limit", 9, bars=2)
    r = run(m, signals(6, long_entry=[0, 2]), Exits(), 10, FREE, entry=order)
    assert records(r) == [(0, "open", 1, ""), (4, "expire", 1, "bars")]


def test_the_other_sides_entry_cancels_the_order_and_places_its_own() -> None:
    m = market([flat(10)] * 4)
    order = entry(4, "limit", long=9, short=11)
    r = run(m, signals(4, long_entry=[0], short_entry=[1]), Exits(), 10, FREE, entry=order)
    assert records(r) == [(0, "open", 1, ""), (1, "cancel", 1, "opposite"), (1, "open", -1, "")]
    assert r.decisions.cancelled == 1
    assert r.waiting == Order(1, "open", -1, "", "limit", 11.0, None)


def test_the_sides_own_exit_signal_cancels_the_order() -> None:
    m = market([flat(10)] * 4)
    r = run(
        m, signals(4, long_entry=[0], long_exit=[2]), Exits(), 10, FREE, entry=entry(4, "limit", 9)
    )
    assert records(r) == [(0, "open", 1, ""), (2, "cancel", 1, "exit")]
    assert r.waiting is None


def test_the_day_profiles_last_minutes_and_a_new_session_cancel_the_order() -> None:
    late = market([flat(10)] * 4, no_entry=[2])
    r = run(late, signals(4, long_entry=[0]), Exits(), 10, FREE, entry=entry(4, "limit", 9))
    assert records(r) == [(0, "open", 1, ""), (2, "cancel", 1, "session")]
    opened = market([flat(10)] * 4, session_open=[2])
    r = run(opened, signals(4, long_entry=[0]), Exits(), 10, FREE, entry=entry(4, "limit", 9))
    assert records(r) == [(0, "open", 1, ""), (2, "cancel", 1, "session")]


def test_an_order_without_a_price_is_not_made_and_is_counted() -> None:
    m = market([flat(10)] * 3)
    r = run(m, signals(3, long_entry=[0]), Exits(), 10, FREE, entry=entry(3, "limit"))
    assert (r.orders, r.decisions.unsized) == ([], 1)


def test_the_trade_cap_refuses_a_resting_orders_fill() -> None:
    """One trade a period: the second order trades through its limit in the same period and is
    refused there, counted; the order is over, and recorded so (nothing is left waiting)."""
    m = market(
        [flat(10), (10, 10, 8.9, 9.5), flat(9.5), flat(9.5), (9.5, 9.5, 8.5, 9), flat(9)],
    )
    sig = signals(6, long_entry=[0, 3], long_exit=[1])
    r = run(m, sig, Exits(), 1, FREE, entry=entry(6, "limit", 9, bars=3))
    assert len(r.trades) == 1
    assert r.decisions.skipped_by_cap == 1
    assert records(r)[-1] == (4, "cancel", 1, "refused")
    assert (r.decisions.cancelled, r.waiting) == (0, None)  # counted once, with the cap


def test_a_reversal_closes_at_the_next_open_and_its_entry_rests() -> None:
    """Long from a limit at 9; a short entry reverses it: the close fills at the next open, the
    short's limit of 11 waits for a bar that trades up through it."""
    m = market(
        [
            flat(10),
            (10, 10, 8.9, 9.5),
            flat(9.5),
            (9.6, 9.7, 9.5, 9.6),
            (9.6, 11.2, 9.6, 11),
            flat(11),
        ]
    )
    sig = signals(6, long_entry=[0], short_entry=[2])
    order = entry(6, "limit", long=9, short=11, bars=5)
    r = run(m, sig, Exits(), 10, FREE, entry=order)
    assert fills(r) == [
        (1, INSIDE, True, 9, ""),
        (3, AT_OPEN, False, 9.6, "opposite"),
        (4, INSIDE, True, 11, ""),
        (5, AT_CLOSE, False, 11, "end"),
    ]
    assert r.orders[1] == Order(2, "reverse", -1, "opposite", "limit", 11.0, None)


def test_the_order_still_resting_after_the_last_bar_is_the_runs_waiting_one() -> None:
    m = market([flat(10)] * 3)
    r = run(
        m,
        signals(3, long_entry=[1]),
        Exits(),
        10,
        FREE,
        entry=entry(3, "stop", long=11, bars=4),
        decide_last=True,
    )
    assert r.waiting == Order(1, "open", 1, "", "stop", 11.0, None)
    market_order = run(m, signals(3, long_entry=[2]), Exits(), 10, FREE, decide_last=True)
    assert market_order.waiting == Order(2, "open", 1, "")


# --- break-even ------------------------------------------------------------------------------


def test_a_break_even_stop_moves_to_the_entry_from_the_next_bar() -> None:
    """In at 10 with a 10 % stop (9) and a 5 % break-even gain (10.5). Bar 2 reaches 10.6 and
    falls to 9.9 in the same bar: the stop is still 9 there. From bar 3 it is 10: hit at 9.95."""
    m = market([flat(10), flat(10), (10, 10.6, 9.9, 10.2), (10.2, 10.3, 9.95, 10.1), flat(10.1)])
    exits = Exits(stop=Level(kind="percent", value=10), break_even=Level(kind="percent", value=5))
    r = run(m, signals(5, long_entry=[0]), exits, 10, FREE)
    (t,) = r.trades
    assert (t.exit_index, t.exit_price, t.reason, t.ret) == (3, 10, "break_even", 0)
    assert t.r_multiple == 0  # R is still measured by the first stop's distance


def test_a_break_even_stop_needs_no_stop_before_it() -> None:
    m = market([flat(10), flat(10), (10, 10.6, 10, 10.5), (10.5, 10.5, 9.5, 9.6), flat(9.6)])
    even = Exits(break_even=Level(kind="percent", value=5))
    r = run(m, signals(5, long_entry=[0]), even, 10, FREE)
    assert (r.trades[0].exit_price, r.trades[0].reason) == (10, "break_even")


def test_a_gap_under_a_break_even_stop_fills_at_the_open() -> None:
    m = market([flat(10), flat(10), (10, 10.6, 10, 10.5), (9.7, 9.8, 9.5, 9.6), flat(9.6)])
    even = Exits(break_even=Level(kind="percent", value=5))
    r = run(m, signals(5, long_entry=[0]), even, 10, FREE)
    assert (r.trades[0].exit_price, r.trades[0].reason) == (9.7, "break_even")


# --- scale out -------------------------------------------------------------------------------

SCALE = Exits(
    target=Level(kind="percent", value=10),
    second_target=Level(kind="percent", value=20),
    first_share=40,
)


def test_a_scale_out_closes_its_share_at_the_first_target_and_the_rest_at_the_second() -> None:
    """100 units at 10; 40 leave at 11 and 60 at 12: one trade, at the average 11.6."""
    m = market([flat(10), flat(10), (10, 11.2, 10, 11), (11, 12.5, 11, 12.2), flat(12.2)])
    costs = Settings(cost=0.001)
    r = run(m, signals(5, long_entry=[0]), SCALE, 10, costs, sizing=UNITS)
    assert [(e.index, e.at, e.opening, e.units, e.price, e.reason) for e in r.executions] == [
        (1, AT_OPEN, True, 100, 10, ""),
        (2, INSIDE, False, 40, 11, "target"),
        (3, INSIDE, False, 60, 12, "target"),
    ]
    (t,) = r.trades
    pnl = 40 * 11 + 60 * 12 - 1000 - 0.001 * (1000 + 440 + 720)
    assert (t.entry_index, t.exit_index, t.reason, t.bars) == (1, 3, "target", 3)
    assert t.exit_price == pytest.approx(11.6, rel=1e-12)
    assert t.pnl == pytest.approx(pnl, rel=1e-12)
    assert t.ret == pytest.approx(pnl / 1000, rel=1e-12)
    # After the first target 60 units are held: marked at bar 2's close of 11.
    assert r.equity[2] == pytest.approx(CAPITAL - 1000 - 1 + 440 - 0.44 + 60 * 11, rel=1e-12)


def test_both_targets_in_one_bar_fill_in_it_and_a_gap_fills_both_at_the_open() -> None:
    inside = market([flat(10), flat(10), (10, 12.5, 10, 12.2), flat(12.2)])
    r = run(inside, signals(4, long_entry=[0]), SCALE, 10, FREE, sizing=UNITS)
    assert fills(r)[1:] == [(2, INSIDE, False, 11, "target"), (2, INSIDE, False, 12, "target")]
    gap = market([flat(10), flat(10), (12.4, 12.5, 12.3, 12.4), flat(12.4)])
    r = run(gap, signals(4, long_entry=[0]), SCALE, 10, FREE, sizing=UNITS)
    assert fills(r)[1:] == [
        (2, AT_OPEN, False, 12.4, "target"),
        (2, AT_OPEN, False, 12.4, "target"),
    ]
    assert r.trades[0].exit_price == pytest.approx(12.4, rel=1e-12)


def test_the_stop_takes_what_the_first_target_left() -> None:
    """40 units out at 11, then the 10 % stop (9) takes the other 60: one trade, reason stop."""
    m = market([flat(10), flat(10), (10, 11.2, 10, 11), (11, 11, 8.9, 9), flat(9)])
    exits = SCALE.model_copy(update={"stop": Level(kind="percent", value=10)})
    r = run(m, signals(5, long_entry=[0]), exits, 10, FREE, sizing=UNITS)
    (t,) = r.trades
    assert (t.reason, t.exit_price) == ("stop", pytest.approx((40 * 11 + 60 * 9) / 100, rel=1e-12))
    assert t.pnl == pytest.approx(40 * 1 - 60 * 1, rel=1e-12)


def test_a_share_of_whole_units_rounds_down() -> None:
    """Stocks: 40 % of 7 units is 2.8: 2 leave at the first target, 5 at the second."""
    m = market([flat(10), flat(10), (10, 11.2, 10, 11), (11, 12.5, 11, 12.2), flat(12.2)])
    r = run(
        replace(m, whole_units=True),
        signals(5, long_entry=[0]),
        SCALE,
        10,
        FREE,
        sizing=Sizing(kind="units", value=7),
    )
    assert [e.units for e in r.executions] == [7, 2, 5]


def test_a_short_scales_out_below_its_entry() -> None:
    m = market([flat(10), flat(10), (10, 10, 8.8, 9), (9, 9, 7.9, 8), flat(8)])
    r = run(m, signals(5, short_entry=[0]), SCALE, 10, FREE, sizing=UNITS)
    assert fills(r)[1:] == [(2, INSIDE, False, 9, "target"), (3, INSIDE, False, 8, "target")]
    assert r.trades[0].pnl == pytest.approx(40 * 1 + 60 * 2, rel=1e-12)


# --- the default -----------------------------------------------------------------------------


def test_no_entry_order_is_the_market_order_at_the_next_open() -> None:
    m = market([flat(10), (10, 11, 9, 10.5), flat(11), flat(11)])
    sig = signals(4, long_entry=[0], long_exit=[1])
    plain, none = run(m, sig, Exits(), 10, FREE), run(m, sig, Exits(), 10, FREE, entry=None)
    assert plain.trades == none.trades
    assert plain.orders == [Order(0, "open", 1, ""), Order(1, "close", 0, "exit")]
    assert (plain.decisions.expired, plain.decisions.cancelled) == (0, 0)


# --- the strategy's entry order, and its prices on the bars -----------------------------------

RULES: dict[str, Any] = {
    "kind": "rules",
    "profile": "position",
    "indicators": [{"id": "donchian", "params": {"length": 3}}],
    "long": {"entry": [[{"left": {"price": "close"}, "op": "gt", "right": {"value": 0}}]]},
}
ATR = {"kind": "atr", "value": 2}
PCT = {"kind": "percent", "value": 10}


def rules(**fields: Any) -> RulesStrategy:
    return RulesStrategy.model_validate(RULES | fields)


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"entry": {"kind": "market", "offset": ATR}}, "a market order has no price"),
        ({"entry": {"kind": "limit", "limit": ATR}}, "a stop-limit's own"),
        ({"entry": {"kind": "stop_limit"}}, "a stop-limit's own"),
        ({"entry": {"kind": "limit", "time_in_force": "bars"}}, "the number of bars"),
        ({"entry": {"kind": "limit", "bars": 3}}, "the number of bars"),
        ({"entry": {"kind": "limit_on_close", "time_in_force": "gtc"}}, "its one auction"),
        ({"entry": {"kind": "limit", "long_at": {"value": 5}}}, "an indicator's output or a price"),
        ({"entry": {"kind": "stop", "long_at": {"indicator": 0, "output": "nope"}}}, "no output"),
        (
            {"entry": {"kind": "stop", "long_at": {"indicator": 4, "output": "upper"}}},
            "out of range",
        ),
        ({"entry": {"kind": "limit_on_open"}, "profile": "swing"}, "daily or weekly decisions"),
        ({"exits": {"target": PCT, "second_target": PCT, "first_share": 50}}, "beyond the first"),
        ({"exits": {"target": PCT, "second_target": ATR}}, "both second_target and first_share"),
        ({"exits": {"second_target": ATR, "first_share": 50}}, "needs a first target"),
        ({"exits": {"target": PCT, "second_target": ATR, "first_share": 100}}, "less than 100"),
    ],
)
def test_the_strategy_refuses_an_order_it_cannot_place(
    fields: dict[str, Any], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        rules(**fields)


def test_a_priced_order_is_made_at_the_close() -> None:
    calendar = RULES | {
        "indicators": [{"id": "calendar"}],
        "long": {
            "entry": [
                [{"left": {"indicator": 0, "output": "weekday"}, "op": "eq", "right": {"value": 1}}]
            ],
            "entry_fill": "open",
        },
    }
    RulesStrategy.model_validate(calendar)  # a market order may fill at the bar's open
    with pytest.raises(ValueError, match="is made at the close"):
        RulesStrategy.model_validate(calendar | {"entry": {"kind": "limit"}})


def test_a_python_strategys_order_is_based_on_a_price() -> None:
    python = {"kind": "python", "profile": "position", "module": "breakout_weekly_trend"}
    order = {"kind": "stop", "long_at": {"price": "high"}}
    assert PythonStrategy.model_validate(python | {"entry": order}).entry.kind == "stop"
    m = market([(10, 12, 9, 11)] * 2)
    made = entry_of(
        PythonStrategy.model_validate(python | {"entry": order}), m.frame, m.atr, signals(2)
    )
    assert made is not None
    assert (made.long[0], made.short[0]) == (12, 11)  # its base, and the close where it has none
    bad = order | {"long_at": {"indicator": 0, "output": "upper"}}
    with pytest.raises(ValueError, match="based on a price"):
        PythonStrategy.model_validate(python | {"entry": bad})


def test_the_default_strategy_keeps_its_hashes() -> None:
    """A strategy without AG1a's fields is the same JSON as before them: the agents frozen and
    the trials recorded on it still match."""
    plain = stable_json(rules())
    assert "entry" not in plain
    assert set(plain["exits"]) == {"on_opposite", "stop", "target", "trailing"} | {
        "time_stop_bars",
        "atr_length",
    }
    priced = stable_json(rules(entry={"kind": "limit"}, exits={"break_even": PCT}))
    assert priced["entry"]["kind"] == "limit"
    assert priced["exits"]["break_even"] == PCT


def test_the_order_prices_of_each_kind_and_side() -> None:
    """Close 100, ATR 2. An offset of 2 ATR is 4; of 10 %, 10 (of the base). A limit lies on the
    better side of its base (a buy under it), a stop on the worse; a stop-limit's limit a further
    10 % of the stop beyond it."""
    m = market([flat(100)] * 3, atr=2.0)
    sig = signals(3)

    def prices(order: dict[str, Any]) -> tuple[float, ...]:
        e = entry_of(rules(entry=order), m.frame, m.atr, sig)
        assert e is not None
        limits = (e.long_limit, e.short_limit)
        return (e.long[0], e.short[0], *(x[0] for x in limits if x is not None))

    assert entry_of(rules(), m.frame, m.atr, sig) is None  # a market order: the engine's default
    assert prices({"kind": "limit"}) == (100, 100)
    assert prices({"kind": "limit", "offset": ATR}) == (96, 104)
    assert prices({"kind": "limit_on_open", "offset": PCT}) == (90, 110)
    assert prices({"kind": "limit_on_close", "offset": PCT}) == (90, 110)
    assert prices({"kind": "stop", "offset": ATR}) == (104, 96)
    both = prices({"kind": "stop_limit", "offset": ATR, "limit": PCT})
    assert both == pytest.approx((104, 96, 114.4, 86.4), rel=1e-12)
    e = entry_of(
        rules(entry={"kind": "limit", "time_in_force": "bars", "bars": 4}), m.frame, m.atr, sig
    )
    assert e is not None
    assert (e.bars, e.day) == (4, False)
    assert entry_of(rules(entry={"kind": "limit"}), m.frame, m.atr, sig).day  # type: ignore[union-attr]


def test_an_order_is_based_on_each_sides_own_series_and_has_no_price_before_it() -> None:
    """A stop at the channel: the 3-bar Donchian's upper edge for a long, its lower for a short;
    NaN (no order) while the channel has no value, or the ATR of an ATR offset none."""
    bars = [(10, 12, 9, 11), (11, 13, 10, 12), (12, 14, 11, 13), (13, 15, 12, 14)]
    m = market(bars, atr=1.0)
    strategy = rules(
        entry={
            "kind": "stop",
            "long_at": {"indicator": 0, "output": "upper"},
            "short_at": {"indicator": 0, "output": "lower"},
        },
        short={"entry": [[{"left": {"price": "close"}, "op": "lt", "right": {"value": 0}}]]},
    )
    source = IndicatorSource(m.frame, Interval.D1, lambda _: m.frame, [])
    e = entry_of(strategy, m.frame, m.atr, rule_signals(strategy, source))
    assert e is not None
    np.testing.assert_array_equal(e.long, [np.nan, np.nan, 14, 15])
    np.testing.assert_array_equal(e.short, [np.nan, np.nan, 9, 10])
    warming = replace(m, atr=np.array([np.nan, np.nan, 1.0, 1.0]))
    limit = rules(entry={"kind": "limit", "offset": {"kind": "atr", "value": 1}})
    e = entry_of(limit, m.frame, warming.atr, signals(4))
    assert e is not None
    np.testing.assert_array_equal(e.long, [np.nan, np.nan, 12, 13])
    huge = rules(entry={"kind": "limit", "offset": {"kind": "percent", "value": 150}})
    e = entry_of(huge, m.frame, m.atr, signals(4))
    assert e is not None
    assert np.isnan(e.long).all()  # a limit under zero is no price


def test_a_variation_moves_the_orders_numbers_and_skips_what_the_strategy_refuses() -> None:
    """B4's variations move the entry order's numbers and the new exits' like any other; a move
    the strategy's own rules refuse (the first target past the second) is no variant."""
    strategy = rules(
        entry={
            "kind": "stop_limit",
            "offset": ATR,
            "limit": PCT,
            "time_in_force": "bars",
            "bars": 4,
        },
        exits={
            "target": {"kind": "percent", "value": 10},
            "second_target": {"kind": "percent", "value": 12},
            "first_share": 50,
            "break_even": PCT,
        },
    )
    moved = variants(strategy, 10)
    names = {v.what for v in moved}
    assert {
        "entry.offset",
        "entry.limit",
        "entry.bars",
        "exits.break_even",
        "exits.second_target",
        "exits.first_share",
    } <= names
    first = {v.value for v in moved if v.what == "exits.target"}
    assert first
    assert max(first) < 12  # 12.5 and 15 % would pass the second target
    assert all(v.strategy.exits.second_target is not None for v in moved)
