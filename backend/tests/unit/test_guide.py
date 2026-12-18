"""The user guide (Phase PU, ADR 0087): every chapter exists, every picture it shows is there,
every learn: link and in-chapter ``#anchor`` link resolves, and every control
``docs/guide/controls.json`` lists has a section, which is a heading.

The other half, that every control of the app has an entry there, is the E2E test
``frontend/e2e/guide-coverage.spec.ts``."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from app.api.learn import CONCEPT_PAGES, GUIDE_PAGES, GUIDE_PREFIX
from app.config import REPO_ROOT
from app.learn_links import anchor_of, heading_anchors, headings
from tests.unit.test_learn_pages import ALL_PAGES

GUIDE_DIR: Path = REPO_ROOT / "docs" / "guide"  # Settings.guide_dir's default
CONTROLS: Path = GUIDE_DIR / "controls.json"
_IMAGE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")
_LEARN_LINK = re.compile(r"\]\(learn:([^)\s]*)\)")
_LOCAL_LINK = re.compile(r"\]\(#([^)\s]*)\)")
_SECTION = re.compile(r"""['"](guide-[a-z-]+)#([a-z0-9-]+)['"]""")


def _chapter(slug: str) -> str:
    return (GUIDE_DIR / f"{slug.removeprefix(GUIDE_PREFIX)}.md").read_text(encoding="utf-8")


def _anchors(slug: str) -> set[str]:
    """The headings a link into page ``slug`` can target (a guide chapter or a learn page)."""
    if slug in GUIDE_PAGES:
        return heading_anchors(_chapter(slug))
    return heading_anchors((REPO_ROOT / "docs" / "indicators" / f"{slug}.md").read_text("utf-8"))


def test_every_chapter_has_its_page() -> None:
    assert {f"{GUIDE_PREFIX}{p.stem}" for p in GUIDE_DIR.glob("*.md")} == set(GUIDE_PAGES)


@pytest.mark.parametrize("slug", sorted(GUIDE_PAGES))
def test_a_chapters_headings_have_distinct_anchors(slug: str) -> None:
    """Two headings with one anchor: a link to it (a ? button) opens the first one only."""
    anchors = [anchor_of(h) for h in headings(_chapter(slug))]
    twice = {a for a in anchors if anchors.count(a) > 1}
    assert not twice, f"{slug}: headings share the anchors {sorted(twice)}"


@pytest.mark.parametrize("slug", sorted(GUIDE_PAGES))
def test_a_chapters_pictures_and_links_resolve(slug: str) -> None:
    markdown = _chapter(slug)
    for src in _IMAGE.findall(markdown):
        assert src.startswith("img/"), f"{slug}: a picture outside img/: {src}"
        assert (GUIDE_DIR / src).is_file(), f"{slug}: no picture {src}"
    for target in _LEARN_LINK.findall(markdown):
        page, _, anchor = target.partition("#")
        assert page in GUIDE_PAGES or page in ALL_PAGES or page in CONCEPT_PAGES, (
            f"{slug}: no page {page!r}"
        )
        assert not anchor or anchor in _anchors(page), f"{slug}: no heading #{anchor} in {page}"
    for anchor in _LOCAL_LINK.findall(markdown):
        assert anchor in _anchors(slug), f"{slug}: no heading #{anchor}"


def test_every_section_controls_json_names_is_a_heading() -> None:
    entries: dict[str, Any] = json.loads(CONTROLS.read_text(encoding="utf-8"))
    sections = {
        section for part in ("controls", "patterns", "manual") for section in entries[part].values()
    }
    for section in sorted(sections):
        page, _, anchor = section.partition("#")
        assert page in GUIDE_PAGES, f"controls.json: no chapter {page!r}"  # "todo" fails here
        assert anchor in _anchors(page), f"controls.json: no heading #{anchor} in {page}"
    for pattern in entries["patterns"]:
        re.compile(pattern)


def test_every_section_a_question_mark_opens_is_a_heading() -> None:
    """The `?` buttons' sections in the page's code (`guide="guide-chart#layouts"`)."""
    found = 0
    for path in (REPO_ROOT / "frontend" / "src").rglob("*.tsx"):
        for page, anchor in _SECTION.findall(path.read_text(encoding="utf-8")):
            found += 1
            assert page in GUIDE_PAGES, f"{path.name}: no chapter {page!r}"
            assert anchor in _anchors(page), f"{path.name}: no heading #{anchor} in {page}"
    assert found > 0
