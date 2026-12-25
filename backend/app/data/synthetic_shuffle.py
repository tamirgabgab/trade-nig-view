r"""A shuffled copy of a market symbol (K3, ADR 0034): the source's bars in another order.

**Ratios.** The source's dividend-adjusted daily bars in ``[start, end]`` are
:math:`t = 0 \dots n-1`. Every bar after the first is kept as its ratios to the previous close,

.. math::
    o_t = \frac{O_t}{C_{t-1}}, \quad h_t = \frac{H_t}{C_{t-1}}, \quad
    \ell_t = \frac{L_t}{C_{t-1}}, \quad c_t = \frac{C_t}{C_{t-1}} \qquad (t \ge 1),

and its volume :math:`V_t`.

**Blocks.** Bars :math:`1 \dots n-1` are cut in order into blocks of ``block_days`` (the last one
may be shorter), and the blocks are put in an order drawn from ``default_rng([seed, 5])``: a
permutation, drawn again while it leaves every block in place. :math:`\pi(t)` is the source bar
that lands on day :math:`t` (:math:`\pi(0) = 0`).

**Rebuild.** Day 0 is the source's first bar; then, on the source's dates,

.. math::
    C'_t = C'_{t-1}\, c_{\pi(t)}, \quad O'_t = C'_{t-1}\, o_{\pi(t)}, \quad
    H'_t = C'_{t-1}\, h_{\pi(t)}, \quad L'_t = C'_{t-1}\, \ell_{\pi(t)}, \quad V'_t = V_{\pi(t)}.

:math:`\prod_t c_{\pi(t)} = \prod_t c_t`, so :math:`C'_{n-1} = C_{n-1}`: the copy has the source's
first bar, last close, total return and set of daily bars; only their order changes (each block
keeps its own days in order, so a block's trend and its volatility clusters stay). A bar whose open
or close lies outside its range by the validator's tolerance gets its high and low widened to them.

**Other draws (TY5).** The moves :math:`1 \dots n-1` are grouped into units: one a day, or the
moves of a calendar week (Monday to Sunday) or month, in order. ``permutation`` on days is the
above; on weeks or months the blocks are of ``block_days`` units. The three bootstraps draw units
from ``default_rng([seed, 7])`` with replacement, :math:`m` units in the range:

* ``iid``: each unit uniform on :math:`0 \dots m-1`;
* ``blocks`` (circular block bootstrap): blocks of :math:`b` = ``block_days`` units, each from a
  uniform start :math:`s`, units :math:`s, s+1, \dots \pmod m`;
* ``stationary`` (Politis and Romano, 1994): a uniform start, then each next unit is the one after
  (mod :math:`m`) with probability :math:`1 - 1/b`, or a new uniform start with :math:`1/b`, so
  the blocks' lengths are geometric with mean :math:`b`.

Their moves are laid end to end and the last unit is cut where they reach :math:`n-1`, so the copy
has the source's dates and bar count; a week of four bars may land on five dates. The last close
is no longer the source's: the draws repeat some moves and leave out others.

**Rescale.** With :math:`r_t = c_{\pi(t)} - 1` the copy's daily returns, :math:`P` the range's bars
a year (:math:`n - 1` over its years of 365.25 days, about 252 for a stock), the target daily mean
:math:`m = (1+\mu)^{1/P} - 1` and standard deviation :math:`s = \sigma/\sqrt P` (K2's without
memory), every ratio :math:`x` of a bar (open, high, low, close) becomes

.. math::
    x' = 1 + m + (x - 1 - \bar r)\, \frac{s}{\hat s}

(:math:`\bar r, \hat s` the mean and population standard deviation of :math:`r`): one increasing
map, so each bar keeps its open and close inside its range, and the copy's own mean and standard
deviation are :math:`m` and :math:`s` exactly. A ratio below 0.01 (a fall of more than 99% a day)
is raised to it, and the preview counts the days.

The dates are the source's, weekends included for a source that trades on them; the copy's 1h
bars are stamped 09:30-16:00 New York on each date, as every synthetic symbol's.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from itertools import pairwise

import numpy as np

from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, date_to_ts
from app.models.synthetic import Interval, Method, ShuffleDefinition

#: The fewest bars a copy has (as the other kinds).
MIN_BARS = 100
#: The least ratio of a rescaled bar: a fall of at most 99% a day (K2's floor).
FLOOR_RATIO = 0.01
UNIT_NAMES = {"day": "days", "week": "weeks", "month": "months"}
#: Points of the dialog's chart (the first and the last are always among them).
PREVIEW_POINTS = 400


def source_slice(definition: ShuffleDefinition, adjusted: BarFrame) -> BarFrame:
    """The source's dividend-adjusted daily bars in ``[start, end]``, or ``ValueError`` (too few,
    too few units for two blocks, a price that is not positive)."""
    days = adjusted.time // SECONDS_PER_DAY
    keep = (days >= _day(definition.start)) & (days <= _day(definition.end))
    frame = adjusted.take(keep)
    n = len(frame)
    if n < MIN_BARS:
        raise ValueError(
            f"{definition.source} has {n} daily bars from {definition.start} to"
            f" {definition.end}: a copy needs {MIN_BARS} at least"
        )
    m = len(unit_starts(frame.time, definition.interval))
    if definition.method != "iid" and definition.block_days >= m:
        unit = UNIT_NAMES[definition.interval]
        raise ValueError(
            f"Blocks of {definition.block_days} {unit} leave one block of {m}: nothing to"
            f" {'shuffle' if definition.method == 'permutation' else 'draw'} (shorter blocks or a"
            " longer range)"
        )
    if min(frame.open.min(), frame.low.min(), frame.close.min()) <= 0:
        raise ValueError(f"{definition.source} has a price of 0 or less in the range")
    return frame


def unit_starts(time: IntArray, interval: Interval) -> IntArray:
    """Where each unit starts among the moves :math:`1 \\dots n-1` (indices from 0): every move
    for days, the first move of each calendar week (from Monday) or month."""
    days = time[1:] // SECONDS_PER_DAY
    match interval:
        case "day":
            return np.arange(len(days))
        case "week":
            key = (days + 3) // 7  # 1970-01-05, day 4, is a Monday
        case "month":
            key = days.astype("datetime64[D]").astype("datetime64[M]").astype(np.int64)
    return np.flatnonzero(np.r_[True, key[1:] != key[:-1]])


def pick(starts: IntArray, moves: int, method: Method, block: int, seed: int) -> IntArray:
    """The source's moves (indices into :math:`0 \\dots` ``moves``-1) in the copy's order, drawn by
    ``method`` over the units that start at ``starts`` (the module docstring). Pure: TY6's worlds
    can draw from the same picker."""
    lengths = np.diff(np.r_[starts, moves])
    m = len(starts)
    if method == "permutation":
        order = block_order(m, block, seed) - 1  # blocks of units; on days, K3's own order
    else:
        rng = np.random.default_rng([seed, 7])
        # Every unit has a move at least, so `moves` units always reach the copy's length.
        match method:
            case "iid":
                order = rng.integers(0, m, moves)
            case "blocks":
                first = rng.integers(0, m, -(-moves // block))
                order = ((first[:, None] + np.arange(block)) % m).ravel()[:moves]
            case "stationary":
                first = rng.integers(0, m, moves)
                new = rng.random(moves) < 1 / block
                new[0] = True
                at = np.arange(moves)
                began = np.maximum.accumulate(np.where(new, at, 0))
                order = (first[began] + at - began) % m
        reach = np.cumsum(lengths[order])
        order = order[: int(np.searchsorted(reach, moves)) + 1]
    sizes = lengths[order]
    offsets = np.arange(int(sizes.sum())) - np.repeat(np.cumsum(sizes) - sizes, sizes)
    return (np.repeat(starts[order], sizes) + offsets)[:moves]


@dataclass(frozen=True, slots=True)
class Resampled:
    """A copy's daily bars, its units in the range and the days the floor caught (rescaled)."""

    frame: BarFrame
    units: int
    floored: int


