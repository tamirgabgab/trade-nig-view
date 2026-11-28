"""The hold-out split of the ideas (P4 C3, ADR 0042).

The bars of a run, from its first bar traded to its last, are split once: the first 70 % are
**in-sample**, where Claude sees the results; the last 30 % are **out-of-sample**, which only the
user sees. The in-sample run is loaded up to the day before the split, so no later bar reaches it
(nor a later dividend's adjustment); the out-of-sample run trades the last 30 % with indicators
warmed up on the bars before them (a value at bar t uses bars up to t only). B4's walk-forward
replaces this single split.
"""

from __future__ import annotations

from app.models.bars import IntArray

from .metrics import Metrics
from .runs import TooFewBarsError

IN_SAMPLE_PCT = 70
#: Fewer out-of-sample trades than this say little either way.
MIN_TRADES = 5


def split(days: IntArray, start: int) -> int:
    """The first out-of-sample bar: 70 % of the bars from ``start`` stay in, the split moved on to
    the first bar of a new day so each side holds whole days (``days``: each bar's day number)."""
    n = len(days) - start
    cut = start + n * IN_SAMPLE_PCT // 100
    while start < cut < len(days) and days[cut] == days[cut - 1]:
        cut += 1
    if cut - start < 2 or len(days) - cut < 2:  # noqa: PLR2004 - a return needs two bars
        raise TooFewBarsError(
            f"{n} bars from the first bar traded: too few to hold out the last "
            f"{100 - IN_SAMPLE_PCT} % (two bars on each side at least)"
        )
    return cut


def warnings(inside: Metrics, outside: Metrics, held_outside: Metrics) -> list[str]:
    """What to know before trusting an idea, by a fixed template from the numbers (a CAGR of
    ``None`` is a ruin: worse than any number)."""
    out: list[str] = []
    if outside.trades < MIN_TRADES:
        out.append(f"Only {outside.trades} trades out of sample: too few to judge it.")
    i, o, h = inside.cagr, outside.cagr, held_outside.cagr
    if i is not None and i > 0 and (o is None or o < i / 2):
        out.append(
            f"Out of sample it earned less than half its in-sample annual return "
            f"({_pct(o)} against {_pct(i)})."
        )
    if h is not None and (o is None or o < h):
        out.append(f"Out of sample it trailed buy-and-hold ({_pct(o)} against {_pct(h)} a year).")
    return out


def _pct(v: float | None) -> str:
    return "a ruin" if v is None else f"{v:.1%}"
