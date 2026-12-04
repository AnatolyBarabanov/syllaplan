"""
Syllentra - application services (the logic layer).

Every function takes the state dict and returns plain Python data (dicts,
lists, numbers, strings). The Streamlit UI calls these; a future web
backend (FastAPI) can expose the very same functions as JSON endpoints, so
switching UIs does not touch the logic.
"""

from __future__ import annotations

import json

from dataclasses import asdict
from datetime import date, datetime, time, timedelta

import clock
import loader
from collections import defaultdict
import course_context
import estimates
import hmm_tagger
import tagging
import post_parser
from announcement_parser import ParseResult
from changes import (apply_change, apply_class_change, can_apply, mark_checked, undo_blocker, undo_entry,
                     undo_last)
from interfaces import StudySession, schedule

PALETTE = ["#3B82F6", "#22C55E", "#F59E0B", "#EF4444", "#8B5CF6", "#14B8A6", "#EC4899"]

# Settings and their defaults (older saved states simply don't have the newer keys yet)
PREF_DEFAULTS = {
    "urgent_days": 3,                                   # deadlines this close are highlighted
    "track": ["quiz", "exam", "presentation", "project_deliverable"],
    "reminder": "1d",                                   # calendar file reminders: 1d, 2d or same
    "unsure_below": 0.6,                                # readings below this get "Double-check"
    "colors": {},                                       # course id -> color chosen by the student
    "clock": "12",                                      # 12-hour or 24-hour times
    "week_start": "mon",
    "show_weekends": True,
    "cal_hours": "auto",                                # auto or fixed
    "cal_range": [7, 23],
    "lead_days": {"quiz": 1, "exam": 5, "presentation": 7, "project_deliverable": 7},
    "days_off": [],                                     # weekday numbers, 0 = Monday
    "block_minutes": 90,                                # preferred study session length
    "focus": "fewer",                                   # courses per day: "mixed" or "fewer"
    "nicknames": {},                                    # course id -> short name the student uses ("AI")
    "dev_mode": False,                                  # show developer pages (Label data)
}
FOCUS_WEIGHT = {"mixed": 0.0, "fewer": 8.0}
TRACK_TYPES = {"quiz": "Quizzes", "exam": "Exams (midterms and finals)", "presentation": "Presentations",
               "project_deliverable": "Project deliverables"}


def pref(state: dict, key: str):
    return state["prefs"].get(key, PREF_DEFAULTS[key])


def tracked(state: dict, etype: str) -> bool:
    return ("exam" if etype == "final_exam" else etype) in pref(state, "track")


def tracked_data(state: dict) -> dict:
    """The course data with untracked kinds of deadlines left out (a light view, nothing is copied deeply)."""
    track = pref(state, "track")
    if set(PREF_DEFAULTS["track"]) <= set(track):
        return state["data"]
    data = state["data"]
    return {**data, "courses": [{**c, "events": [e for e in c["events"] if tracked(state, e["type"])]}
                                for c in data["courses"]]}
TYPE_LABELS = {"quiz": "Quiz", "exam": "Exam", "final_exam": "Final exam", "assignment": "Homework",
               "project_deliverable": "Project", "presentation": "Presentation"}


# ---------------------------------------------------------------------------
# Basics
# ---------------------------------------------------------------------------

def personal_all(state: dict) -> list[dict]:
    """Weekly commitments plus one-off ones (something came up on one day; see plan_repair.py)."""
    return list(state["personal"]) + list(state.get("one_off", []))


def today_of(state: dict) -> date:
    """The real date, unless a fixed demo date is switched on in Settings (for the presentation)."""
    if state.get("use_demo_date") and state.get("demo_today"):
        return date.fromisoformat(state["demo_today"])
    return date.today()


def prefs_of(state: dict) -> loader.Preferences:
    p = state["prefs"]
    return loader.Preferences(day_start=loader.parse_time(p["day_start"]), day_end=loader.parse_time(p["day_end"]),
                              min_slot_minutes=p["min_slot_minutes"], buffer_minutes=p["buffer_minutes"],
                              days_off=tuple(p.get("days_off", [])), lead_days=dict(pref(state, "lead_days")),
                              daily_max_hours=p.get("daily_max_hours", 6), block_minutes=int(pref(state, "block_minutes")),
                              min_session=60, focus_weight=FOCUS_WEIGHT[pref(state, "focus")])


def course_colors(state: dict) -> dict[str, str]:
    chosen = pref(state, "colors")
    return {c["id"]: chosen.get(c["id"]) or PALETTE[i % len(PALETTE)] for i, c in enumerate(state["data"]["courses"])}


def nickname(state: dict, course_id: str | None) -> str:
    return (pref(state, "nicknames").get(course_id) or "").strip() if course_id else ""


def course_label(state: dict, course_id: str) -> str:
    """'CMPSC 441 · AI' when the student gave the course a short name, else 'CMPSC 441'."""
    code, nick = course_code(state, course_id), nickname(state, course_id)
    return f"{code} · {nick}" if nick else code


def course_code(state: dict, course_id: str) -> str:
    return next((c["code"] for c in state["data"]["courses"] if c["id"] == course_id), course_id)


def week_days(day: date) -> list[date]:
    monday = day - timedelta(days=day.weekday())
    return [monday + timedelta(days=i) for i in range(7)]


def familiarity_multipliers(state: dict) -> dict[str, float]:
    """Familiarity 0 (new) .. 1 (know well) -> study-time multiplier 1.0 .. 0.4."""
    return {cid: round(1 - 0.6 * level, 2) for cid, level in state["familiarity"].items()}


def minutes(start: time, end: time) -> int:
    return (end.hour * 60 + end.minute) - (start.hour * 60 + start.minute)


def active_events(state: dict, start: date, end: date) -> list[dict]:
    return [e for e in loader.events_between(tracked_data(state), start, end) if e.get("status") != "cancelled"]


# ---------------------------------------------------------------------------
# Week plan
# ---------------------------------------------------------------------------

def session_id(s: StudySession) -> str:
    return f"{s.event_id}@{s.day.isoformat()}T{s.start:%H%M}"


def plan_week(state: dict, days: list[date]) -> list[dict]:
    """Study sessions for the week (from the scheduler), as plain dicts."""
    import plan_repair            # imported here: plan_repair imports this module
    sessions = plan_repair.pinned(state, days)
    if sessions is None:
        sessions = schedule(tracked_data(state), days, prefs_of(state), personal_all(state),
                            familiarity_multipliers(state), today_of(state))
    done = set(state["done_sessions"])
    lens = state.setdefault("done_len", {})          # how long each session was (for course readiness)
    for s in sessions:
        if session_id(s) in done:
            lens[session_id(s)] = minutes(s.start, s.end)
    guesses = {e["id"] for c in state["data"]["courses"] for e in c["events"] if e.get("estimated")}
    return [{"id": session_id(s), "estimated": s.event_id in guesses, "day": s.day.isoformat(), "start": f"{s.start:%H:%M}", "end": f"{s.end:%H:%M}",
             "course": s.course, "code": course_code(state, s.course), "event_id": s.event_id,
             "label": s.label, "minutes": minutes(s.start, s.end), "done": session_id(s) in done}
            for s in sessions]


def week_blocks(state: dict, days: list[date], show_free: bool = False) -> dict[str, list[dict]]:
    """Everything to draw on the calendar, grouped by ISO date."""
    data, prefs, personal = state["data"], prefs_of(state), personal_all(state)
    code_to_id = {c["code"]: c["id"] for c in data["courses"]}
    out: dict[str, list[dict]] = {d.isoformat(): [] for d in days}
    for d in days:
        for b in loader.busy_blocks(data, d, personal):
            code = b.label.split(" (")[0]
            cid = code_to_id.get(code)
            out[d.isoformat()].append({
                "kind": "class" if cid else "personal", "course": cid, "title": course_label(state, cid) if cid else b.label,
                "subtitle": "Class" if cid else next((p.get("type", "Personal") for p in personal
                                                      if p["label"] == b.label), "Personal"),
                "start": f"{b.start:%H:%M}", "end": f"{b.end:%H:%M}",
                "location": b.label.split(" (", 1)[1].rstrip(")") if cid and " (" in b.label else ""})
        if show_free and d.weekday() not in prefs.days_off:
            for s in loader.free_slots(data, d, prefs, personal):
                out[d.isoformat()].append({"kind": "free", "course": None, "title": "", "subtitle": "",
                                           "start": f"{s.start:%H:%M}", "end": f"{s.end:%H:%M}"})
    _mark_exams(state, days, out)
    for s in merged_sessions(plan_week(state, days)):
        work = s["label"].startswith("Work on")
        out[s["day"]].append({"kind": "study", "course": s["course"],
                              "title": f"{'Project' if work else 'Study'} {s['code'].split()[-1]}"
                                       + (f" · {nickname(state, s['course'])}" if nickname(state, s["course"]) else ""),
                              "subtitle": s["label"].replace("Work on: ", ""), "start": s["start"], "end": s["end"], "done": s["done"],
                              "id": s["id"], "ids": s["ids"], "estimated": s["estimated"]})
    return out


