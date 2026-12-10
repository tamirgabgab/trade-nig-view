"""DT14 (ADR 0135): DT11's probability in the pre-trade check is a warning and nothing else."""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from app.analysis import why
from app.api.trade_size import ReasonOut, SizeRequest, VerdictOut, break_even, with_odds

prices = st.floats(min_value=0.01, max_value=1e6, allow_nan=False, allow_infinity=False)
probabilities = st.one_of(st.none(), st.floats(min_value=0, max_value=1, allow_nan=False))
reasons = st.lists(
    st.builds(
        ReasonOut,
        code=st.sampled_from(["window", "max_loss", "exit", "earnings"]),
        block=st.booleans(),
        text=st.just("a reason"),
        fix=st.just("a fix"),
    ),
    max_size=4,
)


@given(prices, prices, prices, probabilities, reasons, st.booleans())
def test_the_odds_only_ever_add_one_warning(
    entry: float, stop: float, target: float, p: float | None, before: list[ReasonOut], ok: bool
) -> None:
    body = SizeRequest(
        symbol="AAPL", entry=entry, stop=stop, target=target, immediate=True, odds_p=p
    )
    verdict = VerdictOut(
        passed=ok, exit=False, reasons=before, loss=1.0, day_risk=1.0, correlated=1.0
    )
    got = with_odds(verdict, body)
    even = break_even(body)
    assert 0 < even <= 1
    # every number and every earlier reason stays; PASS never turns into BLOCK
    assert got.model_copy(update={"reasons": before}) == verdict
    assert got.reasons[: len(before)] == before
    added = got.reasons[len(before) :]
    under = p is not None and not why.reaches(p, even)
    assert len(added) == (1 if under else 0)
    assert all(r.code == "odds" and not r.block for r in added)


@given(prices, st.floats(min_value=0.001, max_value=100), st.floats(min_value=0.001, max_value=100))
def test_break_even_is_one_over_one_plus_r_on_either_side(
    entry: float, risk: float, r: float
) -> None:
    for side in (1, -1):
        stop, target = entry - side * risk, entry + side * risk * r
        if min(stop, target) <= 0:
            continue
        body = SizeRequest(symbol="AAPL", entry=entry, stop=stop, target=target, immediate=True)
        reward = abs(target - entry) / abs(entry - stop)
        assert break_even(body) == 1 / (1 + reward)
