"""Property tests for XY5's and XY6's indicators (ADR 0177): no lookahead, bounds and invariants."""

from __future__ import annotations

import numpy as np
from hypothesis import example, given, settings
from hypothesis import strategies as st
from numpy.lib.stride_tricks import sliding_window_view

from app.indicators import core
from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame
from tests.golden.harness import check_no_lookahead
from tests.property.test_bands_oscillators_properties import bars

PARAMS: dict[str, dict[str, object]] = {
    "ichimoku": {"conversion_length": 3, "base_length": 5, "span_b_length": 8, "displacement": 4},
    "psar": {"start": 0.05, "increment": 0.05, "maximum": 0.3},
    "aroon": {"length": 5},
    "cci": {"length": 6, "ma_length": 3},
    "mfi": {"length": 4},
    "willr": {"length": 5},
    "roc": {"length": 3},
}


def _ks(data: st.DataObject, frame: BarFrame) -> list[int]:
    return data.draw(st.lists(st.integers(0, len(frame) - 1), min_size=1, max_size=4, unique=True))


@settings(max_examples=40, deadline=None)
@given(data=st.data(), frame=bars(), indicator=st.sampled_from(sorted(PARAMS)))
def test_no_lookahead(data: st.DataObject, frame: BarFrame, indicator: str) -> None:
    check_no_lookahead(CATALOG[indicator], frame, PARAMS[indicator], _ks(data, frame))


def _valid(x: np.ndarray) -> np.ndarray:
    return x[~np.isnan(x)]


def _falling_below_zero() -> BarFrame:
    """Closes falling by 1 to 0 with a low under zero: the last typical prices are negative
    (the nightly search's case of 2026-12-18, FLAKES.md)."""
    close = np.array([6.0, 5.0, 4.0, 3.0, 2.0, 1.0, 0.0])
    low = np.array([2.0, 1.0, 0.0, -1.0, -2.0, -3.0, -0.5])
    return BarFrame.from_columns(
        time=np.arange(7) * 3_600, open=close, high=close, low=low, close=close, volume=np.ones(7)
    )


@settings(max_examples=60, deadline=None)
@given(frame=bars())
@example(frame=_falling_below_zero())
def test_bounded_oscillators_stay_in_their_range(frame: BarFrame) -> None:
    """MFI is within 0 to 100 where every typical price of its window (and the bar before) is
    positive: a negative price makes a negative money flow, which can take the MFI out of the range,
    as Pine's ``ta.mfi`` (prices below zero are real: CL=F on 2020-04-20; the user's decision
    2026-12-18, FLAKES.md)."""
    n = 4
    mfi = CATALOG["mfi"].run(frame, PARAMS["mfi"])["mfi"]
    p = core.source(frame, "hlc3")
    if len(p) > n:
        positive = sliding_window_view(p > 0, n + 1).all(axis=1)
        positive = np.concatenate([np.zeros(n, bool), positive])
        mfi = _valid(mfi[positive])
        assert ((mfi >= 0) & (mfi <= 100)).all()
    r = _valid(CATALOG["willr"].run(frame, PARAMS["willr"])["percent_r"])
    assert ((r >= -100 - 1e-9) & (r <= 1e-9)).all()
    aroon = CATALOG["aroon"].run(frame, PARAMS["aroon"])
    for name in ("up", "down"):
        values = _valid(aroon[name])
        assert ((values >= 0) & (values <= 100)).all()
        assert np.allclose(values * 5 / 100, np.round(values * 5 / 100))  # whole bars of 5


@settings(max_examples=60, deadline=None)
@given(frame=bars())
def test_mfi_has_no_value_without_volume(frame: BarFrame) -> None:
    """A window with no volume at all has no MFI (never 0 or 50)."""
    mfi = CATALOG["mfi"].run(frame, PARAMS["mfi"])["mfi"]
    n = 4
    for t in range(n, len(frame)):
        if not frame.volume[t - n + 1 : t + 1].any():
            assert np.isnan(mfi[t])


