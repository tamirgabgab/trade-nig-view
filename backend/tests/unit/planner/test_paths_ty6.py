"""TY6's ways to draw a world (``app.planner.paths``): history sampled by stationary blocks or
single months, rescaled history, K2's families on modelled assets jointly, two regimes, and a
historical crisis played first."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace

import numpy as np
import pytest
from numpy.typing import NDArray

from app.data.synthetic_returns import family_density, family_moments
from app.models.bars import FloatArray
from app.models.synthetic import ReturnShape
from app.planner.data import InflationSpec
from app.planner.deposits import day_number
from app.planner.inflation import CpiPath
from app.planner.market import PlanError
from app.planner.paths import (
    MAX_MONTHS,
    Panel,
    Regime,
    Stress,
    WorldSpec,
    after_crisis,
    asset_model,
    block_index,
    estimate,
    make_world,
    modelled,
    month_index,
    one_market,
    quantile_map,
    regime_levels,
    rescaled,
)
from tests.unit.planner.test_paths import FIRST, asset, history, month_starts, spec, spliced


def streams(seed: int = 1, index: int = 0) -> Callable[[int], np.random.Generator]:
    """The engine's streams of world ``index``."""

    def stream(kind: int) -> np.random.Generator:
        return np.random.default_rng([seed, index, kind])

    return stream


def at_grid(world_close: FloatArray, months: int) -> FloatArray:
    """A daily series on the plan's month dates."""
    grid = month_starts(FIRST, months + 1)
    return world_close[grid - grid[0]]


# ---------------------------------------------------------------- sampling history


def test_fixed_blocks_are_todays_blocks() -> None:
    one = month_index(np.random.default_rng(5), 100, 12, "blocks")
    assert np.array_equal(one, block_index(np.random.default_rng(5), 100, 12))


def test_the_stationary_bootstraps_blocks_have_the_mean_length_and_wrap_around() -> None:
    n, block = 50, 6
    runs: list[int] = []
    wrapped = False
    for seed in range(40):
        index = month_index(np.random.default_rng(seed), n, block, "stationary")
        assert index.min() >= 0
        assert index.max() < n
        follows = index[1:] == (index[:-1] + 1) % n
        wrapped |= bool(np.any(follows & (index[1:] == 0)))
        # A run ends where the next month does not follow (a fresh start can follow by chance:
        # 1 in n of them, so the mean is a little long).
        ends = np.flatnonzero(~follows)
        runs.extend(np.diff(np.r_[-1, ends]).tolist())
    mean = float(np.mean(runs))
    assert mean == pytest.approx(block / (1 - 1 / n), rel=0.05)
    assert wrapped  # the last month of history runs on into the first


def test_single_months_are_drawn_evenly_and_independently() -> None:
    index = month_index(np.random.default_rng(3), 10, 12, "iid")
    assert len(index) == MAX_MONTHS
    counts = np.bincount(index, minlength=10)
    assert counts.min() > 80  # 120 expected each
    follows = np.count_nonzero(np.diff(index) == 1) / (MAX_MONTHS - 1)
    assert follows == pytest.approx(0.1, abs=0.03)


def test_a_world_by_single_months_keeps_the_months_of_history_together() -> None:
    panel, _ = history()
    world = make_world(spec(sampling="iid"), 0)
    grid = month_starts(FIRST, 61)
    a = world.assets["AAA"]
    at = np.searchsorted(a.days, grid)
    came_from = np.rint((a.close[at][1:] / a.close[at][:-1] - 1.0) / 0.001).astype(int) - 1
    assert world.cpi.at(grid)[1:] / world.cpi.at(grid)[:-1] == pytest.approx(
        panel.ratios["cpi"][came_from]
    )
    assert not np.all(np.diff(came_from)[np.arange(1, 60) % 12 != 0] == 1)  # not in blocks


# ---------------------------------------------------------------- rescaled history