def resampled(source: BarFrame, definition: ShuffleDefinition) -> Resampled:
    """The copy of ``source`` (its bars in the range, ``source_slice``) by ``definition``'s
    method, interval and rescale (the module docstring). A permutation of days without rescale is
    ``shuffled``, bar for bar."""
    moves = len(source) - 1
    starts = unit_starts(source.time, definition.interval)
    order = pick(starts, moves, definition.method, definition.block_days, definition.seed)
    rescale = None
    if definition.rescale_mean_pct is not None and definition.rescale_vol_pct is not None:
        years = (source.time[-1] - source.time[0]) / (365.25 * SECONDS_PER_DAY)
        per_year = moves / years
        rescale = (
            (1 + definition.rescale_mean_pct / 100) ** (1 / per_year) - 1,
            definition.rescale_vol_pct / 100 / np.sqrt(per_year),
        )
    frame, floored = rebuild(source, order, rescale)
    return Resampled(frame, len(starts), floored)


def copy_decimals(source: FloatArray, copy: FloatArray, decimals: int) -> int:
    """The source's price digits, plus one for every power of ten the copy's lowest close falls
    below the source's (a bootstrap or a rescale can end far lower), at most 8."""
    extra = math.floor(math.log10(source.min())) - math.floor(math.log10(copy.min()))
    return min(8, decimals + max(0, extra))


