"""The writer and the checker, tried on consent forms, with stand-ins for the models: the loop's limit, the checks, fixed wording, edits and the Word file."""
import io
import json
import sys
import threading
import time
import tomllib
from pathlib import Path

import pytest
from docx import Document
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from docretrieval import app as app_module  # noqa: E402
from docretrieval.drafting import overview  # noqa: E402
from docretrieval.drafting import template as templates  # noqa: E402
from docretrieval.drafting import text  # noqa: E402
from docretrieval.drafting import layout  # noqa: E402
from docretrieval.drafting.layout import near  # noqa: E402
from docretrieval.drafting.checker import Checker  # noqa: E402
from docretrieval.drafting.word import document, named, note, quotes, seen_on  # noqa: E402
from docretrieval.drafting.writer import Drafter, with_stem  # noqa: E402
from docretrieval.http import ModelError  # noqa: E402

TEMPLATE = templates.load(ROOT / "templates/nih-lead-site.toml")
RISKS, PURPOSE = TEMPLATE.section("risks"), TEMPLATE.section("purpose")
KIND = TEMPLATE.kind
PASSAGES = {"P7": {"heading": "Visits", "page": 4, "places": [], "text": "Subjects will attend three visits at the study clinic. Each visit takes 45 minutes of time."},
            "P9": {"heading": "Risks", "page": 6, "places": [], "text": "Mild pain is rare during the grip test. The grip test is optional for all of the subjects."}}


def statement(i="S1", text="You will have 3 visits.", cites=("P7.1",), block="risks", group="Visits"):
    return {"id": i, "block": block, "group": group, "text": text, "cites": list(cites)}


def judge(system, prompt, schema, **wrong):
    """Approves everything, except what `wrong` says."""
    parts = schema["properties"]
    return {"statements": {i: {"problem": wrong.get(i, ""), "detail": "", "where": [], "must_fix": i not in wrong.get("small", ()), "supported": i not in wrong, "also": wrong.get("also", [])} for i in parts["statements"]["required"]},
            "rules": {r: {"problem": wrong.get(r, ""), "detail": "", "where": [], "must_fix": r not in wrong.get("small", ()), "points": wrong.get("points", []), "verdict": "not_met" if r in wrong else "met", "statements": []} for r in parts["rules"]["required"]},
            "omissions": [{"detail": "", "where": [], "must_fix": True} | o for o in wrong.get("omissions", [])], "repeats": wrong.get("repeats", [])}


def kinds(problems):
    return sorted(p["kind"] for p in problems)


def test_words_and_numbers():
    assert text.numbers("forty-five minutes, 3 visits, twenty weeks^23, 24 and one more, 1,200 mg") == {45, 3, 20, 1200}
    assert text.times("a 45-minute visit, one to two months^3. Then 1-2 weeks") == {(45, "minute"), (1, "month"), (2, "month"), (1, "week"), (2, "week")}
    assert text.times("visits at weeks 16 and 24 (4 and 12 weeks after). Day 3, 5 people") == {(16, "week"), (24, "week"), (4, "week"), (12, "week"), (3, "day")}
    assert text.grade("We will ask you to walk. It takes ten minutes.") < 4 < 12 < text.grade("Participation necessitates comprehensive psychological questionnaires administered longitudinally.")
    assert text.sentence_keys(PASSAGES)["P7.2"] == "Each visit takes 45 minutes of time."
    assert with_stem("If you decide to join, you will be asked to", "If you decide to join, you will answer questions.") == "If you decide to join, you will be asked to answer questions."
    assert with_stem("We ask you to", "We ask you to come.") == with_stem("We ask you to", "we ask you to we ask you to come.") == with_stem("We ask you to", "Come.") == "We ask you to come."
    assert with_stem("We ask you because you", "because you are 18.") == with_stem("We ask you because you", "are 18.") == "We ask you because you are 18."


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


