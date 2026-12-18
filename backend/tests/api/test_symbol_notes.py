from __future__ import annotations

from fastapi.testclient import TestClient

from app.models.symbol_notes import NOTE_CHARS


def test_a_note_is_saved_replaced_listed_and_deleted(client: TestClient) -> None:
    assert client.get("/api/symbol-notes").json() == {"notes": []}

    saved = client.put("/api/symbol-notes/AAPL", json={"note": "  Earnings ראשון \n watch 200  "})
    assert saved.status_code == 200
    assert saved.json()["note"] == "Earnings ראשון \n watch 200"  # trimmed at the ends only
    client.put("/api/symbol-notes/GBPUSD=X", json={"note": "BoE on Thursday"})
    client.put("/api/symbol-notes/SYN%3ASPREAD", json={"note": "A synthetic one"})
    client.put("/api/symbol-notes/%5EGSPC", json={"note": "An index"})
    client.put("/api/symbol-notes/AAPL", json={"note": "Replaced"})

    notes = {n["symbol"]: n["note"] for n in client.get("/api/symbol-notes").json()["notes"]}
    assert notes == {
        "AAPL": "Replaced",
        "GBPUSD=X": "BoE on Thursday",
        "SYN:SPREAD": "A synthetic one",
        "^GSPC": "An index",
    }

    assert client.delete("/api/symbol-notes/AAPL").status_code == 204
    assert client.delete("/api/symbol-notes/AAPL").status_code == 204  # already gone: no error
    assert "AAPL" not in {n["symbol"] for n in client.get("/api/symbol-notes").json()["notes"]}


def test_an_empty_or_too_long_note_is_refused(client: TestClient) -> None:
    assert client.put("/api/symbol-notes/AAPL", json={"note": "   "}).status_code == 422
    long = "x" * (NOTE_CHARS + 1)
    assert client.put("/api/symbol-notes/AAPL", json={"note": long}).status_code == 422
    assert client.put("/api/symbol-notes/AAPL", json={"note": long[1:]}).status_code == 200


def test_claude_has_no_tool_that_reads_the_notes() -> None:
    """The user's answer: the notes stay out of the chat and the MCP server, which both read
    through this catalogue."""
    from app.tools.catalog import TOOLS  # noqa: PLC0415

    assert not [t.name for t in TOOLS.values() if "symbol-notes" in t.endpoint]
