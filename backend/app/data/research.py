"""The research universe (QB4, ADR 0148): every member of the S&P 500 since 2016, with the dates
it was in the index, and the US ETFs of the trading universe; daily bars only, read by background
runs (QB5 to QB8). The trading universe (``config/universe.toml``: the chart, the watchlists, the
scans) does not see it.

Files under ``config/research`` (refreshed by ``scripts/research-universe`` on the user's
machine; the source is ``fja05680/sp500``, MIT, built from Wikipedia, CC BY-SA):

- ``sp500_members.csv``: one row per stay in the index, ``ticker,first,last`` (``last`` empty:
  still in it), as of the date in its header line;
- ``sp500_current.csv``: today's members with their GICS sector, sub-industry and CIK (for QB7);
- ``renames.csv``: ``old,new,date`` from Alpaca's ``name_changes``: a renamed company is one
  research symbol under its newest ticker, its stays under every name joined;
- ``nasdaq100_current.csv`` (MX7, may be missing): today's Nasdaq-100, to pick stocks from.

**Point in time.** :meth:`ResearchUniverse.on` gives the members on a day from the stays alone, so
a run over the past sees each stock only while it was in the index. A past member has no sector
(the current list alone has them); it counts in index-wide work and not in the sector tables.

**Bars that are someone else's.** A ticker can be reused by another company after the first one
left. Bars are taken for a member only if they cover at least ``COVERED`` of the NYSE sessions of
its stays (:meth:`ResearchUniverse.uncovered`); otherwise it is counted missing, with the reason.
"""

from __future__ import annotations

import csv
import itertools
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import cast, get_args

import numpy as np

from app.data.trading_calendar import calendar_for, sessions
from app.data.universe import Universe
from app.display import fmt
from app.models.bars import IntArray
from app.models.symbols import Sector, SymbolInfo

GROUP = "S&P 500"
COVERED = 0.9
"""The share of a member's sessions in the index its bars must cover to be taken as its own."""
SECONDS_PER_DAY = 86_400
_SECTORS = cast("tuple[str, ...]", get_args(Sector))


@dataclass(frozen=True, slots=True)
class Stay:
    """One stay in the index, both days inclusive; ``last`` None: still in it."""

    first: date
    last: date | None

    def holds(self, day: date) -> bool:
        return self.first <= day and (self.last is None or day <= self.last)


@dataclass(frozen=True, slots=True)
class Member:
    info: SymbolInfo
    stays: tuple[Stay, ...]

    @property
    def current(self) -> bool:
        return self.stays[-1].last is None


