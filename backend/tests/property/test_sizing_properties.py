"""Properties of DT4/DT5 (ADR 0126): a size never breaks a limit it was given, a tighter limit or
more correlated risk never grows it, stronger evidence never lowers the level, Kelly grows with
the lower bound, a split never spends past its room or its cap, an exit is never blocked, the same
answer every run, and the correlation reads no bar after its cursor (``check_no_lookahead``'s
guarantee for the one computation here that reads bars)."""

from __future__ import annotations

import numpy as np
from hypothesis import example, given, settings
from hypothesis import strategies as st

from app.analysis import budget_split as bs
from app.analysis import position_size as ps
from app.analysis import pre_trade as pt
from app.models.bars import BarFrame
from app.models.settings import CheckSettings, SizingSettings
from app.models.symbols import SymbolInfo

FAST = settings(max_examples=150, deadline=None)
price = st.floats(1, 1_000)
share = st.floats(0.001, 0.2)
money = st.one_of(st.none(), st.floats(10, 1e6))
pct = st.one_of(st.none(), st.floats(0.1, 100))


@st.composite
def setup(draw: st.DrawFn) -> tuple[dict[str, object], SizingSettings]:
    side = draw(st.sampled_from([1, -1]))
    entry = draw(price)
    stop = entry * (1 - side * draw(share))
    target = entry * (1 + side * draw(st.floats(0.001, 1)))
    account = draw(st.floats(1_000, 1e7))
    s = SizingSettings(
        account=account,
        max_loss_pct=draw(pct),
        max_loss_usd=draw(money),
        position_cap_pct=draw(pct),
        position_cap_usd=draw(money),
        largest_order_usd=draw(money),
        cash_buffer_pct=draw(st.floats(0, 50)),
        min_reward_risk=0,
    )
    n = draw(st.integers(0, 3))
    args: dict[str, object] = {
        "side": side,
        "entry": entry,
        "stop": stop,
        "target": target,
        "fresh": None,
        "immediate": False,
        "account": account,
        "cash": draw(st.floats(0, account)),
        "s": s,
        "edge": None,
        "open_": [
            ps.OpenRisk(f"X{i}", draw(st.sampled_from([1, -1])), draw(st.floats(0, 1e4)))
            for i in range(n)
        ],
        "rho": [draw(st.floats(-1, 1)) for _ in range(n)],
        "fractional": draw(st.booleans()),
    }
    return args, s


@FAST
@given(setup())
def test_a_size_breaks_no_limit(case: tuple[dict[str, object], SizingSettings]) -> None:
    args, _s = case
    got = ps.size(**args)  # type: ignore[arg-type]  # the strategy's own keywords
    risk = abs(got.price - float(args["stop"]))  # type: ignore[arg-type]
    for row in got.rows:
        if row.money is None:
            continue
        per_risk = row.id in ("max_loss", "kelly", "ladder", "correlated")
        spent = got.units * (risk if per_risk else got.price)
        assert spent <= row.money * (1 + 1e-9) + 1e-9
    assert got.units == min((r.units for r in got.rows if r.units is not None), default=0)
    assert got == ps.size(**args)  # type: ignore[arg-type]  # deterministic


@FAST
@given(setup(), st.floats(0.01, 1))
def test_a_tighter_limit_never_grows_the_size(
    case: tuple[dict[str, object], SizingSettings], k: float
) -> None:
    args, s = case
    base = ps.size(**args)  # type: ignore[arg-type]
    tighter = s.model_copy(update={"max_loss_usd": k * (s.max_loss_usd or 1e6)})
    assert ps.size(**{**args, "s": tighter}).units <= base.units  # type: ignore[arg-type]
    more = [ps.OpenRisk("Y", int(args["side"]), 1_000.0)]  # type: ignore[call-overload]
    corr = {**args, "open_": [*args["open_"], *more], "rho": [*args["rho"], 0.8]}  # type: ignore[misc]
    assert ps.size(**corr).units <= base.units  # type: ignore[arg-type]


