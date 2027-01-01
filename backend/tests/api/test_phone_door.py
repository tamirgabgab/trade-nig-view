"""The phone's door (PH1, ADR 0320): every route of the app through it, the locks, and that the
computer's own ports did not change."""

from __future__ import annotations

import asyncio
import re
import socket
import sqlite3
import threading
import time
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Any, cast

import httpx2 as httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from app.main import create_app
from app.phone.door import COOKIE, PORT, READS, Door, listed, while_paired
from app.phone.pairing import Phones
from tests.api.rich_ledger import rich_client, write_ledger
from tests.conftest import IsolatedSettings

__all__ = ["rich_client"]

PUBLIC = Path(__file__).parents[3] / "frontend" / "public"
HOST = "desk.tail0000.ts.net"
AT_DOOR = f"https://{HOST}:{PORT}"
OWN = {"origin": AT_DOOR}


@pytest.fixture
def door(client: TestClient, tmp_path: Path) -> Door:
    """The app's own door, opened as ``app.serve`` opens it."""
    app = cast("Any", client.app)
    app.state.door = made = Door(
        HOST, PORT, Phones(tmp_path / "phone", app.state.door.phones._said)
    )
    return made


@pytest.fixture
def phone(client: TestClient, door: Door) -> TestClient:
    """A phone on the private network, not paired."""
    return TestClient(client.app, base_url=AT_DOOR)


def pair(phone: TestClient, door: Door) -> TestClient:
    got = phone.post("/pair", content=door.phones.start().digits, headers=OWN)
    assert got.status_code == 204, got.text
    return phone


def refused(got: httpx.Response, status: int, code: str) -> None:
    assert (got.status_code, got.json()["code"]) == (status, code), got.text


def routes(client: TestClient) -> list[tuple[str, str]]:
    """Every route of the app, as the app itself lists them."""
    app = cast("Any", client.app)
    paths = app.openapi()["paths"]
    found = [(m.upper(), path) for path, methods in paths.items() for m in methods]
    return [*found, ("GET", "/api/docs"), ("GET", "/api/openapi.json")]


def dump(app: Any) -> list[str]:
    with sqlite3.connect(app.state.backups.data_dir / "app.db") as conn:
        return list(conn.iterdump())


# The list


def test_every_route_is_refused_unless_it_is_on_the_list(
    client: TestClient, phone: TestClient, door: Door
) -> None:
    pair(phone, door)
    every = routes(client)
    assert len(every) > 400
    assert set(READS) <= set(every), "a listed route that the app does not have"
    for method, path in every:
        if (method, path) in READS:
            continue
        got = phone.request(method, re.sub(r"{\w+}", "x", path), headers=OWN)
        refused(got, 403, "not_on_the_phone")


def test_what_is_never_on_the_list() -> None:
    never = ("privacy", "assistant", "chat", "backup", "import", "diagnostics", "agents", "notify")
    assert not [path for _, path in READS if any(word in path for word in never)]
    # Five that compute from their body and keep nothing; every other one is a GET.
    assert [path for method, path in READS if method != "GET"] == [
        "/api/indicators/compute",
        "/api/planner/equity-compare",
        "/api/ledger/net-worth",
        "/api/ledger/wait",
        "/api/ledger/year-end",
    ]


@pytest.mark.parametrize(
    "path",
    [
        "/api/phone",
        "/api//phone",
        "/api/settings/",
        "/api/settings/privacy",
        "/api/settings%2Fprivacy",
        "/api/layouts/a%23b/secret",
        "/api/layouts/a%3Fb/secret",
        "/api/learn/guide/img/x.png",
        "/api",
        "/api/",
    ],
)
def test_no_spelling_of_a_path_gets_round_the_list(
    phone: TestClient, door: Door, path: str
) -> None:
    refused(pair(phone, door).get(path), 403, "not_on_the_phone")


def test_a_list_by_method() -> None:
    assert listed("GET", "/api/settings")
    assert not listed("PUT", "/api/settings")
    assert not listed("HEAD", "/api/settings")
    assert listed("GET", "/assets/index.js")
    assert not listed("POST", "/assets/index.js")


