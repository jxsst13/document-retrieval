"""Templates, and the mistakes in them that are named."""
import pytest

from groundeddraft.drafting import template as templates
from helpers import ROOT, TEMPLATE


def test_mistakes_in_a_template_are_named(tmp_path):
    good = (ROOT / "templates/nih-lead-site.toml").read_text()
    for old, new, told in (('only_if = { payment = "paid" }', 'only_if = { payment = "maybe" }', "only_if"), ("{storage_time}", "{storage}", "storage"), ('from_sections = ["purpose"', 'from_sections = ["porpoise"', "porpoise")):
        assert old in good
        (tmp_path / "bad.toml").write_text(good.replace(old, new, 1))
        with pytest.raises(ValueError, match=told):
            templates.load(tmp_path / "bad.toml", ROOT / "rules")


@pytest.mark.parametrize("old, new, told", [
    ('style = "bullets"', 'style = "stars"', "paragraph or bullets"), ('\ndecided_by = "person"', '\ndecided_by = "nobody"', "decided_by"),
    ('kind = "consent-form"', 'kind = "poem"', "poem"), ('id = "risks"', 'id = "purpose"', "own id"), ('name = ', 'title = ', "name")])
def test_more_mistakes_are_named(tmp_path, old, new, told):
    good = (ROOT / "templates/nih-lead-site.toml").read_text()
    assert old in good
    (tmp_path / "bad.toml").write_text(good.replace(old, new, 1))
    with pytest.raises(ValueError, match="bad.toml is not a valid template.*" + told):
        templates.load(tmp_path / "bad.toml", ROOT / "rules")


def test_a_section_that_is_not_there():
    with pytest.raises(ValueError, match="no section 'nowhere'"):
        TEMPLATE.section("nowhere")
