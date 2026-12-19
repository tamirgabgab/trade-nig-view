"""XY5's and XY6's indicators (ADR 0177) on hand-computed vectors, their edge cases (flat windows,
no volume, Pine's order in the SAR), Ichimoku's drawing offsets and the line rules cannot read."""

from __future__ import annotations

import math
import tracemalloc

import numpy as np
import pytest

from app.analysis.expr import ExpressionError
from app.analysis.expr_eval import Context, compile_expression
from app.indicators import aroon
from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame, Interval
from tests.golden.xy5_models import golden_aroon

NAN = math.nan
DAY = 86_400


def frame(
    high: list[float], low: list[float], close: list[float], volume: list[float] | None = None
) -> BarFrame:
    n = len(close)
    return BarFrame.from_columns(
        time=[DAY * (19_000 + i) for i in range(n)],
        open=close,
        high=high,
        low=low,
        close=close,
        volume=volume if volume is not None else [1.0] * n,
    )


def closes(c: list[float], volume: list[float] | None = None) -> BarFrame:
    return frame(c, c, c, volume)


def same(actual: np.ndarray, want: list[float]) -> None:
    np.testing.assert_allclose(actual, want, rtol=1e-12, atol=1e-12, equal_nan=True)


# --- ROC ---------------------------------------------------------------------------------------


def test_roc_by_hand() -> None:
    """Length 2: 12 against 10 is +20%, 9.9 against 11 is -10%; a zero base has no ROC."""
    same(CATALOG["roc"].run(closes([10, 11, 12, 9.9]), {"length": 2})["roc"], [NAN, NAN, 20, -10])
    same(CATALOG["roc"].run(closes([0, 1, 2]), {"length": 1})["roc"], [NAN, NAN, 100])


def test_roc_is_the_expressions_pct() -> None:
    """One implementation: ``roc(9)`` and ``pct(close, 9)`` are the same numbers, bit for bit."""
    f = closes([float(x) for x in np.linspace(50, 80, 40) + np.sin(np.arange(40))])
    roc = CATALOG["roc"].run(f, {"length": 9})["roc"]
    ctx = Context(f, lambda i, p: CATALOG[i].run(f, p))
    pct = compile_expression("pct(close, 9)", Interval.D1)(ctx)
    np.testing.assert_array_equal(roc, pct)


# --- Williams %R -------------------------------------------------------------------------------


def test_williams_r_by_hand() -> None:
    """Length 2: at the window's high 0; 11 in 9..12 is -33.33; 11 in 10..12 is -50; at the low
    -100; a flat range is NaN."""
    f = frame([10, 12, 12, 11, 11, 11], [8, 9, 10, 11, 11, 10], [9, 12, 11, 11, 11, 10])
    same(
        CATALOG["willr"].run(f, {"length": 2})["percent_r"],
        [NAN, 0, -100 / 3, -50, NAN, -100],
    )


# --- CCI ---------------------------------------------------------------------------------------


def test_cci_by_hand() -> None:
    """Length 3 on closes 1, 2, 3, 4, 8, 8: (3 - 2) / (0.015 * 2/3) = 100, the same at bar 3,
    (8 - 5) / (0.015 * 2) = 100 at bar 4, (8 - 20/3) / (0.015 * 16/9) = 50 at bar 5; a flat
    window is NaN."""
    f = closes([1, 2, 3, 4, 8, 8, 8, 8])
    out = CATALOG["cci"].run(f, {"length": 3, "source": "close", "ma_type": "none"})
    same(out["cci"], [NAN, NAN, 100, 100, 100, 50, NAN, NAN])
    assert np.isnan(out["cci_ma"]).all()


def test_cci_mean_deviation_is_not_the_standard_deviation() -> None:
    """Closes 0, 0, 3: mean 1, MD (1 + 1 + 2) / 3 = 4/3, CCI = 2 / 0.02 = 100 (with the standard
    deviation sqrt(2) it would be 94.28)."""
    out = CATALOG["cci"].run(closes([0, 0, 3]), {"length": 3, "source": "close"})
    same(out["cci"], [NAN, NAN, 100])


def test_cci_smoothing_is_on_by_default_as_tradingview() -> None:
    spec = CATALOG["cci"]
    assert spec.defaults()["ma_type"] == "sma"
    assert spec.defaults()["ma_length"] == 5
    assert spec.defaults()["source"] == "hlc3"
    f = closes([float(x) for x in 10 + np.sin(np.arange(40))])
    out = spec.run(f, {})
    assert spec.warmup(spec.defaults()) == 19 + 4
    assert np.isnan(out["cci_ma"][:23]).all()
    assert not np.isnan(out["cci_ma"][23:]).any()
    same(out["cci_ma"][23:24], [float(np.mean(out["cci"][19:24]))])


# --- MFI ---------------------------------------------------------------------------------------


