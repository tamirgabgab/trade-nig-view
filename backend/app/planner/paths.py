"""Simulated worlds for the planner: many possible histories to run one plan on.

A **world** is one realization of everything a plan depends on, on the plan's month dates
:math:`d_0, d_1, \\dots` (the first day moved by whole months): the assets of its market
accounts, the USD/ILS rate, the CPI, the dwelling price indices and the Bank of Israel rate.
Each of them is either **resampled from history** or **drawn from a model**.

**Block bootstrap.** History is a panel of months :math:`j = 0..n-1`: for every series the
growth over the month, :math:`g_j = v(t_{j+1}) / v(t_j)` at the month starts :math:`t_j`, and
the Bank of Israel rate's level in it. A world draws blocks of ``block`` consecutive months,
each starting at a month drawn evenly, and strings them together: month :math:`k` of the world
is month :math:`j(k)` of history *for every series at once*. So what moved together in a month
(stocks, the shekel, inflation, dwelling prices) moves together in the world, and trends shorter
than a block survive.

* A level series grows by the resampled growths from where it stands.
* The Bank of Israel rate is a level, not a growth: the level of month :math:`j(k)` travels
  with its block. High inflation then comes with the high rate it had, at the price of a jump
  where two blocks meet.
* An asset is resampled as three series: its price, its dividend factor (adjusted close over
  close) and the shekel rate of its currency, so the dividend tax still applies.

**Models.** A modelled series is lognormal with a yearly mean growth :math:`\\mu` and a yearly
log-volatility :math:`\\sigma`: its monthly log step is
:math:`\\ln(1 + \\mu)/12 - \\sigma^2/24 + (\\sigma/\\sqrt{12})\\,z`, :math:`z \\sim N(0, 1)`. The
:math:`-\\sigma^2/24` makes :math:`\\mu` the *expected* growth at any volatility, the same
convention as the apartment's assumed value. A modelled market is one such asset in shekels,
replacing every mix. The CPI's model is ``app.planner.inflation``. A rate and inflation scenario
(``app.planner.rates_path``) is one fixed path of the CPI and the rate, the same in every world:
neither is resampled then.

An apartment whose value is modelled uses shocks :math:`\\rho z_m + \\sqrt{1 - \\rho^2}\\,z_h`,
with :math:`z_m` the market's shocks of the same months and :math:`z_h` its own: a correlation
:math:`\\rho` with a modelled market (none with a resampled one, whose months are history's).

**Estimating a model from history.** For monthly growths :math:`g_j` with log mean :math:`m`
and log variance :math:`s^2`: :math:`\\sigma = s\\sqrt{12}` and
:math:`\\mu = e^{12(m + s^2/2)} - 1`.

**Daily bars.** The market account buys on days, so an asset's price and shekel rate grow
evenly (geometrically) between two month dates; its dividends are paid on the month dates.

**One world, one seed.** World number :math:`i` is drawn from the seed and :math:`i` alone,
each kind of draw from its own stream and always for the longest plan allowed. So both options
see the same world, a longer plan sees the same world further, and changing the plan does not
change the worlds.

**History, then drawn** (M6). A plan that runs past its data reads history until the splice
day :math:`S`, the last month start every resampled series covers, and drawn months after it.
The drawn months are counted on :math:`S`'s own month dates, so world :math:`i` depends on the
seed, :math:`i` and :math:`S` alone: the plan's first day only says where it starts reading.
Every series continues from its own value at :math:`S` (its last on or before it), so the
seam neither jumps nor pays a dividend. A modelled market moves every asset of the mix by the
same drawn growth after :math:`S` (no dividends of their own and a flat shekel rate: the
model's mean has them in), and the CPI follows the resampled months when it is historical.

**The uncertainty of the mean** (M6, a choice; off, the worlds are the ones above). A mean
measured on :math:`T` months of history is known to about :math:`\\Sigma / T`, with
:math:`\\Sigma` the covariance of the assets' monthly log growths. Each world draws one shift
:math:`\\delta \\sim N(0, \\Sigma / T)` for the mix jointly, on its own stream, and adds it to the
log growth of every drawn month of the assets' prices (the CPI and the shekel rate keep their
own). A modelled market shifts its monthly log step by :math:`\\delta \\sim
N(0, \\sigma^2 / 12 / T)`.

**More ways to draw (TY6, ADR 0204).** Each is a choice; left out, the worlds are the ones above.

* *Sampling history* (``sampling``): beside fixed blocks, the **stationary bootstrap** (Politis
  and Romano): a block starts afresh each month with probability :math:`1/b` (lengths geometric
  with mean :math:`b`, the ``block``), at a month drawn evenly, and runs on past the last month
  of history into the first (circular); or **single months** drawn evenly and independently.
* *Rescaled history* (``rescaled``): one factor per month of history multiplies every asset's
  price growth in it, so that the mix's monthly log growth :math:`L_j` becomes
  :math:`\\bar L' + b(L_j - \\bar L)` with :math:`b = \\sigma^* / \\sigma_L` and
  :math:`\\bar L' = \\ln(1 + \\mu^*)/12 - (b s_L)^2/2`: the estimate above of the rescaled
  history is exactly :math:`(\\mu^*, \\sigma^*)`. The months keep their order of size and
  their companions; a world, a few of them, does not hit the targets exactly.
* *Modelled assets with K2's family* (``model``): each asset's monthly simple return is K2's
  layered return (``app.data.synthetic_returns``) at 12 steps a year: a family's standardised
  shock, memory, GARCH and jumps, scaled to the asset's own yearly mean :math:`\\mu_i` and
  volatility :math:`\\sigma_i`. **Several assets jointly** (a Gaussian copula): one latent normal
  vector a month, :math:`u = R^{1/2} w` with :math:`w` independent normals and :math:`R` the
  correlation of the assets' monthly returns over their shared history (its square root by
  ``eigh``), each :math:`u_i` mapped to the family through its quantile,
  :math:`x_i = F^{-1}(\\Phi(u_i))`. Each asset is priced in shekels with the dividends in its
  prices (an assumed yield is paid by the account, as for a resampled asset). The market's
  shock for an apartment's correlation is the latent normals' combination
  :math:`v \\cdot u / \\sqrt{v^\\top R v}`, :math:`v_i` an asset's weight times its volatility.
* *Two regimes* (``regimes``): one modelled market whose month is in a bull or a bear state, each
  with its own lognormal :math:`(\\mu, \\sigma)` and probability of staying a month; a world
  starts in a state drawn by the chain's long-run shares :math:`\\pi_{bull} = (1 - p_{bear}) /
  ((1 - p_{bull}) + (1 - p_{bear}))`.
* *A crisis first* (``stress``): the months of a historical crisis are the world's first months
  for every series it plays (each asset, a modelled market or asset as its history in shekels,
  the CPI, the dwelling indices, the Bank of Israel rate), then the same world from its own first
  month, its end cut to the plan's length. An apartment's modelled value takes no shock in the
  crisis months (it grows at its median).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import timedelta
from typing import Annotated, Literal

import numpy as np
from pydantic import Field, ValidationError

from app.data.synthetic_returns import FLOOR, family_density, layered, targets
from app.display import fmt
from app.models.bars import FloatArray, IntArray
from app.models.synthetic import FamilyShape, ReturnShape
from app.planner.data import InflationSpec
from app.planner.deposits import EPOCH, add_months, day_number
from app.planner.inflation import CpiPath, assumed_cpi
from app.planner.market import AssetData, PlanError

#: The longest plan a world is drawn for (months).
MAX_MONTHS = 1200
#: An apartment's own shocks, one row per option (TY7: four at most; rows 0 and 1 as before).
HOME_ROWS = 4
#: The streams of a world's generator.
BLOCKS, MARKET, HOMES, INFLATION, MEAN, FAMILY, JUMPS, REGIME = range(8)

Sampling = Literal["blocks", "stationary", "iid"]


@dataclass(frozen=True, slots=True)
class Panel:
    """Monthly history: month starts :math:`t_0..t_n`, each series' growth over every month,
    and the Bank of Israel rate's level (a fraction) in it."""

    months: IntArray
    ratios: Mapping[str, FloatArray]
    rate: FloatArray | None = None

    def __len__(self) -> int:
        return len(self.months) - 1


