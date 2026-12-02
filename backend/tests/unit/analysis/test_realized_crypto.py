"""The realized variance of a coin's UTC days (E5): 288 5m bars a day, the night return between
two midnights, weekends counted like any day."""

from __future__ import annotations

from datetime import date

import numpy as np

from app.api.realized import variance_of
from app.models.bars import SECONDS_PER_DAY, BarFrame, date_to_ts
from app.models.symbols import SymbolInfo

BTC = SymbolInfo(
    symbol="BTC-USD", display="BTC", name="Bitcoin", type="crypto", group="Crypto",
    exchange="CCC",
)  # fmt: skip
SATURDAY = date(2026, 11, 21)


def test_a_coins_rv_is_the_night_and_the_5m_returns_of_each_utc_day() -> None:
    rng = np.random.default_rng(5)
    start = date_to_ts(SATURDAY)
    n = 3 * 288  # Saturday, Sunday, Monday
    time = start + 300 * np.arange(n)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 1e-3, n)))
    open_ = close * np.exp(rng.normal(0, 2e-4, n))
    five = BarFrame.from_columns(
        time, open_, np.maximum(open_, close), np.minimum(open_, close), close, np.ones(n)
    ).with_session(time // SECONDS_PER_DAY)
    days = start // SECONDS_PER_DAY + np.arange(3)
    daily = BarFrame.from_columns(days * SECONDS_PER_DAY, [1.0] * 3, [1.0] * 3, [1.0] * 3,
                                  [1.0] * 3, [1.0] * 3)  # fmt: skip
    rv = variance_of(five, daily, BTC)
    assert np.isnan(rv[0])  # Saturday has no day before it in the bars: no night return
    for k in (1, 2):
        a, b = 288 * k, 288 * (k + 1)
        inside = np.log(close[a] / open_[a]) ** 2 + np.sum(np.diff(np.log(close[a:b])) ** 2)
        night = np.log(open_[a] / close[a - 1]) ** 2
        np.testing.assert_allclose(rv[k], night + inside, rtol=1e-12)
