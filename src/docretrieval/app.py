"""The demo app: upload a PDF or Word file, ask, see the evidence, get an answer. Runs on your own computer only.

    section-finder                      then open http://127.0.0.1:8080
"""
from __future__ import annotations

import argparse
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
import uvicorn
from document_parser import parse_many
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.routing import Route

from .finder import Finder
from .http import ModelError
from .settings import EFFORTS, load

MAX_BYTES = 100_000_000
MAX_QUESTIONS, MAX_QUESTION_CHARS, KEPT_JOBS = 40, 2000, 50


class Bad(Exception):
    """A mistake to show to the person; the message goes out as it is."""


class App:
    def __init__(self, settings, use_cases, folder):
        self.settings_file, self.use_cases_folder = Path(settings), Path(use_cases)
        self.folder = Path(folder)
        self.jobs, self.numbers, self.pdf_lock = {}, itertools.count(1), threading.Lock()     # pdfium is not thread-safe
        self.settings(), self.use_cases()                                                    # stop at the start if a file is wrong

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
        finder = replace(settings.finder, **{k: v for k, v in limits.items() if v is not None})
        return Finder.from_settings(settings, wish.get("decision"), wish.get("llm"), self.path(doc_id) / "cache", finder=finder, effort=wish.get("effort") or None, **tokens)

    def start(self, work):
        """Runs work(progress) in the background. -> the job's number."""
        job = {"state": "running", "progress": "Starting", "started": time.time()}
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


def questions_of(body):
    given = body.get("questions")
    if not isinstance(given, dict) or not given or len(given) > MAX_QUESTIONS or not all(isinstance(q, str) and 0 < len(q.strip()) <= MAX_QUESTION_CHARS for q in given.values()):
        raise Bad(f"Pick or write 1 to {MAX_QUESTIONS} questions of up to {MAX_QUESTION_CHARS} characters.")
    return given


def build(settings="settings.toml", use_cases="use_cases", folder="workspace"):
    app = App(settings, use_cases, folder)

    def api(call):
        async def endpoint(request):
            # A page from elsewhere cannot send this header without asking first, so it cannot use the app behind your back.
            if request.method != "GET" and request.headers.get("x-section-finder") != "1":
                return JSONResponse({"error": "missing header"}, 403)
            try:
                result = await call(request)
            except (Bad, ValueError) as error:
                return JSONResponse({"error": str(error)}, 400)
            return result if isinstance(result, Response) else JSONResponse(result)
        return endpoint

    async def index(request):
        return HTMLResponse((Path(__file__).parent / "page.html").read_text(encoding="utf-8"), headers={
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src 'self' blob:; connect-src 'self'; form-action 'none'; frame-ancestors 'none'"})

    async def options(request):
        s = app.settings()
        tell = lambda models: [{"name": m.name, "model": m.model, "tokens": m.max_input_tokens, "effort": m.effort} for m in models.values()]
        return {"decision": tell(s.decision), "llm": tell(s.llm), "use": {"decision": s.use_decision, "llm": s.use_llm},
                "efforts": EFFORTS, "evidence_from": s.finder.evidence_from, "unsure_from": s.finder.unsure_from, "use_cases": app.use_cases(), "documents": app.documents()}

    async def upload(request):
        if int(request.headers.get("content-length") or 0) > MAX_BYTES:
            raise Bad("The file is larger than 100 MB.")
        async with request.form() as form:
            file = form.get("file")
            if not hasattr(file, "read"):
                raise Bad("No file was sent.")
            name, data = file.filename or "document", await file.read()
        return {"job": app.start(lambda progress: progress("Reading the document") or app.add(name, data))}

    async def remove(request):
        await run_in_threadpool(shutil.rmtree, app.path(request.path_params["doc"]))
        return {}

    async def page(request):
        data, width, height = await run_in_threadpool(app.page, request.path_params["doc"], request.path_params["number"])
        return Response(data, media_type="image/jpeg", headers={"X-Page-Size": f"{width} {height}", "Cache-Control": "private, max-age=3600"})

    async def find(request):
        body, doc_id = await request.json(), request.path_params["doc"]
        questions, finder = questions_of(body), app.finder(doc_id, body)
        return {"job": app.start(lambda progress: finder.find(app.parsed(doc_id), questions, progress))}

    async def answer(request):
        """Finds first: with the cache that costs nothing, and the evidence cannot be tampered with on the way."""
        body, doc_id = await request.json(), request.path_params["doc"]
        questions, finder = questions_of(body), app.finder(doc_id, body)

        def work(progress):
            doc = app.parsed(doc_id)
            found = finder.find(doc, questions, progress)["questions"]
            out = {}
            for n, (name, result) in enumerate(found.items(), 1):
                progress(f"LLM: writing answer {n} of {len(found)}")
                out[name] = finder.answer(doc, result["question"], result)
            return out
        return {"job": app.start(work)}

    async def job(request):
        found = app.jobs.get(request.path_params["job"])
        if not found:
            raise Bad("The app was restarted. Please try again.")
        return found | {"seconds": round(time.time() - found["started"])}

    return Starlette(routes=[
        Route("/", index), Route("/api/options", api(options)), Route("/api/documents", api(upload), methods=["POST"]),
        Route("/api/documents/{doc}", api(remove), methods=["DELETE"]), Route("/api/documents/{doc}/pages/{number:int}", api(page)),
        Route("/api/documents/{doc}/find", api(find), methods=["POST"]), Route("/api/documents/{doc}/answer", api(answer), methods=["POST"]),
        Route("/api/jobs/{job}", api(job))],
        middleware=[Middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])])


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
    given = argparse.ArgumentParser(description="Section finder: ask one document, see the evidence")
    given.add_argument("--settings", default="settings.toml")
    given.add_argument("--use-cases", default="use_cases", help="folder with one .toml file per use case")
    given.add_argument("--folder", default="workspace", help="where uploaded documents and saved results are kept")
    given.add_argument("--port", type=int, default=8080)
    given.add_argument("--check", action="store_true", help="test the connection to every model in the settings, then stop")
    given = given.parse_args()
    if given.check:
        return check(load(given.settings))
    print(f"Open http://127.0.0.1:{given.port} in your browser. Stop with Ctrl+C.")
    uvicorn.run(build(given.settings, given.use_cases, given.folder), host="127.0.0.1", port=given.port, log_level="warning")


if __name__ == "__main__":
    main()
