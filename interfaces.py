"""
Syllentra - team interfaces.

The three parts of the project meet here. Each function below has a fixed
signature that the app calls. Teammates replace the body with their real
implementation; the app does not need to change.

    Alex  -> extract_syllabus()   (NLP: syllabus document -> course dict)
    Ergi  -> schedule()           (Search: deadlines + free time -> study sessions)
    App   -> calls both, shows results, applies announcement changes
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

import loader
import extractor_helpers as _xh

@dataclass
class StudySession:
    """One block of study time placed on the calendar."""
    day: date
    start: time
    end: time
    course: str        # course id, e.g. "CMPSC441"
    event_id: str      # the deadline this session prepares for
    label: str         # e.g. "Study for Quiz-3"


# ---------------------------------------------------------------------------
# Alex: syllabus extraction
# ---------------------------------------------------------------------------

def extract_syllabus(file_name: str, file_bytes: bytes) -> dict | None:
    """Turn one uploaded syllabus into a course dict in the shared JSON format
    (same keys as an entry of data["courses"]: id, code, meetings, grading,
    events, schedule...). Return None if nothing could be extracted.

    logic tested by Alex
    against the dev-set answer keys (CMPSC 446/412/413/457).
    """
    try:
        text = _xh.to_text(file_name, file_bytes)
    except ValueError:
        # PDF/DOC unsupported; caller can surface this.
        return None
    if not text or not text.strip():
        return None

    code = _xh.parse_code(text)
    if not code:
        return None
    id_ = code.replace(" ", "")
    title = _xh.parse_title(text, code)
    instructor = _xh.parse_instructor(text)
    section = _xh.parse_section(text)
    meetings, _ = _xh.parse_meetings(text)
    grading = _xh.parse_grading(text)
    rows = _xh.parse_schedule_rows(text)
    events = _xh.build_events(code, rows, grading)
    recurring = _xh.build_recurring(text)
    flags = _xh.build_flags(code, text, rows, events)
    course_type = _xh.infer_course_type(grading, events)

    return {
        "id": id_,
        "code": code,
        "section": section,
        "title": title,
        "instructor": instructor,
        "owner": "Alex (teammate) - not part of Anatoly's schedule",
        "meetings": meetings,
        "grading": grading,
        "recurring": recurring,
        "schedule": rows,
        "events": events,
        "source_file": file_name,  # TODO(Alex): confirm app call site (grep -rn "extract_syllabus" .)
        "course_type": course_type,
        "flags": flags,
    }


# ---------------------------------------------------------------------------
# Ergi: scheduling
# ---------------------------------------------------------------------------

def schedule(data: dict, days: list[date], prefs: loader.Preferences,
             personal: list[dict], familiarity: dict[str, float],
             today: date) -> list[StudySession]:
    """Place study sessions into free time for the given days.

    familiarity: course id -> multiplier (1.0 = new material, lower = less time).

    TODO (Ergi): replace with the real search-based scheduler.
    PLACEHOLDER ONLY so the UI has something to draw: for each upcoming
    deadline it puts one 1-hour block in the first free slot on each of the
    prefs.lead_days days before it (default 1), skipping prefs.days_off.
    No optimization, no weights, no conflict handling between deadlines.
    The real scheduler should respect the same prefs (study window, days off,
    lead days, daily maximum).
    """
    sessions = []
    used: dict[date, list[tuple[time, time]]] = {}
    lead = getattr(prefs, "lead_days", {}) or {}
    days_off = set(getattr(prefs, "days_off", ()) or ())
    look_ahead = max([1] + list(lead.values())) + 1
    for ev in loader.events_between(data, days[0], days[-1] + timedelta(days=look_ahead)):
        if ev.get("status") == "cancelled":
            continue
        n_days = lead.get("exam" if ev["type"] == "final_exam" else ev["type"], 1)
        for offset in range(1, n_days + 1):          # one session on each of the days before it
            target = ev["_span"][0] - timedelta(days=offset)
            if target not in days or target < today or target.weekday() in days_off:
                continue
            _place(data, ev, target, prefs, personal, used, sessions)
    return sessions


def _place(data, ev, target, prefs, personal, used, sessions) -> None:
    """Placeholder: put one session in the first free slot of `target`."""
    for slot in loader.free_slots(data, target, prefs, personal):
        start = slot.start
        for s, e in sorted(used.get(target, [])):
            if s <= start < e:
                start = e
        # Estimated quizzes get a short session until they're confirmed.
        end_dt = datetime.combine(target, start) + timedelta(minutes=30 if ev.get("estimated") else 60)
        if end_dt.time() <= slot.end and end_dt.date() == target:
            sessions.append(StudySession(target, start, end_dt.time(), ev["course"],
                                         ev["id"], f"Study: {ev['title']}"))
            used.setdefault(target, []).append((start, end_dt.time()))
            break
