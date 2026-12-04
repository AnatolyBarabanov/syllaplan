"""
Syllentra - estimated quizzes.

Many professors don't put quiz dates in the syllabus; they announce them a
week ahead. So right after upload the plan contains ESTIMATED quizzes:

  * from a syllabus rule:       "Quiz every 2 weeks on Wednesday"  (CMPSC 463)
  * from confirmed quizzes:     two announced quizzes 14 days apart
                                -> predict the rest at the same rhythm

When a real announcement confirms a quiz, the estimates are rebuilt from that
confirmed quiz (the "anchor"), so all later guesses shift to match reality.

Rules used when predicting:
  * a predicted date in a break moves to the same weekday after the break
  * no quiz is predicted in a week that has an exam for the same course
  * nothing is predicted after the last day of classes
"""

from __future__ import annotations

import re
from datetime import date, timedelta

WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4}
DAY_CODES = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4}
WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _number(title: str) -> int | None:
    m = re.search(r"quiz[\s-]*(\d+)", title.lower())
    return int(m.group(1)) if m else None


def _span(ev: dict) -> tuple[date, date] | None:
    if ev.get("date"):
        d = date.fromisoformat(ev["date"])
        return d, date.fromisoformat(ev["window"]["end"]) if ev.get("window") else d
    if ev.get("window"):
        return date.fromisoformat(ev["window"]["start"]), date.fromisoformat(ev["window"]["end"])
    return None


def _in_break(data: dict, d: date) -> bool:
    return any(date.fromisoformat(b["start"]) <= d <= date.fromisoformat(b["end"])
               for b in data["semester"]["breaks"])


# ---------------------------------------------------------------------------
# Where the rhythm comes from
# ---------------------------------------------------------------------------

def syllabus_rule(course: dict) -> dict | None:
    """Read 'every N weeks on <weekday>' from the course's recurring quiz rule."""
    for r in course.get("recurring", []):
        if r.get("type") != "quiz":
            continue
        text = r.get("rule", "").lower()
        m = re.search(r"every\s+(\d+|one|two|three|four)?\s*weeks?\s+on\s+(monday|tuesday|wednesday|thursday|friday)", text)
        if m:
            n = m.group(1) or "1"
            weeks = int(n) if n.isdigit() else NUMBER_WORDS[n]
            return {"interval": 7 * weeks, "weekday": WEEKDAYS[m.group(2)],
                    "source": f"Syllabus: “{r['rule']}”"}
    return None


def confirmed_quizzes(course: dict) -> list[tuple[date, dict]]:
    out = []
    for e in course["events"]:
        if (e["type"] == "quiz" and not e.get("estimated") and e.get("status") != "cancelled"
                and e.get("date") and e.get("date_precision") == "exact"):
            out.append((date.fromisoformat(e["date"]), e))
    return sorted(out, key=lambda x: x[0])


def learned_rule(course: dict) -> dict | None:
    """Infer the rhythm from confirmed quizzes: needs 2+ quizzes, a steady gap
    of 1 or 2 weeks, on the same weekday."""
    quizzes = confirmed_quizzes(course)
    if len(quizzes) < 2:
        return None
    gaps = {(b[0] - a[0]).days for a, b in zip(quizzes, quizzes[1:])}
    weekdays = {d.weekday() for d, _ in quizzes}
    if len(gaps) == 1 and gaps <= {7, 14} and len(weekdays) == 1:
        gap = gaps.pop()
        return {"interval": gap, "weekday": weekdays.pop(),
                "source": f"Learned from {len(quizzes)} announced quizzes "
                          f"(every {gap // 7} week{'s' if gap > 7 else ''} on {WEEKDAY_NAMES[quizzes[0][0].weekday()]})"}
    return None


# ---------------------------------------------------------------------------
# Building the estimates
# ---------------------------------------------------------------------------

def _exam_weeks(course: dict) -> list[tuple[date, date]]:
    """Mon-Sun ranges of weeks that hold an exam for this course."""
    weeks = []
    for e in course["events"]:
        if e["type"] in ("exam", "final_exam") and e.get("status") != "cancelled":
            span = _span(e)
            if span:
                monday = span[0] - timedelta(days=span[0].weekday())
                weeks.append((monday, monday + timedelta(days=6)))
    return weeks


def refresh(data: dict, today: date, course_id: str | None = None) -> int:
    """Rebuild estimated quizzes (for one course, or all). Returns how many exist.
    `today` is kept for callers; estimates cover the whole semester."""
    sem = data["semester"]
    first_day, last_day = date.fromisoformat(sem["start"]), date.fromisoformat(sem["end"])
    total = 0

    for course in data["courses"]:
        if course_id and course["id"] != course_id:
            continue
        course["events"] = [e for e in course["events"] if not e.get("estimated")]
        rule = syllabus_rule(course) or learned_rule(course)
        if not rule:
            continue

        confirmed = confirmed_quizzes(course)
        exam_weeks = _exam_weeks(course)
        # No quizzes are guessed on or after the final exam (an early final ends the course's quizzes).
        finals = [_span(e)[0] for e in course["events"]
                  if e["type"] == "final_exam" and e.get("status") != "cancelled" and _span(e)]
        course_end = min([last_day] + [f - timedelta(days=1) for f in finals])
        if confirmed:
            anchor_day, anchor_ev = confirmed[-1]
            n = (_number(anchor_ev["title"]) or len(confirmed)) + 1
            d = anchor_day + timedelta(days=rule["interval"])
            basis = f"{rule['source']}; anchored to {anchor_ev['title']} on {anchor_day:%b %d}"
        else:
            # No quiz yet: assume the first one is in week 2 on the rule's weekday.
            week2 = first_day + timedelta(days=7)
            d = week2 + timedelta(days=(rule["weekday"] - week2.weekday()) % 7)
            n = 1
            basis = f"{rule['source']}; first quiz assumed in week 2"

        while d <= course_end:
            slot = d
            while _in_break(data, slot):              # Thanksgiving etc.: same weekday after the break
                slot += timedelta(days=7)
            in_exam_week = any(a <= slot <= b for a, b in exam_weeks)
            near_confirmed = any(abs((slot - c).days) <= 3 for c, _ in confirmed)
            if slot <= course_end and not in_exam_week and not near_confirmed:
                # Past estimates are kept too: they mark where earlier quizzes probably were,
                # which "what does the next quiz cover?" needs, and a late announcement can confirm them.
                course["events"].append({
                    "id": f"{course['id']}-est-quiz-{n}", "course": course["id"], "type": "quiz",
                    "title": f"Quiz {n}", "date": slot.isoformat(), "time": None,
                    "date_precision": "estimated", "estimated": True, "window": None, "week": None,
                    "grading_component": "quizzes", "weight": None, "weight_derived": False,
                    "topics": [], "source": {"file": "estimate", "text": basis},
                    "notes": "Estimated, not announced yet. An announcement will confirm or move it."})
                total += 1
                n += 1
            d = slot + timedelta(days=rule["interval"])
    return total
