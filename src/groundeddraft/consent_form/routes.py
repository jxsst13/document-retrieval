"""The addresses of the consent form app, all under /api/documents/{doc}/consent. The list is at the end."""
from __future__ import annotations

import copy
import time

from starlette.concurrency import run_in_threadpool
from starlette.responses import Response
from starlette.routing import Route

from ..drafting.word import document as word_file
from ..workspace import Bad
from .edits import edited, ready, shown_draft

MAX_CHARS = 2000                    # of the description of the reader, and of the title


def options(drafts):
    """What the page must know about each template."""
    return [{"id": t.id, "name": t.name, "fields": [{"id": f, "label": label, "group": t.groups.get(f, ""), "always": f in {name for _, name in t.cover}} for f, label in t.fields.items()],
             "sections": [{"id": s.id, "blanks": s.blanks} for s in t.sections]} for t in drafts.templates().values()]


def routes(drafts, api):
    """drafts: a Drafts. api: turns a function of this file into one that answers a request, see web/routes.py."""
    workspace = drafts.workspace

    async def draft(request):
        body, doc_id = await request.json(), request.path_params["doc"]
        drafter, group, title = drafts.drafter(doc_id, body, body.get("template")), body.get("group") or "", body.get("title") or ""
        if not all(isinstance(t, str) and len(t) <= MAX_CHARS for t in (group, title)):
            raise Bad(f"The description and the title can have up to {MAX_CHARS} characters.")

        def work(progress):
            draft = drafter.draft(workspace.parsed(doc_id), group, title=title, progress=progress)
            return show(drafts.save(doc_id, draft | {"id": str(time.time_ns())}, new=True))
        return {"job": workspace.start(work)}

    def show(draft):
        return shown_draft(draft, drafts.templates()[draft["template"]])

    async def newest(request):
        return show(drafts.newest(request.path_params["doc"])) if drafts.files(request.path_params["doc"]) else {}

    async def edit(request):
        body, doc_id, section_id = await request.json(), request.path_params["doc"], request.path_params["section"]
        plan = drafts.templates()[drafts.newest(doc_id)["template"]].section(section_id)
        await run_in_threadpool(drafts.edit, doc_id, body.get("draft"), section_id, lambda s: edited(s, body, plan))
        return next(s for s in show(drafts.newest(doc_id))["sections"] if s["id"] == section_id)

    async def fields(request):
        """Names, telephone numbers and other facts of the site: typed once, used in every section. -> the whole draft"""
        body, doc_id = await request.json(), request.path_params["doc"]
        given, known = body.get("fields"), drafts.templates()[drafts.newest(doc_id)["template"]].fields
        if not isinstance(given, dict) or not all(k in known and isinstance(v, str) and len(v) <= 5000 for k, v in given.items()):
            raise Bad("The site details do not have the expected form.")

        def save():
            with drafts.lock:
                draft = drafts.newest(doc_id)
                if draft["id"] != body.get("draft"):
                    raise Bad("There is a newer draft. Copy the text you still need from here, then reload the page.")
                draft["fields"] = draft.get("fields", {}) | {k: " ".join(v.split()) for k, v in given.items()}
                return drafts.save(doc_id, draft)
        return show(await run_in_threadpool(save))

    async def check(request):
        """Checks a section as it reads now. Problems that a person accepted stay accepted while their text is the same."""
        body, doc_id, section_id = await request.json(), request.path_params["doc"], request.path_params["section"]
        before = drafts.edit(doc_id, body.get("draft"), section_id, lambda s: None)
        draft = drafts.newest(doc_id)
        drafter, plan = drafts.drafter(doc_id, body, draft["template"]), drafts.templates()[draft["template"]].section(section_id)

        def work(progress):
            progress("Checking the section")
            checked = copy.deepcopy(before)             # the check may add citations
            problems = drafter.check(checked, draft["group"])

            def change(section):
                if [section["statements"], section["missing"]] != [before["statements"], before["missing"]]:
                    raise Bad("The text was changed during the check. Please check again.")
                accepted = [(p["statement"], p["text"]) for p in section["problems"] if p.get("accepted")]
                section.update(statements=checked["statements"], problems=[p | {"accepted": True} if (p["statement"], p["text"]) in accepted else p for p in problems], unchecked=False)
                section["approved"] = ready(section, plan)
            drafts.edit(doc_id, body.get("draft"), section_id, change)
            return next(s for s in show(drafts.newest(doc_id))["sections"] if s["id"] == section_id)
        return {"job": workspace.start(work)}

    async def word(request):
        draft, review = drafts.newest(request.path_params["doc"]), request.query_params.get("copy") != "clean"
        template = drafts.templates()[draft["template"]]
        waiting = [s for s in draft["sections"] if not ready(s, template.section(s["id"]))]
        if not review and waiting:
            raise Bad(f"Every section must be approved, with no open notes. {len(waiting)} still waiting.")
        data = await run_in_threadpool(word_file, draft, template, review)
        return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        headers={"Content-Disposition": f'attachment; filename="consent form, {"review" if review else "clean"} copy.docx"'})

    at = "/api/documents/{doc}/consent"
    return [Route(at, api(newest)), Route(at + "/draft", api(draft), methods=["POST"]), Route(at + "/word", api(word)),
            Route(at + "/fields", api(fields), methods=["PUT"]), Route(at + "/{section}", api(edit), methods=["PUT"]),
            Route(at + "/{section}/check", api(check), methods=["POST"])]
