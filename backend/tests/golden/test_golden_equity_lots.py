"""ES3's golden comparisons: the lot engine's ESPP offerings and every sale rule's tax against the
scalar model (``equity_lots_model``), on every daily data set, at rtol=1e-9, atol=1e-12. ESPP-only
configurations, so ES4's RSU source never moves them."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from app.models.bars import BarFrame
from app.planner.equity_lots import SALES, EsppPlan, Salary, espp_lots, sale_bars, settle
from tests.golden.conftest import Row
from tests.golden.equity_lots_model import golden_espp, golden_sale, golden_settle
from tests.golden.harness import compare, golden_frames

DAILY = golden_frames()
#: (contribution, discount, lookback, limit, leftover, track, period start, monthly, growth)
PLANS: list[tuple[Any, ...]] = [
    (0.15, 0.15, 6, True, "carry", "102", "purchase", 40_000.0, 0.03),
    (0.10, 0.10, 12, False, "fraction", "102", "offering", 25_000.0, 0.0),
    (0.15, 0.15, 3, True, "refund", "3i", "purchase", 90_000.0, 0.05),
]


def _rate(frame: BarFrame) -> np.ndarray:
    """A made-up shekel rate that moves: 3.6 +- 0.4."""
    return 3.6 + 0.4 * np.sin(np.arange(len(frame)) / 90.0)


@pytest.mark.parametrize("plan_args", PLANS, ids=["default", "fraction-offering", "3i-refund"])
@pytest.mark.parametrize("data", sorted(DAILY))
def test_lots_match_golden_model(
    plan_args: tuple[Any, ...], data: str, scoreboard: list[Row]
) -> None:
    frame = DAILY[data]
    c, d, lb, limit, leftover, track, period, monthly, growth = plan_args
    time, s, rate = frame.time, frame.close, _rate(frame)
    start = int(time[0]) + 200 * 86_400
    plan = EsppPlan(start, c, d, lb, limit, leftover, track, period)
    salary = Salary(monthly, growth, 2022, 2.25)
    dollars = not data.endswith(".TA")
    r = espp_lots(time, s, rate, plan, salary, dollars=dollars)
    lots, offerings, total = golden_espp(
        time.tolist(), s.tolist(), rate.tolist(), start=start, contribution=c, discount=d,
        lookback=lb, limit=limit, leftover=leftover, track=track, period_start=period,
        monthly=monthly, growth=growth, year0=2022, dollars=dollars,
    )  # fmt: skip
    assert r.lots.bar.tolist() == [lot.bar for lot in lots]
    assert r.lots.capital_from.tolist() == [lot.capital_from for lot in lots]
    stats = compare(r.lots.shares, [lot.shares for lot in lots])
    compare(r.lots.paid, [lot.paid for lot in lots])
    compare(r.lots.spent, [lot.spent for lot in lots])
    compare(np.array([o.refunded for o in r.offerings]), [o[1] for o in offerings])
    compare(np.array([r.paid.sum()]), [total])
    for rule in SALES:
        sale = sale_bars(time, r.lots, rule, 3)
        assert sale.tolist() == [golden_sale(time.tolist(), lot, rule, 3) for lot in lots]
        out = settle(time, s, rate, r.lots, sale, salary)
        want = golden_settle(
            time.tolist(), s.tolist(), rate.tolist(), lots, sale.tolist(), monthly=monthly,
            growth=growth, year0=2022, points=2.25, insurance=True,
        )  # fmt: skip
        for key in ("proceeds", "work", "capital", "income", "surtax", "insurance", "net"):
            compare(getattr(out, key), [row[key] for row in want])
        compare(out.capital_tax, [row["capital_tax"] for row in want])
    scoreboard.append(
        {
            "check": "golden",
            "indicator": "equity_lots",
            "params": f"c={c},d={d},L={lb},{leftover},{track},{period}",
            "data": data,
            "bars_compared": stats.compared,
            "max_abs_err": stats.max_abs,
            "max_rel_err": stats.max_rel,
        }
    )
