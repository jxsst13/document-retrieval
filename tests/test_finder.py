"""The finder with stand-ins for the models: sizes, sorting, checks, the cache and failures."""
import json
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from docretrieval.models import decision, http, llms  # noqa: E402
from docretrieval.finding.finder import Finder, shown  # noqa: E402
from docretrieval.models.http import ModelError, TooLong  # noqa: E402
from docretrieval.models.llms import Claude  # noqa: E402
from docretrieval.finding.packing import pack  # noqa: E402
from docretrieval.settings import FinderSettings, ModelSettings, load  # noqa: E402

DOC = json.loads((ROOT / "data/NCT05035082.json").read_text())
DECISION = ModelSettings("d", "microsoft", "m", 30_000)
LLM = ModelSettings("l", "anthropic", "claude-sonnet-5-6", 100_000)
Q = {"risks": "What are the risks?", "purpose": "Why is it done?"}


def raises(kind, call):
    try:
        call()
    except kind as error:
        return str(error)
    raise AssertionError(f"no {kind.__name__}")


class Scorer:
    """0.9 for passage 3, 0.3 for 10 and 11, 0.01 for the rest."""

    def __init__(self, limit=None):
        self.sent, self.limit = [], limit

    def __call__(self, text, questions):
        size = (len(text) + sum(map(len, questions.values()))) / 4
        if self.limit and size > self.limit:
            raise TooLong("too long")
        self.sent.append((size, len(questions)))
        return {k: {"3": .9, "10": .3, "11": .3}.get(k.split("/")[1], .01) for k in questions}


def writer(system, prompt, schema):
    if "statements" in schema["properties"]:
        return {"statements": [{"text": "a", "passages": ["P3", "P999", "P3"]}, {"text": "b", "passages": []}], "missing": ""}
    return {k: k == "P10" for k in schema["required"]}


def test_every_request_fits_and_every_passage_is_asked_once():
    for limit, topics, most in ((30_000, 1, None), (30_000, 0, None), (8_000, 2, None), (30_000, 1, 25), (2_000, 1, None)):
        scorer = Scorer()
        finder = Finder(replace(DECISION, max_input_tokens=limit, topics_per_request=topics, max_questions=most), None, scorer=scorer)
        P = finder.passages(DOC)
        scores, requests = finder.scores(P, Q)
        assert requests == len(scorer.sent) and max(s for s, _ in scorer.sent) <= limit
        assert not most or max(n for _, n in scorer.sent) <= most
        assert all(set(s) == {p.id for p in P} for s in scores.values())


def test_pack_keeps_order_and_puts_an_oversized_passage_alone():
    P = Finder(DECISION, None).passages(DOC)
    parts = pack(P, lambda p: 5000 if p.id == P[7].id else 100, 1000)
    assert [p for part in parts for p in part] == P and [P[7]] in parts
    assert pack([], len, 10) == []


def test_too_long_is_cut_in_half_and_a_single_passage_gives_up():
    P = Finder(DECISION, None).passages(DOC)
    assert set(Finder(DECISION, None, scorer=Scorer(limit=9_000)).scores(P, Q)[0]["risks"]) == {p.id for p in P}
    raises(TooLong, lambda: Finder(DECISION, None, scorer=Scorer(limit=1)).scores(P, Q))


def test_sorting_and_who_decided():
    found = Finder(DECISION, LLM, scorer=Scorer(), writer=writer).find(DOC, Q)
    rows = {r["passage"]: (r["verdict"], r["by"]) for r in found["questions"]["risks"]["passages"]}
    assert rows["P3"] == ("evidence", "decision model") and rows["P10"] == ("evidence", "LLM")
    assert rows["P11"] == ("unsure", "LLM") and rows["P0"] == ("rejected", "decision model")
    without = Finder(DECISION, None, scorer=Scorer()).find(DOC, Q)
    assert {r["passage"] for r in without["questions"]["risks"]["passages"] if r["verdict"] == "unsure"} == {"P10", "P11"}
    json.dumps(found)


def test_a_failing_llm_keeps_the_evidence_and_says_so():
    for bad in (lambda *a: {"P10": True}, lambda *a: {"P10": True, "P12": True}, lambda *a: {"P10": 1, "P11": 0}, lambda *a: []):
        found = Finder(DECISION, LLM, scorer=Scorer(), writer=bad).find(DOC, Q)
        rows = {r["passage"]: r["verdict"] for r in found["questions"]["risks"]["passages"]}
        assert rows["P3"] == "evidence" and rows["P10"] == "unsure" and len(found["warnings"]) == 2


