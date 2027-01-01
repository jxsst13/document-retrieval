"""The page that lists all rules."""
from groundeddraft.drafting import overview
from helpers import ROOT


def test_the_page_with_all_rules_is_up_to_date():
    assert (ROOT / "rules/README.md").read_text(encoding="utf-8") == overview.current(), "run: uv run python -m groundeddraft.drafting.overview"
