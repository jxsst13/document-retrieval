"""Writes rules/README.md: every rule on one page, by step, from the same files and code that the app uses. After a change of a rule:

    uv run python -m docretrieval.drafting.overview
"""
from __future__ import annotations

from pathlib import Path

from .checker import CODE_CHECKS
from .rules import COMMON
from .template import load

ROOT = Path(__file__).resolve().parents[3]


def page(templates, revisions=2):
    out = ["# All rules, by step", "",
           "This page is made from the rule files and the code. Change the files, then run `uv run python -m docretrieval.drafting.overview`.", "",
           "| Where | What it holds |", "|---|---|",
           "| [`common.toml`](common.toml) | rules for every kind of document: style, accuracy, what to check, how to revise |",
           *[f"| [`{k.id}.toml`]({k.id}.toml) | rules for every {k.document}, whichever template it follows |" for k in {t.kind.id: t.kind for t in templates}.values()],
           *[f"| [`{t.id}.toml`](../templates/{t.id}.toml) | {t.name}: headings, fixed wording, questions, and the rules of each section |" for t in templates],
           "| [`checker.py`](../src/docretrieval/drafting/checker.py) | the checks that code does without a model |",
           "| [`settings.toml`](../settings.toml) | which models write and check, and how often a section is revised |", ""]
    for t in templates:
        kind = t.kind

        def rules(step):
            return [f"- {r.text.replace('{document}', kind.document).replace('{source}', kind.source).replace('{grade}', f'{t.reading_grade:g}')} "
                    f"_({'common' if r.origin == COMMON else kind.document})_" for r in kind.steps[step]]
        out += [f"## {t.name}", "", f"### Before drafting: who the {kind.document} is for", "", f"The section finder is asked: {kind.question}", "", *rules("reader"), "",
                "### Before a section is written: which ready-made text fits", "", *rules("choose"), "",
                "### 1. Draft", "", "The writer gets these rules, the rules of the section (below), and the evidence.", "", *rules("draft.role"), *rules("draft"), "",
                "Only when the section also has passages of other documents, such as package inserts:", "", *rules("draft.others"), "",
                "How to fill in the answer, which has fixed fields:", "", *rules("draft.answer_format"), "",
                "### 2. Check", "", "Code checks:", "", *[f"- **{c.__name__}**: {c.__doc__}" for c in CODE_CHECKS], "",
                "Another model request, separate from the writer, judges:", "", *rules("check.role"), "",
                "Each statement:", "", *rules("check.statements"), "", "The rules of the section:", "", *rules("check.rules"), "", "What was left out:", "", *rules("check.omissions"), "",
                "What is said twice:", "", *rules("check.repeats"), "", "Only when the section also has passages of other documents:", "", *rules("check.others"), "",
                "### 3. Revise", "", f"At most {revisions} times by default (`settings.toml`), and only statements with problems. The writer gets the rules of step 1 again, and:", "",
                *rules("revise"), "", "After each revision, step 2 runs again. The version with the fewest problems that must be fixed is kept, and of equals the latest. "
                f"Never must be fixed: {', '.join(kind.minor_problems)}.", "",
                "### 4. Review by a person", "", "Every note that must be fixed has to be dealt with, by an edit or by accepting the text, before a section can be approved. The clean copy needs all sections approved. "
                "\"Check again\" runs step 2 on the person's text and never rewrites it.", "", "### Rules of each section", ""]
        for s in t.sections:
            out += [f"#### {s.heading}", ""] + ([f"What belongs in it: {s.scope}", ""] if s.scope else [])
            if s.questions:
                out += ["The section finder is asked:", "", *[f"- {q}" for q in s.questions.values()], ""]
            if s.other_questions:
                out += ["Other documents, such as package inserts, are asked:", "", *[f"- {q}" for q in s.other_questions.values()], ""]
            if s.from_sections:
                out += [f"Written last, from the passages that these sections cite: {', '.join(t.section(i).label for i in s.from_sections)}.", ""]
            if fixed := [f"- **{b.id}**: {len(b.text.split())} words" + _condition(b) for b in s.blocks if b.text]:
                out += ["The template's own text, put in by code:", "", *fixed, ""]
            if picks := [f"- **{b.id}**: {b.ask} {' / '.join(o.label for o in b.options)}" + (" _(a person decides)_" if b.decided_by == "person" else "") + "".join(f" _(follows the choice {k})_" for k in b.follows) + _condition(b)
                         for b in s.blocks if b.options]:
                out += ["Choices:", "", *picks, ""]
            written = [f"- **{b.id}**{' (optional)' if b.optional else ''}: {b.write}" + (f" Fixed beginning: \"{b.stem} ...\"" if b.stem else "") + _condition(b) for b in s.blocks if b.write]
            if not written:
                continue
            out += ["The writer is told:", "", *written]
            out += ["", "The writer and the checker both get:", "", *[f"- **{r.id}**: {r.check}" + (f" If the {kind.source} does not say, a blank: {r.blank}." if r.blank else "") + (" _(only the checker: a note for the person)_" if r.for_person else "") for r in s.rules], ""]
            if notes := [f"- **{b.id}**: {b.review}" for b in s.blocks if b.review]:
                out += ["Always noted for the person when the part has text:", "", *notes, ""]
    return "\n".join(out).rstrip() + "\n"


def _condition(block):
    return "".join(f" _(only if {k} is {v})_" for k, v in block.only_if.items())


def current():
    return page([load(p) for p in sorted((ROOT / "templates").glob("*.toml"))])


if __name__ == "__main__":
    (ROOT / "rules/README.md").write_text(current(), encoding="utf-8")
    print("rules/README.md is up to date")
