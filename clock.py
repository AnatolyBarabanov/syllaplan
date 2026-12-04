"""
Syllentra - how times are written (12-hour "1:20 PM" or 24-hour "13:20").

Set MODE once per run from the user's setting; every place that shows a time
uses these helpers, so the whole app switches together.
"""

from __future__ import annotations

from datetime import datetime, time

MODE = "12"          # "12" or "24"


def t(value: str | time | datetime) -> str:
    """'13:20' (or a time) -> '1:20 PM' or '13:20'."""
    if isinstance(value, (time, datetime)):
        h, m = value.hour, value.minute
    else:
        h, m = map(int, value.split(":")[:2])
    if MODE == "24":
        return f"{h:02d}:{m:02d}"
    return f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 or h == 24 else 'PM'}"


def span(start: str, end: str) -> str:
    return f"{t(start)}–{t(end)}"


def span_short(start: str, end: str) -> str:
    """'9:00–10:15 AM' (one AM/PM when both match) or '09:00–10:15'."""
    a, b = t(start), t(end)
    if MODE != "24":
        if a[-2:] == b[-2:]:
            a = a[:-3]
        else:                                    # '11:15a–12:05p' keeps a narrow block readable
            a, b = a[:-3] + a[-2].lower(), b[:-3] + b[-2].lower()
    return f"{a}–{b}"


def hour(h: int) -> str:
    """Axis label: '1 PM' or '13:00'."""
    return f"{h:02d}:00" if MODE == "24" else f"{h % 12 or 12} {'AM' if h < 12 or h == 24 else 'PM'}"


def hour_short(h: int) -> str:
    """Tiny axis label: '1p' or '13'."""
    return f"{h:02d}" if MODE == "24" else f"{h % 12 or 12}{'a' if h < 12 or h == 24 else 'p'}"
