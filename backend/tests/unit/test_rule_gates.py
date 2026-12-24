"""LK7 in the rule's form (ADR 0217): the groups "at least k" and score, a row with ``until`` and
the watcher's ``hold_bars``. Each against the language's own function and its scalar golden model,
so the form and the text cannot part; what the models refuse; and what is stored."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from app.analysis.expr_eval import PREFIX, Context, compile_expression
from app.analysis.screen import judge
from app.analysis.watch import (
    MAX_TAIL,
    WatchState,
    bars_short,
    describe,
    holding,
    step,
    tail_bars,
    verdicts,
)
from app.data.alerts import WatcherRule
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.event_research import EventStudyRequest
from app.models.screens import FilterGroup, FilterRow, ScreenFilters, ScreenOperand
from tests.golden import expr_models as g

NAN = float("nan")
Row = dict[str, Any]


def frame_of(close: list[float]) -> BarFrame:
    x = np.array(close)
    return BarFrame.from_columns(
        time=np.arange(len(x), dtype=np.int64) * 86_400,
        open=x, high=x, low=x, close=x, volume=np.ones(len(x)),
    )  # fmt: skip


def expr(text: str, **more: Any) -> Row:
    return {"left": {"expr": text}, **more}


def price(op: str, value: float, **more: Any) -> Row:
    return {"left": {"field": "price"}, "op": op, "right": {"value": value}, **more}


def judged(group: dict[str, Any], frame: BarFrame) -> list[float]:
    """A group's verdict on every bar as a truth, checked against ``judge`` on the last one."""
    g_ = FilterGroup.model_validate(group)
    fields: dict[str, FloatArray] = {"price": frame.close}
    for r in g_.rows:
        for s in r.sides:
            if s.expr is not None:
                fields[PREFIX + s.expr] = compile_expression(s.expr, Interval.D1)(
                    Context(frame, lambda i, p: {})
                )
    v = verdicts([g_], frame, [fields])
    assert judge([g_], frame, [fields]).passed == {1: True, 0: False, -1: None}[int(v[-1])]
    return [NAN if x < 0 else float(x) for x in v]


def text(line: str, frame: BarFrame) -> list[float]:
    return compile_expression(line, Interval.D1)(Context(frame, lambda i, p: {})).tolist()


CLOSES = st.lists(st.integers(1, 9).map(float), min_size=1, max_size=40)
#: Three conditions, the last undecided for five bars and wherever log's value is missing.
THREE = ("close > 5", "rising(close, 1)", "log(lag(close, 5) - 3) > 0.7")


@given(CLOSES, st.integers(1, 3))
def test_an_at_least_group_is_the_languages_at_least(close: list[float], k: int) -> None:
    frame = frame_of(close)
    got = judged({"op": "at_least", "k": k, "rows": [expr(c) for c in THREE]}, frame)
    np.testing.assert_equal(got, text(f"at_least({k}, {', '.join(THREE)})", frame))
    np.testing.assert_equal(got, g.at_least(k, [text(c, frame) for c in THREE]))


@given(CLOSES, st.sampled_from([0.1, 0.8, 1.3, 2.0, 2.8]), st.sampled_from([0.1, -0.7]))
def test_a_score_group_is_the_languages_score(close: list[float], t: float, w: float) -> None:
    frame = frame_of(close)
    weights = (2.0, 0.7, w)
    rows = [expr(c, weight=x) for c, x in zip(THREE, weights, strict=True)]
    if t > sum(x for x in weights if x > 0):
        t = 0.7
    got = judged({"op": "score", "threshold": t, "rows": rows}, frame)
    pairs = ", ".join(f"{c}, {x}" for c, x in zip(THREE, weights, strict=True))
    np.testing.assert_equal(got, text(f"score({pairs}) >= {t}", frame))
    np.testing.assert_equal(got, g.reaches(">=", [text(c, frame) for c in THREE], weights, t))


