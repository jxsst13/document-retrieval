"""Second opinion on Gemini's unsure passages (0.1 to 0.5): Haiku, Sonnet, or the original agent.

    python experiments/second_opinion.py
"""
import json
from itertools import combinations
from statistics import mean

from evaluate2 import agent, gemini, picks, show
from round2 import DOCS, LABELS, ROOT, questions
from write_second import unsure

ASK = {d: unsure(d) for d in DOCS}
SURE = {d: picks([gemini("whole", "helps", d)], .5)[0] for d in DOCS}


def runs(model, doc):
    """[{topic: {passage: said yes}}]; stops if a listed passage is missing, unknown or not true/false"""
    out = []
    for n in range(1, 6):
        path = ROOT / "results/second" / f"{model}_{doc}_{n}.json"
        if path.exists():
            r = json.loads(path.read_text())
            r = {t: {int(str(i).strip("[]P ")): v for i, v in (r.get(t) or {}).items()} for t in questions(doc)}
            for t in r:
                if set(r[t]) != set(ASK[doc][t]) or not all(isinstance(v, bool) for v in r[t].values()):
                    raise SystemExit(f"{path.name}, {t}: missing {set(ASK[doc][t]) - set(r[t])}, unknown {set(r[t]) - set(ASK[doc][t])}")
            out.append(r)
    return out


def main():
    joined = lambda added: {d: [{t: SURE[d][t] | {i for i, v in r[t].items() if v} for t in questions(d)} for r in added[d]] for d in DOCS}
    vote = lambda rs, need: [{t: {i: sum(r[t][i] for r in rs) >= need for i in rs[0][t]} for t in rs[0]}]
    show("Gemini evidence only", {d: [SURE[d]] for d in DOCS})
    show("+ all unsure", joined({d: [{t: dict.fromkeys(ASK[d][t], True) for t in questions(d)}] for d in DOCS}))
    old = {d: [{t: {i: i in r[t] for i in ASK[d][t]} for t in questions(d)} for r in agent(d)] for d in DOCS}
    for name, data in (("Haiku agent, unsure only", old), *((m, {d: runs(m, d) for d in DOCS}) for m in ("haiku", "sonnet"))):
        if not all(data.values()):
            continue
        show(f"+ {name}, one run", joined(data))
        if min(map(len, data.values())) == 5:
            show("    majority of 3 (every trio)", joined({d: [vote(c, 2)[0] for c in combinations(data[d], 3)] for d in DOCS}))
            show("    majority of 5", joined({d: vote(data[d], 3) for d in DOCS}))
            show("    yes in any of 5", joined({d: vote(data[d], 1) for d in DOCS}))
        flat = [(d, t, i) for d in DOCS for t in questions(d) for i in ASK[d][t]]
        votes = {k: [r[k[1]][k[2]] for r in data[k[0]]] for k in flat}
        agree = mean(a == b for v in votes.values() for a, b in combinations(v, 2))
        kind = lambda k: "needed" if k[2] in LABELS["labels"][k[0]][k[1]]["must"] else "related" if k[2] in LABELS["labels"][k[0]][k[1]]["ok"] else "irrelevant"
        yes = {w: [mean(votes[k]) for k in flat if kind(k) == w] for w in ("needed", "related", "irrelevant")}
        print(f"    two runs agree on {agree:.0%} of single passages, all runs on {mean(len(set(v)) == 1 for v in votes.values()):.0%}; said yes to "
              + ", ".join(f"{mean(v):.0%} of {len(v)} {w}" for w, v in yes.items()))


if __name__ == "__main__":
    main()
