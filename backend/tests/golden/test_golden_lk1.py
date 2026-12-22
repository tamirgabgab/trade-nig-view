"""Golden models vs LK1's money flow indicators: every bar of every golden data set,
``rtol=1e-9, atol=1e-12`` (the EMA differences too, with volume up to 6e10)."""

from __future__ import annotations

import pytest

from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame
from tests.golden.conftest import Row
from tests.golden.harness import Comparison, compare, golden_frames
from tests.golden.lk1_models import (
    golden_accdist,
    golden_chaikin_osc,
    golden_cmf,
    golden_efi,
    golden_klinger,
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


def _hlcv(frame: BarFrame) -> tuple[list[float], list[float], list[float], list[float]]:
    return frame.high.tolist(), frame.low.tolist(), frame.close.tolist(), frame.volume.tolist()


@pytest.mark.parametrize("data", DATA)
def test_accdist_matches_golden_model(data: str, scoreboard: list[Row]) -> None:
    frame = FRAMES[data]
    stats = compare(CATALOG["accdist"].run(frame, {})["ad"], golden_accdist(*_hlcv(frame)))
    _record(scoreboard, "accdist", "", data, stats)


@pytest.mark.parametrize("length", [20, 1, 50])
@pytest.mark.parametrize("data", DATA)
def test_cmf_matches_golden_model(length: int, data: str, scoreboard: list[Row]) -> None:
    frame = FRAMES[data]
    ours = CATALOG["cmf"].run(frame, {"length": length})["cmf"]
    stats = compare(ours, golden_cmf(*_hlcv(frame), length))
    _record(scoreboard, "cmf", str(length), data, stats)


@pytest.mark.parametrize("lengths", [(3, 10), (1, 1), (10, 3), (12, 40)])
@pytest.mark.parametrize("data", DATA)
def test_chaikin_osc_matches_golden_model(
    lengths: tuple[int, int], data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    fast, slow = lengths
    ours = CATALOG["chaikin_osc"].run(frame, {"fast_length": fast, "slow_length": slow})["osc"]
    stats = compare(ours, golden_chaikin_osc(*_hlcv(frame), fast, slow))
    _record(scoreboard, "chaikin_osc", f"{fast},{slow}", data, stats)


@pytest.mark.parametrize("length", [13, 1, 2, 50])
@pytest.mark.parametrize("data", DATA)
def test_efi_matches_golden_model(length: int, data: str, scoreboard: list[Row]) -> None:
    frame = FRAMES[data]
    ours = CATALOG["efi"].run(frame, {"length": length})["efi"]
    stats = compare(ours, golden_efi(frame.close.tolist(), frame.volume.tolist(), length))
    _record(scoreboard, "efi", str(length), data, stats)


@pytest.mark.parametrize("lengths", [(34, 55, 13), (1, 2, 1), (55, 34, 5)])
@pytest.mark.parametrize("data", DATA)
def test_klinger_matches_golden_model(
    lengths: tuple[int, int, int], data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    fast, slow, signal = lengths
    params = {"fast_length": fast, "slow_length": slow, "signal_length": signal}
    ours = CATALOG["klinger"].run(frame, params)
    want = golden_klinger(*_hlcv(frame), fast, slow, signal)
    for name in ("kvo", "signal"):
        stats = compare(ours[name], want[name])
        _record(scoreboard, f"klinger.{name}", f"{fast},{slow},{signal}", data, stats)
