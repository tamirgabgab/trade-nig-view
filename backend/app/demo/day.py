"""The demo day run from the app (DC1, ADR 0276): ``scripts/demo_day.py`` in a process of its own.

The script stays what it was, run by hand or from here: it asks the app's own API (the address the
page reached it at) and writes its report after each check, which is read back, so a report the
user ran in a terminal shows as well. One run at a time.
"""

from __future__ import annotations

import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from app.config import REPO_ROOT

SCRIPT = REPO_ROOT / "scripts" / "demo_day.py"
_LINE = re.compile(r"^(PASS|FAIL|SKIP)  (.+?\])  (.*) \((\d+) s\)$")
_OF = re.compile(r"of (\d+) checks")


class DemoDayLine(BaseModel):
    verdict: Literal["PASS", "FAIL", "SKIP"]
    step: str = Field(description="As a demo step's id, e.g. 1558 [XY17]")
    text: str = Field(description="The check and its reason: no amount, holding or key")
    seconds: int


class DemoDayState(BaseModel):
    running: bool
    failed: bool = Field(description="The last run from here ended with no report")
    at: float | None = Field(description="When the report was written, UTC epoch seconds")
    total: int | None = Field(description="How many checks there are")
    lines: list[DemoDayLine]


class DemoDay:
    def __init__(self, out: Path) -> None:
        self._out = out
        self._lock = threading.Lock()
        self._process: subprocess.Popen[bytes] | None = None

    def start(self, api: str) -> None:
        """Run the checks against ``api`` (nothing when a run is on)."""
        with self._lock:
            if self._process is not None and self._process.poll() is None:
                return
            self._out.unlink(missing_ok=True)  # the last run's report: this run writes its own
            self._process = subprocess.Popen(  # noqa: S603 - our script, on fixed arguments
                [sys.executable, str(SCRIPT), "--api", api, "--out", str(self._out)],
                cwd=REPO_ROOT / "backend",
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),  # Windows only
            )

    def stop(self) -> None:
        with self._lock:
            if self._process is not None and self._process.poll() is None:
                self._process.terminate()
                self._process.wait()
            self._process = None  # stopped, not failed

    def state(self) -> DemoDayState:
        with self._lock:
            running = self._process is not None and self._process.poll() is None
            tried = self._process is not None
        try:
            text, at = self._out.read_text(encoding="utf-8"), self._out.stat().st_mtime
        except OSError:
            return DemoDayState(
                running=running, failed=tried and not running, at=None, total=None, lines=[]
            )
        total = _OF.search(text)
        found = (_LINE.match(line) for line in text.splitlines())
        return DemoDayState(
            running=running,
            failed=False,
            at=at,
            total=int(total[1]) if total else None,
            lines=[
                DemoDayLine.model_validate(
                    {"verdict": m[1], "step": m[2], "text": m[3], "seconds": m[4]}
                )
                for m in found
                if m
            ],
        )
