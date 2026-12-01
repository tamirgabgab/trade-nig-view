"""Order flow from SIP trades and quotes (E10): the classification by hand (at the bid, at the
ask, inside the spread, at the midpoint, a crossed or missing quote), which trades count, the sums
of a minute and of a bar, and the golden model on a generated tape."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.data.order_flow import Carry, FlowSums, classify, flow_bars, flow_sums, tick_signs
from app.data.quotes import Quotes
from app.data.seconds import NS, RULES, Trades
from tests.golden.order_flow_models import QuoteRow, TradeRow, golden_flow

T0 = 1_795_446_000 * NS  # 2026-11-24 14:20:00 UTC, a whole minute
MS = NS // 1000
REGULAR = ("A", (" ",))
ODD_LOT = ("A", (" ", "I"))


def quotes(rows: list[QuoteRow]) -> Quotes:
    return Quotes(
        np.array([T0 + r[0] for r in rows], dtype=np.int64),
        np.array([r[1] for r in rows]),
        np.array([r[2] for r in rows]),
    )


def trades(rows: list[TradeRow]) -> Trades:
    combos = tuple(dict.fromkeys((r[3], r[4]) for r in rows))
    return Trades(
        time_ns=np.array([T0 + r[0] for r in rows], dtype=np.int64),
        price=np.array([r[1] for r in rows], dtype=np.float64),
        size=np.array([r[2] for r in rows], dtype=np.float64),
        combo=np.array([combos.index((r[3], r[4])) for r in rows], dtype=np.int64),
        combos=combos,
    )


def sides(
    prices: list[tuple[int, float]], book: list[QuoteRow], carry: Carry | None = None
) -> list[int]:
    at = np.array([T0 + t for t, _ in prices], dtype=np.int64)
    return classify(at, np.array([p for _, p in prices]), quotes(book), carry or Carry())[
        0
    ].tolist()


BOOK: list[QuoteRow] = [(0, 100.00, 100.10)]  # midpoint 100.05


def test_a_trade_against_the_quote_in_force() -> None:
    at_the_ask, at_the_bid = (MS, 100.10), (2 * MS, 100.00)
    assert sides([at_the_ask, at_the_bid], BOOK) == [1, -1]
    # Inside the spread: by the half it printed in. Outside it (a sweep through the book): too.
    assert sides([(MS, 100.06), (2 * MS, 100.04), (3 * MS, 100.20), (4 * MS, 99.90)], BOOK) == [
        1,
        -1,
        1,
        -1,
    ]


def test_at_the_midpoint_the_tick_test_decides() -> None:
    # 100.05 is the midpoint. After a trade at the ask the price fell to it: a sell; after one
    # at the bid it rose to it: a buy.
    assert sides([(MS, 100.10), (2 * MS, 100.05)], BOOK) == [1, -1]
    assert sides([(MS, 100.00), (2 * MS, 100.05)], BOOK) == [-1, 1]
    # A zero tick takes the last different price: 100.00 -> 100.05 -> 100.05 is still an uptick.
    assert sides([(MS, 100.00), (2 * MS, 100.05), (3 * MS, 100.05)], BOOK) == [-1, 1, 1]
    # The midpoint to float precision: (100.01 + 100.00) / 2 is not exactly "100.005".
    assert sides([(MS, 100.00), (2 * MS, 100.005)], [(0, 100.00, 100.01)]) == [-1, 1]


def test_the_first_trade_at_the_midpoint_is_unclassified() -> None:
    assert sides([(MS, 100.05)], BOOK) == [0]  # no earlier price in the session
    assert sides([(MS, 100.05), (2 * MS, 100.05)], BOOK) == [0, 0]  # and no change of price yet
    # With the state of the range before, it is decided.
    assert sides([(MS, 100.05)], BOOK, Carry(100.02, -1)) == [1]
    assert sides([(MS, 100.05)], BOOK, Carry(100.05, -1)) == [-1]  # a zero tick after a downtick


@pytest.mark.parametrize(
    "book",
    [
        [],  # no quote at all
        [(5 * MS, 100.00, 100.10)],  # the first quote comes after the trades
        [(0, 100.10, 100.00)],  # crossed
        [(0, 0.0, 100.10)],  # one-sided
        [(0, 100.00, 0.0)],
    ],
)
def test_without_a_quote_that_counts_the_tick_test_decides(book: list[QuoteRow]) -> None:
    # 100.10 would be "at the ask" of a good quote; here only the price changes say anything.
    assert sides([(MS, 100.10), (2 * MS, 100.08), (3 * MS, 100.09)], book) == [0, -1, 1]


def test_a_trade_reads_only_quotes_at_or_before_its_time() -> None:
    book = [(0, 100.00, 100.10), (2 * MS, 100.20, 100.30), (4 * MS, 99.00, 99.10)]
    # At 1 ms the first quote is in force (100.10 is its ask); at exactly 2 ms the second is
    # (the same 100.10 is now below its bid); the quote of 4 ms is never read by them.
    assert sides([(MS, 100.10), (2 * MS, 100.10), (3 * MS, 100.30)], book) == [1, -1, 1]
    later = [*book, (5 * MS, 1.0, 2.0)]
    assert sides([(MS, 100.10), (2 * MS, 100.10), (3 * MS, 100.30)], later) == [1, -1, 1]


def test_the_tick_test_by_hand() -> None:
    sign, carry = tick_signs(np.array([10.0, 10.0, 10.5, 10.5, 10.2, 10.2, 10.2]), Carry())
    assert sign.tolist() == [0, 0, 1, 1, -1, -1, -1]
    assert carry == Carry(10.2, -1)
    sign, carry = tick_signs(np.array([10.2, 10.3]), carry)
    assert sign.tolist() == [-1, 1]
    assert tick_signs(np.empty(0), carry) == (pytest.approx([]), carry)


def flow(rows: list[TradeRow], book: list[QuoteRow], carry: Carry | None = None) -> FlowSums:
    return flow_sums(trades(rows), quotes(book), carry or Carry())[0]


def test_the_sums_of_a_minute_and_which_trades_count() -> None:
    minute = 60 * NS
    rows: list[TradeRow] = [
        (MS, 100.10, 300, *REGULAR),  # at the ask: a buy
        (2 * MS, 100.00, 200, *REGULAR),  # at the bid: a sell
        (3 * MS, 100.10, 40, *ODD_LOT),  # counts in the volume, sets no price: unclassified
        (4 * MS, 100.10, 5000, "A", ("O",)),  # the opening print: unclassified too
        (5 * MS, 100.10, 5000, "A", ("Q",)),  # the official open: not volume at all
        (6 * MS, 100.10, 70, "A", (" ", "u=canceled")),  # cancelled: nothing
        (minute + MS, 100.10, 100, "C", ("@", "F")),  # the next minute: a sweep, a buy
    ]
    sums = flow(rows, BOOK)
    start = T0 // NS
    assert sums.minute.tolist() == [start, start + 60]
    assert sums.buy.tolist() == [300, 100]
    assert sums.sell.tolist() == [200, 0]
    assert sums.other.tolist() == [5040, 0]
    # B + S is the classified volume, B + S + U the volume of the trades that count.
    assert float((sums.buy + sums.sell + sums.other).sum()) == 300 + 200 + 40 + 5000 + 100


def test_a_trade_that_sets_no_price_does_not_move_the_tick_test() -> None:
    rows: list[TradeRow] = [
        (MS, 100.00, 100, *REGULAR),
        (2 * MS, 100.09, 10, *ODD_LOT),  # an odd lot higher up: not a price change
        (3 * MS, 100.05, 100, *REGULAR),  # the midpoint, after 100.00: an uptick, a buy
    ]
    sums, carry = flow_sums(trades(rows), quotes(BOOK))
    assert (sums.buy.tolist(), sums.sell.tolist(), sums.other.tolist()) == ([100], [100], [10])
    assert carry == Carry(100.05, 1)


def test_no_trades() -> None:
    sums, carry = flow_sums(trades([]), quotes(BOOK), Carry(5.0, 1))
    assert len(sums.minute) == 0
    assert carry == Carry(5.0, 1)
    only_odd = flow([(MS, 100.1, 7, *ODD_LOT)], [])
    assert (only_odd.buy.tolist(), only_odd.other.tolist()) == ([0], [7])


def tape(seed: int, n: int = 400) -> tuple[list[TradeRow], list[QuoteRow]]:
    """A generated tape of three minutes: quotes that move, cross and go one-sided, and trades of
    every kind at the bid, the ask, the midpoint and anywhere."""
    rng = np.random.default_rng(seed)
    book: list[QuoteRow] = []
    mid = 100.0
    for t in sorted(rng.integers(0, 180 * NS, n).tolist()):
        mid = round(mid + float(rng.choice([-0.01, 0.0, 0.01])), 2)
        half = float(rng.choice([0.005, 0.01, 0.02]))
        kind = rng.integers(0, 12)
        bid, ask = round(mid - half, 4), round(mid + half, 4)
        if kind == 0:
            bid, ask = ask, bid  # crossed
        elif kind == 1:
            bid = 0.0
        book.append((int(t), bid, ask))
    kinds = [REGULAR, REGULAR, REGULAR, ("C", ("@",)), ("C", ("@", "F")), ODD_LOT, ("B", ("O",)),
             ("A", ("Q",)), ("C", ("@", "u=canceled")), ("C", ("zz",))]  # fmt: skip
    rows: list[TradeRow] = []
    for t in sorted(rng.integers(0, 180 * NS, n).tolist()):
        quote = max((q for q in book if q[0] <= t), default=(0, 99.99, 100.01), key=lambda q: q[0])
        _, bid, ask = quote
        price = float(rng.choice([bid or 100.0, ask or 100.0, round((bid + ask) / 2, 4),
                                  round(100 + float(rng.integers(-5, 6)) / 100, 2)]))  # fmt: skip
        tape_, codes = kinds[int(rng.integers(0, len(kinds)))]
        rows.append((int(t), price, float(rng.integers(1, 500)), tape_, codes))
    return rows, book


@pytest.mark.parametrize("seed", range(6))
def test_the_sums_match_the_golden_model_trade_by_trade(seed: int) -> None:
    rows, book = tape(seed)
    sums, carry = flow_sums(trades(rows), quotes(book))
    absolute = [(T0 + t, p, s, z, c) for t, p, s, z, c in rows]
    gold, price, sign = golden_flow(absolute, [(T0 + t, b, a) for t, b, a in book], RULES)
    assert sums.minute.tolist() == sorted(gold)
    for k, minute in enumerate(sums.minute.tolist()):
        assert [sums.buy[k], sums.sell[k], sums.other[k]] == gold[minute]
    assert carry == Carry(None if math.isnan(price) else price, sign)
    assert float(sums.buy.sum()) > 0
    assert float(sums.sell.sum()) > 0
    assert float(sums.other.sum()) > 0


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("cut_s", [0, 37, 60, 61, 119, 180])
def test_a_range_split_anywhere_gives_the_same_sums(seed: int, cut_s: int) -> None:
    """Each part starts from the state the part before ended in, and from the quote in force."""
    rows, book = tape(seed)
    whole, end = flow_sums(trades(rows), quotes(book))
    cut = cut_s * NS
    first, carry = flow_sums(trades([r for r in rows if r[0] < cut]), quotes(book))
    before = [q for q in book if q[0] < cut][-1:]  # the quote in force at the cut
    rest = quotes([*before, *(q for q in book if q[0] >= cut)])
    second, carried = flow_sums(trades([r for r in rows if r[0] >= cut]), rest, carry)
    assert carried == end
    merged: dict[int, np.ndarray] = {}
    for part in (first, second):
        for k, minute in enumerate(part.minute.tolist()):
            row = np.array([part.buy[k], part.sell[k], part.other[k]])
            merged[minute] = merged.get(minute, 0) + row
    assert sorted(merged) == whole.minute.tolist()
    for k, minute in enumerate(whole.minute.tolist()):
        assert merged[minute].tolist() == [whole.buy[k], whole.sell[k], whole.other[k]]


# --- bars ---------------------------------------------------------------------------------------

CHUNK = 300
OPEN = T0 // NS // CHUNK * CHUNK  # on the chunks' grid


def minutes(values: dict[int, tuple[float, float, float]]) -> FlowSums:
    keys = sorted(values)
    cols = np.array([values[k] for k in keys], dtype=np.float64).reshape(len(keys), 3)
    at = np.array([OPEN + 60 * k for k in keys], dtype=np.int64)
    return FlowSums(at, cols[:, 0], cols[:, 1], cols[:, 2])


def bars_of(sums: FlowSums, chunks: list[int], spans: list[tuple[int, int]]) -> np.ndarray:
    done = np.array([OPEN + CHUNK * c for c in chunks], dtype=np.int64)
    start = np.array([OPEN + 60 * a for a, _ in spans], dtype=np.int64)
    end = np.array([OPEN + 60 * b for _, b in spans], dtype=np.int64)
    return flow_bars(sums, done, CHUNK, start, end)


def test_a_bar_is_the_sum_of_its_minutes() -> None:
    sums = minutes({0: (10, 1, 5), 1: (20, 2, 0), 4: (30, 3, 0), 5: (40, 4, 1), 9: (50, 5, 0)})
    five = bars_of(sums, [0, 1], [(0, 5), (5, 10)])
    assert five.tolist() == [[60, 6, 5], [90, 9, 1]]
    one = bars_of(sums, [0, 1], [(k, k + 1) for k in range(10)])
    np.testing.assert_array_equal(one.sum(axis=0), five.sum(axis=0))
    # A downloaded minute without a trade is a zero, not a hole.
    assert one[2].tolist() == [0, 0, 0]
    assert bars_of(sums, [0, 1], [(0, 10)]).tolist() == [[150, 15, 6]]


def test_a_bar_whose_trades_are_not_all_downloaded_has_no_value() -> None:
    sums = minutes({0: (10, 1, 5), 5: (40, 4, 1)})
    # Only the first chunk is stored: the second bar, and a bar over both, are NaN.
    got = bars_of(sums, [0], [(0, 5), (5, 10)])
    assert got[0].tolist() == [10, 1, 5]
    assert np.isnan(got[1]).all()
    assert np.isnan(bars_of(sums, [0], [(0, 10)])).all()
    assert np.isnan(bars_of(sums, [0], [(4, 6)])).all()
    # Inside the stored chunk with no trade in its minutes: a zero.
    assert bars_of(sums, [0], [(3, 5)]).tolist() == [[0, 0, 0]]
    # Nothing stored, or a bar of no length (outside the session): NaN.
    assert np.isnan(bars_of(sums, [], [(0, 5)])).all()
    assert np.isnan(bars_of(sums, [0], [(2, 2)])).all()
    assert bars_of(FlowSums.empty(), [0], [(0, 5)]).tolist() == [[0, 0, 0]]
    assert flow_bars(sums, np.empty(0, np.int64), CHUNK, np.empty(0, np.int64),
                     np.empty(0, np.int64)).shape == (0, 3)  # fmt: skip


def test_the_state_before_any_trade() -> None:
    assert Carry() == Carry(None, 0)
