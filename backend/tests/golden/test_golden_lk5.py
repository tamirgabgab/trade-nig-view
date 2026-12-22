"""The Rotation indicator against its golden models at every bar (LK5, ADR 0214), against each
benchmark of the e2e data, on the bars as they are and on the days both have; ``rtol=1e-9,
atol=1e-12``."""

from __future__ import annotations

import pytest

from app.indicators.catalog import CATALOG
from app.models.bars import Interval
from tests.golden.common_bars_models import golden_on_common
from tests.golden.conftest import Row
from tests.golden.harness import compare
from tests.golden.lk5_models import golden_normalized, golden_quadrants
from tests.golden.sector_models import golden_rotation
from tests.golden.test_golden_qb6 import _pair, _record  # pyright: ignore[reportPrivateUsage]

PAIRS = [("AAPL", "XLK"), ("JPM", "XLF"), ("MSFT", "SPY"), ("TA35.TA", "SPY"), ("BTC-USD", "SPY")]


@pytest.mark.parametrize(("n", "m"), [(63, 21), (5, 2), (126, 42)])
@pytest.mark.parametrize("normalized", [False, True])
@pytest.mark.parametrize(("symbol", "bench"), PAIRS)
def test_the_rotation_matches_its_golden_model(
    n: int, m: int, normalized: bool, symbol: str, bench: str, scoreboard: list[Row]
) -> None:
    stock, other = _pair(symbol, bench)
    params = {"benchmark": bench, "strength": n, "momentum": m, "normalized": normalized}
    ours = CATALOG["rotation"].run(stock, params, peers={bench: other}, interval=Interval.D1)
    model = golden_normalized if normalized else golden_rotation
    args = (stock.time.tolist(), stock.close.tolist(), other.time.tolist(), other.close.tolist())
    want = {
        name: golden_on_common(*args, Interval.D1, lambda p, b, k=k: model(p, b, n, m)[k])
        for k, name in enumerate(("strength", "momentum"))
    }
    want["quadrant"] = golden_quadrants(want["strength"], want["momentum"])
    label = f"{n},{m}{',normalized' if normalized else ''}"
    for name, values in want.items():
        stats = compare(ours[name], values)
        assert stats.compared > 400
        _record(scoreboard, f"rotation.{name}", label, f"{symbol}/{bench}", stats)
