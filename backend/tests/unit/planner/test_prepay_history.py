"""The repayment from every start (MG3, ADR 0302): one start against a scalar model written apart
from the engine, on the Bank of Israel's own rates and index, and the sweep on MG2's formula."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from types import SimpleNamespace
from typing import Any, cast

import numpy as np
import pytest

from app.config import REPO_ROOT
from app.macro.fixtures import read_macro_fixture
from app.macro.series import MacroSeries
from app.models.bars import FloatArray
from app.planner.data import Macro
from app.planner.deposits import add_months, day_number
from app.planner.fills import FillMode
from app.planner.market import AssetData, Fees, FillSpec, Taxes
from app.planner.mortgage import RateKind, Repayment, Track, amortize
from app.planner.prepay import After, Lots, early_fee, left_after_tax, repay
from app.planner.prepay_data import known_path
from app.planner.prepay_history import Averages, Loan, Window, sweep
from app.planner.scenario import Account

FOLDER = REPO_ROOT / "backend" / "fixtures" / "macro"
SERIES = {name: read_macro_fixture(FOLDER / f"{name}.csv") for name in ("cpi", "boi_rate")}
START, DAY, AGE, YEARS = date(2022, 12, 20), date(2026, 12, 20), 48, 20
LEFT, PART, TAX = 333_000.0, 100_000.0, 0.25
FIXED = Track(LEFT, AGE + 12 * YEARS, rate=0.048)
AVERAGES = Averages(0.045, 0.041)
#: To the repayments of December 1999, 2002 and 2005.
SHIFTS = (-27 * 12, -24 * 12, -21 * 12)


def macro_of(series: dict[str, MacroSeries]) -> Macro:
    def get(name: str) -> SimpleNamespace:
        return SimpleNamespace(data=series[name])

    return cast("Macro", SimpleNamespace(get=get))


MACRO = macro_of(SERIES)


def price(day: int) -> float:
    """A market with a trend and long waves."""
    return 100 * math.exp(0.00022 * (day - 9000) + 0.3 * math.sin(day / 700))


def account(of: Callable[[int], float] = price, fees: Fees | None = None) -> Account:
    days = np.arange(day_number(date(1994, 1, 1)), day_number(date(2027, 1, 1)), dtype=np.int64)
    close = np.array([of(int(d)) for d in days])
    ones = np.ones(len(days))
    # Its taxes are the sweep's to say: these are not read.
    taxes = Taxes(gains=0.5, shield=True)
    return Account(
        [AssetData("M", 1.0, days, close, close, close, close, ones, ones)], fees or Fees(), taxes
    )


def loan(track: Track = FIXED, amount: float = PART, averages: Averages = AVERAGES) -> Loan:
    anchor = known_path(track, START, AGE, MACRO).anchor
    return Loan(track, START, DAY, AGE, LEFT, amount, anchor, averages)


def one(of: Loan, shift: int, **more: Any) -> Window:
    found, skipped = sweep(of, [shift], more.pop("account", account()), TAX, MACRO, **more)
    assert not skipped
    return found[0]


def boi(day: date) -> float:
    known = [
        float(v)
        for d, v in zip(SERIES["boi_rate"].days, SERIES["boi_rate"].values, strict=True)
        if d <= day_number(day)
    ]
    return known[-1] / 100


def cpi(day: date) -> float:
    """Between the index of the month and the next one's, by the days."""
    days, values = SERIES["cpi"].days.tolist(), SERIES["cpi"].values.tolist()
    at = max(i for i, d in enumerate(days) if d <= day_number(day))
    part = (day_number(day) - days[at]) / (days[at + 1] - days[at])
    return values[at] ** (1 - part) * values[at + 1] ** part


FEES = Fees(deposit=0.002, buy=0.001, sell=0.003, management=0.006)


