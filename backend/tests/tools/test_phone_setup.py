"""``scripts/phone_setup.py`` (PH1, ADR 0320) against a Tailscale of the test's own, which answers
as its source does (``cmd/tailscale/cli/serve_v2.go``, ``ipn/serve.go``): nothing is shared while
funnel is on or something else has the port, the name is asked about once, and ``--remove`` ends
only what the script began. No Tailscale runs here."""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from app.config import REPO_ROOT

SCRIPTS = REPO_ROOT / "scripts"
NAME = "desk.tail0000.ts.net"


@pytest.fixture
def script(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    spec = importlib.util.spec_from_file_location("phone_setup", SCRIPTS / "phone_setup.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def no_door(_name: str) -> bool:
        return False

    monkeypatch.setattr(module, "door_answers", no_door)
    return module


class Network:
    """A computer's Tailscale: its status, and what it serves."""

    def __init__(self, config: dict[str, Any] | None = None, **status: Any) -> None:
        self.status = {"BackendState": "Running", "Self": {"DNSName": f"Desk.{NAME[5:]}."}}
        self.status |= status
        self.config = config
        self.https = True
        self.asked: list[tuple[str, ...]] = []

    def __call__(self, *arguments: str, show: bool = False) -> str:
        if arguments == ("status", "--json"):
            return json.dumps(self.status)
        if arguments == ("serve", "status", "--json"):
            return json.dumps(self.config)
        self.asked.append(arguments)
        if arguments == ("serve", "--https=443", "off"):
            self.config = None
        elif arguments[:3] == ("serve", "--bg", "--https=443") and self.https:
            web = {f"{NAME}:443": {"Handlers": {"/": {"Proxy": arguments[3]}}}}
            self.config = {"TCP": {"443": {"HTTPS": True}}, "Web": web}
        return ""


def yes(_question: str) -> str:
    return "y"


def never(question: str) -> str:
    raise AssertionError(f"asked again: {question}")


def run(script: ModuleType, network: Network, folder: Path, ask: Callable[[str], str] = yes) -> int:
    return script.set_up(network, folder, ask)


def test_it_shares_the_phones_port_with_the_users_own_devices_and_writes_the_name(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    network, folder = Network(), tmp_path / "phone"
    assert run(script, network, folder) == script.OPEN_AGAIN
    assert network.asked == [("serve", "--bg", "--https=443", "http://127.0.0.1:8473")]
    assert (folder / "address.txt").read_text("utf-8") == f"{NAME}\n"
    said = capsys.readouterr().out
    assert "public list of certificates" in " ".join(said.split())
    assert "open it again" in said
    # Run again it checks: nothing is asked and nothing is shared anew.
    assert run(script, network, folder, never) == script.OPEN_AGAIN
    assert len(network.asked) == 1


def test_with_chartlab_running_it_is_done(
    script: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def answers(name: str) -> bool:
        return name == NAME

    monkeypatch.setattr(script, "door_answers", answers)
    assert run(script, Network(), tmp_path) == 0


@pytest.mark.parametrize(
    ("network", "words"),
    [
        (Network(BackendState="NeedsLogin", Self=None), "not connected (NeedsLogin)"),
        (Network(Self={"DNSName": ""}), "MagicDNS"),
        (Network({"AllowFunnel": {f"{NAME}:443": True}}), "whole internet"),
        (Network({"Foreground": {"s": {"AllowFunnel": {f"{NAME}:8443": True}}}}), "--https=8443"),
        (
            Network(
                {
                    "TCP": {"443": {"HTTPS": True}},
                    "Web": {f"{NAME}:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:5173"}}}},
                }
            ),
            "something else",
        ),
        (Network({"TCP": {"443": {"TCPForward": "127.0.0.1:22"}}}), "something else"),
    ],
)
def test_it_stops_before_it_shares_anything(
    script: ModuleType, tmp_path: Path, network: Network, words: str
) -> None:
    with pytest.raises(script.Stop) as stop:
        run(script, network, tmp_path, never)
    assert words in str(stop.value)
    assert network.asked == []
    assert not (tmp_path / "address.txt").exists()


def test_a_funnel_that_was_turned_off_again_is_no_funnel(
    script: ModuleType, tmp_path: Path
) -> None:
    network = Network({"AllowFunnel": {f"{NAME}:443": False}, "Web": {}})
    assert run(script, network, tmp_path) == script.OPEN_AGAIN


def test_a_name_that_may_not_be_published_changes_nothing(
    script: ModuleType, tmp_path: Path
) -> None:
    network = Network()
    with pytest.raises(script.Stop, match="Nothing was changed"):
        run(script, network, tmp_path, lambda _question: "")
    assert network.asked == []
    assert not (tmp_path / "address.txt").exists()


def test_https_not_turned_on_yet_is_not_taken_for_done(script: ModuleType, tmp_path: Path) -> None:
    network = Network()
    network.https = False  # it prints a link and ends with no error
    with pytest.raises(script.Stop, match="HTTPS is not on"):
        run(script, network, tmp_path)
    assert not (tmp_path / "address.txt").exists()


def test_a_renamed_computer_is_shared_under_its_new_name(
    script: ModuleType, tmp_path: Path
) -> None:
    old = {"old.tail0000.ts.net:443": {"Handlers": {"/": {"Proxy": script.TARGET}}}}
    network = Network({"TCP": {"443": {"HTTPS": True}}, "Web": old})
    (tmp_path / "address.txt").write_text("old.tail0000.ts.net\n", "utf-8")
    assert run(script, network, tmp_path) == script.OPEN_AGAIN
    assert (tmp_path / "address.txt").read_text("utf-8") == f"{NAME}\n"


def test_remove_ends_what_it_began_and_nothing_else(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    network = Network()
    run(script, network, tmp_path)
    (tmp_path / "paired.json").write_text("[]", "utf-8")
    assert script.remove(network, tmp_path) == script.OPEN_AGAIN
    assert network.asked[-1] == ("serve", "--https=443", "off")
    assert list(tmp_path.iterdir()) == []
    # Another program's sharing stays, and so it does with no Tailscale to ask.
    other = Network({"TCP": {"443": {"TCPForward": "127.0.0.1:22"}}})
    script.remove(other, tmp_path)
    assert other.asked == []
    assert "left as it is" in capsys.readouterr().out
    assert script.remove(None, tmp_path) == script.OPEN_AGAIN


def test_a_name_in_hebrew_is_read_on_any_windows(script: ModuleType) -> None:
    alef = "import sys; sys.stdout.buffer.write(bytes([0xD7, 0x90]))"  # no byte of cp1252
    assert script.command(sys.executable)("-c", alef) == "\u05d0"


def test_a_command_that_fails_stops_it(script: ModuleType) -> None:
    with pytest.raises(script.Stop, match="failed"):
        script.command(sys.executable)("-c", "raise SystemExit(3)")


def test_without_tailscale_it_says_where_to_get_it(
    script: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(script.shutil, "which", lambda _name: None)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    monkeypatch.setenv("PROGRAMFILES", str(tmp_path))
    monkeypatch.setenv("CHARTLAB_DATA_DIR", str(tmp_path / "data"))
    script.get_settings.cache_clear()
    monkeypatch.setattr(sys, "argv", ["phone_setup.py"])
    assert script.main() == 1
    assert "https://tailscale.com/download" in capsys.readouterr().err
    monkeypatch.setattr(sys, "argv", ["phone_setup.py", "--remove"])
    assert script.main() == script.OPEN_AGAIN
    script.get_settings.cache_clear()


def test_the_wrappers_and_no_way_to_the_internet(script: ModuleType) -> None:
    ps1 = (SCRIPTS / "phone-setup.ps1").read_bytes()
    assert ps1.isascii()
    assert b"\n" not in ps1.replace(b"\r\n", b"")  # CRLF only
    assert "uv run python ..\\scripts\\phone_setup.py" in ps1.decode()
    sh = (SCRIPTS / "phone-setup.sh").read_text("utf-8")
    assert "uv run python ../scripts/phone_setup.py" in sh
    # Any code but "open it again" and 0 is a failure, uv's own 2 included.
    code = script.OPEN_AGAIN
    assert code not in {0, 1, 2}
    assert f"$code -notin 0, {code})" in ps1.decode()
    assert f"[ $? -eq {code} ]" in sh
    # Nothing here ever runs funnel: the word is only in what it refuses.
    assert '"funnel"' not in (SCRIPTS / "phone_setup.py").read_text("utf-8")
