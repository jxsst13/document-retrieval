"""Compare combinations of the methods. Run after evaluate.py's inputs exist; Strands rows appear once its scores do."""
from itertools import combinations
from statistics import mean

from evaluate import COPIES, DOCS, LABELS, PASSAGES, TOPICS, at_least, haiku_scores, picks, show, strands, summary, vote

KEYS = [(d, t) for d in DOCS for t in TOPICS]


def union(a, b):
    return {k: [x | y for x, y in zip(a[k], b[k])] for k in KEYS}


def averaged(size, threshold):
    """Every group of `size` scoring runs, averaged. Groups share runs, so overlap uses disjoint groups only (see below)."""
    out = {}
    for d, t in KEYS:
        runs = [haiku_scores(d, t, n) for n in range(5)]
        out[d, t] = {g: {i for i in set().union(*runs) if mean(runs[n].get(i, 0) for n in g) >= threshold} for g in combinations(range(5), size)}
    return out


def fixed(threshold, checks="broad"):
    """Strands gives the same score every time, so its picks are the same in all five runs."""
    return {(d, t): [{i for i, v in strands(d, checks)[t].items() if v >= threshold}] * 5 for d, t in KEYS}


def disjoint_overlap(groups):
    return mean(len(a & b) / len(a | b) if a | b else 1
                for s in groups.values() for (g, a), (h, b) in combinations(s.items(), 2) if not set(g) & set(h))


def transfer(pick_at, thresholds, target=0.95):
    """On one document take the highest threshold that still finds `target`; report the other document."""
    for tune, test in (DOCS, DOCS[::-1]):
        good = [th for th in thresholds if summary(pick_at(th), docs=(tune,))["found"] >= target]
        th = max(good) if good else min(thresholds)
        show(f"    set on {tune[-4:]}{'' if good else ' (target missed)'}: {th}", pick_at(th), docs=(test,))


if __name__ == "__main__":
    print("== effect of the duplicate rule")
    for m in ("toc", "agent", "whole", "judge"):
        show(f"{m}, exact passage", picks(m), exact=True)
        show(f"{m}, copies count", picks(m))
    print("== combinations")
    show("agent + whole", union(picks("agent"), picks("whole")))
    show("agent + toc", union(picks("agent"), picks("toc")))
    for th in (30, 40, 50, 60, 70):
        show(f"score >= {th}", at_least(th))
        show(f"  + agent", union(at_least(th), picks("agent")))
    show("accept >= 70, judge the rest", union(at_least(70), picks("judge")))
    for k in (1, 2, 3):
        show(f"judge, in >= {k} of 5 runs", vote(picks("judge"), k))
    print("== averaging scoring runs (overlap between disjoint groups)")
    for size in (1, 2):
        for th in (30, 40, 50):
            groups = averaged(size, th)
            show(f"mean of {size}, >= {th}: disjoint overlap {disjoint_overlap(groups):.2f}", {k: list(g.values()) for k, g in groups.items()})
    print("== threshold set on one document, tested on the other: Haiku scores")
    transfer(at_least, range(20, 75, 5))
    if all(len(strands(d, "broad")[t]) == len(PASSAGES[d]) for d, t in KEYS):
        print("== the fixed model (Strands, broad question) with the varying methods")
        for th in (.3, .4, .5, .6, .7):
            show(f"Strands >= {th}", fixed(th))
            for m in ("agent", "whole", "judge"):
                show(f"  + {m}", union(fixed(th), picks(m)))
        show("Strands >= 0.6 + Haiku score >= 40", union(fixed(.6), at_least(40)))
        for name, extra in (("Strands", None), ("Strands + agent", "agent"), ("Strands + whole", "whole")):
            print(f"  threshold set on one document, tested on the other: {name}")
            transfer(lambda th: union(fixed(th), picks(extra)) if extra else fixed(th), [n / 20 for n in range(2, 19)])
    for d in DOCS:
        for checks in ("broad", "0/", "1/", "2/"):
            scores = strands(d, checks)
            if not all(len(scores[t]) == len(PASSAGES[d]) for t in TOPICS):
                continue
            print(f"== Strands {d}, {checks}")
            for th in (.3, .5, .6, .7, .8, .9):
                show(f"  >= {th}", {(d, t): [{i for i, v in scores[t].items() if v >= th}] for t in TOPICS}, docs=(d,))
            for th in (.3, .5, .6) if checks == "broad" else ():
                chosen = {(d, t): [{i for i, v in scores[t].items() if v >= th} | a for a in picks("agent")[d, t]] for t in TOPICS}
                show(f"  >= {th}, + agent (5 runs)", chosen, docs=(d,))
            for t in TOPICS:                             # how deep must the ranking go to reach every must passage?
                order = sorted(scores[t], key=lambda i: -scores[t][i])
                must = LABELS[d][t]["must"]
                rank = [min(order.index(c) for c in COPIES[d][m]) + 1 for m in must]
                print(f"    {t}: must passages at ranks {sorted(rank)} of {len(order)}")
