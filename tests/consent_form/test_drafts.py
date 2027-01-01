"""Saved drafts of a consent form."""
import pytest

from groundeddraft.consent_form.drafts import Drafts
from groundeddraft.workspace import Bad, Workspace
from helpers import ROOT


def test_only_the_newest_draft_can_be_edited(tmp_path):
    drafts, doc = Drafts(Workspace(ROOT / "settings.toml", ROOT / "use_cases", tmp_path), ROOT / "templates"), "0" * 32
    (tmp_path / doc).mkdir()
    (tmp_path / doc / "about.json").write_text("{}")
    with pytest.raises(Bad, match="no draft yet"):
        drafts.newest(doc)
    for i in "12":
        drafts.save(doc, {"id": i, "sections": [{"id": "risks", "n": 0}]}, new=True)
    assert drafts.edit(doc, "2", "risks", lambda s: s.update(n=1))["n"] == 1 and drafts.newest(doc)["sections"][0]["n"] == 1
    assert len(drafts.files(doc)) == 2                                  # drafting again keeps the older ones
    for draft, section, told in (("1", "risks", "newer draft"), ("2", "nowhere", "no such section")):
        with pytest.raises(Bad, match=told):
            drafts.edit(doc, draft, section, lambda s: None)
