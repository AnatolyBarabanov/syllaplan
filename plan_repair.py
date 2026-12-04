"""
Smart Plan Repair: when study sessions are missed or something comes up, propose a new plan.

The student says what happened:
  * sessions they missed earlier today,
  * a one-off commitment ("work 2-6 PM on Thursday"),
  * or an upcoming session they can't do.

That becomes a changed CSP (the missed or blocked time is no longer free) and Ergi's
scheduler solves it three ways:
  least    min-conflicts repair: start from the current plan, move only what must move
  balanced backtracking with MRV/LCV/forward checking + branch and bound (lowest soft cost)
  fastest  greedy: each block in the earliest free slot (deadline order)

The student compares them (what moves where, what can't fit, the plan cost), picks one,
and confirms. The chosen plan is pinned until anything else changes (a new post, new
settings), then the normal scheduler takes over again. Undo puts everything back.
"""

from __future__ import annotations

import dataclasses
from datetime import date, datetime, time, timedelta

import loader
import scheduler
import services as S
from interfaces import StudySession

STRATEGIES = {
    "least": ("Least disruption", "Moves only the sessions that must move.", "Min-conflicts repair"),
    "balanced": ("Balanced workload", "Re-plans everything for the lowest cost: even days, no cramming.",
                 "Backtracking + MRV/LCV + forward checking"),
    "fastest": ("Finish soonest", "Puts each missing session in the earliest free time.", "Greedy, first free slot"),
}
SOLVE_TIME = 1.0


# ---------------------------------------------------------------------------
# Pinned plan (the repaired plan stays until something else changes)
# ---------------------------------------------------------------------------

def fingerprint(state: dict) -> str:
    data = S.tracked_data(state)
    return repr(([c["events"] for c in data["courses"]], [c.get("meetings") for c in data["courses"]],
                 data.get("class_exceptions"), S.personal_all(state), repr(S.prefs_of(state)),
                 sorted(S.familiarity_multipliers(state).items())))


def _to_dict(s: StudySession) -> dict:
    return {"day": s.day.isoformat(), "start": f"{s.start:%H:%M}", "end": f"{s.end:%H:%M}",
            "course": s.course, "event_id": s.event_id, "label": s.label}


def _from_dict(d: dict) -> StudySession:
    return StudySession(date.fromisoformat(d["day"]), loader.parse_time(d["start"]), loader.parse_time(d["end"]),
                        d["course"], d["event_id"], d["label"])


def pinned(state: dict, days: list[date]) -> list[StudySession] | None:
    """The repaired plan for these days, or None when the normal scheduler should plan them."""
    pin = state.get("plan_pin")
    if not pin:
        return None
    first, last = date.fromisoformat(pin["from"]), date.fromisoformat(pin["to"])
    if days[-1] < first or days[0] > last or days[-1] > last:
        return None
    if pin["fp"] != fingerprint(state):
        state["plan_pin"] = None          # something else changed: back to normal planning
        return None
    wanted = set(days)
    return [_from_dict(d) for d in pin["sessions"] if date.fromisoformat(d["day"]) in wanted]


# ---------------------------------------------------------------------------
# What the plan looks like now
# ---------------------------------------------------------------------------

def horizon(today: date) -> list[date]:
    """Today through the end of next week: the part of the plan a repair may change."""
    end = S.week_days(today)[-1] + timedelta(days=7)
    return [today + timedelta(days=i) for i in range((end - today).days + 1)]


def current_plan(state: dict, today: date) -> list[dict]:
    """The sessions the student sees now, from today to the end of next week."""
    days = horizon(today)
    this, nxt = [d for d in days if d <= S.week_days(today)[-1]], [d for d in days if d > S.week_days(today)[-1]]
    return [s for part in (this, nxt) if part for s in S.plan_week(state, S.week_days(part[0]))
            if date.fromisoformat(s["day"]) >= today]


def missed(state: dict, now: datetime) -> list[dict]:
    """Today's study sessions that already ended and weren't ticked done."""
    today, hm = now.date().isoformat(), f"{now:%H:%M}"
    return [s for s in current_plan(state, now.date()) if s["day"] == today and s["end"] <= hm and not s["done"]]


def upcoming(state: dict, now: datetime, days: int = 7) -> list[dict]:
    """Sessions that haven't started yet (to skip one)."""
    until = (now.date() + timedelta(days=days)).isoformat()
    key = f"{now.date().isoformat()}T{now:%H:%M}"
    return [s for s in current_plan(state, now.date())
            if f"{s['day']}T{s['start']}" >= key and s["day"] <= until and not s["done"]]


# ---------------------------------------------------------------------------
# Building and solving the changed problem
# ---------------------------------------------------------------------------

def _without(p: scheduler.Problem, drop: set[int]) -> scheduler.Problem:
    """The same problem minus some blocks (study that is already done)."""
    keep = [v for v in p.vars if v.idx not in drop]
    remap = {v.idx: k for k, v in enumerate(keep)}
    vars_ = [dataclasses.replace(v, idx=remap[v.idx]) for v in keep]
    same = {remap[i]: [remap[j] for j in js if j in remap] for i, js in p.same_event.items() if i in remap}
    near = {remap[i]: {remap[j] for j in js if j in remap} for i, js in p.neighbors.items() if i in remap}
    return dataclasses.replace(p, vars=vars_, same_event=same, neighbors=near)


def _hhmm(t: time) -> str:
    return f"{t:%H:%M}"