def test_the_rescaled_history_has_the_target_mean_and_volatility_exactly() -> None:
    rng = np.random.default_rng(1)
    months = 240
    ratios = {
        "A/close": np.exp(rng.normal(0.006, 0.05, months)),
        "A/factor": np.full(months, 1.001),
        "B/close": np.exp(rng.normal(0.004, 0.03, months)),
        "cpi": np.full(months, 1.002),
    }
    panel = Panel(month_starts(FIRST, months + 1), ratios)
    mix = 0.6 * ratios["A/close"] * ratios["A/factor"] + 0.4 * ratios["B/close"]
    out = rescaled(panel, mix, ["A", "B"], 0.05, 0.12)
    moved = 0.6 * out.ratios["A/close"] * out.ratios["A/factor"] + 0.4 * out.ratios["B/close"]
    assert estimate(moved) == pytest.approx((0.05, 0.12), abs=1e-12)
    # One factor a month: every asset alike, the dividends and the CPI as they were.
    factor = out.ratios["A/close"] / ratios["A/close"]
    assert out.ratios["B/close"] / ratios["B/close"] == pytest.approx(factor, rel=1e-12)
    assert np.array_equal(out.ratios["A/factor"], ratios["A/factor"])
    assert np.array_equal(out.ratios["cpi"], ratios["cpi"])
    assert np.array_equal(np.argsort(moved), np.argsort(mix))  # the months keep their order
    flat = Panel(panel.months, {"A/close": np.ones(months)})
    with pytest.raises(PlanError, match="does not move"):
        rescaled(flat, np.ones(months), ["A"], 0.05, 0.1)


# ---------------------------------------------------------------- K2's families


def shape(**changes: object) -> ReturnShape:
    return ReturnShape.model_validate({"mean_pct": 7, "vol_pct": 15, **changes})


def standard_normals(n: int, seed: int = 0) -> FloatArray:
    return np.random.default_rng(seed).standard_normal(n)


def uniform_quantile(p: float) -> float:
    return math.sqrt(3) * (2 * p - 1)


def laplace_quantile(p: float) -> float:
    return -math.copysign(1, p - 0.5) * math.log(1 - 2 * abs(p - 0.5)) / math.sqrt(2)


@pytest.mark.parametrize(
    ("family", "inverse", "tolerance"),
    [
        # The closed forms of a quantile: uniform on +-sqrt 3 and Laplace(0, 1/sqrt 2). The
        # uniform's density jumps at its edges, which the trapezoid integrates to a grid step's
        # share of the mass: a wider margin there.
        ("uniform", uniform_quantile, 5e-4),
        ("laplace", laplace_quantile, 1e-5),
    ],
)
def test_the_quantile_map_is_the_familys_quantile(
    family: str, inverse: Callable[[float], float], tolerance: float
) -> None:
    table = quantile_map(shape(distribution=family))
    assert table is not None
    u = np.array([-6.0, -3.0, -1.0, -0.2, 0.0, 0.7, 2.0, 5.0])
    p = np.array([0.5 * math.erfc(-v / math.sqrt(2)) for v in u])
    want = np.array([inverse(float(q)) for q in p])
    assert np.interp(u, *table) == pytest.approx(want, abs=tolerance)


def test_a_normal_family_is_the_latent_normal_itself() -> None:
    assert quantile_map(shape()) is None


@pytest.mark.parametrize(
    "changes",
    [{"distribution": "laplace"}, {"distribution": "uniform"},
     {"distribution": "skew_normal", "skew": -4}, {"distribution": "student_t", "df": 8}],
)  # fmt: skip
def test_each_familys_mapped_shocks_have_its_moments(changes: dict[str, object]) -> None:
    family = shape(**changes)
    table = quantile_map(family)
    assert table is not None
    x = np.interp(standard_normals(400_000), *table)
    skew, kurt = family_moments(family)
    assert (x.mean(), x.std()) == pytest.approx((0.0, 1.0), abs=0.01)
    z = (x - x.mean()) / x.std()
    assert float(np.mean(z**3)) == pytest.approx(skew, abs=0.03)
    # A t with nu = 8 has a kurtosis of 1.5 whose sample estimate is slow: a wider margin.
    margin = 0.25 if changes["distribution"] == "student_t" else 0.05
    assert float(np.mean(z**4)) - 3 == pytest.approx(kurt, abs=margin)


