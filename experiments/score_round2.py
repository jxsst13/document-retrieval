"""Score every passage with Strands, alone, with its sub-section or with its group of neighbours.

    python experiments/score_round2.py single|section|group DOC [DOC ...]

Same groups and yes/no question as the Haiku helpers get. Resumes where it stopped.
"""
import json
import sys
import time

from round2 import HELPS, NEEDED, NEW, ROOT, groups, passages_of, questions, sections, shown
from groundeddraft.models.decision import Strands


def main(context, docs):
    scorer = Strands()
    for doc in docs:
        out = ROOT / "results/round2" / f"strands_{context}_{doc}.jsonl"
        out.parent.mkdir(exist_ok=True)
        done = {i for line in (out.read_text().splitlines() if out.exists() else []) for i in json.loads(line)["ids"]}
        # round one's wording was already scored for its two documents
        for part in {"single": lambda d: [[p] for p in passages_of(d)], "section": sections, "group": groups}[context](doc):
            if part[0].id in done or context == "section" and len(part) == 1:      # one passage: the same as "single"
                continue
            start = time.time()
            scores = scorer(shown(part), {f"{name}/{t}/{p.id}": wording.format(id=p.id, q=q) for name, wording in (("needed", NEEDED), ("helps", HELPS))[:1 + (context == "single" and doc in NEW)]
                                          for t, q in questions(doc).items() for p in part})
            with out.open("a") as file:
                file.write(json.dumps({"ids": [p.id for p in part], "seconds": round(time.time() - start, 1),
                                       "scores": {k: round(v, 4) for k, v in scores.items()}}) + "\n")


if __name__ == "__main__":
    import torch
    torch.set_num_threads(4)
    main(sys.argv[1], sys.argv[2:])
