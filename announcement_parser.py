"""
SyllaPlan - announcement parser (baseline version).

Turns what a professor says in class into a structured change to the plan:

    "441 quiz moved from Tuesday to next Thursday, covers HMMs"
        -> intent: move, course: CMPSC441, type: quiz,
           event: CMPSC441-quiz-3 (Tue Oct 6) -> new date Thu Oct 8, topics: [HMMs]

Pipeline (each step is a separate function so it can be tested and improved):
    1. Intent classification   add / move / cancel / update      (keyword rules)
    2. Course detection        "441", "CMPSC 441", "AI class"    (patterns + aliases)
    3. Event-type detection    quiz, exam, final, homework...    (keyword rules)
    4. Time & date resolution  "next Thursday", "Oct 21", "in two weeks on Wednesday"
    5. Topic extraction        "lectures 1 and 2", "covers HMMs"
    6. Entity linking          which existing event is meant     (date/number scoring)
    7. Validation              break days, non-meeting days, missing info -> questions

This is a RULE-BASED BASELINE. Planned improvements for the project:
    * replace step 1 with a trained classifier (Naive Bayes / logistic regression)
      and compare it against these rules in the results section
    * use spaCy (tokens, POS, Matcher) for steps 2-5
    * add more academic date phrases ("after spring break", "week 7")

Usage:
    python announcement_parser.py                       # run the test set
    python announcement_parser.py --text "463 quiz next Wednesday"
    python announcement_parser.py --text "..." --today 2026-10-01
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

# ---------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------

WEEKDAYS = {"monday": 0, "mon": 0, "tuesday": 1, "tues": 1, "tue": 1,
            "wednesday": 2, "wed": 2, "thursday": 3, "thurs": 3, "thur": 3, "thu": 3,
            "friday": 4, "fri": 4, "saturday": 5, "sat": 5, "sunday": 6, "sun": 6}
WD = r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tues|tue|wed|thurs|thur|thu|fri|sat|sun)"
DAY_CODES = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
          "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}

# Informal course names students use. The app could learn these per student.
COURSE_ALIASES = {
    "ai": "CMPSC441", "artificial intelligence": "CMPSC441",
    "algorithms": "CMPSC463", "algo": "CMPSC463",
    "compiler": "CMPSC470", "compilers": "CMPSC470",
    "capstone": "CMPSC488",
    "programming languages": "CMPSC460", "pl": "CMPSC460", "racket": "CMPSC460",
}

# Order matters: more specific phrases first ("final exam" before "exam").
EVENT_TYPES = [
    # "final" alone means the final exam, but not "final project / submission / lab exercise / report"
    (r"\b(early final|final exam|final)\b(?!\s+(project|presentation|report|submissions?|lab|exercise|deliverables?|demo))", "final_exam"),
    (r"\b(midterm|exam|test)\b", "exam"),
    (r"\bquiz(zes)?\b", "quiz"),
    (r"\bpresentations?\b", "presentation"),
    (r"\bfinal\s+(lab\s+)?(exercise|project|submissions?|deliverables?)\b", "project_deliverable"),
    (r"\blab\s*[-#:]?\s*\d+", "assignment"),                       # "Lab 5 report" is the lab itself
    (r"\b(project|proposal|deliverables?|report|sprint|milestone|submission)\b", "project_deliverable"),
    (r"\b(homework|hw|assignment|problem set|labs?)\b", "assignment"),
]

CANCEL_RE = re.compile(r"\b(cancel(l?ed)?|no (quiz|exam|test|midterm)|won'?t be|will not be|called off)\b")
MOVE_RE = re.compile(r"\b(moved?|moving|postponed?|rescheduled?|pushed( back)?|delayed?|shifted)\b")


# ---------------------------------------------------------------------------
# Result
# ---------------------------------------------------------------------------

@dataclass
class ParseResult:
    text: str
    intent: str | None = None                 # add | move | cancel | update
    course: str | None = None                 # course id, e.g. "CMPSC441"
    event_type: str | None = None             # quiz | exam | final_exam | ...
    event_number: int | None = None           # "Quiz 3" -> 3
    date: str | None = None                   # new/target date (ISO)
    old_date: str | None = None               # for "moved from X to Y"
    time: str | None = None                   # "23:59"
    topics: list[str] = field(default_factory=list)
    matched_event: str | None = None          # id of the existing event it refers to
    link_score: float | None = None
    confidence: float = 1.0
    questions: list[str] = field(default_factory=list)   # must ask the student
    warnings: list[str] = field(default_factory=list)    # show, but can proceed
    details: dict = field(default_factory=dict)          # extra facts from long posts (duration, materials...)

    def confirmation(self, data: dict) -> str:
        """Sentence the UI shows before applying the change."""
        code = course_code(data, self.course) if self.course else "?"
        titles = {e["id"]: e["title"] for c in data["courses"] for e in c["events"]}
        what = titles.get(self.matched_event, f"new {self.event_type or 'item'}")
        when = pretty(self.date) if self.date else "date unknown"
        parts = {
            "add": f"Add {code} {self.details.get('title') or (self.event_type or 'item').replace('_', ' ')} on {when}",
            "move": f"Move {code} {what} from {pretty(self.old_date) if self.old_date else '?'} to {when}",
            "cancel": f"Cancel {code} {what}",
            "update": f"Update {code} {what}: {when}",
        }
        text = parts.get(self.intent or "", "Not sure what to change")
        if self.time:
            text += f" at {self.time}"
        if self.topics:
            text += f", topics: {', '.join(self.topics)}"
        return text + "?"


def pretty(iso: str | None) -> str:
    return date.fromisoformat(iso).strftime("%a %b %d") if iso else "?"


def course_code(data: dict, course_id: str) -> str:
    return next((c["code"] for c in data["courses"] if c["id"] == course_id), course_id)


# ---------------------------------------------------------------------------
# Small text helper: blank out parts we've consumed so later steps ignore them
# ---------------------------------------------------------------------------

def blank(text: str, start: int, end: int) -> str:
    return text[:start] + " " * (end - start) + text[end:]


# ---------------------------------------------------------------------------
# Step 1: intent (first pass; "add" vs "update" is decided after linking)
# ---------------------------------------------------------------------------

def classify_intent(text: str) -> str:
    if CANCEL_RE.search(text):
        return "cancel"
    if MOVE_RE.search(text):
        return "move"
    return "add_or_update"


# ---------------------------------------------------------------------------
# Step 2: course
# ---------------------------------------------------------------------------

def detect_course(text: str, data: dict) -> tuple[list[str], str]:
    """Return candidate course ids (ideally exactly one) and the text with them blanked."""
    numbers = {}
    for c in data["courses"]:
        for code in [c["code"]] + c.get("cross_listed", []):
            numbers[re.search(r"\d{3}", code).group()] = c["id"]

    found = []
    for m in re.finditer(r"\b(?:cmpsc|cs|ist)?\s*-?\s*(\d{3})w?\b", text):
        if m.group(1) in numbers:
            found.append(numbers[m.group(1)])
            text = blank(text, m.start(), m.end())
    for alias in sorted(COURSE_ALIASES, key=len, reverse=True):
        m = re.search(rf"\b{re.escape(alias)}\b", text)
        if m:
            found.append(COURSE_ALIASES[alias])
            text = blank(text, m.start(), m.end())
    return list(dict.fromkeys(found)), text


# ---------------------------------------------------------------------------
# Step 3: event type and number ("Quiz 3", "Midterm 2", "Homework 4")
# ---------------------------------------------------------------------------

def detect_type(text: str) -> tuple[str | None, int | None]:
    etype = next((t for pattern, t in EVENT_TYPES if re.search(pattern, text)), None)
    m = re.search(r"\b(quiz|exam|midterm|test|homework|hw|assignment|project|lab|sprint|milestone|module)\s*[-#:]?\s*(\d{1,2})\b", text)
    return etype, int(m.group(2)) if m else None


# ---------------------------------------------------------------------------
# Step 4: time and dates
# ---------------------------------------------------------------------------

def extract_time(text: str) -> tuple[str | None, str]:
    m = re.search(r"\b(?:at|by)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?", text)
    if not m:
        return None, text
    hour, minute = int(m.group(1)), int(m.group(2) or 0)
    if m.group(3) and m.group(3).startswith("p") and hour < 12:
        hour += 12
    if m.group(3) and m.group(3).startswith("a") and hour == 12:
        hour = 0
    return f"{hour:02d}:{minute:02d}", blank(text, m.start(), m.end())


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def extract_dates(text: str, today: date) -> tuple[list[tuple[int, date]], int | None, list[str], str]:
    """Find every date mention. Returns (position, date) pairs in text order,
    a day shift for "pushed back a week", notes about assumptions, and the
    text with dates blanked out."""
    found, notes, shift = [], [], None
    this_monday = monday_of(today)

    def add(m, d):
        nonlocal text
        found.append((m.start(), d))
        text = blank(text, m.start(), m.end())

    # Relative shift: "pushed back a week", "postponed by two days"
    m = re.search(r"\b(?:back|by|delayed)\s+(?:by\s+)?(a|an|one|two|three|\d+)\s+(day|days|week|weeks)\b", text)
    if m:
        n = NUMBER_WORDS.get(m.group(1)) or int(m.group(1))
        shift = n * (7 if m.group(2).startswith("week") else 1)
        text = blank(text, m.start(), m.end())

    # "in two weeks on Wednesday"
    for m in re.finditer(rf"\bin\s+(a|one|two|three|\d+)\s+weeks?\s+(?:on\s+)?{WD}\b", text):
        n = NUMBER_WORDS.get(m.group(1)) or int(m.group(1))
        add(m, this_monday + timedelta(weeks=n, days=WEEKDAYS[m.group(2)]))
    # "next week on Wednesday", "next week Wednesday", "Wednesday next week"
    for m in re.finditer(rf"\bnext\s+week\s+(?:on\s+)?{WD}\b|\b{WD}\s+(?:of\s+)?next\s+week\b", text):
        wd = m.group(1) or m.group(2)
        add(m, this_monday + timedelta(weeks=1, days=WEEKDAYS[wd]))
    # "next Wednesday" = Wednesday of next week (design decision, noted when ambiguous)
    for m in re.finditer(rf"\bnext\s+{WD}\b", text):
        wd = WEEKDAYS[m.group(1)]
        if wd > today.weekday():
            notes.append(f"Read 'next {DAY_NAMES[wd]}' as next week's, not this week's {DAY_NAMES[wd]}.")
        add(m, this_monday + timedelta(weeks=1, days=wd))
    # "this Thursday" = this week's
    for m in re.finditer(rf"\bthis\s+{WD}\b", text):
        add(m, this_monday + timedelta(days=WEEKDAYS[m.group(1)]))
    # "in 3 days", "in two weeks"
    for m in re.finditer(r"\bin\s+(a|one|two|three|\d+)\s+(days?|weeks?)\b", text):
        n = NUMBER_WORDS.get(m.group(1)) or int(m.group(1))
        add(m, today + timedelta(days=n * (7 if m.group(2).startswith("week") else 1)))
    for m in re.finditer(r"\b(today|tonight|tomorrow)\b", text):
        add(m, today + timedelta(days=1 if m.group(1) == "tomorrow" else 0))
    # "Oct 21", "October 21st"
    for m in re.finditer(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b", text):
        add(m, date(today.year, MONTHS[m.group(1)], int(m.group(2))))
    # "10/21" or "10/21/26"
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", text):
        year = int(m.group(3)) if m.group(3) else today.year
        add(m, date(year + 2000 if year < 100 else year, int(m.group(1)), int(m.group(2))))
    # bare "Wednesday" / "Monday's" = the next one after today
    for m in re.finditer(rf"\b{WD}(?:'s)?\b", text):
        ahead = (WEEKDAYS[m.group(1)] - today.weekday() - 1) % 7 + 1
        add(m, today + timedelta(days=ahead))

    return sorted(found), shift, notes, text


# ---------------------------------------------------------------------------
# Step 5: topics
# ---------------------------------------------------------------------------

def extract_topics(text: str, original: str) -> list[str]:
    """`text` is the lowercased working copy; `original` keeps capitalization."""
    topics = []
    # "lectures 1 and 2", "lectures 3-5", "chapters 4, 5"
    m = re.search(r"\b(lectures?|chapters?|ch\.?)\s+((?:\d+\s*(?:,|and|&|-|–|to|through)?\s*)+)", text)
    if m:
        label = "Chapter" if m.group(1).startswith("ch") else "Lecture"
        nums = set()
        for a, b in re.findall(r"(\d+)\s*(?:-|–|to|through)\s*(\d+)", m.group(2)):
            nums.update(range(int(a), int(b) + 1))
        nums.update(int(n) for n in re.findall(r"\d+", m.group(2)))
        topics += [f"{label} {n}" for n in sorted(nums)]
        text = blank(text, m.start(), m.end())
    # "covers HMMs", "covering lexical analysis and parsing", "on graph search"
    m = re.search(r"\b(?:covers|covering|about|over|on)\s+([a-z][\w\s\-/&']*)", text)
    if m:
        raw = original[m.start(1):m.end(1)]
        phrase = re.split(r"\b(?:due|at|by|in|for|is|will)\b", raw, flags=re.I)[0]
        phrase = re.sub(r"^(covers|covering)\s+", "", phrase.strip(), flags=re.I)
        topics += [t.strip() for t in re.split(r",|\band\b", phrase) if len(t.strip()) > 1]
    return topics


# ---------------------------------------------------------------------------
# Step 6: entity linking
# ---------------------------------------------------------------------------

def event_span(ev: dict) -> tuple[date, date] | None:
    if ev.get("date"):
        start = date.fromisoformat(ev["date"])
        return start, date.fromisoformat(ev["window"]["end"]) if ev.get("window") else start
    if ev.get("window"):
        return date.fromisoformat(ev["window"]["start"]), date.fromisoformat(ev["window"]["end"])
    return None


def title_number(title: str) -> int | None:
    m = re.search(r"(?:quiz|exam|project|homework|lab|sprint|module|milestone|assignment)[\s:#-]*(\d+)\b", title.lower())
    return int(m.group(1)) if m else None


def link_event(course: dict, etype: str, number: int | None, ref: date | None,
               today: date, strict: bool) -> tuple[dict | None, float]:
    """Pick the existing event the student is talking about.

    strict=True (add/update): the reference date must fall inside the event's
    possible dates. strict=False (move/cancel): the closest event wins.
    """
    cands = [e for e in course["events"] if e["type"] == etype and e.get("status") != "cancelled"]
    if number is not None:
        numbered = [e for e in cands if title_number(e["title"]) == number]
        # Estimates are numbered by prediction, so keep them if the number doesn't match.
        cands = numbered or [e for e in cands if e.get("estimated")]
    best, best_score = None, 0.0
    for ev in cands:
        span = event_span(ev)
        if ref is None:
            # No date given: prefer the next upcoming one.
            if span and span[1] >= today:
                score = 0.8 - 0.01 * (span[0] - today).days
            elif span is None:
                score = 0.5
            else:
                continue
        elif span is None:
            score = 0.6                      # undated event: plausible match
        elif span[0] <= ref <= span[1]:
            score = 1.0
        elif ev.get("date_precision") == "week" and monday_of(span[0]) <= ref <= monday_of(span[0]) + timedelta(days=6):
            # The syllabus only gave the week: any day of that week (a Friday deadline) fits.
            score = 0.95
        elif ev.get("estimated") and min(abs((ref - span[0]).days), abs((ref - span[1]).days)) <= 7:
            # An estimated quiz is a guess: an announcement within a week confirms it.
            score = 0.9 - min(abs((ref - span[0]).days), abs((ref - span[1]).days)) / 20
        elif (number is None and not ev.get("estimated") and ev.get("status") != "confirmed"
              and min(abs((ref - span[0]).days), abs((ref - span[1]).days)) <= 3):
            # "Quiz next class" two days after the syllabus date: the same quiz, moved.
            # Only for unnumbered posts, and only a few days, so weekly quizzes don't get mixed up.
            score = 0.75 - min(abs((ref - span[0]).days), abs((ref - span[1]).days)) / 20
        elif strict:
            continue
        else:
            off = min(abs((ref - span[0]).days), abs((ref - span[1]).days))
            score = max(0.0, 1 - off / 7)
        if score > best_score:
            best, best_score = ev, score
    return best, round(best_score, 2)


# ---------------------------------------------------------------------------
# The full pipeline
# ---------------------------------------------------------------------------

def parse(text: str, data: dict, today: date, course_hint: str | None = None) -> ParseResult:
    """course_hint: course the student has selected in the UI, if any."""
    r = ParseResult(text=text)
    work = text.lower()

    intent = classify_intent(work)
    r.time, work = extract_time(work)
    dates, shift, notes, work = extract_dates(work, today)
    r.warnings += notes
    courses, work = detect_course(work, data)
    r.event_type, r.event_number = detect_type(work)
    r.topics = extract_topics(work, text)

    # Course
    if len(courses) == 1:
        r.course = courses[0]
    elif len(courses) > 1:
        r.questions.append("Which course? " + " or ".join(course_code(data, c) for c in courses))
        r.confidence -= 0.4
    elif course_hint:
        r.course = course_hint
        r.confidence -= 0.1
    else:
        r.questions.append("Which course is this for?")
        r.confidence -= 0.4
    if not r.event_type:
        r.questions.append("Is this a quiz, exam, assignment or something else?")
        r.confidence -= 0.3

    # Dates: for a move, "from X to Y" means old=X, new=Y.
    if intent == "move" and len(dates) >= 2:
        old, new = dates[0][1], dates[-1][1]
    elif intent in ("move", "cancel") and len(dates) == 1 and intent == "cancel":
        old, new = dates[0][1], None
    else:
        old, new = None, dates[-1][1] if dates else None

    # Linking
    course = next((c for c in data["courses"] if c["id"] == r.course), None)
    match, score = None, 0.0
    if course and r.event_type:
        if intent in ("move", "cancel"):
            match, score = link_event(course, r.event_type, r.event_number, old, today, strict=False)
        else:
            match, score = link_event(course, r.event_type, r.event_number, new, today, strict=True)
    if match:
        r.matched_event, r.link_score = match["id"], score
        r.confidence *= max(score, 0.5)
        if intent == "move" and old is None:
            span = event_span(match)
            old = span[0] if span else None
    if intent == "move" and new is None and shift and old:
        new = old + timedelta(days=shift)

    # Final intent
    r.intent = intent if intent != "add_or_update" else ("update" if match else "add")
    r.date = new.isoformat() if new else None
    r.old_date = old.isoformat() if old else None

    if r.intent in ("move", "cancel") and not match and course and r.event_type:
        label = f"{r.event_type} {r.event_number}" if r.event_number else r.event_type
        r.questions.append(f"I couldn't find that {label} in {course['code']}. Which one do you mean?")
        r.confidence -= 0.3
    if r.intent in ("add", "move") and not r.date:
        r.questions.append("When is it?")
        r.confidence -= 0.3

    validate(r, data, course, today)
    r.confidence = round(max(r.confidence, 0.0), 2)
    return r


# ---------------------------------------------------------------------------
# Step 7: validation against the calendar
# ---------------------------------------------------------------------------

def validate(r: ParseResult, data: dict, course: dict | None, today: date) -> None:
    if not r.date:
        return
    d = date.fromisoformat(r.date)
    if d < today:
        r.warnings.append(f"{pretty(r.date)} is in the past.")
    for brk in data["semester"]["breaks"]:
        if date.fromisoformat(brk["start"]) <= d <= date.fromisoformat(brk["end"]):
            r.warnings.append(f"{pretty(r.date)} is during {brk['name']}.")
    if course and r.event_type in ("quiz", "exam"):
        meets = {DAY_CODES[x] for m in course["meetings"] for x in m["days"]}
        if d.weekday() not in meets:
            r.warnings.append(f"{course['code']} doesn't normally meet on {DAY_NAMES[d.weekday()]}s "
                              f"(online {r.event_type}?).")


# ---------------------------------------------------------------------------
# Evaluation on a small labeled test set
# ---------------------------------------------------------------------------

# Expected answers assume today = Thu Oct 1, 2026. None = "should not be filled".
TEST_CASES = [
    ("Quiz next Wednesday on lectures 1 and 2",
     {"intent": "add", "course": None, "event_type": "quiz", "date": "2026-10-07", "matched_event": None}),
    ("441 quiz moved from Tuesday to next Thursday, covers HMMs",
     {"intent": "move", "course": "CMPSC441", "event_type": "quiz", "date": "2026-10-08", "matched_event": "CMPSC441-quiz-3"}),
    ("CMPSC 463 midterm is on October 7",
     {"intent": "update", "course": "CMPSC463", "event_type": "exam", "date": "2026-10-07", "matched_event": "CMPSC463-midterm"}),
    ("No quiz in 460 this Thursday",
     {"intent": "cancel", "course": "CMPSC460", "event_type": "quiz", "date": None, "matched_event": "CMPSC460-quiz-week-6"}),
    ("Compilers exam on Oct 21 covering lexical analysis and parsing",
     {"intent": "add", "course": "CMPSC470", "event_type": "exam", "date": "2026-10-21", "matched_event": None}),
    ("Homework 4 for algorithms due Friday at 11:59 pm",
     {"intent": "add", "course": "CMPSC463", "event_type": "assignment", "date": "2026-10-02", "matched_event": None}),
    ("463 quiz in two weeks on Wednesday",
     {"intent": "add", "course": "CMPSC463", "event_type": "quiz", "date": "2026-10-14", "matched_event": None}),
    ("The 441 final exam will be December 15",
     {"intent": "update", "course": "CMPSC441", "event_type": "final_exam", "date": "2026-12-15", "matched_event": "CMPSC441-final-exam"}),
    # The 460 syllabus plans a quiz in week 6 (Sep 28 - Oct 4), so this confirms that quiz rather than adding a second one.
    ("Programming languages quiz tomorrow",
     {"intent": "update", "course": "CMPSC460", "event_type": "quiz", "date": "2026-10-02", "matched_event": "CMPSC460-quiz-week-6"}),
    ("441 quiz on lectures 3-5 next week Tuesday",
     {"intent": "update", "course": "CMPSC441", "event_type": "quiz", "date": "2026-10-06", "matched_event": "CMPSC441-quiz-3"}),
    ("Midterm 2 for 463 postponed to Nov 4",
     {"intent": "move", "course": "CMPSC463", "event_type": "exam", "date": "2026-11-04", "matched_event": None}),
    ("Capstone presentation Dec 10",
     {"intent": "update", "course": "CMPSC488", "event_type": "presentation", "date": "2026-12-10", "matched_event": "CMPSC488-project-presentations"}),
    ("AI quiz pushed back a week",
     {"intent": "move", "course": "CMPSC441", "event_type": "quiz", "date": "2026-10-13", "matched_event": "CMPSC441-quiz-3"}),
    ("Exam-1 for AI moved to 10/15",
     {"intent": "move", "course": "CMPSC441", "event_type": "exam", "date": "2026-10-15", "matched_event": "CMPSC441-exam-1"}),
    ("Quiz 4 in 441 is cancelled",
     {"intent": "cancel", "course": "CMPSC441", "event_type": "quiz", "date": None, "matched_event": "CMPSC441-quiz-4"}),
]
FIELDS = ["intent", "course", "event_type", "date", "matched_event"]


def evaluate(data: dict, today: date) -> None:
    correct = {f: 0 for f in FIELDS}
    fully = 0
    for text, expected in TEST_CASES:
        r = asdict(parse(text, data, today))
        wrong = [f for f in FIELDS if r[f] != expected[f]]
        for f in FIELDS:
            correct[f] += f not in wrong
        fully += not wrong
        mark = "OK  " if not wrong else "FAIL"
        print(f"{mark} {text}")
        for f in wrong:
            print(f"       {f}: got {r[f]!r}, expected {expected[f]!r}")
    n = len(TEST_CASES)
    print(f"\nPer-field accuracy on {n} sentences:")
    for f in FIELDS:
        print(f"   {f:<14} {correct[f] / n:6.1%}")
    print(f"   {'all fields':<14} {fully / n:6.1%}")


def show(r: ParseResult, data: dict) -> None:
    print(f"\n> {r.text}")
    print(f"  {r.confirmation(data)}   (confidence {r.confidence})")
    for q in r.questions:
        print(f"  ASK:  {q}")
    for w in r.warnings:
        print(f"  NOTE: {w}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--file", default="syllaplan_fall2026.json")
    p.add_argument("--text")
    p.add_argument("--today", default="2026-10-01")
    p.add_argument("--course", help="course id selected in the UI, e.g. CMPSC441")
    args = p.parse_args()

    with open(args.file, encoding="utf-8") as f:
        data = json.load(f)
    today = date.fromisoformat(args.today)

    if args.text:
        r = parse(args.text, data, today, args.course)
        show(r, data)
        print(json.dumps(asdict(r), indent=2))
        return

    for text, _ in TEST_CASES[:4]:
        show(parse(text, data, today), data)
    print("\n--- Evaluation ---")
    evaluate(data, today)


if __name__ == "__main__":
    main()
