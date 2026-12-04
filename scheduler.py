"""
Syllentra - study scheduler (Ergi).

Places study and project-work sessions into the student's free time so every
deadline gets enough preparation before its date. Written from scratch as a
constraint satisfaction problem (CSP); no solver libraries.

The CSP
  Variables   one per study block. Each deadline needs some minutes of study
              (see minutes_needed), split into blocks of 30-90 min (quizzes,
              exams) or up to 3 h (projects, presentations).
  Domains     every (day, start) where the block fits inside one free slot from
              loader.free_slots(), on a day before the deadline, inside the
              deadline's lead window, not before today and not on a day off.
  Hard rules  (1) no two blocks overlap (classes and commitments are already
              outside the domains), (2) every block is before its deadline
              (also enforced by the domains), (3) at most daily_max_hours of
              study on one day. Blocks of the same deadline are kept in time
              order, which only removes symmetric copies of the same plan.
  Soft goals  a cost (lower is better): blocks of one deadline on the same day,
              the night before, very late or early hours, days with a heavy
              load, project work left until the last days.

Methods (plan(..., method=...))
  "cram"          baseline: every block as late as possible (the night before)
  "greedy"        baseline: blocks in deadline order, each in the first slot that fits
  "backtracking"  chronological backtracking search, no heuristics
  "heuristic"     (default) backtracking with MRV (+ degree tie-break), least-constraining
                  value, forward checking, and branch and bound on the soft cost
  "minconflicts"  "heuristic" followed by min-conflicts local search that
                  spreads sessions out (the best plans)

repair() starts from the current plan and moves only the blocks that a change
broke (min-conflicts with a penalty for every moved block).

Usage:
    python scheduler.py --week 7                  # plan week 7 with the default method
    python scheduler.py --week 7 --method greedy
"""

from __future__ import annotations

import argparse
import math
import random
import time as clock
from bisect import bisect_left
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

import loader
from interfaces import StudySession

# ---------------------------------------------------------------------------
# How much study each deadline needs
# ---------------------------------------------------------------------------

STUDY_TYPES = {"quiz", "exam", "final_exam"}
WORK_TYPES = {"project_deliverable", "presentation", "assignment"}

# Hours per 100% of the grade. 20 h: a 15% midterm in a new course gets 3 h and a
# 2.5% quiz 30 min. Project work is larger than review (the work itself must be
# done, not just revised), so it gets twice as much: a 12.5% sprint deliverable 5 h.
BASE_HOURS = {"study": 20.0, "work": 40.0}
MIN_MINUTES = {"study": 30, "work": 60}        # never less than one useful block
MAX_MINUTES = {"study": 8 * 60, "work": 12 * 60}
ESTIMATED_FACTOR = 0.5                         # unannounced (estimated) quizzes: half until confirmed

# Weight to assume when the syllabus gives none (e.g. CMPSC 460 quizzes).
DEFAULT_WEIGHT = {"quiz": 0.025, "exam": 0.15, "final_exam": 0.2,
                  "project_deliverable": 0.10, "presentation": 0.10, "assignment": 0.02}

# Days before the deadline when work on it may start (used when the student has
# not set lead_days for that type under Settings).
DEFAULT_LEAD = {"quiz": 3, "exam": 7, "final_exam": 10,
                "project_deliverable": 14, "presentation": 7, "assignment": 5}

BLOCK_TARGET = {"study": 60, "work": 150}      # preferred block length (min)
BLOCK_MAX = {"study": 90, "work": 180}
STEP = 30                                      # start times every 30 min
DEFAULT_DAILY_MAX_HOURS = 6


def kind_of(event_type: str) -> str:
    """'study' for quizzes and exams, 'work' for projects, presentations, homework."""
    return "work" if event_type in WORK_TYPES else "study"


def minutes_needed(ev: dict, familiarity: dict[str, float]) -> int:
    """hours = base hours x grade weight x familiarity multiplier (x 0.5 if estimated),
    clamped to a sensible range and rounded to 30 minutes."""
    kind = kind_of(ev["type"])
    weight = ev.get("weight") if ev.get("weight") is not None else DEFAULT_WEIGHT.get(ev["type"], 0.05)
    mult = familiarity.get(ev["course"], 1.0)
    minutes = BASE_HOURS[kind] * 60 * weight * mult
    if ev.get("estimated"):
        minutes *= ESTIMATED_FACTOR
    minutes = min(max(minutes, MIN_MINUTES[kind]), MAX_MINUTES[kind])
    return int(round(minutes / STEP) * STEP)


