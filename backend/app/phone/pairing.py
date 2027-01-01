"""The paired phones, and the one-time code that pairs one (PH1, ADR 0320).

A code of eight digits lives five minutes and dies at its fifth wrong try, so a guess succeeds once
in 20 million codes. The right one gives the phone a random key of 256 bits; only the key's SHA-256
is kept, in ``data/phone/paired.json`` (not in ``app.db``: a restored backup brings no phone back).
A key that random needs no slow hash: there is nothing to guess. A phone unused for 90 days is
forgotten.

``data/phone/address.txt`` is the setup script's: the name the private network gives this computer.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, TypeAdapter, ValidationError

logger = logging.getLogger(__name__)

CODE_S = 300.0
TRIES = 5
IDLE_S = 90 * 86400.0
#: How old the file's "last seen" may be while a phone is in use.
SEEN_S = 300.0

Event = Literal["paired", "refused"]


class Phone(BaseModel):
    id: str
    #: What it is ("Android"), from its browser.
    name: str
    #: The SHA-256 of its key, never the key.
    key: str
    paired: float
    seen: float


_FILE = TypeAdapter(list[Phone])


@dataclass
class Code:
    digits: str
    expires: float
    tries: int = TRIES


def address(folder: Path) -> str | None:
    """The computer's name on the private network, or None before the setup script ran."""
    try:
        return (folder / "address.txt").read_text("utf-8-sig").strip().lower() or None
    except OSError:
        return None


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


class Phones:
    """Thread-safe. ``said`` hears of a phone that was paired and of a code that wrong tries ended:
    the event, the phone's or the code's own id, and what the phone is."""

    def __init__(
        self,
        folder: Path,
        said: Callable[[Event, str, str], None] | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._path, self._said, self._clock = folder / "paired.json", said, clock
        self._lock = threading.Lock()
        self._code: Code | None = None
        self._phones = self._read()
        self._written = 0.0

    def _read(self) -> list[Phone]:
        try:
            return _FILE.validate_json(self._path.read_bytes())
        except FileNotFoundError:
            return []
        except (OSError, ValidationError):  # closed is the safe side: the phones pair again
            logger.warning("%s could not be read: every phone has to be paired again", self._path)
            return []

    def _save(self, phones: list[Phone]) -> None:
        """``phones`` from now on: on the disk first, so a write that failed changed nothing."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        new = self._path.with_suffix(".new")
        new.write_bytes(_FILE.dump_json(phones, indent=1))
        os.replace(new, self._path)
        self._phones, self._written = phones, self._clock()

    def _forget(self) -> None:
        """Leave out the phones unused for too long, and all of them once the file is gone (the
        setup script's ``--remove``, while ChartLab runs)."""
        last = self._clock() - IDLE_S
        there = self._path.exists()
        self._phones = [p for p in self._phones if there and p.seen >= last]

    def all(self) -> list[Phone]:
        """The paired phones, the last one seen first."""
        with self._lock:
            self._forget()
            return sorted(self._phones, key=lambda p: -p.seen)

    def start(self) -> Code:
        """A new code; the one before it is dead."""
        with self._lock:
            self._code = Code(f"{secrets.randbelow(10**8):08d}", self._clock() + CODE_S)
            return self._code

    def code(self) -> Code | None:
        with self._lock:
            return self._alive()

    def _alive(self) -> Code | None:
        if self._code is not None and self._clock() >= self._code.expires:
            self._code = None
        return self._code

    def pair(self, typed: str, name: str) -> str | None:
        """The new phone's key for the right code, which is then used up; None for any other."""
        with self._lock:
            code = self._alive()
            if code is None:
                return None
            if not hmac.compare_digest(typed.encode(), code.digits.encode()):
                code.tries -= 1
                if code.tries > 0:
                    return None
                self._code = None
                event: tuple[Event, str] = ("refused", f"{code.expires:.0f}")
                key = None
            else:
                key, now = secrets.token_urlsafe(32), self._clock()
                phone = Phone(
                    id=secrets.token_hex(8), name=name, key=_hash(key), paired=now, seen=now
                )
                self._forget()
                self._save([*self._phones, phone])
                self._code = None
                event = ("paired", phone.id)
        if self._said is not None:
            self._said(*event, name)
        return key

    def who(self, key: str | None) -> Phone | None:
        """The phone that holds ``key``, seen now."""
        if not key:
            return None
        hashed = _hash(key)
        with self._lock:
            self._forget()
            phone = next((p for p in self._phones if hmac.compare_digest(p.key, hashed)), None)
            if phone is None:
                return None
            phone.seen = self._clock()
            if phone.seen - self._written >= SEEN_S:
                try:
                    self._save(self._phones)
                except OSError:  # only "last seen" is late
                    logger.warning("%s could not be written", self._path)
            return phone

    def paired(self, phone_id: str) -> bool:
        with self._lock:
            return any(p.id == phone_id for p in self._phones)

    def disconnect(self, phone_id: str) -> bool:
        """Forget a phone, at once; False when there is none."""
        with self._lock:
            kept = [p for p in self._phones if p.id != phone_id]
            if len(kept) == len(self._phones):
                return False
            self._save(kept)
            return True
