"""
Adding courses from uploaded syllabi.

1. Read the file's text (.txt, .pdf with pypdf, .docx with the standard library).
2. Ask the extractor (interfaces.extract_syllabus, Alex's part) for a course.
3. Until the extractor is connected, or when it can't read a file: find the course code
   in the text (or the file name) and use that course's checked data from
   syllaplan_fall2026.json (the answer key). The UI says which of the two was used.

New accounts start with no courses; this is how they get them.
"""

from __future__ import annotations

import copy
import io
import json
import re
import zipfile
from collections import Counter
from pathlib import Path

import interfaces
import services as S

HERE = Path(__file__).parent
PREPARED = HERE / "syllaplan_fall2026.json"
CODE_RE = re.compile(r"\b([A-Z]{2,5})\s?-?\s?(\d{3}[A-Z]?)\b")


def file_text(name: str, raw: bytes) -> str:
    low = name.lower()
    try:
        if low.endswith(".pdf"):
            try:
                from pypdf import PdfReader
            except ImportError:
                return ""
            return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(raw)).pages)
        if low.endswith(".docx"):
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                xml = z.read("word/document.xml").decode("utf-8", "ignore")
            return re.sub(r"<[^>]+>", " ", xml.replace("</w:p>", "\n"))
        return raw.decode("utf-8", "ignore")
    except Exception:
        return ""


def course_code(name: str, text: str) -> str | None:
    """The course code the syllabus is about: the one it mentions most (file name as a tie-breaker)."""
    found = Counter(f"{a} {b}" for a, b in CODE_RE.findall(text[:20000]))
    for a, b in CODE_RE.findall(name.upper().replace("_", " ")):
        found[f"{a} {b}"] += 3
    return found.most_common(1)[0][0] if found else None


def prepared_courses() -> dict[str, dict]:
    data = json.loads(PREPARED.read_text(encoding="utf-8"))
    return {c["code"]: c for c in data["courses"]}


def _counts(course: dict) -> str:
    sm = summary(course)
    dated = sum(1 for e in course.get("events", []) if e.get("date") or e.get("window"))
    return (f'{sm["meetings"]} class meeting{"s" if sm["meetings"] != 1 else ""} a week, {sm["events"]} deadlines '
            f'({dated} with dates), {sm["grading"]} grading items')


def read_upload(state: dict, name: str, raw: bytes) -> dict:
    """What one uploaded file gives: {"status", "course", "source", "code", "note", "alt"}.

    The extractor (Alex) always runs. If the course is one of ours with checked data,
    that data is used by default (the extractor's dates aren't reliable yet) and the
    extractor's version is offered as "alt"; any other course uses the extractor's result."""
    text = file_text(name, raw)
    extracted, problem = None, ""
    try:
        extracted = interfaces.extract_syllabus(name, raw)
    except Exception as e:                          # the extractor failing must not break the page
        problem = f"The extractor stopped on this file ({type(e).__name__}). "
    code = (extracted or {}).get("code") or course_code(name, text)
    prep = prepared_courses().get(code) if code else None
    alt = None
    if prep:
        course, source, alt = copy.deepcopy(prep), "prepared", extracted
        note = (problem + (f"The extractor read: {_counts(extracted)}. " if extracted else "")
                + "Using this course's checked data" + (" (you can use the extractor's version instead)." if extracted else "."))
    elif extracted:
        course, source = extracted, "extractor"
        note = f"Read by the syllabus extractor: {_counts(extracted)}. Check the dates; some may be missing."
    else:
        why = ("couldn't read any text from it" + (" (PDF reading needs pypdf: pip install pypdf)"
                                                     if name.lower().endswith(".pdf") and not _has_pypdf() else
                                                     " (a scanned PDF has no text; try the Word or text version)"
                                                     if name.lower().endswith(".pdf") else "")
               if not text.strip() else f"found {code}, but the extractor couldn't read its details" if code
               else "couldn't find a course code in it")
        return {"status": "failed", "course": None, "source": None, "code": code, "note": problem + f"Couldn't add it: {why}.",
                "alt": None}
    have = {c["id"] for c in state["data"]["courses"]}
    status = "duplicate" if course["id"] in have else "ready"
    return {"status": status, "course": course, "source": source, "code": course.get("code"), "note": note, "alt": alt}


def summary(course: dict) -> dict:
    ev = [e for e in course.get("events", []) if not e.get("estimated")]
    kinds = Counter(e["type"] for e in ev)
    return {"code": course.get("code"), "title": course.get("title", ""), "instructor": course.get("instructor") or "",
            "meetings": sum(len(m.get("days", [])) for m in course.get("meetings", [])), "events": len(ev), "grading": len(course.get("grading", [])),
            "kinds": ", ".join(f"{n} {_plural(k.replace('_', ' '), n)}" for k, n in kinds.most_common(4))}


def _plural(word: str, n: int) -> str:
    if n == 1:
        return word
    return word + ("zes" if word.endswith("quiz") else "es" if word.endswith(("s", "sh", "ch")) else "s")


def add_course(state: dict, course: dict) -> None:
    course = copy.deepcopy(course)
    courses = [c for c in state["data"]["courses"] if c["id"] != course["id"]]
    courses.append(course)
    state["data"]["courses"] = courses
    state.setdefault("familiarity", {})[course["id"]] = state["familiarity"].get(course["id"], 0.0)
    S.refresh_estimates(state, course["id"])            # guessed quiz dates from the syllabus rules


def remove_course(state: dict, course_id: str) -> None:
    state["data"]["courses"] = [c for c in state["data"]["courses"] if c["id"] != course_id]
    state.get("familiarity", {}).pop(course_id, None)
    state["done_sessions"] = [i for i in state["done_sessions"] if not i.startswith(course_id)]


def _has_pypdf() -> bool:
    import importlib.util
    return importlib.util.find_spec("pypdf") is not None