def split_blocks(total: int, kind: str, daily_max: int = 24 * 60, target: int | None = None) -> list[int]:
    """Split the minutes into blocks of similar length in 30-minute units
    (no block longer than the daily maximum). `target` = the student's preferred
    session length (Settings); longer sessions mean fewer, easier-to-follow blocks."""
    target = target or BLOCK_TARGET[kind]
    longest = max(STEP, min(max(BLOCK_MAX[kind], target), daily_max))
    n = max(1, math.ceil(total / min(target, longest)))
    while total / n > longest:
        n += 1
    units = total // STEP
    n = min(n, units)
    base, extra = divmod(units, n)
    return [(base + (1 if i < extra else 0)) * STEP for i in range(n)]


# ---------------------------------------------------------------------------
# The CSP
# ---------------------------------------------------------------------------

Value = tuple[int, int, int]       # (day as ordinal, start minute, end minute)


@dataclass
class Var:
    """One study block."""
    idx: int
    event_id: str
    course: str
    title: str
    kind: str                      # "study" or "work"
    minutes: int
    deadline: date                 # first possible date of the event; study must finish before it
    part: int                      # 1..parts within its event
    parts: int
    domain: list[Value] = field(default_factory=list)
    unary: dict[Value, float] = field(default_factory=dict)    # soft cost of each value on its own

    def label(self, part: int | None = None) -> str:
        verb = "Work on" if self.kind == "work" else "Study"
        number = f" ({part or self.part}/{self.parts})" if self.parts > 1 else ""
        return f"{verb}: {self.title}{number}"


@dataclass
class Problem:
    vars: list[Var]
    daily_max: int                 # minutes
    days: list[date]               # every day that may hold a block
    events: dict[str, dict]
    same_event: dict[int, list[int]]      # var -> the other blocks of its event (in part order)
    neighbors: dict[int, set[int]]        # vars that share at least one day
    mixed_day: float = 0.0                # cost per extra course studied on one day (focus days)


# Soft cost weights (all costs >= 0 so branch and bound can prune on them).
W_SAME_DAY = 30        # two blocks of one deadline on the same day (spread study out)
W_NIGHT_BEFORE = 12    # per block on the day right before the deadline
W_TOO_EARLY = 3        # study deadline: per day beyond 4 days before (memory fades)
W_WORK_LATE = 8        # project work: per day closer than 3 days to the deadline
W_LATE_HOUR = 4        # block ending after 21:00
W_EARLY_HOUR = 2       # block starting before 09:00
W_LOAD = 1.5           # per (hours on a day)^2: prefer even days
UNPLACED = 1000        # per hour of study that could not be placed
HARD = 100000          # per broken hard rule (min-conflicts only)


def daily_max_minutes(prefs: loader.Preferences) -> int:
    return int(getattr(prefs, "daily_max_hours", DEFAULT_DAILY_MAX_HOURS) * 60)


def _lead_days(prefs: loader.Preferences, etype: str) -> int:
    lead = getattr(prefs, "lead_days", {}) or {}
    key = "exam" if etype == "final_exam" and "final_exam" not in lead else etype
    return max(1, int(lead.get(key, DEFAULT_LEAD.get(etype, 5))))


def unary_cost(var: Var, val: Value) -> float:
    d, s, e = val
    before = var.deadline.toordinal() - d                   # 1 = the night before
    cost = 0.0
    if before == 1:
        cost += W_NIGHT_BEFORE * var.minutes / 60
    if var.kind == "study" and before > 4:
        cost += W_TOO_EARLY * (before - 4)
    if var.kind == "work" and before < 3:
        cost += W_WORK_LATE * (3 - before) * var.minutes / 60
    if e > 21 * 60:
        cost += W_LATE_HOUR
    if s < 9 * 60:
        cost += W_EARLY_HOUR
    return cost


