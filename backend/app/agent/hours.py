"""The background task's window as Settings > Agents saves it (DEF7, ADR 0134).

``uv run python -m app.agent.hours`` prints the start and the length, ``15:00 9`` by default, for
``scripts/install-agents.ps1`` (an explicit ``-At`` or ``-Hours`` wins). The task is not moved
by a save: after a change the command is run again (Settings > Agents shows it).
"""

from __future__ import annotations

from app.config import Settings
from app.settings_live import live_settings


def window(env: Settings) -> tuple[str, int]:
    """(the local start, ``HH:00``; the hours) saved in ``env``'s ``app.db``."""
    live = live_settings(env)
    try:
        agents = live.get().agents
    finally:
        live.close()
    return f"{agents.background_from:02d}:00", agents.background_hours


if __name__ == "__main__":
    at, hours = window(Settings())
    print(at, hours)  # the script reads it
