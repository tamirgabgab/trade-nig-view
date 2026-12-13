"""The Telegram client (NT1, ADR 0162): each recorded answer's error kind, plain text, the cut, and
the token and chat id never in an error or a log line, the setup's flow included."""

from __future__ import annotations

import logging
from pathlib import Path

import httpx2
import pytest
from pydantic import SecretStr

from app.config import Settings
from app.notify import telegram
from app.notify.telegram import MAX_TEXT, TelegramError, redact, write_env
from tests.fake_telegram import CHAT, TOKEN, FakeTelegram


def test_get_me_and_send_as_plain_text() -> None:
    fake = FakeTelegram("get_me", "send_ok")
    bot = fake.client()
    assert bot.get_me() == "chartlab_test_bot"
    bot.send("AAPL crossed 200.00")
    method, body = fake.calls[1]
    assert method == "sendMessage"
    assert body["chat_id"] == CHAT
    assert body["text"] == "AAPL crossed 200.00"
    assert "parse_mode" not in body  # plain text: nothing to escape


def test_an_expression_with_markup_characters_goes_as_it_is() -> None:
    """An expression watcher's line (NT3) holds < > & * _ ` [: no parse mode reads them."""
    fake = FakeTelegram("send_ok")
    line = "Mine <b>: close > sma(20) and pct(close, 1) * 2 < 3 & `x_y` [z] true"
    fake.client().send(line)
    _, body = fake.calls[0]
    assert body["text"] == line
    assert "parse_mode" not in body


def test_a_long_text_is_cut_under_telegrams_limit() -> None:
    fake = FakeTelegram("send_ok")
    fake.client().send("x" * 5000)
    assert len(fake.texts()[0]) == MAX_TEXT < 4096


@pytest.mark.parametrize(
    ("answer", "kind"),
    [
        ("rate_limited", "rate"),
        ("revoked", "auth"),
        ("malformed_token", "auth"),
        ("blocked", "chat"),
        ("chat_not_found", "chat"),
        ("too_long", "bad"),
        ("server_error", "network"),
    ],
)
def test_each_refusal_has_its_kind(answer: str, kind: str) -> None:
    with pytest.raises(TelegramError) as caught:
        FakeTelegram(answer).client().send("hi")
    assert caught.value.kind == kind
    assert caught.value.retry_after == (7.0 if kind == "rate" else None)


def _raise(error: type[httpx2.HTTPError]) -> FakeTelegram:
    def fail(request: httpx2.Request) -> httpx2.Response:
        raise error(f"failed {request.url}", request=request)  # pyright: ignore[reportCallIssue]

    return FakeTelegram(fail)


def test_no_connection_is_not_sent_but_a_lost_answer_may_have_been() -> None:
    with pytest.raises(TelegramError) as no_connection:
        _raise(httpx2.ConnectError).client().send("hi")
    assert no_connection.value.kind == "network"
    with pytest.raises(TelegramError) as lost:
        _raise(httpx2.ReadTimeout).client().send("hi")
    assert lost.value.kind == "unknown"  # never resent (module docstring)
    with pytest.raises(TelegramError) as read:
        _raise(httpx2.ReadTimeout).client().get_me()
    assert read.value.kind == "network"  # nothing was sent


def test_only_the_three_methods() -> None:
    with pytest.raises(ValueError, match="not allowed"):
        FakeTelegram("send_ok").client()._call("deleteMessage", {})  # pyright: ignore[reportPrivateUsage]


@pytest.mark.parametrize(
    "step",
    ["revoked", "rate_limited", "too_long", httpx2.ConnectError, httpx2.ReadTimeout],
)
def test_the_token_and_chat_id_appear_in_no_error_and_no_log_line(
    step: str | type[httpx2.HTTPError], caplog: pytest.LogCaptureFixture
) -> None:
    fake = FakeTelegram(step) if isinstance(step, str) else _raise(step)
    caplog.set_level(logging.DEBUG)
    with pytest.raises(TelegramError) as caught:
        fake.client().send("hi")
    error = caught.value
    seen = [str(error), repr(error), str(error.__cause__), str(error.__context__)]
    seen += [r.getMessage() for r in caplog.records]
    if isinstance(step, str):  # an answer came: httpx2 logged the request line, redacted
        assert any("api.telegram.org" in r.getMessage() for r in caplog.records)
    for text in seen:
        assert TOKEN not in text
        assert CHAT not in text
        assert TOKEN.split(":")[1] not in text
    assert error.__cause__ is None
    assert error.__context__ is None or error.__suppress_context__


