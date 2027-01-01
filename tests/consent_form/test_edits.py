"""A person's edits to a draft, and when a section counts as approved."""
import pytest

from groundeddraft.consent_form import edits
from groundeddraft.drafting.drafter import Drafter
from groundeddraft.workspace import Bad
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


def test_edits_keep_citations_and_refuse_what_is_not_theirs():
    section = {"statements": [statement(), statement("S2")], "missing": [{"rule": "privacy", "answer": ""}], "problems": [], "approved": False}
    edits.edited(section, {"texts": {"S1": "  You will  come 3 times. "}, "answers": {"privacy": " Ask us. "}})
    first, second = section["statements"]
    assert first == statement(text="You will come 3 times.") | {"edited": True} and second == statement("S2") and section["unchecked"]
    assert section["missing"] == [{"rule": "privacy", "answer": "Ask us."}]
    for wrong in ({"texts": []}, {"texts": {"S1": 5}}, {"answers": {"privacy": "x" * 5001}}, {"accepted": "all"}, {"choices": []}):
        with pytest.raises(Bad, match="expected form"):
            edits.edited(section, wrong)


def test_the_list_of_documents_shows_how_far_a_review_is():
    plan = TEMPLATE.section("results")
    section = Drafter(None, TEMPLATE, None, None).section(plan, {}, "patients") | {"problems": [{"statement": None, "kind": "rule", "text": "a", "must_fix": True}, {"statement": None, "kind": "reading", "text": "b", "must_fix": False}]}
    assert edits.standing({"sections": [section]}, TEMPLATE) == {"points": 2, "approved": 0, "sections": 1}
    edits.edited(section, {"approved": True, "accepted": [[None, "a"]], "choices": {"registered": "yes"}}, plan)
    assert edits.standing({"sections": [section]}, TEMPLATE) == {"points": 0, "approved": 1, "sections": 1}


def test_a_person_can_write_a_part_that_is_empty():
    plan = next(s for s in TEMPLATE.sections if any(b.write for b in s.blocks))
    block = next(b.id for b in plan.blocks if b.write)
    for note in ({"text": "This part has no text: X", "block": block}, {"text": f"The part '{block}' has no text."}):         # also in a draft of an older version
        section = {"statements": [], "missing": [], "approved": False, "problems": [{"statement": None, "kind": "empty"} | note]}
        for _ in range(2):                                                                      # sent twice, added once
            edits.edited(section, {"added": {block: " It may  help. "}}, plan)
        assert section["statements"] == [{"id": "S1", "block": block, "group": "", "text": "It may help.", "cites": [], "edited": True}] and not section["problems"]
    with pytest.raises(Bad, match="no such part"):
        edits.edited(section, {"added": {"elsewhere": "x"}}, plan)
