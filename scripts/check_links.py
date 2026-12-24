"""Every relative link and picture in the Markdown names a file that exists (OP2, ADR 0209).

The check of a push that changes documents only (``.github/workflows/docs.yml``) and a static gate
of ``scripts/test``. Standard library only, so the docs workflow runs it with the runner's Python.

A link is ``[text](target)`` or ``![alt](target)``; one with a scheme (``https:``, ``mailto:``) or
only an ``#anchor`` is not a file, and code (fenced or inline) holds no links. ``target`` is read
relative to its file, without its ``#anchor``. The learn pages and the guide (``docs/indicators``,
``docs/guide``) are the app's own pages, with links the app resolves (``guide-chart#layouts``):
``backend/tests/unit/test_guide.py`` and ``test_learn_pages.py`` check those.

Run from anywhere: ``python scripts/check_links.py``; prints each broken link and exits 1.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
APP_PAGES = ("docs/indicators/", "docs/guide/")

# A fence (indented under a list item too) ends at a run of its character at least as long; a
# code span at a run of backticks as long as its opening one (CommonMark).
_CODE = re.compile(
    r"^[ \t]*((`|~)\2{2,}).*?^[ \t]*\1\2*[ \t]*$|(?<!`)(`+)(?!`)[^\n]+?(?<!`)\3(?!`)",
    re.MULTILINE | re.DOTALL,
)
# shortcut: reference links (`[name]: target`) are not read; none in the repo, add them when one is.
_LINK = re.compile(r"\]\(\s*([^)\s]+)")
_SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)


def _blank(match: re.Match[str]) -> str:
    """The code's text as spaces, its newlines kept, so a link's line number stays right."""
    return re.sub(r"[^\n]", " ", match.group(0))


def broken(root: Path, files: list[str]) -> list[str]:
    """``file:line: target`` for each link of ``files`` (paths relative to ``root``) to no file."""
    found: list[str] = []
    for name in files:
        if name.startswith(APP_PAGES):
            continue
        path = root / name
        text = _CODE.sub(_blank, path.read_text(encoding="utf-8"))
        for match in _LINK.finditer(text):
            target = match.group(1)
            if target.startswith("#") or _SCHEME.match(target):
                continue
            if not (path.parent / unquote(target.partition("#")[0])).exists():
                line = text.count("\n", 0, match.start()) + 1
                found.append(f"{name}:{line}: {target}")
    return found


def documents(root: Path) -> list[str]:
    """The Markdown files of ``root``: git's, and the new ones not added to it yet."""
    listed = subprocess.run(  # noqa: S603 - fixed arguments
        ["git", "-C", str(root), "ls-files", "-z", "-c", "-o", "--exclude-standard", "*.md"],  # noqa: S607 - git from PATH
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [name for name in listed.split("\0") if name]


def main() -> int:
    found = broken(ROOT, documents(ROOT))
    for line in found:
        print(line)
    if found:
        print(f"{len(found)} broken link(s): each names a file that does not exist.")
        return 1
    print("Every relative link in the Markdown names a file that exists.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
