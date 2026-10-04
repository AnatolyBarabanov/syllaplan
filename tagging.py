"""
SyllaPlan - word tagging for announcements.

Every word of an announcement gets one tag:

    COURSE  which course        "441", "CMPSC 463", "compilers", "Dr. Mejia"
    TYPE    what kind of event  "quiz", "Mid-term Exam", "Homework 4"
    DATE    when                "next class", "Sept. 30 (Wednesday)", "tomorrow"
    TIME    clock time          "11:15am - 12:05pm", "11:59 pm"
    TOPIC   what it covers      "Lecture notes 4-5", "Constraint Satisfaction Problems"
    O       everything else

    We  will  have  a  quiz  in  the  next  class  on  CSPs
    O   O     O     O  TYPE  O   O    DATE  DATE   O   TOPIC

This file has the shared pieces: the tokenizer, a compact notation for writing
labels by hand, span helpers, and the RULE-BASED tagger (hand-written patterns).
hmm_tagger.py has the LEARNED tagger; the two are compared on the same data.
"""

from __future__ import annotations

import difflib
import re

import announcement_parser as ap
import course_context as cc

TAGS = ["COURSE", "TYPE", "DATE", "TIME", "TOPIC", "O"]

TOKEN_RE = re.compile(
    r"\d{1,2}:\d{2}\s?(?:am|pm)?"            # 11:15am, 11:59 pm
    r"|\d+(?:st|nd|rd|th)?"                   # 30, 22th
    r"|[A-Za-z]+(?:['’][a-z]+)?"              # words, Monday's
    r"|[^\sA-Za-z\d]",                        # punctuation, one char each
    re.I)


def tokenize(text: str) -> list[tuple[str, int, int]]:
    """Words with their character offsets."""
    return [(m.group(), m.start(), m.end()) for m in TOKEN_RE.finditer(text)]


def words(text: str) -> list[str]:
    return [t for t, _, _ in tokenize(text)]


# ---------------------------------------------------------------------------
# Bracket notation for writing labels by hand
#   "We will have a [quiz|TYPE] in the [next class|DATE]."
# ---------------------------------------------------------------------------

BRACKET_RE = re.compile(r"\[([^\[\]|]+)\|([A-Z]+)\]")


def from_brackets(marked: str) -> tuple[str, list[str], list[str]]:
    """Return plain text, tokens, tags."""
    plain, spans, pos = [], [], 0
    out_len = 0
    for m in BRACKET_RE.finditer(marked):
        before = marked[pos:m.start()]
        plain.append(before)
        out_len += len(before)
        inner, tag = m.group(1), m.group(2)
        if tag not in TAGS:
            raise ValueError(f"Unknown tag {tag} in: {marked}")
        spans.append((out_len, out_len + len(inner), tag))
        plain.append(inner)
        out_len += len(inner)
        pos = m.end()
    plain.append(marked[pos:])
    text = "".join(plain)
    toks = tokenize(text)
    return text, [t for t, _, _ in toks], tags_from_spans(toks, spans)


def to_brackets(tokens: list[str], tags: list[str]) -> str:
    out, i = [], 0
    while i < len(tokens):
        if tags[i] == "O":
            out.append(tokens[i])
            i += 1
            continue
        j = i
        while j + 1 < len(tokens) and tags[j + 1] == tags[i]:
            j += 1
        out.append(f"[{' '.join(tokens[i:j + 1])}|{tags[i]}]")
        i = j + 1
    return " ".join(out)


def tags_from_spans(toks: list[tuple[str, int, int]], spans: list[tuple[int, int, str]]) -> list[str]:
    tags = ["O"] * len(toks)
    for s, e, tag in spans:
        for i, (_, ts, te) in enumerate(toks):
            if ts < e and te > s:
                tags[i] = tag
    return tags


def spans(tags: list[str]) -> list[tuple[int, int, str]]:
    """Maximal runs of the same non-O tag: (first token, last token + 1, tag)."""
    out, i = [], 0
    while i < len(tags):
        if tags[i] == "O":
            i += 1
            continue
        j = i
        while j + 1 < len(tags) and tags[j + 1] == tags[i]:
            j += 1
        out.append((i, j + 1, tags[i]))
        i = j + 1
    return out


# ---------------------------------------------------------------------------
# Rule-based tagger (hand-written patterns, the baseline)
# ---------------------------------------------------------------------------

WD = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tues?|wed|thur?s?|fri|sat|sun)\b"
MON = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"

