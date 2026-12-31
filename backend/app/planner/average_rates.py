"""The average rates of new mortgages that the early-repayment fee is computed with (MG1, ADR 0300).

The Bank of Israel publishes them every month by the time left, apart for CPI-linked loans and for
unlinked ones; ``scripts/mortgage_rates.py`` keeps them in ``config/mortgage_rates``. They are
**effective yearly** rates, and one counts from its day to the next one's ("the last one known",
section 1 of the order). A bucket includes its upper end: five years left are "up to 5".

They start in March 2013 (unlinked) and July 2011 (linked). The Bank's earlier ones, one rate for
every term or other buckets, are left out: a loan from before has to be given its rate.
"""

from __future__ import annotations

import csv
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[2] / "config" / "mortgage_rates"


@dataclass(frozen=True, slots=True)
class AverageRate:
    #: Effective yearly, a fraction.
    rate: float
    #: The month of the loans it averages (``YYYY-MM``) and the day it counts from.
    month: str
    since: date


@cache
def _table(linked: bool) -> tuple[list[int], list[tuple[date, str, list[float]]]]:
    """The buckets' longest time left in months (the last has none), and a row per month."""
    path = FOLDER / ("linked.csv" if linked else "unlinked.csv")
    with path.open(encoding="utf-8", newline="") as f:
        head, *rows = csv.reader(f)
    ends = [12 * int(years) for years in head[2:-1]]
    return ends, [(date.fromisoformat(r[1]), r[0], [float(v) for v in r[2:]]) for r in rows]


def average_rate(day: date, months: int, *, linked: bool) -> AverageRate | None:
    """The rate known on ``day`` for ``months`` left; None before the tables start."""
    ends, rows = _table(linked)
    at = bisect_right(rows, day, key=lambda row: row[0]) - 1
    if at < 0:
        return None
    since, month, rates = rows[at]
    bucket = next((i for i, end in enumerate(ends) if months <= end), len(ends))
    return AverageRate(rates[bucket] / 100.0, month, since)
