"""DT12's cards through the API (ADR 0132), offline on the synthetic e2e universe: the odds card's
terms add up to its log-odds and its p is the response's, the last bar's recompute is the
features' own at the actual bar (identity) and a full recompute's on a moved one (the tail misses
nothing), the size card's arithmetic is the rows', and neither card changes another number."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.analysis import calibration as cb
from app.analysis import why as wy
from app.analysis.volatility import unit_volatility
from app.api import odds as odds_api
from app.api import odds_why as ow
from app.indicators.catalog import CATALOG
from app.models.settings import WhySettings
from tests.api import test_trade_size as ts
from tests.api.test_odds import run

Captured = dict[str, Any]
api = ts.api  # the fixture, by its name


def capture(monkeypatch: pytest.MonkeyPatch) -> Captured:
    """The arguments ``post_odds`` hands the card, kept for the test."""
    seen: Captured = {}
    real = ow.explain

    def spy(*args: Any) -> ow.OddsExplain | None:
        seen["args"] = args
        return real(*args)

    monkeypatch.setattr(odds_api, "explain", spy)
    return seen


def test_the_odds_card_adds_up(e2e_client: TestClient) -> None:
    body = run(e2e_client)
    card = body["explain"]
    assert card is not None
    total = math.fsum(
        [card["intercept"]]
        + [t["term"] for t in card["terms"]]
        + [f["term"] for f in card["flags"]]
    )
    assert total == pytest.approx(card["log_odds"], rel=1e-9, abs=1e-12)
    assert card["p_raw"] == pytest.approx(1 / (1 + math.exp(-card["log_odds"])), rel=1e-9)
    assert card["p"] == pytest.approx(body["p"], rel=1e-12)
    assert card["threshold"] == pytest.approx(body["break_even"], rel=1e-12)
    assert card["reaches"] == (card["p"] >= card["threshold"])
    assert card["calibration"]["kind"] == body["calibration"]
    kept = {s["id"] for s in body["sources"] if s["status"] == "kept"}
    assert {t["source"] for t in card["terms"]} <= kept
    for s in card["searches"]:
        for flip in (s["below"], s["above"]):
            if flip is not None:
                assert s["low"] <= flip["at"] <= s["high"]


def test_too_few_events_give_no_card(e2e_client: TestClient) -> None:
    body = run(e2e_client, settings={"min_events": 10_000})
    assert body["p"] is None
    assert body["explain"] is None
    assert body["why"]


def test_the_card_changes_no_other_number(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    with_card = run(e2e_client)

    def none(*_: object) -> None:
        return None

    monkeypatch.setattr(odds_api, "explain", none)
    without = run(e2e_client)
    with_card.pop("explain")
    without.pop("explain")
    assert with_card == without


def test_the_last_bars_recompute(e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    seen = capture(monkeypatch)
    run(e2e_client)
    d, h, row, _, _, _, enters, setup = seen["args"]
    assert d.fired is not None
    same = ow.origin_row(d, d.past, h, row, enters, setup)  # the actual bar: the features' own
    np.testing.assert_allclose(same[:6], row[:6], rtol=1e-9, atol=1e-12, equal_nan=True)
    close = float(d.past.close[-1])
    for moved in (ow.moved_bar(d.past, close=close * 1.03), ow.moved_bar(d.past, wicks=2.5)):
        assert np.array_equal(moved.close[:-1], d.past.close[:-1])  # only the last bar moves
        assert np.array_equal(moved.high[:-1], d.past.high[:-1])
        assert moved.low[-1] <= min(moved.open[-1], moved.close[-1])
        assert moved.high[-1] >= max(moved.open[-1], moved.close[-1])
        got = ow.origin_row(d, moved, h, row, enters, setup)
        full = [  # every bar's own, on the whole moved frame
            float(cb.logit(CATALOG["forecast"].run(moved, {"horizon": h})["p_up"][-1:] / 100)[0]),
            float(CATALOG["variance_ratio"].run(moved)["z"][-1]),
            float(CATALOG["hv_percentile"].run(moved)["rank"][-1] / 100),
        ]
        np.testing.assert_allclose(got[[0, 2, 3]], full, rtol=1e-9, atol=1e-12)
        tail = moved.take(slice(ow.tail_start(moved, h), len(moved)))
        assert unit_volatility(tail)[-1] == pytest.approx(unit_volatility(moved)[-1], rel=1e-9)


def test_the_size_card_is_the_rows_arithmetic(api: TestClient) -> None:
    got = ts.size(api)
    card = got["explain"]
    rows = {r["id"]: r for r in got["rows"]}
    assert card["binding"] == got["binding"]
    assert card["price"] == got["price"]
    assert card["risk"] == pytest.approx(abs(got["price"] - 22.5))
    for m in card["limits"]:
        assert m["money"] == rows[m["id"]]["money"]
        assert m["units"] == rows[m["id"]]["units"]
        if m["money"] is not None:
            per = card["risk"] if m["per"] == "risk" else card["price"]
            assert m["units_raw"] == pytest.approx(m["money"] / per, rel=1e-12)
            assert m["units"] <= m["units_raw"] * (1 + 1e-12)
    codes = [r["code"] for r in card["rules"]]
    assert codes[:3] == ["stop_side", "max_loss", "reward_risk"]
    blocked = {r["code"] for r in got["check"]["reasons"] if r["block"]}
    assert {r["code"] for r in card["rules"] if r["state"] == "block"} <= blocked | {"window"}
    # reward 1 a unit, minimum 1.5: the stop at which reward:risk falls to it
    assert card["stop_reward_risk"] == pytest.approx(23 - 1 / 1.5)
    flip = card["stop_flip"]
    assert flip["now"] == ("risk" if got["binding"] in ("max_loss", "ladder") else "price")


# --- one input, by hand (``odds_why.inputs``) ---------------------------------------------------

PLATT = cb.Calibrator("platt", cb.Platt(1.0, 0.0))  # p = sigmoid(L): the threshold 1/2 is L* = 0


def made(intercept: float, cols: list[tuple[int, int, float, float, float, float]]) -> wy.Terms:
    """Terms from (source, column, raw, beta, mean, scale)."""
    return wy.Terms(
        intercept,
        tuple(wy.Term(k, c, raw, (raw - m) / s, b, m, s) for k, c, raw, b, m, s in cols),
        (),
    )


def log_odds_at(t: wy.Terms, source: int, values: dict[int, float]) -> float:
    """The log-odds with the source's raw columns set (by column) and the rest held."""
    moved = tuple(
        wy.Term(x.source, x.column, v, (v - x.mean) / x.scale, x.beta, x.mean, x.scale)
        if x.source == source and (v := values.get(x.column)) is not None
        else x
        for x in t.terms
    )
    return wy.Terms(t.intercept, moved, t.flags).log_odds


