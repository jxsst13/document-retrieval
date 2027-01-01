"""settings.toml: what is read, and what is refused."""
from docretrieval.settings import FinderSettings, load
from helpers import raises


def test_settings_file(tmp_path):
    raises(ValueError, lambda: FinderSettings(evidence_from=.1, unsure_from=.5))
    (tmp_path / "s.toml").write_text('[use]\ndecision="a"\nllm="b"\n')
    assert "[decision.a]" in raises(ValueError, lambda: load(tmp_path / "s.toml"))
