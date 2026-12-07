"""Golden models vs DT11 (``app.analysis.calibration``, ``conformal``, ``odds``; ADR 0130):
isotonic, Platt, the stacked fit and its elimination, the walk with its nested calibration, split
and normalised conformal, every row, ``rtol=1e-9, atol=1e-12``."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.analysis import calibration as cb
from app.analysis import conformal as cf
from app.analysis import odds
from tests.golden.harness import compare as assert_matches
from tests.golden.odds_models import (
    golden_conformal,
    golden_eliminate,
    golden_interp,
    golden_isotonic,
    golden_platt,
    golden_stack,
    golden_walk,
)

RTOL, ATOL = 1e-9, 1e-12
COLUMNS = (np.array([0]), np.array([1, 2]), np.array([3]))
LISTS = [c.tolist() for c in COLUMNS]  # the golden models' columns


def data(n: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Three sources: a signal, a two-column one known on 60 % of the rows, pure noise."""
    rng = np.random.default_rng(seed)
    signal = rng.normal(size=n)
    y = (rng.random(n) < 1 / (1 + np.exp(-0.9 * signal))).astype(np.float64)
    second = rng.normal(size=(n, 2))
    second[rng.random(n) < 0.4] = np.nan
    raw = np.column_stack((signal + 0.3 * rng.normal(size=n), second, rng.normal(size=n)))
    return raw, y


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_isotonic(seed: int) -> None:
    rng = np.random.default_rng(seed)
    s = np.round(rng.random(300), 2)  # ties
    y = (rng.random(300) < s).astype(np.float64)
    m = cb.isotonic_fit(s, y)
    knots, values = golden_isotonic(s.tolist(), y.tolist())
    assert_matches(m.x, knots)
    assert_matches(m.y, values)
    new = np.concatenate((rng.random(200) * 1.2 - 0.1, s[:20]))
    assert_matches(cb.isotonic_predict(m, new), [golden_interp(knots, values, v) for v in new])


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_platt(seed: int) -> None:
    rng = np.random.default_rng(seed)
    s = rng.random(400)
    y = (rng.random(400) < s**1.5).astype(np.float64)
    m = cb.platt_fit(s, y)
    a, b = golden_platt(s.tolist(), y.tolist())
    np.testing.assert_allclose([m.a, m.b], [a, b], rtol=RTOL, atol=ATOL)


@pytest.mark.parametrize("seed", [0, 1])
def test_stack_and_its_elimination(seed: int) -> None:
    raw, y = data(240, seed)
    start = np.arange(240)
    known = start + 3
    sources = cb.usable(raw, COLUMNS)
    model = cb.fit_stack(raw, y, COLUMNS, sources)
    predict, beta = golden_stack(raw.tolist(), y.tolist(), LISTS, sources)
    assert_matches(model.beta, beta)
    assert_matches(model.predict(raw), [predict(r) for r in raw.tolist()])
    kept = cb.eliminate(raw, y, start, known, COLUMNS, sources)
    assert list(kept) == golden_eliminate(
        raw.tolist(), y.tolist(), start.tolist(), known.tolist(), LISTS, sources
    )


@pytest.mark.parametrize(("seed", "method"), [(0, "auto"), (1, "isotonic"), (2, "platt")])
def test_walk(seed: int, method: cb.Method) -> None:
    raw, y = data(260, seed)
    start = np.arange(260) * 2  # bars; a row every other bar
    known = start + 9  # exit and embargo
    firsts = np.array([60, 140, 220, 300, 380, 460])
    rows = odds.Rows(start, known, y, raw)
    w = odds.walk(rows, COLUMNS, firsts, method, 60, 8, cap=120)
    combined, alone, constant = golden_walk(
        start.tolist(), known.tolist(), y.tolist(), raw.tolist(), LISTS, firsts.tolist(),
        method, 60, 8, 120,
    )  # fmt: skip
    assert np.isfinite(w.combined).sum() > 50
    assert_matches(w.combined, combined)
    assert_matches(w.constant, constant)
    for k in range(len(COLUMNS)):
        assert_matches(w.alone[k], alone[k])


@pytest.mark.parametrize("normalised", [False, True])
@pytest.mark.parametrize("coverage", [0.8, 0.9])
def test_conformal(normalised: bool, coverage: float) -> None:
    rng = np.random.default_rng(int(normalised) + int(coverage * 10))
    n, h = 600, 5
    scale = np.exp(rng.normal(size=n) * 0.3) * 0.01
    y = rng.normal(size=n) * scale
    y[-h:] = np.nan
    y[rng.random(n) < 0.05] = np.nan
    centre = rng.normal(size=n) * 0.002
    known = np.arange(n) + 2 * h
    firsts = np.arange(0, n, 50)
    s = scale if normalised else None
    w = cf.walk(y, centre, s, known, firsts, coverage, 30, 200)
    lo, hi = golden_conformal(
        y.tolist(), centre.tolist(), None if s is None else s.tolist(), known.tolist(),
        firsts.tolist(), coverage, 30, 200,
    )  # fmt: skip
    assert_matches(w.lo, lo)
    assert_matches(w.hi, hi)
    assert math.isnan(w.lo[0])  # nothing known yet: no range invented