@given(CLOSES, st.booleans())
def test_a_row_with_until_is_the_languages_schmitt(close: list[float], low: bool) -> None:
    frame = frame_of(close)
    row = price("lt", 3, until=6) if low else price("gt", 6, until=3)
    got = judged({"rows": [row]}, frame)
    on, off = (3, 6) if low else (6, 3)
    np.testing.assert_equal(got, text(f"schmitt(close, {on}, {off})", frame))
    np.testing.assert_equal(got, g.schmitt(close, on, off))


def test_a_noisy_threshold_is_one_edge_with_until() -> None:
    """The reason for the round: RSI around 30 rings four times, and once with ``until``."""
    close = [40.0, 29, 31, 28, 32, 29, 33, 29, 36, 40]
    frame = frame_of(close)
    knobs: dict[str, Any] = {"trigger": "every", "rearm_bars": 1, "cooldown": 0}
    counts: list[int] = []
    for row in (price("lt", 30), price("lt", 30, until=35)):
        groups = [FilterGroup.model_validate({"rows": [row]})]
        v = verdicts(groups, frame, [{"price": frame.close}])
        counts.append(len(step(v, WatchState(checked=0), **knobs)[1]))
    assert counts == [4, 1]


# ------------------------------------------------------------------------------- held for k bars


def _fires(v: list[int], bars: int, **knobs: Any) -> list[int]:
    defaults: dict[str, Any] = {"trigger": "rearm", "rearm_bars": 3, "cooldown": 0}
    a = np.array(v, dtype=np.int8)
    return step(a, WatchState(checked=0), hold=holding(a, bars), **(defaults | knobs))[1]


def test_it_fires_on_the_third_true_bar_in_a_row() -> None:
    #    0  1  2  3  4  5  6  7  8
    v = [0, 1, 1, 0, 1, 1, 1, 1, 1]
    assert _fires(v, 3) == [6]
    assert _fires(v, 1) == [1]  # as before LK7
    assert _fires(v, 6) == []


def test_one_false_bar_does_not_arm_it_again_and_an_undecided_one_restarts_the_count() -> None:
    #    0  1  2  3  4  5  6  7  8  9 10
    v = [1, 1, 0, 1, 1, 0, 0, 0, 1, 1, 1]
    assert _fires(v, 2) == [1, 9]  # bar 4: one false bar only, not three
    assert _fires(v, 2, trigger="every") == [1, 4, 9]
    assert _fires([0, 1, -1, 1, 1], 2) == [4]
    assert _fires([1, 1, -1, 1, 1], 2, trigger="every") == [1]  # no second edge past a gap


def test_the_true_bars_still_needed() -> None:
    def short(v: list[int], bars: int) -> int | None:
        return bars_short(np.array(v, dtype=np.int8), bars)

    assert short([0, 1, 1], 5) == 3
    assert short([1, 1], 3) == 1  # true since the first bar read
    assert short([0, 1, 1], 2) is None  # it has held
    assert short([1, 1, 0], 5) is None  # not true now
    assert short([1, 1, -1], 5) is None
    assert short([0, 1], 1) is None


@given(
    st.lists(st.sampled_from([-1, 0, 1, 1]), max_size=50),
    st.integers(1, 5),
    st.sampled_from(["rearm", "every"]),
    st.integers(1, 4),
    st.integers(0, 3),
)
def test_the_held_state_machine_matches_its_scalar_model(
    v: list[int], bars: int, trigger: Any, n: int, cooldown: int
) -> None:
    met, armed, run, last = False, True, 0, -99
    want: list[int] = []
    for k, x in enumerate(v):
        if x == -1:
            continue
        window = [v[k - i] if k >= i else -1 for i in range(bars)]
        was = met
        if all(y == 1 for y in window):
            met = True
        elif 0 in window:
            met = False
        run = run + 1 if x == 0 else 0
        armed = armed or run >= n
        if met and not was and k - last > cooldown and (armed or trigger == "every"):
            want.append(k)
            armed, last = False, k
    knobs: dict[str, Any] = {"trigger": trigger, "rearm_bars": n, "cooldown": cooldown}
    a = np.array(v, dtype=np.int8)
    held = holding(a, bars)
    end, fired = step(a, WatchState(checked=0), hold=held, **knobs)
    assert fired == want
    assert (end.met, end.armed, end.false_run) == (met, armed, run)
    # in pieces (a check a bar, a restart): the same, as `held` is read off the whole tail
    cut = len(v) // 2
    mid, first = step(a[:cut], WatchState(checked=0), hold=held[:cut], **knobs)
    last_state, second = step(a[cut:], mid, hold=held[cut:], **knobs)
    assert first + [cut + k for k in second] == fired
    assert last_state == end


