"""
Syllentra - apply a parsed announcement to the course data.

Kept separate from the UI so it can be tested without Streamlit.
Every change is recorded in data["history"] together with a snapshot of the
course it touched, so "Undo" restores exactly what was there before (including
estimated quizzes that were rebuilt after the change).
"""

from __future__ import annotations

import copy
from datetime import datetime

from announcement_parser import ParseResult

UNSURE_BELOW = 0.6          # readings below this confidence are flagged "Double-check"

NEW_TITLES = {"quiz": "Quiz", "exam": "Exam", "final_exam": "Final exam", "assignment": "Homework",
              "project_deliverable": "Project", "presentation": "Presentation"}


def find_event(data: dict, event_id: str) -> dict | None:
    for course in data["courses"]:
        for ev in course["events"]:
            if ev["id"] == event_id:
                return ev
    return None


def find_course(data: dict, course_id: str) -> dict:
    return next(c for c in data["courses"] if c["id"] == course_id)


def can_apply(r: ParseResult) -> bool:
    """A change can be applied only when nothing essential is missing."""
    if r.questions or not r.course or not r.event_type:
        return False
    if r.intent == "add":
        return r.date is not None
    if r.intent in ("move", "update"):
        return r.matched_event is not None and (r.date is not None or bool(r.topics) or r.time is not None)
    if r.intent == "cancel":
        return r.matched_event is not None
    return False


def _snapshot(data: dict, course_id: str) -> dict:
    return {"course": course_id, "events": copy.deepcopy(find_course(data, course_id)["events"]),
            "class_exceptions": copy.deepcopy(data.get("class_exceptions", []))}


def _record(data: dict, action: str, event: str | None, text: str, summary: str, snap: dict,
            confidence: float | None = None, extra: dict | None = None) -> None:
    entry = {"action": action, "event": event, "text": text, "summary": summary, "snapshot": snap,
             "on": datetime.now().isoformat(timespec="minutes"), **(extra or {})}
    if confidence is not None:
        entry["confidence"] = round(confidence, 2)
    data.setdefault("history", []).append(entry)


def _day(iso: str | None) -> str:
    """2026-10-14 -> Wed Oct 14 (for the change history)."""
    try:
        d = datetime.fromisoformat(iso)
        return f"{d:%a %b} {d.day}"
    except (TypeError, ValueError):
        return str(iso)


def _source(r: ParseResult) -> dict:
    return {"file": "announcement", "text": r.text[:300]}


def apply_change(data: dict, r: ParseResult, unsure_below: float = UNSURE_BELOW) -> str:
    """Change `data` in place according to the parse result. Returns a summary."""
    if not can_apply(r):
        raise ValueError("Change is incomplete; ask the student first.")
    course = find_course(data, r.course)
    snap = _snapshot(data, r.course)
    details = {k: v for k, v in r.details.items() if k != "title"}

    if r.intent == "add":
        n = sum(1 for e in course["events"] if "-added-" in e["id"]) + 1
        title = r.details.get("title") or (NEW_TITLES.get(r.event_type, "Item")
                                           + (f" {r.event_number}" if r.event_number else " (announced)"))
        ev = {"id": f"{r.course}-added-{n}", "course": r.course, "type": r.event_type, "title": title,
              "date": r.date, "time": r.time, "date_precision": "exact", "window": None, "week": None,
              "grading_component": None, "weight": None, "weight_derived": False,
              "topics": list(r.topics), "details": details, "source": _source(r)}
        if r.confidence < unsure_below:
            ev["unsure"] = True
        course["events"].append(ev)
        summary = f"Added {course['code']} {title} on {_day(r.date)}."
        _record(data, "add", ev["id"], r.text, summary, snap, r.confidence)
        return summary

    ev = find_event(data, r.matched_event)
    if r.intent == "cancel":
        ev["status"] = "cancelled"
        summary = f"Cancelled {course['code']} {ev['title']}."
    else:  # move or update
        was_guess = ev.get("estimated") or ev.get("date_precision") != "exact"
        if r.date:
            ev["date"], ev["date_precision"], ev["window"] = r.date, "exact", None
            ev.pop("estimated", None)
        if r.time:
            ev["time"] = r.time
        for t in r.topics:
            if t not in ev["topics"]:
                ev["topics"].append(t)
        if details:
            ev.setdefault("details", {}).update(details)
        if "-est-" in ev["id"] and r.details.get("title"):
            ev["title"] = r.details["title"]          # "Quiz 3" (guess) -> "Quiz-3" (as announced)
        ev.setdefault("first_source", ev.get("source"))      # keep where it came from (syllabus or estimate)
        ev["source"] = _source(r)
        if was_guess:
            ev.pop("notes", None)
        if r.confidence < unsure_below:
            ev["unsure"] = True
        else:
            ev.pop("unsure", None)
        if r.intent == "move":
            summary = f"Moved {course['code']} {ev['title']} to {_day(r.date)}."
        elif was_guess and r.date:
            summary = f"Confirmed {course['code']} {ev['title']} on {_day(r.date)}."
        else:
            summary = f"Updated {course['code']} {ev['title']}."
    _record(data, r.intent, ev["id"], r.text, summary, snap, r.confidence)
    return summary


