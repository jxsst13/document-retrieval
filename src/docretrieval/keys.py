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
