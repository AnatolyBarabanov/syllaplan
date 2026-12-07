"""
Helper rules and document text readers for Syllentra syllabus extraction.

All logic is generic across courses and semesters without hardcoding specific
course codes, filenames, or test dates.
"""

from __future__ import annotations

import io
import re
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, datetime, time, timedelta

COURSE_CODE_RE = re.compile(r"\b([A-Z]{2,8})[\s\-_]*(\d{2,4}[A-Z]{0,2})\b")
NON_COURSE_PREFIXES = {
    "ROOM", "BLDG", "BUILDING", "HALL", "ZOOM", "LAB", "SECT", "SEC",
    "TERM", "FALL", "SPRING", "SUMMER", "WINTER", "WEEK", "WK", "PART",
    "HTTP", "HTTPS", "WWW", "PSU", "PDF", "DOCX", "TXT", "MON", "TUE",
    "WED", "THU", "FRI", "SAT", "SUN", "JAN", "FEB", "MAR", "APR", "MAY",
    "JUN", "JUL", "AUG", "SEP", "SEPT", "OCT", "NOV", "DEC", "AM", "PM",
    "EST", "EDT", "CST", "CDT", "PST", "PDT", "GPA", "AI", "ML", "NLP",
}

DAY_MAP_FULL = {
    "monday": "MO", "mon": "MO",
    "tuesday": "TU", "tue": "TU", "tues": "TU",
    "wednesday": "WE", "wed": "WE",
    "thursday": "TH", "thu": "TH", "thur": "TH", "thurs": "TH",
    "friday": "FR", "fri": "FR",
    "saturday": "SA", "sat": "SA",
    "sunday": "SU", "sun": "SU",
}

COMPACT_DAY_TOKENS = [
    ("mowe", ["MO", "WE"]),
    ("mwf", ["MO", "WE", "FR"]),
    ("tuth", ["TU", "TH"]),
    ("tth", ["TU", "TH"]),
    ("mo", ["MO"]),
    ("tu", ["TU"]),
    ("we", ["WE"]),
    ("th", ["TH"]),
    ("fr", ["FR"]),
    ("sa", ["SA"]),
    ("su", ["SU"]),
]

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

TIME_RANGE_RE = re.compile(
    r"(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)\s*(?:-|–|—|to)\s*(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)",
    re.I,
)
SINGLE_TIME_RE = re.compile(r"(?:@|at|by)?\s*(\d{1,2}(?::\d{2})?\s*(?:am|pm))", re.I)

TERM_YEAR_RE = re.compile(
    r"\b(Fall|Spring|Summer|Winter)\s+(20\d{2})\b",
    re.I,
)
SLASH_DATE_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")
NAMED_DATE_RE = re.compile(
    r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(20\d{2}))?\b",
    re.I,
)
WEEK_NUM_RE = re.compile(r"\b(?:week|wk)\s*(\d{1,2})\b", re.I)
PCT_ITEM_RE = re.compile(r"([A-Za-z][A-Za-z0-9 &/\-]{1,50}?)\s*[:\-–]?\s*(\d+(?:\.\d+)?)\s*%")
LEADING_PCT_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*%\s*[:\-–]?\s*([A-Za-z][A-Za-z0-9 &/\-]{1,50})")
PTS_ITEM_RE = re.compile(r"([A-Za-z][A-Za-z0-9 &/\-]{1,50}?)\s*[:\-–]?\s*(\d+(?:\.\d+)?)\s*(?:pts?|points?)\b", re.I)


