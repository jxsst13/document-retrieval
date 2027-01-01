"""Which parts stand in a section, and where a note belongs."""
import json

from groundeddraft.drafting import layout
from groundeddraft.drafting.layout import near
from helpers import PASSAGES, TEMPLATE, pick, statement


def test_choices_decide_which_ready_made_text_stands():
    data, words = TEMPLATE.section("data"), lambda choices: json.dumps(layout.items(data, {"choices": choices}, TEMPLATE.fields, {}))
    both, only = pick(material="both", boxes="yes", saved="yes"), pick(material="data", boxes="yes", saved="no")
    assert "Your specimens and data" in words(both) and "I give permission for my identifiable specimens and data to be stored" in words(both)
    assert "specimen" not in words(only).lower().replace('"specimens', "").split("does the study collect")[-1] and "permission for my identifiable" not in words(only)
    assert layout.heading(data, only).endswith("USING YOUR DATA")
    payment = TEMPLATE.section("payment")
    assert layout.undecided(payment, {"choices": pick(payment=None)}) == ["payment"] and layout.undecided(payment, {"choices": pick(payment="none")}) == []
    assert layout.undecided(payment, {"choices": pick(payment="paid")}) == ["tax"]
    assert layout.undecided(payment, {"choices": {"payment": {"option": "none", "by": "model", "cites": ["P7.1"]}}}) == ["payment"]          # to confirm
    assert [b.id for b in layout.to_write(payment, pick(payment="none")).blocks] == [] and [b.id for b in layout.to_write(payment, pick(payment=None)).blocks] == ["amount"]
    unknown = {"missing": [{"rule": "amount", "answer": ""}]}
    assert [len(layout.blanks(payment, unknown | {"choices": pick(payment=o)})) for o in ("paid", "none", None)] == [1, 0, 0]


def test_a_note_stands_where_it_belongs():
    saved = {"statements": [statement("S1", cites=["P7.1"]), statement("S2", cites=["P9.1"]), statement("S3", cites=["P9.4"])], "passages": PASSAGES}
    whole = lambda **more: {"statement": None, "kind": "rule", "text": "Add this."} | more
    assert near(whole(kind="omission", sentence="P9.3"), saved) == "S3" and near(whole(kind="omission", sentence="P8.1"), saved) is None
    assert near(whole(among=["S2", "S3"]), saved) == "S2" and near(whole(where=["P9.1", "S3"]), saved) == "S3" and near(whole(), saved) is None
    assert near(whole(among=["S2", "S3"], points=["a", "b"]), saved) is None
    assert near({"statement": "S1", "text": ""}, saved) == "S1"
