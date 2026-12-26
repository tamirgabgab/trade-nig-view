"""A scalar golden model of the lot engine (ES3, ``app.planner.equity_lots``), written apart from
the vectorised code: a calendar walk month by month for the offerings (``datetime`` and
``calendar``), plain loops over the bars for each date, and per-lot branches and a dict of years
for the tax. ES1's ``year_tax`` is the income-tax engine both use (it has its own harness)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta

from app.planner.income_tax import tax_year, year_tax
from tests.golden.equity_models import EPOCH, _months_back  # pyright: ignore[reportPrivateUsage]

LIMIT = 25_000.0
CAPITAL = 0.25


def _after(t: int, months: int) -> int:
    return _months_back(t, -months)


def _year(t: int) -> int:
    return (EPOCH + timedelta(seconds=t)).year


def _on_or_before(time: Sequence[int], at: int) -> int:
    j = -1
    for i, t in enumerate(time):
        if t <= at:
            j = i
    return j


def _on_or_after(time: Sequence[int], at: int) -> int:
    for i, t in enumerate(time):
        if t >= at:
            return i
    return -1


@dataclass
class GLot:
    bar: int
    shares: float
    paid: float
    reference: float
    capital_from: int
    track_3i: bool
    spent: float
    #: An RSU's grant day; an ESPP lot is set on its own bar.
    granted: int | None = None


def golden_espp(  # noqa: PLR0912, PLR0915 - one plain walk, the model's point
    time: Sequence[int], s: Sequence[float], rate: Sequence[float], *, start: int,
    contribution: float, discount: float, lookback: int, limit: bool, leftover: str, track: str,
    period_start: str, monthly: float, growth: float, year0: int, dollars: bool,
) -> tuple[list[GLot], list[tuple[float, float]], float]:  # fmt: skip
    """The lots, each offering's (shares, refunded) and the shekels contributed in all."""
    lots: list[GLot] = []
    offerings: list[tuple[float, float]] = []
    used: dict[int, float] = {}
    carry = 0.0
    total = 0.0
    month = 0
    while True:
        offer_start = _after(start, month)
        buy = _after(start, month + lookback)
        if buy > time[-1]:
            break
        put = 0.0
        for j in range(lookback):
            y = _year(_after(start, month + j))
            put += contribution * monthly * (1.0 + growth) ** (y - year0)
        month += lookback
        i0 = _on_or_before(time, offer_start)
        i1 = _on_or_before(time, buy)
        if i0 < 0:
            continue
        total += put
        price = (1.0 - discount) * min(s[i0], s[i1])
        cash = (put + carry) / rate[i1]
        room = cash
        y = _year(time[i1])
        if limit and dollars:
            left_in_limit = LIMIT - used.get(y, 0.0)
            room = min(cash, max(left_in_limit, 0.0) / s[i0] * price)
        n = room / price
        if leftover != "fraction":
            n = float(math.floor(n + 1e-9))
        if limit and dollars:
            used[y] = used.get(y, 0.0) + n * s[i0]
        left = 0.0 if leftover == "fraction" else (room - n * price) * rate[i1]
        refunded = (cash - room) * rate[i1]
        if leftover == "carry":
            carry = left
        else:
            carry = 0.0
            refunded += left
        offerings.append((n, refunded))
        if track == "3i":
            capital_from = time[i1]
        elif period_start == "offering":
            capital_from = _after(offer_start, 24)
        else:
            capital_from = _after(time[i1], 24)
        lots.append(GLot(i1, n, price, s[i1], capital_from, track == "3i", n * price * rate[i1]))
    if offerings and carry > 0:
        n, refunded = offerings[-1]
        offerings[-1] = (n, refunded + carry)
    return lots, offerings, total


def golden_sale(time: Sequence[int], lot: GLot, rule: str, hold_years: int) -> int:
    if rule == "keep":
        return -1
    acquired = time[lot.bar]
    target = {
        "quick": acquired,
        "capital": max(acquired, lot.capital_from),
        "hold": _after(acquired, 12 * hold_years),
    }[rule]
    return _on_or_after(time, target)


def _tax(pay: float, y: int, work: float, capital: float, points: float) -> list[float]:
    t = year_tax(pay, tax_year(y), one_time=work, capital=capital, points=points, by_month=False)
    return [t.income, t.capital, t.surtax, t.insurance]


def _linked(
    time: Sequence[int], rate: Sequence[float], cpi: Sequence[float], lot: GLot, j: int, sold: float
) -> tuple[float, float]:
    """A share's work and capital, in shekels, its cost and benefit linked to the CPI (ES7)."""
    base = lot.bar if lot.granted is None else _on_or_before(time, lot.granted)
    rise = cpi[j] / cpi[base]
    cost = lot.paid * rate[base]
    linked = cost * rise
    if sold >= cost:
        gain = max(sold - max(cost, linked), 0.0)
    else:
        gain = min(sold - min(cost, linked), 0.0)
    if gain <= 0:
        return 0.0, gain
    if time[j] < lot.capital_from:
        return gain, 0.0
    benefit = max(lot.reference - lot.paid, 0.0) * rate[base] * rise
    return min(benefit, gain), gain - min(benefit, gain)


