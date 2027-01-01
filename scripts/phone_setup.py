"""Open ChartLab's way in for the phone on a private network, check it, or close it (PH1, ADR 0320).

The network is Tailscale's, with an account of the user's own on the computer and on the phone;
this script is the only part of ChartLab that knows it. It signs in to nothing and keeps no key. In
order, and it stops at the first thing that is missing and says what to do:

1. Tailscale is installed, connected, and gives this computer a name;
2. *funnel* is off: it shares with the whole internet, and ChartLab is never shared like that;
3. nothing else is shared on the name's HTTPS port;
4. the name may be published: HTTPS writes it in a public list of certificates, so it is asked;
5. ``tailscale serve`` shares the phone's port with the user's own devices, and that is read back;
6. the name is written in ``data/phone/address.txt``, from which ChartLab opens the port when it
   starts.

Run again, it checks. ``--remove`` ends the sharing and forgets the name and the paired phones.
Exit codes: 0 done, 1 stopped, 2 done but ChartLab has to be opened again.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from http import HTTPStatus
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.phone.door import PORT

TARGET = f"http://127.0.0.1:{PORT}"
OPEN_AGAIN = 10  # not uv's own 2, nor argparse's: the wrappers take any other code as a failure

Tailscale = Callable[..., str]


class Stop(Exception):  # noqa: N818 - not an error: what is missing, in the user's words
    """What is missing, and what to do about it."""


def find() -> str:
    places = [
        shutil.which("tailscale"),
        str(Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Tailscale/tailscale.exe"),
        "/Applications/Tailscale.app/Contents/MacOS/Tailscale",
    ]
    for place in places:
        if place is not None and Path(place).is_file():
            return place
    raise Stop(
        "Tailscale is not on this computer. Install it from https://tailscale.com/download, sign "
        "in with an account of your own, and run this again. Then the same on the phone, from the "
        "Play Store, with the same account."
    )


def command(exe: str) -> Tailscale:
    def run(*arguments: str, show: bool = False) -> str:
        """Its output; ``show``: on the screen instead, as it may ask for something there."""
        done = subprocess.run(  # noqa: S603 - Tailscale's own program and fixed arguments
            [exe, *arguments],
            stdout=None if show else subprocess.PIPE,
            encoding="utf-8",  # a name in Hebrew, on a Windows whose own page is not UTF-8
            errors="replace",
            check=False,
        )
        if done.returncode != 0:
            raise Stop(f"tailscale {' '.join(arguments)} failed (its words are above).")
        return done.stdout or ""

    return run


def name_of(tailscale: Tailscale) -> str:
    """This computer's name on the network."""
    status: dict[str, Any] = json.loads(tailscale("status", "--json"))
    if status.get("BackendState") != "Running":
        raise Stop(
            f"Tailscale is not connected ({status.get('BackendState')}). Open it, sign in, and run "
            "this again."
        )
    name = str((status.get("Self") or {}).get("DNSName") or "").rstrip(".").lower()
    if not name:
        raise Stop(
            "Tailscale gives this computer no name. Turn MagicDNS on in its admin console (DNS), "
            "and run this again."
        )
    return name


def shared(tailscale: Tailscale) -> dict[str, Any]:
    return json.loads(tailscale("serve", "status", "--json") or "null") or {}


def refuse_funnel(config: dict[str, Any]) -> None:
    """Stop while anything of this computer is shared with the internet."""
    configs = [config, *(config.get("Foreground") or {}).values()]
    on = [at for c in configs for at, yes in (c.get("AllowFunnel") or {}).items() if yes]
    if on:
        ports = ", ".join(at.rpartition(":")[2] for at in on)
        raise Stop(
            f"Tailscale's funnel is on (port {ports}): it shares this computer with the whole "
            f"internet. Turn it off (tailscale funnel --https={on[0].rpartition(':')[2]} off), and "
            "run this again."
        )


