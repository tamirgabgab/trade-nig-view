"""The learn pages' headings and anchors, and the chat's links checked against them (XY8, ADR 0180).

A link to a page is ``[text](learn:slug)``, to a section ``[text](learn:slug#anchor)`` (the
frontend's ``learnLinks.ts``). The anchor rule is the frontend's: a heading's plain text in lower
case, every run of other characters as ``-``. ``tests/unit/test_guide.py`` checks the guide's own
links with these functions; the chat checks Claude's.
"""

from __future__ import annotations

import re
from collections.abc import Callable

_MD_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
#: A Markdown link or image: ``!``, the text, the target (a title after a space is dropped).
_ANY_LINK = re.compile(r"(!?)\[([^\]\n]*)\]\(\s*([^)\s]*)[^)]*\)")


def anchor_of(heading: str) -> str:
    """A heading's anchor, as the frontend makes it: its plain text (links keep their text, the
    marks * ` $ go) in lower case, every run of other characters as '-'."""
    text = re.sub(r"[*`$]", "", _MD_LINK.sub(r"\1", heading)).strip().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def headings(markdown: str, levels: tuple[str, ...] = ("## ", "### ")) -> list[str]:
    """The text of the page's headings at ``levels``, outside fenced code blocks."""
    found: list[str] = []
    fenced = False
    for line in markdown.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and line.startswith(levels):
            found.append(line.split(" ", 1)[1])
    return found


def heading_anchors(markdown: str, levels: tuple[str, ...] = ("## ", "### ")) -> set[str]:
    """Anchors of the headings a link can target: those without math (KaTeX renders math into
    text the anchor rule does not see, so such a heading has no stable anchor)."""
    return {anchor_of(h) for h in headings(markdown, levels) if "$" not in h}


def fix_links(text: str, markdown_of: Callable[[str], str | None]) -> str:
    """``text`` with only links that resolve: a ``learn:`` link to a page that is not there, any
    other link and any image become their text; a section that is not on its page is dropped from
    the link, which then opens the page at its top. ``markdown_of(slug)`` is the page, or None."""
    pages: dict[str, str | None] = {}

    def page(slug: str) -> str | None:
        if slug not in pages:
            pages[slug] = markdown_of(slug)
        return pages[slug]

    def one(match: re.Match[str]) -> str:
        image, label, target = match.group(1), match.group(2), match.group(3)
        if image or not target.startswith("learn:"):
            return label
        slug, _, anchor = target.removeprefix("learn:").partition("#")
        markdown = page(slug) if re.fullmatch(r"[a-z0-9-]+", slug) else None
        if markdown is None:
            return label
        if anchor and anchor not in heading_anchors(markdown):
            return f"[{label}](learn:{slug})"
        return f"[{label}](learn:{slug}{'#' + anchor if anchor else ''})"

    return _ANY_LINK.sub(one, text)
