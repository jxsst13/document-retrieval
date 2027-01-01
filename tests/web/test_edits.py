"""A person's edits to a draft, and when a section counts as approved."""
from docretrieval.drafting.drafter import Drafter
from docretrieval.web import edits
from helpers import TEMPLATE, kinds, statement


def test_a_repeat_note_goes_when_the_other_statement_is_deleted():
    section = {"statements": [statement(), statement("S2")], "missing": [], "approved": False, "problems": [
        {"statement": "S2", "kind": "repeat", "text": "This says much the same as S1."}, {"statement": "S2", "kind": "number", "text": "Not in the cited sentences: 3."}]}
    edits.edited(section, {"texts": {"S1": ""}})
    assert kinds(section["problems"]) == ["number"]


def test_a_section_with_an_open_choice_cannot_be_approved():
    plan = TEMPLATE.section("results")
    section = Drafter(None, TEMPLATE, None, None).section(plan, {}, "patients")
    edits.edited(section, {"approved": True}, plan)
    assert not section["approved"]
    edits.edited(section, {"approved": True, "choices": {"registered": "yes"}}, plan)
    assert section["approved"]


def test_only_what_must_be_fixed_stops_the_approval():
    section, detail = {"approved": True, "problems": [{"must_fix": False}]}, {"must_fix": True}
    assert edits.ready(section) and not edits.ready(section | {"problems": [detail]}) and edits.ready(section | {"problems": [detail | {"accepted": True}]})
    assert not edits.ready(section | {"approved": False})
