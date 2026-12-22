"""Random expressions (NT3): each drawn with its own reference, composed from the scalar golden
models (``tests/golden/expr_models``) and the registry's indicators, and checked on random walks:

- the compiled tree equals the reference on every bar (``rtol=1e-9, atol=1e-12``, NaN alike);
- no look-ahead: the value at bar k is the same on the bars up to k;
- the stated look-back is exact: an expression of finite memory (windows, lags, SMA) gives on its
  last ``lookback`` bars the last value it gives on the whole history.

The prices are a seeded log-normal walk, so two different series rarely tie (a hypothesis-drawn
float list repeats values). Some still do: ranks, the z-score of one value among equal ones, the
standard deviation of a flat window. A tie compared after different summation orders is a coin
toss, not a bug, so a bar on which the two sides differ is a failure only when the reference stands
there: when it does not turn as each of its numbers moves by a rounding error (``coin_toss``).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from hypothesis import given, reject, settings
from hypothesis import strategies as st

from app.analysis.expr import MAX_LENGTH
from app.analysis.expr_eval import (
    BOTH,
    Context,
    compile_expression,
    count_since,
    latch,
    then,
    toggle,
)
from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame, Interval
from tests.golden import expr_models as g
from tests.golden.harness import compare

Ref = Callable[[dict[str, list[float]]], list[float]]


@dataclass(frozen=True)
class Draw:
    text: str
    ref: Ref
    finite: bool  # finite memory: the last `lookback` bars decide the last value exactly


def walk(seed: int, n: int) -> BarFrame:
    rng = np.random.default_rng(seed)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0, 0.02, n)))
    spread = np.abs(rng.normal(0.0, 0.01, n)) * close
    open_ = close * np.exp(rng.normal(0.0, 0.01, n))
    return BarFrame.from_columns(
        time=np.arange(n, dtype=np.int64) * 86_400 + 1_600_000_000 // 86_400 * 86_400,
        open=open_,
        high=np.maximum(open_, close) + spread,
        low=np.minimum(open_, close) - spread,
        close=close,
        volume=rng.integers(1_000, 100_000, n).astype(np.float64),
    )


def inputs(frame: BarFrame) -> dict[str, list[float]]:
    return {k: [float(v) for v in getattr(frame, k)] for k in ("open", "high", "low", "close")}


def _indicator(spec_id: str, params: dict[str, object], output: str) -> Ref:
    def ref(v: dict[str, list[float]]) -> list[float]:
        return [float(x) for x in CATALOG[spec_id].run(_FRAMES[id(v)], params)[output]]

    return ref


_SHAKE: list[np.random.Generator] = []  # while one is here, every number of a reference moves


def _shaken(d: Draw) -> Draw:
    """``d``, a number, moved by up to 1e-12 (of itself, and at least that) while ``_SHAKE``."""

    def ref(v: dict[str, list[float]]) -> list[float]:
        x = d.ref(v)
        if not _SHAKE:
            return x
        move = _SHAKE[0].uniform(-1e-12, 1e-12, len(x))
        return [a + m * max(1.0, abs(a)) for a, m in zip(x, move.tolist(), strict=True)]

    return Draw(d.text, ref, d.finite)


def coin_toss(draw: Draw, v: dict[str, list[float]], actual: np.ndarray) -> bool:
    """Every bar on which ``actual`` is not the reference is one a rounding error turns."""

    def differ(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        return ~np.isclose(a, b, rtol=1e-9, atol=1e-12, equal_nan=True)

    want = np.array(draw.ref(v))
    turns = np.zeros(len(want), dtype=bool)
    for seed in range(20):
        _SHAKE.append(np.random.default_rng(seed))
        try:
            turns |= differ(np.array(draw.ref(v)), want)
        finally:
            _SHAKE.clear()
    return not np.any(differ(actual, want) & ~turns)


_FRAMES: dict[int, BarFrame] = {}  # the reference's indicator leaves read the frame of its inputs

leaves = st.one_of(
    st.sampled_from(("open", "high", "low", "close")).map(
        lambda k: Draw(k, lambda v, k=k: v[k], True)
    ),
    st.integers(1, 30).map(
        lambda n: Draw(f"sma({n})", _indicator("sma", {"length": n}, "ma"), True)
    ),
    st.integers(2, 30).map(
        lambda n: Draw(f"ema(close, {n})", _indicator("ema", {"length": n}, "ma"), False)
    ),
    st.integers(2, 20).map(
        lambda n: Draw(f"rsi({n})", _indicator("rsi", {"length": n}, "rsi"), False)
    ),
)


def _numbers(inner: st.SearchStrategy[Draw]) -> st.SearchStrategy[Draw]:
    windows = st.sampled_from(
        ("mean", "std", "zscore", "highest", "lowest", "slope", "percentile_rank")
    )
    lags = st.sampled_from(("lag", "change", "pct"))
    arith = st.sampled_from(("+", "-", "*"))
    return st.one_of(
        st.tuples(windows, inner, st.integers(1, 12)).map(
            lambda a: Draw(
                f"{a[0]}({a[1].text}, {a[2] if a[0] != 'slope' else max(a[2], 2)})",
                lambda v, a=a: getattr(g, a[0])(
                    a[1].ref(v), a[2] if a[0] != "slope" else max(a[2], 2)
                ),
                a[1].finite,
            )
        ),
        st.tuples(lags, inner, st.integers(0, 8))
        .map(lambda a: a if a[0] == "lag" else (a[0], a[1], max(a[2], 1)))
        .map(
            lambda a: Draw(
                f"{a[0]}({a[1].text}, {a[2]})",
                lambda v, a=a: (
                    a[1].ref(v)
                    if a[0] == "lag" and a[2] == 0
                    else getattr(g, a[0])(a[1].ref(v), a[2])
                ),
                a[1].finite,
            )
        ),
        st.tuples(arith, inner, inner).map(
            lambda a: Draw(
                f"({a[1].text}) {a[0]} ({a[2].text})",
                lambda v, a=a: [
                    _arith(a[0], x, y) for x, y in zip(a[1].ref(v), a[2].ref(v), strict=True)
                ],
                a[1].finite and a[2].finite,
            )
        ),
        st.tuples(st.sampled_from(("abs", "log", "sqrt", "sign")), inner).map(
            lambda a: Draw(
                f"{a[0]}({a[1].text})",
                lambda v, a=a: g.elementwise(a[0], a[1].ref(v)),
                a[1].finite,
            )
        ),
    )


def _arith(op: str, x: float, y: float) -> float:
    if not (np.isfinite(x) and np.isfinite(y)):
        return g.NAN
    return x + y if op == "+" else x - y if op == "-" else x * y


numbers = st.recursive(leaves, lambda n: _numbers(n).map(_shaken), max_leaves=4)


def _truths(n: st.SearchStrategy[Draw]) -> st.SearchStrategy[Draw]:
    ops = st.sampled_from(("<", "<=", ">", ">="))
    return st.one_of(
        st.tuples(ops, n, n).map(
            lambda a: Draw(
                f"{a[1].text} {a[0]} {a[2].text}",
                lambda v, a=a: g.compare(a[0], a[1].ref(v), a[2].ref(v)),
                a[1].finite and a[2].finite,
            )
        ),
        st.tuples(st.sampled_from(("rising", "falling")), n, st.integers(1, 6)).map(
            lambda a: Draw(
                f"{a[0]}({a[1].text}, {a[2]})",
                lambda v, a=a: getattr(g, a[0])(a[1].ref(v), a[2]),
                a[1].finite,
            )
        ),
        st.tuples(st.booleans(), n, n).map(
            lambda a: Draw(
                f"cross_{'above' if a[0] else 'below'}({a[1].text}, {a[2].text})",
                lambda v, a=a: g.cross(a[1].ref(v), a[2].ref(v), above=a[0]),
                a[1].finite and a[2].finite,
            )
        ),
    )


def _logic(inner: st.SearchStrategy[Draw]) -> st.SearchStrategy[Draw]:
    return st.one_of(
        st.tuples(st.sampled_from(("and", "or")), st.lists(inner, min_size=2, max_size=3)).map(
            lambda a: Draw(
                f" {a[0]} ".join(f"({d.text})" for d in a[1]),
                lambda v, a=a: (g.kleene_and if a[0] == "and" else g.kleene_or)(
                    [d.ref(v) for d in a[1]]
                ),
                all(d.finite for d in a[1]),
            )
        ),
        st.tuples(inner, inner, st.integers(1, 9)).map(
            lambda a: Draw(
                f"({a[0].text}) then ({a[1].text}) within {a[2]}",
                lambda v, a=a: g.then(a[0].ref(v), a[1].ref(v), a[2]),
                a[0].finite and a[1].finite,
            )
        ),
        st.tuples(inner, inner, inner, st.integers(1, 4), st.integers(0, 6)).map(
            lambda a: Draw(
                f"({a[0].text}) then ({a[1].text}) within {a[3]} to {a[3] + a[4]} "
                f"while ({a[2].text})",
                lambda v, a=a: g.then(a[0].ref(v), a[1].ref(v), a[3] + a[4], a[3], a[2].ref(v)),
                all(d.finite for d in a[:3]),
            )
        ),
        st.tuples(inner, inner, st.integers(1, 12), st.sampled_from(BOTH)).map(
            lambda a: Draw(
                f'latch({a[0].text}, {a[1].text}, {a[2]}, "{a[3]}")',
                lambda v, a=a: g.latch(a[0].ref(v), a[1].ref(v), a[2], a[3]),
                a[0].finite and a[1].finite,
            )
        ),
        st.tuples(inner, inner, st.integers(1, 12), st.sampled_from(("toggle", "value_when"))).map(
            lambda a: Draw(
                f"{a[3]}({a[0].text}, {a[1].text}, {a[2]})",
                lambda v, a=a: getattr(g, a[3])(a[0].ref(v), a[1].ref(v), a[2]),
                a[0].finite and a[1].finite,
            )
        ),
        st.tuples(inner, st.sampled_from(("rose", "fell"))).map(
            lambda a: Draw(
                f"{a[1]}({a[0].text})", lambda v, a=a: getattr(g, a[1])(a[0].ref(v)), a[0].finite
            )
        ),
        st.tuples(inner, st.integers(1, 9)).map(
            lambda a: Draw(
                f"within({a[0].text}, {a[1]})",
                lambda v, a=a: g.within(a[0].ref(v), a[1]),
                a[0].finite,
            )
        ),
        st.tuples(inner, st.integers(1, 9)).map(
            lambda a: Draw(
                f"held({a[0].text}, {a[1]})",
                lambda v, a=a: g.held(a[0].ref(v), a[1]),
                a[0].finite,
            )
        ),
        st.lists(inner, min_size=2, max_size=3).flatmap(
            lambda ds: st.integers(1, len(ds)).map(
                lambda k: Draw(
                    f"at_least({k}, {', '.join(d.text for d in ds)})",
                    lambda v: g.at_least(k, [d.ref(v) for d in ds]),
                    all(d.finite for d in ds),
                )
            )
        ),
        st.tuples(inner, inner, inner).map(
            lambda a: Draw(
                f"if({a[0].text}, {a[1].text}, {a[2].text})",
                lambda v, a=a: g.choose(*(d.ref(v) for d in a)),
                all(d.finite for d in a),
            )
        ),
        inner.map(
            lambda d: Draw(f"not ({d.text})", lambda v, d=d: g.kleene_not(d.ref(v)), d.finite)
        ),
    )


truths = st.recursive(_truths(numbers), _logic, max_leaves=3)


def _counted(c: Draw, f: str, n: int) -> Draw:
    return Draw(f"{f}({c.text}, {n})", lambda v: getattr(g, f)(c.ref(v), n), c.finite)


def _since(event: Draw, read: tuple[str, Draw], n: int) -> Draw:
    f, x = read
    a, b = (x, event) if f == "count_since" else (event, x)  # the event comes last in the count's
    return Draw(
        f"{f}({a.text}, {b.text}, {n})",
        lambda v: getattr(g, f)(a.ref(v), b.ref(v), n),
        a.finite and b.finite,
    )


def _scored(cs: list[Draw], ws: list[float], op: str | None, k: float) -> Draw:
    pairs = ", ".join(f"{c.text}, {w}" for c, w in zip(cs, ws, strict=False))
    text = f"score({pairs})"
    finite = all(c.finite for c in cs)
    if op is None:
        return Draw(text, lambda v: g.score([c.ref(v) for c in cs], ws[: len(cs)]), finite)
    return Draw(
        f"{text} {op} {k}",
        lambda v: g.reaches(op, [c.ref(v) for c in cs], ws[: len(cs)], k),
        finite,
    )


weights = st.sampled_from((-2.0, -0.5, 0.1, 0.7, 1.0, 2.5))
levels = st.tuples(st.integers(-3, 3), st.integers(-3, 3)).filter(lambda a: a[0] != a[1])
#: A weighted score, bare or against a number, and a Schmitt trigger (LK7). A z-score, a rank or a
#: change crosses the drawn levels; a price stays on one side of them.
gates = st.one_of(
    st.builds(
        _scored,
        st.lists(truths, min_size=2, max_size=3),
        st.lists(weights, min_size=3, max_size=3),
        st.sampled_from((None, "<", "<=", ">", ">=", "==", "!=")),
        st.sampled_from((-0.5, 0.0, 0.8, 1.0, 3.5)),
    ),
    st.tuples(numbers, st.sampled_from(("change", "zscore")), levels, st.integers(1, 40)).map(
        lambda a: Draw(
            f"schmitt({a[1]}({a[0].text}, 5), {a[2][0]}, {a[2][1]}, {a[3]})",
            lambda v, a=a: g.schmitt(getattr(g, a[1])(a[0].ref(v), 5), *a[2], a[3]),
            a[0].finite,
        )
    ),
)
#: Numbers read off a truth, and chosen by one (LK6), or remembered from an event (LK11).
of_truths = st.one_of(
    st.builds(_counted, truths, st.sampled_from(("count", "bars_since")), st.integers(1, 12)),
    st.builds(
        _since,
        truths,
        st.one_of(
            st.tuples(st.sampled_from(("value_when", "highest_since", "lowest_since")), numbers),
            st.tuples(st.just("count_since"), truths),
        ),
        st.integers(1, 20),
    ),
    st.tuples(truths, numbers, numbers).map(
        lambda a: Draw(
            f"if({a[0].text}, {a[1].text}, {a[2].text})",
            lambda v, a=a: g.choose(*(d.ref(v) for d in a)),
            all(d.finite for d in a),
        )
    ),
    st.tuples(numbers, numbers, numbers).map(
        lambda a: Draw(
            f"clip({a[0].text}, {a[1].text}, {a[2].text})",
            lambda v, a=a: g.clip(*(d.ref(v) for d in a)),
            all(d.finite for d in a),
        )
    ),
)
expressions = st.one_of(numbers, truths, of_truths, gates).filter(
    lambda d: len(d.text) <= MAX_LENGTH
)
seeds = st.integers(0, 2**32 - 1)


def _run(text: str, frame: BarFrame) -> np.ndarray:
    compiled = compile_expression(text, Interval.D1)
    return compiled(Context(frame, lambda i, p: CATALOG[i].run(frame, p)))


@settings(max_examples=150, deadline=None)
@given(draw=expressions, seed=seeds, n=st.integers(1, 260))
def test_the_compiled_tree_equals_its_golden_reference(draw: Draw, seed: int, n: int) -> None:
    frame = walk(seed, n)
    v = inputs(frame)
    _FRAMES[id(v)] = frame
    try:
        got = _run(draw.text, frame)
        try:
            compare(got, draw.ref(v))
        except AssertionError:
            if coin_toss(draw, v, got):
                reject()
            raise
    finally:
        del _FRAMES[id(v)]


@settings(max_examples=60, deadline=None)
@given(draw=expressions, seed=seeds, data=st.data())
def test_no_value_changes_when_later_bars_arrive(
    draw: Draw, seed: int, data: st.DataObject
) -> None:
    frame = walk(seed, 200)
    full = _run(draw.text, frame)
    for k in data.draw(st.lists(st.integers(0, 199), min_size=1, max_size=4)):
        prefix = _run(draw.text, frame.take(slice(0, k + 1)))
        np.testing.assert_allclose(prefix[k], full[k], rtol=1e-9, atol=1e-12, equal_nan=True)


@settings(max_examples=100, deadline=None)
@given(draw=expressions.filter(lambda d: d.finite), seed=seeds)
def test_the_last_lookback_bars_decide_the_last_value(draw: Draw, seed: int) -> None:
    lookback = compile_expression(draw.text, Interval.D1).lookback
    frame = walk(seed, lookback + 50)
    whole = _run(draw.text, frame)[-1]
    tail = _run(draw.text, frame.take(slice(-lookback, None)))[-1]
    np.testing.assert_allclose(tail, whole, rtol=1e-9, atol=1e-12, equal_nan=True)


def test_only_a_tie_is_a_coin_toss() -> None:
    """The way out above does not hide a wrong value: only a flat window's own bars pass."""
    frame = walk(0, 60)
    v = inputs(frame)
    text = "sign(std(highest(open, 6), 6))"
    flat = _shaken(Draw(text, lambda v: g.std(g.highest(v["open"], 6), 6), True))
    draw = Draw(text, lambda v: g.elementwise("sign", flat.ref(v)), True)
    want = np.array(draw.ref(v))
    ties, decided = np.flatnonzero(want == 0), np.flatnonzero(want == 1)
    assert len(ties)
    assert len(decided)
    for bars, tossed in ((ties, True), (decided, False), (ties[:1], True), (decided[:1], False)):
        wrong = want.copy()
        wrong[bars] = 1 - wrong[bars]
        assert coin_toss(draw, v, wrong) is tossed


