"""QB1 (ADR 0142): ``app.analysis.beta`` and the ``residual_mr`` indicator against the scalar-loop
golden model (``tests/golden/beta_model.py``) on every bar, ``rtol=1e-9, atol=1e-12``."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis import beta
from app.indicators.catalog import CATALOG
from tests.golden.beta_model import NAMES, frame_of, planted, rolling

RTOL, ATOL = 1e-9, 1e-12


def _returns(seed: int, n: int = 400) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    y, m, s = planted(n, seed)
    return beta.log_returns(np.exp(y)), beta.log_returns(np.exp(m)), beta.log_returns(np.exp(s))


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("window", [20, 60])
def test_every_output_matches_the_scalar_loop(seed: int, window: int) -> None:
    y, m, s = _returns(seed)
    fit = beta.rolling_fit(y, m, s, window, beta.HALF_LIFE)
    want = rolling(y, m, s, window, *beta.HALF_LIFE)
    for name in NAMES:
        np.testing.assert_allclose(
            getattr(fit, name), want[name], rtol=RTOL, atol=ATOL, equal_nan=True, err_msg=name
        )
    assert np.isfinite(fit.s).sum() > 50  # the planted residual reverts: many s-scores


def test_a_missing_return_blanks_every_window_that_holds_it() -> None:
    y, m, s = _returns(4)
    m[150] = np.nan  # the market has no bar that day
    fit = beta.rolling_fit(y, m, s, 60)
    want = rolling(y, m, s, 60, *beta.HALF_LIFE)
    for name in NAMES:
        np.testing.assert_allclose(
            getattr(fit, name), want[name], rtol=RTOL, atol=ATOL, equal_nan=True, err_msg=name
        )
    assert np.isnan(fit.beta_m[150:210]).all()
    assert np.isfinite(fit.beta_m[149])
    assert np.isfinite(fit.beta_m[210])


@pytest.mark.parametrize("band", [(2.0, 30.0), (1.0, 5.0), (10.0, 500.0)])
def test_the_band_only_decides_where_the_s_score_is(band: tuple[float, float]) -> None:
    y, m, s = _returns(5)
    fit = beta.rolling_fit(y, m, s, 60, band)
    want = rolling(y, m, s, 60, *band)
    np.testing.assert_allclose(fit.s, want["s"], rtol=RTOL, atol=ATOL, equal_nan=True)
    inside = (fit.half_life >= band[0]) & (fit.half_life <= band[1])
    assert np.array_equal(np.isfinite(fit.s), inside)


def test_the_indicator_is_the_fit_on_the_aligned_closes() -> None:
    y, m, s = planted(500, 6)
    stock, market, sector = frame_of(y), frame_of(m), frame_of(s)
    # The sector ETF lacks a day the stock has, and has one the stock does not.
    sector = sector.take(np.arange(len(sector)) != 300)
    params = {"benchmark": "XLK", "length": 40, "min_half_life": 1.5, "max_half_life": 40.0}
    got = CATALOG["residual_mr"].run(stock, params, peers={"SPY": market, "XLK": sector})["s"]
    aligned = np.exp(s)
    aligned[300] = np.nan
    fit = beta.rolling_fit(
        beta.log_returns(np.exp(y)),
        beta.log_returns(np.exp(m)),
        beta.log_returns(aligned),
        40,
        (1.5, 40.0),
    )
    want = rolling(fit_input := beta.log_returns(np.exp(y)), beta.log_returns(np.exp(m)),
                   beta.log_returns(aligned), 40, 1.5, 40.0)  # fmt: skip
    assert len(fit_input) == len(got)
    np.testing.assert_allclose(got, want["s"], rtol=RTOL, atol=ATOL, equal_nan=True)
    np.testing.assert_allclose(got, fit.s, rtol=0, atol=0, equal_nan=True)
    assert np.isnan(got[300:341]).all()  # the two returns beside the gap are missing
