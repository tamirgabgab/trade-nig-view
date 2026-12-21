"""TA-Lib vs LK1's money flow indicators, the second reference.

``AD`` agrees on every bar (both sum from bar 0, a bar with no range adds 0). ``ADOSC`` seeds both
EMAs with the first A/D value where we seed with an SMA (as every EMA here, TradingView's way):
the two agree once the seeds have faded, so the check starts at ``CONVERGED`` bars, where
:math:`(1 - 2/(s+1))^k` of the slow EMA's seed error is below ``1e-12`` of the line, and the
tolerance is relative to the A/D line's scale (an oscillator crossing 0 has no relative scale of its
own). TA-Lib has no CMF, Force Index or Klinger (their golden models cover every bar).
"""

from __future__ import annotations

import numpy as np
import pytest

from app.indicators.accdist import accdist
from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame, FloatArray
from tests.golden.harness import compare, golden_frames
from tests.golden.talib_ref import load_talib

talib, reason = load_talib()
pytestmark = pytest.mark.skipif(talib is None, reason=reason)

FRAMES = golden_frames()
DATA = sorted(FRAMES)
#: Bars per unit of the slow length after which ADOSC's seed error has faded (module docstring).
CONVERGED = 15


def _hlcv(frame: BarFrame) -> tuple[FloatArray, FloatArray, FloatArray, FloatArray]:
    c = np.ascontiguousarray
    return c(frame.high), c(frame.low), c(frame.close), c(frame.volume)


@pytest.mark.parametrize("data", DATA)
def test_accdist_matches_talib_on_every_bar(data: str) -> None:
    assert talib is not None
    frame = FRAMES[data]
    compare(CATALOG["accdist"].run(frame, {})["ad"], talib.AD(*_hlcv(frame)))


@pytest.mark.parametrize("lengths", [(3, 10), (2, 20)])
@pytest.mark.parametrize("data", DATA)
def test_chaikin_osc_matches_talib_once_the_seeds_fade(lengths: tuple[int, int], data: str) -> None:
    assert talib is not None
    frame = FRAMES[data]
    fast, slow = lengths
    ours = CATALOG["chaikin_osc"].run(frame, {"fast_length": fast, "slow_length": slow})["osc"]
    theirs = talib.ADOSC(*_hlcv(frame), fast, slow)
    start = CONVERGED * slow
    assert len(frame) > start
    scale = float(np.abs(accdist(frame)).max())
    np.testing.assert_allclose(ours[start:], theirs[start:], rtol=1e-9, atol=1e-12 * scale)
