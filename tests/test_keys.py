import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from docretrieval.keys import answer_schema, by_key, check, check_scores  # noqa: E402
from docretrieval.passages import passages  # noqa: E402

DOC = passages(json.loads((ROOT / "data/NCT04973696.json").read_text()))


def test_only_valid_keys_survive():
    kept, problems = check({"risks": ["P1", "P9999", 3, "P1", "Section 2.1"], "other": []}, DOC, ["risks", "purpose"])
    assert kept == {"risks": ["P1"], "purpose": []}
    assert len(problems) == 5          # unknown topic, three bad keys, missing topic


def test_schema_lists_every_key():
    schema = answer_schema(DOC, ["risks"])
    assert schema["properties"]["risks"]["items"]["enum"] == list(by_key(DOC)) and len(by_key(DOC)) == len(DOC)


def test_scoring_replies():
    assert check_scores(["a", "b"], {"a": 0.2, "b": 0}) == []
    assert check_scores(["a", "b"], {"a": 0, "b": 0.0}) == ["every value is zero"]
    assert len(check_scores(["a", "b"], {"a": 1.2, "c": 0})) == 3