def test_a_heavy_t_keeps_its_tails() -> None:
    """A t with 3 degrees of freedom has no finite kurtosis: its tail probability is pinned to
    the integrated density instead."""
    family = shape(distribution="student_t", df=3)
    table = quantile_map(family)
    assert table is not None
    x = np.interp(standard_normals(1_000_000, 4), *table)
    grid = np.linspace(4.0, 4000.0, 2_000_001)
    tail = float(np.trapezoid(family_density(family, grid), grid))
    assert float(np.mean(x > 4.0)) == pytest.approx(tail, rel=0.05)
    assert float(np.mean(x < -4.0)) == pytest.approx(tail, rel=0.05)


def returns_of(levels: FloatArray) -> FloatArray:
    return levels[1:] / levels[:-1] - 1.0


def market_returns(model_shape: ReturnShape, worlds: int, months: int = MAX_MONTHS) -> FloatArray:
    model = one_market(model_shape, model_shape.mean_pct, model_shape.vol_pct)
    return np.concatenate(
        [returns_of(modelled(model, streams(1, i), months)[0]["MARKET"]) for i in range(worlds)]
    )


@pytest.mark.parametrize("family", ["normal", "laplace", "student_t", "skew_normal", "uniform"])
def test_a_modelled_markets_months_have_the_mean_and_volatility(family: str) -> None:
    r = market_returns(shape(distribution=family), 200)  # 240,000 months
    monthly_mean = 1.07 ** (1 / 12) - 1
    monthly_sd = 0.15 / math.sqrt(12)
    assert r.mean() == pytest.approx(monthly_mean, abs=4 * monthly_sd / math.sqrt(len(r)))
    assert r.std() == pytest.approx(monthly_sd, rel=0.01)


def test_the_layers_work_by_the_month() -> None:
    # Memory: neighbouring months correlate by phi; GARCH: squared returns correlate.
    memory = market_returns(shape(memory=0.3), 100)
    centred = memory - memory.mean()
    assert float(np.mean(centred[1:] * centred[:-1]) / centred.var()) == pytest.approx(
        0.3, abs=0.02
    )
    garch = market_returns(shape(garch_alpha=0.2, garch_beta=0.7), 100)
    squares = (garch - garch.mean()) ** 2
    assert float(np.corrcoef(squares[1:], squares[:-1])[0, 1]) > 0.1
    # Jumps: the year's mean holds, the left tail grows.
    jumps = market_returns(shape(jumps_per_year=1, jump_mean_pct=-10, jump_sd_pct=5), 200)
    assert jumps.mean() == pytest.approx(1.07 ** (1 / 12) - 1, abs=0.0006)
    plain = market_returns(shape(), 200)
    assert np.quantile(jumps, 0.001) < np.quantile(plain, 0.001)


def test_a_modelled_world_is_drawn_for_the_longest_plan() -> None:
    layers = shape(memory=0.2, garch_alpha=0.1, garch_beta=0.8, distribution="laplace")
    model = one_market(layers, 7, 15)
    short = modelled(model, streams(3, 2), 60)[0]["MARKET"]
    long = modelled(model, streams(3, 2), 600)[0]["MARKET"]
    assert np.array_equal(short, long[:61])


def correlated_growths(rho: float, months: int = 600) -> dict[str, FloatArray]:
    rng = np.random.default_rng(11)
    w = rng.standard_normal((months, 2))
    a = w[:, 0]
    b = rho * w[:, 0] + math.sqrt(1 - rho**2) * w[:, 1]
    return {"A": 1.006 + 0.05 * a, "B:fx": 1.004 + 0.03 * b}


