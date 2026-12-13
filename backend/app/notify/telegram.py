"""Telegram's Bot API (NT1, ADR 0162): the only module that calls it, as ``providers/yahoo.py`` is
the only one that imports yfinance.

* **One host, three methods.** ``https://api.telegram.org`` only, outbound, and only ``getMe``,
  ``sendMessage`` and ``getUpdates``; ``getUpdates`` only from the setup (:func:`setup`, run by
  ``scripts/telegram-setup``), never from the backend (``test_telegram_safety.py``).
* **Plain text.** ``sendMessage`` has no ``parse_mode``: nothing to escape wrongly. A text is cut to
  :data:`MAX_TEXT` characters, under Telegram's 4,096.
* **The secrets.** The bot token is part of the Bot API's URL, so every error and log line that
  could carry it goes through :func:`redact`; ``httpx2`` logs each request's URL at INFO, so its
  loggers get :class:`Redacting`. A failed call raises :class:`TelegramError` with redacted text and
  no chained exception (whose message or request would carry the URL). The token and the chat id
  live in ``.env`` only (``TELEGRAM_BOT_TOKEN``, ``TELEGRAM_CHAT_ID``).
* **Limits.** At most one message a second (:class:`~app.data.ratelimit.TokenBucket`, Telegram's
  limit to one chat); the caller (``app.notify.service``) waits ``retry_after`` on a 429 and keeps
  the circuit breaker.

An error's ``kind`` says what to do next: ``rate`` (wait ``retry_after``), ``network`` (not sent:
retry with backoff), ``auth`` (the token was refused: the channel stops until the setup runs
again), ``chat`` (the bot may not write to the chat), ``bad`` (this message was refused: skip it),
and ``unknown`` (the request left and no answer came: it may have been delivered, so it is never
resent).
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
import time
from collections.abc import Callable, Iterable
from http import HTTPStatus
from pathlib import Path
from typing import Literal, cast

import httpx2

from app.config import REPO_ROOT, Settings
from app.data.ratelimit import TokenBucket

HOST = "api.telegram.org"
BASE_URL = "https://api.telegram.org"
METHODS = ("getMe", "sendMessage", "getUpdates")
MAX_TEXT = 4000  # Telegram's limit is 4,096 characters
READ_S, CONNECT_S = 10.0, 5.0
POLL_S = 20  # getUpdates' long poll in the setup
SETUP_WAIT_S = 120.0  # how long the setup waits for the user's message
ENV_TOKEN, ENV_CHAT = "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"
_TOKEN = re.compile(r"\d{5,}:[A-Za-z0-9_-]{20,}")  # a bot token's shape: <bot id>:<secret>
HIDDEN = "<hidden>"

ErrorKind = Literal["rate", "network", "auth", "chat", "bad", "unknown"]


class TelegramError(Exception):
    """A failed Bot API call; its text is redacted (module docstring)."""

    def __init__(self, message: str, kind: ErrorKind, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.kind, self.retry_after = kind, retry_after


def redact(text: str, secrets: Iterable[str] = ()) -> str:
    """``text`` without ``secrets`` (the token, the chat id) or anything shaped like a token."""
    for secret in secrets:
        if secret:
            text = text.replace(secret, HIDDEN)
    return _TOKEN.sub(HIDDEN, text)


class Redacting(logging.Filter):
    """Rewrites a record's message through :func:`redact` (``httpx2`` logs each request's URL)."""

    def __init__(self, secrets: Callable[[], Iterable[str]] = lambda: ()) -> None:
        super().__init__()
        self._secrets = secrets

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        clean = redact(message, self._secrets())
        if clean != message:
            record.msg, record.args = clean, None
        return True


#: The HTTP client's loggers: ``httpx2`` logs the request line, ``httpcore2`` the connection.
HTTP_LOGGERS = (
    "httpx2",
    "httpcore2.connection",
    "httpcore2.http11",
    "httpcore2.http2",
    "httpcore2.proxy",
)


def guard_logs(secrets: Callable[[], Iterable[str]]) -> None:
    """Redact the HTTP client's log lines (once a logger; called when a client is made)."""
    for name in HTTP_LOGGERS:
        logger = logging.getLogger(name)
        if not any(isinstance(f, Redacting) for f in logger.filters):
            logger.addFilter(Redacting(secrets))


