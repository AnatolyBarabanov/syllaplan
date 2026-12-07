"""
Syllentra - reading full course announcements (Canvas posts, emails).

Real announcements are not one-liners. A post can hold a header (author,
"Posted Sep 24 1:13pm"), a title, key-value lines ("Date: Oct 7, 2026"),
long paragraphs, and several separate items at once (a class moved online, a
quiz, a presentation). This module turns a whole post into a list of
DETECTED ITEMS the student can review and apply one by one.

Pipeline:
    1. Header      author, posted date (= the reference date for "tomorrow"),
                   title; Canvas noise lines ("AUTHORTEACHER") are dropped
    2. Course      instructor name -> course (most reliable), then course codes
    3. Mode        TITLE mode: the title names one assessment ("Quiz-3",
                   "Mid-term Exam") -> the whole post describes that one event.
                   SCAN mode: otherwise, every sentence is scanned and each
                   assessment / class change found becomes its own item.
    4. Per item    date (explicit dates beat weekday names), time range,
                   coverage ("Lecture notes 1-6", "Exercises 1-35"),
                   details (questions, duration, allowed materials, in person)
    5. Merge       the same event mentioned twice becomes one item
    6. Link        match each item to an existing event (incl. estimated quizzes)

Short messages ("463 quiz next Wednesday") still go to announcement_parser.parse.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import announcement_parser as ap
import course_context as cc
import spelling
from announcement_parser import ParseResult

MONTHS = ap.MONTHS
WD = ap.WD
WEEKDAYS = ap.WEEKDAYS

ASSESSMENT_TYPES = [
    (r"\bfinal exam(ination)?\b", "final_exam"),
    (r"\b(mid-?term|exam|test)\b", "exam"),
    (r"\b(quiz(zes)?|assessment)\b", "quiz"),
    (r"\bpresentations?\b", "presentation"),
]
# (project and lab deadlines are found by deliverable_type below)
NO_CLASS_RE = re.compile(r"\b(asynchronous class|no (in-person )?class|class (is |will be )?cancel+ed|"
                         r"do not need to come|don'?t need to come|class will be (held )?(online|remote))\b", re.I)
NOISE_LINE = re.compile(r"^\W*(authorteacher|author|teacher|\|?\s*last edited.*|reply|like)\W*$", re.I)
POSTED_RE = re.compile(r"posted\s+(?:on\s+)?([a-z]{3})[a-z]*\.?\s+(\d{1,2})(?:,?\s*(\d{4}))?(?:\s+(?:at\s+)?(\d{1,2}):(\d{2})\s*(am|pm))?", re.I)


@dataclass
class DetectedItem:
    kind: str                         # "assessment" or "class_change"
    result: ParseResult | None = None # for assessments
    change: dict | None = None        # for class changes: {"course","date","kind","note"}
    evidence: list[str] = field(default_factory=list)   # sentences it came from
    selected: bool = True

    def summary(self, data: dict) -> str:
        if self.kind == "class_change":
            d = date.fromisoformat(self.change["date"])
            return f"No in-person {ap.course_code(data, self.change['course'])} class on {d:%a %b %d} ({self.change['note']})"
        return self.result.confirmation(data)


@dataclass
class PostReading:
    text: str
    author: str | None = None
    posted: str | None = None         # ISO datetime
    title: str | None = None
    course: str | None = None
    course_reason: str | None = None
    reference_date: str | None = None
    mode: str = "short"               # short | title | scan
    items: list[DetectedItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# 1. Header
# ---------------------------------------------------------------------------

def _plain(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch)).lower()


def read_header(text: str, year: int) -> tuple[str | None, datetime | None, str | None, list[str]]:
    """Return author, posted datetime, title, remaining body lines."""
    lines = [l.rstrip() for l in text.splitlines()]
    posted_i = next((i for i, l in enumerate(lines[:8]) if POSTED_RE.search(l)), None)
    if posted_i is None:
        return None, None, None, [l for l in lines if l.strip()]

    m = POSTED_RE.search(lines[posted_i])
    hour, minute = int(m.group(4) or 12), int(m.group(5) or 0)
    if m.group(6):
        hour = hour % 12 + (12 if m.group(6).lower() == "pm" else 0)
    posted = datetime(int(m.group(3) or year), MONTHS[m.group(1).lower()[:3]], int(m.group(2)), hour, minute)

    head = [l.strip(" *") for l in lines[:posted_i] if l.strip() and not NOISE_LINE.match(l.strip(" *"))]
    author = re.sub(r"\s*\(.*?\)", "", head[0]).strip() if head else None
    body = [l for l in lines[posted_i + 1:] if l.strip() and not NOISE_LINE.match(l.strip(" *"))]
    title = body[0].strip() if body else None
    return author, posted, title, body[1:]


# ---------------------------------------------------------------------------
# 2. Course
# ---------------------------------------------------------------------------

def find_course(author: str | None, text: str, data: dict) -> tuple[str | None, str | None]:
    if author:
        tokens = set(re.findall(r"[a-z]+", _plain(author)))
        for c in data["courses"]:
            surname = _plain(c.get("instructor", "")).split()[-1:]
            if surname and surname[0] in tokens:
                return c["id"], f"posted by {c['instructor']}"
    # Course codes only: informal aliases ("AI") are too risky inside long posts.
    found = course_codes_in(text, data, prefix_required=True)
    if len(found) == 1:
        cid = found.pop()
        return cid, "course code in the post"
    if not found:
        # No code: a course name works when it is the only course named, and it is used as a name
        # ("a quick note about compilers", "Algorithms update", "for AI,"), not as "AI tools".
        have = {c["id"] for c in data["courses"]}
        named = set()
        for alias, cid in ap.COURSE_ALIASES.items():
            pat = rf"(?:^|\b(?:about|for|in|re:?)\s+|\n|^)\s*{re.escape(alias)}\b(?!\s+(?:tools?|generated|assistants?|chat))"
            if cid in have and re.search(pat, text, re.I | re.M):
                named.add(cid)
        for m in re.finditer(r"\b(?:about|for|in)\s+(\d{3})\b", text, re.I):
            cid = next((c["id"] for c in data["courses"] if m.group(1) in c["code"]), None)
            if cid:
                named.add(cid)
        if len(named) == 1:
            return named.pop(), "course name in the post"
    return None, None


def course_codes_in(text: str, data: dict, prefix_required: bool = False) -> set[str]:
    """Course ids written as codes: 'CMPSC 441', or a bare '441' in short messages."""
    codes = {}
    for c in data["courses"]:
        for code in [c["code"]] + c.get("cross_listed", []):
            codes[re.search(r"\d{3}", code).group()] = c["id"]
    pat = r"\b(?:cmpsc|cs|ist)\s*-?\s*(\d{3})" if prefix_required else r"\b(?:cmpsc|cs|ist)?\s*-?\s*(\d{3})w?\b"
    return {codes[n] for n in re.findall(pat, text.lower()) if n in codes}


# ---------------------------------------------------------------------------
# 4. Facts inside a piece of text
# ---------------------------------------------------------------------------

def explicit_dates(text: str, year: int) -> list[date]:
    """Dates written out: 'Sept. 30', 'September 22th', 'Oct 7, 2026', '10/21'."""
    out = []
    for m in re.finditer(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s*(\d{4}))?",
                         text, re.I):
        try:
            out.append(date(int(m.group(3) or year), MONTHS[m.group(1).lower()], int(m.group(2))))
        except ValueError:
            pass
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", text):
        y = int(m.group(3)) if m.group(3) else year
        try:
            out.append(date(y + 2000 if y < 100 else y, int(m.group(1)), int(m.group(2))))
        except ValueError:
            pass
    return out


def relative_date(text: str, ref: date) -> date | None:
    """'tomorrow', 'next Wednesday', 'this Thursday', or a bare weekday name."""
    dates, _, _, _ = ap.extract_dates(text.lower(), ref)
    return dates[0][1] if dates else None


def find_date(text: str, ref: date) -> date | None:
    exp = explicit_dates(text, ref.year)
    return exp[0] if exp else relative_date(text, ref)


def find_time(text: str) -> tuple[str | None, str | None]:
    m = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)\s*(?:-|–|to)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)", text, re.I)
    if m:
        def hhmm(h, mi, ap_):
            h = int(h) % 12 + (12 if ap_.lower() == "pm" else 0)
            return f"{h:02d}:{int(mi or 0):02d}"
        return hhmm(m.group(1), m.group(2), m.group(3)), hhmm(m.group(4), m.group(5), m.group(6))
    t, _ = ap.extract_time(text.lower())
    return t, None


def find_coverage(text: str) -> list[str]:
    out = []
    pats = [
        (r"lecture notes?[\s-]*(\d+)\s*(?:-|–|to|through|and|&)\s*(?:lecture notes?[\s-]*)?(\d+)", "Lecture notes {}–{}"),
        (r"lectures?[\s-]*(\d+)\s*(?:-|–|to|through|and|&)\s*(?:lectures?[\s-]*)?(\d+)", "Lectures {}–{}"),
        (r"chapters?\s*(\d+)\s*(?:-|–|to|through|and|&)\s*(\d+)", "Chapters {}–{}"),
        (r"exercises?\s*(\d+)\s*(?:-|–|to|through)\s*(\d+)", "Exercises {}–{}"),
        (r"steps?\s*(\d+)\s*(?:-|–|to|through)\s*(?:steps?\s*)?(\d+)", "Project steps {}–{}"),
        (r"first\s+(\d+)\s+(?:[\w-]+\s+){0,3}exercises", "Exercises 1–{}"),
        (r"lecture notes?[\s-]*(\d+)\b", "Lecture note {}"),
        (r"chapters?\s*(\d+)\b", "Chapter {}"),
    ]
    low = text.lower()
    for pat, fmt in pats:
        for m in re.finditer(pat, low):
            label = fmt.format(*m.groups())
            # skip a single item already inside a range ("Lecture note 4" within "Lecture notes 4–5")
            if not any(label.split()[0] in o and o.endswith(label.split()[-1]) for o in out):
                if label not in out:
                    out.append(label)
            low = low[:m.start()] + " " * (m.end() - m.start()) + low[m.end():]
    if "drracket" in low:
        out.append("DrRacket")
    return out


def find_details(text: str) -> dict:
    d = {}
    low = text.lower()
    if m := re.search(r"(?:number of questions:\s*(\d+))|(\d+)\s+questions", low):
        d["questions"] = int(m.group(1) or m.group(2))
    if m := re.search(r"(?:duration:\s*)?(\d+)\s*minutes", low):
        d["duration_min"] = int(m.group(1))
    if m := re.search(r"allowed materials:\s*([^\n(]+)", text, re.I):
        d["allowed"] = m.group(1).strip(" .")
    elif m := re.search(r"permitted to use ([^.\n]+)", text, re.I):
        d["allowed"] = m.group(1).strip(" .")
    if m := re.search(r"types of questions:\s*([^\n]+)", text, re.I):
        d["format"] = m.group(1).strip(" .")
    if re.search(r"\bin person\b|\bin the classroom\b", low):
        d["in_person"] = True
    if "subject to change" in low:
        d["subject_to_change"] = True
    return d


DELIVERABLE_RE = re.compile(r"\b(due|submit(?:ted)?|submission|deliverables?|turn in|hand in)\b", re.I)
WORK_LABEL_RE = re.compile(r"\b(sprint|lab|homework|hw|project|milestone|module|assignment|phase)\s*[-#:]?\s*(\d{1,2})\b", re.I)


PROJECT_RE = re.compile(r"\b(project|proposal|deliverables?|sprint|milestone|module|final\s+(?:lab\s+)?exercise)\b", re.I)
HOMEWORK_RE = re.compile(r"\b(labs?|homework|hw|assignments?|problem sets?)\b", re.I)

# Syllentra plans quizzes, exams, projects and presentations - not homework or labs.
TRACKED_TYPES = {"quiz", "exam", "final_exam", "presentation", "project_deliverable"}


def deliverable_type(text: str) -> str | None:
    """Project deadlines: 'Sprint 2 deliverable is due Friday', 'proposal due Oct 20'.
    Homework and labs are recognized as 'assignment' (so they can be left out on purpose);
    a bare 'X is due Friday' with no kind of work named is skipped as unclear."""
    if not DELIVERABLE_RE.search(text):
        return None
    if PROJECT_RE.search(text):
        return "project_deliverable"
    if HOMEWORK_RE.search(text):
        return "assignment"
    if re.search(r"\breport\b", text, re.I):
        return "project_deliverable"
    return None


def drop_untracked(reading: "PostReading") -> "PostReading":
    """Leave homework and labs out of the plan, and say so."""
    kept = [i for i in reading.items if i.kind != "assessment" or i.result.event_type in TRACKED_TYPES
            or i.result.event_type is None]
    if len(kept) < len(reading.items):
        reading.warnings.append("Homework and lab assignments aren't tracked: Syllentra plans quizzes, exams, "
                                "projects and presentations.")
    reading.items = kept
    return reading


def work_label(text: str) -> tuple[str, int | None]:
    """A name for the deadline and its number, e.g. ('Sprint 2', 2) or ('Proposal', None)."""
    m = WORK_LABEL_RE.search(text)
    if m:
        word = {"hw": "Homework"}.get(m.group(1).lower(), m.group(1).title())
        return f"{word} {int(m.group(2))}", int(m.group(2))
    for word in ("proposal", "report", "deliverable", "homework", "assignment", "project"):
        if re.search(rf"\b{word}", text, re.I):
            return word.title(), None
    return "Deliverable", None


def assessment_type(text: str) -> str | None:
    low = text.lower()
    return next((t for pat, t in ASSESSMENT_TYPES if re.search(pat, low)), None)


CANCEL_RE = re.compile(
    r"\b(?:will not|won'?t|not going to|do not|don'?t) (?:have|hold|give) (?:a |an |the )?(final exam|midterm|exam|quiz)\b"
    r"|\bno (final exam|midterm)\b"
    r"|\b(final exam|midterm|exam|quiz)\s+(?:is|has been|will be)\s+(?:cancel+ed|removed|dropped)\b", re.I)


def listed_items(body: list[str], year: int) -> list[tuple[str, str, date]]:
    """Lines that each name an assessment with its own date, e.g.
    'Final Quiz 1: Lectures 12-17 - Tuesday, December 1, 2026'. Returns (type, line, date)."""
    out = []
    for line in body:
        low = line.lower()
        etype = "quiz" if re.search(r"\bfinal quiz", low) else assessment_type(line)
        days = explicit_dates(line, year)
        if etype and len(set(days)) == 1 and not CANCEL_RE.search(line):
            out.append((etype, line.strip(), days[0]))
    return out


def cancel_item(text: str, data: dict, course: dict | None, ref: date) -> "DetectedItem | None":
    """'We will not have a final exam' -> cancel the course's upcoming final exam."""
    m = CANCEL_RE.search(text)
    if not m or not course:
        return None
    word = next(g for g in m.groups() if g).lower()
    etype = {"final exam": "final_exam", "midterm": "exam", "exam": "exam", "quiz": "quiz"}[word]
    cands = [e for e in course["events"] if e["type"] == etype and e.get("status") != "cancelled"
             and not e.get("estimated") and ap.event_span(e) and ap.event_span(e)[1] >= ref]
    if not cands:
        return None
    ev = min(cands, key=lambda e: ap.event_span(e)[0])
    sentence = next((x for x in re.split(r"(?<=[.!?])\s+", text) if CANCEL_RE.search(x)), m.group(0))
    r = ParseResult(text=sentence.strip()[:400], intent="cancel", course=course["id"], event_type=etype,
                    matched_event=ev["id"], old_date=ev.get("date"), confidence=0.9)
    return DetectedItem("assessment", result=r, evidence=[sentence.strip()])


