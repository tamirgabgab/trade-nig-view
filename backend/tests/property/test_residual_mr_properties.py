"""QB1 (ADR 0142): properties of the betas, the residual and the s-score (``app.analysis.beta``,
the ``residual_mr`` indicator): no lookahead, and what moves them and what does not."""

from __future__ import annotations

import dataclasses

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import beta
from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame
from tests.golden.beta_model import frame_of, planted

SPEC = CATALOG["residual_mr"]
_seeds = st.integers(0, 10_000)
_windows = st.integers(20, 80)
_slopes = st.floats(0.5, 0.97)


def _run(stock: BarFrame, market: BarFrame, sector: BarFrame, window: int) -> np.ndarray:
    params = {"benchmark": "XLK", "length": window, "min_half_life": 1.0, "max_half_life": 60.0}
    return SPEC.run(stock, params, peers={"SPY": market, "XLK": sector})["s"]


@settings(max_examples=25, deadline=None)
@given(_seeds, _windows, _slopes, st.lists(st.integers(0, 299), min_size=1, max_size=8))
def test_a_value_never_changes_when_later_bars_arrive(
    seed: int, window: int, b: float, cursors: list[int]
) -> None:
    """``check_no_lookahead`` with the benchmarks: every bar's s-score is the same on the bars
    up to it (the stock's and its benchmarks' cut at the same day)."""
    y, m, s = planted(300, seed, b)
    stock, market, sector = frame_of(y), frame_of(m), frame_of(s)
    full = _run(stock, market, sector, window)
    for k in cursors:
        cut = slice(0, k + 1)
        part = _run(stock.take(cut), market.take(cut), sector.take(cut), window)
        np.testing.assert_allclose(part[k], full[k], rtol=1e-12, atol=1e-12, equal_nan=True)
    # And benchmark bars after the stock's last change nothing.
    head = _run(stock.take(slice(0, 200)), market, sector, window)
    np.testing.assert_allclose(head, full[:200], rtol=1e-12, atol=1e-12, equal_nan=True)


@settings(max_examples=25, deadline=None)
@given(_seeds, _windows, st.floats(0.01, 1000), st.floats(-0.01, 0.01))
def test_price_level_and_a_steady_drift_change_nothing(
    seed: int, window: int, scale: float, drift: float
) -> None:
    """Log returns do not see the price level; a constant extra return a bar is the intercept."""
    y, m, s = planted(250, seed)
    base = beta.fit_closes(np.exp(y), np.exp(m), np.exp(s), window)
    moved = np.log(scale) + y + drift * np.arange(len(y))
    other = beta.fit_closes(np.exp(moved), np.exp(m), np.exp(s), window)
    for name in ("beta_m", "beta_s", "resid", "s"):
        np.testing.assert_allclose(
            getattr(other, name), getattr(base, name), rtol=1e-6, atol=1e-9, equal_nan=True
        )


@settings(max_examples=25, deadline=None)
@given(_seeds, _windows, st.floats(-2, 2), st.floats(-2, 2))
def test_more_of_a_benchmark_moves_its_beta_by_that_much_and_nothing_else(
    seed: int, window: int, km: float, ks: float
) -> None:
    """Adding km of the market's return and ks of the sector's beyond the market to the stock's:
    the market beta rises by km + ks * gamma (the sector's market part), the sector beta by ks,
    the residual and the s-score stay."""
    y, m, s = planted(250, seed)
    ry, rm, rs = (beta.log_returns(np.exp(v)) for v in (y, m, s))
    base = beta.rolling_fit(ry, rm, rs, window)
    other = beta.rolling_fit(ry + km * rm + ks * rs, rm, rs, window)
    gamma = beta.rolling_fit(rs, rm, rs + 1e-3 * ry, window).beta_m  # the sector's market beta
    np.testing.assert_allclose(other.beta_s, base.beta_s + ks, rtol=1e-6, atol=1e-8)
    np.testing.assert_allclose(other.beta_m, base.beta_m + km + ks * gamma, rtol=1e-6, atol=1e-8)
    np.testing.assert_allclose(other.resid, base.resid, rtol=1e-6, atol=1e-10, equal_nan=True)


@settings(max_examples=25, deadline=None)
@given(_seeds, _windows)
def test_the_values_stay_in_their_ranges(seed: int, window: int) -> None:
    y, m, s = planted(250, seed)
    fit = beta.fit_closes(np.exp(y), np.exp(m), np.exp(s), window)
    r2, hl = fit.r2[np.isfinite(fit.r2)], fit.half_life[np.isfinite(fit.s)]
    assert np.all((r2 >= -1e-12) & (r2 <= 1 + 1e-12))
    assert np.all((hl >= beta.HALF_LIFE[0]) & (hl <= beta.HALF_LIFE[1]))
    assert np.all(np.isfinite(fit.s) <= np.isfinite(fit.beta_m))  # a score needs a fit
    assert np.all(fit.resid_vol[np.isfinite(fit.resid_vol)] >= 0)


@settings(max_examples=25, deadline=None)
@given(_seeds, _windows, _slopes, st.lists(st.integers(1, 299), min_size=1, max_size=6))
def test_every_fit_field_on_a_prefix_is_the_full_run_s(
    seed: int, window: int, b: float, cuts: list[int]
) -> None:
    """QB9's review: no lookahead in every field of ``beta.Fit`` (the betas, R², the residual,
    its volatility, the AR(1) slope, the half-life and the s-score), not only the s-score: the
    fit of the closes up to a cut (some cuts inside the first window) is the full run's up to
    it, NaN where it is NaN."""
    y, m, s = planted(300, seed, b)
    stock, market, sector = np.exp(y), np.exp(m), np.exp(s)
    full = beta.fit_closes(stock, market, sector, window)
    for cut in cuts:
        head = slice(0, cut + 1)
        part = beta.fit_closes(stock[head], market[head], sector[head], window)
        for field in dataclasses.fields(beta.Fit):
            np.testing.assert_allclose(
                getattr(part, field.name),
                getattr(full, field.name)[: cut + 1],
                rtol=1e-12,
                atol=1e-12,
                equal_nan=True,
                err_msg=f"{field.name} up to bar {cut} changed when later bars were added",
            )
