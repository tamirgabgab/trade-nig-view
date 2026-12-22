"""Golden models vs LK2's indicators: every bar of every golden data set,
``rtol=1e-9, atol=1e-12``; the Squeeze's state but on a tie (a band on a channel line up to
rounding, where the last bit of a sum decides). TA-Lib has none of them (the Squeeze's parts,
BBANDS and LINEARREG, are covered through the BB and LSMA indicators)."""

from __future__ import annotations

import numpy as np
import pytest

from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame
from tests.golden.conftest import Row
from tests.golden.harness import Comparison, compare, golden_frames
from tests.golden.lk2_models import (
    golden_chop,
    golden_efficiency_ratio,
    golden_squeeze,
    golden_vortex,
)

FRAMES = golden_frames()
DATA = sorted(FRAMES)


def _record(rows: list[Row], indicator: str, params: str, data: str, stats: Comparison) -> None:
    rows.append(
        {
            "check": "golden",
            "indicator": indicator,
            "params": params,
            "data": data,
            "bars_compared": stats.compared,
            "max_abs_err": stats.max_abs,
            "max_rel_err": stats.max_rel,
        }
    )


def _hlc(frame: BarFrame) -> tuple[list[float], list[float], list[float]]:
    return frame.high.tolist(), frame.low.tolist(), frame.close.tolist()


@pytest.mark.parametrize(
    "params",
    [
        (20, 2.0, 20, 1.5, True),
        (20, 1.5, 20, 1.5, True),
        (10, 2.0, 30, 1.0, False),
        (2, 1.0, 2, 2.0, True),
    ],
)
@pytest.mark.parametrize("data", DATA)
def test_squeeze_matches_golden_model(
    params: tuple[int, float, int, float, bool], data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    b, mult, k, kc_mult, true_range = params
    ours = CATALOG["squeeze"].run(
        frame,
        {
            "length": b,
            "mult": mult,
            "kc_length": k,
            "kc_mult": kc_mult,
            "use_true_range": true_range,
        },
    )
    want = golden_squeeze(*_hlc(frame), b, mult, k, kc_mult, true_range)
    _record(
        scoreboard,
        "squeeze.momentum",
        str(params),
        data,
        compare(ours["momentum"], want["momentum"]),
    )
    # A band on a channel line up to rounding is a tie either state matches (lk2_models.ROUNDING).
    sure = np.array(want["tie"]) == 0
    state = np.array(want["state"])
    _record(
        scoreboard, "squeeze.state", str(params), data, compare(ours["state"][sure], state[sure])
    )
    for dot, value in (("on", 1.0), ("mixed", 0.0), ("off", -1.0)):
        np.testing.assert_array_equal(ours[dot] == 0, ours["state"] == value)


@pytest.mark.parametrize("length", [14, 2, 50])
@pytest.mark.parametrize("data", DATA)
def test_chop_matches_golden_model(length: int, data: str, scoreboard: list[Row]) -> None:
    frame = FRAMES[data]
    stats = compare(
        CATALOG["chop"].run(frame, {"length": length})["chop"], golden_chop(*_hlc(frame), length)
    )
    _record(scoreboard, "chop", str(length), data, stats)


@pytest.mark.parametrize("length", [14, 1, 50])
@pytest.mark.parametrize("data", DATA)
def test_vortex_matches_golden_model(length: int, data: str, scoreboard: list[Row]) -> None:
    frame = FRAMES[data]
    ours = CATALOG["vortex"].run(frame, {"length": length})
    want = golden_vortex(*_hlc(frame), length)
    for name in ("plus", "minus"):
        _record(scoreboard, f"vortex.{name}", str(length), data, compare(ours[name], want[name]))


@pytest.mark.parametrize("length", [10, 1, 50])
@pytest.mark.parametrize("data", DATA)
def test_efficiency_ratio_matches_golden_model(
    length: int, data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    ours = CATALOG["efficiency_ratio"].run(frame, {"length": length, "source": "close"})["er"]
    stats = compare(ours, golden_efficiency_ratio(frame.close.tolist(), length))
    _record(scoreboard, "efficiency_ratio", str(length), data, stats)