def test_mfi_by_hand() -> None:
    """Length 2, typical prices 10, 11, 10, 10, 12 and volumes 1, 1, 2, 3, 1. Bar 2: up 11, down 20
    -> 100 - 100 / (1 + 11/20) = 35.48; bar 3: no up, down 20 -> 0; bar 4: up 12, no down -> 100
    (an unchanged price counts on neither side)."""
    out = CATALOG["mfi"].run(closes([10, 11, 10, 10, 12], [1, 1, 2, 3, 1]), {"length": 2})["mfi"]
    same(out, [NAN, NAN, 100 * 11 / 31, 0, 100])


def test_mfi_on_a_negative_price_leaves_the_range_as_pines() -> None:
    """Length 3, typical prices 4, 3, 2, -1, -0.5 and volume 1 (a price below zero, as CL=F's on
    2020-04-20). Bar 4: down flow 2 + (-1) = 1, up flow -0.5 (a rise to -0.5) -> 100 - 100 / (1 -
    0.5) = -100, out of 0 to 100 as Pine's ``ta.mfi`` gives it (the user's decision 2026-12-18)."""
    out = CATALOG["mfi"].run(closes([4, 3, 2, -1, -0.5], [1.0] * 5), {"length": 3})["mfi"]
    same(out, [NAN, NAN, NAN, 0, -100])


def test_mfi_without_volume_is_nan_never_zero() -> None:
    out = CATALOG["mfi"].run(closes([10, 11, 10, 12, 13], [0, 0, 0, 0, 0]), {"length": 2})
    assert np.isnan(out["mfi"]).all()


def test_mfi_on_a_flat_price_is_nan() -> None:
    assert np.isnan(CATALOG["mfi"].run(closes([5.0] * 6), {"length": 2})["mfi"]).all()


# --- Aroon -------------------------------------------------------------------------------------


def test_aroon_by_hand() -> None:
    """Length 2 (windows of 3 bars). Highs 1, 3, 2, 2, 1: the high is 1, 2, then 1 bar old (on the
    tie of bars 2 and 3 the newer counts) -> 50, 0, 50. Lows 5, 4, 4, 6, 7: 0 bars (the tie of bars
    1 and 2), 1, then 2 bars old -> 100, 50, 0."""
    f = frame([1, 3, 2, 2, 1], [5, 4, 4, 6, 7], [1, 3, 2, 2, 1])
    out = CATALOG["aroon"].run(f, {"length": 2})
    same(out["up"], [NAN, NAN, 50, 0, 50])
    same(out["down"], [NAN, NAN, 100, 50, 0])


def test_aroon_on_a_long_length_works_in_blocks() -> None:
    """Length 1000 on 10,000 bars: the windows are 80 MB as one float copy; in blocks the peak
    stays a few MB (the same numbers as the golden model, tested there)."""
    rng = np.random.default_rng(1)
    c = 100 + np.cumsum(rng.normal(size=10_000))
    f = frame(list(c + 1), list(c - 1), list(c))
    tracemalloc.start()
    out = CATALOG["aroon"].run(f, {"length": 1000})
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert peak < 40e6
    assert not np.isnan(out["up"][1000:]).any()


def test_aroon_blocks_give_the_golden_values(monkeypatch: pytest.MonkeyPatch) -> None:
    """Blocks of 7 values (2 windows of 4) end on every kind of boundary."""
    monkeypatch.setattr(aroon, "BLOCK", 7)
    rng = np.random.default_rng(2)
    c = 100 + np.round(np.cumsum(rng.normal(size=60)), 1)  # rounded: ties happen
    f = frame(list(c + 1), list(c - 1), list(c))
    out = CATALOG["aroon"].run(f, {"length": 3})
    want = golden_aroon(list(c + 1), list(c - 1), 3)
    same(out["up"], want["up"])
    same(out["down"], want["down"])


# --- Parabolic SAR -----------------------------------------------------------------------------


def test_psar_by_hand() -> None:
    """Bar 1 closes up: an up trend from S = L0 = 9, EP = H1 = 11. Bar 1: 9.04 clamped to L0 = 9
    (EP and the factor not moved on the first bar). Bar 2: 9.04 clamped to 9; the high 12 is a new
    EP, factor 0.04. Bar 3: 9 + 0.04 * 3 = 9.12; EP 13, factor 0.06. Bar 4: 9.12 + 0.06 * 3.88 =
    9.3528 is above the low 9: flip down at max(H4, EP) = 13."""
    f = frame([10, 11, 12, 13, 12.5], [9, 10, 11, 12, 9], [9.5, 10.5, 11.5, 12.5, 9.2])
    same(CATALOG["psar"].run(f, {})["sar"], [NAN, 9, 9, 9.12, 13])


def test_psar_tests_the_penetration_before_the_clamp_as_pine() -> None:
    """A down trend whose stepped SAR (98.9 + 0.2 * (EP - 98.9)) drops under the bar's high 98.73
    flips up, though the clamp to the two previous highs (98.9) would keep it above: Pine tests
    first and clamps after (TA-Lib clamps first and does not flip; test_talib_xy5's reason)."""
    high = [100.0, 99.5, 99.0, 98.9, 98.29, 98.73]
    low = [99.0, 98.5, 97.0, 96.2, 97.02, 96.05]
    close = [99.5, 98.6, 97.5, 97.9, 98.07, 96.46]
    sar = CATALOG["psar"].run(frame(high, low, close), {"start": 0.2, "increment": 0.2})["sar"]
    same(sar, [NAN, 100, 100, 99.5, 99, 96.05])  # above the bars, then flipped under bar 5