def test_redact_hides_the_secrets_and_any_token_shape() -> None:
    other = "123456789:ABCdefGHIjklMNOpqrSTUvwxYZ012345678"
    text = f"url /bot{TOKEN}/sendMessage chat {CHAT} and {other}"
    clean = redact(text, (TOKEN, CHAT))
    assert all(secret not in clean for secret in (TOKEN, CHAT, other))
    assert clean.count("<hidden>") == 3


def _env(token: str | None = TOKEN, chat: str | None = None) -> Settings:
    return Settings(
        _env_file=None,  # pyright: ignore[reportCallIssue]
        telegram_bot_token=SecretStr(token) if token else None,
        telegram_chat_id=SecretStr(chat) if chat else None,
    )


def test_setup_reads_the_private_chat_writes_it_and_sends_a_test(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_bytes(  # bytes: Windows' text mode would turn each \r\n into \r\r\n
        b"OFFLINE=0\r\nTELEGRAM_BOT_TOKEN=x\r\nTELEGRAM_CHAT_ID=\r\nLOG_LEVEL=INFO\r\n"
    )
    fake = FakeTelegram("get_me", "updates_empty", "updates_private", "send_ok")
    said: list[str] = []
    code = telegram.setup(_env(), env_file, client=fake.client(chat=""), say=said.append)
    assert code == 0
    assert [m for m, _ in fake.calls] == ["getMe", "getUpdates", "getUpdates", "sendMessage"]
    assert fake.calls[-1][1]["chat_id"] == CHAT
    assert env_file.read_bytes().decode() == (
        f"OFFLINE=0\r\nTELEGRAM_BOT_TOKEN=x\r\nTELEGRAM_CHAT_ID={CHAT}\r\nLOG_LEVEL=INFO\r\n"
    )
    assert all(CHAT not in line and TOKEN not in line for line in said)


def test_setup_confirms_the_updates_it_read_so_the_long_poll_waits(tmp_path: Path) -> None:
    fake = FakeTelegram("get_me", "updates_group", "updates_empty", "updates_private", "send_ok")
    code = telegram.setup(_env(), tmp_path / ".env", client=fake.client(chat=""), say=print)
    assert code == 0
    offsets = [body["offset"] for method, body in fake.calls if method == "getUpdates"]
    assert offsets == [0, 900000003, 900000003]  # an empty answer keeps the offset


@pytest.mark.parametrize(
    ("answer", "says"),
    [
        ("updates_group", "private chat"),
        ("updates_two_people", "More than one person"),
        ("webhook_conflict", "webhook"),
        ("revoked", "refused"),
    ],
)
def test_setup_refuses_a_group_two_people_a_webhook_and_a_bad_token(
    tmp_path: Path, answer: str, says: str
) -> None:
    fake = FakeTelegram("revoked" if answer == "revoked" else "get_me", answer)
    ticks = iter([0.0, 1.0, 200.0])
    said: list[str] = []
    code = telegram.setup(
        _env(), tmp_path / ".env", client=fake.client(chat=""), clock=lambda: next(ticks),
        say=said.append,
    )  # fmt: skip
    assert code == 1
    assert any(says in line for line in said), said
    assert not (tmp_path / ".env").exists()


def test_setup_without_a_token_says_where_to_get_one(tmp_path: Path) -> None:
    said: list[str] = []
    assert telegram.setup(_env(token=None), tmp_path / ".env", say=said.append) == 1
    assert "BotFather" in said[0]


def test_check_sends_a_test_to_the_saved_chat() -> None:
    fake = FakeTelegram("get_me", "send_ok")
    said: list[str] = []
    assert telegram.check(_env(chat=CHAT), client=fake.client(), say=said.append) == 0
    assert fake.texts() == [telegram.TEST_TEXT]
    assert telegram.check(_env(), say=said.append) == 1  # no chat id yet


def test_write_env_appends_a_missing_line(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("A=1")
    write_env(env_file, "TELEGRAM_CHAT_ID", "5")
    assert env_file.read_text() == "A=1\nTELEGRAM_CHAT_ID=5\n"


def test_a_page_that_is_not_the_bot_apis_answer_was_not_sent() -> None:
    proxy = FakeTelegram(lambda request: httpx2.Response(407, text="<html>proxy</html>"))
    with pytest.raises(telegram.TelegramError) as caught:
        proxy.client().send("hi")
    assert caught.value.kind == "network"  # retried, not unconfirmed
