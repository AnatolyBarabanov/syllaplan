"""
Syllentra - evaluation of the study scheduler (Ergi).

Runs every method on the same test weeks and change scenarios and prints the
results tables used in the report.

    python evaluate_scheduler.py            # all tables
    python evaluate_scheduler.py --quick    # shorter search budgets
    python evaluate_scheduler.py --strategies   # only Table 3 (Plan repair strategies)

Test weeks: a plan starts on the Monday before the test week (or earlier for
project weeks) and covers every deadline due by the Sunday of the test week.
Each week is run with the sample schedule (one Thursday work shift) and with a
heavier work schedule (less free time).

Metrics
  broken    hard rules broken (scheduler.check); must be 0
  placed    hours placed / hours needed
  days/item average number of different days used per deadline
  night     share of the placed minutes that falls on the day before the deadline
  sd h/day  daily balance: standard deviation of study hours per usable day (lower = more even)
  cost      soft-goal cost (lower is better; unplaced hours count 1000 each)
  ms        runtime
  moved     (change scenarios) sessions of the old plan that moved or vanished
"""

from __future__ import annotations

import argparse
import copy
from datetime import date, datetime, timedelta

import announcement_parser
import changes
import estimates
import loader
import other_courses
import scheduler as S

METHODS = ["cram", "greedy", "backtracking", "heuristic", "minconflicts"]

LIGHT = [{"days": ["TH"], "start": "18:00", "end": "22:00", "label": "Work shift"}]
HEAVY = [{"days": ["MO", "TU", "WE", "TH", "FR"], "start": "16:00", "end": "22:00", "label": "Work shift"},
         {"days": ["SA", "SU"], "start": "09:00", "end": "19:00", "label": "Weekend job"}]
EVENING = [{"days": ["MO", "TU", "WE", "TH", "FR", "SA", "SU"], "start": "14:00", "end": "22:00",
            "label": "Evening job"}]


def base_data() -> dict:
    """The course data as the app has it: syllabus events plus estimated quizzes."""
    data = loader.load()
    estimates.refresh(data, date(2026, 10, 1))
    return data


def week(data: dict, n: int) -> tuple[date, date]:
    days = loader.week_dates(data, n)
    return days[0], days[-1]


def scenarios(data: dict) -> list[dict]:
    mine = other_courses.data_for(["CMPSC412", "CMPSC413", "CMPSC457"])
    out = []

    def add(name, d, first, last, lead_days=7, prefs=None, schedules=(("", LIGHT), (" + heavy work", HEAVY))):
        for label, personal in schedules:
            out.append({"name": name + label, "data": d, "start": first - timedelta(days=lead_days),
                        "due_by": last, "personal": personal, "prefs": prefs or loader.Preferences()})

    add("Week 4 (normal)", data, *week(data, 4))
    add("Week 7 (crunch: 4 deadlines)", data, *week(data, 7))
    add("Week 12 (normal)", data, *week(data, 12))
    add("Thanksgiving -> week 14", data, date(2026, 11, 30), date(2026, 12, 6), lead_days=7)
    add("Week 15 (projects + presentations)", data, *week(data, 15), lead_days=14)
    add("Ergi's 412/413/457 (projects)", mine, date(2026, 11, 30), date(2026, 12, 13), lead_days=21)
    # Tight weeks: an evening job every day and a low daily maximum. Here first-fit
    # choices can paint the plan into a corner.
    for n, hours in ((4, 1.5), (15, 3), (15, 4)):
        tight = loader.Preferences()
        tight.daily_max_hours = hours
        add(f"Tight: week {n}, max {hours:g} h/day", data, *week(data, n), prefs=tight,
            lead_days=14 if n == 15 else 7, schedules=((" + evening job", EVENING),))
    return out


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

