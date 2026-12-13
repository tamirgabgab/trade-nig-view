"""QB-D11's common bars against their scalar-loop model (``common_bars_models``): the benchmark
indicators on the periods both symbols have, daily, weekly and monthly, ``rtol=1e-9,
atol=1e-12``. The indicators' own golden models are QB6's, unchanged, run on the common bars."""

from __future__ import annotations

import pytest

from app.data.resample import resample
from app.indicators.catalog import CATALOG
from app.indicators.registry import common_bars
from app.models.bars import BarFrame, Interval
from tests.golden.common_bars_models import golden_common, golden_on_common
from tests.golden.conftest import Row
from tests.golden.harness import compare
from tests.golden.qb6_models import golden_beta_corr, golden_rs
from tests.golden.test_golden_qb6 import _pair, _record  # pyright: ignore[reportPrivateUsage]

#: Calendars that differ from SPY's (a crypto every day; TA35 on other days) and one that does not.
PAIRS = [("BTC-USD", "SPY"), ("TA35.TA", "SPY"), ("AAPL", "SPY")]
INTERVALS = [Interval.D1, Interval.W1, Interval.M1]


def _bars(symbol: str, bench: str, interval: Interval) -> tuple[BarFrame, BarFrame]:
    stock, other = _pair(symbol, bench)
    return resample(stock, interval), resample(other, interval)


@pytest.mark.parametrize("interval", INTERVALS)
@pytest.mark.parametrize(("symbol", "bench"), PAIRS)
def test_the_common_bars_match_the_calendar_model(
    symbol: str, bench: str, interval: Interval
) -> None:
    stock, other = _bars(symbol, bench, interval)
    index, (at,) = common_bars(stock.time, [other.time], interval)
    want_index, (want_at,) = golden_common(stock.time.tolist(), [other.time.tolist()], interval)
    assert index.tolist() == want_index
    assert at.tolist() == want_at


@pytest.mark.parametrize("w", [60, 2])
@pytest.mark.parametrize("interval", INTERVALS)
@pytest.mark.parametrize(("symbol", "bench"), PAIRS)
def test_beta_correlation_and_rs_on_common_bars_match_golden_model(
    w: int, interval: Interval, symbol: str, bench: str, scoreboard: list[Row]
) -> None:
    stock, other = _bars(symbol, bench, interval)
    peers = {bench: other}
    args = (stock.time.tolist(), stock.close.tolist(), other.time.tolist(), other.close.tolist())
    data = f"{symbol}/{bench} {interval}"
    params = {"benchmark": bench, "length": w}
    for name, output, k in (("beta_vs", "beta", 0), ("corr_vs", "corr", 1)):
        ours = CATALOG[name].run(stock, params, peers=peers, interval=interval)[output]
        want = golden_on_common(*args, interval, lambda p, b, k=k: golden_beta_corr(p, b, w)[k])
        _record(scoreboard, f"{name}.common", str(w), data, compare(ours, want))
    rs = CATALOG["rel_strength"]
    slope = {"benchmark": bench, "show": "slope", "slope_length": w}
    ours = rs.run(stock, slope, peers=peers, interval=interval)["slope"]
    want = golden_on_common(*args, interval, lambda p, b: golden_rs(p, b, w)[1])
    _record(scoreboard, "rel_strength.slope.common", str(w), data, compare(ours, want))
