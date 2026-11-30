"""Corporate actions: Alpaca's list checked against Yahoo's dividends and splits (A4b, ADR 0061).

ChartLab's prices come from Yahoo: split-adjusted OHLC and a dividend-adjusted ``adj_close``.
Alpaca's ``/v1/corporate-actions`` is an independent list of the same events. What the user's
recording showed (2026-11-30: AAPL, NVDA, SPY and BRK.B since 2016, every count as it should be):

- The answer is ``{"corporate_actions": {<type, plural>: [...]}, "next_page_token": ...}``; a type
  with no event is absent. Without ``start`` and ``end`` it is empty (today only).
- A cash dividend's ``rate`` is per share **of its day**: AAPL's 0.52 of 2016-02-04 is 0.13 after
  the 4:1 split of 2020. Yahoo's dividends are already divided by the later splits (0.13), so
  Alpaca's are divided by the product of Alpaca's later splits before they are compared:
  :math:`D' = D / \\prod_{s:\\ ex_s > ex_D} new_s / old_s`.
- The price moves on ``ex_date``. ``process_date`` is the ex date in old rows and the payable date
  in new ones, and the old rows have no ``cusip``, ``record_date`` or ``payable_date``: only
  ``ex_date`` is read. A split's ``payable_date`` comes *before* its ex date (due bills).
- A merger names both sides: NVDA bought Mellanox for cash in 2020 (``acquirer_symbol`` NVDA),
  which does not touch NVDA's price. An event is the symbol's when the symbol is in any of its
  ``*symbol`` fields but ``acquirer_symbol``.

**The comparison.** Dividends of one ex date are summed on each side (Yahoo adds a special one to
the regular one). Events of one kind within ``MATCH_DAYS`` calendar days pair up, the nearest
pairs first. It disagrees when the dates are more than one weekday apart, when a
dividend differs by more than ``max(CENT, DIVIDEND_RTOL * yahoo)`` or a split ratio by more than
a millionth; an event on one side only disagrees too. Other types (spin-offs, name changes,
mergers of the symbol...) are listed, not compared. Nothing is corrected: a disagreement is shown.
"""

from __future__ import annotations

import math
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

import numpy as np

from app.data.providers.alpaca_stream import alpaca_symbol
from app.data.providers.base import ProviderError
from app.errors import DataUnavailableError
from app.models.symbols import SymbolInfo

START = date(2016, 1, 1)
"""Alpaca's history starts in 2016: older events are not compared."""
MARGIN = timedelta(days=60)
"""Asked of Alpaca on each side of the window: its filter may follow another date than the ex
date (a dividend is paid weeks after it), and the events are then cut by their ex date."""
MATCH_DAYS = 5
CENT = 0.01
DIVIDEND_RTOL = 0.005
SPLIT_RTOL = 1e-6
SPLIT_TYPES = ("forward_splits", "reverse_splits")
COMPARED = frozenset({"cash_dividends", *SPLIT_TYPES})

Kind = Literal["dividend", "split"]
Status = Literal["match", "date", "amount", "only_alpaca", "only_yahoo"]


@dataclass(frozen=True, slots=True)
class Event:
    kind: Kind
    ex_date: date
    value: float  # a dividend per share of today (split-adjusted), or a split's new/old ratio


@dataclass(frozen=True, slots=True)
class Row:
    kind: Kind
    alpaca_date: date | None
    alpaca: float | None
    yahoo_date: date | None
    yahoo: float | None
    status: Status


@dataclass(frozen=True, slots=True)
class Other:
    type: str
    date: date | None
    detail: str


@dataclass(frozen=True, slots=True)
class Check:
    start: date
    end: date
    rows: list[Row]
    other: list[Other]

    @property
    def disagreements(self) -> int:
        return sum(r.status != "match" for r in self.rows)


RawActions = Mapping[str, Sequence[Mapping[str, Any]]]
AlpacaActions = Callable[[SymbolInfo, date, date], RawActions]
"""(symbol, start, end) -> Alpaca's ``corporate_actions`` object (``AlpacaProvider``)."""
YahooActions = Callable[[SymbolInfo, date, date], tuple[list[Event], date | None]]
"""(symbol, start, end) -> Yahoo's dividends and splits, and the date of its last bar
(``BarService.yahoo_actions``: Yahoo's breaker and backoff)."""


