"""Compares decision models, LLMs, size limits and thresholds on documents whose needed passages are known.

    uv run experiments/compare.py gemini+sonnet microsoft+sonnet microsoft+haiku
    uv run experiments/compare.py microsoft@30000+sonnet microsoft@12000+sonnet       # sizes: at most so many tokens per request
    uv run experiments/compare.py microsoft:0.3+none microsoft:0.5+none               # evidence from this probability, without an LLM
    uv run experiments/compare.py gemini+sonnet --runs 3 --documents NCT04973696      # repeat it, on one document only
    uv run experiments/compare.py --passages my-protocol.pdf                          # numbered passages, to write your own test

The names are those in settings.toml. Replies are kept in results/compare/cache, so a comparison that stops can go on, and a new
threshold costs nothing. Each run has its own cache, so that "same picks" compares real repeats.

Your own test: a file in data/tests like those there. `document` is a PDF, a Word file or Document Parser's JSON. `needed` lists the
passages that a complete answer cannot do without. Leave it empty if the document has no answer: then only the extra picks count. `related` those that are on topic, and every other pick counts as irrelevant.
"""
import argparse
import json
import re
import sys
import time
from dataclasses import replace
from itertools import combinations
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from groundeddraft.finding.finder import Finder  # noqa: E402
from groundeddraft.models.http import ModelError  # noqa: E402
from groundeddraft.settings import load  # noqa: E402

SPEC = re.compile(r"(?P<decision>[\w.-]+)(@(?P<decision_tokens>\d+))?(:(?P<evidence>[\d.]+))?\+(?P<llm>[\w.-]+)(@(?P<llm_tokens>\d+))?")


def document(path):
    if path.suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8"))
    from document_parser import parse
    return parse(path).to_dict()


def finder(settings, spec, cache):
    m = SPEC.fullmatch(spec)
    if not m:
        raise SystemExit(f"{spec!r} is not DECISION[@TOKENS][:EVIDENCE_FROM]+LLM[@TOKENS], for example microsoft@30000:0.5+sonnet")
    number = lambda name: int(m[name]) if m[name] else None
    if m["decision"] not in settings.decision:
        raise SystemExit(f"no model block named {m['decision']!r}")
    limits = settings.finder_for(m["decision"])
    if m["evidence"]:
        limits = replace(limits, evidence_from=float(m["evidence"]), unsure_from=min(limits.unsure_from, float(m["evidence"])))
    return Finder.from_settings(settings, m["decision"], m["llm"], cache, number("decision_tokens"), number("llm_tokens"), limits)


def copies(P):
    """{passage: the passages that hold at least 90% of its words}: finding a copy counts as finding the passage."""
    words = {p.id: set(re.findall(r"\w+", p.text.lower())) for p in P}
    return {i: {j for j, other in words.items() if len(own & other) >= .9 * len(own)} | {i} for i, own in words.items()}


def judge(sets, needed, related, same):
    """sets: the picks of each run for one question."""
    needed, related = set(needed), set(related)
    pairs = list(combinations(sets, 2))
    return {"found": mean(sum(bool(s & same[n]) for n in needed) / len(needed) for s in sets) if needed else None,
            "related": mean(len((s & related) - needed) for s in sets), "irrelevant": mean(len(s - needed - related) for s in sets),
            "same": mean(len(a & b) / len(a | b) if a | b else 1 for a, b in pairs) if pairs else None}


