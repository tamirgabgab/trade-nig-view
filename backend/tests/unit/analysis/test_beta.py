"""QB1 (ADR 0142): hand vectors of ``app.analysis.beta``, its edge cases and its timing."""

from __future__ import annotations

import math
import sys
import time
from fractions import Fraction
from itertools import accumulate
from pathlib import Path

import numpy as np
import pytest

from app.analysis import beta
from app.data.universe import Universe
from app.indicators.catalog import CATALOG
from app.indicators.registry import ParamValue
from app.indicators.residual_mr import SECTOR_ETFS, benchmark_of, for_symbol
from app.models.symbols import SymbolInfo
from tests.conftest import Budget
from tests.golden.beta_model import frame_of, planted

# Centred and orthogonal to each other: the residual of y = drift + 1.5 m + 0.5 s + e is e,
# exactly, when e is orthogonal to the ones, m and s.
M4 = np.array([1.0, -1.0, 1.0, -1.0]) * 0.01
S4 = np.array([1.0, 1.0, -1.0, -1.0]) * 0.01
E4 = np.array([1.0, -1.0, -1.0, 1.0]) * 0.002


def test_hand_vector_betas_r2_and_the_residual() -> None:
    y = 0.001 + 1.5 * M4 + 0.5 * S4 + E4
    fit = beta.rolling_fit(y, M4, S4, window=4)
    assert fit.beta_m[3] == pytest.approx(1.5, rel=1e-12)
    assert fit.beta_s[3] == pytest.approx(0.5, rel=1e-12)
    assert fit.resid[3] == pytest.approx(0.002, rel=1e-9)
    # sum(y~^2) = 1.5^2 4e-4 + 0.5^2 4e-4 + 1.6e-5 = 1.016e-3; sum(e^2) = 1.6e-5
    assert fit.r2[3] == pytest.approx(1 - 1.6e-5 / 1.016e-3, rel=1e-12)
    assert fit.resid_vol[3] == pytest.approx(0.002, rel=1e-12)  # sqrt(1.6e-5 / 4)
    # X = (.002, 0, -.002, 0): the pairs give b = 0 (to rounding), a half-life of about 0 bars,
    # under the band: no s-score
    assert fit.b[3] == pytest.approx(0.0, abs=1e-12)
    assert not fit.half_life[3] >= 1
    assert math.isnan(fit.s[3])
    assert np.isnan(fit.s[:3]).all()
    assert np.isnan(fit.beta_m[:3]).all()


def test_the_market_beta_is_the_whole_one_the_sector_beta_beyond_it() -> None:
    """The ETF moving with the market: the stock's market beta takes the ETF's market part."""
    s = 0.8 * M4 + S4  # the sector: 0.8 of the market plus its own
    y = 0.5 * M4 + 1.0 * s + E4  # = 1.3 m + 1.0 own
    fit = beta.rolling_fit(y, M4, s, window=4)
    assert fit.beta_m[3] == pytest.approx(1.3, rel=1e-12)
    assert fit.beta_s[3] == pytest.approx(1.0, rel=1e-12)
    assert fit.resid[3] == pytest.approx(0.002, rel=1e-9)


def _ar1(x: list[Fraction]) -> tuple[Fraction, Fraction, Fraction]:
    """(a, b, Var(zeta)) of X_{j+1} = a + b X_j, exactly."""
    prev, nxt = x[:-1], x[1:]
    k = len(prev)
    mp, mn = sum(prev, Fraction(0)) / k, sum(nxt, Fraction(0)) / k
    b = sum(((p - mp) * (q - mn) for p, q in zip(prev, nxt, strict=True)), Fraction(0)) / sum(
        ((p - mp) ** 2 for p in prev), Fraction(0)
    )
    a = mn - b * mp
    var = sum(((q - a - b * p) ** 2 for p, q in zip(prev, nxt, strict=True)), Fraction(0)) / k
    return a, b, var


def test_hand_vector_s_score_against_exact_arithmetic() -> None:
    """A residual set orthogonal to the regressors (so it is the fit's own), its AR(1) and the
    s-score worked out in exact fractions."""
    rng = np.random.default_rng(7)
    w = 12
    m, s = rng.normal(0, 0.01, w), rng.normal(0, 0.01, w)
    basis = np.column_stack([np.ones(w), m, s])
    raw = np.array([3, 4, 5, 4, 2, 1, -1, -2, -3, -2, -1, 0], dtype=np.float64) * 1e-3
    e = np.diff(np.concatenate(([0.0], raw)))
    e -= basis @ np.linalg.lstsq(basis, e, rcond=None)[0]  # orthogonal to 1, m, s
    y = 0.0005 + 1.2 * m + 0.3 * s + e
    fit = beta.rolling_fit(y, m, s, window=w, half_life=(0.1, 100.0))
    x = list(accumulate(Fraction(float(v)) for v in e))
    a, b, var = _ar1(x)
    assert fit.b[-1] == pytest.approx(float(b), rel=1e-9)
    assert 0 < b < 1
    half = -math.log(2) / math.log(float(b))
    assert fit.half_life[-1] == pytest.approx(half, rel=1e-9)
    sigma = math.sqrt(float(var) / (1 - float(b) ** 2))
    assert fit.s[-1] == pytest.approx(float(x[-1] - a / (1 - b)) / sigma, rel=1e-9)
    assert beta.kappa(float(fit.b[-1])) == pytest.approx(-math.log(float(b)) * 252, rel=1e-9)


