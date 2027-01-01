"""Starting the app, and --check."""
from starlette.testclient import TestClient

from groundeddraft.settings import FinderSettings, ModelSettings, Settings, load
from groundeddraft.web import app
from groundeddraft.web.app import check
from helpers import ROOT


def test_check_names_what_fails(monkeypatch, capsys):
    s = load(ROOT / "settings.toml")
    monkeypatch.delenv("AZURE_DECISION_ENDPOINT", raising=False)
    check(Settings({"microsoft": s.decision["microsoft"]}, {}, s.finder, "microsoft", ""))
    assert "FAILED  decision microsoft: the Microsoft model needs its endpoint" in capsys.readouterr().out


def test_check_asks_each_model_once_and_skips_the_local_one(monkeypatch, capsys):
    replies = {"decision": lambda text, questions: {"a": .9}, "llm": lambda system, prompt, schema: {"yes": True}}
    monkeypatch.setattr(ModelSettings, "build", lambda self, kind: replies[kind])
    decision = {"near": ModelSettings("near", "strands", "m", 4096), "far": ModelSettings("far", "gemini", "m", 30_000)}
    check(Settings(decision, {"writer": ModelSettings("writer", "gemini", "m", 30_000)}, FinderSettings(), "far", "writer"))
    out = capsys.readouterr().out
    assert "works   decision far: answered 0.9" in out and "works   llm writer: answered True" in out and "near" not in out


def test_the_app_starts_on_this_computer_only(monkeypatch, tmp_path):
    started = []
    monkeypatch.setattr(app.uvicorn, "run", lambda web, **how: started.append((web, how)))
    files = ["--settings", str(ROOT / "settings.toml"), "--use-cases", str(ROOT / "use_cases"), "--templates", str(ROOT / "templates"), "--folder", str(tmp_path)]
    monkeypatch.setattr("sys.argv", ["groundeddraft", "--port", "9000", *files])
    app.main()
    (web, how), = started
    assert (how["host"], how["port"]) == ("127.0.0.1", 9000) and TestClient(web).get("/").status_code == 200
    checked = []
    monkeypatch.setattr(app, "check", checked.append)
    monkeypatch.setattr("sys.argv", ["groundeddraft", "--check", *files])
    app.main()
    assert len(checked) == len(started) == 1
