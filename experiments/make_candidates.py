"""Candidates for the judge: what agent run N picked, plus what scorer run N gave at least 30."""
import sys
from pathlib import Path

from evaluate import DOCS, PASSAGES, TOPICS, at_least, picks

LOW = 30
out = Path(sys.argv[1], "candidates")
out.mkdir(exist_ok=True)
agent, scored = picks("agent"), at_least(LOW)
for d in DOCS:
    for n in range(5):
        chosen = {t: sorted(agent[d, t][n] | scored[d, t][n]) for t in TOPICS}
        lines = ["Candidates per question:"] + [f"- {t}: {ids}" for t, ids in chosen.items()] + ["", "Passages:"]
        for i in sorted(set().union(*chosen.values())):
            p = PASSAGES[d][i]
            lines.append(f"\n[{i}] {p.heading}\n{p.text}")
        (out / f"judge_{d}_{n + 1}.txt").write_text("\n".join(lines))
