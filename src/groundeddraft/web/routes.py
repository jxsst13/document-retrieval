"""What the page can ask for: the addresses for documents, evidence and jobs, and those of the consent form app. The list is at the end."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.routing import Route

from ..consent_form import routes as consent_form
from ..consent_form.drafts import Drafts
from ..models.llms import METER
from ..settings import EFFORTS, cost
from ..workspace import Bad, Workspace

MAX_BYTES = 100_000_000
MAX_QUESTIONS, MAX_QUESTION_CHARS = 40, 2000


def questions_of(body):
    given = body.get("questions")
    if not isinstance(given, dict) or not given or len(given) > MAX_QUESTIONS or not all(isinstance(q, str) and 0 < len(q.strip()) <= MAX_QUESTION_CHARS for q in given.values()):
        raise Bad(f"Pick or write 1 to {MAX_QUESTIONS} questions of up to {MAX_QUESTION_CHARS} characters.")
    return given


def page_text():
    """The page in one piece: the shared part, with the consent form's script in its place."""
    here = Path(__file__).parent
    return (here / "page.html").read_text(encoding="utf-8").replace(
        "// --- consent_form/page.js goes here ---\n", (here.parent / "consent_form/page.js").read_text(encoding="utf-8"))


def build(settings="settings.toml", use_cases="use_cases", folder="workspace", templates="templates"):
    workspace = Workspace(settings, use_cases, folder)
    drafts = Drafts(workspace, templates)

    def api(call):
        async def endpoint(request):
            # A page from elsewhere cannot send this header without asking first, so it cannot use the app behind your back.
            if request.method != "GET" and request.headers.get("x-groundeddraft") != "1":
                return JSONResponse({"error": "missing header"}, 403)
            try:
                result = await call(request)
            except (Bad, ValueError) as error:
                return JSONResponse({"error": str(error)}, 400)
            return result if isinstance(result, Response) else JSONResponse(result)
        return endpoint

    async def index(request):
        return HTMLResponse(page_text(), headers={
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src 'self' blob:; connect-src 'self'; form-action 'none'; frame-ancestors 'none'"})

    async def options(request):
        s = workspace.settings()
        tell = lambda models: [{"name": m.name, "model": m.model, "tokens": m.max_input_tokens, "effort": m.effort} for m in models.values()]
        limits = lambda name: {k: getattr(s.finder_for(name), k) for k in ("evidence_from", "unsure_from")}
        return {"decision": [m | limits(m["name"]) for m in tell(s.decision)], "llm": tell(s.llm), "use": {"decision": s.use_decision, "llm": s.use_llm},
                "efforts": EFFORTS, "use_cases": workspace.use_cases(), "documents": [d | {"consent": drafts.standing(d["id"])} for d in workspace.documents()],
                "templates": consent_form.options(drafts)}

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

    async def job(request):
        found = workspace.jobs.get(request.path_params["job"])
        if not found:
            raise Bad("The app was restarted. Please try again.")
        return found | {"seconds": round(time.time() - found["started"]), "cost": round(cost(workspace.settings().llm, found["before"], METER.now()), 4)}

    return Starlette(routes=[
        Route("/", index), Route("/api/options", api(options)), Route("/api/documents", api(upload), methods=["POST"]),
        Route("/api/documents/{doc}", api(remove), methods=["DELETE"]), Route("/api/documents/{doc}/pages/{number:int}", api(page)),
        Route("/api/documents/{doc}/find", api(find), methods=["POST"]), Route("/api/documents/{doc}/answer", api(answer), methods=["POST"]),
        *consent_form.routes(drafts, api),
        Route("/api/jobs/{job}", api(job))],
        middleware=[Middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])])
