"""What if the model reads only 32,000 tokens, like Microsoft's? Gemini, held to that limit, in two layouts.

    python experiments/small_window.py run each|all LIMIT      # one question per request, or all questions together
    python experiments/small_window.py show
"""
import json
import sys

from evaluate2 import gemini, measure, picks, ranking, show
from round2 import DOCS, HELPS, ROOT, passages_of, questions, shown
from groundeddraft.finding.packing import pack
from groundeddraft.models.decision import Gemini

CHARS = 4       # characters per token, a little under what we measured
OUT = ROOT / "results/window"


def run(layout, limit):
    scorer = Gemini()
    OUT.mkdir(exist_ok=True)
    for doc in DOCS:
        asks = [{t: q} for t, q in questions(doc).items()] if layout == "each" else [questions(doc)]
        path = OUT / f"{layout}_{limit}_{doc}.json"
        out = json.loads(path.read_text()) if path.exists() else {}
        for ask in asks:
            if set(ask) <= set(out):
                continue
            size = lambda p: (len(p.heading) + len(p.text) + 10 + sum(len(HELPS) + len(q) for q in ask.values())) / CHARS
            parts = pack(passages_of(doc), size, limit)
            new = {t: {} for t in ask}
            for part in parts:
                for k, v in scorer(shown(part), {f"{t}/{p.id}": HELPS.format(id=p.id, q=q) for t, q in ask.items() for p in part}).items():
                    t, i = k.split("/")
                    new[t][i] = v
            out |= new
            path.write_text(json.dumps(out))
            print(layout, doc, list(ask), [len(p) for p in parts], scorer.tokens, flush=True)


def load(name, doc):
    path = OUT / f"{name}_{doc}.json"
    return {t: {int(i): v for i, v in s.items()} for t, s in json.loads(path.read_text()).items()} if path.exists() else None


def main():
    names = sorted({p.name.split("_")[0] + "_" + p.name.split("_")[1] for p in OUT.glob("*.json")})
    for name, get in (("whole document", lambda d: gemini("whole", "helps", d)), ("groups of 9,000 characters", lambda d: gemini("group", "helps", d)),
                      *((n, lambda d, n=n: load(n, d)) for n in names)):
        data = {d: get(d) for d in DOCS}
        if not all(data.values()):
            continue
        for th in (.4, .5, .6):
            show(f"{name}, {th}", {d: picks([data[d]], th) for d in DOCS})
        for d in DOCS:
            print(f"    {d}: found {measure({d: picks([data[d]], .5)})[0]:.0%}, irrelevant {measure({d: picks([data[d]], .5)})[5]:.1f}")


if __name__ == "__main__":
    run(sys.argv[2], int(sys.argv[3])) if sys.argv[1] == "run" else main()