def sentences(lines: list[str]) -> list[str]:
    out = []
    for line in lines:
        out += [s.strip(" *•\t") for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", line) if s.strip(" *•\t")]
    return out


def sections(lines: list[str]) -> list[list[str]]:
    """Split at numbered headings ('3. Prepare for Thursday's ...')."""
    out, cur = [], []
    for line in lines:
        if re.match(r"^\s*\d+\.\s+[A-Z]", line) and cur:
            out.append(cur)
            cur = []
        cur.append(line)
    if cur:
        out.append(cur)
    return out


# ---------------------------------------------------------------------------
# Building items
# ---------------------------------------------------------------------------

SINCE_LAST_RE = re.compile(
    r"\b(?:lectures?|material|topics?|chapters?|everything|content)\b[^.]{0,30}?\b(?:from|since|after)\s+(?:the\s+)?"
    r"(?:(?:last|previous|prior)\s+)?(quiz|exam|test|midterm)"
    r"(?:[^.]{0,20}?\b(?:up\s+)?(?:to|until|till|through)\s+(today|now|this\s+class|(?:the\s+)?last\s+class))?", re.I)


# "It covers everything up to today" / "all the material so far": a range with no named start,
# so it starts at the previous assessment of the same kind (or the start of the semester).
UP_TO_RE = re.compile(
    r"\b(?:everything|all\s+(?:of\s+)?(?:the\s+)?(?:material|lectures|topics|content|chapters))\b[^.]{0,25}?"
    r"(?:\b(?:up\s+to|until|till|through)\s+(?:today|now|this\s+class|(?:the\s+)?last\s+class)\b|\bso\s+far\b|\bwe(?:'ve|\s+have)\s+covered\b)", re.I)


def since_last_coverage(text: str, data: dict, course: dict, etype: str, when: date | None, ref: date,
                        match: dict | None) -> dict | None:
    """'covering the lectures from the last quiz up to today' -> the actual lecture topics.

    The start is the previous quiz/exam in the course (not the one being announced); the end
    is the post's day when it says 'up to today', otherwise the quiz day itself."""
    m = SINCE_LAST_RE.search(text)
    if not m:
        if not UP_TO_RE.search(text):
            return None
        cov = cc.predict_coverage(data, course, ref + timedelta(days=1), etype,
                                  exclude_id=match["id"] if match else None)
        if not cov:
            return None
        return {"topics": cov["topics"],
                "basis": cov["basis"].replace("syllabus lectures", "post says: everything") + f" up to {ref:%b %d}"}
    end = ref + timedelta(days=1) if m.group(2) else (when or ref)
    kind = "quiz" if m.group(1).lower() == "quiz" else "exam"
    cov = cc.predict_coverage(data, course, end, kind if etype == "quiz" else etype,
                              exclude_id=match["id"] if match else None)
    if not cov:
        return None
    upto = f" up to {ref:%b %d}" if m.group(2) else ""
    return {"topics": cov["topics"], "basis": cov["basis"].replace("syllabus lectures", "post says: lectures") + upto}


def _build(data: dict, course_id: str | None, etype: str, number: int | None, when: date | None,
           start: str | None, end: str | None, topics: list[str], details: dict, evidence: list[str],
           ref: date, today: date, title: str | None, coverage_text: str | None = None) -> DetectedItem:
    r = ParseResult(text=" ".join(evidence)[:400], course=course_id, event_type=etype, event_number=number,
                    date=when.isoformat() if when else None, time=start, topics=topics)
    r.details = dict(details)
    if end:
        r.details["end_time"] = end
    if title:
        r.details["title"] = title
    course = next((c for c in data["courses"] if c["id"] == course_id), None)
    if course is None:
        r.questions.append("Which course is this for?")
        r.confidence -= 0.4
    if when is None:
        r.questions.append("When is it?")
        r.confidence -= 0.3
    match, score = (None, 0.0)
    if course and etype:
        match, score = ap.link_event(course, etype, number, when, ref, strict=True)
    if match:
        r.matched_event, r.link_score = match["id"], score
        span = ap.event_span(match)
        exact_before = match.get("date_precision") == "exact" and not match.get("estimated")
        if exact_before and span and when and span[0] != when:
            r.intent, r.old_date = "move", span[0].isoformat()
        else:
            r.intent = "update"
        r.confidence *= max(score, 0.6)
    else:
        r.intent = "add"
    if course and not topics:
        since = since_last_coverage(coverage_text or " ".join(evidence), data, course, etype, when, ref, match)
        if since:
            r.topics = since["topics"]
            r.details["coverage_basis"] = since["basis"]
    if details.get("subject_to_change"):
        r.warnings.append("The professor says this may change.")
    if course and when:
        for topic, taught in cc.untaught_topics(course, topics, when):
            r.warnings.append(f"“{topic}” is scheduled for {taught:%b %d}, after this {etype}. Double-check what you heard.")
    ap.validate(r, data, course, today)
    r.confidence = round(max(r.confidence, 0.0), 2)
    return DetectedItem("assessment", result=r, evidence=evidence)


def numbered_lectures(text: str) -> list[str]:
    """A numbered list of lectures after "the following lectures:" / "topics including:":
    "11.(Bayesian Networks)", "19.KnowledgeRepresentation" -> "Bayesian Networks", "Knowledge Representation"."""
    lines = text.splitlines()
    cue = next((i for i, l in enumerate(lines)
                if re.search(r"(following|these)\s+(lectures?|topics?)|topics?\s+(including|include|are)|lectures?\s+(included|covered)", l, re.I)), None)
    if cue is None:
        return []
    out = []
    for l in lines[cue + 1:]:
        if not l.strip():
            continue
        m = re.match(r"^\s*\d{1,2}\s*[.)]\s*\(?\s*([^():]{2,60}?)\s*\)?\s*$", l)
        if not m:
            if out:
                break
            continue
        name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", m.group(1)).strip()      # "KnowledgeRepresentation"
        out.append(name)
    return out


def read_post(text: str, data: dict, today: date, course_hint: str | None = None) -> PostReading:
    """Read a post. Typos and short forms ("quizz", "nxt tues") are fixed first (spelling.py)."""
    reading = _read_post(spelling.fix(text, data), data, today, course_hint)
    reading.text = text
    return reading


def _read_post(text: str, data: dict, today: date, course_hint: str | None = None) -> PostReading:
    year = date.fromisoformat(data["semester"]["start"]).year
    author, posted, title, body = read_header(text, year)
    reading = PostReading(text=text, author=author, title=title,
                          posted=posted.isoformat(timespec="minutes") if posted else None)
    ref = posted.date() if posted else today
    reading.reference_date = ref.isoformat()

    all_lines = ([title] if title else []) + body
    is_short = posted is None and len(sentences(all_lines)) <= 2 and len(text) < 220
    if is_short:
        item = improve_short(ap.parse(text, data, today, course_hint), text, data, today)
        reading.items.append(item)
        reading.course = item.result.course
        return drop_untracked(reading)

    reading.course, reading.course_reason = find_course(author, text, data)
    if reading.course is None and course_hint:
        reading.course, reading.course_reason = course_hint, "chosen by you"
    course = next((c for c in data["courses"] if c["id"] == reading.course), None)

    # LIST mode: several lines, each an assessment with its own date ("Final Quiz 1: ... December 1").
    listed = listed_items(body, year)
    # TITLE mode: the title names one assessment -> the whole post is about it.
    title_type = assessment_type(title or "") or deliverable_type(title or "")
    if len({(t, d) for t, _, d in listed}) >= 2:
        reading.mode = "list"
        for etype, line, when in listed:
            name = re.split(r"\s*[:\u2013\u2014-]\s+", line)[0].strip() or line
            number = ap.title_number(name.replace("-", " "))
            start, end = find_time(line)
            rest = line[len(name):]
            topics = find_coverage(rest) or ([t.strip(" :\u2013\u2014-") for t in re.split(r"\s[\u2013\u2014-]\s", rest)[:1]
                                              if t.strip(" :\u2013\u2014-")])
            reading.items.append(_build(data, reading.course, etype, number, when, start, end, topics,
                                        find_details(line), [line], ref, today, name))
    elif title and title_type and len(title) < 60:
        reading.mode = "title"
        whole = "\n".join(body)
        date_line = next((l for l in body if re.match(r"\s*date\s*:", l, re.I)), None)
        in_title, in_body = explicit_dates(title, year), explicit_dates(whole, year)
        by_class = cc.class_relative_date(title + "\n" + whole, data, course, ref)
        if date_line:
            when = find_date(date_line, ref)
        elif in_title or in_body:
            when = (in_title or in_body)[0]
        else:
            when = by_class or relative_date(whole, ref)
        time_line = next((l for l in body if re.match(r"\s*time\s*:", l, re.I)), whole)
        start, end = find_time(time_line)
        number = ap.title_number(title.replace("-", " ")) or work_label(title)[1]
        topics = find_coverage(whole) + (cc.match_topics(whole, course) if course else [])
        item = _build(data, reading.course, title_type, number, when, start, end, topics,
                      find_details(whole), [title] + [s for s in sentences(body)[:2]], ref, today, title,
                      coverage_text=whole)
        if by_class and when and by_class != when:
            item.result.warnings.insert(0, f"“Next class” would be {by_class:%a %b %d}, "
                                           f"but the post says {when:%a %b %d}. Using the written date.")
        reading.items.append(item)
    else:
        reading.mode = "scan"
        found: dict[tuple, DetectedItem] = {}
        for sec in sections(all_lines):
            sec_text = "\n".join(sec)
            sec_dates = explicit_dates(sec_text, year)
            sec_date = sec_dates[0] if len(set(sec_dates)) == 1 else None
            for s in sentences(sec):
                when = find_date(s, ref) or cc.class_relative_date(s, data, course, ref) or sec_date
                # class moved online / cancelled
                if NO_CLASS_RE.search(s) and when and course:
                    key = ("class", when)
                    if key not in found:
                        found[key] = DetectedItem("class_change", change={
                            "course": course["id"], "date": when.isoformat(), "kind": "no_class",
                            "note": "asynchronous" if "asynchronous" in s.lower() else "class cancelled"},
                            evidence=[s])
                    continue
                etype = assessment_type(s)
                label, number = None, None
                if not etype:
                    # A project/lab deadline needs its own date in the sentence ("due Friday, Oct 16"),
                    # not just the section's, so general instructions don't become deadlines.
                    etype = deliverable_type(s) if find_date(s, ref) else None
                    if not etype:
                        continue
                    label, number = work_label(s)
                key = (etype, when, number)
                if key in found:
                    item = found[key]
                    item.evidence.append(s)
                    for t in find_coverage(s) + (cc.match_topics(s, course) if course else []):
                        if t not in item.result.topics:
                            item.result.topics.append(t)
                    item.result.details.update(find_details(s))
                    continue
                start, end = find_time(s)
                if label is None:
                    label = {"quiz": "Quiz", "exam": "Exam", "presentation": "Presentation",
                             "final_exam": "Final exam"}[etype]
                    if etype == "quiz" and "assessment" in s.lower():
                        label = "Assessment"
                topics = find_coverage(s) + (cc.match_topics(s, course) if course else [])
                found[key] = _build(data, reading.course, etype, number, when, start, end, topics,
                                    find_details(s), [s], ref, today, label)
        reading.items = sorted(found.values(), key=lambda i: (i.change or {}).get("date") or i.result.date or "")
        # An item with no date duplicates a dated one of the same type: drop it.
        dated_types = {i.result.event_type for i in reading.items if i.kind == "assessment" and i.result.date}
        reading.items = [i for i in reading.items if i.kind != "assessment" or i.result.date
                         or i.result.event_type not in dated_types]

    # One assessment and no topics in its own sentence: the topics are usually in the next
    # sentences ("It includes Search Trees and Hash Tables.").
    single = [i for i in reading.items if i.kind == "assessment"]
    listed = numbered_lectures(text)
    if len(single) == 1 and listed:
        single[0].result.topics = listed            # the professor's own list wins over guesses
    elif len(single) == 1 and not single[0].result.topics and course and not SINCE_LAST_RE.search(text):
        single[0].result.topics = find_coverage(text) + cc.match_topics(text, course)

    # "We will not have a final exam": cancel the one in the calendar.
    gone = cancel_item(text, data, course, ref)
    if gone:
        # the post was read as about that exam only because it names it: drop such items
        reading.items = [i for i in reading.items
                         if not (i.kind == "assessment" and i.result.event_type == gone.result.event_type
                                 and i.result.intent == "add")]
        reading.items.append(gone)

    # Location changes worth knowing ("Location: Lab 210")
    if course:
        usual = {m["location"].lower() for m in course["meetings"]}
        for m in re.finditer(r"location:\s*([^\n]+)", text, re.I):
            place = m.group(1).strip(" .")
            if place.lower() not in usual:
                reading.warnings.append(f"Class location mentioned: {place} "
                                        f"(syllabus says {', '.join(x['location'] for x in course['meetings'])}).")
    drop_untracked(reading)
    if not reading.items and not reading.warnings:
        reading.warnings.append("No quizzes, exams, projects, presentations or class changes found in this post.")
    return reading


# ---------------------------------------------------------------------------
# Short messages: what a student types after hearing it in class
# ---------------------------------------------------------------------------

def improve_short(r: ParseResult, text: str, data: dict, today: date) -> DetectedItem:
    """Add course knowledge to the one-line parser's result:
    * course from the topics when only a nickname was used ("algorithms" is 463,
      but "genetic algorithms" is a 441 lecture)
    * schedule topic names ("CSPs" -> "Constraint Satisfaction Problems")
    * "next class" -> the course's next meeting day
    """
    notes = []
    if r.event_type in ("assignment", "project_deliverable") and not r.details.get("title"):
        r.details["title"] = work_label(text)[0]          # "Homework 3", "Proposal"
    course_id = r.course
    topic_course = cc.course_from_topics(text, data)
    if topic_course and topic_course != r.course and not course_codes_in(text, data):
        course_id = topic_course
        notes.append(f"Course guessed from the topics: {ap.course_code(data, topic_course)}.")
    course = next((c for c in data["courses"] if c["id"] == course_id), None)

    # Same coverage rules as full posts ("lecture notes 4 and 5" -> "Lecture notes 4–5"),
    # plus schedule topic names; the one-line parser's rough phrases are the fallback.
    precise = find_coverage(text) + (cc.match_topics(text, course) if course else [])
    # "everything since the last quiz" is a range, not a topic name: let _build resolve it.
    topics = precise or ([] if SINCE_LAST_RE.search(text) or UP_TO_RE.search(text) else list(r.topics))

    if not r.time:
        t_found, _ = find_time(text)
        if t_found:
            r.time = t_found
    when = date.fromisoformat(r.date) if r.date else None
    by_class = cc.class_relative_date(text, data, course, today)
    if by_class and when and by_class != when:
        notes.append(f"“Next class” would be {by_class:%a %b %d}; using {when:%a %b %d} as written.")
    when = when or by_class

    changed = course_id != r.course or (r.date is None and when) or topics != r.topics
    if changed and r.event_type and r.intent in ("add", "update"):
        item = _build(data, course_id, r.event_type, r.event_number, when, r.time, None, topics,
                      r.details, [text], today, today, None)
        item.result.text = text
        item.result.warnings = notes + item.result.warnings
        return item
    r.topics = topics
    r.warnings = notes + r.warnings
    return DetectedItem("assessment", result=r, evidence=[text])