def block_order(moves: int, block_days: int, seed: int) -> IntArray:
    """The source bars (1 to ``moves``) in their new order: the ``ceil(moves / block_days)``
    blocks permuted, never all in place (two blocks at least, else ``ValueError``)."""
    starts = np.arange(1, moves + 1, block_days)
    if len(starts) < 2:  # noqa: PLR2004
        raise ValueError(
            f"Blocks of {block_days} bars leave one block of {moves}: nothing to shuffle"
        )
    blocks: list[IntArray] = [np.arange(s, min(s + block_days, moves + 1)) for s in starts]
    rng = np.random.default_rng([seed, 5])
    order = rng.permutation(len(blocks))
    while np.array_equal(order, np.arange(len(blocks))):
        order = rng.permutation(len(blocks))
    return np.concatenate([blocks[int(i)] for i in order])


def shuffled(source: BarFrame, block_days: int, seed: int, first: int = 1) -> BarFrame:
    """The copy's daily bars (module docstring), on the source's dates. Only bars ``first`` to
    :math:`n-1` are cut in blocks and shuffled; the bars before ``first`` keep their place (a
    backtest's warm-up, V1a-2), so the copy keeps the close before ``first`` and the total return
    from it."""
    kept = np.arange(1, first)
    moved = first - 1 + block_order(len(source) - first, block_days, seed)
    return rebuild(source, np.concatenate((kept, moved)) - 1, None)[0]


def shuffled_together(
    frames: Sequence[BarFrame], begin: int, block_days: int, seed: int
) -> list[BarFrame]:
    """Copies of ``frames`` (daily bars on one grid of days, each from its own first bar to the
    grid's last) whose moves from the grid's bar ``begin`` on are shuffled in one order for all, so
    they still move together as they did; the bars before it keep their place. A new block order
    starts where a frame does: no copy needs a move from before its first bar."""
    n = max(map(len, frames))
    joined = {n - len(f) + 1 for f in frames if len(f)}
    cuts = sorted({begin, n, *(k for k in joined if k > begin)})
    order = np.arange(n - 1)  # the grid's moves 1 to n-1, from 0
    for k, (a, b) in enumerate(pairwise(cuts)):
        if b - a > block_days:  # else one block: nothing to shuffle
            order[a - 1 : b - 1] = a - 2 + block_order(b - a, block_days, seed * len(cuts) + k)
    return [
        rebuild(f, order[n - len(f) :] - (n - len(f)), None)[0] if len(f) else f for f in frames
    ]


