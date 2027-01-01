"""Score every passage on every question with Strands Decider 2B (a free open decision model), on CPU.

Writes one JSON line per passage and question set, and skips what is already there, so it can be stopped and resumed.
"""
import json
import sys
import time
from pathlib import Path

import torch
from strands_decider.infer import EngineConfig, SystemOneEngine
from strands_decider.modeling import StrandsDeciderModel
from strands_decider.schema import NoulQuestion

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from groundeddraft.finding.passages import passages  # noqa: E402

MODEL = "StrandsAgents/strands-decider-2B-hobson-v21"
TOPICS = ("purpose", "procedures", "alternatives", "risks")
JOBS = [("NCT04973696", "base"), ("NCT05035082", "broad")]   # also possible, not run: ("NCT05035082", "base"), ("NCT04973696", "more")


def questions(name):
    labels, plans = (json.loads((ROOT / "data" / f).read_text()) for f in ("labels.json", "plans.json"))
    broad = {f"{t}/broad": f"Does this help answer the question: {labels['questions'][t]}" for t in TOPICS}
    if name == "broad":
        return broad
    if name == "base":                                   # one broad question per topic, and the first plan's checks
        return broad | {f"{t}/0/{i}": c for t in TOPICS for i, c in enumerate(plans[t][0]["checks"])}
    return {f"{t}/{n}/{i}": c for t in TOPICS for n in (1, 2) for i, c in enumerate(plans[t][n]["checks"])}


def main():
    torch.set_num_threads(4)
    engine = SystemOneEngine(StrandsDeciderModel.load(MODEL), EngineConfig(device="cpu"))
    for doc_id, name in JOBS:
        out = ROOT / "results/scores" / f"strands_{doc_id}_{name}.jsonl"
        done = {json.loads(line)["id"] for line in out.read_text().splitlines()} if out.exists() else set()
        asked = {k: NoulQuestion(type="noul", instructions=q) for k, q in questions(name).items()}
        with out.open("a") as file:
            for p in passages(json.loads((ROOT / "data" / f"{doc_id}.json").read_text())):
                if p.id in done:
                    continue
                start = time.time()
                with torch.autocast("cpu", dtype=torch.bfloat16):      # 2.5x faster here; scores moved by at most 0.011
                    answers = engine.ask(f"{p.heading}\n\n{p.text}", asked).answers
                row = {"id": p.id, "seconds": round(time.time() - start, 1), "scores": {k: round(a.noul, 4) for k, a in answers.items()}}
                file.write(json.dumps(row) + "\n")
                file.flush()


if __name__ == "__main__":
    main()
