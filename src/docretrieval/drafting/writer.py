"""Source document -> draft, section by section, in a fixed number of steps. The rules for each step are in rules/ and templates/, not here.

    drafter = Drafter.from_settings(settings, template, cache="cache")
    draft = drafter.draft(doc)         # a dict that can be saved as JSON
    draft = drafter.draft(doc, others={"YESCARTA label": label})        # other documents to read next to the source, such as package inserts

0. Reader. Who the document is for, read from the source. For a consent form: the study's patients.
   Evidence. For each section, the section finder answers the template's questions. Sections with questions for other documents also read those.
   Choices. Where the template has several ready-made texts, the writer LLM picks one, or leaves the choice to the person (layout.py).
1. Draft. The writer LLM gives statements, each with the keys of the source sentences behind it.
2. Check. The checker lists problems (checker.py).
3. Revise. The writer changes only the statements with problems, and everything is checked again: `revisions` times at most.
   The latest round with the fewest problems that must be fixed is kept, and what is still wrong stays listed for the person.
Sections that do not build on each other are written at the same time.
4. Review. A person edits, accepts or deletes. `check` runs step 2 again on the text as it reads then.
"""
from __future__ import annotations

import re
import threading
from concurrent.futures import ThreadPoolExecutor

from ..finder import Cache, Finder, _built, _identity, key
from ..http import ModelError
from .checker import Checker, by_document, material, shown
from .layout import active, to_write
from .text import sentence_keys

OTHER = 10_000          # the passages of the n-th other document get the numbers from n * OTHER: P10001 is its first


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
    own = text.split()                  # or only its last words: "... because you" + "because you are"
    for n in range(min(len(words), len(own) - 1), 0, -1):
        if [w.lower() for w in own[:n]] == words[-n:]:
            text = " ".join(own[n:])
            break
    if re.match(r"[A-Z][a-z]+\b", text):
        text = text[0].lower() + text[1:]
    return f"{stem} {text}"


