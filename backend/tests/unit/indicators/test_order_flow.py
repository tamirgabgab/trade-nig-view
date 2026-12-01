"""The Order Flow indicator (E10): hand vectors, the golden model on every bar, and what a bar
without order flow shows."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from app.indicators.catalog import get_spec
from app.models.bars import BarFrame
from tests.golden.harness import check_no_lookahead, compare
from tests.golden.order_flow_models import golden_indicator

SPEC = get_spec("order_flow")
NAN = math.nan


def frame(flow: list[list[float]] | None, n: int | None = None) -> BarFrame:
    count = len(flow) if flow is not None else (n or 0)
    flat = np.full(count, 10.0)
    bars = BarFrame.from_columns(300 * np.arange(count), flat, flat, flat, flat)
    return bars if flow is None else replace(bars, flow=np.array(flow, dtype=np.float64))


def run(
    flow: list[list[float]] | None, length: int = 1, n: int | None = None
) -> dict[str, list[float]]:
    return {k: v.tolist() for k, v in SPEC.run(frame(flow, n), {"length": length}).items()}


def test_each_bar_by_hand() -> None:
    out = run([[300, 100, 100], [0, 50, 0], [0, 0, 20], [0, 0, 0]])
    assert out["buy"] == [300, 0, 0, 0]
    assert out["sell"] == [-100, -50, 0, 0]  # drawn below zero
    assert not np.signbit(out["sell"][2:]).any()  # a bar without a sale reads 0, not -0
    # (300 - 100) / (300 + 100) = +50 %; all sold = -100 %; nothing classified: no imbalance.
    assert out["imbalance"][:2] == [50, -100]
    assert math.isnan(out["imbalance"][2])
    assert math.isnan(out["imbalance"][3])
    # 100 of 500 shares, none of 50, all of 20; a bar without a trade has no share of anything.
    assert out["unclassified"][:3] == [20, 0, 100]
    assert math.isnan(out["unclassified"][3])


def test_the_length_sums_the_last_bars() -> None:
    out = run([[10, 0, 0], [0, 10, 0], [30, 10, 10], [0, 0, 0]], length=2)
    assert math.isnan(out["buy"][0])  # warm-up: one bar is not two
    assert out["buy"][1:] == [10, 30, 30]
    assert out["sell"][1:] == [-10, -20, -10]
    assert out["imbalance"][1:] == [0, pytest.approx(20), 50]
    assert out["unclassified"][1:] == [0, pytest.approx(100 * 10 / 60), 20]
    assert SPEC.warmup({"length": 2}) == 1


def test_a_bar_without_order_flow_has_no_value_and_blanks_the_windows_that_hold_it() -> None:
    out = run([[10, 5, 0], [NAN, NAN, NAN], [20, 5, 0], [30, 5, 0]], length=2)
    assert np.isnan(out["buy"][:3]).all()  # warm-up, then two windows that hold the hole
    assert out["buy"][3] == 50
    assert np.isnan(out["imbalance"][:3]).all()
    # A symbol not marked (no order flow on the frame at all): every output is empty.
    for values in run(None, n=5).values():
        assert np.isnan(values).all()
    assert all(len(v) == 0 for v in run(None, n=0).values())


def test_the_spec() -> None:
    assert SPEC.intraday_only
    assert not SPEC.overlay
    assert [o.name for o in SPEC.outputs] == ["buy", "sell", "imbalance", "unclassified"]
    # The volumes on their own scale, the percentages on the pane's.
    assert [o.style.get("price_scale") for o in SPEC.outputs] == ["volume", "volume", None, None]
    assert SPEC.defaults() == {"length": 1}


def generated(seed: int, n: int = 500) -> BarFrame:
    """Bars with order flow: sessions downloaded and not, bars without a trade, one-sided bars."""
    rng = np.random.default_rng(seed)
    flow = rng.integers(0, 5000, (n, 3)).astype(np.float64)
    flow[rng.random(n) < 0.1] = 0.0  # no trade
    flow[rng.random(n) < 0.1, 0] = 0.0  # nothing bought
    flow[rng.random(n) < 0.05, :2] = 0.0  # nothing classified
    flow[rng.random(n) < 0.08] = NAN  # not downloaded
    flow[200:260] = NAN  # a session not downloaded
    return frame(flow.tolist())


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("length", [1, 2, 6, 30])
def test_matches_the_golden_model_on_every_bar(seed: int, length: int) -> None:
    bars = generated(seed)
    assert bars.flow is not None
    out = SPEC.run(bars, {"length": length})
    gold = golden_indicator(bars.flow.tolist(), length)
    for name in ("buy", "sell", "imbalance", "unclassified"):
        compare(out[name], gold[name])
    finite = np.isfinite(out["imbalance"])
    assert finite.sum() > (20 if length <= 6 else 0)  # a long window rarely misses every hole
    assert (np.abs(out["imbalance"][finite]) <= 100).all()


@pytest.mark.parametrize("length", [1, 6])
def test_no_lookahead(length: int) -> None:
    bars = generated(9)
    check_no_lookahead(SPEC, bars, {"length": length}, [0, 1, 5, 199, 200, 259, 260, 400, 499])
