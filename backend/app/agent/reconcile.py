r"""Reconciliation (AG3, ADR 0092): a forward agent's journal against a run on the final data, and
its fills against the market.

**The bars a run read.** Each run of a forward agent writes beside its journal (``agent_seen``)
the bars it read that were not final yet: the new ones since the last run, the provisional tail
(Yahoo's, after SIP's last bar) and those that were provisional at the last run, only where they
are new or changed; its ``run`` row keeps the span it read, a sleeve's first and last bar
(``detail.seen``). Those are the only bars that can differ from the final data, but a corporate
action, which rescales the whole history.

**The final run** is the agent run again from its start to the cursor :math:`R` (the earlier of its
last run's cursor and now minus ``FINAL_S``: SIP's bars are final there), on the bars as known at
R's session, with no provisional tail. **The journal's decisions** are its ``order`` and ``fill``
rows known by :math:`R`, as written when their bar was new: a row a later run appended for a bar
before that run's last cursor is the journal's own correction (a restatement), not a decision taken
then; the rows it replaced (``gone``) stay.

**Matching.** A decision is what it is about: its kind, sleeve, bar and action. One on each side is
the **same** when the side, the reason, the place in the bar, the units, the price and a priced
order's kind and limit agree (to ``SAME``), else **changed**; one side only is **journal only** or
**final only**. The same decision written more than ``GRACE_S`` after the open it was for is
**late**.

**One reason a difference**, the first that fits, from the strongest evidence to the weakest
(``REASONS``): a **corporate action** (a bar the deciding run read is the final one times one factor
:math:`k \ne 1`, all of its open, high, low and close to ``FACTOR``, and a price of both sides is
the other times its own bar's :math:`k`); a **halt** (E8's, on the decision's bar or next to it);
a **missing bar** (the decision's bar is not in the final data, or within the span the deciding run
read it had a bar the final data lacks, or lacked one the final data has); **revised** (a
provisional bar the deciding run read differs from the final one); **late** (an identical
decision, written late); else none. A difference with no evidence of its own **follows** the
nearest one before it in its sleeve, else, when only its units or price moved, in the account
(the size reads the account's equity), and takes its reason; with none, it is **unexplained**,
beside what the deciding run was computed with that has another version in the final run, today's
code (ADR 0332): a fact that may explain it, not a reason.
The deciding run of a journal row is the run that wrote it; of a decision the journal lacks, the
first run that reached its bar.

**Execution realism**, on the final run's fills (the backtester's own prices, so that what is
measured calibrates it): the SIP quote that would have filled the order at its moment (the ask
for a buy, the bid for a sale): one second after the bar's open, one second before its close,
or, for a level inside the bar, the second the tape first reached it (``MAX_PAGES`` pages a bar,
else not checked). A quote is at its day's prices; a bar's price is that times
:math:`c_d = f_d / F_d` (the dividend factor the bars carry over the split factor since). The
implementation shortfall is :math:`s\,(Q - P)/P` in bps for a buy :math:`s = 1`, a sale
:math:`s = -1` (positive: the market was worse than the engine assumed), and the same against the
official auction price (E7) at a session's open or close. The slippage that would have priced the
fill at the quote is :math:`m = a + \mathrm{sf}\,(1 + s\,a)` for the engine's :math:`a` (exact:
:math:`P = p(1 + s a)`, :math:`Q = p(1 + s m)`).

**The tape check** of each limit order (filled, expired, cancelled or still waiting), over the
bars it waited: the SIP trades that set the price, the volume traded strictly beyond its price
(**through**), at it only (**touched**), or neither (**not reached**); ``MAX_PAGES`` pages a bar at
most, else **not checked**. Each quote and verdict is asked once: a report reuses the last one's.

**Costs:** each kind of fill's assumed and measured slippage; from ``MIN_FILLS`` fills of the
kinds that pay it, a proposed setting (never below 0). Nothing here changes a setting.
"""

from __future__ import annotations

import bisect
import itertools
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from statistics import median
from typing import Literal, Protocol, cast

import numpy as np
from pydantic import BaseModel, Field

from app.backtest.engine import AT_CLOSE, AT_OPEN, Execution, Order
from app.backtest.market import open_times
from app.backtest.profiles import ProfileId
from app.data.halts import AFTER, BEFORE, FROZEN, HELD_CLOSE
from app.data.providers.alpaca import AlpacaProvider, serves
from app.data.providers.base import ProviderError
from app.data.seconds import Trades, flags
from app.data.sessions import daily_factor_per_session
from app.display import fmt
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval
from app.models.symbols import SymbolInfo

from .accounts import late, next_open
from .journal import JournalRow, SeenBar, equal
from .runner import AgentRun, SleeveRun

SAME = 1e-9  # relative: two prices or units that are the same
FACTOR = 1e-6  # relative: a rescale's factor, the same on every price
MAX_PAGES = 20  # a bar's pages of trades read at most
MIN_FILLS = 20  # fills that pay the slippage before a setting is proposed
BPS = 1e4