def test_both_models_read_what_belongs_in_a_section():
    asked = []
    Checker(lambda system, prompt, schema: asked.append(prompt) or judge(system, prompt, schema), KIND).by_judge(PURPOSE, [], [], PASSAGES, "patients")
    writer = lambda system, prompt, schema: asked.append(prompt) or {"statements": [], "missing": []}
    writer.model = None
    Drafter(None, TEMPLATE, writer, Checker(judge, KIND), 0).section(PURPOSE, PASSAGES, "patients")
    assert len(asked) == 2 and all(PURPOSE.scope in prompt for prompt in asked)
    assert RISKS.shown == f"Section: {RISKS.heading}"


class Writer:
    """Writes a wrong number first. `fixes`: whether a revision puts it right."""
    model = None

    def __init__(self, fixes):
        self.fixes, self.asked = fixes, []

    def __call__(self, system, prompt, schema):
        self.asked.append(schema)
        good = {"group": "Visits", "text": "You will have 3 visits.", "cites": ["P7.1", "P1.1"]}
        if "statements" in schema["properties"]:
            return {"statements": [{**good, "block": "risks", "text": "You will have 9 visits."}, {**good, "block": "risks", "group": "Grip test", "text": "It may hurt.", "cites": ["P9.1"]}],
                    "missing": ["privacy", "made up"]}
        return {"replace": {i: [good if self.fixes else {**good, "text": "You will have 8 visits."}] for i in schema["properties"]["replace"]["required"]}, "add": [], "missing": ["privacy"]}


def test_the_loop_is_capped_and_changes_only_what_is_wrong():
    for fixes, revisions, calls in ((True, 2, 2), (False, 2, 3), (False, 0, 1)):
        writer = Writer(fixes)
        out = Drafter(None, TEMPLATE, writer, Checker(judge, KIND), revisions).section(RISKS, PASSAGES, "patients")
        assert len(writer.asked) == len(out["rounds"]) == calls
        assert [s["text"] for s in out["statements"]][1] == "It may hurt."
        assert kinds(out["problems"]) == ([] if fixes else ["number"])
        assert out["statements"][0]["cites"] == ["P7.1"] and out["missing"] == [{"rule": "privacy", "answer": ""}]
    assert list(writer.asked[0]["properties"]) == ["statements", "missing"]


def test_sections_are_written_together_but_wait_for_what_they_build_on():
    lock, running, most, order = threading.Lock(), set(), [], []

    def section(section, passages, group, settled, only_choices):
        with lock:
            running.add(section.id)
            most.append(len(running))
        time.sleep(.01)
        with lock:
            running.discard(section.id)
            order.append(section.id)
        if group == "bad" and section.id == "risks":
            raise ModelError("no reply")
        return {"id": section.id, "statements": [], "passages": {}}
    made = Drafter(None, TEMPLATE, None, Checker(judge, KIND), at_once=4)
    made.evidence, made.section = lambda *a: (PASSAGES, []), section
    draft = made.draft({}, "patients", title="A study")
    assert [s["id"] for s in draft["sections"]] == [s.id for s in TEMPLATE.sections] and 2 <= max(most) <= 4
    assert order.index("data") > order.index("benefits") and all(order.index("key_information") > order.index(i) for i in TEMPLATE.section("key_information").from_sections)
    with pytest.raises(ModelError):
        made.draft({}, "bad", title="A study")


def test_the_patients_are_read_from_the_protocol():
    class Finder:
        passages = staticmethod(lambda doc: [])

    def form(cites):
        out = Drafter(Finder(), TEMPLATE, lambda *a: {"title": "Mild pain is rare", "name": "Patients", "who": "Adults with pain.", "cites": cites}, Checker(judge, KIND))
        out.evidence = lambda *a: (PASSAGES, [])
        out.section = lambda section, passages, group, settled, only_choices: {"id": section.id, "group": group, "statements": [], "passages": {}}
        return out
    draft = form(["P9.1"]).draft({})
    assert (draft["title"], draft["group"], draft["sections"][-1]["group"]) == ("Mild pain is rare", *["Patients: Adults with pain."] * 2)
    assert form(["P9.1"]).draft({}, "Children")["group"] == "Children"
    with pytest.raises(ValueError):
        form(["P77.1"]).draft({})


