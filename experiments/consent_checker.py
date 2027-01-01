"""How many planted mistakes does the consent form checker catch, and how often does it complain about correct text?

    uv run experiments/consent_checker.py gemini-flash-lite [--study orthopedic | anakinra] [--runs 1]

The sections in `checker_cases` were written by hand (by Claude, not reviewed by a person) to be correct and complete. One file is one study:
DOC, GROUP, EVIDENCE {section: passages}, MISSING {section: blanks}, CHOICES {section: choices}, CORRECT and MISTAKES.
Each test changes one thing. It counts as caught only if a new problem is about that change: it names the changed statement, breaks a rule
that is listed with the mistake, or misses a sentence that the statement cited. "unclear" means that the same kind of problem was already there
without the mistake. Other new problems are not counted. Reading level, repeats and blanks are left out.
"""
import argparse
import importlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from groundeddraft.drafting import template
from groundeddraft.drafting.checker import Checker
from groundeddraft.drafting.layout import to_write
from groundeddraft.drafting.drafter import Asker
from groundeddraft.finding.finder import Finder, key
from groundeddraft.models.cache import Cache
from groundeddraft.models.llms import METER
from groundeddraft.settings import cost, load

ROOT = Path(__file__).resolve().parent.parent


def main():
    given = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    given.add_argument("llm")
    given.add_argument("--study", default="orthopedic", choices=sorted(p.stem for p in (ROOT / "experiments/checker_cases").glob("*.py")))
    given.add_argument("--runs", type=int, default=1, help="ask again this often, without the saved replies of earlier runs")
    given = given.parse_args()
    study = importlib.import_module(f"checker_cases.{given.study}")
    settings, form = load(ROOT / "settings.toml"), template.load(ROOT / "templates/nih-lead-site.toml")
    doc = json.loads((ROOT / study.DOC).read_text())
    P = {p.id: p for p in Finder(settings.decision[settings.use_decision], None, settings.finder).passages(doc)}
    evidence = {s: {f"P{i}": {"heading": P[i].heading, "page": P[i].page, "text": P[i].text} for i in ids} for s, ids in study.EVIDENCE.items()}

    from groundeddraft.drafting.text import sentence_keys

    def statements(section, change=None):
        keys, out = sentence_keys(evidence[section]), []
        for i, (block, group, text, sources) in study.CORRECT[section].items():
            cites = []
            for passage, words in sources:
                hit = [k for k, s in keys.items() if k.startswith(f"P{passage}.") and words in s]
                assert len(hit) == 1, (i, passage, words, hit)
                cites += hit
            if change and change[1] == i:
                if change[2] is None:
                    continue
                assert change[2] in text, change
                text = text.replace(change[2], change[3])
            out.append({"id": i, "block": block, "group": group, "text": text, "cites": cites})
        return out

    for run in range(given.runs):
        checker = Checker(Asker(settings.llm[given.llm], Cache(ROOT / f"results/compare/cache/consent-{given.llm}-{run}")), form.kind, form.reading_grade)

        start = METER.now()

        def check(section, change=None):
            return [p for p in checker.check(to_write(form.section(section), study.CHOICES.get(section)), statements(section, change), study.MISSING.get(section, []), evidence[section], study.GROUP) if p["kind"] not in form.kind.minor_problems]
        with ThreadPoolExecutor(2) as pool:
            correct = dict(zip(study.CORRECT, pool.map(check, study.CORRECT)))
            replies = list(pool.map(lambda m: check(m[0], m), study.MISTAKES))
        print(f"\nRun {run + 1}, checker {settings.llm[given.llm].model}")
        total = sum(map(len, study.CORRECT.values()))
        print(f"Correct text: {sum(map(len, correct.values()))} complaints about {total} statements and {len(study.CORRECT)} sections")
        for s, found in correct.items():
            for p in found:
                print(f"    {s} {p['statement'] or 'section'} ({p['by']}, {p['kind']}): {p['text']}")
        key_of = lambda p: (p["statement"], p["kind"], p.get("rule"), p.get("sentence"))
        must, verdicts, wide = 0, [], max(map(len, study.CORRECT))
        for m, found in zip(study.MISTAKES, replies):
            cited = next(x["cites"] for x in statements(m[0]) if x["id"] == m[1])
            about = [p for p in found if p["statement"] == m[1] or m[1] in p.get("among", []) or p.get("rule") in m[5] or p.get("sentence") in cited]
            before = {key_of(p) for p in correct[m[0]]}
            new = [p for p in about if key_of(p) not in before]
            must += any(p["must_fix"] for p in new)
            verdicts.append("caught" if new else "unclear" if about else "MISSED")
            print(f"{verdicts[-1]:<7} {'' if not new or any(p['must_fix'] for p in new) else 'NICE TO HAVE '}{m[0]:<{wide}} {m[4]:<38} by {', '.join(sorted({p.get('rule') or p['by'] for p in new})) or '-':<20} {(new or about or [{'text': ''}])[0]['text'][:140]}")
        print(f"Must be fixed: {sum(p['must_fix'] for found in correct.values() for p in found)} of the complaints about correct text, and {must} of the caught mistakes")
        print(f"Caught {verdicts.count('caught')} of {len(study.MISTAKES)}, unclear {verdicts.count('unclear')}, missed {verdicts.count('MISSED')}. Cost ${cost(settings.llm, start, METER.now()):.2f} (saved replies cost nothing)")


if __name__ == "__main__":
    main()
