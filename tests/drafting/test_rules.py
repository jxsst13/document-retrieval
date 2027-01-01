"""The rule files and the prompts made of them."""
import pytest
import tomllib

from groundeddraft.drafting import template as templates
from groundeddraft.drafting.checker import Checker
from groundeddraft.drafting.drafter import Drafter
from groundeddraft.drafting.rules import load_kind
from groundeddraft.drafting.word import document
from helpers import KIND, PASSAGES, ROOT, judge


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


def test_a_missing_or_empty_rules_file_is_named(tmp_path):
    with pytest.raises(ValueError, match="no rules file .*poem.toml"):
        load_kind(ROOT / "rules", "poem")
    common, own = ((ROOT / f"rules/{n}.toml").read_text() for n in ("common", "consent-form"))
    (tmp_path / "common.toml").write_text(common)
    for changed, told in ((own.replace("[reader]", "[reders]"), "no rules for reader"), (own.replace("unapproved =", "unaproved ="), "lack 'unapproved'"),
                          (own + '\n[revise]\nminor_problems = "reading"\n', "must be a list")):
        (tmp_path / "consent-form.toml").write_text(changed)
        with pytest.raises(ValueError, match=told):
            load_kind(tmp_path, "consent-form")
