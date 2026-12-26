"""Property tests for LK1's money flow indicators: no lookahead, bounds and invariants."""

from __future__ import annotations

import numpy as np
from hypothesis import example, given, settings
from hypothesis import strategies as st

from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame, FloatArray
from tests.golden.harness import check_no_lookahead
from tests.property.test_bands_oscillators_properties import bars

PARAMS: dict[str, dict[str, object]] = {
    "accdist": {},
    "cmf": {"length": 4},
    "chaikin_osc": {"fast_length": 2, "slow_length": 5},
    "efi": {"length": 3},
    "klinger": {"fast_length": 2, "slow_length": 5, "signal_length": 3},
}


@settings(max_examples=40, deadline=None)
@given(data=st.data(), frame=bars(), indicator=st.sampled_from(sorted(PARAMS)))
def test_no_lookahead(data: st.DataObject, frame: BarFrame, indicator: str) -> None:
    ks = data.draw(st.lists(st.integers(0, len(frame) - 1), min_size=1, max_size=4, unique=True))
    check_no_lookahead(CATALOG[indicator], frame, PARAMS[indicator], ks)


def _narrow() -> BarFrame:
    """Four closes at the high of a range of 1e-5 (the nightly search's case of 2026-12-24,
    FLAKES.md): the close location is 1, computed to about 1e-11."""
    close = np.ones(4)
    low = close - 1e-5
    return BarFrame.from_columns(
        time=np.arange(4) * 3_600, open=low, high=close, low=low, close=close, volume=close
    )


EPS = float(np.finfo(np.float64).eps)


def _location_error(frame: BarFrame) -> FloatArray:
    """How far rounding can take a close location out of -1 to +1: the rounding of a price, over
    the bar's range, so a narrow range is known less exactly than a wide one."""
    span = frame.high - frame.low
    size = 4 * EPS * (np.abs(frame.high) + np.abs(frame.low))
    return 1e-12 + np.divide(size, span, out=np.zeros_like(span), where=span > 0)


@given(frame=bars())
@example(frame=_narrow())
def test_accdist_moves_by_at_most_the_volume(frame: BarFrame) -> None:
    """Each step is the close location (-1 to +1, for low <= close <= high) times the volume. A step
    is read back from the running total, so the total's own rounding is allowed too."""
    ad = CATALOG["accdist"].run(frame, {})["ad"]
    step = np.diff(ad, prepend=0.0)
    total = 2 * EPS * np.abs(ad).max()
    assert (np.abs(step) <= frame.volume * (1 + _location_error(frame)) + total).all()
    assert (step[frame.high == frame.low] == 0).all()


@given(frame=bars())
@example(frame=_narrow())
def test_cmf_is_within_minus_one_and_one(frame: BarFrame) -> None:
    """An average of close locations, so no further out than the least exact of them."""
    cmf = CATALOG["cmf"].run(frame, PARAMS["cmf"])["cmf"]
    valid = cmf[~np.isnan(cmf)]
    assert (np.abs(valid) <= 1 + _location_error(frame).max()).all()


@given(frame=bars())
def test_cmf_has_no_value_without_volume(frame: BarFrame) -> None:
    """A window with no volume at all has no CMF (never 0)."""
    cmf = CATALOG["cmf"].run(frame, PARAMS["cmf"])["cmf"]
    n = int(PARAMS["cmf"]["length"])  # pyright: ignore[reportArgumentType]
    for t in range(n - 1, len(frame)):
        if frame.volume[t - n + 1 : t + 1].sum() == 0:
            assert np.isnan(cmf[t])


@given(frame=bars())
def test_a_later_start_shifts_the_ad_line_by_a_constant(frame: BarFrame) -> None:
    """Dropping the first bar shifts the A/D line by bar 0's flow, a constant that cancels in the
    Chaikin Oscillator's difference of averages."""
    if len(frame) < 3:
        return
    ad = CATALOG["accdist"].run(frame, {})["ad"]
    later = CATALOG["accdist"].run(frame.take(slice(1, None)), {})["ad"]
    np.testing.assert_allclose(ad[1:] - later, ad[0], rtol=1e-9, atol=1e-6)


@given(frame=bars())
def test_efi_is_zero_on_a_flat_close(frame: BarFrame) -> None:
    flat = BarFrame.from_columns(
        time=frame.time,
        open=frame.open,
        high=frame.high,
        low=frame.low,
        close=np.full(len(frame), 50.0),
        volume=frame.volume,
    )
    efi = CATALOG["efi"].run(flat, PARAMS["efi"])["efi"]
    assert (efi[~np.isnan(efi)] == 0).all()


@given(frame=bars())
def test_klinger_of_equal_lengths_is_zero(frame: BarFrame) -> None:
    out = CATALOG["klinger"].run(frame, {"fast_length": 4, "slow_length": 4, "signal_length": 2})
    for name in ("kvo", "signal"):
        y = out[name]
        assert (y[~np.isnan(y)] == 0).all()
