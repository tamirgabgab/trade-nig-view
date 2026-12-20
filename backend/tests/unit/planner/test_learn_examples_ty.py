"""Phase TY's worked examples on the learn pages (TY_PLAN item 34), pinned twice.

The same pattern as ``test_learn_examples``: the page's formula as plain arithmetic (the golden
model), the engine against it, and ``shows`` for the number the page prints. Where the engine
draws at random, a deterministic property of the draw is pinned instead (a seed found for the
draw the page describes, a share over many fixed seeds, a degenerate case).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.api.planner_worlds import RegimesIn
from app.api.withdraw import EventIn, NeedsIn, RuleIn, WithdrawRequest, needs_of
from app.data.synthetic_shuffle import pick, resampled, unit_starts
from app.models.bars import BarFrame, FloatArray
from app.models.synthetic import FamilyShape, Method
from app.planner.deposits import add_months
from app.planner.paths import (
    MAX_MONTHS,
    Panel,
    Regime,
    after_crisis,
    asset_model,
    estimate,
    lognormal,
    month_index,
    regime_levels,
    rescaled,
)
from app.planner.study import ranking
from app.planner.withdraw import Needs, Plan, Rule, run, run_many
from app.planner.withdraw_study import capital_for, stack, targets
from tests.unit.data.test_synthetic_shuffle import days, definition
from tests.unit.planner.test_learn_examples import MINUS, pct, shows, tex
from tests.unit.planner.test_withdraw import grid as wgrid
from tests.unit.planner.test_withdraw import growing


def first_seed(draw: Callable[[int], object], want: list[int], tries: int = 20_000) -> int:
    """The first seed whose draw is ``want``: the page names a draw, the engine makes it."""
    for seed in range(tries):
        if np.asarray(draw(seed)).tolist() == want:
            return seed
    raise AssertionError(f"no seed below {tries} draws {want}")


# ---------------------------------------------------------------- simulated-worlds.md (TY6)


def test_simulated_worlds_stationary_blocks_and_single_months() -> None:
    # A block starts afresh with probability 1/lambda, so its length is geometric with mean
    # lambda; lambda = 1 starts one every month: single months.
    shows("simulated-worlds", f"$1/12 = {tex(pct(1 / 12))}$")
    for seed in range(5):
        lone = month_index(np.random.default_rng(seed), 300, 1, "stationary")
        assert np.array_equal(lone, month_index(np.random.default_rng(seed), 300, 1, "iid"))
    # A block that never ends runs on past history's last month into its first.
    n = 5
    seed = first_seed(
        lambda s: month_index(np.random.default_rng(s), n, 10**9, "stationary")[:1], [3]
    )
    index = month_index(np.random.default_rng(seed), n, 10**9, "stationary")
    assert index[:6].tolist() == [3, 4, 0, 1, 2, 3]
    assert np.array_equal(index, (3 + np.arange(MAX_MONTHS)) % n)
    shows("simulated-worlds", "$n = 5$", "3, 4, 0, 1, 2, 3")


def test_simulated_worlds_rescaled_history() -> None:
    # The page's six monthly log growths ("An estimate") moved to 7 % and 16 % a year.
    logs = [0.03, -0.02, 0.05, 0.01, -0.04, 0.02]
    mean, target_mu, target_sigma = sum(logs) / len(logs), 0.07, 0.16
    spread = math.sqrt(sum((x - mean) ** 2 for x in logs) / (len(logs) - 1)) * math.sqrt(12)
    scale = target_sigma / spread
    level = math.log(1 + target_mu) / 12 - target_sigma**2 / 24
    golden = [level + scale * (x - mean) for x in logs]
    growth = np.exp(np.array(logs))
    panel = Panel(np.arange(len(logs) + 1), {"A/close": growth, "cpi": np.full(len(logs), 1.01)})
    out = rescaled(panel, growth, ["A"], target_mu, target_sigma)
    assert np.log(out.ratios["A/close"]) == pytest.approx(golden, rel=1e-12)
    assert np.array_equal(out.ratios["cpi"], panel.ratios["cpi"])  # a companion stays
    assert estimate(out.ratios["A/close"]) == pytest.approx((target_mu, target_sigma), abs=1e-12)
    # The printed, rounded operands give the printed factor and months back.
    shown = float(f"{spread * 100:.3f}")
    assert f"{16 / shown:.4f}" == f"{scale:.4f}"
    by_hand = [float(f"{level * 100:.4f}") + round(scale, 4) * (x - mean) * 100 for x in logs]
    assert [f"{v:.2f}" for v in by_hand] == [f"{v * 100:.2f}" for v in golden]
    shows(
        "simulated-worlds",
        f"$s_L = {tex(pct(spread, 3))}$",
        f"$\\sigma^*/s_L = 16 / {shown:.3f} = {scale:.4f}$",
        f"$L'_1 = {tex(pct(level, 4))} + {scale:.4f} \\cdot (3\\,\\% - {tex(pct(mean, 3))})"
        f" = {tex(pct(golden[0]))}$",
        f"$L'_5 = {tex(pct(golden[4]))}$",
    )


def test_simulated_worlds_k2_family_copula() -> None:
    # Two assets whose monthly returns have a correlation of 0.6 exactly: orthogonal, centred
    # vectors of one length, 0.6 x + 0.8 y.
    x = np.array([1.0, -1.0, 1.0, -1.0]) / 100
    y = np.array([1.0, 1.0, -1.0, -1.0]) / 100
    growths = {"A": 1.005 + x, "B": 1.005 + 0.6 * x + 0.8 * y}
    assert np.corrcoef(growths["A"], growths["B"])[0, 1] == pytest.approx(0.6, abs=1e-12)
    model = asset_model(FamilyShape(), growths, {"A": 0.5, "B": 0.5})
    # Each at its own (1 + mean r)^12 - 1 and sd(r) sqrt(12).
    mu, sigma = 1.005**12 - 1, float(np.std(x, ddof=1)) * math.sqrt(12)
    for shape in model.shapes.values():
        assert (shape.mean_pct, shape.vol_pct) == pytest.approx((100 * mu, 100 * sigma))
    # R^(1/2) is the symmetric root: eigenvalues 1 +- rho on (1, 1) and (1, -1).
    a = (math.sqrt(1.6) + math.sqrt(0.4)) / 2
    c = (math.sqrt(1.6) - math.sqrt(0.4)) / 2
    assert model.root == pytest.approx(np.array([[a, c], [c, a]]), abs=1e-12)
    assert model.root @ model.root == pytest.approx(np.array([[1.0, 0.6], [0.6, 1.0]]))
    assert model.quantiles is None  # the normal family: x = u
    u = model.root @ np.array([1.0, 0.0])
    assert u == pytest.approx([a, c])
    shows(
        "simulated-worlds",
        *(
            ", ".join(f"{(v - 1) * 100:.1f} %".replace("-", MINUS) for v in g)
            for g in growths.values()
        ),
        f"$\\mu_i = 1.005^{{12}} - 1 = {tex(pct(mu))}$",
        f"$\\sigma_i = {tex(pct(sigma))}$",
        f"\\begin{{pmatrix}} {a:.3f} & {c:.3f} \\\\ {c:.3f} & {a:.3f} \\end{{pmatrix}}",
        f"$u = ({a:.3f},\\ {c:.3f})$",
    )


def test_simulated_worlds_two_regimes() -> None:
    defaults = RegimesIn()
    bull, bear = defaults.bull, defaults.bear
    assert (bull.mean_pct, bull.sd_pct, bull.stay_pct) == (14, 14, 98)
    assert (bear.mean_pct, bear.sd_pct, bear.stay_pct) == (-20, 25, 92)
    p_bull, p_bear = bull.stay_pct / 100, bear.stay_pct / 100
    share = (1 - p_bear) / ((1 - p_bull) + (1 - p_bear))
    lasts = (1 / (1 - p_bull), 1 / (1 - p_bear))
    assert lasts == pytest.approx((50, 12.5))
    assert share == pytest.approx(0.8)
    # The Formula section's prose, from the same defaults.
    shows(
        "simulated-worlds",
        f"{bull.mean_pct:.0f} % / {bull.sd_pct:.0f} % and"
        f" {MINUS}{-bear.mean_pct:.0f} % / {bear.sd_pct:.0f} % by default",
        f"{bull.stay_pct:.0f} % and {bear.stay_pct:.0f} % by default",
        f"{lasts[0]:.0f} months of bull and {lasts[1]:.1f} of bear",
        f"a bull market {share * 100:.0f} % of the time",
    )
    shows(
        "simulated-worlds",
        "$1/(1 - 0.98) = 50$",
        "$1/(1 - 0.92) = 12.5$",
        "$\\pi_{\\text{bull}} = 0.08 / (0.02 + 0.08) = 80\\,\\%$",
    )
    # The engine: with no volatility the sign of a month's step names its state. The long-run
    # share of bull months, and the first month's, are the chain's share.
    states = (Regime(0.14, 0.0, p_bull), Regime(-0.20, 0.0, p_bear))
    months, bulls, firsts = 600, 0.0, 0
    for seed in range(400):
        levels = regime_levels(states, np.random.default_rng(seed), np.zeros(months), months)
        bull_months = np.diff(np.log(levels)) > 0
        bulls += float(bull_months.mean()) / 400
        firsts += int(bull_months[0])
    assert bulls == pytest.approx(share, abs=0.02)
    assert firsts / 400 == pytest.approx(share, abs=0.06)
    # A bull that never leaves (and a bear that never stays, so its share is 0) is the
    # lognormal of "A modelled series".
    shocks = np.random.default_rng(2).standard_normal(24)
    always = (Regime(0.07, 0.16, 1.0), Regime(-0.2, 0.25, 0.0))
    levels = regime_levels(always, np.random.default_rng(0), shocks, 24)
    assert levels == pytest.approx(lognormal(0.07, 0.16, shocks))


def test_simulated_worlds_crisis_first() -> None:
    crisis = np.array([0.9, 0.8])
    world = np.array([1.0, 1.1, 1.21, 1.331])
    golden = [1.0, 0.9, 0.9 * 0.8, 0.9 * 0.8 * 1.1]  # the world's own months after C = 2
    assert after_crisis(crisis, world) == pytest.approx(golden)
    shows("simulated-worlds", "1, 0.90, 0.72, 0.792", "$C = 2$")


# ---------------------------------------------------------------- synthetic-symbols.md (TY5)

#: The page's shuffled copy's source: five closes, four moves of x1.2, x0.9, x0.8, x1.25.
CLOSES = np.array([100.0, 120.0, 108.0, 86.4, 108.0])


def five_closes() -> BarFrame:
    return BarFrame.from_columns(
        time=days("2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"),
        open=CLOSES,
        high=CLOSES,
        low=CLOSES,
        close=CLOSES,
    )


def drawn(method: Method, block: int, want: list[int]) -> FloatArray:
    """The copy's closes for the seed whose ``method`` draws the moves ``want`` (from 0)."""
    starts = np.arange(4)
    seed = first_seed(lambda s: pick(starts, 4, method, block, s), want)
    copy = resampled(five_closes(), definition(method=method, block_days=block, seed=seed))
    return copy.frame.close


