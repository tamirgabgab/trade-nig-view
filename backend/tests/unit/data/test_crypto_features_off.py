"""What a coin does not have (E5, the user's answers): order flow, auctions, halts, news, corporate
actions and extended hours stay off for crypto, even with Alpaca among the providers."""

from __future__ import annotations

from pathlib import Path

from app.data.auctions import has_auctions
from app.data.bar_service import BarService
from app.data.cache.bar_cache import BarCache
from app.data.cache.flow_cache import FlowCache
from app.data.cache.news_cache import NewsCache
from app.data.flow_service import FlowService
from app.data.news_service import NewsService
from app.data.providers.alpaca import AlpacaProvider, serves
from app.data.universe import Universe
from app.models.bars import Interval
from app.models.symbols import SymbolInfo
from tests.unit.data.test_alpaca import AAPL

BTC = SymbolInfo(
    symbol="BTC-USD", display="BTC", name="Bitcoin", type="crypto", group="Crypto",
    exchange="CCC",
)  # fmt: skip


def test_a_coin_has_seconds_and_the_spread_but_none_of_the_stock_extras(tmp_path: Path) -> None:
    alpaca = AlpacaProvider("key", "secret")
    assert alpaca.supports_intraday(BTC, Interval.SEC1)  # seconds and the spread pane: on
    assert not serves(BTC)  # halts, news, corporate actions and the IEX stream: stocks only
    assert not has_auctions(BTC)
    flow = FlowService([alpaca], FlowCache(tmp_path / "bars.db"))
    assert flow.offered(AAPL)
    assert not flow.offered(BTC)
    news = NewsService([alpaca], NewsCache(tmp_path / "bars.db"))
    assert not news.offered(BTC)
    bars = BarService(Universe([AAPL, BTC]), BarCache(tmp_path / "bars.db"), [alpaca])
    assert bars.has_extended_hours(AAPL)
    assert not bars.has_extended_hours(BTC)
    assert bars.has_seconds(BTC)
