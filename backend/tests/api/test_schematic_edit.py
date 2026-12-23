"""The drawing being edited (LK13) over the API: a draft is drawn with its values and its loose
parts, a change answers the texts after it, and what is unfinished can be saved nowhere."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from tests.api.test_schematic import drawn, text


def change(client: TestClient, of: str, draft: list[str], **edit: Any) -> Any:
    return client.post("/api/schematic/edit", json={"text": of, "draft": draft, "edit": edit})


def test_a_draft_is_drawn_with_its_loose_parts_and_what_is_decided(e2e_client: TestClient) -> None:
    whole = drawn(e2e_client, text("close > 0 or _truth"), draft=["close > open"], start=0)
    blocks = whole["blocks"]
    assert [b["label"] for b in blocks] == ["close", ">", "or", "close", "open", ">", "Result"]
    assert (whole["root"], whole["loose"]) == (6, [5])
    # A gate that is decided without its empty pin has its value; the empty pin has none.
    assert set(blocks[2]["states"]) == {"1"}
    pin = blocks[2]["pins"][1]
    assert (pin["block"], pin["text"], pin["takes"]) == (None, None, "bool")
    alone = drawn(e2e_client, text("close > open"), start=0)
    assert blocks[5]["states"] == alone["blocks"][alone["root"]]["states"]
    # What is not a draft is what it was: nothing to change, no Result.
    assert alone["loose"] == []
    assert all(b["edit"] is None and b["op"] != "result" for b in alone["blocks"])


def test_a_change_answers_the_texts_after_it(e2e_client: TestClient) -> None:
    rule = "rsi(14) < 30 and close > open"
    blocks = drawn(e2e_client, text(rule), draft=[])["blocks"]
    at = next(i for i, b in enumerate(blocks) if b["op"] == "<")
    got = change(e2e_client, rule, [], do="remove", block=at).json()
    assert got == {"text": "_truth1 and close > open", "draft": ["rsi(14)"], "whole": False,
                   "block": got["block"]}  # fmt: skip
    after = drawn(e2e_client, text(got["text"]), draft=got["draft"])
    gate = next(i for i, b in enumerate(after["blocks"]) if b["op"] == "and")
    assert got["block"] == gate  # the one whose input is empty now
    back = change(e2e_client, got["text"], got["draft"], do="wire", block=gate, pin=0,
                  text="rsi(14) < 30").json()  # fmt: skip
    assert (back["text"], back["whole"]) == (rule, True)


def test_a_state_machines_name_is_a_block_with_no_value_and_can_be_moved(
    e2e_client: TestClient,
) -> None:
    rule = "close > @level * 0.97"
    whole = drawn(e2e_client, text(rule), draft=[], start=0)
    blocks = whole["blocks"]
    assert [b["label"] for b in blocks] == ["close", "@level", "*", ">", "Result"]
    assert set(blocks[3]["states"]) == {"-"}  # no chart knows what it remembers
    got = change(e2e_client, rule, [], do="wire", block=3, pin=1, text="@low_since").json()
    assert (got["text"], got["draft"], got["whole"]) == (
        "close > @low_since", ["@level * 0.97"], True
    )  # fmt: skip
    # An expression of a chart has no state.
    no = e2e_client.post("/api/schematic", json={"of": text(rule), "symbol": "AAPL"})
    assert (no.status_code, "@level" in no.json()["detail"]) == (422, True)


def test_what_cannot_be_changed_says_why(e2e_client: TestClient) -> None:
    no = change(e2e_client, "close > open", [], do="wire", block=2, pin=0, text="close > open")
    assert no.status_code == 422
    assert no.json()["code"] == "invalid_schematic_edit"
    assert "needs a number" in no.json()["detail"]
    for body in ({"do": "remove", "block": -1}, {"do": "erase", "block": 0},
                 {"do": "remove", "block": 0, "pin": 1}):  # fmt: skip
        assert change(e2e_client, "close > open", [], **body).status_code == 422


def test_what_is_unfinished_is_saved_nowhere(e2e_client: TestClient) -> None:
    unfinished = "close > open and _truth1"
    row = {"left": {"expr": unfinished}}
    for path, body in (
        ("/api/expressions/check", {"text": unfinished}),
        ("/api/schematic", {"symbol": "AAPL", "of": text(unfinished)}),
        ("/api/alerts", {"symbol": "AAPL", "title": "Mine", "trigger": "every",
                         "rule": {"kind": "watcher", "filters": {"groups": [{"rows": [row]}]}}}),
    ):  # fmt: skip
        got = e2e_client.post(path, json=body)
        assert "unknown name '_truth1'" in got.text, (path, got.text)
    put = e2e_client.put("/api/expressions/mine", json={"text": unfinished, "revision": 0})
    assert "unknown name '_truth1'" in put.text
    assert e2e_client.get("/api/expressions").json()["expressions"] == []


def test_the_blocks_of_an_interval_and_the_saved_expressions(e2e_client: TestClient) -> None:
    def listed(interval: str) -> dict[str, Any]:
        got = e2e_client.get("/api/schematic/blocks", params={"interval": interval}).json()
        return {b["text"]: b for b in got["blocks"]}

    dip = {"text": "rsi(14) < 30", "revision": 0}
    assert e2e_client.put("/api/expressions/dip", json=dip).is_success
    daily = listed("1D")
    assert "hour" in listed("5m")
    assert "hour" not in daily
    assert daily["$dip"]["kind"] == "bool"
    assert daily["_truth and _truth"]["takes"] == ["bool", "bool"]
    assert daily["_truth and _truth"]["label"] == "_ and _"