def test(settings, spec, tests, runs):
    rows, used, seconds, fresh = [], {"decision": [0, 0], "llm": [0, 0]}, 0, True
    for name, t in tests.items():
        picked = []
        for run in range(1, runs + 1):
            f = finder(settings, spec, ROOT / f"results/compare/cache/run{run}")
            if t["passage_chars"] != f.settings.passage_chars:
                raise SystemExit(f"{name} was numbered with passages of {t['passage_chars']} characters, settings.toml says {f.settings.passage_chars}")
            begun = time.time()
            found = f.find(t["parsed"], {q: v["ask"] for q, v in t["questions"].items()}, lambda text: print(f"\r{spec} {name} run {run}: {text}   ", end="", file=sys.stderr))
            seconds += time.time() - begun
            if found["warnings"]:
                raise ModelError("; ".join(found["warnings"]))       # no silent comparison without the LLM
            picked.append({q: {int(r["passage"][1:]) for r in v["passages"] if r["verdict"] == "evidence"} for q, v in found["questions"].items()})
            for kind, u in f.used.items():
                used[kind][0] += u["requests"]
                used[kind][1] += u["tokens"]
                fresh &= u["new"] == u["requests"]
        same = copies(f.passages(t["parsed"]))
        rows += [{"document": name, "question": q, **judge([p[q] for p in picked], v["needed"], v["related"], same)} for q, v in t["questions"].items()]
    n = len(tests) * runs
    average = {k: mean(known) if (known := [r[k] for r in rows if r[k] is not None]) else None for k in ("found", "related", "irrelevant", "same")}
    return {"option": spec, **average, "requests": sum(u[0] for u in used.values()) / n, "decision_tokens": used["decision"][1] / n,
            "llm_tokens": used["llm"][1] / n, "seconds": seconds / n if fresh else None, "rows": rows}


def main():
    given = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    given.add_argument("options", nargs="*", help="DECISION[@TOKENS][:EVIDENCE_FROM]+LLM[@TOKENS]")
    given.add_argument("--runs", type=int, default=1)
    given.add_argument("--documents", nargs="+", help="names of files in data/tests, without .json")
    given.add_argument("--tests", type=Path, default=ROOT / "data/tests")
    given.add_argument("--settings", type=Path, default=ROOT / "settings.toml")
    given.add_argument("--passages", type=Path, help="print the numbered passages of a document and stop")
    given.add_argument("--details", action="store_true", help="also show every question")
    given = given.parse_args()
    settings = load(given.settings)
    if given.passages:
        for p in Finder(settings.decision[settings.use_decision], None, settings.finder).passages(document(given.passages)):
            print(f"[{p.id}] page {p.page}, {p.heading}\n{p.text}\n")
        return
    tests = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(given.tests.glob("*.json")) if not given.documents or p.stem in given.documents}
    if not tests or not given.options:
        raise SystemExit("name at least one option and one document that exists, see --help")
    for t in tests.values():
        t["parsed"] = document(given.tests / t["document"])
    for spec in given.options:
        finder(settings, spec, None)                                 # stop now if a name is wrong, not after an hour
    results = []
    for spec in given.options:
        try:
            results.append(test(settings, spec, tests, given.runs))
        except ModelError as error:
            print(f"\n{spec} stopped: {error}", file=sys.stderr)
    print(file=sys.stderr)
    show = lambda v, form: "-" if v is None else format(v, form)
    print(f"{len(tests)} documents, {sum(len(t['questions']) for t in tests.values())} questions, {given.runs} run(s). Related and irrelevant: passages per question.")
    print(f"{'':34}{'found':>7}{'related':>9}{'irrelevant':>12}{'same picks':>12} | per document:{'requests':>9}{'decision tokens':>17}{'LLM tokens':>12}{'seconds':>9}")
    for r in results:
        print(f"{r['option']:34}{show(r['found'], '.0%'):>7}{r['related']:9.1f}{r['irrelevant']:12.1f}{show(r['same'], '.0%'):>12} |              {r['requests']:9.0f}"
              f"{r['decision_tokens']:17,.0f}{r['llm_tokens']:12,.0f}{show(r['seconds'], '.0f'):>9}")
        for row in r["rows"] if given.details else ():
            print(f"    {row['document'] + ' ' + row['question']:30}{show(row['found'], '.0%'):>7}{row['related']:9.1f}{row['irrelevant']:12.1f}{show(row['same'], '.0%'):>12}")
    if results:
        out = ROOT / "results/compare" / time.strftime("%Y-%m-%d_%H%M%S.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(results, indent=1))
        print(f"Saved in {out.relative_to(ROOT)}. Seconds include waiting for rate limits; '-' means that some replies came from the cache.")


if __name__ == "__main__":
    main()
