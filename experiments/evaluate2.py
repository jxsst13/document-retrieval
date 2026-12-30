"""Round two: needed, related and irrelevant picks per question, and how repeatable they are.

    python experiments/evaluate2.py [FOLDER with helper outputs, default results/round2/haiku]

For each document and topic: needed = "must" passages (or an exact copy) found, related = "ok" picks, wrong = other picks.
"""
import json
import sys
from itertools import combinations
from pathlib import Path
from statistics import mean

from evaluate import COPIES, WORDS, words
from round2 import DOCS, LABELS, NEW, ROOT, groups, passages_of, questions, sections

HAIKU = Path(sys.argv[1]) if len(sys.argv) > 1 and __name__ == "__main__" else ROOT / "results/round2/haiku"
ROUND1 = ROOT / "results/runs"
IDS = {d: {p.id for p in passages_of(d)} for d in DOCS}
for d in NEW:
    WORDS[d] = {p.id: words(p) for p in passages_of(d)}
    COPIES[d] = {i: {j for j, v in WORDS[d].items() if len(u & v) >= 0.9 * len(u)} | {i} for i, u in WORDS[d].items()}


def load(path):
    return json.loads(path.read_text()) if path.exists() else None


def number(key):
    return int(str(key).strip("[]P "))


def haiku(kind, doc):
    """[{topic: {passage: 0 to 1}}], one per run"""
    if kind == "group":
        out = []
        for run in range(1, 4):
            parts = [load(HAIKU / f"group{n}_{doc}_{run}.json") for n in range(1, len(groups(doc)) + 1)]
            if all(parts):
                out.append({t: {number(i): v / 100 for part in parts for i, v in part[t].items()} for t in questions(doc)})
        return out
    if kind == "rate" and doc not in NEW:
        files = [ROUND1 / f"score_{doc}_{n}.json" for n in range(1, 6)]
    else:
        files = [HAIKU / f"{kind}_{doc}_{n}.json" for n in range(1, 7)]
    return [{t: {number(i): v / 100 for i, v in r[t].items()} for t in questions(doc)} for r in map(load, files) if r]


def agent(doc):
    files = [(HAIKU if doc in NEW else ROUND1) / f"agent_{doc}_{n}.json" for n in range(1, 6)]
    return [{t: {number(i) for i in r[t]} for t in questions(doc)} for r in map(load, files) if r]


def strands(context, wording, doc):
    """{topic: {passage: probability}} or None while it is incomplete"""
    if wording == "helps" and doc not in NEW:            # scored in round one
        rows = [json.loads(line) for p in (ROOT / "results/scores").glob(f"strands_{doc}_*.jsonl") for line in p.read_text().splitlines()]
        out = {t: {r["id"]: r["scores"][f"{t}/broad"] for r in rows if r["id"] in IDS[doc]} for t in questions(doc)} if context == "single" else {}
    else:
        path = ROOT / "results/round2" / f"strands_section_{doc}.jsonl"
        if context == "section" and (not path.exists() or len(path.read_text().splitlines()) < sum(len(s) > 1 for s in sections(doc))):
            return None
        out = {t: {} for t in questions(doc)}
        for c in ("single", context) if context == "section" else (context,):
            path = ROOT / "results/round2" / f"strands_{c}_{doc}.jsonl"
            for line in path.read_text().splitlines() if path.exists() else ():
                for k, v in json.loads(line)["scores"].items():
                    w, t, i = k.split("/")
                    if w == wording:
                        out[t][int(i)] = v
    return out if out and all(set(s) == IDS[doc] for s in out.values()) else None


def gemini(context, wording, doc, run=1):
    """{topic: {passage: probability}} or None while it is incomplete"""
    path = ROOT / "results/round2/gemini" / f"{context}_{doc}_{run}.jsonl"
    if context == "whole" and not path.exists():         # the longest document: one request per topic
        path = path.with_name(f"topic_{doc}_{run}.jsonl")
    out = {t: {} for t in questions(doc)}
    for line in path.read_text().splitlines() if path.exists() else ():
        for k, v in json.loads(line)["scores"].items():
            w, t, i = k.split("/")
            if w == wording:
                out[t][int(i)] = v
    return out if all(set(s) == IDS[doc] for s in out.values()) else None


CONTEXTS = [(c, w) for w in ("needed", "helps") for c in ("whole", "group", "section", "single")]


def ranking(scores, doc, topic):
    """Chance that a needed passage scores above one that is neither needed nor related (ties count half)."""
    must, ok = LABELS["labels"][doc][topic]["must"], LABELS["labels"][doc][topic]["ok"]
    wrong = [i for i in IDS[doc] if i not in must and i not in ok]
    get = lambda i: scores[topic].get(i, 0)
    return mean((get(m) > get(w)) + 0.5 * (get(m) == get(w)) for m in must for w in wrong)


def picks(runs, threshold):
    return [{t: {i for i, v in s.items() if v >= threshold} for t, s in r.items()} for r in runs]


def averages(runs, size):
    """{runs used: averaged scores}"""
    return {g: {t: {i: mean(runs[n][t].get(i, 0) for n in g) for i in set().union(*(runs[n][t] for n in g))} for t in runs[0]}
            for g in combinations(range(len(runs)), size)}


def measure(by_doc):
    """by_doc: {doc: [{topic: set}]} -> averages over topics, then documents"""
    rows = []
    for d, runs in by_doc.items():
        for t in questions(d):
            must, ok = set(LABELS["labels"][d][t]["must"]), set(LABELS["labels"][d][t]["ok"])
            sets = [r[t] for r in runs]
            has = [{m for m in must if s & COPIES[d][m]} for s in sets]
            pairs = list(combinations(sets, 2))
            rows.append((mean(len(h) for h in has) / len(must), len(set.intersection(*has)) / len(must), mean(len(s & must) for s in sets), len(must),
                         mean(len(s & ok) for s in sets), mean(len(s - must - ok) for s in sets),
                         mean(len(a & b) / len(a | b) if a | b else 1 for a, b in pairs) if pairs else None))
    return [None if any(v is None for v in col) else mean(col) for col in zip(*rows)]


