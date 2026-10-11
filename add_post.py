"""
Syllentra - add a NEW announcement to the held-out test set.

The honest score of the announcement reader comes from posts it has never seen,
scored on their FIRST run, before anyone changes the code. This script does that
in one go:

  1. saves the post to samples/heldout/ (before anything is run on it),
  2. picks the course data (your course, or a classmate's course we have a syllabus key for),
  3. runs the reader ONCE, as of the day the post was published,
  4. asks you to confirm or correct each field, and records the first-run score.

Run:
    python add_post.py post.txt          # a saved post
    python add_post.py                   # paste the post, then type END on its own line
    python add_post.py post.txt --course CMPSC445-FA26
Then:
    python evaluate_posts.py             # see the first-run score by professor

Rules: only add posts you are allowed to share; leave out students' names.
Don't fix the code for a post until AFTER it is recorded here.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from datetime import date
from pathlib import Path

import estimates
import other_courses as oc
import post_parser as pp

BASE = Path(__file__).parent
TESTS = BASE / "announcement_tests.json"
HELDOUT = BASE / "samples" / "heldout"
FIELDS = ["course", "event_type", "date", "time", "topics", "matched_event"]


def ask(prompt: str, default: str = "") -> str:
    try:
        ans = input(prompt).strip()
    except EOFError:
        ans = ""
    return ans or default


def read_text(path: str | None) -> str:
    if path:
        return Path(path).read_text(encoding="utf-8")
    print("Paste the whole post (author line, 'Posted ...' line, title, text). Type END on its own line:")
    lines = []
    for line in sys.stdin:
        if line.strip() == "END":
            break
        lines.append(line.rstrip("\n"))
    return "\n".join(lines)


def slug(author: str | None, title: str | None, posted: date | None) -> str:
    who = (author or "unknown").split()[-1:] or ["unknown"]
    words = re.findall(r"[a-z0-9]+", (title or "post").lower())[:4]
    day = posted.strftime("%m%d") if posted else "nodate"
    return "-".join([who[0].lower(), day] + words)


def choose_courses(author: str | None, forced: str | None, accept: bool) -> list[str]:
    if forced:
        return [forced]
    cands = oc.by_instructor(author or "")
    if len(cands) == 1 or (cands and accept):
        return cands[:1]
    avail = oc.available()
    print("\nWhich course is this post from?")
    options = cands or sorted(avail)
    for i, cid in enumerate(options, 1):
        print(f"  {i}. {cid:<22} {avail[cid]['code']:<10} {avail[cid].get('instructor', '')}")
    pick = ask("Number (or a course id): ", "1")
    return [options[int(pick) - 1]] if pick.isdigit() else [pick]


def as_fields(item: pp.DetectedItem) -> dict:
    r = item.result
    return {"kind": "assessment", "course": r.course, "event_type": r.event_type, "date": r.date,
            "time": r.time, "topics": list(r.topics), "matched_event": r.matched_event}


def check_item(got: dict, course: dict, accept: bool) -> tuple[dict, int]:
    """Show each field; Enter = correct, or type the right value. Returns (expected, correct)."""
    if accept:
        return dict(got), len(FIELDS)
    exp, ok = dict(got), 0
    print("  For each field: press Enter if it's right, or type the correct value ('-' = none).")
    for f in FIELDS:
        shown = ", ".join(got[f]) if f == "topics" else got[f]
        if f == "matched_event":
            print("    Events in this course:")
            for e in course["events"]:
                print(f"      {e['id']:<34} {e.get('date') or (e.get('window') or {}).get('start') or 'no date'}"
                      f"{'  (estimate)' if e.get('estimated') else ''}")
            print("      (- = a new event, not in the list)")
        ans = ask(f"    {f:<14} {shown!s:<40} ")
        if not ans:
            ok += 1
            continue
        value = None if ans == "-" else ans
        if f == "topics":
            value = [] if ans == "-" else [t.strip() for t in ans.split(",") if t.strip()]
        exp[f] = value
    return exp, ok


def main() -> None:
    ap_ = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap_.add_argument("file", nargs="?")
    ap_.add_argument("--course", help="course id (see: python other_courses.py)")
    ap_.add_argument("--id", help="name for this test")
    ap_.add_argument("--accept", action="store_true", help="accept every field as correct (no questions)")
    args = ap_.parse_args()

    text = read_text(args.file)
    author, posted, title, _ = pp.read_header(text, 2026)
    day = posted.date() if posted else date.fromisoformat(ask("Posted on (YYYY-MM-DD): "))
    test_id = args.id or slug(author, title, posted.date() if posted else day)

    tests = json.loads(TESTS.read_text(encoding="utf-8"))
    if any(t["id"] == test_id for t in tests["tests"]):
        sys.exit(f"'{test_id}' is already in the test set.")

    # 1. save first
    HELDOUT.mkdir(parents=True, exist_ok=True)
    path = HELDOUT / f"{test_id}.txt"
    path.write_text(text.strip() + "\n", encoding="utf-8")

    # 2. course data
    courses = choose_courses(author, args.course, args.accept)
    own = json.loads((BASE / "syllaplan_fall2026.json").read_text(encoding="utf-8"))
    mine = all(c in {x["id"] for x in own["courses"]} for c in courses)
    data = own if mine else oc.data_for(courses)
    data = copy.deepcopy(data)
    estimates.refresh(data, day)

    # 3. one run
    reading = pp.read_post(text, data, day)
    items = [i for i in reading.items if i.kind == "assessment"]
    print(f"\n{test_id}: {author or 'unknown author'}, posted {day:%a %b %d}, read with {', '.join(courses)}")
    print(f"The reader found {len(items)} item(s).")

    # 4. score
    expected, correct, total = [], 0, 0
    for n, item in enumerate(items, 1):
        got = as_fields(item)
        print(f"\nItem {n}: {got['event_type']} on {got['date']} ({item.result.intent})")
        course = next((c for c in data["courses"] if c["id"] == got["course"]), data["courses"][0])
        real = args.accept or ask("  Is this a real quiz/exam/project/presentation in the post? [Y/n] ", "y").lower() != "n"
        total += len(FIELDS)
        if not real:
            continue                                   # an extra item: all of its fields count as wrong
        exp, ok = check_item(got, course, args.accept)
        expected.append(exp)
        correct += ok
    while not args.accept and ask("\nDid it MISS an item in this post? [y/N] ", "n").lower() == "y":
        miss = {"kind": "assessment", "course": courses[0]}
        for f in FIELDS[1:]:
            v = ask(f"    {f}: ")
            miss[f] = ([t.strip() for t in v.split(",") if t.strip()] if f == "topics" else (v or None))
        expected.append(miss)
        total += len(FIELDS)

    test = {"id": test_id, "file": str(path.relative_to(BASE)).replace("\\", "/"), "author": author,
            "course": ", ".join(courses), "source": "Canvas announcement", "expected": expected,
            "split": "heldout", "first_seen": {"date": day.isoformat(), "fields_correct": correct,
                                               "fields_total": total}}
    if not mine:
        test["data"] = {"courses": courses}
    tests["tests"].append(test)
    TESTS.write_text(json.dumps(tests, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\nRecorded: {correct}/{total} fields correct on the first run. Saved as {test['file']}.")
    print("Run `python evaluate_posts.py` for the totals by professor.")


if __name__ == "__main__":
    main()
