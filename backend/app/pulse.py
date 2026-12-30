"""What a background loop leaves for the Status page (DH8, ADR 0298): when it started, when its last
turn ended, when one last worked, and why the last one failed. Written by the loop's thread and read
by the status monitor's; each field is replaced whole, so no lock is needed."""

from __future__ import annotations

import time
from collections.abc import Callable


def words(error: BaseException) -> str:
    """An error's own words, or its name when it has none."""
    return str(error) or type(error).__name__


class Pulse:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self.started: float | None = None
        self.turned: float | None = None  # the last turn's end, worked or not
        self.worked: float | None = None
        self.error: str | None = None  # the last turn's, until one works

    def begin(self) -> None:
        """The loop's thread started."""
        self.started = self._clock()

    def end(self, error: BaseException | str | None = None) -> None:
        """A turn ended: it worked, or ``error`` says why not."""
        self.turned = self._clock()
        self.error = words(error) if isinstance(error, BaseException) else error
        if self.error is None:
            self.worked = self.turned
