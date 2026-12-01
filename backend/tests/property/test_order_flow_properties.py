"""Property tests of the order flow (E10): the buy and sell sums of a bar are its classified
volume and with the rest its volume; no lookahead (a trade's side does not change when later
trades and quotes arrive); any split of a range gives the same sums; the golden model on generated
tapes; the indicator's bounds and replay guarantee."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.data.order_flow import Carry, classify, flow_bars, flow_sums
from app.data.quotes import Quotes
from app.data.seconds import NS, RULES, UNSEEN, Trades
from app.indicators.catalog import get_spec
from app.models.bars import BarFrame
from tests.golden.harness import check_no_lookahead
from tests.golden.order_flow_models import QuoteRow, TradeRow, golden_flow

T0 = 1_795_446_000 * NS
SPAN = 600 * NS  # ten minutes: two chunks
KINDS: list[tuple[str, tuple[str, ...]]] = [
    ("A", (" ",)),
    ("C", ("@",)),
    ("C", ("@", "F")),
    ("A", (" ", "I")),
    ("B", ("O",)),
    ("A", ("Q",)),
    ("C", ("@", "u=canceled")),
    ("C", ("new",)),
]
price = st.integers(9990, 10010).map(lambda c: c / 100)
when = st.integers(0, SPAN - 1).map(lambda t: t // 1_000_000 * 1_000_000)  # ties are likely


@st.composite
def tapes(draw: st.DrawFn) -> tuple[list[TradeRow], list[QuoteRow]]:
    """Trades of every kind and quotes that are good, crossed, one-sided or absent, in time
    order, with trades and quotes on the same instant."""
    bids, asks = st.sampled_from([0.0, 99.95, 99.98, 100.0]), st.sampled_from([0.0, 99.97, 100.0])
    book = [(t, draw(bids), draw(asks)) for t in sorted(draw(st.lists(when, max_size=12)))]
    rows: list[TradeRow] = []
    for t in sorted(draw(st.lists(when, max_size=30))):
        tape, codes = draw(st.sampled_from(KINDS))
        rows.append((t, draw(price), float(draw(st.integers(1, 900))), tape, codes))
    return rows, book


def as_trades(rows: list[TradeRow]) -> Trades:
    combos = tuple(dict.fromkeys((r[3], r[4]) for r in rows))
    return Trades(
        time_ns=np.array([T0 + r[0] for r in rows], dtype=np.int64),
        price=np.array([r[1] for r in rows], dtype=np.float64),
        size=np.array([r[2] for r in rows], dtype=np.float64),
        combo=np.array([combos.index((r[3], r[4])) for r in rows], dtype=np.int64),
        combos=combos,
    )


def as_quotes(book: list[QuoteRow]) -> Quotes:
    return Quotes(
        np.array([T0 + q[0] for q in book], dtype=np.int64),
        np.array([q[1] for q in book]),
        np.array([q[2] for q in book]),
    )


def counted(rows: list[TradeRow], flag: int) -> list[TradeRow]:
    """The trades that set the price (0) or count in the volume (1), by the learned rules."""
    return [r for r in rows if all(RULES.get((r[3], c), UNSEEN)[flag] for c in r[4])]


@settings(max_examples=200, deadline=None)
@given(tape=tapes())
def test_the_sums_are_the_volume_and_match_the_golden_model(
    tape: tuple[list[TradeRow], list[QuoteRow]],
) -> None:
    rows, book = tape
    sums, carry = flow_sums(as_trades(rows), as_quotes(book))
    gold, last, sign = golden_flow(
        [(T0 + t, p, s, z, c) for t, p, s, z, c in rows],
        [(T0 + t, b, a) for t, b, a in book],
        RULES,
    )
    assert sums.minute.tolist() == sorted(gold)
    for k, minute in enumerate(sums.minute.tolist()):
        assert [sums.buy[k], sums.sell[k], sums.other[k]] == gold[minute]
    assert carry == Carry(None if math.isnan(last) else last, sign)
    # Buy + sell + unclassified is the volume of the trades that count; buy + sell is at most
    # the volume of those that also set the price.
    assert float((sums.buy + sums.sell + sums.other).sum()) == sum(r[2] for r in counted(rows, 1))
    classified = float((sums.buy + sums.sell).sum())
    assert classified <= sum(r[2] for r in counted(counted(rows, 0), 1))
    assert (sums.buy >= 0).all()
    assert (sums.sell >= 0).all()
    assert (sums.other >= 0).all()


@settings(max_examples=200, deadline=None)
@given(tape=tapes(), cut=when)
def test_no_lookahead_a_side_reads_nothing_after_its_own_time(
    tape: tuple[list[TradeRow], list[QuoteRow]], cut: int
) -> None:
    rows, book = tape
    setting = counted(rows, 0)
    at = np.array([T0 + r[0] for r in setting], dtype=np.int64)
    prices = np.array([r[1] for r in setting])
    whole, _ = classify(at, prices, as_quotes(book), Carry())
    early = [r[0] <= cut for r in setting]
    k = sum(early)
    # Only the trades and the quotes up to the cut: the same sides for those trades.
    known, _ = classify(at[:k], prices[:k], as_quotes([q for q in book if q[0] <= cut]), Carry())
    assert known.tolist() == whole[:k].tolist()


@settings(max_examples=200, deadline=None)
@given(tape=tapes(), cut=when)
def test_a_range_split_anywhere_gives_the_same_sums(
    tape: tuple[list[TradeRow], list[QuoteRow]], cut: int
) -> None:
    rows, book = tape
    whole, end = flow_sums(as_trades(rows), as_quotes(book))
    first, carry = flow_sums(as_trades([r for r in rows if r[0] < cut]), as_quotes(book))
    in_force = [q for q in book if q[0] < cut][-1:]
    rest = as_quotes([*in_force, *(q for q in book if q[0] >= cut)])
    second, carried = flow_sums(as_trades([r for r in rows if r[0] >= cut]), rest, carry)
    assert carried == end
    total = {m: [0.0, 0.0, 0.0] for m in whole.minute.tolist()}
    for part in (first, second):
        for k, minute in enumerate(part.minute.tolist()):
            for column, values in enumerate((part.buy, part.sell, part.other)):
                total[minute][column] += float(values[k])
    for k, minute in enumerate(whole.minute.tolist()):
        assert total[minute] == [whole.buy[k], whole.sell[k], whole.other[k]]


@settings(max_examples=150, deadline=None)
@given(tape=tapes(), step=st.sampled_from([60, 120, 300, 600]), done=st.sets(st.integers(0, 1)))
def test_bars_sum_their_minutes_and_are_nan_outside_the_downloaded_chunks(
    tape: tuple[list[TradeRow], list[QuoteRow]], step: int, done: set[int]
) -> None:
    rows, book = tape
    sums, _ = flow_sums(as_trades(rows), as_quotes(book))
    origin = T0 // NS
    start = np.arange(origin, origin + 600, step, dtype=np.int64)
    chunks = np.array(sorted(origin + 300 * c for c in done), dtype=np.int64)
    bars = flow_bars(sums, chunks, 300, start, start + step)
    for k, s in enumerate(start.tolist()):
        needed = {c for c in (0, 1) if s < origin + 300 * (c + 1) and s + step > origin + 300 * c}
        if not needed <= done:
            assert np.isnan(bars[k]).all()  # not all downloaded: never a number
            continue
        inside = (sums.minute >= s) & (sums.minute < s + step)
        want = [float(v[inside].sum()) for v in (sums.buy, sums.sell, sums.other)]
        assert bars[k].tolist() == want


flows = st.lists(
    st.one_of(
        st.just([float("nan")] * 3),
        st.lists(st.integers(0, 2000).map(float), min_size=3, max_size=3),
    ),
    min_size=1,
    max_size=60,
)


@settings(max_examples=100, deadline=None)
@given(data=st.data(), flow=flows, length=st.integers(1, 8))
def test_the_indicator_is_bounded_adds_up_and_has_no_lookahead(
    data: st.DataObject, flow: list[list[float]], length: int
) -> None:
    n = len(flow)
    flat = np.full(n, 10.0)
    frame = replace(
        BarFrame.from_columns(300 * np.arange(n), flat, flat, flat, flat), flow=np.array(flow)
    )
    spec = get_spec("order_flow")
    out = spec.run(frame, {"length": length})
    ok = np.isfinite(out["imbalance"])
    assert (np.abs(out["imbalance"][ok]) <= 100).all()
    share = out["unclassified"][np.isfinite(out["unclassified"])]
    assert ((share >= 0) & (share <= 100)).all()
    assert (out["buy"][np.isfinite(out["buy"])] >= 0).all()
    assert (out["sell"][np.isfinite(out["sell"])] <= 0).all()
    assert np.isnan(out["buy"][: length - 1]).all()
    ks = data.draw(st.lists(st.integers(0, n - 1), min_size=1, max_size=4, unique=True))
    check_no_lookahead(spec, frame, {"length": length}, ks)
