"""Reads a template: headings, fixed wording, questions for the section finder, and the rules of each section.

    template = load("templates/nih-lead-site.toml")
    template.kind       # the rules of its kind of document, from rules/
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .layout import FIELD
from .rules import Kind, load_kind


@dataclass(frozen=True)
class Option:
    """One of several ready-made texts."""
    id: str
    label: str                  # how the person sees it
    when: str = ""              # when it applies, for the model. Defaults to the label
    text: str = ""
    swap: tuple = ()            # [["specimens and data", "data"], ...]: other words in the whole section when this one is chosen


@dataclass(frozen=True)
class Block:
    """A part of a section. It has one of: `write` (a model writes it), `text` (the template's own), `options` (one of several texts)."""
    id: str
    write: str = ""
    style: str = "paragraph"
    stem: str = ""              # the template's own words, put in by code
    heading: str = ""
    optional: bool = False
    review: str = ""
    text: str = ""
    ask: str = ""               # the question that the options answer
    options: tuple[Option, ...] = ()
    decided_by: str = "model"   # or "person": the source cannot say it
    follows: dict[str, dict[str, str]] = field(default_factory=dict)         # {"benefit": {"might_not": "yes"}}: decided by that choice of an earlier section
    only_if: dict[str, str] = field(default_factory=dict)       # {"payment": "paid"}: only when that option of an earlier block is chosen


@dataclass(frozen=True)
class Rule:
    id: str
    check: str
    blank: str = ""             # what the site must fill in when the protocol does not say it
    only_if: dict[str, str] = field(default_factory=dict)       # the blank is shown only when that option is chosen
    for_person: bool = False    # the writer never sees it: what the checker finds is a note for the person


@dataclass(frozen=True)
class Section:
    id: str
    heading: str
    questions: dict[str, str]
    blocks: tuple[Block, ...]
    rules: tuple[Rule, ...]
    include_unsure: bool = False
    other_questions: dict[str, str] = field(default_factory=dict)          # what other documents, such as package inserts, are asked
    scope: str = ""             # what belongs here and what belongs in another section
    label: str = ""             # a short name for the page
    from_sections: tuple[str, ...] = ()         # written last, from the passages that these sections cite. Questions then only serve the choices
    around: str = ""            # ready-made text beside the parts to write (see layout.to_write)

    def block(self, block_id):
        return next(b for b in self.blocks if b.id == block_id)

    @property
    def shown(self):
        """The heading and the scope, as the models read them."""
        return f"Section: {self.heading}" + (f"\nWhat belongs in it: {self.scope} Leaving out what belongs elsewhere is not an omission." if self.scope else "") + (
            f"\nReady-made text that already stands in it. Do not repeat it, and what it says is not missing:\n{self.around}" if self.around else "")

    @property
    def blanks(self):
        return {r.id: r.blank for r in self.rules if r.blank}


@dataclass(frozen=True)
class Template:
    id: str
    name: str
    notice: str
    reading_grade: float
    sections: tuple[Section, ...]
    kind: Kind
    cover: tuple[tuple[str, str], ...] = ()         # (label, "title", "group", the id of a field, or "" for a blank)
    fields: dict[str, str] = field(default_factory=dict)        # {id: label}: what each site types once

    def section(self, section_id):
        for s in self.sections:
            if s.id == section_id:
                return s
        raise ValueError(f"the template has no section {section_id!r}")


def _unique(items, what):
    if not items or len({i.id for i in items}) < len(items):
        raise ValueError(f"{what}: needs at least one, each with its own id")
    return tuple(items)


def _block(where, given, fields):
    b = Block(**given | {"options": tuple(Option(**o) for o in given.get("options", ()))})
    if b.style not in ("paragraph", "bullets"):
        raise ValueError(f"{where}, {b.id}: a block's style must be paragraph or bullets")
    if sum(map(bool, (b.write, b.text, b.options))) != 1:
        raise ValueError(f"{where}, {b.id}: a block needs one of write, text and options")
    if b.options:
        _unique(b.options, f"{where}, {b.id}: options")
        if not b.ask or b.decided_by not in ("model", "person"):
            raise ValueError(f"{where}, {b.id}: options need `ask`, and decided_by must be model or person")
    if unknown := {f for t in [b.text, *(o.text for o in b.options)] for f in FIELD.findall(t)} - set(fields):
        raise ValueError(f"{where}, {b.id}: no [[field]] named {', '.join(sorted(unknown))}")
    return b


def _section(s, fields):
    blocks = _unique([_block(s["id"], b, fields) for b in s["block"]], f"{s['id']}: blocks")
    earlier = {}
    for b in blocks:
        if wrong := {k: v for k, v in b.only_if.items() if v not in earlier.get(k, ())}:
            raise ValueError(f"{s['id']}, {b.id}: only_if names no option of an earlier block: {wrong}")
        earlier[b.id] = {o.id for o in b.options}
    if wrong := [r["id"] for r in s.get("rule", []) if any(v not in earlier.get(k, ()) for k, v in r.get("only_if", {}).items())]:
        raise ValueError(f"{s['id']}: only_if of {', '.join(wrong)} names no option of this section")
    rules, written = [Rule(**r) for r in s.get("rule", [])], any(b.write for b in blocks)
    asks = any(b.options and b.decided_by == "model" for b in blocks)
    if (written or asks) and not s.get("question") and not s.get("from_sections"):
        raise ValueError(f"{s['id']}: needs [[section.question]] or from_sections")
    if s.get("other_question") and not s.get("question"):
        raise ValueError(f"{s['id']}: [[section.other_question]] needs [[section.question]] too")
    return Section(s["id"], s["heading"], {q["label"]: q["ask"] for q in s.get("question", [])}, blocks,
                   _unique(rules, f"{s['id']}: rules") if written or rules else (), s.get("include_unsure", False),
                   {q["label"]: q["ask"] for q in s.get("other_question", [])}, s.get("scope", ""),
                   s.get("label", ""), tuple(s.get("from_sections", ())))


def load(path, rules=None) -> Template:
    """rules: the folder with the rules of each kind of document. Without it, the folder `rules` beside the template's folder."""
    path = Path(path)
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    try:
        fields = {f["id"]: f["label"] for f in data.get("field", [])}
        sections = _unique([_section(s, fields) for s in data["section"]], "sections")
        before = {}                                             # {block with options: its options}, of earlier sections
        for s in sections:
            for b in s.blocks:
                for other, pairs in b.follows.items():
                    if set(pairs) != before.get(other) or not set(pairs.values()) <= {o.id for o in b.options}:
                        raise ValueError(f"{s.id}, {b.id}: follows must give an option for each option of a choice in an earlier section")
            before |= {b.id: {o.id for o in b.options} for b in s.blocks if b.options}
        if unknown := {i for s in sections for i in s.from_sections} - {s.id for s in sections if not s.from_sections}:
            raise ValueError(f"from_sections names no section of its own evidence: {unknown}")
        return Template(path.stem, data["name"], data["notice"], data["reading_grade"], sections,
                        load_kind(Path(rules) if rules else path.resolve().parent.parent / "rules", data["kind"]),
                        tuple((c["label"], c.get("value", "")) for c in data.get("cover", [])), fields)
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{path.name} is not a valid template: {error!r}") from None
