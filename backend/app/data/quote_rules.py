"""Measure what Alpaca's SIP quotes are, before the spread is built on them (A2b, stage 1).

``uv run python -m app.data.quote_rules`` reads what ``scripts/record-alpaca.ps1`` saved in
``data/alpaca-recordings/`` (the user's machine only): pages of quotes
(``quotes_<SYMBOL>_<day>_<label>_p<n>.json``, rows ``t, bx, bp, bs, ax, ap, as, c, z``), the
1,000 quotes before each window (``..._prev.json``), the window's bounds (its ``.done``
marker), Alpaca's names of the quote conditions (``meta_conditions_quote_<tape>.json``) and A2a's
trades of the same windows. Alpaca's documentation cannot be read from the cloud session, and its
SDK only calls a row a "Level 1 ask/bid pair" with the exchange of each side.

A row holds from its time to the next row's (the last one to the window's end), and every figure
is over the regular-hours part of a window. Two readings of the rows are measured:

* **as is:** each row is the national best bid and offer (NBBO);
* **rebuilt:** each row is one exchange's quote, and the NBBO is the highest bid and the lowest
  ask among the latest quote of every exchange (a zero price is no quote on that side); the book
  starts from the quotes before the window, so an exchange silent through them joins late.

An exchange's own quote names that exchange on both sides, so the share of rows with
``bx != ax`` picks the reading: as is from ``NBBO_SHARE`` of the rows up, rebuilt below. The pass
criterion, fixed before the run: the chosen reading is crossed (bid > ask) at most
``MAX_CROSSED`` of the time, and at least ``MIN_INSIDE`` of the trades that set the price (A2a's
``RULES``) are within a cent of the bid and the ask in force at their time.

The spread is :math:`s = a - b`, averaged over the time of the two-sided rows that are not
crossed, each row weighted by its duration :math:`d_i`: :math:`\\bar s = \\sum_i s_i d_i /
\\sum_i d_i`; in basis points of the mid :math:`m = (a + b) / 2`, :math:`10^4 \\sum_i (s_i / m_i)
d_i / \\sum_i d_i`.

Whether that mean is the market's width or a few odd rows is checked per window, as is: the
time-weighted median, p90, p99 and largest spread, the share of the time at a cent or less, the
rows adding the most to the mean, and where the trades that set the price fall between the bid and
the ask in force (:math:`2|p - m| / s`: 0 at the mid, 1 at the bid or the ask). A median near the
mean, with ordinary rows behind it, says the width is real; a median far below it says a few rows
drive the mean, and the listing names them. Trades between the bid and the ask do not make a row
wrong: they say what the trades paid, :math:`2|p - m|`, can be less than the quoted spread.
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from app.data import quotes as spread
from app.data.order_flow import flow_sums
from app.data.seconds import NS, Combo, Trades, flags
from app.data.trade_rules import NEW_YORK, RECORDINGS, names
from app.data.trading_calendar import nyse_hours
from app.models.bars import FloatArray, IntArray

NBBO_SHARE = 0.05
"""The share of rows naming two exchanges from which the rows are read as the NBBO itself."""
MAX_CROSSED = 0.01
MIN_INSIDE = 0.95
CENT = 0.01 + 1e-9
TICK = 1e-9  # two prices are equal within this (quoted to 4 decimals at most)
PAGE_ROWS = 10_000
WIDEST = 5  # rows listed per window: those adding the most to its mean spread
SAMPLE = 10 * NS  # the span the time-of-day table samples after each of its marks (ADR 0055)
PROFILE_SHORT = 5 * 60 * NS  # a window up to five minutes long is profiled by the minute
CALLS_PER_MINUTE = 190  # AlpacaProvider's token bucket (the free plan allows 200)
PAGE = re.compile(
    r"quotes_(?P<symbol>[A-Z.]+)_(?P<day>\d{4}-\d\d-\d\d)_(?P<label>\w+?)_p(?P<n>\d+)\.json"
)

BoolArray = npt.NDArray[np.bool_]
StrArray = npt.NDArray[np.str_]


@dataclass(frozen=True)
class Quotes:
    """Rows in time order (a zero price: no quote on that side); ``combo[i]`` indexes ``combos``,
    the distinct (tape, conditions) of the rows."""

    time_ns: IntArray
    bid: FloatArray
    ask: FloatArray
    bid_x: StrArray
    ask_x: StrArray
    bid_size: IntArray
    ask_size: IntArray
    combo: IntArray
    combos: tuple[Combo, ...]

    @classmethod
    def from_rows(cls, rows: list[dict[str, Any]]) -> Quotes:
        index: dict[Combo, int] = {}
        return cls(
            time_ns=np.array(
                [str(r["t"]).rstrip("Z") for r in rows], dtype="datetime64[ns]"
            ).astype(np.int64),
            bid=np.array([float(r.get("bp") or 0) for r in rows], dtype=np.float64),
            ask=np.array([float(r.get("ap") or 0) for r in rows], dtype=np.float64),
            bid_x=np.array([str(r.get("bx", "")) for r in rows], dtype=np.str_),
            ask_x=np.array([str(r.get("ax", "")) for r in rows], dtype=np.str_),
            bid_size=np.array([int(r.get("bs") or 0) for r in rows], dtype=np.int64),
            ask_size=np.array([int(r.get("as") or 0) for r in rows], dtype=np.int64),
            combo=np.array(
                [
                    index.setdefault(
                        (str(r.get("z", "")), tuple(str(c) for c in r.get("c") or ())), len(index)
                    )
                    for r in rows
                ],
                dtype=np.int64,
            ),
            combos=tuple(index),
        )

    @classmethod
    def concat(cls, parts: list[Quotes]) -> Quotes:
        """Parts in time order as one: each part's combo indices mapped onto the union."""
        index: dict[Combo, int] = {}
        combo = [
            np.array([index.setdefault(c, len(index)) for c in p.combos], dtype=np.int64)[p.combo]
            for p in parts
        ]
        return cls(
            time_ns=np.concatenate([p.time_ns for p in parts]),
            bid=np.concatenate([p.bid for p in parts]),
            ask=np.concatenate([p.ask for p in parts]),
            bid_x=np.concatenate([p.bid_x for p in parts]),
            ask_x=np.concatenate([p.ask_x for p in parts]),
            bid_size=np.concatenate([p.bid_size for p in parts]),
            ask_size=np.concatenate([p.ask_size for p in parts]),
            combo=np.concatenate(combo),
            combos=tuple(index),
        )


