"""Find a Tel Aviv share or ETF by Yahoo's search, and read what adding it would give (XY11b,
ADR 0187).

Only a security Yahoo quotes in agorot (``ILA``) on the Tel Aviv exchange may be added:
``in_agorot`` divides every ``.TA`` price that is not an index by 100, so a ``.TA`` quoted in
shekels would read a hundred times too small. Yahoo's answers are data: a quote that does not
parse is skipped, and nothing it says is taken as more than a name, a type and a unit.

The decimals follow from the closes, not from Yahoo's ``priceHint`` (2 for the bond funds too):
whole agorot read with 2, a fraction of an agora (the bond funds trade near 4 shekels in
hundredths of an agora) with 4, as AB4's funds do.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from http import HTTPStatus
from pathlib import Path
from typing import Literal, cast

import numpy as np
from pydantic import BaseModel, ConfigDict, ValidationError

from app.data.providers.base import ProviderError
from app.data.trading_calendar import open_days, unpriced_days
from app.data.validate import validate_bars
from app.errors import ChartLabError, DataUnavailableError
from app.models.bars import SECONDS_PER_DAY, BarFrame
from app.models.symbols import ADDED_GROUP, SymbolInfo, TaseFound, TasePreview

SearchFn = Callable[[str], list[dict[str, object]]]
DetailsFn = Callable[[str], dict[str, str]]
DailyFn = Callable[[SymbolInfo, date, date], BarFrame]

#: Yahoo's type of a Tel Aviv security -> the universe's.
TYPES: dict[str, Literal["stock", "etf"]] = {"EQUITY": "stock", "ETF": "etf"}
#: The first day asked for: a day before yfinance reads a start as "no start" (AB5).
FIRST_DAY = date(1970, 1, 2)
#: The closes the decimals are read from (about a year).
TICK_BARS = 250


class NotAddableError(ChartLabError):
    """Yahoo's answer is not a Tel Aviv share or ETF quoted in agorot, or has no daily bars."""

    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "not_addable"


class _Quote(BaseModel):
    model_config = ConfigDict(extra="ignore")

    symbol: str
    exchange: str | None = None
    quoteType: str | None = None  # noqa: N815 - Yahoo's field name
    longname: str | None = None
    shortname: str | None = None


def _name(long: str | None, short: str | None, symbol: str) -> str:
    """A fund's long name without its manager's (``Harel Index Funds Ltd. - Harel Sal ...``)."""
    if long:
        manager, sep, rest = long.partition(" - ")
        return (rest if sep and rest else manager).strip()
    return (short or symbol).strip()


def decimals_of(close: np.ndarray) -> int:
    """2 when every close (in shekels) is whole agorot, else 4 (hundredths of an agora)."""
    agorot = close[-TICK_BARS:] * 100
    return 2 if np.all(np.abs(agorot - np.round(agorot)) < 1e-4) else 4  # noqa: PLR2004


def _utc_today() -> date:
    return datetime.now(UTC).date()


class TaseFinder:
    """Yahoo's search (or the recorded answers, ``OFFLINE=1``) and the daily bars' provider."""

    def __init__(
        self,
        search: SearchFn,
        details: DetailsFn,
        daily: DailyFn,
        *,
        today: Callable[[], date] = _utc_today,
    ) -> None:
        self._search, self._details, self._daily, self._today = search, details, daily, today

    def search(self, query: str, known: Callable[[str], bool]) -> list[TaseFound]:
        """The Tel Aviv shares and ETFs of Yahoo's answer to ``query``, in its order."""
        found: list[TaseFound] = []
        for raw in _asked(lambda: self._search(query)):
            try:
                quote = _Quote.model_validate(raw)
            except ValidationError:
                continue
            kind = TYPES.get(quote.quoteType or "")
            symbol = quote.symbol.strip().upper()
            if quote.exchange != "TLV" or kind is None or not symbol.endswith(".TA"):
                continue
            name = _name(quote.longname, quote.shortname, symbol)
            found.append(TaseFound(symbol=symbol, name=name, type=kind, known=known(symbol)))
        return found

    def preview(self, symbol: str) -> TasePreview:
        """``symbol`` as it would be added, with its first and last bar and its unpriced days;
        422 for anything but a Tel Aviv share or ETF in agorot with daily bars."""
        key = symbol.strip().upper()
        if not key.endswith(".TA"):
            raise NotAddableError(f"{key} is not a Tel Aviv symbol (Yahoo's end in .TA)")
        details = _asked(lambda: self._details(key))
        kind = TYPES.get(details.get("instrumentType", ""))
        if details.get("exchangeName") != "TLV" or kind is None:
            what = details.get("instrumentType", "nothing")
            raise NotAddableError(f"{key} is not a Tel Aviv share or ETF (Yahoo says {what})")
        currency = details.get("currency", "no currency")
        if currency != "ILA":
            raise NotAddableError(
                f"{key} is quoted in {currency}, not agorot: ChartLab reads a Tel Aviv share's "
                "agorot in shekels, so this one would be a hundred times off"
            )
        info = SymbolInfo(
            symbol=key,
            display=key,
            name=_name(details.get("longName"), details.get("shortName"), key),
            type=kind,
            group=ADDED_GROUP,
            exchange="TASE",
            currency="ILS",
            timezone="Asia/Jerusalem",
            cash_hours="09:59-17:14",
            friday_hours="10:00-14:00",
        )
        raw = _asked(lambda: self._daily(info, FIRST_DAY, self._today()))
        kept, _ = validate_bars(raw, symbol=key)
        if len(kept) == 0:
            raise NotAddableError(f"Yahoo has no daily bars of {key}")
        info = info.model_copy(update={"decimals": decimals_of(kept.close)})
        days = kept.time // SECONDS_PER_DAY
        open_ = open_days(info)
        counted = None if open_ is None else unpriced_days(open_, days)
        return TasePreview(
            info=info,
            first=_day(int(days[0])),
            last=_day(int(days[-1])),
            bars=len(kept),
            dropped=len(raw) - len(kept),
            open_days=None if counted is None else counted[0],
            unpriced_days=None if counted is None else counted[1],
        )


def _asked[T](ask: Callable[[], T]) -> T:
    """A provider's answer; its failure is a 503 (Yahoo down, rate limited, offline)."""
    try:
        return ask()
    except ProviderError as exc:
        raise DataUnavailableError(str(exc)) from exc


def _day(number: int) -> str:
    return str(np.datetime64(number, "D"))


class RecordedTase:
    """``OFFLINE=1``'s search and details: Yahoo's answers recorded under ``<fixtures>/tase``
    (``search.json``: a lower-case query -> its quotes; ``details.json``: a symbol -> its fields).
    A query or a symbol not recorded finds nothing."""

    def __init__(self, fixtures: Path) -> None:
        self._root = fixtures / "tase"

    def _read(self, name: str) -> dict[str, object]:
        path = self._root / name
        if not path.exists():
            return {}
        data: object = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}  # pyright: ignore[reportUnknownVariableType]

    def search(self, query: str) -> list[dict[str, object]]:
        quotes = self._read("search.json").get(query.strip().lower(), [])
        return [q for q in quotes if isinstance(q, dict)] if isinstance(quotes, list) else []  # pyright: ignore[reportUnknownVariableType]

    def details(self, ticker: str) -> dict[str, str]:
        fields = self._read("details.json").get(ticker, {})
        if not isinstance(fields, dict):
            return {}
        items = cast("dict[str, object]", fields).items()
        return {k: v for k, v in items if isinstance(v, str)}
