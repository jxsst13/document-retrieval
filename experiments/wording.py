"""Does the wording of a question matter? The use case's draft questions against the experiments' questions, same 30,000-token window.

    python experiments/wording.py run | show
"""
import json
import sys
import tomllib

from evaluate2 import measure, picks, show
from round2 import DOCS, ROOT, passages_of
from groundeddraft.finding.finder import Finder
from groundeddraft.settings import load as settings
from small_window import load

DRAFT = {"purpose": "What is the purpose of this study, and why are people asked to take part?",
         "procedures": "What will happen to participants, which visits, tests and treatments are there, which are experimental, and how long does it take?",
         "alternatives": "What other treatments or choices do people have if they do not take part?",
         "risks": "What are the risks, side effects and discomforts of taking part?"}
PROTOCOLS = [d for d in DOCS if d.startswith("NCT")]
OUT = ROOT / "results/window"


def run():
    finder = Finder.from_settings(settings(ROOT / "settings.toml"), decision="gemini-small-window", llm="none", cache="/tmp/w/wording")
    for d in PROTOCOLS:
        scores, _ = finder.scores(passages_of(d), DRAFT, lambda a, b: print(d, a, b, flush=True))
        (OUT / f"draft_wording_{d}.json").write_text(json.dumps(scores))


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run()
    else:
        both = {"tested wording": {d: load("each_32000", d) for d in PROTOCOLS}, "draft wording": {d: load("draft_wording", d) for d in PROTOCOLS}}
        for name, data in both.items():
            for th in (.1, .3, .5):
                show(f"{name}, {th}", {d: picks([data[d]], th) for d in PROTOCOLS})
        for d in PROTOCOLS:
            for t in DRAFT:
                print(d, t, *(sum(v >= .5 for v in data[d][t].values()) for data in both.values()))