def _hm(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:5])


def merged_sessions(sessions: list[dict], gap_minutes: int = 15) -> list[dict]:
    """Join study sessions of the same course that touch (or are at most `gap_minutes` apart)
    into one block, so the calendar shows "Study 463, 1:30-4:30" instead of three 1-hour boxes."""
    out: list[dict] = []
    for s in sorted(sessions, key=lambda x: (x["day"], x["start"])):
        prev = next((o for o in reversed(out) if o["day"] == s["day"] and o["course"] == s["course"]), None)
        if prev and 0 <= _hm(s["start"]) - _hm(prev["end"]) <= gap_minutes:
            prev["end"] = max(prev["end"], s["end"])
            prev["ids"].append(s["id"])
            prev["minutes"] += s["minutes"]
            what = s["label"].replace("Study: ", "")
            if what not in prev["labels"]:
                prev["labels"].append(what)
            prev["done"] = prev["done"] and s["done"]
            prev["estimated"] = prev["estimated"] and s["estimated"]
        else:
            out.append({**s, "ids": [s["id"]], "labels": [s["label"].replace("Study: ", "")]})
    for o in out:
        o["label"] = " + ".join(o["labels"])
    return out


EXAM_TYPES = {"quiz", "exam", "midterm", "final_exam", "test", "presentation"}


def _plus(hhmm: str, mins: int) -> str:
    t = datetime.combine(date.today(), loader.parse_time(hhmm)) + timedelta(minutes=mins)
    return "23:59" if t.date() != date.today() else f"{t:%H:%M}"


def _mark_exams(state: dict, days: list[date], out: dict[str, list[dict]]) -> None:
    """Show quizzes and exams in the day grid, not only as chips at the top.

    - Exam during class time (or no time given, on a class day): that class block is highlighted.
    - Exam at its own time: a new highlighted block at that time.
    - No time and no class that day: only the chip at the top of the day.
    """
    for ev in active_events(state, days[0], days[-1]):
        if ev.get("type") not in EXAM_TYPES:
            continue
        first, last = ev["_span"]
        if first != last or first.isoformat() not in out:
            continue                                   # only exams on a known day
        blocks = out[first.isoformat()]
        mine = [b for b in blocks if b["kind"] == "class" and b["course"] == ev["course"]]
        mark = {"title": ev["title"], "estimated": bool(ev.get("estimated")), "id": ev["id"]}
        t = ev.get("time")
        if t and t != "23:59":
            hit = next((b for b in mine if b["start"] <= t < b["end"]), None)
            if hit:
                hit.setdefault("exams", []).append(mark)
            else:
                end = (ev.get("details") or {}).get("end_time") or _plus(t, 60)
                blocks.append({"kind": "exam", "course": ev["course"], "title": ev["code"],
                               "subtitle": ev["title"], "start": t, "end": end, "exams": [mark]})
        elif mine and not t:
            mine[0].setdefault("exams", []).append(mark)


def week_deadlines(state: dict, days: list[date]) -> dict[str, list[dict]]:
    """Deadline chips per day. Week-precision items appear on each possible day."""
    out = {d.isoformat(): [] for d in days}
    for ev in active_events(state, days[0], days[-1]):
        s, e = ev["_span"]
        for d in days:
            if s <= d <= e:
                out[d.isoformat()].append({"id": ev["id"], "course": ev["course"], "code": ev["code"], "title": ev["title"],
                                           "exact": s == e and not ev.get("estimated"),
                                           "estimated": bool(ev.get("estimated")), "weight": ev.get("weight"),
                                           "unsure": bool(ev.get("unsure")), "first": s.isoformat(), "last": e.isoformat()})
    return out


# ---------------------------------------------------------------------------
# Dashboard numbers
# ---------------------------------------------------------------------------

def today_agenda(state: dict, now: datetime) -> dict:
    """Today as a simple timeline: classes, study, quizzes/exams and personal blocks in time order,
    each marked past / now (with progress) / next / later, plus what is due today."""
    day = now.date()
    iso, hm = day.isoformat(), f"{now:%H:%M}"
    colors = course_colors(state)
    blocks = week_blocks(state, week_days(day)).get(iso, [])
    items = []
    for b in sorted(blocks, key=lambda x: x["start"]):
        if b["kind"] == "free":
            continue
        exams = b.get("exams") or []
        kind = "exam" if exams else b["kind"]
        title = (" + ".join(x["title"] for x in exams) + f" · {b['title']}") if exams else b["title"]
        sub = ("in class" if b["kind"] == "class" else "exam") if exams else (
            "" if b["kind"] == "class" else b.get("subtitle", ""))
        status = "past" if b["end"] <= hm else "now" if b["start"] <= hm else "later"
        if b["kind"] == "study" and b.get("done"):
            status = "done"
        progress = 0.0
        if status == "now":
            progress = (_hm(hm) - _hm(b["start"])) / max(_hm(b["end"]) - _hm(b["start"]), 1)
        if b["kind"] == "class" and not exams and b.get("location"):
            sub = b["location"]
        items.append({"kind": kind, "title": title, "sub": sub, "start": b["start"], "end": b["end"],
                      "color": colors.get(b["course"]) if b.get("course") else None, "course": b.get("course"),
                      "status": status, "progress": round(progress, 3), "ids": b.get("ids", []),
                      "done": bool(b.get("done")), "estimated": bool(b.get("estimated")),
                      "starts_in": _hm(b["start"]) - _hm(hm) if status == "later" else None})
    nxt = next((i for i in items if i["status"] == "later"), None)
    if nxt:
        nxt["status"] = "next"
    on_grid = {x["id"] for b in blocks for x in (b.get("exams") or [])}
    due = [{**d, "color": colors.get(d["course"])} for d in week_deadlines(state, [day])[iso]
           if d["exact"] and d["id"] not in on_grid]      # exact dates only; exams already show in the timeline
    study = [i for i in items if i["kind"] == "study"]
    return {"day": iso, "items": items, "due": due,
            "study_done": sum(1 for i in study if i["done"]), "study_total": len(study)}


def overload(state: dict, days: list[date]) -> dict:
    """Days of this week whose study hits the daily limit, and study the scheduler could not fit at all."""
    import scheduler
    sessions = plan_week(state, days)
    unplaced = list(scheduler.last_report.get("unplaced", []))
    limit = prefs_of(state).daily_max_hours * 60
    today = today_of(state).isoformat()
    per_day: dict[str, int] = defaultdict(int)
    for x in sessions:
        per_day[x["day"]] += x["minutes"]
    full = sorted(d for d, m in per_day.items() if d >= today and m >= limit - 30)
    types = {e["id"]: e["type"] for c in state["data"]["courses"] for e in c["events"]}
    involved = {types.get(x["event_id"]) for x in sessions if x["day"] in full}
    involved |= {types.get(u["event_id"]) for u in unplaced}
    involved = {("exam" if t == "final_exam" else t) for t in involved if t}
    return {"full_days": full, "hours": {d: round(per_day[d] / 60, 1) for d in full},
            "unplaced_hours": round(sum(u["minutes"] for u in unplaced) / 60, 1),
            "unplaced": sorted({u["title"] for u in unplaced}), "types": sorted(involved)}


def start_earlier(state: dict, types: list[str], by: int = 2) -> None:
    """The one-click fix for an overloaded week: start these kinds of deadlines `by` days earlier."""
    lead = dict(pref(state, "lead_days"))
    for t in types:
        if t in lead:
            lead[t] = min(10, int(lead[t]) + by)
    state["prefs"]["lead_days"] = lead


def plan_snapshot(state: dict, days: int = 14) -> set[tuple]:
    """The study plan for the next `days` days, to compare before and after a change."""
    today = today_of(state)
    return {(s["event_id"], s["day"], s["start"]) for s in plan_week(state, [today + timedelta(days=i) for i in range(days)])}


