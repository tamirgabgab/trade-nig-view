"""DEF6 (ADR 0131): the calculation defaults, each in one place, each moving only what it names."""

from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from app.backtest.evaluation import bootstrap_bars, bootstrap_trades
from app.backtest.holdout import split
from app.backtest.metrics import compute, metric_bars
from app.backtest.runs import TooFewBarsError
from app.models.bars import BarFrame
from app.models.calc import DEFAULT_CALC, VAR_LEVELS, Calc

APP = Path(__file__).resolve().parents[2] / "app"

#: The names DEF6 gathered into ``app.models.calc`` (and the ones it removed).
GATHERED = {
    "CAPITAL",
    "COST_PCT",
    "CRYPTO_COST_PCT",
    "DEFAULT_COST_PCT",
    "DRAWS",
    "FORM_SPREAD",
    "HOLDOUT_PCT",
    "HOLDOUT_SHARE",
    "IN_SAMPLE_PCT",
    "PROFILE",
    "SEED",
    "SpreadMode",
    "VAR_LEVELS",
}


def _modules() -> list[tuple[str, ast.Module]]:
    return [
        (p.relative_to(APP).as_posix(), ast.parse(p.read_text(encoding="utf-8")))
        for p in APP.rglob("*.py")
    ]


def test_no_copy_of_a_gathered_constant_is_left() -> None:
    defined = {
        f"{name}: {target.id}"
        for name, tree in _modules()
        if name != "models/calc.py"
        for node in tree.body
        if isinstance(node, ast.Assign | ast.AnnAssign)
        for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
        if isinstance(target, ast.Name) and target.id in GATHERED
    }
    assert not defined, sorted(defined)
    levels = {
        name
        for name, tree in _modules()
        if name != "models/calc.py"
        for node in ast.walk(tree)
        if isinstance(node, ast.Tuple | ast.List)
        and [getattr(e, "value", None) for e in node.elts] == list(VAR_LEVELS)
    }
    assert not levels, sorted(levels)


#: DEF7's (ADR 0134): each name defined in its home only (``TOP`` and the meta-label's
#: ``MIN_EVENTS`` and ``EPV_*`` were removed); ``POLL_S`` in ``app/agent`` only, as other
#: services have their own step.
DEF7 = {
    "ACCOUNT_CAPITAL": "models/agents.py",
    "BOARD_CAPITAL": "models/agents.py",
    "BOARD_TARGET_VOLATILITY_PCT": "models/agents.py",
    "TARGET_VOLATILITY_PCT": "models/agents.py",
    "RECOMMENDATIONS": "models/agents.py",
    "LIMITS": "models/agents.py",
    "DEFAULT_MODEL": "assistant/claude.py",
    "DEFAULT_EFFORT": "assistant/claude.py",
}
REMOVED = {"TOP", "MIN_EVENTS", "EPV_GAM", "EPV_UP", "EPV_DOWN"}


def test_no_copy_of_an_agent_or_claude_default_is_left() -> None:
    defined = {
        f"{name}: {target.id}"
        for name, tree in _modules()
        for node in tree.body
        if isinstance(node, ast.Assign | ast.AnnAssign)
        for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
        if isinstance(target, ast.Name)
        and (
            (target.id in DEF7 and DEF7[target.id] != name)
            or (target.id == "POLL_S" and name.startswith("agent/"))
            or target.id in REMOVED
        )
    }
    assert not defined, sorted(defined)