def test_synthetic_symbols_bootstraps() -> None:
    ratios = CLOSES[1:] / CLOSES[:-1]
    # One day at a time: days 1, 1, 4, 3 (a day repeated, one left out).
    golden = 100 * np.cumprod(np.r_[1.0, ratios[[0, 0, 3, 2]]])
    assert drawn("iid", 1, [0, 0, 3, 2]) == pytest.approx(golden)
    assert golden.tolist() == pytest.approx([100, 120, 144, 180, 144])
    # Fixed blocks of B = 2 from days 4 and 3: the first wraps from the range's end to its start.
    golden = 100 * np.cumprod(np.r_[1.0, ratios[[3, 0, 2, 3]]])
    assert drawn("blocks", 2, [3, 0, 2, 3]) == pytest.approx(golden)
    assert golden.tolist() == pytest.approx([100, 125, 150, 120, 150])
    shows(
        "synthetic-symbols",
        "$M = 4$",
        "days 1, 1, 4 and 3",
        "100, 120, 144, 180, 144",
        "days 4, 1, 3 and 4",
        "100, 125, 150, 120, 150",
    )
    # Stationary blocks with B = 1 start afresh every day: one day at a time.
    starts = np.arange(30)
    for seed in range(5):
        assert np.array_equal(
            pick(starts, 30, "stationary", 1, seed), pick(starts, 30, "iid", 1, seed)
        )
    # A day is left out of a draw of M days with probability (1 - 1/M)^M.
    m = 10
    left_out = (1 - 1 / m) ** m
    missing = [m - len(set(pick(np.arange(m), m, "iid", 1, s).tolist())) for s in range(3_000)]
    assert float(np.mean(missing)) / m == pytest.approx(left_out, abs=0.01)
    shows(
        "synthetic-symbols",
        f"$(1 - 1/10)^{{10}} = {tex(pct(left_out))}$",
        f"$e^{{-1}} = {tex(pct(math.exp(-1)))}$",
    )