def test_answer_keeps_only_real_keys():
    finder = Finder(DECISION, LLM, scorer=Scorer(), writer=writer)
    found = finder.find(DOC, Q)
    answer = finder.answer(DOC, Q["risks"], found["questions"]["risks"])
    assert answer["statements"] == [{"text": "a", "passages": ["P3"]}] and len(answer["warnings"]) == 1
    small = Finder(DECISION, replace(LLM, max_input_tokens=1000), FinderSettings(evidence_from=.005, unsure_from=0), scorer=Scorer(), writer=writer)
    assert "did not fit" in small.answer(DOC, "x", small.find(DOC, Q)["questions"]["risks"])["warnings"][0]


def test_llm_requests_fit():
    sizes = []

    def measure(system, prompt, schema):
        sizes.append((len(system) + len(prompt)) / 4)
        return {k: False for k in schema["required"]}
    finder = Finder(DECISION, replace(LLM, max_input_tokens=5_000), FinderSettings(evidence_from=1, unsure_from=.005), scorer=Scorer(), writer=measure)
    assert not finder.find(DOC, Q)["warnings"] and max(sizes) <= 5_000


def test_cache_repeats_without_asking(tmp_path):
    scorer = Scorer()
    first = Finder(DECISION, LLM, cache=tmp_path, scorer=scorer, writer=writer).find(DOC, Q)
    asked = len(scorer.sent)
    assert Finder(DECISION, LLM, cache=tmp_path, scorer=scorer, writer=writer).find(DOC, Q) == first and len(scorer.sent) == asked
    Finder(replace(DECISION, model="other"), LLM, cache=tmp_path, scorer=scorer, writer=writer).find(DOC, Q)
    assert len(scorer.sent) == 2 * asked


def test_microsoft_request_and_check(monkeypatch):
    sent, replies = [], [{"q0": 0.0, "q1": 0.0}, {"q0": .7, "q1": .2}]

    def post(url, body, headers, tries):
        sent.append((url, body, headers))
        return {"answers": {k: {"noul": v} for k, v in replies[min(len(sent), 2) - 1].items()}}
    monkeypatch.setattr(decision, "post", post)
    model = decision.Microsoft("mine", "https://x.services.ai.azure.com/", "secret")
    assert model("text", {"0/1": "a?", "0/2": "b?"}) == {"0/1": .7, "0/2": .2}      # all zero is asked again once
    url, body, headers = sent[0]
    assert len(sent) == 2 and url == "https://x.services.ai.azure.com/providers/microsoft/v1/systemone" and headers == {"api-key": "secret"}
    assert body == {"model": "mine", "state": "text", "questions": {"q0": {"type": "noul", "instructions": "a?"}, "q1": {"type": "noul", "instructions": "b?"}}}
    replies[1] = {"q0": .7}
    raises(ModelError, lambda: model("text", {"0/1": "a?", "0/2": "b?"}))


def test_openai_request_and_refusal(monkeypatch):
    sent, answers = [], [{"type": "predicate", "name": "q0", "probability": .7}, {"type": "predicate", "name": "q1", "probability": .2}]

    def post(url, body, headers, tries):
        sent.append((url, body, headers))
        return {"answers": answers, "usage": {"input_tokens": 42}}
    monkeypatch.setattr(decision, "post", post)
    model = decision.OpenAI(key="secret")
    assert model("text", {"0/1": "a?", "0/2": "b?"}) == {"0/1": .7, "0/2": .2} and model.tokens == 42
    assert sent[0] == ("https://api.openai.com/v1/decisions", {"model": "gpt-6-luna", "input": "text", "questions": [
        {"type": "predicate", "name": "q0", "instructions": "a?"}, {"type": "predicate", "name": "q1", "instructions": "b?"}]}, {"Authorization": "Bearer secret"})
    for a in answers:                                   # rounded, so all zero is believed when it comes twice
        a["probability"] = 0.0
    assert model("text", {"0/1": "a?", "0/2": "b?"}) == {"0/1": 0, "0/2": 0} and len(sent) == 3
    answers[1] = {"type": "refusal", "name": "q1"}
    raises(ModelError, lambda: model("text", {"0/1": "a?", "0/2": "b?"}))


def test_http_errors(monkeypatch):
    import io
    import urllib.error
    calls = []

    def fail(code, text):
        def urlopen(request, timeout):
            calls.append(code)
            raise urllib.error.HTTPError(request.full_url, code, "", {}, io.BytesIO(text))
        return urlopen
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    for code, text, kind, times in ((429, b"slow down", ModelError, 3), (400, b"exceeds maximum context length", TooLong, 1), (401, b"bad key", ModelError, 1)):
        calls.clear()
        monkeypatch.setattr(http.urllib.request, "urlopen", fail(code, text))
        assert str(code) in raises(kind, lambda: http.post("https://x/y", {}, {}, tries=3)) and len(calls) == times


