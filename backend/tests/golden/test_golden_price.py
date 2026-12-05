"""``price`` against its golden scalar loop on every bar of every golden data set (each source),
and against TA-Lib's price transforms for the averaged sources."""

from __future__ import annotations

import numpy as np
import pytest

from app.indicators.catalog import CATALOG
from app.indicators.core import SOURCES
from app.models.bars import BarFrame, FloatArray
from tests.golden.conftest import Row
from tests.golden.harness import Comparison, compare, golden_frames
from tests.golden.models import golden_price
from tests.golden.talib_ref import load_talib

FRAMES = golden_frames()
talib, reason = load_talib()


def _row(scoreboard: list[Row], check: str, source: str, data: str, stats: Comparison) -> None:
    scoreboard.append(
        {
            "check": check,
            "indicator": "price",
            "params": f"source={source}",
            "data": data,
            "bars_compared": stats.compared,
            "max_abs_err": stats.max_abs,
            "max_rel_err": stats.max_rel,
        }
    )


@pytest.mark.parametrize("source", SOURCES)
@pytest.mark.parametrize("data", sorted(FRAMES))
def test_price_matches_golden_model(source: str, data: str, scoreboard: list[Row]) -> None:
    f = FRAMES[data]
    out = CATALOG["price"].run(f, {"source": source})["price"]
    want = golden_price(f.open.tolist(), f.high.tolist(), f.low.tolist(), f.close.tolist(), source)
    _row(scoreboard, "golden", source, data, compare(out, want))


def _talib(f: BarFrame, source: str) -> FloatArray:
    assert talib is not None
    lib = talib  # narrowed for the lambdas
    o, h, low, c = (np.ascontiguousarray(x) for x in (f.open, f.high, f.low, f.close))
    return {
        "hl2": lambda: lib.MEDPRICE(h, low),
        "hlc3": lambda: lib.TYPPRICE(h, low, c),
        "ohlc4": lambda: lib.AVGPRICE(o, h, low, c),
        "hlcc4": lambda: lib.WCLPRICE(h, low, c),
    }[source]()


@pytest.mark.skipif(talib is None, reason=reason)
@pytest.mark.parametrize("source", ["hl2", "hlc3", "ohlc4", "hlcc4"])
@pytest.mark.parametrize("data", sorted(FRAMES))
def test_price_matches_talib(source: str, data: str, scoreboard: list[Row]) -> None:
    f = FRAMES[data]
    out = CATALOG["price"].run(f, {"source": source})["price"]
    _row(scoreboard, "talib", source, data, compare(out, _talib(f, source).tolist()))