def to_lines(file_name: str, file_bytes: bytes) -> list[str]:
    """Extract clean lines from .txt, .pdf, or .docx (paragraphs + table rows)."""
    low = (file_name or "").lower()
    raw_text = ""

    if low.endswith(".pdf"):
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(file_bytes))
            raw_text = "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception:
            raw_text = ""
    elif low.endswith(".docx"):
        parts: list[str] = []
        try:
            try:
                import docx  # python-docx
                doc = docx.Document(io.BytesIO(file_bytes))
                for p in doc.paragraphs:
                    txt = re.sub(r"\s+", " ", p.text or "").strip()
                    if txt:
                        parts.append(txt)
                for tbl in doc.tables:
                    for row in tbl.rows:
                        cells = [re.sub(r"\s+", " ", c.text or "").strip() for c in row.cells]
                        cells = [c for c in cells if c]
                        if cells:
                            # Deduplicate adjacent identical merged cells
                            dedup = []
                            for c in cells:
                                if not dedup or dedup[-1] != c:
                                    dedup.append(c)
                            parts.append(" | ".join(dedup))
                raw_text = "\n".join(parts)
            except ImportError:
                with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
                    xml_bytes = zf.read("word/document.xml")
                root = ET.fromstring(xml_bytes)
                ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                for p in root.findall(".//w:p", ns):
                    texts = [t.text for t in p.findall(".//w:t", ns) if t.text]
                    line = re.sub(r"\s+", " ", "".join(texts)).strip()
                    if line:
                        parts.append(line)
                for tr in root.findall(".//w:tr", ns):
                    row_cells = []
                    for tc in tr.findall(".//w:tc", ns):
                        ct = [t.text for t in tc.findall(".//w:t", ns) if t.text]
                        cell_str = re.sub(r"\s+", " ", "".join(ct)).strip()
                        if cell_str and (not row_cells or row_cells[-1] != cell_str):
                            row_cells.append(cell_str)
                    if row_cells:
                        parts.append(" | ".join(row_cells))
                raw_text = "\n".join(parts)
        except Exception:
            raw_text = ""
    else:
        for enc in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
            try:
                raw_text = file_bytes.decode(enc)
                break
            except Exception:
                continue

    lines: list[str] = []
    for raw_line in raw_text.splitlines():
        cleaned = re.sub(r"[ \t]+", " ", raw_line).strip()
        if cleaned:
            lines.append(cleaned)
    return lines


def detect_semester_year(lines: list[str]) -> tuple[str | None, int]:
    """Extract term name and 4-digit year from syllabus header lines."""
    header = " ".join(lines[:25])
    m = TERM_YEAR_RE.search(header)
    if m:
        return m.group(1).title(), int(m.group(2))
    m_any = TERM_YEAR_RE.search(" ".join(lines))
    if m_any:
        return m_any.group(1).title(), int(m_any.group(2))
    return None, 2026


def extract_course_code(lines: list[str], file_name: str = "") -> tuple[str | None, str]:
    """Find the primary course code near the top of the syllabus, skipping rooms/codes."""
    top_text = "\n".join(lines[:20])
    for match in COURSE_CODE_RE.finditer(top_text):
        dept, num = match.group(1).upper(), match.group(2).upper()
        if dept in NON_COURSE_PREFIXES:
            continue
        # Skip if immediately preceded by room/building keywords
        start_idx = max(0, match.start() - 18)
        prefix_ctx = top_text[start_idx:match.start()].lower()
        if re.search(r"\b(?:room|rm|bldg|building|hall|office)\s*$", prefix_ctx):
            continue
        code = f"{dept} {num}"
        course_id = re.sub(r"[^A-Z0-9]", "", code)
        return code, course_id

    for match in COURSE_CODE_RE.finditer((file_name or "").upper().replace("_", " ")):
        dept, num = match.group(1), match.group(2)
        if dept not in NON_COURSE_PREFIXES:
            code = f"{dept} {num}"
            return code, re.sub(r"[^A-Z0-9]", "", code)

    return None, ""


def parse_time_str(raw: str | None) -> str | None:
    """Parse '1:25PM', '13:20', '4:40 pm', '9am' into 'HH:MM' 24-hour string."""
    if not raw:
        return None
    s = re.sub(r"\s+", "", raw.strip().lower())
    m = re.match(r"^(\d{1,2})(?::(\d{2}))?(am|pm)?$", s)
    if not m:
        return None
    hour = int(m.group(1))
    minute = int(m.group(2) or "0")
    meridiem = m.group(3)
    if minute > 59:
        return None
    if meridiem == "pm" and hour < 12:
        hour += 12
    elif meridiem == "am" and hour == 12:
        hour = 0
    if hour > 23:
        return None
    return f"{hour:02d}:{minute:02d}"


