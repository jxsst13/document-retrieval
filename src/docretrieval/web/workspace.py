"""Keeps the documents, drafts and running jobs of the app. Each document has its own folder, see docs/ARCHITECTURE.md."""
from __future__ import annotations

import hashlib
import io
import itertools
import json
import shutil
import threading
import time
import tomllib
import traceback
from dataclasses import replace
from pathlib import Path

import pypdfium2 as pdfium
from document_parser import parse_many

from ..drafting import template as drafting_template
from ..drafting.drafter import Drafter
from ..finding.finder import Finder
from ..models.http import ModelError
from ..models.llms import METER
from ..settings import load

KEPT_JOBS = 50


class Bad(Exception):
    """A mistake to show to the person; the message goes out as it is."""


class Workspace:
    """The saved documents and drafts, the files they are made with, and the running jobs. Knows nothing of web requests."""

    def __init__(self, settings, use_cases, folder, templates="templates"):
        self.settings_file, self.use_cases_folder, self.templates_folder = Path(settings), Path(use_cases), Path(templates)
        self.folder = Path(folder)
        self.jobs, self.numbers, self.pdf_lock = {}, itertools.count(1), threading.Lock()     # pdfium is not thread-safe
        self.draft_lock = threading.Lock()
        self.settings(), self.use_cases(), self.templates()                                                    # stop at the start if a file is wrong

    def settings(self):
        return load(self.settings_file)          # read again for every search, so that edits work without a restart

    def use_cases(self):
        """One file per use case, read again each time the page is loaded."""
        out = []
        for path in sorted(self.use_cases_folder.glob("*.toml")):
            try:
                data = tomllib.loads(path.read_text(encoding="utf-8"))
                questions = [{"label": str(q["label"]), "ask": str(q["ask"])} for q in data["question"]]
                name = str(data["name"])
            except (KeyError, TypeError, ValueError) as error:
                raise Bad(f"{path.name} is not a valid use case. It needs a name and [[question]] blocks with label and ask. ({error!r})") from None
            if len({q["label"] for q in questions}) < len(questions):
                raise Bad(f"{path.name} has two questions with the same label.")
            out.append({"id": path.stem, "name": name, "questions": questions})
        if not out:
            raise Bad(f"No use case was found in {self.use_cases_folder}.")
        return out

    # --- documents ---

    def path(self, doc_id):
        if len(doc_id) != 32 or set(doc_id) - set("0123456789abcdef") or not (self.folder / doc_id / "about.json").exists():
            raise Bad("This document is not here any more.")
        return self.folder / doc_id

    def parsed(self, doc_id):
        return json.loads((self.path(doc_id) / "parsed.json").read_text(encoding="utf-8"))

    def documents(self):
        found = [json.loads(p.read_text(encoding="utf-8")) for p in self.folder.glob("*/about.json")]
        return sorted(found, key=lambda a: -a["added"])

    def add(self, name, data):
        doc_id = hashlib.sha256(data).hexdigest()[:32]
        place = self.folder / doc_id
        if (place / "about.json").exists():
            return json.loads((place / "about.json").read_text(encoding="utf-8"))
        kind = "pdf" if data[:1024].lstrip().startswith(b"%PDF") else "docx" if data[:2] == b"PK" else None
        if not kind:
            raise Bad("This is neither a PDF nor a Word (.docx) file.")
        place.mkdir(parents=True, exist_ok=True)
        source = place / f"source.{kind}"
        source.write_bytes(data)
        _, document = next(iter(parse_many([source], workers=1, timeout=300, memory_mb=2000)))
        if isinstance(document, Exception):
            shutil.rmtree(place)
            raise Bad(f"The document could not be read: {document}")
        doc = document.to_dict()
        (place / "parsed.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        count = len(Finder(self.settings().decision[self.settings().use_decision], None, self.settings().finder).passages(doc))
        if not count:
            shutil.rmtree(place)
            raise Bad("No text was found. A scanned document needs text recognition (OCR) first.")
        about = {"id": doc_id, "name": name[:200], "kind": kind, "pages": doc["n_pages"], "passages": count, "sections": sections(doc["sections"]),
                 "warnings": doc["warnings"], "added": time.time()}
        (place / "about.json").write_text(json.dumps(about, ensure_ascii=False), encoding="utf-8")
        return about

    def page(self, doc_id, number):
        source = self.path(doc_id) / "source.pdf"
        if not source.exists():
            raise Bad("Pages can be shown for PDF files only.")
        with self.pdf_lock:
            pdf = pdfium.PdfDocument(source)
            try:
                if not 1 <= number <= len(pdf):
                    raise Bad("There is no such page.")
                page = pdf[number - 1]
                width, height = page.get_size()
                image = page.render(scale=min(2, 3000 / max(width, height))).to_pil()
            finally:
                pdf.close()
        out = io.BytesIO()
        image.convert("RGB").save(out, "JPEG", quality=85)
        return out.getvalue(), width, height

    # --- searches ---

    def finder(self, doc_id, wish):
        settings = self.settings()
        limits = {k: number(wish.get(k), k) for k in ("evidence_from", "unsure_from")}
        tokens = {k: number(wish.get(k), k, int) for k in ("decision_tokens", "llm_tokens")}
        name = wish.get("decision") or settings.use_decision
        own = settings.finder_for(name) if name in settings.decision else settings.finder         # an unknown name is refused below
        finder = replace(own, **{k: v for k, v in limits.items() if v is not None})
        return Finder.from_settings(settings, wish.get("decision"), wish.get("llm"), self.path(doc_id) / "cache", finder=finder, effort=wish.get("effort") or None, **tokens)

    # --- consent forms ---

    def templates(self):
        """One file per template. None at all is fine: then the app only finds evidence."""
        return {t.id: t for t in map(drafting_template.load, sorted(self.templates_folder.glob("*.toml")))}

    def form(self, doc_id, wish, template_id):
        templates = self.templates()
        if template_id not in templates:
            raise Bad("There is no such template.")
        return Drafter.from_settings(self.settings(), templates[template_id], self.path(doc_id) / "cache", self.finder(doc_id, wish))

    def drafts(self, doc_id):
        return sorted((self.path(doc_id) / "consent").glob("*.json"))

    def draft(self, doc_id):
        """The newest draft. Older ones stay in the folder, so that drafting again loses no edits."""
        found = self.drafts(doc_id)
        if not found:
            raise Bad("There is no draft yet.")
        return json.loads(found[-1].read_text(encoding="utf-8"))

    def save_draft(self, doc_id, draft, new=False):
        folder = self.path(doc_id) / "consent"
        folder.mkdir(exist_ok=True)
        path = folder / f"{time.time_ns()}.json" if new else self.drafts(doc_id)[-1]
        partial = path.with_suffix(".tmp")
        partial.write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
        partial.replace(path)
        return draft

    def edit(self, doc_id, draft_id, section_id, change):
        """change(section) alters the saved section in place. -> the section"""
        with self.draft_lock:
            draft = self.draft(doc_id)
            if draft["id"] != draft_id:
                raise Bad("There is a newer draft. Reload the page to see it.")
            section = next((s for s in draft["sections"] if s["id"] == section_id), None)
            if section is None:
                raise Bad("There is no such section in this draft.")
            change(section)
            self.save_draft(doc_id, draft)
            return section

    def start(self, work):
        """Runs work(progress) in the background. -> the job's number."""
        job = {"state": "running", "progress": "Starting", "started": time.time(), "before": METER.now()}
        job_id = str(next(self.numbers))
        self.jobs[job_id] = job
        for old in [i for i, j in self.jobs.items() if j["state"] != "running"][:-KEPT_JOBS]:
            del self.jobs[old]

        def run():
            try:
                job["result"] = work(lambda text: job.update(progress=text))
                job["state"] = "done"
            except (Bad, ModelError, ValueError) as error:
                job.update(state="failed", error=str(error))
            except Exception:
                traceback.print_exc()
                job.update(state="failed", error="Something went wrong. The details are in the terminal window that runs the app.")
        threading.Thread(target=run, daemon=True).start()
        return job_id


def number(value, name, kind=float):
    if value in (None, ""):
        return None
    try:
        return kind(value)
    except (TypeError, ValueError):
        raise Bad(f"{name} is not a number") from None


def sections(tree):
    return [{"id": s["id"], "title": s["title"], "page": s["page"], "children": sections(s["children"])} for s in tree]
