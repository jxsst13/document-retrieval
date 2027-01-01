"""Checks one section of a draft against its source and the rules. It never writes and does not know who wrote the text.

    problems = Checker(ask, kind, reading_grade=8).check(section, statements, missing, passages, group)

ask         an LLM: ask(system, prompt, schema) -> dict
kind        a rules.Kind: what the LLM is told to look for
section     a template.Section
statements  [{"id": "S1", "block": "risks", "group": "Questionnaires", "text": "...", "cites": ["P42.1"]}]
missing     ids of the rules that the text says the source does not answer
passages    {"P42": {"heading", "page", "text", ...}}: the evidence for this section
group       who the document is for
-> [{"statement": "S1" or None, "kind", "by": "code" or "judge", "text"}]

First come the checks that code can decide, listed in CODE_CHECKS. An LLM judges the rest.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..http import ModelError
from .text import grade, numbers, sentence_keys, times

LEFTOVER = re.compile(r"[\[\]{}<>]|_{3,}|\bX{2,}\b|\bTBD\b|\bif applicable\b|\blorem\b", re.I)


def by_document(passages):
    """-> [("", passages of the source), ("YESCARTA label", its passages), ...]. Only passages of other documents carry a name."""
    out = {"": {}}
    for k, p in passages.items():
        out.setdefault(p.get("document", ""), {})[k] = p
    return list(out.items())


def material(passages, source):
    """All passages as the models read them: those of the source, then those of each other document under its name."""
    first, *others = by_document(passages)
    return "\n\n".join([f"# {source.capitalize()} passages\n\n" + shown(first[1]), *(f"# Passages of another document: {name}\n\n" + shown(own) for name, own in others)])


def shown(passages):
    """Passages with a key on every sentence, under their headings."""
    keys, out, last = sentence_keys(passages), [], None
    for k, p in passages.items():
        if p["heading"] != last:
            out.append(f"## {p['heading']}")
            last = p["heading"]
        out.append("\n".join(f"[{s}] {text}" for s, text in keys.items() if s.split(".")[0] == k))
    return "\n\n".join(out)


def problem(statement, kind, text, by="code"):
    return {"statement": statement, "kind": kind, "by": by, "text": text}


def judged(statement, kind, reply, otherwise):
    """A problem that the judge found: a short note on what to do, the evidence, and a list if it concerns several things."""
    points = [str(p) for p in reply.get("points", []) if str(p).strip()]
    return problem(statement, kind, str(reply["problem"]) or otherwise, "judge") | {"detail": str(reply["detail"]), "where": [str(k) for k in reply["where"]], "must_fix": reply["must_fix"] is not False} | ({"points": points} if points else {})


# --- what code can decide ---

@dataclass(frozen=True)
class Draft:
    """What a check may look at."""
    section: object
    statements: list
    keys: dict                  # {"P42.1": sentence}
    headings: dict              # {"P42": heading}
    kind: object
    reading_grade: float
    others: frozenset = frozenset()         # the passages of other documents than the source

    def cites(self, statement):
        return [c for c in statement["cites"] if c in self.keys]


def citation(d):
    """Every statement points to at least one sentence of the source."""
    return [problem(s["id"], "citation", f"This statement does not point to a sentence in the {d.kind.source}.") for s in d.statements if not d.cites(s)]


def leftover(d):
    """No brackets, TBD or other unfilled template text is left."""
    return [problem(s["id"], "leftover", f"Template text or an unfilled field is left over: {left.group()!r}.") for s in d.statements
            if (left := LEFTOVER.search(s["text"]))]


def around(text, n, words=4):
    """The words around a number, so that a reader finds it."""
    parts = text.split()
    at = next((i for i, w in enumerate(parts) if n in numbers(w) or n in {float(x) for x in re.findall(r"\d+", w)}), None)
    if at is None:
        return " ".join(parts[:8]) + " …"
    return ("… " if at > words else "") + " ".join(parts[max(0, at - words):at + words + 1]) + (" …" if at + words + 1 < len(parts) else "")


def number(d):
    """Every number, and every number with a unit of time, stands in the cited sentences or in the headings above them ("Day 1 – Day 14")."""
    out = []
    for s in d.statements:
        if cites := d.cites(s):
            above = {d.headings[c.split(".")[0]] for c in cites}
            source = " ".join([d.keys[c] for c in cites] + [re.sub(r"(^|> )[\d.]+ ", r"\1", h) for h in sorted(above)])    # not the section's own number
            odd = sorted(numbers(s["text"]) - numbers(source))
            wrong = [f"{n:g} {unit}s" for n, unit in sorted(times(s["text"]) - times(source)) if n not in odd]
            if odd or wrong:
                where = [f"“{around(s['text'], n)}”" for n in dict.fromkeys([*odd, *(n for n, unit in times(s["text"]) - times(source))])]
                of = "" if any(c.split(".")[0] in d.others for c in cites) else f"{d.kind.source} "
                out.append(problem(s["id"], "number", f"Confirm {', '.join([f'{n:g}' for n in odd] + wrong)} in {', '.join(where)}. The {of}sentences "
                                                      "that this statement cites do not give it. It may be calculated, or stand elsewhere."))
    return out


def empty(d):
    """Every part that is not optional has text."""
    filled = {s["block"] for s in d.statements}
    return [problem(None, "empty", f"The part {b.id!r} has no text.") for b in d.section.blocks if b.id not in filled and not b.optional]


def wording(d):
    """The template's fixed wording is unchanged."""
    first = {s["block"]: s for s in reversed(d.statements)}
    return [problem(first[b.id]["id"], "fixed wording", f"The template's wording was changed. It must start with: {b.stem}") for b in d.section.blocks
            if b.stem and b.id in first and not first[b.id]["text"].startswith(b.stem)]


