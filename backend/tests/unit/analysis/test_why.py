"""DT12 by hand and by property (``app.analysis.why``, ADR 0132): the calibration's inverse (a
flat isotonic step is a range, always/never, Platt with a < 0), the roots, the scan's flip (just
before one decision, just after the other, or none), the stop where another limit binds, and the
check's rules agreeing with the verdict."""

from __future__ import annotations

import math
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import calibration as cb
from app.analysis import position_size as ps
from app.analysis import pre_trade as pt
from app.analysis import why as wy
from app.models.settings import CheckSettings, SizingSettings
from app.models.symbols import SymbolInfo

NY = ZoneInfo("America/New_York")


def iso(x: list[float], y: list[float]) -> cb.Calibrator:
    return cb.Calibrator("isotonic", cb.Isotonic(np.array(x), np.array(y)))


def logit(s: float) -> float:
    return math.log(s / (1 - s))


# --- the calibration's inverse ------------------------------------------------------------------


def test_a_threshold_inside_a_rising_segment_is_a_point() -> None:
    cal = iso([0.2, 0.4, 0.8], [0.1, 0.3, 0.7])
    c = wy.crossing(cal, 0.5)
    assert c.kind == "point"
    s = 1 / (1 + math.exp(-c.lo))
    assert float(cal(np.array([s]))[0]) == pytest.approx(0.5, abs=1e-12)
    assert c.lo == pytest.approx(logit(0.6))


def test_a_threshold_on_a_flat_step_is_a_range() -> None:
    cal = iso([0.2, 0.4, 0.6, 0.8], [0.1, 0.5, 0.5, 0.9])
    c = wy.crossing(cal, 0.5)
    assert c.kind == "range"
    assert c.lo == pytest.approx(logit(0.4))
    assert c.hi == pytest.approx(logit(0.6))
    for s in (0.4, 0.5, 0.6):  # the whole step meets the threshold
        assert float(cal(np.array([s]))[0]) == pytest.approx(0.5)


def test_a_flat_last_step_runs_to_infinity() -> None:
    c = wy.crossing(iso([0.2, 0.5, 0.8], [0.1, 0.6, 0.6]), 0.6)
    assert c.kind == "range"
    assert c.lo == pytest.approx(logit(0.5))
    assert c.hi == math.inf


def test_always_and_never() -> None:
    cal = iso([0.2, 0.8], [0.3, 0.7])
    assert wy.crossing(cal, 0.3).kind == "always"  # the lowest level already reaches
    assert wy.crossing(cal, 0.71).kind == "never"
    platt = cb.Calibrator("platt", cb.Platt(1.0, 0.0))
    assert wy.crossing(platt, 1e-6).kind == "always"
    assert wy.crossing(platt, 1 - 1e-6).kind == "never"


def test_platt_with_a_negative_slope_reaches_below_the_point() -> None:
    cal = cb.Calibrator("platt", cb.Platt(-0.8, 0.3))
    c = wy.crossing(cal, 0.55)
    assert c.kind == "point"
    assert not c.rising
    p = [float(cal(np.array([1 / (1 + math.exp(-(c.lo + d)))]))[0]) for d in (-0.01, 0.01)]
    assert wy.reaches(p[0], 0.55)
    assert not wy.reaches(p[1], 0.55)


@settings(max_examples=200, deadline=None)
@given(
    st.lists(st.floats(0.01, 0.99), min_size=2, max_size=8, unique=True),
    st.lists(st.floats(0.0, 1.0), min_size=8, max_size=8),
    st.floats(0.01, 0.99),
)
def test_the_isotonic_crossing_brackets_the_threshold(
    knots: list[float], raw: list[float], threshold: float
) -> None:
    x = sorted(knots)
    y = sorted(raw[: len(x)])
    cal = iso(x, y)
    c = wy.crossing(cal, threshold)
    if c.kind == "always":
        assert y[0] >= threshold
        return
    if c.kind == "never":
        assert y[-1] < threshold
        return
    s_lo = 1 / (1 + math.exp(-c.lo))
    assert wy.reaches(float(cal(np.array([s_lo]))[0]) + 1e-12, threshold)
    below = s_lo - 1e-6
    if below > 0:
        assert not wy.reaches(float(cal(np.array([below]))[0]), threshold)


# --- the roots ----------------------------------------------------------------------------------


COEF = st.floats(-5, 5).filter(lambda v: v == 0 or abs(v) > 1e-6)  # beta / scale, not subnormal


