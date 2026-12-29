"""Results kept by what they were computed from (DH2, ADR 0292).

The portfolio's screens compute the same daily values and the same walk of the VaR at every
request. A result is kept under a digest of its whole input (the transactions, the closes, the
dollar's rates, the days), so there is no event that must remember to drop it: an input that
changed is another key. In memory only: the ledger gets no second copy on the disk.
"""

from __future__ import annotations

import io
import pickle
import threading
from collections import OrderedDict
from collections.abc import Callable
from hashlib import blake2b


class _Slot[T]:
    """One result; its lock makes requests that ask for it together compute it once."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.made: tuple[T] | None = None


class Kept[T]:
    """The ``size`` results used last. A result is shared: its reader must not change it."""

    def __init__(self, size: int) -> None:
        self._size = size
        self._lock = threading.Lock()
        self._slots: OrderedDict[bytes, _Slot[T]] = OrderedDict()

    def get(self, inputs: object, make: Callable[[], T]) -> T:
        """``make()``, or what it gave for equal ``inputs`` (everything it reads; plain data,
        dataclasses and arrays). Equal pickles are equal inputs; the reverse may miss, and then
        it is only computed again."""
        written = io.BytesIO()
        pickler = pickle.Pickler(written, protocol=5)
        pickler.fast = True  # no memo: it would tell two equal strings from one used twice
        pickler.dump(inputs)
        key = blake2b(written.getbuffer(), digest_size=32).digest()
        with self._lock:
            slot = self._slots.setdefault(key, _Slot())
            self._slots.move_to_end(key)
            if len(self._slots) > self._size:
                self._slots.popitem(last=False)
        with slot.lock:
            if slot.made is None:
                slot.made = (make(),)
            return slot.made[0]

    def clear(self) -> None:
        with self._lock:
            self._slots.clear()