Reason = Literal["corporate_action", "halt", "missing_bar", "revised", "late", "unexplained"]
What = Literal["changed", "journal_only", "final_only", "late"]
FillKind = Literal["open", "close", "stop", "limit"]
Verdict = Literal["through", "touched", "not_reached", "not_checked"]
SLIPPED: tuple[FillKind, ...] = ("open", "close", "stop")
NO_TAPE = "No SIP access: the Alpaca keys are not set"
CAPPED = f"More than {MAX_PAGES} pages of trades in a bar: read in part"


class Difference(BaseModel):
    n: int = Field(description="Its number, for a consequence's `follows`")
    what: What
    reason: Reason
    follows: int | None = Field(default=None, description="The difference it is a consequence of")
    bar: int | None = Field(default=None, description="The bar the evidence is about (UTC epoch s)")
    evidence: str = ""
    journal: JournalRow | None = None
    final: JournalRow | None = None


class FillCheck(BaseModel):
    """A fill of the final run against the market."""

    strategy: str
    symbol: str
    interval: Interval
    bar_time: int
    action: Literal["entry", "exit"]
    buy: bool
    kind: FillKind
    price: float = Field(description="The engine's")
    assumed: float = Field(description="The engine's slippage, bps (a limit: 0)")
    moment: int | None = Field(default=None, description="When the quote was taken (UTC epoch s)")
    quote: float | None = Field(default=None, description="The ask of a buy, the bid of a sale")
    shortfall: float | None = Field(default=None, description="Against the quote, bps")
    auction: float | None = Field(default=None, description="The official auction's price")
    auction_shortfall: float | None = Field(default=None, description="Against it, bps")
    checked: bool = Field(default=False, description="The tape was asked (reused by the next)")
    note: str | None = None


class TapeCheck(BaseModel):
    """A limit order against the SIP trades of the bars it waited."""

    strategy: str
    symbol: str
    interval: Interval
    placed: int = Field(description="Its decision's bar (UTC epoch s)")
    buy: bool
    price: float
    ended: Literal["filled", "expired", "cancelled", "waiting"]
    bars: int = Field(description="Bars it waited")
    verdict: Verdict
    beyond: float | None = Field(default=None, description="Shares traded beyond its price")
    note: str | None = None


class SlippageRow(BaseModel):
    kind: FillKind
    fills: int = Field(description="With a quote")
    assumed: float = Field(description="bps")
    measured: float | None = Field(default=None, description="The mean, bps")
    median: float | None = None
    auction: float | None = Field(default=None, description="The mean shortfall, bps")
    auction_fills: int = 0


class Costs(BaseModel):
    profile: ProfileId
    rows: list[SlippageRow]
    needs: int = Field(description="Fills that pay slippage before a proposal")
    proposed: float | None = Field(
        default=None, description=f"The slippage measured, bps, from {MIN_FILLS} fills"
    )


class Report(BaseModel):
    made_at: str = Field(description="UTC, ISO 8601")
    cursor: int = Field(description="Reconciled to (UTC epoch s)")
    same: int
    differences: list[Difference]
    consequences: int
    unexplained: int
    fills: list[FillCheck]
    limits: list[TapeCheck]
    costs: Costs
    tape: bool = Field(description="SIP's quotes and trades were within reach")


class Tape(Protocol):
    """SIP's quotes and trades, at their day's prices (Alpaca's market data only)."""

    def quote(self, info: SymbolInfo, at: int) -> tuple[float, float] | None:
        """(bid, ask) in force at ``at`` (UTC epoch s); None: no quote."""
        ...

    def trades(self, info: SymbolInfo, first: int, last: int) -> Iterator[Trades]:
        """``first..last``'s trades (whole seconds, inclusive), a page at a time."""
        ...

    def splits(self, info: SymbolInfo, days: IntArray) -> FloatArray:
        """:math:`F_d` of each UTC day."""
        ...


class AlpacaTape:
    """``Tape`` from Alpaca's market data, in the background (the chart's loads first); a symbol
    Alpaca does not serve (a synthetic one) has no quote, no trades and no splits."""

    def __init__(self, alpaca: AlpacaProvider) -> None:
        self._alpaca = alpaca

    def quote(self, info: SymbolInfo, at: int) -> tuple[float, float] | None:
        if not serves(info):
            return None
        found = self._alpaca.quote_before(info, at, background=True)
        return (float(found.bid[-1]), float(found.ask[-1])) if len(found.bid) else None

    def trades(self, info: SymbolInfo, first: int, last: int) -> Iterator[Trades]:
        return self._alpaca.trade_pages(info, first, last) if serves(info) else iter(())

    def splits(self, info: SymbolInfo, days: IntArray) -> FloatArray:
        return self._alpaca.day_factors(info, days) if serves(info) else np.ones(len(days))


