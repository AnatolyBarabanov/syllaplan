"""
SyllaPlan - application services (the logic layer).

Every function takes the state dict and returns plain Python data (dicts,
lists, numbers, strings). The Streamlit UI calls these; a future web
backend (FastAPI) can expose the very same functions as JSON endpoints, so
switching UIs does not touch the logic.
"""

from __future__ import annotations

import json

from dataclasses import asdict
from datetime import date, datetime, time, timedelta

import loader
import course_context
import estimates
import hmm_tagger
import tagging
import post_parser
from announcement_parser import ParseResult
from changes import apply_change, apply_class_change, can_apply, undo_last
from interfaces import StudySession, schedule

PALETTE = ["#3B82F6", "#22C55E", "#F59E0B", "#EF4444", "#8B5CF6", "#14B8A6", "#EC4899"]
TYPE_LABELS = {"quiz": "Quiz", "exam": "Exam", "final_exam": "Final exam", "assignment": "Homework",
               "project_deliverable": "Project", "presentation": "Presentation"}


# ---------------------------------------------------------------------------
# Basics
# ---------------------------------------------------------------------------

def today_of(state: dict) -> date:
    """The real date, unless a fixed demo date is switched on in Settings (for the presentation)."""
    if state.get("use_demo_date") and state.get("demo_today"):
        return date.fromisoformat(state["demo_today"])
    return date.today()


def prefs_of(state: dict) -> loader.Preferences:
    p = state["prefs"]
    return loader.Preferences(day_start=loader.parse_time(p["day_start"]), day_end=loader.parse_time(p["day_end"]),
                              min_slot_minutes=p["min_slot_minutes"], buffer_minutes=p["buffer_minutes"])


def course_colors(state: dict) -> dict[str, str]:
    return {c["id"]: PALETTE[i % len(PALETTE)] for i, c in enumerate(state["data"]["courses"])}


def course_code(state: dict, course_id: str) -> str:
    return next((c["code"] for c in state["data"]["courses"] if c["id"] == course_id), course_id)


def week_days(day: date) -> list[date]:
    monday = day - timedelta(days=day.weekday())
    return [monday + timedelta(days=i) for i in range(7)]


def familiarity_multipliers(state: dict) -> dict[str, float]:
    """Familiarity 0 (new) .. 1 (know well) -> study-time multiplier 1.0 .. 0.4."""
    return {cid: round(1 - 0.6 * level, 2) for cid, level in state["familiarity"].items()}


def minutes(start: time, end: time) -> int:
    return (end.hour * 60 + end.minute) - (start.hour * 60 + start.minute)


def active_events(state: dict, start: date, end: date) -> list[dict]:
    return [e for e in loader.events_between(state["data"], start, end) if e.get("status") != "cancelled"]


# ---------------------------------------------------------------------------
# Week plan
# ---------------------------------------------------------------------------

def session_id(s: StudySession) -> str:
    return f"{s.event_id}@{s.day.isoformat()}T{s.start:%H%M}"


def plan_week(state: dict, days: list[date]) -> list[dict]:
    """Study sessions for the week (from the scheduler), as plain dicts."""
    sessions = schedule(state["data"], days, prefs_of(state), state["personal"],
                        familiarity_multipliers(state), today_of(state))
    done = set(state["done_sessions"])
    return [{"id": session_id(s), "day": s.day.isoformat(), "start": f"{s.start:%H:%M}", "end": f"{s.end:%H:%M}",
             "course": s.course, "code": course_code(state, s.course), "event_id": s.event_id,
             "label": s.label, "minutes": minutes(s.start, s.end), "done": session_id(s) in done}
            for s in sessions]


