"""Keeps the drafts of consent forms, in the folder of the document they are made from, and makes the drafter for a new one."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from ..drafting import template as drafting_template
from ..drafting.drafter import Drafter
from ..workspace import Bad
from .edits import standing


class Drafts:
    """The saved drafts and the templates they follow. workspace: where the documents are. Knows nothing of web requests."""

    def __init__(self, workspace, templates="templates"):
        self.workspace, self.templates_folder, self.lock = workspace, Path(templates), threading.Lock()
        self.templates()                                    # stop at the start if a file is wrong

    def templates(self):
        """One file per template. None at all is fine: then the app only finds evidence."""
        return {t.id: t for t in map(drafting_template.load, sorted(self.templates_folder.glob("*.toml")))}

    def drafter(self, doc_id, wish, template_id):
        templates = self.templates()
        if template_id not in templates:
            raise Bad("There is no such template.")
        return Drafter.from_settings(self.workspace.settings(), templates[template_id], self.workspace.path(doc_id) / "cache", self.workspace.finder(doc_id, wish))

    def files(self, doc_id):
        return sorted((self.workspace.path(doc_id) / "consent").glob("*.json"))

    def newest(self, doc_id):
        """Older ones stay in the folder, so that drafting again loses no edits."""
        found = self.files(doc_id)
        if not found:
            raise Bad("There is no draft yet.")
        return json.loads(found[-1].read_text(encoding="utf-8"))

    def standing(self, doc_id):
        """How far the review of the newest draft is. None without a draft, or when its template is gone or has lost a section of it."""
        if not self.files(doc_id):
            return None
        draft = self.newest(doc_id)
        try:
            return standing(draft, self.templates()[draft["template"]])
        except (KeyError, ValueError):
            return None

    def save(self, doc_id, draft, new=False):
        folder = self.workspace.path(doc_id) / "consent"
        folder.mkdir(exist_ok=True)
        path = folder / f"{time.time_ns()}.json" if new else self.files(doc_id)[-1]
        partial = path.with_suffix(".tmp")
        partial.write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
        partial.replace(path)
        return draft

    def edit(self, doc_id, draft_id, section_id, change):
        """change(section) alters the saved section in place. -> the section"""
        with self.lock:
            draft = self.newest(doc_id)
            if draft["id"] != draft_id:
                raise Bad("There is a newer draft. Reload the page to see it.")
            section = next((s for s in draft["sections"] if s["id"] == section_id), None)
            if section is None:
                raise Bad("There is no such section in this draft.")
            change(section)
            self.save(doc_id, draft)
            return section