class Telegram:
    """The Bot API for one bot and one chat."""

    def __init__(
        self,
        token: str,
        chat_id: str,
        *,
        http: httpx2.Client | None = None,
        bucket: TokenBucket | None = None,
    ) -> None:
        self._token, self._chat = token, chat_id
        self._http = http or httpx2.Client(timeout=httpx2.Timeout(READ_S, connect=CONNECT_S))
        self._bucket = bucket or TokenBucket(rate=1.0, capacity=1.0)
        guard_logs(lambda: (self._token, self._chat))

    def get_me(self) -> str:
        """The bot's username (the token works)."""
        result = self._call("getMe", {})
        name = cast(dict[str, object], result).get("username") if isinstance(result, dict) else None
        return str(name or "")

    def send(self, text: str) -> None:
        """Send ``text`` as plain text to the chat (cut to :data:`MAX_TEXT`)."""
        if len(text) > MAX_TEXT:
            text = text[: MAX_TEXT - 1] + "…"
        self._bucket.acquire()
        body: dict[str, object] = {
            "chat_id": self._chat,
            "text": text,
            "link_preview_options": {"is_disabled": True},
        }
        self._call("sendMessage", body, sending=True)

    def setup_updates(self, offset: int = 0, timeout: int = POLL_S) -> list[object]:
        """``getUpdates`` after ``offset`` (the ones before are confirmed, so the long poll waits
        for a new one): the setup's only call of it (:func:`setup`)."""
        body: dict[str, object] = {
            "offset": offset,
            "timeout": timeout,
            "allowed_updates": ["message"],
        }
        result = self._call("getUpdates", body, wait=timeout)
        return cast(list[object], result) if isinstance(result, list) else []

    def for_chat(self, chat_id: str) -> Telegram:
        """The same bot, connection and rate limit, for ``chat_id``."""
        return Telegram(self._token, chat_id, http=self._http, bucket=self._bucket)

    def close(self) -> None:
        self._http.close()

    def redact(self, text: str) -> str:
        return redact(text, (self._token, self._chat))

    def _call(
        self, method: str, body: dict[str, object], *, sending: bool = False, wait: int = 0
    ) -> object:
        if method not in METHODS:
            raise ValueError(f"Bot API method {method!r} is not allowed")
        url = f"{BASE_URL}/bot{self._token}/{method}"
        timeout = httpx2.Timeout(READ_S + wait, connect=CONNECT_S)
        failure: TelegramError | None = None
        response: httpx2.Response | None = None
        try:
            response = self._http.post(url, json=body, timeout=timeout)
        except (httpx2.ConnectError, httpx2.ConnectTimeout, httpx2.PoolTimeout) as e:
            failure = TelegramError(self.redact(f"No connection to Telegram: {e}"), "network")
        except httpx2.HTTPError as e:  # the request left: it may have arrived (module docstring)
            kind: ErrorKind = "unknown" if sending else "network"
            failure = TelegramError(self.redact(f"Telegram did not answer: {e}"), kind)
        if response is None:  # raised outside the handler: no context carries the URL
            raise failure or TelegramError("Telegram did not answer", "unknown")
        return self._result(response)

    def _result(self, response: httpx2.Response) -> object:
        try:
            data = cast(object, response.json())
        except ValueError:
            data = None
        if not isinstance(data, dict):
            # Not the Bot API's answer (a proxy's page): not sent, unless it said 2xx.
            kind: ErrorKind = "unknown" if response.is_success else "network"
            raise TelegramError(f"Telegram answered HTTP {response.status_code}", kind)
        answer = cast(dict[str, object], data)
        if answer.get("ok") is True:
            return answer.get("result")
        code = answer.get("error_code")
        status = code if isinstance(code, int) else response.status_code
        text = self.redact(str(answer.get("description") or f"HTTP {status}"))
        raise _error(status, text, answer.get("parameters"))


def _error(status: int, text: str, parameters: object) -> TelegramError:
    """The error of a refused call (module docstring)."""
    if status == HTTPStatus.TOO_MANY_REQUESTS:
        after = (
            cast(dict[str, object], parameters).get("retry_after")
            if isinstance(parameters, dict)
            else None
        )
        wait = float(after) if isinstance(after, int | float) else 5.0
        return TelegramError(f"Telegram's rate limit: {text}", "rate", retry_after=wait)
    if status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.NOT_FOUND):
        return TelegramError(
            f"The bot token was refused ({text}): run telegram-setup again", "auth"
        )
    if status == HTTPStatus.FORBIDDEN or "chat not found" in text.lower():
        return TelegramError(f"The bot may not write to the chat ({text})", "chat")
    if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
        return TelegramError(f"Telegram is unavailable ({text})", "network")
    return TelegramError(f"Telegram refused the message ({text})", "bad")


