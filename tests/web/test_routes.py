"""The app's addresses, asked as the page asks them, with stand-ins for the models."""
import io
import json
import time
from dataclasses import replace

import pytest
from docx import Document
from starlette.testclient import TestClient

from docretrieval.drafting.checker import Checker
from docretrieval.drafting.drafter import Drafter
from docretrieval.finding import finder
from docretrieval.web import routes, workspace
from docretrieval.web.routes import build
from helpers import KIND, OURS, PASSAGES, RISKS, ROOT, TEMPLATE, Writer, done, judge, kinds, pdf, saved


def fake(model, kind):
    if kind == "decision":
        return lambda text, questions: {k: .9 for k in questions}
    return lambda system, prompt, schema: {"statements": [{"text": "Nausea.", "passages": ["P0"]}], "missing": ""}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(finder, "built", fake)
    return TestClient(build(ROOT / "settings.toml", ROOT / "use_cases", tmp_path))


def test_upload_find_answer_remove(client, tmp_path):
    data = pdf(["1 Risks", "The study drug can cause nausea and headache in some participants.", "Rarely, serious allergic reactions happened."])
    about = done(client, client.post("/api/documents", files={"file": ("a.pdf", data)}, headers=OURS))["result"]
    url, ask = f"/api/documents/{about['id']}", {"questions": {"risks": "What are the risks?"}}
    found = done(client, client.post(url + "/find", json=ask, headers=OURS))["result"]
    assert found["questions"]["risks"]["passages"][0]["verdict"] == "evidence" and found["passages"]["P0"]["places"]
    answer = done(client, client.post(url + "/answer", json=ask, headers=OURS))["result"]
    assert answer["risks"]["statements"] == [{"text": "Nausea.", "passages": ["P0"]}]
    page = client.get(url + "/pages/1")
    assert page.headers["content-type"] == "image/jpeg" and page.headers["x-page-size"].split()[0] == "612.0"
    assert client.get(url + "/pages/9").status_code == 400
    assert client.delete(url, headers=OURS).status_code == 200 and not (tmp_path / about["id"]).exists()
    assert client.get("/api/options").json()["documents"] == []


def test_refuses_what_it_should(client):
    assert client.post("/api/documents", files={"file": ("a.pdf", b"x")}).status_code == 403          # another web page
    assert client.get("/", headers={"host": "evil.example"}).status_code == 400
    assert "neither" in done(client, client.post("/api/documents", files={"file": ("a.pdf", b"hello")}, headers=OURS))["error"]
    assert done(client, client.post("/api/documents", files={"file": ("a.pdf", b"%PDF-1.4 broken")}, headers=OURS))["state"] == "failed"
    assert "No text" in done(client, client.post("/api/documents", files={"file": ("a.pdf", pdf([]))}, headers=OURS))["error"]
    assert client.delete("/api/documents/..%2f..", headers=OURS).status_code in (400, 404)
    assert client.post("/api/documents/" + "0" * 32 + "/find", json={"questions": {"a": "b"}}, headers=OURS).status_code == 400


def test_use_cases_and_no_keys_in_options(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "very-secret")
    options = client.get("/api/options")
    assert {c["id"]: len(c["questions"]) for c in options.json()["use_cases"]} == {"informed-consent": 9, "research-paper": 4} and "very-secret" not in options.text
    json.dumps(options.json())


