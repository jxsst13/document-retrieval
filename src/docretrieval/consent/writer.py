"""Study protocol -> draft consent form, section by section, in a fixed number of steps.

    form = ConsentForm.from_settings(settings, template, cache="cache")
    draft = form.draft(doc)         # a dict that can be saved as JSON

The form is for the study's patients. Other groups, such as staff who are interviewed, are left out.

1. The section finder gets the evidence for the section's questions.
2. The writer LLM drafts statements, each with the keys of the protocol sentences behind it.
3. The checker lists problems. The writer changes only the statements with problems, and everything is checked again: `revisions` times at most.
4. The latest round with the fewest serious problems is kept, and what is still wrong stays listed for the person.
"""
from __future__ import annotations

import re

from ..finder import DOCUMENT_IS_DATA, Cache, Finder, _built, _identity, key
from ..http import ModelError
from .checker import MINOR, Checker, shown
from .text import sentence_keys

GROUPS = "Which groups of people take part in this study?"
ABOUT = ("You read passages of a study protocol. Give the full study title exactly as written, without a label such as 'Title:', or an empty "
         "text if it is not there. Then describe the patients, or the healthy volunteers if there are no patients: the people who get the "
         "treatment, program or tests under study. All arms of a trial belong together. Leave out staff and others who are only interviewed or "
         "surveyed. `name`: one to three words, such as Patients. `who`: one plain sentence that says who they are, without the protocol's own "
         "labels such as Aim 2. `cites`: the keys of the sentences that show it. " + DOCUMENT_IS_DATA)
WRITE = ("You write one section of a consent form for a research study. The reader is a possible participant without medical training who will "
         "decide about joining from this text.\n"
         "- Use only what the protocol passages say about the reader's own group of participants. Leave out everything about other groups.\n"
         "- Speak to the reader as 'you' and call the researchers 'we' or 'the study team'.\n"
         "- Aim for school grade {grade}: short sentences, one idea each, everyday words. Explain a needed technical word in the same sentence. "
         "Write out abbreviations or leave them out.\n"
         "- Keep numbers, times, doses, conditions and how likely something is exact. Never make a risk sound smaller or a benefit surer than "
         "the protocol does. Accuracy comes before simplicity.\n"
         "- One statement holds one to three sentences on one point. For each, give the keys of the sentences that support all of it, such as P12.3.\n"
         "- If a part has a fixed beginning, write only what comes after it, so that both read as one sentence.\n"
         "- `group` is a short sub-heading for statements that belong together. Leave it empty in parts that do not ask for one.\n"
         "- `missing`: ids from the list of possible blanks whose answer the passages do not give. Do not write statements about those, and do "
         "not guess. Leave out ids that do not apply to this study, such as samples when none are taken.\n" + DOCUMENT_IS_DATA)
REVISE = ("\n\nA checker has found problems in an earlier version of the section. Under `replace`, give the new statements for every statement "
          "listed as having a problem: usually one, more if it should be split, none if it should go. If you disagree with a problem, return the "
          "statement as it was. Under `add`, give new statements for facts that are missing. The other statements stay as they are, so do not "
          "say the same thing again. Give the complete `missing` list again.")


class Asker:
    """One LLM with the replies saved, so that the same draft comes out again."""

    def __init__(self, model, cache, llm=None):
        self.model, self.cache, self.llm, self.requests = model, cache, llm, 0

    def __call__(self, system, prompt, schema):
        self.requests += 1
        return self.cache.get(["llm", _identity(self.model), system, prompt, schema],
                              lambda: (self.llm or _built(self.model, "llm"))(system, prompt, schema))