def extract_days(text: str) -> list[str]:
    """Extract weekday codes (MO, TU, WE, TH, FR, SA, SU) from full or compact day strings."""
    found: list[str] = []
    low = text.lower()

    for word, code in DAY_MAP_FULL.items():
        if re.search(r"\b" + re.escape(word) + r"\b", low):
            if code not in found:
                found.append(code)

    # Check compact tokens in standalone words or meeting clauses (e.g., MoWeFr, TuTh, MWF, T, Th)
    for tok in re.findall(r"\b[a-z/]{1,8}\b", low):
        if tok in DAY_MAP_FULL:
            c = DAY_MAP_FULL[tok]
            if c not in found:
                found.append(c)
            continue
        rem = tok.replace("/", "")
        # Only parse compact multi-day runs if letters match known compact tokens
        idx = 0
        matched_run: list[str] = []
        while idx < len(rem):
            hit = False
            for prefix, codes in COMPACT_DAY_TOKENS:
                if rem.startswith(prefix, idx):
                    for c in codes:
                        if c not in matched_run:
                            matched_run.append(c)
                    idx += len(prefix)
                    hit = True
                    break
            if not hit:
                matched_run = []
                break
        if len(matched_run) >= 2:
            for c in matched_run:
                if c not in found:
                    found.append(c)

    order = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
    return [d for d in order if d in found]


_LETTER_DAYS = [("th", "TH"), ("tu", "TU"), ("tr", "TH"), ("mo", "MO"), ("we", "WE"), ("fr", "FR"), ("sa", "SA"), ("su", "SU"),
                ("m", "MO"), ("t", "TU"), ("w", "WE"), ("r", "TH"), ("f", "FR"), ("s", "SA"), ("u", "SU")]


def letter_days(text: str) -> list[str]:
    """Day codes written with short letters, e.g. "T, Th" -> TU, TH; "TR" -> TU, TH; "MWF" -> MO, WE, FR.
    Only tokens made entirely of day letters count, so ordinary words are ignored."""
    found: list[str] = []
    for tok in re.findall(r"[A-Za-z]+", text):
        low, i, codes = tok.lower(), 0, []
        if low == "tr":                          # "TR" = Tuesday + Thursday
            codes = ["TU", "TH"]
            i = 2
        while i < len(low):
            for pre, code in _LETTER_DAYS:
                if low.startswith(pre, i) and not (pre == "tr"):
                    codes.append(code)
                    i += len(pre)
                    break
            else:
                codes = []
                break
        if codes and (len(tok) <= 5) and (tok[0].isupper() or len(codes) > 1):
            found += [c for c in codes if c not in found]
    order = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
    return [d for d in order if d in found]


def parse_meeting_line(line: str) -> dict | None:
    """Extract days, start time, end time, and location from a meeting line."""
    low = line.lower()
    if any(k in low for k in ("office hours", "appointment only", "starfish")):
        return None
    days = extract_days(line)
    tr = TIME_RANGE_RE.search(line)
    if tr and len(days) < 2:
        # short day letters before the time: "T, Th", "TR", "M W F", "MWF", "Tu/Th"
        short = letter_days(line[:tr.start()])
        if len(short) > len(days):
            days = short
    if not days and not tr:
        return None
    if not days and not re.search(r"\b(?:class|lecture|meeting|meets?|schedule)\b", low):
        return None

    start_24 = parse_time_str(tr.group(1)) if tr else None
    end_24 = parse_time_str(tr.group(2)) if tr else None
    if not days:
        return None              # no days found: don't guess Monday-Friday
    if start_24 and end_24 and start_24 > end_24 and int(start_24[:2]) >= 12:
        start_24 = f"{int(start_24[:2]) - 12:02d}{start_24[2:]}"   # "9:05PM-10:20AM" is a typo for AM

    loc = None
    m_loc = re.search(r"(?:location|classroom|room|bldg|building)\s*[:\-]?\s*([^|\n;]+)", line, re.I)
    if m_loc:
        loc = m_loc.group(1).strip(" .")
    elif "zoom" in low:
        loc = "Zoom"

    modality = "online" if ("zoom" in low or "online" in low) else "in_person"
    return {
        "days": days,
        "start": start_24,
        "end": end_24,
        "location": loc,
        "modality": modality,
    }