def apply_class_change(data: dict, change: dict, text: str = "") -> str:
    """Record that a class does not meet in person on a date (async day, cancelled)."""
    snap = _snapshot(data, change["course"])
    data.setdefault("class_exceptions", []).append(dict(change))
    code = find_course(data, change["course"])["code"]
    summary = f"No in-person {code} class on {_day(change['date'])} ({change['note']})."
    _record(data, "class_change", None, text, summary, snap, extra={"exception": dict(change)})
    return summary


def undo_last(data: dict) -> str | None:
    """Reverse the most recent change. Returns a summary, or None if nothing to undo."""
    history = data.get("history", [])
    if not history:
        return None
    last = history.pop()
    snap = last.get("snapshot")
    if snap:
        find_course(data, snap["course"])["events"] = snap["events"]
        data["class_exceptions"] = snap["class_exceptions"]
    return f"Undid: {last.get('summary', last['action'])}"


def undo_blocker(data: dict, index: int) -> str | None:
    """Why the change at history[index] can't be undone on its own (None = it can)."""
    history = data.get("history", [])
    entry = history[index]
    if entry["action"] == "class_change":
        if "exception" not in entry:
            return "Older change: undo the later changes first." if index != len(history) - 1 else None
        return None
    later = [h for h in history[index + 1:] if h.get("event") == entry.get("event")]
    if later:
        return "A later change touched the same item: undo that one first."
    return None


def undo_entry(data: dict, index: int) -> str | None:
    """Reverse one change from the history, keeping every other change.
    Only the event that change touched is put back the way it was."""
    history = data.get("history", [])
    if not 0 <= index < len(history):
        return None
    if index == len(history) - 1:
        return undo_last(data)
    if undo_blocker(data, index):
        return None
    entry = history.pop(index)
    snap = entry.get("snapshot") or {}
    if entry["action"] == "class_change":
        exc = entry["exception"]
        lst = data.get("class_exceptions", [])
        if exc in lst:
            lst.remove(exc)
    else:
        course = find_course(data, snap["course"])
        old = next((e for e in snap["events"] if e["id"] == entry["event"]), None)
        course["events"] = [e for e in course["events"] if e["id"] != entry["event"]]
        if old is not None:
            course["events"].append(copy.deepcopy(old))
    return f"Undid: {entry.get('summary', entry['action'])}"


def mark_checked(data: dict, event_id: str) -> bool:
    """The student looked at a flagged reading and it is right: drop the Double-check flag."""
    ev = find_event(data, event_id)
    if ev and ev.pop("unsure", None):
        return True
    return False
