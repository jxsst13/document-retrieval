"""Draft -> Word file. The review copy has the evidence as comments in the margin and the app's own text on blue. The clean copy has neither.

    data = document(draft, template, review=True)       # the bytes of a .docx
"""
from __future__ import annotations

import io
import re

from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from .layout import blanks, heading, items, near
from .text import grade, sentence_keys

CHECK, MUST, NICE = "Please check", "Must fix", "Nice to have"
WRITTEN = "D6E6FA"          # light blue behind what the app wrote or picked. Yellow is for what a person must fill in.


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
        lines.append(f"{p.get('document') or source}{f' p. {p['page']}' if p['page'] else ''}, {p['heading']}: “{text}”")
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

    def written(self, run):
        """Marks text that the app wrote or picked, only in the review copy."""
        if self.review:
            shade = OxmlElement("w:shd")
            for name, value in (("val", "clear"), ("color", "auto"), ("fill", WRITTEN)):
                shade.set(qn(f"w:{name}"), value)
            run._r.get_or_add_rPr().append(shade)
        return run

    def blank(self, paragraph, text):
        run = paragraph.add_run(f"[{text}]")
        run.font.highlight_color = WD_COLOR_INDEX.YELLOW
        return run


def _pages(text):
    """"page 20, page 20 and page 22" -> "pages 20 and 22"."""
    def one(m):
        spans = re.findall(r"page (\d+)(?:[–-]page (\d+))?", m.group())
        found = list(dict.fromkeys(a if b in ("", a) else f"{a}–{b}" for a, b in spans))
        return "page " + found[0] if len(found) == 1 and found[0].isdigit() else f"pages {found[0]}" if len(found) == 1 else f"pages {', '.join(found[:-1])} and {found[-1]}"
    return re.sub(r"(?<!” )page \d+(?:(?:, and |, | and |–|-)page \d+)+", one, text)


def page_of(passage):
    """"page 12", and with its name if it is in another document than the source."""
    return (f"“{passage['document']}” " if passage.get("document") else "") + f"page {passage['page']}"


def named(text, saved):
    """The keys that code and models use (S25, P12.3) as words a reader can follow."""
    statements, passages = {s["id"]: s for s in saved["statements"]}, saved["passages"]

    def words(match):
        key = match.group()
        if other := statements.get(key):
            return f"“{' '.join(other['text'].split()[:8])} …”" + (f" under “{other['group']}”" if other.get("group") else "")
        passage = passages.get(key.split(".")[0], {})
        return page_of(passage) if passage.get("page") else key
    return _pages(re.sub(r"\b[SP]\d+(\.\d+)?\b", words, text))


def note(p, saved):
    """The paragraphs of one comment: what to do, the list if there is one, and the evidence."""
    words, why = sentence_keys(saved["passages"]), named(p.get("detail", "").strip(), saved)
    return ([f"{MUST if p.get('must_fix', True) else NICE}{', something may be missing here' if p.get('kind') == 'omission' else ''}: {named(p['text'], saved)}"]
            + [f"• {named(line, saved)}" for line in p.get("points", [])] + ([f"Why: {why}"] if why else [])
            + ([f"The missing words: “{words[p['sentence']]}”"] if p.get("sentence") in words else []) + ([f"See {pages}."] if (pages := seen_on(p, saved)) else []))


def by(p):
    """The author of a comment. Word can hide the comments of one author, so what is only nice to have has its own."""
    return "Checker" if p.get("must_fix", True) else "Optional"


def seen_on(p, saved):
    """The pages that a note rests on: "pages 19, 21 and 22"."""
    found = sorted({(saved["passages"][i].get("document", ""), saved["passages"][i]["page"]) for i in (k.split(".")[0] for k in [*p.get("where", []), p.get("sentence", "")]) if saved["passages"].get(i, {}).get("page")})
    each = {name: _pages(", ".join(f"page {n}" for other, n in found if other == name)) for name, _ in found}
    return ", ".join(f"“{name}” {pages}" if name else pages for name, pages in each.items())


def reading_note(draft):
    """One comment on the reading level of the whole form, instead of one on every section."""
    own = [(grade(s["text"]), s, saved) for saved in draft["sections"] for s in saved["statements"]]
    level = grade(" ".join(s["text"] for _, s, _ in own))
    if level <= draft["reading_grade"]:
        return []
    hardest = sorted(own, key=lambda o: -o[0])[:5]
    return [f"{NICE}: the text that the app wrote is at school grade {level:g}, and the aim is {draft['reading_grade']:g}. The sentences hardest to read, if you want to simplify:"] + [
        f"• {named(s['id'], saved)}" for _, s, saved in hardest]


def _blanks(form, section, saved):
    """What the source does not say: marked blanks, or what a person wrote there."""
    kind = form.kind
    if saved["statements"]:
        form.doc.add_heading("Other information", 3)
    for m in saved["missing"]:
        paragraph = form.doc.add_paragraph()
        if m["answer"].strip():
            form.comment([paragraph.add_run(m["answer"].strip())], "Evidence", [f"Written by a person. Not from the {kind.source}."])
        else:
            run = form.blank(paragraph, f"{kind.to_complete}: {section.blanks[m['rule']]}")
            form.comment([run], "Checker", [f"To fill in: the app did not find this in the {kind.source}, or not all of it."])


def _ready_made(form, item):
    """The template's own text, with what the site filled in."""
    for parts in item["paragraphs"]:
        paragraph = form.doc.add_paragraph(style="List Bullet" if item["style"] == "bullets" else None)
        for part in parts:
            if "text" in part or part["value"]:
                paragraph.add_run(part.get("text") or part["value"])
            else:
                form.blank(paragraph, f"{form.kind.to_complete}: {part['label']}")


