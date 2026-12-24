"""LK3's indicators on hand-computed vectors and their edge cases: flat windows, the Chandelier
Exit's trailing stops and its flip, and the warm-ups the registry states."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.indicators.catalog import CATALOG
from app.indicators.registry import Params
from app.models.bars import BarFrame

NAN = math.nan
DAY = 86_400


def frame(high: list[float], low: list[float], close: list[float]) -> BarFrame:
    return BarFrame.from_columns(
        time=[DAY * (19_000 + i) for i in range(len(close))],
        open=close,
        high=high,
        low=low,
        close=close,
        volume=[1.0] * len(close),
    )


def closes(c: list[float]) -> BarFrame:
    return frame(c, c, c)


def test_cmo_by_hand() -> None:
    # Moves +1, -0.5, +1.5 with n = 3: (2.5 - 0.5) / 3 = 2/3.
    out = CATALOG["cmo"].run(closes([10, 11, 10.5, 12]), {"length": 3, "source": "close"})["cmo"]
    np.testing.assert_allclose(out, [NAN, NAN, NAN, 200 / 3])


def test_cmo_has_no_value_on_a_flat_window() -> None:
    out = CATALOG["cmo"].run(closes([5, 5, 5, 6]), {"length": 2, "source": "close"})["cmo"]
    np.testing.assert_allclose(out, [NAN, NAN, NAN, 100])


def test_trix_is_the_log_change_in_basis_points() -> None:
    out = CATALOG["trix"].run(closes([100, 101, 101]), {"length": 1})["trix"]
    np.testing.assert_allclose(out, [NAN, 10_000 * math.log(1.01), 0], atol=1e-12)


def test_coppock_by_hand() -> None:
    # 121 against 100 and against 110: 21 % + 10 %.
    params = {"wma_length": 1, "long_length": 2, "short_length": 1, "source": "close"}
    out = CATALOG["coppock"].run(closes([100, 110, 121]), params)["coppock"]
    np.testing.assert_allclose(out, [NAN, NAN, 31])


def test_kst_weights_its_four_rates_one_to_four() -> None:
    params: Params = {f"roc{i}_length": 1 for i in range(1, 5)}
    params = {**params, **{f"sma{i}_length": 1 for i in range(1, 5)}, "signal_length": 1}
    out = CATALOG["kst"].run(closes([100, 110]), params)
    np.testing.assert_allclose(out["kst"], [NAN, 10 * (1 + 2 + 3 + 4)])
    np.testing.assert_allclose(out["signal"], out["kst"])


def test_ultimate_by_hand() -> None:
    # Previous close 10, bar 12 / 11 / 11.5: pressure 11.5 - 10, range 12 - 10.
    params = {"fast_length": 1, "middle_length": 1, "slow_length": 1}
    out = CATALOG["ultimate"].run(frame([10, 12], [10, 11], [10, 11.5]), params)["uo"]
    np.testing.assert_allclose(out, [NAN, 75])


def test_stoch_rsi_has_no_value_where_the_rsi_is_flat() -> None:
    """A straight rise keeps the RSI at 100: its range is 0, so no Stochastic RSI."""
    params = {
        "rsi_length": 2,
        "stoch_length": 2,
        "k_smoothing": 1,
        "d_smoothing": 1,
        "source": "close",
    }
    out = CATALOG["stoch_rsi"].run(closes([float(v) for v in range(1, 9)]), params)
    assert np.isnan(out["k"]).all()


@pytest.mark.parametrize("lengths", [(5, 3), (14, 14), (200, 50)])
def test_stoch_rsi_has_no_value_while_the_price_stands_still(lengths: tuple[int, int]) -> None:
    """The RSI's rounding is no range (it was drawn as 0 or 100, ADR 0252); one tick is."""
    r, n = lengths
    walk = 100 + np.cumsum(np.random.default_rng(3).normal(0, 0.5, 3 * r + 50)).round(2)
    c = [*walk.tolist(), *[float(walk[-1])] * (3 * n)]
    params = {"rsi_length": r, "stoch_length": n, "k_smoothing": 1, "d_smoothing": 1}
    k = CATALOG["stoch_rsi"].run(closes(c), {**params, "source": "close"})["k"]
    stopped = len(walk) + n - 2  # the first window whose closes are all the same
    assert np.isfinite(k[r + n : stopped]).all()
    assert np.isnan(k[stopped:]).all()
    ticked = CATALOG["stoch_rsi"].run(closes([*c, c[-1] + 0.01]), {**params, "source": "close"})
    assert ticked["k"][-1] == 100


def test_stoch_rsi_loads_the_history_its_smoothing_reads() -> None:
    """The averages of K and D are read before the first bar shown, as the RSI's are (LK16)."""
    spec = CATALOG["stoch_rsi"]
    params = {**spec.defaults(), "k_smoothing": 400}
    assert spec.lookback(params) >= spec.warmup(params) + 250


def test_stoch_rsi_is_100_at_the_rsi_high() -> None:
    params = {
        "rsi_length": 2,
        "stoch_length": 3,
        "k_smoothing": 1,
        "d_smoothing": 1,
        "source": "close",
    }
    out = CATALOG["stoch_rsi"].run(closes([10, 9, 10, 9, 8, 12]), params)["k"]
    assert out[-1] == 100


def test_chandelier_trails_and_flips_by_hand() -> None:
    """Closes 10 to 14, then 5 (n = 2, ATR x 1, highs and lows 0.5 away): the long stop rises
    with the highest close less the ATR, and the drop below it turns the line short, with a Sell."""
    c = [10.0, 11, 12, 13, 14, 5]
    bars = frame([v + 0.5 for v in c], [v - 0.5 for v in c], c)
    out = CATALOG["chandelier"].run(bars, {"length": 2, "mult": 1.0, "use_close": True})
    np.testing.assert_allclose(out["long"], [NAN, 9.75, 10.625, 11.5625, 12.53125, NAN])
    np.testing.assert_allclose(out["short"], [NAN] * 5 + [10.484375])
    np.testing.assert_allclose(out["signals"], [NAN] * 5 + [-1])
    np.testing.assert_allclose(out["direction"], [NAN, 1, 1, 1, 1, -1])


@pytest.mark.parametrize(
    ("indicator", "params"),
    [
        (
            "stoch_rsi",
            {
                "rsi_length": 14,
                "stoch_length": 14,
                "k_smoothing": 3,
                "d_smoothing": 3,
                "source": "close",
            },
        ),
        ("trix", {"length": 18}),
        ("kst", {}),
        ("coppock", {}),
        ("cmo", {"length": 9, "source": "close"}),
        ("ultimate", {}),
        ("chandelier", {}),
    ],
)
def test_the_stated_warmup_is_the_first_value(indicator: str, params: Params) -> None:
    n = 160
    rng = np.random.default_rng(3)
    close = 100 + np.cumsum(rng.normal(size=n))
    bars = frame(
        list(close + rng.uniform(0.5, 2, n)), list(close - rng.uniform(0.5, 2, n)), list(close)
    )
    spec = CATALOG[indicator]
    params = {**spec.defaults(), **params}
    out = spec.run(bars, params)
    lines = [o.name for o in spec.outputs if o.plot == "line" and o.name not in {"long", "short"}]
    assert max(int(np.argmax(~np.isnan(out[name]))) for name in lines) == spec.warmup(params)