def test_synthetic_symbols_weekly_units() -> None:
    # Eight bars from Friday 2026-01-02: moves of the week of Monday 5 January, then 12-13.
    time = days(
        "2026-01-02",
        "2026-01-05",
        "2026-01-06",
        "2026-01-07",
        "2026-01-08",
        "2026-01-09",
        "2026-01-12",
        "2026-01-13",
    )
    starts = unit_starts(time, "week")
    assert starts.tolist() == [0, 5]  # M = 2 units, of 5 and 2 moves
    seed = first_seed(lambda s: pick(starts, 7, "iid", 1, s)[:5], [5, 6, 5, 6, 0])
    # Week 2, week 2, week 1 cut after its third move: seven moves on the source's dates.
    assert pick(starts, 7, "iid", 1, seed).tolist() == [5, 6, 5, 6, 0, 1, 2]
    shows("synthetic-symbols", "$M = 2$", "6, 7, 6, 7, 1, 2, 3")


# ---------------------------------------------------------------- withdrawals.md (TY1, TY3)


def test_withdrawals_targets_that_last() -> None:
    """A flat world, all of it cost: a target lasts from the floor up to the start plus a year
    of the cap's injections."""
    capital, floor, cap, least = 1_000_000, 800_000, 1_000, -2_000
    plan = Plan(
        capital,
        cost_share=1.0,
        rule=Rule.TARGET,
        indexed=False,
        low=least,
        cap=cap,
        floor=floor,
    )
    flat = wgrid(np.ones(37))
    highest = capital + 12 * cap
    assert highest == 1_012_000
    assert run(replace(plan, target=highest), flat).depleted is None
    assert run(replace(plan, target=highest + 1_000), flat).depleted == 1
    assert run(replace(plan, target=floor), flat).depleted is None
    assert run(replace(plan, target=floor - 1_000), flat).depleted == 12
    smallest, largest = targets(plan, lambda tried: run_many(tried, stack([flat])), 1.0)
    assert smallest == pytest.approx(floor, rel=1e-3)
    assert largest == pytest.approx(highest, rel=1e-3)
    shows(
        "withdrawals",
        "a cap of 1,000 a month and a floor of ₪800,000",
        "$1{,}000{,}000 + 12 \\times 1{,}000 = 1{,}012{,}000$",
        "**800,000** to **1,012,000**",
    )