def _infer_year(month: int, day: int, default_year: int, term: str | None) -> int:
    if term and term.lower() == "fall" and month in (1, 2, 3, 4, 5):
        return default_year + 1
    if term and term.lower() == "spring" and month in (8, 9, 10, 11, 12):
        return default_year - 1
    return default_year


def extract_dates_and_weeks(text: str, default_year: int, term: str | None = None) -> list[dict]:
    """Extract ISO dates and/or week numbers from text without altering explicit years."""
    items: list[dict] = []
    seen_spans: list[tuple[int, int]] = []

    def overlaps(a: int, b: int) -> bool:
        return any(not (b <= s or a >= e) for s, e in seen_spans)

    for m in SLASH_DATE_RE.finditer(text):
        mo, dy, yr = int(m.group(1)), int(m.group(2)), m.group(3)
        if not (1 <= mo <= 12 and 1 <= dy <= 31):
            continue
        if yr:
            year_val = int(yr) + 2000 if len(yr) == 2 else int(yr)
        else:
            year_val = _infer_year(mo, dy, default_year, term)
        try:
            dt = date(year_val, mo, dy)
            items.append({"date": dt.isoformat(), "week": None, "precision": "exact"})
            seen_spans.append((m.start(), m.end()))
        except ValueError:
            continue

    for m in NAMED_DATE_RE.finditer(text):
        if overlaps(m.start(), m.end()):
            continue
        mon_str, dy_str, yr_str = m.group(1).lower(), m.group(2), m.group(3)
        mo = MONTH_MAP.get(mon_str)
        dy = int(dy_str)
        if not mo or not (1 <= dy <= 31):
            continue
        year_val = int(yr_str) if yr_str else _infer_year(mo, dy, default_year, term)
        try:
            dt = date(year_val, mo, dy)
            items.append({"date": dt.isoformat(), "week": None, "precision": "exact"})
            seen_spans.append((m.start(), m.end()))
        except ValueError:
            continue

    for m in WEEK_NUM_RE.finditer(text):
        wk = int(m.group(1))
        if 1 <= wk <= 20:
            items.append({"date": None, "week": wk, "precision": "week"})
    if not any(i["week"] for i in items):
        for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)\s+week\b", text, re.I):   # "on the 7th week"
            wk = int(m.group(1))
            if 1 <= wk <= 20:
                items.append({"date": None, "week": wk, "precision": "week"})

    return items


def extract_time_point(text: str) -> str | None:
    tr = TIME_RANGE_RE.search(text)
    if tr:
        return parse_time_str(tr.group(1))
    st = SINGLE_TIME_RE.search(text)
    if st:
        return parse_time_str(st.group(1))
    return None


def classify_event_type(text: str) -> str | None:
    low = text.lower()
    if "final" in low and ("exam" in low or "final" in low):
        if "project" in low and "exam" not in low:
            return "project_deliverable"
        if "presentation" in low and "exam" not in low:
            return "presentation"
        return "final_exam"
    if re.search(r"\b(?:quiz|quizzes)\b", low):
        return "quiz"
    if re.search(r"\b(?:presentation|presentations|demo)\b", low):
        return "presentation"
    if re.search(r"\b(?:project|proposal|deliverable|peer\s+(?:review|evaluation)|report|code)\b", low):
        return "project_deliverable"
    if re.search(r"\b(?:exam|exams|midterm|test)\b", low):
        return "exam"
    return None