def propose(state: dict, now: datetime, came_up: dict | None = None, skip: list[str] | None = None) -> dict:
    """Three repaired plans for the change the student described.

    came_up: a one-off commitment {"date", "start", "end", "label"}.
    skip:    ids of upcoming sessions the student can't do (their time becomes busy).
    Missed sessions from earlier today are always moved (the time before `now` is gone)."""
    today = now.date()
    prefs, fam, data = S.prefs_of(state), S.familiarity_multipliers(state), S.tracked_data(state)
    days = horizon(today)
    before = current_plan(state, today)
    done = [s for s in before if s["done"]]
    todo = [s for s in before if not s["done"]]
    skip = set(skip or [])

    blocks = list(S.personal_all(state))
    if came_up:
        blocks.append(came_up)
    t_now = now.time().replace(second=0, microsecond=0)
    if t_now > prefs.day_start:                   # the rest of today only
        blocks.append({"date": today.isoformat(), "start": _hhmm(prefs.day_start),
                       "end": _hhmm(min(t_now, time(23, 59))), "label": "Earlier today"})
    for s in before:
        if s["id"] in skip or (s["done"] and s["day"] > today.isoformat()):
            blocks.append({"date": s["day"], "start": s["start"], "end": s["end"], "label": "Skipped"})

    p = scheduler.build_problem(data, today, days[-1], prefs, blocks, fam)
    # Study that is already done needs no new time: drop one block per done session.
    drop: set[int] = set()
    for s in done:
        cands = [v for v in p.vars if v.event_id == s["event_id"] and v.idx not in drop]
        if cands:
            same = [v for v in cands if v.minutes == s["minutes"]]
            drop.add(min(same or cands, key=lambda v: v.part).idx)
    p = _without(p, drop)

    old = [_from_dict(s) for s in todo if s["id"] not in skip]
    results = {
        "least": scheduler.repair_problem(p, old, time_limit=SOLVE_TIME),
        "balanced": scheduler.solve(p, "heuristic"),
        "fastest": scheduler.solve(p, "greedy"),
    }
    out = {"made": now.isoformat(), "came_up": came_up, "skip": sorted(skip), "from": today.isoformat(),
           "to": days[-1].isoformat(), "done": [{k: s[k] for k in ("day", "start", "end", "course", "event_id", "label")}
                                                for s in done], "options": {}}
    old_keys = {(s["event_id"], s["day"], s["start"], s["end"]) for s in todo}
    for key, res in results.items():
        new = res.sessions()
        new_keys = {(s.event_id, s.day.isoformat(), f"{s.start:%H:%M}", f"{s.end:%H:%M}") for s in new}
        gone = sorted([s for s in todo if (s["event_id"], s["day"], s["start"], s["end"]) not in new_keys],
                      key=lambda s: (s["day"], s["start"]))
        added = sorted([_to_dict(s) for s in new if (s.event_id, s.day.isoformat(), f"{s.start:%H:%M}",
                                                     f"{s.end:%H:%M}") not in old_keys],
                       key=lambda s: (s["day"], s["start"]))
        g_by, a_by = {}, {}
        for x in gone:
            g_by[x["event_id"]] = g_by.get(x["event_id"], 0) + 1
        for x in added:
            a_by[x["event_id"]] = a_by.get(x["event_id"], 0) + 1
        moved = sum(min(n, a_by.get(e, 0)) for e, n in g_by.items())
        dropped = sum(max(0, n - a_by.get(e, 0)) for e, n in g_by.items())    # study you already did
        n_new = sum(max(0, n - g_by.get(e, 0)) for e, n in a_by.items())
        unplaced = [{"title": v.title, "course": v.course, "minutes": v.minutes} for v in res.unplaced]
        problems = scheduler.check(new, data, prefs, blocks)
        out["options"][key] = {
            "sessions": [_to_dict(s) for s in new],
            "gone": [{k: s[k] for k in ("day", "start", "end", "code", "label", "event_id", "minutes")} for s in gone],
            "added": added,
            "kept": len(new) - len(added), "moved": moved, "dropped": dropped, "new": n_new,
            "unplaced": unplaced,
            "unplaced_hours": round(sum(u["minutes"] for u in unplaced) / 60, 1),
            "cost": round(scheduler.soft_cost(p, res.vals), 1),
            "ms": round(res.ms),
            "problems": problems,
            "last_day": max((s["day"] for s in added), default=None),
        }
    # The best choice to suggest: nothing unplaced first, then fewest moves, then cost.
    out["suggest"] = min(out["options"], key=lambda k: (out["options"][k]["unplaced_hours"],
                                                         out["options"][k]["moved"], out["options"][k]["cost"]))
    return out


# ---------------------------------------------------------------------------
# Applying and undoing
# ---------------------------------------------------------------------------

def apply(state: dict, proposal: dict, key: str) -> None:
    state["repair_undo"] = {"plan_pin": state.get("plan_pin"), "one_off": list(state.get("one_off", []))}
    if proposal.get("came_up"):
        state.setdefault("one_off", []).append(proposal["came_up"])
    opt = proposal["options"][key]
    state["plan_pin"] = {"from": proposal["from"], "to": proposal["to"], "strategy": key,
                         "sessions": proposal["done"] + opt["sessions"], "fp": fingerprint(state),
                         "made": proposal["made"], "moved": opt["moved"]}


def undo(state: dict) -> bool:
    u = state.pop("repair_undo", None)
    if u is None:
        return False
    state["plan_pin"], state["one_off"] = u["plan_pin"], u["one_off"]
    return True


def reset(state: dict) -> None:
    """Back to the normal scheduler (one-off commitments stay)."""
    state["plan_pin"] = None


def active(state: dict) -> dict | None:
    pin = state.get("plan_pin")
    return pin if pin and pin["fp"] == fingerprint(state) else None