def metrics(r: S.Result, sc: dict) -> dict:
    p = r.problem
    sessions = r.sessions()
    broken = S.check(sessions, sc["data"], sc["prefs"], sc["personal"])
    needed = sum(v.minutes for v in p.vars)
    placed = sum(p.vars[i].minutes for i in r.vals)
    days_per_item, night = [], 0
    for ev_id in p.events:
        idx = [v.idx for v in p.vars if v.event_id == ev_id and v.idx in r.vals]
        if idx:
            days_per_item.append(len({r.vals[i][0] for i in idx}))
        for i in idx:
            if p.vars[i].deadline.toordinal() - r.vals[i][0] == 1:
                night += p.vars[i].minutes
    return {"broken": len(broken), "placed": placed / needed if needed else 1.0,
            "needed_h": needed / 60, "days": sum(days_per_item) / len(days_per_item) if days_per_item else 0,
            "night": night / placed if placed else 0.0, "balance": daily_balance(r), "cost": S.soft_cost(p, r.vals), "ms": r.ms,
            "complete": r.complete_search}


def daily_balance(r: S.Result) -> float:
    """Standard deviation of study hours per day over the days the plan could use
    (days with no study count as 0). Lower = the load is spread more evenly."""
    usable = sorted({v[0] for var in r.problem.vars for v in var.domain})
    if not usable:
        return 0.0
    hours = {d: 0.0 for d in usable}
    for d, s, e in r.vals.values():
        hours[d] += (e - s) / 60
    mean = sum(hours.values()) / len(hours)
    return (sum((h - mean) ** 2 for h in hours.values()) / len(hours)) ** 0.5


def moved(old: list, new: list) -> int:
    """Old sessions (of deadlines that still exist) not found unchanged in the new plan."""
    keep = {(s.event_id, s.day, s.start, s.end) for s in new}
    alive = {s.event_id for s in new}
    return sum(1 for s in old if s.event_id in alive and (s.event_id, s.day, s.start, s.end) not in keep)


# ---------------------------------------------------------------------------
# Change scenarios (repair)
# ---------------------------------------------------------------------------

def _event(data, ev_id):
    return changes.find_event(data, ev_id)


def change_441_quiz3_moved(data):
    """Real post (samples/441_quiz3_next_class.txt): Quiz-3 on Oct 6 is moved to the next class, Oct 8."""
    _event(data, "CMPSC441-quiz-3")["date"] = "2026-10-08"
    return "441 Quiz-3 moved Oct 6 -> Oct 8 (real post)"


def change_quiz_two_days_earlier(data):
    _event(data, "CMPSC460-midterm").update({"date": "2026-10-04", "window": None, "date_precision": "exact"})
    return "460 midterm moved 2 days earlier (Oct 6 -> Oct 4)"


def change_463_quiz4_confirmed(data):
    """Real post (samples/463_quiz4.txt) read by the announcement parser and applied."""
    text = open("samples/463_quiz4.txt", encoding="utf-8").read()
    r = announcement_parser.parse(text, data, date(2026, 10, 8), course_hint="CMPSC463")
    changes.apply_change(data, r)
    return "463 Quiz 4 confirmed for Oct 14 (real post, parsed)"


def change_quiz_next_class(data):
    course = changes.find_course(data, "CMPSC441")
    course["events"].append({"id": "CMPSC441-added-1", "course": "CMPSC441", "type": "quiz", "title": "Pop quiz",
                             "date": "2026-10-01", "time": None, "date_precision": "exact", "window": None,
                             "weight": 0.025, "topics": []})
    return "441 quiz announced for next class (Oct 1)"


def change_class_cancelled(data):
    data.setdefault("class_exceptions", []).append(
        {"course": "CMPSC463", "date": "2026-10-02", "kind": "no_class", "note": "cancelled"})
    return "463 class on Oct 2 cancelled"


def change_new_shift(personal):
    return personal + [{"days": ["WE"], "start": "12:00", "end": "20:00", "label": "Extra shift"}]


