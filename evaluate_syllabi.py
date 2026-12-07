"""
How well does the syllabus extractor (Alex) read syllabi it was not tuned on?

Runs interfaces.extract_syllabus on every syllabus in an answer key and compares:
  read       the extractor returned a course
  code       course code matches
  meetings   the class meetings (days + start + end) match exactly
  grading    grading weights found (each weight in the key matched once)
  dates      dates of deadlines found (exact dates, or start/end of a date range)

Run:  python evaluate_syllabi.py                       # TEST set (9 syllabi never used for labels or rules)
      python evaluate_syllabi.py answer_key_train2.json answer_key_extra.json syllaplan_fall2026.json
The split is described in EXTRACTOR_NOTES.md (answer_key_heldout.json still has all 17).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import interfaces

HERE = Path(__file__).parent


def _dates(events: list[dict]) -> set[str]:
    out = set()
    for e in events:
        if e.get("date"):
            out.add(e["date"])
        w = e.get("window") or {}
        for k in ("start", "end"):
            if w.get(k):
                out.add(w[k])
    return out


def _file_for(course: dict) -> Path | None:
    src = course.get("source_file") or ""
    if src and (HERE / src).exists():
        return HERE / src
    found = list((HERE / "syllabi").glob(course["id"][:8] + "*"))
    return found[0] if found else None


def score(key_file: str) -> dict:
    key = json.loads((HERE / key_file).read_text(encoding="utf-8"))
    t = dict(n=0, read=0, code=0, meet=0, g_key=0, g_hit=0, d_key=0, d_hit=0, d_extra=0)
    print(f"\n{key_file}")
    print(f"{'course':22} {'file':6} {'code':10} {'meetings':9} {'grading':8} {'dates':8} extra dates")
    for c in key["courses"]:
        t["n"] += 1
        p = _file_for(c)
        kd = _dates(c["events"])
        kw = sorted(round(g["weight"], 3) for g in c["grading"] if g.get("weight") is not None)
        t["g_key"] += len(kw)
        t["d_key"] += len(kd)
        got = interfaces.extract_syllabus(p.name, p.read_bytes()) if p else None
        if not got:
            print(f"{c['id']:22} {(p.suffix if p else '-'):6} not read")
            continue
        t["read"] += 1
        code_ok = (got.get("code") or "").replace(" ", "") == c["code"].replace(" ", "")
        meet_ok = ({(tuple(m["days"]), m["start"], m["end"]) for m in c["meetings"]}
                   == {(tuple(m["days"]), m["start"], m["end"]) for m in got.get("meetings", [])})
        left = [round(g["weight"], 3) for g in got.get("grading", []) if g.get("weight") is not None]
        hit = 0
        for w in kw:
            if w in left:
                left.remove(w)
                hit += 1
        gd = _dates(got.get("events", []))
        t["code"] += code_ok
        t["meet"] += meet_ok
        t["g_hit"] += hit
        t["d_hit"] += len(kd & gd)
        t["d_extra"] += len(gd - kd)
        print(f"{c['id']:22} {p.suffix:6} {'ok' if code_ok else got.get('code') or '-':10} {'ok' if meet_ok else 'no':9} "
              f"{hit}/{len(kw):<6} {len(kd & gd)}/{len(kd):<6} {len(gd - kd)}")
    pct = lambda a, b: f"{a}/{b} ({a / b:.0%})" if b else "-"
    print(f"\nRead {pct(t['read'], t['n'])} · code {pct(t['code'], t['n'])} · meetings {pct(t['meet'], t['n'])} · "
          f"grading {pct(t['g_hit'], t['g_key'])} · dates {pct(t['d_hit'], t['d_key'])} · extra dates {t['d_extra']}")
    return t


if __name__ == "__main__":
    for f in sys.argv[1:] or ["answer_key_test.json"]:
        score(f)