def parse_grading_line(line: str) -> list[dict]:
    """Parse percentage or point-based grading items from a line or table row."""
    s = line.strip()
    if not s:
        return []
    low = s.lower()
    # skip letter-grade scales and late-penalty rules (the old check "d " in the line also threw away
    # every line containing a word ending in d, e.g. "Project-1 and Project-2 20%")
    if (any(k in low for k in ("letter grade", "late penalty", "per day", "grade deduction", "grade reduction"))
            or re.match(r"^\s*(?:grade:\s*)?[a-f][+\-−]?\s*(?:from|<|\d|$)", low)
            or re.match(r"^\s*[a-f][+\-−]?\s+(?:below|above)\b", low)):
        return []

    # letter-grade scales: "A 100% to 93%", "B+ < 90% to 87%", "Grade: A 100% Near perfect attendance"
    if re.match(r"^\s*(?:grade:\s*)?[A-F][+\-−]?\s+<?\s*\d", s) or re.search(r"%\s*to\s*<?\s*\d", low):
        return []

    results: list[dict] = []

    # Table row format: Component | Weight/Points
    if "|" in s:
        parts = [p.strip() for p in s.split("|") if p.strip()]
        if len(parts) >= 2:
            m_pct = re.search(r"(\d+(?:\.\d+)?)\s*%", parts[-1])
            if m_pct:
                lbl = parts[0]
                comp = re.sub(r"[^a-z0-9]+", "_", lbl.lower()).strip("_") or "component"
                results.append({"component": comp, "label": lbl, "weight": round(float(m_pct.group(1)) / 100.0, 4)})
                return results
            m_pts = re.search(r"(\d+(?:\.\d+)?)\s*(?:pts?|points?)\b", parts[-1], re.I)
            if m_pts:
                lbl = parts[0]
                comp = re.sub(r"[^a-z0-9]+", "_", lbl.lower()).strip("_") or "component"
                results.append({"component": comp, "label": lbl, "points": float(m_pts.group(1)), "weight": None})
                return results

    # Leading percentage: "20% Quizzes"
    for m in LEADING_PCT_RE.finditer(s):
        pct = float(m.group(1))
        lbl = m.group(2).strip(" .;-")
        if lbl and len(lbl) <= 60:
            comp = re.sub(r"[^a-z0-9]+", "_", lbl.lower()).strip("_") or "component"
            results.append({"component": comp, "label": lbl, "weight": round(pct / 100.0, 4)})

    if results:
        return results

    # Trailing percentage: "Quizzes: 20%" or "Assignments 20%"
    for m in PCT_ITEM_RE.finditer(s):
        lbl = m.group(1).strip(" .;-|")
        pct = float(m.group(2))
        if lbl and len(lbl) <= 60 and not re.match(r"^(?:grade|range|from|to)$", lbl.lower()):
            comp = re.sub(r"[^a-z0-9]+", "_", lbl.lower()).strip("_") or "component"
            results.append({"component": comp, "label": lbl, "weight": round(pct / 100.0, 4)})

    if results:
        return results

    # One percentage at the end of a line whose label has digits or brackets:
    # "Midterm Exam (7th week) 15%", "Project-1 and Project-2 20%", "In-class Lab Assignments (Lab:1-8) 80%"
    m_end = re.fullmatch(r"\s*(.{2,80}?)[\s:\-–|]+(\d+(?:\.\d+)?)\s*%\s*\.?", s)
    if m_end and not re.fullmatch(r"[A-F][+\-−]?", m_end.group(1).strip()):
        lbl = m_end.group(1).strip(" .;-|:")
        comp = re.sub(r"[^a-z0-9]+", "_", lbl.lower()).strip("_") or "component"
        return [{"component": comp, "label": lbl, "weight": round(float(m_end.group(2)) / 100.0, 4)}]

    # Leading points: "100 points Technical Manual"
    m_lp = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(?:pts?|points?)\s+(.{2,70})", s, re.I)
    if m_lp:
        lbl = m_lp.group(2).strip(" .;-|:")
        comp = re.sub(r"[^a-z0-9]+", "_", lbl.lower()).strip("_") or "component"
        return [{"component": comp, "label": lbl, "points": float(m_lp.group(1)), "weight": None}]

    # Point-based grading: "Quizzes 100 points"
    for m in PTS_ITEM_RE.finditer(s):
        lbl = m.group(1).strip(" .;-|")
        pts = float(m.group(2))
        if lbl and len(lbl) <= 60:
            comp = re.sub(r"[^a-z0-9]+", "_", lbl.lower()).strip("_") or "component"
            results.append({"component": comp, "label": lbl, "points": pts, "weight": None})

    return results


def normalize_point_weights(items: list[dict]) -> list[dict]:
    """Convert point values into fractional weights when total points > 0."""
    pt_items = [x for x in items if x.get("weight") is None and x.get("points") is not None]
    if not pt_items:
        return items
    total_pts = sum(float(x["points"]) for x in pt_items)
    if total_pts <= 0:
        return items
    for x in items:
        if x.get("weight") is None and x.get("points") is not None:
            x["weight"] = round(float(x["points"]) / total_pts, 4)
            x["weight_derived"] = True
    return items