def repair_table(data: dict, budget: float) -> list[dict]:
    start, due_by = date(2026, 9, 28), date(2026, 10, 18)     # weeks 6-8 around the crunch
    prefs = loader.Preferences()
    rows = []
    old_p = S.build_problem(data, start, due_by, prefs, LIGHT, {}, due_by=due_by)
    old = S.solve_minconflicts(old_p, time_limit=budget).sessions()
    cases = [change_441_quiz3_moved, change_quiz_two_days_earlier, change_463_quiz4_confirmed,
             change_quiz_next_class, change_class_cancelled, "shift"]
    for case in cases:
        new_data, personal = copy.deepcopy(data), LIGHT
        if case == "shift":
            personal, name = change_new_shift(LIGHT), "Extra Wednesday work shift 12:00-20:00"
        else:
            name = case(new_data)
        p = S.build_problem(new_data, start, due_by, prefs, personal, {}, due_by=due_by)
        sc = {"data": new_data, "prefs": prefs, "personal": personal}
        stale = S.check(old, new_data, prefs, personal)
        for label, result in (("re-plan", S.solve_minconflicts(p, time_limit=budget)),
                              ("repair", S.repair_problem(p, old))):
            m = metrics(result, sc)
            rows.append({"change": name, "method": label, "old_broken": len(stale),
                         "moved": moved(old, result.sessions()), "of": len(old), **m})
    return rows


# ---------------------------------------------------------------------------
# Printing
# ---------------------------------------------------------------------------

def print_plans(rows: list[dict]) -> None:
    head = f"{'Test week':<56}{'method':<14}{'broken':>7}{'placed':>8}{'days/item':>10}{'night':>7}{'sd h/day':>9}{'cost':>8}{'ms':>8}"
    print(head)
    print("-" * len(head))
    last = None
    for r in rows:
        name = r["name"] if r["name"] != last else ""
        if r["name"] != last and last is not None:
            print()
        last = r["name"]
        flag = "" if r["complete"] else "*"
        print(f"{name:<56}{r['method']:<14}{r['broken']:>7}{r['placed']:>8.0%}{r['days']:>10.2f}"
              f"{r['night']:>7.0%}{r['balance']:>9.2f}{r['cost']:>8.0f}{r['ms']:>7.0f}{flag}")
    print("\n* search stopped at its node or time limit and kept the best plan found. For heuristic and"
          "\n  minconflicts this is expected: branch and bound keeps improving the plan until the budget ends.")


def print_repairs(rows: list[dict]) -> None:
    head = f"{'Change':<52}{'method':<10}{'old plan broken':>16}{'moved':>10}{'broken':>8}{'placed':>8}{'cost':>8}{'ms':>8}"
    print(head)
    print("-" * len(head))
    for r in rows:
        name = r["change"] if r["method"] == "re-plan" else ""
        print(f"{name:<52}{r['method']:<10}{r['old_broken']:>16}{str(r['moved']) + '/' + str(r['of']):>10}"
              f"{r['broken']:>8}{r['placed']:>8.0%}{r['cost']:>8.0f}{r['ms']:>8.0f}")


# ---------------------------------------------------------------------------
# Plan repair in the app: three strategies on the same changed week
# ---------------------------------------------------------------------------

STRATEGY_NOW = datetime(2026, 12, 3, 8, 0)      # Thu Dec 3, before the day's first session
TABLE3 = "\nTable 3. Plan repair in the app: three strategies on the same changed week (Dec 3-13)\n"


def _app_state(today: date) -> dict:
    import store
    st = store.default_state()
    st["use_demo_date"], st["demo_today"] = True, today.isoformat()
    return st