#: DEF8's (ADR 0136): the Planner's defaults in ``models/planner.py`` and the alerts' and news'
#: in ``models/settings.py``, each defined there only; the alert service's old names are gone.
PLANNER_NAMES = (
    "WORLDS RETIRE_WORLDS WORLDS_MIN WORLDS_MAX STUDY_WORLDS_MAX WORLDS_SEED BLOCK_MONTHS "
    "BLOCK_MAX INFLATION_MODE INFLATION_MEAN_PCT GAINS_TAX_PCT DIVIDEND_TAX_PCT "
    "BETTERMENT_TAX_PCT PROVIDENT RETIREMENT_AGE EARLY_STUDY_TAX_PCT BACKGROUND_FROM_WORLDS"
)
ALERT_NAMES = (
    "ALERT_POLL_S ALERT_INDICATOR_S ALERT_COOLDOWN_S ALERT_LOG_SIZE ALERT_EXPIRED_DAYS "
    "ALERT_SCREEN_POLL_S EARNINGS_SHOWN NEWS_BARS"
)
DEF8 = {
    **dict.fromkeys(PLANNER_NAMES.split(), "models/planner.py"),
    **dict.fromkeys(ALERT_NAMES.split(), "models/settings.py"),
}
ALERTS_REMOVED = {"POLL_S", "INDICATOR_S", "COOLDOWN_S", "LOG_SIZE", "EXPIRED_DAYS"}
#: The request fields Settings > Planner fills: no number of their own (null means Settings').
FROM_SETTINGS = {"runs", "seed", "block_months", "mean_pct", "sd_pct", "persistence"}


def test_no_copy_of_a_planner_or_alert_default_is_left() -> None:
    defined = {
        f"{name}: {target.id}"
        for name, tree in _modules()
        for node in tree.body
        if isinstance(node, ast.Assign | ast.AnnAssign)
        for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
        if isinstance(target, ast.Name)
        and (
            (target.id in DEF8 and DEF8[target.id] != name)
            or (target.id in ALERTS_REMOVED and name == "data/alerts.py")
        )
    }
    assert not defined, sorted(defined)


def _number_default(node: ast.AnnAssign) -> bool:
    value = node.value
    if isinstance(value, ast.Call):
        value = next((k.value for k in value.keywords if k.arg == "default"), None)
    return isinstance(value, ast.Constant) and isinstance(value.value, int | float)


def test_the_planner_requests_take_their_worlds_and_inflation_from_settings() -> None:
    planner = {"planner.py", "simulate.py", "withdraw_study.py", "withdraw_retire.py"}
    fixed = {
        f"{name}: {cls.name}.{node.target.id}"
        for name, tree in _modules()
        if name.removeprefix("api/") in planner
        for cls in tree.body
        if isinstance(cls, ast.ClassDef)
        for node in cls.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id in FROM_SETTINGS
        and _number_default(node)
    }
    assert not fixed, sorted(fixed)


#: DEF9's (ADR 0137): the Equity defaults in ``models/equity.py`` (the sweep's metric beside its
#: type in ``models/layouts.py``), each defined there only; the old names are gone.
EQUITY_NAMES = (
    "GROWTH_PCT INSURANCE INDEX_SYMBOL SALARY_MAX START_YEARS_BACK START_MONTH CONTRIBUTION_PCT "
    "DISCOUNT_PCT OFFERING_MONTHS LIMIT LEFTOVER TRACK PERIOD_START SALE HOLD_YEARS GRANT "
    "GRANT_IN GRANTS VEST_YEARS CLIFF_MONTHS VEST_EVERY WORLDS_MODE WORLDS_METHOD WORLDS_YEARS "
    "STOCK_MEAN_PCT STOCK_SD_PCT ASSUMED_CPI_PCT COMPARE_AMOUNT COMPARE_UNIT COMPARE_NET "
    "SWEEP_MONTHS_BACK SWEEP_STEP CONCENTRATION_PCT VALUES OPEN_VIEW Leftover Track PeriodStart "
    "Sale GrantIn VestEvery WorldsMode WorldsMethod CompareUnit Values OpenView"
)
DEF9 = {
    **dict.fromkeys(EQUITY_NAMES.split(), "models/equity.py"),
    "SWEEP_METRIC": "models/layouts.py",
}
EQUITY_REMOVED = {"ASSUMED_INFLATION", "DEFAULT_MONTHS_BACK"}
#: The classes that hold an Equity default, and the fields of section 17 in them: each takes its
#: default from a constant, never a literal (the copies DEF9 found in ``layouts.py``).
EQUITY_CLASSES = {
    "api/equity_plan.py": {"EsppPlanIn", "RsuPlanIn", "EquityPlanRequest"},
    "api/equity_worlds.py": {"EquityWorldsRequest"},
    "api/equity_compare.py": {"EquityTermsRequest"},
    "api/income_tax.py": {"IncomeTaxRequest"},
    "models/layouts.py": {"EquityCompareSettings", "EquitySweepSettings", "SweepAxisSettings"},
    "models/settings.py": {
        "EsppDefaults", "RsuDefaults", "WorldsDefaults", "CompareDefaults", "SweepDefaults",
        "Equity",
    },
    "planner/equity_lots.py": {"EsppPlan", "RsuPlan"},
    "planner/equity_compare.py": {"Terms"},
}  # fmt: skip
FIELD_NAMES = (
    "contribution contribution_pct discount discount_pct lookback_months offering_months limit "
    "leftover track period_start sale hold_years grant grant_in grants vest_years cliff_months "
    "vest_every growth_pct points insurance index_symbol start_years_back start_month mode method "
    "runs seed block_months years mean_pct sd_pct assumed_cpi_pct capital_rate marginal_rate "
    "capital_rate_pct marginal_rate_pct start amount unit net months_back step holding_months "
    "metric concentration_pct values open_view"
)
EQUITY_FIELDS = set(FIELD_NAMES.split())
#: The axis's own unit (trading days, calendar days, months) is not a default of section 17.
NOT_EQUITY = {("SweepAxisSettings", "unit")}


