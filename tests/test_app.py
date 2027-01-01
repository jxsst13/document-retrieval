"""The app with stand-ins for the models. Needs document-parser and starlette; skipped without them."""
import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
pytest.importorskip("document_parser")
pytest.importorskip("starlette")
from starlette.testclient import TestClient  # noqa: E402

from docretrieval.finding import finder  # noqa: E402
from docretrieval.web.routes import build  # noqa: E402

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


def fake(model, kind):
    if kind == "decision":
        return lambda text, questions: {k: .9 for k in questions}
    return lambda system, prompt, schema: {"statements": [{"text": "Nausea.", "passages": ["P0"]}], "missing": ""}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(finder, "built", fake)
    return TestClient(build(ROOT / "settings.toml", ROOT / "use_cases", tmp_path))


def done(client, reply):
    assert reply.status_code == 200, reply.text
    for _ in range(300):
        job = client.get("/api/jobs/" + reply.json()["job"]).json()
        if job["state"] != "running":
            return job
        time.sleep(.05)
    raise AssertionError("still running")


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


def test_a_broken_use_case_is_named(tmp_path):
    (tmp_path / "mine.toml").write_text('name = "Mine"')
    with pytest.raises(Exception, match="mine.toml"):
        build(ROOT / "settings.toml", tmp_path, tmp_path / "w")


def test_check_names_what_fails(monkeypatch, capsys):
    from docretrieval.web.app import check
    from docretrieval.settings import Settings, load
    s = load(ROOT / "settings.toml")
    monkeypatch.delenv("AZURE_DECISION_ENDPOINT", raising=False)
    check(Settings({"microsoft": s.decision["microsoft"]}, {}, s.finder, "microsoft", ""))
    assert "FAILED  decision microsoft: the Microsoft model needs its endpoint" in capsys.readouterr().out
