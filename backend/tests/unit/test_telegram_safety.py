"""NT1 (ADR 0162): Telegram is reached at one host, from one module, with three methods.

The code and the scripts may name no Telegram host but ``api.telegram.org``, and only
``app/notify/telegram.py`` names it (the tests may, to check the redaction, and so may the E2E
specs, to check the screen that lists it); its Bot API calls use
only ``getMe``, ``sendMessage`` and ``getUpdates``; ``getUpdates`` (``setup_updates``) runs only in
the setup; and no other Bot API method (a webhook, a file, a deletion) is named anywhere. The scan
covers the same roots as the Alpaca safety test.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from app.config import REPO_ROOT
from app.notify import telegram
from tests.unit.test_alpaca_safety import SCANNED, SUFFIXES

CLIENT = REPO_ROOT / "backend" / "app" / "notify" / "telegram.py"
TESTS = REPO_ROOT / "backend" / "tests"
E2E = REPO_ROOT / "frontend" / "e2e"
HOST = re.compile(r"[a-z0-9.-]*telegram\.(?:org|me)\b|\bt\.me/", re.IGNORECASE)
#: Bot API methods ChartLab never calls: inbound (webhooks, updates), files, edits and chats.
OTHER_METHODS = re.compile(
    r"\b(?:setWebhook|deleteWebhook|getWebhookInfo|send(?:Photo|Document|Audio|Video|Voice|"
    r"Location|Contact|Poll|Dice|MediaGroup)|forwardMessages?|copyMessages?|deleteMessages?|"
    r"editMessage\w*|getFile|getChat\w*|leaveChat|banChatMember|setMyCommands|answerCallbackQuery)\b"
)


def violations(text: str, path: Path) -> list[str]:
    """What in ``text`` (the file at ``path``) breaks the rule (module docstring)."""
    found: list[str] = []
    for host in HOST.findall(text):
        if host.lower() != telegram.HOST:
            found.append(f"host {host}")
        elif path != CLIENT and TESTS not in path.parents and E2E not in path.parents:
            found.append(f"{host} outside app/notify/telegram.py")
    if TESTS not in path.parents:
        found += [f"Bot API method {m}" for m in OTHER_METHODS.findall(text)]
        if path != CLIENT and ("getUpdates" in text or "setup_updates" in text):
            found.append("getUpdates outside the setup")
    return found


def _files() -> list[Path]:
    this = Path(__file__).resolve()
    return [
        f
        for root in SCANNED
        for f in (
            [REPO_ROOT / root] if (REPO_ROOT / root).is_file() else (REPO_ROOT / root).rglob("*")
        )
        if f.is_file()
        and (f.suffix in SUFFIXES or (f.suffix == ".md" and root == ".claude/skills"))
        and f.resolve() != this
        and "node_modules" not in f.parts
        and "__pycache__" not in f.parts
    ]


def test_code_and_scripts_reach_telegram_from_one_module() -> None:
    files = _files()
    assert CLIENT in files
    assert any(f.name == "telegram-setup.ps1" for f in files)  # the scripts are scanned
    bad = {
        str(f.relative_to(REPO_ROOT)): found
        for f in files
        if (found := violations(f.read_text(encoding="utf-8", errors="replace"), f))
    }
    assert bad == {}


def _calls(tree: ast.AST, name: str) -> list[tuple[ast.Call, str]]:
    """Each call of ``self.<name>(...)`` in ``tree``, with the function it is in."""
    return [
        (node, fn.name)
        for fn in ast.walk(tree)
        if isinstance(fn, ast.FunctionDef)
        for node in ast.walk(fn)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == name
    ]


def test_the_client_calls_three_methods_and_get_updates_only_in_the_setup() -> None:
    tree = ast.parse(CLIENT.read_text(encoding="utf-8"))
    assert telegram.METHODS == ("getMe", "sendMessage", "getUpdates")
    methods = {
        node.args[0].value
        for node, _ in _calls(tree, "_call")
        if isinstance(node.args[0], ast.Constant)
    }
    assert methods == set(telegram.METHODS)
    assert all(isinstance(node.args[0], ast.Constant) for node, _ in _calls(tree, "_call"))
    assert {fn for _, fn in _calls(tree, "setup_updates")} == {"setup"}


@pytest.mark.parametrize(
    ("text", "path", "expected"),
    [
        (
            "https://api.telegram.org/bot",
            REPO_ROOT / "backend/app/x.py",
            "api.telegram.org outside",
        ),
        ("see https://core.telegram.org/bots", CLIENT, "host core.telegram.org"),
        ("open t.me/BotFather", REPO_ROOT / "scripts/x.ps1", "host t.me/"),
        ("client.setWebhook(url)", CLIENT, "Bot API method setWebhook"),
        ("bot.sendDocument(f)", REPO_ROOT / "backend/app/x.py", "Bot API method sendDocument"),
        ("bot.setup_updates()", REPO_ROOT / "backend/app/notify/service.py", "getUpdates outside"),
    ],
)
def test_the_scan_catches_each_kind_of_violation(text: str, path: Path, expected: str) -> None:
    assert any(v.startswith(expected) for v in violations(text, path))


def test_the_client_and_the_tests_pass_the_scan() -> None:
    assert violations("https://api.telegram.org/bot<token>/getUpdates", CLIENT) == []
    assert violations("'api.telegram.org' in line", TESTS / "unit" / "test_x.py") == []
