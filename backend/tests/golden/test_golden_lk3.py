"""Golden models vs LK3's classic momentum indicators: every bar of every golden data set,
``rtol=1e-9, atol=1e-12``. TA-Lib, where it has the indicator, is in ``test_talib_lk3.py``."""

from __future__ import annotations

import pytest

from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame
from tests.golden.conftest import Row
from tests.golden.harness import Comparison, compare, golden_frames
from tests.golden.lk3_models import (
    golden_chandelier,
    golden_cmo,
    golden_coppock,
    golden_kst,
    golden_stoch_rsi,
    golden_trix,
    golden_ultimate,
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


def _close(frame: BarFrame) -> list[float]:
    return frame.close.tolist()


@pytest.mark.parametrize("lengths", [(14, 14, 3, 3), (5, 3, 1, 1), (2, 20, 4, 2), (14, 2, 3, 3)])
@pytest.mark.parametrize("data", DATA)
def test_stoch_rsi_matches_golden_model(
    lengths: tuple[int, int, int, int], data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    r, n, sk, sd = lengths
    params = {
        "rsi_length": r,
        "stoch_length": n,
        "k_smoothing": sk,
        "d_smoothing": sd,
        "source": "close",
    }
    ours = CATALOG["stoch_rsi"].run(frame, params)
    want = golden_stoch_rsi(_close(frame), r, n, sk, sd)
    for name in ("k", "d"):
        _record(
            scoreboard, f"stoch_rsi.{name}", str(lengths), data, compare(ours[name], want[name])
        )


@pytest.mark.parametrize("length", [18, 1, 40])
@pytest.mark.parametrize("data", DATA)
def test_trix_matches_golden_model(length: int, data: str, scoreboard: list[Row]) -> None:
    frame = FRAMES[data]
    ours = CATALOG["trix"].run(frame, {"length": length})["trix"]
    _record(
        scoreboard, "trix", str(length), data, compare(ours, golden_trix(_close(frame), length))
    )


@pytest.mark.parametrize(
    "lengths",
    [((10, 15, 20, 30), (10, 10, 10, 15), 9), ((1, 2, 3, 4), (1, 1, 2, 2), 1)],
)
@pytest.mark.parametrize("data", DATA)
def test_kst_matches_golden_model(
    lengths: tuple[tuple[int, ...], tuple[int, ...], int], data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    rocs, smas, signal = lengths
    params = {
        **{f"roc{i}_length": r for i, r in enumerate(rocs, 1)},
        **{f"sma{i}_length": s for i, s in enumerate(smas, 1)},
        "signal_length": signal,
    }
    ours = CATALOG["kst"].run(frame, params)
    want = golden_kst(_close(frame), rocs, smas, signal)
    for name in ("kst", "signal"):
        _record(scoreboard, f"kst.{name}", str(lengths), data, compare(ours[name], want[name]))


@pytest.mark.parametrize("lengths", [(10, 14, 11), (1, 3, 5)])
@pytest.mark.parametrize("data", DATA)
def test_coppock_matches_golden_model(
    lengths: tuple[int, int, int], data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    w, long, short = lengths
    params = {"wma_length": w, "long_length": long, "short_length": short, "source": "close"}
    ours = CATALOG["coppock"].run(frame, params)["coppock"]
    stats = compare(ours, golden_coppock(_close(frame), w, long, short))
    _record(scoreboard, "coppock", str(lengths), data, stats)


@pytest.mark.parametrize("length", [9, 1, 50])
@pytest.mark.parametrize("data", DATA)
def test_cmo_matches_golden_model(length: int, data: str, scoreboard: list[Row]) -> None:
    frame = FRAMES[data]
    ours = CATALOG["cmo"].run(frame, {"length": length, "source": "close"})["cmo"]
    _record(scoreboard, "cmo", str(length), data, compare(ours, golden_cmo(_close(frame), length)))


@pytest.mark.parametrize("lengths", [(7, 14, 28), (1, 2, 3), (20, 5, 10)])
@pytest.mark.parametrize("data", DATA)
def test_ultimate_matches_golden_model(
    lengths: tuple[int, int, int], data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    params: dict[str, object] = dict(
        zip(("fast_length", "middle_length", "slow_length"), lengths, strict=True)
    )
    ours = CATALOG["ultimate"].run(frame, params)["uo"]
    want = golden_ultimate(frame.high.tolist(), frame.low.tolist(), _close(frame), lengths)
    _record(scoreboard, "ultimate", str(lengths), data, compare(ours, want))


@pytest.mark.parametrize(
    "params", [(22, 3.0, True), (22, 3.0, False), (5, 1.0, True), (1, 2.0, False)]
)
@pytest.mark.parametrize("data", DATA)
def test_chandelier_matches_golden_model(
    params: tuple[int, float, bool], data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    n, mult, use_close = params
    ours = CATALOG["chandelier"].run(frame, {"length": n, "mult": mult, "use_close": use_close})
    want = golden_chandelier(
        frame.high.tolist(), frame.low.tolist(), _close(frame), n, mult, use_close
    )
    for name in ("long", "short", "signals", "direction"):
        _record(
            scoreboard, f"chandelier.{name}", str(params), data, compare(ours[name], want[name])
        )
