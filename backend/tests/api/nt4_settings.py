"""NT4's settings fields (the follow-ups, the money switch, the Follow-up channel): the snapshot
tests of earlier rounds take them out of the document, checked at their defaults, then compare the
rest as before."""

from __future__ import annotations

from typing import Any

from app.models.follow_ups import FollowUpSettings

ON = {"app": True, "sound": True, "browser": True, "telegram": True}


def without_nt4(settings: dict[str, Any]) -> dict[str, Any]:
    n = settings["notifications"]
    assert n.pop("money") is True
    assert n.pop("follow_up") == FollowUpSettings().model_dump(mode="json")
    assert n["channels"].pop("follow_up") == ON
    return settings
