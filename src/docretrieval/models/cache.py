"""Saved replies, and one shared object per model. model is a settings.ModelSettings."""
from __future__ import annotations

import functools
import hashlib
import json
import threading
from pathlib import Path


class Cache:
    """Replies by a hash of everything that was sent, so the same question on the same document gives the same result."""

    def __init__(self, folder=None):
        self.folder = Path(folder) if folder else None
        if self.folder:
            self.folder.mkdir(parents=True, exist_ok=True)

    def get(self, sent, ask):
        if not self.folder:
            return ask()
        path = self.folder / (hashlib.sha256(json.dumps(sent, ensure_ascii=False).encode()).hexdigest() + ".json")
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        reply = ask()
        partial = path.with_suffix(f".{threading.get_ident()}.tmp")
        partial.write_text(json.dumps(reply, ensure_ascii=False), encoding="utf-8")
        partial.replace(path)
        return reply


@functools.lru_cache(maxsize=16)
def built(model, kind):
    """One object per setting, so that two searches at once share the rate limit."""
    return model.build(kind)


def identity(model):
    return [model.provider, model.model, model.endpoint, model.effort]
