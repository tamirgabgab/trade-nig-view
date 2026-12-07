"""``app.analysis.decisions`` (DT13): hand vectors of the fill, the outcome and the scores."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.analysis import decisions as dc
from app.models.bars import BarFrame

T0 = 1_000_000


def bars(rows: list[tuple[float, float, float, float]], session: bool = False) -> BarFrame:
    """Bars a minute apart (open, high, low, close)."""
    o, h, low, c = (np.array(x, dtype=float) for x in zip(*rows, strict=True))
    n = len(rows)
    return BarFrame(
        time=T0 + 60 * np.arange(n, dtype=np.int64),
        open=o,
        high=h,
        low=low,
        close=c,
        adj_close=c,
        volume=np.ones(n),
        session=np.zeros(n, dtype=np.int64) if session else None,
    )


def run(frame: BarFrame, **kw: object) -> dc.Outcome | None:
    order = {"time": T0 - 1, "side": "long", "entry": 100.0, "stop": 98.0, "target": 104.0,
             "h": 3, "immediate": True, "reference": 100.0, **kw}  # fmt: skip
    return dc.outcome(frame, frame.time, frame.time + 59, None, dc.Order(**order))  # type: ignore[arg-type]


FLAT = (100.0, 101.0, 99.0, 100.0)
TIGHT = (100.0, 100.3, 99.8, 100.0)  # reaches no resting order below 99.8 or above 100.3


def test_an_entry_now_fills_at_the_next_open_and_exits_at_the_target() -> None:
    got = run(bars([(100.5, 101, 99.5, 100.5), (101, 105, 100.5, 104)]), h=2)
    assert got is not None
    assert (got.code, got.fill_price, got.fill_time, got.exit_time) == (
        "target",
        100.5,
        T0,
        T0 + 60,
    )
    # R = (104 - 100.5) / (100.5 - 98) gross; the exit price is the target
    assert got.r == pytest.approx(3.5 / 2.5)
    assert got.exit_price == pytest.approx(104)
    assert got.known_at == T0 + 60 + 59


def test_a_bar_touching_both_is_the_stop() -> None:
    got = run(bars([(100, 105, 97, 100)]), h=1)
    assert got is not None
    assert (got.code, got.both) == ("stop", True)
    assert got.r == pytest.approx(-1)


def test_a_later_bar_opening_past_the_stop_exits_at_its_open() -> None:
    got = run(bars([FLAT, (96, 97, 95, 96)]), h=2)
    assert got is not None
    assert got.code == "stop"
    assert got.exit_price == pytest.approx(96)
    assert got.r == pytest.approx(-2)


def test_neither_by_the_window_closes_at_its_last_close() -> None:
    got = run(bars([FLAT, (100, 101, 99, 101), FLAT]), h=2)
    assert got is not None
    assert got.code == "neither"
    assert got.exit_price == pytest.approx(101)
    assert got.r == pytest.approx(0.5)


def test_an_open_window_has_no_outcome_yet() -> None:
    assert run(bars([FLAT, FLAT]), h=3) is None
    assert run(bars([FLAT]), time=T0 + 30) is None  # no bar opens after the decision yet


def test_an_intraday_window_ends_with_its_session() -> None:
    frame = bars([FLAT, FLAT, FLAT])
    order = dc.Order(T0 - 1, "long", 100, 98, 104, 10, True, 100)
    last = np.array([1, 1, 2])  # the session's last bar is the second
    got = dc.outcome(frame, frame.time, frame.time + 59, last, order)
    assert got is not None
    assert (got.code, got.exit_time) == ("neither", T0 + 60)


def test_a_long_limit_waits_for_the_price_and_takes_a_better_open() -> None:
    frame = bars([TIGHT, (99.6, 100, 99.4, 99.8), (99.0, 99.5, 98.9, 99.2)])
    got = run(frame, immediate=False, entry=99.5, reference=100.0, h=3)
    assert got is not None
    assert (got.fill_time, got.fill_price) == (T0 + 60, 99.5)  # its low reached 99.5
    gap = run(
        bars([TIGHT, (99.0, 99.5, 98.9, 99.2)]), immediate=False, entry=99.5, reference=100.0, h=2
    )
    assert gap is not None
    assert gap.fill_price == 99.0  # opened below the limit: the better open


def test_a_long_stop_entry_fills_on_the_way_up_at_the_worse_open() -> None:
    got = run(
        bars([TIGHT, (101.5, 102, 101, 101.8)]), immediate=False, entry=101.0, reference=100.0, h=2
    )
    assert got is not None
    assert got.fill_price == 101.5


def test_a_short_limit_sells_higher_and_a_short_stop_lower() -> None:
    short = {"side": "short", "stop": 104.0, "target": 96.0, "immediate": False, "reference": 100.0}
    up = run(bars([TIGHT, (100.4, 101, 100, 100.2)]), entry=100.8, h=2, **short)
    assert up is not None
    assert up.fill_price == 100.8
    down = run(bars([TIGHT, (99.0, 99.6, 98.8, 99.2)]), entry=99.5, h=2, **short)
    assert down is not None
    assert down.fill_price == 99.0


def test_a_resting_order_never_reached_is_not_filled() -> None:
    got = run(bars([FLAT, FLAT]), immediate=False, entry=98.5, reference=100.0, stop=97.0, h=2)
    assert got is not None
    assert (got.code, got.fill_price, got.r) == ("not_filled", None, None)


def test_a_fill_past_a_level_is_that_level_with_no_r() -> None:
    got = run(bars([(97, 98, 96, 97)]), h=1)  # opened under the stop
    assert got is not None
    assert (got.code, got.r, got.fill_price) == ("stop", None, 97)
    above = run(bars([(105, 106, 104.5, 105)]), h=1)
    assert above is not None
    assert (above.code, above.r) == ("target", None)


def test_the_constant_counts_only_what_was_known_before() -> None:
    rows = [
        dc.Scored(time=0, known_at=10, user=0.5, model=None, hit=1),
        dc.Scored(time=5, known_at=20, user=0.5, model=None, hit=1),
        dc.Scored(time=15, known_at=30, user=0.5, model=None, hit=0),
    ]
    # none known at 0 or 5; at 15 the first (a hit): (1 + 1) / (1 + 2)
    np.testing.assert_allclose(dc.constants(rows), [0.5, 0.5, 2 / 3])


def test_under_the_minimums_no_number() -> None:
    rows = [dc.Scored(i, i, 0.75, 0.6, 1) for i in range(4)]
    s = dc.scores(rows, bins=10, min_bin=5, min_brier=20, z=1.96)
    assert s.user.n == 4
    assert s.user.brier is None
    assert s.user.brier_constant is None
    assert s.user.bins[7].count == 4
    assert s.user.bins[7].observed is None
    enough = dc.scores(rows, bins=10, min_bin=4, min_brier=4, z=1.96)
    assert enough.user.brier == pytest.approx(0.0625)
    assert enough.model.brier == pytest.approx(0.16)
    assert enough.user.bins[7].observed == 1.0
    low, high = enough.user.bins[7].low, enough.user.bins[7].high
    assert low is not None
    assert high == 1.0
    assert 0 < low < 1


def test_no_closed_decision_gives_empty_bins() -> None:
    s = dc.scores([], bins=10, min_bin=5, min_brier=20, z=1.96)
    assert s.user.n == 0
    assert len(s.user.bins) == 10


def test_a_group_counts_every_outcome() -> None:
    g = dc.group(
        ["target", "stop", "neither", "not_filled", None], [1.5, -1.0, 0.2, None, None], 1.96
    )
    assert (g.decisions, g.target, g.stop, g.neither, g.not_filled, g.open) == (5, 1, 1, 1, 1, 1)
    assert g.hit == 0.5
    assert g.mean_r == pytest.approx(0.7 / 3)
    empty = dc.group([], [], 1.96)
    assert empty.hit is None
    assert empty.low is None
    assert empty.mean_r is None
    assert not math.isnan(g.low or 0)


def test_a_limit_filled_inside_a_bar_does_not_count_the_high_before_it() -> None:
    # Code review: O=100, H=106, L=94, C=96: the high most likely came before the drop to 95.
    got = run(bars([(100, 106, 94, 96)]), immediate=False, entry=95.0, stop=90.0, target=105.0,
              h=1)  # fmt: skip
    assert got is not None
    assert (got.code, got.fill_price) == ("neither", 95)
    assert got.r == pytest.approx(1 / 5)  # closed at 96, risk 5


def test_a_fill_inside_a_bar_closing_past_the_target_is_the_target() -> None:
    got = run(bars([(100, 106, 94, 105.5)]), immediate=False, entry=95.0, stop=90.0,
              target=105.0, h=1)  # fmt: skip
    assert got is not None
    assert got.code == "target"


def test_a_window_past_its_flat_by_is_not_filled_at_its_first_bar() -> None:
    frame = bars([FLAT, FLAT, FLAT], session=True)
    last = np.array([0, 0, 0])  # the flat-by holds only the first bar of the session
    order = dc.Order(T0 + 30, "long", 100.0, 98.0, 104.0, 3, True, 100.0)
    got = dc.outcome(frame, frame.time, frame.time + 59, last, order)
    assert got is not None
    assert (got.code, got.known_at, got.fill_time) == ("not_filled", T0 + 60 + 59, None)
