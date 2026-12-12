"""A drawing's line for its alert (LP5, ADR 0154): hand vectors (linear and log, across a weekend,
before the first anchor and past the end), the channel's edges and the rectangle, and the
vectorised code against the scalar golden model on every bar."""

from __future__ import annotations

import math
from datetime import UTC, datetime

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import drawing_line as dl
from app.models.bars import Interval
from tests.golden import drawing_line_model as gold

RTOL, ATOL = 1e-9, 1e-12


def day(d: int, hour: int = 0) -> int:
    return int(datetime(2026, 11, d, hour, tzinfo=UTC).timestamp())


#: Monday 16 to Friday 20 November 2026, then Monday 23 (a weekend between bars 4 and 5).
TIMES = np.array([day(d) for d in (16, 17, 18, 19, 20, 23)], dtype=np.float64)


def test_the_logical_index_is_anchors_ts() -> None:
    got = dl.logical(
        TIMES, np.array([day(16), day(18, 12), day(20, 12), day(21), day(15), day(25)])
    )
    want = [0.0, 2.5, 4 + 0.5 / 3, 4 + 1 / 3, -1.0, 5 + 2 / 3]
    np.testing.assert_allclose(got, want, rtol=RTOL, atol=ATOL)


def test_the_bar_of_now_is_the_bar_on_screen() -> None:
    assert dl.bar_of(TIMES, day(20, 15), Interval.D1) == 4
    assert dl.bar_of(TIMES, day(23, 15), Interval.D1) == 5
    # Monday before its bar is cached: the next bar, not three bars of wall clock.
    assert dl.bar_of(TIMES[:5], day(23, 15), Interval.D1) == 5
    hourly = np.array([day(20, 19), day(20, 20)], dtype=np.float64)
    assert dl.bar_of(hourly, day(20, 20) + 1800, Interval.H1) == 1
    assert dl.bar_of(hourly, day(23, 15), Interval.H1) == 2
    monthly = np.array([day(1), datetime(2026, 12, 1, tzinfo=UTC).timestamp()])
    assert dl.bar_of(monthly, datetime(2026, 12, 31, tzinfo=UTC).timestamp(), Interval.M1) == 1
    assert dl.bar_of(monthly, datetime(2027, 1, 2, tzinfo=UTC).timestamp(), Interval.M1) == 2


def shape(
    kind: str, points: list[tuple[int, float]], *, log: bool = False, edge: str | None = None
) -> dl.Line | dl.Zone:
    return dl.shape(kind, points, TIMES, log=log, edge=edge)


def price(s: dl.Line | dl.Zone, x: float) -> float:
    assert isinstance(s, dl.Line)
    return float(s.price(np.array([x]))[0])


def test_a_horizontal_line_and_ray() -> None:
    flat = shape("horizontal_line", [(day(18), 101.5)])
    assert price(flat, -3) == price(flat, 50) == 101.5
    ray = shape("horizontal_ray", [(day(18), 101.5)])
    assert ray.status(1) == "before"
    assert math.isnan(price(ray, 1))
    assert (ray.status(2), price(ray, 9)) == ("active", 101.5)


def test_a_trend_line_between_its_anchors_then_expired() -> None:
    line = shape("trend_line", [(day(16), 100.0), (day(18), 110.0)])
    assert price(line, 1) == pytest.approx(105, rel=RTOL)
    assert (line.status(-1), line.status(0), line.status(2), line.status(3)) == (
        "before", "active", "active", "ended",
    )  # fmt: skip
    assert math.isnan(price(line, 3))
    assert line.end == 2
    backwards = shape("trend_line", [(day(18), 110.0), (day(16), 100.0)])  # drawn right to left
    assert price(backwards, 1) == pytest.approx(105, rel=RTOL)
    assert backwards.status(3) == "ended"


def test_a_ray_across_the_weekend_in_bars_not_in_days() -> None:
    ray = shape("ray", [(day(16), 100.0), (day(20), 120.0)])  # 5 a bar
    assert price(ray, 5) == pytest.approx(125, rel=RTOL)  # Monday: one bar on, not three days
    assert price(ray, 7.5) == pytest.approx(137.5, rel=RTOL)
    assert ray.status(-1) == "before"


def test_an_extended_line_before_its_first_anchor() -> None:
    line = shape("extended_line", [(day(17), 105.0), (day(18), 110.0)])
    assert price(line, -1) == pytest.approx(95, rel=RTOL)
    assert line.status(-100) == line.status(100) == "active"


def test_a_log_chart_line_is_straight_in_log_price() -> None:
    line = shape("ray", [(day(16), 100.0), (day(18), 121.0)], log=True)
    assert price(line, 1) == pytest.approx(110, rel=RTOL)
    assert price(line, 4) == pytest.approx(146.41, rel=RTOL)
    linear = shape("ray", [(day(16), 100.0), (day(18), 121.0)])
    assert price(linear, 1) == pytest.approx(110.5, rel=RTOL)


