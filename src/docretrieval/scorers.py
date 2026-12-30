"""One interface for decision models: scorer(text, {key: yes/no question}) -> {key: probability of yes}.

Another decision model, such as OpenAI's, needs only a class with the same __call__.
"""
from __future__ import annotations


class Strands:
    """Strands Decider 2B, local. Reads at most 4,096 tokens, question included."""

    def __init__(self, model="StrandsAgents/strands-decider-2B-hobson-v21"):
        import torch
        from strands_decider.infer import EngineConfig, SystemOneEngine
        from strands_decider.modeling import StrandsDeciderModel
        self.torch, self.engine = torch, SystemOneEngine(StrandsDeciderModel.load(model), EngineConfig(device="cpu", max_batch=16))

    def __call__(self, text, questions):
        from strands_decider.schema import NoulQuestion
        with self.torch.autocast("cpu", dtype=self.torch.bfloat16):
            answers = self.engine.ask(text, {k: NoulQuestion(instructions=q) for k, q in questions.items()}).answers
        return {k: a.noul for k, a in answers.items()}


class Gemini:
    """Google Gemini Decision 2, hosted. Reads 262,144 tokens and at most 1,000 questions per request, questions included.

    The key comes from GEMINI_API_KEY; without it the request is sent as it is, for places where a proxy adds the key.
    Stays under `per_minute` tokens (the free tier allows 50,000) and gives up after `tries` attempts.
    """

    URL = "https://generativelanguage.googleapis.com/v1beta/decisions"

    def __init__(self, model="gemini-decision-2", per_minute=45_000, tries=5):
        self.model, self.per_minute, self.tries, self.sent, self.tokens = model, per_minute, tries, [], 0

    def _wait(self, size):
        import time
        while True:
            self.sent = [(t, n) for t, n in self.sent if time.time() - t < 61]
            if not self.sent or sum(n for _, n in self.sent) + size <= self.per_minute:
                return
            time.sleep(max(0.1, self.sent[0][0] + 61 - time.time()))

    def __call__(self, text, questions):
        import json, os, time, urllib.error, urllib.request
        names = {f"q{n}": k for n, k in enumerate(questions)}          # Google allows only letters, digits, _ and - in a key
        body = json.dumps({"model": self.model, "input": text,
                           "questions": {n: {"type": "noul", "instructions": questions[k]} for n, k in names.items()}}).encode()
        headers = {"Content-Type": "application/json"}
        if os.environ.get("GEMINI_API_KEY"):
            headers["x-goog-api-key"] = os.environ["GEMINI_API_KEY"]
        for attempt in range(1, self.tries + 1):
            self._wait(len(body) // 4)
            try:
                with urllib.request.urlopen(urllib.request.Request(self.URL, body, headers), timeout=120) as r:
                    reply = json.load(r)
                break
            except urllib.error.HTTPError as e:
                message = e.read().decode(errors="replace")[:500]
                if e.code not in (429, 500, 502, 503, 504) or attempt == self.tries:
                    raise RuntimeError(f"HTTP {e.code}: {message}") from None
                time.sleep(20 * attempt)
        used = reply["usage"]["total_input_tokens"]
        self.sent.append((time.time(), used))
        self.tokens += used
        if set(reply["answers"]) != set(names):
            raise RuntimeError("the answers do not match the questions")
        return {names[n]: a["noul"] for n, a in reply["answers"].items()}