def test_claude_request():
    class Block:
        type, text = "text", '{"P1": true}'

    class Stream:
        def __init__(self, reason): self.stop_reason, self.content = reason, [Block]
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def get_final_message(self): return self

    class Client:
        def __init__(self, *reasons): self.reasons, self.sent, self.messages = list(reasons), [], self
        def stream(self, **body):
            self.sent.append(body)
            return Stream(self.reasons.pop(0))
    client = Client("schema_enforcement_failed", "end_turn")
    assert Claude(client=client)("s", "p", {"type": "object"}) == {"P1": True} and len(client.sent) == 2
    assert client.sent[0]["output_config"] == {"effort": "medium", "format": {"type": "json_schema", "schema": {"type": "object"}}}
    assert "refusal" in raises(ModelError, lambda: Claude(client=Client("refusal"))("s", "p", {}))


def test_claude_is_asked_once_more_when_the_connection_goes_silent():
    import anthropic
    import httpx2
    from types import SimpleNamespace
    from docretrieval.models.llms import METER
    from docretrieval.settings import cost

    class Client:
        def __init__(self, silent): self.silent, self.asked, self.messages = silent, 0, self
        def stream(self, **body): return self
        def __enter__(self): return self
        def __exit__(self, *a): pass

        def get_final_message(self):
            self.asked += 1
            if self.asked <= self.silent:
                raise anthropic.APITimeoutError(httpx2.Request("POST", "https://api.anthropic.com"))
            return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="{}")], usage=SimpleNamespace(input_tokens=1_000_000, output_tokens=100_000))
    before = METER.now()
    assert Claude("claude-sonnet-5-6", client=Client(1))("s", "p", {}) == {}
    assert round(cost(load(ROOT / "settings.toml").llm, before, METER.now()), 6) == 3.0
    silent = Client(9)
    assert "Finished steps are saved" in raises(ModelError, lambda: Claude(client=silent)("s", "p", {})) and silent.asked == 2


def test_settings_file(tmp_path):
    settings = load(ROOT / "settings.toml")
    assert Finder.from_settings(settings, decision="gemini", decision_tokens=12_000).decision.max_input_tokens == 12_000
    raises(ValueError, lambda: Finder.from_settings(settings, decision="nothing"))
    assert Finder.from_settings(settings, llm="sonnet", effort="high").llm.effort == "high"
    assert Finder.from_settings(settings, llm="gemini-flash", effort="high").llm.effort is None
    raises(ValueError, lambda: Finder.from_settings(settings, llm="sonnet", effort="huge"))
    raises(ValueError, lambda: FinderSettings(evidence_from=.1, unsure_from=.5))
    (tmp_path / "s.toml").write_text('[use]\ndecision="a"\nllm="b"\n')
    assert "[decision.a]" in raises(ValueError, lambda: load(tmp_path / "s.toml"))


def test_pace_uses_the_real_size_once_known(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(http.time, "time", lambda: now[0])
    monkeypatch.setattr(http.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    pace = http.Pace(100)
    first = pace.wait(60)
    pace.used(first, 40)
    pace.wait(60)
    assert now[0] == 1000                       # 40 + 60 fit
    pace.wait(60)
    assert 1061 <= now[0] < 1063                # the third has to wait for the first two to leave the minute


def test_a_decision_model_can_have_its_own_question_and_thresholds():
    settings = load(ROOT / "settings.toml")
    luna, gemini = (Finder.from_settings(settings, name).settings for name in ("luna", "gemini"))
    assert gemini == settings.finder and (luna.evidence_from, luna.ask) == (0.9, settings.decision["luna"].ask) and luna.passage_chars == gemini.passage_chars


def test_openai_llm_does_not_pay_for_storing_prompts(monkeypatch):
    sent = []
    monkeypatch.setattr(llms, "post", lambda url, body, headers, **_: sent.append(body) or {"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]})
    llms.OpenAICompatible("gpt-6-luna", url="https://api.openai.com/v1")("s", "p", {})
    llms.OpenAICompatible("gpt-6-luna", url="http://localhost:8000/v1")("s", "p", {})
    assert sent[0]["prompt_cache_options"] == {"mode": "explicit"} and "prompt_cache_options" not in sent[1]


def test_scoring_replies():
    assert decision.check_scores(["a", "b"], {"a": 0.2, "b": 0}) == []
    assert decision.check_scores(["a", "b"], {"a": 0, "b": 0.0}) == ["every value is zero"]
    assert len(decision.check_scores(["a", "b"], {"a": 1.2, "c": 0})) == 3