@dataclass(frozen=True)
class Window:
    name: str
    lo_ns: int  # the regular-hours part of the window: [lo, hi)
    hi_ns: int
    quotes: Quotes  # the quotes recorded before the window first
    pages: int
    before: int  # how many of them
    trade_ns: IntArray  # A2a's trades of the window that set the price, in [lo, hi)
    trade_price: FloatArray


@dataclass(frozen=True)
class Measure:
    seconds: float  # the regular-hours time the rows cover
    crossed: float  # seconds with bid > ask
    locked: float  # seconds with bid == ask
    one_sided: float  # seconds without a bid or an ask
    spread: float  # cents, by time (NaN without two-sided time)
    bps: float
    trades: int
    inside: int  # trades within a cent of the bid and the ask in force


def _ns(text: str) -> int:
    # "2026-11-24T15:00:00.005760953Z": numpy reads the nanoseconds without the zone letter.
    return int(np.datetime64(text.rstrip("Z"), "ns").astype(np.int64))


def _load(path: Path) -> Any:  # noqa: ANN401 - JSON
    return json.loads(path.read_text(encoding="utf-8"))


def _page(path: Path) -> int:
    return int(path.stem.rsplit("_p", 1)[1])


def _trades(folder: Path, name: str, lo: int, hi: int) -> tuple[IntArray, FloatArray]:
    """A2a's trades of the window that set the price (``RULES``), in [lo, hi)."""
    times: list[IntArray] = []
    prices: list[FloatArray] = []
    if (folder / f"trades_{name}.done").exists():
        for path in sorted(folder.glob(f"trades_{name}_p*.json"), key=_page):
            t = Trades.from_rows(_load(path).get("trades") or [])
            keep = flags(t)[0] & (t.time_ns >= lo) & (t.time_ns < hi)
            times.append(t.time_ns[keep])
            prices.append(t.price[keep])
    if not times:
        return np.empty(0, dtype=np.int64), np.empty(0, dtype=np.float64)
    return np.concatenate(times), np.concatenate(prices)


