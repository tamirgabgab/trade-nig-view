"""Ways that do not see the future (MX7): a rule's picks need nothing that came later, a random
route is what the account leaves on its picks, none passes the ceiling, and luck is counted."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from itertools import pairwise, product
from math import comb

import numpy as np
import pytest

from app.hindsight import known as rules
from app.hindsight.compare import on_deposits
from app.hindsight.known import Known, Pick
from app.hindsight.repeat import luck, pairs
from app.hindsight.replay import replay
from app.hindsight.route import find
from app.hindsight.spec import CASH, Limits, Plan, Rhythm
from app.planner.deposits import EPOCH, Deposit, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, Fees, PlanError
from tests.unit.hindsight.test_search import plan_of


def quiet(_: float) -> None: ...


CALENDARS = {
    "half-yearly": Rhythm(6, 1),
    "never": Rhythm(0),
    "quarterly": Rhythm(3, None),
    "with deposits": Rhythm(12, 1, deposits=True),
}


def sparse(seed: int, switch: Rhythm, conversion: float = 0.004) -> tuple[Plan, CpiPath]:
    """A deposit every four months, a fee on every turn of a dollar, every third stock abroad."""
    plan, cpi = plan_of(seed, Limits())
    assets = [replace(a, foreign=k % 3 != 0) for k, a in enumerate(plan.assets)]
    return replace(
        plan, assets=assets, deposits=plan.deposits[::4], switch=switch, conversion=conversion
    ), cpi  # fmt: skip


@pytest.mark.parametrize("switch", CALENDARS.values(), ids=CALENDARS)
@pytest.mark.parametrize("seed", [0, 1, 3, 4])  # 1 and 4: a stock that joins and one that stops
def test_a_route_leaves_what_the_account_does(seed: int, switch: Rhythm) -> None:
    plan, cpi = sparse(seed, switch)
    known = Known.of(plan, cpi)
    chosen, every = rules.every_route(known, cash=True)
    assert not every
    left = rules.leaves(known, chosen[:12])
    base = rules.plain(known.plan)
    for row, value in zip(chosen[:12].tolist(), left, strict=True):
        done = replay(base, rules.orders(known, row), cpi, daily=False)
        assert done.final == pytest.approx(value, rel=1e-9 if seed % 2 == 0 else 2e-4)
        # The same account, whatever the picks: everything put in is there.
        assert done.deposits.sum() == pytest.approx(sum(d.amount for d in plan.deposits))


@pytest.mark.parametrize("switch", CALENDARS.values(), ids=CALENDARS)
@pytest.mark.parametrize("seed", range(4))
def test_no_route_passes_the_ceiling(seed: int, switch: Rhythm) -> None:
    plan, cpi = sparse(seed, switch)
    known = Known.of(plan, cpi)
    bound = find(known.plan, cpi).bound
    assert bound is not None
    assert rules.leaves(known, rules.every_route(known, cash=True)[0]).max() <= bound * (1 + 1e-9)


def test_the_best_of_every_route_is_the_ceiling() -> None:
    """With one deposit a pick a decision is all a plan can do."""
    plan, cpi = plan_of(0, Limits(), switch=Rhythm(12, 1))
    plan = replace(plan, deposits=plan.deposits[:1], assets=plan.assets[:3])
    known = Known.of(plan, cpi)
    chosen, every = rules.every_route(known, cash=True)
    assert every
    assert len(chosen) == 4 ** len(known.days) == len({tuple(x) for x in chosen.tolist()})
    left = rules.leaves(known, chosen)
    assert left.max() == pytest.approx(find(known.plan, cpi).final, rel=1e-9)
    # Without cash there are fewer, and none of them holds it.
    fewer, _ = rules.every_route(known, cash=False)
    assert len(fewer) == 3 ** len(known.days)
    assert CASH not in fewer


def told(known: Known, months: int, *, cash: bool) -> list[tuple[int, int]]:
    """The rules' picks, a scalar loop: closes of the day before, and ``months`` before it."""
    out: list[tuple[int, int]] = []
    for day in known.days.tolist():
        until = EPOCH + timedelta(days=day - 1)
        since = add_months(until, -months)
        rose: list[tuple[float, int]] = []
        for k, a in enumerate(known.plan.assets):
            bars = [(EPOCH + timedelta(days=int(d)), i) for i, d in enumerate(a.days)]
            then = [i for d, i in bars if d <= since]
            now = [i for d, i in bars if d <= until]
            if then and a.days[0] <= day < a.days[-1]:
                i, j = then[-1], now[-1]
                rose.append(
                    (a.close[j] * a.factor[j] * a.fx[j] / (a.close[i] * a.factor[i] * a.fx[i]), k)
                )
        if not rose or (cash and max(rose)[0] <= 1.0):
            out.append((CASH, CASH))
        else:
            out.append((max(rose)[1], min(rose)[1]))
    return out


