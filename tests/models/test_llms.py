"""LLMs: what is sent, and which replies are believed."""
from types import SimpleNamespace

import anthropic
import httpx2

from groundeddraft.models import llms
from groundeddraft.models.http import ModelError, TooLong
from groundeddraft.models.llms import METER, Claude
from groundeddraft.settings import cost, load
from helpers import ROOT, raises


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


def test_openai_llm_does_not_pay_for_storing_prompts(monkeypatch):
    sent = []
    monkeypatch.setattr(llms, "post", lambda url, body, headers, **_: sent.append(body) or {"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]})
    llms.OpenAICompatible("gpt-6-luna", url="https://api.openai.com/v1")("s", "p", {})
    llms.OpenAICompatible("gpt-6-luna", url="http://localhost:8000/v1")("s", "p", {})
    assert sent[0]["prompt_cache_options"] == {"mode": "explicit"} and "prompt_cache_options" not in sent[1]


def test_gemini_request_and_what_it_refuses(monkeypatch):
    sent = []
    part = lambda reason="STOP", text='{"a": 1}': {"candidates": [{"finishReason": reason, "content": {"parts": [{"text": "hmm", "thought": True}, {"text": text}]}}],
                                                   "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 2, "thoughtsTokenCount": 3}}
    replies = [part(), part("MAX_TOKENS"), part(text="{"), {"candidates": []}]
    monkeypatch.setattr(llms, "post", lambda url, body, headers, **_: sent.append((url, body, headers)) or replies.pop(0))
    model, schema = llms.GeminiLLM("gemini-test", key="secret"), {"type": "object"}
    assert model("s", "p", schema) == {"a": 1} and METER.now()["gemini-test"] == (10, 5)         # thinking is paid for too, and is not the answer
    url, body, headers = sent[0]
    assert url.endswith("/models/gemini-test:generateContent") and headers == {"x-goog-api-key": "secret"}
    assert body["systemInstruction"]["parts"] == [{"text": "s"}] and body["generationConfig"]["responseJsonSchema"] == schema
    for told in ("MAX_TOKENS", "not valid JSON", "unexpected reply"):
        assert told in raises(ModelError, lambda: model("s", "p", schema))


def test_openai_request_and_what_it_refuses(monkeypatch):
    sent = []
    part = lambda reason="stop", text='{"a": 1}': {"choices": [{"finish_reason": reason, "message": {"content": text}}], "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
    replies = [part(), part("length"), part(text=None), {"choices": []}]
    monkeypatch.setattr(llms, "post", lambda url, body, headers, **_: sent.append((url, body, headers)) or replies.pop(0))
    model = llms.OpenAICompatible("openai-test", url="http://localhost:8000/v1/", key="secret", effort="high")
    assert model("s", "p", {"type": "object"}) == {"a": 1} and METER.now()["openai-test"] == (10, 5)
    url, body, headers = sent[0]
    assert url == "http://localhost:8000/v1/chat/completions" and headers == {"Authorization": "Bearer secret"} and body["reasoning_effort"] == "high"
    assert body["response_format"]["json_schema"]["strict"] is True and [m["content"] for m in body["messages"]] == ["s", "p"]
    for told in ("length", "not valid JSON", "unexpected reply"):
        assert told in raises(ModelError, lambda: model("s", "p", {}))


def test_claude_errors_say_what_to_do():
    def failing(error):
        def stream(**body):
            raise error
        return Claude(client=SimpleNamespace(messages=SimpleNamespace(stream=stream)))
    status = lambda text: anthropic.APIStatusError(text, response=httpx2.Response(400, request=httpx2.Request("POST", "https://api.anthropic.com")), body=None)
    assert "HTTP 400" in raises(TooLong, lambda: failing(status("prompt is too long"))("s", "p", {}))
    told = raises(ModelError, lambda: failing(status("bad schema"))("s", "p", {}))
    assert told == "HTTP 400: bad schema"
    assert "ant auth login" in raises(ModelError, lambda: failing(TypeError("Could not resolve authentication method"))("s", "p", {}))
