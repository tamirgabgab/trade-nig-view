"""The settings fields added after the snapshots (XY8's Chat task, UT2's rail in General, SA1's
recent symbols and last styles in Tools, UT4's notification centre days): the snapshot tests take
them out of the document, checked at their defaults, then compare the rest as before."""

from __future__ import annotations

from typing import Any

from app.models.settings import AppSettings


def without_xy8(settings: dict[str, Any]) -> dict[str, Any]:
    default = AppSettings()
    assert settings["claude"].pop("chat") == default.claude.chat.model_dump(mode="json")
    assert settings["general"].pop("rail") == default.general.rail.model_dump(mode="json")
    assert settings["tools"].pop("recent_symbols") == []
    assert settings["tools"].pop("last_style") == {}
    assert settings["notifications"].pop("inbox_days") == default.notifications.inbox_days  # UT4
    return settings
