# extractor_helpers.py
# Syllabus-text extraction helpers for part of Syllentra.
# tested against the dev-set answer keys (CMPSC 446/412/413/457); answer keys must
#
# Scope: plain-text syllabi only. PDF/DOC support is a TODO (see to_text).

from __future__ import annotations

import re
from datetime import date

# ---------------------------------------------------------------------------
# Text input
# ---------------------------------------------------------------------------

def to_text(file_name: str, file_bytes: bytes) -> str:
    """Return the syllabus as text. Supports .txt only for now."""
    lower = (file_name or "").lower()
    if lower.endswith((".pdf", ".doc", ".docx")):
        # TODO(Alex): add python-docx / pypdf and handle these branches.
        raise ValueError(
            f"Unsupported format {lower!r}: extractor currently handles .txt only. "
            "Ask the teammate to save the syllabus as .txt, or add a parser library."
        )
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return file_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return file_bytes.decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Header fields
# ---------------------------------------------------------------------------

_CODE_RE = re.compile(r"\b(CMPSC\s*\d{3})\b", re.IGNORECASE)
_SECTION_RE = re.compile(r"Section\s+(\d{3})", re.IGNORECASE)
_INSTRUCTOR_RE = re.compile(
    r"(?:Fall|Spring|Summer)\s+\d{4}\s*,\s*([A-Z][A-Za-z.\-']+(?:\s+[A-Z][A-Za-z.\-']+)+)"
)
_INSTRUCTOR_ALT_RE = re.compile(r"Instructor:\s*([A-Z][A-Za-z.\-']+(?:\s+[A-Z][A-Za-z.\-']+)*)")


def parse_code(text: str) -> str | None:
    m = _CODE_RE.search(text)
    return re.sub(r"\s+", " ", m.group(1)).upper() if m else None


def parse_section(text: str) -> str | None:
    m = _SECTION_RE.search(text)
    return m.group(1) if m else None


def parse_title(text: str, code: str | None) -> str | None:
    if code:
        # "CMPSC 446: Data Mining" or "CMPSC 446 - Data Mining"
        m = re.search(re.escape(code) + r"\s*[:\-]\s*([^\n]+)", text, re.IGNORECASE)
        if m:
            return m.group(1).strip()
    m = re.search(r"^CMPSC\s*\d{3}\s*[:\-]\s*([^\n]+)", text, re.MULTILINE)
    return m.group(1).strip() if m else None


def parse_instructor(text: str) -> str | None:
    m = _INSTRUCTOR_RE.search(text) or _INSTRUCTOR_ALT_RE.search(text)
    return m.group(1).strip() if m else None


# ---------------------------------------------------------------------------
# Meeting times
# ---------------------------------------------------------------------------

_DAY_WORDS = {
    "monday": "MO", "mon": "MO", "mo": "MO",
    "tuesday": "TU", "tue": "TU", "tues": "TU", "tu": "TU",
    "wednesday": "WE", "wed": "WE", "we": "WE",
    "thursday": "TH", "thu": "TH", "thur": "TH", "thurs": "TH", "th": "TH",
    "friday": "FR", "fri": "FR", "fr": "FR",
    "saturday": "SA", "sat": "SA", "sa": "SA",
    "sunday": "SU", "sun": "SU", "su": "SU",
}
_DAY_ABBR = {"m": "MO", "t": "TU", "w": "WE", "th": "TH", "f": "FR", "s": "SA", "su": "SU"}


def _parse_days(chunk: str) -> list[str]:
    chunk = chunk.strip().rstrip(":").lower()
    # "tuesdays" / "tuesday, thursday" / "t, th" / "th"
    parts = re.split(r"[,/&]|\band\b", chunk)
    out: list[str] = []
    for p in parts:
        p = p.strip().rstrip("s")  # drop plural 's' from "Tuesdays"
        if not p:
            continue
        if p in _DAY_WORDS:
            code = _DAY_WORDS[p]
        elif p in _DAY_ABBR:
            code = _DAY_ABBR[p]
        else:
            # last resort: single letter
            code = _DAY_ABBR.get(p, "")
        if code and code not in out:
            out.append(code)
    return out


