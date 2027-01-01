"""Score every passage with Gemini Decision 2, on the same inputs and yes/no questions as Strands and Haiku.

    python experiments/score_gemini.py single|section|group|whole|topic RUN DOC [DOC ...]

"whole" sends the document once and asks about every passage; "topic" does the same with one request per topic, for documents
that are over the free tier's 50,000 tokens a minute otherwise, and asks about at most ASK passages at a time. Resumes where it stopped.
"""
import json
import sys
import time

from round2 import HELPS, NEEDED, ROOT, groups, passages_of, questions, sections, shown
from groundeddraft.models.decision import Gemini

LAYOUT = {"single": lambda d: [[p] for p in passages_of(d)], "section": sections, "group": groups, "whole": lambda d: [passages_of(d)], "topic": lambda d: [passages_of(d)]}


ASK = 100


def main(context, run, docs):
    scorer = Gemini()
    for doc in docs:
        out = ROOT / "results/round2/gemini" / f"{context}_{doc}_{run}.jsonl"
        out.parent.mkdir(exist_ok=True)
        done = {json.loads(line)["part"] for line in (out.read_text().splitlines() if out.exists() else [])}
        topics = [{t: q} for t, q in questions(doc).items()] if context == "topic" else [questions(doc)]
        jobs = [(f"{w}/{n}" + (f"/{next(iter(ask))}" if context == "topic" else ""), part, w, wording, ask) for ask in topics for n, part in enumerate(LAYOUT[context](doc)) for w, wording in (("needed", NEEDED), ("helps", HELPS))]
        for name, part, w, wording, ask in jobs:
            if name in done:
                continue
            start, before, scores = time.time(), scorer.tokens, {}
            step = ASK if context == "topic" else len(part)
            for n in range(0, len(part), step):
                scores |= scorer(shown(part), {f"{w}/{t}/{p.id}": wording.format(id=p.id, q=q) for t, q in ask.items() for p in part[n:n + step]})
            with out.open("a") as file:
                file.write(json.dumps({"part": name, "seconds": round(time.time() - start, 2), "tokens": scorer.tokens - before,
                                       "scores": {k: round(v, 4) for k, v in scores.items()}}) + "\n")
        print(context, run, doc, "tokens so far", scorer.tokens, flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
