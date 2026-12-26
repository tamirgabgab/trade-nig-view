"""DC1 (ADR 0276): ``/api/demo`` and ``/api/marks``."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.demo import day as day_module
from app.demo.day import DemoDay
from app.main import create_app
from tests.conftest import IsolatedSettings


def test_the_steps_are_the_documents(tmp_path: Path) -> None:
    handoff = tmp_path / "HANDOFF.md"
    handoff.write_text("## דמו שממתין לסוף\n5. **[ידני]** [RM1] צעד.\n", encoding="utf-8")
    settings = IsolatedSettings(
        offline=True, chartlab_data_dir=tmp_path / "data", handoff_file=handoff
    )
    with TestClient(create_app(settings)) as client:
        (step,) = client.get("/api/demo/steps").json()
        assert (step["id"], step["kind"], step["text"]) == ("5 [RM1]", "manual", "צעד.")


def test_a_mark_is_kept_changed_and_taken_off(client: TestClient) -> None:
    def change(**mark: object) -> int:
        return client.patch("/api/marks", json={"id": "5 [RM1]", **mark}).status_code

    assert change(result="failed", note="  לא נפתח \n") == 204
    (mark,) = client.get("/api/marks").json()
    assert (mark["id"], mark["result"], mark["note"]) == ("5 [RM1]", "failed", "לא נפתח")
    assert change(result="passed") == 204  # what is not sent stays: the note
    (mark,) = client.get("/api/marks").json()
    assert (mark["result"], mark["note"]) == ("passed", "לא נפתח")
    assert change(result=None) == 204
    (mark,) = client.get("/api/marks").json()
    assert (mark["result"], mark["note"]) == (None, "לא נפתח")
    assert change(note="") == 204  # neither: no mark
    assert client.get("/api/marks").json() == []
    assert change(result="maybe") == 422


SCRIPT = """
import argparse, pathlib, time
p = argparse.ArgumentParser(); p.add_argument("--api"); p.add_argument("--out")
a = p.parse_args(); out = pathlib.Path(a.out)
out.write_text(f"PASS  2 [M0]  backups: {a.api} (3 s)\\n\\n1 of 2 checks so far.\\n")
while not out.with_name("go").exists(): time.sleep(0.02)
out.write_text(
    "PASS  2 [M0]  backups: ok (3 s)\\nFAIL  65 [AG4]  risk: no [x] (yet) (12 s)\\n\\n"
    "1 PASS, 1 FAIL, 0 SKIP of 2 checks.\\n")
raise SystemExit(1)
"""


def _wait(day: DemoDay, *, running: bool, lines: int) -> None:
    for _ in range(500):
        state = day.state()
        if state.running == running and len(state.lines) == lines:
            return
        time.sleep(0.02)
    pytest.fail(f"the demo day stayed {day.state()}")


@pytest.fixture
def script(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "demo_day.py"
    path.write_text(SCRIPT, encoding="utf-8")
    monkeypatch.setattr(day_module, "SCRIPT", path)
    return path


def test_the_demo_day_runs_apart_and_its_report_is_read_as_it_grows(
    tmp_path: Path, script: Path
) -> None:
    day = DemoDay(tmp_path / "demo-day.txt")
    assert day.state().model_dump() == {
        "running": False,
        "failed": False,
        "at": None,
        "total": None,
        "lines": [],
    }
    day.start("http://127.0.0.1:8010/api")
    day.start("http://127.0.0.1:9/api")  # one run at a time: nothing
    _wait(day, running=True, lines=1)
    state = day.state()
    assert (state.total, state.lines[0].step) == (2, "2 [M0]")
    assert state.lines[0].text == "backups: http://127.0.0.1:8010/api"
    (tmp_path / "go").touch()
    _wait(day, running=False, lines=2)
    state = day.state()
    assert not state.failed  # a check that fails is a result
    assert [(x.verdict, x.step, x.text, x.seconds) for x in state.lines] == [
        ("PASS", "2 [M0]", "backups: ok", 3),
        ("FAIL", "65 [AG4]", "risk: no [x] (yet)", 12),
    ]


def test_a_stopped_run_keeps_what_it_checked_and_a_broken_one_says_so(
    tmp_path: Path, script: Path
) -> None:
    day = DemoDay(tmp_path / "demo-day.txt")
    day.start("http://127.0.0.1:8010/api")
    _wait(day, running=True, lines=1)
    day.stop()
    state = day.state()
    assert (state.running, state.failed, len(state.lines)) == (False, False, 1)
    script.write_text("import time; time.sleep(60)", encoding="utf-8")
    day.start("http://127.0.0.1:8010/api")
    day.stop()  # before a first check: no report, and no failure either
    assert not day.state().failed
    script.write_text("raise SystemExit('broken')", encoding="utf-8")
    day.start("http://127.0.0.1:8010/api")
    _wait(day, running=False, lines=0)
    assert day.state().failed


def test_the_page_starts_it_at_the_address_the_app_listens_on(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[str] = []
    monkeypatch.setattr(DemoDay, "start", lambda _self, api: asked.append(api))  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    assert client.post("/api/demo/day").status_code == 200
    # The desktop app's page is on 5173, where the same process answers: the app on 8000.
    page = TestClient(client.app, base_url="http://localhost:5173")
    assert page.post("/api/demo/day").status_code == 200
    # TestClient's server first.
    assert asked == ["http://127.0.0.1:80/api", "http://127.0.0.1:8000/api"]
    assert client.delete("/api/demo/day").json()["running"] is False
