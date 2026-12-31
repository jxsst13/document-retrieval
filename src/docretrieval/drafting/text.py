"""Plain text work without a model: sentences with keys, numbers, reading level."""
from __future__ import annotations

import re

WORDS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                    "seventeen eighteen nineteen twenty".split())} | {w: 10 * n for n, w in enumerate(
                                        "thirty forty fifty sixty seventy eighty ninety".split(), 3)}
TENS, ONES = "|".join(w for w, n in WORDS.items() if n > 19), "|".join(w for w, n in WORDS.items() if 0 < n < 10)
SIGN = r"(?:[+–-] ?)?"                                     # "day +30", "days -5 to -3"
CITATION = re.compile(r"\^\d[\d,–\s-]*\d|\^\d")        # reference numbers such as ^23, 24


def sentences(text):
    """The sentences of a passage. Very short pieces stay with the one before."""
    out = []
    for piece in re.split(r"(?<=[.!?;])\s+|\n", text):
        piece = piece.strip()
        if piece and out and len(piece) < 25:
            out[-1] += " " + piece
        elif piece:
            out.append(piece)
    return out


def sentence_keys(passages):
    """{"P35": passage} -> {"P35.1": first sentence, ...}. Models cite these keys, and code looks the words up."""
    return {f"{k}.{n}": s for k, p in passages.items() for n, s in enumerate(sentences(p["text"]), 1)}


def clock(text):
    """Times of day in one form: "16:30" -> "4:30", "22:00" -> "10"."""
    def one(m):
        hour, minute = int(m[1]), m[2]
        return f"{(hour - 1) % 12 + 1}" + (f":{minute}" if minute != "00" else "")
    return re.sub(r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])", one, text)


def numbers(text):
    """The numbers in a text, written as digits or as words. "one" and "two" as words are left out: "one of two groups" is mostly no quotation."""
    text = clock(CITATION.sub(" ", text))
    found = {float(n) for n in re.findall(r"\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d{3}\b)", "", text))}
    for tens, ones, word in re.findall(rf"\b(?:({TENS})[- ]({ONES})|([a-z]+))\b", text.lower()):
        if tens or word in WORDS and WORDS[word] > 2:
            found.add(float(WORDS[word] if word else WORDS[tens] + WORDS[ones]))
    return found - {0.0, 1.0}


def times(text):
    """Numbers with their unit of time: "45-minute", "1 to 2 months", "weeks 4 and 8", "day +30", "days 14 – 21" -> {(45, "minute"), (1, "month"), ...}."""
    text = CITATION.sub(" ", text.lower())
    text = re.sub(rf"\b({'|'.join(WORDS)})\b", lambda m: str(WORDS[m.group()]), text)
    found = re.findall(r"(\d+(?:\.\d+)?)(?:\s*(?:-|–|to|or|and)\s*(\d+(?:\.\d+)?))?[\s-]*(second|minute|hour|day|week|month|year)", text)
    after = re.findall(rf"\b(second|minute|hour|day|week|month|year)s? ({SIGN}\d+(?:(?:, ?{SIGN}\d+)*,?(?: and | or | to | through | ?[-–] ?){SIGN}\d+|(?:, ?{SIGN}\d+){{2,}})?)\b", text)
    return {(float(n), unit) for *pair, unit in found for n in pair if n} | {(float(n), unit) for unit, row in after for n in re.findall(r"\d+", row)}


# Words that most statements of a form have in common, so sharing them says nothing.
COMMON = set("about after also been before both could does each from have into just like more most must need other over same should some such than that their "
             "them then there these they this those time times unless until very what when where which while will with would your study visit visits week weeks "
             "month months".split())


def alike(a, b, least=5):
    """0 to 1: the share of the shorter text's longer words that the other one has too."""
    a, b = ({w for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) > 3 and w not in COMMON or w.isdigit()} for t in (a, b))
    return len(a & b) / min(len(a), len(b)) if min(len(a), len(b)) >= least else 0.0


def repeats(a, b, share=0.6, least=5):
    """Much the same words, and not about two visits ("At week 12 ...", "At week 24, which is 12 weeks ...") or two different amounts."""
    first, other = (re.search(r"\b(?:week|day|month|visit|session)\s+(\d+)", t.lower()) for t in (a, b))
    if first and other and first.group() != other.group():
        return False
    return alike(a, b, least) >= share and not (numbers(a) - numbers(b) and numbers(b) - numbers(a))


def syllables(word):
    word = re.sub(r"[^a-z]", "", word.lower())
    if not word:
        return 1
    count = len(re.findall(r"[aeiouy]+", word))
    if word.endswith("e") and not re.search(r"[^aeiouy]le$", word) and count > 1:
        count -= 1
    elif re.search(r"[^aeiouytd]ed$", word) and count > 1:          # asked, moved: the e is silent
        count -= 1
    elif re.search(r"[^aeiouyscxzgh]es$", word) and count > 1:      # times, minutes
        count -= 1
    return max(1, count)


def grade(text):
    """Flesch-Kincaid: the US school grade that can read the text. The syllables are estimated, so expect half a grade of error."""
    parts = [s for s in re.split(r"[.!?:]+(?:\s|$)|\n", text) if re.search(r"\w", s)]
    words = re.findall(r"[A-Za-z0-9][\w'’-]*", text)
    if not parts or not words:
        return 0.0
    return round(0.39 * len(words) / len(parts) + 11.8 * sum(map(syllables, words)) / len(words) - 15.59, 1)
