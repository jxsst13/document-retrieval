"""Ordinary LLMs behind one interface: llm(system, prompt, schema) -> dict that follows the schema.

Used for the passages the decision model is unsure about, and to write the answer. Every caller checks the reply again.
Another LLM needs only a class with the same __call__ and an entry in PROVIDERS.
"""
from __future__ import annotations

import json
import os
import threading

from .http import ModelError, Pace, TooLong, post


class Meter:
    """The tokens that each model has read and written since the start, as the provider counts them. For the cost."""

    def __init__(self):
        self.tokens, self.lock = {}, threading.Lock()

    def add(self, model, read, written):
        with self.lock:
            before = self.tokens.get(model, (0, 0))
            self.tokens[model] = (before[0] + (read or 0), before[1] + (written or 0))

    def now(self):
        with self.lock:
            return dict(self.tokens)


METER = Meter()


def _json(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        raise ModelError("the reply is not valid JSON") from None


class Claude:
    """Anthropic, through the official SDK (package anthropic). Signs in with `ant auth login` or ANTHROPIC_API_KEY."""

    key_name = "ANTHROPIC_API_KEY"

    def __init__(self, model="claude-sonnet-5-6", url=None, key=None, effort="medium", per_minute=None, client=None):
        if client is None:
            try:
                import anthropic
            except ImportError:
                raise ModelError("Claude needs the package anthropic: run `uv sync`") from None
            client = anthropic.Anthropic(**{k: v for k, v in (("base_url", url), ("api_key", key)) if v}, max_retries=2)
        self.model, self.effort, self.client, self.pace = model, effort, client, Pace(per_minute)

    def __call__(self, system, prompt, schema):
        import anthropic
        self.pace.wait((len(system) + len(prompt)) // 4)
        for attempt in (1, 2):
            try:
                with self.client.messages.stream(
                    model=self.model, max_tokens=16_000, system=system, messages=[{"role": "user", "content": prompt}],
                    output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": schema}},
                ) as stream:
                    reply = stream.get_final_message()
            except anthropic.APIStatusError as error:
                raise (TooLong if "too long" in str(error).lower() else ModelError)(f"HTTP {error.status_code}: {error.message}") from None
            except anthropic.APIConnectionError as error:              # also a timeout: the connection went silent or broke in mid-reply
                if attempt == 2:
                    raise ModelError(f"{error} Finished steps are saved, so starting again goes on from here.") from None
                continue
            except (anthropic.AnthropicError, TypeError) as error:
                if "authentication method" in str(error):
                    raise ModelError("Claude needs a sign-in: run `ant auth login` or set ANTHROPIC_API_KEY") from None
                raise ModelError(str(error)) from None
            if usage := getattr(reply, "usage", None):
                METER.add(self.model, usage.input_tokens, usage.output_tokens)
            if reply.stop_reason != "schema_enforcement_failed":        # the documentation says a second try can succeed
                break
        if reply.stop_reason != "end_turn":
            raise ModelError(f"Claude stopped early: {reply.stop_reason}")
        return _json(next((b.text for b in reversed(reply.content) if b.type == "text"), None))


class GeminiLLM:
    """Google Gemini through generateContent."""

    key_name = "GEMINI_API_KEY"

    def __init__(self, model="gemini-3.8-flash", url=None, key=None, effort=None, per_minute=None, **_):
        self.url = (url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/") + f"/models/{model}:generateContent"
        self.model = model
        self.key, self.pace = key or os.environ.get(self.key_name), Pace(per_minute)

    def __call__(self, system, prompt, schema):
        self.pace.wait((len(system) + len(prompt)) // 4)
        reply = post(self.url, {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                                "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": schema}},
                     {"x-goog-api-key": self.key} if self.key else {}, tries=4, timeout=120)
        used = reply.get("usageMetadata") or {}
        METER.add(self.model, used.get("promptTokenCount"), used.get("candidatesTokenCount", 0) + used.get("thoughtsTokenCount", 0))
        try:
            candidate = reply["candidates"][0]
            text = "".join(p.get("text", "") for p in candidate["content"]["parts"] if not p.get("thought"))
        except (KeyError, IndexError, TypeError):
            raise ModelError(f"unexpected reply: {str(reply)[:300]}") from None
        if candidate.get("finishReason") != "STOP":
            raise ModelError(f"Gemini stopped early: {candidate.get('finishReason')}")
        return _json(text)


class OpenAICompatible:
    """Any service with OpenAI's chat completions format and structured outputs: OpenAI, Azure, vLLM, Ollama and others."""

    key_name = "OPENAI_API_KEY"

    def __init__(self, model, url=None, key=None, effort=None, per_minute=None, **_):
        self.url = (url or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
        self.model, self.key, self.effort, self.pace = model, key or os.environ.get(self.key_name), effort, Pace(per_minute)

    def __call__(self, system, prompt, schema):
        self.pace.wait((len(system) + len(prompt)) // 4)
        body = {"model": self.model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": schema}}}
        if self.effort:
            body["reasoning_effort"] = self.effort
        if self.model.startswith("gpt-6") and "//api.openai.com/" in self.url:
            # Without a marked breakpoint nothing is stored. Storing costs 25% extra, and our requests never begin alike: the schema and
            # the draft differ in every round, and both stand before the passages. (OpenAI reuses only an identical beginning.)
            body["prompt_cache_options"] = {"mode": "explicit"}
        reply = post(self.url, body, {"Authorization": f"Bearer {self.key}"} if self.key else {}, tries=4, timeout=300)
        used = reply.get("usage") or {}
        METER.add(self.model, used.get("prompt_tokens"), used.get("completion_tokens"))
        try:
            choice = reply["choices"][0]
            text = choice["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ModelError(f"unexpected reply: {str(reply)[:300]}") from None
        if choice.get("finish_reason") != "stop":
            raise ModelError(f"the model stopped early: {choice.get('finish_reason')}")
        return _json(text)


PROVIDERS = {"anthropic": Claude, "gemini": GeminiLLM, "openai": OpenAICompatible}
