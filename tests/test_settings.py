"""settings.toml: what is read, and what is refused."""
from groundeddraft.settings import DraftingSettings, FinderSettings, ModelSettings, cost, load
from helpers import ROOT, raises


def test_settings_file(tmp_path):
    raises(ValueError, lambda: FinderSettings(evidence_from=.1, unsure_from=.5))
    (tmp_path / "s.toml").write_text('[use]\ndecision="a"\nllm="b"\n')
    assert "[decision.a]" in raises(ValueError, lambda: load(tmp_path / "s.toml"))


def test_wrong_values_are_refused_with_the_name_of_the_block():
    model = lambda **more: ModelSettings(**{"name": "mine", "provider": "gemini", "model": "m", "max_input_tokens": 30_000} | more)
    for wrong in ({"max_input_tokens": 999}, {"max_input_tokens": "many"}, {"price": [1]}, {"price": [1, -1]}, {"effort": "huge"}, {"max_questions": 0}, {"topics_per_request": -1}):
        assert raises(ValueError, lambda: model(**wrong)).startswith("mine: ")
    assert "unknown provider 'nobody'" in raises(ValueError, lambda: model(provider="nobody").build("llm"))
    for wrong in ({"ask": "Is it needed?"}, {"passage_chars": 10}, {"neighbours": -1}, {"chars_per_token": 0}):
        raises(ValueError, lambda: FinderSettings(**wrong))
    for wrong in ({"at_once": 0}, {"at_once": 21}, {"revisions": 6}, {"revisions": 1.5}):
        raises(ValueError, lambda: DraftingSettings(**wrong))


def test_the_key_and_limits_reach_the_model(monkeypatch):
    monkeypatch.setenv("MY_KEY", "secret")
    model = ModelSettings("mine", "openai", "m", 30_000, endpoint="http://localhost/v1", key_env="MY_KEY", tokens_per_minute=500, effort="low").build("llm")
    assert (model.key, model.pace.per_minute, model.effort, model.url) == ("secret", 500, "low", "http://localhost/v1/chat/completions")


def test_drafting_names_real_models_also_under_its_old_name(tmp_path):
    file, good = tmp_path / "s.toml", (ROOT / "settings.toml").read_text()
    assert "[drafting]" in good
    file.write_text(good.replace("[drafting]", '[consent]\nwriter = "sonnet"'))
    assert load(file).drafting.writer == "sonnet"
    file.write_text(good.replace("[drafting]", '[drafting]\nchecker = "nobody"'))
    assert "[llm.nobody]" in raises(ValueError, lambda: load(file))


def test_cost_counts_only_models_with_a_price():
    models = {"a": ModelSettings("a", "gemini", "one", 30_000, price=(1, 10)), "b": ModelSettings("b", "gemini", "two", 30_000)}
    assert cost(models, {"one": (1_000_000, 0)}, {"one": (3_000_000, 100_000), "two": (9, 9), "gone": (9, 9)}) == 3
