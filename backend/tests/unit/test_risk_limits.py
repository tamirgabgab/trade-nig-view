"""An account's limits (AG4, ADR 0094): ``admit`` by hand and against a scalar golden model, the
gated ``combine`` by hand (positions, a symbol's cap, the exposure pro rata, the daily loss stop),
and its properties: no leverage, never more symbols than allowed, every episode taken, skipped or
blocked once; without limits, the entries as before."""

from __future__ import annotations

import math

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.backtest.engine import Trade
from app.backtest.portfolio import Gates, Limits, Reason, Sleeve, admit, combine, drawdown

FAR = np.array([0, 10_000], dtype=np.int64)  # one session for all the bars


def _trade(entry: int, exit_: int, side: int = 1) -> Trade:
    return Trade(
        side=side,
        entry_index=entry,
        entry_price=1.0,
        exit_index=exit_,
        exit_price=1.0,
        reason="exit",
        bars=exit_ - entry + 1,
        pnl=0.0,
        ret=0.0,
        r_multiple=None,
        mae=0.0,
        mfe=0.0,
    )


def _sleeve(times: list[int], equity: list[float], trades: list[Trade]) -> Sleeve:
    return Sleeve(np.array(times, dtype=np.int64), np.array(equity, dtype=np.float64), trades)


def _gates(symbols: list[str], sessions: np.ndarray = FAR, **limits: float) -> Gates:
    return Gates(Limits.model_validate(limits), symbols, sessions)


# --------------------------------------------------------------------------- admit, by hand


def test_a_new_symbol_beyond_the_positions_is_blocked() -> None:
    limits = Limits(max_positions=2)
    out = admit([10, 10, 10], ["B", "A", "C"], {"A": 20}, 100, 80, limits)
    assert out == [(10, None), (10, None), (0, "max_positions")]  # A is held: no new position


def test_a_symbol_is_trimmed_to_its_cap_with_what_it_holds() -> None:
    limits = Limits(max_symbol_pct=25)
    out = admit([10, 10], ["A", "B"], {"A": 20}, 100, 80, limits)
    assert out == [(pytest.approx(5), "max_symbol"), (10, None)]
    assert admit([10], ["A"], {"A": 30}, 100, 70, limits) == [(0, "max_symbol")]


def test_the_exposure_room_is_shared_pro_rata() -> None:
    out = admit([20, 40], ["A", "B"], {}, 100, 30, Limits(max_exposure_pct=100))  # the cash: 30
    assert [a for a, _ in out] == pytest.approx([10, 20])
    assert [why for _, why in out] == ["max_exposure", "max_exposure"]
    half = admit([20, 40], ["A", "B"], {"C": 20}, 100, 80, Limits(max_exposure_pct=50))
    assert [a for a, _ in half] == pytest.approx([10, 20])  # 50 of 100, 20 held: 30 left
    assert admit([5], ["A"], {}, 100, 100, Limits(max_exposure_pct=50)) == [(5, None)]


def test_without_an_exposure_limit_the_cash_goes_first_come_first_served() -> None:
    out = admit([20, 40, 5], ["A", "B", "C"], {}, 100, 30, Limits(max_symbol_pct=50))
    assert out == [(20, None), (10, None), (0, None)]  # as without limits: C is skipped


def _golden(
    asked: list[float],
    symbols: list[str],
    held: dict[str, float],
    equity: float,
    cash: float,
    limits: Limits,
) -> list[tuple[float, str | None]]:
    """``admit`` as a scalar loop of its own: each entry against the state so far, then the
    exposure as one factor."""
    amounts: list[float] = []
    reasons: list[str | None] = []
    for j, s in enumerate(symbols):
        before = {symbols[i] for i in range(j) if amounts[i] > 0 or reasons[i] is None}
        count = len({x for x, v in held.items() if v > 0} | before)
        is_new = held.get(s, 0) <= 0 and s not in before
        if limits.max_positions is not None and is_new and count >= limits.max_positions:
            amounts.append(0.0)
            reasons.append("max_positions")
            continue
        amount, why = asked[j], None
        if limits.max_symbol_pct is not None:
            taken = held.get(s, 0) + sum(amounts[i] for i in range(j) if symbols[i] == s)
            cap = limits.max_symbol_pct / 100 * equity - taken
            if amount > cap:
                amount, why = max(cap, 0.0), "max_symbol"
        amounts.append(amount)
        reasons.append(why)
    if limits.max_exposure_pct is None:  # the cash, first come first served
        left = cash
        for j, a in enumerate(amounts):
            amounts[j] = min(a, max(left, 0.0))
            left -= amounts[j]
        return list(zip(amounts, reasons, strict=True))
    room = max(cash - (1 - limits.max_exposure_pct / 100) * equity, 0.0)
    total = sum(amounts)
    if total > room:
        f = room / total
        for j, a in enumerate(amounts):
            if reasons[j] is None and a > 0:
                reasons[j] = "max_exposure"
            amounts[j] = a * f
    return list(zip(amounts, reasons, strict=True))


