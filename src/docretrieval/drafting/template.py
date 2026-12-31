"""Reads a template: headings, fixed wording, questions for the section finder, and the rules of each section.

    template = load("templates/nih-lead-site.toml")
    template.kind       # the rules of its kind of document, from rules/
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from .rules import Kind, load_kind


@dataclass(frozen=True)
class Block:
    id: str
    write: str
    style: str = "paragraph"
    stem: str = ""              # the template's own words, put in by code
    heading: str = ""
    optional: bool = False
    review: str = ""


@dataclass(frozen=True)
class Rule:
    id: str
    check: str
    blank: str = ""             # what the site must fill in when the protocol does not say it


@dataclass(frozen=True)
class Section:
    id: str
    heading: str
    questions: dict[str, str]
    blocks: tuple[Block, ...]
    rules: tuple[Rule, ...]
    include_unsure: bool = False
    scope: str = ""             # what belongs here and what belongs in another section

    def block(self, block_id):
        return next(b for b in self.blocks if b.id == block_id)

    @property
    def shown(self):
        """The heading and the scope, as the models read them."""
        return f"Section: {self.heading}" + (f"\nWhat belongs in it: {self.scope} Leaving out what belongs elsewhere is not an omission." if self.scope else "")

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
    cover: tuple[tuple[str, str], ...] = ()         # (label, "title", "group" or "" for a blank)

    def section(self, section_id):
        for s in self.sections:
            if s.id == section_id:
                return s
        raise ValueError(f"the template has no section {section_id!r}")


def _unique(items, what):
    if not items or len({i.id for i in items}) < len(items):
        raise ValueError(f"{what}: needs at least one, each with its own id")
    return tuple(items)


def load(path, rules=None) -> Template:
    """rules: the folder with the rules of each kind of document. Without it, the folder `rules` beside the template's folder."""
    path = Path(path)
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    try:
        sections = []
        for s in data["section"]:
            blocks = _unique([Block(**b) for b in s["block"]], f"{s['id']}: blocks")
            if any(b.style not in ("paragraph", "bullets") for b in blocks):
                raise ValueError(f"{s['id']}: a block's style must be paragraph or bullets")
            sections.append(Section(s["id"], s["heading"], {q["label"]: q["ask"] for q in s["question"]}, blocks,
                                    _unique([Rule(**r) for r in s["rule"]], f"{s['id']}: rules"), s.get("include_unsure", False), s.get("scope", "")))
        return Template(path.stem, data["name"], data["notice"], data["reading_grade"], _unique(sections, "sections"),
                        load_kind(Path(rules) if rules else path.resolve().parent.parent / "rules", data["kind"]),
                        tuple((c["label"], c.get("value", "")) for c in data.get("cover", [])))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{path.name} is not a valid template: {error!r}") from None