def strategy_table() -> list[dict]:
    """The app's Plan repair (plan_repair.propose) on 5 changes during the last week of
    classes. Each change is solved three ways: least disruption (min-conflicts repair),
    balanced (heuristic search) and finish soonest (greedy)."""
    import plan_repair as R
    today = STRATEGY_NOW.date()

    def quiz_moved(st):
        ev = changes.find_event(st["data"], "CMPSC460-quiz-week-15")
        ev.update({"date": "2026-12-06", "window": None, "date_precision": "exact"})

    def quiz_announced(st):
        changes.find_course(st["data"], "CMPSC441")["events"].append(
            {"id": "CMPSC441-added-1", "course": "CMPSC441", "type": "quiz", "title": "Quiz (announced)",
             "date": "2026-12-08", "time": None, "date_precision": "exact", "window": None,
             "weight": 0.025, "topics": []})

    cases = [
        ("Missed today's sessions (now 4 PM Thu)", {"now": datetime(2026, 12, 3, 16, 0)}),
        ("6-hour work shift Fri 9 AM-3 PM", {"came_up": {"date": "2026-12-04", "start": "09:00", "end": "15:00",
                                                       "label": "Work shift"}}),
        ("6-hour work shift Sat 12-6 PM", {"came_up": {"date": "2026-12-05", "start": "12:00", "end": "18:00",
                                                     "label": "Work shift"}}),
        ("Skipped the next session", {"skip": "next"}),
        ("460 quiz moved 2 days earlier (Dec 8 -> 6)", {"change": quiz_moved}),
        ("441 quiz announced for next class (Dec 8)", {"change": quiz_announced}),
    ]
    rows = []
    for name, case in cases:
        now = case.get("now", STRATEGY_NOW)
        st = _app_state(today)
        skip = None
        if case.get("skip"):
            skip = [R.upcoming(st, now)[0]["id"]]
        if case.get("change"):
            # The plan the student had BEFORE the change is the one to repair.
            before = R.current_plan(st, today)
            case["change"](st)
            original = R.current_plan
            R.current_plan = lambda state, day: [dict(s) for s in before]
            try:
                prop = R.propose(st, now, case.get("came_up"), skip)
            finally:
                R.current_plan = original
        else:
            prop = R.propose(st, now, case.get("came_up"), skip)
        for key in ("least", "balanced", "fastest"):
            o = prop["options"][key]
            rows.append({"change": name, "strategy": R.STRATEGIES[key][0], "moved": o["moved"],
                         "new": o["new"], "unplaced_h": o["unplaced_hours"], "cost": o["cost"],
                         "broken": len(o["problems"]), "ms": o["ms"], "suggest": prop["suggest"] == key})
    return rows


def print_strategies(rows: list[dict]) -> None:
    head = f"{'Change':<44}{'strategy':<20}{'moved':>7}{'new':>5}{'cannot fit':>12}{'broken':>8}{'cost':>8}{'ms':>7}"
    print(head)
    print("-" * len(head))
    last = None
    for r in rows:
        name = r["change"] if r["change"] != last else ""
        last = r["change"]
        mark = "  <- suggested" if r["suggest"] else ""
        print(f"{name:<44}{r['strategy']:<20}{r['moved']:>7}{r['new']:>5}{r['unplaced_h']:>10.1f} h"
              f"{r['broken']:>8}{r['cost']:>8.0f}{r['ms']:>7}{mark}")
    print("\nmoved = sessions of the old plan now at another time; new = extra sessions (new study needed);"
          "\ncannot fit = study hours left unplaced. Suggested = what the app recommends"
          " (nothing unplaced, then fewest moves, then cost).")


def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluate the study scheduler.")
    ap.add_argument("--quick", action="store_true", help="shorter search budgets")
    ap.add_argument("--strategies", action="store_true", help="only Table 3 (Plan repair strategies)")
    args = ap.parse_args()
    if args.strategies:
        print(TABLE3)
        print_strategies(strategy_table())
        return
    budget = 0.3 if args.quick else 1.0

    data = base_data()
    rows = []
    for sc in scenarios(data):
        p = S.build_problem(sc["data"], sc["start"], sc["due_by"], sc["prefs"], sc["personal"], {},
                            due_by=sc["due_by"])
        for method in METHODS:
            if method == "heuristic":
                r = S.solve_heuristic(p, time_limit=budget)
            elif method == "minconflicts":
                r = S.solve_minconflicts(p, time_limit=budget)
            else:
                r = S.solve(p, method)
            rows.append({"name": f"{sc['name']} [{len(p.vars)} blocks]", "method": method, **metrics(r, sc)})

    print("\nTable 1. Planning: every method on the same weeks\n")
    print_plans(rows)
    print("\nTable 2. Changes: re-planning from scratch vs. min-conflicts repair (weeks 6-8)\n")
    print_repairs(repair_table(data, budget))
    print(TABLE3)
    print_strategies(strategy_table())


if __name__ == "__main__":
    main()
