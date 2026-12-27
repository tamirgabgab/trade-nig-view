"""Withdrawals from several parts at once (M6): the same fraction of every part, each with its
own lots, fees and tax by month. By hand, against an independent scalar model, and against the
one-part engine."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from app.planner.market import PlanError
from app.planner.withdraw import Grid, Lots, Many, Part, Plan, Rule, run_many, run_parts
from tests.unit.planner.test_withdraw import grid, world
from tests.unit.planner.test_withdraw_lots import some_lots

FIELDS = ("balance", "sold", "commission", "tax", "fee", "net", "liquidation", "depleted")


def batch(path: Grid) -> Grid:
    return Grid(path.unit[None], path.reinvested[None], path.level[None], path.cpi[None])


def one_lot(units: float, cost: float) -> Lots:
    return Lots(np.array([[[units]]]), np.array([[[cost]]]))


def flat(months: int) -> Grid:
    return batch(grid(np.ones(months + 1)))


def rates(months: int, rate: float) -> np.ndarray:
    return np.full(months + 1, rate)


# ---------------------------------------------------------------- hand answers


def test_every_part_sells_the_same_fraction() -> None:
    # An account of 1,000 that cost 400 (a quarter of its gain is tax) and a fund of 1,000 taxed
    # 47 % on everything withdrawn: a fraction f leaves 850 f + 530 f, so 138 sells a tenth of
    # each, 200 in all, and pays 15 + 47.
    path = flat(1)
    account = Part(path, one_lot(1_000, 400), rates(1, 0.25), rates(1, 0.0))
    fund = Part(path, one_lot(1_000, 1_000), rates(1, 0.0), rates(1, 0.47), fund=True)
    many = run_parts(Plan(0.0, amount=138, indexed=False), [account, fund])
    assert (many.sold[0, 1], many.tax[0, 1], many.net[0, 1]) == pytest.approx((200, 62, 138))
    assert many.balance[0, 1] == pytest.approx(1_800)
    # Selling all that is left on the last date: 900 less a quarter of 540, and 900 less 47 %.
    assert many.liquidation[0] == pytest.approx(900 - 135 + 900 * 0.53)


def test_a_funds_fee_comes_out_of_its_units_untaxed() -> None:
    # A fund of 1,000 that cost 1,000 with a fee of 12 % a year (about 1.06 % a month) and no
    # withdrawal: the fee lowers its value, not its cost, so selling it later realizes a loss.
    path = flat(1)
    fund = Part(path, one_lot(1_000, 1_000), rates(1, 0.25), rates(1, 0.0), management=0.12)
    fund = replace(fund, fund=True)
    many = run_parts(Plan(0.0, rule=Rule.PERCENT, percent=0.0), [fund])
    paid = 1_000 * (1 - 0.88 ** (1 / 12))
    assert many.fee[0, 1] == pytest.approx(paid)
    assert (many.sold[0, 1], many.tax[0, 1]) == (0.0, 0.0)
    assert many.balance[0, 1] == pytest.approx(1_000 - paid)
    assert many.liquidation[0] == pytest.approx(1_000 - paid)


def test_a_part_whose_tax_takes_everything_is_refused() -> None:
    path = flat(1)
    part = Part(path, one_lot(1, 1), rates(1, 0.5), rates(1, 0.5))
    with pytest.raises(PlanError, match="must leave something"):
        run_parts(Plan(0.0, amount=1), [part])


# ---------------------------------------------------------------- the one-part engine


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_one_account_part_is_the_plan_on_its_lots(seed: int) -> None:
    path = world(seed, months=36)
    held = some_lots(seed, path)
    plan = Plan(0.0, (5, 3, 2), rule=Rule.FIXED, amount=900, sell=0.004, management=0.006)
    plan = replace(plan, monthly_fee=15, carried=2_000)
    alone = run_many(plan, batch(path), lots=Lots(held.units[None], held.basis[None]))
    part = Part(
        batch(path),
        Lots(held.units[None], held.basis[None]),
        rates(36, plan.gains_tax),
        rates(36, 0.0),
        plan.management,
        plan.monthly_fee,
        plan.sell,
        np.array([plan.carried]),
    )
    parts = run_parts(plan, [part])
    for key in FIELDS:
        assert getattr(parts, key) == pytest.approx(getattr(alone, key), rel=1e-12), key


# ---------------------------------------------------------------- an independent scalar model


def golden(plan: Plan, parts: list[Part]) -> dict[str, list[float]]:  # noqa: PLR0912, PLR0915
    """The parts with plain floats and lists of lots, every fraction found by bisection."""
    cpi = parts[0].grid.cpi[0]
    months = len(cpi) - 1
    book = [
        [[list(map(float, p.lots.units[0, j])), list(map(float, p.lots.basis[0, j]))]
         for j in range(p.lots.units.shape[1])]
        for p in parts
    ]  # fmt: skip
    carried = [0.0 if p.carried is None or p.fund else float(p.carried[0]) for p in parts]
    out: dict[str, list[float]] = {k: [0.0] for k in ("sold", "tax", "fee", "net", "commission")}

    def value(i: int, k: int) -> float:
        unit = parts[i].grid.unit[0, k]
        return sum(lot[0][a] * unit[a] for lot in book[i] for a in range(len(unit)))

    def sale(i: int, f: float, k: int) -> tuple[float, list[list[float]]]:
        level = parts[i].grid.level[0, k]
        cost, taken = 0.0, [[0.0] * len(level) for _ in book[i]]
        for a in range(len(level)):
            left = f * sum(lot[0][a] for lot in book[i])
            for j, lot in enumerate(book[i]):
                units = min(lot[0][a], left)
                left -= units
                if lot[0][a] > 0:
                    taken[j][a] = 1.0 if f >= 1.0 else units / lot[0][a]
                    cost += lot[1][a] * taken[j][a] * level[a]
        return cost, taken

    def tax_of(i: int, f: float, k: int) -> tuple[float, float]:
        """The tax of selling ``f`` of part ``i``, and its gain."""
        p = parts[i]
        proceeds = value(i, k) * (1 - p.sell)
        gain = f * proceeds - sale(i, f, k)[0]
        return p.gains_tax[k] * max(gain - carried[i], 0.0) + p.whole_tax[k] * f * proceeds, gain

    out["balance"] = [sum(value(i, 0) for i in range(len(parts)))]
    for k in range(1, months + 1):
        fee, duty = 0.0, 0.0
        for i, p in enumerate(parts):
            for lot in book[i]:
                for a in range(len(lot[0])):
                    lot[1][a] += lot[0][a] * p.grid.reinvested[0, k, a]
            v = value(i, k)
            due_fee = min(v, v * (1 - (1 - p.management) ** (1 / 12)) + p.monthly_fee)
            if p.fund:
                keep = 1 - due_fee / v if v > 0 else 1.0
                for lot in book[i]:
                    lot[0] = [u * keep for u in lot[0]]
                fee += due_fee
            else:
                duty += due_fee
        total = sum(value(i, k) for i in range(len(parts)))
        due = plan.amount * (cpi[k] / cpi[0] if plan.indexed else 1.0)
        due = due if plan.rule is Rule.FIXED else 0.0

        def leaves(f: float) -> float:
            return sum(
                f * value(i, k) * (1 - p.sell) - tax_of(i, f, k)[0]  # noqa: B023
                for i, p in enumerate(parts)
            )

        def fraction_for(need: float) -> float:
            if need <= 0 or total <= 0:  # noqa: B023
                return 0.0
            if leaves(1.0) <= need:
                return 1.0
            low, high = 0.0, 1.0
            for _ in range(200):
                middle = (low + high) / 2
                low, high = (middle, high) if leaves(middle) < need else (low, middle)
            return high

        if plan.rule is Rule.FIXED:
            f = fraction_for(due + duty)
        else:
            f = max(min(plan.percent / 12, 1.0), fraction_for(duty)) if total > 0 else 0.0
        if (1 - f) * total < 0.005:
            f = 1.0 if total > 0 else 0.0
        brought, tax, commission = 0.0, 0.0, 0.0
        for i, p in enumerate(parts):
            v = value(i, k)
            part_tax, gain = tax_of(i, f, k)
            brought += f * v * (1 - p.sell)
            tax += part_tax
            commission += f * v * p.sell
            if not p.fund:
                carried[i] = max(carried[i] - gain, 0.0)
            _, taken = sale(i, f, k)
            for j, lot in enumerate(book[i]):
                lot[0] = [u * (1 - t) for u, t in zip(lot[0], taken[j], strict=True)]
                lot[1] = [c * (1 - t) for c, t in zip(lot[1], taken[j], strict=True)]
        available = brought - tax
        paid = min(duty, max(available, 0.0))
        rest = available - paid
        out["sold"].append(f * total)
        out["tax"].append(tax)
        out["fee"].append(fee + paid)
        out["commission"].append(commission)
        out["net"].append(min(max(rest, 0.0), due) if plan.rule is Rule.FIXED else max(rest, 0.0))
        out["balance"].append(sum(value(i, k) for i in range(len(parts))))
    return out


def vehicle(seed: int, months: int) -> tuple[Plan, list[Part]]:
    """An account with known lots, a study fund taxed 47 % on everything until month 10, and a
    provident fund taxed on its real gain until month 20."""
    path = world(seed, months=months, assets=2)
    fund_path = Grid(path.unit, np.zeros_like(path.reinvested), path.level, path.cpi)
    nominal = Grid(path.unit, np.zeros_like(path.reinvested), np.ones_like(path.level), path.cpi)
    k = np.arange(months + 1)
    held = some_lots(seed, path, count=4)
    lots = Lots(held.units[None], held.basis[None])
    rng = np.random.default_rng(seed)
    pooled = Lots(
        rng.uniform(50, 300, (1, 1, 2)) * 1_000 / path.unit[0],
        rng.uniform(0.5, 1.5, (1, 1, 2)) * 1_000 * 150 / path.unit[0],
    )
    parts = [
        Part(batch(path), lots, rates(months, 0.25), rates(months, 0.0), 0.006, 10, 0.003,
             np.array([500.0])),
        Part(batch(nominal), pooled, rates(months, 0.0), np.where(k < 10, 0.47, 0.0), 0.0055,
             fund=True),
        Part(batch(fund_path), Lots(pooled.units / 2, pooled.basis / 2 / path.level[0]),
             np.where(k < 20, 0.25, 0.0), rates(months, 0.0), 0.0064, fund=True),
    ]  # fmt: skip
    return Plan(0.0, (1, 1), rule=Rule.FIXED, amount=4_000, indexed=True), parts


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("rule", [Rule.FIXED, Rule.PERCENT])
def test_the_parts_are_the_scalar_model(seed: int, rule: Rule) -> None:
    plan, parts = vehicle(seed, months=30)
    plan = replace(plan, rule=rule, percent=0.06)
    many = run_parts(plan, parts)
    for key, values in golden(plan, parts).items():
        assert getattr(many, key)[0] == pytest.approx(values, rel=1e-9, abs=1e-5), key


def test_a_batch_of_parts_is_its_realizations_one_by_one() -> None:
    plans_parts = [vehicle(seed, months=24) for seed in (1, 2, 3)]
    plan = plans_parts[0][0]

    def stacked(i: int) -> Part:
        first = plans_parts[0][1][i]
        every = [parts[i] for _, parts in plans_parts]
        return replace(
            first,
            grid=Grid(
                np.concatenate([p.grid.unit for p in every]),
                np.concatenate([p.grid.reinvested for p in every]),
                np.concatenate([p.grid.level for p in every]),
                np.concatenate([p.grid.cpi for p in every]),
            ),
            lots=Lots(
                np.concatenate([p.lots.units for p in every]),
                np.concatenate([p.lots.basis for p in every]),
            ),
            carried=None if first.carried is None else np.concatenate([p.carried for p in every]),  # type: ignore[misc]
        )

    many: Many = run_parts(plan, [stacked(i) for i in range(3)])
    for row, (_, parts) in enumerate(plans_parts):
        one = run_parts(plan, parts)
        for key in FIELDS:
            assert getattr(many, key)[row] == pytest.approx(getattr(one, key)[0], rel=1e-12), key
