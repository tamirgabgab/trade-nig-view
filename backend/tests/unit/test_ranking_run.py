"""QB8's run (ADR 0155), its parts by hand: the board's correlation limit (Ledoit-Wolf, QB2a), the
point-in-time membership mask, and a timing bound on a full panel's tests."""

from __future__ import annotations

import time
from datetime import date

import numpy as np
import pytest
from pydantic import ValidationError

from app.analysis import ranking as rk
from app.api.ranking_run import (
    EPOCH,
    FeatureTest,
    _correlation,  # pyright: ignore[reportPrivateUsage]
    _held,  # pyright: ignore[reportPrivateUsage]
    feature_why,
    round_trip,
)
from app.api.ranking_run import tests_stage as run_tests
from app.data.research import Member, Stay
from app.models.settings import Quant
from app.models.symbols import SymbolInfo
from tests.conftest import Budget


def _closes(returns: np.ndarray) -> np.ndarray:
    return 100 * np.exp(np.vstack([np.zeros(returns.shape[1]), np.cumsum(returns, axis=0)]))


def test_two_columns_keep_their_sample_correlation() -> None:
    """By hand: with two stocks the constant-correlation target is their own correlation, so
    Ledoit-Wolf's shrinkage leaves it as it is."""
    rng = np.random.default_rng(1)
    r = rng.normal(0, 0.01, size=(120, 2))
    r[:, 1] = 0.6 * r[:, 0] + 0.8 * r[:, 1]
    rho, ok = _correlation(_closes(r), 100)
    assert ok.all()
    want = float(np.asarray(np.corrcoef(r[-100:].T), dtype=np.float64)[0, 1])
    assert rho[0, 1] == pytest.approx(want, rel=1e-12)
    assert rho[0, 0] == pytest.approx(1.0)


def test_the_limit_skips_the_twin_and_keeps_the_rest() -> None:
    """A and its near twin B, then C and D unrelated: in the board's order A, B, C, D the limit of
    0.7 takes A, skips B (correlated with A), then takes C and D; at most 2 stops at C."""
    rng = np.random.default_rng(2)
    a, c, d = rng.normal(0, 0.01, size=(3, 300))
    b = a + rng.normal(0, 0.001, size=300)
    rho, _ = _correlation(_closes(np.column_stack([a, b, c, d])), 252)
    assert rho[0, 1] > 0.95
    assert abs(rho[0, 2]) < 0.3
    assert abs(rho[2, 3]) < 0.3
    assert rk.pick([0, 1, 2, 3], rho, 0.7, 10) == [0, 2, 3]
    assert rk.pick([0, 1, 2, 3], rho, 0.7, 2) == [0, 2]
    assert rk.pick([1, 0, 2, 3], rho, 0.7, 10) == [1, 2, 3]  # the order decides which twin


def test_a_missing_day_drops_from_every_column() -> None:
    closes = _closes(np.random.default_rng(3).normal(0, 0.01, size=(40, 3)))
    closes[10, 1] = np.nan  # two returns of column 1 are missing: those days drop
    full, ok = _correlation(closes, 39)
    assert np.isfinite(full).all()
    assert ok.all()
    short, ok = _correlation(closes[:20], 19)  # under 20 common days: not measured
    assert np.isnan(short).all()
    assert not ok.any()


def test_a_gappy_column_is_dropped_alone() -> None:
    """One stock missing half the window leaves the others measured, itself not."""
    closes = _closes(np.random.default_rng(4).normal(0, 0.01, size=(60, 3)))
    closes[5:50, 1] = np.nan  # 13 returns of column 1 left: under 20
    rho, ok = _correlation(closes, 59)
    assert ok.tolist() == [True, False, True]
    assert np.isfinite(rho[np.ix_([0, 2], [0, 2])]).all()
    assert np.isnan(rho[1]).all()


def test_membership_is_point_in_time() -> None:
    """A member counts only on its stays' days, both ends included."""
    days = np.array([date(2020, 1, d).toordinal() - EPOCH for d in range(1, 11)])
    info = SymbolInfo(symbol="X", display="X", name="X", type="stock", group="g", exchange="NYSE")
    stays = (Stay(date(2020, 1, 2), date(2020, 1, 3)), Stay(date(2020, 1, 8), None))
    held = _held(days, Member(info, stays))
    assert held.tolist() == [False, True, True, False, False, False, False, True, True, True]


def test_a_full_panels_tests_within_the_bound(budget: Budget) -> None:
    """Timing: ten years (2520 days) of 500 stocks, one feature at four horizons, in under 30 s
    (about 3 s here; a Windows runner is slower). The run has four features."""
    rng = np.random.default_rng(4)
    close = np.exp(np.cumsum(rng.normal(0, 0.02, size=(2520, 500)), axis=0))
    f = rng.normal(size=close.shape)
    started = time.perf_counter()
    out = run_tests(f, close, [1, 5, 10, 21], np.full(500, 0.002), 5, 30, 1.0)
    budget(time.perf_counter() - started, 30)
    assert [x.h for x in out] == [1, 5, 10, 21]
    assert all(x.inference.days > 2000 for x in out)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"ranking_horizon": 21, "ranking_horizons": [1, 5]}, "one of ranking_horizons"),
        ({"ranking_horizons": [10, 10]}, "must not repeat"),
        ({"ranking_pool": 5, "ranking_candidates": 10}, "not be under ranking_candidates"),
    ],
)
def test_the_settings_refuse_a_board_that_cannot_be(
    change: dict[str, object], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        Quant.model_validate({**Quant().model_dump(), **change})


def _test_row(ic: float | None, p: float | None, days: int) -> FeatureTest:
    return FeatureTest(
        feature="momentum",
        h=10,
        ic=ic,
        t=None,
        p=p,
        q=None,
        passed=False,
        days=days,
        lags=9,
        stocks=40,
        gross=[],
        net=[],
        sharpe=None,
    )


def test_a_feature_with_no_p_names_why_it_was_not_tested() -> None:
    """QB9's review (QB-2): an IC with days but no p (one day, or no spread) was put down to too
    few stocks a day; it now says which."""
    assert feature_why(_test_row(None, None, 0), 1.0, 30) == (
        "alone: not tested, under 30 stocks a day"
    )
    assert feature_why(_test_row(0.02, None, 1), 1.0, 30) == (
        "alone: not tested, too few IC days or no spread"
    )
    assert feature_why(_test_row(0.02, 0.5, 50), 1.0, 30).startswith("alone: q 1.000")


def test_a_stock_with_a_measured_spread_pays_it_and_the_rest_the_flat_cost() -> None:
    """QB-D2: half the median quoted spread a side, so the whole spread a round trip; a stock
    never sampled pays Cost a side twice."""
    measured = (np.array([1, 2, 3]), np.array([4.0, 6.0, 30.0]))
    assert round_trip(measured, 0.002) == pytest.approx(6.0 / 1e4)
    assert round_trip((np.zeros(0, dtype=np.int64), np.zeros(0)), 0.002) == 0.002
