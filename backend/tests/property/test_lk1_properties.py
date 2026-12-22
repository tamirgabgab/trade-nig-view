"""Property tests for LK1's money flow indicators: no lookahead, bounds and invariants."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame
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


@given(frame=bars())
def test_accdist_moves_by_at_most_the_volume(frame: BarFrame) -> None:
    """Each step is the close location (-1 to +1, for low <= close <= high) times the volume."""
    ad = CATALOG["accdist"].run(frame, {})["ad"]
    step = np.diff(ad, prepend=0.0)
    assert (np.abs(step) <= frame.volume * (1 + 1e-12)).all()
    assert (step[frame.high == frame.low] == 0).all()


@given(frame=bars())
def test_cmf_is_within_minus_one_and_one(frame: BarFrame) -> None:
    cmf = CATALOG["cmf"].run(frame, PARAMS["cmf"])["cmf"]
    valid = cmf[~np.isnan(cmf)]
    assert ((valid >= -1 - 1e-12) & (valid <= 1 + 1e-12)).all()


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