def _object(properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


TEXT = {"type": "string"}
TEXTS = {"type": "array", "items": TEXT}
STATEMENT = {"group": TEXT, "text": TEXT, "cites": TEXTS}


def with_stem(stem, text):
    if not stem or text.startswith(stem):
        return text
    text, words = re.sub(r"^(\.\.\.|…)\s*", "", text.strip()), stem.lower().split()
    for _ in (1, 2):                    # models like to repeat the beginning, or most of it
        own = text.split()
        same = next((n for n, (a, b) in enumerate(zip(words, own)) if a != b.lower()), min(len(words), len(own)))
        if same >= 4 and same < len(own):
            text = " ".join(own[same:])
    if re.match(r"[A-Z][a-z]+\b", text):
        text = text[0].lower() + text[1:]
    return f"{stem} {text}"


class ConsentForm:
    def __init__(self, finder, template, write, checker, revisions=2):
        self.finder, self.template, self.write, self.checker, self.revisions = finder, template, write, checker, revisions

    @classmethod
    def from_settings(cls, settings, template, cache=None, finder=None, writer=None, checker=None):
        """writer, checker: names of LLM blocks, to use others than settings.toml says. Without any, the finder's LLM does both."""
        own, finder = settings.consent, finder or Finder.from_settings(settings, cache=cache)

        def ask(name):
            if name and name not in settings.llm:
                raise ValueError(f"no model block named {name!r}")
            return Asker(settings.llm[name] if name else finder.llm or settings.llm[settings.use_llm], Cache(cache))
        return cls(finder, template, ask(writer or own.writer),
                   Checker(ask(checker or own.checker), own.reading_grade or template.reading_grade), own.revisions)

    # --- the protocol ---

    def evidence(self, doc, questions, unsure, progress=lambda text: None):
        """-> ({"P12": passage}, warnings): what the finder brings for any of these questions, in document order."""
        found = self.finder.find(doc, questions, progress)
        rank = {}
        for result in found["questions"].values():
            for r in result["passages"]:
                if r["verdict"] == "evidence" or unsure and r["verdict"] == "unsure":
                    rank[r["passage"]] = max(rank.get(r["passage"], 0), r["probability"])
        P, dropped = self.finder.fitting([p for p in self.finder.passages(doc) if key(p) in rank], rank,
                                         self.write.model.max_input_tokens * 0.8 if self.write.model else 80_000)
        warnings = list(found["warnings"])
        if dropped:
            warnings.append(f"{dropped} passages with the lowest probabilities did not fit the LLM's size limit and were not read")
        return {key(p): found["passages"][key(p)] for p in P}, warnings

    def about(self, doc, progress=lambda text: None):
        """The title, only if it stands in the protocol word for word, and who the patients are."""
        passages, _ = self.evidence(doc, {"groups": GROUPS}, True, progress)
        first = {key(p): {"heading": p.heading, "page": p.page, "text": p.text, "places": p.places} for p in self.finder.passages(doc)[:3]}
        passages = first | passages
        progress("LLM: reading who the patients are")
        reply = self.write(ABOUT, "# Passages\n\n" + shown(passages), _object({"title": TEXT, "name": TEXT, "who": TEXT, "cites": TEXTS}))
        flat, keys = (lambda t: " ".join(t.split())), sentence_keys(passages)
        try:
            title, group = flat(reply["title"]), f"{flat(reply['name'])}: {flat(reply['who'])}"
            known = any(c in keys for c in reply["cites"])
        except (KeyError, TypeError, AttributeError):
            raise ModelError("the description of the patients does not have the expected form") from None
        return {"title": title if title in flat(" ".join(p["text"] for p in passages.values())) else "", "group": group if known else ""}

    # --- writing ---

    def draft(self, doc, group="", sections=None, title="", progress=lambda text: None):
        """group, title: a person's own words. What is empty is read from the protocol."""
        if not group.strip() or not title.strip():
            about = self.about(doc, progress)
            group, title = group.strip() or about["group"], title.strip() or about["title"]
        if not group:
            raise ValueError("The protocol does not clearly say who the patients are. Please describe them, then draft again.")
        chosen = [self.template.section(i) for i in sections] if sections else self.template.sections
        out = []
        for n, section in enumerate(chosen, 1):
            say = lambda text: progress(f"Section {n} of {len(chosen)}, {section.id}. {text}")
            passages, warnings = self.evidence(doc, section.questions, section.include_unsure, say)
            out.append(self.section(section, passages, group, say) | {"warnings": warnings})
        return {"template": self.template.id, "title": title, "group": group, "reading_grade": self.checker.reading_grade, "sections": out}

    def section(self, section, passages, group, progress=lambda text: None):
        """One draft and at most `revisions` rewrites. -> the best round, with its problems and the history."""
        rounds = []
        for turn in range(self.revisions + 1):
            progress("Writing" if not turn else f"Revising, {turn} of at most {self.revisions}")
            statements, missing = self._write(section, passages, group, rounds[-1] if rounds else None)
            progress(f"Checking{f' revision {turn}' if turn else ''}")
            rounds.append({"statements": statements, "missing": missing,
                           "problems": self.checker.check(section, statements, missing, passages, group)})
            if not rounds[-1]["problems"]:
                break
        # The latest of the rounds with the fewest serious problems: it has also answered what the checker overlooked in earlier rounds.
        best = min(reversed(rounds), key=lambda r: sum(p["kind"] not in MINOR for p in r["problems"]))
        return {"id": section.id, "statements": best["statements"], "missing": [{"rule": m, "answer": ""} for m in best["missing"]],
                "problems": best["problems"], "passages": passages, "rounds": rounds, "kept": rounds.index(best), "approved": False}

    def _write(self, section, passages, group, last):
        blocks = {b.id: b for b in section.blocks}
        parts = [f"[{b.id}] {'Optional. ' if b.optional else ''}{b.write}" + (f"\nFixed beginning: {b.stem} ..." if b.stem else "") for b in section.blocks]
        prompt = [f"The form is for this group of participants: {group}", f"Section: {section.heading}", "# Parts to write\n" + "\n".join(parts),
                  "# The section must pass these checks\n" + "\n".join(f"- {r.check}" for r in section.rules),
                  "# Possible blanks\n" + ("\n".join(f"[{k}] {v}" for k, v in section.blanks.items()) or "none")]
        full = _object({"block": {"type": "string", "enum": list(blocks)}, **STATEMENT})
        system = WRITE.replace("{grade}", f"{self.checker.reading_grade:g}")
        if last:
            ids = [s["id"] for s in last["statements"]]
            named = {i for p in last["problems"] for i in [p["statement"], *p.get("among", [])]}
            wrong = [i for i in ids if i in named]
            prompt += ["# Earlier version\n" + "\n".join(f"[{s['id']}] {s['block']}{' / ' + s['group'] if s['group'] else ''}: {s['text']}  Cites: {', '.join(s['cites'])}"
                                                         for s in last["statements"]),
                       "# Problems\n" + "\n".join(f"- {p['statement'] or 'Whole section'}: {p['text']}" + (f" See {p['sentence']}." if "sentence" in p else "")
                                                  for p in last["problems"])]
            schema = {"replace": _object({i: {"type": "array", "items": _object(STATEMENT)} for i in wrong})} if wrong else {}
            schema = _object({**schema, "add": {"type": "array", "items": full}, "missing": TEXTS})
            system += REVISE
        else:
            schema = _object({"statements": {"type": "array", "items": full}, "missing": TEXTS})
        reply = self.write(system, "\n\n".join([*prompt, "# Protocol passages\n\n" + shown(passages)]), schema)
        try:
            if last:
                count = max([int(i[1:]) for r in [last] for i in (s["id"] for s in r["statements"])], default=0)
                kept = []
                for s in last["statements"]:
                    if s["id"] not in wrong:
                        kept.append(s)
                        continue
                    for n, new in enumerate(reply["replace"][s["id"]]):
                        kept.append({**new, "block": s["block"], "id": s["id"] if not n else None})
                kept += [{**new, "id": None} for new in reply["add"]]
            else:
                count, kept = 0, [{**new, "id": None} for new in reply["statements"]]
            return self._tidy(kept, blocks, sentence_keys(passages), count), [m for m in section.blanks if m in reply["missing"]]
        except (KeyError, TypeError, AttributeError):
            raise ModelError("the writer's reply does not have the expected form") from None

    @staticmethod
    def _tidy(statements, blocks, keys, count):
        """Ids for new statements, valid citations only, the template's wording in front, and the order of the template."""
        out = []
        for b in blocks.values():
            own = [s for s in statements if s["block"] == b.id and s["text"].strip()]
            order = list(dict.fromkeys(s["group"].strip() for s in own))          # an added statement joins its sub-heading
            for n, s in enumerate(sorted(own, key=lambda s: order.index(s["group"].strip()))):
                if s["id"] is None:
                    count += 1
                text = s["text"].strip()
                out.append({"id": s["id"] or f"S{count}", "block": b.id, "group": s["group"].strip() if b.style == "bullets" else "",
                            "text": text if n else with_stem(b.stem, text), "cites": list(dict.fromkeys(c for c in s["cites"] if c in keys))})
        return out

    # --- after a person's edits ---

    def check(self, saved, group):
        """The problems of a saved section as it reads now. Nothing is rewritten."""
        section = self.template.section(saved["id"])
        return self.checker.check(section, saved["statements"], [m["rule"] for m in saved["missing"] if not m["answer"].strip()], saved["passages"], group)
