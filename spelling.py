"""
Spelling fixes before an announcement is read.

People type fast: "quizz", "Novmber", "nxt tues", "mid-term", "Reinforcement Learing".
Before the reader looks for courses, types, dates and topics, each word that is close to a
word the reader depends on is corrected:

  1. short forms  -> full words   ("tues" -> "Tuesday", "nxt" -> "next", "mid-term" -> "midterm")
  2. near misses  -> known words  (edit similarity >= 0.84 with the same first letter, words of 4+
     letters only), where "known words" are days, months, assessment words, course names and
     every word of the course's syllabus topics.

Numbers, course codes and short words are never changed, and a word that is already known stays.
"""

from __future__ import annotations

import difflib
import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).parent

SHORT = {
    "tues": "Tuesday", "tue": "Tuesday", "thurs": "Thursday", "thur": "Thursday", "thu": "Thursday",
    "wed": "Wednesday", "mon": "Monday", "fri": "Friday", "nxt": "next", "tmrw": "tomorrow",
    "tmr": "tomorrow", "lec": "lecture", "quizz": "quiz", "quizzes": "quizzes", "wk": "week",
}
CORE = """monday tuesday wednesday thursday friday saturday sunday january february march april may june july
august september october november december sept quiz quizzes exam exams midterm final test project presentation
presentations proposal deliverable homework assignment lecture lectures class classes next tomorrow today week
covers covering cover includes include review material materials topics topic chapter chapters notes note
reminder scheduled moved postponed cancelled canceled rescheduled due algorithms compiler compilers artificial
intelligence programming languages capstone racket please students everyone hello dear study""".split()
COMMON = set("""about after again also and are because been before being between both but can come could
did does doing done each even ever every from good great have here into just know last like make many more
most much must need never only other over people same should since some still such take than that their them
then there these they thing think this those through time under until very want well were what when where
which while will with without work would your will happen happening place note quick ready held about\nnot now new the you all any our its was has had may per one two out see get got off yet day fun lab""".split())


@lru_cache(maxsize=1)
def english() -> frozenset[str]:
    """Correctly spelled words: every word seen at least twice in the 16 labeled syllabi
    (about 3,000 lines of real course writing). These are never "corrected"."""
    seen: Counter = Counter()
    try:
        for line in (HERE / "labeled_syllabus_lines.jsonl").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            seen.update(w.lower() for w in re.findall(r"[A-Za-z]+", row.get("line", "")))
    except (OSError, ValueError):
        pass
    return frozenset(w for w, n in seen.items() if n >= 2) | COMMON


def _is_word(low: str, known: set[str]) -> bool:
    """Known as it is, or a known word plus an ending (weeks, included, covering)."""
    if low in known:
        return True
    for end in ("s", "es", "ed", "d", "ing", "ly"):
        if low.endswith(end) and (low[:-len(end)] in known or low[:-len(end)] + "e" in known):
            return True
    return False


def _vocab(data: dict | None) -> list[str]:
    words = set(CORE)
    for c in (data or {}).get("courses", []):
        for item in c.get("schedule", []):
            words.update(w.lower() for w in re.findall(r"[A-Za-z]{4,}", item.get("topic", "")))
        words.update(w.lower() for w in re.findall(r"[A-Za-z]{4,}", c.get("title", "")))
    return sorted(words)


def _one_edit(a: str, b: str) -> bool:
    """True when b is a with one letter dropped, added, changed, or two neighbours swapped."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1
                                  and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    short, long_ = sorted((a, b), key=len)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


def _two_edits(a: str, b: str) -> bool:
    return any(_one_edit(a[:i] + a[i + 1:], b) or _one_edit(a[:i] + a[i + 1:i + 2] + a[i] + a[i + 2:], b)
               for i in range(len(a)))


def _case_like(new: str, old: str) -> str:
    if old.isupper():
        return new.upper()
    if old[:1].isupper():
        return new[:1].upper() + new[1:]
    return new.lower() if not new[:1].isupper() or old.islower() else new


def fix(text: str, data: dict | None = None) -> str:
    vocab = _vocab(data)
    known = set(vocab) | english()
    text = re.sub(r"\bmid[\s-]term\b", lambda m: _case_like("midterm", m.group(0)), text, flags=re.I)

    def repl(m: re.Match) -> str:
        w = m.group(0)
        low = w.lower()
        if low in SHORT:
            return _case_like(SHORT[low], w)
        if len(w) < 3 or _is_word(low, known) or w.isupper():
            return w
        # Words the reader depends on most (quiz, exam, next, class, days, months): one slip
        # ("qiz", "eam", "nxet") or, for long words, two ("modnay", "friady").
        near = [c for c in CORE if c[0] == low[0] and (_one_edit(low, c) or (len(c) >= 6 and _two_edits(low, c)))]
        if near:
            return _case_like(min(near, key=lambda c: abs(len(c) - len(low))), w)
        if len(w) < 4:
            return w
        cands = [c for c in difflib.get_close_matches(low, vocab, n=3, cutoff=0.84) if c[0] == low[0]]
        cands = cands or [c for c in vocab if len(low) >= 5 and c[0] == low[0] and _one_edit(low, c)]
        return _case_like(cands[0], w) if cands else w

    return re.sub(r"(?<!\w)[A-Za-z]+(?!\w*\d)", repl, text)
