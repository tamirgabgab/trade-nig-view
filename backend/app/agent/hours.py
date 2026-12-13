"""The background task's window as Settings > Agents saves it (DEF7, ADR 0134; NT1, ADR 0161).

``uv run python -m app.agent.hours`` prints ``always`` (the default since NT1: from the Windows
sign-in, around the clock) or the start and the length, e.g. ``15:00 9``, for
``scripts/install-agents.ps1`` (an explicit ``-At`` or ``-Hours`` wins). The task is not moved
by a save: after a change the command is run again (Settings > Agents shows it).
"""

from __future__ import annotations

from app.config import Settings
from app.settings_live import live_settings


def window(env: Settings) -> str:
    """``always``, or ``HH:00 <hours>`` (the local start; the hours) saved in ``env``'s
    ``app.db``."""
    live = live_settings(env)
    try:
        agents = live.get().agents
    finally:
        live.close()
    if agents.background_always:
        return "always"
    return f"{agents.background_from:02d}:00 {agents.background_hours}"


if __name__ == "__main__":
    print(window(Settings()))  # the script reads it
