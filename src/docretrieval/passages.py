"""Document Parser JSON -> numbered passages that keep their heading path."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Passage:
    id: int
    section_id: str
    path: tuple[str, ...]
    page: int
    text: str
    refs: tuple[str, ...] = ()      # ids of the sections it points to
    places: tuple = ()              # (page, (left, top, right, bottom)) of the blocks it comes from, in points

    @property
    def heading(self) -> str:
        return " > ".join(self.path)


def block_text(block: dict) -> str:
    if block["type"] == "table":
        rows: dict[int, list[str]] = {}
        for cell in block["cells"]:
            rows.setdefault(cell["row"], []).append(cell["text"])
        body = "\n".join(" | ".join(row) for _, row in sorted(rows.items()))
        return f"{block.get('caption') or 'Table'}\n{body}"
    return block.get("text") or ""


def block_refs(block: dict) -> list[str]:
    holders = [block, *block.get("cells", [])]
    return [link["section"] for h in holders for link in h.get("links", []) if "section" in link]


def block_places(block: dict) -> list:
    return [(r["page"], tuple(r["bbox"])) for r in block.get("regions") or [block] if r.get("page") and r.get("bbox")]


def split(text: str, max_chars: int) -> list[str]:
    parts, current = [], ""
    for piece in re.split(r"(?<=[.!?;])\s+|\n", text):
        if current and len(current) + len(piece) > max_chars:
            parts.append(current)
            current = ""
        current = f"{current} {piece}".strip()
    return parts + ([current] if current else [])


def table_head(block: dict) -> str:
    """Caption and header row, to repeat above every later part of a long table."""
    if block["type"] != "table" or not block["cells"]:
        return ""
    first = min(cell["row"] for cell in block["cells"])
    header = " | ".join(cell["text"] for cell in block["cells"] if cell["row"] == first)
    return f"{block.get('caption') or 'Table'} (continued)\n{header[:300]}\n"


def passages(doc: dict, max_chars: int = 1200) -> list[Passage]:
    """Neighbouring blocks of a section are joined up to max_chars; passages never cross a section border.
    A repeated table head comes on top of max_chars, so that it does not change where passages are cut."""
    out: list[Passage] = []

    def add(section_id, path, items):
        text = "\n".join(t for t, *_ in items)
        if len(text.strip()) >= 25:
            refs = tuple(dict.fromkeys(r for i in items for r in i[2]))
            places = tuple(dict.fromkeys(q for i in items for q in i[4]))
            out.append(Passage(len(out), section_id, tuple(path), items[0][1], items[0][3] + text, refs, places))

    def section(section_id, path, blocks, children):
        items: list = []
        for block in blocks:
            for n, part in enumerate(split(block_text(block), max_chars)):
                if items and sum(len(i[0]) for i in items) + len(part) > max_chars:
                    add(section_id, path, items)
                    items = []
                items.append((part, block["page"], block_refs(block), table_head(block) if n else "", block_places(block)))
        if items:
            add(section_id, path, items)
        for child in children:
            section(child["id"], [*path, child["title"]], child["blocks"], child["children"])

    section("", ["(start)"], doc["preamble"], [])
    for s in doc["sections"]:
        section(s["id"], [s["title"]], s["blocks"], s["children"])
    return out