LIMIT = st.one_of(st.none(), st.floats(5, 100))


@settings(max_examples=300, deadline=None)
@given(
    asked=st.lists(st.floats(0.1, 60), min_size=1, max_size=6),
    pool=st.lists(st.sampled_from("ABCD"), min_size=6, max_size=6),
    held=st.dictionaries(st.sampled_from("ABCD"), st.floats(0, 40), max_size=3),
    exposure=LIMIT,
    per_symbol=LIMIT,
    positions=st.one_of(st.none(), st.integers(1, 4)),
    spare=st.floats(0, 1),
)
def test_admit_is_its_golden_model(
    asked: list[float],
    pool: list[str],
    held: dict[str, float],
    exposure: float | None,
    per_symbol: float | None,
    positions: int | None,
    spare: float,
) -> None:
    equity = 100 + sum(held.values())
    cash = spare * (equity - sum(held.values()))
    limits = Limits(max_exposure_pct=exposure, max_symbol_pct=per_symbol, max_positions=positions)
    symbols = pool[: len(asked)]
    out = admit(asked, symbols, held, equity, cash, limits)
    gold = _golden(asked, symbols, held, equity, cash, limits)
    assert [why for _, why in out] == [why for _, why in gold]
    np.testing.assert_allclose([a for a, _ in out], [a for a, _ in gold], rtol=1e-12, atol=1e-12)
    assert all(0 <= a <= q + 1e-12 for (a, _), q in zip(out, asked, strict=True))
    x = 1.0 if exposure is None else exposure / 100
    assert sum(a for a, _ in out) <= max(cash - (1 - x) * equity, 0) + 1e-9


def test_the_drawdown_is_from_the_peak_or_the_capital() -> None:
    dd = drawdown(np.array([90.0, 120.0, 108.0, 130.0]), 100)
    np.testing.assert_allclose(dd, [-0.1, 0, -0.1, 0])


# --------------------------------------------------------------------------- combine, by hand


def test_without_a_limit_set_the_entries_are_as_before() -> None:
    a = _sleeve([0, 1, 2, 3], [100, 100, 110, 110], [_trade(1, 3)])
    b = _sleeve([1, 2, 3, 4], [100, 80, 80, 80], [_trade(0, 1, side=-1)])
    plain = combine([a, b], 100.0, lambda _i, _k: 0.5)
    gated = combine([a, b], 100.0, lambda _i, _k: 0.5, _gates(["A", "B"]))
    np.testing.assert_array_equal(gated.equity, plain.equity)
    assert [x.tolist() for x in gated.scale] == [x.tolist() for x in plain.scale]
    assert gated.gates == []


def test_the_second_symbol_beyond_the_positions_is_blocked_and_counted() -> None:
    a = _sleeve([0, 1, 2], [100, 100, 110], [_trade(1, 3)])
    b = _sleeve([0, 1, 2], [100, 100, 90], [_trade(1, 3)])
    c = combine([a, b], 100.0, lambda _i, _k: 0.4, _gates(["A", "B"], max_positions=1))
    assert c.taken.tolist() == [1, 0]
    assert [(g.sleeve, g.bar, g.reason, g.given) for g in c.gates] == [(1, 1, "max_positions", 0.0)]
    assert c.equity.tolist() == pytest.approx([100, 100, 104])
    assert c.values.tolist() == pytest.approx([44, 0])  # before the sale at the end


def test_an_entry_over_its_symbol_s_cap_is_trimmed_and_holds_less() -> None:
    a = _sleeve([0, 1, 2], [100, 100, 120], [_trade(1, 3)])
    c = combine([a], 100.0, lambda _i, _k: 0.5, _gates(["A"], max_symbol_pct=25))
    assert c.scale[0].tolist() == pytest.approx([0, 0.25, 0.25])
    assert [(g.reason, g.asked, g.given) for g in c.gates] == [("max_symbol", 50, 25)]


