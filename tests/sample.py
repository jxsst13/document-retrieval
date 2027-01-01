"""A made-up study protocol in Document Parser's JSON, about as long as a real one, so that the tests need no files from data/."""


def _block(kind, page, **rest):
    return {"type": kind, "page": page, "bbox": [70, 100, 540, 180], **rest}


def _table(page, rows):
    cells = [{"row": r, "col": c, "text": text} for r, row in enumerate(rows) for c, text in enumerate(row)]
    return _block("table", page, caption="Table 1. Visits", cells=cells)


def _section(n, sections=13, paragraphs=14):
    sentence = "In part {} of the made-up study, people in group {} come to visit {} and the study team writes down how they feel. "
    # the second paragraph is longer than one passage, so it is cut
    blocks = [_block("paragraph", n + 1, text="".join(sentence.format(n, p, v) for v in range(1, 13 if p == 2 else 9)).strip()) for p in range(1, paragraphs + 1)]
    blocks[0]["links"] = [{"section": f"s{n % sections + 1}"}]
    if n == 2:                      # longer than one passage, so its head is repeated
        blocks.append(_table(n + 1, [["Visit", "What happens"], *([f"Visit {v}", "Blood pressure, a blood sample and a short talk"] for v in range(1, 40))]))
    child = {"id": f"s{n}.1", "title": f"More on part {n}", "blocks": [_block("paragraph", n + 1, text=f"Part {n} ends when everyone in it has had the last visit.")], "children": []}
    return {"id": f"s{n}", "title": f"Part {n}", "blocks": blocks, "children": [child]}


def protocol():
    return {"title": "A made-up study", "n_pages": 14, "warnings": [], "preamble": [_block("paragraph", 1, text="Protocol of a made-up study, for tests only.")],
            "sections": [_section(n) for n in range(1, 14)]}
