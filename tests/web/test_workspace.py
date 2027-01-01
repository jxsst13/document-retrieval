"""Saved documents and drafts, and background jobs."""
import io
import threading
import time

import pytest
from docx import Document

from docretrieval.web import workspace
from docretrieval.web.routes import build
from docretrieval.web.workspace import Bad, Workspace
from helpers import ROOT, pdf


def test_a_broken_use_case_is_named(tmp_path):
    (tmp_path / "mine.toml").write_text('name = "Mine"')
    with pytest.raises(Exception, match="mine.toml"):
        build(ROOT / "settings.toml", tmp_path, tmp_path / "w")


@pytest.fixture
def space(tmp_path):
    return Workspace(ROOT / "settings.toml", ROOT / "use_cases", tmp_path, ROOT / "templates")


def finished(space, work):
    job = space.jobs[space.start(work)]
    for _ in range(200):
        if job["state"] != "running":
            return job
        time.sleep(.01)
    raise AssertionError("still running")


def test_use_cases_need_different_labels_and_at_least_one_file(tmp_path):
    with pytest.raises(Bad, match="No use case"):
        Workspace(ROOT / "settings.toml", tmp_path, tmp_path / "w", ROOT / "templates")
    (tmp_path / "two.toml").write_text('name = "Two"\n' + '[[question]]\nlabel = "a"\nask = "b"\n' * 2)
    with pytest.raises(Bad, match="two.toml has two questions"):
        Workspace(ROOT / "settings.toml", tmp_path, tmp_path / "w", ROOT / "templates")


def test_the_same_file_is_read_once(space, monkeypatch):
    data = pdf(["1 Risks", "The study drug can cause nausea and headache in some participants."])
    first = space.add("a.pdf", data)
    monkeypatch.setattr(workspace, "parse_many", None)
    assert space.add("b.pdf", data) == first and [d["id"] for d in space.documents()] == [first["id"]]


def test_a_word_file_has_no_pages_to_show(space):
    word = io.BytesIO()
    document = Document()
    document.add_heading("Risks")
    document.add_paragraph("The study drug can cause nausea and headache in some participants.")
    document.save(word)
    about = space.add("a.docx", word.getvalue())
    assert about["kind"] == "docx" and about["passages"] == 1
    with pytest.raises(Bad, match="PDF files only"):
        space.page(about["id"], 1)


def test_a_job_tells_mistakes_but_not_the_details_of_a_crash(space, capsys):
    def fail(error):
        def work(progress):
            raise error
        return work
    assert finished(space, lambda progress: progress("Half way") or 5)["result"] == 5
    assert finished(space, fail(Bad("Wrong file.")))["error"] == "Wrong file."
    crashed = finished(space, fail(KeyError("secret")))
    assert crashed["state"] == "failed" and "secret" not in crashed["error"] and "secret" in capsys.readouterr().err


def test_old_jobs_are_forgotten_but_never_a_running_one(space, monkeypatch):
    monkeypatch.setattr(workspace, "KEPT_JOBS", 2)
    go = threading.Event()
    slow = space.start(lambda progress: go.wait(5))
    for _ in range(5):
        finished(space, lambda progress: None)
    assert slow in space.jobs and len(space.jobs) <= 4
    go.set()


def test_only_the_newest_draft_can_be_edited(space, tmp_path):
    doc = "0" * 32
    (tmp_path / doc).mkdir()
    (tmp_path / doc / "about.json").write_text("{}")
    with pytest.raises(Bad, match="no draft yet"):
        space.draft(doc)
    for i in "12":
        space.save_draft(doc, {"id": i, "sections": [{"id": "risks", "n": 0}]}, new=True)
    assert space.edit(doc, "2", "risks", lambda s: s.update(n=1))["n"] == 1 and space.draft(doc)["sections"][0]["n"] == 1
    assert len(space.drafts(doc)) == 2                                  # drafting again keeps the older ones
    for draft, section, told in (("1", "risks", "newer draft"), ("2", "nowhere", "no such section")):
        with pytest.raises(Bad, match=told):
            space.edit(doc, draft, section, lambda s: None)


def test_a_number_from_the_page():
    assert workspace.number("", "x") is workspace.number(None, "x") is None and workspace.number("5", "x", int) == 5
    with pytest.raises(Bad, match="x is not a number"):
        workspace.number("five", "x")
