"""Draft -> Word file. The review copy has the evidence as comments in the margin, the clean copy has none.

    data = document(draft, template, review=True)       # the bytes of a .docx
"""
from __future__ import annotations

import io
import re

from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from .text import sentence_keys

CHECK = "Please check"


def _plain(style, size, bold=None):
    style.font.name, style.font.size, style.font.color.rgb = "Times New Roman", Pt(size), RGBColor(0, 0, 0)
    if style.element.rPr is not None and style.element.rPr.rFonts is not None:
        fonts = style.element.rPr.rFonts
        for name in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            fonts.attrib.pop(qn(f"w:{name}"), None)
    if bold is not None:
        style.font.bold = bold


def quotes(statement, passages, source="Protocol"):
    """The source's own words behind a statement, looked up by key: one line per passage, neighbouring sentences together."""
    keys, out = sentence_keys(passages), {}
    for c in statement["cites"]:
        if c in keys:
            out.setdefault(c.split(".")[0], []).append(int(c.split(".")[1]))
    lines = []
    for k, numbers in sorted(out.items(), key=lambda i: int(i[0][1:])):
        text, last = "", None
        for n in sorted(numbers):
            text += ("" if last is None else " " if n == last + 1 else " [...] ") + keys[f"{k}.{n}"]
            last = n
        p = passages[k]
        lines.append(f"{source}{f' p. {p['page']}' if p['page'] else ''}, {p['heading']}: “{text}”")
    return lines


class _Form:
    def __init__(self, review, kind):
        self.doc, self.review, self.kind = Document(), review, kind
        for name, size, bold in (("Normal", 12, None), ("Heading 1", 13, True), ("Heading 2", 12, True), ("Heading 3", 12, True), ("List Bullet", 12, None)):
            _plain(self.doc.styles[name], size, bold)
        self.doc.styles["Normal"].paragraph_format.space_after = Pt(6)

    def comment(self, runs, author, lines):
        """Only in the review copy."""
        if self.review and lines and runs:
            note = self.doc.add_comment(runs, text=lines[0], author=author, initials=author[0])
            for line in lines[1:]:
                note.add_paragraph(line)

    def blank(self, paragraph, text):
        run = paragraph.add_run(f"[{text}]")
        run.font.highlight_color = WD_COLOR_INDEX.YELLOW
        return run


def named(text, saved):
    """The keys that code and models use (S25, P12.3) as words a reader can follow."""
    texts, passages = {s["id"]: s["text"] for s in saved["statements"]}, saved["passages"]

    def words(match):
        key = match.group()
        if key in texts:
            return f"“{' '.join(texts[key].split()[:8])} …”"
        page = passages.get(key.split(".")[0], {}).get("page")
        return f"page {page}" if page else key
    return re.sub(r"\b[SP]\d+(\.\d+)?\b", words, text)


def _blanks(form, section, saved):
    """What the source does not say: marked blanks, or what a person wrote there."""
    kind = form.kind
    form.doc.add_heading("Other information", 3)
    for m in saved["missing"]:
        paragraph = form.doc.add_paragraph()
        if m["answer"].strip():
            form.comment([paragraph.add_run(m["answer"].strip())], "Evidence", [f"Written by a person. Not from the {kind.source}."])
        else:
            run = form.blank(paragraph, f"{kind.to_complete}: {section.blanks[m['rule']]}")
            form.comment([run], "Checker", [f"The {kind.source} passages do not say this, or say it only in part."])


def document(draft, template, review=True):
    kind = template.kind
    form = _Form(review, kind)
    doc, source = form.doc, kind.source.capitalize()
    head = doc.sections[0].header.paragraphs[0]
    head.text = f"DRAFT, {'review copy with evidence' if review else kind.unapproved}. " + template.notice
    head.runs[0].font.size = Pt(9)
    known = {"title": draft["title"], "group": draft["group"].split(":")[0]}
    for label, value in ((label, known.get(value)) for label, value in template.cover):
        p = doc.add_paragraph()
        p.add_run(f"{label}: ").bold = True
        p.add_run(value) if value else form.blank(p, kind.to_complete)
    for saved in draft["sections"]:
        section = template.section(saved["id"])
        heading = doc.add_heading(section.heading, 1)
        open_problems = [p for p in saved["problems"] if not p.get("accepted")]
        whole = [p for p in open_problems if not p["statement"]]
        if hard := sum(p["kind"] == "reading" for p in open_problems):         # one comment, not one on every statement
            whole.append({"text": f"The text is harder to read than school grade {draft['reading_grade']:g}. Hardest: {hard} statement{'s' * (hard > 1)}, marked in the app."})
        words = sentence_keys(saved["passages"])
        form.comment(heading.runs, "Checker", [f"{CHECK}: {named(p['text'], saved)}" + (f" {source}: “{words[p['sentence']]}”" if p.get("sentence") in words else "") for p in whole])
        for block in [*section.blocks, None]:
            if saved["missing"] and (block is None or block.heading):           # under a heading of their own, not under the last risk
                _blanks(form, section, saved)
                saved = saved | {"missing": []}
            if block is None:
                break
            own = [s for s in saved["statements"] if s["block"] == block.id]
            if own and block.heading:
                doc.add_heading(block.heading, 2)
            paragraph, group = None, ""
            for s in own:
                if s["group"] != group:
                    group = s["group"]
                    if group:
                        doc.add_heading(group, 3)
                if block.style == "bullets":
                    paragraph = doc.add_paragraph(style="List Bullet")
                elif paragraph is None:
                    paragraph = doc.add_paragraph()
                else:
                    paragraph.add_run(" ")
                run = paragraph.add_run(s["text"])
                evidence = quotes(s, saved["passages"], source)
                if s.get("edited"):
                    evidence.append("The wording was changed by a person after drafting.")
                form.comment([run], "Evidence", evidence)
                form.comment([run], "Checker", [f"{CHECK}: {named(p['text'], saved)}" for p in open_problems if p["statement"] == s["id"] and p["kind"] != "reading"])
                if block.review and s is own[-1]:
                    form.comment([run], "Checker", [f"{CHECK}: {block.review}"])
    for p in doc.paragraphs:
        if p.style.name.startswith("Heading"):
            p.paragraph_format.keep_with_next = True
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()