def test_a_stock_that_is_its_benchmark_has_no_residual_to_score() -> None:
    _, m, s = planted(200, 2)
    rm, rs = beta.log_returns(np.exp(m)), beta.log_returns(np.exp(s))
    fit = beta.rolling_fit(2 * rm, rm, rs, 30)
    assert np.nanmax(np.abs(fit.beta_m - 2)) < 1e-9
    assert np.nanmax(np.abs(fit.beta_s)) < 1e-9
    assert np.isnan(fit.s).all()  # no residual: no AR(1), no s-score


def test_a_sector_etf_that_is_the_market_gives_nothing() -> None:
    y, m, _ = planted(200, 3)
    ry, rm = beta.log_returns(np.exp(y)), beta.log_returns(np.exp(m))
    fit = beta.rolling_fit(ry, rm, rm.copy(), 30)
    for name in ("beta_m", "beta_s", "r2", "s"):
        assert np.isnan(getattr(fit, name)).all(), name


def test_too_short_a_history_is_all_nan() -> None:
    fit = beta.rolling_fit(np.zeros(10), np.zeros(10), np.zeros(10), 60)
    assert all(np.isnan(getattr(fit, f)).all() for f in ("beta_m", "s", "half_life"))
    assert len(fit.s) == 10


def test_align_never_fills_a_missing_bar() -> None:
    got = beta.align(np.array([1, 2, 3, 4, 5]), np.array([2, 4, 6]), np.array([20.0, 40.0, 60.0]))
    np.testing.assert_array_equal(got, [np.nan, 20.0, np.nan, 40.0, np.nan])
    assert np.isnan(beta.align(np.array([1, 2]), np.array([], np.int64), np.array([]))).all()


def test_log_returns_blank_a_missing_or_non_positive_close() -> None:
    r = beta.log_returns(np.array([100.0, 110.0, np.nan, 121.0, 0.0, 5.0]))
    assert math.isnan(r[0])
    assert r[1] == pytest.approx(math.log(1.1))
    assert np.isnan(r[2:]).all()


def _stock(sector: str | None, kind: str = "stock", currency: str = "USD") -> SymbolInfo:
    return SymbolInfo.model_validate(
        {
            "symbol": "X",
            "display": "X",
            "name": "X",
            "type": kind,
            "group": "Stocks",
            "exchange": "NYSE",
            "currency": currency,
            "sector": sector,
        }
    )


def test_auto_takes_a_us_stocks_sector_etf_only() -> None:
    assert benchmark_of(_stock("Health Care")) == "XLV"
    assert benchmark_of(_stock("Health Care", kind="etf")) is None
    assert benchmark_of(_stock("Health Care", currency="ILS")) is None
    assert benchmark_of(_stock(None)) is None
    params: dict[str, ParamValue] = {"benchmark": "auto", "length": 60}
    assert for_symbol(params, _stock("Energy"))["benchmark"] == "XLE"
    assert for_symbol(params, _stock(None))["benchmark"] == "auto"
    assert for_symbol({**params, "benchmark": "XLK"}, _stock("Energy"))["benchmark"] == "XLK"


def test_the_sector_etfs_are_the_universes() -> None:
    universe = Universe.load(Path(__file__).resolve().parents[3] / "config" / "universe.toml")
    held = {i.sector: i.symbol for i in universe.symbols if i.type == "etf" and i.sector}
    assert held == SECTOR_ETFS


def test_without_its_benchmarks_the_indicator_has_no_value() -> None:
    y, _, _ = planted(200, 4)
    spec = CATALOG["residual_mr"]
    assert np.isnan(spec.run(frame_of(y), {"benchmark": "XLK"})["s"]).all()
    assert np.isnan(spec.run(frame_of(y), {"benchmark": "XLK"}, peers={})["s"]).all()
    assert spec.peers(spec.defaults()) == ()  # auto with no symbol: nothing to load


def test_a_hundred_symbols_of_ten_years_in_under_a_second(budget: Budget) -> None:
    """The performance rule (QB_PLAN): the universe's betas and s-scores are a background-free
    computation; generous for CI's runner. The plan's bound is ubuntu's: Windows' runner took
    1.03 s inside the full suite, so it gets twice the time."""
    y, m, s = planted(2_500, 9)
    ry, rm, rs = (beta.log_returns(np.exp(v)) for v in (y, m, s))
    start = time.perf_counter()
    for k in range(100):
        beta.rolling_fit(ry + k * 1e-6, rm, rs)
    budget(time.perf_counter() - start, 1.0 if sys.platform == "linux" else 2.0)
