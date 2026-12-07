"""
Syllentra - course context for understanding announcements.

Professors rarely write full dates when they speak in class. They say
"quiz in the next class on genetic algorithms and CSPs". Two kinds of course
knowledge make that understandable:

  * the MEETING PATTERN: "next class" = the next day this course meets
    (skipping breaks and cancelled/asynchronous days)
  * the TOPIC SCHEDULE: "genetic algorithms", "CSPs" = lectures listed in the
    syllabus schedule, which also tells us WHICH course is meant
"""

from __future__ import annotations

import difflib
import re
from datetime import date, timedelta

DAY_CODES = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}

NEXT_CLASS_RE = re.compile(r"\b(next|following|upcoming)\s+(class|lecture|session|meeting)\b", re.I)
TODAY_CLASS_RE = re.compile(r"\b(today'?s class|in class today|this class|end of (today'?s )?class)\b", re.I)

# Abbreviations students and professors use for schedule topics.
ABBREVIATIONS = {
    r"\bcsps?\b": "constraint satisfaction problems",
    r"\bhmms?\b": "hidden markov models",
    r"\bmdps?\b": "markov decision processes",
    r"\bbayes nets?\b": "bayes networks",
    r"\bbfs\b": "breadth first search",
    r"\bdfs\b": "depth first search",
    r"\bmsts?\b": "spanning tree",
    r"\bfol\b": "first order logic",
    r"\bllms?\b": "large language models",
    r"\basts?\b": "abstract syntax tree",
    r"\bdsls?\b": "domain specific language",
    r"\bnfas?\b": "nfa finite automata",
    r"\bdfas?\b": "dfa finite automata",
    r"\bcfgs?\b": "context free grammars",
}
STOP = {"and", "the", "of", "a", "an", "to", "in", "on", "for", "with", "part", "intro", "introduction",
        "basic", "basics", "how", "does", "work", "what", "is", "are", "we", "will", "be", "about"}
NOT_A_TOPIC = re.compile(r"exam|quiz|presentation|in-class assignment|peer review|holiday|syllabus|"
                         r"project (proposal|review)|final project", re.I)


# ---------------------------------------------------------------------------
# Meeting pattern
# ---------------------------------------------------------------------------

def meets_on(data: dict, course: dict, day: date) -> bool:
    sem = data["semester"]
    if not (date.fromisoformat(sem["start"]) <= day <= date.fromisoformat(sem["end"])):
        return False
    if any(date.fromisoformat(b["start"]) <= day <= date.fromisoformat(b["end"]) for b in sem["breaks"]):
        return False
    if any(x["course"] == course["id"] and x["date"] == day.isoformat() and x.get("kind") == "no_class"
           for x in data.get("class_exceptions", [])):
        return False
    return any(day.weekday() == DAY_CODES[d] for m in course["meetings"] for d in m["days"])


def next_meeting(data: dict, course: dict, after: date) -> date | None:
    for i in range(1, 22):
        d = after + timedelta(days=i)
        if meets_on(data, course, d):
            return d
    return None


def class_relative_date(text: str, data: dict, course: dict | None, ref: date) -> date | None:
    """'next class' / 'today's class' -> a real date, if we know the course."""
    if course is None:
        return None
    if NEXT_CLASS_RE.search(text):
        return next_meeting(data, course, ref)
    if TODAY_CLASS_RE.search(text) and meets_on(data, course, ref):
        return ref
    return None


# ---------------------------------------------------------------------------
# Topic schedule
# ---------------------------------------------------------------------------

def _stem(w: str) -> str:
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def tokens(text: str) -> list[str]:
    low = text.lower()
    for pat, full in ABBREVIATIONS.items():
        low = re.sub(pat, full, low)
    return [_stem(w) for w in re.findall(r"[a-z]+", low) if w not in STOP]


