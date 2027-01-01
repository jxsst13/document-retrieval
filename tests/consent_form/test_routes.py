"""The addresses of the consent form app, asked as the page asks them, with stand-ins for the models."""
import io
import json
import time
from dataclasses import replace

from docx import Document
from starlette.testclient import TestClient

from groundeddraft.consent_form import drafts
from groundeddraft.drafting.checker import Checker
from groundeddraft.drafting.drafter import Drafter
from groundeddraft.web.routes import build
from helpers import KIND, OURS, PASSAGES, RISKS, ROOT, TEMPLATE, Writer, done, judge, kinds, pdf, saved


def test_edits_and_word_in_the_app(tmp_path, monkeypatch):
    doc = "0" * 32
    (tmp_path / doc / "consent").mkdir(parents=True)
    (tmp_path / doc / "about.json").write_text(json.dumps({"id": doc, "added": 1}))
    (tmp_path / doc / "parsed.json").write_text("{}")
    (tmp_path / doc / "consent/1.json").write_text(json.dumps(saved()))
    monkeypatch.setattr(drafts.Drafter, "from_settings", classmethod(lambda cls, *a, **k: cls(None, TEMPLATE, None, Checker(judge, KIND))))
    web = TestClient(build(ROOT / "settings.toml", ROOT / "use_cases", tmp_path, ROOT / "templates"), headers={"X-GroundedDraft": "1"})
    at = f"/api/documents/{doc}/consent"
    assert web.get(at).json()["group"] == "Patients: adults"
    assert web.get(at + "/word?copy=clean").status_code == 400
    options = web.get("/api/options").json()
    assert options["documents"][0]["consent"]["sections"] == len(saved()["sections"]) and options["documents"][0]["consent"]["approved"] == 0
    assert {f["id"]: f["always"] for f in options["templates"][0]["fields"]}["product"] is False and all(f["group"] for f in options["templates"][0]["fields"])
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
    assert web.put(at + "/risks", json={"draft": "1", "texts": {}}, headers={"X-GroundedDraft": ""}).status_code == 403


def test_a_draft_is_made_saved_and_shown(tmp_path, monkeypatch):
    made = Drafter(None, TEMPLATE, Writer(True), Checker(judge, KIND))
    made.evidence = lambda *a: (PASSAGES, [])
    monkeypatch.setattr(drafts.Drafter, "from_settings", classmethod(lambda cls, *a, **k: made))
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
