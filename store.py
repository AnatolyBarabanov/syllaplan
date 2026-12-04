"""
Syllentra - saved state.

Everything the student changes (course data, commitments, familiarity,
settings, finished study sessions) is kept in one dict and saved to
state.json, so the app remembers it between runs. The original syllabus data
is never modified, which makes "Reset" possible.

The same dict can later be served by a web backend (option 2) unchanged.
"""

from __future__ import annotations

import copy
import json
from datetime import date
from pathlib import Path

import estimates

BASE = Path(__file__).parent
DATA_FILE = BASE / "syllaplan_fall2026.json"
STATE_FILE = BASE / "state.json"
STATE_VERSION = 2          # bump when the saved format changes; older saves are reset


def default_state(name: str = "Anatoly", sample_schedule: bool = True) -> dict:
    """A fresh state from the syllabi. New profiles start with an empty schedule (sample_schedule=False)."""
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    demo_today = "2026-10-01"
    if not sample_schedule:
        data["courses"] = []           # a new account adds its own courses by uploading syllabi (Courses)
    estimates.refresh(data, date.fromisoformat(demo_today))   # estimated quizzes from syllabus rules
    return {
        "version": STATE_VERSION,
        "data": data,
        "profile": {"name": name, "role": "Student"},
        "personal": [
            {"label": "Work shift", "days": ["TH"], "start": "18:00", "end": "22:00", "type": "Work"},
        ] if sample_schedule else [],
        # 0.0 = new material ... 1.0 = know it well
        "familiarity": {c["id"]: 0.0 for c in data["courses"]},
        "prefs": {"day_start": "08:00", "day_end": "22:00", "min_slot_minutes": 30,
                  "buffer_minutes": 10, "daily_max_hours": 6},
        "done_sessions": [],
        "demo_today": demo_today,        # used only when use_demo_date is on (Settings)
        "use_demo_date": False,
    }


def legacy_state() -> dict | None:
    """state.json from before profiles existed (single-user installs), if there is one."""
    if STATE_FILE.exists():
        try:
            state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            if state.get("version") == STATE_VERSION:
                return state
        except (json.JSONDecodeError, OSError):
            pass
    return None


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            if state.get("version") == STATE_VERSION:
                return state
        except (json.JSONDecodeError, OSError):
            pass  # unreadable file: start over
    return default_state()


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def reset_state() -> dict:
    state = default_state()
    save_state(state)
    return state


def clone(state: dict) -> dict:
    return copy.deepcopy(state)
