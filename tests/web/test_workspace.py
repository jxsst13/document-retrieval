"""Saved documents and drafts, and background jobs."""
import pytest

from docretrieval.web.routes import build
from helpers import ROOT


def test_a_broken_use_case_is_named(tmp_path):
    (tmp_path / "mine.toml").write_text('name = "Mine"')
    with pytest.raises(Exception, match="mine.toml"):
        build(ROOT / "settings.toml", tmp_path, tmp_path / "w")