def test_a_log_line_too_steep_for_a_float_is_infinite_without_a_warning() -> None:
    times = np.array([1.7e9, 1.7e9 + 60])
    ray = dl.shape("ray", [(int(times[0]), 0.25), (int(times[0]) + 1, 5.0)], times, log=True)
    assert price(ray, 4.0) == math.inf  # pytest makes a RuntimeWarning fail
    end = dl.shape("trend_line", [(int(times[0]), 0.25), (int(times[0]) + 1, 5.0)], times, log=True)
    assert math.isnan(price(end, 4.0))  # past its end: no exp at all
    assert gold.line_price((0, 0.25), (1 / 60, 5.0), 4, log=True, start=0, end=math.inf) == math.inf


def test_the_channels_two_edges() -> None:
    points = [(day(16), 100.0), (day(18), 110.0), (day(17), 95.0)]  # C 10 under A-B
    upper = shape("parallel_channel", points, edge="upper")
    lower = shape("parallel_channel", points, edge="lower")
    assert price(upper, 2) == pytest.approx(110, rel=RTOL)
    assert price(lower, 2) == pytest.approx(100, rel=RTOL)
    assert price(lower, 0) == pytest.approx(90, rel=RTOL)
    assert upper.status(3) == lower.status(3) == "ended"  # drawn as segments
    above = [(day(16), 100.0), (day(18), 110.0), (day(17), 115.0)]
    assert price(shape("parallel_channel", above, edge="upper"), 2) == pytest.approx(120)
    logs = [(day(16), 100.0), (day(18), 121.0), (day(17), 99.0)]
    assert price(shape("parallel_channel", logs, edge="lower", log=True), 2) == pytest.approx(
        121 * 99 / 110, rel=RTOL
    )


def test_a_rectangle_is_a_zone_in_its_time_span() -> None:
    zone = shape("rectangle", [(day(19), 80.0), (day(17), 90.0)])
    assert isinstance(zone, dl.Zone)
    assert (zone.low, zone.high, zone.start, zone.end) == (80.0, 90.0, 1.0, 3.0)
    assert (zone.status(0.5), zone.status(2), zone.status(3.5)) == ("before", "active", "ended")
    assert [zone.inside(p) for p in (80.0, 90.0, 90.01)] == [True, True, False]


@pytest.mark.parametrize(
    ("kind", "points", "edge", "says"),
    [
        ("trend_line", [(day(17), 1.0), (day(17), 2.0)], None, "same bar"),
        ("ray", [(day(18), 1.0), (day(16), 2.0)], None, "into the past"),
        ("parallel_channel", [(day(16), 1.0), (day(18), 2.0), (day(17), 3.0)], None, "edge"),
        ("fib_retracement", [(day(16), 1.0), (day(18), 2.0)], None, "alert"),
    ],
)
def test_lines_an_alert_cannot_follow(
    kind: str, points: list[tuple[int, float]], edge: str | None, says: str
) -> None:
    with pytest.raises(dl.ShapeError, match=says):
        shape(kind, points, edge=edge)


def test_no_bars_no_line() -> None:
    with pytest.raises(dl.ShapeError, match="bars"):
        dl.shape("ray", [(day(16), 1.0), (day(18), 2.0)], np.array([]), log=False)


steps = st.floats(min_value=60, max_value=8 * 86_400, allow_nan=False)
prices = st.floats(min_value=0.01, max_value=1e5, allow_nan=False)


@settings(max_examples=200, deadline=None)
@given(
    gaps=st.lists(steps, min_size=1, max_size=40),
    picks=st.lists(st.floats(min_value=-0.3, max_value=1.3), min_size=3, max_size=3),
    pa=prices,
    pb=prices,
    log=st.booleans(),
    kind=st.sampled_from(["trend_line", "ray", "extended_line"]),
)
def test_the_line_on_every_bar_against_the_scalar_model(
    gaps: list[float], picks: list[float], pa: float, pb: float, log: bool, kind: str
) -> None:
    times = np.concatenate([[1.7e9], 1.7e9 + np.cumsum(gaps)])
    span = times[-1] - times[0]
    ta, tb, tq = (int(times[0] + p * span) for p in picks)
    probes = np.concatenate([times, [tq, ta, tb]])
    np.testing.assert_allclose(
        dl.logical(times, probes),
        [gold.time_to_logical(list(times), float(t)) for t in probes],
        rtol=RTOL,
        atol=ATOL,
    )
    xa, xb = gold.time_to_logical(list(times), ta), gold.time_to_logical(list(times), tb)
    if xa == xb or (kind == "ray" and xb < xa):
        with pytest.raises(dl.ShapeError):
            dl.shape(kind, [(ta, pa), (tb, pb)], times, log=log)
        return
    line = dl.shape(kind, [(ta, pa), (tb, pb)], times, log=log)
    assert isinstance(line, dl.Line)
    start, end = {
        "trend_line": (min(xa, xb), max(xa, xb)),
        "ray": (xa, math.inf),
        "extended_line": (-math.inf, math.inf),
    }[kind]
    xs = np.arange(-3.0, len(times) + 3.0)
    want = [gold.line_price((xa, pa), (xb, pb), x, log=log, start=start, end=end) for x in xs]
    np.testing.assert_allclose(line.price(xs), want, rtol=RTOL, atol=ATOL)
