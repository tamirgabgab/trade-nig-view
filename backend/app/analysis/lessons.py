r"""The journal's lessons (LP4, ADR 0153): what each tag (or paper strategy) made or cost, when in
the week the decisions did well, and each day's result. Read only: the rows are the outcomes the
journal already stored; nothing here recomputes an outcome or a DT13 score.

**A row** has a result :math:`x_i` (R of a decision, a paper trade's return) and a side
:math:`h_i \in \{1, 0, -1\}`: the target first (a paper trade's win), the stop first (a loss),
or neither (in the R, not in the hit rate).

**A summary** of a set :math:`S`: the count :math:`|S|`, the hit rate
:math:`\hat p = \#\{h = 1\} / \#\{h \ne -1\}` with its Wilson interval at the History tab's
confidence (``volatility.wilson``, as DT13's rules table), the mean :math:`\bar x_S` and the
total :math:`\sum_S x_i` ("what it cost").

**The test** of a tag :math:`T` against the rows without it: the two-sided permutation test of
:math:`\Delta = \bar x_T - \bar x_{\bar T}`. One set of :math:`B` permutations of :math:`x`
(from ``seed``) serves every tag, so a tag's p does not move when another tag is added:
:math:`p = (1 + \#\{b : |\Delta^*_b| \ge |\Delta| - \epsilon\}) / (B + 1)` (Davison and Hinkley
1997, 4.2, as ``evaluation.tail``), with :math:`\epsilon = 10^{-9}` so that the exact ties of a
discrete R count on every platform. A tag (or the rows without it) under the minimum count has no
test; the others' p go through Benjamini-Hochberg (or Benjamini-Yekutieli) at :math:`q^*`
(``evaluation.fdr``, QB3), and only a tag whose :math:`q \le q^*` is called *worse*
(:math:`\Delta < 0`) or *better*.

**The clock** is the exchange's: a decision's weekday (Monday 0) and hour of its time, a
result's day of the last second of its last bar (a bar closing at midnight keeps its day), both
in the symbol's time zone, never the display's.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from zoneinfo import ZoneInfo

import numpy as np

from app.analysis.volatility import wilson
from app.backtest.evaluation import CHUNK, BoolArray, FdrMethod, fdr
from app.models.bars import FloatArray, IntArray

Flag = Literal["worse", "better"]
#: Ties of a discrete R (rounding of the sums aside) count as at least as far.
TIE = 1e-9


@dataclass(frozen=True, slots=True)
class Summary:
    count: int
    hits: int
    sided: int  # the rows with a side (target or stop)
    hit: float | None  # hits / sided; None: no side
    low: float | None
    high: float | None
    mean: float | None
    total: float


def summary(x: FloatArray, hit: IntArray, z: float) -> Summary:
    """The rows' count, hit rate with its Wilson interval, mean and total (module docstring)."""
    hits, sided = int(np.count_nonzero(hit == 1)), int(np.count_nonzero(hit != -1))
    low, high = wilson(hits, sided, z) if sided else (None, None)
    total = math.fsum(x.tolist())
    return Summary(
        count=len(x),
        hits=hits,
        sided=sided,
        hit=hits / sided if sided else None,
        low=low,
        high=high,
        mean=total / len(x) if len(x) else None,
        total=total,
    )


def permutation_p(x: FloatArray, members: BoolArray, draws: int, seed: int) -> FloatArray:
    """Each row of ``members``' two-sided permutation p of its mean against the rest's, on one
    set of permutations (module docstring); NaN where a side is empty."""
    n, k = len(x), len(members)
    if n == 0 or k == 0:
        return np.full(k, np.nan)
    rng = np.random.default_rng(seed)
    m = members.astype(np.float64).T  # n x k
    inside = m.sum(axis=0)
    outside = n - inside
    total = float(x.sum())
    far = np.zeros(k)
    with np.errstate(divide="ignore", invalid="ignore"):
        diff = (x @ m) / inside - (total - x @ m) / outside
        for done in range(0, draws, CHUNK):  # memory: CHUNK x n at a time
            shuffled = rng.permuted(np.tile(x, (min(CHUNK, draws - done), 1)), axis=1)
            star = (shuffled @ m) / inside - (total - shuffled @ m) / outside
            far += np.sum(np.abs(star) >= np.abs(diff) - TIE, axis=0)
    p = (1 + far) / (draws + 1)
    return np.where((inside > 0) & (outside > 0), p, np.nan)


