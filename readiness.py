"""
Course readiness: how well you're keeping up with each course's next deadlines.

This is a readiness score for planning, not a grade prediction. For every quiz, exam,
presentation or deliverable in the next two weeks it combines three things the app
already knows, and says each one in words:

  pace       60%  1 - how far behind you are: the share of the study window that has passed
                  minus the share of the study you've done (window = "how early to start" in
                  Settings, e.g. 5 days for an exam). Ahead or on time = 100%.
  fits       25%  how much of the remaining study the scheduler could place before the deadline
  date       15%  confirmed date = 100%, a week or range = 60%, an estimate = 30%

A course's score is the average over its deadlines, weighted by study time needed.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import clock
import loader
import scheduler
import services as S

W_PACE, W_FIT, W_DATE = 0.60, 0.25, 0.15
LOOK_AHEAD = 14


def _status(score: int) -> str:
    return "On track" if score >= 80 else "Needs attention" if score >= 60 else "At risk"


def _done_minutes(state: dict, event_id: str) -> int:
    lens = state.get("done_len", {})
    default = int(S.pref(state, "block_minutes"))
    return sum(lens.get(i, default) for i in state["done_sessions"] if i.split("@")[0] == event_id)


def _h(m: float) -> str:
    return f"{m / 60:.1f}".rstrip("0").rstrip(".") + " h"


def course_readiness(state: dict, now: datetime) -> dict:
    today = now.date()
    data, prefs, fam = S.tracked_data(state), S.prefs_of(state), S.familiarity_multipliers(state)
    plan = [s for d0 in (today, today + timedelta(days=7)) for s in S.plan_week(state, S.week_days(d0))
            if s["day"] >= today.isoformat()]
    planned = {}
    first_session = {}
    for s in sorted(plan, key=lambda s: (s["day"], s["start"])):
        if not s["done"]:
            planned[s["event_id"]] = planned.get(s["event_id"], 0) + s["minutes"]
            first_session.setdefault(s["event_id"], s)

    per_course: dict[str, list[dict]] = {}
    for ev in loader.events_between(data, today + timedelta(days=1), today + timedelta(days=LOOK_AHEAD)):
        if ev.get("status") == "cancelled" or ev["_span"][0] <= today:
            continue                              # a range that already started can't get new study before it
        span = ev["_span"]
        lead = scheduler._lead_days(prefs, ev["type"])
        need = scheduler.minutes_needed(ev, fam)
        if scheduler.kind_of(ev["type"]) == "study":
            need = max(need, prefs.min_session or 0)
        done = min(_done_minutes(state, ev["id"]), need)
        left = need - done
        opens = span[0] - timedelta(days=lead)
        expected = min(1.0, max(0.0, (today - opens).days / lead))
        done_frac = done / need if need else 1.0
        behind = max(0.0, expected - done_frac)
        pace = 1.0 - behind
        fits_min = min(left, planned.get(ev["id"], 0))
        fit = 1.0 if left <= 0 else fits_min / left
        if ev.get("estimated"):
            cert, cert_txt = 0.3, "Date is an estimate (no exact date yet)"
        elif span[0] != span[1]:
            cert, cert_txt = 0.6, f"Date is a range ({span[0]:%b %d}–{span[1]:%b %d})"
        else:
            cert, cert_txt = 1.0, f"Date confirmed: {span[0]:%a %b %d}"
        score = round(100 * (W_PACE * pace + W_FIT * fit + W_DATE * cert))

        why = [f"Done {_h(done)} of {_h(need)}"
               + (f"; {expected:.0%} of the {lead}-day study window has passed"
                  + (f", so you're {behind:.0%} behind" if behind else ", so you're on pace") if expected else
                  f"; studying starts {opens:%a %b %d}"),
               "All remaining study fits before the deadline" if fit >= 1 else
               f"Only {_h(fits_min)} of the {_h(left)} left fits before {span[0]:%a %b %d}",
               cert_txt]
        todo = []
        nxt = first_session.get(ev["id"])
        if pace < 0.8 and nxt:
            todo.append(f"Do the next session ({date.fromisoformat(nxt['day']):%a} {clock.t(nxt['start'])}), or start it now from Today")
        if pace < 0.8 and done == 0:
            todo.append("Tick sessions you already did, so they count")
        if fit < 1:
            todo.append("Use Plan repair or What-if (start earlier, study more per day) to make room")
        if cert < 1:
            todo.append("When the professor posts the date, paste it in Add change")
        per_course.setdefault(ev["course"], []).append({
            "event_id": ev["id"], "title": ev["title"], "type": ev["type"], "due": span[0].isoformat(),
            "score": score, "need": need, "done": done, "pace": round(pace, 2), "fit": round(fit, 2), "cert": cert,
            "why": why, "todo": todo})

    courses = []
    for c in data["courses"]:
        evs = sorted(per_course.get(c["id"], []), key=lambda e: e["due"])
        if evs:
            total = sum(e["need"] for e in evs) or 1
            score = round(sum(e["score"] * e["need"] for e in evs) / total)
            courses.append({"course": c["id"], "label": S.course_label(state, c["id"]), "score": score,
                            "status": _status(score), "events": evs, "next": evs[0]})
        else:
            courses.append({"course": c["id"], "label": S.course_label(state, c["id"]), "score": None,
                            "status": "Nothing due", "events": [], "next": None})
    scored = [c for c in courses if c["score"] is not None]
    low = [c for c in scored if c["score"] < 80]
    head = ("On track" if not low else f"{len(low)} course{'s' if len(low) > 1 else ''} need{'s' if len(low) == 1 else ''} attention")
    return {"courses": courses, "headline": head, "low": [c["label"] for c in low]}
