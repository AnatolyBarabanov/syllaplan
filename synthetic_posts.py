"""
Generated announcements: extra TRAINING data for the word tagger and a STRESS TEST for the
announcement reader.

Real announcements are few (we have about 20 posts). So we write announcements the way
professors and students write them, filled with real course names, syllabus topics, dates
and times. Because we put each piece in ourselves, we know the right answer (the tags of every
word, and the course / type / date / time / topics the reader should find).

Two separate sets of sentence patterns:
  TRAIN_PATTERNS  -> labeled sentences added to the HMM's training data (low weight)
  TEST_PATTERNS   -> whole posts used only to test the reader; their sentence structure never
                     appears in training, so the test checks new phrasings, not memorized ones

Generated text is cleaner than real posts, so these numbers are optimistic; the honest numbers
are still the real posts in announcement_tests.json.

Three sets of sentence patterns: TRAIN (HMM labels), DEV (find and fix mistakes), TEST (scored
only before and after the fixes; its mistakes are never looked at).

Run:  python synthetic_posts.py                 (reader score on 200 generated TEST posts)
      python synthetic_posts.py --messy         (same, with typos, short forms and no capitals)
      python synthetic_posts.py --dev --misses  (DEV posts, with the mistakes listed)
      python synthetic_posts.py --sample        (print a few generated posts)
"""

from __future__ import annotations

import copy
import json
import random
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import estimates
import post_parser as pp
import syllabus_augment as sa
from tagging import from_brackets

BASE = Path(__file__).parent
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
CODE = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}
TYPES = {   # what is written -> event type the reader should report
    "quiz": ["quiz", "Quiz", "short quiz", "in-class quiz"],
    "exam": ["midterm", "midterm exam", "Midterm Exam", "exam"],
    "final_exam": ["final exam", "Final Exam"],
}
TIMES = [("at 2 pm", "14:00"), ("at 10:30am", "10:30"), ("from 11:15am to 12:05pm", "11:15"), ("at 9:00 AM", "09:00")]

TRAIN_PATTERNS = [
    "[{course}|COURSE] [{type}|TYPE] [{date}|DATE] on [{t1}|TOPIC].",
    "We will have a [{type}|TYPE] [{date}|DATE] covering [{t1}|TOPIC] and [{t2}|TOPIC].",
    "Reminder: the [{type}|TYPE] for [{course}|COURSE] is [{date}|DATE].",
    "The [{course}|COURSE] [{type}|TYPE] will cover [{t1}|TOPIC] and will be held [{date}|DATE].",
    "There is a [{type}|TYPE] in [{course}|COURSE] [{date}|DATE] [{time}|TIME].",
    "Our [{type}|TYPE] is [{date}|DATE]. It covers [{t1}|TOPIC].",
]
# DEV patterns: used to find and fix the reader's mistakes.
DEV_PATTERNS = [
    "Heads up everyone - {course} {type} is happening {date} {time}. Material: {t1}.",
    "Please note that {date} we have the {type} for {course}; it covers {t1} and {t2}.",
    "{course}: be ready for a {type} {date}! Study {t1}.",
    "Hello class,\nJust a quick note about {course}.\nThe {type} will take place {date} {time}.\nIt includes {t1} and {t2}.\nGood luck!",
    "{type} on {t1} - {date}, {course}",
    "Dear students, for {course} there will be a {type} {date}. Please review {t1}.",
]
# TEST patterns: written before any fix, scored only at the start and at the end, never debugged.
TEST_PATTERNS = [
    "Quick reminder that the {type} in {course} is scheduled for {date} {time}. Topics: {t1}, {t2}.",
    "{course} update\nWe'll do the {type} {date}.\nCovered material: {t1} and {t2}.\nSee you in class.",
    "Don't forget - {type} {date} for {course} ({t1}).",
    "For {course}, the upcoming {type} ({date}) will be about {t1}.",
    "Good afternoon! The {course} {type} is set for {date} {time} and will test {t1}.",
]


