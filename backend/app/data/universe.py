"""Load and query the curated symbol universe (``backend/config/universe.toml``), plus the user's
synthetic symbols (``app.storage.synthetic``) and added Tel Aviv securities
(``app.storage.added_symbols``, XY11b) when they are attached with :meth:`with_extra`."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from app.models.symbols import SymbolInfo


class ExtraSymbols(Protocol):
    """Symbols defined at run time (the synthetic or the added ones), looked up after the curated
    universe."""

    def info(self, symbol: str) -> SymbolInfo | None: ...

    def infos(self) -> list[SymbolInfo]: ...


class _UniverseFile(BaseModel):
    symbols: list[SymbolInfo]


class Universe:
    """Ordered, read-only collection of symbols with case-insensitive lookup; ``resolve`` and
    ``search`` also see the attached added and synthetic symbols, ``symbols`` is the curated list
    only (every whole-universe run reads it, so an added symbol moves no existing result)."""

    def __init__(
        self,
        symbols: list[SymbolInfo],
        extra: ExtraSymbols | None = None,
        added: ExtraSymbols | None = None,
    ) -> None:
        self._symbols = tuple(symbols)
        self._extra = extra
        self._added = added
        self._by_key: dict[str, SymbolInfo] = {}
        for info in symbols:
            for key in {info.symbol.upper(), info.display.upper()}:
                existing = self._by_key.get(key)
                if existing is not None and existing.symbol != info.symbol:
                    raise ValueError(f"Duplicate symbol or display name in universe: {key}")
                self._by_key[key] = info

    @classmethod
    def load(cls, path: Path) -> Universe:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
        return cls(_UniverseFile.model_validate(data).symbols)

    def with_extra(self, extra: ExtraSymbols | None, added: ExtraSymbols | None = None) -> Universe:
        """The same universe, also resolving and searching ``added`` (market symbols, XY11b), then
        ``extra`` (the synthetic ones)."""
        return Universe(list(self._symbols), extra, added)

    @property
    def symbols(self) -> tuple[SymbolInfo, ...]:
        """The curated universe (the default watchlist), without the extra symbols."""
        return self._symbols

    def added(self) -> list[SymbolInfo]:
        """The added symbols the curated list does not hold (one the universe file came to hold
        is the file's)."""
        if self._added is None:
            return []
        return [i for i in self._added.infos() if i.symbol.upper() not in self._by_key]

    def downloaded(self) -> tuple[SymbolInfo, ...]:
        """The market symbols whose history the backfill downloads: the curated list, then the
        added symbols (a synthetic symbol downloads nothing)."""
        return (*self._symbols, *self.added())

    def resolve(self, symbol_or_display: str) -> SymbolInfo | None:
        """Find a symbol by provider symbol (``^GSPC``) or display name (``SPX``)."""
        key = symbol_or_display.strip().upper()
        found = self._by_key.get(key)
        if found is None and self._added is not None:
            found = self._added.info(key)
        if found is None and self._extra is not None:
            found = self._extra.info(key)
        return None if found is None else self._named(found)

    def _named(self, info: SymbolInfo) -> SymbolInfo:
        """A pair by its legs' short names (``SPX/QQQ``, not ``^GSPC/QQQ``), a leg the universe
        does not know by its ticker (FL1, ADR 0245)."""
        if info.legs is None:
            return info
        a, b = (s if (leg := self.resolve(s)) is None else leg.display for s in info.legs)
        sign = info.display[len(info.legs[0])]
        return info.model_copy(update={"display": f"{a}{sign}{b}"})

    def search(self, query: str = "", group: str | None = None) -> list[SymbolInfo]:
        """Case-insensitive substring search over symbol, display name and full name."""
        needle = query.strip().lower()
        results: list[SymbolInfo] = []
        extra = [] if self._extra is None else [self._named(i) for i in self._extra.infos()]
        for info in (*self.downloaded(), *extra):
            if group is not None and info.group.lower() != group.lower():
                continue
            haystack = f"{info.symbol} {info.display} {info.name}".lower()
            if needle in haystack:
                results.append(info)
        return results