# ---------------------------------------------------------------------- the bars a run read


def bars_read(
    ran: AgentRun,
    last: JournalRow | None,
    read: Callable[[str, str, int], list[SeenBar]],
) -> tuple[list[SeenBar], dict[str, list[int]]]:
    """What a run writes beside its ``run`` row (module docstring): the bars to record and each
    sleeve's span (``"SYMBOL interval"``: the first bar's time it read not final, or after its
    last bar when none, to its cursor); ``last``: the last run's row; ``read``: the bars recorded
    of a symbol at an interval from a bar's time."""
    spans: dict[str, list[int]] = {}
    out: list[SeenBar] = []
    before = spans_of(last) or {}
    for r in ran.sleeves:
        key = f"{r.info.symbol} {r.interval.value}"
        if key in spans:
            continue
        f, n = r.frame, len(r.frame)
        lo = (
            r.start if last is None else int(np.searchsorted(r.closes, last.known_at or 0, "right"))
        )
        if r.provisional_from is not None:
            lo = min(lo, int(np.searchsorted(f.time, r.provisional_from)))
        since = min([int(f.time[min(lo, n - 1)]), *before.get(key, [])[:1]])
        latest = _latest(read(r.info.symbol, r.interval.value, since))
        # A bar provisional at its last record, and still here: read again (it may be final now).
        pending = [t for t, b in latest.items() if b.provisional and _index(f, t) is not None]
        lo = min([lo, *(int(np.searchsorted(f.time, t)) for t in pending)])
        spans[key] = [int(f.time[lo]) if lo < n else int(f.time[-1]) + 1, ran.cursor]
        for i in range(lo, n):
            provisional = r.provisional_from is not None and f.time[i] >= r.provisional_from
            bar = SeenBar(
                0,
                r.info.symbol,
                r.interval.value,
                int(f.time[i]),
                float(f.open[i]),
                float(f.high[i]),
                float(f.low[i]),
                float(f.close[i]),
                float(f.volume[i]),
                provisional=bool(provisional),
            )
            held = latest.get(bar.bar_time)
            if held is None or not held.same(bar):
                out.append(bar)
    return out, spans


def _latest(bars: Sequence[SeenBar]) -> dict[int, SeenBar]:
    """Each bar's last record."""
    return {b.bar_time: b for b in bars}


@dataclass(frozen=True, slots=True, eq=False)
class _Read:
    """A symbol's bars as the runs read them: each bar's records, oldest first."""

    times: list[int]
    records: dict[int, list[SeenBar]]

    @classmethod
    def of(cls, bars: Sequence[SeenBar]) -> _Read:
        records: dict[int, list[SeenBar]] = {}
        for b in bars:
            records.setdefault(b.bar_time, []).append(b)
        return cls(sorted(records), records)

    def at(self, lo: int, hi: int, run: int) -> dict[int, SeenBar]:
        """The bars of ``lo..hi`` as run ``run`` read them (recorded by it or before)."""
        out: dict[int, SeenBar] = {}
        for t in self.times[
            bisect.bisect_left(self.times, lo) : bisect.bisect_right(self.times, hi)
        ]:
            held = [b for b in self.records[t] if b.run <= run]
            if held:
                out[t] = held[-1]
        return out


# ---------------------------------------------------------------------- the decisions


def decisions(rows: Sequence[JournalRow], cursor: int) -> list[JournalRow]:
    """The journal's orders and fills known by ``cursor``, as written when their bar was new (a
    row for a bar before the last run's cursor then is a restatement: left out)."""
    out: list[JournalRow] = []
    reached: int | None = None
    for r in rows:
        known = r.known_at or 0
        if r.kind == "run":
            reached = max(reached or 0, known)
        elif (
            r.kind in ("order", "fill") and known <= cursor and (reached is None or known > reached)
        ):
            out.append(r)
    return out


def _identity(r: JournalRow) -> tuple[object, ...]:
    return r.kind, r.strategy, r.symbol, r.interval, r.bar_time, r.action