def bought(deposits: list[tuple[date, float]], end: date) -> tuple[float, float]:
    """(what the account leaves after the tax, before it), lot by lot and month by month."""
    proceeds = taxed = 0.0
    for day, amount in deposits:
        units = amount * (1 - FEES.deposit) / ((1 + FEES.buy) * price(day_number(day)))
        paid, month = 0.0, date(day.year, day.month, 1)
        while True:
            month = add_months(month, 1)
            close = date.fromordinal(month.toordinal() - 1)
            if close > end:
                break
            fee = units * (1 - (1 - FEES.management) ** (1 / 12))
            units -= fee
            paid += fee * price(day_number(close))
        got = units * price(day_number(end)) * (1 - FEES.sell)
        proceeds += got
        cost = amount * (1 - FEES.deposit)  # the deposit's fee is no cost of a purchase
        gain, inflation = got + paid - cost, cost * (cpi(end) / cpi(day) - 1)
        taxed += (
            gain - min(max(inflation, 0), gain) if gain >= 0 else min(gain - min(inflation, 0), 0)
        )
    return proceeds - TAX * max(taxed, 0), proceeds


@pytest.mark.parametrize("shift", SHIFTS)
def test_one_start_against_a_scalar_model(shift: int) -> None:
    taken, day = add_months(START, shift), add_months(DAY, shift)
    dates = [add_months(day, k) for k in range(12 * YEARS + 1)]
    n = 12 * YEARS
    rate = (0.048 + boi(taken) - boi(START)) / 12
    payment = LEFT * rate / (1 - (1 + rate) ** -n)
    lower = [payment * PART / LEFT] * n
    shorter: list[float] = []
    balance = LEFT - PART
    for _ in range(n):
        pays = min(payment, balance * (1 + rate))
        balance = balance * (1 + rate) - pays
        shorter.append(payment - pays)

    def fee(flows: list[float]) -> float:
        def worth(monthly: float) -> float:
            return sum(f / (1 + monthly) ** i for i, f in enumerate(flows, 1))

        def month_of(yearly: float) -> float:
            return (1 + yearly) ** (1 / 12) - 1

        now = month_of(0.045 + boi(day) - boi(DAY))
        granted = month_of(0.041 + boi(taken) - boi(START))
        x = worth(now) - max(worth(rate), worth(granted))
        return max(60 + x - 0.2 * max(x, 0), 0)

    got = one(loan(), shift, account=account(fees=FEES))
    assert (got.day, got.rate) == (day, boi(day))
    fees = {After.LOWER: fee(lower), After.SHORTER: max(fee(lower), fee(shorter))}
    for after, saved in ((After.LOWER, lower), (After.SHORTER, shorter)):
        need = PART + fees[after]
        kept, before = bought([(day, need)], dates[-1])
        put_in, _ = bought(
            [(d, s) for d, s in zip(dates[1:-1], saved[:-1], strict=True) if s > 0], dates[-1]
        )
        way = got.ways[after]
        assert way.fee == pytest.approx(fees[after], rel=1e-9)
        ahead = (kept - put_in - saved[-1]) * cpi(day) / cpi(dates[-1])
        assert way.ahead == pytest.approx(ahead, rel=1e-9)
        assert way.earned == pytest.approx((before / need) ** (1 / YEARS) - 1, rel=1e-9)


TRACKS = {
    "fixed": FIXED,
    "linked": replace(FIXED, rate=0.032, linked=True),
    "prime": replace(FIXED, kind=RateKind.PRIME, rate=-0.005),
    "linked prime": replace(FIXED, kind=RateKind.PRIME, rate=-0.005, linked=True),
    "variable": replace(FIXED, kind=RateKind.VARIABLE, reset_months=60),
    "principal": replace(FIXED, repayment=Repayment.EQUAL_PRINCIPAL),
    "real variable": replace(FIXED, kind=RateKind.VARIABLE, rate=0.032, linked=True),
    # Taken in November 2018, 3 points below today's: at 0% until the change of November 2023.
    "low": replace(FIXED, kind=RateKind.VARIABLE, months=AGE + 36, rate=0.025),
}