# --------------------------------------------------------------------- what is refused and stored


@pytest.mark.parametrize(
    ("group", "says"),
    [
        ({"op": "at_least", "rows": [price("gt", 1)]}, "`k` goes with an at_least group"),
        ({"op": "or", "k": 1, "rows": [price("gt", 1)]}, "`k` goes with an at_least group"),
        ({"op": "at_least", "k": 2, "rows": [price("gt", 1)]}, "at least 2 of 1 rows can never"),
        ({"op": "at_least", "k": 0, "rows": [price("gt", 1)]}, "greater than or equal to 1"),
        ({"op": "score", "rows": [price("gt", 1)]}, "`threshold` goes with a score group"),
        ({"threshold": 1, "rows": [price("gt", 1)]}, "`threshold` goes with a score group"),
        ({"rows": [price("gt", 1, weight=2)]}, "`weight` is for the rows of a score group"),
        (
            {"op": "score", "threshold": 3, "rows": [price("gt", 1, weight=2)]},
            "a score of 3 can never be reached: the weights add up to 2",
        ),
        (
            {"op": "score", "threshold": 0, "rows": [price("gt", 1)]},
            "a score of 0 always holds",
        ),
        (
            {"op": "score", "threshold": -1, "rows": [price("gt", 1, weight=-1), price("lt", 5)]},
            "a score of -1 always holds",
        ),
        (
            {"op": "score", "threshold": 1, "rows": [price("gt", 1, weight=1001)]},
            "less than or equal to 1000",
        ),
        ({"rows": [price("lt", 30, until=25)]}, "`until` must be above the row's number"),
        ({"rows": [price("lt", 30, until=30)]}, "`until` must be above the row's number"),
        ({"rows": [price("gt", 70, until=75)]}, "`until` must be below the row's number"),
        ({"rows": [price("eq", 30, until=35)]}, "`until` is for a row that is below or above"),
        ({"rows": [price("crosses_below", 30, until=35)]}, "`until` is for a row that is below"),
        ({"rows": [expr("close > 1", until=3)]}, "`until` is for a row that is below or above"),
        (
            {"rows": [{"left": {"value": 3}, "op": "lt", "right": {"value": 4}, "until": 5}]},
            "",  # refused already: two constants, or `until` with no series
        ),
        (
            {"rows": [{**price("lt", 1), "right": {"field": "sma20"}, "until": 5}]},
            "",
        ),
    ],
)
def test_a_group_that_cannot_mean_anything_is_refused(group: dict[str, Any], says: str) -> None:
    with pytest.raises(ValidationError) as e:
        FilterGroup.model_validate(group)
    assert says in str(e.value)


def test_nothing_new_is_stored_where_nothing_new_is_used() -> None:
    """A document (and a saved screen's hash) from before LK7 reads and writes byte for byte."""
    group = {"op": "and", "rows": [price("gt", 1)]}
    dumped = FilterGroup.model_validate(group).model_dump()
    assert set(dumped) == {"op", "rows"}
    assert set(dumped["rows"][0]) == {"left", "op", "right"}
    rule = {"kind": "watcher", "filters": {"groups": [group]}}
    assert "hold_bars" not in WatcherRule.model_validate(rule).model_dump()
    assert WatcherRule.model_validate({**rule, "hold_bars": 3}).model_dump()["hold_bars"] == 3