def _date_phrase(rng: random.Random, today: date, meet_days: list[int]) -> tuple[str, date]:
    """A way of writing a day after `today`, and the day it means."""
    def coming(wd: int) -> date:
        return today + timedelta(days=(wd - today.weekday()) % 7 or 7)
    kind = rng.choice(["abs1", "abs2", "abs3", "next_class", "tomorrow", "weekday", "next_weekday"])
    if kind == "next_class" and meet_days:
        d = min(coming(w) for w in meet_days)
        return rng.choice(["next class", "in the next class", "next lecture"]), d
    if kind == "tomorrow":
        return "tomorrow", today + timedelta(days=1)
    if kind == "weekday":
        wd = rng.randrange(5)
        d = coming(wd)
        return rng.choice([f"on {DAYS[wd]}", f"this {DAYS[wd]}" if d - today < timedelta(days=7 - today.weekday()) else f"on {DAYS[wd]}"]), d
    if kind == "next_weekday":
        wd = rng.randrange(today.weekday() + 1) if today.weekday() > 0 else 0
        d = coming(wd)                                   # day already passed this week: "next X" is unambiguous
        return f"next {DAYS[wd]}", d
    d = today + timedelta(days=rng.randint(2, 20))
    while d.weekday() > 4:
        d += timedelta(days=1)
    if kind == "abs1":
        return f"on {d:%b} {d.day}", d
    if kind == "abs2":
        return f"on {DAYS[d.weekday()]}, {d:%B} {d.day}", d
    return f"on {d.month}/{d.day}", d


def _phrases(c: dict) -> list[str]:
    return [t for t in sa.topic_phrases(c) if t.count("(") == t.count(")")]


def _course_bits(rng: random.Random, data: dict):
    # courses that have quizzes or exams (the capstone has only project deliverables)
    courses = [c for c in data["courses"] if len(_phrases(c)) > 1
               and any(e["type"] in ("quiz", "exam", "final_exam") for e in c["events"])]
    c = rng.choice(courses)
    t1, t2 = rng.sample(_phrases(c), 2)
    meet = sorted({CODE[d] for m in c["meetings"] for d in m["days"]})
    return c, t1, t2, meet


def _today(rng: random.Random) -> date:
    d = date(2026, 9, 1) + timedelta(days=rng.randint(0, 75))
    while d.weekday() > 4:
        d += timedelta(days=1)
    return d


def training_sentences(data: dict, n: int = 300, seed: int = 1) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        c, t1, t2, meet = _course_bits(rng, data)
        today = _today(rng)
        etype = rng.choice(list(TYPES))
        dphrase, _ = _date_phrase(rng, today, meet)
        tphrase, _ = rng.choice(TIMES)
        marked = rng.choice(TRAIN_PATTERNS).format(course=rng.choice(sa.course_names(c)), type=rng.choice(TYPES[etype]),
                                                   date=dphrase, time=tphrase, t1=t1, t2=t2)
        text, tokens, tags = from_brackets(marked)
        rows.append({"id": f"gen-train#{i + 1}", "group": "gen-train", "text": text, "tokens": tokens, "tags": tags,
                     "labeled_by": "generated"})
    return rows


def test_posts(data: dict, n: int = 200, seed: int = 7, patterns: list[str] | None = None) -> list[dict]:
    rng = random.Random(seed)
    patterns = patterns or TEST_PATTERNS
    out = []
    for i in range(n):
        c, t1, t2, meet = _course_bits(rng, data)
        today = _today(rng)
        etype = rng.choice(list(TYPES))
        dphrase, d = _date_phrase(rng, today, meet)
        use_time = rng.random() < 0.4
        tphrase, tval = rng.choice(TIMES) if use_time else ("", None)
        pat = rng.choice(patterns)
        text = pat.format(course=rng.choice(sa.course_names(c)), type=rng.choice(TYPES[etype]), date=dphrase,
                          time=tphrase, t1=t1, t2=t2).replace(" .", ".").replace("  ", " ")
        topics = [t1] + ([t2] if "{t2}" in pat else [])
        out.append({"id": f"gen-test#{i + 1}", "today": today.isoformat(), "text": text,
                    "expected": {"course": c["id"], "event_type": etype, "date": d.isoformat(),
                                 "time": tval if "{time}" in pat else None, "topics": topics}})
    return out


ABBREV = {"tuesday": ["tues", "tue"], "thursday": ["thurs", "thu"], "wednesday": ["wed"], "monday": ["mon"],
          "friday": ["fri"], "next": ["nxt"], "tomorrow": ["tmrw", "tomorow"], "midterm": ["mid-term", "mid term"],
          "quiz": ["quizz"], "lecture": ["lec"], "class": ["clas"]}
KEEP = re.compile(r"\d|^[A-Z]{2,}$")      # numbers and codes are left alone


