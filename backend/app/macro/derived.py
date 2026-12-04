"""Series derived from the macro series, and what was known on a day (M2, ADR 0093).

**When a CPI is known.** The CBS publishes the CPI of month :math:`m` on the 15th of month
:math:`m + 1`, at 18:30 (a day earlier when the 15th is a Friday, a Saturday or a holiday). The
rule here is one date for every month: the CPI of :math:`m` is known **from the 16th** of
:math:`m + 1`. A value on day :math:`t` uses only the prints known on :math:`t`: on the 15th of a
month the last known CPI is that of two months back, on the 16th that of the month before.

**Inflation over 12 months** of month :math:`m`: :math:`100\\,(I_m / I_{m-12} - 1)`, the month a
year back matched by its date, not its position.

**The real rate** on day :math:`t`: the Bank of Israel rate in effect on :math:`t` deflated by
the inflation over the 12 months of the last CPI known on :math:`t`, by the Fisher ratio (the
user's choice, 2026-12-04, ADR 0101; in %):

.. math::
    r_t = 100 \\left( \\frac{1 + i_t / 100}{1 + \\pi^{12}_{k(t)} / 100} - 1 \\right), \\qquad
    k(t) = \\max\\{m : \\text{published}(m) \\le t\\}

It changes only when the rate is decided or a CPI is published, so it is a step series on the
days either happens.
"""

from __future__ import annotations

from datetime import date

import numpy as np

from app.analysis.sectors import months_back
from app.macro.series import MacroSeries
from app.models.bars import SECONDS_PER_DAY, IntArray, ts_to_date

#: The day of the next month from which a month's CPI is known.
KNOWN_DAY = 16
EPOCH = date(1970, 1, 1)


def published(months: IntArray) -> IntArray:
    """The day each month's CPI is known: the 16th of the month after (``months`` are the day
    numbers of their 1st)."""
    month = months.astype("datetime64[D]").astype("datetime64[M]") + np.timedelta64(1, "M")
    return month.astype("datetime64[D]").astype(np.int64) + (KNOWN_DAY - 1)


def known_on(series: MacroSeries, days: IntArray) -> IntArray:
    """For each day, the position in the monthly ``series`` of the last month known on it
    (-1 before the first one is published)."""
    return np.searchsorted(published(series.days), days, side="right") - 1


def yearly_change(series: MacroSeries) -> MacroSeries:
    r""":math:`100\,(I_m / I_{m-12} - 1)`: each month's change over the 12 months before it, in
    percent, where the month a year back is in the series (matched by date, not by position)."""
    pairs: dict[int, float] = {}
    at = {int(d): float(v) for d, v in zip(series.days, series.values, strict=True)}
    for d, v in at.items():
        day = ts_to_date(d * SECONDS_PER_DAY)
        back = at.get((months_back(day, 12) - EPOCH).days)
        if back is not None and back > 0:
            pairs[d] = 100.0 * (v / back - 1.0)
    return MacroSeries.from_pairs(pairs)


def monthly_change(series: MacroSeries) -> MacroSeries:
    r""":math:`100\,(I_m / I_{m-1} - 1)`, where the month before is in the series."""
    pairs: dict[int, float] = {}
    at = {int(d): float(v) for d, v in zip(series.days, series.values, strict=True)}
    for d, v in at.items():
        back = at.get((months_back(ts_to_date(d * SECONDS_PER_DAY), 1) - EPOCH).days)
        if back is not None and back > 0:
            pairs[d] = 100.0 * (v / back - 1.0)
    return MacroSeries.from_pairs(pairs)


def decisions(series: MacroSeries) -> MacroSeries:
    """A step series at the days it changed: the first day of each run of one value."""
    keep = np.ones(len(series), dtype=bool)
    keep[1:] = series.values[1:] != series.values[:-1]
    return MacroSeries(series.days[keep], series.values[keep])


def real_rate(rate: MacroSeries, cpi: MacroSeries) -> MacroSeries:
    """The Bank of Israel rate deflated by the known inflation over 12 months, on every day either
    changes, from the first day both are known (see the module docstring)."""
    inflation = yearly_change(cpi)
    if not len(inflation) or not len(rate):
        return MacroSeries.from_pairs({})
    steps = decisions(rate)
    first = max(int(steps.days[0]), int(published(inflation.days[:1])[0]))
    days = np.union1d(steps.days, published(inflation.days))
    days = days[(days >= first) & (days <= rate.days[-1])]
    in_effect = steps.values[np.searchsorted(steps.days, days, side="right") - 1]
    known = inflation.values[known_on(inflation, days)]
    return decisions(MacroSeries(days, 100.0 * ((1 + in_effect / 100) / (1 + known / 100) - 1)))
