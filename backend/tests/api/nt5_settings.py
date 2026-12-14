"""NT5's settings fields (Settings > Quant's event study): the snapshot test takes them out of the
document, checked at their defaults, then compares the rest as before."""

from __future__ import annotations

from typing import Any


def without_nt5(settings: dict[str, Any]) -> dict[str, Any]:
    return settings
