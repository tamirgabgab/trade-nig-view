"""No indicator's numbers move under the same version (ADR 0332): the version is all that an account
that runs is told of a change (``tests/indicator_values.py``)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from app.analysis.expr_eval import FUNCTIONS
from app.indicators.catalog import CATALOG
from app.indicators.expr import compiled
from app.indicators.ma import MA_TYPES
from app.indicators.registry import Params
from app.models.bars import BarFrame, FloatArray
from tests import indicator_values
from tests.indicator_values import EXPRESSIONS, moved, recorded, unrecorded


@pytest.mark.parametrize("spec_id", sorted(CATALOG))
def test_its_numbers_are_those_recorded_with_its_version(spec_id: str) -> None:
    spec = CATALOG[spec_id]
    new = "scripts/engine_snapshot.py --write records it"
    assert spec_id in recorded(), new
    version = recorded()[spec_id][0]
    if spec.version == version:
        where = moved(spec)
        assert where is None, (
            f"{where}: its numbers moved under version {version}. Not meant: fix the code. Meant "
            "(the user's decision, with an ADR): raise `version` in its spec, which an account "
            "that reads it then writes in its journal, and run scripts/engine_snapshot.py --write"
        )
    assert spec.version == version, new
    assert unrecorded(spec) == [], new  # an option added, say: no number moved, no new version


def test_every_output_has_a_value_in_what_is_recorded() -> None:
    assert recorded().keys() == CATALOG.keys()
    for spec_id, (_, values) in recorded().items():
        for output in CATALOG[spec_id].outputs:
            name = output.name
            assert any(sum(of[name][0]) > 0 for of in values.values()), f"{spec_id}: {name}"
    plain = [text for text in EXPRESSIONS if not compiled(text).indicators]
    assert [name for name in FUNCTIONS if not any(f"{name}(" in text for text in plain)] == []


def _bend(
    monkeypatch: pytest.MonkeyPatch, spec_id: str, bend: Callable[[FloatArray], None]
) -> None:
    spec = CATALOG[spec_id]

    def compute(*args: Any) -> dict[str, FloatArray]:
        out = {k: v.copy() for k, v in spec.compute(*args).items()}
        for values in out.values():
            bend(values)
        return out

    monkeypatch.setitem(CATALOG, spec_id, replace(spec, compute=compute))


@pytest.mark.parametrize("to", [1 + 1e-5, float("nan")], ids=["a value", "a gap"])
def test_one_bar_that_moves_is_seen(monkeypatch: pytest.MonkeyPatch, to: float) -> None:
    def bend(values: FloatArray) -> None:
        values[500] *= to

    _bend(monkeypatch, "rsi", bend)
    assert moved(CATALOG["rsi"]) == "1D {}: rsi"


def test_an_average_that_moves_is_seen_wherever_it_is_chosen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kama = MA_TYPES["kama"]

    def above(x: FloatArray, length: int, volume: FloatArray) -> FloatArray:
        return 1.05 * kama.fn(x, length, volume)

    monkeypatch.setitem(MA_TYPES, "kama", replace(kama, fn=above))
    read = [k for k, s in CATALOG.items() if any("kama" in p.options for p in s.params)]
    assert len(read) > 7
    assert [k for k in read if moved(CATALOG[k]) is None] == []


def test_an_expression_does_not_move_with_what_it_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    def bend(values: FloatArray) -> None:
        values *= 1.05

    _bend(monkeypatch, "rsi", bend)
    assert moved(CATALOG["expr"]) is None
    _bend(monkeypatch, "expr", bend)
    assert moved(CATALOG["expr"]) is not None


def test_an_expression_by_position_outlives_a_parameters_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rsi = CATALOG["rsi"]

    def old(params: Params) -> Params:
        return {**params, "length": params["period"]}

    def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
        return rsi.compute(frame, old(params))

    def warmup(params: Params) -> int:
        return rsi.warmup(old(params))

    def lookback(params: Params) -> int:
        return rsi.total_lookback(old(params))

    new = replace(
        rsi,
        version=rsi.version + 1,
        params=tuple(replace(p, name="period") if p.name == "length" else p for p in rsi.params),
        compute=compute,
        warmup=warmup,
        lookback=lookback,
    )
    monkeypatch.setitem(CATALOG, "rsi", new)
    compiled.cache_clear()
    try:
        assert moved(CATALOG["expr"]) is None
    finally:
        compiled.cache_clear()


def test_what_is_no_longer_accepted_is_a_move(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(CATALOG, "rsi", replace(CATALOG["rsi"], params=()))
    compiled.cache_clear()
    assert str(moved(CATALOG["expr"])).endswith("no longer accepted")
    compiled.cache_clear()


def test_an_addition_moves_nothing_and_waits_to_be_recorded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(indicator_values, "EXPRESSIONS", (*EXPRESSIONS, "close * 2"))
    assert moved(CATALOG["expr"]) is None
    assert len(unrecorded(CATALOG["expr"])) == 2  # on each frame
