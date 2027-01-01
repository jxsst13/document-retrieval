"""Decision models behind one interface: scorer(text, {key: yes/no question}) -> {key: probability of yes}.

Another decision model needs only a class with the same __call__ and an entry in PROVIDERS.
"""
from __future__ import annotations

import os

from .http import ModelError, Pace, post

ALL_ZERO = "every value is zero"


def check_scores(asked, scores: dict[str, float]) -> list[str]:
    """Problems with a scoring reply: every question once, every value from 0 to 1, and not zero throughout."""
    asked, problems = set(asked), []
    if asked - set(scores):
        problems.append(f"{len(asked - set(scores))} questions without an answer")
    if set(scores) - asked:
        problems.append(f"{len(set(scores) - asked)} answers to questions nobody asked")
    if any(not isinstance(v, (int, float)) or not 0 <= v <= 1 for v in scores.values()):
        problems.append("a value outside 0 to 1")
    elif scores and not any(scores.values()):
        problems.append(ALL_ZERO)        # happened once with Haiku: valid JSON, no judgement
    return problems


class Hosted:
    """What Gemini's and Microsoft's decision models share: a text, named yes/no questions, a probability for each."""

    text_field = key_header = key_name = key_prefix = ""
    may_be_zero = False             # whether to believe a reply that is zero throughout when it comes twice

    def __init__(self, model, url, key=None, per_minute=None, tries=5):
        self.model, self.url, self.key, self.tries, self.pace, self.tokens = model, url, key, tries, Pace(per_minute), 0

    def body(self, text, questions):
        return {"model": self.model, self.text_field: text, "questions": {n: {"type": "noul", "instructions": q} for n, q in questions.items()}}

    def scores(self, reply):
        return {n: a["noul"] for n, a in reply["answers"].items()}

    def __call__(self, text, questions):
        names = {f"q{n}": k for n, k in enumerate(questions)}          # providers restrict which characters a name may hold
        body = self.body(text, {n: questions[k] for n, k in names.items()})
        size = (len(text) + sum(len(q) for q in questions.values())) // 4
        for attempt in (1, 2):                                         # a reply that fails the check is asked for once more
            entry = self.pace.wait(size)
            reply = post(self.url, body, {self.key_header: self.key_prefix + self.key} if self.key else {}, tries=self.tries)
            try:
                scores = {names.get(n, n): p for n, p in self.scores(reply).items()}
            except (KeyError, TypeError, AttributeError):
                raise ModelError(f"unexpected reply: {str(reply)[:300]}") from None
            usage = reply.get("usage") or {}
            used = usage.get("total_input_tokens") or usage.get("input_tokens") or size
            self.tokens += used
            self.pace.used(entry, used)
            problems = check_scores(questions, scores)
            if not problems or attempt == 2 and self.may_be_zero and problems == [ALL_ZERO]:
                return scores
        raise ModelError("the reply failed the check twice: " + "; ".join(problems))


class Gemini(Hosted):
    """Google Gemini Decision. Reads 262,144 tokens and 1,000 questions per request. The free tier allows 50,000 tokens a minute."""

    text_field, key_header, key_name = "input", "x-goog-api-key", "GEMINI_API_KEY"

    def __init__(self, model="gemini-decision-2", url=None, key=None, per_minute=45_000, tries=5):
        super().__init__(model, url or "https://generativelanguage.googleapis.com/v1beta/decisions", key or os.environ.get(self.key_name), per_minute, tries)


class Microsoft(Hosted):
    """Microsoft-Decision-1.1 in Foundry. Reads about 32,000 tokens per request. `model` is the name of your deployment."""

    text_field, key_header, key_name = "state", "api-key", "AZURE_API_KEY"

    def __init__(self, model="microsoft-decision-1-1", url=None, key=None, per_minute=None, tries=5):
        url = (url or os.environ.get("AZURE_DECISION_ENDPOINT", "")).rstrip("/")
        if not url:
            raise ModelError("the Microsoft model needs its endpoint: set AZURE_DECISION_ENDPOINT")
        if not url.endswith("/systemone"):
            url += "/providers/microsoft/v1/systemone"
        super().__init__(model, url, key or os.environ.get(self.key_name), per_minute, tries)


class OpenAI(Hosted):
    """OpenAI's Decisions API. Only gpt-6-luna. At most 400 questions per request. It rounds to two decimals, so a part without anything relevant is zero throughout. A refused question has no probability, so the check catches it."""

    text_field, key_header, key_name, key_prefix = "input", "Authorization", "OPENAI_API_KEY", "Bearer "
    may_be_zero = True

    def __init__(self, model="gpt-6-luna", url=None, key=None, per_minute=None, tries=5):
        super().__init__(model, url or "https://api.openai.com/v1/decisions", key or os.environ.get(self.key_name), per_minute, tries)

    def body(self, text, questions):
        return {"model": self.model, "input": text, "questions": [{"type": "predicate", "name": n, "instructions": q} for n, q in questions.items()]}

    def scores(self, reply):
        return {a["name"]: a["probability"] for a in reply["answers"] if a["type"] == "predicate"}


class Strands:
    """Strands Decider 2B, local. Reads at most 4,096 tokens, question included."""

    key_name = ""

    def __init__(self, model="StrandsAgents/strands-decider-2B-hobson-v21", **_):
        import torch
        from strands_decider.infer import EngineConfig, SystemOneEngine
        from strands_decider.modeling import StrandsDeciderModel
        self.torch, self.engine = torch, SystemOneEngine(StrandsDeciderModel.load(model), EngineConfig(device="cpu", max_batch=16))

    def __call__(self, text, questions):
        from strands_decider.schema import NoulQuestion
        with self.torch.autocast("cpu", dtype=self.torch.bfloat16):
            answers = self.engine.ask(text, {k: NoulQuestion(instructions=q) for k, q in questions.items()}).answers
        return {k: a.noul for k, a in answers.items()}


PROVIDERS = {"gemini": Gemini, "microsoft": Microsoft, "openai": OpenAI, "strands": Strands}
