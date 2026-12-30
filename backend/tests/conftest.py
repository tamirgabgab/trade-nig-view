"""Shared fixtures. Network access is blocked for every test (see ``_block_network``)."""

from __future__ import annotations

import os
import socket
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Annotated, Any, cast

import pytest
from fastapi.testclient import TestClient
from hypothesis import settings as hypothesis_settings
from pydantic import Field
from pydantic_settings import NoDecode, SettingsConfigDict

from app import display
from app.config import Settings
from app.main import create_app
from app.models.settings import AppSettings
from tests import shards

FIXTURES_DIR = Path(__file__).parent / "fixtures"

# No per-example deadline for any property test: a slow Windows runner is not a bug (V7-4).
# Every run draws the same examples (AB2): a push fails only on what changed, never on a draw.
hypothesis_settings.register_profile("chartlab", deadline=None, derandomize=True, database=None)
# The nightly search (HYPOTHESIS_PROFILE=nightly): new random examples, ten times as many (below),
# and the blob that replays a failure with @reproduce_failure.
hypothesis_settings.register_profile("nightly", deadline=None, database=None, print_blob=True)
NIGHTLY = os.environ.get("HYPOTHESIS_PROFILE") == "nightly"
NIGHTLY_FACTOR = 10
hypothesis_settings.load_profile("nightly" if NIGHTLY else "chartlab")


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--shard", help="K/N: run the K-th of N shards of about equal time (AB1)")
    parser.addoption("--perf", action="store_true", help="check the time budgets (the nightly run)")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    for item in items:
        if "budget" in getattr(item, "fixturenames", ()):
            item.add_marker(pytest.mark.perf)
    if NIGHTLY:
        _more_examples(items)
    spec = config.getoption("--shard")
    if spec:
        k, n = shards.parse(spec)
        files = [item.nodeid.partition("::")[0] for item in items]
        shard = shards.assign(shards.weights(files, shards.measured()), n)
        mine = [shard[f] == k - 1 for f in files]
        config.hook.pytest_deselected(items=[i for i, m in zip(items, mine, strict=True) if not m])
        items[:] = [i for i, m in zip(items, mine, strict=True) if m]


def _more_examples(items: list[pytest.Item]) -> None:
    """Ten times each property test's examples, its own ``@settings`` included.

    Hypothesis reads a test's settings from ``_hypothesis_internal_use_settings`` when it runs; a
    renamed attribute fails here, so the nightly run never searches less than it says.
    """
    done: set[int] = set()
    for item in items:
        test = getattr(item, "obj", None)
        if test is None or not hasattr(test, "hypothesis") or id(test) in done:
            continue
        done.add(id(test))
        own = test._hypothesis_internal_use_settings
        test._hypothesis_internal_use_settings = hypothesis_settings(
            own, max_examples=own.max_examples * NIGHTLY_FACTOR
        )


Budget = Callable[[float, float], None]


@pytest.fixture
def budget(request: pytest.FixtureRequest) -> Budget:
    """A time budget, checked only in the nightly run (``--perf``, AB2): on a push a slow runner
    is not a bug. A test that takes this fixture is marked ``perf``."""
    enforce = bool(request.config.getoption("--perf"))

    def check(seconds: float, limit: float) -> None:
        if enforce:
            assert seconds < limit, f"{seconds:.3f} s, over the budget of {limit} s"

    return check


# Loopback must stay allowed: on Windows, asyncio builds its self-pipe with socket.socketpair(),
# which connects to 127.0.0.1 internally.
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})


class NetworkBlockedError(RuntimeError):
    """Raised when a test tries to open a non-loopback network connection."""


def _is_loopback(address: object) -> bool:
    if isinstance(address, tuple):
        host = cast("tuple[object, ...]", address)[:1]
        return bool(host) and str(host[0]) in _LOOPBACK_HOSTS
    # AF_UNIX paths and other non-IP addresses are local by definition.
    return isinstance(address, (str, bytes))


@pytest.fixture(autouse=True)
def _default_display() -> Iterator[None]:
    """Each test starts and ends with the default settings of the backend's text (module state)."""
    display.use_settings(AppSettings())
    yield
    display.use_settings(AppSettings())


@pytest.fixture(autouse=True)
def _block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail any test that resolves or connects to a non-loopback host."""
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex

    def guarded_connect(self: socket.socket, address: Any) -> None:
        if not _is_loopback(address):
            raise NetworkBlockedError(f"Network access is forbidden in tests: {address!r}")
        original_connect(self, address)

    def guarded_connect_ex(self: socket.socket, address: Any) -> int:
        if not _is_loopback(address):
            raise NetworkBlockedError(f"Network access is forbidden in tests: {address!r}")
        return original_connect_ex(self, address)

    original_getaddrinfo = socket.getaddrinfo

    def guarded_getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        # DNS lookups leak to the network too; only loopback names may be resolved.
        if host is not None and str(host) not in _LOOPBACK_HOSTS:
            raise NetworkBlockedError(f"DNS lookup is forbidden in tests: {host!r}")
        return original_getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", guarded_getaddrinfo)
    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", guarded_connect_ex)


class IsolatedSettings(Settings):
    """Settings that ignore the developer's ``.env`` file (environment variables still apply)."""

    model_config = SettingsConfigDict(env_file=None)
    # TestClient's own host name, besides this machine's.
    chartlab_allowed_hosts: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["localhost", "127.0.0.1", "::1", "testserver"]
    )
    agent_thread: bool = False  # a test steps the live accounts by hand (AG2)
    backup_thread: bool = False  # a test backs up by hand (M0)
    relations_thread: bool = False  # a test starts the relationships run (QB5)
    ranking_thread: bool = False  # a test starts the ranking run (QB8)
    research_agent_thread: bool = False  # a test starts the agent's nightly run (NT7)
    status_thread: bool = False  # a test looks by hand (DH8)
    guard_thread: bool = False  # a test steps the portfolio's daily check (RM4)
    notify_thread: bool = False  # a test steps the Telegram sender (NT1)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Deterministic offline settings: test universe, test fixtures, a fresh cache per test."""
    return IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=FIXTURES_DIR / "universe.toml",
        fixtures_dir=FIXTURES_DIR,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    """In-process HTTP client for the API (no real sockets)."""
    with TestClient(create_app(settings)) as test_client:
        yield test_client