@pytest.mark.parametrize("kind", TRACKS)
@pytest.mark.parametrize("yearly", [0.0, 0.06])
def test_a_steady_market_is_mg2s_formula(kind: str, yearly: float) -> None:
    """On prices that grow the same every month the sweep is ``prepay``'s formula on the months'
    own rate and index, and at its bar the two ways end equal."""
    of = loan(TRACKS[kind])
    shift = -49 if kind == "low" else SHIFTS[1]
    path = known_path(of.track, add_months(START, shift), AGE, MACRO)
    if kind == "real variable":  # it stays, also when it changes
        path = path._replace(anchor=np.zeros(len(path.anchor)))
    dates = [
        day_number(add_months(add_months(START, shift), k)) for k in range(of.track.months + 1)
    ]

    def steady(rate: float) -> Account:
        levels = np.arange(len(dates)) * math.log(1 + rate) / 12

        def level(day: int) -> float:
            return math.exp(float(np.interp(day, dates, levels)))

        return account(level)

    got = one(of, shift, account=steady(yearly))
    moved = 0.0 if of.track.linked else path.anchor[0] - of.anchor[0]
    track = replace(
        of.track, rate=of.track.rate + (0.0 if of.track.kind is RateKind.PRIME else moved)
    )
    scale = LEFT / float(amortize(track, *path).balance[AGE - 1])
    track = replace(track, amount=track.amount * scale)
    index = path.cpi[AGE:]
    for after, way in got.ways.items():
        saved = repay(track, amortize(track, *path), AGE, PART, after, path.cpi).saved
        monthly = np.array((1 + yearly) ** (1 / 12) - 1)

        def left(held: list[Lots], put_in: FloatArray, at: FloatArray = monthly) -> float:
            return float(left_after_tax(held, put_in, index, at, TAX))

        lots = [Lots.new(PART + way.fee)]
        ahead = (left(lots, np.zeros(len(saved))) - left([], saved)) * index[0] / index[-1]
        assert way.ahead == pytest.approx(ahead, rel=1e-9, abs=1e-6)
        assert way.earned == pytest.approx(yearly, abs=1e-12)
        assert way.ahead * (way.earned - way.bar) > 0
        at_bar = one(of, shift, account=steady(way.bar)).ways[after]
        assert at_bar.ahead == pytest.approx(0, abs=1e-4)


def test_the_rates_move_with_the_day_they_were_set() -> None:
    """A fall of the Bank of Israel rate between the loan and the repayment is a fee, the larger
    the deeper: from 14.2% to 11.2% by December 1999, from 5.8% to 4.5% by December 2005. After a
    rise, 0.1% to 2.75% by November 2022, there is none."""
    deep, _, small = (one(loan(), shift).ways[After.LOWER].fee for shift in SHIFTS)
    assert deep > 2 * small > 10_000
    short = replace(FIXED, months=AGE + 36)
    assert one(loan(short), -49).ways[After.LOWER].fee == 0
    # Today's rates at every start: today's fee, whatever the rates were.
    stay = [one(loan(), shift, follow=False).ways[After.LOWER].fee for shift in SHIFTS]
    assert stay == pytest.approx([stay[0]] * 3, rel=1e-9)
    # A linked rate is real, and so are its averages.
    linked = [one(loan(TRACKS["linked"]), s).ways[After.LOWER].fee for s in SHIFTS]
    assert linked == pytest.approx([linked[0]] * 3, rel=1e-9)


def test_a_rate_that_changed_starts_at_todays_when_the_rates_stay() -> None:
    """Taken in December 2020 at 2.5% and changed five years later, by the Bank of Israel's rise.
    Every start has today's rate on its day, so today's fee."""
    track = Track(1.0, 132, RateKind.VARIABLE, 0.025)
    start, month = date(2020, 12, 20), 72
    path = known_path(track, start, month, MACRO)
    assert path.anchor[60] - path.anchor[0] > 0.02
    of = Loan(track, start, DAY, month, LEFT, PART, path.anchor, Averages(0.045, 0.05, since=60))
    owed = replace(track, amount=LEFT / float(amortize(track, *path).balance[month - 1]))
    today = early_fee(
        owed, *path, month, PART, After.LOWER, average=0.045, average_at_grant=0.05
    ).share.total
    assert today > 60
    fees = [one(of, k, follow=False).ways[After.LOWER].fee for k in (-216, -180, -144)]
    assert fees == pytest.approx([today] * 3)


def test_where_it_was_it_is_as_typed() -> None:
    of = replace(loan(), start=date(2001, 5, 20), day=date(2005, 5, 20))
    of = replace(of, anchor=known_path(of.track, of.start, AGE, MACRO).anchor)
    assert one(of, 0) == one(of, 0, follow=False)