def ours(config: dict[str, Any], name: str) -> bool:
    """Whether the name's HTTPS port leads to ChartLab already; stop when this computer's leads
    anywhere else. (A computer renamed since has ChartLab under its old name: not that.)"""
    web = {
        at: {
            path: (handler or {}).get("Proxy")
            for path, handler in (c.get("Handlers") or {}).items()
        }
        for at, c in (config.get("Web") or {}).items()
        if at.endswith(":443")
    }
    port = (config.get("TCP") or {}).get("443")
    if any(t != {"/": TARGET} for t in web.values()) or (port and not port.get("HTTPS")):
        raise Stop(
            "Tailscale already shares something else on this computer's HTTPS port (tailscale "
            "serve status shows it). ChartLab does not replace it: turn it off first, if you do "
            "not need it (tailscale serve --https=443 off)."
        )
    return f"{name}:443" in web


def door_answers(name: str) -> bool:
    """Whether a running ChartLab has the phone's port open."""
    request = urllib.request.Request(f"{TARGET}/api/health", headers={"Host": name})  # noqa: S310
    try:
        urllib.request.urlopen(request, timeout=5)  # noqa: S310 - this computer
    except urllib.error.HTTPError as answer:  # a phone that is not paired is refused: it is there
        return answer.code == HTTPStatus.UNAUTHORIZED
    except OSError:
        return False
    return False


def set_up(tailscale: Tailscale, folder: Path, ask: Callable[[str], str] = input) -> int:
    name = name_of(tailscale)
    print(f"OK    Tailscale is connected; this computer is {name}")
    config = shared(tailscale)
    refuse_funnel(config)
    print("OK    Nothing of this computer is shared with the internet")
    if not ours(config, name):
        print(
            f"\nThe phone needs HTTPS, and HTTPS writes this computer's name, {name}, in a public "
            "list of certificates: the name, not the way in. If it says something personal, answer "
            "no, rename the computer in Tailscale's admin console (Machines), and run this again."
        )
        if ask("Go on with this name? [y/N] ").strip().lower() not in ("y", "yes"):
            raise Stop("Nothing was changed.")
        tailscale("serve", "--bg", "--https=443", TARGET, show=True)
        config = shared(tailscale)
        refuse_funnel(config)
        if not ours(config, name):
            raise Stop(
                "HTTPS is not on in your Tailscale account yet: open the link above (or the admin "
                "console, DNS, Enable HTTPS), and run this again."
            )
    print(f"OK    https://{name}/ leads your own devices to ChartLab's port for the phone")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "address.txt").write_text(f"{name}\n", encoding="utf-8")
    if door_answers(name):
        print("OK    ChartLab answers there")
        print("\nIn ChartLab: Settings > Phone, Show a code.")
        return 0
    print("\nClose ChartLab and open it again: it opens the port when it starts.")
    print("Then, in ChartLab: Settings > Phone, Show a code.")
    return OPEN_AGAIN


def remove(tailscale: Tailscale | None, folder: Path) -> int:
    """End the sharing when it is ChartLab's, and forget the name and the phones."""
    for file in ("address.txt", "paired.json"):
        (folder / file).unlink(missing_ok=True)
    print("Every phone was forgotten, and ChartLab will not open the phone's port again.")
    try:
        if tailscale is not None and ours(shared(tailscale), name_of(tailscale)):
            tailscale("serve", "--https=443", "off")
            print("Tailscale shares nothing of ChartLab any more.")
    except Stop as stop:
        print(f"Tailscale's sharing was left as it is. {stop}")
    print("Close ChartLab and open it again.")
    return OPEN_AGAIN


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--remove", action="store_true", help="close the way in again")
    removing = parser.parse_args().remove
    folder = get_settings().chartlab_data_dir / "phone"
    try:
        tailscale = command(find())
    except Stop as stop:
        if removing:
            return remove(None, folder)
        print(f"\n{stop}", file=sys.stderr)
        return 1
    try:
        return remove(tailscale, folder) if removing else set_up(tailscale, folder)
    except Stop as stop:
        print(f"\n{stop}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
