"""NT6's settings field (Settings > Notifications' board price interval): the snapshot test takes
it out of the document, checked at its default, then compares the rest as before."""

from __future__ import annotations

from typing import Any


def without_nt6(settings: dict[str, Any]) -> dict[str, Any]:
    assert settings["notifications"].pop("board_price_s") == 2
    return settings
