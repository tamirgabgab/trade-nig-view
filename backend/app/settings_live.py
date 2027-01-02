"""The settings document as the backend uses it at once (DEF5, ADR 0129).

Every reader asks :class:`LiveSettings` when it needs a value: the document is read again only
when its revision changed (one indexed ``SELECT`` a call), so a value saved in Settings applies to
the next request, in this backend and in the separate processes (the backfill and collect
scripts, the backup CLI), which build their own. A field never saved (``None``) is the value of
``.env`` (:class:`app.config.Settings`), as before DEF5; ``OFFLINE=1`` in the environment always
wins. A document this version cannot read (a newer one's) reads as every default.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import date
from pathlib import Path

from pydantic import ValidationError

from app.config import Settings
from app.errors import ChartLabError
from app.models.bars import Interval
from app.models.settings import (
    AppSettings,
    SettingsDocument,
    settings_v1_to_v2,
    settings_v2_to_v3,
    settings_v3_to_v4,
    settings_v4_to_v5,
    settings_v5_to_v6,
    settings_v6_to_v7,
    settings_v7_to_v8,
    settings_v8_to_v9,
)
from app.storage.backup import BARS_PERIODS, Policy
from app.storage.documents import DocumentStore
from app.storage.schema import ensure, finish

logger = logging.getLogger(__name__)

#: The one document's name in its table.
NAME = "app"
#: Its migration steps (each step's docstring says what it moved).
STEPS = (
    settings_v1_to_v2,
    settings_v2_to_v3,
    settings_v3_to_v4,
    settings_v4_to_v5,
    settings_v5_to_v6,
    settings_v6_to_v7,
    settings_v7_to_v8,
    settings_v8_to_v9,
)
GB = 1e9


def settings_store(app_db: Path, not_found: type[ChartLabError] = ChartLabError) -> DocumentStore:
    """The settings' table of ``app_db``."""
    return DocumentStore(app_db, "settings", not_found, steps=STEPS)


def read_settings(store: DocumentStore) -> SettingsDocument:
    """The saved document, or revision 0 and every default when never saved."""
    found = store.get(NAME)
    if found is None:
        return SettingsDocument(revision=0, settings=AppSettings())
    revision, document, updated_at = found
    stored = {k: v for k, v in document.items() if k != "schema_version"}
    return SettingsDocument(
        revision=revision, updated_at=updated_at, settings=AppSettings.model_validate(stored)
    )


class LiveSettings:
    """The document read by revision, and the values the backend uses (``.env`` under it)."""

    def __init__(self, store: DocumentStore, env: Settings) -> None:
        self._store, self.env = store, env
        self._lock = threading.Lock()
        self._revision = -1
        self._settings = AppSettings()

    def get(self) -> AppSettings:
        with self._lock:
            revision = self._store.revision(NAME)
            if revision != self._revision:
                try:
                    self._settings = read_settings(self._store).settings
                except (ValidationError, ValueError):
                    logger.warning("The saved settings could not be read; the defaults are used")
                    self._settings = AppSettings()
                self._revision = revision
            return self._settings

    def providers(self) -> list[str]:
        """The provider chain's order (after a restart: the chain is built once)."""
        chosen = self.get().market_data.providers
        return list(chosen) if chosen is not None else list(self.env.data_providers)

    def offline(self) -> bool:
        return self.env.offline or self.get().market_data.offline

    def refresh_ttl_s(self) -> float:
        minutes = self.get().market_data.bars_cache_min
        return self.env.refresh_ttl_s if minutes is None else minutes * 60.0

    def minute_ttl_s(self) -> float:
        return float(self.get().market_data.minute_cache_s)

    def macro_ttl_s(self) -> float:
        hours = self.get().market_data.macro_hours
        return self.env.macro_ttl_s if hours is None else hours * 3600.0

    def news_poll_s(self) -> float:
        return self.get().market_data.news_min * 60.0

    def backup_dir(self) -> Path | None:
        chosen = self.get().storage.backup_dir
        return self.env.backup_dir if chosen is None else Path(chosen)

    def back_to(self, base: Interval) -> date:
        """The first day the backfill takes an intraday series of ``base`` back to."""
        years = self.get().market_data.backfill_from
        year = {Interval.H1: years.h1, Interval.MIN5: years.m5}.get(base, years.m1)
        return date(year, 1, 1)

    def research_since(self) -> date:
        """The first day of the research universe's daily bars (Settings > Quant, QB4)."""
        return date(self.get().quant.research_from, 1, 1)

    def backup_policy(self) -> Policy:
        """Settings > Storage's backups, as the backup thread reads them before each pass."""
        s = self.get().storage
        password = self.env.backup_password  # .env's, as every key
        return Policy(
            hour=s.backup_hour,
            tiers=(s.keep_daily, s.keep_weekly, s.keep_monthly),
            bars_every=BARS_PERIODS[s.bars_every],
            bars_keep=s.bars_keep,
            mirror=self.backup_dir(),
            password=None if password is None else password.get_secret_value(),
        )

    def close(self) -> None:
        self._store.close()

    def memory(self) -> float:
        """The bytes a request may need before it is refused."""
        return self.get().storage.memory_gb * GB


def live_settings(env: Settings) -> LiveSettings:
    """A process's own reader of ``app.db``'s settings (the scripts' side)."""
    return LiveSettings(settings_store(env.chartlab_data_dir / "app.db"), env)


def started(env: Settings) -> tuple[LiveSettings, Settings]:
    """A process's reader, and ``env`` with the start-up values the document sets (the provider
    order and Offline), as the app takes them at its start; ``app.db`` brought to the code's
    schema version first, or refused (AB3), as the backend does."""
    opened = ensure(env.chartlab_data_dir / "app.db")
    live = live_settings(env)
    finish(opened, live.backup_policy())
    update = {"offline": live.offline(), "data_providers": live.providers()}
    return live, env.model_copy(update=update)


def background_seconds(settings: Callable[[], AppSettings]) -> float:
    """Settings > Market data's wait between the background threads' looks (DEF12); 15 minutes
    when the document cannot be read now (a locked ``app.db`` must not stop the thread)."""
    try:
        return settings().market_data.background_min * 60.0
    except Exception:
        logger.exception("Reading the background interval failed: 15 minutes")
        return 15 * 60.0
