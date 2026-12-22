"""TA-Lib vs LK3's classic momentum indicators, the second reference.

``ULTOSC`` agrees on every bar. ``STOCHRSI`` is TA-Lib's ``STOCHF`` of its ``RSI``: no smoothing of
K, so it is compared with K smoothing 1 (D is the SMA of K in both) from where D starts (TA-Lib
starts K there too), and as for the RSI and the
Stochastic, where a window has no range we have ``NaN`` and TA-Lib a number, so only our values
are compared. TA-Lib's ``TRIX`` (the percent change of a triple EMA of the price, not of its log)
and ``CMO`` (Wilder-smoothed gains and losses, not plain sums) are other definitions; KST, Coppock
and the Chandelier Exit are not in TA-Lib. Their golden models cover every bar.
"""

from __future__ import annotations

import numpy as np
import pytest

from app.indicators.catalog import CATALOG
from tests.golden.harness import compare, golden_frames
from tests.golden.talib_ref import load_talib

talib, reason = load_talib()
pytestmark = pytest.mark.skipif(talib is None, reason=reason)

FRAMES = golden_frames()
DATA = sorted(FRAMES)


@pytest.mark.parametrize("lengths", [(14, 14, 3), (5, 9, 2)])
@pytest.mark.parametrize("data", DATA)
def test_stoch_rsi_matches_talib(lengths: tuple[int, int, int], data: str) -> None:
    assert talib is not None
    frame = FRAMES[data]
    r, n, sd = lengths
    params = {
        "rsi_length": r,
        "stoch_length": n,
        "k_smoothing": 1,
        "d_smoothing": sd,
        "source": "close",
    }
    out = CATALOG["stoch_rsi"].run(frame, params)
    k, d = talib.STOCHRSI(np.ascontiguousarray(frame.close), r, n, sd, 0)
    start = CATALOG["stoch_rsi"].warmup(params)  # TA-Lib starts K where D starts
    for ours, theirs in ((out["k"][start:], k[start:]), (out["d"][start:], d[start:])):
        assert not (np.isnan(theirs) & ~np.isnan(ours)).any()
        ok = ~np.isnan(ours)
        assert ok.sum() > len(ours) // 2
        compare(ours[ok], theirs[ok].tolist())


@pytest.mark.parametrize("lengths", [(7, 14, 28), (2, 5, 9)])
@pytest.mark.parametrize("data", DATA)
def test_ultimate_matches_talib_on_every_bar(lengths: tuple[int, int, int], data: str) -> None:
    assert talib is not None
    frame = FRAMES[data]
    params: dict[str, object] = dict(
        zip(("fast_length", "middle_length", "slow_length"), lengths, strict=True)
    )
    c = np.ascontiguousarray
    theirs = talib.ULTOSC(c(frame.high), c(frame.low), c(frame.close), *lengths)
    compare(CATALOG["ultimate"].run(frame, params)["uo"], theirs.tolist())