@settings(max_examples=60, deadline=None)
@given(frame=bars())
def test_psar_is_never_inside_the_bar_that_it_trails(frame: BarFrame) -> None:
    """In an up trend the SAR is at or under the bar's low, in a down trend at or over its high:
    the SAR of every bar is outside that bar's range or on its edge."""
    sar = CATALOG["psar"].run(frame, PARAMS["psar"])["sar"]
    t = np.flatnonzero(~np.isnan(sar))
    inside = (sar[t] > frame.low[t] + 1e-9) & (sar[t] < frame.high[t] - 1e-9)
    assert not inside.any()


@settings(max_examples=60, deadline=None)
@given(frame=bars())
def test_ichimoku_cloud_under_the_bar_is_the_spans_drawn_there(frame: BarFrame) -> None:
    """The cloud read by rules under bar t is the leading spans computed at t - (d - 1): the line
    the chart draws over bar t, with no value read after it."""
    out = CATALOG["ichimoku"].run(frame, PARAMS["ichimoku"])
    d = 3
    for name in ("a", "b"):
        np.testing.assert_array_equal(out[f"cloud_{name}"][d:], out[f"span_{name}"][:-d])
        assert np.isnan(out[f"cloud_{name}"][:d]).all()
    lo = np.minimum(out["tenkan"], out["kijun"])
    hi = np.maximum(out["tenkan"], out["kijun"])
    a = out["span_a"]
    ok = ~np.isnan(a)
    assert (lo[ok] <= a[ok] + 1e-9).all()
    assert (a[ok] <= hi[ok] + 1e-9).all()


def _cci_conditioning(frame: BarFrame, n: int) -> np.ndarray:
    """|mean| / mean absolute deviation of each CCI window of hlc3 (NaN before the first): the
    factor by which a price's rounding error grows in the CCI."""
    windows = sliding_window_view(core.source(frame, "hlc3"), n)
    mean = windows.mean(axis=1)
    md = np.abs(windows - mean[:, None]).mean(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):  # a flat window has no CCI to compare
        return np.concatenate([np.full(n - 1, np.nan), np.abs(mean) / md])


def _nearly_flat() -> BarFrame:
    """Five equal bars after one whose high is 6e-8 above them (the nightly search's case of
    2026-12-18, FLAKES.md): the CCI is -40, computed to about 3e-6."""
    flat = np.full(6, 100.0)
    high = flat.copy()
    high[0] = 100.00000005960464
    return BarFrame.from_columns(
        time=np.arange(6) * 3_600, open=flat, high=high, low=flat, close=flat, volume=flat * 0
    )


@settings(max_examples=60, deadline=None)
@given(frame=bars(), shift=st.floats(-50.0, 50.0), scale=st.floats(0.5, 4.0))
@example(frame=_nearly_flat(), shift=0.0, scale=3.0)
def test_cci_and_willr_ignore_the_price_level_and_scale(
    frame: BarFrame, shift: float, scale: float
) -> None:
    """Both measure the price against its own window: an affine change of every price (a positive
    scale) leaves them unchanged.

    The CCI's tolerance follows its window: the rounding of a price (a relative 1.1e-16) reaches
    the CCI multiplied by the window's |mean| / deviation (``_cci_conditioning``), so a nearly flat
    window is compared to 100 times that, and a usual one to 1e-6 (the nightly search's case of
    2026-12-18, FLAKES.md)."""
    moved = BarFrame.from_columns(
        time=frame.time,
        open=frame.open * scale + shift,
        high=frame.high * scale + shift,
        low=frame.low * scale + shift,
        close=frame.close * scale + shift,
        volume=frame.volume,
    )
    for indicator, output in (("cci", "cci"), ("willr", "percent_r")):
        params = (
            {**PARAMS[indicator], "ma_type": "none"} if indicator == "cci" else PARAMS[indicator]
        )
        before = CATALOG[indicator].run(frame, params)[output]
        after = CATALOG[indicator].run(moved, params)[output]
        both = ~np.isnan(before) & ~np.isnan(after)
        if not both.any():
            continue
        rtol = np.full(len(frame), 1e-6)
        if indicator == "cci":
            worst = np.fmax(_cci_conditioning(frame, 6), _cci_conditioning(moved, 6))
            rtol = np.fmax(rtol, 100 * np.finfo(float).eps * worst)
        error = np.abs(after[both] - before[both])
        assert (error <= 1e-6 + rtol[both] * np.abs(before[both])).all()
