"""What stands in a section, in order: the template's own text, choices between its texts, and what the writer wrote.
The page and the Word file both show this list, so they cannot differ.

    items(section, saved, fields)
    -> {"type": "text", "block", "heading", "style", "paragraphs": [[{"text": ...} or {"field", "label", "value"}, ...], ...]}
       {"type": "choice", "block", "heading", "ask", "options": [{"id", "label"}], "option": id or None, "by", "cites"}
       {"type": "written", "block", "heading", "review", "stem", "write"}          the statements of that block

saved["choices"]    {block: {"option": id or None, "by": "model" or "person", "cites": [...]}}
fields              {field: what the person typed}: names, telephone numbers and other facts of one site, typed once and used everywhere
"""
from __future__ import annotations

import re
from dataclasses import replace

FIELD = re.compile(r"\{(\w+)\}")


def picked(choices):
    return {b: c.get("option") for b, c in (choices or {}).items()}


def active(section, choices, open_counts=False):
    """The blocks that apply under these choices. open_counts: a choice that is still open rules nothing out."""
    chosen, out = picked(choices), []
    for b in section.blocks:
        there = {x.id for x in out}
        if all(k in there and (chosen.get(k) == v or open_counts and chosen.get(k) is None) for k, v in b.only_if.items()):
            out.append(b)
    return out


def swaps(section, choices):
    chosen = picked(choices)
    return [tuple(pair) for b in active(section, choices) for o in b.options if o.id == chosen.get(b.id) for pair in o.swap]


def swapped(text, pairs):
    for old, new in pairs:
        text = text.replace(old, new)
    return text


def heading(section, choices):
    return swapped(section.heading, swaps(section, choices))


def paragraphs(text, labels, fields):
    """Lines of a template's text, cut at its {fields}."""
    out = []
    for line in filter(None, map(str.strip, text.splitlines())):
        parts = FIELD.split(line)
        out.append([{"field": p, "label": labels[p], "value": fields.get(p, "").strip()} if n % 2 else {"text": p} for n, p in enumerate(parts) if p])
    return out


def items(section, saved, labels, fields):
    choices, out = saved.get("choices") or {}, []
    pairs, chosen = swaps(section, choices), picked(choices)
    for b in active(section, choices):
        head, text = swapped(b.heading, pairs), b.text
        if b.options:
            given = choices.get(b.id) or {}
            out.append({"type": "choice", "block": b.id, "heading": head, "ask": b.ask, "options": [{"id": o.id, "label": o.label} for o in b.options],
                        "option": given.get("option"), "by": given.get("by", ""), "cites": given.get("cites", [])})
            head, text = "", next((o.text for o in b.options if o.id == chosen.get(b.id)), "")
        if text:
            out.append({"type": "text", "block": b.id, "heading": head, "style": b.style, "paragraphs": paragraphs(swapped(text, pairs), labels, fields)})
        elif b.write:
            out.append({"type": "written", "block": b.id, "heading": head, "review": b.review, "stem": b.stem, "write": b.write})
    return out


def near(problem, saved):
    """The statement at which a person should read a note on the whole section: one that the note names, or for a missing fact the one that cites
    the closest sentence of the same passage. A list of several things stays at the heading. -> its id, or None for the heading"""
    if problem["statement"]:
        return problem["statement"]
    if problem.get("points"):
        return None
    ids, where = [s["id"] for s in saved["statements"]], problem.get("where", [])
    if named := [i for i in problem.get("among") or where if i in ids]:
        return named[0]
    for key in [problem["sentence"]] if "sentence" in problem else [k for k in where if re.fullmatch(r"P\d+\.\d+", k)]:
        passage, n = key.split(".")
        same = [(abs(int(c.split(".")[1]) - int(n)), ids.index(s["id"])) for s in saved["statements"] for c in s["cites"] if c.split(".")[0] == passage]
        if same:
            return ids[min(same)[1]]
    return None


def blanks(section, saved):
    """What the source does not say and the site must fill in, under the choices as they are now."""
    chosen, rules = picked(saved.get("choices")), {r.id: r for r in section.rules}
    return [m for m in saved["missing"] if m["rule"] in rules and all(chosen.get(k) == v for k, v in rules[m["rule"]].only_if.items())]


def undecided(section, saved):
    """The choices that a person still has to make, or to confirm if a model made them."""
    choices = saved.get("choices") or {}
    return [b.id for b in active(section, choices) if b.options and (not (c := choices.get(b.id) or {}).get("option") or c.get("by") != "person")]


def to_write(section, choices):
    """The section as the writer and the checker see it: only the parts that need writing, and the ready-made text around them."""
    chosen, blocks = picked(choices), active(section, choices, open_counts=True)
    around = [t for b in blocks for t in [b.text, *(o.text for o in b.options if o.id == chosen.get(b.id))] if t]
    return replace(section, blocks=tuple(b for b in blocks if b.write), around=FIELD.sub("[...]", "\n".join(around)).strip())