#: What each listed route is asked with; the others need nothing.
PARAMS: dict[str, dict[str, str]] = {
    "/api/bars": {"symbol": "AAPL"},
    "/api/quotes": {"symbols": "AAPL,TEVA.TA"},
    "/api/live": {"symbols": "AAPL"},
    "/api/calendar": {"start": "2026-11-01", "end": "2026-12-31"},
    "/api/day": {"day": "2026-11-20"},
    "/api/symbol-page": {"symbol": "AAPL"},
    "/api/accounts/fills": {"symbol": "AAPL"},
    "/api/news": {"symbol": "AAPL"},
    "/api/wall": {"symbols": "AAPL,SPY"},
    "/api/data-quality/actions": {"symbol": "AAPL"},
    "/api/analysis/gaps": {"symbol": "AAPL"},
    "/api/screens/values": {"symbols": "AAPL", "fields": "price"},
    "/api/ledger/month": {"month": "2026-10"},
    "/api/ledger/chart": {"symbol": "AAPL"},
    "/api/ledger/day": {"day": "2026-11-20"},
    "/api/ledger/explain": {"number": "value"},
}
BODIES: dict[str, dict[str, Any]] = {
    "/api/indicators/compute": {"symbol": "AAPL", "id": "ema"},
    "/api/planner/equity-compare": {"symbol": "AAPL", "time": 1_709_251_200, "vesting_months": 12},
    "/api/ledger/net-worth": {"apartment": "", "home": None},
    "/api/ledger/wait": {},
    "/api/ledger/year-end": {},
}


def test_a_listed_route_answers_as_on_the_computer_and_writes_nothing(
    rich_client: TestClient, tmp_path: Path
) -> None:
    write_ledger(rich_client)
    goal = {"name": "Home", "day": "2030-11-20", "amount": 900_000, "accounts": [1]}
    assert rich_client.post("/api/ledger/goals", json=goal).status_code == 204
    goal_id = rich_client.get("/api/ledger/goals").json()["goals"][0]["id"]
    chart = {"symbol": "AAPL", "interval": "1D", "chart_type": "candles", "scale_mode": "log"}
    layout: dict[str, Any] = {"revision": 0, "charts": [{**chart, "indicators": []}]}
    assert rich_client.put("/api/layouts/Mine", json=layout).status_code == 200
    scenario = {"revision": 0, "state": {"version": 1, "compare": {"deposit": 2000}}}
    assert rich_client.put("/api/planner/scenarios/Mine", json=scenario).status_code == 200
    app = cast("Any", rich_client.app)
    app.state.door = door = Door(HOST, PORT, Phones(tmp_path / "phone"))
    phone = pair(TestClient(rich_client.app, base_url=AT_DOOR), door)
    fill = {"{symbol}": "AAPL", "{name}": "Mine", "{goal_id}": str(goal_id), "{slug}": "ema"}
    before = dump(app)
    answers: dict[str, tuple[int, Any]] = {}
    for method, path in READS:
        url = path
        for name, value in fill.items():
            url = url.replace(name, value)
        got = phone.request(
            method, url, params=PARAMS.get(path), json=BODIES.get(path), headers=OWN
        )
        assert got.headers["cache-control"] == "no-store"
        answers[path] = (got.status_code, got)
        same = rich_client.request(method, url, params=PARAMS.get(path), json=BODIES.get(path))
        assert got.status_code == same.status_code, path
    assert {path: code for path, (code, _) in answers.items() if code not in (200, 204)} == {}
    assert dump(app) == before
    # No key and no hash of one in any of them.
    held = (tmp_path / "phone" / "paired.json").read_text("utf-8")
    secret = [phone.cookies[COOKIE], re.findall(r'"key": ?"(\w+)"', held)[0]]
    assert not [p for p, (_, got) in answers.items() for s in secret if s in got.text]


# The locks


def test_without_a_key_there_is_the_page_that_asks_for_the_code_and_nothing_else(
    client: TestClient, phone: TestClient
) -> None:
    page = phone.get("/")
    assert page.status_code == 200
    assert "Pair this phone" in page.text
    assert page.headers["cache-control"] == "no-store"
    assert "default-src 'self'" in page.headers["content-security-policy"]
    for file, kind in (("/pair.js", "text/javascript"), ("/pair.css", "text/css")):
        got = phone.get(file)
        assert got.status_code == 200
        assert got.headers["content-type"].startswith(kind)
    refused(phone.get("/assets/index.js"), 401, "phone_not_paired")
    for method, path in routes(client):
        got = phone.request(method, re.sub(r"{\w+}", "x", path), headers=OWN)
        refused(got, 401, "phone_not_paired")


def test_a_key_that_is_not_ours_is_no_key(phone: TestClient, door: Door) -> None:
    for key in ("", "x", "x" * 43):
        phone.cookies.set(COOKIE, key)
        refused(phone.get("/api/health"), 401, "phone_not_paired")
    phone.cookies.clear()
    pair(phone, door)
    assert phone.get("/api/health").status_code == 200


def test_the_key_is_in_a_cookie_that_no_script_and_no_other_site_can_use(
    phone: TestClient, door: Door
) -> None:
    got = phone.post("/pair", content=door.phones.start().digits, headers=OWN)
    cookie = got.headers["set-cookie"]
    assert cookie.startswith(f"{COOKIE}=")
    assert {p.strip().lower() for p in cookie.split(";")[1:]} == {
        "httponly",
        "max-age=7776000",
        "path=/",
        "samesite=strict",
        "secure",
    }
    assert got.content == b""


