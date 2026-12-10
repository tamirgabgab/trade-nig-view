"""Hand vectors for the session clock (DT2, ``app.analysis.session_clock``) and the exit rules (DT3,
``app.analysis.exit_rules``): flat-by on a full day, a half day and a coin's UTC day; a bar's end,
place and the last bar inside flat-by; the stop rules, the tick, and every refusal."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis import exit_rules as er
from app.analysis import session_clock as sc
from app.models.bars import BarFrame
from app.models.symbols import SymbolInfo, SymbolType

# 2026-11-25 (a full day) and 2026-11-27 (the day after Thanksgiving, closing at 13:00 New York).
OPENS = np.array([1_795_617_000, 1_795_789_800], dtype=np.int64)
CLOSES = np.array([1_795_640_400, 1_795_802_400], dtype=np.int64)


def i64(*v: int) -> np.ndarray:
    return np.array(v, dtype=np.int64)


def test_flat_by_is_the_close_or_the_earlier_of_it_and_my_time() -> None:
    assert sc.flat_times(OPENS, CLOSES, "America/New_York", None) is CLOSES
    mine = sc.flat_times(OPENS, CLOSES, "America/New_York", "15:55")
    assert mine.tolist() == [CLOSES[0] - 300, CLOSES[1]]  # 15:55 on the full day, 13:00 on the half
    noon = sc.flat_times(OPENS, CLOSES, "America/New_York", "12:00")
    assert (noon == CLOSES - i64(4 * 3600, 3600)).all()
    coin = sc.flat_times(i64(0), i64(86_400), "UTC", "23:00")
    assert coin.tolist() == [82_800]


@pytest.mark.parametrize("text", ["9:30", "24:00", "12:60", "1200", ""])
def test_a_time_must_be_hh_mm(text: str) -> None:
    with pytest.raises(ValueError, match="HH:MM"):
        sc.parse_time(text)


def test_ends_places_and_the_last_bar_inside() -> None:
    # Five 1h bars of the full day (14:30 ... 18:30 UTC) and the half day's last two (16:30, 17:30).
    t = i64(*(OPENS[0] + 3600 * j for j in range(7)), OPENS[1] + 2 * 3600, OPENS[1] + 3 * 3600)
    day = sc.session_index(t, OPENS)
    assert day.tolist() == [0] * 7 + [1, 1]
    ends = sc.bar_ends(t, 3600, CLOSES, day)
    assert ends[6] == CLOSES[0]  # the last bar of the day ends at the close: half an hour
    assert ends[8] == CLOSES[1]
    assert sc.place(t, 3600, OPENS, day).tolist() == [0, 1, 2, 3, 4, 5, 6, 2, 3]
    session = i64(*([1] * 7), 2, 2)
    flats = sc.flat_times(OPENS, CLOSES, "America/New_York", "15:55")[day]
    last = sc.last_inside(session, ends, flats)
    assert last.tolist() == [5] * 7 + [8, 8]  # the 15:30 bar ends at 16:00, past 15:55
    assert sc.bars_left(int(t[3]), 3600, int(CLOSES[0]), int(flats[0])) == 2
    assert sc.bars_left(int(t[5]), 3600, int(CLOSES[0]), int(flats[0])) == 0


def bars(close: list[float], high: list[float], low: list[float]) -> BarFrame:
    n = len(close)
    t = OPENS[0] + 300 * np.arange(n)
    o = np.array(close)
    return BarFrame.from_columns(
        t, o, np.array(high), np.array(low), o, volume=np.ones(n)
    ).with_session(np.full(n, 1, dtype=np.int64))


FRAME = bars(
    [100.0, 101.0, 100.5, 102.0, 101.5],
    [100.5, 101.5, 101.0, 102.5, 102.0],
    [99.5, 100.5, 100.0, 101.5, 101.0],
)


def ctx(spread: float | None = None, flat: int | None = None) -> er.Context:
    return er.Context(FRAME, 2, spread, None if spread else "no table", 3.0, int(CLOSES[0]), flat)


def test_the_opening_range_rules() -> None:
    # A 10-minute range: the first two bars, high 101.5 and low 99.5.
    mid = er.exits(er.Rule("range_mid", minutes=10, target_r=2), ctx(), 101.5, 103.0, 100.0, "long")
    assert (mid.range_high, mid.range_low) == (101.5, 99.5)
    assert mid.stop == 100.5
    assert mid.target == 103.5  # 101.5 + 2 x 1.00
    edge = er.exits(er.Rule("range_edge", minutes=10), ctx(), 101.5, 103.0, 100.0, "long")
    assert edge.stop == 99.5
    short = er.exits(er.Rule("range_edge", minutes=10), ctx(), 101.5, 99.0, 103.0, "short")
    assert short.stop == 101.5
    assert "wrong_side_stop" in {r.code for r in short.refusals}  # the high is the entry itself
    forming = er.exits(er.Rule("range_mid", minutes=60), ctx(), 101.5, 103.0, 100.0, "long")
    assert [r.code for r in forming.refusals] == ["range_forming"]
    assert forming.stop == 100.0  # nothing moves


def test_percent_and_price_on_the_tick() -> None:
    pct = er.exits(
        er.Rule("percent", percent=1.234, target_r=1.5), ctx(), 101.5, 104.0, 100.0, "long"
    )
    assert pct.stop == 100.24  # 100.247... rounded down, away from the entry
    assert pct.target == 103.39  # 101.5 + 1.5 x 1.26 = 103.39
    short = er.exits(
        er.Rule("price", price=102.341, target_r=1), ctx(), 101.5, 99.0, 103.0, "short"
    )
    assert short.stop == 102.35  # rounded up, away from the entry
    assert short.target == 100.65
    keep = er.exits(er.Rule("manual"), ctx(), 101.5, 104.0, 100.0, "long")
    assert (keep.stop, keep.target, keep.refusals) == (100.0, 104.0, ())


def test_the_refusals() -> None:
    passed = er.exits(er.Rule("manual"), ctx(), 100.0, 101.0, 99.0, "long")
    assert [r.code for r in passed.refusals] == ["target_passed"]  # the last close is 101.5
    # The floor: 101.5 x (1 - 3 x 0.002) = 100.891, on the tick below: 100.89.
    tight = er.exits(er.Rule("manual"), ctx(spread=0.002), 101.5, 104.0, 101.0, "long")
    assert tight.spread.floor_stop == 100.89
    assert [r.code for r in tight.refusals] == ["inside_spread"]
    wide = er.exits(er.Rule("manual"), ctx(spread=0.002), 101.5, 104.0, 100.89, "long")
    assert wide.refusals == ()
    assert er.exits(er.Rule("manual"), ctx(), 101.5, 104.0, 100.0, "long").spread.status == (
        "not_checked"
    )
    wrong = er.exits(er.Rule("manual", target_price=100.0), ctx(), 101.5, 104.0, 100.5, "long")
    assert [r.code for r in wrong.refusals] == ["wrong_side_target"]
    late = er.exits(
        er.Rule("manual"), ctx(flat=int(FRAME.time[-1]) + 60), 101.5, 104.0, 100.0, "long"
    )
    assert [r.code for r in late.refusals] == ["after_flat"]  # the bar ends 4 minutes after
    # The entry's bar ends at flat-by: the plan would be flat at its entry, as the Plan tab's
    # clock refuses it ("the last one before flat-by"; DT16's review).
    at_flat = er.exits(
        er.Rule("manual"), ctx(flat=int(FRAME.time[-1]) + 300), 101.5, 104.0, 100.0, "long"
    )
    assert [r.code for r in at_flat.refusals] == ["after_flat"]
    on_time = er.exits(
        er.Rule("manual"), ctx(flat=int(FRAME.time[-1]) + 600), 101.5, 104.0, 100.0, "long"
    )
    assert on_time.refusals == ()
    no_atr = er.exits(er.Rule("atr"), ctx(), 101.5, 104.0, 100.0, "long")
    assert [r.code for r in no_atr.refusals] == ["no_atr"]  # 5 bars: ATR(14) is warming up
    daily = er.Context(FRAME.with_session(None), 2, None, "daily", 3.0, None, None)
    assert [
        r.code for r in er.exits(er.Rule("range_mid"), daily, 101.5, 104.0, 100.0, "long").refusals
    ] == ["intraday_only"]
    assert all(r.fix for r in tight.refusals + late.refusals + no_atr.refusals)


def test_only_the_nyse_and_a_coins_days_are_modelled() -> None:
    def info(exchange: str, kind: SymbolType = "stock", start: str | None = None) -> SymbolInfo:
        return SymbolInfo(
            symbol="X", display="X", name="X", type=kind, group="G", exchange=exchange,
            session_start=start,
        )  # fmt: skip

    assert sc.supported(info("NASDAQ"))
    assert sc.supported(info("CRYPTO", "crypto"))
    assert not sc.supported(info("TASE"))
    assert not sc.supported(info("CME", "future", "18:00"))


def test_a_target_or_stop_at_or_below_zero_is_refused() -> None:
    """DT16's review: a short's 20 R target from a 10 % stop is a negative price, not a plan."""
    far = er.exits(er.Rule("percent", percent=10, target_r=20), ctx(), 101.5, 99.0, 103.0, "short")
    assert "not_a_price" in [r.code for r in far.refusals]
    assert all(r.fix for r in far.refusals)
    near = er.exits(er.Rule("percent", percent=1, target_r=2), ctx(), 101.5, 99.0, 103.0, "short")
    assert "not_a_price" not in [r.code for r in near.refusals]