def star_of(cal: cb.Calibrator, threshold: float) -> tuple[float, float]:
    c = wy.crossing(cal, threshold)
    return c.lo, c.hi


def test_a_linear_input_is_solved_exactly_and_flips_there() -> None:
    t = made(-0.3, [(2, 0, 0.5, 0.8, 0.1, 1.3), (2, 1, 0.4, -0.6, 0.5, 0.2)])
    out = ow.inputs(t, star_of(PLATT, 0.5), PLATT, 0.5)
    assert [o.status for o in out] == ["solved", "solved"]
    for col, o in enumerate(out):
        (band,) = o.bands
        assert band.lo is not None
        assert band.lo == band.hi
        assert log_odds_at(t, 2, {col: band.lo}) == pytest.approx(0.0, abs=1e-12)
        step = 1e-6
        sides = {wy.reaches(1 / (1 + math.exp(-log_odds_at(t, 2, {col: band.lo + d}))), 0.5)
                 for d in (-step, step)}  # fmt: skip
        assert sides == {True, False}


def test_a_logit_column_is_solved_as_a_probability() -> None:
    raw = math.log(0.55 / 0.45)
    t = made(0.2, [(0, 0, raw, 1.5, 0.0, 0.4)])
    (o,) = ow.inputs(t, star_of(PLATT, 0.6), PLATT, 0.6)
    assert o.value == pytest.approx(0.55)
    (band,) = o.bands
    assert band.lo is not None
    assert 0 < band.lo < 1
    at = math.log(band.lo / (1 - band.lo))
    assert log_odds_at(t, 0, {0: at}) == pytest.approx(math.log(0.6 / 0.4), rel=1e-9)


