"""The pending demo's steps, read from ``HANDOFF.md`` (DC1, ADR 0276).

The document stays the one place they are written: nothing is copied or translated. A step is a
numbered line of the section ``## דמו שממתין לסוף`` and the indented lines under it::

    1979. **[ידני, לפני 31/12]** [RM] **Losses that would lower this year's tax**: ...

its number, who checks it (and by which day), the round's tag, then Markdown. A numbered line
with no mark prepares its track. The reader never raises on what it does not know: an unknown mark
is a step for the user, and with no section there are no steps.
"""

from __future__ import annotations

import re
from pathlib import Path
from textwrap import dedent
from typing import Literal

from pydantic import BaseModel, Field

SECTION = "## דמו שממתין לסוף"
Kind = Literal["manual", "interface", "video", "demo_day", "setup"]
#: The section's marks (its own legend); any other is the user's to check.
KINDS: dict[str, Kind] = {"ממשק": "interface", "סרטון": "video", "יום דמו": "demo_day"}
RLM = "\u200f"
_STEP = re.compile(
    rf"^(?P<number>\d+)\. {RLM}?(?:\*\*\[(?P<mark>[^\]]+)\]\*\*)?"
    rf"[ {RLM}]*(?:\[(?P<tag>[^\]]+)\])?[ {RLM}]*(?P<text>.*)$"
)
_DUE = re.compile(r"\d{1,2}/\d{1,2}")
#: A round's phase in its tag (``RM`` of ``RM8``, ``M`` of ``M0-M1``), else in the heading above
#: (``Phase WV``): a letter alone is a topic of its track.
_ROUND = re.compile(r"^([A-Z]{2,}(?![A-Za-z])|M(?=\d))")
_PHASE = re.compile(r"Phase ([A-Z]+)")


class DemoStep(BaseModel):
    id: str = Field(description="Its number and tag: two rounds share the numbers 1585 to 1588")
    number: int
    tag: str = Field(description="The round it belongs to, e.g. RM8 (empty: none written)")
    kind: Kind = Field(description="Who checks it; setup prepares the steps after it")
    due: str | None = Field(description="DD/MM, for a step with a last day")
    phase: str = Field(description="RM, UX...; empty when neither the tag nor the heading says")
    track: str = Field(description="The heading above it, as written")
    text: str = Field(description="Markdown, as written (Hebrew)")


def read(path: Path) -> list[DemoStep]:
    """The steps of ``path``, in its order (none: no such file)."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    return parse(text)


def parse(document: str) -> list[DemoStep]:
    steps: list[DemoStep] = []
    under: list[str] = []  # the lines under the last step
    track = ""

    def close() -> None:
        if steps and under:
            steps[-1].text = f"{steps[-1].text}\n\n{dedent('\n'.join(under))}".strip()
        under.clear()

    inside = False
    for line in document.splitlines():
        if line.startswith("## "):
            inside = line.strip() == SECTION
        elif not inside:
            continue
        elif found := _STEP.match(line):
            close()
            steps.append(_step(found, track))
        elif line.startswith("**") and line.rstrip().endswith("**"):
            close()
            track = line.strip().strip("*").replace(RLM, "")
        elif steps and (line.startswith(" ") or not line):
            under.append(line)
        else:
            close()
    close()
    return steps


def _step(found: re.Match[str], track: str) -> DemoStep:
    mark = found["mark"]
    tag = (found["tag"] or "").replace(RLM, "")
    due = _DUE.search(mark or "")
    phase = _ROUND.match(tag) or _PHASE.search(track)
    return DemoStep(
        id=f"{found['number']} [{tag}]",
        number=int(found["number"]),
        tag=tag,
        kind="setup" if mark is None else KINDS.get(mark.replace(RLM, "").strip(), "manual"),
        due=due[0] if due else None,
        phase=phase[1] if phase else "",
        track=track,
        text=found["text"],
    )