def saved():
    return {"id": "1", "template": TEMPLATE.id, "title": "A study", "group": "Patients: adults", "reading_grade": 8, "sections": [
        Drafter(None, TEMPLATE, Writer(False), Checker(judge, KIND), 0).section(RISKS, PASSAGES, "patients") | {"warnings": []}]}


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


def pick(**options):
    return {b: {"option": o, "by": "person", "cites": []} for b, o in options.items()}


def test_choices_decide_which_ready_made_text_stands():
    data, words = TEMPLATE.section("data"), lambda choices: json.dumps(layout.items(data, {"choices": choices}, TEMPLATE.fields, {}))
    both, only = pick(material="both", boxes="yes", saved="yes"), pick(material="data", boxes="yes", saved="no")
    assert "Your specimens and data" in words(both) and "I give permission for my identifiable specimens and data to be stored" in words(both)
    assert "specimen" not in words(only).lower().replace('"specimens', "").split("does the study collect")[-1] and "permission for my identifiable" not in words(only)
    assert layout.heading(data, only).endswith("USING YOUR DATA")
    payment = TEMPLATE.section("payment")
    assert layout.undecided(payment, {"choices": pick(payment=None)}) == ["payment"] and layout.undecided(payment, {"choices": pick(payment="none")}) == []
    assert layout.undecided(payment, {"choices": pick(payment="paid")}) == ["tax"]
    assert layout.undecided(payment, {"choices": {"payment": {"option": "none", "by": "model", "cites": ["P7.1"]}}}) == ["payment"]          # to confirm
    assert [b.id for b in layout.to_write(payment, pick(payment="none")).blocks] == [] and [b.id for b in layout.to_write(payment, pick(payment=None)).blocks] == ["amount"]
    unknown = {"missing": [{"rule": "amount", "answer": ""}]}
    assert [len(layout.blanks(payment, unknown | {"choices": pick(payment=o)})) for o in ("paid", "none", None)] == [1, 0, 0]


def test_a_choice_needs_a_sentence_that_shows_it():
    def choose(cites, option="none"):
        ask = lambda system, prompt, schema: {b: {"cites": cites, "option": option} for b in schema["required"]}
        return Drafter(None, TEMPLATE, ask, None).choices(TEMPLATE.section("payment"), PASSAGES, "patients")["payment"]
    assert choose(["P7.1", "P99.1"]) == {"option": "none", "by": "model", "cites": ["P7.1"]}
    assert choose(["P99.1"])["option"] is choose(["P7.1"], "unclear")["option"] is None


def test_a_summary_reads_other_passages_for_its_choices_only():
    seen = []

    def ask(system, prompt, schema):
        if "who_consents" in schema["required"]:
            return {"who_consents": {"cites": ["P9.1"], "option": "children"}}
        seen.append(prompt)
        return {"statements": [{"block": "summary", "group": "", "text": "You will have 3 visits.", "cites": ["P7.1"]}], "missing": []}
    made = Drafter(None, TEMPLATE, ask, Checker(judge, KIND, 99), revisions=0)
    extra = {"P9": PASSAGES["P9"], "P11": PASSAGES["P9"]}
    out = made.section(TEMPLATE.section("key_information"), {"P7": PASSAGES["P7"]}, "patients", only_choices=extra)
    assert out["choices"]["who_consents"]["option"] == "children" and list(out["passages"]) == ["P7", "P9"] and "P11" not in seen[0]