def schedule_topics(course: dict) -> list[str]:
    seen, out = set(), []
    for item in course.get("schedule", []):
        t = item["topic"].strip()
        if t and not NOT_A_TOPIC.search(t) and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def match_topics(text: str, course: dict) -> list[str]:
    """Schedule topics mentioned in the text.

    1. A line that IS a schedule topic (a list of lectures) wins outright.
    2. Otherwise a topic matches when every content word of one of its parts
       ("Genetic Algorithms" in "Search Optimization - Genetic Algorithms")
       appears in the text; parts need 2+ words to avoid accidental matches.
    """
    topics = schedule_topics(course)
    lines = [l.strip(" -•*\t") for l in text.splitlines() if l.strip()]
    by_line = []
    for line in lines:
        best = max(topics, key=lambda t: difflib.SequenceMatcher(None, line.lower(), t.lower()).ratio(), default=None)
        if best and difflib.SequenceMatcher(None, line.lower(), best.lower()).ratio() >= 0.85 and best not in by_line:
            by_line.append(best)
    if by_line:
        return by_line

    have = set(tokens(text))
    matched: list[tuple[str, set]] = []
    for t in topics:
        for part in [t] + re.split(r"\s+-\s+|;|:|,|/|\s+and\s+|&", t):   # "Search Trees and Hash Tables" -> two parts
            toks = set(tokens(part))
            if len(toks) >= 2 and toks <= have:
                matched.append((t, toks))
                break
    # Drop a topic whose matched words are a strict subset of another match.
    return [t for t, ts in matched if not any(ts < other for _, other in matched)]


def course_from_topics(text: str, data: dict) -> str | None:
    """The one course whose schedule the text talks about, if exactly one."""
    hits = {c["id"]: match_topics(text, c) for c in data["courses"]}
    hits = {cid: m for cid, m in hits.items() if m}
    return next(iter(hits)) if len(hits) == 1 else None


def topic_dates(course: dict) -> dict[str, date]:
    """Schedule topic -> the date it is taught (only for schedules with real dates)."""
    out = {}
    for item in course.get("schedule", []):
        if item.get("date") and item["topic"] not in out:
            out[item["topic"]] = date.fromisoformat(item["date"])
    return out


def untaught_topics(course: dict, topics: list[str], quiz_day: date) -> list[tuple[str, date]]:
    """Topics that, per the schedule, are taught only after the quiz date."""
    dates = topic_dates(course)
    return [(t, dates[t]) for t in topics if t in dates and dates[t] > quiz_day]


# ---------------------------------------------------------------------------
# What will the quiz cover?  (prediction from the syllabus schedule)
# ---------------------------------------------------------------------------

def _week_of(data: dict, day: date) -> int | None:
    for w, span in data["semester"]["weeks"].items():
        start = date.fromisoformat(span["start"])
        if start <= day < start + timedelta(days=7):
            return int(w)
    return None


def _event_day(ev: dict) -> date | None:
    if ev.get("date"):
        return date.fromisoformat(ev["date"])
    if ev.get("window"):
        return date.fromisoformat(ev["window"]["start"])
    return None


def predict_coverage(data: dict, course: dict, day: date, etype: str = "quiz",
                     exclude_id: str | None = None) -> dict | None:
    """Topics taught since the previous assessment - what a quiz on `day` probably covers.

    * a quiz covers lectures since the previous quiz or exam (including the lecture
      held on that day, since quizzes usually happen at the start of class)
    * an exam covers lectures since the previous exam (or since the start)
    Works with dated schedules (CMPSC 441) and week-numbered ones (CMPSC 460, 463).
    Returns None when the syllabus has no usable schedule (CMPSC 470).
    """
    kinds = ("quiz", "exam", "final_exam") if etype == "quiz" else ("exam", "final_exam")
    prev = None
    for ev in course["events"]:
        d = _event_day(ev)
        end = date.fromisoformat(ev["window"]["end"]) if ev.get("window") else d
        if d and d <= day <= end:
            continue                      # that's the event itself (or one in the same window)
        if (ev["type"] in kinds and ev.get("status") != "cancelled" and ev["id"] != exclude_id
                and d < day and (prev is None or d > prev[0])):
            prev = (d, ev)

    schedule = [s for s in course.get("schedule", []) if not NOT_A_TOPIC.search(s["topic"])]
    if any(s.get("date") for s in schedule):
        since = prev[0] if prev else date.fromisoformat(data["semester"]["start"])
        topics = [s["topic"] for s in schedule if s.get("date") and since <= date.fromisoformat(s["date"]) < day]
    elif any(s.get("week") for s in schedule):
        this_week = _week_of(data, day)
        if this_week is None:
            return None
        since_week = (_week_of(data, prev[0]) or 1) if prev else 1
        topics = [s["topic"] for s in schedule if s.get("week") and since_week <= s["week"] < max(this_week, since_week + 1)]
    else:
        return None
    topics = list(dict.fromkeys(topics))
    if not topics:
        return None
    basis = (f"syllabus lectures since {prev[1]['title']} ({prev[0]:%b %d})" if prev
             else "syllabus lectures since the start of the semester")
    return {"topics": topics, "basis": basis}
