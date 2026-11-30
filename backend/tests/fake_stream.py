"""A scripted stand-in for Alpaca's websocket: no socket is opened in tests."""

from __future__ import annotations

import json
import queue
import threading
from typing import Any

WELCOME = [{"T": "success", "msg": "connected"}]
AUTHENTICATED = [{"T": "success", "msg": "authenticated"}]


def trade(
    symbol: str, stamp: str, price: float, *conditions: str, tape: str = "C"
) -> dict[str, Any]:
    """A trade message as the stream sends it (the fields the probe recorded)."""
    return {
        "T": "t",
        "S": symbol,
        "i": 1,
        "x": "V",
        "p": price,
        "s": 100,
        "c": list(conditions or ("@",)),
        "z": tape,
        "t": stamp,
    }


class Wire:
    """One connection: the frames the server will send (or the errors ``recv`` will raise), and
    what the client sent. A quiet ``recv`` times out at once, whatever it was asked to wait."""

    def __init__(self, *frames: list[dict[str, Any]] | BaseException) -> None:
        self._frames: queue.Queue[str | BaseException] = queue.Queue()
        self.sent: list[dict[str, Any]] = []
        self.closed = threading.Event()
        for frame in frames:
            self.push(frame)

    def push(self, frame: list[dict[str, Any]] | BaseException) -> None:
        self._frames.put(frame if isinstance(frame, BaseException) else json.dumps(frame))

    def recv(self, timeout: float | None = None) -> str | bytes:
        try:
            item = self._frames.get(timeout=0.01)
        except queue.Empty:
            raise TimeoutError from None
        if isinstance(item, BaseException):
            raise item
        return item

    def send(self, message: str) -> None:
        self.sent.append(json.loads(message))

    def __enter__(self) -> Wire:
        return self

    def __exit__(self, *_: object) -> None:
        self.closed.set()


def open_wire() -> Wire:
    """A connection that welcomes and accepts the keys."""
    return Wire(WELCOME, AUTHENTICATED)


class Wires:
    """``connect``: hands out the given connections in order; past them the network is down."""

    def __init__(self, *wires: Wire | BaseException) -> None:
        self._wires = list(wires)
        self.opened = 0

    def __call__(self) -> Wire:
        self.opened += 1
        if not self._wires:
            raise ConnectionRefusedError("no network")
        wire = self._wires.pop(0)
        if isinstance(wire, BaseException):
            raise wire
        return wire