def week_blocks(state: dict, days: list[date], show_free: bool = False) -> dict[str, list[dict]]:
    """Everything to draw on the calendar, grouped by ISO date."""
    data, prefs, personal = state["data"], prefs_of(state), state["personal"]
    code_to_id = {c["code"]: c["id"] for c in data["courses"]}
    out: dict[str, list[dict]] = {d.isoformat(): [] for d in days}
    for d in days:
        for b in loader.busy_blocks(data, d, personal):
            code = b.label.split(" (")[0]
            cid = code_to_id.get(code)
            out[d.isoformat()].append({
                "kind": "class" if cid else "personal", "course": cid, "title": code if cid else b.label,
                "subtitle": "Class" if cid else next((p.get("type", "Personal") for p in personal
                                                      if p["label"] == b.label), "Personal"),
                "start": f"{b.start:%H:%M}", "end": f"{b.end:%H:%M}"})
        if show_free:
            for s in loader.free_slots(data, d, prefs, personal):
                out[d.isoformat()].append({"kind": "free", "course": None, "title": "", "subtitle": "",
                                           "start": f"{s.start:%H:%M}", "end": f"{s.end:%H:%M}"})
    for s in plan_week(state, days):
        out[s["day"]].append({"kind": "study", "course": s["course"], "title": f"Study {s['code'].split()[-1]}",
                              "subtitle": s["label"].replace("Study: ", ""), "start": s["start"],
                              "end": s["end"], "done": s["done"], "id": s["id"]})
    return out


def week_deadlines(state: dict, days: list[date]) -> dict[str, list[dict]]:
    """Deadline chips per day. Week-precision items appear on each possible day."""
    out = {d.isoformat(): [] for d in days}
    for ev in active_events(state, days[0], days[-1]):
        s, e = ev["_span"]
        for d in days:
            if s <= d <= e:
                out[d.isoformat()].append({"course": ev["course"], "code": ev["code"], "title": ev["title"],
                                           "exact": s == e and not ev.get("estimated"),
                                           "estimated": bool(ev.get("estimated")), "weight": ev.get("weight")})
    return out


# ---------------------------------------------------------------------------
# Dashboard numbers
# ---------------------------------------------------------------------------

def completion(sessions: list[dict], until: date) -> float | None:
    """Share of study sessions up to `until` that were marked done."""
    due = [s for s in sessions if date.fromisoformat(s["day"]) <= until]
    return None if not due else sum(s["done"] for s in due) / len(due)


def free_minutes_left(state: dict, days: list[date], now: datetime | None) -> int:
    """Free study time in these days that has not passed yet (all of it when `now` is None)."""
    data, prefs, personal = state["data"], prefs_of(state), state["personal"]
    total = 0
    for d in days:
        if now and d < now.date():
            continue
        for slot in loader.free_slots(data, d, prefs, personal):
            start = slot.start
            if now and d == now.date():
                if slot.end <= now.time():
                    continue
                start = max(start, now.time().replace(second=0, microsecond=0))
            total += minutes(start, slot.end)
    return total


def week_stats(state: dict, days: list[date], now: datetime | None = None) -> dict:
    """Numbers for the week shown. With `now`, free time counts only what is still ahead,
    matching the calendar (which hides free time that has passed)."""
    data, prefs, personal, today = state["data"], prefs_of(state), state["personal"], today_of(state)
    sessions = plan_week(state, days)
    last_days = [d - timedelta(days=7) for d in days]
    last_sessions = plan_week(state, last_days)

    in_progress = now is not None and days[0] <= now.date() <= days[-1]
    free_m = free_minutes_left(state, days, now if in_progress else None)
    if now is not None and days[-1] < now.date():
        free_m = 0                                         # a past week has no free time left
    classes_m = sum(minutes(b.start, b.end) for d in days for b in loader.class_blocks(data, d))
    personal_m = sum(minutes(b.start, b.end) for d in days for b in loader.personal_blocks(personal, d))
    study_m = sum(s["minutes"] for s in sessions)
    # planned study that still lies ahead takes up some of the free time that is left
    study_ahead_m = study_m if not in_progress else sum(
        x["minutes"] for x in sessions
        if not x["done"] and (x["day"] > now.date().isoformat()
                              or (x["day"] == now.date().isoformat() and x["end"] > f"{now:%H:%M}")))
    last_study_m = sum(s["minutes"] for s in last_sessions)

    return {
        "free_hours": round(max(free_m - study_ahead_m, 0) / 60, 1),
        "week_status": "past" if now and days[-1] < now.date() else "current" if in_progress else "future",
        "study_hours": round(study_m / 60, 1),
        "study_change": None if not last_study_m else round((study_m - last_study_m) / last_study_m * 100),
        "class_hours": round(classes_m / 60, 1),
        "personal_hours": round(personal_m / 60, 1),
        "deadlines_next_2_weeks": len(active_events(state, today, today + timedelta(days=14))),
        "deadlines_this_week": len(active_events(state, max(days[0], today) if days[-1] >= today else days[0], days[-1])),
        "completion_this_week": completion(sessions, today),
        "completion_last_week": completion(last_sessions, last_days[-1]),
        "sessions": sessions,
    }


