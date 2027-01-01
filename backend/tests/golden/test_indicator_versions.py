"""No indicator's numbers move under the same version (ADR 0332): the version is all that an account
that runs is told of a change (``tests/indicator_values.py``)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from app.analysis.expr_eval import FUNCTIONS
from app.indicators.catalog import CATALOG
from tests.indicator_values import EXPRESSIONS, moved, recorded


@pytest.mark.parametrize("spec_id", sorted(CATALOG))
def test_its_numbers_are_those_recorded_with_its_version(spec_id: str) -> None:
    spec = CATALOG[spec_id]
    assert spec_id in recorded(), "a new indicator: scripts/engine_snapshot.py --write records it"
    version = recorded()[spec_id][0]
    where = moved(spec)
    if spec.version == version:
        assert where is None, (
            f"{where}: its numbers moved under version {version}. Not meant: fix the code. Meant "
            "(the user's decision, with an ADR): raise `version` in its spec, which an account "
            "that reads it then writes in its journal, and run scripts/engine_snapshot.py --write"
        )
    assert spec.version == version, "its new version: scripts/engine_snapshot.py --write records it"


def test_every_output_has_a_value_in_what_is_recorded() -> None:
    assert recorded().keys() == CATALOG.keys()
    for spec_id, (_, values) in recorded().items():
        for output in CATALOG[spec_id].outputs:
            name = output.name
            assert any(sum(of[name][0]) > 0 for of in values.values()), f"{spec_id}: {name}"
    missing = [name for name in FUNCTIONS if not any(f"{name}(" in text for text in EXPRESSIONS)]
    assert missing == []


@pytest.mark.parametrize("change", ["a value", "a gap"])
def test_one_bar_that_moves_is_seen(monkeypatch: pytest.MonkeyPatch, change: str) -> None:
    spec = CATALOG["rsi"]

    def compute(*args: Any) -> Any:
        out = {k: v.copy() for k, v in spec.compute(*args).items()}
        out["rsi"][500] = out["rsi"][500] * (1 + 1e-5) if change == "a value" else float("nan")
        return out

    monkeypatch.setitem(CATALOG, "rsi", replace(spec, compute=compute))
    assert moved(CATALOG["rsi"]) == "1D {}: rsi"
