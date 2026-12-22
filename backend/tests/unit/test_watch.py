"""NT2's engine (``app.analysis.watch``): the verdict of every bar against LP9's ``judge`` on the
bars up to it, no lookahead, the firing's state machine by hand and against a scalar model."""

from __future__ import annotations

from typing import Any, get_args

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from app.analysis.conditions import Op
from app.analysis.screen import judge
from app.analysis.watch import WatchState, describe, step, tail_bars, verdicts
from app.models.bars import BarFrame, FloatArray
from app.models.screens import FilterGroup, FilterRow, GroupOp, ScreenFilters, ScreenOperand

OPS: list[Op] = ["lt", "gt", "crosses_above", "crosses_below", "eq"]


def frame_of(close: FloatArray) -> BarFrame:
    n = len(close)
    return BarFrame.from_columns(
        time=np.arange(n) * 86_400, open=close, high=close, low=close, close=close,
        volume=np.ones(n),
    )  # fmt: skip


@st.composite
def series(draw: st.DrawFn, n: int) -> FloatArray:
    """Whole numbers (so equalities and crosses happen) with NaN runs (warm-ups, gaps)."""
    x = draw(arrays(np.float64, n, elements=st.integers(0, 4).map(float)))
    gaps = draw(arrays(np.bool_, n, elements=st.sampled_from([False, False, False, True])))
    x[gaps] = np.nan
    return x


@st.composite
def side(draw: st.DrawFn) -> ScreenOperand:
    kind = draw(st.sampled_from(["a", "b", "price", "value"]))
    ago = draw(st.integers(0, 3))
    if kind == "value":
        return ScreenOperand(value=float(draw(st.integers(0, 4))))
    if kind == "price":
        return ScreenOperand(field="price", ago=ago)
    return ScreenOperand(indicator=0, output=kind, ago=ago)


@st.composite
def groups(draw: st.DrawFn) -> list[FilterGroup]:
    out: list[FilterGroup] = []
    for _ in range(draw(st.integers(1, 3))):
        rows = [
            draw(latch())
            if draw(st.booleans())
            else FilterRow(left=draw(side()), op=draw(st.sampled_from(OPS)), right=draw(side()))
            for _ in range(draw(st.integers(1, 3)))
        ]
        op: GroupOp = draw(st.sampled_from(get_args(GroupOp)))
        if op == "at_least":
            out.append(FilterGroup(op="at_least", k=draw(st.integers(1, len(rows))), rows=rows))
        elif op == "score":
            weights = [draw(st.sampled_from([0.1, 0.7, 1.0, 2.0])) for _ in rows]
            weights[-1] *= draw(st.sampled_from([1, -1])) if len(rows) > 1 else 1
            rows = [r.model_copy(update={"weight": w}) for r, w in zip(rows, weights, strict=True)]
            most = sum(w for w in weights if w > 0)
            threshold = draw(st.sampled_from([0.1, 0.5, 1.0])) * most
            out.append(FilterGroup(op="score", threshold=round(threshold, 9), rows=rows))
        else:
            out.append(FilterGroup(op=op, rows=rows))
    return out


@st.composite
def latch(draw: st.DrawFn) -> FilterRow:
    """A Schmitt row (LK7): ``a < 1 until > 3``, or its mirror."""
    x = ScreenOperand(indicator=0, output="a", ago=draw(st.integers(0, 2)))
    low, high = sorted(draw(st.sets(st.integers(0, 4), min_size=2, max_size=2)))
    if draw(st.booleans()):
        return FilterRow(left=x, op="lt", right=ScreenOperand(value=low), until=high)
    return FilterRow(left=x, op="gt", right=ScreenOperand(value=high), until=low)


def _outputs(a: FloatArray, b: FloatArray, close: FloatArray) -> list[dict[str, FloatArray]]:
    return [{"a": a, "b": b}, {"price": close}]


def _cut(outputs: list[dict[str, FloatArray]], k: int) -> list[dict[str, FloatArray]]:
    return [{name: v[: k + 1] for name, v in o.items()} for o in outputs]


@given(st.integers(2, 40).flatmap(lambda n: st.tuples(series(n), series(n), series(n))), groups())
def test_every_bar_matches_judge_on_the_bars_up_to_it(
    abc: tuple[FloatArray, FloatArray, FloatArray], rule: list[FilterGroup]
) -> None:
    a, b, close = abc
    close = np.nan_to_num(close, nan=2.0) + 1  # a price is never NaN
    frame = frame_of(close)
    outputs = _outputs(a, b, close)
    got = verdicts(rule, frame, outputs)
    for k in range(len(frame)):
        want = judge(rule, frame.take(slice(0, k + 1)), _cut(outputs, k)).passed
        assert got[k] == {True: 1, False: 0, None: -1}[want], k
        # no lookahead: the bars after k never change bar k's verdict
        prefix = verdicts(rule, frame.take(slice(0, k + 1)), _cut(outputs, k))
        assert prefix[k] == got[k]


def test_no_groups_is_true_on_every_bar() -> None:
    frame = frame_of(np.ones(3) + 1)
    assert verdicts([], frame, [{}]).tolist() == [1, 1, 1]


# ---------------------------------------------------------------------------- the firing


