"""The scanner's five daily rules (DT6, ``app/setups``): hand vectors, the golden scalar loops on
every bar of several data sets, and the files as the loader runs them (the same signal)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from app.analysis.synthetic import Scenario, synthetic_bars
from app.backtest.python_loader import PythonStrategies, python_signals
from app.backtest.signals import IndicatorSource
from app.indicators.catalog import get_spec
from app.models.bars import BarFrame, Interval
from app.setups import (
    daily_bull_flag,
    daily_close_high,
    daily_oversold_bounce,
    daily_reclaim_mean,
    daily_rsi_oversold,
)
from tests.golden.daily_rules_model import (
    golden_bounce,
    golden_bull_flag,
    golden_close_high,
    golden_reclaim,
    golden_rsi_under,
)

NAN = math.nan
DATA = [
    (s, seed) for s in (Scenario.RANDOM_WALK, Scenario.REVERSAL, Scenario.SHOCK) for seed in (1, 7)
]


def _frame(scenario: Scenario, seed: int) -> BarFrame:
    return synthetic_bars(scenario, seed, 600)


def _rsi(frame: BarFrame, n: int) -> np.ndarray:
    return get_spec("rsi").run(frame, {"length": n})["rsi"]


def _sma(frame: BarFrame, n: int) -> np.ndarray:
    return get_spec("sma").run(frame, {"length": n})["ma"]


# --- hand vectors ---------------------------------------------------------------------------------


def test_close_high_by_hand() -> None:
    c = np.array([1, 2, 3, 2, 3, 4, NAN, 5.0])
    # n=2: t=2 3>max(2,1); t=3 2>3 no; t=4 3>max(2,3) no (equal); t=5 yes; NaN never; t=7 NaN before
    assert daily_close_high.rule(c, 2).tolist() == [
        False,
        False,
        True,
        False,
        False,
        True,
        False,
        False,
    ]


def test_bull_flag_by_hand() -> None:
    # pole 2, flag 2: c[t-4] -> c[t-2] up > 10 %, c[t-2], c[t-1] inside 5 %, c[t] above both.
    c = np.array([10.0, 10.5, 11.2, 11.3, 11.4, 11.0])
    got = daily_bull_flag.rule(c, pole=2, flag=2, rise_pct=10, range_pct=5).tolist()
    # t=4: 11.2/10 - 1 = 12 % > 10; flag (11.3, 11.2) inside 5 %; 11.4 > 11.3: matched.
    # t=5: 11.3/10.5 - 1 = 7.6 %: no.
    assert got == [False, False, False, False, True, False]
    # A close equal to the flag's top is not above it.
    assert not daily_bull_flag.rule(np.array([10, 10.5, 11.2, 11.3, 11.3]), 2, 2, 10, 5)[-1]


def test_reclaim_rsi_and_bounce_by_hand() -> None:
    c, m = np.array([5, 4, 6, 6, 7.0]), np.array([NAN, 5, 5, 6, 6.0])
    assert daily_reclaim_mean.rule(c, m).tolist() == [False, False, True, False, False]
    rsi = np.array([NAN, 25, 30, 29.9, 40])
    assert daily_rsi_oversold.rule(rsi, 30).tolist() == [False, True, False, True, False]
    c2 = np.array([10, 9, 9.5, 9.5, 10.0])
    # t=2: rsi[1] 25 < 30 and up; t=3: rsi[2]=30 not under; t=4: rsi[3] < 30 and up
    assert daily_oversold_bounce.rule(c2, rsi, 30).tolist() == [False, False, True, False, True]


# --- golden ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(("scenario", "seed"), DATA)
def test_rules_match_their_golden_loops(scenario: Scenario, seed: int) -> None:
    f = _frame(scenario, seed)
    c = f.close
    np.testing.assert_array_equal(daily_close_high.rule(c, 20), golden_close_high(c.tolist(), 20))
    for pole, flag, rise, width in ((10, 5, 10, 5), (3, 2, 1, 3), (20, 8, 5, 10)):
        np.testing.assert_array_equal(
            daily_bull_flag.rule(c, pole, flag, rise, width),
            golden_bull_flag(c.tolist(), pole, flag, rise, width),
        )
    m = _sma(f, 20)
    np.testing.assert_array_equal(
        daily_reclaim_mean.rule(c, m), golden_reclaim(c.tolist(), m.tolist())
    )
    for line in (30.0, 45.0):
        r = _rsi(f, 14)
        np.testing.assert_array_equal(
            daily_rsi_oversold.rule(r, line), golden_rsi_under(r.tolist(), line)
        )
        np.testing.assert_array_equal(
            daily_oversold_bounce.rule(c, r, line), golden_bounce(c.tolist(), r.tolist(), line)
        )


@pytest.mark.parametrize(
    ("name", "params"),
    [
        ("daily_close_high", {"n": 20}),
        ("daily_bull_flag", {"pole": 3, "flag": 2, "rise_pct": 1.0, "range_pct": 3.0}),
        ("daily_reclaim_mean", {"n": 20}),
        ("daily_rsi_oversold", {"n": 14, "line": 45.0}),
        ("daily_oversold_bounce", {"n": 14, "line": 45.0}),
    ],
)
def test_the_loader_runs_the_built_in_files(name: str, params: dict[str, object]) -> None:
    """The file the screener, the backtester, the agents and DT1 read gives the golden signal
    (``python_signals`` also re-runs it on prefixes: no lookahead)."""
    files = PythonStrategies(Path("/nonexistent"))
    assert files.is_builtin(name)
    f = _frame(Scenario.REVERSAL, 7)
    sig = python_signals(files.load(name), params, IndicatorSource(f, Interval.D1, lambda _: f, ()))
    c = f.close.tolist()
    want = {
        "daily_close_high": lambda: golden_close_high(c, 20),
        "daily_bull_flag": lambda: golden_bull_flag(c, 3, 2, 1.0, 3.0),
        "daily_reclaim_mean": lambda: golden_reclaim(c, _sma(f, 20).tolist()),
        "daily_rsi_oversold": lambda: golden_rsi_under(_rsi(f, 14).tolist(), 45.0),
        "daily_oversold_bounce": lambda: golden_bounce(c, _rsi(f, 14).tolist(), 45.0),
    }[name]()
    np.testing.assert_array_equal(sig.long_entry, want)
    assert sig.long_entry.any(), "the data set should match the rule at least once"
    assert not sig.long_exit.any()
    assert not sig.short_entry.any()
    assert not sig.short_exit.any()
