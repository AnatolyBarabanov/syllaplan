"""
Syllabus extractor combining a line-level HMM (Viterbi decoding) with
structural and deadline/grading/schedule rules.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
import re
from pathlib import Path

from extractor_helpers import (
    classify_event_type,
    detect_semester_year,
    extract_course_code,
    extract_dates_and_weeks,
    extract_time_point,
    normalize_point_weights,
    parse_grading_line,
    parse_meeting_line,
    to_lines,
)
from line_hmm import LineHMMTagger, keyword_line_label, load_labeled_sequences

BASE_DIR = Path(__file__).parent
DEFAULT_LABELED_LINES = BASE_DIR / "labeled_syllabus_lines.jsonl"

_CACHED_HMM: LineHMMTagger | None = None


def get_line_hmm(labeled_path: str | Path = DEFAULT_LABELED_LINES) -> LineHMMTagger:
    """Train or return cached LineHMMTagger from labeled syllabus lines."""
    global _CACHED_HMM
    if _CACHED_HMM is not None:
        return _CACHED_HMM
    grouped = load_labeled_sequences(labeled_path)
    sequences = [
        ([item[1] for item in items], [item[2] for item in items])
        for items in grouped.values()
        if items
    ]
    model = LineHMMTagger()
    if sequences:
        model.train(sequences)
    else:
        # Fallback minimal sequence if no JSONL is present yet
        model.train([
            (["DAYS+TIME+MEET", "GRADE+PCT", "WEEK+TOPIC", "DATE+DUE+ASSESS", "OTHER"],
             ["MEETING", "GRADING", "SCHEDULE", "DEADLINE", "OTHER"])
        ])
    _CACHED_HMM = model
    return model


def _clean_title(line: str) -> str:
    txt = re.sub(r"\s+", " ", line).strip(" .;-|")
    if len(txt) > 110:
        txt = txt[:107].rsplit(" ", 1)[0] + "..."
    return txt or "Course Deliverable"


_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
_DAY_IDX = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}
_NAMED = r"(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*,?\s+"


def _named_dates(text: str, year: int) -> list[date]:
    out = []
    for m in re.finditer(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:,?\s+(\d{4}))?", text, re.I):
        try:
            out.append(date(int(m.group(3) or year), _MONTHS[m.group(1).lower()], int(m.group(2))))
        except ValueError:
            pass
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b", text):
        y = int(m.group(3)) + (2000 if len(m.group(3)) == 2 else 0)
        try:
            out.append(date(y, int(m.group(1)), int(m.group(2))))
        except ValueError:
            pass
    return out


def semester_start(lines: list[str], term: str | None, year: int) -> date:
    """First day of classes: from "Classes begin ...", "Course Duration: ...", "Start Date: ...",
    otherwise the usual Penn State start (last Monday of August / second Monday of January)."""
    for ln in lines:
        low = ln.lower()
        if re.search(r"classes begin|course duration|start date|first day of class|semester begins", low):
            found = _named_dates(ln, year)
            if found:
                return min(found)
    if (term or "").lower().startswith("spring"):
        d = date(year, 1, 8)
        return d + timedelta(days=(0 - d.weekday()) % 7)
    d = date(year, 8, 20)
    return d + timedelta(days=(0 - d.weekday()) % 7)   # first Monday on or after Aug 20 (Fall 2026: Aug 24)


def final_exam_window(lines: list[str], year: int) -> tuple[date, date] | None:
    """The university final-exam week from the calendar list ("Final Exams Monday, December 14 - Thursday, December 17")."""
    for i, ln in enumerate(lines):
        if re.search(r"\bfinal exams?\b(?!\s*conflict)", ln, re.I) and not re.search(r"conflict", ln, re.I):
            found = _named_dates(" ".join(lines[i:i + 3]), year)
            if len(found) >= 2:
                return min(found[:2]), max(found[:2])
    return None


def finals_week_guess(lines: list[str], year: int, start: date) -> tuple[date, date]:
    """No calendar list: finals are Monday-Thursday after the last day of classes
    ("Course Duration: ... December 11", "Classes End ..."), else 16 weeks after the first day."""
    for ln in lines:
        if re.search(r"classes end|course duration|last day of class|end date", ln, re.I):
            found = [d for d in _named_dates(ln, year) if d > start]
            if found:
                end = max(found)
                mon = end + timedelta(days=(7 - end.weekday()) % 7 or 7)
                return mon, mon + timedelta(days=3)
    mon = start - timedelta(days=start.weekday()) + timedelta(weeks=16)
    return mon, mon + timedelta(days=3)


def _dates_from_weeks(lines, events, meetings, term, year, file_name, course_id, grading) -> None:
    """Give dates to events that only have a week number, and to the final exam.

    Week N = the class days of the N-th week after the first day of classes (a window from the first
    to the last class day of that week). The final exam gets the final-exam week from the calendar."""
    start = semester_start(lines, term, year)
    monday = start - timedelta(days=start.weekday())
    days = sorted({_DAY_IDX[d] for m in meetings for d in m.get("days", []) if d in _DAY_IDX}) or [0, 1, 2, 3, 4]
    for e in events:
        if e.get("date") or e.get("window") or e.get("week") is None:
            continue
        wk_mon = monday + timedelta(weeks=int(e["week"]) - 1)
        first, last = wk_mon + timedelta(days=days[0]), wk_mon + timedelta(days=days[-1])
        if first == last:
            e["date"], e["date_precision"] = first.isoformat(), "week"
        else:
            e["window"], e["date_precision"] = {"start": first.isoformat(), "end": last.isoformat()}, "week"
    fin = final_exam_window(lines, year) or finals_week_guess(lines, year, start)
    finals = [e for e in events if e["type"] == "final_exam"]
    for e in finals:
        if not e.get("date") and not e.get("window"):
            e["window"], e["date_precision"] = {"start": fin[0].isoformat(), "end": fin[1].isoformat()}, "range"
    has_final = any(re.search(r"final\s*(exam|examination)?$|final exam", (g.get("label") or ""), re.I) for g in grading)
    if not finals and has_final:
        events.append({"id": f"{course_id}-final-exam", "course": course_id, "type": "final_exam", "title": "Final Exam",
                       "date": None, "time": None, "date_precision": "range",
                       "window": {"start": fin[0].isoformat(), "end": fin[1].isoformat()}, "week": None,
                       "grading_component": None, "weight": None, "weight_derived": False, "topics": [],
                       "source": {"file": file_name, "text": "Final exam week (university calendar)"}})


_TYPE_WORDS = {
    "quiz": ("quiz",), "exam": ("midterm", "mid-term", "term-1", "term-2", "exam"), "final_exam": ("final exam", "final examination"),
    "project_deliverable": ("project", "deliverable", "sprint"), "presentation": ("presentation",),
    "assignment": ("assignment", "homework", "lab"),
}


def _link_weights(events: list[dict], grading: list[dict]) -> None:
    """Give each event its share of the matching grading component (e.g. 6 quizzes share "Quizzes 15%"),
    so the scheduler plans study time by grade weight. Marked weight_derived."""
    by_comp: dict[str, list[dict]] = {}
    for e in events:
        if e.get("weight") is not None:
            continue
        words = _TYPE_WORDS.get(e["type"], ())
        best = None
        for g in grading:
            lab = (g.get("label") or "").lower()
            if e["type"] == "final_exam" and lab.strip() == "final":
                best = best or g                                  # "Final: 30%"
                continue
            if e["type"] != "final_exam" and "final exam" in lab:
                continue
            if g.get("weight") and any(w in lab for w in words):
                if e["type"] == "exam" and "final" in lab:
                    continue
                best = best or g
        if best:
            by_comp.setdefault(best["component"], []).append(e)
            e["grading_component"] = best["component"]
    for comp, evs in by_comp.items():
        w = next(g["weight"] for g in grading if g["component"] == comp)
        for e in evs:
            e["weight"], e["weight_derived"] = round(w / len(evs), 4), True


def extract_syllabus(
    file_name: str,
    file_bytes: bytes,
    hmm: LineHMMTagger | None = None,
    labeled_path: str | Path = DEFAULT_LABELED_LINES,
) -> dict | None:
    """Extract a course dictionary from syllabus bytes (.txt, .pdf, .docx)."""
    lines = to_lines(file_name, file_bytes)
    if not lines:
        return None

    code, course_id = extract_course_code(lines, file_name)
    if not code or not course_id:
        return None

    term, default_year = detect_semester_year(lines)
    tagger = hmm or get_line_hmm(labeled_path)
    line_labels = tagger.tag_lines(lines)

    title = ""
    for ln in lines[:8]:
        if code.lower() in ln.lower() and ":" in ln:
            after = ln.split(":", 1)[1].strip()
            if after and len(after) < 90:
                title = after
                break
    if not title:
        title = code

    instructor = None
    for ln in lines[:15]:
        m_inst = re.search(r"(?:instructor|professor|prof\.?|dr\.?)\s*[:\-]?\s*([A-Z][a-zA-Z .'-]{2,45})", ln)
        if m_inst:
            cand = m_inst.group(1).strip(" .;-")
            if cand and len(cand.split()) <= 4:
                instructor = cand
                break

    meetings: list[dict] = []
    seen_meetings: set[tuple] = set()

    grading_raw: list[dict] = []
    seen_grading: set[tuple] = set()

    schedule: list[dict] = []
    seen_schedule: set[tuple] = set()

    events: list[dict] = []
    seen_events: set[tuple] = set()

    last_date, last_week = None, None
    for idx, (line, label) in enumerate(zip(lines, line_labels), start=1):
        prev_line = lines[idx - 2] if idx > 1 else ""
        prev_label = line_labels[idx - 2] if idx > 1 else "OTHER"
        # Schedule tables are often split over several lines (date / day / topic / "Quiz-1"):
        # inside one run of SCHEDULE lines, a line without its own date uses the last date seen.
        if label != "SCHEDULE" and not (label == "DEADLINE" and prev_label == "SCHEDULE"):
            last_date, last_week = None, None
        # 1. Meeting times on MEETING lines, or lines the keyword rules see as a meeting line
        near = " ".join(lines[max(0, idx - 5):idx]).lower()
        office = (re.search(r"office|student hours|appointment", line, re.I)
                  or (re.search(r"office hours|student hours", near) and not re.search(r"\b(class|meet|meeting|lecture|times?)\b", line, re.I)))
        if (label == "MEETING" or keyword_line_label(line) == "MEETING") and not office:
            m_info = parse_meeting_line(line)
            if m_info and (m_info["start"] or m_info["end"]):
                key = (tuple(m_info["days"]), m_info["start"], m_info["end"])
                if key not in seen_meetings:
                    seen_meetings.add(key)
                    meetings.append(m_info)

        # 2. Grading weights on GRADING lines
        if label == "GRADING":
            g_line = line
            if (re.fullmatch(r"\s*\d+(?:\.\d+)?\s*(?:%|pts?|points?)\s*", line, re.I) and prev_label == "GRADING"
                    and "%" not in prev_line and not re.search(r"\bpoints?\b", prev_line, re.I)):
                g_line = f"{prev_line} {line.strip()}"      # "Quizzes" on one line, "15%" on the next
            for g_item in parse_grading_line(g_line):
                if re.fullmatch(r"(grand\s+)?total(\s+points)?", (g_item.get("label") or "").strip().lower()):
                    continue                                      # "Total 600 points" is the sum, not an item
                key = (g_item["label"].lower(), g_item.get("weight"), g_item.get("points"))
                if key not in seen_grading:
                    seen_grading.add(key)
                    grading_raw.append(g_item)

        # 3. Schedule rows on SCHEDULE lines
        if label == "SCHEDULE":
            dw_list = extract_dates_and_weeks(line, default_year, term)
            wk = next((d["week"] for d in dw_list if d["week"] is not None), None)
            dt = next((d["date"] for d in dw_list if d["date"] is not None), None)
            row_win = None
            m_wo = re.match(r"^\s*([A-Za-z]{3,9})\.?\s+(\d{1,2}),\s*(?:([A-Za-z]{3,9})\.?\s+)?(\d{1,2})\s*(?:\||$)", line)
            if m_wo and m_wo.group(1)[:3].lower() in _MONTHS:
                try:
                    y = default_year
                    d1 = date(y, _MONTHS[m_wo.group(1)[:3].lower()], int(m_wo.group(2)))
                    m2 = _MONTHS.get((m_wo.group(3) or m_wo.group(1))[:3].lower())
                    d2 = date(y, m2, int(m_wo.group(4)))
                    row_win = {"start": d1.isoformat(), "end": d2.isoformat()}
                except (ValueError, TypeError):
                    row_win = None
            if re.search(r"\b(tbd|tba|to be (decided|determined|announced))\b", line, re.I):
                dt = wk = last_date = last_week = None          # "To be decided": no date to carry
            elif dt is None and wk is None:
                m_wk = re.match(r"^\s*(\d{1,2})\s*(?:[:.\-–|)]\s*|\s+(?=[A-Za-z])|$)", line)
                if m_wk and 1 <= int(m_wk.group(1)) <= 17:
                    wk = int(m_wk.group(1))
            if dt or wk is not None:
                last_date, last_week = dt, wk
            else:
                dt, wk = last_date, last_week
            topic_txt = re.sub(r"^\s*(?:week|wk)\s*\d{1,2}\s*[:\-–|.]?\s*", "", line, flags=re.I).strip()
            s_key = (dt, wk, topic_txt.lower())
            if topic_txt and s_key not in seen_schedule:
                seen_schedule.add(s_key)
                schedule.append({
                    "date": dt,
                    "week": wk,
                    "order": len(schedule) + 1,
                    "topic": topic_txt,
                })

            ev_type = classify_event_type(line)
            # a schedule row is a deadline only if it says something is due, presented or taken:
            # "Project team Formation" or "Projects assignment to teams" are topics, not deliverables
            if ev_type in ("project_deliverable", "assignment") and not re.search(
                    r"\b(due|submi\w*|deliverable|proposal|report|milestone|sprint|presentations?|demo|peer review|final project)\b",
                    line, re.I):
                ev_type = None
            if ev_type and (dt or wk is not None):
                ev_id = f"{course_id}-sched-{idx}-{ev_type}"
                e_key = (ev_type, dt, wk, _clean_title(line).lower())
                if e_key not in seen_events:
                    seen_events.add(e_key)
                    events.append({
                        "id": ev_id,
                        "course": course_id,
                        "type": ev_type,
                        "title": _clean_title(line),
                        "date": None if row_win else dt,
                        "time": extract_time_point(line),
                        "date_precision": "range" if row_win else ("exact" if dt else "week"),
                        "window": row_win,
                        "week": wk,
                        "grading_component": None,
                        "weight": None,
                        "weight_derived": False,
                        "topics": [],
                        "source": {"file": file_name, "text": line},
                    })

        # 4. Deadlines in sentences/lines labeled DEADLINE
        if label == "DEADLINE":
            dw_list = extract_dates_and_weeks(line, default_year, term)
            ev_type = classify_event_type(line) or "project_deliverable"
            t_val = extract_time_point(line)
            if dw_list:
                for d_idx, dw in enumerate(dw_list):
                    dt = dw["date"]
                    wk = dw["week"]
                    ev_id = f"{course_id}-dl-{idx}-{d_idx}-{ev_type}"
                    e_key = (ev_type, dt, wk, _clean_title(line).lower())
                    if e_key not in seen_events:
                        seen_events.add(e_key)
                        events.append({
                            "id": ev_id,
                            "course": course_id,
                            "type": ev_type,
                            "title": _clean_title(line),
                            "date": dt,
                            "time": t_val,
                            "date_precision": "exact" if dt else "week",
                            "window": None,
                            "week": wk,
                            "grading_component": None,
                            "weight": None,
                            "weight_derived": False,
                            "topics": [],
                            "source": {"file": file_name, "text": line},
                        })
            else:
                ev_id = f"{course_id}-dl-{idx}-{ev_type}"
                e_key = (ev_type, None, None, _clean_title(line).lower())
                if e_key not in seen_events:
                    seen_events.add(e_key)
                    events.append({
                        "id": ev_id,
                        "course": course_id,
                        "type": ev_type,
                        "title": _clean_title(line),
                        "date": None,
                        "time": t_val,
                        "date_precision": "unknown",
                        "window": None,
                        "week": None,
                        "grading_component": None,
                        "weight": None,
                        "weight_derived": False,
                        "topics": [],
                        "source": {"file": file_name, "text": line},
                    })

    grading = normalize_point_weights(grading_raw)
    _dates_from_weeks(lines, events, meetings, term, default_year, file_name, course_id, grading)
    _link_weights(events, grading)

    return {
        "id": course_id,
        "code": code,
        "section": None,
        "title": title,
        "instructor": instructor,
        "term": term,
        "year": default_year,
        "meetings": meetings,
        "grading": grading,
        "schedule": schedule,
        "events": events,
        "source_file": file_name,
        "line_labels": line_labels,
    }