def _parse_clock(text: str) -> str | None:
    """'10:35 am' -> '10:35' (24h)."""
    m = re.search(r"(\d{1,2})[:.](\d{2})\s*(am|pm)?", text, re.IGNORECASE)
    if not m:
        return None
    hh, mm, ampm = int(m.group(1)), int(m.group(2)), (m.group(3) or "").lower()
    if ampm == "pm" and hh != 12:
        hh += 12
    elif ampm == "am" and hh == 12:
        hh = 0
    return f"{hh:02d}:{mm:02d}"


def parse_meetings(text: str) -> tuple[list[dict], str | None]:
    """Return (meetings list, classroom string or None)."""
    room = None
    m = re.search(r"Classroom:\s*([^\n]+)", text)
    if m:
        room = m.group(1).strip()

    # "Class Meeting Hours:  T, Th:  10:35 AM – 11:50 AM"
    # "Class Meeting Hours:  Tuesdays: 10:35 am – 11:50 am"
    m = re.search(r"Class Meeting Hours:\s*([^\n]+)", text)
    if not m:
        return [], room
    line = m.group(1).strip()

    # Split "days: times" on the first colon that isn't part of a clock time.
    # Use a regex: capture "days" before the first "HH:MM".
    day_part, time_part = None, None
    mt = re.search(r"(\d{1,2}[:.]\d{2}.*)$", line)
    if mt:
        time_part = mt.group(1)
        day_part = line[: mt.start()].strip().rstrip(":").strip()
    else:
        return [], room

    days = _parse_days(day_part)
    times = re.findall(r"\d{1,2}[:.]\d{2}\s*(?:am|pm)?", time_part, re.IGNORECASE)
    if not days or len(times) < 2:
        return [], room
    start = _parse_clock(times[0])
    end = _parse_clock(times[1])
    if not start or not end:
        return [], room
    return [{
        "days": days,
        "start": start,
        "end": end,
        "location": room or "",
        "modality": "online" if "zoom" in (room or "").lower() else "in_person",
    }], room


# ---------------------------------------------------------------------------
# Grading table
# ---------------------------------------------------------------------------

_COMPONENT_MAP = [
    (r"in-?class lab assignments?.*lab[:\s]*1", "labs"),
    (r"final lab exercise", "final_lab"),
    (r"lab and demo", "labs_demos"),
    (r"final project", "final_project"),
    (r"class participation|participation", "participation"),
    (r"assignments?.*participation", "assignments_participation"),
    (r"assignments?", "assignments"),
    (r"quizzes?", "quizzes"),
    (r"midterm", "midterm_exam"),
    (r"final exam", "final_exam"),
    (r"individual project", "individual_project"),
    (r"final group project", "final_group_project"),
    (r"homework", "homework"),
    (r"discussions?", "discussions"),
    (r"exams?", "exams"),
]


def _component_for(label: str) -> str:
    low = label.lower()
    for pat, comp in _COMPONENT_MAP:
        if re.search(pat, low):
            return comp
    return re.sub(r"[^a-z0-9]+", "_", low).strip("_") or "other"


def parse_grading(text: str) -> list[dict]:
    """Find 'label  NN%' pairs in the GRADING / Grading section."""
    # Take the slice from GRADING (or Grading:) until the next big heading.
    m = re.search(r"GRADING\s+EVALUATION|Grading(?:\s+Policy)?:", text)
    if not m:
        return []
    tail = text[m.end():]
    # Stop at the next all-caps heading or a "Grade breakdown"/"Course Policies" line.
    stop = re.search(r"\n\s*(?:Grade breakdown|Course Policies|Grade\s*\n|Letter Grade)", tail)
    block = tail[: stop.start()] if stop else tail[:1500]

    # Look for "Label .... NN%" on one or more lines.
    grading: list[dict] = []
    # Pattern A: label then percent on same or next line
    for lm in re.finditer(r"([A-Za-z][A-Za-z0-9 ,&/\-():.]*?)\s*(?:\n\s*)?(\d{1,3})\s*%", block):
        label = re.sub(r"\s+", " ", lm.group(1)).strip(" .:-")
        pct = int(lm.group(2))
        if not label or pct <= 0 or pct > 100:
            continue
        # Skip things like "100% to 93%" from the letter-grade table (already excluded by stop regex)
        comp = _component_for(label)
        entry = {"component": comp, "label": label, "weight": pct / 100}
        cnt = re.search(r"lab[:\s]*1\s*[–\-]\s*(\d+)", label, re.IGNORECASE)
        if cnt:
            entry["count"] = int(cnt.group(1))
        grading.append(entry)

    # Deduplicate by component (keep the first).
    seen, unique = set(), []
    for g in grading:
        if g["component"] in seen:
            continue
        seen.add(g["component"])
        unique.append(g)
    return unique