def test_the_bars_a_rule_reads() -> None:
    def lookback(row: Row, **more: Any) -> int:
        rule = {"kind": "watcher", "filters": {"groups": [{"rows": [row]}]}, **more}
        return WatcherRule.model_validate(rule).lookback()

    plain = lookback(price("lt", 30))
    assert lookback(price("lt", 30), hold_bars=5) == plain + 4
    assert lookback(price("lt", 30, until=35)) == plain + 99
    assert lookback(price("lt", 30, until=35), hold_bars=5) == plain + 103


@pytest.mark.parametrize(
    ("indicator", "output", "text", "daily"),
    [("rolling_sharpe", "sharpe", "rolling_sharpe(63)", 1280), ("hv", "hv", "hv(length=21)", 500)],
)
def test_a_rule_on_a_yearly_scale_reads_all_it_may(
    indicator: str, output: str, text: str, daily: int
) -> None:
    """LK16, ADR 0252: the scale is the bars a year, measured on the bars read. The tail of the
    indicator's own window moved it by up to a third on 1-minute bars."""
    row = {"left": {"indicator": 0, "output": output}, "op": "gt", "right": {"value": 1}}
    states = [{"name": "Up", "ring": True, "moves": [{"when": f"{text} < 0", "to": "Idle"}]}]
    machine = {"start": [{"when": f"{text} > 0", "to": "Up"}], "states": states}
    rules: list[dict[str, Any]] = [
        {"filters": {"indicators": [{"id": indicator}], "groups": [{"rows": [row]}]}},
        {"filters": {"groups": [{"rows": [{"left": {"expr": f"{text} > 1"}}]}]}},
        {"filters": {}, "machine": machine},
    ]
    for rule in rules:
        for interval, tail in (("5m", MAX_TAIL), ("1D", daily)):
            made = WatcherRule.model_validate({"kind": "watcher", "interval": interval, **rule})
            assert abs(tail_bars(made.lookback()) - tail) <= 40


def test_a_strategys_entry_is_not_held() -> None:
    rule = {"kind": "watcher", "filters": {}, "strategy": {"name": "x"}, "hold_bars": 2}
    with pytest.raises(ValidationError, match=r"hold_bars: a strategy's entry is one bar's signal"):
        WatcherRule.model_validate(rule)


def test_a_sweep_that_leaves_no_band_is_refused() -> None:
    study: dict[str, Any] = {
        "set": {"kind": "symbols", "symbols": ["AAA"]},
        "filters": {"groups": [{"rows": [price("lt", 30, until=35)]}]},
        "sweep": {"group": 0, "row": 0, "values": [25, 30]},
    }
    EventStudyRequest.model_validate(study)
    study["sweep"]["values"] = [30, 35]
    with pytest.raises(ValidationError, match=r"a band before the row's until \(35\)"):
        EventStudyRequest.model_validate(study)


# -------------------------------------------------------------------------------- the message


def test_the_message_names_the_gate_and_every_row() -> None:
    def row(op: Any, value: float, **more: Any) -> FilterRow:
        return FilterRow(
            left=ScreenOperand(field="price"), op=op, right=ScreenOperand(value=value), **more
        )

    filters = ScreenFilters(groups=[
        FilterGroup(op="at_least", k=2, rows=[row("lt", 30, until=35), row("gt", 5), row("gt", 9)]),
        FilterGroup(op="score", threshold=1.5, rows=[row("gt", 5, weight=2), row("gt", 90)]),
    ])  # fmt: skip
    frame = frame_of([33.2])
    said = describe(filters, [], [], frame, [{"price": frame.close}], 0, decimals=2, sectors=[])
    assert said == (
        "at least 2 of 3: Price 33.20 < 30.00 until > 35.00, Price 33.20 > 5.00, "
        "Price 33.20 > 9.00; score of at least 1.50: Price 33.20 > 5.00 [2.00], "
        "Price 33.20 > 90.00 [1.00]"
    )