def _typo(word: str, rng: random.Random) -> str:
    """One keyboard slip: swap, drop or double a letter (never the first letter)."""
    if len(word) < 4:
        return word
    i = rng.randrange(1, len(word) - 1)
    kind = rng.choice(["swap", "drop", "double"])
    if kind == "swap":
        return word[:i] + word[i + 1] + word[i] + word[i + 2:]
    if kind == "drop":
        return word[:i] + word[i + 1:]
    return word[:i] + word[i] + word[i:]


def messy(text: str, rng: random.Random, rate: float = 0.12) -> str:
    """How people really type: lowercase, no final punctuation, short forms and typos.
    The meaning (course, type, date, time, topics) stays the same."""
    def fix(m: re.Match) -> str:
        w = m.group(0)
        low = w.lower()
        if KEEP.search(w):
            return w
        if low in ABBREV and rng.random() < 0.5:
            return rng.choice(ABBREV[low])
        if rng.random() < rate:
            return _typo(w, rng)
        return w
    out = re.sub(r"[A-Za-z]+", fix, text)
    if rng.random() < 0.5:
        out = out.lower()
    if rng.random() < 0.5:
        out = re.sub(r"[.!]+(\s|$)", r"\1", out)
    return out


def messy_posts(data: dict, n: int = 200, seed: int = 21, patterns: list[str] | None = None) -> list[dict]:
    rng = random.Random(seed + 1000)
    posts = test_posts(data, n, seed, patterns or TEST_PATTERNS)
    for p in posts:
        p["clean"] = p["text"]
        p["text"] = messy(p["text"], rng)
    return posts


def _topic_hit(want: str, got: list[str]) -> bool:
    w = want.lower()
    return any(w in g.lower() or g.lower() in w for g in got)


def score_reader(data: dict, posts: list[dict]) -> dict:
    n = len(posts)
    ok = {f: 0 for f in ("found", "course", "event_type", "date", "time", "topics", "all")}
    misses = []
    for p in posts:
        today = date.fromisoformat(p["today"])
        d = copy.deepcopy(data)
        estimates.refresh(d, today)
        items = [i.result for i in pp.read_post(p["text"], d, today).items if i.kind == "assessment"]
        e = p["expected"]
        r = next((x for x in items if x.date == e["date"]), items[0] if items else None)
        if r is None:
            misses.append((p, "nothing found"))
            continue
        ok["found"] += 1
        checks = {"course": r.course == e["course"], "event_type": r.event_type == e["event_type"],
                  "date": r.date == e["date"], "time": (r.time == e["time"]) if e["time"] else True,
                  "topics": all(_topic_hit(t, r.topics or []) for t in e["topics"])}
        for f, v in checks.items():
            ok[f] += v
        ok["all"] += all(checks.values())
        if not all(checks.values()):
            misses.append((p, {f: (getattr(r, f), e[f]) for f, v in checks.items() if not v}))
    return {"n": n, "ok": ok, "misses": misses}


def main() -> None:
    data = json.loads((BASE / "syllaplan_fall2026.json").read_text(encoding="utf-8"))
    dev = "--dev" in sys.argv
    if "--messy" in sys.argv:          # same TEST/DEV split, new posts with typos and short forms
        posts = messy_posts(data, seed=31 if dev else 21, patterns=DEV_PATTERNS if dev else TEST_PATTERNS)
    else:
        posts = test_posts(data, seed=11 if dev else 7, patterns=DEV_PATTERNS if dev else TEST_PATTERNS)
    if "--sample" in sys.argv:
        for p in posts[:8]:
            print(p["today"], "|", p["text"].replace("\n", " / "), "\n   ->", p["expected"])
        return
    res = score_reader(data, posts)
    n, ok = res["n"], res["ok"]
    print(f"Reader on {n} generated {'messy ' if '--messy' in sys.argv else ''}{'DEV' if dev else 'TEST'} posts:")
    for f in ("found", "course", "event_type", "date", "time", "topics", "all"):
        print(f"  {f:<11} {ok[f]}/{n} ({ok[f] / n:.0%})")
    if "--misses" in sys.argv and dev:              # only the dev set is ever debugged
        for p, why in res["misses"][:40]:
            print(" ", p["today"], "|", p["text"].replace("\n", " / ")[:110], "\n     ", why)


if __name__ == "__main__":
    main()