def rebuild(
    source: BarFrame, order: IntArray, rescale: tuple[float, float] | None
) -> tuple[BarFrame, int]:
    """The bars of the source's moves in ``order`` (indices of moves 1 to n-1, from 0) from its
    first bar, rescaled to the daily mean and standard deviation ``rescale``; and the days the
    floor caught."""
    prev = source.close[:-1]
    ratios = [col[1:] / prev for col in (source.open, source.high, source.low, source.close)]
    o, h, low, c = (r[order] for r in ratios)
    floored = 0
    if rescale is not None:
        mean, sd = rescale
        r = c - 1
        scale = sd / r.std() if r.std() > 0 else 0.0
        o, h, low, c = (1 + mean + (x - 1 - r.mean()) * scale for x in (o, h, low, c))
        floored = int(np.count_nonzero(c < FLOOR_RATIO))
        o, h, low, c = (np.maximum(x, FLOOR_RATIO) for x in (o, h, low, c))
    close = source.close[0] * np.concatenate(([1.0], np.cumprod(c)))
    before = close[:-1]
    day_open = np.concatenate((source.open[:1], before * o))
    high = np.concatenate((source.high[:1], before * h))
    low_ = np.concatenate((source.low[:1], before * low))
    frame = BarFrame.from_columns(
        time=source.time.copy(),
        open=day_open,
        high=np.maximum(high, np.maximum(day_open, close)),
        low=np.minimum(low_, np.minimum(day_open, close)),
        close=close,
        volume=np.concatenate((source.volume[:1], source.volume[1:][order])),
    )
    return frame, floored


@dataclass(frozen=True, slots=True)
class Measures:
    """A path's sequence: its total return, its deepest fall from a running peak of the closes,
    its worst calendar year (from the previous year's last close, or the range's first close, to
    the year's last close; the first and last years may be partial), and its longest run of
    closes below the previous close. Percentages."""

    total_return_pct: float
    max_drawdown_pct: float
    worst_year: int
    worst_year_pct: float
    longest_losing_streak: int


def measures(time: IntArray, close: FloatArray) -> Measures:
    r"""The sequence of the closes :math:`C_0 \dots C_{n-1}` at ``time``:

    .. math::
        R = \frac{C_{n-1}}{C_0} - 1, \qquad
        D = \min_t \Big(\frac{C_t}{\max_{s \le t} C_s} - 1\Big), \qquad
        Y_y = \frac{C_{\text{last}(y)}}{C_{\text{last}(y-1)}} - 1

    with :math:`C_{\text{last}(y-1)} = C_0` for the first year, the worst year the smallest
    :math:`Y_y`, and the longest losing streak the longest run of :math:`C_t < C_{t-1}`.
    """
    peak = np.maximum.accumulate(close)
    years = (time // SECONDS_PER_DAY).astype("datetime64[D]").astype("datetime64[Y]")
    last = np.flatnonzero(np.r_[years[1:] != years[:-1], True])  # each year's last bar
    base = np.r_[close[0], close[last[:-1]]]
    yearly = close[last] / base - 1
    worst = int(np.argmin(yearly))
    down = close[1:] < close[:-1]
    run = longest = 0
    for is_down in down:
        run = run + 1 if is_down else 0
        longest = max(longest, run)
    return Measures(
        total_return_pct=float(close[-1] / close[0] - 1) * 100,
        max_drawdown_pct=float((close / peak - 1).min()) * 100,
        worst_year=int(str(years[last[worst]])),
        worst_year_pct=float(yearly[worst]) * 100,
        longest_losing_streak=longest,
    )


def chart_points(n: int) -> IntArray:
    """At most ``PREVIEW_POINTS`` evenly spread bars, the first and the last among them."""
    return np.unique(np.linspace(0, n - 1, min(n, PREVIEW_POINTS)).round().astype(np.int64))


def _day(day: date) -> int:
    return date_to_ts(day) // SECONDS_PER_DAY