def change_summary(state: dict, first_entry: int, before: set[tuple]) -> dict:
    """What a confirmed post changed: items added / moved / removed, study sessions moved."""
    new = state["data"].get("history", [])[first_entry:]
    count = defaultdict(int)
    for h in new:
        count[{"add": "added", "move": "moved", "cancel": "removed", "update": "updated",
               "class_change": "class changes"}.get(h["action"], "updated")] += 1
    after = plan_snapshot(state)
    first_date = None
    evs = {e["id"]: e for c in state["data"]["courses"] for e in c["events"]}
    for h in new:
        e = evs.get(h.get("event"))
        if e and e.get("date") and e.get("status") != "cancelled":
            first_date = min(first_date or e["date"], e["date"])
    return {"counts": dict(count), "sessions_moved": len(before - after), "entries": list(range(first_entry, first_entry + len(new))),
            "first_date": first_date}


def week_line(state: dict, stats: dict, now: datetime | None = None) -> dict:
    """The week in one line: study planned, how much is done, what is due, and the next deadline."""
    soon = upcoming_deadlines(state, 12)
    if now is not None:                          # skip what is already over today (a quiz at noon, at 11 PM)
        soon = [d for d in soon if not d["exact"] or datetime.fromisoformat(d["due"]) > now]
    nxt = next((d for d in soon if d["exact"] and not d.get("estimated")), soon[0] if soon else None)
    return {"study_hours": stats["study_hours"], "done": stats["completion_this_week"],
            "due": stats.get("deadlines_this_week", 0), "status": stats.get("week_status", "current"),
            "next": nxt}


def completion(sessions: list[dict], until: date) -> float | None:
    """Share of study sessions up to `until` that were marked done."""
    due = [s for s in sessions if date.fromisoformat(s["day"]) <= until]
    return None if not due else sum(s["done"] for s in due) / len(due)


def free_minutes_left(state: dict, days: list[date], now: datetime | None) -> int:
    """Free study time in these days that has not passed yet (all of it when `now` is None)."""
    data, prefs, personal = state["data"], prefs_of(state), personal_all(state)
    total = 0
    for d in days:
        if (now and d < now.date()) or d.weekday() in prefs.days_off:
            continue
        for slot in loader.free_slots(data, d, prefs, personal):
            start = slot.start
            if now and d == now.date():
                if slot.end <= now.time():
                    continue
                start = max(start, now.time().replace(second=0, microsecond=0))
            total += minutes(start, slot.end)
    return total


def week_stats(state: dict, days: list[date], now: datetime | None = None) -> dict:
    """Numbers for the week shown. With `now`, free time counts only what is still ahead,
    matching the calendar (which hides free time that has passed)."""
    data, prefs, personal, today = state["data"], prefs_of(state), personal_all(state), today_of(state)
    sessions = plan_week(state, days)
    last_days = [d - timedelta(days=7) for d in days]
    last_sessions = plan_week(state, last_days)

    in_progress = now is not None and days[0] <= now.date() <= days[-1]
    free_m = free_minutes_left(state, days, now if in_progress else None)
    if now is not None and days[-1] < now.date():
        free_m = 0                                         # a past week has no free time left
    classes_m = sum(minutes(b.start, b.end) for d in days for b in loader.class_blocks(data, d))
    personal_m = sum(minutes(b.start, b.end) for d in days for b in loader.personal_blocks(personal, d))
    study_m = sum(s["minutes"] for s in sessions)
    # planned study that still lies ahead takes up some of the free time that is left
    study_ahead_m = study_m if not in_progress else sum(
        x["minutes"] for x in sessions
        if not x["done"] and (x["day"] > now.date().isoformat()
                              or (x["day"] == now.date().isoformat() and x["end"] > f"{now:%H:%M}")))
    last_study_m = sum(s["minutes"] for s in last_sessions)

    return {
        "free_hours": round(max(free_m - study_ahead_m, 0) / 60, 1),
        "week_status": "past" if now and days[-1] < now.date() else "current" if in_progress else "future",
        "study_hours": round(study_m / 60, 1),
        "study_change": None if not last_study_m else round((study_m - last_study_m) / last_study_m * 100),
        "class_hours": round(classes_m / 60, 1),
        "personal_hours": round(personal_m / 60, 1),
        "deadlines_next_2_weeks": len(active_events(state, today, today + timedelta(days=14))),
        "deadlines_this_week": len(active_events(state, max(days[0], today) if days[-1] >= today else days[0], days[-1])),
        "completion_this_week": completion(sessions, today),
        "completion_last_week": completion(last_sessions, last_days[-1]),
        "sessions": sessions,
    }


def coverage(state: dict, ev: dict) -> dict:
    """What an event covers: the announced topics, or a prediction from the syllabus."""
    if ev.get("topics"):
        return {"topics": ev["topics"], "predicted": False, "basis": "announced"}
    if ev["type"] not in ("quiz", "exam", "final_exam"):
        return {"topics": [], "predicted": False, "basis": ""}
    course = next(c for c in state["data"]["courses"] if c["id"] == ev["course"])
    span = loader.event_span(ev)
    if not span:
        return {"topics": [], "predicted": False, "basis": ""}
    p = course_context.predict_coverage(state["data"], course, span[0], "quiz" if ev["type"] == "quiz" else "exam",
                                        exclude_id=ev["id"])
    return {"topics": p["topics"], "predicted": True, "basis": p["basis"]} if p else \
        {"topics": [], "predicted": False, "basis": ""}


def predicted_topics_for(state: dict, course_id: str, day: date, etype: str, event_id: str | None) -> dict | None:
    course = next(c for c in state["data"]["courses"] if c["id"] == course_id)
    return course_context.predict_coverage(state["data"], course, day, "quiz" if etype == "quiz" else "exam",
                                           exclude_id=event_id)


def upcoming_deadlines(state: dict, limit: int = 6, start: date | None = None) -> list[dict]:
    """Deadlines from `start` on (default today). Days left are always counted from today."""
    today = today_of(state)
    first = start or today
    colors = course_colors(state)
    out = []
    for ev in active_events(state, first, first + timedelta(days=120)):
        s, e = ev["_span"]
        if e < first:
            continue
        days_left = (s - today).days if s > today else (0 if e >= today else (e - today).days)
        when = f"{s:%b %d}" if s == e else f"{s:%b %d}–{e:%b %d}"
        cov = coverage(state, ev)
        out.append({"code": course_label(state, ev["course"]), "title": ev["title"], "when": when, "exact": s == e,
                    "due": f"{s.isoformat()}T{ev.get('time') or '23:59'}", "course": ev["course"],
                    "urgent": 0 <= days_left <= pref(state, "urgent_days"),
                    "estimated": bool(ev.get("estimated")), "covers": cov["topics"], "covers_predicted": cov["predicted"],
                    "days_left": days_left, "color": colors[ev["course"]], "weight": ev.get("weight")})
    return out[:limit]


def workload_by_week(state: dict) -> list[dict]:
    """Total grade weight due per teaching week: shows the crunch weeks."""
    data = state["data"]
    rows = []
    for w, span in data["semester"]["weeks"].items():
        start = date.fromisoformat(span["start"])
        evs = active_events(state, start, start + timedelta(days=6))
        evs = [e for e in evs if start <= e["_span"][0] <= start + timedelta(days=6)]
        rows.append({"week": int(w), "label": f"W{w}", "weight": round(sum(e.get("weight") or 0 for e in evs) * 100, 1),
                     "count": len(evs)})
    return rows


# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------

def course_cards(state: dict) -> list[dict]:
    colors = course_colors(state)
    return [{"id": c["id"], "code": c["code"], "title": c["title"], "color": colors[c["id"]],
             "events": len([e for e in c["events"] if e.get("status") != "cancelled"]),
             "meets": ", ".join(f"{'/'.join(m['days'])} {m['start']}–{m['end']}" for m in c["meetings"])}
            for c in state["data"]["courses"]]


def event_status(ev: dict) -> str:
    if ev.get("status") == "cancelled":
        return "Cancelled"
    if ev.get("estimated"):
        return "Estimated"
    if ev.get("source", {}).get("file") == "announcement":
        return "From announcement"
    return "Exact" if ev["date_precision"] == "exact" else "Needs confirmation"


def events_table(state: dict, course_id: str) -> list[dict]:
    c = next(c for c in state["data"]["courses"] if c["id"] == course_id)
    rows = []
    for e in c["events"]:
        span = loader.event_span(e)
        when = "TBA" if not span else (f"{span[0]:%b %d}" if span[0] == span[1] else f"{span[0]:%b %d}–{span[1]:%b %d}")
        cov = coverage(state, e)
        covers = ", ".join(cov["topics"])
        rows.append({"Type": TYPE_LABELS.get(e["type"], e["type"]), "Title": e["title"], "Date": when,
                     "Covers": (f"Probably: {covers}" if cov["predicted"] else covers) if covers else "",
                     "Weight": f"{e['weight'] * 100:.1f}%" if e.get("weight") else "—",
                     "Source": (e.get("source") or {}).get("text", ""), "Status": event_status(e)})
    return rows