@pytest.mark.parametrize("cash", [True, False])
@pytest.mark.parametrize("months", [1, 6, 14])
@pytest.mark.parametrize("seed", [1, 2])
def test_the_rules_pick_the_last_winner_and_loser(seed: int, months: int, cash: bool) -> None:
    plan, cpi = sparse(seed, Rhythm(3, 1))
    known = Known.of(plan, cpi)
    winners, losers = rules.picks(known, months, cash=cash)
    assert [(w.asset, x.asset) for w, x in zip(winners, losers, strict=True)] == told(
        known, months, cash=cash
    )
    # Before there is a look-back the money waits, and says so.
    assert [w.early for w in winners] == [
        all(a.days[0] > day_number(add_months(EPOCH + timedelta(days=w.day - 1), -months))
            for a in plan.assets) for w in winners
    ]  # fmt: skip


def test_a_pick_sees_nothing_of_its_own_day_or_later() -> None:
    plan, cpi = sparse(2, Rhythm(3, 1))
    known = Known.of(plan, cpi)
    before = rules.picks(known, 6, cash=True)
    rng = np.random.default_rng(1)
    for k in (3, 9, 15):
        day = int(known.days[k])

        def later(a: AssetData, day: int = day) -> AssetData:
            wild = np.where(a.days >= day, rng.uniform(0.2, 5.0, len(a.days)), 1.0)
            return replace(a, close=a.close * wild)

        other = Known.of(replace(plan, assets=[later(a) for a in plan.assets]), cpi)
        after = rules.picks(other, 6, cash=True)
        for old, new in zip(before, after, strict=True):
            assert [(p.day, p.asset) for p in old[: k + 1]] == [
                (p.day, p.asset) for p in new[: k + 1]
            ]
        assert before != after


def world(growths: list[list[float]], years: int) -> tuple[Plan, CpiPath]:
    """Stocks that grow by a rate a year, a rate each year: ``growths[stock][year]``."""
    first = date(2009, 12, 1)
    days = np.arange(day_number(first), day_number(date(2010 + years, 1, 3)), dtype=np.int64)
    year = np.array([max((EPOCH + timedelta(days=int(d))).year - 2010, 0) for d in days])
    ones = np.ones(len(days))

    def stock(k: int, rates: list[float]) -> AssetData:
        daily = np.array([*rates, 0.0])[np.minimum(year, len(rates))] / 365.25
        close = 100.0 * np.exp(np.cumsum(daily))
        return AssetData(f"S{k}", 1.0, days, close, close, close, close, ones, ones)

    plan = Plan(
        [stock(k, r) for k, r in enumerate(growths)], [Deposit(date(2011, 1, 1), 1000.0)],
        date(2010 + years, 1, 1), Rhythm(12, 1), Rhythm(12, 1), Fees(),
    )  # fmt: skip
    return plan, CpiPath(np.array([0, 40_000]), np.array([100.0, 100.0]))


def test_a_market_that_can_be_known_and_one_that_turns() -> None:
    """The winner that goes on winning is the ceiling to the rule; where the order turns every year
    the rule buys the worst stock each time, and the loser is the one to buy."""
    steady, cpi = world([[0.3] * 8, [0.1] * 8, [0.2] * 8], 8)
    found = rules.find_ways(steady, cpi, 12, cash=True, tick=quiet)
    assert found.winner.done.final == pytest.approx(found.ceiling.done.final, rel=1e-9)
    assert {p.asset for p in found.winners} == {0}
    assert rules.below(found.routes, found.winner.measured) > 0.999
    turning, cpi = world([[0.4, 0.05] * 4, [0.05, 0.4] * 4], 8)
    found = rules.find_ways(turning, cpi, 12, cash=False, tick=quiet)
    assert found.loser.done.final == pytest.approx(found.ceiling.done.final, rel=1e-9)
    assert rules.below(found.routes, found.winner.measured) == 0.0


def test_cash_when_nothing_rose_and_only_when_it_is_allowed() -> None:
    falling, cpi = world([[0.2, -0.3, -0.3, 0.2, 0.2], [0.1, -0.2, -0.2, 0.1, 0.1]], 5)
    winners, losers = rules.picks(Known.of(falling, cpi), 12, cash=True)
    assert [p.asset for p in winners] == [0, CASH, CASH, 0]
    assert [p.asset for p in losers] == [1, CASH, CASH, 1]
    assert not any(p.early for p in winners)
    winners, losers = rules.picks(Known.of(falling, cpi), 12, cash=False)
    assert [p.asset for p in winners] == [0, 1, 1, 0]
    assert [p.asset for p in losers] == [1, 0, 0, 1]


