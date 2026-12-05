"""Properties of ``espp_price``: no lookahead (the daily bars cut at the prefix too), agreement
with the golden model on random bars, P_t <= (1-d) S_t, and P_t falling as d grows."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.indicators.catalog import CATALOG
from app.indicators.espp_price import SOURCES, espp_source
from app.models.bars import SECONDS_PER_DAY, BarFrame
from tests.golden.equity_models import golden_espp_price
from tests.golden.harness import check_no_lookahead, compare
from tests.property.test_structure_properties import timed_bars

SPEC = CATALOG["espp_price"]
PARAMS = st.fixed_dictionaries(
    {
        "discount": st.floats(0.0, 50.0),
        "lookback_months": st.integers(1, 60),
        "source": st.sampled_from(SOURCES),
        "rsu_line": st.booleans(),
        "rsu_source": st.sampled_from(SOURCES),
    }
)


def _daily(frame: BarFrame) -> BarFrame:
    """Daily bars a day apart, covering the frame's days, with their own prices."""
    first = int(frame.time[0]) // SECONDS_PER_DAY - 60
    last = int(frame.time[-1]) // SECONDS_PER_DAY
    n = last - first + 1
    close = 50.0 + np.sin(np.arange(n))
    return BarFrame.from_columns(
        time=(first + np.arange(n)) * SECONDS_PER_DAY,
        open=close,
        high=close + 1,
        low=close - 1,
        close=close,
    )


@settings(max_examples=60, deadline=None)
@given(data=st.data(), frame=timed_bars(), params=PARAMS)
def test_no_lookahead_and_golden(
    data: st.DataObject, frame: BarFrame, params: dict[str, object]
) -> None:
    frame = frame.with_session(None)  # the bars' own UTC days
    ks = data.draw(st.lists(st.integers(0, len(frame) - 1), min_size=1, max_size=4, unique=True))
    check_no_lookahead(SPEC, frame, params, ks)
    out = SPEC.run(frame, params)
    want, _ = golden_espp_price(
        frame.time.tolist(),
        espp_source(frame, str(params["source"])).tolist(),
        float(params["discount"]) / 100,  # type: ignore[arg-type]
        int(params["lookback_months"]),  # type: ignore[call-overload]
    )
    compare(out["price"], want)


@settings(max_examples=40, deadline=None)
@given(data=st.data(), frame=timed_bars(), source=st.sampled_from(SOURCES))
def test_rsu_line_no_lookahead_with_daily_bars_cut_at_the_prefix(
    data: st.DataObject, frame: BarFrame, source: str
) -> None:
    frame = frame.with_session(None)
    daily = _daily(frame)
    params = {"rsu_line": True, "rsu_source": source}
    full = SPEC.run(frame, params, daily)["rsu"]
    for k in data.draw(st.lists(st.integers(0, len(frame) - 1), min_size=1, max_size=4)):
        last_day = int(frame.time[k]) // SECONDS_PER_DAY
        cut = daily.take(daily.time // SECONDS_PER_DAY <= last_day)
        prefix = SPEC.run(frame.take(slice(0, k + 1)), params, cut)["rsu"]
        np.testing.assert_allclose(prefix[k], full[k], rtol=1e-12, atol=1e-12, equal_nan=True)


def _positive(frame: BarFrame) -> BarFrame:
    """The bars lifted so every price is at least 1 (a share price is positive)."""
    lift = max(0.0, 1.0 - float(frame.low.min()))
    return replace(
        frame,
        open=frame.open + lift,
        high=frame.high + lift,
        low=frame.low + lift,
        close=frame.close + lift,
    )


@settings(max_examples=60, deadline=None)
@given(
    frame=timed_bars(),
    d1=st.floats(0.0, 50.0),
    d2=st.floats(0.0, 50.0),
    months=st.integers(1, 24),
    source=st.sampled_from(SOURCES),
)
def test_price_is_at_most_the_discounted_source_and_falls_with_the_discount(
    frame: BarFrame, d1: float, d2: float, months: int, source: str
) -> None:
    lo, hi = sorted((d1, d2))
    frame = _positive(frame)
    base = {"lookback_months": months, "source": source}
    p_lo = SPEC.run(frame, {**base, "discount": lo})["price"]
    p_hi = SPEC.run(frame, {**base, "discount": hi})["price"]
    s = espp_source(frame, source)
    ok = ~np.isnan(p_lo)
    assert np.array_equal(ok, ~np.isnan(p_hi))
    assert (p_lo[ok] <= (1 - lo / 100) * s[ok] * (1 + 1e-12)).all()
    assert (p_hi[ok] <= p_lo[ok] * (1 + 1e-12)).all()