@settings(max_examples=300, deadline=None)
@given(COEF, COEF, COEF)
def test_quadratic_roots_are_roots(a: float, b: float, c: float) -> None:
    for u in wy.quadratic_roots(a, b, c):
        scale = max(1.0, abs(a) * u * u, abs(b * u), abs(c))
        assert abs(a * u * u + b * u + c) <= 1e-9 * scale
    if a != 0 and b * b - 4 * a * c > 1e-6:
        assert len(wy.quadratic_roots(a, b, c)) == 2


def test_quadratic_roots_without_real_roots_and_linear() -> None:
    assert wy.quadratic_roots(1.0, 0.0, 1.0) == []
    assert wy.quadratic_roots(0.0, 2.0, -1.0) == [0.5]
    assert wy.quadratic_roots(0.0, 0.0, 1.0) == []


# --- the scan -----------------------------------------------------------------------------------


@settings(max_examples=300, deadline=None)
@given(
    st.floats(-10, 10),
    st.floats(-10, 10),
    st.floats(-10, 10),
    st.floats(1e-6, 0.1),
    st.integers(4, 60),
)
def test_just_before_the_flip_one_decision_just_after_the_other(
    x0: float, edge: float, end: float, tol: float, steps: int
) -> None:
    def decide(x: float) -> bool:
        return x >= edge

    now = decide(x0)
    flip = wy.scan(decide, x0, end, now, steps, tol)
    lo, hi = min(x0, end), max(x0, end)
    if flip is None:  # the edge is not between the actual value and the end
        assert not (lo < edge <= hi) or decide(end) == now
        return
    assert decide(flip.before) == now
    assert decide(flip.at) != now
    assert abs(flip.at - flip.before) <= tol * (1 + 1e-12) or flip.at == np.nextafter(
        flip.before, flip.at
    )
    assert lo <= flip.at <= hi


def test_the_scan_takes_the_nearest_of_two_flips() -> None:
    def inside(x: float) -> bool:
        return 1.0 <= x <= 2.0

    flip = wy.scan(inside, 0.0, 4.0, False, 40, 1e-6)
    assert flip is not None
    assert flip.at == pytest.approx(1.0, abs=1e-6)


def test_no_flip_on_the_grid_is_none() -> None:
    assert wy.scan(lambda x: x > 100, 0.0, 10.0, False, 40, 1e-6) is None


# --- the size -----------------------------------------------------------------------------------


def _risk_kind(sized: ps.Size) -> str | None:
    if sized.binding is None:
        return None
    return "risk" if sized.binding in wy.RISK_ROWS else "price"


@settings(max_examples=200, deadline=None)
@given(
    st.sampled_from([1, -1]),
    st.floats(5, 500),
    st.floats(0.002, 0.2),
    st.floats(0.2, 3),
    st.floats(1e3, 1e5),
)
def test_the_binding_kind_changes_at_the_stop_flip(
    side: int, price: float, gap: float, max_loss_pct: float, cash: float
) -> None:
    s = SizingSettings(account=1e5, max_loss_pct=max_loss_pct, min_reward_risk=0.01)
    target = price * (1 + side)

    def sized_at(stop: float) -> ps.Size:
        return ps.size(side=side, entry=price, stop=stop, target=target, fresh=None,
                       immediate=False, account=1e5, cash=cash, s=s, edge=None,
                       fractional=True)  # fmt: skip

    stop = price * (1 - side * gap)
    flip = wy.stop_flip(sized_at(stop), stop, side)
    assert flip.now == _risk_kind(sized_at(stop))
    if flip.stop is None or flip.risk is None:
        return
    near = 1e-6 * flip.risk
    closer = sized_at(flip.stop + side * near)  # a smaller risk a unit: the value rows bind
    farther = sized_at(flip.stop - side * near)
    if (flip.stop - side * near - price) * side < 0:
        assert _risk_kind(closer) == "price"
        assert _risk_kind(farther) == "risk"


def test_no_value_limit_on_means_no_stop_flip() -> None:
    sized = ps.Size(100.0, 2.0, 10, "max_loss", (ps.Row("max_loss", 100.0, 10),), None,
                    ps.Ladder("thin", 1.0, ()), None, False)  # fmt: skip
    flip = wy.stop_flip(sized, 90.0, 1)
    assert flip.stop is None
    assert flip.why == "no limit of the other kind is on"


def test_the_stop_for_the_minimum_reward_risk() -> None:
    assert wy.stop_for_reward_risk(100.0, 106.0, 1, 1.5) == pytest.approx(96.0)
    assert wy.stop_for_reward_risk(100.0, 94.0, -1, 2.0) == pytest.approx(103.0)
    assert wy.stop_for_reward_risk(100.0, 99.0, 1, 1.5) is None  # the target is on the wrong side


# --- the check's rules --------------------------------------------------------------------------

