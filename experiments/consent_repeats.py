"""Does the checker find statements that only repeat another one, without flagging those that merely share words?

    uv run experiments/consent_repeats.py sol [--dry]

`checker_cases/repeats.json`, which is not in the repository because it quotes protocols at length, has nine sections of real drafts, each with one planted repeat (S99), and the ten pairs that an earlier check,
which counted shared words, had flagged. Which of those are real repeats was judged by Claude and not reviewed by a person. Only the
passages that the statements cite are shown. --dry asks nothing and prints the size of the requests.
"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from groundeddraft.drafting import template
from groundeddraft.drafting.checker import Checker
from groundeddraft.drafting.layout import to_write
from groundeddraft.drafting.drafter import Asker
from groundeddraft.models.cache import Cache
from groundeddraft.models.llms import METER
from groundeddraft.settings import cost, load

ROOT = Path(__file__).resolve().parent.parent


def ordered(pair):
    return tuple(sorted(pair, key=lambda i: int(i[1:])))


def main():
    given = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    given.add_argument("llm")
    given.add_argument("--dry", action="store_true")
    given = given.parse_args()
    settings, form = load(ROOT / "settings.toml"), template.load(ROOT / "templates/nih-lead-site.toml")
    cases, start = json.loads((ROOT / "experiments/checker_cases/repeats.json").read_text()), METER.now()
    ask = Asker(settings.llm[given.llm], Cache(ROOT / f"results/compare/cache/consent-{given.llm}-0"))
    size = []

    def count(system, prompt, schema):
        size.append(len(system) + len(prompt) + len(json.dumps(schema)))
        raise InterruptedError
    checker = Checker(count if given.dry else ask, form.kind, form.reading_grade)

    def check(case):
        section = to_write(form.section(case["section"]), case["choices"])
        try:
            found = checker.by_judge(section, case["statements"], case["missing"], case["passages"], case["group"])
        except InterruptedError:
            return set()
        return {ordered((p["statement"], p["text"].split()[-1].strip("."))) for p in found if p["kind"] == "repeat"}
    with ThreadPoolExecutor(3) as pool:
        replies = list(pool.map(check, cases))
    if given.dry:
        return print(f"{len(size)} requests, {sum(size)} characters")
    planted = right = pairs = 0
    for case, found in zip(cases, replies):
        known = {ordered(p["pair"]): p["repeat"] for p in case["flagged_by_word_count"]}
        planted += tuple(case["planted"]) in found
        pairs += len(known)
        right += sum((pair in found) == real for pair, real in known.items())
        print(f"{case['study']} {case['section']}: planted repeat {'caught' if tuple(case['planted']) in found else 'MISSED'}")
        for pair, real in known.items():
            print(f"    {' and '.join(pair)}: {'a repeat' if real else 'no repeat'}, checker says {'repeat' if pair in found else 'no repeat'}")
        for pair in sorted(found - set(known) - {tuple(case["planted"])}):
            print(f"    also flagged: {' and '.join(pair)}")
    print(f"Caught {planted} of {len(cases)} planted repeats, and right on {right} of {pairs} pairs that word counting flagged. "
          f"Cost ${cost(settings.llm, start, METER.now()):.2f} (saved replies cost nothing)")


if __name__ == "__main__":
    main()
