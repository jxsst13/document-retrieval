"""Search only: a list of terms in, passages out. No model judges relevance, so the same terms always give the same passages."""
from __future__ import annotations

import math
import re


def matcher(term):
    """Case-insensitive, at the start of a word; spaces and hyphens are the same."""
    words = [re.escape(w) for w in re.split(r"[\s-]+", term.strip()) if w]
    return re.compile(r"\b" + r"[\s-]+".join(words), re.I)


def score(passages, terms):
    """{passage id: score}. A rare term counts more than a common one, and a term in the heading counts double."""
    out = {}
    for term in dict.fromkeys(t.lower().strip() for t in terms if t.strip()):
        pattern = matcher(term)
        hits = {p.id: 1 + bool(pattern.search(p.heading)) for p in passages if pattern.search(p.text) or pattern.search(p.heading)}
        for i, n in hits.items():
            out[i] = out.get(i, 0) + n * math.log((len(passages) + 1) / len(hits))
    return out


def follow(passages, found):
    """Passages of the sections that the found passages point to. One step only, so it always ends."""
    targets = {s for p in passages if p.id in found for s in p.refs}
    return {p.id for p in passages if p.section_id in targets} - set(found)


def step_by_step(passages, terms, enough=12, broad=0.25):
    """One term at a time, most important first. Skips terms that match too much; stops once enough is found."""
    found = []
    for term in terms:
        hits = [i for i in score(passages, [term]) if i not in found]
        if len(hits) > broad * len(passages):
            continue
        found += hits
        if len(found) >= enough:
            break
    return set(found)


def best(scores, count=None, share=None):
    """The `count` best passages, or all with at least `share` of the best score."""
    ranked = sorted(scores, key=lambda i: (-scores[i], i))
    if count:
        return set(ranked[:count])
    return {i for i in ranked if scores[i] >= share * scores[ranked[0]]} if ranked else set()