def test_a_linked_rate_that_changed_is_todays_to_the_end() -> None:
    """Taken in December 2016 and changed in December 2021 and 2026: by the Bank of Israel's rise it
    is higher today, and that is the rate of every start."""
    track = replace(TRACKS["real variable"], months=120 + 60)
    start, today = date(2016, 12, 20), date(2026, 12, 20)
    anchor = known_path(track, start, 120, MACRO).anchor
    rise = float(anchor[120] - anchor[0])
    assert rise > 0.02
    changed = Loan(track, start, today, 120, LEFT, PART, anchor, Averages(0.04, 0.04, since=120))
    always = replace(
        changed, track=replace(track, rate=0.032 + rise), averages=Averages(0.04, 0.04)
    )
    for shift in (-15 * 12, -10 * 12):
        assert one(changed, shift) == one(always, shift)


def test_random_fills_are_of_the_start_alone() -> None:
    """The same prices for both ways, whatever other starts ran, and a draw of each start's own:
    on a market that stands still, what the money made is the first price alone."""
    days = np.arange(day_number(date(1994, 1, 1)), day_number(date(2027, 1, 1)), dtype=np.int64)
    ones = np.ones(len(days))
    asset = AssetData("M", 1.0, days, ones, 1.03 * ones, 0.97 * ones, ones, ones, ones)
    into = Account([asset], fill=FillSpec(FillMode.PIECEWISE_RANDOM))
    found, _ = sweep(loan(), SHIFTS, into, TAX, MACRO, seed=7)
    for window in found:
        assert window == one(loan(), window.shift, account=into, seed=7)
        assert window.ways[After.SHORTER].earned == pytest.approx(
            window.ways[After.LOWER].earned, rel=1e-9
        )
    assert len({round(w.ways[After.LOWER].earned, 9) for w in found}) == len(SHIFTS)
    assert found[0] != one(loan(), SHIFTS[0], account=into, seed=8)


def test_no_rate_goes_below_zero() -> None:
    """A loan of November 2018, 3 points below today's: at 0% as much is saved as repaid, and the
    fee alone leaves investing a bar a little under zero."""
    low = loan(replace(FIXED, months=AGE + 36, rate=0.001), averages=Averages(0.001, 0.001))
    for way in one(low, -49).ways.values():
        assert way.fee == pytest.approx(60)
        assert -60 / PART < way.bar < 0


def test_nothing_after_the_last_payment_is_read() -> None:
    """Nor a price before the repayment."""
    shift = SHIFTS[0]
    first = day_number(add_months(DAY, shift))
    end = day_number(add_months(DAY, shift + 12 * YEARS))
    # A month's index is of the whole month: the one that starts after the end is read for it.
    other = macro_of(
        {
            name: replace(s, values=np.where(s.days > end + 31, 7 * s.values, s.values))
            for name, s in SERIES.items()
        }
    )
    of = loan(TRACKS["variable"])
    moved = account(lambda day: price(day) * (1 if first <= day <= end else 3))
    assert sweep(of, [shift], moved, TAX, other)[0] == [one(of, shift)]


def test_the_starts_that_cannot_run_say_why() -> None:
    ticks: list[int] = []
    shifts = [-33 * 12, SHIFTS[0], -18 * 12, -12]
    found, skipped = sweep(loan(), shifts, account(), TAX, MACRO, tick=lambda: ticks.append(1))
    assert [w.shift for w in found] == [SHIFTS[0]]
    assert "known from 1994" in skipped[shifts[0]]
    assert "last published consumer price index" in skipped[-18 * 12]
    assert "last published consumer price index" in skipped[-12]
    assert len(ticks) == len(shifts)


def test_all_that_is_left_is_repaid_at_every_start() -> None:
    of = loan(TRACKS["linked"], amount=LEFT)
    for shift in SHIFTS:
        got = one(of, shift)
        shorter, lower = got.ways[After.SHORTER], got.ways[After.LOWER]
        assert shorter.ahead == pytest.approx(lower.ahead, rel=1e-6)