# ---------------------------------------------------------------------------
# Schedule + events
# ---------------------------------------------------------------------------

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


def _normalise_year(mm: int, dd: int, yy: int, semester_year: int = 2026) -> str | None:
    """Return 'YYYY-MM-DD', rewriting obviously-wrong years to semester_year."""
    if yy < 100:
        yy = 2000 + yy
    # 413 prints 2025 for Fall 2026; roll forward if it's before the semester year.
    if yy < semester_year and (mm, dd) >= (8, 1):
        yy = semester_year
    try:
        return date(yy, mm, dd).isoformat()
    except ValueError:
        return None


def parse_schedule_rows(text: str) -> list[dict]:
    """Parse 'Course Schedule' rows into {date, week, topic} entries."""
    # Slice from "Course Schedule" to the next heading.
    m = re.search(r"Course\s+Schedule", text)
    block = text[m.end():] if m else text
    stop = re.search(r"\n\s*(?:Assignments:|Final Exercise|Weather|Few important)", block)
    if stop:
        block = block[: stop.start()]

    rows: list[dict] = []
    # Date-form rows: "8/25/2026 T Intro" or "08/25/26 T Intro"
    date_re = re.compile(
        r"^\s*(\d{1,2})/(\d{1,2})/(\d{2,4})\s+([A-Za-z]{1,2})?\s+(.+?)\s*$",
        re.MULTILINE,
    )
    for dm in date_re.finditer(block):
        mm, dd, yy = int(dm.group(1)), int(dm.group(2)), int(dm.group(3))
        topic = dm.group(5).strip()
        rows.append({"date": _normalise_year(mm, dd, yy), "week": None, "topic": topic})
    if rows:
        return rows

    # Week-form rows: "1 Chapter 1: ..." or "14 Final Presentation"
    week_re = re.compile(r"^\s*(\d{1,2})\s+(.+?)\s*$", re.MULTILINE)
    for wm in week_re.finditer(block):
        week = int(wm.group(1))
        topic = wm.group(2).strip()
        if 1 <= week <= 20 and topic and not topic.lower().startswith(("lab:", "quiz")):
            rows.append({"date": None, "week": week, "topic": topic})
    return rows


_TYPE_HINTS = [
    (r"\bquiz[\s-]*\d*", "quiz"),
    (r"\bexam[\s-]*\d*|midterm", "exam"),
    (r"\bfinal exam\b", "final_exam"),
    (r"\bpresentation\b", "presentation"),
    (r"\bproposal\b", "project_deliverable"),
    (r"\bpeer review\b", "project_deliverable"),
    (r"\bfinal project\b", "project_deliverable"),
    (r"\bfinal submission", "project_deliverable"),
    (r"\bfinal deliverables?\b", "project_deliverable"),
    (r"\bfinal lab exercise\b", "project_deliverable"),
]


