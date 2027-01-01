"""Starts the app: upload a PDF or Word file, ask, see the evidence, draft a document from it. Runs on your own computer only.

    groundeddraft                      then open http://127.0.0.1:8080
"""
from __future__ import annotations

import argparse
import time

import uvicorn

from ..settings import load
from .routes import build


def check(settings):
    """Asks every model in the settings file one tiny question, to see whether it can be reached."""
    for kind, models in (("decision", settings.decision), ("llm", settings.llm)):
        for m in models.values():
            if m.provider == "strands":
                continue                     # would download the model first
            try:
                built, begun = m.build(kind), time.time()
                if kind == "decision":
                    reply = built("[1] The drug can cause nausea.", {"a": "Does passage [1] mention a side effect?"})["a"]
                else:
                    reply = built("Be exact.", "Is 7 a prime number?", {"type": "object", "properties": {"yes": {"type": "boolean"}}, "required": ["yes"], "additionalProperties": False})["yes"]
                print(f"works   {kind} {m.name}: answered {reply} in {time.time() - begun:.1f} s", flush=True)
            except Exception as error:
                print(f"FAILED  {kind} {m.name}: {error}", flush=True)


def main():
    given = argparse.ArgumentParser(prog="groundeddraft", description="GroundedDraft: ask one document, see the evidence, draft a consent form from it")
    given.add_argument("--settings", default="settings.toml")
    given.add_argument("--use-cases", default="use_cases", help="folder with one .toml file per use case")
    given.add_argument("--templates", default="templates", help="folder with one .toml file per consent form template. The folder rules must be beside it")
    given.add_argument("--folder", default="workspace", help="where uploaded documents and saved results are kept")
    given.add_argument("--port", type=int, default=8080)
    given.add_argument("--check", action="store_true", help="test the connection to every model in the settings, then stop")
    given = given.parse_args()
    if given.check:
        return check(load(given.settings))
    print(f"Open http://127.0.0.1:{given.port} in your browser. Stop with Ctrl+C.")
    uvicorn.run(build(given.settings, given.use_cases, given.folder, given.templates), host="127.0.0.1", port=given.port, log_level="warning")


if __name__ == "__main__":
    main()
