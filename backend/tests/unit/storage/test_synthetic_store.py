"""``SyntheticSymbols``: reading every definition while another request deletes one (V4)."""

from __future__ import annotations

import threading
from pathlib import Path

from app.storage.synthetic import SyntheticSymbols


def test_listing_waits_for_a_write_in_progress(tmp_path: Path) -> None:
    # Before: all() sorted the keys, then a delete removed one, then all() read it: a KeyError.
    symbols = SyntheticSymbols(tmp_path / "app.db")
    out: list[object] = []
    with symbols._lock:  # pyright: ignore[reportPrivateUsage] - a write in progress
        reader = threading.Thread(target=lambda: out.append(symbols.all()))
        reader.start()
        reader.join(0.2)
        assert reader.is_alive()
    reader.join(5)
    assert out == [[]]
    symbols.close()
