"""DT2/DT3 regression: with "Same time of day" off and no flat-by of the user's own, the Trade plan
and the setup's history give the very numbers they gave before those rounds (recorded in
``dt2_snapshot.json`` by ``snapshot_dt2.py`` on the code before them). Re-recorded by DT16 (ADR
0140) after the volatility's month window became each bar's own (DT-D13): on these frames, under
a year long, the bar rate is still settling, so the early sigma and every number from it moved;
and again after a both bar's held MFE stopped at the target (DT-D9): the excursions moved."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import numpy as np

from tests.unit.analysis.snapshot_dt2 import snapshot

SNAPSHOT = json.loads(Path(__file__).with_name("dt2_snapshot.json").read_text())
#: Fields DT2 added to the plan's summary, at their values when the session clock is off.
ADDED: dict[str, Any] = {"p_flat": 0.0, "flat_fan": None}


def _same(now: Any, before: Any, where: str) -> None:
    if isinstance(now, dict) and isinstance(before, dict):
        a, b = cast("dict[str, Any]", now), cast("dict[str, Any]", before)
        for key, value in ADDED.items():
            if key in a and key not in b:
                assert a.pop(key) == value, f"{where}.{key}"
        assert sorted(a) == sorted(b), where
        for key in a:
            _same(a[key], b[key], f"{where}.{key}")
    elif isinstance(now, list) and isinstance(before, list):
        x, y = cast("list[Any]", now), cast("list[Any]", before)
        assert len(x) == len(y), where
        for i, (u, v) in enumerate(zip(x, y, strict=True)):
            _same(u, v, f"{where}[{i}]")
    elif isinstance(now, float) and isinstance(before, float):
        np.testing.assert_allclose(now, before, rtol=1e-12, atol=1e-15, err_msg=where)
    else:
        assert now == before, where


def test_the_plan_and_the_history_are_unchanged() -> None:
    now = json.loads(json.dumps(snapshot(), sort_keys=True))
    _same(now, SNAPSHOT, "snapshot")
