"""Properties of the decision journal (DT13): an outcome reads only the bars after the decision and
up to its exit, never moves once joined, the constant reads only what was known, a perfect
forecast scores 0."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import decisions as dc
from app.analysis import setup_history as sh
from app.models.bars import BarFrame
from tests.property.test_setup_history_properties import frames


def _times(frame: BarFrame) -> tuple[np.ndarray, np.ndarray]:
    step = 300 if frame.session is not None else 86_400
    return frame.time, frame.time + step - 1


@st.composite
def orders(draw: st.DrawFn, frame: BarFrame) -> dc.Order:
    i = draw(st.integers(1, len(frame) - 2))
    ref = float(frame.close[i])
    side: sh.Side = draw(st.sampled_from(["long", "short"]))
    s = 1 if side == "long" else -1
    immediate = draw(st.booleans())
    entry = ref if immediate else ref * (1 + draw(st.floats(-0.01, 0.01)))
    risk = draw(st.floats(0.001, 0.03))
    return dc.Order(
        time=int(frame.time[i]) + draw(st.integers(0, 60)),
        side=side,
        entry=entry,
        stop=entry * (1 - s * risk),
        target=entry * (1 + s * risk * draw(st.floats(0.3, 4))),
        h=draw(st.integers(1, 40)),
        immediate=immediate,
        reference=ref,
    )


def _outcome(frame: BarFrame, o: dc.Order) -> dc.Outcome | None:
    opens, closes = _times(frame)
    last = None if frame.session is None else sh.session_last(frame)
    return dc.outcome(frame, opens, closes, last, o)


def _scramble(frame: BarFrame, keep: np.ndarray, seed: int) -> BarFrame:
    """``frame`` with every bar outside ``keep`` replaced by noise (times kept)."""
    rng = np.random.default_rng(seed)
    noise = np.exp(rng.normal(0, 0.05, len(frame)))

    def mix(x: np.ndarray) -> np.ndarray:
        return np.where(keep, x, x * noise)

    hi, lo = mix(frame.high), mix(frame.low)
    return replace(
        frame,
        open=mix(frame.open),
        high=np.maximum(hi, lo),
        low=np.minimum(hi, lo),
        close=mix(frame.close),
    )


@settings(max_examples=60, deadline=None)
@given(data=st.data())
def test_an_outcome_reads_no_bar_before_the_decision_or_after_its_exit(data: st.DataObject) -> None:
    frame = data.draw(frames())
    o = data.draw(orders(frame))
    got = _outcome(frame, o)
    if got is None:
        return
    opens, closes = _times(frame)
    read = (opens > o.time) & (closes <= got.known_at)
    other = _scramble(frame, read, data.draw(st.integers(0, 1000)))
    assert _outcome(other, o) == got


@settings(max_examples=60, deadline=None)
@given(data=st.data())
def test_a_joined_outcome_never_changes_when_later_bars_arrive(data: st.DataObject) -> None:
    frame = data.draw(frames())
    o = data.draw(orders(frame))
    k = data.draw(st.integers(1, len(frame) - 1))
    early = _outcome(frame.take(slice(0, k + 1)), o)
    if early is not None:
        assert _outcome(frame, o) == early


@settings(max_examples=100, deadline=None)
@given(
    rows=st.lists(
        st.tuples(st.integers(0, 1000), st.integers(1, 300), st.booleans()), min_size=1, max_size=60
    ),
    cut=st.integers(0, 60),
)
def test_the_constant_reads_no_later_outcome(rows: list[tuple[int, int, bool]], cut: int) -> None:
    scored = sorted(
        (dc.Scored(t, t + lag, 0.5, None, int(hit)) for t, lag, hit in rows), key=lambda r: r.time
    )
    full = dc.constants(scored)
    head = scored[: min(cut, len(scored))]
    if head:
        # the outcomes known after the last decision kept cannot reach it
        np.testing.assert_array_equal(dc.constants(head), full[: len(head)])


@settings(max_examples=100, deadline=None)
@given(hits=st.lists(st.booleans(), min_size=1, max_size=80), bins=st.integers(2, 20))
def test_a_perfect_forecast_scores_zero(hits: list[bool], bins: int) -> None:
    rows = [dc.Scored(i, i, float(h), float(h), int(h)) for i, h in enumerate(hits)]
    s = dc.scores(rows, bins, 1, 1, 1.96)
    assert s.user.brier == 0.0
    assert s.model.brier == 0.0
    assert s.user.brier_constant is not None
    assert s.user.brier_constant >= 0