def golden_settle(  # noqa: PLR0915 - one plain walk, the model's point
    time: Sequence[int], s: Sequence[float], rate: Sequence[float], lots: Sequence[GLot],
    sale: Sequence[int], *, monthly: float, growth: float, year0: int, points: float,
    insurance: bool, cpi: Sequence[float] | None = None,
) -> list[dict[str, float]]:  # fmt: skip
    """Per lot: proceeds, work, capital, income, surtax, insurance, capital_tax, net."""
    last = len(time) - 1
    rows: list[dict[str, float]] = []
    events: dict[int, list[tuple[int, float, float]]] = {}  # year -> (lot, work, gain)
    unsold: list[tuple[int, float, float]] = []
    for i, lot in enumerate(lots):
        j = sale[i] if sale[i] >= 0 else last
        price, x = s[j], rate[j]
        gain = price - lot.paid
        if lot.track_3i:
            w, k = 0.0, price - lot.reference
            disc = (lot.reference - lot.paid) * lot.shares * rate[lot.bar]
            events.setdefault(_year(time[lot.bar]), []).append((i, disc, 0.0))
        else:
            disc = 0.0
            if time[j] >= lot.capital_from:
                w = min(max(lot.reference - lot.paid, 0.0), max(gain, 0.0))
            else:
                w = max(gain, 0.0)
            k = gain - w
        work = w * lot.shares * x
        cap = k * lot.shares * x
        if cpi is not None and not lot.track_3i:
            w, k = _linked(time, rate, cpi, lot, j, price * x)
            work, cap = w * lot.shares, k * lot.shares
        rows.append(
            {"proceeds": price * lot.shares * x, "work": disc if lot.track_3i else work,
             "capital": cap, "income": 0.0, "surtax": 0.0, "insurance": 0.0,
             "capital_tax": CAPITAL * cap if cap < 0 else 0.0}
        )  # fmt: skip
        entry = (i, work, max(cap, 0.0))
        if sale[i] >= 0:
            events.setdefault(_year(time[j]), []).append(entry)
        else:
            unsold.append(entry)

    def share(entries: list[tuple[int, float, float]], tax: list[float]) -> None:
        wsum = sum(e[1] for e in entries)
        ksum = sum(e[2] for e in entries)
        for i, w, k in entries:
            r = rows[i]
            if wsum > 0:
                r["income"] += w / wsum * tax[0]
                r["insurance"] += w / wsum * tax[3] if insurance else 0.0
            if ksum > 0:
                r["capital_tax"] += k / ksum * tax[1]
            if wsum + ksum > 0:
                r["surtax"] += (w + k) / (wsum + ksum) * tax[2]

    def pay(y: int) -> float:
        return 12.0 * monthly * (1.0 + growth) ** (y - year0)

    for y, entries in events.items():
        wy = sum(e[1] for e in entries)
        ky = sum(e[2] for e in entries)
        a, b = _tax(pay(y), y, wy, ky, points), _tax(pay(y), y, 0.0, 0.0, points)
        share(entries, [p - q for p, q in zip(a, b, strict=True)])
    if unsold:
        y = _year(time[last])
        base = events.get(y, [])
        wb, kb = sum(e[1] for e in base), sum(e[2] for e in base)
        wu, ku = sum(e[1] for e in unsold), sum(e[2] for e in unsold)
        a = _tax(pay(y), y, wb + wu, kb + ku, points)
        b = _tax(pay(y), y, wb, kb, points)
        share(unsold, [p - q for p, q in zip(a, b, strict=True)])
    for r in rows:
        r["net"] = r["proceeds"] - (r["income"] + r["surtax"] + r["insurance"] + r["capital_tax"])
    return rows


def golden_rsu(
    time: Sequence[int], s: Sequence[float], *, start: int, grant: float, grant_in: str,
    grants: int, vest_years: int, cliff_months: int, vest_every: int,
) -> tuple[list[GLot], float, int]:  # fmt: skip
    """ES4's RSU vests by a calendar walk: the lots, the unvested shares and the skipped grants."""
    days = [t // 86_400 for t in time]
    lots: list[GLot] = []
    unvested = 0.0
    skipped = 0
    for g in range(grants):
        when = _after(start, 12 * g)
        if when > time[-1]:
            break
        before = [s[i] for i, d in enumerate(days) if d < when // 86_400][-30:]
        if len(before) < 30:
            skipped += 1
            continue
        a = sum(before) / 30.0
        shares = grant if grant_in == "shares" else grant / a
        count = 12 * vest_years // vest_every
        cliff = _after(when, cliff_months)
        by_date: dict[int, int] = {}
        for j in range(count):
            vest = max(_after(when, vest_every * (j + 1)), cliff)
            by_date[vest] = by_date.get(vest, 0) + 1
        for vest in sorted(by_date):
            n = shares * by_date[vest] / count
            bar = _on_or_after(time, vest)
            if bar < 0:
                unvested += n
            else:
                lots.append(GLot(bar, n, 0.0, a, _after(when, 24), False, 0.0, when))
    return lots, unvested, skipped
