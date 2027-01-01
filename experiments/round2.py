"""Documents, questions and groups of the second round, shared by its scripts."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from groundeddraft.finding.passages import passages  # noqa: E402

DOCS = ("NCT04973696", "arxiv-2602.23368", "arxiv-2508.10060", "NCT05006703", "NCT05035082")
NEW = DOCS[1:4]
LABELS = json.loads((ROOT / "data/labels.json").read_text())
GROUP_CHARS = 9000      # Strands reads at most 4,096 tokens

# The yes/no question with fixed criteria that Strands and Haiku both get, and round one's Strands wording for comparison.
NEEDED = ("Does passage [{id}] state a fact that a complete answer to this question needs: {q} "
          "Yes only if the answer would miss something without this passage. Sharing the topic is not enough.")
HELPS = "Does passage [{id}] help answer the question: {q}"


def questions(doc):
    return LABELS["questions_paper" if doc.startswith("arxiv") else "questions"]


def passages_of(doc):
    """All passages except the list of references."""
    return [p for p in passages(json.loads((ROOT / "data" / f"{doc}.json").read_text())) if "references" not in p.path[0].lower().split()]


def shown(part):
    return "\n\n".join(f"[{p.id}] {p.heading}\n{p.text}" for p in part)


def groups(doc):
    out, size = [[]], 0
    for p in passages_of(doc):
        length = len(p.heading) + len(p.text) + 10
        if out[-1] and size + length > GROUP_CHARS:
            out.append([])
            size = 0
        out[-1].append(p)
        size += length
    return out


def sections(doc):
    """Passages of the same smallest sub-section together; long ones are cut like groups."""
    out = []
    for p in passages_of(doc):
        if out and out[-1][-1].section_id == p.section_id and sum(len(q.text) for q in out[-1]) + len(p.text) < GROUP_CHARS:
            out[-1].append(p)
        else:
            out.append([p])
    return out


if __name__ == "__main__":
    for d in DOCS:
        print(d, len(passages_of(d)), "passages,", [len(g) for g in groups(d)])