def test_what_the_protocol_leaves_out_is_a_note_for_the_person_and_not_for_the_writer():
    seen, name = [], next(r for r in RISKS.rules if r.for_person)

    def write(system, prompt, schema):
        seen.append(prompt)
        return {"statements": [{"block": "risks", "group": "Visits", "text": "You will have 3 visits.", "cites": ["P7.1"]}], "missing": []}
    checker = Checker(lambda *a: judge(*a, **{name.id: "The drug has no risks here."}), KIND, 99)
    out = Drafter(None, TEMPLATE, write, checker).section(RISKS, PASSAGES, "patients")
    assert len(seen) == 1 and name.check not in seen[0] and [p["rule"] for p in out["problems"]] == [name.id]


def test_the_same_time_written_in_another_way_is_no_problem():
    assert text.numbers("at 4:30 p.m. and 10 p.m.") <= text.numbers("at 16:30 and 22:00 ± 1 hour") and text.numbers("a ratio of 2:1") == {2}
    assert text.times("Visit (60 min.), 2 hr. of use, 30 s at a time, 5 meters") == {(60, "minute"), (2, "hour"), (30, "second")}
    assert {(30, "day")} <= text.times("from day + 30") and {(14, "day"), (21, "day")} <= text.times("Day 14 – 21: returned")
    assert {(5, "day"), (30, "day")} <= text.times("Days – 5, 0, 1, 2, 30 (±3 days)") and (500, "day") not in text.times("on Day 4, 500 mg")
    passages = {"P1": {"heading": "6. Treatment > 6.3. Day 1 – Day 14", "text": "The subject reports to the clinic daily for a check of the vital signs."}}
    found = lambda t: [p["kind"] for p in Checker(None, KIND, 99).by_code(RISKS, [{"id": "S1", "block": "risks", "group": "", "text": t, "cites": ["P1.1"]}], passages)]
    assert "number" not in found("You will come to the clinic every day for 14 days.")
    assert "number" in found("You will come to the clinic every day for 15 days.") and "number" in found("You will come 6 times.")


def test_remarks_about_the_source_are_problems():
    check = lambda words: kinds(Checker(judge, KIND, 99).by_code(RISKS, [statement(text=words)], PASSAGES))
    assert "source" in check("The protocol does not say how often this happens.") and "source" not in check("You will have 3 visits.")


def test_a_choice_can_follow_an_earlier_section():
    earlier = {"id": "benefits", "choices": {"benefit": {"option": "might_not", "by": "model", "cites": ["P9.1"]}}, "passages": PASSAGES}
    given, passages = Drafter._settled(TEMPLATE.section("data"), [earlier])["boxes"]
    assert given == {"option": "yes", "by": "model", "cites": ["P9.1"]} and list(passages) == ["P9"]
    earlier["choices"]["benefit"] = {"option": None, "by": "", "cites": []}
    assert Drafter._settled(TEMPLATE.section("data"), [earlier])["boxes"][0]["option"] is None


def test_ready_made_sections_need_no_model():
    out = Drafter(None, TEMPLATE, None, None).section(TEMPLATE.section("choice"), {}, "patients")
    assert out["approved"] and out["statements"] == out["missing"] == []
    out = Drafter(None, TEMPLATE, None, None).section(TEMPLATE.section("questions"), {}, "patients")           # it has names to fill in
    assert not out["approved"]
    # nothing found: blanks for the site, no invented text
    out = Drafter(None, TEMPLATE, None, None).section(TEMPLATE.section("costs"), {}, "patients")
    assert [m["rule"] for m in out["missing"]] == ["costs"] and out["statements"] == []


def test_site_details_stand_everywhere():
    section = lambda i: Drafter(None, TEMPLATE, None, None).section(TEMPLATE.section(i), {}, "patients") | {"warnings": []}
    draft = {"template": TEMPLATE.id, "title": "A study", "group": "Patients: adults", "reading_grade": 8, "fields": {"pi": "Dr. Lee"}, "sections": [section("contact"), section("questions"), section("results")]}
    for review in (True, False):
        doc = Document(io.BytesIO(document(draft, TEMPLATE, review)))
        lines = [p.text for p in doc.paragraphs]
        assert "SITE PRINCIPAL INVESTIGATOR: Dr. Lee" in lines and sum("Dr. Lee" in line for line in lines) == 3
        assert any(r.font.highlight_color and "telephone number of the reviewing IRB" in r.text for p in doc.paragraphs for r in p.runs)
        assert any("To choose in the app: Is the study registered" in line for line in lines) == review


