"""DC1 (ADR 0276): the pending demo's steps, read from ``HANDOFF.md``."""

from __future__ import annotations

import re
from pathlib import Path

from app.config import REPO_ROOT
from app.demo.steps import SECTION, parse, read

RLM = "\u200f"
DOCUMENT = f"""# Handoff

7. **[ידני]** [RM1] לפני הסעיף: לא צעד.

{SECTION}
פתיחה.

**סימונים:**
- **[ידני]**: צריך את הידיים שלך.

**{RLM}Phase UX, המסכים**
הקדמה של המסלול.
244. {RLM}[UX13] להפעיל:
   ```powershell
   cd $HOME\\chartlab
     .\\scripts\\dev.ps1
   ```
246. **[ממשק]** {RLM}[UX5, {RLM}UX9] בסרגל **העליון**.
   **הערת OP3:** שורה שנייה.

**{RLM}WV9, הדמו של Phase WV**

1585. **[ידני, לפני 31/12]** {RLM}[RM] עד סוף השנה.
1585. **[יום דמו]** [ES7] אותו מספר.
2203. **[המתנה]** {RLM}[הגרף, לחפש] סימון שלא ברשימה.
3000. צעד בלי כלום

## כללים קבועים
1. **[ידני]** [RM1] אחרי הסעיף.
"""


def test_each_step_has_its_number_checker_tag_phase_and_text() -> None:
    steps = parse(DOCUMENT)
    assert [(s.id, s.kind, s.due, s.phase) for s in steps] == [
        ("244 [UX13]", "setup", None, "UX"),
        ("246 [UX5, UX9]", "interface", None, "UX"),
        ("1585 [RM]", "manual", "31/12", "RM"),
        ("1585 [ES7]", "demo_day", None, "ES"),
        ("2203 [הגרף, לחפש]", "manual", None, "WV"),  # the heading's phase
        ("3000 []", "setup", None, "WV"),
    ]
    assert steps[0].text == (
        "להפעיל:\n\n```powershell\ncd $HOME\\chartlab\n  .\\scripts\\dev.ps1\n```"
    )
    assert steps[1].text == "בסרגל **העליון**.\n\n**הערת OP3:** שורה שנייה."
    assert steps[2].text == "עד סוף השנה."
    assert [s.track for s in steps[1:3]] == ["Phase UX, המסכים", "WV9, הדמו של Phase WV"]


def test_a_windows_checkout_reads_the_same_and_no_file_is_no_step(tmp_path: Path) -> None:
    path = tmp_path / "HANDOFF.md"
    path.write_bytes(DOCUMENT.replace("\n", "\r\n").encode())
    assert read(path) == parse(DOCUMENT)
    assert read(tmp_path / "missing.md") == []
    assert parse("# Nothing here\n1. a line") == []


def test_every_numbered_line_of_the_real_section_is_one_step_of_its_own() -> None:
    document = (REPO_ROOT / "HANDOFF.md").read_text(encoding="utf-8")
    section = document.split(f"\n{SECTION}\n", 1)[1].split("\n## ", 1)[0]
    steps = parse(document)
    assert [s.number for s in steps] == [
        int(n) for n in re.findall(r"^(\d+)\. ", section, flags=re.MULTILINE)
    ]
    assert len({s.id for s in steps}) == len(steps)
    assert all(s.text for s in steps)
