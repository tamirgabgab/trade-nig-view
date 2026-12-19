"""The Relations run's matrix stage (QB5, QB10): the 95% rule counts bars, not returns (QB-D7),
and the residuals read Settings > Quant's regression window, which is in the run's key (QB-D6)."""

from __future__ import annotations

from typing import Literal

import numpy as np

from app.api.relations_run import Panel, Params, matrix_stage
from app.models.settings import AppSettings


def panel(n: int = 520, stocks: int = 4, seed: int = 7) -> Panel:
    rng = np.random.default_rng(seed)
    market = rng.normal(0, 0.01, n)
    sector = market + rng.normal(0, 0.005, n)
    r = 0.8 * market[:, None] + rng.normal(0, 0.01, (n, stocks))
    bench = np.exp(np.cumsum(np.column_stack([market, sector]), axis=0))
    return Panel(
        days=np.arange(n, dtype=np.int64),
        symbols=[f"S{i}" for i in range(stocks)],
        etf=["XLK"] * stocks,
        close=np.exp(np.cumsum(r, axis=0)),
        benchmarks=["SPY", "XLK"],
        bench_close=bench,
    )


def params(
    source: Literal["returns", "residuals"] = "returns", window: int = 500, regression: int = 60
) -> Params:
    base = Params.of(AppSettings())
    return Params(source, window, base.break_window, base.coverage, base.history,
                  base.fdr_q, base.fdr_method, regression, base.min_rows)  # fmt: skip


def test_isolated_missing_bars_count_once() -> None:
    """13 missing bars of 500 (97.4% present) blank 26 returns (94.8%): the stock stays in."""
    p = panel()
    p.close[np.arange(30, 500, 36)[:13] + 20, 1] = np.nan
    assert np.isnan(p.close[-500:, 1]).sum() == 13
    out = matrix_stage(p, params())
    assert 1 in out.kept
    assert not out.left_out


def test_a_stock_with_too_few_bars_is_left_out() -> None:
    p = panel()
    p.close[-500:-470, 2] = np.nan  # 30 of 500 missing: 94%
    out = matrix_stage(p, params())
    assert 2 not in out.kept
    assert [2] in out.left_out.values()


def test_the_residuals_read_the_regression_window() -> None:
    p = panel()
    short = matrix_stage(p, params("residuals", 400, 30))
    long = matrix_stage(p, params("residuals", 400, 90))
    assert len(short.kept) == len(long.kept) == 4
    assert not np.allclose(short.matrix, long.matrix)


def test_the_regression_window_is_in_the_key() -> None:
    s = AppSettings()
    other = s.model_copy(
        update={"quant": s.quant.model_copy(update={"window": s.quant.window + 5})}
    )
    assert Params.of(s).key() != Params.of(other).key()
    assert Params.of(other).regression == s.quant.window + 5


def test_a_stock_listed_inside_the_regression_lead_in_is_left_out_of_residuals() -> None:
    """Every bar of the window but no regression history before it: short of residuals (QB10's
    review), while its returns are complete."""
    p = panel()
    p.close[: 520 - 420, 3] = np.nan  # listed 420 days ago: the window's 400 and 20 more
    assert 3 in matrix_stage(p, params("returns", 400)).kept
    out = matrix_stage(p, params("residuals", 400, 60))
    assert 3 not in out.kept
    assert [3] in out.left_out.values()
