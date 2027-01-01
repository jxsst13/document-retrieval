"""The demo app: upload a PDF or Word file, ask, see the evidence, get an answer. Runs on your own computer only.

    section-finder                      then open http://127.0.0.1:8080
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import io
import itertools
import json
import re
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

from .drafting import template as drafting_template
from .drafting.layout import blanks, heading, items, near, undecided
from .drafting.word import document as word_file, seen_on
from .drafting.writer import Drafter
from .finder import Finder
from .http import ModelError
from .llms import METER
from .settings import EFFORTS, cost, load

MAX_BYTES = 100_000_000
MAX_QUESTIONS, MAX_QUESTION_CHARS, MAX_OTHERS, KEPT_JOBS = 40, 2000, 10, 50


class Bad(Exception):
    """A mistake to show to the person; the message goes out as it is."""


class App:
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

    def others(self, doc_id, ids):
        """{name: id} of the documents to read next to the protocol, such as package inserts. The name stands in the evidence, so no two are the same."""
        if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids) or len(ids) > MAX_OTHERS or doc_id in ids:
            raise Bad(f"Pick up to {MAX_OTHERS} other documents, not the protocol itself.")
        out = {}
        for i in dict.fromkeys(ids):
            about = json.loads((self.path(i) / "about.json").read_text(encoding="utf-8"))
            name = base = re.sub(r"\.(pdf|docx)$", "", about["name"], flags=re.I)
            for n in itertools.count(2):
                if name not in out:
                    break
                name = f"{base} ({n})"
            out[name] = i
        return out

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


def questions_of(body):
    given = body.get("questions")
    if not isinstance(given, dict) or not given or len(given) > MAX_QUESTIONS or not all(isinstance(q, str) and 0 < len(q.strip()) <= MAX_QUESTION_CHARS for q in given.values()):
        raise Bad(f"Pick or write 1 to {MAX_QUESTIONS} questions of up to {MAX_QUESTION_CHARS} characters.")
    return given


def ready(section, plan=None):
    """Approved, and no note from the checker and no choice between texts is still open. plan: the template's section."""
    return section["approved"] and all(p.get("accepted") or not p.get("must_fix", True) for p in section["problems"]) and not (plan and undecided(plan, section))


def shown_draft(draft, template):
    """The draft as the page shows it: with the parts of every section in order."""
    def one(s):
        plan = template.section(s["id"])
        return {k: v for k, v in s.items() if k != "rounds"} | {"heading": heading(plan, s.get("choices")), "label": plan.label or plan.id,
                                                                 "items": items(plan, s, template.fields, draft.get("fields", {})), "undecided": undecided(plan, s), "missing": blanks(plan, s),
                                                                 "problems": [p | {"near": near(p, s), "pages": seen_on(p, s)} for p in s["problems"]]}
    return draft | {"fields": draft.get("fields", {}), "sections": [one(s) for s in draft["sections"]]}


def edited(section, body, plan=None):
    """Takes over a person's edits: texts, blanks, accepted problems and the approval. Citations and evidence are not theirs to send."""
    texts, answers, accepted = body.get("texts", {}), body.get("answers", {}), body.get("accepted", [])
    if not all(isinstance(d, dict) and all(isinstance(t, str) and len(t) <= 5000 for t in d.values()) for d in (texts, answers)) or not isinstance(accepted, list) or not isinstance(body.get("choices", {}), dict):
        raise Bad("The edits do not have the expected form.")
    kept = []
    for s in section["statements"]:
        text = " ".join(texts.get(s["id"], s["text"]).split())
        if text != s["text"]:
            s.update(text=text, edited=True)
            section["problems"] = [p for p in section["problems"] if p["statement"] != s["id"]      # also "says much the same as S25"
                                   and not (p["kind"] == "repeat" and s["id"] in re.findall(r"\w+", p["text"]))]
            section["unchecked"] = True
        if text:                                        # an emptied statement is a removed one
            kept.append(s)
    section["statements"] = kept
    for m in section["missing"]:
        m["answer"] = answers.get(m["rule"], m["answer"]).strip()
    for p in section["problems"]:
        if [p["statement"], p["text"]] in accepted:
            p["accepted"] = True
    for block, option in body.get("choices", {}).items():
        if not plan or option not in {o.id for b in plan.blocks if b.id == block for o in b.options}:
            raise Bad("There is no such choice.")
        before = section.setdefault("choices", {}).get(block) or {}
        section["choices"][block] = {"option": option, "by": "person", "cites": before.get("cites", []) if option == before.get("option") else []}
    section["approved"] = body.get("approved") is True
    section["approved"] = ready(section, plan)


