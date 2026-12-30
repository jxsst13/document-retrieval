"""Does a threshold chosen on some documents hold on another one? And how much does an "unsure" band catch?

    python experiments/thresholds.py

For each document in turn: take the highest threshold that finds at least TARGET of the needed passages on the other
documents, then use it on this one. Rows are averages over the documents left out.
"""
from statistics import mean

from evaluate2 import CONTEXTS, agent, gemini, haiku, measure, picks, strands
from round2 import DOCS, LABELS, questions

TARGET = 0.98
GRID = [n / 100 for n in range(2, 98, 2)]


def left_out(name, runs, extra=None):
    """runs: {doc: [scores per run]}; extra: {doc: [picks]} to join (the agent)"""
    if not all(runs.values()):
        return
    def chosen(d, th):
        out = picks(runs[d], th)
        return [{t: a[t] | b[t] for t in a} for a in out for b in extra[d]] if extra else out
    rows, used = [], []
    for d in DOCS:
        others = [o for o in DOCS if o != d]
        th = max((x for x in GRID if measure({o: chosen(o, x) for o in others})[0] >= TARGET), default=GRID[0])
        used.append(th)
        rows.append(measure({d: chosen(d, th)}))
    found, always, needed, of, related, wrong = (mean(r[n] for r in rows) for n in range(6))
    print(f"{name:34} thresholds {min(used):.2f} to {max(used):.2f}  found {found:4.0%} (worst document {min(r[0] for r in rows):4.0%})"
          f"  needed {needed:.1f} of {of:.1f}  related {related:4.1f}  irrelevant {wrong:4.1f}")


def bands(name, runs, low, high):
    """Counts per question: accepted, unsure, and needed passages lost below the band."""
    if not all(runs.values()):
        return
    rows = []
    for d in DOCS:
        for t in questions(d):
            must = set(LABELS["labels"][d][t]["must"])
            for r in runs[d]:
                yes, maybe = {i for i, v in r[t].items() if v >= high}, {i for i, v in r[t].items() if low <= v < high}
                rows.append((len(yes), len(yes & must), len(maybe), len(maybe & must), len(must - yes - maybe)))
    a, am, u, um, lost = map(mean, zip(*rows))
    print(f"{name:34} at least {high}: {a:4.1f} passages, {am:.1f} needed | {low} to {high}: {u:4.1f} passages, {um:.1f} needed | below: {lost:.2f} needed lost")


def main():
    configs = {"Haiku whole, yes/no": lambda d: haiku("yes", d), "Haiku whole, rating": lambda d: haiku("rate", d)}
    for model, get, contexts in (("Strands", strands, CONTEXTS), ("Gemini", gemini, CONTEXTS)):
        for c, w in contexts:
            configs[f"{model} {c}, {w}"] = lambda d, get=get, c=c, w=w: [s for s in [get(c, w, d)] if s]
    agents = {d: agent(d) for d in DOCS}
    print(f"== threshold chosen on four documents to find {TARGET:.0%} there, then used on the fifth")
    for name, get in configs.items():
        runs = {d: get(d) for d in DOCS}
        left_out(name, runs)
        if not name.startswith("Haiku"):
            left_out("  + agent", runs, agents)
    print("== accept, unsure, reject")
    for name, get in configs.items():
        for low, high in ((.1, .5), (.05, .7)):
            bands(name, {d: get(d) for d in DOCS}, low, high)


if __name__ == "__main__":
    main()