def test_no_copy_of_an_equity_default_is_left() -> None:
    defined = {
        f"{name}: {target.id}"
        for name, tree in _modules()
        for node in tree.body
        if isinstance(node, ast.Assign | ast.AnnAssign)
        for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
        if isinstance(target, ast.Name)
        and ((target.id in DEF9 and DEF9[target.id] != name) or target.id in EQUITY_REMOVED)
    }
    assert not defined, sorted(defined)


def _literal_default(node: ast.AnnAssign) -> bool:
    value = node.value
    if isinstance(value, ast.Call):
        value = next((k.value for k in value.keywords if k.arg == "default"), None)
    return isinstance(value, ast.Constant) and value.value is not None


def test_the_equity_defaults_come_from_their_constants() -> None:
    copied = {
        f"{name}: {cls.name}.{node.target.id}"
        for name, tree in _modules()
        if name in EQUITY_CLASSES
        for cls in tree.body
        if isinstance(cls, ast.ClassDef) and cls.name in EQUITY_CLASSES[name]
        for node in cls.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id in EQUITY_FIELDS
        and (cls.name, node.target.id) not in NOT_EQUITY
        and _literal_default(node)
    }
    assert not copied, sorted(copied)
    # Every class named is still there (a rename would leave the test checking nothing).
    found = {
        (name, cls.name)
        for name, tree in _modules()
        for cls in tree.body
        if isinstance(cls, ast.ClassDef)
    }
    assert {(n, c) for n, cs in EQUITY_CLASSES.items() for c in cs} <= found


# --- The metrics ---------------------------------------------------------------------------------


def _run(returns: np.ndarray, calc: Calc = DEFAULT_CALC, per_year: float = 252.0):  # noqa: ANN202
    equity = 100.0 * np.cumprod(1 + returns)
    in_market = np.ones(len(equity), dtype=bool)
    return compute(equity, [], in_market, len(equity) / per_year, per_year, 100.0, calc)


RETURNS = st.lists(
    st.floats(-0.2, 0.2, allow_nan=False, allow_subnormal=False), min_size=3, max_size=300
).map(np.array)


@settings(max_examples=60, deadline=None)
@given(RETURNS)
@example(np.array([0.0, 0.0, 0.0]))
@example(np.array([0.01, 0.01, 0.01]))
def test_the_population_sigma_is_never_above_the_sample_one(r: np.ndarray) -> None:
    sample = _run(r)
    population = _run(r, Calc(sigma="population"))
    assert population.volatility is not None
    assert sample.volatility is not None
    assert population.volatility <= sample.volatility + 1e-15
    assert population.cagr == sample.cagr
    assert population.max_drawdown == sample.max_drawdown


