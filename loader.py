"""
Syllentra - data loader and free-time finder.

Reads the shared syllabus JSON (syllaplan_fall2026.json) and answers:
  * When is the student busy? (class meetings + personal commitments)
  * When is the student free? (gaps the scheduler can fill with study blocks)
  * What is due in a given week?

This is the starting point for the search/scheduling module: the scheduler
takes the free slots from here and decides which study session goes where.

Usage:
    python loader.py                 # free time for the current teaching week
    python loader.py --week 7        # free time for teaching week 7
    python loader.py --date 2026-10-14
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path

# Map the day codes used in the JSON to Python weekday numbers (Monday = 0).
DAY_CODES = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Block:
    """A span of time on one calendar day."""
    day: date
    start: time
    end: time
    label: str = ""

    @property
    def minutes(self) -> int:
        """Length of the block in minutes."""
        return int((datetime.combine(self.day, self.end)
                    - datetime.combine(self.day, self.start)).total_seconds() // 60)

    def __str__(self) -> str:
        text = f"{self.start:%H:%M}-{self.end:%H:%M}"
        return f"{text}  {self.label}" if self.label else f"{text}  ({self.minutes} min)"


@dataclass
class Preferences:
    """Student settings that limit when studying can happen."""
    day_start: time = time(8, 0)      # earliest study time
    day_end: time = time(22, 0)       # latest study time
    min_slot_minutes: int = 30        # ignore gaps shorter than this
    buffer_minutes: int = 10          # travel/break time kept free around each class
    days_off: tuple = ()              # weekdays with no studying (0 = Monday ... 6 = Sunday)
    lead_days: dict = field(default_factory=dict)   # deadline type -> start studying this many days before
    daily_max_hours: float = 6        # most study in one day
    block_minutes: int = 60           # preferred length of one study session (app default: 90)
    min_session: int = 0              # shortest study session (0 = scheduler default)
    focus_weight: float = 0.0         # cost per extra course on one day (0 = off)


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def parse_time(text: str) -> time:
    """Convert 'HH:MM' into a time object."""
    return datetime.strptime(text, "%H:%M").time()


def load(path: str | Path = "syllaplan_fall2026.json") -> dict:
    """Read the shared JSON file."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def is_break(data: dict, day: date) -> bool:
    """True if the day falls in a no-class break (Labor Day, Thanksgiving...)."""
    for brk in data["semester"]["breaks"]:
        if date.fromisoformat(brk["start"]) <= day <= date.fromisoformat(brk["end"]):
            return True
    return False


def in_semester(data: dict, day: date) -> bool:
    """True if classes meet on this date range (start to last class day)."""
    sem = data["semester"]
    return date.fromisoformat(sem["start"]) <= day <= date.fromisoformat(sem["end"])


def week_dates(data: dict, week: int) -> list[date]:
    """All 7 dates (Mon-Sun) of a teaching week, using the JSON week table."""
    start = date.fromisoformat(data["semester"]["weeks"][str(week)]["start"])
    return [start + timedelta(days=i) for i in range(7)]


def week_of(data: dict, day: date) -> int | None:
    """Teaching week number that contains a date (None during breaks/outside term)."""
    for week, span in data["semester"]["weeks"].items():
        start = date.fromisoformat(span["start"])
        if start <= day < start + timedelta(days=7):
            return int(week)
    return None


# ---------------------------------------------------------------------------
# Busy and free time
# ---------------------------------------------------------------------------

def class_blocks(data: dict, day: date) -> list[Block]:
    """Class meetings on a given day, skipping breaks and days outside the term."""
    if not in_semester(data, day) or is_break(data, day):
        return []
    blocks = []
    # Announced exceptions, e.g. {"course": "CMPSC460", "date": "2026-09-22", "kind": "no_class"}
    skipped = {x["course"] for x in data.get("class_exceptions", [])
               if x["date"] == day.isoformat() and x.get("kind") == "no_class"}
    for course in data["courses"]:
        if course["id"] in skipped:
            continue
        for m in course["meetings"]:
            if day.weekday() in (DAY_CODES[d] for d in m["days"]):
                blocks.append(Block(day, parse_time(m["start"]), parse_time(m["end"]),
                                    f"{course['code']} ({m['location']})"))
    return blocks


def personal_blocks(personal: list[dict], day: date) -> list[Block]:
    """Personal commitments, e.g. {"days": ["TH"], "start": "18:00", "end": "22:00",
    "label": "Work"}, or one-off ones with "date" instead of "days". Syllabi can't know these."""
    return [Block(day, parse_time(p["start"]), parse_time(p["end"]), p.get("label", "Personal"))
            for p in personal
            if (p["date"] == day.isoformat() if p.get("date")          # one-off: {"date": "2026-12-03", ...}
                else day.weekday() in (DAY_CODES[d] for d in p.get("days", [])))]


def busy_blocks(data: dict, day: date, personal: list[dict] | None = None) -> list[Block]:
    """Everything that blocks study time on a day, sorted by start time."""
    blocks = class_blocks(data, day) + personal_blocks(personal or [], day)
    return sorted(blocks, key=lambda b: b.start)