def test_every_wrong_code_gets_the_same_answer(phone: TestClient, door: Door) -> None:
    def ask(body: str) -> httpx.Response:
        return phone.post("/pair", content=body, headers=OWN)

    answers = [ask("12345678")]  # none was asked for
    used = door.phones.start().digits
    assert ask(used).status_code == 204
    phone.cookies.clear()
    answers.append(ask(used))  # used
    digits = door.phones.start().digits
    wrong = "1" * 8 if digits != "1" * 8 else "2" * 8
    answers += [ask(body) for body in (wrong, "", "9" * 4000, "שלום", digits[:7])]
    answers.append(ask(digits))  # right, after five wrong ones
    assert {(a.status_code, a.text) for a in answers} == {(403, answers[0].text)}
    assert answers[0].json()["code"] == "code_refused"
    assert [p.name for p in door.phones.all()] == ["Phone"]


def test_a_disconnected_phone_is_out_at_once(
    client: TestClient, phone: TestClient, door: Door
) -> None:
    pair(phone, door)
    assert phone.get("/api/settings").status_code == 200
    phone_id = client.get("/api/phone").json()["phones"][0]["id"]
    assert client.delete(f"/api/phone/paired/{phone_id}").json()["phones"] == []
    refused(phone.get("/api/settings"), 401, "phone_not_paired")
    assert "Pair this phone" in phone.get("/").text
    refused(client.delete(f"/api/phone/paired/{phone_id}"), 404, "phone_not_found")


def test_a_stream_ends_with_the_pairing(client: TestClient, phone: TestClient, door: Door) -> None:
    pair(phone, door)
    phone_id = door.phones.all()[0].id

    async def chunks() -> AsyncIterator[bytes]:
        yield b"event: ticks\n\n"
        door.phones.disconnect(phone_id)
        yield b"event: after\n\n"

    async def read() -> list[bytes]:
        return [chunk async for chunk in while_paired(door.phones, phone_id, chunks())]

    assert asyncio.run(read()) == [b"event: ticks\n\n"]


@pytest.mark.parametrize(
    "host", ["localhost:8473", "127.0.0.1:8473", "evil.example", "[::1", "", "x." + HOST]
)
def test_the_door_answers_to_its_own_name_alone(phone: TestClient, door: Door, host: str) -> None:
    pair(phone, door)
    refused(phone.get("/api/health", headers={"host": host}), 400, "invalid_host")


@pytest.mark.parametrize("origin", [None, "null", "https://evil.example", f"https://{HOST}.evil"])
def test_a_change_from_another_page_is_refused(
    phone: TestClient, door: Door, origin: str | None
) -> None:
    headers = {} if origin is None else {"origin": origin}
    got = phone.post("/pair", content=door.phones.start().digits, headers=headers)
    refused(got, 403, "foreign_origin")
    assert door.phones.all() == []


def test_a_request_from_the_internet_is_refused_with_a_good_key_too(
    phone: TestClient, door: Door
) -> None:
    pair(phone, door)
    funnel = {"tailscale-funnel-request": "?1"}
    refused(phone.get("/api/health", headers=funnel), 403, "from_the_internet")
    refused(phone.get("/", headers=funnel), 403, "from_the_internet")


# The computer


def test_the_computers_own_ports_refuse_the_networks_name(client: TestClient, door: Door) -> None:
    digits = door.phones.start().digits
    for path in ("/api/health", "/api/phone", "/"):
        refused(client.get(path, headers={"host": HOST}), 400, "invalid_host")
    # The way in is at the door alone, and a phone's key is nothing here.
    assert client.post("/pair", content=digits).status_code in (404, 405)


def test_settings_asks_for_a_code_and_lists_the_phones(
    client: TestClient, phone: TestClient
) -> None:
    agent = {"user-agent": "Mozilla/5.0 (Linux; Android 10; K) Chrome/143 <script>"}
    state = client.get("/api/phone").json()
    assert state == {"address": HOST, "open": True, "code": None, "phones": []}
    code = client.post("/api/phone/code").json()["code"]
    assert code["expires"] - time.time() == pytest.approx(300, abs=20)
    got = phone.post("/pair", content=code["digits"], headers={**OWN, **agent})
    assert got.status_code == 204
    state = client.get("/api/phone").json()
    assert state["code"] is None
    assert [p["name"] for p in state["phones"]] == ["Android"]
    assert set(state["phones"][0]) == {"id", "name", "paired", "seen"}