INFO = SymbolInfo(symbol="AAPL", display="AAPL", name="AAPL", type="stock", group="G",
                  exchange="NASDAQ")  # fmt: skip
NOW = datetime.fromisoformat("2026-12-04T11:00").replace(tzinfo=NY).timestamp()
SHOWN: dict[str, str] = {"closed": "window", "no_price": "price_age"}


@settings(max_examples=200, deadline=None)
@given(
    st.floats(10, 50),  # units
    st.floats(0.5, 5),  # the stop's gap
    st.floats(0.5, 8),  # the target's gap
    st.one_of(st.none(), st.floats(0, 3600)),  # the price's age
    st.integers(0, 6),  # today's other entries
    st.booleans(),  # one of them the same symbol and side
    st.booleans(),  # that one a trade closed today (no duplicate, DT-D2)
    st.floats(0.1, 1.0),  # the ladder's cap
    st.one_of(st.none(), st.floats(-0.1, 0.2)),  # Kelly
)
def test_the_rules_agree_with_the_verdict(
    units: float,
    gap: float,
    reward: float,
    age: float | None,
    others: int,
    same: bool,
    shut: bool,
    cap: float,
    kelly: float | None,
) -> None:
    ticket = pt.Ticket("AAPL", 1, 100.0, 100.0 - gap, 100.0 + reward, units, age, kelly=kelly,
                       cap=cap)  # fmt: skip
    entries = [
        pt.Entry(
            "AAPL" if same and i == 0 else f"X{i}",
            1,
            50.0,
            49.0,
            10.0,
            True,
            10.0,
            closed=shut and i == 0,
        )
        for i in range(others)
    ]
    sizing, check = SizingSettings(), CheckSettings()
    verdict = pt.check(ticket, entries, INFO, NOW, 10_000, sizing, check)
    window = pt.window(INFO, NOW, check)
    out = wy.rules(ticket, entries, window, 10_000, sizing, check, verdict)
    by_code = {r.code: r for r in out}
    for reason in verdict.reasons:
        rule = by_code[SHOWN.get(reason.code, reason.code)]
        assert rule.state == ("block" if reason.block else "warn")
    flagged = {SHOWN.get(r.code, r.code) for r in verdict.reasons}
    for rule in out:
        if rule.code not in flagged:
            assert rule.state in ("pass", "off", "unchecked")
    for rule in out:
        if rule.state == "pass" and rule.margin is not None and rule.note is None:
            assert rule.margin >= -1e-9 * max(1.0, abs(rule.threshold or 0))


def test_an_exit_is_shown_first() -> None:
    ticket = pt.Ticket("AAPL", 1, 100.0, 98.0, 104.0, 25.0, 30.0)
    verdict = pt.Verdict(True, True, (), 50.0, 50.0, 50.0)
    out = wy.rules(ticket, [], "always", 10_000, SizingSettings(), CheckSettings(), verdict)
    assert out[0].code == "exit"
    assert out[0].state == "warn"
    window = next(r for r in out if r.code == "window")
    assert window.note == "a coin trades all day"


def test_a_zero_size_on_an_exit_is_a_warning_as_the_check_says() -> None:
    """DT16's review (ADR 0140): on an exit every reason only warns, but the card's size rule said
    "block" for a size of 0, so the card disagreed with the check."""
    ticket = pt.Ticket("AAPL", 1, 100.0, 98.0, 104.0, 0.0, 30.0)
    warned = pt.Reason("max_loss", False, "Over the max loss", "Smaller")
    verdict = pt.Verdict(True, True, (warned,), 0.0, 0.0, 0.0)
    out = wy.rules(ticket, [], "always", 10_000, SizingSettings(), CheckSettings(), verdict)
    assert next(r for r in out if r.code == "size").state == "warn"


def test_a_stop_flip_past_the_reward_risk_stop_is_none() -> None:
    """DT16's review (DT-D5, ADR 0140): past the stop where reward:risk refuses the size is 0, so
    a flip there names a stop that sizes nothing."""
    sized = ps.Size(100.0, 2.0, 10, "max_loss",
                    (ps.Row("max_loss", 100.0, 10), ps.Row("cash", 2_000.0, 20)), None,
                    ps.Ladder("thin", 1.0, ()), None, False)  # fmt: skip
    assert wy.stop_flip(sized, 90.0, 1).stop == pytest.approx(95.0)
    refused = wy.stop_flip(sized, 90.0, 1, refuse_at=96.0)  # reward:risk refuses past 96
    assert (refused.stop, refused.risk) == (None, pytest.approx(5.0))
    assert refused.why == "reward:risk refuses first: at that stop the size is 0"
    assert wy.stop_flip(sized, 90.0, 1, refuse_at=94.0).stop == pytest.approx(95.0)