def test_psar_starts_down_when_bar_1_does_not_close_up() -> None:
    """Bar 1 closes down: S = H0 = 10, EP = L1 = 9; 10 - 0.02 = 9.98, clamped up to H0 = 10."""
    f = frame([10, 9.8, 9.6], [9, 9, 8.5], [9.5, 9.2, 9])
    same(CATALOG["psar"].run(f, {})["sar"][:2], [NAN, 10])


# --- Ichimoku ----------------------------------------------------------------------------------


def test_ichimoku_by_hand() -> None:
    """Conversion 1, base 2, span B 3, displacement 2 (drawn 1 bar ahead / back)."""
    f = frame([10, 12, 11, 13], [8, 9, 10, 9], [9, 11, 10, 12])
    params = {"conversion_length": 1, "base_length": 2, "span_b_length": 3, "displacement": 2}
    out = CATALOG["ichimoku"].run(f, params)
    same(out["tenkan"], [9, 10.5, 10.5, 11])
    same(out["kijun"], [NAN, 10, 10.5, 11])
    same(out["span_a"], [NAN, 10.25, 10.5, 11])
    same(out["span_b"], [NAN, NAN, 10, 11])
    same(out["cloud_a"], [NAN, NAN, 10.25, 10.5])
    same(out["cloud_b"], [NAN, NAN, NAN, 10])
    same(out["chikou"], [9, 11, 10, 12])
    assert CATALOG["ichimoku"].offsets(params) == {"span_a": 1, "span_b": 1, "chikou": -1}


def test_ichimoku_defaults_and_offsets() -> None:
    spec = CATALOG["ichimoku"]
    assert spec.defaults() == {
        "conversion_length": 9,
        "base_length": 26,
        "span_b_length": 52,
        "displacement": 26,
    }
    assert spec.offsets(spec.defaults()) == {"span_a": 25, "span_b": 25, "chikou": -25}
    assert spec.warmup(spec.defaults()) == 51 + 25
    assert not spec.higher_interval


def test_the_lagging_span_is_not_readable_by_a_rule() -> None:
    spec = CATALOG["ichimoku"]
    assert "chikou" not in spec.rule_outputs()
    assert {"tenkan", "kijun", "span_a", "span_b", "cloud_a", "cloud_b"} <= set(spec.rule_outputs())
    with pytest.raises(ExpressionError, match="drawn left of its bar"):
        compile_expression("close > ichimoku().chikou", Interval.D1)
    compile_expression("close > max(ichimoku().cloud_a, ichimoku().cloud_b)", Interval.D1)


# --- Volume ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("indicator", "params", "reads"),
    [
        ("mfi", {}, True),
        ("obv", {}, True),
        ("vwma", {}, True),
        ("vol_sma", {}, True),
        ("rsi", {}, False),
        ("rsi", {"ma_type": "vwma"}, True),
        ("cci", {}, False),
        ("cci", {"ma_type": "vwma"}, True),
        ("roc", {}, False),
        ("ichimoku", {}, False),
    ],
)
def test_needs_volume(indicator: str, params: dict[str, str], reads: bool) -> None:
    spec = CATALOG[indicator]
    assert spec.needs_volume({**spec.defaults(), **params}) is reads


# --- Levels and defaults against TradingView --------------------------------------------------


def test_levels_and_defaults() -> None:
    assert CATALOG["cci"].levels == (100.0, 0.0, -100.0)
    assert CATALOG["cci"].level_fill == (-100.0, 100.0)
    assert CATALOG["mfi"].levels == (80.0, 50.0, 20.0)
    assert CATALOG["willr"].levels == (-20.0, -50.0, -80.0)
    assert CATALOG["roc"].levels == (0.0,)
    assert CATALOG["aroon"].levels == ()
    assert CATALOG["psar"].defaults() == {"start": 0.02, "increment": 0.02, "maximum": 0.2}
    lengths = {i: CATALOG[i].defaults()["length"] for i in ("aroon", "cci", "mfi", "willr", "roc")}
    assert lengths == {"aroon": 14, "cci": 20, "mfi": 14, "willr": 14, "roc": 9}


def test_ichimoku_warmup_when_the_base_is_longer_than_span_b() -> None:
    """The cloud's span A waits for the longer of tenkan and kijun: with a base of 60 over a span
    B of 20, the warm-up is the base's, where the last output (cloud A) starts."""
    spec = CATALOG["ichimoku"]
    params = {**spec.defaults(), "base_length": 60, "span_b_length": 20}
    c = (100 + np.cumsum(np.random.default_rng(3).normal(0, 1, 200))).tolist()
    outputs = spec.run(frame([x + 1 for x in c], [x - 1 for x in c], c), params)
    starts = [int(np.flatnonzero(~np.isnan(v))[0]) for v in outputs.values()]
    assert spec.warmup(params) == 59 + 25 == max(starts)
