"""
SyllaPlan - evaluate the announcement reader on real posts.

Each test post is read the way a student would have seen it: the course data
and estimated quizzes are rebuilt as of the day the post was published.

Run:  python evaluate_posts.py
Add new posts to announcement_tests.json (text file + expected items) to grow the test set.
"""

from __future__ import annotations

import copy
import json
import re
from datetime import date
from pathlib import Path

import estimates
import other_courses
import post_parser as pp

BASE = Path(__file__).parent
FIELDS = ["course", "event_type", "date", "time", "topics", "matched_event"]


def as_dict(item: pp.DetectedItem) -> dict:
    if item.kind == "class_change":
        return {"kind": "class_change", "course": item.change["course"], "date": item.change["date"]}
    r = item.result
    return {"kind": "assessment", "course": r.course, "event_type": r.event_type, "date": r.date,
            "time": r.time, "topics": r.topics, "matched_event": r.matched_event}


def key(d: dict) -> tuple:
    return (d["kind"], d.get("event_type"), d["date"])


def main() -> None:
    base = json.loads((BASE / "syllaplan_fall2026.json").read_text(encoding="utf-8"))
    tests = json.loads((BASE / "announcement_tests.json").read_text(encoding="utf-8"))["tests"]
    tp = fp = fn = 0
    field_ok = {f: 0 for f in FIELDS}
    field_n = {f: 0 for f in FIELDS}

    for t in tests:
        text = (BASE / t["file"]).read_text(encoding="utf-8") if "file" in t else t["text"]
        year = date.fromisoformat(base["semester"]["start"]).year
        _, posted, _, _ = pp.read_header(text, year)
        day = posted.date() if posted else date.fromisoformat(t["today"])
        data = copy.deepcopy(other_courses.data_for(t["data"]["courses"]) if "data" in t else base)
        estimates.refresh(data, day)                       # what the student had that day
        got = [as_dict(i) for i in pp.read_post(text, data, day).items]
        exp = t["expected"]

        print(f"\n=== {t['id']} ({t.get('course', t.get('source'))}, {day:%b %d})")
        got_by_key = {key(g): g for g in got}
        for e in exp:
            g = got_by_key.pop(key(e), None)
            if g is None:
                fn += 1
                print(f"  MISSED   {e['kind']} {e.get('event_type', '')} {e['date']}")
                continue
            tp += 1
            wrong = []
            if e["kind"] == "assessment":
                for f in FIELDS:
                    field_n[f] += 1
                    same = sorted(g[f]) == sorted(e[f]) if f == "topics" else g[f] == e[f]
                    field_ok[f] += same
                    if not same:
                        wrong.append(f"{f}: got {g[f]!r}, expected {e[f]!r}")
            print(f"  {'OK      ' if not wrong else 'PARTIAL '} {e['kind']} {e.get('event_type', '')} {e['date']}")
            for w in wrong:
                print(f"           {w}")
        for g in got_by_key.values():
            fp += 1
            print(f"  EXTRA    {g['kind']} {g.get('event_type', '')} {g['date']}")

    print("\n--- Results ---")
    print(f"Items found:  precision {tp / max(tp + fp, 1):.0%}   recall {tp / max(tp + fn, 1):.0%}   "
          f"({tp} correct, {fp} extra, {fn} missed)")
    for f in FIELDS:
        if field_n[f]:
            print(f"  {f:<14} {field_ok[f] / field_n[f]:.0%}")
    print("\nNote: these posts were used during development; new posts give the honest number.")
    seen = [t for t in tests if t.get("first_seen")]
    if seen:
        ok = sum(t["first_seen"]["fields_correct"] for t in seen)
        n = sum(t["first_seen"]["fields_total"] for t in seen)
        print(f"\n--- Unseen posts, first run before any fix (the honest number) ---")
        for t in seen:
            fs = t["first_seen"]
            print(f"  {t['id']:<34} {fs['date']}  {fs['fields_correct']}/{fs['fields_total']} fields")
        by_prof: dict[str, list[int]] = {}
        for t in seen:
            text = (BASE / t["file"]).read_text(encoding="utf-8") if "file" in t else ""
            who = t.get("author") or pp.read_header(text, 2026)[0] or "unknown"
            who = re.sub(r"\s*\(.*?\)", "", who).strip()
            acc = by_prof.setdefault(who, [0, 0, 0])
            acc[0] += t["first_seen"]["fields_correct"]
            acc[1] += t["first_seen"]["fields_total"]
            acc[2] += 1
        print("  by professor:")
        for who, (c, tot, k) in sorted(by_prof.items(), key=lambda x: -x[1][2]):
            print(f"    {who:<24} {k} post(s)  {c}/{tot} fields ({c / tot:.0%})" if tot else f"    {who:<24} {k} post(s)")
        if n:
            print(f"  total: {ok}/{n} fields correct ({ok / n:.0%}) on {len(seen)} posts from {len(by_prof)} professors")
    coverage_checks(base)


def coverage_checks(base: dict) -> None:
    """Does 'topics since the last quiz' (from the syllabus) match what professors announced?"""
    import course_context as cc
    checks = json.loads((BASE / "announcement_tests.json").read_text(encoding="utf-8")).get("coverage_checks", [])
    if not checks:
        return
    print("\n--- Predicting what a quiz covers from the syllabus ---")
    hit = exp_n = pred_n = 0
    for chk in checks:
        data = copy.deepcopy(base)
        estimates.refresh(data, date.fromisoformat(chk["as_of"]))
        course = next(c for c in data["courses"] if c["id"] == chk["course"])
        p = cc.predict_coverage(data, course, date.fromisoformat(chk["date"]), chk["type"]) or {"topics": []}
        got, exp = set(p["topics"]), set(chk["expected"])
        hit += len(got & exp)
        exp_n += len(exp)
        pred_n += len(got)
        mark = "EXACT  " if got == exp else "PARTIAL" if got & exp else "WRONG  "
        print(f"  {mark} {chk['id']}: {len(got & exp)}/{len(exp)} topics  ({chk['evidence']})")
        if chk.get("assumption"):
            print(f"          assumes {chk['assumption']}")
    print(f"  topic precision {hit / max(pred_n, 1):.0%}, recall {hit / max(exp_n, 1):.0%} on {len(checks)} quizzes/exams")


if __name__ == "__main__":
    main()