@dataclass(frozen=True, slots=True)
class Model:
    """K2's family for modelled assets (module docstring): each asset's shape with its own yearly
    mean and volatility (``MARKET``: one market for every mix), the square root of the latent
    normals' correlation, the market shock's weights on them, and the family's quantile map from
    a latent normal (None: the normal family, the latent normal itself)."""

    shapes: Mapping[str, ReturnShape]
    root: FloatArray
    market: FloatArray
    quantiles: tuple[FloatArray, FloatArray] | None


@dataclass(frozen=True, slots=True)
class Regime:
    """A state of the market: its yearly mean growth, yearly volatility and the probability of
    staying in it a month."""

    mean: float
    sd: float
    stay: float


@dataclass(frozen=True, slots=True)
class Stress:
    """A crisis's months: each series' growth over every month of it (by its name in the panel;
    ``<key>/total`` an asset's in shekels with the dividends in its prices, ``MARKET`` the first
    mix's), and the Bank of Israel rate's level in each (None: not played)."""

    ratios: Mapping[str, FloatArray]
    rate: FloatArray | None = None


@dataclass(frozen=True, slots=True)
class WorldSpec:
    """What every world of a simulation is made of."""

    #: The plan's first day, and how many months of it a world covers.
    first: int
    months: int
    seed: int = 1
    block: int = 12
    panel: Panel | None = None
    #: The assets to resample, by their key in the panel (``<key>/close``, ``/factor``, ``/fx``).
    assets: Mapping[str, AssetData] = field(default_factory=dict[str, AssetData])
    #: A modelled market (yearly mean growth, yearly volatility) instead of the assets.
    market: tuple[float, float] | None = None
    inflation: InflationSpec = field(default_factory=InflationSpec)
    #: The dwelling indices to resample (panel keys).
    dwellings: Sequence[str] = ()
    #: The last published Bank of Israel rate (None: the rate is not resampled).
    rate_now: float | None = None
    #: Between the shocks of a modelled apartment value and those of a modelled market.
    correlation: float = 0.0
    #: A rate and inflation scenario's path: every world's CPI and Bank of Israel rate.
    path: CpiPath | None = None
    #: History until this day and drawn after it (a month start; None: drawn from the first
    #: day). The assets' history is ``assets``' own bars.
    splice: int | None = None
    #: The CPI's history, read until the splice when the CPI is resampled.
    cpi_history: CpiPath | None = None
    #: The uncertainty of the mean: the months of history it was measured on (None: off).
    uncertainty: int | None = None
    #: How the months of history are drawn (TY6).
    sampling: Sampling = "blocks"
    #: Modelled assets with K2's family (TY6): by their keys in ``assets``, or one market.
    model: Model | None = None
    #: A modelled market in two regimes, bull then bear (TY6).
    regimes: tuple[Regime, Regime] | None = None
    #: A historical crisis played first (TY6).
    stress: Stress | None = None


