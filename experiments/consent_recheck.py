"""Runs only the checker on a saved draft and writes its new notes and Word copies. The text of the form stays as it is.

    uv run experiments/consent_recheck.py my-draft sol

The folder needs the draft.json that consent_draft.py saves. It quotes the protocol at length, so do not commit it.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from groundeddraft.drafting import template
from groundeddraft.drafting.checker import Checker
from groundeddraft.drafting.layout import to_write
from groundeddraft.drafting.word import document
from groundeddraft.drafting.drafter import Asker
from groundeddraft.models.cache import Cache
from groundeddraft.models.llms import METER
from groundeddraft.settings import cost, load

ROOT = Path(__file__).resolve().parent.parent


def main(folder, llm):
    settings, start = load(ROOT / "settings.toml"), METER.now()
    draft = json.loads((folder / "draft.json").read_text())
    form = template.load(ROOT / f"templates/{draft['template']}.toml")
    checker = Checker(Asker(settings.llm[llm], Cache(ROOT / f"results/compare/cache/consent-{llm}-0")), form.kind, form.reading_grade)

    def check(saved):
        section = to_write(form.section(saved["id"]), saved.get("choices"))
        return checker.check(section, saved["statements"], [m["rule"] for m in saved["missing"]], saved["passages"], draft["group"])
    sections = [s for s in draft["sections"] if s["statements"]]
    with ThreadPoolExecutor(3) as pool:
        for saved, problems in zip(sections, pool.map(check, sections)):
            saved["problems"] = problems
    (folder / "draft.json").write_text(json.dumps(draft, indent=1, ensure_ascii=False))
    for name, review in (("review copy", True), ("clean copy", False)):
        (folder / f"{name}.docx").write_bytes(document(draft, form, review))
    print(f"{len(sections)} sections checked for ${cost(settings.llm, start, METER.now()):.2f} (saved replies cost nothing)")


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