def test_edits_and_word_in_the_app(tmp_path, monkeypatch):
    doc = "0" * 32
    (tmp_path / doc / "consent").mkdir(parents=True)
    (tmp_path / doc / "about.json").write_text("{}")
    (tmp_path / doc / "parsed.json").write_text("{}")
    (tmp_path / doc / "consent/1.json").write_text(json.dumps(saved()))
    monkeypatch.setattr(workspace.Drafter, "from_settings", classmethod(lambda cls, *a, **k: cls(None, TEMPLATE, None, Checker(judge, KIND))))
    web = TestClient(routes.build(ROOT / "settings.toml", ROOT / "use_cases", tmp_path, ROOT / "templates"), headers={"X-Section-Finder": "1"})
    at = f"/api/documents/{doc}/consent"
    assert web.get(at).json()["group"] == "Patients: adults"
    assert web.get(at + "/word?copy=clean").status_code == 400
    s = web.put(at + "/risks", json={"draft": "1", "texts": {"S1": "You will have 7 visits.", "S2": " "}, "answers": {"privacy": "Ask us."}, "cites": {"S1": []}}).json()
    assert [(x["text"], x["edited"], x["cites"]) for x in s["statements"]] == [("You will have 7 visits.", True, ["P7.1"])] and s["unchecked"]
    assert web.put(at + "/risks", json={"draft": "0"}).status_code == 400

    def check():
        job = web.post(at + "/risks/check", json={"draft": "1"}).json()["job"]
        while (now := web.get(f"/api/jobs/{job}").json())["state"] == "running":
            time.sleep(.02)
        return now["result"]
    s = check()
    assert kinds(s["problems"]) == ["number"] and not s["unchecked"]
    assert not web.put(at + "/risks", json={"draft": "1", "approved": True}).json()["approved"]          # a note is open
    web.put(at + "/risks", json={"draft": "1", "accepted": [["S1", s["problems"][0]["text"]]]})
    assert check()["problems"][0]["accepted"]
    assert web.put(at + "/risks", json={"draft": "1", "approved": True}).json()["approved"]
    clean = web.get(at + "/word?copy=clean")
    assert clean.status_code == 200 and "Ask us." in [p.text for p in Document(io.BytesIO(clean.content)).paragraphs]
    assert web.put(at + "/fields", json={"draft": "1", "fields": {"pi": "Dr. Lee"}}).json()["fields"] == {"pi": "Dr. Lee"}
    assert web.put(at + "/fields", json={"draft": "1", "fields": {"made_up": "x"}}).status_code == web.put(at + "/risks", json={"draft": "1", "choices": {"risks": "x"}}).status_code == 400
    assert web.put(at + "/risks", json={"draft": "1", "texts": {}}, headers={"X-Section-Finder": ""}).status_code == 403


def test_a_draft_is_made_saved_and_shown(client, monkeypatch, tmp_path):
    made = Drafter(None, TEMPLATE, Writer(True), Checker(judge, KIND))
    made.evidence = lambda *a: (PASSAGES, [])
    monkeypatch.setattr(workspace.Drafter, "from_settings", classmethod(lambda cls, *a, **k: made))
    made.template = replace(TEMPLATE, sections=(RISKS,))
    client = TestClient(build(ROOT / "settings.toml", ROOT / "use_cases", tmp_path, ROOT / "templates"), headers=OURS)
    data = pdf(["1 Risks", "The study drug can cause nausea and headache in some participants."])
    url = "/api/documents/" + done(client, client.post("/api/documents", files={"file": ("a.pdf", data)}))["result"]["id"] + "/consent"
    assert client.get(url).json() == {} and client.get(url + "/word").status_code == 400
    ask = {"template": TEMPLATE.id, "group": "Patients", "title": "A study"}
    first, second = (done(client, client.post(url + "/draft", json=ask))["result"] for _ in (1, 2))
    assert first["sections"][0]["statements"][0]["text"] == "You will have 3 visits." and "rounds" not in first["sections"][0]
    assert client.get(url).json()["id"] == second["id"] != first["id"]
    assert client.put(url + "/risks", json={"draft": first["id"], "texts": {}}).status_code == 400                   # the older draft is closed
    review = client.get(url + "/word")
    assert "review copy.docx" in review.headers["content-disposition"] and Document(io.BytesIO(review.content)).paragraphs
    for wrong in ({"template": "nowhere"}, {"title": "x" * 2001}, {"group": 5}):
        assert client.post(url + "/draft", json=ask | wrong).status_code == 400


def test_mistakes_in_a_request_are_explained(client, monkeypatch):
    assert "restarted" in client.get("/api/jobs/99").json()["error"]
    assert "No file" in client.post("/api/documents", data={"file": "text"}, headers=OURS).json()["error"]
    monkeypatch.setattr(routes, "MAX_BYTES", 10)
    assert "larger" in client.post("/api/documents", files={"file": ("a.pdf", b"x" * 50)}, headers=OURS).json()["error"]