def coverage(state: dict, ev: dict) -> dict:
    """What an event covers: the announced topics, or a prediction from the syllabus."""
    if ev.get("topics"):
        return {"topics": ev["topics"], "predicted": False, "basis": "announced"}
    if ev["type"] not in ("quiz", "exam", "final_exam"):
        return {"topics": [], "predicted": False, "basis": ""}
    course = next(c for c in state["data"]["courses"] if c["id"] == ev["course"])
    span = loader.event_span(ev)
    if not span:
        return {"topics": [], "predicted": False, "basis": ""}
    p = course_context.predict_coverage(state["data"], course, span[0], "quiz" if ev["type"] == "quiz" else "exam",
                                        exclude_id=ev["id"])
    return {"topics": p["topics"], "predicted": True, "basis": p["basis"]} if p else \
        {"topics": [], "predicted": False, "basis": ""}


def predicted_topics_for(state: dict, course_id: str, day: date, etype: str, event_id: str | None) -> dict | None:
    course = next(c for c in state["data"]["courses"] if c["id"] == course_id)
    return course_context.predict_coverage(state["data"], course, day, "quiz" if etype == "quiz" else "exam",
                                           exclude_id=event_id)


def upcoming_deadlines(state: dict, limit: int = 6, start: date | None = None) -> list[dict]:
    """Deadlines from `start` on (default today). Days left are always counted from today."""
    today = today_of(state)
    first = start or today
    colors = course_colors(state)
    out = []
    for ev in active_events(state, first, first + timedelta(days=120)):
        s, e = ev["_span"]
        if e < first:
            continue
        days_left = (s - today).days if s > today else (0 if e >= today else (e - today).days)
        when = f"{s:%b %d}" if s == e else f"{s:%b %d}–{e:%b %d}"
        cov = coverage(state, ev)
        out.append({"code": ev["code"], "title": ev["title"], "when": when, "exact": s == e,
                    "estimated": bool(ev.get("estimated")), "covers": cov["topics"], "covers_predicted": cov["predicted"],
                    "days_left": days_left, "color": colors[ev["course"]], "weight": ev.get("weight")})
    return out[:limit]


def workload_by_week(state: dict) -> list[dict]:
    """Total grade weight due per teaching week: shows the crunch weeks."""
    data = state["data"]
    rows = []
    for w, span in data["semester"]["weeks"].items():
        start = date.fromisoformat(span["start"])
        evs = active_events(state, start, start + timedelta(days=6))
        evs = [e for e in evs if start <= e["_span"][0] <= start + timedelta(days=6)]
        rows.append({"week": int(w), "label": f"W{w}", "weight": round(sum(e.get("weight") or 0 for e in evs) * 100, 1),
                     "count": len(evs)})
    return rows


# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------

def course_cards(state: dict) -> list[dict]:
    colors = course_colors(state)
    return [{"id": c["id"], "code": c["code"], "title": c["title"], "color": colors[c["id"]],
             "events": len([e for e in c["events"] if e.get("status") != "cancelled"]),
             "meets": ", ".join(f"{'/'.join(m['days'])} {m['start']}–{m['end']}" for m in c["meetings"])}
            for c in state["data"]["courses"]]


def event_status(ev: dict) -> str:
    if ev.get("status") == "cancelled":
        return "Cancelled"
    if ev.get("estimated"):
        return "Estimated"
    if ev.get("source", {}).get("file") == "announcement":
        return "From announcement"
    return "Exact" if ev["date_precision"] == "exact" else "Needs confirmation"


