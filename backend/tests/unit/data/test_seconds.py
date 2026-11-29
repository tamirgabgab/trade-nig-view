"""Bars to the second from trades (A2a): a golden scalar model, page splits, the rules."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.data.seconds import NS, UNSEEN, Rule, Trades, bars_from_trades, flags
from app.data.trade_rules import Window, fit
from app.models.bars import BarFrame

T0 = 1_795_446_000 * NS  # 2026-11-24 14:20 UTC
RULES: dict[tuple[str, str], Rule] = {
    ("C", "@"): (True, True),
    ("C", "I"): (False, True),  # odd lot: volume only
    ("C", "M"): (False, False),  # official close print: neither
}


Row = tuple[int, float, float, tuple[str, ...]]


def trades(rows: Sequence[Row], tape: str = "C") -> Trades:
    return Trades.from_rows(
        [
            {"t": f"{np.datetime64(T0 + ns, 'ns')}Z", "p": p, "s": s, "z": tape, "c": list(c)}
            for ns, p, s, c in rows
        ]
    )


def golden(rows: list[tuple[int, float, float, tuple[str, ...]]], step: int) -> BarFrame:
    """One trade at a time, as the module docstring writes it."""
    bars: dict[int, list[float]] = {}
    volume: dict[int, float] = {}
    for ns, p, s, codes in rows:
        each = [RULES.get(("C", c), UNSEEN) for c in codes]
        k = (T0 + ns) // (NS * step)
        if all(r[0] for r in each):
            if k in bars:
                bar = bars[k]
                bar[1], bar[2], bar[3] = max(bar[1], p), min(bar[2], p), p
            else:
                bars[k] = [p, p, p, p]
        if all(r[1] for r in each):
            volume[k] = volume.get(k, 0.0) + s
    keys = sorted(bars)
    return BarFrame.from_columns(
        time=[k * step for k in keys],
        open=[bars[k][0] for k in keys],
        high=[bars[k][1] for k in keys],
        low=[bars[k][2] for k in keys],
        close=[bars[k][3] for k in keys],
        volume=[volume.get(k, 0.0) for k in keys],
    )


def assert_same(a: BarFrame, b: BarFrame) -> None:
    np.testing.assert_array_equal(a.time, b.time)
    for column in ("open", "high", "low", "close", "volume"):
        np.testing.assert_allclose(getattr(a, column), getattr(b, column), rtol=1e-12, atol=0)


def test_hand_vectors() -> None:
    rows = [
        (0, 10.00, 100, ("@",)),
        (200_000_000, 10.05, 100, ("@",)),
        (300_000_000, 11.00, 7, ("@", "I")),  # odd lot: moves no price, counts in volume
        (900_000_000, 9.98, 100, ("@",)),
        (1_000_000_001, 10.10, 50, ("M",)),  # official close: nothing; alone in its second
        (2_500_000_000, 10.02, 30, ("@", "I")),  # a second with only an odd lot: no bar
        (3_000_000_000, 10.01, 200, ("@",)),
    ]
    frame = bars_from_trades([trades(rows)], 1, RULES)
    first = T0 // NS
    assert frame.time.tolist() == [first, first + 3]
    assert frame.open.tolist() == [10.00, 10.01]
    assert frame.high.tolist() == [10.05, 10.01]
    assert frame.low.tolist() == [9.98, 10.01]
    assert frame.close.tolist() == [9.98, 10.01]
    assert frame.volume.tolist() == [307.0, 200.0]


def test_unseen_conditions_keep_out_of_the_price_and_count_in_the_volume() -> None:
    price, volume = flags(trades([(0, 1.0, 5, ("Q",)), (1, 1.0, 5, ("@",))]), RULES)
    assert UNSEEN == (False, True)
    assert price.tolist() == [False, True]
    assert volume.tolist() == [True, True]


row = st.tuples(
    st.integers(0, 120 * NS),
    st.floats(1, 1000, allow_nan=False).map(lambda p: round(p, 2)),
    st.integers(1, 5000).map(float),
    st.sampled_from([("@",), ("@", "I"), ("M",), ("@", "Z"), ()]),
)


@settings(max_examples=150, deadline=None)
@given(st.lists(row, min_size=1, max_size=200), st.sampled_from([1, 5, 15, 60]), st.data())
def test_matches_the_golden_model_however_the_pages_split(
    rows: list[tuple[int, float, float, tuple[str, ...]]], step: int, data: Any
) -> None:
    rows.sort(key=lambda r: r[0])
    cuts = sorted(data.draw(st.lists(st.integers(0, len(rows)), max_size=5)))
    pages = [trades(rows[a:b]) for a, b in zip([0, *cuts], [*cuts, len(rows)], strict=True)]
    assert_same(bars_from_trades(pages, step, RULES), golden(rows, step))


def test_sixty_seconds_aggregate_to_the_minute() -> None:
    rng = np.random.default_rng(7)
    rows = sorted(
        (int(rng.integers(0, 60 * NS)), float(round(100 + rng.normal(), 2)),
         float(rng.integers(1, 500)), ("@",) if rng.random() < 0.8 else ("@", "I"))
        for _ in range(2000)
    )  # fmt: skip
    seconds = bars_from_trades([trades(rows)], 1, RULES)
    minute = bars_from_trades([trades(rows)], 60, RULES)
    assert len(minute) == 1
    assert seconds.open[0] == minute.open[0]
    assert seconds.close[-1] == minute.close[0]
    assert seconds.high.max() == minute.high[0]
    assert seconds.low.min() == minute.low[0]
    # Equal here: every second with an odd lot also has a round lot (2,000 trades in 60 s).
    assert seconds.volume.sum() == minute.volume[0]


def test_the_rule_search_recovers_a_known_rule() -> None:
    rng = np.random.default_rng(3)
    rows: list[tuple[int, float, float, tuple[str, ...]]] = []
    price = 100.0
    for i in range(3000):
        price += float(rng.choice([-0.01, 0.0, 0.01]))
        codes = [("@",), ("@",), ("@", "I"), ("M",), ("@", "F")][int(rng.integers(0, 5))]
        off = 3.0 if "I" in codes else 5.0 if "M" in codes else 0.0
        rows.append((i * 59_000_000, round(price + off, 2), float(rng.integers(1, 300)), codes))
    tr = trades(rows)
    truth = {**RULES, ("C", "F"): (True, True)}
    reference = bars_from_trades([tr], 60, truth)  # stands for Alpaca's 1m bars
    minutes = {
        int(t): {"o": o, "h": h, "l": lo, "c": c, "v": v}
        for t, o, h, lo, c, v in zip(
            reference.time, reference.open, reference.high, reference.low, reference.close,
            reference.volume, strict=True,
        )
    }  # fmt: skip
    learned = fit([Window("AAPL_2026-11-24_open", tr, minutes)])
    assert learned == truth


def test_an_updated_trade_carries_its_update_as_one_more_condition() -> None:
    rows = [
        {"t": f"{np.datetime64(T0, 'ns')}Z", "p": 100.0, "s": 10, "z": "C", "c": ["@"]},
        {"t": f"{np.datetime64(T0 + 1, 'ns')}Z", "p": 150.0, "s": 99, "z": "C", "c": ["@"],
         "u": "canceled"},
    ]  # fmt: skip
    tr = Trades.from_rows(rows)
    assert tr.combos == (("C", ("@",)), ("C", ("@", "u=canceled")))
    cancelled: dict[tuple[str, str], Rule] = {**RULES, ("C", "u=canceled"): (False, False)}
    bars = bars_from_trades([tr], 1, cancelled)
    assert (bars.high[0], bars.volume[0]) == (100.0, 10.0)
    # Unknown to the rules, the update is UNSEEN: out of the price, in the volume.
    bars = bars_from_trades([tr], 1, RULES)
    assert (bars.high[0], bars.volume[0]) == (100.0, 109.0)