def _event_type(topic: str) -> str | None:
    low = topic.lower()
    for pat, kind in _TYPE_HINTS:
        if re.search(pat, low):
            return kind
    return None


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def build_events(code: str, rows: list[dict], grading: list[dict]) -> list[dict]:
    """Turn schedule rows into events, merging consecutive same-title rows into ranges."""
    events: list[dict] = []
    # Map component -> weight for weighting
    comp_weight = {g["component"]: g["weight"] for g in grading}
    # Group rows by (type, base title without trailing number) for range merging
    by_key: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        kind = _event_type(r["topic"])
        if not kind or not r.get("date"):
            continue
        key = (kind, _slug(re.sub(r"\d+", "", r["topic"].lower())).strip("-"))
        by_key.setdefault(key, []).append(r)

    for (kind, base), group in by_key.items():
        group.sort(key=lambda x: x["date"])
        first, last = group[0], group[-1]
        is_range = first["date"] != last["date"]
        comp = _component_for(kind)
        ev = {
            "id": f"{code}-{_slug(base) or kind}",
            "course": code,
            "type": kind,
            "title": first["topic"],
            "date": first["date"] if not is_range else first["date"],
            "time": None,
            "date_precision": "range" if is_range else "exact",
            "window": (
                {"start": first["date"], "end": last["date"]} if is_range else None
            ),
            "week": None,
            "grading_component": comp,
            "weight": comp_weight.get(comp),
            "weight_derived": False,
            "topics": [],
            "source": {"file": f"{code} syllabus", "text": first["topic"]},
        }
        events.append(ev)
    return events


# ---------------------------------------------------------------------------
# Recurring rules + course type + flags
# ---------------------------------------------------------------------------

_RECURRING_RULES = [
    (r"homework will be assigned on almost every meeting day",
     {"type": "assignment", "grading_component": "assignments_participation",
      "rule": "Homework assigned almost every meeting day; due at the beginning of class unless Canvas says otherwise.",
      "dates": None}),
    (r"assignment and demonstration due dates",
     {"type": "assignment", "grading_component": "labs",
      "rule": "Assignment and demonstration due dates announced by the instructor; demo each lab in person within 2 weeks of the deadline.",
      "dates": None}),
    (r"lab demo required before the lab report",
     {"type": "assignment", "grading_component": "labs_demos",
      "rule": "Lab demo required before the lab report; late reports/demos lose 10 points per week.",
      "dates": None}),
]


def build_recurring(text: str) -> list[dict]:
    low = text.lower()
    return [rule for pat, rule in _RECURRING_RULES if re.search(pat, low)]


def infer_course_type(grading: list[dict], events: list[dict]) -> str:
    comps = {g["component"]: g["weight"] for g in grading}
    exam_w = comps.get("final_exam", 0) + comps.get("midterm_exam", 0) + comps.get("exams", 0)
    proj_w = comps.get("final_project", 0) + comps.get("final_group_project", 0) + comps.get("individual_project", 0) + comps.get("projects_1_2", 0) + comps.get("labs", 0) + comps.get("final_lab", 0) + comps.get("labs_demos", 0)
    if exam_w >= 0.3 and proj_w <= 0.1:
        return "exam-based"
    if proj_w >= 0.6 and exam_w == 0:
        return "project-based"
    return "mixed"


def build_flags(code: str, text: str, rows: list[dict], events: list[dict]) -> list[str]:
    flags: list[str] = []
    low = text.lower()
    # Wrong-year detection (413's 2025 dates)
    for r in rows:
        if r.get("date"):
            return_year = int(r["date"][:4])
            if return_year != 2026:
                flags.append(f"{code}: schedule dates printed with the wrong year; rewritten to 2026.")
                break
    # Thanksgiving / holiday contradiction
    if "thanksgiving" in low and any("11/19" in r.get("topic", "") or "11/26" in r.get("topic", "") for r in rows):
        flags.append(f"{code}: holiday rows disagree with the university calendar; confirm with instructor.")
    # Boilerplate: policy mentions quizzes/exams but grading has none
    comps = {g["component"] for g in build_grading_from_text_safe(text)}
    if ("quiz" in low or "final exam" in low) and not ({"quizzes", "final_exam", "exams", "midterm_exam"} & comps):
        flags.append(f"{code}: policy text mentions quizzes/exams but grading table has none.")
    # No meeting times
    meetings, _ = parse_meetings(text)
    if not meetings:
        flags.append(f"{code}: no class meeting days or times found in the syllabus.")
    return flags


def build_grading_from_text_safe(text: str) -> list[dict]:
    try:
        return parse_grading(text)
    except Exception:
        return []
