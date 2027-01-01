"""Document Parser's JSON to numbered passages."""
from groundeddraft.finding.passages import passages

LONG = "This sentence is long enough to be a passage."


def paragraph(text, page=1, **more):
    return {"type": "paragraph", "text": text, "page": page, "bbox": [1, 2, 3, 4], **more}


def section(i, title, blocks, children=()):
    return {"id": i, "title": title, "blocks": blocks, "children": list(children)}


def doc(*sections, preamble=()):
    return {"preamble": list(preamble), "sections": list(sections)}


def test_a_passage_keeps_its_headings_and_never_crosses_a_section():
    P = passages(doc(section("s1", "Risks", [paragraph(LONG), paragraph("It goes on.", page=2)], [section("s2", "Rare ones", [paragraph(LONG, page=3)])]), preamble=[paragraph(LONG)]))
    assert [(p.id, p.section_id, p.heading, p.page) for p in P] == [(0, "", "(start)", 1), (1, "s1", "Risks", 1), (2, "s2", "Risks > Rare ones", 3)]
    assert P[1].text == LONG + "\nIt goes on." and P[1].places == ((1, (1, 2, 3, 4)), (2, (1, 2, 3, 4)))


def test_long_text_is_cut_between_sentences_and_scraps_are_left_out():
    sentences = [f"Sentence number {n} says something of its own." for n in range(20)]
    P = passages(doc(section("s", "A", [paragraph(" ".join(sentences))]), section("t", "B", [paragraph("Page 3")])), max_chars=200)
    assert len(P) > 3 and all(len(p.text) <= 200 and p.text.endswith(".") for p in P) and " ".join(p.text for p in P).split() == " ".join(sentences).split()


def test_every_part_of_a_long_table_has_its_head():
    cells = [{"row": r, "text": t} for r in range(30) for t in (("Visit", "What happens") if not r else (f"Visit {r}", "Blood is taken"))]
    P = passages(doc(section("s", "A", [{"type": "table", "page": 1, "caption": "Table 1", "cells": cells}])), max_chars=300)
    assert len(P) > 1 and P[0].text.startswith("Table 1") and all(p.text.startswith("Table 1 (continued)\nVisit | What happens\n") for p in P[1:])


def test_links_to_other_sections_are_kept():
    linked = paragraph(LONG, links=[{"section": "s9"}, {"url": "https://x"}, {"section": "s9"}])
    assert passages(doc(section("s", "A", [linked])))[0].refs == ("s9",)
