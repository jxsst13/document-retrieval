"""Decision models: what is sent, and which replies are believed."""
from groundeddraft.models import decision
from groundeddraft.models.http import ModelError
from helpers import raises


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


def test_scoring_replies():
    assert decision.check_scores(["a", "b"], {"a": 0.2, "b": 0}) == []
    assert decision.check_scores(["a", "b"], {"a": 0, "b": 0.0}) == ["every value is zero"]
    assert len(decision.check_scores(["a", "b"], {"a": 1.2, "c": 0})) == 3


def test_gemini_request_and_a_reply_without_answers(monkeypatch):
    sent, reply = [], {"answers": {"q0": {"noul": .7}}, "usage": {"total_input_tokens": 9}}
    monkeypatch.setattr(decision, "post", lambda url, body, headers, tries: sent.append((url, body, headers)) or reply)
    model = decision.Gemini(key="secret")
    assert model("text", {"0/1": "a?"}) == {"0/1": .7} and model.tokens == 9
    assert sent == [("https://generativelanguage.googleapis.com/v1beta/decisions",
                     {"model": "gemini-decision-2", "input": "text", "questions": {"q0": {"type": "noul", "instructions": "a?"}}}, {"x-goog-api-key": "secret"})]
    reply = {"error": "no"}
    assert "unexpected reply" in raises(ModelError, lambda: model("text", {"0/1": "a?"}))


def test_microsoft_needs_an_endpoint_and_takes_a_whole_one(monkeypatch):
    monkeypatch.delenv("AZURE_DECISION_ENDPOINT", raising=False)
    assert "AZURE_DECISION_ENDPOINT" in raises(ModelError, decision.Microsoft)
    monkeypatch.setenv("AZURE_DECISION_ENDPOINT", "https://x/v2/systemone/")
    assert decision.Microsoft().url == "https://x/v2/systemone"