def test_the_notification_centre_says_who_was_paired_and_which_code_was_ended(
    client: TestClient, phone: TestClient, door: Door
) -> None:
    for _ in range(2):  # the second code's tries are a message of their own only when they end it
        digits = door.phones.start().digits
        wrong = "1" * 8 if digits != "1" * 8 else "2" * 8
        for _ in range(5 if door.phones.all() == [] else 4):
            phone.post("/pair", content=wrong, headers=OWN)
        if door.phones.all() == []:
            pair(phone, door)
    messages = client.get("/api/inbox").json()["messages"]
    assert [m["title"] for m in messages] == [
        "Phone was paired with ChartLab",
        "A pairing code was ended",
    ]
    assert {m["link"]["settings"] for m in messages} == {"phone"}


def test_no_door_before_it_is_set_up(client: TestClient) -> None:
    state = client.get("/api/phone").json()
    assert (state["address"], state["open"]) == (None, False)
    refused(client.post("/api/phone/code"), 409, "phone_door_closed")
    other = TestClient(client.app, base_url=AT_DOOR)
    refused(other.get("/api/health"), 400, "invalid_host")


# The real server


INSTALLS = ("/manifest.webmanifest", "/icon-192.png", "/icon-512.png", "/icon-maskable-512.png")


@pytest.fixture
def served(tmp_path: Path) -> Iterator[tuple[int, int]]:
    """The app under uvicorn on two sockets, as ``app.serve`` starts it: the computer's port and
    the phone's."""
    socks = [socket.create_server(("127.0.0.1", 0)) for _ in range(2)]
    mine, phones = (s.getsockname()[1] for s in socks)
    data = tmp_path / "data"
    (data / "phone").mkdir(parents=True)
    (data / "phone" / "address.txt").write_text(f"{HOST}\n", "utf-8")
    dist = tmp_path / "dist"
    dist.mkdir()
    for file in ("/index.html", *INSTALLS):
        (dist / file[1:]).write_bytes(
            (PUBLIC / file[1:]).read_bytes() if file in INSTALLS else b"app"
        )
    settings = IsolatedSettings(
        offline=True, chartlab_data_dir=data, chartlab_phone_port=phones, chartlab_ui_dir=dist
    )
    server = uvicorn.Server(uvicorn.Config(create_app(settings), log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": socks})
    thread.start()
    while not server.started:
        time.sleep(0.01)
    yield mine, phones
    server.should_exit = True
    thread.join(10)


def test_the_app_is_installed_before_or_after_its_pairing(served: tuple[int, int]) -> None:
    """Android may ask for these without the page's cookie; the app's own page still needs it."""
    at = f"http://127.0.0.1:{served[1]}"
    with httpx.Client(headers={"host": HOST}) as http:
        manifest = http.get(f"{at}/manifest.webmanifest")
        assert manifest.headers["content-type"] == "application/manifest+json"
        icons = [icon["src"] for icon in manifest.json()["icons"]]
        assert ["/manifest.webmanifest", *icons] == list(INSTALLS)
        for icon in icons:
            got = http.get(f"{at}{icon}")
            assert (got.status_code, got.headers["content-type"]) == (200, "image/png")
        assert "Pair this phone" in http.get(f"{at}/").text
        for other in ("/icon-192.png/../api/health", "/favicon.svg", "/icon-193.png"):
            refused(http.get(f"{at}{other}"), 401, "phone_not_paired")
        refused(
            http.post(f"{at}{icons[0]}", headers={"origin": f"https://{HOST}"}),
            401,
            "phone_not_paired",
        )


def test_the_port_tells_the_phone_from_the_computer(served: tuple[int, int]) -> None:
    mine, phones = served
    name = {"host": HOST}
    with httpx.Client() as http:
        assert http.get(f"http://127.0.0.1:{mine}/api/health").status_code == 200
        refused(http.get(f"http://127.0.0.1:{mine}/api/health", headers=name), 400, "invalid_host")
        at = f"http://127.0.0.1:{phones}"
        refused(http.get(f"{at}/api/health"), 400, "invalid_host")
        refused(http.get(f"{at}/api/health", headers=name), 401, "phone_not_paired")
        # No header moves a request to the other port.
        moved = {**name, "x-forwarded-port": str(mine), "x-forwarded-host": "127.0.0.1"}
        refused(http.get(f"{at}/api/health", headers=moved), 401, "phone_not_paired")
        code = http.post(f"http://127.0.0.1:{mine}/api/phone/code").json()["code"]["digits"]
        own = {**name, "origin": f"https://{HOST}"}
        got = http.post(f"{at}/pair", content=code, headers=own)
        key = {**name, "cookie": got.headers["set-cookie"].split(";")[0]}
        assert http.get(f"{at}/api/health", headers=key).status_code == 200
        # Only what goes out by the door is compressed (PH2).
        small = http.get(f"{at}/api/symbols", headers=key)
        plain = http.get(f"http://127.0.0.1:{mine}/api/symbols")
        assert small.headers["content-encoding"] == "gzip"
        assert "content-encoding" not in plain.headers
        assert small.json() == plain.json()