def build_problem(data: dict, start: date, end: date, prefs: loader.Preferences,
                  personal: list[dict], familiarity: dict[str, float],
                  due_by: date | None = None) -> Problem:
    """CSP for every deadline after `start` whose lead window opens by `end` (or, with
    `due_by`, every deadline after `start` up to `due_by`). Blocks may go on any day from
    `start` to the day before their deadline, so the plan can run past `end`."""
    longest = max(_lead_days(prefs, t) for t in DEFAULT_LEAD)
    chosen = []
    for ev in loader.events_between(data, start + timedelta(days=1), due_by or end + timedelta(days=longest)):
        deadline = ev["_span"][0]
        if ev.get("status") == "cancelled" or deadline <= start:
            continue
        opens = deadline - timedelta(days=_lead_days(prefs, ev["type"]))
        if (deadline <= due_by) if due_by else (opens <= end):
            chosen.append(ev)
    last = max([end] + [ev["_span"][0] - timedelta(days=1) for ev in chosen])
    days_off = set(getattr(prefs, "days_off", ()) or ())
    days = [start + timedelta(days=i) for i in range((last - start).days + 1)]
    slots = {d: loader.free_slots(data, d, prefs, personal) for d in days if d.weekday() not in days_off}

    vars_: list[Var] = []
    events = {}
    for ev in chosen:
        deadline = ev["_span"][0]
        kind = kind_of(ev["type"])
        first = max(start, deadline - timedelta(days=_lead_days(prefs, ev["type"])))
        need = minutes_needed(ev, familiarity)
        if kind == "study" and getattr(prefs, "min_session", None):
            need = max(need, prefs.min_session)       # no tiny 30-minute boxes on the calendar
        blocks = split_blocks(need, kind, daily_max_minutes(prefs),
                              getattr(prefs, "block_minutes", None) if kind == "study" else None)
        events[ev["id"]] = ev
        for k, length in enumerate(blocks, 1):
            var = Var(len(vars_), ev["id"], ev["course"], ev["title"], kind, length, deadline, k, len(blocks))
            d = first
            while d < deadline:
                for slot in slots.get(d, []):
                    s0 = slot.start.hour * 60 + slot.start.minute
                    s1 = slot.end.hour * 60 + slot.end.minute
                    s = math.ceil(s0 / 15) * 15                  # start on a quarter hour
                    while s + length <= s1:
                        var.domain.append((d.toordinal(), s, s + length))
                        s += STEP
                d += timedelta(days=1)
            var.unary = {v: unary_cost(var, v) for v in var.domain}
            vars_.append(var)

    same_event: dict[int, list[int]] = {}
    for v in vars_:
        same_event[v.idx] = [u.idx for u in vars_ if u.event_id == v.event_id and u.idx != v.idx]
    var_days = {v.idx: {val[0] for val in v.domain} for v in vars_}
    neighbors = {v.idx: {u.idx for u in vars_ if u.idx != v.idx and var_days[v.idx] & var_days[u.idx]}
                 for v in vars_}
    return Problem(vars_, daily_max_minutes(prefs), days, events, same_event, neighbors,
                   float(getattr(prefs, "focus_weight", 0.0) or 0.0))


# ---------------------------------------------------------------------------
# Assignment state shared by every method
# ---------------------------------------------------------------------------

class State:
    """A (partial) plan: var -> value, plus what each day holds."""

    def __init__(self, p: Problem):
        self.p = p
        self.val: dict[int, Value] = {}
        self.day: dict[int, list[tuple[int, int, int]]] = {}    # day -> [(start, end, var)]
        self.load: dict[int, int] = {}

    def copy_vals(self) -> dict[int, Value]:
        return dict(self.val)

    def assign(self, i: int, v: Value) -> None:
        self.val[i] = v
        self.day.setdefault(v[0], []).append((v[1], v[2], i))
        self.load[v[0]] = self.load.get(v[0], 0) + v[2] - v[1]

    def unassign(self, i: int) -> None:
        v = self.val.pop(i)
        self.day[v[0]].remove((v[1], v[2], i))
        self.load[v[0]] -= v[2] - v[1]

    def overlaps(self, v: Value, skip: int = -1) -> int:
        return sum(1 for s, e, j in self.day.get(v[0], ()) if j != skip and s < v[2] and v[1] < e)

    def ordered(self, i: int, v: Value) -> bool:
        """Blocks of one deadline stay in part order (symmetry breaking)."""
        part = self.p.vars[i].part
        for j in self.p.same_event[i]:
            w = self.val.get(j)
            if w is None:
                continue
            if self.p.vars[j].part < part and not (w[0], w[2]) <= (v[0], v[1]):
                return False
            if self.p.vars[j].part > part and not (v[0], v[2]) <= (w[0], w[1]):
                return False
        return True

    def consistent(self, i: int, v: Value, order: bool = True) -> bool:
        if self.load.get(v[0], 0) + v[2] - v[1] > self.p.daily_max:
            return False
        if self.overlaps(v):
            return False
        return not order or self.ordered(i, v)

    def soft_delta(self, i: int, v: Value) -> float:
        """Soft cost added by putting var i at v (given the current assignment)."""
        var = self.p.vars[i]
        cost = var.unary[v]
        cost += W_SAME_DAY * sum(1 for j in self.p.same_event[i]
                                 if j in self.val and self.val[j][0] == v[0])
        before = self.load.get(v[0], 0) / 60
        after = before + var.minutes / 60
        if self.p.mixed_day:
            others = {self.p.vars[j].course for _, _, j in self.day.get(v[0], ()) if j != i}
            if others and var.course not in others:
                cost += self.p.mixed_day          # one more course to switch to that day
        return cost + W_LOAD * (after * after - before * before)


