"""
Syllabus extractor combining a line-level HMM (Viterbi decoding) with
structural and deadline/grading/schedule rules.
"""

from __future__ import annotations

import json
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
        if label != "SCHEDULE":
            last_date, last_week = None, None
        # 1. Meeting times on MEETING lines, or lines the keyword rules see as a meeting line
        if label == "MEETING" or keyword_line_label(line) == "MEETING":
            m_info = parse_meeting_line(line)
            if m_info and (m_info["start"] or m_info["end"]):
                key = (tuple(m_info["days"]), m_info["start"], m_info["end"])
                if key not in seen_meetings:
                    seen_meetings.add(key)
                    meetings.append(m_info)

        # 2. Grading weights on GRADING lines
        if label == "GRADING":
            g_line = line
            if re.fullmatch(r"\s*\d+(?:\.\d+)?\s*%\s*", line) and prev_label == "GRADING" and not re.search(r"\d", prev_line):
                g_line = f"{prev_line} {line.strip()}"      # "Quizzes" on one line, "15%" on the next
            for g_item in parse_grading_line(g_line):
                key = (g_item["label"].lower(), g_item.get("weight"), g_item.get("points"))
                if key not in seen_grading:
                    seen_grading.add(key)
                    grading_raw.append(g_item)

        # 3. Schedule rows on SCHEDULE lines
        if label == "SCHEDULE":
            dw_list = extract_dates_and_weeks(line, default_year, term)
            wk = next((d["week"] for d in dw_list if d["week"] is not None), None)
            dt = next((d["date"] for d in dw_list if d["date"] is not None), None)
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
                        "date": dt,
                        "time": extract_time_point(line),
                        "date_precision": "exact" if dt else "week",
                        "window": None,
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
