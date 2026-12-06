"""DT2/DT3 regression: with "Same time of day" off and no flat-by of the user's own, the Trade plan
and the setup's history give the very numbers they gave before those rounds (recorded in
``dt2_snapshot.json`` by ``snapshot_dt2.py`` on the code before them)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from tests.unit.analysis.snapshot_dt2 import snapshot

SNAPSHOT = json.loads(Path(__file__).with_name("dt2_snapshot.json").read_text())
#: Fields DT2 added to the plan's summary, at their values when the session clock is off.
ADDED = {"p_flat": 0.0, "flat_fan": None}


def _same(a: object, b: object, where: str) -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        for k, v in ADDED.items():
            if k in a and k not in b:
                assert a.pop(k) == v, f"{where}.{k}"
        assert sorted(a) == sorted(b), where
        for k in a:
            _same(a[k], b[k], f"{where}.{k}")
    elif isinstance(a, list) and isinstance(b, list):
        assert len(a) == len(b), where
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            _same(x, y, f"{where}[{i}]")
    elif isinstance(a, float) and isinstance(b, float):
        np.testing.assert_allclose(a, b, rtol=1e-12, atol=1e-15, err_msg=where)
    else:
        assert a == b, where


def test_the_plan_and_the_history_are_unchanged() -> None:
    now = json.loads(json.dumps(snapshot(), sort_keys=True))
    _same(now, SNAPSHOT, "snapshot")