def test_the_session_is_solved_through_its_square() -> None:
    f = 0.2
    t = made(0.1, [(4, 0, f, 1.2, 0.5, 0.3), (4, 1, (f - 0.5) ** 2, -2.0, 0.08, 0.07)])
    (o,) = ow.inputs(t, star_of(PLATT, 0.5), PLATT, 0.5)  # the square is solved with it
    assert o.status == "solved"
    assert o.bands
    for band in o.bands:
        for g in {band.lo, band.hi}:
            if g is not None and 0 < g < 1:  # an end of the range is not a root
                at = log_odds_at(t, 4, {0: g, 1: (g - 0.5) ** 2})
                assert at == pytest.approx(0.0, abs=1e-9)


def test_a_weight_0_and_an_unknown_source() -> None:
    t = wy.Terms(
        0.4,
        (
            wy.Term(2, 0, 0.5, 0.5, 0.0, 0.0, 1.0),
            wy.Term(2, 1, 0.3, 0.3, 0.0, 0.0, 1.0),
            wy.Term(0, 0, math.nan, 0.0, 0.7, 0.0, 1.0),
        ),
        (wy.Flag(0, -0.2, True),),
    )
    out = {(o.source, o.column): o for o in ow.inputs(t, star_of(PLATT, 0.5), PLATT, 0.5)}
    assert out[("regime", "Variance-ratio z")].status == "zero"
    assert out[("regime", "Volatility rank")].why == "its weight is 0"
    unknown = out[("forecast", "P(up)")]
    assert (unknown.status, unknown.value) == ("unknown", None)
    assert t.log_odds == pytest.approx(0.4 - 0.2)


def test_the_flag_is_toggled() -> None:
    t = made(-0.1, [(3, 0, 1.0, 0.9, 0.3, 0.46), (3, 1, 0.6, 0.5, 0.5, 0.1)])
    out = ow.inputs(t, star_of(PLATT, 0.5), PLATT, 0.5)
    flag = out[0]
    assert flag.status == "toggle"
    want = 1 / (1 + math.exp(-log_odds_at(t, 3, {0: 0.0})))
    assert flag.toggled == pytest.approx(want, rel=1e-12)


def test_a_threshold_on_a_flat_step_shows_a_range() -> None:
    cal = cb.Calibrator(
        "isotonic", cb.Isotonic(np.array([0.2, 0.4, 0.6, 0.8]), np.array([0.1, 0.5, 0.5, 0.9]))
    )
    t = made(0.0, [(2, 0, 0.0, 1.0, 0.0, 1.0)])
    (o,) = ow.inputs(t, star_of(cal, 0.5), cal, 0.5)
    (band,) = o.bands
    assert band.lo == pytest.approx(math.log(0.4 / 0.6))
    assert band.hi == pytest.approx(math.log(0.6 / 0.4))


def test_no_value_reaches_when_the_map_stays_under() -> None:
    cal = cb.Calibrator("isotonic", cb.Isotonic(np.array([0.2, 0.8]), np.array([0.1, 0.4])))
    t = made(0.0, [(2, 0, 0.0, 1.0, 0.0, 1.0)])
    (o,) = ow.inputs(t, None, cal, 0.5)
    assert o.status == "none"
    assert o.why == "no log-odds reaches the threshold: the map stays under it"
    assert o.bands == []