def flags(
    p: FloatArray, diff: FloatArray, level: float, method: FdrMethod
) -> tuple[FloatArray, list[Flag | None]]:
    """The q-value of each finite p within their family (NaN: out of it) and its flag: worse or
    better by the sign of ``diff`` when :math:`q \\le` ``level``, else None."""
    q = np.full(len(p), np.nan)
    inside = np.isfinite(p)
    q[inside] = fdr(p[inside], method)
    out: list[Flag | None] = [
        None if not (qi <= level) else "worse" if d < 0 else "better"
        for qi, d in zip(q.tolist(), diff.tolist(), strict=True)
    ]
    return q, out


@dataclass(frozen=True, slots=True)
class Comparison:
    count: int
    tagged: Summary | None  # None: under the minimum
    other: Summary | None
    p: float | None  # None: no test (a side under the minimum)
    q: float | None
    flag: Flag | None


def compare(
    x: FloatArray,
    hit: IntArray,
    members: BoolArray,
    minimum: int,
    z: float,
    level: float,
    method: FdrMethod,
    draws: int,
    seed: int,
) -> list[Comparison]:
    """Each row of ``members`` (a tag's rows) against the rows without it, flagged only through
    the family's FDR (module docstring)."""
    counts = members.sum(axis=1)
    rest = len(x) - counts
    p = permutation_p(x, members, draws, seed)
    tested = (counts >= minimum) & (rest >= minimum)
    p = np.where(tested, p, np.nan)
    means = [
        (float(np.mean(x[m])) - float(np.mean(x[~m]))) if t else 0.0
        for m, t in zip(members, tested.tolist(), strict=True)
    ]
    q, flagged = flags(p, np.array(means), level, method)
    out: list[Comparison] = []
    for i, m in enumerate(members):
        tagged = summary(x[m], hit[m], z) if counts[i] >= minimum else None
        other = summary(x[~m], hit[~m], z) if rest[i] >= minimum else None
        out.append(
            Comparison(
                count=int(counts[i]),
                tagged=tagged,
                other=other,
                p=float(p[i]) if tested[i] else None,
                q=float(q[i]) if tested[i] else None,
                flag=flagged[i],
            )
        )
    return out


@dataclass(frozen=True, slots=True)
class Cell:
    weekday: int  # Monday 0
    hour: int
    count: int
    mean: float | None  # None: under the minimum


def heatmap(weekday: IntArray, hour: IntArray, x: FloatArray, minimum: int) -> list[Cell]:
    """The mean of ``x`` in each weekday x hour that holds a row, by weekday then hour."""
    out: list[Cell] = []
    for d, h in sorted(set(zip(weekday.tolist(), hour.tolist(), strict=True))):
        inside = x[(weekday == d) & (hour == h)]
        mean = math.fsum(inside.tolist()) / len(inside) if len(inside) >= minimum else None
        out.append(Cell(weekday=d, hour=h, count=len(inside), mean=mean))
    return out


@dataclass(frozen=True, slots=True)
class Day:
    day: str  # YYYY-MM-DD in the exchange's clock
    count: int
    total: float
    ids: tuple[str, ...]


def days(day: Sequence[str], x: FloatArray, ids: Sequence[str]) -> list[Day]:
    """Each day's total of ``x`` and its rows' ids, by day."""
    by: dict[str, list[int]] = {}
    for i, d in enumerate(day):
        by.setdefault(d, []).append(i)
    return [
        Day(
            day=d,
            count=len(rows),
            total=math.fsum(float(x[i]) for i in rows),
            ids=tuple(ids[i] for i in rows),
        )
        for d, rows in sorted(by.items())
    ]


def slot(time: int, zone: str) -> tuple[int, int]:
    """The weekday (Monday 0) and hour of a UTC second in ``zone``."""
    local = datetime.fromtimestamp(time, UTC).astimezone(ZoneInfo(zone))
    return local.weekday(), local.hour


def day_of(close: int, zone: str) -> str:
    """The date (YYYY-MM-DD) in ``zone`` of a bar closing at UTC second ``close``: its last
    second's, so a bar closing at midnight (a crypto day, a week, a month) keeps its own day."""
    return datetime.fromtimestamp(close - 1, UTC).astimezone(ZoneInfo(zone)).date().isoformat()
