"""The spread pane's service (A2b): chunks of regular sessions, the cache, the cut, the split."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app.data.cache.spread_cache import SpreadCache
from app.data.providers.alpaca import SIP_DELAY_S
from app.data.providers.base import ProviderError
from app.data.quotes import SpreadSample, SpreadSums
from app.data.spread_service import SpreadService
from app.errors import DataUnavailableError, IntervalUnavailableError
from app.models.bars import FloatArray, IntArray, Interval
from app.models.symbols import SymbolInfo

AAPL = SymbolInfo(
    symbol="AAPL", display="AAPL", name="Apple", type="stock", group="Stocks", exchange="NASDAQ"
)


def utc(stamp: str) -> int:
    return int(np.datetime64(stamp, "s").astype(np.int64))


OPEN = utc("2026-11-24T14:30:00")  # 09:30 New York


class Source:
    """2 c on a $100 stock every second up to the cut; ``factor`` is the day's split factor."""

    def __init__(self, now: int, factor: float = 1.0, fail: bool = False) -> None:
        self.now, self.factor, self.fail = now, factor, fail
        self.asked: list[tuple[int, int]] = []

    def supports_intraday(self, symbol: SymbolInfo, base: Interval) -> bool:
        return symbol.exchange != "TASE"

    def fetch_spread(self, symbol: SymbolInfo, start: int, end: int) -> SpreadSums:
        self.asked.append((start, end))
        if self.fail:
            raise ProviderError("HTTP 500")
        second = np.arange(start, min(end, self.now - SIP_DELAY_S - 1) + 1, dtype=np.int64)
        ones = np.ones(len(second))
        return SpreadSums(second, 0.02 * ones, 0.0002 * ones, ones)

    def spread_sample(self, symbol: SymbolInfo, at: int, span: int) -> SpreadSample:
        """The same 2 c, and one trade that paid 1 c."""
        sums = self.fetch_spread(symbol, at, at + span - 1)
        return SpreadSample(sums, np.array([0.01]), np.array([0.0001]), len(sums.second))

    def day_factors(self, symbol: SymbolInfo, days: IntArray) -> FloatArray:
        if self.fail:
            raise ProviderError("HTTP 500")
        return np.full(len(days), self.factor)


def service(tmp_path: Path, source: Source) -> SpreadService:
    return SpreadService(
        [object(), source], SpreadCache(tmp_path / "bars.db"), clock=lambda: source.now
    )


def test_only_the_chunks_of_a_regular_session_are_downloaded(tmp_path: Path) -> None:
    source = Source(now=OPEN + 86_400)
    time, cents, bps = service(tmp_path, source).bars(AAPL, Interval.SEC5, OPEN - 600, OPEN + 599)
    assert source.asked == [(OPEN, OPEN + 299), (OPEN + 300, OPEN + 599)]
    np.testing.assert_array_equal(time, np.arange(OPEN, OPEN + 600, 5))
    np.testing.assert_allclose(cents, 2.0)
    np.testing.assert_allclose(bps, 2.0)


def test_a_half_day_ends_at_its_early_close(tmp_path: Path) -> None:
    close = utc("2026-11-27T18:00:00")  # the day after Thanksgiving: 13:00 New York
    source = Source(now=close + 86_400)
    service(tmp_path, source).bars(AAPL, Interval.SEC1, close - 300, close + 299)
    assert source.asked == [(close - 300, close - 1)]


def test_a_chunk_stored_whole_is_read_from_the_cache_and_one_past_the_cut_again(
    tmp_path: Path,
) -> None:
    source = Source(now=OPEN + 450 + SIP_DELAY_S)  # the cut halfway through the second chunk
    spreads = service(tmp_path, source)
    time, _, _ = spreads.bars(AAPL, Interval.SEC1, OPEN, OPEN + 599)
    assert int(time[-1]) == OPEN + 449
    source.now += 3600
    time, _, _ = spreads.bars(AAPL, Interval.SEC1, OPEN, OPEN + 599)
    assert source.asked == [(OPEN, OPEN + 299), (OPEN + 300, OPEN + 599), (OPEN + 300, OPEN + 599)]
    assert int(time[-1]) == OPEN + 599
    spreads.bars(AAPL, Interval.SEC1, OPEN, OPEN + 599)
    assert len(source.asked) == 3


def test_the_cents_follow_a_split_since_and_the_bps_do_not(tmp_path: Path) -> None:
    source = Source(now=OPEN + 86_400)
    spreads = service(tmp_path, source)
    spreads.bars(AAPL, Interval.SEC1, OPEN, OPEN + 299)
    source.factor = 10.0  # a 10:1 split after the chunk was cached
    _, cents, bps = spreads.bars(AAPL, Interval.SEC1, OPEN, OPEN + 299)
    np.testing.assert_allclose(cents, 0.2)
    np.testing.assert_allclose(bps, 2.0)
    assert len(source.asked) == 1


def test_minutes_and_symbols_without_quotes_are_refused(tmp_path: Path) -> None:
    spreads = service(tmp_path, Source(now=OPEN + 86_400))
    with pytest.raises(IntervalUnavailableError, match="1s to 30s"):
        spreads.bars(AAPL, Interval.MIN1, OPEN, OPEN + 299)
    teva = AAPL.model_copy(update={"symbol": "TEVA.TA", "exchange": "TASE"})
    with pytest.raises(IntervalUnavailableError, match="Alpaca"):
        spreads.bars(teva, Interval.SEC1, OPEN, OPEN + 299)


def test_a_provider_failure_is_data_unavailable_and_nothing_is_stored(tmp_path: Path) -> None:
    source = Source(now=OPEN + 86_400, fail=True)
    spreads = service(tmp_path, source)
    with pytest.raises(DataUnavailableError, match="HTTP 500"):
        spreads.bars(AAPL, Interval.SEC1, OPEN, OPEN + 299)
    source.fail = False
    spreads.bars(AAPL, Interval.SEC1, OPEN, OPEN + 299)
    assert len(source.asked) == 2
    source.fail = True  # every chunk cached: the split factors still come from Alpaca
    with pytest.raises(DataUnavailableError, match="HTTP 500"):
        spreads.bars(AAPL, Interval.SEC1, OPEN, OPEN + 299)
