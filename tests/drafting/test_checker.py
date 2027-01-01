"""The checks by code, and what the checker makes of a model's reply."""
import pytest

from groundeddraft.drafting.checker import Checker
from groundeddraft.models.http import ModelError
from helpers import KIND, PASSAGES, PURPOSE, RISKS, judge, kinds, statement


def test_code_checks():
    checker = Checker(judge, KIND)
    code = lambda *s: kinds(checker.by_code(RISKS, list(s), PASSAGES))
    assert code(statement()) == []
    assert code(statement(text="You will have 5 visits.")) == ["number"]
    assert code(statement(text="Each visit takes 45 hours.", cites=["P7.2"])) == ["number"]
    assert code(statement(cites=["P99.1"])) == ["citation"]
    assert code(statement(text="Call [NAME] about your visits.")) == ["leftover"]
    assert code() == ["empty"]
    own = [statement(block="purpose", text="This study tests a drug."), statement("S2", PURPOSE.block("why_you").stem + " are here.", block="why_you")]
    assert kinds(checker.by_code(PURPOSE, own, PASSAGES)) == ["fixed wording"]
    stem = PURPOSE.block("purpose").stem
    own = [statement(block="purpose", text=stem + " to test a drug."), statement("S2", "find out if it is safe.", block="purpose"),
           statement("S3", "It may help.", block="purpose"), own[1] | {"id": "S4"}]
    assert [(p["statement"], p["kind"]) for p in checker.by_code(PURPOSE, own, PASSAGES)] == [("S2", "fragment")]          # from a real draft


def test_judge_replies_are_checked():
    found = Checker(lambda *a: judge(*a, S1="The protocol says rare.", death="No word on death.", omissions=[
        {"sentence": "P9.2", "problem": "optional"}, {"sentence": "P55.1", "problem": "made up"}]), KIND).by_judge(RISKS, [statement()], [], PASSAGES, "patients")
    assert kinds(found) == ["accuracy", "omission", "rule"]
    twice = [{"sentence": "P9.2", "problem": "optional"}, {"sentence": "P7.1", "problem": "visits"}]
    found = Checker(lambda *a: judge(*a, how_likely="Leaves out that the test is optional (P9.2).", omissions=twice), KIND).by_judge(RISKS, [statement()], [], PASSAGES, "patients")
    assert [p.get("sentence") for p in found] == [None, "P7.1"]            # one note per missing fact
    with pytest.raises(ModelError):
        Checker(lambda *a: {"statements": {}, "rules": {}, "omissions": [], "repeats": []}, KIND).by_judge(RISKS, [statement()], [], PASSAGES, "patients")


def test_a_daily_visit_covers_the_days_of_its_period():
    passages = {"P1": {"heading": "6. Treatment > 6.3. Day 1 – Day 14", "text": "The subject reports to the clinic daily for a check of the vital signs."}}
    found = lambda t: [p["kind"] for p in Checker(None, KIND, 99).by_code(RISKS, [{"id": "S1", "block": "risks", "group": "", "text": t, "cites": ["P1.1"]}], passages)]
    assert "number" not in found("You will come to the clinic every day for 14 days.")
    assert "number" in found("You will come to the clinic every day for 15 days.") and "number" in found("You will come 6 times.")


def test_remarks_about_the_source_are_problems():
    check = lambda words: kinds(Checker(judge, KIND, 99).by_code(RISKS, [statement(text=words)], PASSAGES))
    assert "source" in check("The protocol does not say how often this happens.") and "source" not in check("You will have 3 visits.")


def test_a_better_sentence_is_added_and_not_reported():
    s = statement(text="You will have 3 visits of 45 minutes.", cites=["P7.1"])
    checker = Checker(lambda *a: judge(*a, also=["P7.2", "P55.1"]), KIND, 99)
    assert kinds(checker.by_code(RISKS, [s], PASSAGES)) == ["number"]
    assert checker.check(RISKS, [s], [], PASSAGES, "patients") == [] and s["cites"] == ["P7.1", "P7.2"]
    unsupported = statement()
    Checker(lambda *a: judge(*a, S1="Wrong.", also=["P7.2"]), KIND, 99).check(RISKS, [unsupported], [], PASSAGES, "patients")
    assert unsupported["cites"] == ["P7.1"]


def test_only_what_must_be_fixed_needs_an_answer():
    found = Checker(lambda *a: judge(*a, S1="A detail.", death="No word on death.", small=["S1"]), KIND, 0).check(RISKS, [statement()], [], PASSAGES, "patients")
    assert {p["kind"]: p["must_fix"] for p in found} == {"reading": False, "accuracy": False, "rule": True}


def test_a_number_note_shows_where_the_number_is():
    found = Checker(None, KIND, 99).by_code(RISKS, [statement(text="Each morning you will make one call, 15 in all, to the nurse at the clinic.", cites=["P7.1"])], PASSAGES)
    assert found[0]["text"].startswith("Confirm 15 in “… will make one call, 15 in all, to the …”.")


def test_the_judge_names_repeats_once_and_only_real_statements():
    two = [statement(), statement("S2", "You will come for 3 visits.")]
    said = [{"statement": "S1", "same_as": "S2"}, {"statement": "S2", "same_as": "S1"}, {"statement": "S2", "same_as": "S2"}, {"statement": "S2", "same_as": "S9"}]
    found = Checker(lambda *a: judge(*a, repeats=said), KIND).by_judge(RISKS, two, [], PASSAGES, "patients")
    assert [(p["statement"], p["kind"], p["text"]) for p in found] == [("S2", "repeat", "This statement says much the same as S1.")]