# ---------------------------------------------------------------------------
# Announcements
# ---------------------------------------------------------------------------

def read_announcement(state: dict, text: str, course_hint: str | None = None) -> post_parser.PostReading:
    """Read a one-line message or a whole post. Returns the post with its detected items."""
    return post_parser.read_post(text, state["data"], today_of(state), course_hint)


def next_class(state: dict, course_id: str) -> date | None:
    course = next(c for c in state["data"]["courses"] if c["id"] == course_id)
    return course_context.next_meeting(state["data"], course, today_of(state))


def course_topics(state: dict, course_id: str) -> list[str]:
    course = next(c for c in state["data"]["courses"] if c["id"] == course_id)
    return course_context.schedule_topics(course)


def quick_item(state: dict, course_id: str, etype: str, when: date, topics: list[str],
               note: str = "") -> post_parser.PostReading:
    """Build a change from the quick-add form (no text to parse) and link it like any announcement."""
    today = today_of(state)
    label = TYPE_LABELS.get(etype, etype)
    text = f"Heard in class: {course_code(state, course_id)} {label.lower()} on {when:%a %b %d}" + (f". {note}" if note else "")
    item = post_parser._build(state["data"], course_id, etype, None, when, None, None, list(topics), {},
                              [text], today, today, None)
    item.result.text = text
    return post_parser.PostReading(text=text, course=course_id, course_reason="chosen by you",
                                   mode="quick", items=[item])


def refresh_estimates(state: dict, course_id: str | None = None) -> int:
    return estimates.refresh(state["data"], today_of(state), course_id)


def link_candidates(state: dict, r: ParseResult) -> list[dict]:
    """Events the student could mean when the parser couldn't pick one."""
    if not r.course or not r.event_type:
        return []
    c = next(c for c in state["data"]["courses"] if c["id"] == r.course)
    out = []
    for e in c["events"]:
        if e["type"] == r.event_type and e.get("status") != "cancelled":
            span = loader.event_span(e)
            out.append({"id": e["id"], "label": f"{e['title']} ({span[0]:%b %d})" if span else f"{e['title']} (TBA)"})
    return out


def choose_event(state: dict, r: ParseResult, event_id: str) -> ParseResult:
    """Student answered 'which one?': link it and clear that question."""
    r.matched_event = event_id
    r.questions = [q for q in r.questions if not q.startswith("I couldn't find")]
    ev = next(e for c in state["data"]["courses"] for e in c["events"] if e["id"] == event_id)
    span = loader.event_span(ev)
    if r.intent == "move" and span:
        r.old_date = span[0].isoformat()
    r.confidence = max(r.confidence, 0.8)
    return r


def item_ready(item: post_parser.DetectedItem) -> bool:
    return item.kind == "class_change" or can_apply(item.result)


def apply_item(state: dict, item: post_parser.DetectedItem, text: str = "") -> str:
    """Apply one detected item; rebuild estimated quizzes when a quiz was confirmed."""
    if item.kind == "class_change":
        return apply_class_change(state["data"], item.change, text)
    summary = apply_change(state["data"], item.result, unsure_below=pref(state, "unsure_below"))
    if item.result.event_type in ("quiz", "exam", "final_exam"):
        refresh_estimates(state, item.result.course)
    return summary


def apply_announcement(state: dict, r: ParseResult) -> str:
    return apply_item(state, post_parser.DetectedItem("assessment", result=r))


def undo(state: dict) -> str | None:
    return undo_last(state["data"])


def history(state: dict) -> list[dict]:
    """Newest first. Each entry gets its position (for undo), whether it can be undone alone,
    and whether the reading was unsure."""
    entries = state["data"].get("history", [])
    out = []
    for i, h in enumerate(entries):
        e = {k: v for k, v in h.items() if k != "snapshot"}
        e["index"] = i
        e["blocked"] = undo_blocker(state["data"], i)
        e["unsure"] = h.get("confidence") is not None and h["confidence"] < pref(state, "unsure_below")
        out.append(e)
    return list(reversed(out))


def undo_one(state: dict, index: int) -> str | None:
    """Undo one change from the history (not only the last); estimated quizzes are rebuilt."""
    entry = state["data"].get("history", [])[index]
    course = (entry.get("snapshot") or {}).get("course")
    msg = undo_entry(state["data"], index)
    if msg and course:
        refresh_estimates(state, course)
    return msg


def looks_right(state: dict, event_id: str) -> bool:
    return mark_checked(state["data"], event_id)


def result_dict(r: ParseResult) -> dict:
    return asdict(r)


__all__ = [n for n in dir() if not n.startswith("_")] + ["can_apply"]


# ---------------------------------------------------------------------------
# Word tagging (rules + HMM) and labeling
# ---------------------------------------------------------------------------

_MODEL: dict = {}


def tagger(retrain: bool = False) -> hmm_tagger.HMMTagger:
    """The HMM trained on all labeled sentences (cached; retrain after new labels)."""
    if retrain or "hmm" not in _MODEL:
        _MODEL["hmm"] = hmm_tagger.train_on_all()          # labeled announcements + syllabus sentences
    return _MODEL["hmm"]


def tag_text(state: dict, text: str) -> dict:
    """Tags from the rules, the HMM, and the combination, plus HMM confidence per word."""
    words, rule_tags = tagging.rule_tag(text, state["data"])
    model = tagger()
    hmm_tags = model.tag(words)
    post = model.posteriors(words)
    return {"words": words, "rules": rule_tags, "hmm": hmm_tags,
            "combined": hmm_tagger.combine(rule_tags, hmm_tags, post),
            "confidence": [round(p[t], 2) for p, t in zip(post, hmm_tags)]}


def hmm_topic_suggestions(state: dict, text: str, known: list[str], min_conf: float = 0.5) -> list[str]:
    """Topic phrases the HMM sees but the rules didn't turn into topics: offered, never applied silently."""
    t = tag_text(state, text)
    out = []
    for s, e, tag in tagging.spans(t["hmm"]):
        phrase = " ".join(t["words"][s:e])
        if (tag == "TOPIC" and all(x == "O" for x in t["rules"][s:e]) and min(t["confidence"][s:e]) >= min_conf
                and not any(phrase.lower() in k.lower() for k in known)):
            out.append(phrase)
    return out


def labeled_rows() -> list[dict]:
    return hmm_tagger.load_rows()


