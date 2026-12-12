"""TA-Lib vs QB6's indicators (ADR 0150), the second reference, on the converged region.

TA-Lib seeds Wilder's sums (``PLUS_DI``, ``MINUS_DI``, ``ADX``) and its ATR one bar later than
Pine's RMA (its first true range is on bar 1): the values agree once the seeds have faded, after
``CONVERGED`` bars (the seed weight under :math:`e^{-650/14}`), as for ATR and MACD.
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
CONVERGED = 650


def _hlc(frame: BarFrame) -> tuple[FloatArray, FloatArray, FloatArray]:
    return (
        np.ascontiguousarray(frame.high),
        np.ascontiguousarray(frame.low),
        np.ascontiguousarray(frame.close),
    )


@pytest.mark.parametrize("length", [14, 7, 25])
@pytest.mark.parametrize("data", DATA)
def test_dmi_matches_talib_after_convergence(length: int, data: str) -> None:
    assert talib is not None
    frame = FRAMES[data]
    ours = CATALOG["adx"].run(frame, {"di_length": length, "adx_length": length})
    hlc = _hlc(frame)
    for name, theirs in (
        ("plus_di", talib.PLUS_DI(*hlc, length)),
        ("minus_di", talib.MINUS_DI(*hlc, length)),
        ("adx", talib.ADX(*hlc, length)),
    ):
        compare(ours[name][CONVERGED:], theirs[CONVERGED:].tolist())


@pytest.mark.parametrize(("length", "mult", "atr_length"), [(20, 2.0, 10), (10, 1.5, 20)])
@pytest.mark.parametrize("data", DATA)
def test_keltner_matches_talib_ema_and_atr(
    length: int, mult: float, atr_length: int, data: str
) -> None:
    """The channel is TA-Lib's EMA plus and minus ``mult`` of its ATR (no Keltner in TA-Lib)."""
    assert talib is not None
    frame = FRAMES[data]
    ours = CATALOG["keltner"].run(frame, {"length": length, "mult": mult, "atr_length": atr_length})
    ema = talib.EMA(np.ascontiguousarray(frame.close), length)
    atr = talib.ATR(*_hlc(frame), atr_length)
    compare(ours["basis"], ema.tolist())  # the same SMA seed: every bar
    compare(ours["upper"][CONVERGED:], (ema + mult * atr)[CONVERGED:].tolist())
    compare(ours["lower"][CONVERGED:], (ema - mult * atr)[CONVERGED:].tolist())