three_valued = st.lists(
    st.tuples(*[st.sampled_from((0.0, 0.0, 1.0, 1.0, float("nan")))] * 3), min_size=1, max_size=14
)


@settings(max_examples=300, deadline=None)
@given(rows=three_valued, n=st.integers(1, 8), least=st.integers(1, 8), data=st.data())
def test_a_decided_memory_is_the_same_however_the_undecided_bars_turn_out(
    rows: list[tuple[float, float, float]], n: int, least: int, data: st.DataObject
) -> None:
    """An undecided bar never hides behind a verdict: where a memory (LK11) is decided, any way to
    decide its undecided inputs gives that value."""
    a, b, c = (np.array(x) for x in zip(*rows, strict=True))

    def ways(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
        return np.stack([
            *(latch(a, b, n, both) for both in BOTH),
            toggle(a, b, n),
            count_since(a, b, n),
            then(a, b, max(n, least), least, c),
        ])  # fmt: skip

    said = ways(a, b, c)
    bits = data.draw(
        st.lists(st.sampled_from((0.0, 1.0)), min_size=3 * len(a), max_size=3 * len(a))
    )
    filled = np.where(np.isnan([a, b, c]), np.array(bits).reshape(3, -1), [a, b, c])
    found = ways(*filled)
    known = ~np.isnan(said)
    np.testing.assert_array_equal(found[known], said[known])