def save_label(text: str, words: list[str], tags: list[str], group: str, who: str) -> int:
    """Append one labeled sentence to the dataset; returns the new size."""
    rows = labeled_rows()
    row = {"id": f"{group}#{sum(r['group'] == group for r in rows) + 1}", "group": group, "text": text,
           "tokens": words, "tags": tags, "labeled_by": who}
    with open(hmm_tagger.DATA_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tagger(retrain=True)
    return len(rows) + 1


LABEL_GOAL = 200


def unlabeled_sentences() -> list[tuple[str, str]]:
    """Sentences nobody has labeled yet: (source, sentence). Real posts first (samples/ and
    samples/heldout/, newest files first), then the typed and spoken test messages."""
    import post_parser
    from pathlib import Path
    base = Path(__file__).parent
    done = {r["text"].strip() for r in labeled_rows()}
    out, seen = [], set()

    def add(src: str, sent: str) -> None:
        sent = sent.strip()
        if len(sent) > 3 and sent not in done and sent not in seen:
            seen.add(sent)
            out.append((src, sent))

    files = sorted(list((base / "samples").glob("*.txt")) + list((base / "samples" / "heldout").glob("*.txt")),
                   key=lambda f: f.stat().st_mtime, reverse=True)
    for f in files:
        _, _, title, body = post_parser.read_header(f.read_text(encoding="utf-8"), 2026)
        for sent in post_parser.sentences(([title] if title else []) + body):
            add(f.stem, sent)
    tests = json.loads((base / "announcement_tests.json").read_text(encoding="utf-8"))["tests"]
    for t in tests:
        if "text" in t:
            add(t["id"], t["text"])
    return out


def save_all_o(text: str, words: list[str], group: str, who: str) -> int:
    """'Nothing to tag': a policy or greeting sentence, every word O."""
    return save_label(text, words, ["O"] * len(words), group, who)


def evaluate_taggers(state: dict) -> dict:
    return hmm_tagger.cross_validate(state["data"])


# ---------------------------------------------------------------------------
# Change preview: what the plan looks like if the student confirms
# ---------------------------------------------------------------------------

def _dd(d: date) -> str:
    """Wed Oct 14 (no zero padding, works on Windows too)."""
    return f"{d:%a %b} {d.day}"


def _md(d: date) -> str:
    return f"{d:%b} {d.day}"


def _fmt_minutes(m: int) -> str:
    h, r = divmod(m, 60)
    return f"{h} h {r} min" if h and r else f"{h} h" if h else f"{r} min"


def _fmt_time(t: str) -> str:
    return clock.t(t)


def _deadlines_by_id(state: dict, days: list[date]) -> dict[str, dict]:
    out = {}
    for ev in active_events(state, days[0], days[-1]):
        s, e = ev["_span"]
        out[ev["id"]] = {"id": ev["id"], "day": max(s, days[0]).isoformat(), "course": ev["course"],
                         "code": ev["code"], "title": ev["title"], "estimated": bool(ev.get("estimated")),
                         "exact": s == e}
    return out


def _sessions_by_event(state: dict, days: list[date]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for s in plan_week(state, days):
        out.setdefault(s["event_id"], []).append(s)
    return out


def preview_items(state: dict, items: list) -> dict:
    """Apply the chosen items to a COPY of the state and compare the plan before and after.
    Returns the week to draw (the one the change lands in) and a plain-language list of changes."""
    import copy
    trial = copy.deepcopy(state)
    focus, weeks = None, set()
    for it in items:
        apply_item(trial, it)
        if it.kind == "class_change":
            d = date.fromisoformat(it.change["date"])
        else:
            r = it.result
            d = date.fromisoformat(r.date) if r.date else None
            if r.old_date:
                weeks.add(week_days(date.fromisoformat(r.old_date))[0])
            if r.matched_event:
                ev = next((e for c in state["data"]["courses"] for e in c["events"] if e["id"] == r.matched_event), None)
                span = loader.event_span(ev) if ev else None
                if span:
                    weeks.add(week_days(span[0])[0])
                    d = d or span[0]
        if d:
            focus = focus or d
            weeks.add(week_days(d)[0])
    focus = focus or today_of(state)
    weeks.add(week_days(focus)[0])

    names = {e["id"]: e for c in state["data"]["courses"] for e in c["events"]}
    after_names = {e["id"]: e for c in trial["data"]["courses"] for e in c["events"]}
    changes, est_moved = [], 0
    columns: dict[str, list[dict]] = {}
    for monday in sorted(weeks):
        days = week_days(monday)
        before_d, after_d = _deadlines_by_id(state, days), _deadlines_by_id(trial, days)
        before_s, after_s = _sessions_by_event(state, days), _sessions_by_event(trial, days)
        shown = monday == week_days(focus)[0]
        col = {d.isoformat(): [] for d in days}

        for eid in sorted(set(before_d) | set(after_d)):
            b, a = before_d.get(eid), after_d.get(eid)
            label = f'{(a or b)["title"]} · {(a or b)["code"].split()[-1]}'
            if b and a and b["day"] == a["day"] and b["estimated"] == a["estimated"]:
                col[a["day"]].append({"kind": "deadline", "state": "same", "label": label, "course": a["course"],
                                      "estimated": a["estimated"]})
                continue
            if b:
                note = f"to {date.fromisoformat(a['day']):%a}" if a and a["day"] != b["day"] else ""
                if b["day"] != (a or {}).get("day"):
                    col[b["day"]].append({"kind": "deadline", "state": "gone", "label": label, "course": b["course"],
                                          "note": note, "estimated": b["estimated"]})
            if a:
                col[a["day"]].append({"kind": "deadline", "state": "new", "label": label, "course": a["course"],
                                      "estimated": a["estimated"]})

        for eid in sorted(set(before_s) | set(after_s)):
            bs, as_ = before_s.get(eid, []), after_s.get(eid, [])
            key = lambda s: (s["day"], s["start"], s["end"])
            bkeys, akeys = {key(s) for s in bs}, {key(s) for s in as_}
            ev = after_names.get(eid) or names.get(eid, {})
            short = (as_ or bs)[0]["code"].split()[-1]
            for s in bs:
                col[s["day"]].append({"kind": "study", "state": "same" if key(s) in akeys else "gone",
                                      "label": f"Study {short}", "time": _fmt_time(s["start"]), "course": s["course"]})
            for s in as_:
                if key(s) not in bkeys:
                    col[s["day"]].append({"kind": "study", "state": "new", "label": f"Study {short}",
                                          "time": _fmt_time(s["start"]), "course": s["course"],
                                          "note": _fmt_minutes(s["minutes"])})
            if bkeys == akeys:
                continue
            what = f'{(as_ or bs)[0]["code"]} {ev.get("title", "")}'.strip()
            bm, am = sum(s["minutes"] for s in bs), sum(s["minutes"] for s in as_)
            if not as_:
                changes.append({"kind": "study", "text": f"Study session for {what} is removed this week"})
            elif not bs:
                first = as_[0]
                changes.append({"kind": "study", "text": f"New study session for {what}: "
                                f"{date.fromisoformat(first['day']):%a} {_fmt_time(first['start'])}, {_fmt_minutes(am)}"})
            elif bm != am:
                changes.append({"kind": "study", "text": f"Study time for {what} goes from {_fmt_minutes(bm)} to {_fmt_minutes(am)}"})
            else:
                first = as_[0]
                changes.append({"kind": "study", "text": f"Study session for {what} moves to "
                                f"{date.fromisoformat(first['day']):%a} {_fmt_time(first['start'])}"})
        if shown:
            columns = col

    before_ev = {e["id"]: e for c in state["data"]["courses"] for e in c["events"]}
    after_ev = {e["id"]: e for c in trial["data"]["courses"] for e in c["events"]}

    def first_day(ev: dict | None) -> date | None:
        span = loader.event_span(ev) if ev and ev.get("status") != "cancelled" else None
        return span[0] if span else None

    for eid in sorted(set(before_ev) | set(after_ev)):
        b, a = before_ev.get(eid), after_ev.get(eid)
        bd, ad = first_day(b), first_day(a)
        ev = a or b
        what = f'{course_code(state, ev["course"])} {ev["title"]}'
        if bd == ad and bool((b or {}).get("estimated")) == bool((a or {}).get("estimated")):
            continue
        if (b or {}).get("estimated") and (a is None or a.get("estimated")):
            est_moved += 1                                     # an estimate re-dated (or dropped) by the change
        elif bd and not ad:
            changes.append({"kind": "deadline", "text": f"{what} is cancelled"})
        elif ad and not bd:
            changes.append({"kind": "deadline", "text": f"{what} is added on {_dd(ad)}"})
        elif bd != ad:
            changes.append({"kind": "deadline", "text": f"{what} moves from {_dd(bd)} to {_dd(ad)}"})
        else:
            changes.append({"kind": "deadline", "text": f"{what} is confirmed for {_dd(ad)}"})
    changes.sort(key=lambda c: c["kind"] != "deadline")

    for it in items:
        if it.kind == "class_change":
            changes.append({"kind": "class", "text": it.summary(state["data"])})
            continue
        r = it.result
        old = names.get(r.matched_event, {}).get("topics", []) if r.matched_event else []
        new_topics = [t for t in r.topics if t not in old]
        if new_topics:
            changes.append({"kind": "topics", "text": f"{len(new_topics)} topic{'s' if len(new_topics) != 1 else ''} "
                            f"added: " + " · ".join(t for t in new_topics[:3])
                            + (" …" if len(new_topics) > 3 else "")})
        if r.time and r.matched_event and names.get(r.matched_event, {}).get("time") != r.time:
            changes.append({"kind": "deadline", "text": f"Time set to {_fmt_time(r.time)}"})
    if est_moved:
        changes.append({"kind": "estimate", "text": f"{est_moved} estimated quiz date{'s' if est_moved != 1 else ''} "
                        "shift to follow the confirmed one"})

    days = week_days(focus)
    keep = [d for d in days if d.weekday() < 5 or columns.get(d.isoformat())]
    order = {"deadline": 0, "study": 1}
    return {"days": [{"date": d.isoformat(), "items": sorted(columns.get(d.isoformat(), []),
                                                             key=lambda x: order[x["kind"]])} for d in keep],
            "range": f"{keep[0]:%b} {keep[0].day} – {keep[-1]:%b} {keep[-1].day}",
            "week": next((w for w, s in state["data"]["semester"]["weeks"].items() if s["start"] == days[0].isoformat()), None),
            "changes": changes}


# ---------------------------------------------------------------------------
# One deadline in detail: where it came from, what changed, what it covers
# ---------------------------------------------------------------------------

def event_details(state: dict, event_id: str) -> dict | None:
    ev = next((e for c in state["data"]["courses"] for e in c["events"] if e["id"] == event_id), None)
    if not ev:
        return None
    span = loader.event_span(ev)
    when = "Date not announced"
    if span:
        when = f"{_dd(span[0])}" if span[0] == span[1] else f"Sometime {_md(span[0])}–{_md(span[1])}"
    if ev.get("time"):
        when += f", {_fmt_time(ev['time'])}"
    det = ev.get("details") or {}
    facts = [f'{det["questions"]} questions' if det.get("questions") else "",
             f'{det["duration_min"]} minutes' if det.get("duration_min") else "",
             "in person" if det.get("in_person") else ""]
    facts = [f for f in facts if f]

    first = ev.get("first_source") or ev.get("source") or {}
    timeline = []
    if ev.get("estimated") or first.get("file") == "estimate":
        timeline.append({"kind": "estimate", "label": "Estimated", "text": first.get("text", "")})
    elif first.get("file") not in (None, "announcement"):
        timeline.append({"kind": "syllabus", "label": "From the syllabus", "text": first.get("text", "")[:160]})
    confidence = None
    for h in state["data"].get("history", []):
        if h.get("event") == event_id:
            try:
                on = datetime.fromisoformat(h["on"]).strftime("%b %d")
            except (KeyError, ValueError):
                on = ""
            timeline.append({"kind": "change", "label": on, "text": h.get("summary", "")})
            confidence = h.get("confidence", confidence)

    status = ("Estimated, not announced yet" if ev.get("estimated") else
              "Cancelled" if ev.get("status") == "cancelled" else
              "Confirmed by an announcement" if (ev.get("source") or {}).get("file") == "announcement" else
              "From the syllabus" if ev.get("date_precision") == "exact" else "Week known, day not announced")
    cov = coverage(state, ev)
    quote = (ev.get("source") or {}).get("text", "") if (ev.get("source") or {}).get("file") == "announcement" else ""
    return {"id": ev["id"], "title": ev["title"], "code": course_code(state, ev["course"]), "course": ev["course"],
            "unsure": bool(ev.get("unsure")), "when": when, "facts": facts, "status": status, "estimated": bool(ev.get("estimated")),
            "timeline": timeline, "covers": cov["topics"], "covers_predicted": cov["predicted"],
            "quote": quote[:300], "confidence": confidence,
            "weight": round(ev["weight"] * 100, 1) if ev.get("weight") else None}


def week_event_options(state: dict, days: list[date]) -> list[dict]:
    """Deadlines in the week shown, for the details picker."""
    out = []
    for ev in active_events(state, days[0], days[-1]):
        s = ev["_span"][0]
        out.append({"id": ev["id"], "label": f'{ev["code"]} {ev["title"]} · {_dd(max(s, days[0]))}'
                    + (" (estimated)" if ev.get("estimated") else "")})
    return out


# ---------------------------------------------------------------------------
# Semester heatmap (Analytics)
# ---------------------------------------------------------------------------

HEAT_METRICS = {"weight": "Grade weight", "count": "Deadlines", "study": "Study hours"}


def semester_heatmap(state: dict, metric: str = "weight") -> dict:
    """Weeks x courses. weight = % of that course's grade due; count = number of deadlines;
    study = planned study hours. Also the week totals and the weeks worth planning for."""
    data, today = state["data"], today_of(state)
    colors = course_colors(state)
    weeks = [(int(w), date.fromisoformat(s["start"])) for w, s in data["semester"]["weeks"].items()]
    weeks.sort()
    courses = data["courses"]
    cells = {c["id"]: [] for c in courses}
    totals, weight_totals, contents = [], [], []
    current = next((w for w, start in weeks if start <= today <= start + timedelta(days=6)), None)
    for w, start in weeks:
        days = week_days(start)
        evs = [e for e in active_events(state, days[0], days[-1]) if days[0] <= e["_span"][0] <= days[-1]]
        study = {}
        if metric == "study":
            for s in plan_week(state, days):
                study[s["course"]] = study.get(s["course"], 0) + s["minutes"] / 60
        week_total, wt = 0.0, 0.0
        for c in courses:
            mine = [e for e in evs if e["course"] == c["id"]]
            weight = round(sum(e.get("weight") or 0 for e in mine) * 100, 1)
            value = {"weight": weight, "count": len(mine), "study": round(study.get(c["id"], 0), 1)}[metric]
            cells[c["id"]].append({"value": value, "count": len(mine), "weight": weight,
                                   "titles": [e["title"] + (" (estimated)" if e.get("estimated") else "") for e in mine]})
            week_total += value
            wt += weight
        totals.append(round(week_total, 1))
        weight_totals.append(round(wt, 1))
        contents.append([(e["code"], e["title"], e.get("weight") or 0) for e in sorted(evs, key=lambda e: -(e.get("weight") or 0))])

    def describe(i: int) -> str:
        heavy = [f"{code.split()[-1]} {title}" for code, title, wgt in contents[i] if wgt]
        return ", ".join(heavy[:2]) + (f" and {len(heavy) - 2} more" if len(heavy) > 2 else "")

    labels = [(w, start) for w, start in weeks]
    order = sorted(range(len(weeks)), key=lambda i: -weight_totals[i])
    picks = []
    if weight_totals and weight_totals[order[0]] > 0:
        i = order[0]
        picks.append({"kind": "heaviest", "label": "Heaviest week",
                      "title": ("Finals" if i == len(weeks) - 1 else f"Week {weeks[i][0]}") + f", {weeks[i][1]:%b} {weeks[i][1].day}",
                      "text": f"{weight_totals[i]:g}% of your grades: {describe(i)}"})
        rest = [j for j in order[1:] if weight_totals[j] > 0 and (current is None or weeks[j][0] >= current)]
        upcoming = [j for j in range(len(weeks)) if (current is None or weeks[j][0] >= current)
                    and weight_totals[j] >= 20 and j != i]
        if upcoming:
            j = upcoming[0]
            picks.append({"kind": "next", "label": "This week is heavy" if weeks[j][0] == current else "Next heavy week",
                          "title": f"Week {weeks[j][0]}, {weeks[j][1]:%b} {weeks[j][1].day}",
                          "text": f"{weight_totals[j]:g}%: {describe(j)}"})
        later = [j for j in rest if j != i and (not upcoming or j != upcoming[0])]
        if later:
            j = later[0]
            picks.append({"kind": "ahead", "label": "Plan ahead for", "title": f"Week {weeks[j][0]}, {weeks[j][1]:%b} {weeks[j][1].day}",
                          "text": f"{weight_totals[j]:g}% due: {describe(j)}"})
    return {"metric": metric, "weeks": [{"number": w, "start": s.isoformat(), "label": f"{s:%b} {s.day}"} for w, s in labels],
            "current": current, "courses": [{"id": c["id"], "code": c["code"], "color": colors[c["id"]],
                                             "cells": cells[c["id"]]} for c in courses],
            "totals": totals, "crunch": 40 if metric == "weight" else None, "picks": picks}


# ---------------------------------------------------------------------------
# "What to do now"
# ---------------------------------------------------------------------------

def _clock(t: time) -> str:
    return clock.t(t)


def now_card(state: dict, now: datetime) -> dict:
    """The next step: are you free right now, until when, and what to study in that time."""
    today = now.date()
    data, prefs, personal = state["data"], prefs_of(state), personal_all(state)
    sessions = [s for s in plan_week(state, week_days(today)) + plan_week(state, week_days(today + timedelta(days=7)))
                if not s["done"] and (s["day"] > today.isoformat()
                                      or (s["day"] == today.isoformat() and s["end"] > f"{now:%H:%M}"))]
    sessions.sort(key=lambda s: (s["day"], s["start"]))
    t = now.time().replace(second=0, microsecond=0)
    free_now = None if today.weekday() in prefs.days_off else next(
        (sl for sl in loader.free_slots(data, today, prefs, personal) if sl.start <= t < sl.end), None)
    busy_now = next((b for b in loader.busy_blocks(data, today, personal) if b.start <= t < b.end), None)
    nxt = sessions[0] if sessions else None
    pick = nxt
    out = {"state": "free" if free_now else "busy" if busy_now else "off", "session": None, "covers": [],
           "headline": "", "sub": ""}
    if free_now:
        mins = minutes(t, free_now.end)
        out["headline"] = f"You're free until {_clock(free_now.end)}"
        out["sub"] = f"{_fmt_minutes(mins)} of free time"
        # anything planned later can be done now, earliest deadline first
        if sessions:
            evs = {e["id"]: e for c in data["courses"] for e in c["events"]}
            pick = min(sessions, key=lambda s: (loader.event_span(evs[s["event_id"]])[0]
                                                if s["event_id"] in evs and loader.event_span(evs[s["event_id"]]) else date.max,
                                                s["day"], s["start"]))
    elif busy_now:
        out["headline"] = f"{busy_now.label.split(' (')[0]} until {_clock(busy_now.end)}"
        out["sub"] = "Your next study time is below."
    elif today.weekday() in prefs.days_off:
        out["headline"] = "Day off: no studying planned today"
        out["sub"] = ""
    elif t < prefs.day_start or t >= prefs.day_end:
        out["headline"] = f"Outside your study hours ({_clock(prefs.day_start)}–{_clock(prefs.day_end)})"
        out["sub"] = ""
    else:
        out["headline"] = "Nothing scheduled right now"
        out["sub"] = ""
    if pick:
        ev = next((e for c in data["courses"] for e in c["events"] if e["id"] == pick["event_id"]), None)
        span = loader.event_span(ev) if ev else None
        cov = coverage(state, ev) if ev else {"topics": [], "predicted": False}
        d = date.fromisoformat(pick["day"])
        when = "now" if free_now else ("today" if d == today else "tomorrow" if d == today + timedelta(days=1)
                                         else f"{d:%A}") + f" at {_fmt_time(pick['start'])}"
        out["session"] = {**pick, "title": f"Study for {pick['code']} {ev['title'] if ev else ''}".strip(),
                          "when": when, "length": _fmt_minutes(pick["minutes"]),
                          "due": _dd(span[0]) if span else "", "estimated": bool(ev and ev.get("estimated"))}
        out["covers"] = cov["topics"][:4]
        out["covers_predicted"] = cov["predicted"]
    if not sessions:
        out["sub"] = (out["sub"] + " " if out["sub"] else "") + "No study sessions are planned in the next two weeks."
    return out


# ---------------------------------------------------------------------------
# Study timer
# ---------------------------------------------------------------------------

def start_timer(state: dict, session: dict, now: datetime) -> None:
    state["timer"] = {"session": session["id"], "label": session.get("title") or session.get("label", "Study"),
                      "course": session["course"], "minutes": session["minutes"], "started": now.isoformat(timespec="seconds")}


def timer_status(state: dict, now: datetime) -> dict | None:
    t = state.get("timer")
    if not t:
        return None
    elapsed = max(int((now - datetime.fromisoformat(t["started"])).total_seconds()), 0)
    goal = t["minutes"] * 60
    return {**t, "elapsed": elapsed, "goal": goal, "left": max(goal - elapsed, 0), "over": elapsed >= goal,
            "share": min(elapsed / goal, 1) if goal else 1}


def stop_timer(state: dict, now: datetime, finished: bool) -> str:
    """finished=True: the session counts as done and the real minutes are logged."""
    st_ = timer_status(state, now)
    state.pop("timer", None)
    if not st_:
        return ""
    mins = round(st_["elapsed"] / 60)
    if finished:
        done = set(state.get("done_sessions", []))
        done.add(st_["session"])
        state["done_sessions"] = sorted(done)
        state.setdefault("study_log", []).append({"session": st_["session"], "course": st_["course"], "minutes": mins,
                                                  "ended": now.isoformat(timespec="minutes")})
        return f"Nice work: {mins} min logged, session marked done."
    return "Timer stopped. The session is still open."


# ---------------------------------------------------------------------------
# Calendar export (.ics for Google / Apple / Outlook calendars)
# ---------------------------------------------------------------------------

def _ics_text(t: str) -> str:
    return t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> str:
    """iCalendar lines are at most 75 octets; longer ones continue on the next line after a space."""
    out, b = [], line.encode("utf-8")
    while len(b) > 74:
        cut = 74
        while (b[cut] & 0xC0) == 0x80:          # don't split a UTF-8 character
            cut -= 1
        out.append(b[:cut].decode("utf-8"))
        b = b[cut:]
    out.append(b.decode("utf-8"))
    return "\r\n ".join(out)


def export_ics(state: dict, start: date | None = None, end: date | None = None, study: bool = True) -> str:
    """Deadlines (with a reminder the day before) and planned study sessions (15 minutes before).
    Times are 'floating' local times, so they land at the same clock time in the student's calendar."""
    data = state["data"]
    first = start or today_of(state)
    last = end or date.fromisoformat(data["semester"]["finals"]["end"])
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Syllentra//CMPSC 441//EN", "CALSCALE:GREGORIAN",
             "X-WR-CALNAME:Syllentra"]

    def event(uid, summary, desc, dtstart, dtend, alarm, all_day=False):
        fmt = "VALUE=DATE:%Y%m%d" if all_day else "%Y%m%dT%H%M%S"
        lines.extend(["BEGIN:VEVENT", f"UID:{uid}@syllaplan", f"DTSTAMP:{stamp}",
                      f"DTSTART;{dtstart.strftime(fmt)}" if all_day else f"DTSTART:{dtstart.strftime(fmt)}",
                      f"DTEND;{dtend.strftime(fmt)}" if all_day else f"DTEND:{dtend.strftime(fmt)}",
                      _fold("SUMMARY:" + _ics_text(summary)), _fold("DESCRIPTION:" + _ics_text(desc)),
                      "BEGIN:VALARM", "ACTION:DISPLAY", _fold("DESCRIPTION:" + _ics_text(summary)),
                      f"TRIGGER:{alarm}", "END:VALARM", "END:VEVENT"])

    timed_alarm, day_alarm = {"1d": ("-P1D", "-PT15H"), "2d": ("-P2D", "-P1DT15H"),
                              "same": ("-PT2H", "PT8H")}[pref(state, "reminder")]
    for ev in active_events(state, first, last):
        s, e = ev["_span"]
        cov = coverage(state, ev)
        desc = []
        if ev.get("estimated"):
            desc.append("Estimated from the syllabus, not announced yet.")
        if s != e:
            desc.append(f"Sometime between {_md(s)} and {_md(e)}; the exact day is not announced.")
        if cov["topics"]:
            desc.append(("Probably covers: " if cov["predicted"] else "Covers: ") + "; ".join(cov["topics"]))
        if ev.get("weight"):
            desc.append(f"{ev['weight'] * 100:g}% of the grade.")
        title = f"{ev['code']} {ev['title']}" + (" (estimated)" if ev.get("estimated") else "")
        if ev.get("time") and s == e:
            t0 = datetime.combine(s, loader.parse_time(ev["time"]))
            end_t = (ev.get("details") or {}).get("end_time")
            t1 = datetime.combine(s, loader.parse_time(end_t)) if end_t else t0 + timedelta(hours=1)
            event(ev["id"], title, "\n".join(desc), t0, t1, timed_alarm)
        else:
            event(ev["id"], title, "\n".join(desc), s, (e if s != e else s) + timedelta(days=1), day_alarm, all_day=True)

    if study:
        monday = week_days(first)[0]
        while monday <= last:
            for x in plan_week(state, week_days(monday)):
                d = date.fromisoformat(x["day"])
                if first <= d <= last and not x["done"]:
                    t0 = datetime.combine(d, loader.parse_time(x["start"]))
                    t1 = datetime.combine(d, loader.parse_time(x["end"]))
                    event(x["id"].replace("@", "-at-"), f"Study {x['code']}: {x['label'].replace('Study: ', '')}",
                          "Planned by Syllentra.", t0, t1, "-PT15M")
            monday += timedelta(days=7)
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


# ---------------------------------------------------------------------------
# Settings helpers
# ---------------------------------------------------------------------------

def week_window(state: dict, days: list[date]) -> list[dict]:
    """For the settings preview: each weekday's busy blocks and free study time inside the study window."""
    data, prefs, personal = state["data"], prefs_of(state), personal_all(state)
    code_to_id = {c["code"]: c["id"] for c in data["courses"]}
    colors = course_colors(state)
    out = []
    for d in days:
        busy = []
        for b in loader.busy_blocks(data, d, personal):
            cid = code_to_id.get(b.label.split(" (")[0])
            busy.append({"start": f"{b.start:%H:%M}", "end": f"{b.end:%H:%M}", "label": b.label.split(" (")[0],
                         "color": colors.get(cid) if cid else None})
        free = [{"start": f"{x.start:%H:%M}", "end": f"{x.end:%H:%M}"} for x in loader.free_slots(data, d, prefs, personal)]
        off = d.weekday() in prefs.days_off
        out.append({"day": d.isoformat(), "busy": busy, "free": [] if off else free, "off": off,
                    "free_minutes": 0 if off else sum(minutes(x.start, x.end) for x in loader.free_slots(data, d, prefs, personal))})
    return out


def backup_json(state: dict) -> str:
    """Everything you entered, as one file (to move to another computer)."""
    return json.dumps(state, indent=1, ensure_ascii=False)


def restore_backup(state: dict, raw: bytes) -> dict:
    """Check a backup file and return the state inside it (raises ValueError if it isn't one)."""
    try:
        new = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError("That file isn't a Syllentra backup (not JSON).") from e
    need = {"version", "data", "prefs", "personal", "familiarity", "done_sessions", "profile"}
    if not isinstance(new, dict) or not need <= set(new):
        raise ValueError("That file isn't a Syllentra backup (parts are missing).")
    if new.get("version") != state.get("version"):
        raise ValueError("That backup is from an older version of Syllentra and can't be restored.")
    return new


# ---------------------------------------------------------------------------
# Courses page
# ---------------------------------------------------------------------------

def _status(ev: dict, today: date) -> str:
    span = loader.event_span(ev)
    if ev.get("status") == "cancelled":
        return "cancelled"
    if span and span[1] < today:
        return "past"
    if ev.get("estimated"):
        return "estimated"
    if not span:
        return "tba"
    if span[0] != span[1] or ev.get("date_precision") != "exact":
        return "week"
    return "confirmed"


STATUS_LABELS = {"confirmed": "Date set", "estimated": "Estimated", "week": "Week known", "tba": "Date TBA",
                 "past": "Done", "cancelled": "Cancelled"}


def course_overview(state: dict) -> list[dict]:
    """One card per course: next deadline, grade weights, how many dates are set or still guesses, familiarity."""
    today, colors = today_of(state), course_colors(state)
    mult = familiarity_multipliers(state)
    out = []
    for c in state["data"]["courses"]:
        counts = {k: 0 for k in STATUS_LABELS}
        upcoming = []
        for e in c["events"]:
            if not tracked(state, e["type"]):
                continue
            stt = _status(e, today)
            counts[stt] += 1
            span = loader.event_span(e)
            if stt not in ("past", "cancelled") and span:
                upcoming.append((span, e))
        upcoming.sort(key=lambda x: x[0][0])
        nxt = None
        if upcoming:
            (d, end), e = upcoming[0]
            nxt = {"title": e["title"], "when": _dd(d) if d == end else f"{_md(d)}–{_md(end)}",
                   "days": max((d - today).days, 0), "estimated": bool(e.get("estimated")),
                   "urgent": max((d - today).days, 0) <= pref(state, "urgent_days")}
        grading = [{"label": g["label"], "weight": round(g["weight"] * 100, 1)} for g in c["grading"]]
        out.append({"id": c["id"], "code": c["code"], "title": c["title"], "color": colors[c["id"]],
                    "instructor": c.get("instructor") or "",
                    "meets": "; ".join(f"{'/'.join(m['days'])} {_fmt_time(m['start'])}–{_fmt_time(m['end'])}" for m in c["meetings"]),
                    "next": nxt, "grading": grading, "counts": counts,
                    "familiarity": state["familiarity"].get(c["id"], 0.0), "multiplier": mult.get(c["id"], 1.0)})
    return out


def course_timeline(state: dict, course_id: str) -> list[dict]:
    """Every tracked item of one course in date order, with its status and what it covers."""
    today = today_of(state)
    c = next(c for c in state["data"]["courses"] if c["id"] == course_id)
    rows = []
    for e in c["events"]:
        if not tracked(state, e["type"]):
            continue
        span = loader.event_span(e)
        if span:
            when = _dd(span[0]) if span[0] == span[1] else f"{_md(span[0])}–{_md(span[1])}"
        else:
            when = f"Week {e['week']}" if e.get("week") else "Date TBA"
        cov = coverage(state, e)
        rows.append({"id": e["id"], "title": e["title"], "type": TYPE_LABELS.get(e["type"], e["type"]), "when": when,
                     "sort": span[0].isoformat() if span else "9999", "status": _status(e, today),
                     "weight": round(e["weight"] * 100, 1) if e.get("weight") else None,
                     "covers": cov["topics"], "predicted": cov["predicted"], "unsure": bool(e.get("unsure")),
                     "is_today": bool(span and span[0] <= today <= span[1])})
    rows.sort(key=lambda r: r["sort"])
    return rows


def set_familiarity(state: dict, course_id: str, value: float) -> bool:
    if state["familiarity"].get(course_id) == value:
        return False
    state["familiarity"][course_id] = value
    return True


# ---------------------------------------------------------------------------
# My schedule
# ---------------------------------------------------------------------------

SCHEDULE_PRESETS = {
    "Work shift": {"label": "Work shift", "days": ["TH"], "start": "18:00", "end": "22:00", "type": "Work"},
    "Gym": {"label": "Gym", "days": ["MO", "WE", "FR"], "start": "07:00", "end": "08:00", "type": "Sport"},
    "Commute": {"label": "Commute", "days": ["MO", "TU", "WE", "TH", "FR"], "start": "07:15", "end": "07:45", "type": "Commute"},
    "Club meeting": {"label": "Club meeting", "days": ["WE"], "start": "19:00", "end": "20:00", "type": "Personal"},
}


def schedule_week(state: dict) -> list[dict]:
    """Mon-Sun of a normal teaching week: classes (from syllabi) and your commitments, for the schedule grid."""
    data, colors = state["data"], course_colors(state)
    code_to_id = {c["code"]: c["id"] for c in data["courses"]}
    weeks = data["semester"]["weeks"]
    today = today_of(state)
    monday = week_days(today)[0]
    if not any(w["start"] == monday.isoformat() for w in weeks.values()):
        monday = date.fromisoformat(weeks["2"]["start"])            # outside the term: show a normal week
    out = []
    for d in week_days(monday):
        classes = [{"start": f"{b.start:%H:%M}", "end": f"{b.end:%H:%M}", "label": b.label.split(" (")[0],
                    "color": colors.get(code_to_id.get(b.label.split(" (")[0]))} for b in loader.class_blocks(data, d)]
        mine = []
        for i, p in enumerate(state["personal"]):
            if d.weekday() in (loader.DAY_CODES[x] for x in p["days"]):
                mine.append({"index": i, "start": p["start"], "end": p["end"], "label": p["label"], "type": p.get("type", "Personal")})
        out.append({"day": d.isoformat(), "classes": classes, "mine": mine})
    return out


def schedule_conflicts(state: dict, item: dict) -> list[str]:
    """Classes that overlap a commitment (on any of its days)."""
    out = []
    names = {"MO": "Mon", "TU": "Tue", "WE": "Wed", "TH": "Thu", "FR": "Fri", "SA": "Sat", "SU": "Sun"}
    for c in state["data"]["courses"]:
        for m in c["meetings"]:
            days = [d for d in item["days"] if d in m["days"]]
            if days and item["start"] < m["end"] and m["start"] < item["end"]:
                out.append(f"{c['code']} on {', '.join(names[d] for d in days)} ({_fmt_time(m['start'])}–{_fmt_time(m['end'])})")
    return out


# ---------------------------------------------------------------------------
# Getting started
# ---------------------------------------------------------------------------

def onboarding(state: dict) -> dict:
    seen = state.get("onboarding", {})
    steps = [
        {"key": "courses", "label": "Upload your syllabi", "page": "Courses", "done": bool(state["data"]["courses"]),
         "hint": "Your courses, classes and deadlines come from them"},
        {"key": "schedule", "label": "Add your schedule", "page": "My schedule", "done": bool(seen.get("My schedule")),
         "hint": "Work, practice, commute: study is planned around them"},
        {"key": "hours", "label": "Set your study hours", "page": "Settings", "done": bool(seen.get("Settings")),
         "hint": "When study sessions may go"},
        {"key": "post", "label": "Paste an announcement", "page": "Add change",
         "done": bool(state["data"].get("history")), "hint": "Try a quiz post from Canvas"},
    ]
    return {"steps": steps, "done": sum(s["done"] for s in steps), "hidden": bool(seen.get("hidden"))}


def mark_seen(state: dict, page: str) -> bool:
    ob = state.setdefault("onboarding", {})
    if ob.get(page):
        return False
    ob[page] = True
    return True
