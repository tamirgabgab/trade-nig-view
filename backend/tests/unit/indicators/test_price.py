"""``price``: hand vectors for every source, and its registry entry."""

from __future__ import annotations

import numpy as np
import pytest

from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame

PRICE = CATALOG["price"]
BARS = BarFrame.from_columns(
    time=[1, 2], open=[10.0, 20.0], high=[14.0, 26.0], low=[8.0, 18.0], close=[12.0, 22.0]
)


@pytest.mark.parametrize(
    ("source", "want"),
    [
        ("open", [10.0, 20.0]),
        ("high", [14.0, 26.0]),
        ("low", [8.0, 18.0]),
        ("close", [12.0, 22.0]),
        ("hl2", [11.0, 22.0]),
        ("hlc3", [34 / 3, 22.0]),
        ("ohlc4", [11.0, 21.5]),
        ("hlcc4", [11.5, 22.0]),
    ],
)
def test_each_source(source: str, want: list[float]) -> None:
    np.testing.assert_allclose(PRICE.run(BARS, {"source": source})["price"], want, rtol=1e-12)


def test_close_by_default_with_no_warm_up_and_not_the_frame_column() -> None:
    out = PRICE.run(BARS)["price"]
    np.testing.assert_array_equal(out, BARS.close)
    assert out is not BARS.close
    assert PRICE.warmup(PRICE.defaults()) == 0
    assert PRICE.overlay
