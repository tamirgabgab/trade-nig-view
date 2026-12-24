"""The documents' link check (OP2, ADR 0209): ``scripts/check_links.py`` on a small tree."""

from __future__ import annotations

import importlib.util
import subprocess
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import cast

from app.config import REPO_ROOT


def _script() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "check_links", REPO_ROOT / "scripts" / "check_links.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _broken() -> Callable[[Path, list[str]], list[str]]:
    return cast("Callable[[Path, list[str]], list[str]]", _script().broken)


def test_a_new_document_is_checked_before_git_knows_it(tmp_path: Path) -> None:
    git = ["git", "-C", str(tmp_path)]
    subprocess.run([*git, "init", "-q"], check=True)  # noqa: S603 - fixed arguments
    for name in ("old.md", "new.md", "ignored.md", "note.txt"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    (tmp_path / ".gitignore").write_text("ignored.md\n", encoding="utf-8")
    subprocess.run([*git, "add", "old.md"], check=True)  # noqa: S603 - fixed arguments

    documents = cast("Callable[[Path], list[str]]", _script().documents)

    assert sorted(documents(tmp_path)) == ["new.md", "old.md"]


def test_a_link_to_no_file_is_reported_with_its_line(tmp_path: Path) -> None:
    (tmp_path / "sub").mkdir()
    (tmp_path / "img").mkdir()
    (tmp_path / "docs" / "guide").mkdir(parents=True)
    for name in ("b.md", "img/p.png", "with space.md"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    lines = [
        "[b](b.md) and [part](b.md#part)",  # 1: files that exist
        "[gone](nope.md)",  # 2: broken
        "[web](https://example.com/x) [mail](mailto:a@b.c) [top](#top)",  # 3: not files
        "![picture](img/p.png) ![missing](img/q.png)",  # 4: the second is broken
        "```",
        "[in a fence](fenced.md)",
        "```",
        "`[inline](inline.md)` [folder](sub/) [spaced](with%20space.md)",  # 8: code, a folder, %20
        "1. a step",
        "   ```powershell",
        "   $r = $data[0](1)",  # 11: in a fence under a list item
        "   ```",
        "````md",
        "```",
        "[inner](inner.md)",  # 15: in a longer fence that holds a short one
        "```",
        "````",
        "[after](gone-after.md)",  # 18: broken, after the fences
        "``a`` [two](gone-two.md) ``b``",  # 19: broken, between two code spans of two backticks
        "a ` stray [hid](hid.md) `x`",  # 20: code from the stray backtick to the next one
    ]
    (tmp_path / "a.md").write_text("\n".join(lines), encoding="utf-8")
    # The app's own pages link by the app's names, checked by test_guide.py.
    (tmp_path / "docs" / "guide" / "x.md").write_text("[g](guide-chart#layouts)", encoding="utf-8")

    found = _broken()(tmp_path, ["a.md", "docs/guide/x.md", "b.md"])

    assert found == [
        "a.md:2: nope.md",
        "a.md:4: img/q.png",
        "a.md:18: gone-after.md",
        "a.md:19: gone-two.md",
    ]