@dataclass(frozen=True, slots=True)
class World:
    #: The month dates :math:`d_0..d_K`.
    days: IntArray
    cpi: CpiPath
    assets: Mapping[str, AssetData]
    market: AssetData | None
    #: Index levels on the month dates (1 on the first).
    dwellings: Mapping[str, FloatArray]
    #: The Bank of Israel rate in each month, and the one the entered rates belong to.
    rate: FloatArray | None
    rate_now: float | None
    #: Unit normals for modelled values: the market's, and one row per apartment.
    market_shocks: FloatArray
    home_shocks: FloatArray
    correlation: float = 0.0


def monthly(days: IntArray, values: FloatArray, months: IntArray) -> FloatArray:
    """The series on each of ``months``: its last value on or before it (NaN before the first)."""
    index = np.searchsorted(days, months, side="right") - 1
    return np.where(index >= 0, values[np.maximum(index, 0)], np.nan)


def block_index(rng: np.random.Generator, n: int, block: int) -> IntArray:
    """``MAX_MONTHS`` months of history (indices below ``n``) in blocks of ``block``."""
    if block < 1 or n < block:
        raise PlanError(f"History holds {n} months: too few for blocks of {block}")
    starts = rng.integers(0, n - block + 1, size=-(-MAX_MONTHS // block))
    return (starts[:, None] + np.arange(block)[None, :]).ravel()[:MAX_MONTHS]


def lognormal(mean: float, sd: float, shocks: FloatArray) -> FloatArray:
    """A path that starts at 1 and takes one monthly step per shock (along the last axis)."""
    steps = np.log1p(mean) / 12.0 - sd * sd / 24.0 + sd / np.sqrt(12.0) * shocks
    start = np.zeros((*steps.shape[:-1], 1))
    return np.exp(np.concatenate((start, np.cumsum(steps, axis=-1)), axis=-1))


def estimate(ratios: FloatArray) -> tuple[float, float]:
    """The yearly mean growth and volatility of the model that fits monthly growths."""
    logs = np.log(ratios)
    variance = float(np.var(logs, ddof=1))
    return float(np.expm1(12.0 * (np.mean(logs) + variance / 2.0))), float(np.sqrt(12 * variance))


def daily(grid: IntArray, levels: FloatArray, days: IntArray) -> FloatArray:
    """Levels on ``days`` that grow evenly between the ``grid`` days they are given on."""
    k = np.clip(np.searchsorted(grid, days, side="right") - 1, 0, len(grid) - 2)
    share = (days - grid[k]) / (grid[k + 1] - grid[k])
    return levels[k] * (levels[k + 1] / levels[k]) ** share


def mean_shift(spec: WorldSpec, rng: np.random.Generator) -> FloatArray:
    """The uncertainty of the mean's shift of the monthly log growth (see the module docstring):
    one an asset of ``spec.assets``, or one for a modelled market."""
    assert spec.uncertainty is not None  # noqa: S101 - asked only when it is on
    if spec.market is not None:
        return np.array([spec.market[1] / np.sqrt(12.0 * spec.uncertainty)]) * rng.standard_normal(
            1
        )
    assert spec.panel is not None  # noqa: S101 - a resampled market has its panel
    logs = np.log(np.array([spec.panel.ratios[f"{key}/close"] for key in spec.assets]))
    spread, axes = np.linalg.eigh(np.atleast_2d(np.cov(logs)) / spec.uncertainty)
    return axes @ (np.sqrt(np.clip(spread, 0.0, None)) * rng.standard_normal(len(logs)))


def month_index(rng: np.random.Generator, n: int, block: int, sampling: Sampling) -> IntArray:
    """``MAX_MONTHS`` months of history (indices below ``n``) by ``sampling`` (module docstring)."""
    if sampling == "blocks":
        return block_index(rng, n, block)
    if n < 1 or block < 1:
        raise PlanError(f"History holds {n} months: too few to draw from")
    if sampling == "iid":
        return rng.integers(0, n, MAX_MONTHS)
    first = rng.integers(0, n, MAX_MONTHS)
    new = rng.random(MAX_MONTHS) < 1.0 / block
    new[0] = True
    at = np.arange(MAX_MONTHS)
    began = np.maximum.accumulate(np.where(new, at, 0))
    return (first[began] + at - began) % n


def rescaled(
    panel: Panel, growth: FloatArray, keys: Sequence[str], mean: float, sd: float
) -> Panel:
    """``panel`` with each asset of ``keys``' price growth in month :math:`j` multiplied by one
    factor, so that the mix whose monthly growths are ``growth`` has the yearly mean growth
    ``mean`` and volatility ``sd`` exactly by ``estimate`` (module docstring)."""
    logs = np.log(growth)
    spread = float(np.std(logs, ddof=1)) * math.sqrt(12.0)
    if spread == 0:
        raise PlanError("The mix's history does not move: there is no spread to rescale")
    b = sd / spread
    moved = math.log1p(mean) / 12.0 - (sd * sd) / 24.0 + b * (logs - logs.mean())
    factor = np.exp(moved - logs)
    closes = {f"{key}/close" for key in keys}
    ratios = {name: v * factor if name in closes else v for name, v in panel.ratios.items()}
    return replace(panel, ratios=ratios)


def quantile_map(shape: FamilyShape) -> tuple[FloatArray, FloatArray] | None:
    """A latent normal's value on a grid, and the family's standardised value at the same
    quantile, :math:`F^{-1}(\\Phi(u))` (None for the normal family). The family's lower tail is
    integrated from the left and its upper tail from the right, so neither is lost to rounding;
    a grid spaced like :math:`\\sinh` reaches a t's far tails (to :math:`\\pm 10^4`)."""
    if shape.distribution == "normal":
        return None
    x = np.sinh(np.linspace(-math.asinh(1e4), math.asinh(1e4), 64_001))
    f = family_density(shape, x)
    pieces = (f[1:] + f[:-1]) / 2 * np.diff(x)
    lower = np.concatenate(([0.0], np.cumsum(pieces)))
    upper = np.concatenate((np.cumsum(pieces[::-1])[::-1], [0.0]))
    total = lower[-1]
    u = np.linspace(-8.0, 8.0, 3_201)
    tail = np.array([0.5 * math.erfc(abs(v) / math.sqrt(2.0)) for v in u])  # Phi(-|u|)
    low, high = lower > 0, upper > 0
    left = np.interp(np.log(tail), np.log(lower[low] / total), x[low])
    right = np.interp(-np.log(tail), -np.log(upper[high] / total), x[high])
    return u, np.where(u < 0, left, right)


class _Measured(ReturnShape):
    """An asset's shape at its measured mean and volatility: K2's typed bounds would refuse a
    money-market fund's volatility or a coin's mean."""

    mean_pct: Annotated[float, Field(gt=-100)] = 0.0
    vol_pct: Annotated[float, Field(gt=0)] = 1.0


def _shaped(
    shape: FamilyShape,
    name: str,
    update: Mapping[str, float],
    kind: type[ReturnShape] = ReturnShape,
) -> ReturnShape:
    """``shape`` with ``update``, checked as ``kind`` and at 12 steps a year."""
    try:
        out = kind.model_validate({**shape.model_dump(), **update, "exact": False})
        targets(out, 12)
    except ValueError as exc:  # pydantic's ValidationError is one
        reason = exc.errors()[0]["msg"] if isinstance(exc, ValidationError) else str(exc)
        raise PlanError(
            f"{name}: a yearly mean of {fmt(update['mean_pct'], 'percent')} and a volatility of "
            f"{fmt(update['vol_pct'], 'percent')} do not fit the family ({reason})"
        ) from exc
    return out


def one_market(family: FamilyShape, mean_pct: float, vol_pct: float) -> Model:
    """K2's family as one modelled market for every mix, at a yearly mean and volatility."""
    shaped = _shaped(family, "The market", {"mean_pct": mean_pct, "vol_pct": vol_pct})
    return Model({"MARKET": shaped}, np.ones((1, 1)), np.ones(1), quantile_map(family))


def asset_model(
    shape: FamilyShape, growths: Mapping[str, FloatArray], weights: Mapping[str, float]
) -> Model:
    """K2's family on each asset of ``growths`` (its monthly growths over the history the assets
    share), each at its own yearly mean :math:`(1 + \\bar r)^{12} - 1` and volatility
    :math:`s_r \\sqrt{12}` of its monthly simple returns :math:`r`, jointly by their
    correlation (module docstring)."""
    returns = {key: g - 1.0 for key, g in growths.items()}
    shapes = {
        key: _shaped(
            shape,
            key.removesuffix(":fx"),
            {
                "mean_pct": 100.0 * ((1.0 + float(r.mean())) ** 12 - 1.0),
                "vol_pct": 100.0 * float(r.std(ddof=1)) * math.sqrt(12.0),
            },
            _Measured,
        )
        for key, r in returns.items()
    }
    correlation = np.atleast_2d(np.corrcoef(np.array(list(returns.values()))))
    spread, axes = np.linalg.eigh(correlation)
    root = (axes * np.sqrt(np.clip(spread, 0.0, None))) @ axes.T
    v = np.array([weights[key] * shapes[key].vol_pct for key in shapes])
    return Model(shapes, root, v / math.sqrt(float(v @ correlation @ v)), quantile_map(shape))


def modelled(
    model: Model, stream: Callable[[int], np.random.Generator], months: int
) -> tuple[dict[str, FloatArray], FloatArray]:
    """Each modelled asset's levels over ``months`` months (1 at the start), and the market's
    shocks: drawn for ``MAX_MONTHS``, so a longer plan sees the same world further."""
    k = len(model.shapes)
    latent = stream(FAMILY).standard_normal((MAX_MONTHS, k)) @ model.root.T
    shocks = latent if model.quantiles is None else np.interp(latent, *model.quantiles)
    jumps = stream(JUMPS)
    rate = next(iter(model.shapes.values())).jumps_per_year / 12.0
    counts = jumps.poisson(rate, (MAX_MONTHS, k))
    sizes = jumps.standard_normal((MAX_MONTHS, k))
    levels: dict[str, FloatArray] = {}
    for i, (key, shape) in enumerate(model.shapes.items()):
        steps, _, _ = layered(
            shape, targets(shape, 12), shocks[:months, i], counts[:months, i], sizes[:months, i]
        )
        levels[key] = np.concatenate(([1.0], np.cumprod(1.0 + np.maximum(steps, FLOOR))))
    return levels, latent @ model.market


def regime_levels(
    regimes: tuple[Regime, Regime], rng: np.random.Generator, shocks: FloatArray, months: int
) -> FloatArray:
    """A two-state market's levels over ``months`` months (module docstring)."""
    bull, bear = regimes
    leave = (1.0 - bull.stay) + (1.0 - bear.stay)
    first_bull = 0.5 if leave == 0 else (1.0 - bear.stay) / leave
    draws = rng.random(MAX_MONTHS)
    state = np.empty(months, dtype=np.int64)
    now = 0 if draws[0] < first_bull else 1
    for k in range(months):  # a Markov chain: each month's state hangs on the one before
        if k and draws[k] >= regimes[now].stay:
            now = 1 - now
        state[k] = now
    mean = np.array([bull.mean, bear.mean])[state]
    sd = np.array([bull.sd, bear.sd])[state]
    steps = np.log1p(mean) / 12.0 - sd * sd / 24.0 + sd / np.sqrt(12.0) * shocks[:months]
    return np.exp(np.concatenate(([0.0], np.cumsum(steps))))


def after_crisis(crisis: FloatArray, levels: FloatArray) -> FloatArray:
    """The crisis's growths, then those of ``levels`` from their start, as levels of the same
    length starting where ``levels`` does."""
    ratios = np.concatenate((crisis, levels[1:] / levels[:-1]))[: len(levels) - 1]
    return levels[0] * np.concatenate(([1.0], np.cumprod(ratios)))


def make_world(spec: WorldSpec, index: int) -> World:
    """World number ``index`` of the simulation (see the module docstring)."""
    if not 1 <= spec.months <= MAX_MONTHS:
        raise PlanError(f"A simulated plan runs for 1 to {MAX_MONTHS} months")

    def stream(kind: int) -> np.random.Generator:
        return np.random.default_rng([spec.seed, index, kind])

    first = EPOCH + timedelta(days=spec.first)
    grid = np.array(
        [day_number(add_months(first, k)) for k in range(spec.months + 1)], dtype=np.int64
    )
    _check_stress(spec)
    if spec.splice is not None:
        return _spliced(spec, grid, stream)
    days = np.arange(grid[0], grid[-1] + 1, dtype=np.int64)
    panel = spec.panel
    crisis = spec.stress
    came_from = (
        None
        if panel is None
        else month_index(stream(BLOCKS), len(panel), spec.block, spec.sampling)[: spec.months]
    )
    shift = None if spec.uncertainty is None else mean_shift(spec, stream(MEAN))

    def resampled(name: str, start: float = 1.0, moved: float | None = None) -> FloatArray:
        assert panel is not None and came_from is not None  # noqa: S101, PT018 - by the caller
        ratios = panel.ratios[name][came_from]
        if moved is not None:
            ratios = ratios * np.exp(moved)
        if crisis is not None:
            ratios = np.concatenate((crisis.ratios[name], ratios))[: spec.months]
        return start * np.concatenate(([1.0], np.cumprod(ratios)))

    market_shocks = stream(MARKET).standard_normal(MAX_MONTHS)
    levels = _modelled_levels(spec, stream, market_shocks, shift, spec.months)
    if levels is None:
        assets, market = _resampled_assets(spec, resampled, shift, grid, days), None
    else:
        assets, market = _modelled_assets(spec, levels[0], grid, days)
        if levels[1] is not None:
            market_shocks = levels[1]
    if spec.path is not None:
        cpi = spec.path
    elif spec.inflation.mode == "historical":
        cpi = CpiPath(grid, 100.0 * resampled("cpi"))
    else:
        cpi = _assumed(spec, grid, stream)
        if crisis is not None:
            cpi = CpiPath(cpi.days, after_crisis(crisis.ratios["cpi"], cpi.values))
    rate = None
    if spec.rate_now is not None and panel is not None and panel.rate is not None:
        assert came_from is not None  # noqa: S101 - set with the panel
        rate = panel.rate[came_from]
        if crisis is not None and crisis.rate is not None:
            rate = np.concatenate((crisis.rate, rate))[: spec.months]
    home_shocks = stream(HOMES).standard_normal((HOME_ROWS, MAX_MONTHS))
    if crisis is not None:  # no shock in the crisis's months: a modelled value at its median
        market_shocks, home_shocks = _quiet(crisis, market_shocks), _quiet(crisis, home_shocks)
    return World(
        days=grid,
        cpi=cpi,
        assets=assets,
        market=market,
        dwellings={name: resampled(name) for name in spec.dwellings},
        rate=rate,
        rate_now=spec.rate_now,
        market_shocks=market_shocks,
        home_shocks=home_shocks,
        correlation=spec.correlation if levels is not None else 0.0,
    )


def _resampled_assets(
    spec: WorldSpec,
    resampled: Callable[..., FloatArray],
    shift: FloatArray | None,
    grid: IntArray,
    days: IntArray,
) -> dict[str, AssetData]:
    """Each asset of ``spec`` on ``days`` from its resampled price, dividend factor and shekel
    rate (``resampled(name, start, moved)``)."""
    assets: dict[str, AssetData] = {}
    for a, (key, source) in enumerate(spec.assets.items()):
        moved = None if shift is None else float(shift[a])
        close = daily(grid, resampled(f"{key}/close", moved=moved), days)
        # Dividends on the month dates: the factor is a step, not a slope.
        factor = resampled(f"{key}/factor")[np.searchsorted(grid, days, side="right") - 1]
        fx = daily(grid, resampled(f"{key}/fx", float(source.fx[-1])), days)
        assets[key] = AssetData(
            source.symbol, source.weight, days, close, close, close, close, factor, fx,
            source.dividend_yield, source.withheld, source.foreign, source.abroad, source.fund,
        )  # fmt: skip
    return assets


def stress_refusal(spec: WorldSpec) -> str | None:
    """Why a crisis cannot be played in ``spec``'s worlds (None: it can)."""
    if spec.splice is not None:
        return (
            "A crisis is played at the start of the plan: a plan that starts in its history "
            "already reads what happened"
        )
    if spec.path is not None:
        return (
            "A crisis plays history's CPI and Bank of Israel rate: not with a rate and inflation "
            "scenario"
        )
    return None


def _check_stress(spec: WorldSpec) -> None:
    """Refuse a crisis where it cannot be played."""
    reason = None if spec.stress is None else stress_refusal(spec)
    if reason is not None:
        raise PlanError(reason)


def _assumed(
    spec: WorldSpec, grid: IntArray, stream: Callable[[int], np.random.Generator]
) -> CpiPath:
    """The CPI's model over the plan's months."""
    return assumed_cpi(
        int(grid[0]),
        int(grid[-1]),
        mu=spec.inflation.mean,
        sigma=spec.inflation.sd,
        phi=spec.inflation.persistence,
        rng=stream(INFLATION),
    )


def _quiet(crisis: Stress, shocks: FloatArray) -> FloatArray:
    """``shocks`` (along the last axis) after a zero for each of the crisis's months."""
    months = len(next(iter(crisis.ratios.values())))
    zeros = np.zeros((*shocks.shape[:-1], months))
    return np.concatenate((zeros, shocks), axis=-1)[..., :MAX_MONTHS]


def _modelled_assets(
    spec: WorldSpec, levels: Mapping[str, FloatArray], grid: IntArray, days: IntArray
) -> tuple[dict[str, AssetData], AssetData | None]:
    """The modelled assets on ``days`` (priced in shekels, the dividends in their prices), and the
    modelled market when one stands for every mix; each after the crisis's months when there is
    one."""
    ones = np.ones(len(days))
    assets: dict[str, AssetData] = {}
    market = None
    for key, path in levels.items():
        source = spec.assets.get(key)
        played = path
        if spec.stress is not None:
            played = after_crisis(
                spec.stress.ratios[key if source is None else f"{key}/total"], path
            )
        close = daily(grid, played, days)
        if source is None:
            market = AssetData("MARKET", 1.0, days, close, close, close, close, ones, ones)
        else:
            # Priced in shekels with the dividends in its prices: an assumed yield is paid by
            # the account, as for a resampled asset.
            assets[key] = AssetData(
                source.symbol, source.weight, days, close, close, close, close, ones, ones,
                source.dividend_yield, source.withheld, abroad=source.abroad, fund=source.fund,
            )  # fmt: skip
    return assets, market


def _modelled_levels(
    spec: WorldSpec,
    stream: Callable[[int], np.random.Generator],
    shocks: FloatArray,
    shift: FloatArray | None,
    months: int,
) -> tuple[dict[str, FloatArray], FloatArray | None] | None:
    """The modelled levels over ``months`` months by their asset's key (``MARKET``: one market)
    and the market's shocks when the model draws its own (None: the market is resampled)."""
    if spec.market is not None:
        levels = lognormal(*spec.market, shocks[:months])
        if shift is not None:
            levels = levels * np.exp(shift[0] * np.arange(months + 1))
        return {"MARKET": levels}, None
    if spec.regimes is not None:
        return {"MARKET": regime_levels(spec.regimes, stream(REGIME), shocks, months)}, None
    if spec.model is not None:
        return modelled(spec.model, stream, months)
    return None


def drawn_dates(splice: int, last: int) -> IntArray:
    """The splice's month dates, from it to the first on or after ``last``."""
    start = EPOCH + timedelta(days=splice)
    months = 0
    while day_number(add_months(start, months)) < last:
        months += 1
    if months > MAX_MONTHS:
        raise PlanError(f"A plan can run at most {MAX_MONTHS} months past its data")
    return np.array([day_number(add_months(start, m)) for m in range(months + 1)], dtype=np.int64)


def _spliced(
    spec: WorldSpec, grid: IntArray, stream: Callable[[int], np.random.Generator]
) -> World:
    """A world of history until the splice and drawn months after it (see the module
    docstring)."""
    assert spec.splice is not None  # noqa: S101 - by the caller
    if spec.dwellings or spec.rate_now is not None:
        raise PlanError("A plan past its data cannot hold an apartment")
    splice = spec.splice
    steps = drawn_dates(splice, int(grid[-1]))
    drawn = len(steps) - 1
    after = np.arange(splice + 1, max(int(grid[-1]), splice) + 1, dtype=np.int64)
    panel = spec.panel
    came_from = (
        None
        if panel is None
        else month_index(stream(BLOCKS), len(panel), spec.block, spec.sampling)[:drawn]
    )
    market_shocks = stream(MARKET).standard_normal(MAX_MONTHS)
    shift = None if spec.uncertainty is None else mean_shift(spec, stream(MEAN))
    levels_by = _modelled_levels(spec, stream, market_shocks, shift, drawn)
    if levels_by is not None and levels_by[1] is not None:
        market_shocks = levels_by[1]

    def growth(name: str, moved: float | None = None) -> FloatArray:
        """A resampled series' growth from the splice, on its month dates."""
        assert panel is not None and came_from is not None  # noqa: S101, PT018 - by the caller
        ratios = panel.ratios[name][came_from]
        if moved is not None:
            ratios = ratios * np.exp(moved)
        return np.concatenate(([1.0], np.cumprod(ratios)))

    at_splice = np.array([splice], dtype=np.int64)
    flat = np.ones(drawn + 1)
    step = np.searchsorted(steps, after, side="right") - 1
    assets: dict[str, AssetData] = {}
    for a, (key, source) in enumerate(spec.assets.items()):
        if levels_by is not None:
            # One modelled market moves every asset alike; a modelled asset by its own.
            close = levels_by[0].get(key, levels_by[0].get("MARKET"))
            assert close is not None  # noqa: S101 - a model has each asset or a market
            close_growth, factor_growth, fx_growth = close, flat, flat
        else:
            moved = None if shift is None else float(shift[a])
            close_growth = growth(f"{key}/close", moved)
            factor_growth, fx_growth = growth(f"{key}/factor"), growth(f"{key}/fx")

        def continued(values: FloatArray, rise: FloatArray, *, stepped: bool = False) -> FloatArray:
            levels = monthly(source.days, values, at_splice)[0] * rise  # noqa: B023
            # Dividends on the month dates: the factor is a step, not a slope.
            return levels[step] if stepped else daily(steps, levels, after)

        history = source.days <= splice
        close = continued(source.close, close_growth) if drawn else np.empty(0)

        def joined(values: FloatArray, tail: FloatArray) -> FloatArray:
            return np.concatenate((values[history], tail))  # noqa: B023

        assets[key] = replace(
            source,
            days=np.concatenate((source.days[history], after)),
            open=joined(source.open, close),
            high=joined(source.high, close),
            low=joined(source.low, close),
            close=joined(source.close, close),
            factor=joined(
                source.factor,
                continued(source.factor, factor_growth, stepped=True) if drawn else np.empty(0),
            ),
            fx=joined(source.fx, continued(source.fx, fx_growth) if drawn else np.empty(0)),
        )
    if spec.path is not None:
        cpi = spec.path
    elif spec.inflation.mode == "historical":
        known = spec.cpi_history
        assert known is not None  # noqa: S101 - the caller passes the CPI's history
        before = known.days < splice
        levels = monthly(known.days, known.values, at_splice)[0] * growth("cpi")
        cpi = CpiPath(
            np.concatenate((known.days[before], steps)),
            np.concatenate((known.values[before], levels)),
        )
    else:
        cpi = _assumed(spec, grid, stream)
    return World(
        days=grid,
        cpi=cpi,
        assets=assets,
        market=None,
        dwellings={},
        rate=None,
        rate_now=None,
        market_shocks=market_shocks,
        home_shocks=stream(HOMES).standard_normal((HOME_ROWS, MAX_MONTHS)),
    )