def test_the_search_flips_on_the_moved_bar(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A model of the regime's z alone, its threshold halfway to the range's low end: the close
    search finds the flip, one decision just before it and the other just after."""
    seen = capture(monkeypatch)
    run(e2e_client)
    d, h, row, _, _, _, enters, setup = seen["args"]
    cfg = WhySettings(steps=8)
    close = float(d.past.close[-1])
    low = close * math.exp(-cfg.close_sigmas * d.sigma0 * math.sqrt(h))

    def z_at(past: Any) -> float:
        return float(ow.origin_row(d, past, h, row, enters, setup)[2])

    z_now, z_low = z_at(d.past), z_at(ow.moved_bar(d.past, close=low))
    assert z_now != z_low

    def p_of(r: Any) -> float:
        return 1 / (1 + math.exp(-float(r[2])))

    threshold = p_of(np.array([0, 0, (z_now + z_low) / 2]))
    now = wy.reaches(p_of(row), threshold)
    tick = 10.0**-d.info.decimals
    close_search, wicks = ow.searches(
        d, h, row, p_of, threshold, now, cfg, enters, setup, tick, frozenset({"regime"})
    )
    flip = close_search.below
    assert flip is not None
    assert low <= flip.at < flip.before <= close
    assert flip.before - flip.at <= tick * (1 + 1e-9)
    assert wy.reaches(p_of(ow.origin_row(d, ow.moved_bar(d.past, close=flip.before), h, row,
                                         enters, setup)), threshold) == now  # fmt: skip
    assert wy.reaches(p_of(ow.origin_row(d, ow.moved_bar(d.past, close=flip.at), h, row,
                                         enters, setup)), threshold) != now  # fmt: skip
    assert (wicks.low, wicks.high, wicks.tolerance) == (0.0, cfg.range_max, cfg.range_tolerance)


def test_no_input_reads_the_price_so_nothing_is_searched(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = capture(monkeypatch)
    run(e2e_client)
    d, h, row, _, _, _, enters, setup = seen["args"]
    out = ow.searches(d, h, row, lambda _: 0.4, 0.5, False, WhySettings(), enters, setup, 0.01,
                      frozenset())  # fmt: skip
    assert [s.what for s in out] == ["close", "range"]
    for s in out:
        assert s.below is None  # "none": no number made up
        assert s.above is None
        assert s.notes == ["no input the model keeps reads the price: neither changes p"]


def test_the_map_step_is_the_segment_or_the_end_knot() -> None:
    cal = cb.Calibrator(
        "isotonic", cb.Isotonic(np.array([0.2, 0.4, 0.8]), np.array([0.1, 0.3, 0.7]))
    )
    inside = ow.map_step(cal, 0.5)
    assert (inside.s0, inside.s1, inside.g0, inside.g1) == (0.4, 0.8, 0.3, 0.7)
    for p_raw, knot in ((0.1, 0.2), (0.9, 0.8)):
        end = ow.map_step(cal, p_raw)  # flat beyond the ends
        assert end.s0 == end.s1 == knot


def test_the_columns_follow_the_odds_layout() -> None:
    """``odds_why``'s labels and raw columns are ``odds.SOURCES``'s, in its order and widths."""
    want = [sid for sid, _, width in odds_api.SOURCES for _ in range(width)]
    assert [c[0] for c in ow.COLUMNS] == want
    assert list(ow.FIRST) == [int(c[0]) for c in odds_api.COLUMNS]


def test_an_open_end_is_null_not_infinity() -> None:
    cal = cb.Calibrator(
        "isotonic", cb.Isotonic(np.array([0.2, 0.5, 0.8]), np.array([0.1, 0.6, 0.6]))
    )
    lo, hi = star_of(cal, 0.6)  # a flat step to the last knot: no top
    assert ow.Band.of(lo, hi).model_dump() == {"lo": pytest.approx(math.log(0.5 / 0.5)), "hi": None}
    t = made(0.0, [(2, 0, 0.0, 1.0, 0.0, 1.0)])  # the z column is unbounded
    (o,) = ow.inputs(t, (lo, hi), cal, 0.6)
    assert o.bands[-1].hi is None