@settings(max_examples=60, deadline=None)
@given(RETURNS)
@example(np.array([0.0, 0.0, 0.0]))
def test_a_zero_risk_free_rate_is_today_s_sharpe(r: np.ndarray) -> None:
    assert _run(r, Calc(risk_free_pct=0)) == _run(r)


@settings(max_examples=60, deadline=None)
@given(RETURNS, st.floats(0.5, 20))
def test_a_risk_free_rate_takes_off_the_sharpe(r: np.ndarray, rf: float) -> None:
    plain, less = _run(r), _run(r, Calc(risk_free_pct=rf))
    assert less.volatility == plain.volatility
    if plain.sharpe is not None and less.sharpe is not None:
        assert less.sharpe < plain.sharpe


DAY = 86_400


@pytest.mark.parametrize(
    ("step", "crypto", "bars"),
    [
        (DAY, False, 252.0),
        (DAY, True, 365.0),
        (7 * DAY, False, 252 / 5),
        (7 * DAY, True, 365 / 7),
        (30 * DAY, False, 12.0),
        (30 * DAY, True, 12.0),
        (300, False, 252 * 78),  # 5m bars with no sessions: a 6.5-hour day
        (300, True, 365 * 288),  # a coin's 24 hours
    ],
)
def test_252_trading_days_a_year(step: int, crypto: bool, bars: float) -> None:
    frame = cast(BarFrame, SimpleNamespace(time=np.arange(100) * step, session=None))
    got = metric_bars(Calc(annualisation="trading_252"), 999.0, frame, 0, crypto)
    assert got == pytest.approx(bars, rel=1e-12)


def test_252_trading_days_of_intraday_bars() -> None:
    """Five sessions of 78 five-minute bars: 78 bars a trading day."""
    session = np.repeat(np.arange(5), 78)
    frame = cast(BarFrame, _Frame(np.arange(390) * 300, session))
    got = metric_bars(Calc(annualisation="trading_252"), 999.0, frame, 0, False)
    assert got == pytest.approx(252 * 78, rel=1e-12)


def test_the_measured_and_the_365_day_years() -> None:
    frame = cast(BarFrame, SimpleNamespace(time=np.arange(10), session=None))
    assert metric_bars(DEFAULT_CALC, 251.7, frame, 0, False) == 251.7
    days365 = metric_bars(Calc(annualisation="calendar_365"), 251.7, frame, 0, False)
    assert days365 == pytest.approx(251.7 * 365 / 365.25, rel=1e-15)


class _Frame:
    def __init__(self, time: np.ndarray, session: np.ndarray) -> None:
        self.time, self.session = time, session

    def __len__(self) -> int:
        return len(self.time)


# --- The resamples and the holdout ---------------------------------------------------------------


def test_the_same_seed_gives_the_same_draws() -> None:
    r = np.random.default_rng(2).normal(0.001, 0.02, 120)
    assert bootstrap_trades(r, 3.0, 200, 5) == bootstrap_trades(r, 3.0, 200, 5)
    assert bootstrap_trades(r, 3.0, 200, 5) != bootstrap_trades(r, 3.0, 200, 6)
    assert bootstrap_bars(r, 3.0, 5, 200, 5) == bootstrap_bars(r, 3.0, 5, 200, 5)
    assert bootstrap_trades(r, 3.0) == bootstrap_trades(r, 3.0, 1_000, 0)


@settings(max_examples=80, deadline=None)
@given(st.integers(60, 2_000), st.integers(1, 5), st.integers(0, 20), st.integers(10, 50))
@example(60, 1, 0, 50)
@example(60, 5, 20, 10)
def test_the_holdout_splits_whole_days_with_no_overlap(
    n: int, per_day: int, start: int, pct: int
) -> None:
    days = np.arange(n) // per_day
    try:
        cut = split(days, start, pct)
    except TooFewBarsError:
        return  # too short a history to hold anything out: said, not split
    inside, outside = set(days[start:cut].tolist()), set(days[cut:].tolist())
    assert inside
    assert outside
    assert not inside & outside
    assert max(inside) < min(outside)