def test_mistakes_in_a_template_are_named(tmp_path):
    good = (ROOT / "templates/nih-lead-site.toml").read_text()
    for old, new, told in (('only_if = { payment = "paid" }', 'only_if = { payment = "maybe" }', "only_if"), ("{storage_time}", "{storage}", "storage"), ('from_sections = ["purpose"', 'from_sections = ["porpoise"', "porpoise")):
        assert old in good
        (tmp_path / "bad.toml").write_text(good.replace(old, new, 1))
        with pytest.raises(ValueError, match=told):
            templates.load(tmp_path / "bad.toml", ROOT / "rules")


def test_a_repeat_note_goes_when_the_other_statement_is_deleted():
    section = {"statements": [statement(), statement("S2")], "missing": [], "approved": False, "problems": [
        {"statement": "S2", "kind": "repeat", "text": "This says much the same as S1."}, {"statement": "S2", "kind": "number", "text": "Not in the cited sentences: 3."}]}
    app_module.edited(section, {"texts": {"S1": ""}})
    assert kinds(section["problems"]) == ["number"]


def test_edits_and_word_in_the_app(tmp_path, monkeypatch):
    doc = "0" * 32
    (tmp_path / doc / "consent").mkdir(parents=True)
    (tmp_path / doc / "about.json").write_text("{}")
    (tmp_path / doc / "parsed.json").write_text("{}")
    (tmp_path / doc / "consent/1.json").write_text(json.dumps(saved()))
    monkeypatch.setattr(app_module.Drafter, "from_settings", classmethod(lambda cls, *a, **k: cls(None, TEMPLATE, None, Checker(judge, KIND))))
    web = TestClient(app_module.build(ROOT / "settings.toml", ROOT / "use_cases", tmp_path, ROOT / "templates"), headers={"X-Section-Finder": "1"})
    at = f"/api/documents/{doc}/consent"
    assert web.get(at).json()["group"] == "Patients: adults"
    assert web.get(at + "/word?copy=clean").status_code == 400
    s = web.put(at + "/risks", json={"draft": "1", "texts": {"S1": "You will have 7 visits.", "S2": " "}, "answers": {"privacy": "Ask us."}, "cites": {"S1": []}}).json()
    assert [(x["text"], x["edited"], x["cites"]) for x in s["statements"]] == [("You will have 7 visits.", True, ["P7.1"])] and s["unchecked"]
    assert web.put(at + "/risks", json={"draft": "0"}).status_code == 400

    def check():
        job = web.post(at + "/risks/check", json={"draft": "1"}).json()["job"]
        while (now := web.get(f"/api/jobs/{job}").json())["state"] == "running":
            time.sleep(.02)
        return now["result"]
    s = check()
    assert kinds(s["problems"]) == ["number"] and not s["unchecked"]
    assert not web.put(at + "/risks", json={"draft": "1", "approved": True}).json()["approved"]          # a note is open
    web.put(at + "/risks", json={"draft": "1", "accepted": [["S1", s["problems"][0]["text"]]]})
    assert check()["problems"][0]["accepted"]
    assert web.put(at + "/risks", json={"draft": "1", "approved": True}).json()["approved"]
    clean = web.get(at + "/word?copy=clean")
    assert clean.status_code == 200 and "Ask us." in [p.text for p in Document(io.BytesIO(clean.content)).paragraphs]
    assert web.put(at + "/fields", json={"draft": "1", "fields": {"pi": "Dr. Lee"}}).json()["fields"] == {"pi": "Dr. Lee"}
    assert web.put(at + "/fields", json={"draft": "1", "fields": {"made_up": "x"}}).status_code == web.put(at + "/risks", json={"draft": "1", "choices": {"risks": "x"}}).status_code == 400
    assert web.put(at + "/risks", json={"draft": "1", "texts": {}}, headers={"X-Section-Finder": ""}).status_code == 403


