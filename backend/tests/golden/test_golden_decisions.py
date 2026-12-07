"""Golden models vs ``app.analysis.decisions`` (DT13): decisions on 5-minute and daily data, long
and short, now and resting, filled and played through DT1's walk; the constant, the Brier score
and the reliability bins with their Wilson intervals; ``rtol=1e-9, atol=1e-12``."""

from __future__ import annotations

from statistics import NormalDist

import numpy as np
import pytest

from app.analysis import decisions as dc
from app.analysis import setup_history as sh
from tests.golden.conftest import Row
from tests.golden.decisions_model import (
    golden_bins,
    golden_brier,
    golden_constants,
    golden_outcome,
)
from tests.golden.test_golden_setup_history import DATA

RTOL, ATOL = 1e-9, 1e-12
Z = NormalDist().inv_cdf(0.975)


def _times(name: str) -> tuple[np.ndarray, np.ndarray]:
    frame = DATA[name]
    step = 300 if frame.session is not None else 86_400
    return frame.time, frame.time + step - 1


def _orders(name: str, seed: int, count: int) -> list[dc.Order]:
    frame = DATA[name]
    rng = np.random.default_rng(seed)
    out: list[dc.Order] = []
    for _ in range(count):
        i = int(rng.integers(5, len(frame) - 5))
        at = int(frame.time[i]) + int(rng.integers(0, 120))
        ref = float(frame.close[i])
        side: sh.Side = "long" if rng.random() < 0.5 else "short"
        s = 1 if side == "long" else -1
        immediate = bool(rng.random() < 0.5)
        entry = ref if immediate else ref * (1 + rng.normal(0, 0.004))
        risk = abs(rng.normal(0, 0.006)) + 0.001
        out.append(
            dc.Order(
                time=at,
                side=side,
                entry=entry,
                stop=entry * (1 - s * risk),
                target=entry * (1 + s * risk * float(rng.uniform(0.5, 3))),
                h=int(rng.integers(1, 40)),
                immediate=immediate,
                reference=ref,
            )
        )
    return out


@pytest.mark.parametrize("name", sorted(DATA))
def test_every_decision_joins_as_the_golden_model(name: str, scoreboard: list[Row]) -> None:
    frame = DATA[name]
    opens, closes = _times(name)
    last = None if frame.session is None else sh.session_last(frame)
    codes: set[str] = set()
    worst = 0.0
    orders = _orders(name, len(name), 400)
    for o in orders:
        dut = dc.outcome(frame, opens, closes, last, o)
        gold = golden_outcome(
            frame.time.tolist(),
            opens.tolist(),
            closes.tolist(),
            frame.open.tolist(),
            frame.high.tolist(),
            frame.low.tolist(),
            frame.close.tolist(),
            None if frame.session is None else frame.session.tolist(),
            o.time,
            o.side,
            o.entry,
            o.stop,
            o.target,
            o.h,
            o.immediate,
            o.reference,
        )
        if gold is None:
            assert dut is None
            continue
        assert dut is not None
        assert dut.code == gold.code
        assert dut.known_at == gold.known_at
        codes.add(dut.code)
        if dut.code == "not_filled":
            continue
        assert dut.fill_time == int(frame.time[gold.fill])
        assert dut.exit_time == int(frame.time[gold.exit])
        assert dut.fill_price is not None
        np.testing.assert_allclose(dut.fill_price, gold.price, rtol=RTOL, atol=ATOL)
        if gold.r is None:
            assert dut.r is None
            continue
        assert dut.both == gold.both
        assert dut.r is not None
        assert dut.exit_price is not None
        np.testing.assert_allclose(dut.r, gold.r, rtol=RTOL, atol=ATOL)
        np.testing.assert_allclose(dut.exit_price, gold.exit_price, rtol=RTOL, atol=ATOL)
        worst = max(worst, abs(dut.r - gold.r))
    assert {"target", "stop", "neither", "not_filled"} <= codes  # the data exercise them all
    scoreboard.append(
        {
            "check": "golden",
            "indicator": "decision_outcome",
            "params": "now and resting, long and short",
            "data": name,
            "bars_compared": len(orders),
            "max_abs_err": worst,
            "max_rel_err": 0.0,
        }
    )


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize(("bins", "min_bin", "min_brier"), [(10, 5, 20), (5, 1, 1), (20, 3, 200)])
def test_the_scores_match_the_golden_model(
    seed: int, bins: int, min_bin: int, min_brier: int
) -> None:
    rng = np.random.default_rng(seed)
    n = int(rng.integers(1, 300))
    time = np.sort(rng.integers(0, 10_000, n))
    known = time + rng.integers(1, 500, n)
    user = rng.integers(1, 100, n) / 100
    hits = (rng.random(n) < user).astype(int)
    model = [None if rng.random() < 0.3 else float(rng.random()) for _ in range(n)]
    rows = [
        dc.Scored(int(t), int(k), float(u), m, int(y))
        for t, k, u, m, y in zip(time, known, user, model, hits, strict=True)
    ]
    got = dc.scores(rows, bins, min_bin, min_brier, Z)
    const = golden_constants(time.tolist(), known.tolist(), hits.tolist())
    np.testing.assert_allclose(dc.constants(rows), const, rtol=RTOL, atol=ATOL)
    paired = [i for i in range(n) if model[i] is not None]
    users: list[float] = user.tolist()
    models = [m for m in model if m is not None]
    sets = (
        (got.user, users, list(range(n))),
        (got.paired_user, [users[i] for i in paired], paired),
        (got.model, models, paired),
    )
    for d, f, idx in sets:
        o = [int(hits[i]) for i in idx]
        assert d.n == len(idx)
        if len(idx) >= min_brier and idx:
            assert d.brier is not None
            assert d.brier_constant is not None
            np.testing.assert_allclose(d.brier, golden_brier(f, o), rtol=RTOL, atol=ATOL)
            np.testing.assert_allclose(
                d.brier_constant, golden_brier([const[i] for i in idx], o), rtol=RTOL, atol=ATOL
            )
        else:
            assert d.brier is None
            assert d.brier_constant is None
        if not idx:
            continue
        want = golden_bins(f, o, bins, min_bin, Z)
        for b, g in zip(d.bins, want, strict=True):
            assert b.count == g["count"]
            for key in ("forecast", "observed", "low", "high"):
                mine, gold = getattr(b, key), g[key]
                if gold is None:
                    assert mine is None
                else:
                    np.testing.assert_allclose(float(mine), gold, rtol=RTOL, atol=ATOL)
