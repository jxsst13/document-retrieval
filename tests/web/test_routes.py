"""The app's addresses, asked as the page asks them, with stand-ins for the models."""
import json

import pytest
from starlette.testclient import TestClient

from groundeddraft.finding import finder
from groundeddraft.web import routes
from groundeddraft.web.routes import build
from helpers import OURS, ROOT, done, pdf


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


def test_the_page_is_sent_in_one_piece(client):
    page = client.get("/").text
    assert "async function consent()" in page and "goes here" not in page and "<title>GroundedDraft</title>" in page


def test_use_cases_and_no_keys_in_options(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "very-secret")
    options = client.get("/api/options")
    assert {c["id"]: len(c["questions"]) for c in options.json()["use_cases"]} == {"informed-consent": 9, "research-paper": 4} and "very-secret" not in options.text
    json.dumps(options.json())


def test_mistakes_in_a_request_are_explained(client, monkeypatch):
    assert "restarted" in client.get("/api/jobs/99").json()["error"]
    assert "No file" in client.post("/api/documents", data={"file": "text"}, headers=OURS).json()["error"]
    monkeypatch.setattr(routes, "MAX_BYTES", 10)
    assert "larger" in client.post("/api/documents", files={"file": ("a.pdf", b"x" * 50)}, headers=OURS).json()["error"]