def test_assets_jointly_keep_their_correlation_and_their_own_marginals() -> None:
    growths = correlated_growths(0.6)
    model = asset_model(shape(distribution="laplace"), growths, {"A": 1.0, "B:fx": 1.0})
    target = float(np.corrcoef(growths["A"], growths["B:fx"])[0, 1])
    assert model.root @ model.root.T == pytest.approx(
        np.array([[1.0, target], [target, 1.0]]), abs=1e-12
    )
    worlds = [modelled(model, streams(1, i), MAX_MONTHS)[0] for i in range(100)]
    a = np.concatenate([returns_of(w["A"]) for w in worlds])
    b = np.concatenate([returns_of(w["B:fx"]) for w in worlds])
    # A rank correlation is the copula's own: 6/pi asin(rho/2) for latent normals.
    ranks = np.corrcoef(np.argsort(np.argsort(a)), np.argsort(np.argsort(b)))[0, 1]
    assert ranks == pytest.approx(6 / math.pi * math.asin(target / 2), abs=0.01)
    for name, r in (("A", a), ("B:fx", b)):
        history = growths[name] - 1.0
        assert r.std() == pytest.approx(history.std(ddof=1), rel=0.02), name
        z = (r - r.mean()) / r.std()
        # Laplace's excess kurtosis, 3; its estimate on 120,000 months has a standard error of
        # about 0.14 (the eighth moment), so 3.5 of them.
        assert float(np.mean(z**4)) - 3 == pytest.approx(3.0, abs=0.5), name
    assert model.shapes["B:fx"].mean_pct == pytest.approx(
        100 * (float(np.mean(growths["B:fx"])) ** 12 - 1)
    )


def test_the_market_shock_is_a_unit_normal_tied_to_the_assets() -> None:
    model = asset_model(shape(), correlated_growths(0.6), {"A": 2.0, "B:fx": 1.0})
    levels, shocks = modelled(model, streams(), MAX_MONTHS)
    assert shocks.shape == (MAX_MONTHS,)
    many = np.concatenate([modelled(model, streams(1, i), MAX_MONTHS)[1] for i in range(50)])
    assert (many.mean(), many.std()) == pytest.approx((0.0, 1.0), abs=0.02)
    assert float(np.corrcoef(shocks, returns_of(levels["A"]))[0, 1]) > 0.8


def test_a_measured_asset_is_not_held_to_the_typed_bounds() -> None:
    quiet = {"A": np.full(120, 1.004) + 1e-6 * np.random.default_rng(1).standard_normal(120)}
    assert asset_model(shape(), quiet, {"A": 1.0}).shapes["A"].vol_pct < 0.01
    coin = {"A": 1.08 + 0.2 * np.random.default_rng(1).standard_normal(120)}
    assert asset_model(shape(), coin, {"A": 1.0}).shapes["A"].mean_pct > 100


def test_a_history_the_family_cannot_carry_is_refused_by_its_asset() -> None:
    flat = {"A": np.full(120, 1.004)}
    with pytest.raises(PlanError, match=r"^A: a yearly mean of 4\.91% and a volatility of"):
        asset_model(shape(), flat, {"A": 1.0})
    jumpy = {"A": 1.004 + 0.01 * np.random.default_rng(1).standard_normal(120)}
    wide = shape(vol_pct=60, jumps_per_year=10, jump_mean_pct=-10, jump_sd_pct=10)
    with pytest.raises(PlanError, match="jumps"):
        asset_model(wide, jumpy, {"A": 1})