def configured(env: Settings) -> Telegram | None:
    """The client of ``.env``'s token and chat id; None when either is missing."""
    if env.telegram_bot_token is None or env.telegram_chat_id is None:
        return None
    return Telegram(
        env.telegram_bot_token.get_secret_value(), env.telegram_chat_id.get_secret_value()
    )


# ---------------------------------------------------------------------------- the setup script


def private_chats(updates: Iterable[object]) -> tuple[set[str], int, int]:
    """The private chats that wrote to the bot, how many other chats (groups) did, and the next
    update's offset (0: none)."""
    chats: set[str] = set()
    others = offset = 0
    for update in updates:
        one = cast(dict[str, object], update) if isinstance(update, dict) else {}
        number = one.get("update_id")
        if isinstance(number, int):
            offset = max(offset, number + 1)
        message = one.get("message")
        chat = cast(dict[str, object], message).get("chat") if isinstance(message, dict) else None
        if not isinstance(chat, dict):
            continue
        chat = cast(dict[str, object], chat)
        if chat.get("type") == "private" and isinstance(chat.get("id"), int):
            chats.add(str(chat["id"]))
        else:
            others += 1
    return chats, others, offset


def write_env(path: Path, name: str, value: str) -> None:
    """Set ``name=value`` in the ``.env`` at ``path``: its line replaced, or appended; every other
    line keeps its bytes."""
    text = ""
    if path.exists():
        with path.open(encoding="utf-8", newline="") as f:
            text = f.read()
    line = re.compile(rf"^[ \t]*{name}[ \t]*=[^\r\n]*", re.MULTILINE)
    if line.search(text):
        text = line.sub(lambda _: f"{name}={value}", text, count=1)
    else:
        text += ("" if text.endswith("\n") or not text else "\n") + f"{name}={value}\n"
    path.write_text(text, encoding="utf-8", newline="")


TEST_TEXT = "ChartLab is connected: alerts that ring Telegram arrive here. Paper only."


def setup(
    env: Settings,
    env_file: Path,
    *,
    client: Telegram | None = None,
    clock: Callable[[], float] = time.monotonic,
    say: Callable[[str], None] = print,
) -> int:
    """The setup script's flow: check the token with ``getMe``, read the chat id of the user's
    message with ``getUpdates``, write it to ``.env`` and send a test message. Never prints a
    secret. The exit code: 0 done, 1 refused or failed."""
    if env.telegram_bot_token is None:
        say(f"No {ENV_TOKEN} in .env: paste the token from Telegram's @BotFather after its '='.")
        return 1
    bot = client or Telegram(env.telegram_bot_token.get_secret_value(), "")
    try:
        name = bot.get_me()
        say(f"The token works: the bot is @{name}.")
        say(f"In Telegram, open @{name} and send it any message (waiting up to 2 minutes)...")
        end = clock() + SETUP_WAIT_S
        chats: set[str] = set()
        others = offset = 0
        while not chats and clock() < end:
            chats, more, after = private_chats(bot.setup_updates(offset))
            others, offset = others + more, after or offset
        if not chats:
            group = " Groups are not used: write to the bot in a private chat." if others else ""
            say(f"No message reached the bot.{group} Run the setup again.")
            return 1
        if len(chats) > 1:
            say("More than one person wrote to the bot: make a new bot and write to it alone.")
            return 1
        chat = chats.pop()
        write_env(env_file, ENV_CHAT, chat)
        say(f"Saved {ENV_CHAT} in .env.")
        bot.for_chat(chat).send(TEST_TEXT)
        say("Sent a test message. Restart ChartLab to use the new settings.")
        return 0
    except TelegramError as e:
        say(f"Telegram: {e}")
        return 1


def check(
    env: Settings, *, client: Telegram | None = None, say: Callable[[str], None] = print
) -> int:
    """Run again: ``getMe`` and a test message to the saved chat."""
    bot = client or configured(env)
    if bot is None:
        say(f"{ENV_TOKEN} or {ENV_CHAT} is missing in .env: run the setup.")
        return 1
    try:
        say(f"{ENV_TOKEN}: set (the bot is @{bot.get_me()}). {ENV_CHAT}: set.")
        bot.send(TEST_TEXT)
        say("Sent a test message.")
        return 0
    except TelegramError as e:
        say(f"Telegram: {e}")
        return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Set up or check ChartLab's Telegram bot")
    parser.add_argument("step", choices=("setup", "check"))
    step = parser.parse_args(argv).step
    env = Settings()
    if step == "setup":
        return setup(env, REPO_ROOT / ".env")
    return check(env)


if __name__ == "__main__":
    sys.exit(main())
