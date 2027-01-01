"""The door a phone comes in by (PH1, ADR 0320, which amends ADR 0056).

A port of its own on 127.0.0.1, opened by ``app.serve`` only after ``scripts/phone-setup``; the
private network's proxy is pointed at it and at nothing else. The app's two other ports keep
answering this computer's own names alone. Every request at the door has to pass, in this order:

1. **The name.** ``Host`` is the one name the setup script wrote.
2. **Not from the internet.** A request the network marks as coming in from outside it
   (Tailscale's *funnel*) is refused, whatever it holds.
3. **Our own page.** Anything but a ``GET`` names this same origin.
4. **A paired phone.** The cookie holds the key it was given (``app.phone.pairing``). Without it
   there is the page that asks for the code, and what installs the app (its name and icons).
5. **The list.** ``READS``: what the phone's pages read, by name. A route that is not here is
   refused, a new one too, and nothing here writes (``tests/api/test_phone_door.py`` asks for each
   route of the app, and compares ``app.db`` before and after).
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from http import HTTPStatus
from pathlib import Path
from typing import cast
from urllib.parse import urlsplit

from fastapi import Request, Response
from fastapi.responses import FileResponse
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import StreamingResponse
from starlette.routing import compile_path
from starlette.types import Receive, Scope, Send

from app.errors import problem
from app.phone.pairing import IDLE_S, Phones

PORT = 8473
#: ``__Host-``: the browser takes it only over HTTPS, for this name alone and every path of it.
COOKIE = "__Host-chartlab-phone"
_CODE_BYTES = 16
PAGE = Path(__file__).parent / "page"
#: What a phone without a key may load: the page that asks for the code.
_PAIRING = {
    "/": ("index.html", "text/html"),
    "/index.html": ("index.html", "text/html"),
    "/pair.js": ("pair.js", "text/javascript"),
    "/pair.css": ("pair.css", "text/css"),
}

_GET = (
    # The shell
    "/health",
    "/settings",
    "/symbols",
    "/symbol-notes",
    "/quotes",
    "/live",
    "/halts",
    "/alerts",
    "/inbox",
    "/accounts/notes",
    "/status",
    "/strategy-profiles",
    "/learn",
    "/learn/{slug}",
    # Today, Calendar, a day, Markets and a symbol's page
    "/today",
    "/calendar",
    "/day",
    "/journal",
    "/journal/days",
    "/markets/overview",
    "/markets/macro",
    "/markets/macro/history",
    "/symbol-page",
    "/accounts/fills",
    "/backtest/runs",
    "/news",
    "/wall",
    # The chart
    "/bars",
    "/indicators",
    "/analysis/gaps",
    "/drawings/{symbol}",
    "/layouts",
    "/layouts/{name}",
    "/templates",
    "/watchlists",
    "/watchlists/holdings",
    "/screens/values",
    "/data-quality/actions",
    # The portfolio
    "/ledger/accounts",
    "/ledger/advance-due",
    "/ledger/allocation",
    "/ledger/allocation/days",
    "/ledger/baskets",
    "/ledger/chart",
    "/ledger/costs",
    "/ledger/day",
    "/ledger/decisions",
    "/ledger/employer",
    "/ledger/explain",
    "/ledger/goals",
    "/ledger/goals/{goal_id}/path",
    "/ledger/health",
    "/ledger/holdings",
    "/ledger/if-sold",
    "/ledger/income",
    "/ledger/month",
    "/ledger/overview",
    "/ledger/performance",
    "/ledger/reviews",
    "/ledger/risk",
    "/ledger/rules",
    "/ledger/sales",
    "/ledger/start",
    "/ledger/stress",
    "/ledger/tax-papers",
    "/ledger/tax-year",
    "/ledger/terms",
    "/ledger/theses",
    "/ledger/transactions",
    "/ledger/var",
    "/marks",
    # The Planner's apartment in the net worth
    "/planner/scenarios",
    "/planner/scenarios/{name}",
)
#: ``POST``s that compute an answer from their body and keep nothing.
_COMPUTED = (
    "/indicators/compute",
    "/planner/equity-compare",
    "/ledger/net-worth",
    "/ledger/wait",
    "/ledger/year-end",
)

READS: tuple[tuple[str, str], ...] = (
    *(("GET", f"/api{path}") for path in _GET),
    *(("POST", f"/api{path}") for path in _COMPUTED),
)
_LISTED = [(method, compile_path(path)[0]) for method, path in READS]

#: What Android reads to install the app (PH2, ADR 0321), sometimes without the page's cookie. They
#: say ChartLab's name, as the page that asks for the code does.
_ICONS = (
    "/manifest.webmanifest",
    "/icon-192.png",
    "/icon-512.png",
    "/icon-maskable-512.png",
)

Next = Callable[[Request], Awaitable[Response]]


def listed(method: str, path: str) -> bool:
    """Whether the phone may ask for it: an API route of the list, or a file of the app's page."""
    if path == "/api" or path.startswith("/api/"):
        return any(m == method and pattern.match(path) for m, pattern in _LISTED)
    return method == "GET"


