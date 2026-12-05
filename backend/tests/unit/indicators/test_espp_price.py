"""ESPP price: hand vectors for the month-end clamp, a holiday at t-L, the warm-up, the sources and
the RSU line's 30-day reference (daily bars, intraday bars grouped by day, given daily bars)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from app.indicators.catalog import CATALOG
from app.indicators.espp_price import add_months
from app.models.bars import SECONDS_PER_DAY, BarFrame
from tests.unit.indicators.test_composites import arr

NAN = np.nan
SPEC = CATALOG["espp_price"]


def ts(text: str) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=UTC).timestamp())


def frame(times: list[str], close: list[float], open_: list[float] | None = None) -> BarFrame:
    o = close if open_ is None else open_
    return BarFrame.from_columns(
        time=[ts(t) for t in times],
        open=o,
        high=[max(a, b) + 2 for a, b in zip(o, close, strict=True)],
        low=[min(a, b) - 1 for a, b in zip(o, close, strict=True)],
        close=close,
    )


@pytest.mark.parametrize(
    ("when", "months", "want"),
    [
        ("2026-08-31T00:00", 6, "2026-02-28T00:00"),  # clamped to February's end
        ("2024-08-31T00:00", 6, "2024-02-29T00:00"),  # a leap year
        ("2026-03-31T15:30", 1, "2026-02-28T15:30"),  # the time of day is kept
        ("2026-01-15T00:00", 13, "2024-12-15T00:00"),  # across two year ends
        ("2026-07-15T00:00", 6, "2026-01-15T00:00"),
    ],
)
def test_add_months_clamps_to_the_month_end(when: str, months: int, want: str) -> None:
    assert add_months(np.array([ts(when)]), -months).tolist() == [ts(want)]
    assert add_months(np.array([ts(want)]), months).tolist()[0] <= ts(when)


def test_month_end_clamp_reads_the_last_day_of_february() -> None:
    bars = frame(["2026-02-27", "2026-02-28", "2026-03-02", "2026-08-31"], [10.0, 8.0, 9.0, 12.0])
    out = SPEC.run(bars, {"discount": 15, "lookback_months": 6})
    # 31 Aug less 6 months is 28 Feb: min(8, 12) = 8, so P = 0.85 * 8 = 6.8.
    np.testing.assert_allclose(out["price"][3], 0.85 * 8.0, rtol=1e-12)
    np.testing.assert_allclose(out["effective"][3], 1 - 6.8 / 12.0, rtol=1e-12)


def test_a_holiday_at_t_minus_l_reads_the_bar_before_it() -> None:
    # 2026-01-19 (MLK day) has no bar; 2026-07-19 less 6 months is that day -> the 16th's bar.
    bars = frame(["2026-01-15", "2026-01-16", "2026-01-20", "2026-07-19"], [5.0, 7.0, 4.0, 9.0])
    out = SPEC.run(bars, {"discount": 10, "lookback_months": 6})
    np.testing.assert_allclose(out["price"][3], 0.9 * 7.0, rtol=1e-12)


def test_warm_up_until_a_bar_lies_l_months_back() -> None:
    bars = frame(
        ["2026-01-10", "2026-02-10", "2026-03-09", "2026-03-10", "2026-04-10"],
        [10.0, 11.0, 12.0, 13.0, 9.0],
    )
    out = SPEC.run(bars, {"discount": 15, "lookback_months": 2})
    # 9 Mar less 2 months is 9 Jan: no bar at or before it. 10 Mar reads 10 Jan, 10 Apr 10 Feb.
    np.testing.assert_allclose(out["price"], arr(NAN, NAN, NAN, 8.5, 0.85 * 9.0), rtol=1e-12)
    np.testing.assert_allclose(
        out["effective"], arr(NAN, NAN, NAN, 1 - 8.5 / 13.0, 0.15), rtol=1e-12
    )


def test_the_lookback_gain_raises_the_effective_discount() -> None:
    bars = frame(["2026-01-05", "2026-07-06"], [100.0, 150.0])
    out = SPEC.run(bars, {"discount": 15, "lookback_months": 6})
    np.testing.assert_allclose(out["price"][1], 85.0, rtol=1e-12)
    np.testing.assert_allclose(out["effective"][1], 1 - 85.0 / 150.0, rtol=1e-12)


@pytest.mark.parametrize(
    ("source", "want"),
    [("close", 0.8 * 10.0), ("open", 0.8 * 6.0), ("hl2", 0.8 * 8.5), ("oc2", 0.8 * 8.0)],
)
def test_sources(source: str, want: float) -> None:
    # Bar 0: O 6, C 10, H 12, L 5. Bar 1 (6 months on): O 20, C 30 (higher, so bar 0 sets P).
    bars = frame(["2026-01-05", "2026-07-06"], [10.0, 30.0], open_=[6.0, 20.0])
    out = SPEC.run(bars, {"discount": 20, "lookback_months": 6, "source": source})
    np.testing.assert_allclose(out["price"][1], want, rtol=1e-12)


def _days(n: int, start: str = "2026-01-01") -> list[str]:
    first = datetime.fromisoformat(start)
    return [(first + timedelta(days=i)).date().isoformat() for i in range(n)]


def test_rsu_line_is_the_mean_of_the_30_days_before() -> None:
    bars = frame(_days(32), [float(v) for v in range(1, 33)])
    out = SPEC.run(bars, {"rsu_line": True})
    want = np.full(32, NAN)
    want[30], want[31] = 15.5, 16.5  # mean(1..30) on day 31, mean(2..31) on day 32
    np.testing.assert_allclose(out["rsu"], want, rtol=1e-12)


def test_rsu_line_is_nan_when_off() -> None:
    out = SPEC.run(frame(_days(32), [1.0] * 32), {"rsu_line": False})
    assert np.isnan(out["rsu"]).all()


def _hourly(days: int) -> BarFrame:
    """Two bars a day (14:30 and 20:30 UTC), closes 2d+1 and 2d+2, sessions set."""
    times: list[str] = []
    for day in _days(days):
        times += [f"{day}T14:30", f"{day}T20:30"]
    close = [float(v) for v in range(1, 2 * days + 1)]
    bars = frame(times, close)
    return bars.with_session(bars.time // SECONDS_PER_DAY)


def test_rsu_line_on_intraday_bars_groups_them_by_day() -> None:
    bars = _hourly(31)
    out = SPEC.run(bars, {"rsu_line": True})
    # Daily closes are 2, 4, ..., 62: on day 31 the mean of the first 30 is 31; both bars of a
    # day share it (that day excluded).
    assert np.isnan(out["rsu"][:60]).all()
    np.testing.assert_allclose(out["rsu"][60:], [31.0, 31.0], rtol=1e-12)


def test_rsu_line_reads_given_daily_bars() -> None:
    bars = _hourly(31)
    daily = frame(_days(31), [100.0 + v for v in range(31)])
    out = SPEC.run(bars, {"rsu_line": True}, daily)
    np.testing.assert_allclose(out["rsu"][60:], [114.5, 114.5], rtol=1e-12)  # mean(100..129)


def test_empty_frame() -> None:
    out = SPEC.run(BarFrame.empty(), {"rsu_line": True})
    assert all(len(v) == 0 for v in out.values())