def test_withdrawals_money_in_repeats_and_personal_inflation() -> None:
    zeros = np.zeros(13)
    # Money in: 100,000 in month 6 of a fixed 5,000 from 1,200,000, flat, no tax.
    inflow = zeros.copy()
    inflow[6] = 100_000
    plan = Plan(1_200_000, cost_share=1.0, gains_tax=0.0, amount=5_000, indexed=False)
    ran = run(replace(plan, needs=Needs(zeros, inflow, zeros)), wgrid([1.0] * 13))
    assert ran.balance[6] == pytest.approx(1_200_000 - 6 * 5_000 + 100_000)
    assert ran.balance[12] == pytest.approx(1_200_000 - 12 * 5_000 + 100_000)
    shows("withdrawals", "**100,000** in month 6", "**1,240,000**")
    # Repeats: a need dated 2030-06-01, every two years, from 2030-01-15: months 5, 29, 53.
    start = date(2030, 1, 15)
    event = EventIn(kind="spend", amount=20_000, on=date(2030, 6, 1), every_years=2)
    given = NeedsIn(events=[event], extra_pct=2)
    request = WithdrawRequest(start=start, months=60, capital=1_000_000, rule=RuleIn(), needs=given)
    needs = needs_of(request)
    assert needs is not None
    assert np.flatnonzero(needs.spend).tolist() == [5, 29, 53]
    assert needs.extra == pytest.approx(0.02)  # the form's "% a year" as a fraction
    assert str(add_months(start, 5)) == "2030-06-15"
    shows("withdrawals", "2030-06-01", "**2030-06-15**", "months **5**, **29** and **53**")
    # A personal inflation of 2 % a year raises the amount and a need, the CPI flat.
    zeros = np.zeros(25)
    spend = np.r_[np.zeros(24), 100_000.0]
    extra = replace(plan, amount=10_000, needs=Needs(spend, zeros, zeros, 0.02))
    ran = run(extra, wgrid([1.0] * 25))
    assert ran.due[6] == pytest.approx(10_000 * 1.02**0.5)
    assert ran.due[12] == pytest.approx(10_000 * 1.02)
    assert ran.spent[24] == pytest.approx(100_000 * 1.02**2)
    shows(
        "withdrawals",
        f"$10{{,}}000 \\times 1.02^{{6/12}} = {tex(f'{10_000 * 1.02**0.5:,.2f}')}$",
        "**10,200**",
        "$100{,}000 \\times 1.02^2 = 104{,}040$",
    )


