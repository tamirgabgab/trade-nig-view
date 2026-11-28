"""Calendar indicator properties (C0): no lookahead and the golden model on random dates and
calendars, values in their ranges."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.indicators.calendar import SPEC
from app.models.bars import SECONDS_PER_DAY, BarFrame
from tests.golden.harness import check_no_lookahead, compare
from tests.golden.test_golden_calendar import golden

FIRST, LAST = 7336, 20_780  # 1990-02-01 .. 2026-11-23: the golden asks XNYS from 1990-01-02


@settings(max_examples=60, deadline=None)
@given(
    gaps=st.lists(st.integers(1, 40), min_size=2, max_size=60),
    start=st.integers(FIRST, LAST - 2_500),
    name=st.sampled_from(["nyse", "tase", "weekdays"]),
    data=st.data(),
)
def test_random_days(gaps: list[int], start: int, name: str, data: st.DataObject) -> None:
    days = np.cumsum([start, *gaps])
    f = BarFrame.from_columns(days * SECONDS_PER_DAY, *([np.ones(len(days))] * 4))
    params = {"calendar": name}
    out = SPEC.run(f, params)
    for output, values in golden(f, name).items():
        compare(out[output], values)
    assert set(out["weekday"].tolist()) <= set(range(1, 8))
    assert ((out["trading_day"] >= 0) & (out["trading_days_left"] >= 0)).all()
    ks = data.draw(st.lists(st.integers(0, len(days) - 1), min_size=1, max_size=4))
    check_no_lookahead(SPEC, f, params, ks)
