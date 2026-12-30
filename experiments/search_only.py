"""The agent as a text search engine: Haiku only writes the terms, code does the rest.

    python experiments/search_only.py
"""
import json
from itertools import combinations
from statistics import mean

from evaluate2 import agent, gemini, measure, picks, ranking, show
from round2 import DOCS, ROOT, passages_of, questions
from docretrieval.search import best, follow, score, step_by_step

P = {d: passages_of(d) for d in DOCS}


def lists(kind):
    """[{doc: {topic: [terms]}}], one per run"""
    out = []
    for n in range(1, 6):
        r = json.loads((ROOT / "results/terms" / f"{kind}_{n}.json").read_text())
        out.append({d: {t: (r[d] if kind == "contents" else r["paper" if d.startswith("arxiv") else "protocol"])[t] for t in questions(d)} for d in DOCS})
    return out


def run(pick, term_lists):
    return {d: [{t: pick(d, t, r[d][t]) for t in questions(d)} for r in term_lists] for d in DOCS}


def main():
    sure = {d: picks([gemini("whole", "helps", d)], .5)[0] for d in DOCS}
    show("agent, as tested before", {d: agent(d) for d in DOCS})
    show("Gemini, as tested before", {d: [sure[d]] for d in DOCS})
    for kind, name in (("question", "terms from the question only"), ("contents", "terms from the question and the contents")):
        L = lists(kind)
        same = mean(len(a & b) / len(a | b) for x, y in combinations(L, 2) for d in DOCS for t in questions(d)
                    for a, b in [({w.lower() for w in x[d][t]}, {w.lower() for w in y[d][t]})])
        print(f"== {name}: two runs share {same:.0%} of their terms; "
              f"ranking {mean(ranking({t: score(P[d], r[d][t]) for t in questions(d)}, d, t) for r in L for d in DOCS for t in questions(d)):.0%}")
        hits = lambda d, t, w: set(score(P[d], w))
        show("every match", run(hits, L))
        show("every match + referenced sections", run(lambda d, t, w: hits(d, t, w) | follow(P[d], hits(d, t, w)), L))
        for enough in (12, 25):
            show(f"step by step until {enough}", run(lambda d, t, w: step_by_step(P[d], w, enough), L))
            show("  + referenced sections", run(lambda d, t, w: (s := step_by_step(P[d], w, enough)) | follow(P[d], s), L))
        for count in (5, 10, 15, 25, 40):
            show(f"best {count}", run(lambda d, t, w: best(score(P[d], w), count), L))
            if count == 15:
                show("  + referenced sections", run(lambda d, t, w: (s := best(score(P[d], w), count)) | follow(P[d], s), L))
        for share in (.2, .3, .5):
            show(f"at least {share:.0%} of the best score", run(lambda d, t, w: best(score(P[d], w), share=share), L))
        show("every match, Gemini decides", run(lambda d, t, w: hits(d, t, w) & sure[d][t], L))
        show("Gemini + best 5", run(lambda d, t, w: best(score(P[d], w), 5) | sure[d][t], L))
        # two independent halves of the runs: do merged lists agree more?
        for size in (1, 2):
            groups, apart = list(combinations(range(5), size)), []
            merged = {g: {d: {t: [w for n in g for w in L[n][d][t]] for t in questions(d)} for d in DOCS} for g in groups}
            for a, b in combinations(groups, 2):
                if not set(a) & set(b):
                    for d in DOCS:
                        for t in questions(d):
                            x, y = (best(score(P[d], merged[g][d][t]), 15) for g in (a, b))
                            apart.append(len(x & y) / len(x | y))
            print(f"best 15 from {size} list(s): two independent tries share {mean(apart):.0%}")
        for size in (1, 2):
            pairs = [(a, b) for a, b in combinations(combinations(range(5), size), 2) if not set(a) & set(b)]
            words = lambda g, d, t: [w for n in g for w in L[n][d][t]]
            print(f"every match from {size} list(s): two independent tries share "
                  f"{mean(len(x & y) / len(x | y) if x | y else 1 for a, b in pairs for d in DOCS for t in questions(d) for x, y in [(hits(d, t, words(a, d, t)), hits(d, t, words(b, d, t)))]):.0%}")
        merged = [{d: {t: [w for r in L for w in r[d][t]] for t in questions(d)} for d in DOCS}]
        show("every match, all five lists merged", run(hits, merged))
        show("  + Gemini decides", run(lambda d, t, w: hits(d, t, w) & sure[d][t], merged))
        vote = [{d: {t: [w for w in dict.fromkeys(v.lower() for r in L for v in r[d][t]) if sum(w in [v.lower() for v in r[d][t]] for r in L) >= 3]
                     for t in questions(d)} for d in DOCS}]
        show("best 15, terms that 3 of 5 lists share", run(lambda d, t, w: best(score(P[d], w), 15), vote))


if __name__ == "__main__":
    main()