def show(name, by_doc):
    if not by_doc or not all(by_doc.values()):
        return
    found, always, needed, of, related, wrong, same = measure(by_doc)
    print(f"{name:44} found {found:4.0%}  every run {always:4.0%}  picks: needed {needed:4.1f} of {of:3.1f}  related {related:4.1f}  irrelevant {wrong:4.1f}"
          f"  same picks {'  - ' if same is None else f'{same:4.0%}'}")


def main():
    grouped = DOCS[:3]                                   # Haiku saw small groups on these only
    print("== does the ranking put needed passages above irrelevant ones? 100% is perfect, 50% is chance")
    table = {}
    for d in DOCS:
        for name, runs in (("Haiku whole, yes/no", haiku("yes", d)), ("Haiku whole, rating", haiku("rate", d)), ("Haiku groups, yes/no", haiku("group", d)),
                           ("Strands groups, yes/no", [strands("group", "needed", d)]), ("Strands sub-section, yes/no", [strands("section", "needed", d)]),
                           ("Strands alone, yes/no", [strands("single", "needed", d)]), ("Strands alone, 'helps'", [strands("single", "helps", d)]),
                           *((f"Gemini {c}, {w}", [gemini(c, w, d)]) for c, w in CONTEXTS)):
            runs = [r for r in runs if r]
            if runs:
                table.setdefault(name, {})[d] = mean(ranking(r, d, t) for r in runs for t in questions(d))
    print(f"{'':30}" + "".join(f"{d[-10:]:>12}" for d in DOCS))
    for name, row in table.items():
        print(f"{name:30}" + "".join(f"{row[d]:12.0%}" if d in row else f"{'-':>12}" for d in DOCS))
    for label, docs in (("all five documents", DOCS), ("the three documents that Haiku also saw in groups", grouped), ("the three new documents", NEW),
                        ("the four documents that Gemini's free tier can read whole", DOCS[:4])):
        print(f"== {label}")
        show("agent", {d: agent(d) for d in docs})
        for kind, name in (("yes", "Haiku whole, yes/no"), ("rate", "Haiku whole, rating"), ("group", "Haiku groups, yes/no")):
            for th in (.3, .4, .5, .6, .7):
                show(f"{name}, {th}", {d: picks(haiku(kind, d), th) for d in docs})
        for model, scores, contexts in (("Strands", strands, (("group", "needed"), ("section", "needed"), ("single", "needed"), ("single", "helps"))),
                                        ("Gemini", gemini, CONTEXTS)):
            for context, wording in contexts:
                if not all(scores(context, wording, d) for d in docs):
                    continue
                for th in (.1, .2, .3, .4, .5, .6, .7, .8, .9):
                    fixed = {d: picks([scores(context, wording, d)], th) for d in docs}
                    show(f"{model} {context}, {wording}, {th}", fixed)
                    show("  + agent", {d: [{t: fixed[d][0][t] | r[t] for t in r} for r in agent(d)] for d in docs})
    print("== Gemini: the same request again, later")
    for c, w in CONTEXTS:
        for run in (2, 3):
            pairs = [(gemini(c, w, d, 1), gemini(c, w, d, run)) for d in DOCS]
            moved = [abs(a[t][i] - b[t][i]) for a, b in pairs if a and b for t in a for i in a[t]]
            if moved:
                print(f"{c}, {w}, run {run} against run 1: {len(moved)} answers, largest difference {max(moved):.4f}")
    one, all_ = ([gemini(c, w, DOCS[1]) for w in ("needed", "helps")] for c in ("topic", "whole"))
    if all(one):
        print(f"one request per topic against one for all, {DOCS[1]}: largest difference "
              f"{max(abs(a[t][i] - b[t][i]) for a, b in zip(one, all_) for t in a for i in a[t]):.4f}")
    print("== Gemini: how much do the picks at 0.5 depend on the layout or the wording? share of picks in common")
    for (c, w), (c2, w2) in combinations(CONTEXTS, 2):
        if (c == c2) != (w == w2):
            both = [(picks([a], .5)[0], picks([b], .5)[0]) for a, b in ((gemini(c, w, d), gemini(c2, w2, d)) for d in DOCS[:4]) if a and b]
            print(f"{c}, {w} and {c2}, {w2}: {mean(len(a[t] & b[t]) / len(a[t] | b[t]) if a[t] | b[t] else 1 for a, b in both for t in a):.0%}")
    print("== averaging Haiku runs; 'same picks' compares only averages that share no run")
    for kind, docs in (("yes", DOCS), ("rate", DOCS), ("group", grouped)):
        for size in (1, 2, 3):
            for th in (.3, .4, .5):
                both, groups_ = {}, {}
                for d in docs:
                    runs = haiku(kind, d)
                    if len(runs) >= size:
                        groups_[d] = {g: picks([s], th)[0] for g, s in averages(runs, size).items()}
                        both[d] = list(groups_[d].values())
                if len(both) < len(docs):
                    continue
                apart = [len(a[t] & b[t]) / len(a[t] | b[t]) if a[t] | b[t] else 1
                         for g in groups_.values() for (x, a), (y, b) in combinations(g.items(), 2) if not set(x) & set(y) for t in a]
                show(f"{kind}, mean of {size}, {th}: apart {f'{mean(apart):.0%}' if apart else '-'}", both)


if __name__ == "__main__":
    main()