def _choice(form, item, saved):
    """Nothing in the clean copy. In the review copy, why this text was picked, or that a person must still choose."""
    if not form.review:
        return
    source, labels = form.kind.source, {o["id"]: o["label"] for o in item["options"]}
    if not item["option"]:
        form.blank(form.doc.add_paragraph(), f"To choose in the app: {item['ask']} {' / '.join(labels.values())}")
        return
    run = form.doc.add_paragraph().add_run(f"[{item['ask']} {labels[item['option']]}]")
    run.italic = True
    if item["by"] != "person":
        form.written(run)
    form.comment([run], "Evidence", ["Chosen by a person." if item["by"] == "person" else f"{CHECK}: the app chose this text from the {source}."] + quotes(item, saved["passages"], source.capitalize()))


def _written(form, block, saved, problems):
    """The writer's statements, each with its evidence and the open notes of the checker."""
    source, paragraph, group = form.kind.source.capitalize(), None, ""
    own = [s for s in saved["statements"] if s["block"] == block.id]
    for s in own:
        if s["group"] != group:
            group = s["group"]
            if group:
                form.written(form.doc.add_heading(group, 3).runs[0])
        if block.style == "bullets":
            paragraph = form.doc.add_paragraph(style="List Bullet")
        elif paragraph is None:
            paragraph = form.doc.add_paragraph()
        else:
            paragraph.add_run(" ")
        fixed = block.stem if block.stem and s["text"].startswith(block.stem) else ""         # the template's beginning of the sentence
        runs = [paragraph.add_run(fixed)] if fixed else []
        if s["text"] != fixed:
            runs.append(form.written(paragraph.add_run(s["text"][len(fixed):])))
        evidence = quotes(s, saved["passages"], source)
        if s.get("edited"):
            evidence.append("The wording was changed by a person after drafting.")
        form.comment(runs, "Evidence", evidence)
        for p in problems:                          # one comment for one problem, so that each can be answered and resolved
            if near(p, saved) == s["id"] and p["kind"] != "reading":
                form.comment(runs, by(p), note(p, saved))
        if block.review and s is own[-1]:
            form.comment(runs, "Checker", [f"Reminder: {block.review}"])


def document(draft, template, review=True):
    kind = template.kind
    form = _Form(review, kind)
    doc, source = form.doc, kind.source.capitalize()
    head = doc.sections[0].header.paragraphs[0]
    head.text = f"DRAFT, {'review copy with evidence' if review else kind.unapproved}. " + template.notice
    head.runs[0].font.size = Pt(9)
    if review:                                      # on every page: what the colors mean
        legend = doc.sections[0].header.add_paragraph()
        form.written(legend.add_run("Blue"))
        legend.add_run(": the app wrote or picked this, please review. ")
        legend.add_run("Yellow").font.highlight_color = WD_COLOR_INDEX.YELLOW
        legend.add_run(": for you to fill in or choose. No color: the template's own words, or what a person typed.")
        legend.add_run(' Comments that say "Must fix" need an answer, "Nice to have" ones do not.')
        for run in legend.runs:
            run.font.size = Pt(9)
    fields = draft.get("fields", {})
    known = fields | {"title": draft["title"], "group": draft["group"].split(":")[0]}
    for label, name in template.cover:
        p = doc.add_paragraph()
        p.add_run(f"{label}: ").bold = True
        if label == template.cover[0][0]:
            form.comment(p.runs, "Optional", reading_note(draft))
        if not known.get(name):
            form.blank(p, kind.to_complete)
        elif name in fields:
            p.add_run(known[name])
        else:
            form.written(p.add_run(known[name]))
    for saved in draft["sections"]:
        section = template.section(saved["id"])
        title = doc.add_heading(heading(section, saved.get("choices")), 1)
        open_problems = [p for p in saved["problems"] if not p.get("accepted")]
        for p in open_problems:
            if near(p, saved) is None:              # what belongs to no statement stands at the heading
                form.comment(title.runs, by(p), note(p, saved))
        saved = saved | {"missing": blanks(section, saved)}
        left = bool(saved["missing"])
        for item in items(section, saved, template.fields, fields):
            filled = item["type"] != "written" or any(s["block"] == item["block"] for s in saved["statements"])
            if left and item["heading"] and item["type"] == "written" and section.block(item["block"]).optional:         # under a heading of their own, not under the last risk
                _blanks(form, section, saved)
                left = False
            if item["heading"] and (filled or not section.block(item["block"]).optional) and (review or item["type"] != "choice" or _has_text(section, item)):
                doc.add_heading(item["heading"], 2)
            if item["type"] == "text":
                _ready_made(form, item)
            elif item["type"] == "choice":
                _choice(form, item, saved)
            else:
                _written(form, section.block(item["block"]), saved, open_problems)
                if not filled and not section.block(item["block"]).optional and not saved["missing"]:
                    form.blank(doc.add_paragraph(), f"{kind.to_complete}: this part has no text yet")
        if left:
            _blanks(form, section, saved)
    for p in doc.paragraphs:
        if p.style.name.startswith("Heading"):
            p.paragraph_format.keep_with_next = True
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def _has_text(section, item):
    """Whether the chosen option puts a text under its heading, or a later part belongs to it."""
    chosen = next((o for o in section.block(item["block"]).options if o.id == item["option"]), None)
    return bool(chosen and chosen.text) or any(b.only_if.get(item["block"]) == item["option"] for b in section.blocks)
