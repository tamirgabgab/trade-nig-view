"""A heatmap row against its reference (E2): both returns of a period on the same dates."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.api.sectors import _row  # pyright: ignore[reportPrivateUsage]
from app.models.symbols import SymbolInfo
from tests.unit.data.factories import bars

XLK = SymbolInfo(symbol="XLK", display="XLK", name="Tech", type="etf", group="G", exchange="NYSE")
FIRST = date(2026, 11, 2)  # a Monday
DAYS = [FIRST + timedelta(days=d) for d in range(26) if (FIRST + timedelta(days=d)).weekday() < 5]


def test_a_stale_side_is_compared_over_the_days_both_have() -> None:
    # SPY was refreshed to Friday the 27th; XLK's cache still ends on Thursday the 26th.
    spy = bars(DAYS, [100.0 + i for i in range(len(DAYS))])
    xlk = bars(DAYS[:-1], [50.0 + 2 * i for i in range(len(DAYS) - 1)])
    row = _row(XLK, xlk, "price", spy, "price", window=5)
    last = len(DAYS) - 2  # Thursday the 26th, the last day both have
    week = last - 5  # Thursday the 19th
    own = xlk.close[last] / xlk.close[week] - 1
    assert row.last == DAYS[last]
    assert row.returns["1W"] == pytest.approx(own)
    assert row.relative is not None
    # Against SPY's return over the same Thursday to Thursday, not its Friday to Friday.
    assert row.relative["1W"] == pytest.approx(own - (spy.close[last] / spy.close[week] - 1))
    friday = spy.close[-1] / spy.close[-6] - 1
    assert row.relative["1W"] != pytest.approx(own - friday)


def test_a_row_without_bars_or_without_a_reference_has_no_comparison() -> None:
    spy = bars(DAYS, [100.0 + i for i in range(len(DAYS))])
    empty = _row(XLK, None, "total", spy, "total", window=5)
    assert (empty.last, empty.relative, empty.trend, empty.direction) == (None, None, None, None)
    assert set(empty.returns.values()) == {None}
    alone = _row(XLK, spy, "total", None, "total", window=5)
    assert alone.relative is None
    assert alone.returns["1W"] is not None
    # Fewer shared days than the window: no trend.
    short = _row(XLK, spy, "total", spy.take(slice(-3, None)), "total", window=5)
    assert short.trend is None
