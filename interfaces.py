"""
SyllaPlan - team interfaces.

The three parts of the project meet here. Each function below has a fixed
signature that the app calls. Teammates replace the body with their real
implementation; the app does not need to change.

    Alex  -> extract_syllabus()   (NLP: syllabus document -> course dict)
    Erji  -> schedule()           (Search: deadlines + free time -> study sessions)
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

    TODO (Alex): replace with the real extractor.
    """
    return None


# ---------------------------------------------------------------------------
# Erji: scheduling
# ---------------------------------------------------------------------------

def schedule(data: dict, days: list[date], prefs: loader.Preferences,
             personal: list[dict], familiarity: dict[str, float],
             today: date) -> list[StudySession]:
    """Place study sessions into free time for the given days.

    familiarity: course id -> multiplier (1.0 = new material, lower = less time).

    TODO (Erji): replace with the real search-based scheduler.
    PLACEHOLDER ONLY so the UI has something to draw: for each upcoming
    deadline it puts one 1-hour block in the first free slot the day before.
    No optimization, no weights, no conflict handling between deadlines.
    """
    sessions = []
    used: dict[date, list[tuple[time, time]]] = {}
    for ev in loader.events_between(data, days[0], days[-1] + timedelta(days=7)):
        if ev.get("status") == "cancelled":
            continue
        target = ev["_span"][0] - timedelta(days=1)
        if target not in days or target < today:
            continue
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
    return sessions
