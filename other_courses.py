"""
Syllentra - course data for announcements from OTHER students' courses.

The announcement reader needs the course's syllabus data (meeting days, events,
topic schedule). For our own courses that is syllaplan_fall2026.json. For posts a
classmate forwards from a course we don't take, the course comes from the answer
keys we already wrote: answer_key_heldout.json (Fall 2026 courses only) and
answer_key_extra.json (Alex's and Ergi's courses).

A post is read with a data set that holds ONLY that student's course(s), the way the
app would see it for that student. These courses never enter Anatoly's calendar.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

BASE = Path(__file__).parent
OWN = BASE / "syllaplan_fall2026.json"
KEYS = [BASE / "answer_key_extra.json", BASE / "answer_key_heldout.json"]
SEMESTER = "Fall 2026"


def available() -> dict[str, dict]:
    """Every Fall 2026 course we can read posts for: id -> course record."""
    out = {}
    for path in KEYS:
        if not path.exists():
            continue
        for c in json.loads(path.read_text(encoding="utf-8"))["courses"]:
            if c.get("semester", SEMESTER).startswith(SEMESTER) and c.get("meetings") is not None:
                out[c["id"]] = c
    for c in json.loads(OWN.read_text(encoding="utf-8"))["courses"]:
        out[c["id"]] = c
    return out


def data_for(course_ids: list[str]) -> dict:
    """A data set shaped like syllaplan_fall2026.json, holding only these courses."""
    own = json.loads(OWN.read_text(encoding="utf-8"))
    courses = available()
    missing = [c for c in course_ids if c not in courses]
    if missing:
        raise KeyError(f"No syllabus data for {missing}. Add the course's syllabus and answer key first.")
    data = {k: v for k, v in own.items() if k != "courses"}
    data["courses"] = []
    for cid in course_ids:
        c = copy.deepcopy(courses[cid])
        c.setdefault("events", [])
        c.setdefault("schedule", [])
        c.setdefault("recurring", [])
        for g in c.get("grading", []):
            g.pop("tracked", None)
        data["courses"].append(c)
    return data


def by_instructor(name: str) -> list[str]:
    """Course ids taught by the author of a post. Surname must match; when the author line also
    has a first name, it must match too ("Janghoon Yang" is not "Yi Yang")."""
    words = set(name.lower().replace("(", " ").replace(")", " ").split())
    out = []
    for cid, c in available().items():
        parts = (c.get("instructor") or "").split(";")[0].lower().split()
        if not parts or parts[-1] not in words:
            continue
        others = words - {parts[-1], "he/him", "she/her", "they/them", "dr.", "dr", "prof.", "prof"}
        if len(parts) > 1 and others and parts[0] not in others:
            continue
        out.append(cid)
    return out


if __name__ == "__main__":
    for cid, c in sorted(available().items()):
        print(f"{cid:<22} {c['code']:<10} {c.get('instructor', '')}")
