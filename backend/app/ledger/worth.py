"""What the user owns and owes outside the ledger's accounts, day by day (DH4, ADR 0294).

**An asset** is worth what was last typed, grown by its yearly pace :math:`g` (0 at first; a car's
is negative): :math:`v_t = v_s (1 + g)^{(t - s) / 365.25}` from the day :math:`s` of the last typed
value. Before its first value it is not there; a value of 0 is the day it was sold.

**A loan**'s balance :math:`b_t` is its schedule's (``app.planner.mortgage``), a step at each
monthly payment. A balance :math:`B` typed from the bank on day :math:`s` replaces it, and the schedule goes
on from it: with the same rates and the same months left, every payment and balance is proportional
to the balance, so from then on the balance is :math:`b_t\\,B / b_s`. A balance typed after the
schedule's end stands until the next one.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal, get_args

import numpy as np

from app.ledger.book import Currency
from app.models.bars import FloatArray
from app.planner.data import Macro
from app.planner.home_data import historical_anchor, month_days
from app.planner.inflation import historical_cpi
from app.planner.mortgage import RateKind, Schedule, Track, amortize

DAYS_A_YEAR = 365.25
AssetKind = Literal["real_estate", "vehicle", "lent", "valuables", "other"]
ASSET_KINDS: tuple[AssetKind, ...] = get_args(AssetKind)
#: An amount and the day from which it holds.
Step = tuple[date, float]


@dataclass(frozen=True, slots=True)
class Asset:
    """``pace``: the yearly change of its value between two typed ones, a fraction."""

    id: int
    name: str
    kind: AssetKind
    currency: Currency
    pace: float
    values: tuple[Step, ...]


@dataclass(frozen=True, slots=True)
class Loan:
    """In shekels. ``balances``: the bank's, as typed."""

    id: int
    name: str
    day: date
    track: Track
    balances: tuple[Step, ...]


def on_days(steps: Sequence[Step], days: Sequence[date], pace: float = 0.0) -> FloatArray:
    """The last step on or before each day (0 before the first), grown by ``pace`` since."""
    if not steps:
        return np.zeros(len(days))
    ordinals = np.array([d.toordinal() for d in days])
    at = np.array([d.toordinal() for d, _ in steps])
    k = np.searchsorted(at, ordinals, side="right") - 1
    amounts = np.array([a for _, a in steps])
    return np.where(k < 0, 0.0, amounts[k] * (1.0 + pace) ** ((ordinals - at[k]) / DAYS_A_YEAR))


def repaid(schedule: Sequence[Step], typed: Sequence[Step]) -> list[Step]:
    """The schedule's balances with the ``typed`` ones in their place (module docstring). One typed
    before the schedule's first day is not used."""
    out: list[Step] = []
    computed: float | None = None
    scale: float | None = 1.0
    events = [(d, 0, b) for d, b in schedule] + [(d, 1, b) for d, b in typed]
    for day, is_typed, amount in sorted(events):
        if is_typed:
            if computed is None:
                continue
            scale = amount / computed if computed > 0 else None
            out.append((day, amount))
        else:
            computed = amount
            if scale is not None:
                out.append((day, amount * scale))
    return out


def schedule(day: date, track: Track, macro: Macro) -> tuple[list[Step], Schedule]:
    """A loan's balance from its first day and after each payment, and its table: the Bank of
    Israel's rate and the CPI as they were, held at their last value after it. Raises PlanError
    (a rate from before the Bank's first) and DataUnavailableError."""
    days = month_days(day, track.months)
    flat = np.ones(len(days))
    anchor = flat if track.kind is RateKind.FIXED else historical_anchor(macro, days)
    index = historical_cpi(macro.get("cpi").data).at(days) if track.linked else flat
    table = amortize(track, anchor, index)
    dates = [date(1970, 1, 1) + timedelta(days=int(d)) for d in days]
    return list(zip(dates, [track.amount, *table.balance.tolist()], strict=True)), table