def test_modelled_assets_replace_the_mix_asset_by_asset() -> None:
    model = asset_model(shape(), {"AAA": 1.005 + 0.04 * standard_normals(120)}, {"AAA": 1.0})
    world = make_world(spec(model=model, correlation=0.4), 0)
    assert world.market is None
    a = world.assets["AAA"]
    assert np.all(a.factor == 1.0)
    assert np.all(a.fx == 1.0)  # in shekels, its dividends in
    want = modelled(model, streams(), 60)[0]["AAA"]
    assert at_grid(a.close, 60) == pytest.approx(want, rel=1e-12)
    assert world.correlation == 0.4
    one = make_world(spec(model=one_market(shape(), 7, 15), assets={}), 0)
    assert one.market is not None
    assert one.assets == {}


def test_modelled_assets_after_the_splice_move_each_by_its_own() -> None:
    growths = {"AAA": 1.004 + 0.03 * np.random.default_rng(2).standard_normal(120)}
    model = asset_model(shape(distribution="student_t", df=5), growths, {"AAA": 1.0})
    world = make_world(spliced(model=model), 0)
    assert world.assets["AAA"].close[-1] != spliced_world_close()


def spliced_world_close() -> float:
    return float(make_world(spliced(), 0).assets["AAA"].close[-1])


def test_a_spliced_world_samples_history_by_the_chosen_method() -> None:
    blocks = make_world(spliced(), 0).assets["AAA"].close
    iid = make_world(spliced(sampling="iid"), 0).assets["AAA"].close
    assert len(blocks) == len(iid)
    assert not np.array_equal(blocks, iid)


# ---------------------------------------------------------------- two regimes


def test_two_regimes_spend_their_long_run_shares_and_stay_their_mean_spells() -> None:
    bull, bear = Regime(0.14, 0.0, 0.98), Regime(-0.2, 0.0, 0.92)
    states: list[NDArray[np.bool_]] = []
    for i in range(300):
        levels = regime_levels((bull, bear), streams(1, i)(7), np.zeros(MAX_MONTHS), MAX_MONTHS)
        states.append(np.isclose(levels[1:] / levels[:-1], 1.14 ** (1 / 12)))
    is_bull = np.concatenate(states)
    assert float(is_bull.mean()) == pytest.approx(0.08 / 0.10, abs=0.02)
    spells = np.diff(np.flatnonzero(np.diff(np.r_[False, states[0], False].astype(int)) != 0))
    assert spells[::2].mean() > 20  # a bull spell is 50 months on average


def test_a_regime_market_replaces_the_mix() -> None:
    regimes = (Regime(0.14, 0.14, 0.98), Regime(-0.2, 0.25, 0.92))
    world = make_world(spec(regimes=regimes, assets={}), 0)
    assert world.market is not None
    assert world.assets == {}
    again = make_world(spec(regimes=regimes, assets={}, months=120), 0)
    assert again.market is not None
    assert np.array_equal(
        world.market.close[:-1], again.market.close[: len(world.market.close) - 1]
    )


# ---------------------------------------------------------------- a crisis first


def crisis(months: int = 6) -> Stress:
    k = np.arange(months, dtype=np.float64)
    return Stress(
        {
            "AAA/close": 0.9 - 0.01 * k,
            "AAA/factor": np.full(months, 1.002),
            "AAA/fx": np.full(months, 1.03),
            "AAA/total": 0.92 - 0.01 * k,
            "MARKET": 0.95 - 0.005 * k,
            "cpi": np.full(months, 1.04),
            "dwelling": np.full(months, 0.99),
        },
        rate=np.full(months, 0.15),
    )


def growth_on_grid(values: FloatArray, months: int = 60) -> FloatArray:
    levels = at_grid(values, months)
    return levels[1:] / levels[:-1]