def test_what_is_found_stands_on_the_deposits_days() -> None:
    plan, cpi = sparse(3, Rhythm(6, 1), conversion=0.0)
    limited = replace(plan, limits=Limits(switches=1), least_months=6)
    found = rules.find_ways(limited, cpi, 6, cash=True, tick=quiet)
    assert found.known.plan == on_deposits(limited)
    assert found.known.plan.limits == Limits()
    for way in (found.winner, found.loser, found.even):
        assert way.done.final <= found.ceiling.done.final
        assert way.measured <= way.done.final * (1 + 1e-9)  # set off, a loss only helps
    assert len(found.winners) == len(found.known.days)
    assert isinstance(found.winners[0], Pick)


def test_money_that_comes_too_late_to_buy_is_in_every_sum() -> None:
    """A deposit on the weekend before the end reaches no purchase: it is left as it came."""
    plan, cpi = world([[0.3] * 8, [0.1] * 8, [0.2] * 8], 8)
    late = Deposit(date(2017, 12, 31), 5000.0)
    bars = [a.days % 7 != 3 for a in plan.assets]  # no bar on that day of the week, a Sunday
    assets = [
        replace(a, **{k: getattr(a, k)[b] for k in (
            "days", "open", "high", "low", "close", "factor", "fx")})
        for a, b in zip(plan.assets, bars, strict=True)
    ]  # fmt: skip
    assert day_number(late.day) % 7 == 3
    with_late = replace(plan, assets=assets, deposits=[*plan.deposits, late])
    found = rules.find_ways(with_late, cpi, 12, cash=True, tick=quiet)
    alone = rules.find_ways(
        replace(with_late, deposits=plan.deposits), cpi, 12, cash=True, tick=quiet
    )
    assert found.known.late == pytest.approx(5000.0)
    assert found.routes == pytest.approx(alone.routes + 5000.0)
    for way in (found.ceiling, found.winner, found.loser, found.even):
        assert way.measured == pytest.approx(way.done.final, rel=1e-9)
    # Nothing but such a deposit: no decision to speak of, said and not crashed on.
    with pytest.raises(PlanError, match="last day"):
        rules.find_ways(replace(with_late, deposits=[late]), cpi, 12, cash=True, tick=quiet)


def test_a_way_is_measured_as_the_routes_are() -> None:
    """A flat fee is in its account and in no route: its place is of the sum without it."""
    plan, cpi = world([[0.3] * 8, [0.1] * 8, [0.2] * 8], 8)
    plan = replace(plan, fees=Fees(monthly=4.0))
    found = rules.find_ways(plan, cpi, 12, cash=True, tick=quiet)
    for way in (found.ceiling, found.winner, found.loser, found.even):
        assert way.measured > way.done.final
    assert found.routes.max() <= found.ceiling.measured * (1 + 1e-9)
    assert found.routes.max() > found.ceiling.done.final


# ------------------------------------------------------------ does a winner repeat


def test_the_pairs_are_neighbours_with_no_overlap() -> None:
    steady, _ = world([[0.3] * 8, [0.1] * 8, [0.2] * 8], 8)
    found = pairs(steady.assets, steady.end, 12)
    assert [p.middle.year for p in found] == [*range(2011, 2018)]
    assert all(p.first == add_months(p.middle, -12) for p in found)
    assert all(a.middle == b.first for a, b in pairwise(found))
    assert {(p.winner.asset, p.winner.place, p.loser.asset, p.loser.place) for p in found} == {
        (0, 1, 1, 3)
    }
    assert found[0].winner.before == pytest.approx(np.exp(0.3) - 1.0, rel=0.01)
    # A stock with no prices along both periods is not ranked, and one alone is no contest.
    late = replace(steady.assets[2], days=steady.assets[2].days + 4 * 365)
    assert {p.count for p in pairs([*steady.assets[:2], late], steady.end, 12)} == {2, 3}
    assert pairs(steady.assets[:1], steady.end, 12) == []


def test_luck_is_every_way_the_places_could_fall() -> None:
    counts, places = [3, 4, 2], [1, 2, 1]
    ways = [*product(*(range(1, n + 1) for n in counts))]
    found = luck(places, counts)
    assert found.firsts == 2
    assert found.firsts_expected == pytest.approx(1 / 3 + 1 / 4 + 1 / 2)
    assert found.firsts_chance == pytest.approx(
        np.mean([sum(p == 1 for p in way) >= 2 for way in ways])
    )
    assert found.place_chance == pytest.approx(np.mean([sum(way) <= 4 for way in ways]))
    assert found.place == pytest.approx(1 / 6)
    # Nine pairs of ten stocks, three repeats: a coin's kind of evidence.
    some = luck([1, 1, 1, 5, 6, 7, 8, 9, 10], [10] * 9)
    assert some.firsts_chance == pytest.approx(
        sum(comb(9, k) * 0.1**k * 0.9 ** (9 - k) for k in range(3, 10))
    )
