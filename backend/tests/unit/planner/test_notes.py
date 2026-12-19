"""A Planner response's notes split into this run's warnings and the model's assumptions (UT7)."""

from app.planner.notes import Assumption, Noted


def test_assumptions_move_out_of_the_warnings_in_order() -> None:
    notes = ["No bars", Assumption("Taxed every year"), "Held flat", Assumption("By the law")]
    out = Noted(warnings=notes)
    assert out.warnings == ["No bars", "Held flat"]
    assert out.assumptions == ["Taxed every year", "By the law"]


def test_a_run_with_no_assumptions_keeps_its_warnings() -> None:
    out = Noted(warnings=["No bars"])
    assert (out.warnings, out.assumptions) == (["No bars"], [])


def test_a_stored_response_reads_back_as_it_was() -> None:
    out = Noted(warnings=["No bars", Assumption("Taxed every year")])
    again = Noted.model_validate_json(out.model_dump_json())
    assert again == out


def test_an_assumption_is_still_the_same_text() -> None:
    note = Assumption("Taxed every year")
    assert note == "Taxed every year"
    assert list(dict.fromkeys([note, "Taxed every year"])) == [note]
