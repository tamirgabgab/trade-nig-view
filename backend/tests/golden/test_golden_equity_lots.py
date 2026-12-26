"""ES3's and ES4's golden comparisons against the scalar model (``equity_lots_model``), on every
daily data set, at rtol=1e-9, atol=1e-12: the ESPP's offerings and every sale rule's tax (ESPP
only, so ES4 never moved them), the RSU's vests, and both plans' lots taxed together."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from app.models.bars import BarFrame
from app.planner.equity_lots import (
    SALES,
    EsppPlan,
    Lots,
    RsuPlan,
    Salary,
    espp_lots,
    join,
    rsu_lots,
    sale_bars,
    settle,
    split,
    tax_lots,
)
from tests.golden.conftest import Row
from tests.golden.equity_lots_model import (
    GLot,
    golden_espp,
    golden_rsu,
    golden_sale,
    golden_settle,
)
from tests.golden.harness import compare, golden_frames

DAILY = golden_frames()
#: (contribution, discount, lookback, limit, leftover, track, period start, monthly, growth)
PLANS: list[tuple[Any, ...]] = [
    (0.15, 0.15, 6, True, "carry", "102", "purchase", 40_000.0, 0.03),
    (0.10, 0.10, 12, False, "fraction", "102", "offering", 25_000.0, 0.0),
    (0.15, 0.15, 3, True, "refund", "3i", "purchase", 90_000.0, 0.05),
]


def _vest_order(lot: GLot) -> tuple[int, int]:
    """The engine's RSU lot order: by vest bar, then grant (its 24 months' end)."""
    return lot.bar, lot.capital_from


def _rate(frame: BarFrame) -> np.ndarray:
    """A made-up shekel rate that moves: 3.6 +- 0.4."""
    return 3.6 + 0.4 * np.sin(np.arange(len(frame)) / 90.0)


def _cpi(frame: BarFrame) -> np.ndarray:
    """A made-up index: 3 % a year, with falls."""
    at = np.arange(len(frame))
    return 100.0 * 1.03 ** (at / 252) * (1.0 + 0.01 * np.sin(at / 40.0))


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
        for cpi in (None, _cpi(frame)):  # in the share's currency, and linked to the CPI (ES7)
            out = settle(time, s, rate, r.lots, sale, salary, cpi=cpi)
            want = golden_settle(
                time.tolist(), s.tolist(), rate.tolist(), lots, sale.tolist(), monthly=monthly,
                growth=growth, year0=2022, points=2.25, insurance=True,
                cpi=None if cpi is None else cpi.tolist(),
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


#: (grant, grant in, grants, vest years, cliff, every)
RSUS: list[tuple[Any, ...]] = [
    (10_000.0, "value", 5, 4, 12, 3),
    (300.0, "shares", 3, 3, 7, 1),
    (50_000.0, "value", 2, 2, 0, 12),
]


def _glots(lots: Lots) -> list[GLot]:
    return [
        GLot(int(b), float(n), float(p), float(r), int(c), bool(t), float(x))
        for b, n, p, r, c, t, x in zip(
            lots.bar, lots.shares, lots.paid, lots.reference, lots.capital_from, lots.track_3i,
            lots.spent, strict=True,
        )
    ]  # fmt: skip


@pytest.mark.parametrize("rsu_args", RSUS, ids=["default", "monthly-cliff-7", "yearly-no-cliff"])
@pytest.mark.parametrize("data", sorted(DAILY))
def test_rsu_lots_and_both_plans_together_match_golden_model(
    rsu_args: tuple[Any, ...], data: str, scoreboard: list[Row]
) -> None:
    frame = DAILY[data]
    grant, grant_in, grants, vest_years, cliff, every = rsu_args
    time, s, rate = frame.time, frame.close, _rate(frame)
    # The shares grant starts 10 days in: its first grant has no 30-day value and is skipped.
    start = int(time[0]) + (10 if grant_in == "shares" else 100) * 86_400
    r = rsu_lots(time, s, RsuPlan(start, grant, grant_in, grants, vest_years, cliff, every))
    want, unvested, skipped = golden_rsu(
        time.tolist(), s.tolist(), start=start, grant=grant, grant_in=grant_in, grants=grants,
        vest_years=vest_years, cliff_months=cliff, vest_every=every,
    )  # fmt: skip
    want = sorted(want, key=_vest_order)  # the model walks grant by grant; the engine by vest
    assert r.lots.bar.tolist() == [lot.bar for lot in want]
    assert r.lots.capital_from.tolist() == [lot.capital_from for lot in want]
    assert r.skipped == skipped == (1 if grant_in == "shares" else 0)
    stats = compare(r.lots.shares, [lot.shares for lot in want])
    compare(r.lots.reference, [lot.reference for lot in want])
    compare(np.array([r.unvested]), [unvested])
    # Both plans on the same stock, taxed together under every rule.
    salary = Salary(60_000.0, 0.03, 2022, 2.25)
    e = espp_lots(time, s, rate, EsppPlan(start), salary, dollars=not data.endswith(".TA"))
    both = _glots(e.lots) + want
    for rule in SALES:
        ea, ra = sale_bars(time, e.lots, rule, 3), sale_bars(time, r.lots, rule, 2)
        for cpi in (None, _cpi(frame)):
            parts = [
                split(time, s, rate, lots, at, cpi) for lots, at in ((e.lots, ea), (r.lots, ra))
            ]
            out = tax_lots(join(*parts), salary)
            expect = golden_settle(
                time.tolist(), s.tolist(), rate.tolist(), both, [*ea.tolist(), *ra.tolist()],
                monthly=60_000.0, growth=0.03, year0=2022, points=2.25, insurance=True,
                cpi=None if cpi is None else cpi.tolist(),
            )  # fmt: skip
            for key in ("proceeds", "work", "capital", "income", "surtax", "insurance", "net"):
                compare(getattr(out, key), [row[key] for row in expect])
            compare(out.capital_tax, [row["capital_tax"] for row in expect])
    scoreboard.append(
        {
            "check": "golden",
            "indicator": "equity_lots_rsu",
            "params": f"{grant}{grant_in},n={grants},Y={vest_years},cliff={cliff},f={every}",
            "data": data,
            "bars_compared": stats.compared,
            "max_abs_err": stats.max_abs,
            "max_rel_err": stats.max_rel,
        }
    )
