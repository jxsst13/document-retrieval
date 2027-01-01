"""What the page can ask for: every address, the check of what was sent, and the reply. The list of addresses is at the end."""
from __future__ import annotations

import copy
import shutil
import time
from pathlib import Path

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.routing import Route

from ..drafting.word import document as word_file
from ..models.llms import METER
from ..settings import EFFORTS, cost
from .edits import edited, ready, shown_draft
from .workspace import Bad, Workspace

MAX_BYTES = 100_000_000
MAX_QUESTIONS, MAX_QUESTION_CHARS = 40, 2000


def questions_of(body):
    given = body.get("questions")
    if not isinstance(given, dict) or not given or len(given) > MAX_QUESTIONS or not all(isinstance(q, str) and 0 < len(q.strip()) <= MAX_QUESTION_CHARS for q in given.values()):
        raise Bad(f"Pick or write 1 to {MAX_QUESTIONS} questions of up to {MAX_QUESTION_CHARS} characters.")
    return given


def build(settings="settings.toml", use_cases="use_cases", folder="workspace", templates="templates"):
    workspace = Workspace(settings, use_cases, folder, templates)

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
        s = workspace.settings()
        tell = lambda models: [{"name": m.name, "model": m.model, "tokens": m.max_input_tokens, "effort": m.effort} for m in models.values()]
        limits = lambda name: {k: getattr(s.finder_for(name), k) for k in ("evidence_from", "unsure_from")}
        return {"decision": [m | limits(m["name"]) for m in tell(s.decision)], "llm": tell(s.llm), "use": {"decision": s.use_decision, "llm": s.use_llm},
                "efforts": EFFORTS, "use_cases": workspace.use_cases(), "documents": workspace.documents(),
                "templates": [{"id": t.id, "name": t.name, "fields": t.fields, "sections": [{"id": s.id, "blanks": s.blanks} for s in t.sections]} for t in workspace.templates().values()]}

    async def upload(request):
        if int(request.headers.get("content-length") or 0) > MAX_BYTES:
            raise Bad("The file is larger than 100 MB.")
        async with request.form() as form:
            file = form.get("file")
            if not hasattr(file, "read"):
                raise Bad("No file was sent.")
            name, data = file.filename or "document", await file.read()
        return {"job": workspace.start(lambda progress: progress("Reading the document") or workspace.add(name, data))}

    async def remove(request):
        await run_in_threadpool(shutil.rmtree, workspace.path(request.path_params["doc"]))
        return {}

    async def page(request):
        data, width, height = await run_in_threadpool(workspace.page, request.path_params["doc"], request.path_params["number"])
        return Response(data, media_type="image/jpeg", headers={"X-Page-Size": f"{width} {height}", "Cache-Control": "private, max-age=3600"})

    async def find(request):
        body, doc_id = await request.json(), request.path_params["doc"]
        questions, finder = questions_of(body), workspace.finder(doc_id, body)
        return {"job": workspace.start(lambda progress: finder.find(workspace.parsed(doc_id), questions, progress))}

    async def answer(request):
        """Finds first: with the cache that costs nothing, and the evidence cannot be tampered with on the way."""
        body, doc_id = await request.json(), request.path_params["doc"]
        questions, finder = questions_of(body), workspace.finder(doc_id, body)

        def work(progress):
            doc = workspace.parsed(doc_id)
            found = finder.find(doc, questions, progress)["questions"]
            out = {}
            for n, (name, result) in enumerate(found.items(), 1):
                progress(f"LLM: writing answer {n} of {len(found)}")
                out[name] = finder.answer(doc, result["question"], result)
            return out
        return {"job": workspace.start(work)}

    async def consent_draft(request):
        body, doc_id = await request.json(), request.path_params["doc"]
        form, group, title = workspace.form(doc_id, body, body.get("template")), body.get("group") or "", body.get("title") or ""
        if not all(isinstance(t, str) and len(t) <= MAX_QUESTION_CHARS for t in (group, title)):
            raise Bad(f"The description and the title can have up to {MAX_QUESTION_CHARS} characters.")

        def work(progress):
            draft = form.draft(workspace.parsed(doc_id), group, title=title, progress=progress)
            return show(workspace.save_draft(doc_id, draft | {"id": str(time.time_ns())}, new=True))
        return {"job": workspace.start(work)}

    def show(draft):
        return shown_draft(draft, workspace.templates()[draft["template"]])

    async def consent(request):
        return show(workspace.draft(request.path_params["doc"])) if workspace.drafts(request.path_params["doc"]) else {}

    async def consent_edit(request):
        body, doc_id, section_id = await request.json(), request.path_params["doc"], request.path_params["section"]
        plan = workspace.templates()[workspace.draft(doc_id)["template"]].section(section_id)
        await run_in_threadpool(workspace.edit, doc_id, body.get("draft"), section_id, lambda s: edited(s, body, plan))
        return next(s for s in show(workspace.draft(doc_id))["sections"] if s["id"] == section_id)

    async def consent_fields(request):
        """Names, telephone numbers and other facts of the site: typed once, used in every section. -> the whole draft"""
        body, doc_id = await request.json(), request.path_params["doc"]
        given, known = body.get("fields"), workspace.templates()[workspace.draft(doc_id)["template"]].fields
        if not isinstance(given, dict) or not all(k in known and isinstance(v, str) and len(v) <= 5000 for k, v in given.items()):
            raise Bad("The site details do not have the expected form.")

        def save():
            with workspace.draft_lock:
                draft = workspace.draft(doc_id)
                if draft["id"] != body.get("draft"):
                    raise Bad("There is a newer draft. Reload the page to see it.")
                draft["fields"] = draft.get("fields", {}) | {k: " ".join(v.split()) for k, v in given.items()}
                return workspace.save_draft(doc_id, draft)
        return show(await run_in_threadpool(save))

    async def consent_check(request):
        """Checks a section as it reads now. Problems that a person accepted stay accepted while their text is the same."""
        body, doc_id, section_id = await request.json(), request.path_params["doc"], request.path_params["section"]
        before = workspace.edit(doc_id, body.get("draft"), section_id, lambda s: None)
        draft = workspace.draft(doc_id)
        form, plan = workspace.form(doc_id, body, draft["template"]), workspace.templates()[draft["template"]].section(section_id)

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
            workspace.edit(doc_id, body.get("draft"), section_id, change)
            return next(s for s in show(workspace.draft(doc_id))["sections"] if s["id"] == section_id)
        return {"job": workspace.start(work)}

    async def consent_word(request):
        draft, review = workspace.draft(request.path_params["doc"]), request.query_params.get("copy") != "clean"
        template = workspace.templates()[draft["template"]]
        waiting = [s for s in draft["sections"] if not ready(s, template.section(s["id"]))]
        if not review and waiting:
            raise Bad(f"Every section must be approved, with no open notes. {len(waiting)} still waiting.")
        data = await run_in_threadpool(word_file, draft, template, review)
        return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        headers={"Content-Disposition": f'attachment; filename="consent form, {"review" if review else "clean"} copy.docx"'})

    async def job(request):
        found = workspace.jobs.get(request.path_params["job"])
        if not found:
            raise Bad("The app was restarted. Please try again.")
        return found | {"seconds": round(time.time() - found["started"]), "cost": round(cost(workspace.settings().llm, found["before"], METER.now()), 4)}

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
