"""The code and the phones it pairs (PH1, ADR 0320)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.phone import pairing
from app.phone.pairing import CODE_S, IDLE_S, Phones


class Clock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


def _paired(phones: Phones) -> str:
    key = phones.pair(phones.start().digits, "Android")
    assert key is not None
    return key


def test_the_right_code_gives_a_key_once(tmp_path: Path, clock: Clock) -> None:
    phones = Phones(tmp_path, clock=clock)
    digits = phones.start().digits
    assert len(digits) == 8
    assert digits.isdigit()
    key = phones.pair(digits, "Android")
    assert key is not None
    assert phones.who(key) is not None
    assert phones.code() is None
    assert phones.pair(digits, "Android") is None  # a code used twice


def test_a_code_dies_after_five_minutes_and_a_new_one_ends_it(tmp_path: Path, clock: Clock) -> None:
    phones = Phones(tmp_path, clock=clock)
    first = phones.start().digits
    second = phones.start().digits
    assert first == second or phones.pair(first, "Android") is None
    clock.now += CODE_S
    assert phones.code() is None
    assert phones.pair(second, "Android") is None
    assert phones.all() == []


def test_the_fifth_wrong_try_ends_the_code(tmp_path: Path, clock: Clock) -> None:
    said: list[tuple[str, str, str]] = []
    phones = Phones(tmp_path, lambda event, key, name: said.append((event, key, name)), clock)
    digits = phones.start().digits
    wrong = "0" * 8 if digits != "0" * 8 else "1" * 8
    for _ in range(4):
        assert phones.pair(wrong, "Android") is None
    assert said == []
    assert phones.pair(wrong, "Android") is None
    assert [e[0] for e in said] == ["refused"]
    assert phones.pair(digits, "Android") is None  # the right one is too late


def test_the_file_holds_the_hash_and_never_the_key(tmp_path: Path, clock: Clock) -> None:
    phones = Phones(tmp_path, clock=clock)
    key = _paired(phones)
    text = (tmp_path / "paired.json").read_text("utf-8")
    assert key not in text
    assert len(json.loads(text)[0]["key"]) == 64
    # After a restart the phone is still paired, and nothing else is.
    again = Phones(tmp_path, clock=clock)
    assert again.who(key) is not None
    for other in (None, "", key[:-1], key + "x", json.loads(text)[0]["key"]):
        assert again.who(other) is None


def test_a_phone_is_forgotten_after_ninety_days_without_use(tmp_path: Path, clock: Clock) -> None:
    phones = Phones(tmp_path, clock=clock)
    key = _paired(phones)
    clock.now += IDLE_S - 1
    assert phones.who(key) is not None  # seen: its 90 days start again
    clock.now += IDLE_S - 1
    assert Phones(tmp_path, clock=clock).who(key) is not None  # and the file knows it
    clock.now += IDLE_S + 1
    assert phones.who(key) is None
    assert phones.all() == []


def test_disconnect_is_at_once_and_stays_after_a_restart(tmp_path: Path, clock: Clock) -> None:
    phones = Phones(tmp_path, clock=clock)
    one, two = _paired(phones), _paired(phones)
    gone = phones.who(one)
    assert gone is not None
    assert phones.disconnect(gone.id)
    assert not phones.disconnect(gone.id)
    assert phones.who(one) is None
    assert not phones.paired(gone.id)
    again = Phones(tmp_path, clock=clock)
    assert again.who(one) is None
    assert again.who(two) is not None


def test_a_file_that_was_removed_forgets_every_phone_at_once(tmp_path: Path, clock: Clock) -> None:
    # phone-setup --remove while ChartLab runs: no phone of its memory comes back.
    phones = Phones(tmp_path, clock=clock)
    key = _paired(phones)
    (tmp_path / "paired.json").unlink()
    clock.now += pairing.SEEN_S
    assert phones.who(key) is None
    assert phones.all() == []
    assert not (tmp_path / "paired.json").exists()
    assert phones.who(_paired(phones)) is not None


def test_a_write_that_fails_changes_nothing(
    tmp_path: Path, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    phones = Phones(tmp_path, clock=clock)
    key = _paired(phones)
    gone = phones.all()[0].id
    digits = phones.start().digits

    def held(*_: object) -> None:
        raise PermissionError(13, "The file is in use")

    with monkeypatch.context() as m:
        m.setattr(pairing.os, "replace", held)
        with pytest.raises(PermissionError):
            phones.disconnect(gone)
        with pytest.raises(PermissionError):
            phones.pair(digits, "Android")
    # Still paired, and said so: a second Disconnect works. The code was not used up.
    assert phones.who(key) is not None
    assert phones.disconnect(gone)
    assert Phones(tmp_path, clock=clock).all() == []
    assert phones.pair(digits, "Android") is not None


def test_a_broken_file_opens_nothing(tmp_path: Path, clock: Clock) -> None:
    (tmp_path / "paired.json").write_text('[{"id": "x"', "utf-8")
    assert Phones(tmp_path, clock=clock).all() == []


def test_last_seen_is_written_every_five_minutes_and_a_full_disk_stops_no_reading(
    tmp_path: Path, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    phones = Phones(tmp_path, clock=clock)
    key = _paired(phones)
    path = tmp_path / "paired.json"
    first = path.read_bytes()
    clock.now += pairing.SEEN_S - 1
    phones.who(key)
    assert path.read_bytes() == first
    clock.now += 1
    phones.who(key)
    assert json.loads(path.read_bytes())[0]["seen"] == clock.now

    def full(*_: object) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(pairing.os, "replace", full)
    clock.now += pairing.SEEN_S
    assert phones.who(key) is not None


@pytest.mark.parametrize(
    ("text", "name"),
    [("PC.example.ts.net\r\n", "pc.example.ts.net"), ("\ufeffpc\n", "pc"), ("  \n", None)],
)
def test_the_address_as_the_script_writes_it(tmp_path: Path, text: str, name: str | None) -> None:
    (tmp_path / "address.txt").write_text(text, "utf-8")
    assert pairing.address(tmp_path) == name


def test_no_address_before_the_script_ran(tmp_path: Path) -> None:
    assert pairing.address(tmp_path) is None
