"""Starting the app, and --check."""
from docretrieval.settings import Settings, load
from docretrieval.web.app import check
from helpers import ROOT


def test_check_names_what_fails(monkeypatch, capsys):
    s = load(ROOT / "settings.toml")
    monkeypatch.delenv("AZURE_DECISION_ENDPOINT", raising=False)
    check(Settings({"microsoft": s.decision["microsoft"]}, {}, s.finder, "microsoft", ""))
    assert "FAILED  decision microsoft: the Microsoft model needs its endpoint" in capsys.readouterr().out
