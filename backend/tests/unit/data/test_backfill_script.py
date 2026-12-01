"""``python -m app.data.backfill`` (``scripts/backfill``): the queue without the app."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

from app import main as app_main
from app.config import Settings
from app.data import backfill
from app.data.backfill import FileLock
from app.data.providers.base import DataProvider
from app.models.bars import BarFrame, Interval
from tests.unit.data.factories import bars
from tests.unit.data.test_backfill import FakeAlpaca
from tests.unit.data.test_bar_service import FakeProvider
from tests.unit.data.test_bar_service_alpaca import session

TESTS = Path(__file__).parents[2]
TODAY = date.today()


def settings(tmp_path: Path, *, offline: bool = False) -> Settings:
    return Settings(
        offline=offline,
        chartlab_data_dir=tmp_path / "data",
        universe_file=TESTS.parents[1] / "frontend" / "e2e" / "data" / "universe.toml",
    )


def fakes(*, alpaca: bool) -> list[DataProvider]:
    daily = bars([TODAY - timedelta(days=d) for d in (2, 1)], [10.0, 11.0])
    minutes = session(TODAY - timedelta(days=1))
    sip = FakeAlpaca(
        "alpaca",
        BarFrame.empty(),
        only=set(),
        hourly=minutes,
        minutes={Interval.MIN5: minutes, Interval.MIN1: minutes},
    )
    return [FakeProvider("yahoo", daily), *([sip] if alpaca else [])]


def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *args: str, alpaca: bool = True) -> int:
    monkeypatch.setattr("app.config.get_settings", lambda: settings(tmp_path))

    def providers(_settings: Settings) -> list[DataProvider]:
        return fakes(alpaca=alpaca)

    monkeypatch.setattr(app_main, "build_providers", providers)
    return backfill.main(args)


def test_it_runs_until_every_series_reaches_2016(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(tmp_path, monkeypatch, "--minute", "aapl") == 0
    out = capsys.readouterr().out
    assert "OK   SPY        1D " in out
    assert "OK   AAPL       5m      back to 2016-01-01" in out
    assert "OK   AAPL       1m      back to 2016-01-01" in out
    assert "MSFT       1m" not in out  # not marked
    assert "^GSPC      5m" not in out  # an index: daily only
    assert "0 failed" in out
    # Run again: nothing is left but the newest windows.
    assert run(tmp_path, monkeypatch) == 0
    assert "back to 2016-01-01" in capsys.readouterr().out


def test_it_refuses_while_another_backfill_holds_the_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    app = FileLock(tmp_path / "data" / "backfill.lock")
    assert app.acquire()
    assert run(tmp_path, monkeypatch) == 1
    assert "Another backfill is running" in capsys.readouterr().out
    app.release()


def test_without_alpaca_only_the_daily_bars_come(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(tmp_path, monkeypatch, alpaca=False) == 0
    out = capsys.readouterr().out
    assert "No intraday backfill" in out
    assert "OK   AAPL       1D " in out


def test_bad_arguments_and_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(tmp_path, monkeypatch, "--what") == 2
    assert run(tmp_path, monkeypatch, "--minute", "^GSPC") == 2
    assert "^GSPC" in capsys.readouterr().out
    monkeypatch.setattr("app.config.get_settings", lambda: settings(tmp_path, offline=True))
    assert backfill.main([]) == 1


def test_the_marks_of_both_kinds_are_read_from_the_arguments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    marks = backfill.script_marks(["--minute", "aapl", "spy", "--flow", "msft"])
    assert marks == {"--minute": ["AAPL", "SPY"], "--flow": ["MSFT"]}
    assert backfill.script_marks([]) == {"--minute": [], "--flow": []}
    assert backfill.script_marks(["aapl"]) is None
    # E10: these fakes serve bars, not trades and quotes, so the order flow is refused by name.
    assert run(tmp_path, monkeypatch, "--flow", "aapl") == 2
    assert "trades and quotes of AAPL" in capsys.readouterr().out
