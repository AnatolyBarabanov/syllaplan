"""
What-if simulator: try a change to your week without changing your plan.

The scenario is applied to COPIES of the courses, settings and commitments, then the
same CSP scheduler (backtracking + MRV/LCV + forward checking, branch and bound) plans
today through the end of next week, once as things are and once with the change. The
two plans are compared: how much study fits, what can't fit before its deadline, how
heavy the busiest day gets, and how many sessions land on the night before a deadline.

Scenarios: extra work hours on chosen days, whole days off, a different daily study
limit, starting every deadline earlier, and a quiz or exam moving to another day.
Nothing is saved.
"""

from __future__ import annotations

import copy
import dataclasses
from datetime import date, datetime, time, timedelta

import loader
import scheduler
import services as S


def horizon(today: date) -> tuple[date, date]:
    return today, S.week_days(today)[-1] + timedelta(days=7)


def movable_events(state: dict, today: date) -> list[dict]:
    """Quizzes, exams and deliverables in the next two weeks (for "what if it moves?")."""
    first, last = horizon(today)
    out = []
    for c in S.tracked_data(state)["courses"]:
        for e in c["events"]:
            span = loader.event_span(e)
            if span and e.get("status") != "cancelled" and first < span[0] <= last + timedelta(days=7):
                out.append({"id": e["id"], "course": c["id"], "title": e["title"], "type": e["type"], "date": span[0].isoformat()})
    return sorted(out, key=lambda e: e["date"])


def _work_blocks(hours: float, days: list[date], prefs: loader.Preferences) -> list[dict]:
    """Spread extra work hours over the chosen days, from 9 AM (or the study day start)."""
    if hours <= 0 or not days:
        return []
    per = hours * 60 / len(days)
    start = max(9 * 60, prefs.day_start.hour * 60 + prefs.day_start.minute)
    end_cap = prefs.day_end.hour * 60 + prefs.day_end.minute
    out = []
    for d in days:
        e = min(end_cap, start + int(round(per / 15) * 15))
        out.append({"date": d.isoformat(), "start": f"{start // 60:02d}:{start % 60:02d}",
                    "end": f"{e // 60:02d}:{e % 60:02d}", "label": "Extra work (what-if)"})
    return out


def _plan(data: dict, prefs: loader.Preferences, personal: list[dict], fam: dict, today: date) -> dict:
    first, last = horizon(today)
    p = scheduler.build_problem(data, first, last, prefs, personal, fam)
    res = scheduler.solve(p, "heuristic")
    per_day = {first + timedelta(days=i): 0 for i in range((last - first).days + 1)}
    nights = 0
    for i, (d, s, e) in res.vals.items():
        day = date.fromordinal(d)
        if day in per_day:
            per_day[day] += e - s
        if p.vars[i].deadline.toordinal() - d == 1:
            nights += 1
    need = sum(v.minutes for v in p.vars)
    unplaced = sorted(({"title": v.title, "course": v.course, "minutes": v.minutes, "deadline": v.deadline.isoformat()}
                       for v in res.unplaced), key=lambda u: u["deadline"])
    # capacity: free time on each day, capped by the daily limit
    cap = 0
    days_off = set(prefs.days_off or ())
    for d in per_day:
        if d.weekday() in days_off:
            continue
        free = sum((datetime.combine(d, sl.end) - datetime.combine(d, sl.start)).seconds // 60
                   for sl in loader.free_slots(data, d, prefs, personal))
        cap += min(free, scheduler.daily_max_minutes(prefs))
    busiest = max(per_day, key=per_day.get) if per_day else None
    return {"need_h": round(need / 60, 1), "placed_h": round((need - sum(u["minutes"] for u in unplaced)) / 60, 1),
            "unplaced": unplaced, "unplaced_h": round(sum(u["minutes"] for u in unplaced) / 60, 1),
            "per_day": {d.isoformat(): round(m / 60, 2) for d, m in per_day.items()},
            "busiest": busiest.isoformat() if busiest else None, "busiest_h": round(per_day[busiest] / 60, 1) if busiest else 0,
            "nights": nights, "capacity_h": round(cap / 60, 1), "cost": round(scheduler.soft_cost(p, res.vals), 1),
            "load": round(need / cap * 100) if cap else None, "ms": round(res.ms)}


def run(state: dict, now: datetime, extra_hours: float = 0, work_days: list[date] | None = None,
        days_off: list[date] | None = None, daily_max: float | None = None, earlier: int = 0,
        move: tuple[str, date] | None = None) -> dict:
    today = now.date()
    data = S.tracked_data(state)
    prefs = S.prefs_of(state)
    fam = S.familiarity_multipliers(state)
    personal = S.personal_all(state)
    t_now = now.time().replace(second=0, microsecond=0)
    if t_now > prefs.day_start:                       # the part of today that's already gone
        personal = personal + [{"date": today.isoformat(), "start": f"{prefs.day_start:%H:%M}",
                                "end": f"{min(t_now, time(23, 59)):%H:%M}", "label": "Earlier today"}]
    before = _plan(data, prefs, personal, fam, today)

    data2 = copy.deepcopy(data)
    prefs2 = prefs
    if daily_max:
        prefs2 = dataclasses.replace(prefs2, daily_max_hours=daily_max)
    if earlier:
        prefs2 = dataclasses.replace(prefs2, lead_days={t: scheduler._lead_days(prefs, t) + earlier
                                                        for t in scheduler.DEFAULT_LEAD})
    personal2 = personal + _work_blocks(extra_hours, work_days or [], prefs2)
    for d in days_off or []:
        personal2.append({"date": d.isoformat(), "start": f"{prefs2.day_start:%H:%M}", "end": f"{prefs2.day_end:%H:%M}",
                          "label": "Day off (what-if)"})
    moved = None
    if move:
        for c in data2["courses"]:
            for e in c["events"]:
                if e["id"] == move[0]:
                    moved = {"title": e["title"], "course": c["id"], "from": e.get("date"), "to": move[1].isoformat()}
                    e.update(date=move[1].isoformat(), window=None, date_precision="exact")
    after = _plan(data2, prefs2, personal2, fam, today)
    return {"before": before, "after": after, "moved": moved, "verdict": verdict(before, after)}


def verdict(before: dict, after: dict) -> dict:
    out = _verdict(before, after)
    if before["load"] is not None and after["load"] is not None and before["load"] != after["load"]:
        out["text"] += f" Your next two weeks go from {before['load']}% to {after['load']}% full."
    return out


def _verdict(before: dict, after: dict) -> dict:
    if after["unplaced_h"] > before["unplaced_h"]:
        return {"level": "bad", "text": f"{after['unplaced_h'] - before['unplaced_h']:g} h of study would no longer fit before its deadline."}
    if after["busiest_h"] > before["busiest_h"] + 1 or after["nights"] > before["nights"]:
        return {"level": "warn", "text": "Everything still fits, but some days get heavier or study moves to the night before."}
    if after["unplaced_h"] < before["unplaced_h"]:
        return {"level": "good", "text": f"{before['unplaced_h'] - after['unplaced_h']:g} h more study fits than now."}
    return {"level": "good", "text": "Everything still fits with room to spare."}
