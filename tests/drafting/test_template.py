"""Templates, and the mistakes in them that are named."""
import pytest

from docretrieval.drafting import template as templates
from helpers import ROOT


def test_mistakes_in_a_template_are_named(tmp_path):
    good = (ROOT / "templates/nih-lead-site.toml").read_text()
    for old, new, told in (('only_if = { payment = "paid" }', 'only_if = { payment = "maybe" }', "only_if"), ("{storage_time}", "{storage}", "storage"), ('from_sections = ["purpose"', 'from_sections = ["porpoise"', "porpoise")):
        assert old in good
        (tmp_path / "bad.toml").write_text(good.replace(old, new, 1))
        with pytest.raises(ValueError, match=told):
            templates.load(tmp_path / "bad.toml", ROOT / "rules")
