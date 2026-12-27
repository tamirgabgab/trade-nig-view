"""No two files of a folder whose names differ only by case (``Clock.tsx`` and ``clock.ts``): on
Windows TypeScript and ESLint take them for one, and only CI's Windows job would say so."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parents[3]
FOLDERS = ("backend/app", "backend/tests", "frontend/src", "frontend/e2e", "scripts", "docs")


def test_no_two_names_differ_only_by_case() -> None:
    names: defaultdict[tuple[Path, str], set[str]] = defaultdict(set)
    for folder in FOLDERS:
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                names[path.parent, path.stem.casefold()].add(path.stem)
    assert [sorted(stems) for stems in names.values() if len(stems) > 1] == []
