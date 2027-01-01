"""Application settings, loaded from environment variables and the repo-root ``.env`` file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime configuration. Field names map to upper-case env vars (``OFFLINE``, ...)."""

    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    offline: bool = False
    chartlab_data_dir: Path = REPO_ROOT / "data"
    # NoDecode: the env value is a comma-separated string, not JSON.
    chartlab_cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )
    # The names this machine answers to: any other Host (DNS rebinding) or a change from a page of
    # another origin (CSRF) is refused (ADR 0056). Both ports listen on this machine only
    # (ADR 0207).
    chartlab_allowed_hosts: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["localhost", "127.0.0.1", "::1"]
    )
    # The phone's port (PH1, ADR 0320), set by the launcher (app.serve) when it opened it; empty:
    # no door in this process.
    chartlab_phone_port: int | None = None
    log_level: str = "INFO"
    # The built frontend served at / (OP1, ADR 0207): set by the launcher (app.serve) and the E2E
    # backend; empty (development, the tests): the API only.
    chartlab_ui_dir: Path | None = None

    # Market data
    data_providers: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["yahoo", "tiingo"]
    )
    tiingo_api_key: SecretStr | None = None
    # Alpaca market data only (CLAUDE.md section 10, ADR 0040): never a trading or account call.
    alpaca_api_key_id: SecretStr | None = None
    alpaca_api_secret_key: SecretStr | None = None
    # Claude (the Strategy tab's free text, ADR 0039): only from here, never sent to the frontend.
    anthropic_api_key: SecretStr | None = None
    # Telegram (NT1, ADR 0162): the bot's token and the user's chat, only from here; never logged,
    # put in an error or sent to the frontend (``app.notify.telegram``).
    telegram_bot_token: SecretStr | None = None
    telegram_chat_id: SecretStr | None = None
    universe_file: Path = REPO_ROOT / "backend" / "config" / "universe.toml"
    #: The research universe's membership files (QB4, ADR 0148): ``app.data.research``.
    research_dir: Path = REPO_ROOT / "backend" / "config" / "research"
    fixtures_dir: Path = REPO_ROOT / "backend" / "fixtures"  # daily/, 1h/ (5m/, 1m/) inside
    refresh_ttl_s: float = 900.0
    macro_ttl_s: float = 6 * 3600.0  # Bank of Israel series: daily or monthly
    agent_thread: bool = True  # AG2: the live accounts' thread (tests step it by hand)
    # M0 (ADR 0091): the thread that backs app.db up daily and bars.db weekly into data/backups,
    # and a second folder for app.db's backups (a synced one, e.g. OneDrive; empty: none).
    backup_thread: bool = True
    backup_dir: Path | None = None
    # DH1 (ADR 0291): what the copies in that folder are encrypted with (empty: they are plain).
    backup_password: SecretStr | None = None
    notify_thread: bool = True  # NT1: the thread that sends the outbox (tests step it)
    relations_thread: bool = True  # QB5: the relationships lab's daily run (tests start it)
    ranking_thread: bool = True  # QB8: the ranking's nightly run (tests start it)
    status_thread: bool = True  # DH8: the background services' state, once a minute
    guard_thread: bool = True  # RM4: the portfolio's daily check (tests step it)
    research_agent_thread: bool = True  # NT7: the research agent's nightly run
    learn_dir: Path = REPO_ROOT / "docs" / "indicators"  # learn pages, <learn_slug>.md
    guide_dir: Path = REPO_ROOT / "docs" / "guide"  # the user guide (Phase PU), <chapter>.md, img/
    handoff_file: Path = REPO_ROOT / "HANDOFF.md"  # the pending demo's steps (DC1)
    strategies_dir: Path = REPO_ROOT / "strategies"  # the user's Python strategies, <name>.py

    @field_validator(
        "tiingo_api_key",
        "alpaca_api_key_id",
        "alpaca_api_secret_key",
        "anthropic_api_key",
        "telegram_bot_token",
        "telegram_chat_id",
        "backup_dir",
        "backup_password",
        "chartlab_ui_dir",
        mode="before",
    )
    @classmethod
    def _empty_key_is_none(cls, value: object) -> object:
        """``TIINGO_API_KEY=`` (empty, as in .env.example) means "no key"."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator(
        "chartlab_cors_origins", "chartlab_allowed_hosts", "data_providers", mode="before"
    )
    @classmethod
    def _split_csv(cls, value: object) -> object:
        """Accept a comma-separated string (as written in ``.env``) as well as a list."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings instance (cached)."""
    return Settings()
