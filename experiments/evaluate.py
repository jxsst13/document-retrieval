"""Compare methods on the labelled passages.

found      share of the "must" passages that a run picked, averaged over topics, documents and runs
right      share of the picked passages that are labelled must or ok
overlap    passages picked by both of two runs / picked by either, averaged over all pairs of runs
always     share of the "must" passages found in every run

Protocols repeat themselves (the summary restates later sections). So a "must" passage also counts as found when a picked
passage contains at least 90% of its words. This rule was added after the first results; exact=True switches it off.
"""
import json
import re
import sys
from itertools import combinations
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from groundeddraft.finding.passages import passages  # noqa: E402

DOCS = ("NCT05035082", "NCT04973696")
TOPICS = ("purpose", "procedures", "alternatives", "risks")
LABELS = json.loads((ROOT / "data/labels.json").read_text())["labels"]
PLANS = json.loads((ROOT / "data/plans.json").read_text())
PASSAGES = {d: passages(json.loads((ROOT / "data" / f"{d}.json").read_text())) for d in DOCS}


def runs(method, doc):
    return [json.loads(p.read_text()) for p in sorted((ROOT / "results/runs").glob(f"{method}_{doc}_?.json"))]


def picks(method):
    """{(doc, topic): [set of passages, one per run]}"""
    return {(d, t): [set(map(int, r[t])) for r in runs(method, d)] for d in DOCS for t in TOPICS}


def haiku_scores(doc, topic, n):
    return {int(k): v for k, v in runs("score", doc)[n][topic].items()}


def at_least(threshold):
    return {(d, t): [{i for i, s in haiku_scores(d, t, n).items() if s >= threshold} for n in range(5)] for d in DOCS for t in TOPICS}


def text_search(n_plan):
    def hits(doc, topic):
        pattern = re.compile("|".join(map(re.escape, PLANS[topic][n_plan]["words"])), re.I)
        return {p.id for p in PASSAGES[doc] if pattern.search(p.text)}
    return {(d, t): hits(d, t) for d in DOCS for t in TOPICS}


def strands(doc, checks):
    """{topic: {passage: highest probability over the chosen checks}}"""
    rows = {}
    for path in (ROOT / "results/scores").glob(f"strands_{doc}_*.jsonl"):
        for line in path.read_text().splitlines():
            row = json.loads(line)
            rows.setdefault(row["id"], {}).update(row["scores"])
    return {t: {i: max(v for k, v in s.items() if k.startswith(f"{t}/{checks}"))
                for i, s in rows.items() if any(k.startswith(f"{t}/{checks}") for k in s)} for t in TOPICS}


def words(p):
    return set(re.findall(r"\w+", p.text.lower()))


WORDS = {d: {p.id: words(p) for p in PASSAGES[d]} for d in DOCS}
COPIES = {d: {i: {j for j, v in w.items() if len(u & v) >= 0.9 * len(u)} | {i} for i, u in w.items()} for d, w in WORDS.items()}


def summary(result, docs=DOCS, topics=TOPICS, exact=False):
    found, right, overlap, always, size = [], [], [], [], []
    for d in docs:
        for t in topics:
            sets, must, ok = result[d, t], set(LABELS[d][t]["must"]), set(LABELS[d][t]["ok"])
            has = [{m for m in must if s & ({m} if exact else COPIES[d][m])} for s in sets]
            found += [len(h) / len(must) for h in has]
            right += [len(s & (must | ok)) / len(s) for s in sets if s]
            overlap += [len(a & b) / len(a | b) if a | b else 1 for a, b in combinations(sets, 2)]
            always.append(len(set.intersection(*has)) / len(must))
            size += [len(s) for s in sets]
    return {"found": mean(found), "right": mean(right), "overlap": mean(overlap) if overlap else None, "always": mean(always), "picked": mean(size)}


def vote(result, needed):
    return {k: [{i for s in sets for i in s if sum(i in o for o in sets) >= needed}] for k, sets in result.items()}


def show(name, result, **kw):
    s = summary(result, **kw)
    print(f"{name:46}" + "  ".join(f"{k} {'  -  ' if v is None else f'{v:5.2f}'}" for k, v in s.items()))


if __name__ == "__main__":
    for m in ("toc", "agent", "whole"):
        show(m, picks(m))
    for th in (20, 30, 40, 50, 60, 70):
        show(f"haiku score >= {th}", at_least(th))
    show("text search (3 word lists)", {k: [text_search(n)[k] for n in range(3)] for k in text_search(0)})
    for m in ("agent", "whole"):
        for d in DOCS:
            show(f"  {m} {d}", picks(m), docs=(d,))
        for t in TOPICS:
            show(f"  {m} {t}", picks(m), topics=(t,))
        for k in (1, 2, 3, 4):
            show(f"  {m}, in >= {k} of 5 runs", vote(picks(m), k))
