"""ES3a's golden comparisons: ``espp_price`` (the ESPP line, the effective discount and the RSU
line) against the scalar models, on every daily and hourly data set, at rtol=1e-9, atol=1e-12."""

from __future__ import annotations

import pytest

from app.indicators.catalog import CATALOG
from app.models.bars import SECONDS_PER_DAY, BarFrame
from tests.golden.conftest import Row
from tests.golden.equity_models import golden_daily, golden_espp_price, golden_rsu_reference
from tests.golden.harness import compare
from tests.golden.test_golden_structure import ALL

SPEC = CATALOG["espp_price"]


def _source(frame: BarFrame, name: str) -> list[float]:
    if name == "hl2":
        return ((frame.high + frame.low) / 2).tolist()
    if name == "oc2":
        return ((frame.open + frame.close) / 2).tolist()
    return (frame.close if name == "close" else frame.open).tolist()


@pytest.mark.parametrize(
    ("discount", "months", "source"),
    [(15.0, 6, "close"), (0.0, 1, "open"), (50.0, 24, "hl2"), (12.5, 60, "oc2")],
)
@pytest.mark.parametrize("data", sorted(ALL))
def test_espp_price_matches_golden_model(
    discount: float, months: int, source: str, data: str, scoreboard: list[Row]
) -> None:
    frame = ALL[data]
    params = {"discount": discount, "lookback_months": months, "source": source}
    out = SPEC.run(frame, params)
    want_price, want_effective = golden_espp_price(
        frame.time.tolist(), _source(frame, source), discount / 100, months
    )
    stats = compare(out["price"], want_price)
    compare(out["effective"], want_effective)
    scoreboard.append(
        {
            "check": "golden",
            "indicator": "espp_price",
            "params": f"d={discount},L={months},{source}",
            "data": data,
            "bars_compared": stats.compared,
            "max_abs_err": stats.max_abs,
            "max_rel_err": stats.max_rel,
        }
    )


@pytest.mark.parametrize("source", ["close", "open", "hl2", "oc2"])
@pytest.mark.parametrize("data", sorted(ALL))
def test_rsu_line_matches_golden_model(source: str, data: str, scoreboard: list[Row]) -> None:
    frame = ALL[data]
    out = SPEC.run(frame, {"rsu_line": True, "rsu_source": source})
    bar_days = (
        (frame.time // SECONDS_PER_DAY).tolist()
        if frame.session is None
        else frame.session.tolist()
    )
    days, values = golden_daily(
        bar_days,
        frame.open.tolist(),
        frame.high.tolist(),
        frame.low.tolist(),
        frame.close.tolist(),
        source,
    )
    stats = compare(out["rsu"], golden_rsu_reference(bar_days, days, values))
    scoreboard.append(
        {
            "check": "golden",
            "indicator": "espp_price.rsu",
            "params": f"rsu_source={source}",
            "data": data,
            "bars_compared": stats.compared,
            "max_abs_err": stats.max_abs,
            "max_rel_err": stats.max_rel,
        }
    )