def test_a_daily_loss_stops_the_session_s_later_entries_only() -> None:
    sessions = np.array([0, 10], dtype=np.int64)
    a = _sleeve([0, 1, 2, 3, 4, 11, 12], [100, 100, 40, 40, 40, 40, 40], [_trade(1, 7)])
    b = _sleeve([0, 3, 4, 11], [100, 100, 100, 100], [_trade(1, 4)])  # enters at 3: same day
    late = _sleeve([0, 11, 12], [100, 100, 100], [_trade(1, 3)])  # enters at 11: the next
    gates = _gates(["A", "B", "C"], sessions, daily_loss_pct=20)
    c = combine([a, b, late], 100.0, lambda _i, _k: 0.5, gates)
    # 50 at time 1, worth 20 at time 2: down 30 % from the day's start (100).
    assert [(int(c.times[g]), change) for g, change in c.stops] == [(2, pytest.approx(-0.3))]
    assert [(g.sleeve, g.reason, g.given) for g in c.gates] == [(1, "daily_loss", 0.0)]
    assert c.taken.tolist() == [1, 0, 1]


# --------------------------------------------------------------------------- properties


@st.composite
def _sleeves(draw: st.DrawFn) -> list[Sleeve]:
    """Sleeves on a grid of 12 times, each with episodes (one or two trades) and an equity path."""
    out: list[Sleeve] = []
    for _ in range(draw(st.integers(1, 5))):
        n = draw(st.integers(4, 12))
        start = draw(st.integers(0, 12 - n))
        steps = draw(st.lists(st.floats(-0.2, 0.2), min_size=n, max_size=n))
        equity = 100 * np.cumprod(1 + np.array(steps))
        trades: list[Trade] = []
        at = draw(st.integers(0, 2))
        while at < n - 1 and len(trades) < 3:
            length = draw(st.integers(1, 4))
            trades.append(_trade(at, min(at + length, n), draw(st.sampled_from([1, -1]))))
            at = min(at + length, n) + draw(st.integers(1, 3))
        times = np.arange(start, start + n, dtype=np.int64)
        out.append(Sleeve(times, equity, trades))
    return out


def _open_values(sleeves: list[Sleeve], grid: np.ndarray, scale: list[np.ndarray]) -> np.ndarray:
    """Each sleeve's allocation at each close of the grid (its last mark between its bars)."""
    values = np.zeros((len(sleeves), len(grid)))
    for i, s in enumerate(sleeves):
        held = s.positions()[0]
        mine = np.where(held, scale[i] * s.equity, 0.0)
        at = np.searchsorted(s.times, grid, side="right") - 1
        values[i] = np.where(at >= 0, mine[np.maximum(at, 0)], 0.0)
    return values


@settings(max_examples=200, deadline=None)
@given(
    sleeves=_sleeves(),
    weight=st.floats(0.05, 1.0),
    positions=st.one_of(st.none(), st.integers(1, 3)),
    per_symbol=LIMIT,
    exposure=LIMIT,
)
def test_the_gates_never_lever_nor_hold_too_many_and_count_every_episode(
    sleeves: list[Sleeve],
    weight: float,
    positions: int | None,
    per_symbol: float | None,
    exposure: float | None,
) -> None:
    symbols = [f"S{i % 3}" for i in range(len(sleeves))]  # some sleeves share a symbol
    limits = Limits(max_positions=positions, max_symbol_pct=per_symbol, max_exposure_pct=exposure)
    c = combine(sleeves, 100.0, lambda _i, _k: weight, Gates(limits, symbols, FAR))
    values = _open_values(sleeves, c.times, c.scale)
    cash = c.equity - values.sum(axis=0)
    assert (cash[:-1] >= -1e-9).all()  # never more than the equity: no leverage
    if positions is not None:
        held = [
            {symbols[i] for i in range(len(sleeves)) if values[i, g] > 0}
            for g in range(len(c.times))
        ]
        assert all(len(h) <= positions for h in held)
    episodes = combine(sleeves, 100.0, lambda _i, _k: 1e-6).taken  # every one taken
    blocked = np.zeros(len(sleeves), dtype=np.int64)
    for g in c.gates:
        if g.given == 0:
            blocked[g.sleeve] += 1
    np.testing.assert_array_equal(c.taken + c.skipped + blocked, episodes)
    assert c.added.sum() == pytest.approx(c.equity[-1] - 100, abs=1e-9)
    reasons: set[Reason] = {g.reason for g in c.gates}
    assert reasons <= {"max_positions", "max_symbol", "max_exposure"}
    assert all(math.isfinite(g.given) and 0 <= g.given <= g.asked + 1e-12 for g in c.gates)