def source(d):
    """No statement speaks about the source instead of to the reader ("The protocol does not say ...")."""
    return [problem(s["id"], "source", f"The reader does not know the {d.kind.source}. Say it without mentioning it, or leave it out.") for s in d.statements
            if re.search(rf"\b({re.escape(d.kind.source)}s?|the passages?)\b", s["text"], re.I)]


def fragment(d):
    """Only the first statement of a part continues the template's fixed beginning. The others are sentences of their own."""
    stems, first = {b.id for b in d.section.blocks if b.stem}, {s["block"]: s["id"] for s in reversed(d.statements)}
    return [problem(s["id"], "fragment", "This is not a full sentence. Only the first statement of a part continues the template's fixed beginning.") for s in d.statements
            if s["block"] in stems and first[s["block"]] != s["id"] and re.match(r"[a-z]+\b", s["text"])]


def reading(d):
    """The section is no harder to read than the aim (Flesch-Kincaid grade). If it is, the five hardest statements are named."""
    level = grade(" ".join(s["text"] for s in d.statements))
    if level <= d.reading_grade:
        return []
    hard = sorted(((grade(s["text"]), s["id"]) for s in d.statements), reverse=True)[:5]
    return [problem(i, "reading", f"Reading level: grade {g:g}. The section is at {level:g} and the aim is {d.reading_grade:g}. "
                                  "Use shorter sentences and everyday words, without losing facts.") for g, i in hard if g > d.reading_grade]


CODE_CHECKS = (citation, leftover, number, empty, wording, source, fragment, reading)


