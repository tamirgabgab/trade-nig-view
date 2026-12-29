"""DH1 (ADR 0291): no key, ``.env`` or real database in git; the repository is public.

GitHub's own scan refuses the keys it knows at a push; this one fails before it, and holds the
project's: Alpaca, Claude, Telegram, GitHub, a private key, and ``BACKUP_PASSWORD``. The fakes the
tests use are named here, each whole: a new one is added on purpose.
"""

from __future__ import annotations

import re
import subprocess

from app.config import REPO_ROOT

#: Keys, by their shapes; the last is the one ``scripts/backup-password`` makes.
KEYS = re.compile(
    r"\b(?:PK|AK)[A-Z0-9]{18}\b"  # Alpaca, paper and live
    r"|\bsk-ant-[A-Za-z0-9_-]{16,}"
    r"|\b\d{8,10}:[A-Za-z0-9_-]{35}\b"  # a Telegram bot
    r"|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{30,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|(?<![\w-])(?:[a-hjkmnp-z2-9]{5}-){5}[a-hjkmnp-z2-9]{5}(?![\w-])"
)
#: A value after one of ``.env``'s secret names, where only an empty one belongs.
SET = re.compile(
    r"^\s*(?:export\s+|\$env:)?((?:ALPACA|TIINGO|TWELVEDATA|MASSIVE|STOOQ|ANTHROPIC)_API\w*|"
    r"TELEGRAM_BOT_TOKEN|TELEGRAM_CHAT_ID|BACKUP_PASSWORD)[ \t]*=[ \t]*"
    r"(?:['\"](?!made-up)[^'\"]{8,}|(?!made-up)[^\s#'\"]{8,})",
    re.MULTILINE,
)
#: Where a line of ``.env`` may be pasted (a made-up one says so).
TEXTS = (".env", ".example", ".md", ".mjs", ".ps1", ".sh", ".yml")
FAKES = {
    "sk-ant-test-chat-0123456789",
    "sk-ant-test-0123456789-secret",
    "sk-ant-api03-abcdefghijkl",
    "sk-ant-snapshot-0123456789",
    "7000000001:AAHk-fake_secret_part_0123456789abc",
    "123456789:ABCdefGHIjklMNOpqrSTUvwxYZ012345678",
    "PKSENTINEL0123456789",
}
DATABASES = re.compile(r"\.(?:db|sqlite3?|enc)(?:-wal|-shm)?$")
SYNTHETIC = re.compile(r"^backend/tests/fixtures/appdb/app-v\d+\.db$")


def _tracked() -> list[str]:
    done = subprocess.run(  # noqa: S603 - fixed arguments
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z"],  # noqa: S607 - git on PATH
        capture_output=True,
        text=True,
        check=True,
    )
    return [name for name in done.stdout.split("\0") if name]


def _found(text: str) -> list[str]:
    return [k for k in KEYS.findall(text) if k not in FAKES]


def test_the_patterns_find_what_they_are_for() -> None:
    made_up = [
        "PK" + "A1" * 9,
        "sk-ant-api03-" + "a" * 20,
        "1234567890:" + "a" * 35,
        "ghp_" + "a" * 36,
        "-----BEGIN PRIVATE" + " KEY-----",
        "-".join(["ab2de"] * 6),
    ]
    for key in made_up:
        assert _found(f'key = "{key}"') == [key]
    assert SET.search("BACKUP_PASSWORD" + "=abcde-fghjk-mnpqr")
    assert SET.search("$env:BACKUP_PASSWORD" + " = 'some words of mine'")
    assert not SET.search("$env:BACKUP_PASSWORD" + " = 'made-up-for-this-run'")
    assert not SET.search("BACKUP_PASSWORD=\nBACKUP_DIR=C:\\somewhere\\long")


def test_no_key_is_in_a_tracked_file() -> None:
    wrong: list[str] = []
    for name in _tracked():
        path = REPO_ROOT / name
        if not path.is_file():  # deleted, not committed yet
            continue
        text = path.read_bytes().decode("latin-1")
        if _found(text) or (name.endswith(TEXTS) and SET.search(text)):
            wrong.append(name)  # its name only: the report of a failure is public too
    assert wrong == []


def test_no_env_file_or_real_database_is_tracked() -> None:
    names = _tracked()
    assert [n for n in names if n.split("/")[-1].startswith(".env")] == [".env.example"]
    assert [n for n in names if DATABASES.search(n) and not SYNTHETIC.match(n)] == []
    assert [n for n in names if n.startswith("data/")] == []
