"""What ChartLab keeps secret and what leaves the machine (DEF11, ADR 0141).

One list of the keys (read by Settings > Keys & privacy and Market data's status) and one of the
places the backend calls, built from the modules' own URLs: a test fails on a URL in the code that
:data:`DESTINATIONS` does not name. Only whether a key is set ever leaves here, never a key.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit

from app.config import Settings
from app.data.providers import alpaca, alpaca_stream, tiingo
from app.macro import boi
from app.models.settings import AppSettings, Claude
from app.notify import telegram

KeyId = Literal["alpaca", "anthropic", "tiingo", "telegram", "backup"]


@dataclass(frozen=True)
class Key:
    id: KeyId
    name: str
    #: The ``.env`` variables it needs (all of them).
    env: tuple[str, ...]
    #: How to set it.
    command: str
    used_for: str


KEYS: tuple[Key, ...] = (
    Key(
        "alpaca",
        "Alpaca market data",
        ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY"),
        r".\scripts\alpaca-keys.ps1",
        "Bars, quotes, the live stream, news and trading halts (market data only)",
    ),
    Key(
        "anthropic",
        "Anthropic (Claude)",
        ("ANTHROPIC_API_KEY",),
        "Add ANTHROPIC_API_KEY to .env",
        "The Claude tasks: translate, ideas, research, leaderboard, reviews, why and the chat",
    ),
    Key("tiingo", "Tiingo", ("TIINGO_API_KEY",), "Add TIINGO_API_KEY to .env", "Daily bars"),
    Key(
        "telegram",
        "Telegram bot",
        (telegram.ENV_TOKEN, telegram.ENV_CHAT),
        r".\scripts\telegram-setup.ps1",
        "Alerts to your phone (Settings > Notifications)",
    ),
    Key(
        "backup",
        "Backup password",
        ("BACKUP_PASSWORD",),
        r".\scripts\backup-password.ps1",
        "Encrypts the backups copied to the second folder (Settings > Storage)",
    ),
)

KEY = {key.id: key for key in KEYS}


def keys_set(env: Settings) -> dict[str, bool]:
    """Whether each key is in ``.env``: a key of two parts needs both."""
    return {key.id: all(getattr(env, name.lower()) is not None for name in key.env) for key in KEYS}


@dataclass(frozen=True)
class Destination:
    name: str
    host: str
    sends: str
    when: str
    key: KeyId | None


def _host(url: str) -> str:
    return urlsplit(url).hostname or url


#: The Claude tasks, as Settings > Claude names them.
CLAUDE_TASKS = tuple(n for n in Claude.model_fields if n not in {"max_tokens", "budget_usd"})
#: Where the Claude client sends (``main`` passes it, so ``ANTHROPIC_BASE_URL`` cannot move it).
ANTHROPIC_URL = "https://api.anthropic.com"

DESTINATIONS: tuple[Destination, ...] = (
    Destination(
        "Yahoo Finance",
        "*.finance.yahoo.com",
        "A symbol, an interval and dates (through yfinance)",
        "Bars and quotes the cache does not hold, when Yahoo is in the provider order",
        None,
    ),
    Destination(
        "Alpaca market data",
        _host(alpaca.BASE_URL),
        "Symbols, intervals and dates; the two keys in the request's headers",
        "Bars, quotes, news and corporate actions, when Alpaca is in the provider order",
        "alpaca",
    ),
    Destination(
        "Alpaca stream",
        _host(alpaca_stream.STREAM_URL),
        "The two keys once when it connects, then the symbols to follow",
        "A live chart, the paper agents and the trading halts",
        "alpaca",
    ),
    Destination(
        "Tiingo",
        _host(tiingo.BASE_URL),
        "A symbol and dates; the key in the request's header",
        "Daily bars, when Tiingo is in the provider order",
        "tiingo",
    ),
    Destination(
        "Bank of Israel",
        _host(boi.BASE_URL),
        "A series' code (CPI, the rate, the dollar)",
        "When the macro series are older than their refresh time",
        None,
    ),
    Destination(
        "Anthropic (Claude)",
        _host(ANTHROPIC_URL),
        "The task's prompt: symbols, numbers (results, metrics, prices) and your own words where "
        "the task takes them. A chat sends your questions, the screen's context while 'this "
        "screen' is on (the view, symbol, interval, indicators, tab and selected drawing) and the "
        "answers of the tools Claude calls, which include your journal's notes and the paper "
        "accounts; every call shows in the conversation. Never a key (a prompt is checked against "
        "the keys before it goes)",
        f"Only when you ask: {', '.join(CLAUDE_TASKS)}",
        "anthropic",
    ),
    Destination(
        "Telegram",
        _host(telegram.BASE_URL),
        "An alert's message (its title, symbol, price and time) to your private chat; the bot's "
        "token in the URL",
        "When an alert that rings Telegram fires, the daily alive and gap messages, a test",
        "telegram",
    ),
)


def log_level(settings: AppSettings, env: Settings) -> str:
    """Settings' log level, or ``LOG_LEVEL`` of ``.env`` when none is chosen."""
    return settings.privacy.log_level or env.log_level.upper()


#: The root and uvicorn's own loggers, which keep their level and do not pass records up.
LOGGERS = ("", "uvicorn", "uvicorn.error", "uvicorn.access")


def apply_log_level(settings: AppSettings, env: Settings) -> None:
    """:func:`log_level`, at once, on ChartLab's log and uvicorn's."""
    for name in LOGGERS:
        logging.getLogger(name).setLevel(log_level(settings, env))