def build(settings="settings.toml", use_cases="use_cases", folder="workspace", templates="templates"):
    app = App(settings, use_cases, folder, templates)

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
        limits = lambda name: {k: getattr(s.finder_for(name), k) for k in ("evidence_from", "unsure_from")}
        return {"decision": [m | limits(m["name"]) for m in tell(s.decision)], "llm": tell(s.llm), "use": {"decision": s.use_decision, "llm": s.use_llm},
                "efforts": EFFORTS, "use_cases": app.use_cases(), "documents": app.documents(),
                "templates": [{"id": t.id, "name": t.name, "fields": t.fields, "sections": [{"id": s.id, "blanks": s.blanks} for s in t.sections]} for t in app.templates().values()]}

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

    async def consent_draft(request):
        body, doc_id = await request.json(), request.path_params["doc"]
        form, group, title = app.form(doc_id, body, body.get("template")), body.get("group") or "", body.get("title") or ""
        if not all(isinstance(t, str) and len(t) <= MAX_QUESTION_CHARS for t in (group, title)):
            raise Bad(f"The description and the title can have up to {MAX_QUESTION_CHARS} characters.")

        others = app.others(doc_id, body.get("others") or [])

        def work(progress):
            draft = form.draft(app.parsed(doc_id), group, title=title, progress=progress, others={name: app.parsed(i) for name, i in others.items()})
            return show(app.save_draft(doc_id, draft | {"others": others} | {"id": str(time.time_ns())}, new=True))
        return {"job": app.start(work)}

    def show(draft):
        return shown_draft(draft, app.templates()[draft["template"]])

    async def consent(request):
        return show(app.draft(request.path_params["doc"])) if app.drafts(request.path_params["doc"]) else {}

    async def consent_edit(request):
        body, doc_id, section_id = await request.json(), request.path_params["doc"], request.path_params["section"]
        plan = app.templates()[app.draft(doc_id)["template"]].section(section_id)
        await run_in_threadpool(app.edit, doc_id, body.get("draft"), section_id, lambda s: edited(s, body, plan))
        return next(s for s in show(app.draft(doc_id))["sections"] if s["id"] == section_id)

    async def consent_fields(request):
        """Names, telephone numbers and other facts of the site: typed once, used in every section. -> the whole draft"""
        body, doc_id = await request.json(), request.path_params["doc"]
        given, known = body.get("fields"), app.templates()[app.draft(doc_id)["template"]].fields
        if not isinstance(given, dict) or not all(k in known and isinstance(v, str) and len(v) <= 5000 for k, v in given.items()):
            raise Bad("The site details do not have the expected form.")

        def save():
            with app.draft_lock:
                draft = app.draft(doc_id)
                if draft["id"] != body.get("draft"):
                    raise Bad("There is a newer draft. Reload the page to see it.")
                draft["fields"] = draft.get("fields", {}) | {k: " ".join(v.split()) for k, v in given.items()}
                return app.save_draft(doc_id, draft)
        return show(await run_in_threadpool(save))

    async def consent_check(request):
        """Checks a section as it reads now. Problems that a person accepted stay accepted while their text is the same."""
        body, doc_id, section_id = await request.json(), request.path_params["doc"], request.path_params["section"]
        before = app.edit(doc_id, body.get("draft"), section_id, lambda s: None)
        draft = app.draft(doc_id)
        form, plan = app.form(doc_id, body, draft["template"]), app.templates()[draft["template"]].section(section_id)

        def work(progress):
            progress("Checking the section")
            checked = copy.deepcopy(before)             # the check may add citations
            problems = form.check(checked, draft["group"])

            def change(section):
                if [section["statements"], section["missing"]] != [before["statements"], before["missing"]]:
                    raise Bad("The text was changed during the check. Please check again.")
                accepted = [(p["statement"], p["text"]) for p in section["problems"] if p.get("accepted")]
                section.update(statements=checked["statements"], problems=[p | {"accepted": True} if (p["statement"], p["text"]) in accepted else p for p in problems], unchecked=False)
                section["approved"] = ready(section, plan)
            app.edit(doc_id, body.get("draft"), section_id, change)
            return next(s for s in show(app.draft(doc_id))["sections"] if s["id"] == section_id)
        return {"job": app.start(work)}

    async def consent_word(request):
        draft, review = app.draft(request.path_params["doc"]), request.query_params.get("copy") != "clean"
        template = app.templates()[draft["template"]]
        waiting = [s for s in draft["sections"] if not ready(s, template.section(s["id"]))]
        if not review and waiting:
            raise Bad(f"Every section must be approved, with no open notes. {len(waiting)} still waiting.")
        data = await run_in_threadpool(word_file, draft, template, review)
        return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        headers={"Content-Disposition": f'attachment; filename="consent form, {"review" if review else "clean"} copy.docx"'})

    async def job(request):
        found = app.jobs.get(request.path_params["job"])
        if not found:
            raise Bad("The app was restarted. Please try again.")
        return found | {"seconds": round(time.time() - found["started"]), "cost": round(cost(app.settings().llm, found["before"], METER.now()), 4)}

    return Starlette(routes=[
        Route("/", index), Route("/api/options", api(options)), Route("/api/documents", api(upload), methods=["POST"]),
        Route("/api/documents/{doc}", api(remove), methods=["DELETE"]), Route("/api/documents/{doc}/pages/{number:int}", api(page)),
        Route("/api/documents/{doc}/find", api(find), methods=["POST"]), Route("/api/documents/{doc}/answer", api(answer), methods=["POST"]),
        Route("/api/documents/{doc}/consent", api(consent)),
        Route("/api/documents/{doc}/consent/draft", api(consent_draft), methods=["POST"]), Route("/api/documents/{doc}/consent/word", api(consent_word)),
        Route("/api/documents/{doc}/consent/fields", api(consent_fields), methods=["PUT"]),
        Route("/api/documents/{doc}/consent/{section}", api(consent_edit), methods=["PUT"]),
        Route("/api/documents/{doc}/consent/{section}/check", api(consent_check), methods=["POST"]),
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
