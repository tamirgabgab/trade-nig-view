"""XY15 (ADR 0194): the real portfolio's VaR and ES against ``portfolio_risk`` on the same weights,
what is left out, and the warnings on both sides of their thresholds."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest

from app.analysis import covariance, portfolio_risk
from app.ledger import allocation as alloc
from app.ledger import performance as perf
from app.ledger import risk as rk
from app.models.settings import GuardRule

D0 = date(2025, 1, 1)
N = 300


def _series(seed: int, currency: perf.Currency = "ILS", start: int = 0) -> perf.Prices:
    rng = np.random.default_rng(seed)
    close = 100 * np.cumprod(1 + rng.normal(0, 0.01, N - start))
    days = np.array([(D0 + timedelta(days=k)).toordinal() for k in range(start, N)])
    return perf.Prices(days, close, close, currency)


def _pos(symbol: str, value: float, currency: perf.Currency = "ILS", sector: str = "Energy"):  # noqa: ANN202
    groups = alloc.groups_of(symbol, ("stock", sector), ((currency, 1.0),), "A")
    return alloc.Position(1, symbol, currency, value, groups, 1.0, value, tradable=True)


def _cash(value: float, currency: perf.Currency = "ILS"):  # noqa: ANN202
    groups = alloc.groups_of(alloc.CASH, None, ((currency, 1.0),), "A")
    return alloc.Position(1, None, currency, value, groups, tradable=True)


def test_the_var_is_portfolio_risks_on_the_same_weights() -> None:
    prices = {"A": _series(1), "B": _series(2), "US": _series(3, "USD")}
    fx = _series(4)
    lines = [_pos("A", 3000), _pos("B", 2000), _pos("US", 4000, "USD"), _cash(1000)]
    got = rk.risk(lines, prices.get, fx, 0.95, 252, "ledoit_wolf", 0.94)
    # The same by hand: the shekel returns, the weights of the whole (cash riskless).
    _, grid = covariance.grid(
        [p.days for p in (prices["A"], prices["B"], prices["US"], fx)],
        [p.adj for p in (prices["A"], prices["B"], prices["US"], fx)],
        "daily",
    )
    r = covariance.simple_returns(grid)[-252:]
    m = np.column_stack([r[:, 0], r[:, 1], (1 + r[:, 2]) * (1 + r[:, 3]) - 1])
    w = np.array([0.3, 0.2, 0.4])
    cov = covariance.estimate(m, "ledoit_wolf", 0.94).cov
    normal = portfolio_risk.normal(w, m.mean(axis=0), cov, 0.95)
    hist = portfolio_risk.historical(w, portfolio_risk.scenarios(m, 0.94), 0.95)
    assert got.var_normal == pytest.approx(normal.var, rel=1e-12)
    assert got.es_normal == pytest.approx(normal.es, rel=1e-12)
    assert got.var_historical == pytest.approx(hist.var, rel=1e-12)
    assert got.es_historical == pytest.approx(hist.es, rel=1e-12)
    assert sum(x.normal for x in got.lines) == pytest.approx(normal.var)
    assert got.covered == 10_000
    assert got.riskless == 1000
    assert got.periods == 252


def test_a_holding_with_no_bars_or_too_short_a_history_is_left_out_and_listed() -> None:
    prices = {"A": _series(1), "B": _series(2), "YOUNG": _series(5, start=N - 30)}
    lines = [_pos("A", 1000), _pos("B", 1000), _pos("NONE", 500), _pos("YOUNG", 500)]
    got = rk.risk(lines, prices.get, None, 0.95, 252, "sample", 0.94)
    assert {(n, r) for n, _, r in got.excluded} == {
        ("NONE", "No bars"),
        ("YOUNG", "History too short for the window"),
    }
    assert got.covered == 2000
    assert got.var_normal is not None


def test_a_dollar_holding_with_no_rate_is_left_out() -> None:
    got = rk.risk(
        [_pos("US", 1000, "USD")], {"US": _series(3, "USD")}.get, None, 0.95, 252, "sample", 0.94
    )
    assert got.excluded == [("US", 1000, "No dollar rate")]
    assert got.var_normal is None


def test_dollar_cash_moves_with_the_dollar_and_shekel_cash_does_not() -> None:
    fx = _series(4)
    none: dict[str, perf.Prices] = {}
    got = rk.risk([_cash(1000, "USD"), _cash(1000)], none.get, fx, 0.95, 252, "sample", 0.94)
    assert [x.name for x in got.lines] == [rk.USD_CASH]
    assert got.lines[0].weight == 0.5
    assert got.var_normal is not None
    assert got.var_normal > 0


def _checks(lines: list[alloc.Position], r: rk.PortfolioRisk) -> list[rk.Check]:
    return [rk.check(rule, w, T[rule]) for rule, w in rk.weights(lines, r).items()]


def _check(checks: list[rk.Check], rule: GuardRule) -> rk.Check:
    return next(c for c in checks if c.rule == rule)


T = {"holding": 0.20, "currency": 0.70, "sector": 0.40, "var_share": 0.30, "top5": 0.60}


@pytest.mark.parametrize(("big", "fired"), [(0.21, True), (0.20, False), (0.19, False)])
def test_the_holding_warning_on_both_sides_of_its_threshold(big: float, fired: bool) -> None:
    rest = (1 - big) / 5
    lines = [_pos("BIG", big * 1000, sector="S0")]
    lines += [_pos(f"S{k}", rest * 1000, sector=f"S{k}") for k in range(5)]
    c = _check(_checks(lines, rk.PortfolioRisk(0.95, 0, 0)), "holding")
    assert c.name == "BIG"
    assert c.value == pytest.approx(big)
    assert c.fired is fired


def test_the_currency_sector_and_top_five_warnings() -> None:
    lines = [_pos("US", 750, "USD", "Tech"), _pos("IL", 250, sector="Banks")]
    checks = _checks(lines, rk.PortfolioRisk(0.95, 0, 0))
    assert _check(checks, "currency").fired  # 75% in dollars
    assert (_check(checks, "sector").name, _check(checks, "sector").fired) == ("Tech", True)
    assert _check(checks, "top5").value == pytest.approx(1.0)
    calm = [_pos(f"S{k}", 100, "USD" if k < 6 else "ILS", f"Sec{k}") for k in range(10)]
    checks = _checks(calm, rk.PortfolioRisk(0.95, 0, 0))
    assert not any(c.fired for c in checks if c.rule != "var_share")
    assert _check(checks, "top5").value == pytest.approx(0.5)


def test_cash_and_unclassified_never_raise_the_sector_warning() -> None:
    lines = [_cash(900), _pos("X", 100, sector=None)]  # type: ignore[arg-type]
    checks = _checks(lines, rk.PortfolioRisk(0.95, 0, 0))
    assert _check(checks, "sector").value is None
    assert _check(checks, "holding").name == "X"


def test_the_var_share_warning_reads_the_normal_components() -> None:
    r = rk.PortfolioRisk(0.95, 1000, 0, var_normal=0.02)
    r.lines = [rk.RiskLine("A", 600, 0.6, 0.015, 0.0), rk.RiskLine("B", 400, 0.4, 0.005, 0.0)]
    c = _check(_checks([_pos("A", 600), _pos("B", 400)], r), "var_share")
    assert (c.name, c.value, c.fired) == ("A", pytest.approx(0.75), True)


def test_a_sparse_series_is_left_out_before_a_younger_long_one() -> None:
    """T's three typed prices start before B's bars: T, not B, is what cuts the common days."""
    sparse = np.array([(D0 + timedelta(days=k)).toordinal() for k in (10, 150, 290)])
    prices = {
        "A": _series(1),
        "B": _series(2, start=100),
        "T": perf.Prices(sparse, np.array([10.0, 11, 12]), np.array([10.0, 11, 12]), "ILS"),
    }
    lines = [_pos("A", 1000), _pos("B", 1000), _pos("T", 500)]
    got = rk.risk(lines, prices.get, None, 0.95, 252, "sample", 0.94)
    assert [n for n, _, _ in got.excluded] == ["T"]
    assert got.covered == 2000


def test_what_stopped_trading_or_was_typed_moves_neither_the_window_nor_the_number() -> None:
    """RM11's review: a share's worth of a security whose bars ended a year ago moved everything
    back to its last year, and a price typed once a week made the day's VaR a week's."""
    ended = _series(5)
    ended = replace(ended, days=ended.days[:150], close=ended.close[:150], adj=ended.adj[:150])
    typed = replace(_series(6), typed=True)
    prices = {"A": _series(1), "B": _series(2), "GONE": ended, "TYPED": typed}
    lines = [_pos("A", 3000), _pos("B", 2000)]
    alone = rk.risk(lines, prices.get, None, 0.95, 252, "ledoit_wolf", 0.94)
    got = rk.risk(
        [*lines, _pos("GONE", 1), _pos("TYPED", 500)],
        prices.get,
        None,
        0.95,
        252,
        "ledoit_wolf",
        0.94,
    )
    assert (got.start, got.end, got.var_normal) == (alone.start, alone.end, alone.var_normal)
    assert got.excluded == [
        ("GONE", 1, "No prices since 2025-05-30"),
        ("TYPED", 500, "Typed prices: no day's move is known"),
    ]


def test_a_holding_that_never_moved_leaves_the_hybrid_its_number() -> None:
    """RM11's review: its correlation was 0 / 0, and the Normal row went with no word."""
    flat = replace(_series(3), close=np.full(N, 10.0), adj=np.full(N, 10.0))
    prices = {"A": _series(1), "B": _series(2), "FLAT": flat}
    lines = [_pos("A", 3000), _pos("B", 2000), _pos("FLAT", 5000)]
    hybrid, plain = (
        rk.risk(lines, prices.get, None, 0.95, 252, name, 0.94) for name in ("hybrid", "sample")
    )
    assert hybrid.var_normal is not None
    # Two moving holdings and a flat one: nothing to shrink to, so it is the sample's own.
    assert hybrid.var_normal == pytest.approx(plain.var_normal)
