"""What several tests share: a small protocol, and stand-ins for the models. No test needs a key or asks a real model."""
import json
import time
from pathlib import Path

from docretrieval.drafting import template as templates
from docretrieval.drafting.checker import Checker
from docretrieval.drafting.drafter import Drafter
from docretrieval.models.http import TooLong
from docretrieval.settings import ModelSettings

ROOT = Path(__file__).resolve().parent.parent

# --- finding ---

DOC = json.loads((ROOT / "data/NCT05035082.json").read_text())
DECISION = ModelSettings("d", "microsoft", "m", 30_000)
LLM = ModelSettings("l", "anthropic", "claude-sonnet-5-6", 100_000)
Q = {"risks": "What are the risks?", "purpose": "Why is it done?"}


def raises(kind, call):
    try:
        call()
    except kind as error:
        return str(error)
    raise AssertionError(f"no {kind.__name__}")


class Scorer:
    """0.9 for passage 3, 0.3 for 10 and 11, 0.01 for the rest."""

    def __init__(self, limit=None):
        self.sent, self.limit = [], limit

    def __call__(self, text, questions):
        size = (len(text) + sum(map(len, questions.values()))) / 4
        if self.limit and size > self.limit:
            raise TooLong("too long")
        self.sent.append((size, len(questions)))
        return {k: {"3": .9, "10": .3, "11": .3}.get(k.split("/")[1], .01) for k in questions}


def writer(system, prompt, schema):
    if "statements" in schema["properties"]:
        return {"statements": [{"text": "a", "passages": ["P3", "P999", "P3"]}, {"text": "b", "passages": []}], "missing": ""}
    return {k: k == "P10" for k in schema["required"]}


# --- drafting ---

TEMPLATE = templates.load(ROOT / "templates/nih-lead-site.toml")
RISKS, PURPOSE = TEMPLATE.section("risks"), TEMPLATE.section("purpose")
KIND = TEMPLATE.kind
PASSAGES = {"P7": {"heading": "Visits", "page": 4, "places": [], "text": "Subjects will attend three visits at the study clinic. Each visit takes 45 minutes of time."},
            "P9": {"heading": "Risks", "page": 6, "places": [], "text": "Mild pain is rare during the grip test. The grip test is optional for all of the subjects."}}


def statement(i="S1", text="You will have 3 visits.", cites=("P7.1",), block="risks", group="Visits"):
    return {"id": i, "block": block, "group": group, "text": text, "cites": list(cites)}


def judge(system, prompt, schema, **wrong):
    """Approves everything, except what `wrong` says."""
    parts = schema["properties"]
    return {"statements": {i: {"problem": wrong.get(i, ""), "detail": "", "where": [], "must_fix": i not in wrong.get("small", ()), "supported": i not in wrong, "also": wrong.get("also", [])} for i in parts["statements"]["required"]},
            "rules": {r: {"problem": wrong.get(r, ""), "detail": "", "where": [], "must_fix": r not in wrong.get("small", ()), "points": wrong.get("points", []), "verdict": "not_met" if r in wrong else "met", "statements": []} for r in parts["rules"]["required"]},
            "omissions": [{"detail": "", "where": [], "must_fix": True} | o for o in wrong.get("omissions", [])], "repeats": wrong.get("repeats", [])}


def kinds(problems):
    return sorted(p["kind"] for p in problems)


class Writer:
    """Writes a wrong number first. `fixes`: whether a revision puts it right."""
    model = None

    def __init__(self, fixes):
        self.fixes, self.asked = fixes, []

    def __call__(self, system, prompt, schema):
        self.asked.append(schema)
        good = {"group": "Visits", "text": "You will have 3 visits.", "cites": ["P7.1", "P1.1"]}
        if "statements" in schema["properties"]:
            return {"statements": [{**good, "block": "risks", "text": "You will have 9 visits."}, {**good, "block": "risks", "group": "Grip test", "text": "It may hurt.", "cites": ["P9.1"]}],
                    "missing": ["privacy", "made up"]}
        return {"replace": {i: [good if self.fixes else {**good, "text": "You will have 8 visits."}] for i in schema["properties"]["replace"]["required"]}, "add": [], "missing": ["privacy"]}


def saved():
    return {"id": "1", "template": TEMPLATE.id, "title": "A study", "group": "Patients: adults", "reading_grade": 8, "sections": [
        Drafter(None, TEMPLATE, Writer(False), Checker(judge, KIND), 0).section(RISKS, PASSAGES, "patients") | {"warnings": []}]}


def pick(**options):
    return {b: {"option": o, "by": "person", "cites": []} for b, o in options.items()}


# --- the app ---

OURS = {"X-Section-Finder": "1"}


def pdf(lines):
    """A one-page PDF with one line of text per item."""
    text = "BT /F1 11 Tf 72 720 Td 16 TL " + " ".join(f"({line}) Tj T*" for line in lines) + " ET"
    objects = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
               "<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
               f"<</Length {len(text)}>>stream\n{text}\nendstream", "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, places = b"%PDF-1.4\n", []
    for n, body in enumerate(objects, 1):
        places.append(len(out))
        out += f"{n} 0 obj{body}endobj\n".encode()
    table = "".join(f"{p:010} 00000 n \n" for p in places)
    return out + f"xref\n0 6\n0000000000 65535 f \n{table}trailer<</Size 6/Root 1 0 R>>\nstartxref\n{len(out)}\n%%EOF".encode()


def done(client, reply):
    assert reply.status_code == 200, reply.text
    for _ in range(300):
        job = client.get("/api/jobs/" + reply.json()["job"]).json()
        if job["state"] != "running":
            return job
        time.sleep(.05)
    raise AssertionError("still running")
