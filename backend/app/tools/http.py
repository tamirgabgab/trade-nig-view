"""The catalogue's :data:`~app.tools.catalog.Send` over HTTP to the running app (XY7, ADR 0179).

Loopback only and never through a proxy: the app runs on this machine, at :data:`BASE`. A refused
connection is one line (:data:`NOT_RUNNING`); nothing is started.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from app.tools.catalog import Json, NotRunningError, Send

BASE = "http://127.0.0.1:8000/api"
#: A long history's indicator or a saved run can take a while.
TIMEOUT_S = 120
NOT_RUNNING = (
    "ChartLab is not running at http://127.0.0.1:8000: start it (desktop shortcut, or "
    ".\\scripts\\dev.ps1) and ask again."
)
TIMED_OUT = (
    f"ChartLab did not answer within {TIMEOUT_S} s: it is running but busy. Ask again, or for "
    "fewer rows."
)

_OPENER = build_opener(ProxyHandler({}))


def sender(base: str = BASE) -> Send:
    """HTTP to ``base`` (the app's API; tests pass a closed loopback port)."""

    def send(method: str, url: str, body: Mapping[str, Any] | None) -> tuple[int, Json]:
        data = None if body is None else json.dumps(body).encode()
        request = Request(base + url, data=data, method=method)  # noqa: S310 - loopback only
        request.add_header("Accept", "application/json")
        if data is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with _OPENER.open(request, timeout=TIMEOUT_S) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except HTTPError as error:
            raw = error.read()
            try:
                return error.code, json.loads(raw) if raw else None
            except ValueError:
                return error.code, None
        except TimeoutError as error:  # connected, then slower than TIMEOUT_S
            raise NotRunningError(TIMED_OUT) from error
        except (URLError, ConnectionError) as error:
            if isinstance(getattr(error, "reason", None), TimeoutError):
                raise NotRunningError(TIMED_OUT) from error
            raise NotRunningError(NOT_RUNNING) from error

    return send
