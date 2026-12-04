"""
How good were Syllentra's quiz and exam dates BEFORE the professor announced them?

Replays every real post in announcement_tests.json in the order it was posted, the way the
app would see it. Just before each post is applied, it records the date the calendar showed
for that quiz or exam, then compares it with the date the post announced.

What the calendar showed comes from one of three places:
  syllabus date  the syllabus printed an exact date
  earlier post   an earlier announcement had already set the date (then it moved again)
  syllabus week  the syllabus gave a week or a date range
  estimate       no date anywhere: estimates.py guessed one (syllabus rule or learned rhythm)
  none           the item was not on the calendar at all (e.g. "Final Quiz 1" was new)

Run:  python evaluate_predictions.py
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from pathlib import Path

import post_parser as pp
import services as S
import store

HERE = Path(__file__).parent
TYPES = ("quiz", "exam", "final_exam")


def posts() -> list[dict]:
    """Real posts with a file and a posting date, oldest first."""
    out = []
    for t in json.loads((HERE / "announcement_tests.json").read_text(encoding="utf-8"))["tests"]:
        if not t.get("file"):
            continue
        text = (HERE / t["file"]).read_text(encoding="utf-8")
        _, posted, _, _ = pp.read_header(text, 2026)
        if posted is None:
            continue
        out.append({**t, "text": text, "posted": posted.date()})
    return sorted(out, key=lambda t: t["posted"])


def shown(state: dict, course: str, etype: str, event_id: str | None, announced: date) -> dict:
    """What the calendar showed for this quiz/exam before the post."""
    events = [e for c in state["data"]["courses"] if c["id"] == course for e in c["events"]]
    ev = next((e for e in events if e["id"] == event_id), None) if event_id else None
    if ev is None:
        # A new item: was there an estimate of the same kind within two weeks of the real date?
        near = [e for e in events if e.get("estimated") and e["type"] == etype and e.get("date")
                and abs((date.fromisoformat(e["date"]) - announced).days) <= 14
                and e.get("status") != "cancelled"]
        ev = min(near, key=lambda e: abs((date.fromisoformat(e["date"]) - announced).days)) if near else None
    if ev is None:
        return {"source": "none"}
    if ev.get("estimated"):
        return {"source": "estimate", "first": date.fromisoformat(ev["date"]), "last": date.fromisoformat(ev["date"]),
                "basis": (ev.get("source") or {}).get("text", "")}
    span = S.loader.event_span(ev)
    if span is None:
        return {"source": "none"}
    first, last = span
    changed = {h.get("event") for h in state["data"].get("history", [])}
    source = "earlier post" if ev["id"] in changed else "syllabus date" if first == last else "syllabus week"
    return {"source": source, "first": first, "last": last}


def main() -> None:
    state = store.default_state("Evaluation", sample_schedule=True)
    state["use_demo_date"] = True
    rows = []
    for t in posts():
        state["demo_today"] = t["posted"].isoformat()
        S.refresh_estimates(state)
        for e in t["expected"]:
            if e.get("kind", "assessment") != "assessment" or e.get("event_type") not in TYPES or not e.get("date"):
                continue
            real = date.fromisoformat(e["date"])
            s = shown(state, e["course"], e["event_type"], e.get("matched_event"), real)
            row = {"post": t["id"], "course": e["course"], "type": e["event_type"], "announced": real,
                   "posted": t["posted"], **s}
            if s["source"] != "none":
                off = 0 if s["first"] <= real <= s["last"] else min(abs((real - s["first"]).days), abs((real - s["last"]).days))
                row.update(off=off, same=(off == 0 and s["first"] == s["last"]), inside=off == 0)
            rows.append(row)
        # apply the post the way the app does (only what it is sure of)
        for item in S.read_announcement(state, t["text"]).items:
            if S.item_ready(item):
                S.apply_item(state, item, t["id"])

    print("Quiz and exam dates: what the calendar showed before the announcement\n")
    print(f"{'post':32} {'course':9} {'type':10} {'announced':10}  {'calendar showed':24} {'days off':>8}")
    for r in rows:
        if r["source"] == "none":
            showed = "not on the calendar"
            off = "-"
        else:
            showed = (f"{r['first']:%b %d}" if r["first"] == r["last"] else f"{r['first']:%b %d}-{r['last']:%b %d}") + f" ({r['source']})"
            off = str(r["off"])
        print(f"{r['post'][:32]:32} {r['course']:9} {r['type']:10} {r['announced']:%b %d}     {showed:24} {off:>8}")

    print("\nSummary")
    groups = defaultdict(list)
    for r in rows:
        groups[r["source"]].append(r)
        groups["all predicted"].append(r) if r["source"] != "none" else None
    print(f"{'source':16} {'items':>5} {'same day':>9} {'in range':>9} {'within 2 days':>14} {'avg days off':>13}")
    for name in ("syllabus date", "syllabus week", "estimate", "earlier post", "all predicted"):
        g = groups.get(name, [])
        if not g:
            continue
        n = len(g)
        print(f"{name:16} {n:5} {sum(r['same'] for r in g) / n:9.0%} {sum(r['inside'] for r in g) / n:9.0%} "
              f"{sum(r['off'] <= 2 for r in g) / n:14.0%} {sum(r['off'] for r in g) / n:13.1f}")
    none = len(groups.get("none", []))
    total = len(rows)
    print(f"\nNot on the calendar before the post: {none} of {total} "
          f"(items the syllabus never listed, e.g. the 441 final quizzes)")
    print("'in range' counts a syllabus week or date range that contains the real date.")


if __name__ == "__main__":
    main()