def test_a_note_stands_where_it_belongs():
    saved = {"statements": [statement("S1", cites=["P7.1"]), statement("S2", cites=["P9.1"]), statement("S3", cites=["P9.4"])], "passages": PASSAGES}
    whole = lambda **more: {"statement": None, "kind": "rule", "text": "Add this."} | more
    assert near(whole(kind="omission", sentence="P9.3"), saved) == "S3" and near(whole(kind="omission", sentence="P8.1"), saved) is None
    assert near(whole(among=["S2", "S3"]), saved) == "S2" and near(whole(where=["P9.1", "S3"]), saved) == "S3" and near(whole(), saved) is None
    assert near(whole(among=["S2", "S3"], points=["a", "b"]), saved) is None
    assert near({"statement": "S1", "text": ""}, saved) == "S1"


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
    section = {"approved": True, "problems": [p for p in found if not p["must_fix"]]}
    assert app_module.ready(section, None) and not app_module.ready(section | {"problems": found}, None)
    assert note(found[1], {"statements": [statement()], "passages": PASSAGES})[0].startswith("Nice to have: ")


def test_a_number_note_shows_where_the_number_is():
    found = Checker(None, KIND, 99).by_code(RISKS, [statement(text="Each morning you will make one call, 15 in all, to the nurse at the clinic.", cites=["P7.1"])], PASSAGES)
    assert found[0]["text"].startswith("Confirm 15 in “… will make one call, 15 in all, to the …”.")


def test_the_judge_names_repeats_once_and_only_real_statements():
    two = [statement(), statement("S2", "You will come for 3 visits.")]
    said = [{"statement": "S1", "same_as": "S2"}, {"statement": "S2", "same_as": "S1"}, {"statement": "S2", "same_as": "S2"}, {"statement": "S2", "same_as": "S9"}]
    found = Checker(lambda *a: judge(*a, repeats=said), KIND).by_judge(RISKS, two, [], PASSAGES, "patients")
    assert [(p["statement"], p["kind"], p["text"]) for p in found] == [("S2", "repeat", "This statement says much the same as S1.")]


def test_a_note_is_what_to_do_then_the_list_then_why():
    saved = {"statements": [statement()], "passages": PASSAGES}
    p = {"statement": None, "kind": "rule", "text": "Add the risks of these.", "points": ["Drug A: see its package insert"], "detail": "People get this drug.", "where": ["P9.1", "P7.1", "S1"]}
    assert note(p, saved) == ["Must fix: Add the risks of these.", "• Drug A: see its package insert", "Why: People get this drug.", "See pages 4 and 6."]


def test_rules_come_from_the_files_in_the_right_step():
    common, own = (tomllib.loads((ROOT / f"rules/{n}.toml").read_text()) for n in ("common", "consent-form"))
    writer, reviser, checker = KIND.writer(8), KIND.reviser(8), KIND.checker()
    assert all(r in writer for r in own["draft"]["rules"]) and "school grade 8:" in writer
    assert reviser.startswith(writer) and all(r in reviser and r not in writer for r in common["revise"]["rules"])
    assert all(r.replace("{source}", "protocol").replace("{document}", "consent form") in checker
               for part in ("statements", "rules", "omissions", "repeats") for given in (common, own) for r in given["check"].get(part, []))
    assert not any("{" in p for p in (writer, reviser, checker, KIND.reader()))
    words = " ".join(str(v) for v in common.values()).lower()
    assert not any(w in words for w in ("consent", "protocol", "patient", "participant", "study", "nih"))         # the common rules stay common