def _run(v: list[int], **knobs: Any) -> tuple[WatchState, list[int]]:
    defaults: dict[str, Any] = {"trigger": "rearm", "rearm_bars": 3, "cooldown": 0}
    return step(v, WatchState(checked=0), **(defaults | knobs))


def test_an_edge_fires_once_and_a_long_state_does_not_ring() -> None:
    assert _run([0, 1, 1, 1, 1])[1] == [1]


def test_rearm_waits_for_n_false_bars() -> None:
    #           0  1  2  3  4  5  6  7  8  9
    v = [0, 1, 0, 0, 1, 0, 0, 0, 1, 1]
    assert _run(v)[1] == [1, 8]  # bar 4's edge came after two false bars only
    assert _run(v, rearm_bars=2)[1] == [1, 4, 8]
    assert _run(v, trigger="every")[1] == [1, 4, 8]


def test_undecided_bars_neither_fire_nor_count_as_false() -> None:
    assert _run([0, 1, 0, -1, -1, 0, 1])[1] == [1]  # two false bars, not four
    assert _run([0, 1, 0, -1, 0, 0, 1])[1] == [1, 6]
    assert _run([1, -1, 1])[1] == [0]  # one edge: a gap inside a true state is not a second
    assert _run([0, -1, 1])[1] == [2]  # false, then (after a gap) true: an edge


def test_a_true_first_bar_is_an_edge_from_the_empty_state() -> None:
    state, fired = _run([1])
    assert fired == [0]  # met starts false: the first true bar is an edge
    assert state.met
    assert not state.armed


def test_the_cooldown_swallows_edges() -> None:
    v = [0, 1, 0, 1, 0, 1, 0, 1]
    assert _run(v, trigger="every", cooldown=3)[1] == [1, 5]
    assert _run(v, trigger="every", cooldown=1)[1] == [1, 3, 5, 7]


def test_history_never_fires_and_the_state_carries_on() -> None:
    state, fired = _run([0, 1, 1], fire=False)
    assert fired == []
    assert state.met
    assert not state.armed
    later, fired = step([1, 0, 1], state, trigger="rearm", rearm_bars=3, cooldown=0)
    assert fired == []  # still disarmed: one false bar only
    assert later.false_run == 0
    assert later.met


def _golden(
    v: list[int], state: WatchState, trigger: str, n: int, k_cool: int
) -> tuple[list[int], tuple[bool, bool, int]]:
    """A scalar model with the cooldown as the bar of the last firing."""
    met, armed, run = state.met, state.armed, state.false_run
    last = state.cool - k_cool - 1  # bar k is cooling while k - last <= k_cool
    fires: list[int] = []
    for k, x in enumerate(v):
        if x == -1:
            continue
        was, met = met, x == 1
        run = 0 if met else run + 1
        armed = armed or run >= n
        if met and not was and k - last > k_cool and (armed or trigger == "every"):
            fires.append(k)
            armed, last = False, k
    return fires, (met, armed, run)


@given(
    st.lists(st.sampled_from([-1, 0, 1]), max_size=60),
    st.sampled_from(["rearm", "every"]),
    st.integers(1, 5),
    st.integers(0, 4),
    st.booleans(),
    st.booleans(),
    st.integers(0, 3),
)
def test_the_state_machine_matches_its_scalar_model(
    v: list[int], trigger: Any, n: int, k_cool: int, met: bool, armed: bool, run: int
) -> None:
    start = WatchState(checked=0, met=met, armed=armed, false_run=run, cool=min(k_cool, 2))
    state, fired = step(v, start, trigger=trigger, rearm_bars=n, cooldown=k_cool)
    want, (w_met, w_armed, w_run) = _golden(v, start, trigger, n, k_cool)
    assert fired == want
    assert (state.met, state.armed, state.false_run) == (w_met, w_armed, w_run)
    # in pieces: the same firings whatever the checks' boundaries (a restart, a late check)
    cut = len(v) // 2
    mid, first = step(v[:cut], start, trigger=trigger, rearm_bars=n, cooldown=k_cool)
    end, second = step(v[cut:], mid, trigger=trigger, rearm_bars=n, cooldown=k_cool)
    assert first + [cut + k for k in second] == fired
    assert end == state


@pytest.mark.parametrize(("lookback", "bars"), [(0, 500), (20, 500), (100, 2000), (999, 5000)])
def test_the_tail(lookback: int, bars: int) -> None:
    assert tail_bars(lookback) == bars


def test_an_undecided_regime_or_sector_reads_a_dash() -> None:
    """A row the bar left undecided (NaN) still names its values: ``—``, never a crash."""
    filters = ScreenFilters(
        groups=[FilterGroup(op="or", rows=[
            FilterRow(left=ScreenOperand(field="regime"), op="eq", right=ScreenOperand(value=1)),
            FilterRow(left=ScreenOperand(field="sector"), op="eq", right=ScreenOperand(value=2)),
        ])]
    )  # fmt: skip
    nan = np.full(3, np.nan)
    text = describe(
        filters, [], [], frame_of(np.ones(3)), [{"regime": nan, "sector": nan}], 2,
        decimals=2, sectors=["Energy", "Tech", "Health"],
    )  # fmt: skip
    assert text == "Regime — = trend OR Sector — = Health"
