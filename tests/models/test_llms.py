"""LLMs: what is sent, and which replies are believed."""
from types import SimpleNamespace

import anthropic
import httpx2

from docretrieval.models import llms
from docretrieval.models.http import ModelError
from docretrieval.models.llms import METER, Claude
from docretrieval.settings import cost, load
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
