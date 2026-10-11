"""
Syllentra - training sentences generated from the syllabus ("distant supervision").

Hand-labeling announcements is slow. But the syllabus already lists every
topic of every course. So we take sentence PATTERNS seen in real
announcements and fill them with real syllabus topics, course names, event
types and dates. Because we inserted each piece ourselves, we know its tag:
the labels come for free.

    pattern:   "We will have a [{type}|TYPE] [{date}|DATE] on [{topic}|TOPIC]."
    filled:    "We will have a [quiz|TYPE] [next class|DATE] on [Hash Tables|TOPIC]."

The split of work:
    syllabus-generated sentences teach WHAT topics look like
    real announcements teach HOW professors write (dates, types, courses)

Generated sentences are cleaner than real ones, so they are used for TRAINING
ONLY - every score is measured on real announcements.

Run:  python syllabus_augment.py        (prints a sample)
"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path

import announcement_parser as ap
import course_context as cc
from tagging import from_brackets

BASE = Path(__file__).parent

# Patterns modeled on the team's real announcements and typed messages.
PATTERNS = [
    "We will have a [{type}|TYPE] [{date}|DATE] on [{topic}|TOPIC].",
    "We will have a [{type}|TYPE] in the [{date}|DATE]. Lectures included: [{topic}|TOPIC] and [{topic2}|TOPIC].",
    "[{type}|TYPE] [{date}|DATE] on [{topic}|TOPIC]",
    "[{type}|TYPE] [{date}|DATE] covering [{topic}|TOPIC] and [{topic2}|TOPIC]",
    "The coverage for this [{type}|TYPE] is [{topic}|TOPIC].",
    "Major coverage: [{topic}|TOPIC]",
    "[{topic}|TOPIC]",
    "[{course}|COURSE] [{type}|TYPE] [{date}|DATE] about [{topic}|TOPIC]",
    "The [{type}|TYPE] will cover [{topic}|TOPIC] and [{topic2}|TOPIC].",
    "Please review [{topic}|TOPIC] before the [{type}|TYPE] on [{date}|DATE].",
    "She said [{type}|TYPE] on [{topic}|TOPIC] [{date}|DATE]",
    "Make sure you understand [{topic}|TOPIC] for the [{type}|TYPE].",
    "[{type}|TYPE] in [{course}|COURSE] [{date}|DATE], topics: [{topic}|TOPIC], [{topic2}|TOPIC]",
    "Reminder: [{course}|COURSE] [{type}|TYPE] [{date}|DATE] covers [{topic}|TOPIC]",
    "The [{type}|TYPE] includes [{topic}|TOPIC].",
]
TYPES = ["quiz", "Quiz", "exam", "midterm", "test", "Quiz"]
DATES = ["next class", "next Tuesday", "Thursday", "Oct 14", "this Friday", "tomorrow", "next week",
         "next Wednesday", "Nov 4", "Monday", "Sept. 30 (Wednesday)", "next lecture"]


def course_names(course: dict) -> list[str]:
    num = re.search(r"\d{3}", course["code"]).group()
    names = [course["code"], num]
    names += [alias for alias, cid in ap.COURSE_ALIASES.items() if cid == course["id"]]
    return names


def topic_phrases(course: dict) -> list[str]:
    """Clean topic names from the schedule: whole topics and their parts
    ("Search Optimization - Genetic Algorithms" -> also "Genetic Algorithms").

    Kept out on purpose (found by testing on real announcements):
      * phrases containing "and", "&" or commas - they taught the model that "and"
        belongs inside a topic, so "genetic algorithms and CSPs" got glued together
      * phrases containing a course nickname ("Introduction to Compilers") - they
        made the course name itself look like a topic
    """
    nicknames = {a for a in ap.COURSE_ALIASES}
    out = []
    for t in cc.schedule_topics(course):
        for part in [t] + re.split(r"\s+-\s+|;|:|,|\band\b|&|/", t):
            part = part.strip(" ()")
            low = part.lower()
            if (len(part.split()) >= 2 and part not in out and not re.search(r"[\[\]|,;&]|\band\b", low)
                    and not any(re.search(rf"\b{re.escape(n)}\b", low) for n in nicknames)):
                out.append(part)
    return out


def generate(data: dict, n: int = 300, seed: int = 0) -> list[dict]:
    rng = random.Random(seed)
    # courses with quizzes or exams (the capstone's "topics" are project modules)
    courses = [c for c in data["courses"] if topic_phrases(c)
               and any(e["type"] in ("quiz", "exam", "final_exam") for e in c["events"])]
    rows = []
    for i in range(n):
        c = rng.choice(courses)
        topics = topic_phrases(c)
        t1, t2 = rng.sample(topics, 2) if len(topics) > 1 else (topics[0], topics[0])
        if rng.random() < 0.35:                       # people type in lowercase
            t1, t2 = t1.lower(), t2.lower()
        marked = rng.choice(PATTERNS).format(type=rng.choice(TYPES), date=rng.choice(DATES),
                                             course=rng.choice(course_names(c)), topic=t1, topic2=t2)
        text, tokens, tags = from_brackets(marked)
        rows.append({"id": f"syllabus-gen#{i + 1}", "group": "syllabus-gen", "text": text,
                     "tokens": tokens, "tags": tags, "labeled_by": "generated from syllabus"})
    return rows


def main() -> None:
    data = json.loads((BASE / "syllaplan_fall2026.json").read_text(encoding="utf-8"))
    rows = generate(data)
    n_topics = sum(len(topic_phrases(c)) for c in data["courses"])
    print(f"{len(rows)} generated sentences from {n_topics} syllabus topic phrases. Sample:")
    from tagging import to_brackets
    for r in rows[:8]:
        print("  ", to_brackets(r["tokens"], r["tags"]))


if __name__ == "__main__":
    main()
