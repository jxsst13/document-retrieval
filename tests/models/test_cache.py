"""Saved replies."""
from groundeddraft.models.cache import Cache, built
from groundeddraft.settings import ModelSettings


def test_a_reply_is_asked_for_once_and_survives_a_restart(tmp_path):
    asked = []
    ask = lambda: asked.append(1) or {"n": len(asked)}
    folder = tmp_path / "new" / "cache"
    assert Cache(folder).get(["a"], ask) == Cache(folder).get(["a"], ask) == {"n": 1}
    assert Cache(folder).get(["b"], ask) == {"n": 2}                   # anything else that was sent is another request
    assert all(p.suffix == ".json" for p in folder.iterdir())


def test_a_failed_request_is_not_saved_and_no_folder_means_no_memory(tmp_path):
    def fail():
        raise ValueError
    for _ in (1, 2):
        try:
            Cache(tmp_path).get(["a"], fail)
        except ValueError:
            pass
    assert Cache(tmp_path).get(["a"], lambda: 1) == 1
    assert [Cache().get(["a"], lambda: n) for n in (1, 2)] == [1, 2]


def test_searches_share_one_model_and_so_its_rate_limit():
    model = lambda: ModelSettings("g", "gemini", "gemini-decision-2", 30_000, tokens_per_minute=10)
    assert built(model(), "decision") is built(model(), "decision") is not built(ModelSettings("g", "gemini", "other", 30_000), "decision")
