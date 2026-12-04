"""AG5 (ADR 0095): a model's daily returns by hand: each day's last bar, the first from the
capital, the symbols' mean on the days that have one."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest

from app.agent import record as rec
from app.agent.record import Records, combined, daily
from app.errors import ChartLabError
from app.storage.documents import DocumentStore


def test_each_day_from_its_last_bar() -> None:
    days = np.array([10, 10, 11, 13, 13, 13])
    equity = np.array([101.0, 102.0, 99.0, 100.0, 98.0, 103.0])
    got = daily(days, equity, 100.0)
    assert list(got) == [10, 11, 13]
    assert got[10] == pytest.approx(0.02)
    assert got[11] == pytest.approx(99 / 102 - 1)
    assert got[13] == pytest.approx(103 / 99 - 1)
    assert daily(np.array([], dtype=np.int64), np.array([]), 100.0) == {}


def test_the_mean_of_the_symbols_that_have_a_day() -> None:
    days, returns = combined([{1: 0.01, 2: 0.03}, {2: -0.01, 3: 0.05}])
    assert days == [1, 2, 3]
    assert returns == pytest.approx([0.01, 0.01, 0.05])


def test_a_failure_is_tried_again_an_hour_later(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    store = DocumentStore(tmp_path / "app.db", "model_records", ChartLabError)
    strategies = DocumentStore(tmp_path / "app.db", "strategies", ChartLabError)
    calls: list[str] = []

    def compute(name: str, *_: object) -> rec.ModelRecord:
        calls.append(name)
        raise ChartLabError("No bars of AAPL could be loaded")

    monkeypatch.setattr(rec, "compute", compute)
    now = [1000.0]
    monkeypatch.setattr(rec.time, "monotonic", lambda: now[0])
    unused = cast("Any", None)  # compute is replaced: no bars, no profiles
    records = Records(store, strategies, strategies, unused, unused, thread=False)
    assert records.get("M").status == "failed"
    assert records.get("M").note == "No bars of AAPL could be loaded"
    assert calls == ["M"]
    now[0] += rec.RETRY_S
    assert records.get("M").status == "failed"
    assert calls == ["M", "M"]