@FAST
@given(st.floats(0, 1), st.floats(0, 1), st.floats(0.1, 10), st.floats(0, 1))
def test_kelly_grows_with_the_lower_bound(p: float, q: float, b: float, f: float) -> None:
    lo, hi = sorted((p, q))
    assert ps.kelly_lower(lo, b, f) <= ps.kelly_lower(hi, b, f) + 1e-15
    assert 0 <= ps.kelly_lower(lo, b, f) <= f


RANK = {"thin": 0, "moderate": 1, "strong": 2}


@FAST
@given(
    st.integers(0, 300), st.integers(0, 300), st.floats(0, 0.5), st.floats(0, 0.5),
    st.integers(0, 50), st.integers(0, 50), st.integers(0, 300),
)  # fmt: skip
def test_more_firings_never_lower_the_level(
    t: int, s_: int, low: float, w: float, rt: int, rs: int, more: int
) -> None:
    e = ps.Edge(t, s_, 0, low, low + w, 1.0, -1.0, rt, rs, None)
    bigger = ps.Edge(t + more, s_, 0, low, low + w, 1.0, -1.0, rt, rs, None)
    s = SizingSettings()
    assert RANK[ps.ladder(bigger, s).level] >= RANK[ps.ladder(e, s).level]
    assert (
        ps.ladder(e, s).cap <= ps.ladder(e, s.model_copy(update={"cap_thin": s.cap_moderate})).cap
    )


@FAST
@given(
    st.floats(100, 1e6),
    st.lists(st.floats(0, 10), min_size=1, max_size=10),
    st.floats(0, 50),
    st.one_of(st.none(), st.floats(10, 1e5)),
    st.one_of(st.none(), st.floats(0, 1e4)),
)
@example(101.5, [5e-324], 0.0, None, None)  # a subnormal weight: share before scaling
def test_a_split_never_overspends(
    budget: float, weights: list[float], buffer: float, cap: float | None, minimum: float | None
) -> None:
    got = bs.split(budget, weights, buffer, cap, minimum)
    amounts = [x.amount for x in got.slices]
    assert sum(amounts) <= got.room * (1 + 1e-9) + 1e-9
    assert got.unspent >= -1e-6
    for w, x in zip(weights, got.slices, strict=True):
        assert x.amount >= 0
        if cap is not None:
            assert x.amount <= cap * (1 + 1e-9)
        if w == 0 or x.why == "dropped":
            assert x.amount == 0
        elif minimum is not None:
            assert x.amount >= minimum * (1 - 1e-9)


US = SymbolInfo(symbol="A", display="A", name="A", type="stock", group="G", exchange="NASDAQ")


@FAST
@given(
    st.floats(1, 1e3), st.floats(0.001, 0.2), st.floats(0, 1e4), st.floats(0, 1e9),
    st.one_of(st.none(), st.floats(0, 1e5)), st.floats(1.7e9, 1.8e9),
)  # fmt: skip
def test_an_exit_is_never_blocked(
    entry: float, d: float, units: float, loss: float, age: float | None, now: float
) -> None:
    t = pt.Ticket("A", 1, entry, entry * (1 - d), entry * (1 + d), units, age, kelly=0.0, cap=0.1)
    held = [pt.Entry("A", -1, entry, None, 1, False, loss, held=True)]
    v = pt.check(t, held, US, now, 10_000, SizingSettings(), CheckSettings())
    assert v.passed
    assert v.exit
    assert not any(r.block for r in v.reasons)


def _frame(closes: np.ndarray) -> BarFrame:
    t = np.arange(len(closes), dtype=np.int64) * 86_400
    return BarFrame(t, closes, closes, closes, closes, closes, np.ones(len(closes)))


@FAST
@given(st.integers(0, 2**32 - 1), st.integers(5, 60))
def test_the_correlation_reads_no_later_bar(seed: int, k: int) -> None:
    rng = np.random.default_rng(seed)
    n = 70
    a = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    b = 50 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    upto = k * 86_400
    full = ps.daily_rho(_frame(a), _frame(b), 30, upto)
    cut = ps.daily_rho(_frame(a[: k + 1]), _frame(b[: k + 1]), 30, upto)
    np.testing.assert_allclose(full, cut, rtol=1e-12, atol=1e-12, equal_nan=True)