class Drafter:
    def __init__(self, finder, template, write, checker, revisions=2, at_once=6):
        self.finder, self.template, self.write, self.checker, self.revisions, self.at_once = finder, template, write, checker, revisions, at_once

    @classmethod
    def from_settings(cls, settings, template, cache=None, finder=None, writer=None, checker=None):
        """writer, checker: names of LLM blocks, to use others than settings.toml says. Without any, the finder's LLM does both."""
        own, finder = settings.drafting, finder or Finder.from_settings(settings, cache=cache)

        def ask(name):
            if name and name not in settings.llm:
                raise ValueError(f"no model block named {name!r}")
            return Asker(settings.llm[name] if name else finder.llm or settings.llm[settings.use_llm], Cache(cache))
        return cls(finder, template, ask(writer or own.writer),
                   Checker(ask(checker or own.checker), template.kind, own.reading_grade or template.reading_grade), own.revisions, own.at_once)

    # --- the source ---

    def evidence(self, doc, questions, unsure, progress=lambda text: None, share=1):
        """-> ({"P12": passage}, warnings): what the finder brings for any of these questions, in document order. share: the part of the LLM's size limit they may fill."""
        found = self.finder.find(doc, questions, progress)
        rank = {}
        for result in found["questions"].values():
            for r in result["passages"]:
                if r["verdict"] == "evidence" or unsure and r["verdict"] == "unsure":
                    rank[r["passage"]] = max(rank.get(r["passage"], 0), r["probability"])
        P, dropped = self.finder.fitting([p for p in self.finder.passages(doc) if key(p) in rank], rank,
                                         share * (self.write.model.max_input_tokens * 0.8 if self.write.model else 80_000))
        warnings = list(found["warnings"])
        if dropped:
            warnings.append(f"{dropped} passages with the lowest probabilities did not fit the LLM's size limit and were not read")
        return {key(p): found["passages"][key(p)] for p in P}, warnings

    def sources(self, doc, others, section, progress=lambda text: None):
        """The evidence of one section: from the source, and from the other documents if the template has questions for them."""
        if not section.questions:
            return {}, []
        others = others if section.other_questions else {}
        passages, warnings = self.evidence(doc, section.questions, section.include_unsure, progress, 0.5 if others else 1)
        for n, (name, other) in enumerate(others.items(), 1):           # unsure ones only from the source: these documents are long and general
            own, more = self.evidence(other, section.other_questions, False, lambda text: progress(f"{name}. {text}"), 0.5 / len(others))
            passages |= {f"P{n * OTHER + int(k[1:])}": p | {"document": name} for k, p in own.items()}
            warnings += [f"{name}: {w}" for w in more]
            if not own:
                warnings.append(f"{name}: no passage was found in it for this section, so nothing of it was used here")
        return passages, warnings

    def about(self, doc, progress=lambda text: None):
        """The title, only if it stands in the source word for word, and who the document is for."""
        passages, _ = self.evidence(doc, {"groups": self.template.kind.question}, True, progress)
        first = {key(p): {"heading": p.heading, "page": p.page, "text": p.text, "places": p.places} for p in self.finder.passages(doc)[:3]}
        passages = first | passages
        progress(f"LLM: reading who the {self.template.kind.document} is for")
        reply = self.write(self.template.kind.reader(), "# Passages\n\n" + shown(passages), _object({"title": TEXT, "name": TEXT, "who": TEXT, "cites": TEXTS}))
        flat, keys = (lambda t: " ".join(t.split())), sentence_keys(passages)
        try:
            title, group = flat(reply["title"]), f"{flat(reply['name'])}: {flat(reply['who'])}"
            known = any(c in keys for c in reply["cites"])
        except (KeyError, TypeError, AttributeError):
            raise ModelError("the description of the reader does not have the expected form") from None
        return {"title": title if title in flat(" ".join(p["text"] for p in passages.values())) else "", "group": group if known else ""}

    # --- writing ---

    def draft(self, doc, group="", sections=None, title="", progress=lambda text: None, others=None):
        """group, title: a person's own words. What is empty is read from the source. others: {name: parsed document}, read next to the source."""
        if not group.strip() or not title.strip():
            about = self.about(doc, progress)
            group, title = group.strip() or about["group"], title.strip() or about["title"]
        if not group:
            raise ValueError(f"The {self.template.kind.source} does not clearly say who the {self.template.kind.document} is for.")
        chosen = [s for s in self.template.sections if not sections or s.id in sections]
        found = {}
        for n, section in enumerate(chosen, 1):             # one after the other, so that a question two sections share is asked once
            say = lambda text: progress(f"Finding passages for section {n} of {len(chosen)}, {section.label or section.id}. {text}")
            found[section.id] = self.sources(doc, others or {}, section, say)
        done, counted = {}, threading.Lock()

        def write(section):
            (passages, warnings), only_choices = found[section.id], {}
            if section.from_sections:
                only_choices = passages
                passages = self._cited([done[i] for i in section.from_sections if i in done])
            settled = self._settled(section, list(done.values()))
            for given, source in settled.values():
                passages = source | passages
            out = self.section(section, passages, group, settled={b: given for b, (given, _) in settled.items()}, only_choices=only_choices) | {"warnings": warnings}
            with counted:
                done[section.id] = out
                progress(f"Writing and checking, {len(done)} of {len(chosen)} sections done")

        progress(f"Writing and checking, 0 of {len(chosen)} sections done")
        needs = {s.id: {t.id for t in chosen if t is not s and (t.id in s.from_sections or any(x.id in b.follows for b in s.blocks for x in t.blocks))} for s in chosen}
        waiting = list(chosen)
        while waiting:                                      # a section that builds on others waits for them
            wave = [s for s in waiting if needs[s.id] <= set(done)] or waiting
            waiting = [s for s in waiting if s not in wave]
            with ThreadPoolExecutor(self.at_once) as pool:
                running = [pool.submit(write, s) for s in wave]
                try:
                    for one in running:
                        one.result()
                except Exception:
                    pool.shutdown(wait=False, cancel_futures=True)
                    raise
        return {"template": self.template.id, "title": title, "group": group, "reading_grade": self.checker.reading_grade, "fields": {}, "others": list(others or {}),
                "sections": [done[s.id] for s in chosen]}

    @staticmethod
    def _cited(sections):
        """The passages that finished sections cite, in document order."""
        found = {c.split(".")[0]: s["passages"][c.split(".")[0]] for s in sections for x in s["statements"] for c in x["cites"]}
        return dict(sorted(found.items(), key=lambda i: int(i[0][1:])))

    @staticmethod
    def _settled(section, earlier):
        """{block: (choice, the passages behind it)} for the choices that follow one of an earlier section."""
        out = {}
        for b in section.blocks:
            for other, pairs in b.follows.items():
                for s in earlier:
                    if given := s.get("choices", {}).get(other):
                        out[b.id] = (given | {"option": pairs.get(given["option"])}, {k: s["passages"][k] for c in given["cites"] for k in [c.split(".")[0]]})
        return out

    def choices(self, section, passages, group):
        """{block: {"option", "by", "cites"}}. Without a sentence that shows it, a choice stays open for the person."""
        asked = [b for b in section.blocks if b.options and b.decided_by == "model" and not b.follows] if passages else []
        out = {b.id: {"option": None, "by": "", "cites": []} for b in section.blocks if b.options}
        if asked:
            text = "\n\n".join(f"[{b.id}] {b.ask}\n" + "\n".join(f"- {o.id}: {o.when or o.label}" for o in b.options) for b in asked)
            reply = self.write(self.template.kind.chooser(), "\n\n".join([
                f"{self.template.kind.intro}: {group}", f"Section: {section.heading}", "# Choices\n" + text, material(passages, self.template.kind.source)]),
                _object({b.id: _object({"cites": TEXTS, "option": {"type": "string", "enum": [*(o.id for o in b.options), "unclear"]}}) for b in asked}))
            keys = sentence_keys(passages)
            try:
                for b in asked:
                    cites = [c for c in dict.fromkeys(reply[b.id]["cites"]) if c in keys]
                    if cites and reply[b.id]["option"] in {o.id for o in b.options}:
                        out[b.id] = {"option": reply[b.id]["option"], "by": "model", "cites": cites}
            except (KeyError, TypeError, AttributeError):
                raise ModelError("the reply on the choices does not have the expected form") from None
        return out

    def section(self, section, passages, group, progress=lambda text: None, settled=None, only_choices=()):
        """settled: choices that an earlier section has decided. only_choices: passages read for the choices, not for the text. One draft and at most `revisions` rewrites. -> the best round, with its problems and the history."""
        if any(b.options for b in section.blocks):
            progress("Choosing between the template's texts")
        both = passages | dict(only_choices)
        choices, whole = self.choices(section, both, group) | (settled or {}), section
        shown_for = {c.split(".")[0] for one in choices.values() for c in one["cites"]}
        passages = {k: both[k] for k in sorted(both, key=lambda k: int(k[1:])) if k in passages or k in shown_for}
        section, rounds = to_write(section, choices), []
        if not section.blocks or not passages:          # nothing to write, or nothing to write it from: then every fact is a blank for the site
            problems = self.checker.by_code(section, [], passages) if section.blocks and not section.blanks else []
            return {"id": section.id, "statements": [], "missing": [{"rule": m, "answer": ""} for m in section.blanks] if section.blocks else [], "problems": problems,
                    "passages": passages, "choices": choices, "rounds": [], "kept": 0, "approved": not (section.blocks or choices or any(b.text and "{" in b.text for b in active(whole, choices)))}
        for_person = {r.id for r in section.rules if r.for_person}
        to_fix = lambda problems: [p for p in problems if p.get("rule") not in for_person]
        for turn in range(self.revisions + 1):
            progress("Writing" if not turn else f"Revising, {turn} of at most {self.revisions}")
            statements, missing = self._write(section, passages, group, rounds[-1] | {"problems": to_fix(rounds[-1]["problems"])} if rounds else None)
            progress(f"Checking{f' revision {turn}' if turn else ''}")
            rounds.append({"statements": statements, "missing": missing,
                           "problems": self.checker.check(section, statements, missing, passages, group)})
            if not to_fix(rounds[-1]["problems"]):
                break
        # The latest of the rounds with the fewest problems that must be fixed: it has also answered what the checker overlooked in earlier rounds.
        best = min(reversed(rounds), key=lambda r: sum(p["must_fix"] for p in to_fix(r["problems"])))
        return {"id": section.id, "statements": best["statements"], "missing": [{"rule": m, "answer": ""} for m in best["missing"]],
                "problems": best["problems"], "passages": passages, "choices": choices, "rounds": rounds, "kept": rounds.index(best), "approved": False}

    def _write(self, section, passages, group, last):
        blocks = {b.id: b for b in section.blocks}
        parts = [f"[{b.id}] {'Optional. ' if b.optional else ''}{b.write}" + (f"\nFixed beginning: {b.stem} ..." if b.stem else "") for b in section.blocks]
        prompt = [f"{self.template.kind.intro}: {group}", section.shown, "# Parts to write\n" + "\n".join(parts),
                  "# The section must pass these checks\n" + "\n".join(f"- {r.check}" for r in section.rules if not r.for_person),
                  "# Possible blanks\n" + ("\n".join(f"[{k}] {v}" for k, v in section.blanks.items()) or "none")]
        full = _object({"block": {"type": "string", "enum": list(blocks)}, **STATEMENT})
        if last:
            ids = [s["id"] for s in last["statements"]]
            named = {i for p in last["problems"] for i in [p["statement"], *p.get("among", [])]}
            wrong = [i for i in ids if i in named]
            prompt += ["# Earlier version\n" + "\n".join(f"[{s['id']}] {s['block']}{' / ' + s['group'] if s['group'] else ''}: {s['text']}  Cites: {', '.join(s['cites'])}"
                                                         for s in last["statements"]),
                       "# Problems\n" + "\n".join(f"- {p['statement'] or 'Whole section'}: {' '.join([p['text'], *p.get('points', []), p.get('detail', '')]).strip()}" + (f" ({', '.join(p['where'])})" if p.get('where') else "") + (f" See {p['sentence']}." if "sentence" in p else "")
                                                  for p in last["problems"])]
            schema = {"replace": _object({i: {"type": "array", "items": _object(STATEMENT)} for i in wrong})} if wrong else {}
            schema = _object({**schema, "add": {"type": "array", "items": full}, "missing": TEXTS})
        else:
            schema = _object({"statements": {"type": "array", "items": full}, "missing": TEXTS})
        rules = self.template.kind
        system = (rules.reviser if last else rules.writer)(self.checker.reading_grade, len(by_document(passages)) > 1)
        reply = self.write(system, "\n\n".join([*prompt, material(passages, rules.source)]), schema)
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
        """The problems of a saved section as it reads now. No text is rewritten, but `saved` may get better citations."""
        section = to_write(self.template.section(saved["id"]), saved.get("choices"))
        if not section.blocks or not saved["passages"]:
            return []
        return self.checker.check(section, saved["statements"], [m["rule"] for m in saved["missing"] if not m["answer"].strip()], saved["passages"], group)
