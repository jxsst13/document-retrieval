"""Passages to requests that fit."""
from groundeddraft.finding.finder import Finder
from groundeddraft.finding.packing import pack
from helpers import DECISION, DOC


def test_pack_keeps_order_and_puts_an_oversized_passage_alone():
    P = Finder(DECISION, None).passages(DOC)
    parts = pack(P, lambda p: 5000 if p.id == P[7].id else 100, 1000)
    assert [p for part in parts for p in part] == P and [P[7]] in parts
    assert pack([], len, 10) == []