def _name(agent: str) -> str:
    """What the phone is, for Settings: from its browser, in our words and never in its own."""
    return next((n for n in ("Android", "iPhone", "iPad", "Windows", "Mac") if n in agent), "Phone")


async def while_paired(
    phones: Phones, phone_id: str, chunks: AsyncIterator[bytes]
) -> AsyncIterator[bytes]:
    """A stream (live prices) ends with the pairing, not with the connection."""
    async for chunk in chunks:
        if not phones.paired(phone_id):
            return
        yield chunk


class Zipped(GZipMiddleware):
    """Answers at the door are compressed (PH2): a third of the bytes over a phone's network. The
    computer's ports stay as they were, and a stream is never held back."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        at_door = scope["type"] == "http" and scope["app"].state.door.at(Request(scope))
        await (super().__call__ if at_door else self.app)(scope, receive, send)


class Door:
    """``port`` is None when this process did not open it (development, or not set up)."""

    def __init__(self, address: str | None, port: int | None, phones: Phones) -> None:
        self.address, self.port, self.phones = address, port, phones

    @property
    def open(self) -> bool:
        return self.address is not None and self.port is not None

    def at(self, request: Request) -> bool:
        """Whether the request came in by the door: by the socket it came on, which no header
        can change."""
        return self.port is not None and request.scope["server"][1] == self.port

    async def answer(self, request: Request, call_next: Next) -> Response:
        """The refusals of the module's list, then the app's own answer."""
        refusal = self._refusal(request)
        if refusal is not None:
            return refusal
        # The router's own path: a ``#`` or ``?`` sent as %23 or %3F would cut the URL's short.
        path = str(request.scope["path"])
        if request.method == "POST" and path == "/pair":
            return await self._pair(request)
        if request.method == "GET" and path in _ICONS:
            return await call_next(request)
        key = request.cookies.get(COOKIE)
        phone = self.phones.who(key)
        if key is None or phone is None:
            return self._unpaired(request, path)
        if not listed(request.method, path):
            detail = "Not on the phone: open ChartLab on the computer"
            return problem(request, HTTPStatus.FORBIDDEN, detail, "not_on_the_phone")
        response = await call_next(request)
        if path.startswith("/api/"):
            # No amount stays in the browser's own cache (what is kept on purpose is PH4's).
            response.headers["Cache-Control"] = "no-store"
            if response.headers.get("content-type", "").startswith("text/event-stream"):
                stream = cast("StreamingResponse", response)
                chunks = cast("AsyncIterator[bytes]", stream.body_iterator)
                stream.body_iterator = while_paired(self.phones, phone.id, chunks)
        elif path == "/":
            self._give(response, key)  # each opening starts its 90 days again
        return response

    def _refusal(self, request: Request) -> Response | None:
        """What is refused before the key is looked at."""
        netloc = request.headers.get("host", "")
        try:
            host = urlsplit(f"//{netloc}").hostname
        except ValueError:
            host = None
        if self.address is None or host != self.address:
            return problem(request, HTTPStatus.BAD_REQUEST, "Invalid host header", "invalid_host")
        if "tailscale-funnel-request" in request.headers:
            detail = "ChartLab never answers the internet: turn the funnel off"
            return problem(request, HTTPStatus.FORBIDDEN, detail, "from_the_internet")
        origin = request.headers.get("origin", "")
        if request.method != "GET" and origin.partition("://")[2] != netloc:
            detail = "Only this app's own page may ask for that"
            return problem(request, HTTPStatus.FORBIDDEN, detail, "foreign_origin")
        return None

    @staticmethod
    def _unpaired(request: Request, path: str) -> Response:
        """The page that asks for the code, and nothing else."""
        if request.method == "GET" and path in _PAIRING:
            name, kind = _PAIRING[path]
            return FileResponse(PAGE / name, media_type=kind, headers={"Cache-Control": "no-store"})
        detail = "This phone is not paired with ChartLab"
        return problem(request, HTTPStatus.UNAUTHORIZED, detail, "phone_not_paired")

    async def _pair(self, request: Request) -> Response:
        """The code typed on the phone's page (its digits are the whole body), for a key."""
        size = request.headers.get("content-length", "")
        short = size.isdecimal() and int(size) <= _CODE_BYTES  # a longer body is not read
        typed = (await request.body()).decode("ascii", "replace") if short else ""
        key = self.phones.pair(typed, _name(request.headers.get("user-agent", "")))
        if key is None:
            detail = "That code does not open ChartLab"
            return problem(request, HTTPStatus.FORBIDDEN, detail, "code_refused")
        response = Response(status_code=HTTPStatus.NO_CONTENT)
        self._give(response, key)
        return response

    @staticmethod
    def _give(response: Response, key: str) -> None:
        response.set_cookie(
            COOKIE, key, max_age=int(IDLE_S), secure=True, httponly=True, samesite="strict"
        )
