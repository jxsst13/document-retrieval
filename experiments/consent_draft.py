"""Drafts the consent form for the patients of one parsed protocol, without the app, and saves the draft and both Word files.

    uv run experiments/consent_draft.py data/NCT04973696.json results/consent/NCT04973696 --writer sonnet --checker sonnet

--writer and --checker also take provider:model, such as gemini:gemini-3.6-flash. --group describes the patients in your
own words; without it the description is read from the protocol. --others takes package inserts (PDF, Word or parsed JSON) to read next to it.
"""
import argparse
import json
from pathlib import Path

from document_parser import parse_many

from docretrieval.drafting import template
from docretrieval.drafting.word import document
from docretrieval.drafting.writer import Drafter
from docretrieval.finder import Finder
from docretrieval.settings import ModelSettings, load

ROOT = Path(__file__).resolve().parent.parent


def parsed(path):
    path = Path(path)
    if path.suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8"))
    _, document = next(iter(parse_many([path], workers=1, timeout=300, memory_mb=2000)))
    if isinstance(document, Exception):
        raise document
    return document.to_dict()


def save(draft, form, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("review", "clean"):
        (folder / f"{name} copy.docx").write_bytes(document(draft, form, name == "review"))
    (folder / "draft.json").write_text(json.dumps(draft, indent=1, ensure_ascii=False), encoding="utf-8")


def main():
    given = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    given.add_argument("document")
    given.add_argument("folder")
    given.add_argument("--group", default="")
    given.add_argument("--others", nargs="+", default=[], metavar="FILE")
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
    maker = Drafter.from_settings(settings, form, given.cache, finder, given.writer, given.checker)
    doc, say = parsed(given.document), lambda text: print(text, flush=True)
    draft = maker.draft(doc, given.group, progress=say, others={Path(o).stem: parsed(o) for o in given.others}) | {
        "models": {"finder": finder.decision.model, "unsure passages": finder.llm.model, "writer": maker.write.model.model, "checker": maker.checker.ask.model.model}}
    save(draft, form, given.folder)
    for s in draft["sections"]:
        print(f"{s['id']}: {len(s['statements'])} statements, problems per round {[len(r['problems']) for r in s['rounds']]}, round {s['kept'] + 1} kept")


if __name__ == "__main__":
    main()
