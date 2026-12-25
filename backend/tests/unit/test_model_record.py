"""AG5 (ADR 0095): a model's daily returns by hand: each day's last bar, the first from the
capital, the symbols' mean on the days that have one."""

from __future__ import annotations

from datetime import date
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


def test_a_name_saved_again_is_another_model_and_a_record_before_the_stamp_is_kept(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    store = DocumentStore(tmp_path / "app.db", "model_records", ChartLabError)
    strategies = DocumentStore(tmp_path / "app.db", "strategies", ChartLabError)
    made: list[float] = []

    def compute(name: str, *_: object) -> rec.ModelRecord:
        made.append(len(made) + 1.0)
        return rec.ModelRecord(
            days=[1], returns=[made[-1]], holdout_from=date(2001, 1, 2), exact=True
        )

    monkeypatch.setattr(rec, "compute", compute)
    unused = cast("Any", None)
    records = Records(store, strategies, strategies, unused, unused, thread=False)
    strategies.put("M", 0, {"schema_version": 1, "model": {"family": "a"}})
    first = records.get("M").record
    assert first is not None
    assert first.returns == [1.0]
    again = records.get("M").record
    assert again is not None
    assert again.returns == [1.0]  # stored: not walked again
    # Deleted, then another model saved under its name: walked again.
    strategies.delete("M", 1)
    strategies.put("M", 0, {"schema_version": 1, "model": {"family": "b"}})
    assert records.peek("M") == ("computing", None)
    other = records.get("M").record
    assert other is not None
    assert other.returns == [2.0]
    # A record stored before the stamp (AG5's) is kept as it is.
    found = store.get("M")
    assert found is not None
    store.put("M", found[0], {k: v for k, v in found[1].items() if k != "model"})
    strategies.delete("M", 1)
    strategies.put("M", 0, {"schema_version": 1, "model": {"family": "c"}})
    kept = records.get("M").record
    assert kept is not None
    assert kept.returns == [2.0]


def test_a_robustness_check_leaves_the_model_the_same(tmp_path: Path) -> None:
    """BT3: a model's record and filter are of its rules, not of what was measured on it since."""
    strategies = DocumentStore(tmp_path / "app.db", "strategies", ChartLabError)
    unused = cast("Any", None)
    records = Records(strategies, strategies, strategies, unused, unused, thread=False)
    stamps: list[str | None] = []
    for revision, evidence in enumerate(
        ({"dsr": 1}, {"dsr": 1, "passport": None}, {"dsr": 1, "passport": {"a": 1}}, {"dsr": 2})
    ):
        strategies.put("M", revision, {"schema_version": 1, "model": {"evidence": evidence}})
        stamps.append(records.stamp("M"))
    assert stamps[0] == stamps[1] == stamps[2] != stamps[3]