def test_a_crisis_is_the_first_months_of_every_series_then_the_same_world() -> None:
    plain, stressed = make_world(spec(), 0), make_world(spec(stress=crisis()), 0)
    s = crisis().ratios
    for name in ("close", "factor", "fx"):
        got = growth_on_grid(getattr(stressed.assets["AAA"], name))
        was = growth_on_grid(getattr(plain.assets["AAA"], name))
        assert got[:6] == pytest.approx(s[f"AAA/{name}"], rel=1e-12), name
        assert got[6:] == pytest.approx(was[:54], rel=1e-12), name
    grid = month_starts(FIRST, 61)
    cpi = stressed.cpi.at(grid)
    assert cpi[1:7] / cpi[:6] == pytest.approx(s["cpi"])
    home = stressed.dwellings["dwelling"]
    assert home[1:] / home[:-1] == pytest.approx(
        np.r_[s["dwelling"], plain.dwellings["dwelling"][1:55] / plain.dwellings["dwelling"][:54]]
    )
    assert stressed.rate is not None
    assert plain.rate is not None
    assert stressed.rate[:6] == pytest.approx(0.15)
    assert stressed.rate[6:] == pytest.approx(plain.rate[:54])
    assert np.all(stressed.home_shocks[:, :6] == 0.0)
    assert stressed.home_shocks[:, 6:] == pytest.approx(plain.home_shocks[:, : MAX_MONTHS - 6])


def test_a_modelled_market_and_cpi_play_the_crisis_too() -> None:
    def noisy(stress: Stress | None = None) -> WorldSpec:
        inflation = InflationSpec(mean=0.02, sd=0.01)
        return spec(market=(0.06, 0.2), inflation=inflation, assets={}, stress=stress)

    plain, stressed = make_world(noisy(), 0), make_world(noisy(stress=crisis()), 0)
    assert plain.market is not None
    assert stressed.market is not None
    got, was = growth_on_grid(stressed.market.close), growth_on_grid(plain.market.close)
    assert got[:6] == pytest.approx(crisis().ratios["MARKET"], rel=1e-12)
    assert got[6:] == pytest.approx(was[:54], rel=1e-12)
    cpi, before = stressed.cpi.values, plain.cpi.values
    assert cpi[1:7] / cpi[:6] == pytest.approx(1.04)
    assert cpi[7:] / cpi[6:-1] == pytest.approx(before[1 : len(before) - 6] / before[:-7])
    model = asset_model(shape(), {"AAA": 1.004 + 0.03 * standard_normals(120)}, {"AAA": 1.0})
    asset_world = make_world(spec(model=model, stress=crisis()), 0)
    total = growth_on_grid(asset_world.assets["AAA"].close)
    assert total[:6] == pytest.approx(crisis().ratios["AAA/total"], rel=1e-12)


def test_a_crisis_longer_than_the_plan_is_the_whole_plan() -> None:
    world = make_world(spec(months=4, stress=crisis(6)), 0)
    got = growth_on_grid(world.assets["AAA"].close, 4)
    assert got == pytest.approx(crisis(6).ratios["AAA/close"][:4], rel=1e-12)


def test_a_crisis_is_refused_past_the_data_and_with_a_rate_scenario() -> None:
    with pytest.raises(PlanError, match="starts in its history"):
        make_world(spliced(stress=crisis()), 0)
    path = CpiPath(month_starts(FIRST, 61), np.full(61, 100.0))
    with pytest.raises(PlanError, match="rate and inflation scenario"):
        make_world(spec(path=path, stress=crisis()), 0)


def test_after_a_crisis_the_levels_start_where_they_did() -> None:
    levels = np.array([2.0, 2.2, 2.42, 2.662])
    assert after_crisis(np.array([0.5]), levels) == pytest.approx([2.0, 1.0, 1.1, 1.21])


def test_without_ty6s_choices_a_world_is_todays() -> None:
    today = make_world(spec(), 3)
    same = make_world(replace(spec(), sampling="blocks", model=None, stress=None), 3)
    assert np.array_equal(today.assets["AAA"].close, same.assets["AAA"].close)
    assert day_number(FIRST) == spec().first
    assert asset("X", np.ones(2), np.ones(2), np.ones(2)).symbol == "X"
