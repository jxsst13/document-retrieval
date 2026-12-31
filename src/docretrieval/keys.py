"""Models answer with passage keys only. Headings are looked up here, never taken from a model's answer."""
from __future__ import annotations

from .passages import Passage


def by_key(passages: list[Passage]) -> dict[str, Passage]:
    """Keys stay the same as long as the parsed document and the cutting do."""
    return {f"P{p.id}": p for p in passages}


def answer_schema(passages: list[Passage], topics: list[str]) -> dict:
    """JSON schema for structured output: a model that is held to it cannot return a key that does not exist."""
    picks = {"type": "array", "items": {"type": "string", "enum": list(by_key(passages))}}
    return {"type": "object", "properties": {t: picks for t in topics}, "required": list(topics), "additionalProperties": False}


def check(answer: dict, passages: list[Passage], topics: list[str]) -> tuple[dict[str, list[str]], list[str]]:
    """-> (valid keys per topic without repeats, problems). For models that cannot be held to a schema, and as a second check."""
    valid = by_key(passages)
    problems = [f"unknown topic {t!r}" for t in answer if t not in topics]
    kept = {}
    for t in topics:
        given = answer.get(t)
        if not isinstance(given, list):
            problems.append(f"{t}: no list")
            given = []
        problems += [f"{t}: unknown key {k!r}" for k in given if not isinstance(k, str) or k not in valid]
        kept[t] = list(dict.fromkeys(k for k in given if isinstance(k, str) and k in valid))
    return kept, problems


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