def free_slots(data: dict, day: date, prefs: Preferences | None = None,
               personal: list[dict] | None = None) -> list[Block]:
    """Gaps between busy blocks inside the study window.

    Each busy block is padded by `buffer_minutes` on both sides (walking,
    eating, switching context). Gaps shorter than `min_slot_minutes` are dropped
    because they are too short to study in.
    """
    prefs = prefs or Preferences()
    pad = timedelta(minutes=prefs.buffer_minutes)

    def at(t: time) -> datetime:
        return datetime.combine(day, t)

    # Padded busy intervals, clipped to the study window.
    window_start, window_end = at(prefs.day_start), at(prefs.day_end)
    busy = [(max(at(b.start) - pad, window_start), min(at(b.end) + pad, window_end))
            for b in busy_blocks(data, day, personal)]

    slots, cursor = [], window_start
    for b_start, b_end in sorted(busy):
        if b_start > cursor:
            slots.append((cursor, b_start))
        cursor = max(cursor, b_end)
    if cursor < window_end:
        slots.append((cursor, window_end))

    return [Block(day, s.time(), e.time())
            for s, e in slots
            if (e - s) >= timedelta(minutes=prefs.min_slot_minutes)]


# ---------------------------------------------------------------------------
# Events (deadlines)
# ---------------------------------------------------------------------------

def event_span(event: dict) -> tuple[date, date] | None:
    """Earliest and latest possible date of an event, or None if unknown."""
    if event.get("date"):
        start = date.fromisoformat(event["date"])
        end = date.fromisoformat(event["window"]["end"]) if event.get("window") else start
        return start, end
    if event.get("window"):
        return (date.fromisoformat(event["window"]["start"]),
                date.fromisoformat(event["window"]["end"]))
    return None


def events_between(data: dict, start: date, end: date) -> list[dict]:
    """Events that may happen between two dates (inclusive), sorted by date."""
    found = []
    for course in data["courses"]:
        for ev in course["events"]:
            span = event_span(ev)
            if span and span[0] <= end and span[1] >= start:
                found.append({**ev, "code": course["code"], "_span": span})
    return sorted(found, key=lambda e: e["_span"][0])


def undated_events(data: dict) -> list[dict]:
    """Events with no date or window. The app should ask the student about these."""
    return [{**ev, "code": c["code"]}
            for c in data["courses"] for ev in c["events"]
            if event_span(ev) is None]


# ---------------------------------------------------------------------------
# Command-line report
# ---------------------------------------------------------------------------

def print_week(data: dict, days: list[date], title: str, prefs: Preferences,
               personal: list[dict]) -> None:
    """Print busy time, free time and deadlines for a Mon-Sun week."""
    total_free = 0
    print(f"=== {title}: {days[0]:%b %d} - {days[6]:%b %d} ===\n")

    for day in days:
        busy = busy_blocks(data, day, personal)
        free = free_slots(data, day, prefs, personal)
        minutes = sum(s.minutes for s in free)
        total_free += minutes
        note = "  (no classes: break)" if is_break(data, day) else ""
        print(f"{day:%a %b %d}{note}")
        for b in busy:
            print(f"   busy  {b}")
        for s in free:
            print(f"   free  {s}")
        print(f"   -> {minutes / 60:.1f} h free\n")

    print(f"Total free study time: {total_free / 60:.1f} h\n")

    print("Deadlines this week:")
    events = events_between(data, days[0], days[6])
    if not events:
        print("   none")
    for ev in events:
        s, e = ev["_span"]
        when = f"{s:%a %b %d}" if s == e else f"{s:%b %d}-{e:%b %d} ({ev['date_precision']})"
        weight = f"{ev['weight'] * 100:.1f}%" if ev["weight"] is not None else "weight ?"
        print(f"   {when:<30} {ev['code']:<10} {ev['title']}  [{weight}]")


def main() -> None:
    parser = argparse.ArgumentParser(description="Show free study time for a week.")
    parser.add_argument("--file", default="syllaplan_fall2026.json")
    parser.add_argument("--week", type=int, help="teaching week number (1-16)")
    parser.add_argument("--date", help="any date in the week, YYYY-MM-DD")
    args = parser.parse_args()

    data = load(args.file)
    if args.week:
        days, title = week_dates(data, args.week), f"Week {args.week}"
    else:
        # Use the calendar week around the date; it may be a break week with no number.
        day = date.fromisoformat(args.date) if args.date else date.today()
        monday = day - timedelta(days=day.weekday())
        days = [monday + timedelta(days=i) for i in range(7)]
        week = week_of(data, monday)
        title = f"Week {week}" if week else "Week (not a teaching week)"

    # Example personal commitments; the app will collect these from the student.
    personal = [{"days": ["TH"], "start": "18:00", "end": "22:00", "label": "Work shift (example)"}]

    print_week(data, days, title, Preferences(), personal)

    missing = undated_events(data)
    if missing:
        print(f"\n{len(missing)} events have no date yet (the app should ask about these):")
        for ev in missing:
            print(f"   {ev['code']:<10} {ev['title']}")


if __name__ == "__main__":
    main()
