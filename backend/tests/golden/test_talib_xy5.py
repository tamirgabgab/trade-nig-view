"""TA-Lib vs XY5's and XY6's indicators (ADR 0177), the second reference.

ROC, Williams %R, CCI and Aroon have no seed: they agree from their first value, but where a flat
window gives TA-Lib 0 and us NaN (as Pine's ``na``). MFI agrees but on windows holding a bar whose
typical price moved by a rounding error only (TA-Lib's build sees no change there, Pine's double
arithmetic and ours a rise of one ulp), and TA-Lib gives 0 where the window's money flow is under
1. Ichimoku has no TA-Lib function (its golden model covers every bar).

Parabolic SAR differs by design (a written reason, so a looser check): TA-Lib decides the first
trend from bars 0-1's directional movement and tests the penetration AFTER clamping the SAR to the
two previous bars' extremes, Pine (and we) BEFORE; so on a bar where only the unclamped SAR crosses
the price, Pine flips and TA-Lib does not, and the two run apart until a later flip brings them
back together. The check: they agree on most bars, and every stretch apart ends.
"""

from __future__ import annotations

import numpy as np
import pytest

from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame, FloatArray
from tests.golden.harness import compare, golden_frames
from tests.golden.talib_ref import load_talib

talib, reason = load_talib()
pytestmark = pytest.mark.skipif(talib is None, reason=reason)

FRAMES = golden_frames()
DATA = sorted(FRAMES)
#: A typical price moved by less than this share of itself counts as unchanged (a rounding error).
ROUNDING = 1e-9
#: SAR: the least share of bars that agree, and the longest stretch apart (bars).
SAR_AGREE, SAR_APART = 0.85, 150


def _hlc(frame: BarFrame) -> tuple[FloatArray, FloatArray, FloatArray]:
    return (
        np.ascontiguousarray(frame.high),
        np.ascontiguousarray(frame.low),
        np.ascontiguousarray(frame.close),
    )


def _where_ours(ours: FloatArray, theirs: FloatArray, atol: float = 1e-12) -> None:
    """Equal wherever we have a value; where we have none, TA-Lib's is 0 (a flat window) or none."""
    have = ~np.isnan(ours)
    np.testing.assert_allclose(ours[have], theirs[have], rtol=1e-9, atol=atol)
    gone = np.isnan(ours) & ~np.isnan(theirs)
    np.testing.assert_array_equal(theirs[gone], 0.0)


@pytest.mark.parametrize("length", [9, 1, 50])
@pytest.mark.parametrize("data", DATA)
def test_roc_matches_talib(length: int, data: str) -> None:
    assert talib is not None
    frame = FRAMES[data]
    ours = CATALOG["roc"].run(frame, {"length": length})["roc"]
    compare(ours, talib.ROC(np.ascontiguousarray(frame.close), length))


@pytest.mark.parametrize("length", [14, 2, 50])
@pytest.mark.parametrize("data", DATA)
def test_willr_matches_talib(length: int, data: str) -> None:
    assert talib is not None
    frame = FRAMES[data]
    ours = CATALOG["willr"].run(frame, {"length": length})["percent_r"]
    _where_ours(ours, talib.WILLR(*_hlc(frame), length))


@pytest.mark.parametrize("length", [20, 5, 100])
@pytest.mark.parametrize("data", DATA)
def test_cci_matches_talib(length: int, data: str) -> None:
    assert talib is not None
    frame = FRAMES[data]
    ours = CATALOG["cci"].run(frame, {"length": length, "ma_type": "none"})["cci"]
    # atol 1e-9 (a written reason): where the price sits on its mean, x - mean cancels to a few
    # ulps of the price, divided by 0.015 MD (CCIs of order 100 come from it); TA-Lib sums the
    # window in another order and gets exactly 0 there. The golden model holds 1e-12.
    _where_ours(ours, talib.CCI(*_hlc(frame), length), atol=1e-9)


@pytest.mark.parametrize("length", [14, 2, 25])  # TA-Lib: at least 2
@pytest.mark.parametrize("data", DATA)
def test_aroon_matches_talib(length: int, data: str) -> None:
    assert talib is not None
    frame = FRAMES[data]
    ours = CATALOG["aroon"].run(frame, {"length": length})
    down, up = talib.AROON(*_hlc(frame)[:2], length)
    compare(ours["up"], up)
    compare(ours["down"], down)


@pytest.mark.parametrize("length", [14, 5, 40])
@pytest.mark.parametrize("data", DATA)
def test_mfi_matches_talib_but_on_rounding_ties(length: int, data: str) -> None:
    assert talib is not None
    frame = FRAMES[data]
    if not frame.volume.any():
        pytest.skip("no volume: no MFI (all NaN, tested in the unit tests)")
    ours = CATALOG["mfi"].run(frame, {"length": length})["mfi"]
    theirs = talib.MFI(*_hlc(frame), np.ascontiguousarray(frame.volume), length)
    p = (frame.high + frame.low + frame.close) / 3
    tie = np.concatenate(([False], np.abs(np.diff(p)) <= ROUNDING * p[1:]))
    # a window (bars t - n + 1 .. t) without a rounding tie
    clean = np.convolve(tie, np.ones(length), mode="full")[: len(p)] == 0
    keep = clean & ~np.isnan(ours) & ~np.isnan(theirs)
    assert keep.sum() > len(p) // 5
    compare(ours[keep], theirs[keep])


@pytest.mark.parametrize("factors", [(0.02, 0.02, 0.2), (0.01, 0.01, 0.1)])
@pytest.mark.parametrize("data", DATA)
def test_psar_agrees_with_talib_but_where_the_clamp_order_differs(
    factors: tuple[float, float, float], data: str
) -> None:
    assert talib is not None
    frame = FRAMES[data]
    start, inc, cap = factors
    ours = CATALOG["psar"].run(frame, {"start": start, "increment": inc, "maximum": cap})["sar"]
    high, low, _close = _hlc(frame)
    theirs = np.abs(talib.SAREXT(high, low, 0.0, 0.0, start, inc, cap, start, inc, cap))
    same = np.isclose(ours, theirs, rtol=1e-9, atol=1e-12)
    same[:2] = True  # bar 0 has no SAR; bar 1 is each one's own first trend
    assert same.mean() >= SAR_AGREE
    edges = np.flatnonzero(np.diff(np.concatenate(([1], same.astype(np.int8), [1]))))
    apart = edges[1::2] - edges[::2]
    assert apart.max(initial=0) <= SAR_APART
