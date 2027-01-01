"""A draft in the hands of a person: how the page shows it, what their edits change, and when a section counts as approved."""
from __future__ import annotations

import re

from ..drafting.layout import blanks, heading, items, near, undecided
from ..drafting.text import grade
from ..drafting.word import seen_on
from ..workspace import Bad


def ready(section, plan=None):
    """Approved, and no note from the checker and no choice between texts is still open. plan: the template's section."""
    return section["approved"] and not points(section, plan)


def points(section, plan=None):
    """How many notes and choices a person still has to settle."""
    return sum(1 for p in section["problems"] if p.get("must_fix", True) and not p.get("accepted")) + len(undecided(plan, section) if plan else [])


def standing(draft, template):
    """How far the review of a draft is, for the list of documents."""
    sections = [(s, template.section(s["id"])) for s in draft["sections"]]
    return {"points": sum(points(*s) for s in sections), "approved": sum(ready(*s) for s in sections), "sections": len(sections)}


def shown_draft(draft, template):
    """The draft as the page shows it: with the parts of every section in order."""
    def one(s):
        plan = template.section(s["id"])
        return {k: v for k, v in s.items() if k != "rounds"} | {"heading": heading(plan, s.get("choices")), "label": plan.label or plan.id,
                                                                 "items": items(plan, s, template.fields, draft.get("fields", {})), "undecided": undecided(plan, s), "missing": blanks(plan, s),
                                                                 "grade": grade(" ".join(t["text"] for t in s["statements"])) if s["statements"] else None,
                                                                 "problems": [p | {"near": near(p, s), "pages": seen_on(p, s), "block": empty_part(p)} for p in s["problems"]]}
    return draft | {"fields": draft.get("fields", {}), "sections": [one(s) for s in draft["sections"]]}


def empty_part(problem):
    """The block that a note calls empty, or None. Older drafts name it only in the words of the note."""
    return problem.get("block") or (m[1] if problem["kind"] == "empty" and (m := re.match(r"The part '(\w+)' has no text", problem["text"])) else None)


def edited(section, body, plan=None):
    """Takes over a person's edits: texts, blanks, accepted problems and the approval. added: {block: text} for parts that are empty. Citations and evidence are not theirs to send."""
    texts, answers, added, accepted = body.get("texts", {}), body.get("answers", {}), body.get("added", {}), body.get("accepted", [])
    if not all(isinstance(d, dict) and all(isinstance(t, str) and len(t) <= 5000 for t in d.values()) for d in (texts, answers, added)) or not isinstance(accepted, list) or not isinstance(body.get("choices", {}), dict):
        raise Bad("The edits do not have the expected form.")
    kept = []
    for s in section["statements"]:
        text = " ".join(texts.get(s["id"], s["text"]).split())
        if text != s["text"]:
            s.update(text=text, edited=True)
            section["problems"] = [p for p in section["problems"] if p["statement"] != s["id"]      # also "says much the same as S25"
                                   and not (p["kind"] == "repeat" and s["id"] in re.findall(r"\w+", p["text"]))]
            section["unchecked"] = True
        if text:                                        # an emptied statement is a removed one
            kept.append(s)
    section["statements"] = kept
    for block, text in added.items():
        if not plan or block not in {b.id for b in plan.blocks if b.write}:
            raise Bad("There is no such part.")
        if text.strip() and block not in {s["block"] for s in kept}:            # the same text sent twice is added once
            new = max([int(s["id"][1:]) for s in kept] + [int(n) for p in section["problems"] for n in re.findall(r"\bS(\d+)", p["text"])], default=0) + 1
            kept.append({"id": f"S{new}", "block": block, "group": "", "text": " ".join(text.split()), "cites": [], "edited": True})
            section["problems"] = [p for p in section["problems"] if empty_part(p) != block]
            section["unchecked"] = True
    for m in section["missing"]:
        m["answer"] = answers.get(m["rule"], m["answer"]).strip()
    for p in section["problems"]:
        if [p["statement"], p["text"]] in accepted:
            p["accepted"] = True
    for block, option in body.get("choices", {}).items():
        if not plan or option not in {o.id for b in plan.blocks if b.id == block for o in b.options}:
            raise Bad("There is no such choice.")
        before = section.setdefault("choices", {}).get(block) or {}
        section["choices"][block] = {"option": option, "by": "person", "cites": before.get("cites", []) if option == before.get("option") else []}
    section["approved"] = body.get("approved") is True
    section["approved"] = ready(section, plan)