def alpaca_events(
    actions: RawActions, symbol: str, until: date = date.max
) -> tuple[list[Event], list[Other]]:
    """``symbol``'s (Alpaca's spelling) dividends and splits, and its other actions. A dividend is
    divided by the later splits up to ``until`` only: Yahoo's list has not applied one announced
    for after its last bar."""
    try:
        splits = [
            Event("split", date.fromisoformat(r["ex_date"]), float(r["new_rate"]) / r["old_rate"])
            for t in SPLIT_TYPES
            for r in actions.get(t, ())
            if r.get("symbol") == symbol
        ]
        paid: dict[date, float] = {}
        for r in actions.get("cash_dividends", ()):
            if r.get("symbol") == symbol:
                day = date.fromisoformat(r["ex_date"])
                later = math.prod(s.value for s in splits if day < s.ex_date <= until)
                paid[day] = paid.get(day, 0.0) + float(r["rate"]) / later
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        raise ProviderError(f"Unexpected corporate action from Alpaca: {exc!r}") from None
    other = [
        Other(kind, _first_date(r), ", ".join(f"{k} {v}" for k, v in r.items() if _shown(k)))
        for kind, rows in actions.items()
        if kind not in COMPARED
        for r in rows
        if any(
            k.endswith("symbol") and k != "acquirer_symbol" and v == symbol for k, v in r.items()
        )
    ]
    dividends = [Event("dividend", d, v) for d, v in paid.items()]
    return dividends + splits, other


def _shown(key: str) -> bool:
    return key.endswith(("symbol", "rate"))


def _first_date(row: Mapping[str, Any]) -> date | None:
    for key in ("ex_date", "effective_date", "process_date"):
        try:
            return date.fromisoformat(row[key])
        except (KeyError, TypeError, ValueError):
            continue
    return None


def compare(alpaca: Sequence[Event], yahoo: Sequence[Event]) -> list[Row]:
    """Pairs of one kind within ``MATCH_DAYS``, the nearest first; newest first."""
    pairs = sorted(
        (abs((y.ex_date - a.ex_date).days), i, j)
        for i, a in enumerate(alpaca)
        for j, y in enumerate(yahoo)
        if y.kind == a.kind and abs((y.ex_date - a.ex_date).days) <= MATCH_DAYS
    )
    match: dict[int, int] = {}
    for _, i, j in pairs:
        if i not in match and j not in match.values():
            match[i] = j
    rows: list[Row] = []
    for i, a in enumerate(alpaca):
        if i in match:
            y = yahoo[match[i]]
            rows.append(Row(a.kind, a.ex_date, a.value, y.ex_date, y.value, _status(a, y)))
        else:
            rows.append(Row(a.kind, a.ex_date, a.value, None, None, "only_alpaca"))
    paired = set(match.values())
    rows += [
        Row(y.kind, None, None, y.ex_date, y.value, "only_yahoo")
        for j, y in enumerate(yahoo)
        if j not in paired
    ]
    return sorted(
        rows, key=lambda r: max(d for d in (r.alpaca_date, r.yahoo_date) if d), reverse=True
    )


def _status(a: Event, y: Event) -> Status:
    first, last = sorted((a.ex_date, y.ex_date))
    if int(np.busday_count(first, last)) > 1:
        return "date"
    if a.kind == "dividend":
        off = abs(a.value - y.value) > max(CENT, DIVIDEND_RTOL * y.value)
    else:
        off = not math.isclose(a.value, y.value, rel_tol=SPLIT_RTOL)
    return "amount" if off else "match"


def _utc_today() -> date:
    return datetime.now(UTC).date()


class CorporateActions:
    """The check of a symbol, done when its chart opens and kept for the day."""

    def __init__(
        self,
        alpaca: AlpacaActions,
        yahoo: YahooActions,
        *,
        today: Callable[[], date] = _utc_today,
    ) -> None:
        self._alpaca, self._yahoo, self._today = alpaca, yahoo, today
        # shortcut: one lock for every symbol (a check is two calls, once a day per symbol);
        # a lock per symbol if checks of different symbols ever queue visibly.
        self._lock = threading.Lock()
        self._checked: dict[str, tuple[date, Check]] = {}

    def check(self, info: SymbolInfo) -> Check:
        """Raises DataUnavailableError when either side cannot be read (nothing is kept then)."""
        today = self._today()
        with self._lock:
            held = self._checked.get(info.symbol)
            if held is not None and held[0] == today:
                return held[1]
            yahoo, last = self._yahoo(info, START, today)
            end = last or today  # an ex date after Yahoo's last bar is not in its list yet
            try:
                raw = self._alpaca(info, START - MARGIN, end + MARGIN)
                alpaca, other = alpaca_events(raw, alpaca_symbol(info.symbol), end)
            except ProviderError as exc:
                raise DataUnavailableError(
                    f"Alpaca's corporate actions for {info.symbol}: {exc}"
                ) from exc
            inside = [e for e in alpaca if START <= e.ex_date <= end]
            done = Check(
                START,
                end,
                compare(inside, [e for e in yahoo if START <= e.ex_date <= end]),
                sorted(other, key=lambda o: o.date or date.min, reverse=True),
            )
            self._checked[info.symbol] = (today, done)
            return done
