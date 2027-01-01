"""Reads settings.toml and builds the models it names. Keys come from environment variables only."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

from .models import decision, llms

EFFORTS = ("low", "medium", "high", "xhigh", "max")


@dataclass(frozen=True)
class ModelSettings:
    name: str
    provider: str
    model: str
    max_input_tokens: int
    endpoint: str | None = None
    key_env: str | None = None
    tokens_per_minute: int | None = None
    max_questions: int | None = None        # decision models only
    topics_per_request: int = 1             # decision models only; 0 = all together
    effort: str | None = None               # LLMs only
    ask: str | None = None                  # decision models only: the question and thresholds that suit this model, if not those of [finder]
    evidence_from: float | None = None
    unsure_from: float | None = None
    price: tuple[float, float] | None = None        # LLMs only: dollars per million tokens read and written, to show the cost

    def __post_init__(self):
        if not isinstance(self.max_input_tokens, int) or self.max_input_tokens < 1000:
            raise ValueError(f"{self.name}: max_input_tokens must be a whole number of 1,000 or more")
        if self.price is not None:
            if not isinstance(self.price, (list, tuple)) or len(self.price) != 2 or not all(isinstance(n, (int, float)) and n >= 0 for n in self.price):
                raise ValueError(f"{self.name}: price must be two numbers, [read, written]")
            object.__setattr__(self, "price", tuple(self.price))
        if self.effort is not None and self.effort not in EFFORTS:
            raise ValueError(f"{self.name}: effort must be one of {', '.join(EFFORTS)}")
        if self.max_questions is not None and self.max_questions < 1 or self.topics_per_request < 0:
            raise ValueError(f"{self.name}: max_questions must be 1 or more, topics_per_request 0 or more")

    def build(self, kind):
        """kind: "decision" or "llm"."""
        providers = decision.PROVIDERS if kind == "decision" else llms.PROVIDERS
        if self.provider not in providers:
            raise ValueError(f"{self.name}: unknown provider {self.provider!r}, use one of {', '.join(providers)}")
        given = {"model": self.model, "url": self.endpoint, "key": os.environ.get(self.key_env) if self.key_env else None,
                 "per_minute": self.tokens_per_minute}
        if kind == "llm" and self.effort:
            given["effort"] = self.effort
        return providers[self.provider](**given)


@dataclass(frozen=True)
class FinderSettings:
    ask: str = ("Does passage [{id}] state a fact that a complete answer to this question needs: {question} "
                "Yes only if the answer would miss something without this passage. Sharing the topic is not enough.")
    passage_chars: int = 1200
    evidence_from: float = 0.5
    unsure_from: float = 0.1
    neighbours: int = 2
    chars_per_token: float = 4.0

    def __post_init__(self):
        if not 0 <= self.unsure_from <= self.evidence_from <= 1:
            raise ValueError("needs 0 <= unsure_from <= evidence_from <= 1")
        if "{id}" not in self.ask or "{question}" not in self.ask:
            raise ValueError("ask must contain {id} and {question}")
        if self.passage_chars < 200 or self.neighbours < 0 or self.chars_per_token <= 0:
            raise ValueError("passage_chars must be 200 or more, neighbours 0 or more, chars_per_token above 0")


@dataclass(frozen=True)
class DraftingSettings:
    writer: str | None = None               # names of LLM blocks; None = the one under [use]
    checker: str | None = None
    reading_grade: float | None = None      # None = what the template says
    revisions: int = 2
    at_once: int = 6                        # sections written at the same time

    def __post_init__(self):
        if not isinstance(self.at_once, int) or not 1 <= self.at_once <= 20:
            raise ValueError("[drafting] at_once must be a whole number from 1 to 20")
        if not isinstance(self.revisions, int) or not 0 <= self.revisions <= 5:
            raise ValueError("[drafting] revisions must be a whole number from 0 to 5")


@dataclass(frozen=True)
class Settings:
    decision: dict[str, ModelSettings]
    llm: dict[str, ModelSettings]
    finder: FinderSettings
    use_decision: str
    use_llm: str
    drafting: DraftingSettings = DraftingSettings()

    def finder_for(self, decision):
        """The finder's settings, with what the block of this decision model says instead."""
        block = self.decision[decision]
        return replace(self.finder, **{k: v for k in ("ask", "evidence_from", "unsure_from") if (v := getattr(block, k)) is not None})


def cost(models, before, after):
    """Dollars for the tokens between two readings of llms.METER, for the models that have a price."""
    prices = {m.model: m.price for m in models.values() if m.price}
    return sum((n - before.get(name, (0, 0))[i]) * prices[name][i] / 1e6 for name, tokens in after.items() if name in prices for i, n in enumerate(tokens))


def load(path) -> Settings:
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    models = {kind: {n: ModelSettings(name=n, **v) for n, v in data.get(kind, {}).items()} for kind in ("decision", "llm")}
    use = data.get("use", {})
    for kind in models:
        if use.get(kind) not in models[kind]:
            raise ValueError(f"[use] {kind} = {use.get(kind)!r} has no block [{kind}.{use.get(kind)}]")
    drafting = DraftingSettings(**data.get("drafting", data.get("consent", {})))        # [consent] is the block's old name
    for name in (drafting.writer, drafting.checker):
        if name is not None and name not in models["llm"]:
            raise ValueError(f"[drafting] names {name!r}, but there is no block [llm.{name}]")
    settings = Settings(models["decision"], models["llm"], FinderSettings(**data.get("finder", {})), use["decision"], use["llm"], drafting)
    for name in settings.decision:              # a wrong threshold or question is found now, not in the middle of a search
        settings.finder_for(name)
    return settings