def events_table(state: dict, course_id: str) -> list[dict]:
    c = next(c for c in state["data"]["courses"] if c["id"] == course_id)
    rows = []
    for e in c["events"]:
        span = loader.event_span(e)
        when = "TBA" if not span else (f"{span[0]:%b %d}" if span[0] == span[1] else f"{span[0]:%b %d}–{span[1]:%b %d}")
        cov = coverage(state, e)
        covers = ", ".join(cov["topics"])
        rows.append({"Type": TYPE_LABELS.get(e["type"], e["type"]), "Title": e["title"], "Date": when,
                     "Covers": (f"Probably: {covers}" if cov["predicted"] else covers) if covers else "",
                     "Weight": f"{e['weight'] * 100:.1f}%" if e.get("weight") else "—",
                     "Source": (e.get("source") or {}).get("text", ""), "Status": event_status(e)})
    return rows


# ---------------------------------------------------------------------------
# Announcements
# ---------------------------------------------------------------------------

def read_announcement(state: dict, text: str, course_hint: str | None = None) -> post_parser.PostReading:
    """Read a one-line message or a whole post. Returns the post with its detected items."""
    return post_parser.read_post(text, state["data"], today_of(state), course_hint)


def next_class(state: dict, course_id: str) -> date | None:
    course = next(c for c in state["data"]["courses"] if c["id"] == course_id)
    return course_context.next_meeting(state["data"], course, today_of(state))


def course_topics(state: dict, course_id: str) -> list[str]:
    course = next(c for c in state["data"]["courses"] if c["id"] == course_id)
    return course_context.schedule_topics(course)


def quick_item(state: dict, course_id: str, etype: str, when: date, topics: list[str],
               note: str = "") -> post_parser.PostReading:
    """Build a change from the quick-add form (no text to parse) and link it like any announcement."""
    today = today_of(state)
    label = TYPE_LABELS.get(etype, etype)
    text = f"Heard in class: {course_code(state, course_id)} {label.lower()} on {when:%a %b %d}" + (f". {note}" if note else "")
    item = post_parser._build(state["data"], course_id, etype, None, when, None, None, list(topics), {},
                              [text], today, today, None)
    item.result.text = text
    return post_parser.PostReading(text=text, course=course_id, course_reason="chosen by you",
                                   mode="quick", items=[item])


def refresh_estimates(state: dict, course_id: str | None = None) -> int:
    return estimates.refresh(state["data"], today_of(state), course_id)


def link_candidates(state: dict, r: ParseResult) -> list[dict]:
    """Events the student could mean when the parser couldn't pick one."""
    if not r.course or not r.event_type:
        return []
    c = next(c for c in state["data"]["courses"] if c["id"] == r.course)
    out = []
    for e in c["events"]:
        if e["type"] == r.event_type and e.get("status") != "cancelled":
            span = loader.event_span(e)
            out.append({"id": e["id"], "label": f"{e['title']} ({span[0]:%b %d})" if span else f"{e['title']} (TBA)"})
    return out


def choose_event(state: dict, r: ParseResult, event_id: str) -> ParseResult:
    """Student answered 'which one?': link it and clear that question."""
    r.matched_event = event_id
    r.questions = [q for q in r.questions if not q.startswith("I couldn't find")]
    ev = next(e for c in state["data"]["courses"] for e in c["events"] if e["id"] == event_id)
    span = loader.event_span(ev)
    if r.intent == "move" and span:
        r.old_date = span[0].isoformat()
    r.confidence = max(r.confidence, 0.8)
    return r


def item_ready(item: post_parser.DetectedItem) -> bool:
    return item.kind == "class_change" or can_apply(item.result)


def apply_item(state: dict, item: post_parser.DetectedItem, text: str = "") -> str:
    """Apply one detected item; rebuild estimated quizzes when a quiz was confirmed."""
    if item.kind == "class_change":
        return apply_class_change(state["data"], item.change, text)
    summary = apply_change(state["data"], item.result)
    if item.result.event_type == "quiz":
        refresh_estimates(state, item.result.course)
    return summary


def apply_announcement(state: dict, r: ParseResult) -> str:
    return apply_item(state, post_parser.DetectedItem("assessment", result=r))


