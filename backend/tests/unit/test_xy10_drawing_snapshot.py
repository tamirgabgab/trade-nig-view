"""XY10's snapshot of the drawings document (recorded before ``author`` was added): a drawing
without an author is written byte for byte as before, so every stored document and fixture
reads and saves unchanged; a drawing of Claude's carries ``author`` (ADR 0182)."""

from __future__ import annotations

from app.models.drawings import Drawing, DrawingsDocument

LINE = {
    "id": "d1",
    "type": "horizontal_line",
    "points": [{"time": 1_700_000_000, "price": 187.5}],
}
#: ``DrawingsDocument.model_dump_json()`` of one plain line, before XY10.
BEFORE = (
    '{"schema_version":1,"symbol":"AAPL","revision":3,"drawings":[{"id":"d1",'
    '"type":"horizontal_line","points":[{"time":1700000000,"price":187.5}],'
    '"style":{"line_color":"#2962FF","line_width":2,"line_style":"solid"},'
    '"props":{"text":null,"font_size":null,"fill":null,"levels":null,"unit":null,'
    '"returns":null,"basis":null,"account":null,"risk_pct":null,"icon":null,"icon_size":null},'
    '"locked":false,"hidden":false,"z":0,"created_at":"","updated_at":""}]}'
)


def test_a_drawing_without_an_author_is_written_as_before() -> None:
    doc = DrawingsDocument(symbol="AAPL", revision=3, drawings=[Drawing.model_validate(LINE)])
    assert doc.model_dump_json() == BEFORE
    assert DrawingsDocument.model_validate_json(BEFORE).model_dump_json() == BEFORE


def test_a_drawing_of_claudes_carries_its_author() -> None:
    drawing = Drawing.model_validate({**LINE, "author": "claude"})
    assert drawing.model_dump_json().endswith('"updated_at":"","author":"claude"}')
    assert Drawing.model_validate_json(drawing.model_dump_json()).author == "claude"