class Checker:
    def __init__(self, ask, kind, reading_grade=8.0):
        self.ask, self.kind, self.reading_grade = ask, kind, reading_grade

    def check(self, section, statements, missing, passages, group):
        """The problems, each with `must_fix`: whether a person has to deal with it, or it is only nice to have.
        Sentences that support a statement better than the ones it cites are added to its `cites`: nobody has to deal with that."""
        by_judge = self.by_judge(section, statements, missing, passages, group)
        found = self.by_code(section, statements, passages) + by_judge
        return [p | {"must_fix": p["kind"] not in self.kind.minor_problems and p.get("must_fix", True)} for p in found]

    def by_code(self, section, statements, passages):
        draft = Draft(section, statements, sentence_keys(passages), {k: p["heading"] for k, p in passages.items()}, self.kind, self.reading_grade,
                      frozenset(k for k, p in passages.items() if p.get("document")))
        return [found for check in CODE_CHECKS for found in check(draft)]

    # --- what needs judgement ---

    def by_judge(self, section, statements, missing, passages, group):
        ids, rules = [s["id"] for s in statements], {r.id: r for r in section.rules}
        text = {"type": "string"}
        texts, yes = {"type": "array", "items": text}, {"type": "boolean"}

        def record(names, properties):
            one = {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}
            return {"type": "object", "properties": {n: one for n in names}, "required": list(names), "additionalProperties": False}
        schema = {"type": "object", "properties": {
            "statements": record(ids, {"problem": text, "detail": text, "where": texts, "must_fix": yes, "supported": yes, "also": texts}),
            "rules": record(rules, {"problem": text, "detail": text, "where": texts, "must_fix": yes, "points": texts, "verdict": {"type": "string", "enum": ["met", "not_met", "not_applicable"]},
                                    "statements": {"type": "array", "items": text}}),
            "omissions": {"type": "array", "items": {"type": "object", "properties": {"sentence": text, "problem": text, "detail": text, "where": texts, "must_fix": yes},
                                                     "required": ["sentence", "problem", "detail", "where", "must_fix"], "additionalProperties": False}},
            "repeats": {"type": "array", "items": {"type": "object", "properties": {"statement": text, "same_as": text},
                                                   "required": ["statement", "same_as"], "additionalProperties": False}}},
            "required": ["statements", "rules", "omissions", "repeats"], "additionalProperties": False}
        lines = [f"[{s['id']}] ({s['group'] or s['block']}) {s['text']}  Cites: {', '.join(s['cites']) or 'nothing'}" for s in statements]
        prompt = "\n\n".join([
            f"{self.kind.intro}: {group}", section.shown,
            "# Rules\n" + "\n".join(f"[{r.id}] {r.check}" for r in section.rules),
            f"# Listed as not in the {self.kind.source}\n" + ("\n".join(f"[{m}] {rules[m].blank}" for m in missing if m in rules) or "nothing"),
            "# Draft\n" + "\n".join(lines), material(passages, self.kind.source)])
        reply = self.ask(self.kind.checker(len(by_document(passages)) > 1), prompt, schema)
        try:
            out, keys, cited = [], sentence_keys(passages), {s["id"]: s["cites"] for s in statements}
            if set(reply["statements"]) != set(ids) or set(reply["rules"]) != set(rules):
                raise ModelError("the checker did not judge exactly the statements and rules it was given")
            for s in statements:
                one = reply["statements"][s["id"]]
                if one["supported"] is True and s["cites"]:
                    s["cites"] = list(dict.fromkeys([*s["cites"], *(k for k in one["also"] if k in keys)]))
            for i in ids:
                if reply["statements"][i]["supported"] is not True and cited[i]:        # without a citation, code has said so already
                    out.append(judged(i, "accuracy", reply["statements"][i], "The cited sentences do not support this."))
            for r, one in reply["rules"].items():
                if one["verdict"] == "not_met":
                    named = [i for i in one["statements"] if i in ids]
                    out.append(judged(named[0] if len(named) == 1 else None, "rule", one, rules[r].check) | {"rule": r, "among": named})
                elif one["verdict"] == "not_applicable" and r in missing:
                    out.append(problem(None, "blank", f"This blank does not seem to apply to the study: {rules[r].blank}.", "judge") | {"rule": r})
            told = " ".join(" ".join([p["text"], p["detail"], *p["where"]]) for p in out if p["kind"] == "rule")
            for one in reply["omissions"]:              # a fact that a broken rule already names is not listed a second time
                if one["sentence"] in keys and not re.search(rf"\b{re.escape(one['sentence'])}\b", told):
                    out.append(judged(None, "omission", one, "Add this fact.") | {"sentence": one["sentence"]})
            seen = set()
            for one in reply["repeats"]:                # on the later one of the two, and each pair once
                pair = sorted({i for i in (one["statement"], one["same_as"]) if i in ids}, key=ids.index)
                if len(pair) == 2 and tuple(pair) not in seen:
                    seen.add(tuple(pair))
                    out.append(problem(pair[1], "repeat", f"This statement says much the same as {pair[0]}.", "judge"))
            return out
        except (KeyError, TypeError, AttributeError):
            raise ModelError("the checker's reply does not have the expected form") from None
