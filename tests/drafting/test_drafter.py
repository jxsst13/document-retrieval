"""The steps in order, with stand-ins for the models: the loop's limit, choices, and sections that wait for others."""
import threading
import time
from dataclasses import replace

import pytest

from groundeddraft.drafting.checker import Checker
from groundeddraft.drafting.drafter import Drafter, with_stem
from groundeddraft.finding.finder import Finder
from groundeddraft.models.http import ModelError
from groundeddraft.settings import ModelSettings, load
from helpers import DECISION, DOC, KIND, LLM, PASSAGES, PURPOSE, RISKS, ROOT, TEMPLATE, Scorer, Writer, judge, kinds, writer


def test_both_models_read_what_belongs_in_a_section():
    asked = []
    Checker(lambda system, prompt, schema: asked.append(prompt) or judge(system, prompt, schema), KIND).by_judge(PURPOSE, [], [], PASSAGES, "patients")
    writer = lambda system, prompt, schema: asked.append(prompt) or {"statements": [], "missing": []}
    writer.model = None
    Drafter(None, TEMPLATE, writer, Checker(judge, KIND), 0).section(PURPOSE, PASSAGES, "patients")
    assert len(asked) == 2 and all(PURPOSE.scope in prompt for prompt in asked)
    assert RISKS.shown == f"Section: {RISKS.heading}"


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


def test_the_template_words_come_first_and_only_once():
    assert with_stem("If you decide to join, you will be asked to", "If you decide to join, you will answer questions.") == "If you decide to join, you will be asked to answer questions."
    assert with_stem("We ask you to", "We ask you to come.") == with_stem("We ask you to", "we ask you to we ask you to come.") == with_stem("We ask you to", "Come.") == "We ask you to come."
    assert with_stem("We ask you because you", "because you are 18.") == with_stem("We ask you because you", "are 18.") == "We ask you because you are 18."


def test_the_models_come_from_the_settings_and_replies_are_saved(tmp_path):
    settings = load(ROOT / "settings.toml")
    made = Drafter.from_settings(settings, TEMPLATE, cache=tmp_path, writer="sonnet", checker="gemini-flash")
    assert (made.write.model.name, made.checker.ask.model.name, made.revisions) == ("sonnet", "gemini-flash", settings.drafting.revisions)
    with pytest.raises(ValueError, match="nobody"):
        Drafter.from_settings(settings, TEMPLATE, writer="nobody")
    asked = []
    made.write.llm = lambda *a: asked.append(a) or {"a": 1}
    assert made.write("s", "p", {}) == made.write("s", "p", {}) == {"a": 1} and len(asked) == 1 and made.write.requests == 2


def test_evidence_is_in_document_order_and_says_what_did_not_fit():
    finder = Finder(DECISION, LLM, scorer=Scorer(), writer=writer)          # P3 and P10 are evidence, P11 stays unsure
    write = lambda *a: None
    write.model = None
    made = Drafter(finder, TEMPLATE, write, None)
    assert [list(made.evidence(DOC, {"a": "Risks?"}, unsure)[0]) for unsure in (False, True)] == [["P3", "P10"], ["P3", "P10", "P11"]]
    write.model = ModelSettings("small", "anthropic", "m", 1000)
    made.finder.settings = replace(finder.settings, chars_per_token=.1)
    kept, warnings = made.evidence(DOC, {"a": "Risks?"}, True)
    assert list(kept) == ["P3"] and "2 passages" in warnings[0]


def test_replies_without_the_expected_form_stop_the_step():
    class NoPassages:
        passages = staticmethod(lambda doc: [])
    for call in (lambda d: d.choices(TEMPLATE.section("payment"), PASSAGES, "patients"), lambda d: d.section(RISKS, PASSAGES, "patients"), lambda d: d.about({})):
        made = Drafter(NoPassages(), TEMPLATE, lambda *a: {}, Checker(judge, KIND))
        made.evidence = lambda *a: (PASSAGES, [])
        with pytest.raises(ModelError, match="expected form"):
            call(made)


def test_a_section_without_evidence_is_not_checked_again():
    nobody = Drafter(None, TEMPLATE, None, None)
    assert nobody.check({"id": "risks", "passages": {}, "statements": [], "missing": []}, "patients") == []
    assert nobody.check({"id": "choice", "passages": PASSAGES, "statements": [], "missing": []}, "patients") == []


def test_only_the_chosen_sections_are_drafted():
    made = Drafter(None, TEMPLATE, Writer(True), Checker(judge, KIND))
    made.evidence = lambda *a: (PASSAGES, ["a warning"])
    draft = made.draft({}, "patients", ["risks"], "A study")
    assert [(s["id"], s["warnings"]) for s in draft["sections"]] == [("risks", ["a warning"])]