def windows(folder: Path = RECORDINGS) -> list[Window]:
    groups: dict[str, list[Path]] = {}
    for path in folder.glob("quotes_*_p*.json"):
        m = PAGE.fullmatch(path.name)
        if m:
            groups.setdefault(f"{m['symbol']}_{m['day']}_{m['label']}", []).append(path)
    _, opens, closes = nyse_hours()
    fields: Counter[str] = Counter()
    out: list[Window] = []
    for name, pages in sorted(groups.items()):
        done = folder / f"quotes_{name}.done"
        bounds = done.read_text(encoding="utf-8").split() if done.exists() else []
        if len(bounds) != 2:  # noqa: PLR2004 - start and end
            print(f"quotes_{name}: not saved whole (no .done with its bounds), left out")
            continue
        start, end = _ns(bounds[0]), _ns(bounds[1]) + 1_000_000  # the end is its last millisecond
        i = int(np.searchsorted(closes, start // NS, side="right"))  # the session not closed yet
        lo, hi = max(start, int(opens[i]) * NS), min(end, int(closes[i]) * NS)
        if hi <= lo:
            print(f"quotes_{name}: outside regular hours, left out")
            continue
        prev = folder / f"quotes_{name}_prev.json"
        recorded: list[dict[str, Any]] = _load(prev).get("quotes") or [] if prev.exists() else []
        before = sorted(
            (r for r in recorded if _ns(str(r["t"])) < start), key=lambda r: _ns(r["t"])
        )
        parts = [Quotes.from_rows(before)]
        for path in sorted(pages, key=_page):  # one page of rows at a time: an hour is many pages
            rows: list[dict[str, Any]] = _load(path).get("quotes") or []
            for row in rows:
                fields.update(row.keys())
            parts.append(Quotes.from_rows(rows))
        trade_ns, trade_price = _trades(folder, name, lo, hi)
        quotes = Quotes.concat(parts)
        out.append(Window(name, lo, hi, quotes, len(pages), len(before), trade_ns, trade_price))
    print("quote fields seen:", dict(fields))
    return out


def order_flow(w: Window, folder: Path = RECORDINGS) -> tuple[float, float, float, float]:
    """(buy, sell, unclassified volume, the volume of the trades that count) of a recorded window
    (E10): every trade of its regular-hours part, classified by ``app.data.order_flow`` against
    the window's quotes. On real recordings this is the check that the sums add up, and the
    measurement of how much of the volume is left unclassified."""
    rows: list[dict[str, Any]] = []
    for path in sorted(folder.glob(f"trades_{w.name}_p*.json"), key=_page):
        rows += _load(path).get("trades") or []
    t = Trades.from_rows(rows)
    keep = (t.time_ns >= w.lo_ns) & (t.time_ns < w.hi_ns)
    inside = Trades(t.time_ns[keep], t.price[keep], t.size[keep], t.combo[keep], t.combos)
    sums, _ = flow_sums(inside, spread.Quotes(w.quotes.time_ns, w.quotes.bid, w.quotes.ask))
    volume = float(inside.size[flags(inside)[1]].sum())
    return float(sums.buy.sum()), float(sums.sell.sum()), float(sums.other.sum()), volume


def _at(values: FloatArray, i: IntArray) -> FloatArray:
    """``values[i]``, NaN where ``i`` is -1 (no row yet)."""
    if not len(values):
        return np.full(len(i), np.nan)
    return np.where(i >= 0, values[np.maximum(i, 0)], np.nan)


def _held(mask: BoolArray, values: FloatArray) -> FloatArray:
    """At each row, ``values`` of the last row up to it where ``mask`` holds; NaN before."""
    last = np.where(mask, np.arange(len(mask), dtype=np.int64), -1)
    return _at(values, np.maximum.accumulate(last))


def as_is(q: Quotes) -> tuple[FloatArray, FloatArray]:
    """Each row is the NBBO: its bid and ask, NaN for a side without a quote."""
    return np.where(q.bid > 0, q.bid, np.nan), np.where(q.ask > 0, q.ask, np.nan)


def rebuilt(q: Quotes) -> tuple[FloatArray, FloatArray]:
    """Each row is one exchange's quote: the highest bid and the lowest ask among the latest
    quote of every exchange."""
    bid, ask = as_is(q)
    best_bid = np.full(len(bid), np.nan)
    best_ask = np.full(len(ask), np.nan)
    for x in {str(x) for x in q.bid_x} - {""}:
        best_bid = np.fmax(best_bid, _held(q.bid_x == x, bid))
    for x in {str(x) for x in q.ask_x} - {""}:
        best_ask = np.fmin(best_ask, _held(q.ask_x == x, ask))
    return best_bid, best_ask


def durations(w: Window) -> FloatArray:
    """Seconds of [lo, hi) each row holds: from its time to the next row's."""
    t = np.clip(w.quotes.time_ns, w.lo_ns, w.hi_ns)
    return np.diff(np.append(t, w.hi_ns)).astype(np.float64) / NS


def measure(w: Window, bid: FloatArray, ask: FloatArray) -> Measure:
    d = durations(w)
    two = np.isfinite(bid) & np.isfinite(ask)
    crossed = two & (bid > ask + TICK)
    locked = two & (np.abs(bid - ask) <= TICK)
    ok = two & ~crossed
    s = np.where(ok, ask - bid, 0.0)
    mid = np.where(ok, (ask + bid) / 2, 1.0)
    held = float(d[ok].sum())
    i = np.searchsorted(w.quotes.time_ns, w.trade_ns, side="right") - 1
    near = (w.trade_price >= _at(bid, i) - CENT) & (w.trade_price <= _at(ask, i) + CENT)
    return Measure(
        seconds=float(d.sum()),
        crossed=float(d[crossed].sum()),
        locked=float(d[locked].sum()),
        one_sided=float(d[~two].sum()),
        spread=100 * float((s * d).sum()) / held if held else math.nan,
        bps=1e4 * float((s / mid * d).sum()) / held if held else math.nan,
        trades=len(w.trade_ns),
        inside=int(near.sum()),
    )


def _share(part: float, whole: float) -> float:
    return part / whole if whole else math.nan


def _two_exchanges(q: Quotes) -> tuple[int, int]:
    """(rows naming two exchanges, rows naming an exchange on both sides)."""
    named = (q.bid_x != "") & (q.ask_x != "")
    return int((named & (q.bid_x != q.ask_x)).sum()), int(named.sum())


def _print_window(w: Window, readings: dict[str, Measure]) -> None:
    q = w.quotes
    minutes = (w.hi_ns - w.lo_ns) / NS / 60
    per_minute = int(((q.time_ns >= w.lo_ns) & (q.time_ns < w.hi_ns)).sum()) / minutes
    pages = math.ceil(per_minute * 30 / PAGE_ROWS)
    two, named = _two_exchanges(q)
    print(
        f"\n{w.name}: {len(q.time_ns):,} rows on {w.pages} pages, {per_minute:,.0f} a regular"
        f" minute (a half hour: ~{pages} pages, ~{pages / (CALLS_PER_MINUTE / 60):.0f} s at"
        f" {CALLS_PER_MINUTE} calls a minute, at least); quotes before the window: {w.before:,};"
        f" rows naming two exchanges: {_share(two, named):.1%}"
    )
    for reading, m in readings.items():
        print(
            f"  {reading:8} spread {m.spread:.2f} c ({m.bps:.2f} bps); of the time: crossed"
            f" {_share(m.crossed, m.seconds):.2%}, locked {_share(m.locked, m.seconds):.2%},"
            f" one-sided {_share(m.one_sided, m.seconds):.2%}; trades within a cent:"
            f" {m.inside:,} of {m.trades:,} ({_share(m.inside, m.trades):.2%})"
        )


def _quantiles(values: FloatArray, weights: FloatArray, qs: tuple[float, ...]) -> list[float]:
    """Weighted quantiles: for each ``q``, the smallest value whose weight up to it reaches ``q``
    of the whole (``q = 1``: the largest value with weight); NaN without weight."""
    keep = weights > 0
    v, w = values[keep], weights[keep]
    if not len(v):
        return [math.nan] * len(qs)
    order = np.argsort(v, kind="stable")
    cum = np.cumsum(w[order])
    return [float(v[order][np.searchsorted(cum, q * cum[-1])]) for q in qs]


def _clock(ns: int) -> str:
    return f"{datetime.fromtimestamp(ns / NS, NEW_YORK):%H:%M:%S.%f}"[:-3]


def _print_spread(w: Window) -> None:
    """The as-is spread's distribution over the window's time, the rows behind its mean, and where
    the trades that set the price fall between the bid and the ask in force."""
    q = w.quotes
    bid, ask = as_is(q)
    d = durations(w)
    ok = np.isfinite(bid) & np.isfinite(ask) & (bid <= ask + TICK)
    s = np.where(ok, 100 * (ask - bid), 0.0)  # cents
    weight = np.where(ok, d, 0.0)
    p50, p90, p99, top = _quantiles(s, weight, (0.5, 0.9, 0.99, 1.0))
    zero = ((q.bid > 0) & (q.bid_size == 0)) | ((q.ask > 0) & (q.ask_size == 0))
    print(
        f"  as is, by time: median {p50:.2f} c, p90 {p90:.2f}, p99 {p99:.2f}, max {top:.2f}; a cent"
        f" or less {_share(float(weight[s <= 100 * CENT].sum()), float(weight.sum())):.2%} of the"
        f" time; rows with a zero size: {int(zero.sum()):,}; rows out of time order:"
        f" {int((np.diff(q.time_ns) < 0).sum()):,}"
    )
    part = s * weight  # cent-seconds
    total = float(part.sum())
    print("  the rows adding the most to the mean (New York; bid, ask: exchange price x size):")
    for k in np.argsort(part, kind="stable")[::-1][:WIDEST]:
        if part[k] <= 0:
            break
        tape, codes = q.combos[q.combo[k]]
        print(
            f"    {_clock(int(q.time_ns[k]))} {q.bid_x[k]} {q.bid[k]} x {q.bid_size[k]},"
            f" {q.ask_x[k]} {q.ask[k]} x {q.ask_size[k]} ({tape} {' '.join(codes) or '-'}):"
            f" {s[k]:.2f} c for {d[k]:.3f} s, {part[k] / total:.1%} of the mean"
        )
    i = np.searchsorted(q.time_ns, w.trade_ns, side="right") - 1
    b, a = _at(bid, i), _at(ask, i)
    quoted = np.isfinite(b) & np.isfinite(a) & (a - b > TICK)  # a spread in force
    p, b, a = w.trade_price[quoted], b[quoted], a[quoted]
    if not len(p):
        return
    edge = (np.abs(p - b) <= TICK) | (np.abs(p - a) <= TICK)
    between = (p > b + TICK) & (p < a - TICK)
    outside = (p < b - TICK) | (p > a + TICK)
    off = 2 * np.abs(p - (a + b) / 2)
    print(
        f"  trades that set the price, against the quote in force ({len(p):,}): at the bid or the"
        f" ask {edge.mean():.2%}, between {between.mean():.2%}, outside {outside.mean():.2%};"
        f" 2|p - mid| / spread: median"
        f" {float(np.median(off / (a - b))):.2f} (0 the mid, 1 the bid or the ask); 2|p - mid|:"
        f" median {100 * float(np.median(off)):.2f} c"
    )


def _print_combos(ws: list[Window], meta: dict[tuple[str, str], str]) -> None:
    rows: Counter[Combo] = Counter()
    time: defaultdict[Combo, float] = defaultdict(float)
    spread: defaultdict[Combo, float] = defaultdict(float)  # cent-seconds, as is
    two_sided: defaultdict[Combo, float] = defaultdict(float)
    for w in ws:
        d = durations(w)
        bid, ask = as_is(w.quotes)
        ok = np.isfinite(bid) & np.isfinite(ask) & (bid <= ask + TICK)
        cents = np.where(ok, 100 * (ask - bid), 0.0) * d
        for k, combo in enumerate(w.quotes.combos):
            sel = w.quotes.combo == k
            rows[combo] += int(sel.sum())
            time[combo] += float(d[sel].sum())
            spread[combo] += float(cents[sel].sum())
            two_sided[combo] += float(d[sel & ok].sum())
    total = sum(time.values())
    print("\nquote conditions (rows, share of the regular time, mean spread as is):")
    for combo, n in rows.most_common():
        tape, codes = combo
        label = " + ".join(f"{c!r} {meta.get((tape, c), '?')}" for c in codes) or "none"
        print(
            f"  {tape} {label}: {n:,} rows, {_share(time[combo], total):.2%} of the time,"
            f" {_share(spread[combo], two_sided[combo]):.2f} c"
        )


def _print_profile(ws: list[Window], reading: str) -> None:
    """The spread of each minute of a short window, of each five minutes of a longer one."""
    read = as_is if reading == "as is" else rebuilt
    print(f"\nspread by time of day, read {reading} (New York, cents):")
    for w in ws:
        step = (60 if w.hi_ns - w.lo_ns <= PROFILE_SHORT else 300) * NS
        bid, ask = read(w.quotes)
        parts = [
            f"{datetime.fromtimestamp(lo // NS, NEW_YORK):%H:%M} "
            f"{measure(replace(w, lo_ns=lo, hi_ns=min(lo + step, w.hi_ns)), bid, ask).spread:.2f}"
            for lo in range(w.lo_ns, w.hi_ns, step)
        ]
        print(f"  {w.name}: " + ", ".join(parts))


def _cents(w: Window, lo: int, hi: int) -> str:
    """The time-weighted spread of ``[lo, hi)`` by ``app.data.quotes`` (the table's code)."""
    q = spread.Quotes(w.quotes.time_ns, w.quotes.bid, w.quotes.ask)
    sums = spread.spread_sums(q, lo, hi)
    held = float(sums.held.sum())
    return f"{100 * float(sums.quoted.sum()) / held:.2f} c" if held else "-"


def _print_samples(folder: Path, ws: list[Window]) -> None:
    """Does the table's sample (``SAMPLE`` after a mark) stand for the minute after it, and when
    does the official open print (condition ``Q``) land against the quotes after 09:30?"""
    print("\nthe table's sample: the first 10 s of a window against its first minute (as is):")
    for w in ws:
        print(
            f"  {w.name}: 10 s {_cents(w, w.lo_ns, w.lo_ns + SAMPLE)}, a minute"
            f" {_cents(w, w.lo_ns, min(w.lo_ns + 60 * NS, w.hi_ns))}"
        )
    _, opens, _ = nyse_hours()
    for w in ws:
        if w.lo_ns // NS not in opens:
            continue
        stamps: list[int] = []
        for path in folder.glob(f"trades_{w.name}_p*.json"):
            t = Trades.from_rows(_load(path).get("trades") or [])
            hit = [k for k, (_, codes) in enumerate(t.combos) if "Q" in codes]
            stamps += t.time_ns[np.isin(t.combo, hit)].tolist()
        if not stamps:
            print(f"  {w.name}: no official open print (Q) recorded")
            continue
        at = min(stamps)
        print(
            f"  {w.name}: the official open print at {_clock(at)}; spread before it"
            f" {_cents(w, w.lo_ns, at)}, the 10 s after it {_cents(w, at, at + SAMPLE)}"
        )


def main(argv: list[str] | None = None) -> int:
    folder = Path(argv[0]) if argv else RECORDINGS
    ws = windows(folder)
    if not ws:
        print(f"No quotes recordings in {folder}: run scripts/record-alpaca.ps1 first.")
        return 1
    totals: dict[str, list[Measure]] = {"as is": [], "rebuilt": []}
    for w in ws:
        readings = {
            "as is": measure(w, *as_is(w.quotes)),
            "rebuilt": measure(w, *rebuilt(w.quotes)),
        }
        _print_window(w, readings)
        _print_spread(w)
        for reading, m in readings.items():
            totals[reading].append(m)
    _print_combos(ws, names(folder, "quote"))

    counts = [_two_exchanges(w.quotes) for w in ws]
    share = _share(sum(c[0] for c in counts), sum(c[1] for c in counts))
    reading = "as is" if share >= NBBO_SHARE else "rebuilt"
    _print_profile(ws, reading)
    _print_samples(folder, ws)
    ms = totals[reading]
    crossed = _share(sum(m.crossed for m in ms), sum(m.seconds for m in ms))
    trades = sum(m.trades for m in ms)
    inside = _share(sum(m.inside for m in ms), trades)
    verdict = trades > 0 and crossed <= MAX_CROSSED and inside >= MIN_INSIDE
    print(
        f"\nrows naming two exchanges (bx != ax): {share:.1%} -> read {reading}; crossed"
        f" {crossed:.2%} of the regular time (at most {MAX_CROSSED:.0%}); trades that set the"
        f" price within a cent of the bid and the ask: {inside:.2%} of {trades:,} (at least"
        f" {MIN_INSIDE:.0%}) -> {'PASS' if verdict else 'FAIL'}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
