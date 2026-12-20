"""TY9's waterfall (``app.planner.waterfall``) against a hand model: one deposit in a mix of a
constant return, its fees, its tax and the inflation it lost."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from app.planner.deposits import Deposit, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import Fees, Taxes
from app.planner.scenario import Side, run_pair
from app.planner.study import YEAR_DAYS
from app.planner.waterfall import option_steps
from tests.unit.planner.test_study import FIRST, FLAT_CPI, grower

D = 100_000.0
FEES = Fees(deposit=0.001, buy=0.002, sell=0.003)


def test_one_deposit_grows_as_by_hand() -> None:
    account = replace(grower(0.05), fees=FEES, taxes=Taxes(gains=0.25, dividend=0.0))
    end = add_months(FIRST, 120)
    x = Side(account=account, deposits=[Deposit(FIRST, D)])
    result = run_pair(x, Side(account=account), end, FLAT_CPI)
    steps = option_steps(result, x, result.x)
    traded = D * (1 - FEES.deposit) / (1 + FEES.buy)
    value = traded * 1.05 ** ((day_number(end) - day_number(FIRST)) / 365.25)
    assert steps["growth"][0] == pytest.approx(value - traded, rel=1e-9)
    assert steps["deposit_fees"][0] == pytest.approx(-D * FEES.deposit, rel=1e-12)
    assert steps["commissions"][0] == pytest.approx(
        -(traded * FEES.buy + value * FEES.sell), rel=1e-9
    )
    assert steps["own"] == (D, D)
    assert steps["inflation"] == (0.0, 0.0)  # a flat CPI
    assert "top_up" in steps
    assert steps["top_up"][0] == 0.0
    assert sum(n for n, _ in steps.values()) == pytest.approx(result.x.wealth, rel=1e-12)


def test_money_put_in_early_loses_what_prices_rose() -> None:
    days = np.arange(0, 40_000, 30, dtype=np.int64)
    cpi = CpiPath(days, 100 * 1.03 ** (days / YEAR_DAYS))
    end = add_months(FIRST, 60)
    x = Side(account=grower(0.05), deposits=[Deposit(FIRST, D)])
    result = run_pair(x, Side(account=grower(0.05)), end, cpi)
    steps = option_steps(result, x, result.x)
    at_end = float(cpi.at(day_number(FIRST)) / cpi.at(day_number(end)))
    assert steps["inflation"][1] == pytest.approx(D * (at_end - 1), rel=1e-12)
    assert steps["growth"][1] == pytest.approx(steps["growth"][0] * at_end, rel=1e-12)
    assert sum(r for _, r in steps.values()) == pytest.approx(result.x.wealth_real, rel=1e-12)
