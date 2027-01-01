"""The review copy and the clean copy."""
import io

from docx import Document

from groundeddraft.drafting.drafter import Drafter
from groundeddraft.drafting.word import document, named, note
from helpers import PASSAGES, TEMPLATE, saved, statement


def test_notes_name_statements_and_pages_not_keys():
    saved = {"statements": [statement("S2"), statement("S25", "We will ask you to come to the clinic for three visits.")], "passages": PASSAGES}
    assert named("This says much the same as S25.", saved) == "This says much the same as “We will ask you to come to the …” under “Visits”."
    assert named("P7.2 and P99.1 do not say what S2 says.", saved) == "page 4 and P99.1 do not say what “You will have 3 visits. …” under “Visits” says."
    assert named("Not given (P7.1, P7.2, and P7.1–P7.2).", saved) == "Not given (page 4)."


def test_word_copies():
    review, clean = (Document(io.BytesIO(document(saved(), TEMPLATE, r))) for r in (True, False))
    notes = [c.text for c in review.comments]
    assert any(n.startswith("Protocol p. 4, Visits: “Subjects will attend three visits") for n in notes) and any("Must fix: Confirm 9 in" in n for n in notes)
    assert not list(clean.comments)
    assert [p.text for p in review.paragraphs] == [p.text for p in clean.paragraphs]
    assert any(r.font.highlight_color and "loss of privacy" in r.text for p in clean.paragraphs for r in p.runs)
    blue = lambda doc: "".join(r.text for p in doc.paragraphs for r in p.runs if r._r.xpath("./w:rPr/w:shd"))
    assert all(s["text"] in blue(review) for s in saved()["sections"][0]["statements"]) and "loss of privacy" not in blue(review) and not blue(clean)


def test_the_template_words_in_a_statement_have_no_color():
    stem = next(b.stem for b in TEMPLATE.section("duration").blocks if b.stem)
    section = {"id": "duration", "statements": [statement("S1", stem + " 12 weeks.", block="duration")], "missing": [], "problems": [], "passages": PASSAGES, "choices": {}}
    doc = Document(io.BytesIO(document({"title": "", "group": "", "reading_grade": 8, "sections": [section]}, TEMPLATE)))
    runs = next(p for p in doc.paragraphs if p.text == stem + " 12 weeks.").runs
    assert [(r.text, bool(r._r.xpath("./w:rPr/w:shd"))) for r in runs if r.text] == [(stem, False), (" 12 weeks.", True)]
    draft = saved()                                                         # a blank does not end up under the radiation heading
    draft["sections"][0]["statements"].append(statement("S9", "One scan uses X-rays.", block="radiation"))
    lines = [p.text for p in Document(io.BytesIO(document(draft, TEMPLATE))).paragraphs]
    blank = next(n for n, line in enumerate(lines) if "loss of privacy" in line)
    assert lines[blank - 1] == "Other information" and blank < lines.index("What are the risks of radiation from being in the study?")


def test_site_details_stand_everywhere():
    section = lambda i: Drafter(None, TEMPLATE, None, None).section(TEMPLATE.section(i), {}, "patients") | {"warnings": []}
    draft = {"template": TEMPLATE.id, "title": "A study", "group": "Patients: adults", "reading_grade": 8, "fields": {"pi": "Dr. Lee"}, "sections": [section("contact"), section("questions"), section("results")]}
    for review in (True, False):
        doc = Document(io.BytesIO(document(draft, TEMPLATE, review)))
        lines = [p.text for p in doc.paragraphs]
        assert "SITE PRINCIPAL INVESTIGATOR: Dr. Lee" in lines and sum("Dr. Lee" in line for line in lines) == 3
        assert any(r.font.highlight_color and "telephone number of the reviewing IRB" in r.text for p in doc.paragraphs for r in p.runs)
        assert any("To choose in the app: Is the study registered" in line for line in lines) == review


def test_a_note_is_what_to_do_then_the_list_then_why():
    saved = {"statements": [statement()], "passages": PASSAGES}
    p = {"statement": None, "kind": "rule", "text": "Add the risks of these.", "points": ["Drug A: see its package insert"], "detail": "People get this drug.", "where": ["P9.1", "P7.1", "S1"]}
    assert note(p, saved) == ["Must fix: Add the risks of these.", "• Drug A: see its package insert", "Why: People get this drug.", "See pages 4 and 6."]


def test_a_detail_is_marked_as_nice_to_have():
    p = {"statement": "S1", "kind": "accuracy", "text": "A detail.", "must_fix": False}
    assert note(p, {"statements": [statement()], "passages": PASSAGES})[0].startswith("Nice to have: ")


def test_choices_and_edits_are_explained_in_the_review_copy_only():
    draft = saved()
    draft["sections"][0]["statements"][0]["edited"] = True
    payment = {"id": "payment", "statements": [], "missing": [], "problems": [], "passages": PASSAGES, "choices": {"payment": {"option": "none", "by": "model", "cites": ["P7.1"]}}}
    draft["sections"].append(payment)
    label = next(o.label for o in TEMPLATE.section("payment").block("payment").options if o.id == "none")
    review, clean = (Document(io.BytesIO(document(draft, TEMPLATE, r))) for r in (True, False))
    has = lambda doc: any(label in p.text for p in doc.paragraphs if p.text.startswith("["))
    notes = [c.text for c in review.comments]
    assert has(review) and not has(clean)
    assert any("the app chose this text" in n and "three visits" in n for n in notes) and any("changed by a person" in n for n in notes)
    payment["choices"]["payment"]["by"] = "person"
    assert any("Chosen by a person." in c.text for c in Document(io.BytesIO(document(draft, TEMPLATE))).comments)


def test_an_accepted_note_is_gone_and_hard_sentences_are_listed_once():
    draft = saved()
    section = draft["sections"][0]
    notes = lambda: [c.text for c in Document(io.BytesIO(document(draft, TEMPLATE))).comments]
    assert any("Confirm 9" in n for n in notes()) and not any("school grade" in n for n in notes())
    section["problems"][0]["accepted"] = True
    section["statements"][1]["text"] = "Participation necessitates comprehensive psychological questionnaires administered longitudinally."
    assert not any("Confirm 9" in n for n in notes()) and sum("school grade" in n for n in notes()) == 1
