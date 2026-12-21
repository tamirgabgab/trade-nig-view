"""NT2's tail (``app.analysis.watch.tail_bars``): every registry indicator on its defaults gives on
the last bar of the tail the value it gives on the whole history (``rtol=1e-9``), on the e2e
universe's long daily history; the ones in ``UNBOUNDED`` do not, which is why watchers refuse them.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analysis.watch import UNBOUNDED, tail_bars
from app.backtest.signals import IndicatorSource
from app.data.bar_service import BarService
from app.indicators.catalog import CATALOG
from app.indicators.registry import resolve_params
from app.models.bars import BarFrame, Interval


def _last(
    service: BarService, full: BarFrame, n: int | None, spec_id: str, params: Mapping[str, object]
) -> dict[str, float]:
    info = service.resolve("AAPL")
    frame = full if n is None else full.take(slice(-n, None))
    source = IndicatorSource(
        frame,
        Interval.D1,
        lambda _: full,
        [],
        info,
        lambda other, iv: service.get_bars(other, iv, limit=10**9).frame,
    )
    return {k: float(v[-1]) for k, v in source(spec_id, None, params).items()}


def test_every_bounded_indicator_reads_the_same_last_value_on_the_tail(
    e2e_client: TestClient,
) -> None:
    service = cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service)
    full = service.get_bars("AAPL", Interval.D1, limit=10**9, positive=False).frame
    assert len(full) > 5000, "the history must be longer than the longest tail"
    checked = 0
    for spec in CATALOG.values():
        params = dict(resolve_params(spec, {}))
        n = tail_bars(spec.warmup(params) + 1)
        whole, tail = (
            _last(service, full, None, spec.id, params),
            _last(service, full, n, spec.id, params),
        )
        if spec.id in UNBOUNDED:
            continue
        for name, want in whole.items():
            assert tail[name] == pytest.approx(want, rel=1e-9, abs=1e-12, nan_ok=True), (
                f"{spec.id}.{name}"
            )
        checked += 1
    assert checked > 40


def test_the_unbounded_ones_differ_on_the_tail(e2e_client: TestClient) -> None:
    service = cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service)
    full = service.get_bars("AAPL", Interval.D1, limit=10**9, positive=False).frame
    anchor = int(full.time[100])  # long before the tail's first bar
    for spec_id, params in (("obv", {}), ("accdist", {}), ("avwap", {"anchor": anchor})):
        spec = CATALOG[spec_id]
        resolved = dict(resolve_params(spec, params))
        n = tail_bars(spec.warmup(resolved) + 1)
        whole = _last(service, full, None, spec_id, resolved)
        tail = _last(service, full, n, spec_id, resolved)
        assert any(not np.isclose(tail[k], v, equal_nan=True) for k, v in whole.items()), spec_id
