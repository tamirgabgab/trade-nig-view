"""XY8's settings field (Settings > Claude's Chat task): the snapshot tests take it out of the
document, checked at its default, then compare the rest as before."""

from __future__ import annotations

from typing import Any

from app.models.settings import AppSettings


def without_xy8(settings: dict[str, Any]) -> dict[str, Any]:
    default = AppSettings().claude.chat.model_dump(mode="json")
    assert settings["claude"].pop("chat") == default
    return settings