def _close(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a is b
    return abs(a - b) <= SAME * max(abs(a), abs(b)) + 1e-12


def _number(v: object) -> float | None:
    return float(v) if isinstance(v, int | float) else None


def same(a: JournalRow, b: JournalRow) -> bool:
    """The same decision: side, reason, place, units, price (and a priced order's kind and
    limit)."""
    da, db = a.detail or {}, b.detail or {}
    return (
        (a.side, a.reason, a.at, da.get("order")) == (b.side, b.reason, b.at, db.get("order"))
        and _close(a.units, b.units)
        and _close(a.price, b.price)
        and _close(_number(da.get("limit")), _number(db.get("limit")))
    )


def pair(
    journal: Sequence[JournalRow], final: Sequence[JournalRow]
) -> tuple[int, list[tuple[What, JournalRow | None, JournalRow | None]]]:
    """The same decisions (counted) and the differences: each identity's same pairs first, then
    the rest in order as changed, the leftovers on one side only."""
    groups: dict[tuple[object, ...], tuple[list[JournalRow], list[JournalRow]]] = {}
    for r in journal:
        groups.setdefault(_identity(r), ([], []))[0].append(r)
    for e in final:
        groups.setdefault(_identity(e), ([], []))[1].append(e)
    count = 0
    out: list[tuple[What, JournalRow | None, JournalRow | None]] = []
    for js, fs in groups.values():
        rest: list[JournalRow] = []
        for f in fs:
            j = next((j for j in js if same(j, f)), None)
            if j is None:
                rest.append(f)
                continue
            js.remove(j)
            if _late(j):
                out.append(("late", j, f))
            else:
                count += 1
        for j, f in itertools.zip_longest(js, rest):
            out.append(("changed" if j and f else "journal_only" if j else "final_only", j, f))
    return count, out


def _late(row: JournalRow) -> bool:
    return bool(row.wall) and late(row, datetime.fromisoformat(row.wall))


# ---------------------------------------------------------------------- the reasons


@dataclass(frozen=True, slots=True)
class _Run:
    seq: int
    cursor: int
    spans: dict[str, list[int]] | None  # none: written before AG3
    versions: dict[str, int]  # of what computed it (empty: written before ADR 0332)


@dataclass(frozen=True, slots=True, eq=False)
class Evidence:
    """What a reason is proven by: the final run's sleeves, the bars the runs read, the runs."""

    sleeves: dict[tuple[str, str, str], SleeveRun]  # by strategy, symbol, interval
    read: dict[tuple[str, str], _Read]  # by symbol, interval
    runs: list[_Run]
    versions: dict[str, int]  # of what computed the final run

    @classmethod
    def of(
        cls,
        ran: AgentRun,
        rows: Sequence[JournalRow],
        read: Callable[[str, str], list[SeenBar]],
    ) -> Evidence:
        """``read``: the bars recorded of a symbol at an interval."""
        sleeves = {(r.frozen.name, r.info.symbol, r.interval.value): r for r in ran.sleeves}
        bars = {(s, iv): _Read.of(read(s, iv)) for _, s, iv in sleeves}
        runs: list[_Run] = []
        versions: dict[str, int] = {}
        for r in rows:
            if r.kind == "run":
                versions = cast("dict[str, int]", (r.detail or {}).get("versions", versions))
                runs.append(_Run(r.seq, r.known_at or 0, spans_of(r), versions))
        return cls(sleeves, bars, runs, ran.versions)

    def deciding(self, j: JournalRow | None, f: JournalRow | None) -> _Run | None:
        """The run that wrote ``j``; for ``f`` alone, the first that reached its bar."""
        if j is not None:
            return next((r for r in self.runs if r.seq > j.seq), None)
        known = (f.known_at or 0) if f is not None else 0
        return next((r for r in self.runs if r.cursor >= known), None)

    def older(self, j: JournalRow | None, f: JournalRow | None) -> str:
        """What the deciding run was computed with that has another version now."""
        run = self.deciding(j, f)
        if run is None:
            return ""
        if not run.versions:
            return "Decided before the versions of the formulas were recorded"
        then = run.versions
        moved = [
            f"{k} {v} → {now}" for k, v in then.items() if (now := self.versions.get(k, v)) != v
        ]
        return f"Decided before a formula changed: {', '.join(moved)}" if moved else ""


def spans_of(row: JournalRow | None) -> dict[str, list[int]] | None:
    """A ``run`` row's spans read (``detail.seen``); None: written before AG3."""
    found = None if row is None else (row.detail or {}).get("seen")
    if not isinstance(found, dict):
        return None
    out: dict[str, list[int]] = {}
    for k, v in cast("dict[str, object]", found).items():
        if isinstance(v, list):
            out[k] = [int(x) for x in cast("list[int]", v)]
    return out


Found = tuple[Reason, int | None, str]


def reason_of(what: What, j: JournalRow | None, f: JournalRow | None, ev: Evidence) -> Found | None:
    """The first reason with evidence (module docstring), None: none of its own."""
    row = j if j is not None else f
    assert row is not None  # noqa: S101 - one side at least
    if what == "late":
        assert j is not None  # noqa: S101 - a late pair has both
        minutes = (datetime.fromisoformat(j.wall).timestamp() - next_open(j.known_at or 0)) / 60
        return (
            "late",
            row.bar_time,
            f"Written {fmt(minutes, 'count')} min after the open it was for",
        )
    sleeve = ev.sleeves.get((row.strategy or "", row.symbol or "", row.interval or ""))
    t = row.bar_time or 0
    run = ev.deciding(j, f)
    span = (
        None if run is None or run.spans is None else run.spans.get(f"{row.symbol} {row.interval}")
    )
    read = ev.read.get((row.symbol or "", row.interval or ""))
    window: dict[int, SeenBar] = {}
    if run is not None and span is not None and read is not None:
        window = read.at(span[0], min(t, span[1]), run.seq)
    return (
        _corporate(j, f, sleeve, window, t)
        or _halt(sleeve, t)
        or _missing(sleeve, window, span, t)
        or _revised(sleeve, window)
    )


def _index(frame: BarFrame, t: int) -> int | None:
    i = int(np.searchsorted(frame.time, t))
    return i if i < len(frame) and int(frame.time[i]) == t else None


def _ohlc(frame: BarFrame, i: int) -> FloatArray:
    return np.array([frame.open[i], frame.high[i], frame.low[i], frame.close[i]])


def _corporate(
    j: JournalRow | None,
    f: JournalRow | None,
    sleeve: SleeveRun | None,
    window: dict[int, SeenBar],
    t: int,
) -> Found | None:
    if sleeve is None:
        return None
    rescaled: list[tuple[int, float]] = []
    for time, b in sorted(window.items()):
        i = _index(sleeve.frame, time)
        if i is None:
            continue
        k = _ohlc(sleeve.frame, i) / np.array(b.values()[:4])
        if np.all(np.isfinite(k)) and k.max() / k.min() - 1 <= FACTOR and abs(k[3] - 1) > FACTOR:
            rescaled.append((time, float(k[3])))
    if not rescaled:
        return None
    time, k = next(((s, k) for s, k in rescaled if s == t), rescaled[-1])
    if (
        j is not None
        and f is not None
        and j.price
        and f.price
        and abs(f.price / j.price / k - 1) > FACTOR
    ):
        return None
    change = fmt(k - 1, "fraction", signed=True)
    change = "less than 0.01%" if change == "0.00%" else change
    return "corporate_action", time, f"The bar was rescaled by {change} since the run read it"


def _halt(sleeve: SleeveRun | None, t: int) -> Found | None:
    if sleeve is None or sleeve.frame.halt is None:
        return None
    i = _index(sleeve.frame, t)
    if i is None:
        return None
    for k in range(max(i - 1, 0), min(i + 2, len(sleeve.frame))):
        h = sleeve.frame.halt[k]
        if h[FROZEN] > 0 or h[HELD_CLOSE] > 0 or np.isfinite(h[BEFORE]) or np.isfinite(h[AFTER]):
            return "halt", int(sleeve.frame.time[k]), "A trading halt was recorded on this bar"
    return None


def _missing(
    sleeve: SleeveRun | None, window: dict[int, SeenBar], span: list[int] | None, t: int
) -> Found | None:
    if sleeve is None or _index(sleeve.frame, t) is None:
        return "missing_bar", t, "The final data has no bar here"
    times = sleeve.frame.time
    for time in window:
        if _index(sleeve.frame, time) is None:
            return "missing_bar", time, "The run read a bar the final data does not have"
    if span is not None:
        final = times[(times >= span[0]) & (times <= min(t, span[1]))]
        lacked = [int(x) for x in final if int(x) not in window]
        if lacked:
            return "missing_bar", lacked[0], "The run did not have this bar of the final data"
    return None


def _revised(sleeve: SleeveRun | None, window: dict[int, SeenBar]) -> Found | None:
    if sleeve is None:
        return None
    for time, b in sorted(window.items()):
        i = _index(sleeve.frame, time)
        if i is None or not b.provisional:
            continue
        final = (*_ohlc(sleeve.frame, i).tolist(), float(sleeve.frame.volume[i]))
        if not all(equal(a, z, SAME) for a, z in zip(b.values(), final, strict=True)):
            # Enough digits to tell the two closes apart (a revision may be in the 4th).
            d = next((d for d in range(2, 9) if round(b.close, d) != round(final[3], d)), 2)
            return (
                "revised",
                time,
                f"Read provisional: close {fmt(b.close, 'price', decimals=d)}, "
                f"volume {fmt(b.volume, 'count')}; final: close "
                f"{fmt(final[3], 'price', decimals=d)}, volume {fmt(final[4], 'count')}",
            )
    return None


def classify(
    pairs: Sequence[tuple[What, JournalRow | None, JournalRow | None]], ev: Evidence
) -> list[Difference]:
    """Each difference numbered in the order it became known, with its reason (module
    docstring)."""

    def order(p: tuple[What, JournalRow | None, JournalRow | None]) -> tuple[object, ...]:
        row = p[1] or p[2]
        assert row is not None  # noqa: S101 - one side at least
        return (
            row.known_at or 0,
            row.strategy or "",
            row.symbol or "",
            row.bar_time or 0,
            row.kind == "order",
            row.seq,
        )

    out: list[Difference] = []
    for n, (what, j, f) in enumerate(sorted(pairs, key=order), start=1):
        found = reason_of(what, j, f, ev)
        if found is None:
            d = Difference(n=n, what=what, reason="unexplained", journal=j, final=f)
            cause = _cause(out, what, j, f)
            if cause is not None:
                root = cause.follows or cause.n
                d = d.model_copy(update={"reason": cause.reason, "follows": root})
            if d.reason == "unexplained":
                d = d.model_copy(update={"evidence": ev.older(j, f)})
        else:
            reason, bar, text = found
            d = Difference(
                n=n, what=what, reason=reason, bar=bar, evidence=text, journal=j, final=f
            )
        out.append(d)
    return out


def _cause(
    before: Sequence[Difference], what: What, j: JournalRow | None, f: JournalRow | None
) -> Difference | None:
    """The nearest difference before it in its sleeve; else, when only its size or price moved
    (the account's equity sizes every sleeve), the nearest in the account. Never a late one: an
    identical decision moves nothing."""
    row = j or f
    assert row is not None  # noqa: S101 - one side at least
    sleeve = (row.strategy, row.symbol, row.interval)
    moved = [d for d in before if d.reason != "late"]

    def of(d: Difference) -> tuple[str | None, str | None, str | None]:
        r = d.journal or d.final
        return (None, None, None) if r is None else (r.strategy, r.symbol, r.interval)

    own = [d for d in moved if of(d) == sleeve]
    if own:
        return own[-1]
    sized = j is not None and f is not None and what == "changed" and _kept(j) == _kept(f)
    return moved[-1] if sized and moved else None


def _kept(r: JournalRow) -> tuple[object, ...]:
    """What an equity's move cannot change: the side, the reason, the place, the order."""
    detail = r.detail or {}
    return r.side, r.reason, r.at, detail.get("order"), _number(detail.get("limit"))


# ---------------------------------------------------------------------- realism


Factor = Callable[[SleeveRun, int], float]
"""A sleeve's :math:`c_d` at a bar's time: its bars' price of a price of the day's tape."""


def factor_of(daily: Callable[[SymbolInfo], BarFrame], tape: Tape) -> Factor:
    """:math:`c_d = f_d / F_d` (module docstring), each symbol's daily bars read once."""
    frames: dict[str, BarFrame] = {}

    def c(r: SleeveRun, time: int) -> float:
        day = np.array([time // SECONDS_PER_DAY], dtype=np.int64)
        f = 1.0
        if r.adjusted:
            d = frames.get(r.info.symbol)
            if d is None:
                d = frames[r.info.symbol] = daily(r.info)
            f = float(daily_factor_per_session(day, d.time, d.adj_close / d.close)[0])
        return f / float(tape.splits(r.info, day)[0])

    return c


def _kind(entries: Sequence[Order], e: Execution) -> FillKind:
    """Which kind of fill: a market order's at the open or the close, a level's (a stop, a
    trailing stop, a target, a stop entry: slipped) or a limit's (not); ``entries``: the
    sleeve's entry orders, in order."""
    if e.opening:
        k = bisect.bisect_right([o.index for o in entries], e.index)
        made = entries[k - 1] if k else None
        kind = "market" if made is None else made.kind
        if kind in ("limit", "limit_on_open", "limit_on_close"):
            return "limit"
        if kind == "stop_limit" and made is not None and made.limit is not None:
            return "limit" if _close(e.price, made.limit) else "stop"
        if kind in ("stop", "stop_limit"):
            return "stop"
    elif e.reason in ("stop", "trailing", "target"):
        return "stop"
    return "open" if e.at == AT_OPEN else "close" if e.at == AT_CLOSE else "stop"


def fill_checks(
    sleeves: Sequence[SleeveRun],
    tape: Tape | None,
    factor: Factor | None,
    before: Sequence[FillCheck] = (),
) -> list[FillCheck]:
    """Each fill of the final run against the quote and the auction (module docstring); a fill
    the last report checked keeps its quote."""
    kept = {_fill_key(c): c for c in before if c.checked}
    out: list[FillCheck] = []
    for r in sleeves:
        slip = r.settings.slippage
        result = r.traded.result
        entries = [o for o in result.orders if o.action in ("open", "reverse")]
        for e in result.executions:
            if e.reason == "end":
                continue
            buy = (e.side if e.opening else -e.side) == 1
            kind = _kind(entries, e)
            check = FillCheck(
                strategy=r.frozen.name,
                symbol=r.info.symbol,
                interval=r.interval,
                bar_time=int(r.frame.time[e.index]),
                action="entry" if e.opening else "exit",
                buy=buy,
                kind=kind,
                price=e.price,
                assumed=0.0 if kind == "limit" else slip * BPS,
            )
            held = kept.get(_fill_key(check))
            if held is not None:
                out.append(held)
                continue
            check = _auction(check, r, e.index, e.at)
            out.append(_quoted(check, r, e.index, e.at, tape, factor))
    return out


def _fill_key(c: FillCheck) -> tuple[object, ...]:
    return c.strategy, c.symbol, c.interval, c.bar_time, c.action, c.buy, c.kind, c.price


def _bps(buy: bool, real: float, price: float) -> float:
    return (1 if buy else -1) * (real - price) / price * BPS


def _auction(check: FillCheck, r: SleeveRun, i: int, at: int) -> FillCheck:
    a = r.frame.auction
    if a is None or at not in (AT_OPEN, AT_CLOSE):
        return check
    price = float(a[i, 0 if at == AT_OPEN else 2])
    if not np.isfinite(price):
        return check
    return check.model_copy(
        update={"auction": price, "auction_shortfall": _bps(check.buy, price, check.price)}
    )


def _bar_open(r: SleeveRun, i: int) -> int:
    """When bar ``i`` opens: an intraday bar at its time, a longer one at its first session's
    open."""
    time = r.frame.time[i : i + 1]
    iv = r.interval if r.interval.is_intraday else Interval.D1
    return int(open_times(time, iv, r.info)[0])


def _quoted(
    check: FillCheck, r: SleeveRun, i: int, at: int, tape: Tape | None, factor: Factor | None
) -> FillCheck:
    if tape is None or factor is None:
        return check.model_copy(update={"note": NO_TAPE})
    try:
        return _quote(check, r, i, at, tape, factor)
    except ProviderError as e:  # this fill only; not kept, so the next report asks again
        return check.model_copy(update={"note": f"Not checked: {e}"})


def _quote(
    check: FillCheck, r: SleeveRun, i: int, at: int, tape: Tape, factor: Factor
) -> FillCheck:
    c = factor(r, check.bar_time)
    if at == AT_OPEN:
        moment, at_quote = _bar_open(r, i) + 1, 0
    elif at == AT_CLOSE:
        moment, at_quote = int(r.closes[i]) - 1, 0
    else:  # a level inside the bar: the quote in force in the second the tape first reached it
        level = check.price / (1 + (1 if check.buy else -1) * check.assumed / BPS)
        direction = 1 if level >= float(r.frame.open[i]) else -1
        first, last = _bar_open(r, i), int(r.closes[i]) - 1
        reached, complete = _reached(tape, r.info, first, last, level / c, direction)
        if reached is None:
            note = (
                "The tape did not reach the level"
                if complete
                else f"Not checked: the level not reached in {MAX_PAGES} pages of trades"
            )
            return check.model_copy(update={"checked": True, "note": note})
        moment, at_quote = reached, 1
    found = tape.quote(r.info, moment + at_quote)
    side = None if found is None else found[1] if check.buy else found[0]
    if not side:
        return check.model_copy(update={"checked": True, "moment": moment, "note": "No quote"})
    quote = side * c
    return check.model_copy(
        update={
            "checked": True,
            "moment": moment,
            "quote": quote,
            "shortfall": _bps(check.buy, quote, check.price),
        }
    )


def _reached(
    tape: Tape, info: SymbolInfo, first: int, last: int, level: float, direction: int
) -> tuple[int | None, bool]:
    """The second of the first trade that set the price at or beyond ``level`` (``direction``:
    1 above, -1 below); whether all the pages were read."""
    pages = 0
    for page in itertools.islice(tape.trades(info, first, last), MAX_PAGES):
        pages += 1
        sets, _ = flags(page)
        hit = sets & ((page.price - level) * direction >= 0)
        if hit.any():
            return int(page.time_ns[int(np.argmax(hit))] // 1_000_000_000), True
    return None, pages < MAX_PAGES


def tape_checks(
    sleeves: Sequence[SleeveRun],
    tape: Tape | None,
    factor: Factor | None,
    before: Sequence[TapeCheck] = (),
) -> list[TapeCheck]:
    """Each limit order against the trades of the bars it waited (module docstring); one the
    last report checked and that has ended keeps its verdict."""
    kept = {_tape_key(c): c for c in before if c.verdict != "not_checked" or c.note == CAPPED}
    out: list[TapeCheck] = []
    for r in sleeves:
        result = r.traded.result
        for k, o in enumerate(result.orders):
            if o.action not in ("open", "reverse") or o.kind != "limit" or o.price is None:
                continue
            ended, end = _end(r, k, o)
            if end <= o.index:
                continue
            check = TapeCheck(
                strategy=r.frozen.name,
                symbol=r.info.symbol,
                interval=r.interval,
                placed=int(r.frame.time[o.index]),
                buy=o.side == 1,
                price=o.price,
                ended=ended,
                bars=end - o.index,
                verdict="not_checked",
            )
            held = kept.get(_tape_key(check))
            if held is not None and ended != "waiting":
                out.append(held)
            elif tape is None or factor is None:
                out.append(check.model_copy(update={"note": NO_TAPE}))
            else:
                try:
                    out.append(_through(check, r, range(o.index + 1, end + 1), tape, factor))
                except ProviderError as e:  # this order only; asked again by the next report
                    out.append(check.model_copy(update={"note": f"Not checked: {e}"}))
    return out


def _tape_key(c: TapeCheck) -> tuple[object, ...]:
    return c.strategy, c.symbol, c.interval, c.placed, c.buy, c.price, c.ended


def _end(
    r: SleeveRun, k: int, o: Order
) -> tuple[Literal["filled", "expired", "cancelled", "waiting"], int]:
    """How the order ended and its last bar waited (an expiry at a bar's open: the bar before)."""
    result = r.traded.result
    ended = next(
        (
            x
            for x in result.orders[k + 1 :]
            if x.action in ("cancel", "expire") and x.index > o.index
        ),
        None,
    )
    filled = next((e for e in result.executions if e.opening and e.index > o.index), None)
    if filled is not None and (ended is None or filled.index <= ended.index):
        return "filled", filled.index
    if ended is not None:
        return (
            ("expired", ended.index - 1) if ended.action == "expire" else ("cancelled", ended.index)
        )
    return "waiting", len(r.frame) - 1


def _through(check: TapeCheck, r: SleeveRun, bars: range, tape: Tape, factor: Factor) -> TapeCheck:
    beyond, touched, complete = 0.0, False, True
    sign = 1 if check.buy else -1
    for i in bars:
        level = check.price / factor(r, int(r.frame.time[i]))
        pages = 0
        for page in itertools.islice(
            tape.trades(r.info, _bar_open(r, i), int(r.closes[i]) - 1), MAX_PAGES
        ):
            pages += 1
            sets, counts = flags(page)
            past = sets & (sign * (page.price - level) < -SAME * level)
            beyond += float(page.size[past & counts].sum())
            touched |= bool((sets & (np.abs(page.price - level) <= SAME * level)).any())
        complete &= pages < MAX_PAGES
    if beyond > 0:
        verdict: Verdict = "through"
    elif not complete:
        verdict = "not_checked"
    else:
        verdict = "touched" if touched else "not_reached"
    note = None if complete else CAPPED
    return check.model_copy(update={"verdict": verdict, "beyond": beyond, "note": note})


# ---------------------------------------------------------------------- costs


def costs(profile: ProfileId, fills: Sequence[FillCheck]) -> Costs:
    """Each kind's assumed and measured slippage and the auction's shortfall; the proposal from
    ``MIN_FILLS`` fills that pay the slippage (module docstring)."""
    rows: list[SlippageRow] = []
    pooled: list[float] = []
    for kind in (*SLIPPED, "limit"):
        own = [c for c in fills if c.kind == kind]
        if not own:
            continue
        measured = [_measured(c) for c in own if c.shortfall is not None]
        auctions = [c.auction_shortfall for c in own if c.auction_shortfall is not None]
        if kind in SLIPPED:
            pooled += measured
        rows.append(
            SlippageRow(
                kind=kind,
                fills=len(measured),
                assumed=own[0].assumed,
                measured=float(np.mean(measured)) if measured else None,
                median=median(measured) if measured else None,
                auction=float(np.mean(auctions)) if auctions else None,
                auction_fills=len(auctions),
            )
        )
    proposed = max(float(np.mean(pooled)), 0.0) if len(pooled) >= MIN_FILLS else None
    return Costs(profile=profile, rows=rows, needs=MIN_FILLS, proposed=proposed)


def _measured(c: FillCheck) -> float:
    """:math:`m = a + \\mathrm{sf}\\,(1 + s\\,a)` in bps (module docstring)."""
    assert c.shortfall is not None  # noqa: S101 - callers check
    a, sf = c.assumed / BPS, c.shortfall / BPS
    return (a + sf * (1 + (1 if c.buy else -1) * a)) * BPS


# ---------------------------------------------------------------------- the report


def report_of(
    ran: AgentRun,
    rows: Sequence[JournalRow],
    read: Callable[[str, str], list[SeenBar]],
    profile: ProfileId,
    tape: Tape | None,
    factor: Factor | None,
    before: Report | None,
    now: datetime,
) -> Report:
    """``ran`` (the final run) against the journal's ``rows``, its fills against the market;
    ``before``: the last report, whose quotes and verdicts are kept."""
    final = [e for e in ran.events if e.kind in ("order", "fill")]  # a limit's rows follow them
    count, pairs = pair(decisions(rows, ran.cursor), final)
    differences = classify(pairs, Evidence.of(ran, rows, read))
    fills = fill_checks(ran.sleeves, tape, factor, before.fills if before else ())
    limits = tape_checks(ran.sleeves, tape, factor, before.limits if before else ())
    return Report(
        made_at=now.astimezone(UTC).isoformat(timespec="seconds"),
        cursor=ran.cursor,
        same=count,
        differences=differences,
        consequences=sum(d.follows is not None for d in differences),
        unexplained=sum(d.reason == "unexplained" for d in differences),
        fills=fills,
        limits=limits,
        costs=costs(profile, fills),
        tape=tape is not None,
    )