def soft_cost(p: Problem, vals: dict[int, Value]) -> float:
    """Total soft cost of a plan, including the penalty for unplaced blocks."""
    cost = 0.0
    load: dict[int, int] = {}
    for i, v in vals.items():
        var = p.vars[i]
        cost += var.unary[v]
        load[v[0]] = load.get(v[0], 0) + v[2] - v[1]
        cost += W_SAME_DAY * sum(1 for j in p.same_event[i] if j > i and j in vals and vals[j][0] == v[0])
    cost += W_LOAD * sum((m / 60) ** 2 for m in load.values())
    if p.mixed_day:
        per_day: dict[int, set[str]] = {}
        for i, v in vals.items():
            per_day.setdefault(v[0], set()).add(p.vars[i].course)
        cost += p.mixed_day * sum(len(c) - 1 for c in per_day.values())
    cost += UNPLACED * sum(v.minutes / 60 for v in p.vars if v.idx not in vals)
    return cost


@dataclass
class Result:
    method: str
    vals: dict[int, Value]
    problem: Problem
    nodes: int = 0
    ms: float = 0.0
    complete_search: bool = True      # False when the search stopped at its limit

    @property
    def unplaced(self) -> list[Var]:
        return [v for v in self.problem.vars if v.idx not in self.vals]

    def sessions(self) -> list[StudySession]:
        """The plan as calendar sessions; parts are numbered in time order."""
        out, seen = [], {}
        for i, (d, s, e) in sorted(self.vals.items(), key=lambda kv: kv[1]):
            var = self.problem.vars[i]
            seen[var.event_id] = seen.get(var.event_id, 0) + 1
            out.append(StudySession(date.fromordinal(d), time(s // 60, s % 60), time(e // 60, e % 60),
                                    var.course, var.event_id, var.label(seen[var.event_id])))
        return out


# ---------------------------------------------------------------------------
# 1. Baselines: cramming and greedy
# ---------------------------------------------------------------------------

def _deadline_order(p: Problem) -> list[Var]:
    return sorted(p.vars, key=lambda v: (v.deadline, v.event_id, v.part))


def solve_cram(p: Problem) -> Result:
    """What a procrastinating student does: each block as late as it can go."""
    st = State(p)
    for var in _deadline_order(p):
        for v in sorted(var.domain, reverse=True):
            if st.consistent(var.idx, v, order=False):
                st.assign(var.idx, v)
                break
    return Result("cram", st.copy_vals(), p)


def solve_greedy(p: Problem) -> Result:
    """Blocks in deadline order, each in the first free slot that fits. Never undoes a choice."""
    st = State(p)
    for var in _deadline_order(p):
        for v in var.domain:                        # domains are in time order
            if st.consistent(var.idx, v):
                st.assign(var.idx, v)
                break
    return Result("greedy", st.copy_vals(), p)


# ---------------------------------------------------------------------------
# 2. Plain backtracking search
# ---------------------------------------------------------------------------

def solve_backtracking(p: Problem, node_limit: int = 20000, time_limit: float = 2.0) -> Result:
    """Chronological backtracking: fixed variable order (deadline order), values in time
    order, a value is tried only if it breaks no hard rule with the blocks placed so far.
    If no complete plan is found within the limits, the deepest partial plan is kept."""
    st = State(p)
    order = [v for v in _deadline_order(p) if v.domain]
    best: dict[int, Value] = {}
    nodes = 0
    t_end = clock.perf_counter() + time_limit
    stopped = False

    def search(k: int) -> bool:
        nonlocal nodes, best, stopped
        if len(st.val) > len(best):
            best = st.copy_vals()
        if k == len(order):
            return True
        if nodes >= node_limit or clock.perf_counter() > t_end:
            stopped = True
            return False
        var = order[k]
        for v in var.domain:
            if st.consistent(var.idx, v):
                nodes += 1
                st.assign(var.idx, v)
                if search(k + 1):
                    return True
                st.unassign(var.idx)
                if stopped:
                    return False
        return False

    t0 = clock.perf_counter()
    found = search(0)
    vals = st.copy_vals() if found else _fill_greedy(p, best)
    return Result("backtracking", vals, p, nodes, (clock.perf_counter() - t0) * 1000, not stopped)


def _fill_greedy(p: Problem, vals: dict[int, Value]) -> dict[int, Value]:
    """Complete a partial plan by placing whatever still fits (first fit)."""
    st = State(p)
    for i, v in vals.items():
        st.assign(i, v)
    for var in _deadline_order(p):
        if var.idx in st.val:
            continue
        for v in var.domain:
            if st.consistent(var.idx, v, order=False):
                st.assign(var.idx, v)
                break
    return st.copy_vals()


# ---------------------------------------------------------------------------
# 3. Backtracking with MRV, degree, LCV, forward checking, branch and bound
# ---------------------------------------------------------------------------

LCV_CANDIDATES = 12      # LCV is computed for the best few values by soft cost (it is costly)
W_LCV = 0.5              # soft cost units per value removed from a neighbour's domain


def solve_heuristic(p: Problem, time_limit: float = 1.0, node_limit: int = 50000) -> Result:
    """CSP search with inference.

    * Variable: minimum remaining values (fewest legal slots left), ties broken by
      degree (most unassigned neighbours), then by earliest deadline.
    * Value: least-constraining value (removes the fewest slots from neighbours),
      combined with the soft cost so free choices also spread study out.
    * Forward checking after each assignment; an empty domain backtracks at once.
    * After the first complete plan, keep searching (branch and bound) until the time
      limit and keep the plan with the lowest soft cost.
    """
    t0 = clock.perf_counter()
    t_end = t0 + time_limit
    st = State(p)
    domains = {v.idx: list(v.domain) for v in p.vars if v.domain}
    best_vals: dict[int, Value] | None = None
    best_cost = math.inf
    deepest: dict[int, Value] = {}
    nodes = 0
    stopped = False
    min_unary = {i: min(p.vars[i].unary[v] for v in dom) for i, dom in domains.items()}

    def lower_bound(cost_so_far: float) -> float:
        return cost_so_far + sum(min_unary[i] for i in domains if i not in st.val)

    def select(unassigned: list[int]) -> int:
        fewest = min(len(domains[i]) for i in unassigned)
        tied = [i for i in unassigned if len(domains[i]) == fewest]
        if len(tied) == 1:
            return tied[0]
        return max(tied, key=lambda i: (sum(1 for j in p.neighbors[i] if j not in st.val),
                                        -p.vars[i].deadline.toordinal(), -i))

    def removed_by(i: int, v: Value, by_day: dict[int, dict[int, list[int]]]) -> int:
        """How many values of unassigned neighbours become illegal if var i takes v."""
        d, s, e = v
        length = e - s
        room = p.daily_max - st.load.get(d, 0) - length
        count = 0
        for j, days in by_day.items():
            starts = days.get(d)
            if not starts:
                continue
            lj = p.vars[j].minutes
            if lj > room:                       # daily maximum would rule out the whole day
                count += len(starts)
            else:                               # values overlapping [s, e)
                count += bisect_left(starts, e) - bisect_left(starts, s - lj + 1)
        return count

    def order_values(i: int, unassigned: list[int]) -> list[Value]:
        scored = sorted(domains[i], key=lambda v: (st.soft_delta(i, v), v))
        head, tail = scored[:LCV_CANDIDATES], scored[LCV_CANDIDATES:]
        by_day: dict[int, dict[int, list[int]]] = {}
        for j in p.neighbors[i]:
            if j in st.val or j not in domains:
                continue
            days: dict[int, list[int]] = {}
            for d, s, _ in domains[j]:
                days.setdefault(d, []).append(s)
            by_day[j] = days
        head.sort(key=lambda v: st.soft_delta(i, v) + W_LCV * removed_by(i, v, by_day))
        return head + tail

    def forward_check(i: int, v: Value, unassigned: list[int]) -> dict[int, list[Value]] | None:
        """Prune neighbours' domains; return the old domains (for undo) or None on a wipe-out."""
        changed = {}
        d = v[0]
        same = set(p.same_event[i])
        for j in unassigned:
            if j == i or (j not in p.neighbors[i] and j not in same):
                continue
            room = p.daily_max - st.load.get(d, 0)
            new = [w for w in domains[j]
                   if not (w[0] == d and (w[2] - w[1] > room or (w[1] < v[2] and v[1] < w[2])))
                   and (j not in same or st.ordered(j, w))]
            if len(new) != len(domains[j]):
                changed[j] = domains[j]
                domains[j] = new
                if not new:
                    for k, old in changed.items():
                        domains[k] = old
                    return None
        return changed

    def search(cost: float) -> None:
        nonlocal best_vals, best_cost, deepest, nodes, stopped
        if len(st.val) > len(deepest):
            deepest = st.copy_vals()
        unassigned = [i for i in domains if i not in st.val]
        if not unassigned:
            if cost < best_cost:
                best_cost, best_vals = cost, st.copy_vals()
            return
        if nodes >= node_limit or clock.perf_counter() > t_end:
            stopped = True
            return
        if lower_bound(cost) >= best_cost:
            return
        i = select(unassigned)
        for v in order_values(i, unassigned):
            delta = st.soft_delta(i, v)
            if cost + delta >= best_cost:
                continue
            nodes += 1
            st.assign(i, v)
            pruned = forward_check(i, v, unassigned)
            if pruned is not None:
                search(cost + delta)
                for j, old in pruned.items():
                    domains[j] = old
            st.unassign(i)
            if stopped:
                return

    search(0.0)
    if best_vals is None:              # no complete plan within the limits: best partial, then fill
        best_vals = _fill_greedy(p, deepest)
    return Result("heuristic", best_vals, p, nodes, (clock.perf_counter() - t0) * 1000,
                  complete_search=not stopped)


# ---------------------------------------------------------------------------
# 4. Min-conflicts local search (improve a plan, or repair it after a change)
# ---------------------------------------------------------------------------

def _conflicts(st: State, i: int, v: Value) -> int:
    """Hard rules var i would break at v: overlaps plus going over the daily maximum."""
    over = st.load.get(v[0], 0) + (v[2] - v[1]) - st.p.daily_max
    if i in st.val and st.val[i][0] == v[0]:
        over -= v[2] - v[1]                    # its own minutes are already counted on that day
    return st.overlaps(v, skip=i) + (1 if over > 0 else 0)


def _broken(st: State) -> list[int]:
    out = []
    for i, v in st.val.items():
        if st.overlaps(v, skip=i) or st.load[v[0]] > st.p.daily_max:
            out.append(i)
    return out


def min_conflicts(p: Problem, start: dict[int, Value], steps: int = 3000, seed: int = 441,
                  anchor: dict[int, Value] | None = None, move_penalty: float = 0.0,
                  improve: bool = True, time_limit: float = 1.0) -> dict[int, Value]:
    """Local search over complete plans. Each step picks a block that breaks a hard rule
    (or is unplaced); when none is left and `improve` is on, it picks a random block
    instead. The block goes to the value with the fewest conflicts, then the lowest soft
    cost (+ `move_penalty` if it leaves its `anchor` value). Unplaced is a value too,
    with a high cost, so the search never fails: it returns the best plan it saw."""
    rng = random.Random(seed)
    st = State(p)
    for i, v in start.items():
        st.assign(i, v)
    anchor = anchor or {}
    placeable = [v.idx for v in p.vars if v.domain]
    if not placeable:
        return dict(start)
    best = st.copy_vals()
    best_score = (len(_broken(st)), soft_cost(p, best))
    t_end = clock.perf_counter() + time_limit
    stale = 0

    def score(i: int, v: Value | None) -> tuple[int, float]:
        var = p.vars[i]
        if v is None:
            return 0, UNPLACED * var.minutes / 60 + (move_penalty if i in anchor else 0)
        moved = move_penalty if i in anchor and anchor[i] != v else 0.0
        return _conflicts(st, i, v), st.soft_delta(i, v) + moved

    for _ in range(steps):
        if clock.perf_counter() > t_end:
            break
        broken = _broken(st)
        missing = [i for i in placeable if i not in st.val]
        if broken:
            i = rng.choice(broken)
        elif missing and stale < len(missing) * 3:
            i = rng.choice(missing)
        elif improve:
            i = rng.choice(placeable)
        else:
            break
        old = st.val.get(i)
        if old is not None:
            st.unassign(i)
        options = [(score(i, v), rng.random(), v) for v in p.vars[i].domain]
        options.append((score(i, None), rng.random(), None))
        (hard, soft), _, v = min(options, key=lambda o: (o[0][0], o[0][1], o[1]))
        if old is not None and v != old and not broken:
            # Only move a valid block if that really lowers the cost.
            if (hard, soft) >= score(i, old):
                v = old
        if v is not None:
            st.assign(i, v)
        stale = stale + 1 if v == old else 0
        now = (len(_broken(st)), soft_cost(p, st.val))
        if now < best_score:
            best, best_score = st.copy_vals(), now
        if not improve and not broken and not [j for j in placeable if j not in st.val]:
            break
    return best


def solve_minconflicts(p: Problem, time_limit: float = 1.0) -> Result:
    t0 = clock.perf_counter()
    first = solve_heuristic(p, time_limit=time_limit / 2)
    vals = min_conflicts(p, first.vals, time_limit=time_limit / 2)
    if soft_cost(p, vals) > soft_cost(p, first.vals):
        vals = first.vals
    return Result("minconflicts", vals, p, first.nodes, (clock.perf_counter() - t0) * 1000,
                  first.complete_search)


SOLVERS = {"cram": solve_cram, "greedy": solve_greedy, "backtracking": solve_backtracking,
           "heuristic": solve_heuristic, "minconflicts": solve_minconflicts}


def solve(p: Problem, method: str = "minconflicts") -> Result:
    t0 = clock.perf_counter()
    result = SOLVERS[method](p)
    result.ms = (clock.perf_counter() - t0) * 1000
    return result


def repair_problem(p: Problem, old_sessions: list[StudySession], time_limit: float = 1.0) -> Result:
    """Min-conflicts repair: start from the old sessions (mapped onto the new problem's
    blocks) and move only the blocks that are now illegal or new. Moving an old block
    costs extra, so the plan stays as it was wherever it still works."""
    t0 = clock.perf_counter()
    by_event: dict[str, list[StudySession]] = {}
    for s in old_sessions:
        by_event.setdefault(s.event_id, []).append(s)
    start: dict[int, Value] = {}
    for var in p.vars:
        olds = by_event.get(var.event_id, [])
        # Prefer an old session of the same length; keep its slot only if it is still legal.
        match = next((s for s in olds if _minutes(s) == var.minutes), olds[0] if olds else None)
        if match is None:
            continue
        olds.remove(match)
        s = match.start.hour * 60 + match.start.minute
        v = (match.day.toordinal(), s, s + var.minutes)
        if v in var.unary:
            start[var.idx] = v
    anchor = dict(start)
    vals = min_conflicts(p, start, anchor=anchor, move_penalty=UNPLACED, improve=False,
                         time_limit=time_limit)
    return Result("repair", vals, p, 0, (clock.perf_counter() - t0) * 1000)


def _minutes(s: StudySession) -> int:
    return (s.end.hour * 60 + s.end.minute) - (s.start.hour * 60 + s.start.minute)


# ---------------------------------------------------------------------------
# Checking a plan against the hard rules
# ---------------------------------------------------------------------------

def check(sessions: list[StudySession], data: dict, prefs: loader.Preferences | None = None,
          personal: list[dict] | None = None) -> list[str]:
    """Every hard rule the plan breaks, one line each (empty list = valid plan)."""
    prefs = prefs or loader.Preferences()
    problems = []
    events = {ev["id"]: ev for c in data["courses"] for ev in c["events"]}
    by_day: dict[date, list[StudySession]] = {}
    for s in sessions:
        by_day.setdefault(s.day, []).append(s)
        name = f"{s.day:%a %b %d} {s.start:%H:%M}-{s.end:%H:%M} {s.label}"
        if s.end <= s.start:
            problems.append(f"{name}: ends before it starts")
        free = loader.free_slots(data, s.day, prefs, personal or [])
        if not any(f.start <= s.start and s.end <= f.end for f in free) or \
                s.day.weekday() in (getattr(prefs, "days_off", ()) or ()):
            problems.append(f"{name}: overlaps a class or commitment, or is outside study hours")
        ev = events.get(s.event_id)
        span = loader.event_span(ev) if ev else None
        if ev is None or ev.get("status") == "cancelled":
            problems.append(f"{name}: its deadline no longer exists")
        elif span and s.day >= span[0]:
            problems.append(f"{name}: not before its deadline ({span[0]:%b %d})")
    limit = daily_max_minutes(prefs)
    for day, items in by_day.items():
        items.sort(key=lambda s: s.start)
        for a, b in zip(items, items[1:]):
            if b.start < a.end:
                problems.append(f"{day:%a %b %d}: {a.label} and {b.label} overlap")
        total = sum(_minutes(s) for s in items)
        if total > limit:
            problems.append(f"{day:%a %b %d}: {total / 60:.1f} h of study is over the {limit / 60:.0f} h maximum")
    return problems


# ---------------------------------------------------------------------------
# Entry points used by the app
# ---------------------------------------------------------------------------

LOOK_BACK = 7            # when planning a future week, start planning up to a week earlier
last_report: dict = {}   # what the last plan() / repair() could not place (for warnings)
_cache: dict = {}


def _horizon(days: list[date], today: date) -> tuple[date, date] | None:
    start = max(today, days[0] - timedelta(days=LOOK_BACK))
    return None if start > days[-1] else (start, days[-1])


def _report(result: Result) -> None:
    last_report.clear()
    last_report.update({
        "method": result.method,
        "unplaced": [{"event_id": v.event_id, "course": v.course, "title": v.title, "minutes": v.minutes,
                      "deadline": v.deadline.isoformat()} for v in result.unplaced],
        "ms": round(result.ms, 1),
    })


def _key(*parts) -> str:
    return repr(parts)


def plan(data: dict, days: list[date], prefs: loader.Preferences, personal: list[dict],
         familiarity: dict[str, float], today: date, method: str = "heuristic") -> list[StudySession]:
    """Study sessions for the given days. The search plans from today (or a week before
    `days`) up to the end of `days`, so deadlines early next week get study this week;
    only the sessions on `days` are returned. Blocks that cannot fit are listed in
    scheduler.last_report["unplaced"]."""
    span = _horizon(days, today)
    if span is None:
        return []
    key = _key(method, span, days, repr(prefs), daily_max_minutes(prefs), personal, sorted(familiarity.items()),
               [c["events"] for c in data["courses"]], data.get("class_exceptions"),
               [c["meetings"] for c in data["courses"]])
    if key not in _cache:
        if len(_cache) > 32:
            _cache.clear()
        result = solve(build_problem(data, span[0], span[1], prefs, personal, familiarity), method)
        _cache[key] = result
    result = _cache[key]
    _report(result)
    wanted = set(days)
    return [s for s in result.sessions() if s.day in wanted]


def repair(old_sessions: list[StudySession], data: dict, days: list[date], prefs: loader.Preferences,
           personal: list[dict], familiarity: dict[str, float], today: date) -> list[StudySession]:
    """The plan after a change (data already updated), moving as few of `old_sessions` as
    possible. Pass the old sessions of the whole planning horizon when you have them."""
    span = _horizon(days, today)
    if span is None:
        return []
    result = repair_problem(build_problem(data, span[0], span[1], prefs, personal, familiarity),
                            old_sessions)
    _report(result)
    wanted = set(days)
    return [s for s in result.sessions() if s.day in wanted]


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def main() -> None:
    import estimates
    parser = argparse.ArgumentParser(description="Plan study sessions for a teaching week.")
    parser.add_argument("--week", type=int, default=7)
    parser.add_argument("--method", default="minconflicts", choices=sorted(SOLVERS))
    args = parser.parse_args()

    data = loader.load()
    days = loader.week_dates(data, args.week)
    estimates.refresh(data, days[0])
    personal = [{"days": ["TH"], "start": "18:00", "end": "22:00", "label": "Work shift"}]
    prefs = loader.Preferences()
    sessions = plan(data, days, prefs, personal, {}, days[0] - timedelta(days=7), args.method)
    print(f"Week {args.week} with {args.method} ({last_report['ms']:.0f} ms)\n")
    for s in sessions:
        print(f"  {s.day:%a %b %d}  {s.start:%H:%M}-{s.end:%H:%M}  {s.course:<9} {s.label}")
    for u in last_report["unplaced"]:
        print(f"  NOT PLACED: {u['minutes']} min for {u['course']} {u['title']} (due {u['deadline']})")
    broken = check(sessions, data, prefs, personal)
    print(f"\nHard rules broken: {len(broken)}")
    for b in broken:
        print("  " + b)


if __name__ == "__main__":
    main()
