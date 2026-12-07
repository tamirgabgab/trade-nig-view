"""The hold-out split of the ideas (P4 C3, ADR 0043).

The bars of a run, from its first bar traded to its last, are split once: the first 70% are
**in-sample**, where Claude sees the results; the last 30% are **out-of-sample**, which only the
user sees. The in-sample run is loaded up to the day before the split, so no later bar reaches it
(adjusted prices still carry the dividends paid later, as any adjusted history does: a constant
factor per dividend, the returns unchanged); the out-of-sample run trades the last 30% with
indicators warmed up on the bars before them (a value at bar t uses bars up to t only). B4's
walk-forward replaces this single split.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from app.display import fmt
from app.models.bars import IntArray
from app.models.calc import HOLDOUT_PCT

from .engine import Trade
from .metrics import Metrics
from .runs import TooFewBarsError

#: Fewer out-of-sample trades than this say little either way.
MIN_TRADES = 5


def decided(trades: Sequence[Trade]) -> int:
    """The trades a minimum counts: those the strategy's own rules closed (an exit, a stop, a
    target, a time stop, a session's end). A close at the end of a walk-forward window (``end``)
    only cuts the stitched run there, so it does not count (V1a-4, ADR 0053)."""
    return sum(t.reason != "end" for t in trades)


def split(days: IntArray, start: int, holdout_pct: int = HOLDOUT_PCT) -> int:
    """The first out-of-sample bar: all but the last ``holdout_pct`` % of the bars from ``start``
    stay in (70 % by default), the split moved on to the first bar of a new day so each side holds
    whole days (``days``: each bar's day number)."""
    n = len(days) - start
    cut = start + n * (100 - holdout_pct) // 100
    while start < cut < len(days) and days[cut] == days[cut - 1]:
        cut += 1
    if cut - start < 2 or len(days) - cut < 2:  # noqa: PLR2004 - a return needs two bars
        raise TooFewBarsError(
            f"{n} bars from the first bar traded: too few to hold out the last "
            f"{holdout_pct}% (two bars on each side at least)"
        )
    return cut


def annual_return(m: Metrics) -> float:
    """The CAGR; with none, a ruin (-inf) or a gain beyond any number (+inf) (also B4's)."""
    if m.cagr is not None:
        return m.cagr
    return -math.inf if m.total_return <= -1 else math.inf


def warnings(inside: Metrics, outside: Metrics, held_outside: Metrics) -> list[str]:
    """What to know before trusting an idea, by a fixed template from the numbers."""
    out: list[str] = []
    if outside.trades < MIN_TRADES:
        out.append(f"Only {outside.trades} trades out of sample: too few to judge it.")
    i, o, h = annual_return(inside), annual_return(outside), annual_return(held_outside)
    if 0 < i < math.inf and o < i / 2:
        out.append(
            f"Out of sample it earned less than half its in-sample annual return "
            f"({pct(o)} against {pct(i)})."
        )
    if o < h:
        out.append(f"Out of sample it trailed buy-and-hold ({pct(o)} against {pct(h)} a year).")
    return out


def pct(v: float) -> str:
    """A fraction as a percent (B4's warnings too); an infinite annual return in words."""
    if math.isinf(v):
        return "a ruin" if v < 0 else "beyond any number"
    return fmt(v, "fraction")