class ResearchUniverse:
    """The members (in the order of the current list, then the past members by ticker) and the
    ETFs; ``as_of`` is the last day the membership file knows."""

    def __init__(
        self, members: Iterable[Member], etfs: Iterable[SymbolInfo], as_of: date,
        nasdaq: Iterable[SymbolInfo] = (), nasdaq_as_of: date | None = None,
    ) -> None:  # fmt: skip
        self.members = tuple(members)
        self.etfs = tuple(etfs)
        self.as_of = as_of
        #: The Nasdaq-100 as of its own file's day (MX7): a list to pick from, with no dates.
        self.nasdaq = tuple(nasdaq)
        self.nasdaq_as_of = nasdaq_as_of
        self._by_symbol = {m.info.symbol: m for m in self.members}

    @classmethod
    def load(cls, folder: Path, trading: Universe) -> ResearchUniverse:
        """Read the files; a member already in the trading universe keeps its entry there."""
        stays, as_of = _stays(folder / "sp500_members.csv")
        for old, new, _ in _rows(folder / "renames.csv", ("old", "new", "date")):
            if old in stays and old != new:
                stays[new] = sorted([*stays.pop(old), *stays.get(new, [])], key=lambda s: s.first)
        current = {r[0]: r for r in _rows(folder / "sp500_current.csv", _CURRENT)}
        members: list[Member] = []
        for ticker in [*current, *sorted(stays.keys() - current.keys())]:
            if ticker not in stays:
                continue  # (a current list newer than the membership file)
            row = current.get(ticker)
            info = trading.resolve(ticker)
            members.append(
                Member(
                    info=info if info is not None else _info(ticker, row),
                    stays=tuple(stays[ticker]),
                )
            )
        etfs = [s for s in trading.symbols if s.type == "etf" and calendar_for(s) == "nyse"]
        path, by_symbol = folder / "nasdaq100_current.csv", {m.info.symbol: m.info for m in members}
        nasdaq = [
            by_symbol.get(ticker)
            or trading.resolve(ticker)
            or _info(ticker, (ticker, name, "", "", "")).model_copy(
                update={"exchange": "NASDAQ", "group": industry}
            )
            for ticker, name, industry in (
                _rows(path, ("ticker", "name", "industry")) if path.exists() else []
            )
        ]
        return cls(members, etfs, as_of, nasdaq, _as_of(path) if nasdaq else None)

    def today(self) -> list[SymbolInfo]:
        """The members of the index as of the file's day."""
        return [m.info for m in self.members if m.current]

    def member(self, symbol: str) -> Member | None:
        return self._by_symbol.get(symbol)

    def on(self, day: date) -> list[str]:
        """The members of the index on ``day``: what a run over the past may see that day."""
        return [m.info.symbol for m in self.members if any(s.holds(day) for s in m.stays)]

    def order(self) -> list[SymbolInfo]:
        """The load order: one current member of each sector in turn, then the past members, so
        a partial load is balanced across the sectors."""
        by_sector: dict[str | None, list[SymbolInfo]] = {}
        for m in self.members:
            if m.current:
                by_sector.setdefault(m.info.sector, []).append(m.info)
        turns = itertools.zip_longest(*by_sector.values())
        current = [info for turn in turns for info in turn if info is not None]
        return [*current, *(m.info for m in self.members if not m.current)]

    def uncovered(self, symbol: str, days: IntArray, since: date) -> str | None:
        """Why the daily bars at ``days`` (UTC midnights) are not this member's own, or None:
        they must cover ``COVERED`` of the NYSE sessions of its stays from ``since``."""
        found = self.member(symbol)
        if found is None:
            return None
        calendar, _, _ = sessions("nyse")
        held = np.unique(np.asarray(days, dtype=np.int64) // SECONDS_PER_DAY)
        want = have = 0
        for stay in found.stays:
            first = max(stay.first, since).toordinal() - _EPOCH
            last = (stay.last or self.as_of).toordinal() - _EPOCH
            if last < first:
                continue
            open_ = calendar[(calendar >= first) & (calendar <= last)]
            want += len(open_)
            have += int(np.isin(open_, held).sum())
        if want == 0 or have >= COVERED * want:
            return None
        return (
            f"its bars cover {fmt(100 * have / want, 'percent')} of its sessions in the index: "
            "not taken as its own (the ticker may now be another company's)"
        )


_EPOCH = date(1970, 1, 1).toordinal()
_CURRENT = ("ticker", "name", "sector", "industry", "cik")


def _info(ticker: str, row: tuple[str, ...] | None) -> SymbolInfo:
    sector = row[2] if row is not None and row[2] in _SECTORS else None
    return SymbolInfo(
        symbol=ticker,
        display=ticker,
        name=row[1] if row is not None else f"{ticker} (a past member of the S&P 500)",
        type="stock",
        group=GROUP,
        exchange="NYSE",  # the calendar; the listing exchange is not in the files
        sector=cast("Sector | None", sector),
        industry=row[3] if row is not None and row[3] else None,
    )


def _rows(path: Path, header: tuple[str, ...]) -> list[tuple[str, ...]]:
    """The data rows of a CSV whose lines starting with "#" are notes."""
    with path.open(encoding="utf-8", newline="") as handle:
        lines = [line for line in handle if not line.startswith("#")]
    reader = csv.reader(lines)
    found = tuple(next(reader, ()))
    if found != header:
        raise ValueError(f"{path.name}: expected the columns {header}, found {found}")
    return [tuple(row) for row in reader if row]


def _as_of(path: Path) -> date:
    with path.open(encoding="utf-8") as handle:
        return date.fromisoformat(handle.readline().split("as of ", 1)[1][:10])


def _stays(path: Path) -> tuple[dict[str, list[Stay]], date]:
    as_of = _as_of(path)
    stays: dict[str, list[Stay]] = {}
    for ticker, first, last in _rows(path, ("ticker", "first", "last")):
        stay = Stay(date.fromisoformat(first), date.fromisoformat(last) if last else None)
        stays.setdefault(ticker, []).append(stay)
    return stays, as_of