RULES: list[tuple[str, str]] = [
    # lowest priority first: later rules overwrite earlier ones
    ("TOPIC", r"\b(?:lecture notes?|lectures?|chapters?|exercises?|steps?)[\s-]*\d+"
              r"(?:\s*(?:-|–|to|through|and|&|,)\s*(?:lecture notes?|lectures?|chapters?|steps?)?[\s-]*\d+)*"),
    ("TOPIC", r"\bfirst\s+\d+\s+(?:[\w-]+\s+){0,3}exercises\b"),
    ("TOPIC", r"\b(?:csps?|hmms?|mdps?|drracket)\b"),
    ("TYPE", r"\b(?:final exam|mid-?term exam|mid-?term|exam|test|quiz(?:zes)?|assessment|presentation|"
             r"homework|hw|assignment|problem set)(?:\s*[-#]?\s*\d{1,2}\b)?"),
    ("TYPE", r"\bproject\s*[-#]?\s*\d{1,2}\b"),
    ("COURSE", r"\b(?:cmpsc|cs|ist)\s*-?\s*\d{3}w?\b|\b(?:441|460|463|470|488|440)\b"),
    ("DATE", rf"\b{MON}\s+\d{{1,2}}(?:st|nd|rd|th)?\b(?:,?\s*\d{{4}})?(?:\s*\(\s*{WD}\s*\))?"),
    ("DATE", rf"\b{WD},?\s+{MON}\s+\d{{1,2}}(?:st|nd|rd|th)?\b(?:,?\s*\d{{4}})?"),
    ("DATE", r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b"),
    ("DATE", rf"\b(?:next|this|coming|following)\s+(?:week\s+)?(?:{WD}|week\b|class\b|lecture\b|session\b)"),
    ("DATE", rf"\bin\s+(?:a|one|two|three|\d+)\s+(?:days?|weeks?)(?:\s+on\s+{WD})?"),
    ("DATE", r"\b(?:back|by)\s+(?:a|one|two|\d+)\s+(?:days?|weeks?)\b"),
    ("DATE", rf"\b{WD}(?:'s)?|\b(?:today|tonight|tomorrow)\b|\bafter\s+(?:thanksgiving|the\s+break|break)\b"),
    ("TIME", r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm)\s*(?:-|–|to)\s*\d{1,2}(?::\d{2})?\s*(?:am|pm)|\b\d{1,2}:\d{2}\s*(?:am|pm)?|\b\d{1,2}\s*(?:am|pm)\b"),
]


def _rule_spans(text: str, data: dict) -> list[tuple[int, int, str]]:
    low = text.lower()
    found = []
    base = {"TOPIC": 0, "TYPE": 1, "COURSE": 3, "DATE": 4, "TIME": 5}
    for tag, pat in RULES:
        for m in re.finditer(pat, low, re.I):
            found.append((m.start(), m.end(), tag, base[tag]))
    # course nicknames, titles, instructor names
    # one-word nicknames ("algorithms") are weaker than a schedule topic; full names are stronger
    names = {a: 1.5 if " " not in a else 2.5 for a in ap.COURSE_ALIASES}
    for c in data["courses"]:
        names[c["title"].lower()] = 2.5                     # full course title: stronger
        surname = _plain(c.get("instructor", "")).lower()
        if surname:
            names[surname.split()[-1]] = 2.5
    for name in sorted(names, key=len, reverse=True):
        for m in re.finditer(rf"\b(?:dr\.?\s+|prof\.?\s+)?{re.escape(name)}\b", _plain(low)):
            found.append((m.start(), m.end(), "COURSE", names[name]))
    # a whole line that is a schedule topic (a list of lectures)
    pos = 0
    for line in text.splitlines(keepends=True):
        clean = line.strip(" -•*\t\r\n")
        for c in data["courses"]:
            if clean and any(difflib.SequenceMatcher(None, clean.lower(), t.lower()).ratio() >= 0.85
                             for t in cc.schedule_topics(c)):
                start = pos + line.index(clean)
                found.append((start, start + len(clean), "TOPIC", 2))
                break
        pos += len(line)
    # schedule topics: tag the words of the matched topic part
    for c in data["courses"]:
        for topic in cc.match_topics(text, c):
            for part in [topic] + re.split(r"\s+-\s+|;|:|,|/", topic):
                toks = set(cc.tokens(part))
                if len(toks) >= 2 and toks <= set(cc.tokens(text)):
                    for tok, s, e in tokenize(text):
                        if cc.tokens(tok) and cc.tokens(tok)[0] in toks:
                            found.append((s, e, "TOPIC", 2))
    # later spans overwrite earlier ones: sort by priority
    return [(s, e, t) for s, e, t, _ in sorted(found, key=lambda x: x[3])]


def _plain(s: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))


def rule_tag(text: str, data: dict) -> tuple[list[str], list[str]]:
    toks = tokenize(text)
    return [t for t, _, _ in toks], tags_from_spans(toks, _rule_spans(text, data))
