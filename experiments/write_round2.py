"""Write the Haiku helpers' files for round two: python experiments/write_round2.py FOLDER

rate   round one's 0 to 100 rating, whole document       (new documents, 3 runs)
yes    the yes/no question of Strands, whole document    (5 documents, 6 runs)
group  the same question, one helper per group           (4 documents, 3 runs)
agent  round one's agent                                 (new documents, 5 runs)
"""
import json
import re
import sys
from pathlib import Path

from round2 import DOCS, NEEDED, NEW, ROOT, groups, passages, passages_of, questions, shown

base = Path(sys.argv[1])
for folder in ("prompts", "out", "texts"):
    (base / folder).mkdir(parents=True, exist_ok=True)
quoted = lambda title: "\n".join(line[2:] for line in re.search(rf"^## {title}\n(.*?)(?=^## |\Z)", Path(__file__).with_name("prompts.md").read_text(), re.S | re.M)[1].splitlines() if line.startswith(">"))


def write(name, body):
    (base / "prompts" / f"{name}.txt").write_text(body.strip() + "\n")
    names.append(name)


def common(doc, files):
    return f"""Only use the files and commands named here; do not open anything else under /tmp or /home. Do not start other agents.
The text is {'a research paper' if doc.startswith('arxiv') else 'a clinical study protocol'}{files}, cut into numbered passages like [12].
The questions:
""" + "\n".join(f"- {t}: {q}" for t, q in questions(doc).items()) + "\n"


def scoring(doc, files, out, ask):
    return common(doc, files) + f"""
{ask}
Judge each passage on its own, by reading it, not with a keyword script.
Write only JSON to {base}/out/{out}.json, with the passage numbers as keys and every passage under every question:
{json.dumps({t: {"0": 0} for t in questions(doc)})}
Check that the file is valid JSON and that every key is a passage number from the text. Then reply with just "done"."""


YES = ("For every passage and every question, answer this yes/no question and give the probability of yes, from 0 to 100:\n"
       + NEEDED.format(id="N", q="QUESTION"))
RATE = "Give every passage a score from 0 to 100 for each question: how much a complete answer needs it."

names = []
for doc in DOCS:
    ws = base / doc
    ws.mkdir(exist_ok=True)
    (ws / "passages.json").write_text(json.dumps([{"id": p.id, "path": list(p.path), "page": p.page, "text": p.text}
                                                  for p in passages(json.loads((ROOT / "data" / f"{doc}.json").read_text()))]))   # all: the tool looks them up by position
    parts = groups(doc)
    whole = []
    for n in range(0, len(parts), 3):                    # files small enough to read in one go
        whole.append(base / "texts" / f"{doc}_{n // 3 + 1}.txt")
        whole[-1].write_text(shown([p for g in parts[n:n + 3] for p in g]))
    listed = " in " + ", ".join(map(str, whole)) + " (read all of it first)"
    for run in range(1, 7):
        write(f"yes_{doc}_{run}", scoring(doc, listed, f"yes_{doc}_{run}", YES))
    if doc in NEW:
        for run in range(1, 4):
            write(f"rate_{doc}_{run}", scoring(doc, listed, f"rate_{doc}_{run}", RATE))
        for run in range(1, 6):
            out = f"agent_{doc}_{run}"
            write(out, common(doc, "") + "For each question, pick the passages that a complete answer needs. Leave out passages that only repeat the topic's\nwords or are only loosely related.\n\n"
                  + quoted("agent").replace("/tmp/helpers/tool/t.py D RUN", f"/tmp/helpers/tool/t.py {ws} {out}")
                  + f"\n\nWrite only this JSON to {base}/out/{out}.json: {json.dumps({t: ['numbers'] for t in questions(doc)})}\nThen reply with just \"done\".")
    if doc != "NCT05035082":
        for n, part in enumerate(parts, 1):
            text = base / "texts" / f"{doc}_group{n}.txt"
            text.write_text(shown(part))
            for run in range(1, 4):
                write(f"group{n}_{doc}_{run}", scoring(doc, f", of which you get one part in {text}", f"group{n}_{doc}_{run}", YES))
(base / "names.txt").write_text("\n".join(names) + "\n")
print(len(names), "helpers")
