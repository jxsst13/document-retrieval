"""Prompts for the second opinion: only the passages Gemini is unsure about (0.1 to 0.5), shown inside their section.

    python experiments/write_second.py OUT_FOLDER
"""
import sys
from pathlib import Path

from evaluate2 import gemini
from round2 import DOCS, passages_of, questions

NEAR = 2        # passages shown before and after, within the same section


def unsure(doc):
    return {t: sorted(i for i, v in s.items() if .1 <= v < .5) for t, s in gemini("whole", "helps", doc).items()}


def prompt(doc):
    ask, P = unsure(doc), passages_of(doc)
    wanted = {i for ids in ask.values() for i in ids}
    show = [p for n, p in enumerate(P) if any(q.id in wanted and q.section_id == p.section_id for q in P[max(0, n - NEAR):n + NEAR + 1])]
    kind = "research paper" if doc.startswith("arxiv") else "clinical study protocol"
    out = [f"These are parts of a {kind}, cut into numbered passages. For each question below, judge each listed passage on its own:",
           "does a complete answer to the question need it? Say yes if the answer would lose something without it. Say no if it only repeats",
           "the topic's words or is only loosely related. The other passages are shown as context only.", ""]
    out += [f"- {t}: {q}\n  passages to judge: {', '.join(map(str, ask[t])) or 'none'}" for t, q in questions(doc).items()]
    out += ["", 'Write only this JSON to the output file, with every listed passage once: {"<question name>": {"<passage number>": true or false, ...}, ...}', "", "# Passages"]
    last = None
    for p in show:
        if p.path != last:
            out.append(f"\n## {p.heading}")
            last = p.path
        out.append(f"\n[{p.id}] {p.text}")
    return "\n".join(out)


if __name__ == "__main__":
    for d in DOCS:
        text = prompt(d)
        Path(sys.argv[1], f"{d}.md").write_text(text)
        print(d, len(text), "characters,", sum(map(len, unsure(d).values())), "judgements")