# ---------------------------------------------------------------- sustainable-withdrawals.md


def test_sustainable_withdrawals_capital_needed() -> None:
    """The two worlds of the page's example: 5,000 a month for ten years is 600,000 where the
    account never moves, and twice that where it halves in its first month."""
    plan = Plan(1_200_000, cost_share=1.0, amount=5_000, indexed=False)
    worlds = stack([growing(120, 0.0), wgrid([1.0, *([0.5] * 120)])])
    flat_world, halving = 120 * 5_000, 2 * 120 * 5_000
    for share, golden in ((1.0, halving), (0.5, flat_world)):
        found = capital_for(plan, lambda tried: run_many(tried, worlds), share)
        assert found == pytest.approx(golden, rel=2e-4)
    shows(
        "sustainable-withdrawals",
        "$120 \\times 5{,}000 = 600{,}000$",
        "| 100 % (both) | **1,200,000** |",
        "| 50 % (one of two) | **600,000** |",
    )


# ---------------------------------------------------------------- same-money.md (TY7)


def test_same_money_every_option_ranked() -> None:
    # Three worlds in a circle: each option is best once and beats the next in two of three.
    circle = np.array([[3.0, 2.0, 1.0], [1.0, 3.0, 2.0], [2.0, 1.0, 3.0]])
    found = ranking(circle)
    assert found.best == pytest.approx([1 / 3] * 3)
    a_b, b_c, c_a = found.beats[0][1], found.beats[1][2], found.beats[2][0]
    assert (a_b, b_c, c_a) == pytest.approx((2 / 3, 2 / 3, 2 / 3))
    # A fourth world where A and B tie at the top: each takes half of it.
    tie = ranking(np.vstack([circle, [3.0, 3.0, 1.0]]))
    golden_best = [(1 + 0.5) / 4, (1 + 0.5) / 4, 1 / 4]
    golden_ab = (2 + 0.5) / 4
    assert tie.best == pytest.approx(golden_best)
    assert sum(tie.best) == pytest.approx(1.0)
    assert tie.beats[0][1] == pytest.approx(golden_ab)
    assert tie.beats[0][1] + tie.beats[1][0] == pytest.approx(1.0)
    assert tie.beats[1][2] == pytest.approx(3 / 4)
    assert tie.beats[2][0] == pytest.approx(2 / 4)
    shows(
        "same-money",
        f"**{pct(1 / 3)}** each",
        f"**{pct(2 / 3)}**",
        f"= (1 + 0.5)/4 = {tex(pct(golden_best[0]))}$",
        f"{pct(golden_best[2])} for C",
        f"$P(A > B) = (2 + 0.5)/4 = {tex(pct(golden_ab))}$",
        f"$P(B > C)$ is {pct(3 / 4)}",
        f"$P(C > A)$ {pct(2 / 4)}",
    )
