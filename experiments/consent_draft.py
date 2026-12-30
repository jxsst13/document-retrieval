"""Drafts the consent form for the patients of one parsed protocol, without the app, and saves the draft and both Word files.

    uv run experiments/consent_draft.py data/NCT04973696.json results/consent/NCT04973696 --writer sonnet --checker sonnet

--writer and --checker also take provider:model, such as gemini:gemini-3.6-flash. --group says who the form is for; without it the groups are
listed and the program stops.
"""
import argparse
import json
from pathlib import Path

from docretrieval.consent import template
from docretrieval.consent.word import document
from docretrieval.consent.writer import ConsentForm
from docretrieval.finder import Finder
from docretrieval.settings import ModelSettings, load

ROOT = Path(__file__).resolve().parent.parent


def main():
    given = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    given.add_argument("document")
    given.add_argument("folder")
    given.add_argument("--group")
    given.add_argument("--writer")
    given.add_argument("--checker")
    given.add_argument("--decision")
    given.add_argument("--finder-llm")
    given.add_argument("--template", default=str(ROOT / "templates/nih-lead-site.toml"))
    given.add_argument("--cache", default=str(ROOT / "results/compare/cache/consent"))
    given = given.parse_args()
    settings, form = load(ROOT / "settings.toml"), template.load(given.template)
    for name in {given.writer, given.checker} - {None, *settings.llm}:
        provider, _, model = name.partition(":")
        settings.llm[name] = ModelSettings(name, provider, model, 100_000)
    finder = Finder.from_settings(settings, given.decision, given.finder_llm, given.cache)
    maker = ConsentForm.from_settings(settings, form, given.cache, finder, given.writer, given.checker)
    doc, say = json.loads(Path(given.document).read_text(encoding="utf-8")), lambda text: print(text, flush=True)
    about = maker.about(doc, say)
    if not given.group:
        return print("\n".join(["\nGive one of these with --group:", *(f"{g['name']}: {g['who']}" for g in about["groups"])]))
    draft = maker.draft(doc, given.group, title=about["title"], progress=say) | {
        "models": {"finder": finder.decision.model, "unsure passages": finder.llm.model, "writer": maker.write.model.model, "checker": maker.checker.ask.model.model}}
    folder = Path(given.folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "draft.json").write_text(json.dumps(draft, indent=1, ensure_ascii=False), encoding="utf-8")
    for name in ("review", "clean"):
        (folder / f"{name} copy.docx").write_bytes(document(draft, form, name == "review"))
    for s in draft["sections"]:
        print(f"{s['id']}: {len(s['statements'])} statements, problems per round {[len(r['problems']) for r in s['rounds']]}, round {s['kept'] + 1} kept")


if __name__ == "__main__":
    main()