def undo(state: dict) -> str | None:
    return undo_last(state["data"])


def history(state: dict) -> list[dict]:
    return list(reversed(state["data"].get("history", [])))


def result_dict(r: ParseResult) -> dict:
    return asdict(r)


__all__ = [n for n in dir() if not n.startswith("_")] + ["can_apply"]


# ---------------------------------------------------------------------------
# Word tagging (rules + HMM) and labeling
# ---------------------------------------------------------------------------

_MODEL: dict = {}


def tagger(retrain: bool = False) -> hmm_tagger.HMMTagger:
    """The HMM trained on all labeled sentences (cached; retrain after new labels)."""
    if retrain or "hmm" not in _MODEL:
        _MODEL["hmm"] = hmm_tagger.train_on_all()          # labeled announcements + syllabus sentences
    return _MODEL["hmm"]


def tag_text(state: dict, text: str) -> dict:
    """Tags from the rules, the HMM, and the combination, plus HMM confidence per word."""
    words, rule_tags = tagging.rule_tag(text, state["data"])
    model = tagger()
    hmm_tags = model.tag(words)
    post = model.posteriors(words)
    return {"words": words, "rules": rule_tags, "hmm": hmm_tags,
            "combined": hmm_tagger.combine(rule_tags, hmm_tags, post),
            "confidence": [round(p[t], 2) for p, t in zip(post, hmm_tags)]}


def hmm_topic_suggestions(state: dict, text: str, known: list[str], min_conf: float = 0.5) -> list[str]:
    """Topic phrases the HMM sees but the rules didn't turn into topics: offered, never applied silently."""
    t = tag_text(state, text)
    out = []
    for s, e, tag in tagging.spans(t["hmm"]):
        phrase = " ".join(t["words"][s:e])
        if (tag == "TOPIC" and all(x == "O" for x in t["rules"][s:e]) and min(t["confidence"][s:e]) >= min_conf
                and not any(phrase.lower() in k.lower() for k in known)):
            out.append(phrase)
    return out


def labeled_rows() -> list[dict]:
    return hmm_tagger.load_rows()


def save_label(text: str, words: list[str], tags: list[str], group: str, who: str) -> int:
    """Append one labeled sentence to the dataset; returns the new size."""
    rows = labeled_rows()
    row = {"id": f"{group}#{sum(r['group'] == group for r in rows) + 1}", "group": group, "text": text,
           "tokens": words, "tags": tags, "labeled_by": who}
    with open(hmm_tagger.DATA_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tagger(retrain=True)
    return len(rows) + 1


LABEL_GOAL = 200


def unlabeled_sentences() -> list[tuple[str, str]]:
    """Sentences nobody has labeled yet: (source, sentence). Real posts first (samples/ and
    samples/heldout/, newest files first), then the typed and spoken test messages."""
    import post_parser
    from pathlib import Path
    base = Path(__file__).parent
    done = {r["text"].strip() for r in labeled_rows()}
    out, seen = [], set()

    def add(src: str, sent: str) -> None:
        sent = sent.strip()
        if len(sent) > 3 and sent not in done and sent not in seen:
            seen.add(sent)
            out.append((src, sent))

    files = sorted(list((base / "samples").glob("*.txt")) + list((base / "samples" / "heldout").glob("*.txt")),
                   key=lambda f: f.stat().st_mtime, reverse=True)
    for f in files:
        _, _, title, body = post_parser.read_header(f.read_text(encoding="utf-8"), 2026)
        for sent in post_parser.sentences(([title] if title else []) + body):
            add(f.stem, sent)
    tests = json.loads((base / "announcement_tests.json").read_text(encoding="utf-8"))["tests"]
    for t in tests:
        if "text" in t:
            add(t["id"], t["text"])
    return out


def save_all_o(text: str, words: list[str], group: str, who: str) -> int:
    """'Nothing to tag': a policy or greeting sentence, every word O."""
    return save_label(text, words, ["O"] * len(words), group, who)


def evaluate_taggers(state: dict) -> dict:
    return hmm_tagger.cross_validate(state["data"])
