"""Drafts the consent forms of the test set, one after the other, and shows what each one cost.

    uv run experiments/consent_set.py sonnet                    # the development half
    uv run experiments/consent_set.py sonnet --only NCT07231380 --stop-at 1

Finished forms are skipped and every reply is saved, so after a stop the same command goes on where it was. The untouched half is
never drafted by default: --only names its studies, once, at the very end.
"""
import argparse
import json
import sys
import time

from consent_draft import ROOT, save

from groundeddraft.drafting import template
from groundeddraft.drafting.drafter import Drafter
from groundeddraft.finding.finder import Finder
from groundeddraft.models.llms import METER
from groundeddraft.settings import cost, load


def main():
    given = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    given.add_argument("llm", help="writes, checks and decides the unsure passages")
    given.add_argument("--checker", help="another LLM to check with")
    given.add_argument("--finder-llm", help="another LLM to decide the unsure passages")
    given.add_argument("--only", nargs="+", metavar="NCT")
    given.add_argument("--decision", help="the decision model, if not the one under [use]")
    given.add_argument("--stop-at", type=float, default=8, metavar="DOLLARS", help="start no further form once this run has cost so much (default 8)")
    given = given.parse_args()
    settings, form = load(ROOT / "settings.toml"), template.load(ROOT / "templates/nih-lead-site.toml")
    rows = json.loads((ROOT / "data/consent-forms/test-set.json").read_text(encoding="utf-8"))
    names = given.only or [r["nct"] for r in sorted(rows, key=lambda r: r["protocol_pages"]) if r["half"] == "development"]
    spent = lambda: cost(settings.llm, start, METER.now())
    start, checker = METER.now(), given.checker or given.llm
    out = ROOT / "results/consent/set" / (given.llm if checker == given.llm else f"{given.llm}+{checker}")
    for name in names:
        folder, before, began = out / name, spent(), time.time()
        if (folder / "draft.json").exists():
            print(f"{name}: done before")
            continue
        if before >= given.stop_at:
            sys.exit(f"Stopped before {name}: this run has cost ${before:.2f}. Start it again to go on.")
        cache = ROOT / "results/compare/cache/consent-set"
        maker = Drafter.from_settings(settings, form, cache, Finder.from_settings(settings, given.decision, given.finder_llm or given.llm, cache), given.llm, checker)
        doc = json.loads((ROOT / f"data/consent-forms/{name}-protocol.json").read_text(encoding="utf-8"))
        try:
            draft = maker.draft(doc, "", progress=lambda text: print(f"\r{name}: {text[:110]:<110}", end="", flush=True))
        except Exception as error:
            sys.exit(f"\n{name} stopped after ${spent() - before:.2f}: {error}\nNothing is lost. Run the same command again to go on.")
        save(draft, form, folder)
        print(f"\r{name}: done in {(time.time() - began) / 60:.0f} minutes for ${spent() - before:.2f}{'':<90}")
    print(f"All done. This run cost ${spent():.2f}. Results: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
