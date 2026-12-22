"""Property tests for LK2's squeeze and trend-quality indicators: no lookahead, bounds and the
Squeeze's dots."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.indicators.catalog import CATALOG
from app.indicators.registry import Params
from app.models.bars import BarFrame
from tests.golden.harness import check_no_lookahead
from tests.property.test_bands_oscillators_properties import bars

PARAMS: dict[str, Params] = {
    "squeeze": {"length": 4, "mult": 2.0, "kc_length": 5, "kc_mult": 1.5, "use_true_range": True},
    "chop": {"length": 4},
    "vortex": {"length": 3},
    "efficiency_ratio": {"length": 3, "source": "close"},
}
EPS = 1e-12


@settings(max_examples=40, deadline=None)
@given(data=st.data(), frame=bars(), indicator=st.sampled_from(sorted(PARAMS)))
def test_no_lookahead(data: st.DataObject, frame: BarFrame, indicator: str) -> None:
    ks = data.draw(st.lists(st.integers(0, len(frame) - 1), min_size=1, max_size=4, unique=True))
    check_no_lookahead(CATALOG[indicator], frame, PARAMS[indicator], ks)


@given(frame=bars())
def test_efficiency_ratio_is_within_zero_and_one(frame: BarFrame) -> None:
    """The net move never exceeds the path walked (triangle inequality)."""
    er = CATALOG["efficiency_ratio"].run(frame, PARAMS["efficiency_ratio"])["er"]
    valid = er[~np.isnan(er)]
    assert ((valid >= 0) & (valid <= 1 + EPS)).all()


@given(frame=bars())
def test_choppiness_is_not_negative(frame: BarFrame) -> None:
    """The true ranges summed over the window cover at least the window's high-low span."""
    chop = CATALOG["chop"].run(frame, PARAMS["chop"])["chop"]
    assert (chop[~np.isnan(chop)] >= -EPS).all()


@given(frame=bars())
def test_vortex_lines_are_not_negative(frame: BarFrame) -> None:
    out = CATALOG["vortex"].run(frame, PARAMS["vortex"])
    for y in out.values():
        assert (y[~np.isnan(y)] >= 0).all()


@given(frame=bars())
def test_squeeze_has_one_dot_per_state(frame: BarFrame) -> None:
    """The state is -1, 0 or 1, and exactly one of the three dots shows it."""
    out = CATALOG["squeeze"].run(frame, PARAMS["squeeze"])
    state = out["state"]
    assert set(np.unique(state[~np.isnan(state)])) <= {-1.0, 0.0, 1.0}
    shown = np.stack([~np.isnan(out[name]) for name in ("on", "mixed", "off")]).sum(axis=0)
    assert np.array_equal(shown, (~np.isnan(state)).astype(int))
    for name, value in (("on", 1.0), ("mixed", 0.0), ("off", -1.0)):
        assert (state[~np.isnan(out[name])] == value).all()
