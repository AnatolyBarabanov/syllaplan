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

    The extractor is Alex's (syllabus_extractor.py: a line-level HMM finds which lines
    are meetings, grading, schedule rows or deadlines; rules read the details).
    """
    import syllabus_extractor          # imported here so the app starts even if it fails to load
    return syllabus_extractor.extract_syllabus(file_name, file_bytes)


# ---------------------------------------------------------------------------
# Ergi: scheduling
# ---------------------------------------------------------------------------

def schedule(data: dict, days: list[date], prefs: loader.Preferences,
             personal: list[dict], familiarity: dict[str, float],
             today: date) -> list[StudySession]:
    """Place study sessions into free time for the given days.

    familiarity: course id -> multiplier (1.0 = new material, lower = less time).
    The search-based scheduler lives in scheduler.py (Ergi).
    """
    import scheduler          # imported here: scheduler.py imports StudySession from this file
    return scheduler.plan(data, days, prefs, personal, familiarity, today)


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