def test_a_second_kind_of_document_needs_only_files(tmp_path):
    (tmp_path / "rules").mkdir()
    (tmp_path / "templates").mkdir()
    (tmp_path / "rules/common.toml").write_text((ROOT / "rules/common.toml").read_text())
    (tmp_path / "rules/summary.toml").write_text('''
name = "Paper summary"
document = "summary"
source = "paper"
unapproved = "not yet reviewed"
to_complete = "To complete"
[reader]
intro = "The summary is for"
question = "Who is the paper for?"
rules = ["Say who reads it."]
[draft]
role = "You write one section of a summary."
''')
    (tmp_path / "templates/short.toml").write_text('''
kind = "summary"
name = "Short summary"
notice = "A test."
reading_grade = 12
[[section]]
id = "finding"
heading = "Main finding"
[[section.question]]
label = "Finding"
ask = "What did the paper find?"
[[section.block]]
id = "finding"
write = "The main finding."
[[section.rule]]
id = "finding"
check = "Does the section give the main finding?"
''')
    short = templates.load(tmp_path / "templates/short.toml")
    asked = []
    writer = lambda system, prompt, schema: asked.append(system + prompt) or {"statements": [{"block": "finding", "group": "", "text": "There are 3 visits.", "cites": ["P7.1"]}], "missing": []}
    writer.model = None
    seen = lambda system, prompt, schema: asked.append(system + prompt) or judge(system, prompt, schema)
    out = Drafter(None, short, writer, Checker(seen, short.kind, 12), 0).section(short.section("finding"), PASSAGES, "doctors")
    assert out["statements"][0]["text"] == "There are 3 visits." and out["problems"] == []
    assert len(asked) == 2 and not any(w in a.lower() for a in asked for w in ("consent", "protocol", "participant"))
    assert document({"title": "", "group": "doctors", "reading_grade": 12, "sections": [out | {"approved": True}]}, short)


def test_the_page_with_all_rules_is_up_to_date():
    assert (ROOT / "rules/README.md").read_text(encoding="utf-8") == overview.current(), "run: uv run python -m docretrieval.drafting.overview"


def test_a_section_with_an_open_choice_cannot_be_approved():
    plan = TEMPLATE.section("results")
    section = Drafter(None, TEMPLATE, None, None).section(plan, {}, "patients")
    app_module.edited(section, {"approved": True}, plan)
    assert not section["approved"]
    app_module.edited(section, {"approved": True, "choices": {"registered": "yes"}}, plan)
    assert section["approved"]


LABEL = {"P10004": {"heading": "WARNINGS", "page": 12, "places": [], "document": "Painex label", "text": "Painex can cause severe liver failure. Nausea occurred in 20% of patients."}}


def test_rules_for_other_documents_only_when_there_are_any():
    """Without package inserts every request reads as before, so saved replies and tests of the rules stay valid."""
    asked = []
    draft = lambda passages: [asked.clear(), Drafter(None, TEMPLATE, write, Checker(check, KIND), 0).section(RISKS, passages, "Patients"), " ".join(asked)][1:]

    def write(system, prompt, schema):
        asked.append(system + prompt)
        return {"statements": [{"block": "risks", "group": "Painex", "text": "Painex can harm your liver.", "cites": ["P9.1", "P10004.1", "P10004.9"]}], "missing": []}

    def check(system, prompt, schema):
        asked.append(system + prompt)
        return judge(system, prompt, schema)
    others = [r.text.replace("{source}", "protocol") for step in ("draft.others", "check.others") for r in KIND.steps[step]]
    _, text = draft(PASSAGES)
    assert len(others) > 4 and not any(o in text for o in others) and "# Passages of another" not in text
    out, text = draft(PASSAGES | LABEL)
    assert all(text.count(o) == 1 for o in others) and text.count("# Passages of another document: Painex label\n\n## WARNINGS\n\n[P10004.1]") == 2
    assert out["statements"][0]["cites"] == ["P9.1", "P10004.1"]


