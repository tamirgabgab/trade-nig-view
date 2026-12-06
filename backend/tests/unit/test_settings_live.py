"""The settings the backend reads live (DEF5, ADR 0129): a field left empty is ``.env``'s, a change
applies at the next read without a restart, ``OFFLINE=1`` wins, and a broken document falls back
to the defaults."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from app.config import Settings
from app.models.bars import Interval
from app.models.settings import SCHEMA_VERSION, AppSettings
from app.settings_live import NAME, LiveSettings, settings_store, started
from app.storage import backup as bk
from tests.conftest import IsolatedSettings


def _live(tmp_path: Path, **env: object) -> tuple[LiveSettings, Settings]:
    settings = IsolatedSettings(chartlab_data_dir=tmp_path, **env)  # type: ignore[arg-type]
    return LiveSettings(settings_store(tmp_path / "app.db"), settings), settings


def _save(live: LiveSettings, **sections: dict[str, object]) -> None:
    """Save a document beside ``live`` (another window, or the API)."""
    document = AppSettings().model_dump(mode="json")
    for section, fields in sections.items():
        document[section] = {**document[section], **fields}
    _put(live, document)


def _put(live: LiveSettings, document: dict[str, object]) -> None:
    store = settings_store(live.env.chartlab_data_dir / "app.db")
    store.put(NAME, store.revision(NAME), {"schema_version": SCHEMA_VERSION, **document})


def test_an_empty_field_is_envs_and_a_saved_one_applies_at_the_next_read(tmp_path: Path) -> None:
    live, env = _live(tmp_path, refresh_ttl_s=123.0, data_providers=["yahoo"])
    assert (live.refresh_ttl_s(), live.providers(), live.backup_dir()) == (123.0, ["yahoo"], None)
    assert (live.minute_ttl_s(), live.news_poll_s(), live.macro_ttl_s()) == (
        60.0, 300.0, env.macro_ttl_s,
    )  # fmt: skip
    _save(
        live,
        market_data={"bars_cache_min": 2, "providers": ["alpaca", "yahoo"], "news_min": 1,
                     "backfill_from": {"h1": 2020, "m5": 2021, "m1": 2022}},
        storage={"backup_dir": str(tmp_path / "usb"), "memory_gb": 4, "backup_hour": 3},
    )  # fmt: skip
    assert (live.refresh_ttl_s(), live.providers(), live.news_poll_s()) == (
        120.0, ["alpaca", "yahoo"], 60.0,
    )  # fmt: skip
    assert live.memory() == 4e9
    assert [live.back_to(b) for b in (Interval.H1, Interval.MIN5, Interval.MIN1)] == [
        date(2020, 1, 1), date(2021, 1, 1), date(2022, 1, 1),
    ]  # fmt: skip
    policy = live.backup_policy()
    assert (policy.hour, policy.mirror, policy.bars_every) == (
        3, tmp_path / "usb", timedelta(days=7),
    )  # fmt: skip


def test_the_default_policy_is_the_one_before_def5(tmp_path: Path) -> None:
    live, _ = _live(tmp_path)
    assert live.backup_policy() == bk.Policy()
    assert [live.back_to(b) for b in (Interval.H1, Interval.MIN1)] == [date(2016, 1, 1)] * 2


def test_offline_in_the_environment_wins(tmp_path: Path) -> None:
    live, env = _live(tmp_path, offline=True)
    _save(live, market_data={"offline": False})
    assert live.offline() is True
    live, env = _live(tmp_path / "b")
    _save(live, market_data={"offline": True, "providers": ["yahoo"]})
    _, chosen = started(env.model_copy(update={"chartlab_data_dir": tmp_path / "b"}))
    assert (chosen.offline, chosen.data_providers) == (True, ["yahoo"])


def test_a_broken_document_reads_as_the_defaults(tmp_path: Path) -> None:
    live, _ = _live(tmp_path)
    _put(live, {"storage": {"memory_gb": "x"}})
    assert live.get() == AppSettings()
