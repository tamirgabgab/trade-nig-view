"""Three and four options on one budget (TY7): two options are the pair, a copy of an option
ties with it, a third option that spends more tops the others up, and the ranking's shares."""

from __future__ import annotations

from datetime import timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from app.planner.deposits import Deposit
from app.planner.scenario import Side, run_options, run_pair
from app.planner.study import best_of, ranking, win_probability
from tests.unit.planner.test_learn_examples import shows
from tests.unit.planner.test_scenario import END, FLAT_CPI, START, account, home


def test_two_options_are_the_pair() -> None:
    # Their numbers are today's: tests/api/test_ty7_unchanged.py holds them against a recording.
    both = run_options([home(), Side(account=account(0.05))], END, FLAT_CPI)
    assert both.options == (both.x, both.y)


def test_a_copy_of_an_option_ties_with_it_and_changes_nothing() -> None:
    pair = run_pair(home(), Side(account=account(0.05)), END, FLAT_CPI)
    three = run_options([home(), Side(account=account(0.05)), home()], END, FLAT_CPI)
    a, b, c = three.options
    assert c.wealth == a.wealth == pair.x.wealth
    assert b.wealth == pair.y.wealth  # the copy spends what A spends: no top-up moves
    assert np.array_equal(three.budget, pair.budget)


def test_a_third_option_that_spends_more_tops_the_others_up() -> None:
    big = home(price=1_500_000, equity=600_000)
    pair = run_pair(home(), Side(account=account()), END, FLAT_CPI)
    three = run_options([home(), Side(account=account()), big], END, FLAT_CPI)
    a, b, c = three.options
    # One budget: the larger apartment's spending on every day, so A is topped up and B more.
    assert np.array_equal(three.budget, np.maximum(c.own, 0.0))
    assert a.top_up.sum() == pytest.approx(float((c.own - a.own).sum()))
    assert b.top_up.sum() > pair.y.top_up.sum()
    assert b.top_up.sum() == pytest.approx(three.budget.sum())


def test_the_learn_page_example_a_and_b_among_three_are_not_a_and_b_alone() -> None:
    # docs/indicators/same-money.md: A spends 400,000 on a day, B nothing, C 500,000.
    day = START + timedelta(days=31)
    a = Side(deposits=[Deposit(day, 400_000)], account=account())
    c = Side(deposits=[Deposit(day, 500_000)], account=account())
    alone = run_pair(a, Side(account=account()), END, FLAT_CPI)
    three = run_options([a, Side(account=account()), c], END, FLAT_CPI)
    assert [o.top_up.sum() for o in three.options] == [100_000, 500_000, 0]
    assert [alone.x.top_up.sum(), alone.y.top_up.sum()] == [0, 400_000]
    shows(
        "same-money",
        "$F = 500{,}000$: A invests a top-up of",
        "₪100,000 beside its apartment, B invests ₪500,000 and C nothing more.",
        "$F = 400{,}000$: A no top-up and B ₪400,000.",
    )


def test_the_pair_names_x_and_y() -> None:
    three = run_options(
        [home(), Side(account=account()), Side(account=account(0.07))], END, FLAT_CPI, (2, 0)
    )
    assert three.x is three.options[2]
    assert three.y is three.options[0]


def test_a_top_up_goes_to_the_first_other_option_with_a_mix() -> None:
    deposit = Deposit(START + timedelta(days=31), 10_000)
    # A spends 10,000 once and holds no mix: its top-up is none, but B and C invest 10,000
    # each; B has no mix, so it borrows C's (the first other option with one), not A's.
    a = Side(deposits=[deposit], account=None)
    with pytest.raises(Exception, match="asset mix"):
        run_options([a, Side()], END, FLAT_CPI)
    three = run_options([a, Side(), Side(account=account(0.10))], END, FLAT_CPI)
    a_out, b_out, c_out = three.options
    assert b_out.market is not None
    assert c_out.market is not None
    assert b_out.wealth == c_out.wealth > 10_000
    # A's own deposit has no mix of its own either: it is invested in C's too.
    assert a_out.wealth == c_out.wealth


def test_the_ranking_by_hand() -> None:
    scores = np.array(
        [
            [3.0, 1.0, 2.0],
            [1.0, 3.0, 3.0],  # B and C tie at the top: half each
            [2.0, 2.0, 2.0],  # a three-way tie: a third each
            [1.0, 2.0, 0.0],
        ]
    )
    found = ranking(scores)
    third = 1 / 3
    assert found.best == pytest.approx([(1 + third) / 4, (0.5 + third + 1) / 4, (0.5 + third) / 4])
    assert found.beats[0][1] == pytest.approx((1 + 0 + 0.5 + 0) / 4)
    assert found.beats[1][2] == pytest.approx((0 + 0.5 + 0.5 + 1) / 4)
    assert found.medians == pytest.approx([1.5, 2.0, 2.0])
    assert best_of(scores[0]) == 0
    assert best_of(scores[1]) is None


@given(
    arrays(
        np.float64,
        st.tuples(st.integers(1, 30), st.integers(2, 4)),
        elements=st.integers(-3, 3).map(float),
    )
)
def test_the_ranking_shares_are_probabilities(scores: np.ndarray) -> None:
    found = ranking(scores)
    n = scores.shape[1]
    assert sum(found.best) == pytest.approx(1.0)
    for i in range(n):
        assert found.beats[i][i] == pytest.approx(0.5)
        for j in range(n):
            assert found.beats[i][j] + found.beats[j][i] == pytest.approx(1.0)
    if n == 2:
        assert found.best[0] == pytest.approx(win_probability(scores[:, 0], scores[:, 1]))
    # The order of the options does not change any option's numbers.
    order = list(range(n))[::-1]
    flipped = ranking(scores[:, order])
    assert flipped.best == pytest.approx([found.best[k] for k in order])