def test_evidence_of_other_documents_is_kept_apart():
    class Finder:
        def __init__(self):
            self.asked = []

        def find(self, doc, questions, progress):
            self.asked.append((doc["id"], list(questions)))
            rows = [{"passage": "P4", "probability": .9, "verdict": "evidence"}, {"passage": "P5", "probability": .4, "verdict": "unsure"}]
            return {"passages": {k: {"heading": doc["id"], "page": 1, "text": "x", "places": []} for k in ("P4", "P5")}, "warnings": [],
                    "questions": {q: {"passages": rows if doc["id"] != "empty" else []} for q in questions}}
        passages = staticmethod(lambda doc: [type("P", (), {"id": n}) for n in (4, 5)])
        fitting = staticmethod(lambda P, rank, room: (P, 0))
    finder, write = Finder(), lambda *a: None
    write.model = None
    maker = Drafter(finder, TEMPLATE, write, Checker(judge, KIND))
    passages, warnings = maker.sources({"id": "protocol"}, {"A": {"id": "a"}, "B": {"id": "empty"}, "C": {"id": "c"}}, RISKS)
    assert {k: p.get("document") for k, p in passages.items()} == {"P4": None, "P5": None, "P10004": "A", "P30004": "C"}        # unsure ones only from the protocol
    assert len(warnings) == 1 and warnings[0].startswith("B: ") and finder.asked[1] == ("a", list(RISKS.other_questions))
    assert set(maker.sources({"id": "protocol"}, {"A": {"id": "a"}}, PURPOSE)[0]) == {"P4"}


def test_notes_and_evidence_name_the_other_document():
    saved = {"statements": [statement(cites=["P9.1", "P10004.1"])], "passages": PASSAGES | LABEL}
    assert named("Not given (P7.1, P10004.1, P9.1, P7.1).", saved) == "Not given (page 4, “Painex label” page 12, pages 6 and 4)."
    assert seen_on({"where": ["P7.1", "P10004.2", "P9.1"]}, saved) == "pages 4 and 6, “Painex label” page 12"
    assert [q.split(",")[0] for q in quotes(saved["statements"][0], saved["passages"])] == ["Protocol p. 6", "Painex label p. 12"]
    found = Checker(judge, KIND).by_code(RISKS, [statement(text="About 30 in 100 people felt sick.", cites=["P10004.2"])], PASSAGES | LABEL)
    assert "The sentences that this statement cites" in found[0]["text"]


def test_the_app_reads_the_chosen_inserts(tmp_path, monkeypatch):
    protocol, one, two = ("%032x" % n for n in (1, 2, 3))
    for i, name in ((protocol, "study.pdf"), (one, "label.pdf"), (two, "label.PDF")):
        (tmp_path / i).mkdir()
        (tmp_path / i / "about.json").write_text(json.dumps({"id": i, "name": name}))
        (tmp_path / i / "parsed.json").write_text(json.dumps({"id": i}))
    given = []

    class Form:
        def draft(self, doc, group, title, progress, others):
            given.append({name: d["id"] for name, d in others.items()})
            return saved()
    monkeypatch.setattr(app_module.App, "form", lambda *a: Form())
    web = TestClient(app_module.build(ROOT / "settings.toml", ROOT / "use_cases", tmp_path, ROOT / "templates"), headers={"X-Section-Finder": "1"})
    at = f"/api/documents/{protocol}/consent/draft"
    job = web.post(at, json={"others": [one, two]}).json()["job"]
    while (now := web.get(f"/api/jobs/{job}").json())["state"] == "running":
        time.sleep(.02)
    assert given == [{"label": one, "label (2)": two}] == [now["result"]["others"]]
    assert all(web.post(at, json={"others": bad}).status_code == 400 for bad in ([protocol], ["%032x" % 9], "label", [1]))
