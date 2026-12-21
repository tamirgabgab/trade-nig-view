"""Property tests for LK3's classic momentum indicators: no lookahead, bounds and the Chandelier
Exit's line and signals."""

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
    "stoch_rsi": {
        "rsi_length": 3,
        "stoch_length": 3,
        "k_smoothing": 2,
        "d_smoothing": 2,
        "source": "close",
    },
    "trix": {"length": 2},
    "kst": {
        **{f"roc{i}_length": i for i in range(1, 5)},
        **{f"sma{i}_length": 2 for i in range(1, 5)},
        "signal_length": 2,
    },
    "coppock": {"wma_length": 3, "long_length": 4, "short_length": 2, "source": "close"},
    "cmo": {"length": 3, "source": "close"},
    "ultimate": {"fast_length": 2, "middle_length": 3, "slow_length": 5},
    "chandelier": {"length": 3, "mult": 1.0, "use_close": True},
}
EPS = 1e-9


@settings(max_examples=40, deadline=None)
@given(data=st.data(), frame=bars(), indicator=st.sampled_from(sorted(PARAMS)))
def test_no_lookahead(data: st.DataObject, frame: BarFrame, indicator: str) -> None:
    ks = data.draw(st.lists(st.integers(0, len(frame) - 1), min_size=1, max_size=4, unique=True))
    check_no_lookahead(CATALOG[indicator], frame, PARAMS[indicator], ks)


@given(frame=bars(), indicator=st.sampled_from(["stoch_rsi", "ultimate"]))
def test_bounded_oscillators_are_within_0_and_100(frame: BarFrame, indicator: str) -> None:
    for y in CATALOG[indicator].run(frame, PARAMS[indicator]).values():
        valid = y[~np.isnan(y)]
        assert ((valid >= -EPS) & (valid <= 100 + EPS)).all()


@given(frame=bars())
def test_cmo_is_within_minus_100_and_100(frame: BarFrame) -> None:
    cmo = CATALOG["cmo"].run(frame, PARAMS["cmo"])["cmo"]
    valid = cmo[~np.isnan(cmo)]
    assert ((valid >= -100 - EPS) & (valid <= 100 + EPS)).all()


@given(frame=bars())
def test_chandelier_draws_one_line_for_its_direction(frame: BarFrame) -> None:
    """Long where the direction is +1, short where it is -1, and a signal exactly where the
    direction changes (it starts long, Pine's ``var int dir = 1``: a first bar short is a Sell)."""
    out = CATALOG["chandelier"].run(frame, PARAMS["chandelier"])
    d = out["direction"]
    np.testing.assert_array_equal(~np.isnan(out["long"]), d == 1)
    np.testing.assert_array_equal(~np.isnan(out["short"]), d == -1)
    before = np.concatenate([[1.0], d[:-1]])
    before[np.isnan(before)] = 1.0
    flips = ~np.isnan(d) & (d != before)
    np.testing.assert_array_equal(~np.isnan(out["signals"]), flips)
    assert (out["signals"][flips] == d[flips]).all()
