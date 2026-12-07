"""
Syllentra - UI building blocks (HTML + CSS) matching the design mockup.

Each function returns an HTML string built from plain data (the output of
services.py). Nothing here depends on Streamlit, so the same pieces can be
reused in a static preview, the report screenshots, or a future web front end.
"""

from __future__ import annotations

from datetime import date, datetime
from html import escape

import re

import clock


ICONS = {  # simple inline SVG icons (stroke = currentColor)
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "palette": '<path d="M12 3a9 9 0 1 0 0 18c1.5 0 2-1 2-2s-1-1.5-1-2.5S14 15 15 15h2a4 4 0 0 0 4-4c0-4.4-4-8-9-8z"/><circle cx="7.5" cy="11" r="1"/><circle cx="10" cy="7" r="1"/><circle cx="15" cy="7.5" r="1"/>',
    "play": '<rect x="3" y="4" width="18" height="14" rx="2"/><path d="m10 8 5 3-5 3z"/><path d="M8 21h8"/>',
    "database": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
    "book": '<path d="M4 5a2 2 0 0 1 2-2h12v16H6a2 2 0 0 0-2 2z"/><path d="M4 21V5"/><path d="M8 7h7"/>',
    "chart": '<path d="M4 20V10"/><path d="M10 20V4"/><path d="M16 20v-7"/><path d="M22 20H2"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
}


def icon(name: str, size: int = 22) -> str:
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')


def tint(hex_color: str, alpha: str = "26") -> str:
    """Light background version of a course color (hex + alpha)."""
    return f"{hex_color}{alpha}"


def _clean(html: str) -> str:
    """Remove leading spaces so Markdown never treats HTML as a code block."""
    return "\n".join(line.strip() for line in html.splitlines() if line.strip())


# ---------------------------------------------------------------------------
# Global styles
# ---------------------------------------------------------------------------

THEMES = {
    "light": {"page": "#F5F8FD", "card": "#FFFFFF", "line": "#E1E8F3", "grid": "#EDF2FA", "ink": "#0B2D5B",
              "muted": "#5B6B85", "input": "#FFFFFF", "blue": "#2563EB", "blue-soft": "#EAF2FF", "blue-ink": "#1D4ED8", "red": "#E5484D",
              "chip-red-bg": "#FFF5F5", "chip-maybe-bg": "#F8FAFC", "chip-maybe-line": "#C9D2E0",
              "est-bg": "#EEF2FF", "est-ink": "#4F46E5", "est-line": "#A5B4FC",
              "personal-bg": "#EFE9FB", "personal-line": "#C9B8F2", "personal-ink": "#4C3A87",
              "free-a": "#F0FBF4", "free-b": "#FAFEFB", "free-line": "#BFE8CC",
              "urgent-bg": "#FDECEC", "urgent-ink": "#B42318", "good-bg": "#E7F7EE", "good-ink": "#15803D",
              "warn-bg": "#FFF6E5", "warn-ink": "#B45309", "slate-bg": "#F1F5F9", "slate-ink": "#475569",
              "purple-bg": "#F3E8FF", "purple-ink": "#7C3AED", "donut-free": "#E2E8F0",
              "shadow": "rgba(11,45,91,.05)", "media-filter": "none", "marker": "#FFE45C", "marker-ink": "#0B2D5B", "exam-bg": "#FFE45C", "exam-line": "#EA580C", "exam-ink": "#0B2D5B", "blk-ink": "#0B2D5B", "blk-sub": "#33476B", "dot": "#D3DDEE", "today": "#F2F7FF"},
    "dark": {"page": "#071327", "card": "#0E1E3A", "line": "#1E3257", "grid": "#132748", "ink": "#E6EEFB",
             "muted": "#93A4C3", "input": "#10223F", "blue": "#60A5FA", "blue-soft": "#16305C", "blue-ink": "#BFDBFE", "red": "#F87171",
             "chip-red-bg": "#3A1D24", "chip-maybe-bg": "#1B2740", "chip-maybe-line": "#3B4A66",
             "est-bg": "#232B5C", "est-ink": "#A5B4FC", "est-line": "#6366F1",
             "personal-bg": "#2C2350", "personal-line": "#5B4BA0", "personal-ink": "#D8CCFF",
             "free-a": "#14291F", "free-b": "#172E23", "free-line": "#2F6B47",
             "urgent-bg": "#3A1D24", "urgent-ink": "#FCA5A5", "good-bg": "#14332A", "good-ink": "#6EE7A8",
             "warn-bg": "#3A2C12", "warn-ink": "#FBBF24", "slate-bg": "#1E293B", "slate-ink": "#CBD5E1",
             "purple-bg": "#2E2152", "purple-ink": "#C4B5FD", "donut-free": "#334155",
             "shadow": "rgba(0,0,0,.3)", "media-filter": "invert(.9) hue-rotate(180deg)", "marker": "#F5D84A", "marker-ink": "#0B2D5B", "exam-bg": "#F5D84A", "exam-line": "#FB923C", "exam-ink": "#0B2D5B", "blk-ink": "#F1F5FF", "blk-sub": "#C9D6EE", "dot": "#142744", "today": "#0F2443"},
}
THEME_NAMES = {"light": "Light", "dark": "Dark", "auto": "Auto (follow device)"}


def _vars(theme: str) -> str:
    return " ".join(f"--{k}:{v};" for k, v in THEMES[theme].items())


def css(theme: str = "light") -> str:
    """All styles. `theme` is light, dark or auto (follows the device's setting).
    Streamlit itself is locked to its light theme (.streamlit/config.toml); these rules restyle its
    widgets too, so the whole page always switches together."""
    if theme == "auto":
        root = (f":root {{ {_vars('light')} }}\n"
                f"@media (prefers-color-scheme: dark) {{ :root {{ {_vars('dark')} }} }}")
    else:
        root = f":root {{ {_vars(theme if theme in THEMES else 'light')} }}"
    return "<style>\n" + root + "\n" + _CSS_RULES + REPAIR_CSS + WHATIF_CSS + READY_CSS + INTAKE_CSS + "</style>"


_CSS_RULES = """
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500..800&family=Geist:wght@400;500;600;700&family=Montserrat:wght@700;800&display=swap');
:root { --side:#0B2D5B; --wordmark:'Montserrat', 'Geist', system-ui, sans-serif; --display:'Bricolage Grotesque', 'Geist', system-ui, sans-serif; }
html, body, [class*="css"], .stApp, .stApp button, .stApp input, .stApp textarea { font-family:'Geist', system-ui, sans-serif; }
.stApp h1, .stApp h2, .stApp h3, .sp-display { font-family:var(--display); letter-spacing:-.02em; }
/* a planner page: faint dot grid */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] { color:var(--ink);
  background-color:var(--page); background-image:radial-gradient(var(--dot) 1px, transparent 1.2px); background-size:22px 22px; }
header[data-testid="stHeader"] { background:transparent; }
.block-container { padding-top:1.2rem; max-width:1500px; }
/* Streamlit's own widgets follow the theme */
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp p, .stApp li, .stApp label, .stApp span,
[data-testid="stMarkdownContainer"], [data-testid="stWidgetLabel"] { color:var(--ink); }
[data-testid="stCaptionContainer"], .stApp small { color:var(--muted) !important; }
.stApp hr { border-color:var(--line); }
.stButton button, .stFormSubmitButton button, .stDownloadButton button {
  background:var(--card); color:var(--ink); border:1px solid var(--line); border-radius:999px; font-weight:600; }
.stButton button:hover, .stFormSubmitButton button:hover { border-color:var(--blue); color:var(--blue); }
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"],
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {
  background:var(--blue) !important; color:#fff !important; border-color:var(--blue) !important; }
.stButton button[kind="primary"] *, [data-testid="stBaseButton-primary"] * { color:#fff !important; }
[data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="select"] > div, [data-baseweb="textarea"],
.stTextArea textarea, .stNumberInput input, .stDateInput input, .stTimeInput input {
  background:var(--input) !important; border-color:var(--line) !important; color:var(--ink) !important; }
.stApp input, .stApp textarea { color:var(--ink) !important; -webkit-text-fill-color:var(--ink); }
[data-baseweb="select"], [data-baseweb="select"] div, [data-testid="stSelectbox"] div[role="combobox"],
[data-testid="stMultiSelect"] div[role="combobox"] { background-color:var(--input) !important; }
/* every layer of text fields, dropdowns, date and time pickers (newer Streamlit nests extra divs) */
.stApp [data-baseweb="input"], .stApp [data-baseweb="input"] div, .stApp [data-baseweb="base-input"],
.stApp [data-baseweb="textarea"], .stApp [data-baseweb="textarea"] div, .stApp [data-baseweb="select"] > div,
.stApp [data-baseweb="select"] div, .stApp [data-testid="stTextInputRootElement"], .stApp [data-testid="stTextInputRootElement"] div,
.stApp [data-testid="stDateInput"] div[data-baseweb], .stApp [data-testid="stTimeInput"] div[data-baseweb],
.stApp input, .stApp textarea { background-color:var(--input) !important; color:var(--ink) !important; }
.stApp [data-baseweb="input"], .stApp [data-baseweb="select"] > div, .stApp [data-baseweb="textarea"] { border-color:var(--line) !important; }
.stApp input::placeholder, .stApp textarea::placeholder { color:var(--muted) !important; -webkit-text-fill-color:var(--muted) !important; opacity:1; }
.stApp [data-baseweb="select"] [data-baseweb="tag"], .stApp [data-baseweb="select"] [data-baseweb="tag"] * { background-color:var(--blue-soft) !important; color:var(--blue-ink) !important; }
/* the same, found by widget name (works whether or not Streamlit marks its parts with data-baseweb);
   the label is left alone so it doesn't get a box behind it */
:is([data-testid="stSelectbox"], [data-testid="stMultiSelect"], [data-testid="stTimeInput"], [data-testid="stDateInput"],
    [data-testid="stNumberInput"], [data-testid="stTextInput"], [data-testid="stTextArea"])
  :is(div, input, textarea, span[aria-hidden]):not([data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] *, [data-testid="stTooltipIcon"], [data-testid="stTooltipIcon"] *) {
  background-color:var(--input) !important; color:var(--ink) !important; -webkit-text-fill-color:var(--ink); border-color:var(--line) !important; }
:is([data-testid="stSelectbox"], [data-testid="stMultiSelect"], [data-testid="stTimeInput"], [data-testid="stDateInput"]) svg {
  fill:var(--muted) !important; color:var(--muted) !important; }
[data-testid="stMultiSelect"] span[role="button"], [data-testid="stMultiSelect"] span[role="button"] * {
  background-color:var(--blue-soft) !important; color:var(--blue-ink) !important; -webkit-text-fill-color:var(--blue-ink); }
/* open dropdown lists and the date picker's calendar (drawn outside the page container) */
[role="listbox"], [role="listbox"] *, [data-testid="stSelectboxVirtualDropdown"], [data-testid="stSelectboxVirtualDropdown"] * {
  background-color:var(--card) !important; color:var(--ink) !important; }
[role="option"]:hover, [role="option"][aria-selected="true"] { background-color:var(--grid) !important; }
/* buttons Streamlit draws itself: upload, popover, download, form and secondary buttons */
.stApp [data-testid="stBaseButton-secondary"], .stApp [data-testid="stBaseButton-secondaryFormSubmit"],
.stApp [data-testid="stPopover"] button, .stApp [data-testid="stPopoverButton"], .stApp [data-testid="stFileUploaderDropzone"] button,
.stApp [data-testid="stDownloadButton"] button:not([kind="primary"]), .stApp button[kind="secondary"] {
  background:var(--card) !important; color:var(--ink) !important; border:1px solid var(--line) !important; }
.stApp [data-testid="stBaseButton-secondary"] *, .stApp [data-testid="stPopover"] button *, .stApp [data-testid="stFileUploaderDropzone"] button *,
.stApp button[kind="secondary"] * { color:var(--ink) !important; }
[data-testid="stPopoverBody"], [data-baseweb="popover"] [data-testid="stPopoverBody"] { background:var(--card) !important; color:var(--ink); }
/* expander header stays dark when open */
.stApp [data-testid="stExpander"] summary, .stApp [data-testid="stExpander"] details[open] > summary,
.stApp [data-testid="stExpander"] summary:hover { background:var(--card) !important; color:var(--ink) !important; }
.stApp [data-testid="stExpander"] summary * { color:var(--ink) !important; }
.stApp [data-testid="stExpander"] summary svg { fill:var(--muted) !important; }
[data-baseweb="select"] div, [data-baseweb="select"] span, [data-baseweb="select"] input { color:var(--ink) !important;
  -webkit-text-fill-color:var(--ink) !important; }
[data-baseweb="select"] svg { fill:var(--muted) !important; color:var(--muted) !important; }
[data-baseweb="popover"] > div, [data-baseweb="popover"] ul, [data-baseweb="menu"], [role="listbox"] {
  background-color:var(--card) !important; border-color:var(--line) !important; }
[data-baseweb="popover"] li, [role="option"], [role="option"] * { color:var(--ink) !important; background-color:transparent; }
[role="option"]:hover, [role="option"][aria-selected="true"] { background-color:var(--grid) !important; }
[data-baseweb="calendar"], [data-baseweb="calendar"] * { background-color:var(--card); color:var(--ink) !important; }
[data-baseweb="calendar"] [aria-selected="true"] div, [data-baseweb="calendar"] [aria-selected="true"] { background-color:var(--blue) !important; color:#fff !important; }
[data-baseweb="tooltip"], [data-baseweb="tooltip"] > div, [data-testid="stTooltipContent"] { background:#1F2937 !important; }
[data-baseweb="tooltip"] *, [data-testid="stTooltipContent"] * { color:#F8FAFC !important; }
[data-baseweb="checkbox"] span, [data-baseweb="radio"] div:first-child { border-color:var(--muted); }
[data-testid="stRadio"] label p, [data-testid="stCheckbox"] label p { color:var(--ink) !important; }
[data-testid="stSliderTickBarMin"], [data-testid="stSliderTickBarMax"], [data-testid="stThumbValue"],
[data-testid="stTickBarMin"], [data-testid="stTickBarMax"] { color:var(--muted) !important; }
[data-testid="stFileUploaderDropzone"], [data-testid="stFileUploader"] section { background:var(--input) !important; color:var(--ink); }
[data-testid="stFileUploaderDropzone"] * { color:var(--ink); }
[data-testid="stToast"] { background:var(--card) !important; color:var(--ink) !important; }
.stApp code { background:var(--grid); color:var(--ink); }
[data-testid="stNumberInput"] button { background:var(--input); color:var(--ink); border-color:var(--line); }
[data-testid="stExpander"] details, [data-testid="stForm"] { background:var(--card); border-color:var(--line) !important; }
[data-testid="stMetricValue"], [data-testid="stMetricLabel"] { color:var(--ink); }
[data-baseweb="tab-list"] button { color:var(--muted); }
[data-baseweb="tab-list"] button[aria-selected="true"] { color:var(--blue); }
[data-testid="stAlert"] { filter:var(--media-filter); }
/* tables and charts are drawn by Streamlit in light colors: flip them in dark mode */
[data-testid="stDataFrame"], [data-testid="stTable"], [data-testid="stVegaLiteChart"],
[data-testid="stArrowVegaLiteChart"] { filter:var(--media-filter); }
/* Sidebar (navy in every theme) */
section[data-testid="stSidebar"] { background:var(--side); border-right:1px solid rgba(255,255,255,.04); }
section[data-testid="stSidebar"] *:not([data-baseweb="tooltip"] *) { color:#E6ECF7 !important; }
section[data-testid="stSidebar"] [role="radiogroup"] label { padding:9px 14px; border-radius:999px; margin:2px 0; width:100%; font-weight:500; }
section[data-testid="stSidebar"] [role="radiogroup"] label:hover { background:rgba(255,255,255,.08); }
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) { background:#2563EB; box-shadow:0 4px 14px rgba(37,99,235,.35); }
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) * { color:#FFFFFF !important; font-weight:700; }
section[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child { display:none; }
section[data-testid="stSidebar"] .stButton button { background:rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.16);
  padding:4px 0; min-height:0; font-size:12px; white-space:nowrap; }
section[data-testid="stSidebar"] .stButton button:hover { background:rgba(255,255,255,.14); }
.stApp section[data-testid="stSidebar"] :is(button[kind="secondary"], [data-testid="stBaseButton-secondary"]) {
  background:rgba(255,255,255,.06) !important; border:1px solid rgba(255,255,255,.16) !important; color:#E6ECF7 !important; }
.stApp section[data-testid="stSidebar"] :is(button[kind="secondary"], [data-testid="stBaseButton-secondary"]):hover { background:rgba(255,255,255,.14) !important; }
.stApp section[data-testid="stSidebar"] :is(button[kind="secondary"], [data-testid="stBaseButton-secondary"]) * { color:#E6ECF7 !important; }
.stApp section[data-testid="stSidebar"] :is(button[kind="primary"], [data-testid="stBaseButton-primary"]) {
  background:rgba(255,255,255,.92) !important; border-color:transparent !important; }
.stApp section[data-testid="stSidebar"] :is(button[kind="primary"], [data-testid="stBaseButton-primary"]) * { color:#0B2D5B !important; }
section[data-testid="stSidebar"] .stButton button[kind="primary"],
section[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] { background:rgba(255,255,255,.92) !important; border-color:transparent !important; }
section[data-testid="stSidebar"] .stButton button[kind="primary"] *, section[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] * { color:#0B2D5B !important; }
.sp-side-label { font-size:13px; opacity:.65; margin:6px 0 4px; }
/* Generic pieces */
.sp-brand { display:flex; align-items:center; gap:10px; margin:4px 0 18px; }
.sp-brand svg { flex:none; display:block; }
.sp-brand .tile { flex:none; background:#FFFFFF; border-radius:12px; padding:5px; box-shadow:0 4px 14px rgba(0,0,0,.25); }
.sp-wordmark { font-family:var(--wordmark); font-weight:800; letter-spacing:-.035em; line-height:1; white-space:nowrap; }
.sp-wordmark .a { color:var(--ink); } .sp-wordmark .b { color:var(--blue); }
section[data-testid="stSidebar"] .sp-wordmark .a { color:#FFFFFF !important; }
section[data-testid="stSidebar"] .sp-wordmark .b { color:#60A5FA !important; }
.sp-brand .sp-wordmark { font-size:26px; }
.sp-tagline { font-size:12px; letter-spacing:.01em; opacity:.75; margin-top:3px; }
section[data-testid="stSidebar"] .sp-brand .mono, .sp-brand .mono { color:#0B2D5B !important; }
.sp-brand .mono { width:32px; height:32px; border-radius:10px; background:var(--marker); color:#0B2D5B !important; display:grid; place-items:center;
  font-size:19px; font-weight:800; transform:rotate(-6deg); }
.sp-hello h1 { font-family:var(--display); font-size:34px; font-weight:700; margin:0; color:var(--ink); letter-spacing:-.03em; line-height:1.1; }
.sp-hello p { color:var(--muted); margin:6px 0 0; font-size:15px; }
.sp-hello p b { color:var(--ink); font-weight:600; }
.sp-card { box-sizing:border-box; background:var(--card); border:1px solid var(--line); border-radius:22px; padding:16px 18px;
           box-shadow:0 1px 0 var(--shadow); color:var(--ink); }
.sp-card h3 { font-family:var(--display); font-size:19px; font-weight:700; letter-spacing:-.02em; margin:0 0 10px; color:var(--ink); }
.sp-strip { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); padding:6px 4px; }
@media (max-width:900px) { .sp-strip { grid-template-columns:repeat(2,minmax(0,1fr)); } }
.sp-strip .cell { padding:8px 18px; border-left:1px solid var(--line); }
.sp-strip .cell:first-child { border-left:none; }
.sp-strip .num { font-family:var(--display); font-size:32px; font-weight:700; letter-spacing:-.03em; line-height:1; color:var(--ink); }
.sp-strip .num small { font-family:'Geist', sans-serif; font-size:14px; font-weight:500; color:var(--muted); margin-left:4px; letter-spacing:0; }
.sp-strip .lab { font-size:13px; color:var(--muted); margin-top:6px; }
.sp-strip .lab i { font-style:normal; display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:7px; vertical-align:1px; }
.sp-delta { font-size:12px; font-weight:700; border-radius:999px; padding:2px 8px; margin-left:8px; }
.sp-pill { display:inline-block; border-radius:999px; padding:3px 10px; font-size:13px; font-weight:600; }
.sp-pill.hot { background:var(--marker) !important; color:var(--marker-ink) !important; transform:rotate(-2deg); }
.sp-row { display:flex; align-items:center; gap:12px; padding:10px 0; border-bottom:1px solid var(--line); }
.sp-row:last-child { border-bottom:none; }
.sp-dot { width:12px; height:12px; border-radius:50%; flex:none; }
.sp-row .t { font-weight:700; font-size:15px; color:var(--ink); }
.sp-row .s { font-size:13px; color:var(--muted); }
.sp-row .r { margin-left:auto; }
/* Page header and scroll panels: each page fits the window, long parts scroll inside */
.sp-page h1 { font-size:26px; font-weight:800; margin:0; color:var(--ink); letter-spacing:-.01em; }
.sp-page p { color:var(--muted); margin:2px 0 4px; font-size:14px; }
[class*="st-key-panel"] { overflow-y:auto; overflow-x:hidden; padding-right:6px; }
.st-key-panel_week_sessions { max-height:calc(100vh - 260px); }
.st-key-panel_add_result { max-height:calc(100vh - 470px); min-height:200px; }
.st-key-panel_history { max-height:calc(100vh - 230px); }
.st-key-panel_preview { max-height:calc(100vh - 300px); }
.st-key-panel_today { background:var(--card); border:1px solid var(--line); border-radius:18px; padding:14px 14px 10px;
  max-height:none; overflow:visible; margin-bottom:12px; gap:6px; }
.st-key-panel_today [data-testid="stCheckbox"] { justify-content:center; }
.st-key-panel_today [data-testid="stMarkdownContainer"], .st-key-panel_today .stMarkdown { margin-bottom:0 !important; }
.st-key-panel_today [data-testid="stHorizontalBlock"] { gap:6px; align-items:center; }
.st-key-panel_today [data-testid="stVerticalBlock"] { gap:6px; }
.st-key-panel_week_details { max-height:calc(100vh - 360px); }
.st-key-panel_schedule_list { max-height:calc(100vh - 230px); }
.st-key-panel_schedule_side { max-height:calc(100vh - 200px); }
.st-key-panel_course_tl { max-height:calc(100vh - 610px); min-height:240px; }
.st-key-panel_course_info { max-height:calc(100vh - 660px); min-height:200px; }
.st-key-panel_label_left, .st-key-panel_label_right { max-height:calc(100vh - 330px); }
/* Right column of the dashboard: one panel as tall as the window, deadlines scroll inside it */
.sp-side { display:flex; flex-direction:column; gap:14px; width:100%; max-width:100%; min-width:0; }
.sp-side .sp-row { min-width:0; }
.sp-side .sp-card { display:flex; flex-direction:column; min-height:0; }
.sp-side .sp-dl { flex:1 1 auto; }
.sp-side .sp-dl .list { overflow-y:auto; min-height:0; flex:1 1 auto; margin-right:-8px; padding-right:8px; }
.sp-side .sp-prog { flex:none; }
.sp-row .one { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sp-row > div:not(.r) { min-width:0; flex:1 1 auto; }
/* Calendar: positions are percentages of the column, so the whole day scales to --cal-h */
.sp-calcard { display:flex; flex-direction:column; }
.sp-calcard.fit { min-height:420px; }
.sp-cal { display:grid; grid-template-columns:44px repeat(7,minmax(84px,1fr)); overflow-x:auto;
          grid-template-rows:auto auto minmax(0,1fr); flex:1 1 auto; min-height:0; }
.sp-cal .hd { text-align:center; padding:2px 0 6px; font-weight:800; font-size:15px; border-bottom:1px solid var(--line); color:var(--ink); }
.sp-cal .hd span { display:block; font-weight:600; font-size:13px; color:var(--blk-sub); }
.sp-cal .hd.today span { display:table; margin:2px auto 0; background:var(--marker); color:var(--marker-ink); font-weight:700;
  border-radius:6px; padding:0 6px; transform:rotate(-2deg); }
.sp-cal .col.today { background-color:var(--today); }
.sp-cal .chips { min-height:24px; padding:3px 3px; display:flex; flex-direction:column; gap:3px; border-bottom:1px solid var(--line); }
.sp-chip { font-size:12.5px; font-weight:700; border-radius:4px 8px 8px 4px; padding:2px 7px; border:none; border-left:3px solid var(--marker-ink);
           color:var(--marker-ink); background:var(--marker); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sp-chip.maybe { border:1px dashed var(--chip-maybe-line); color:var(--muted); background:var(--chip-maybe-bg); border-radius:8px; }
.sp-chip.more { border:1px solid var(--line); color:var(--muted); background:transparent; text-align:center; border-radius:8px; }
.sp-chip.est { border:1.5px dashed var(--est-line); color:var(--est-ink); border-radius:8px;
  background:repeating-linear-gradient(135deg, var(--est-bg) 0 6px, transparent 6px 12px); }
.sp-q { display:inline-grid; place-items:center; width:13px; height:13px; border-radius:50%; border:1.3px solid currentColor;
  font-size:9px; font-weight:800; margin-left:4px; vertical-align:-1px; line-height:1; }
@keyframes sp-confirm { 0% { box-shadow:0 0 0 0 var(--marker); } 40% { box-shadow:0 0 0 7px var(--marker); } 100% { box-shadow:0 0 0 3px transparent; } }
.sp-fresh { animation:sp-confirm 1.6s ease-out .3s 2 both; }
@media (prefers-reduced-motion: reduce) { .sp-fresh { animation:none; outline:3px solid var(--marker); } }
.sp-cal .axis { position:relative; height:var(--cal-h, 100%); min-height:calc(var(--cal-hours) * 36px); }
.sp-cal .axis div { position:absolute; right:6px; font-size:12px; font-weight:600; color:var(--blk-sub); transform:translateY(-7px); white-space:nowrap; }
.sp-cal .col { position:relative; height:var(--cal-h, 100%); min-height:calc(var(--cal-hours) * 36px); border-left:1px solid var(--line);
               background-image:linear-gradient(to bottom, var(--grid) 1px, transparent 1px);
               background-size:100% calc(100% / var(--cal-hours)); }
.sp-blk { position:absolute; left:3px; right:3px; border-radius:10px; padding:3px 7px; overflow:hidden; font-size:12.5px;
          line-height:1.25; border:1px solid; border-left-width:4px; color:var(--blk-ink); font-weight:500; }
.sp-blk b { display:block; font-size:13px; font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; color:var(--blk-ink); }
.sp-blk .sub { color:var(--blk-sub); display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sp-blk:not(.one) .tm { display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sp-blk .tm { color:var(--blk-sub); font-size:12px; font-weight:600; }
.sp-blk.one { white-space:nowrap; text-overflow:ellipsis; }
.sp-blk.one b { display:inline; }
.sp-blk.study { border-style:solid; border-width:1px 1px 1px 4px; }
.sp-blk.study.est { border-style:dashed; border-left-style:solid; }
.sp-blk.done { opacity:.55; text-decoration:line-through; }
/* quizzes and exams on the grid: in a class block, or at their own time */
.sp-blk.exam { background:var(--exam-bg); border:2px solid var(--exam-line); border-left-width:6px; color:var(--exam-ink);
  box-shadow:0 0 0 2px color-mix(in srgb, var(--exam-line) 25%, transparent), 0 4px 12px rgba(234,88,12,.25); z-index:2; }
.sp-blk.exam b, .sp-blk.exam .tm, .sp-blk.exam .sub { color:var(--exam-ink); }
.sp-blk.exam b.ex:before { content:"▲ "; font-size:10px; vertical-align:1px; color:var(--exam-line); }
.sp-blk.exam b { display:block; }
.sp-blk.exam.est { border-style:dashed; background:repeating-linear-gradient(135deg, var(--exam-bg) 0 8px, color-mix(in srgb, var(--exam-bg) 55%, transparent) 8px 16px); }
/* calendar: the block happening now gets a progress bar, the next study block a ring */
.sp-blk.nowblk { box-shadow:0 0 0 2px var(--blue), 0 4px 14px rgba(37,99,235,.25); }
.sp-blk .pg { position:absolute; left:0; right:0; bottom:0; height:4px; background:rgba(0,0,0,.08); }
.sp-blk .pg i { display:block; height:100%; background:var(--blue); }
.sp-blk.nextblk { outline:2px dashed var(--blue); outline-offset:1px; }
/* one-line week summary */
.sp-line { display:flex; flex-wrap:wrap; align-items:center; gap:6px 10px; padding:10px 18px; border-radius:14px;
  background:var(--card); border:1px solid var(--line); font-size:15px; color:var(--blk-sub); }
.sp-line b { color:var(--ink); }
.sp-line .lead { font-weight:800; color:var(--ink); margin-right:4px; }
.sp-line .nx { margin-left:auto; display:inline-flex; align-items:center; gap:6px; }
.sp-line .nx i { width:10px; height:10px; border-radius:50%; display:inline-block; }
/* today's agenda */
.sp-ag-h { display:flex; align-items:center; justify-content:space-between; gap:8px; margin:2px 0 4px; }
.sp-ag-h > div { min-width:0; }
.sp-ag-h b { font-size:20px; font-weight:800; color:var(--ink); margin-right:8px; }
.sp-ag-h span { color:var(--blk-sub); font-size:13px; white-space:nowrap; }
.sp-ag-h .cnt { white-space:nowrap; flex:none; font-size:12px; font-weight:700; color:var(--blue-ink); background:var(--blue-soft); padding:2px 10px; border-radius:999px; }
.sp-ag-h + .due, .due { display:block; font-size:13px; font-weight:700; color:var(--ink); background:var(--marker);
  border-left:5px solid; border-radius:8px; padding:4px 10px; margin:0 0 6px; }
.sp-ag { display:flex; gap:10px; align-items:stretch; padding:8px 10px; border-radius:12px; border-left:5px solid var(--c);
  background:color-mix(in srgb, var(--c) 10%, var(--card)); margin:0; min-height:44px; }
.sp-ag .tm { min-width:58px; flex:none; font-size:12.5px; font-weight:700; color:var(--ink); line-height:1.25; }
.sp-ag .tm span { display:block; font-weight:500; color:var(--blk-sub); }
.sp-ag .t { font-size:14.5px; font-weight:700; color:var(--ink); line-height:1.25; }
.sp-ag .s { font-size:13px; color:var(--blk-sub); line-height:1.3; }
.sp-ag .body { flex:1; min-width:0; }
.sp-ag.study { background:var(--card); border:1px solid var(--line); border-left:5px solid var(--c); }
.sp-ag.exam { background:var(--exam-bg); border:2px solid var(--exam-line); border-left:6px solid var(--c); }
.sp-ag.exam .t, .sp-ag.exam .s, .sp-ag.exam .tm, .sp-ag.exam .tm span { color:var(--exam-ink); }
.sp-ag.past { opacity:.5; }
.sp-ag.done { opacity:.55; }
.sp-ag.done .t { text-decoration:line-through; }
.sp-ag.now { box-shadow:0 0 0 2px var(--blue); }
.sp-ag .bd { margin-left:8px; font-size:11px; font-weight:800; padding:1px 8px; border-radius:999px; vertical-align:2px; }
.sp-ag .bd.now { background:var(--blue); color:#fff; }
.sp-ag .bd.next { background:var(--blue-soft); color:var(--blue-ink); }
.sp-ag .bd.done { background:var(--good-bg); color:var(--good-ink); }
.sp-ag .pg { height:5px; border-radius:999px; background:rgba(127,127,127,.2); margin-top:6px; overflow:hidden; }
.sp-ag .pg i { display:block; height:100%; border-radius:999px; }
.sp-ag-empty { font-size:13.5px; color:var(--blk-sub); padding:8px 4px; }
/* click a block: its details card */
.sp-blk { cursor:pointer; }
.sp-blk:focus { outline:3px solid var(--blue); outline-offset:1px; z-index:4; }
.sp-pop { display:none; position:absolute; left:6px; width:230px; margin-top:28px; z-index:30; background:var(--card);
  color:var(--ink); border:1px solid var(--line); border-left:5px solid; border-radius:12px; padding:10px 12px;
  box-shadow:0 12px 32px rgba(11,45,91,.22); font-size:13px; line-height:1.35; flex-direction:column; gap:2px; }
.sp-pop.flip { left:auto; right:6px; }
.sp-pop b { font-size:14px; }
.sp-pop span { display:block; color:var(--blk-sub); }
.sp-pop .mut { font-style:italic; }
.sp-blk:focus + .sp-pop { display:flex; }
.sp-legend .more { cursor:help; text-decoration:underline dotted; }
.sp-legend .hint { margin-left:auto; font-style:italic; }
/* change card, banner, overload warning */
.sp-change { background:var(--card); border:1px solid var(--line); border-left:6px solid; border-radius:14px; padding:12px 16px; }
.sp-change .what { font-size:17px; font-weight:700; color:var(--ink); margin-top:4px; }
.sp-change .tp, .sp-change .nt { font-size:13.5px; color:var(--blk-sub); margin-top:4px; }
.sp-change .ok { font-size:12px; font-weight:800; color:var(--good-ink); background:var(--good-bg); padding:2px 10px; border-radius:999px; }
.sp-change .chk { font-size:12px; font-weight:800; color:var(--warn-ink); background:var(--warn-bg); padding:2px 10px; border-radius:999px; }
.sp-banner { background:var(--blue-soft); color:var(--ink); border:1px solid var(--blue); border-radius:14px; padding:10px 16px; font-size:15px; }
.sp-warnbox { background:var(--warn-bg); color:var(--warn-ink); border-radius:14px; padding:10px 16px; font-size:14.5px; }
.sp-ag .bd.soon { background:var(--exam-bg); color:var(--exam-ink); }
.sp-blk.past, .sp-cal .chips.past { opacity:.72; filter:saturate(.8); }
.sp-blk.exam.past { opacity:.75; }
/* the current time on today's column */
.sp-now { position:absolute; left:0; right:0; height:0; border-top:2px solid var(--ink); z-index:3; pointer-events:none; }
.sp-now:before { content:""; position:absolute; left:-5px; top:-6px; width:10px; height:10px; border-radius:50%; background:var(--marker);
  border:2px solid var(--ink); box-sizing:border-box; }
.sp-now span { position:absolute; right:3px; top:-17px; font-size:10px; font-weight:700; background:var(--marker); color:var(--marker-ink);
  border-radius:5px; padding:0 4px; }
.sp-blk.free { background:repeating-linear-gradient(45deg,var(--free-a),var(--free-a) 6px,var(--free-b) 6px,var(--free-b) 12px);
               border:1px dashed var(--free-line); }
.sp-blk.personal { background:var(--personal-bg); border-color:var(--personal-line); color:var(--personal-ink); }
.sp-blk.personal b, .sp-blk.personal .tm, .sp-blk.personal .sub { color:var(--personal-ink); }
.sp-legend { display:flex; gap:16px; flex-wrap:wrap; font-size:13px; color:var(--blk-sub); margin-top:8px; }
.sp-legend i { display:inline-block; width:12px; height:12px; border-radius:3px; margin-right:6px; vertical-align:-2px; }
.sp-post { display:flex; gap:14px; align-items:center; flex-wrap:wrap; font-size:14px; color:var(--muted); }
.sp-post b { color:var(--ink); }
.sp-detail { font-size:13px; color:var(--muted); margin-top:10px; line-height:1.5; }
.sp-tagged { font-size:16px; line-height:2.2; color:var(--ink); }
.sp-tagged span.w { padding:2px 4px; border-radius:6px; }
.sp-tagged span.w small { font-size:10px; font-weight:700; margin-left:3px; opacity:.8; }
/* Parsed interpretation */
.sp-kv { display:grid; grid-template-columns:120px 1fr; row-gap:10px; align-items:center; font-size:14px; color:var(--ink); }
.sp-kv .k { color:var(--muted); font-weight:600; }
.sp-hist { border-left:2px solid var(--line); padding:0 0 14px 14px; position:relative; }
.sp-hist:before { content:""; position:absolute; left:-6px; top:3px; width:10px; height:10px; border-radius:50%; background:var(--blue); }
.sp-hist .when { font-size:12px; color:var(--muted); }
.sp-hist .what { font-size:14px; font-weight:600; color:var(--ink); }
.sp-hist .quote { font-size:13px; color:var(--muted); }
/* "What to do now" and the study timer */
.sp-now-card { display:block; padding:9px 18px; border-left:6px solid var(--marker); width:100%; max-width:100%; min-width:0;
  overflow:hidden; margin-bottom:14px; }
.sp-now-card .top { display:flex; align-items:baseline; gap:12px; min-width:0; }
.sp-now-card .top .big { flex:0 1 auto; min-width:0; }
.sp-now-card .top .eyebrow { flex:none; }
.sp-now-card .eyebrow { font-size:12.5px; font-weight:600; color:var(--muted); }
.sp-now-card .big { font-family:var(--display); font-size:19px; font-weight:700; letter-spacing:-.02em; color:var(--ink);
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sp-now-card .meta { font-size:13.5px; color:var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sp-now-card .meta b { color:var(--ink); font-weight:600; }
.sp-timer { display:flex; align-items:center; gap:18px; padding:14px 20px; border-left:6px solid var(--blue); }
.sp-timer .clock { font-family:var(--display); font-size:34px; font-weight:800; letter-spacing:-.02em; font-variant-numeric:tabular-nums; color:var(--ink); }
.sp-timer .clock.over { color:var(--good-ink); }
.sp-timer .bar { flex:1; height:10px; background:var(--grid); border-radius:999px; overflow:hidden; min-width:80px; }
.sp-timer .bar div { height:100%; background:var(--blue); border-radius:999px; }
.sp-timer .lab { font-size:13px; color:var(--muted); }
.sp-timer .lab b { display:block; color:var(--ink); font-size:15px; }
.sp-demo { display:flex; gap:14px; align-items:center; flex-wrap:wrap; padding:10px 16px; border-radius:16px; background:var(--side); color:#E6ECF7; border:1px solid rgba(255,255,255,.12);
  font-size:13.5px; margin-bottom:6px; }
.sp-demo span { color:#E6ECF7 !important; }
.sp-demo b { color:#FFE45C !important; }
.sp-demo .step { opacity:.55; } .sp-demo .step.on { opacity:1; font-weight:700; }
.sp-demo .step.done { opacity:.8; text-decoration:line-through; }
.sp-chip .sp-q.warn, .sp-q.warn { background:var(--urgent-ink); color:#fff; border-color:var(--urgent-ink); }
.stApp .sp-check, .sp-check { color:var(--urgent-ink) !important; }
.stApp .sp-q.warn { color:#fff !important; }
.sp-check { display:inline-block; font-size:11px; font-weight:700; border-radius:999px; padding:1px 8px; margin-left:6px;
  background:var(--urgent-bg); color:var(--urgent-ink); vertical-align:2px; }
/* Settings: cards that save as you change them */
[class*="st-key-setcard_"] { background:var(--card); border:1px solid var(--line) !important; border-radius:22px; padding:16px 20px 14px;
  box-shadow:0 1px 0 var(--shadow); }
[class*="st-key-setcard_"] [data-testid="stVerticalBlockBorderWrapper"] { border:none !important; }
.sp-set-h { display:flex; align-items:center; gap:12px; margin:0 0 8px; }
.sp-set-h .ic { width:34px; height:34px; border-radius:11px; display:grid; place-items:center; flex:none; background:var(--blue-soft); color:var(--blue-ink); }
.sp-set-h .ic.y { background:var(--marker); color:var(--marker-ink); }
.sp-set-h b { display:block; font-family:var(--display); font-size:18px; font-weight:700; letter-spacing:-.02em; color:var(--ink); }
.sp-set-h span { display:block; font-size:12.5px; color:var(--muted); }
.sp-win { display:grid; grid-template-columns:34px 1fr 52px; gap:4px 8px; align-items:center; font-size:11.5px; color:var(--muted); margin-top:4px; }
.sp-win .bar { position:relative; height:14px; border-radius:5px; background:var(--grid); overflow:hidden; }
.sp-win .bar i { position:absolute; top:0; bottom:0; }
.sp-win .bar .w { background:color-mix(in srgb, #22C55E 22%, transparent); border-left:1.5px solid #22C55E; border-right:1.5px solid #22C55E; }
.sp-win .bar .f { background:repeating-linear-gradient(45deg, color-mix(in srgb, #22C55E 55%, transparent) 0 4px, transparent 4px 7px); }
.sp-win .bar .b { border-radius:3px; opacity:.9; }
.sp-win .ax { position:relative; height:12px; grid-column:2; }
.sp-win .ax span { position:absolute; transform:translateX(-50%); font-size:10px; }
.sp-win b { color:var(--ink); font-weight:600; text-align:right; }
.sp-saved { font-size:12.5px; color:var(--good-ink); }
/* segmented buttons (Settings): the whole group, whatever Streamlit calls each button */
.stApp [data-testid="stButtonGroup"] button { background:var(--card) !important; color:var(--ink) !important; border-color:var(--line) !important; }
.stApp [data-testid="stButtonGroup"] button * { color:var(--ink) !important; }
.stApp [data-testid="stButtonGroup"] button:is([kind*="Active"], [aria-checked="true"], [aria-pressed="true"], [data-testid*="Active"]) {
  background:var(--blue-soft) !important; border-color:var(--blue) !important; }
.stApp [data-testid="stButtonGroup"] button:is([kind*="Active"], [aria-checked="true"], [aria-pressed="true"], [data-testid*="Active"]) * {
  color:var(--blue-ink) !important; font-weight:700; }
/* Courses page */
.sp-cc { box-sizing:border-box; border-radius:18px; padding:14px 16px 12px; border:1px solid var(--line); background:var(--card);
  color:var(--ink); border-top:4px solid var(--c); min-height:216px; display:flex; flex-direction:column; gap:7px; }
.sp-cc .code { font-family:var(--display); font-weight:700; font-size:18px; letter-spacing:-.02em; }
.sp-cc .tt { font-size:12.5px; color:var(--muted); line-height:1.35; }
.sp-cc .tt.one { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sp-cc .nx { font-size:12.5px; border-radius:10px; background:var(--grid); padding:6px 9px; line-height:1.35; }
.sp-cc .nx b { display:block; font-size:13px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sp-cc .nx.hot { background:var(--marker); color:var(--marker-ink); }
.sp-cc .nx.hot * { color:var(--marker-ink); }
.sp-gw { display:flex; height:8px; border-radius:999px; overflow:hidden; gap:2px; }
.sp-gw i { display:block; height:100%; background:var(--c); }
.sp-cc .cnt { display:flex; gap:5px; flex-wrap:wrap; margin-top:auto; }
.sp-cc .cnt span { font-size:11px; font-weight:600; border-radius:999px; padding:1px 7px; background:var(--grid); color:var(--muted); }
.sp-cc .cnt span.est { background:var(--est-bg); color:var(--est-ink); }
.sp-tlr { display:grid; grid-template-columns:104px 1fr auto; gap:3px 14px; padding:9px 0; border-bottom:1px solid var(--line); align-items:start; color:var(--ink); }
.sp-tlr:last-child { border-bottom:none; }
.sp-tlr .w { font-size:12.5px; color:var(--muted); padding-top:1px; }
.sp-tlr .t { font-weight:700; font-size:14px; }
.sp-tlr .t small { font-weight:500; color:var(--muted); margin-left:6px; font-size:12px; }
.sp-tlr .cv { font-size:12.5px; color:var(--muted); grid-column:2; }
.sp-tlr.past { opacity:.5; }
.sp-tlr.now .w { color:var(--ink); font-weight:700; }
.sp-st { font-size:11px; font-weight:700; border-radius:999px; padding:2px 8px; white-space:nowrap; }
.sp-st.confirmed { background:var(--good-bg); color:var(--good-ink); }
.sp-st.estimated { background:var(--est-bg); color:var(--est-ink); border:1px dashed var(--est-line); }
.sp-st.week, .sp-st.tba { background:var(--warn-bg); color:var(--warn-ink); }
.sp-st.past, .sp-st.cancelled { background:var(--grid); color:var(--muted); }
/* My schedule grid */
.sp-wk { display:grid; grid-template-columns:40px repeat(7, minmax(0,1fr)); }
.sp-wk .hd { text-align:center; font-weight:700; font-size:13px; padding-bottom:6px; color:var(--ink); border-bottom:1px solid var(--line); }
.sp-wk .ax, .sp-wk .col { position:relative; height:var(--h); }
.sp-wk .ax div { position:absolute; right:6px; font-size:10.5px; color:var(--muted); transform:translateY(-6px); }
.sp-wk .col { border-left:1px solid var(--line); background-image:linear-gradient(to bottom, var(--grid) 1px, transparent 1px);
  background-size:100% calc(100% / var(--hours)); }
.sp-wk .b { position:absolute; left:3px; right:3px; border-radius:8px; font-size:11px; padding:2px 6px; overflow:hidden; line-height:1.25; color:var(--ink); }
.sp-wk .b.cls { border:1px dashed var(--line); color:var(--muted); background:var(--grid); }
.sp-wk .b.mine { background:var(--personal-bg); border:1px solid var(--personal-line); color:var(--personal-ink); font-weight:600; }
.sp-wk .b.mine.Work { background:color-mix(in srgb, #F5B544 24%, var(--card)); border-color:#F5B544; color:var(--ink); }
.sp-wk .b.mine.Sport { background:color-mix(in srgb, #4CC07A 24%, var(--card)); border-color:#4CC07A; color:var(--ink); }
.sp-wk .b.mine.Commute { background:color-mix(in srgb, #8AA9CC 24%, var(--card)); border-color:#8AA9CC; color:var(--ink); }
.sp-wk .b.clash { outline:2px solid var(--urgent-ink); }
.sp-wk .b small { display:block; font-weight:500; opacity:.8; }
/* Getting started strip */
.sp-start { display:flex; align-items:center; gap:14px; flex-wrap:wrap; padding:9px 16px; margin-bottom:10px; border-style:dashed !important; }
.sp-start .ttl { font-weight:700; font-size:14px; color:var(--ink); }
.sp-start .ttl small { font-weight:500; color:var(--muted); margin-left:6px; }
.sp-start .s { font-size:13px; color:var(--muted); display:flex; align-items:center; gap:6px; }
.sp-start .s i { width:16px; height:16px; border-radius:50%; border:1.5px solid var(--muted); display:grid; place-items:center; font-style:normal;
  font-size:10px; font-weight:800; box-sizing:border-box; }
.sp-start .s.done { color:var(--ink); text-decoration:line-through; text-decoration-color:var(--muted); }
.sp-start .s.done i { background:var(--good-ink); border-color:var(--good-ink); color:#fff; }
.sp-start .s.next { color:var(--ink); font-weight:700; }
.sp-start .s.next i { border-color:var(--blue); background:var(--marker); }
/* Sign-in page */
.sp-auth { text-align:center; margin:6vh 0 18px; }
.sp-auth .sp-wordmark { display:block; font-size:44px; margin:10px 0 6px; }
.sp-auth .tag { color:var(--ink); font-size:17px; font-weight:500; margin:0 0 4px; }
.sp-auth p { color:var(--muted); font-size:14px; margin:0; }
/* Phones and narrow windows: stack, scroll the week sideways, let panels grow */
@media (max-width: 700px) {
  .sp-cal.has-today { grid-template-columns:52px 1fr !important; }
  .sp-cal.has-today > .hd:not(.today):not(:first-child),
  .sp-cal.has-today > .chips:not(.today):not(:first-child),
  .sp-cal.has-today > .col:not(.today) { display:none; }
  .block-container { padding:0.8rem 0.8rem 3rem !important; }
  .sp-hello h1 { font-size:25px; }
  .sp-page h1 { font-size:22px; }
  .sp-strip .num { font-size:24px; }
  .sp-strip .cell { padding:6px 10px; }
  .sp-cal { --colmin:68px; }
  .sp-calcard.fit { height:72vh !important; min-height:460px; }
  .sp-side { height:auto !important; }
  .sp-side .sp-dl .list { max-height:320px; }
  .sp-now-card .top { flex-direction:column; align-items:flex-start; gap:2px; }
  .sp-now-card .big { white-space:normal; }
  [class*="st-key-panel"] { max-height:none !important; }
  .sp-pv-week { overflow-x:auto; }
  .sp-heat { grid-template-columns:96px repeat(16, 34px) !important; }
  .sp-wk { --h:520px !important; }
  .sp-cc { min-height:0; }
  .sp-demo { font-size:12px; }
  .sp-start .s { display:none; } .sp-start .s.next { display:flex; }
  .sp-blk .pre { display:none; }
}
/* Change preview: the week as it would be after confirming */
.sp-pv-week { display:grid; gap:6px; margin-top:4px; }
.sp-pv-day { min-width:0; display:flex; flex-direction:column; gap:5px; }
.sp-pv-day .hd { text-align:center; font-weight:700; font-size:13px; color:var(--ink); }
.sp-pv-day .hd span { display:block; font-weight:500; font-size:11.5px; color:var(--muted); }
.sp-pv { font-size:11.5px; line-height:1.3; border-radius:8px; padding:4px 6px; overflow:hidden; color:var(--ink);
  border:1px solid var(--line); overflow-wrap:anywhere; }
.sp-pv b { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.sp-pv b { font-weight:700; }
.sp-pv .sp-q { margin:2px 0 0; }
.sp-pv .n { display:block; color:var(--muted); font-size:10.5px; }
.sp-pv.deadline { border-radius:4px 8px 8px 4px; border-left:3px solid var(--line); background:var(--grid); }
.sp-pv.deadline.new { background:var(--marker); color:var(--marker-ink); border-color:var(--marker-ink); box-shadow:0 0 0 3px color-mix(in srgb, var(--marker) 45%, transparent); }
.sp-pv.deadline.new .n { color:var(--marker-ink); }
.sp-pv.study.new { border:2px solid var(--blue); background:color-mix(in srgb, var(--blue) 9%, transparent); }
.sp-pv.gone { border:1px dashed var(--muted); background:transparent; color:var(--muted); box-shadow:none; }
.sp-pv.gone b { text-decoration:line-through; }
.sp-pv.est { border-style:dashed; }
.sp-chg { display:flex; gap:10px; align-items:flex-start; font-size:13.5px; padding:3px 0; color:var(--ink); }
.sp-chg i { flex:none; width:8px; height:8px; border-radius:50%; margin-top:6px; }
/* One deadline in detail */
.sp-tl { display:flex; gap:10px; font-size:13px; padding:3px 0; color:var(--ink); }
.sp-tl i { flex:none; width:10px; height:10px; border-radius:50%; margin-top:4px; box-sizing:border-box; }
.sp-quote { margin:0; padding:9px 12px; background:var(--grid); border-radius:12px; font-size:13px; line-height:1.5; color:var(--ink); }
.sp-bar { height:8px; background:var(--grid); border-radius:999px; overflow:hidden; }
.sp-bar div { height:100%; background:var(--ink); border-radius:999px; }
.sp-sub { font-size:12.5px; font-weight:600; color:var(--muted); margin:12px 0 5px; }
/* Semester heatmap */
.sp-heat { display:grid; gap:4px; font-size:11.5px; overflow-x:auto; }
.sp-heat .wk { text-align:center; color:var(--muted); padding-bottom:3px; white-space:nowrap; }
.sp-heat .wk small { display:block; font-size:10.5px; }
.sp-heat .wk.now b { background:var(--ink); color:var(--page); border-radius:999px; padding:1px 7px; }
.sp-heat .crs { display:flex; align-items:center; gap:8px; font-size:13px; font-weight:600; white-space:nowrap; color:var(--ink); }
.sp-heat .crs i { width:10px; height:10px; border-radius:3px; flex:none; }
.sp-heat .cell { height:40px; border-radius:8px; background:var(--grid); display:grid; place-items:center; font-weight:700; font-size:12px; }
.sp-heat .cell.now { box-shadow:inset 0 0 0 2px var(--ink); }
.sp-heat .cell .dot { width:6px; height:6px; border-radius:50%; background:var(--muted); opacity:.7; }
.sp-heat .tot { border-top:1px solid var(--line); padding-top:6px; }
.sp-heat .tot div { height:28px; border-radius:999px; display:grid; place-items:center; font-weight:700; font-size:12px; color:var(--ink); }
.sp-heat .tot .zero { color:var(--muted); opacity:.6; }
.sp-heat .tot .hot { background:var(--marker); color:var(--marker-ink); }
.sp-picks { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:12px; }
.sp-pick { border-radius:18px; padding:12px 16px; background:var(--card); border:1px solid var(--line); color:var(--ink); min-width:0; }
.sp-pick.heaviest { background:var(--marker); border-color:var(--marker); color:var(--marker-ink); }
.sp-pick .l { font-size:12.5px; font-weight:600; opacity:.75; }
.sp-pick .t { font-family:var(--display); font-size:21px; font-weight:700; letter-spacing:-.02em; }
.sp-pick .x { font-size:12.5px; opacity:.85; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sp-course { border-radius:14px; padding:14px; border:1px solid var(--line); background:var(--card); color:var(--ink); }
.sp-course .code { font-weight:800; font-size:15px; }
.sp-course .tt { font-size:13px; color:var(--muted); }

/* ===== Dashboard restyle (concept) ===== */
.sp-ic { flex:none; vertical-align:middle; }
.sp-wtitle { font-family:var(--display); font-size:24px; font-weight:800; letter-spacing:-.02em; color:var(--ink); white-space:nowrap; }
.sp-wtitle span { color:var(--muted); font-weight:600; font-size:19px; }
/* banners: a keyed container holds the text and its buttons */
.st-key-bn_change, .st-key-bn_over { border-radius:14px; padding:8px 12px 8px 14px; margin-bottom:2px; }
.st-key-bn_change { background:var(--blue-soft); border:1px solid color-mix(in srgb, var(--blue) 45%, transparent); }
.st-key-bn_over { background:var(--warn-bg); border:1px solid color-mix(in srgb, var(--warn-ink) 35%, transparent); }
.st-key-bn_change .stButton button, .st-key-bn_over .stButton button { min-height:34px; padding:2px 14px; }
.sp-bn { display:flex; align-items:center; gap:10px; font-size:14.5px; color:var(--ink); line-height:1.35; }
.sp-bn.warn { color:var(--warn-ink); }
.sp-bn b { font-weight:800; }
.sp-bn .ic { width:30px; height:30px; border-radius:50%; display:grid; place-items:center; flex:none; background:var(--card); color:var(--blue); }
.sp-bn.warn .ic { color:#F59E0B; }
/* the week in four parts */
.sp-wbar { display:flex; align-items:stretch; background:var(--card); border:1px solid var(--line); border-radius:16px;
  box-shadow:0 1px 3px var(--shadow); margin:4px 0 6px; flex-wrap:wrap; }
.sp-wbar .seg { display:flex; align-items:center; gap:10px; padding:12px 18px; font-size:14.5px; color:var(--ink); flex:1 1 auto; }
.sp-wbar .seg + .seg { border-left:1px solid var(--line); }
.sp-wbar .seg b { font-weight:800; }
.sp-wbar .seg.nx { flex:2 1 auto; }
/* calendar: today's header is a yellow box, deadline chips carry a flag */
.sp-cal .hd.today { background:var(--marker); color:var(--marker-ink); border-radius:10px; margin:0 3px 4px; border-bottom:none; }
.sp-cal .hd.today span { background:none; transform:none; padding:0; color:var(--marker-ink); }
.sp-chip:not(.more) { border-left:none; padding-left:6px; background:color-mix(in srgb, #E5484D 10%, var(--card)); color:var(--ink);
  border:1px solid color-mix(in srgb, #E5484D 30%, transparent); }
.sp-chip:not(.more):before { content:""; display:inline-block; width:9px; height:10px; margin-right:5px; vertical-align:-1px;
  background:#E5484D; clip-path:polygon(0 0,100% 0,72% 45%,100% 90%,15% 90%,15% 100%,0 100%); }
.sp-chip.est:before, .sp-chip.maybe:before { background:var(--muted); }
.sp-blk.nowblk { background:var(--marker) !important; border-color:#F59E0B !important; box-shadow:0 4px 14px rgba(245,158,11,.3) !important; }
.sp-blk.nowblk, .sp-blk.nowblk b, .sp-blk.nowblk .tm, .sp-blk.nowblk .sub { color:var(--marker-ink) !important; }
.sp-blk.nowblk b:before { content:"Now · "; }
.sp-blk.nextblk { outline:none; border:2px dashed var(--blue) !important; box-shadow:none !important; }
.sp-blk.nextblk:after { content:"NEXT"; position:absolute; right:5px; bottom:4px; font-size:9.5px; font-weight:800; letter-spacing:.04em;
  background:var(--blue); color:#fff; padding:1px 6px; border-radius:999px; }
.sp-blk .pg { left:7px; right:34px; bottom:6px; height:5px; border-radius:999px; background:rgba(11,45,91,.15); }
.sp-blk .pg i { background:#F59E0B; border-radius:999px; }
.sp-blk .pct { position:absolute; right:7px; bottom:1px; font-size:11px; font-weight:800; }
/* Today: one card per row */
.st-key-panel_today { padding:16px 14px 12px; }
.sp-ag-h { justify-content:flex-start; gap:12px; margin-bottom:6px; }
.sp-ag-h .sp-ic { color:var(--ink); }
.sp-ag-h b { display:block; font-family:var(--display); font-size:22px; }
.sp-ag-h .cnt { margin-left:auto; display:flex; align-items:center; gap:6px; background:none; color:var(--muted); font-size:13px; padding:0; }
.sp-ag { display:block; border:1px solid var(--line); border-left:4px solid var(--c); border-radius:12px; background:var(--card);
  padding:8px 12px; min-height:52px; }
.sp-ag .t { display:flex; gap:8px; align-items:center; font-size:14px; }
.sp-ag .t .r { margin-left:auto; display:flex; gap:6px; align-items:center; flex:none; }
.sp-ag .w { font-size:12.5px; color:var(--blk-sub); margin-top:1px; }
.sp-ag .s { font-size:12.5px; }
.sp-ag.class { background:color-mix(in srgb, var(--c) 9%, var(--card)); }
.sp-ag.now { background:color-mix(in srgb, #F59E0B 22%, var(--card)); border-color:#F59E0B; border-left-color:#F59E0B; box-shadow:none; }
.sp-ag.next { border:1.5px dashed var(--blue); border-left:4px solid var(--c); }
.sp-ag .pill { font-size:11px; font-weight:800; padding:2px 9px; border-radius:999px; }
.sp-ag .pill.now { background:#F59E0B; color:#fff; }
.sp-ag .pill.next { background:var(--blue-soft); color:var(--blue-ink); }
.sp-ag .pill.done { background:var(--good-bg); color:var(--good-ink); }
.sp-ag .cd { font-size:12px; font-weight:600; color:var(--muted); white-space:nowrap; }
.sp-ag .pgw { display:flex; align-items:center; gap:8px; margin-top:6px; }
.sp-ag .pgw .pg { flex:1; margin:0; height:6px; background:rgba(11,45,91,.12); }
.sp-ag .pgw .pg i { background:#F59E0B; }
.sp-ag .pgw span { font-size:12px; font-weight:800; color:var(--ink); }
/* Streamlit's check boxes in the Today panel: same look as the class ones, in both themes */
.st-key-panel_today [data-baseweb="checkbox"] > span:first-child, .st-key-panel_today [data-testid="stCheckbox"] label > span:first-child {
  background-color:var(--card) !important; border:2px solid var(--line) !important; border-radius:6px !important; width:20px; height:20px; }
.st-key-panel_today [data-baseweb="checkbox"]:has(input:checked) > span:first-child,
.st-key-panel_today [data-testid="stCheckbox"] label:has(input:checked) > span:first-child {
  background-color:var(--good-ink) !important; border-color:var(--good-ink) !important; }
.sp-fchk { width:20px; height:20px; border-radius:6px; border:2px solid var(--line); margin:0 auto; display:grid; place-items:center;
  font-size:13px; font-weight:800; color:#fff; }
.sp-fchk.on { background:var(--good-ink); border-color:var(--good-ink); }
.st-key-panel_today [data-testid="stHorizontalBlock"] { flex-wrap:nowrap !important; }
.st-key-panel_today [data-testid="stColumn"]:first-child { flex:0 0 26px !important; min-width:26px !important; width:26px !important; }
.st-key-panel_today [data-testid="stColumn"]:last-child:not(:nth-child(2)) { flex:0 0 78px !important; min-width:78px !important; }
.st-key-panel_today .stButton button { min-height:32px; padding:2px 10px; font-size:13px; }
/* the Study-now strip is not a checklist row: its text column takes the free width, Start keeps its own */
.st-key-panel_today .st-key-study_now [data-testid="stColumn"]:first-child { flex:1 1 auto !important; width:auto !important; min-width:0 !important; }
.st-key-panel_today .st-key-study_now [data-testid="stColumn"]:last-child { flex:0 0 96px !important; min-width:96px !important; width:96px !important; }
/* deadlines + this week, side by side */
.sp-pair { display:flex; flex-direction:column; gap:12px; }
.sp-mini { background:var(--card); border:1px solid var(--line); border-radius:16px; padding:14px; color:var(--ink); min-width:0; }
.sp-mini h4 { display:flex; align-items:center; gap:8px; margin:0 0 10px; font-size:15.5px; font-weight:800; color:var(--ink); }
.sp-mini .dl { display:flex; align-items:center; gap:8px; border-left:4px solid; border-radius:4px; padding:4px 0 4px 10px; margin-bottom:8px; }
.sp-mini .dl div { flex:1; min-width:0; }
.sp-mini .dl b { display:block; font-size:13.5px; line-height:1.3; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sp-mini .dl .wh { display:block; font-size:12px; color:var(--muted); }
.sp-mini .dl span { font-size:12px; color:var(--muted); }
.sp-mini .dl em { font-style:normal; flex:none; font-size:12px; font-weight:700; padding:2px 9px; border-radius:999px;
  background:var(--slate-bg); color:var(--slate-ink); }
.sp-mini .dl em.urgent { background:var(--urgent-bg); color:var(--urgent-ink); }
.sp-mini .dl.none { border:none; color:var(--muted); font-size:13px; }
.sp-mini .dn { flex:none; }
.sp-mini .dnw { display:flex; align-items:center; gap:16px; }
.sp-mini .dnw .lgs { flex:1; min-width:0; }
.sp-mini .lg { display:grid; grid-template-columns:12px 1fr auto auto; gap:6px; align-items:center; font-size:12.5px; margin-bottom:4px; }
.sp-mini .lg i { width:10px; height:10px; border-radius:50%; }
.sp-mini .lg small { color:var(--muted); }
/* sidebar profile chip */
.sp-me { display:flex; gap:10px; align-items:center; padding:10px; border-radius:14px; background:rgba(255,255,255,.06); }
.sp-me .av { position:relative; width:38px; height:38px; border-radius:50%; background:#2563EB; display:grid; place-items:center;
  font-weight:800; color:#fff !important; flex:none; }
.sp-me .av i { position:absolute; right:0; bottom:0; width:10px; height:10px; border-radius:50%; background:#22C55E; border:2px solid var(--side); }
.sp-me b { display:block; font-size:14px; }
.sp-me span { font-size:12px; opacity:.75; }
.st-key-study_now { background:linear-gradient(135deg, var(--blue-soft), var(--card)); border:1px solid color-mix(in srgb, var(--blue) 35%, transparent);
  border-radius:14px; padding:10px 10px 10px 12px; }
.st-key-study_now .stButton button { min-height:38px; }
.sp-snow .h { font-size:12px; font-weight:700; color:var(--blue-ink); text-transform:uppercase; letter-spacing:.04em; }
.sp-snow .t { font-size:15px; font-weight:800; color:var(--ink); line-height:1.25; margin-top:2px; }
.sp-snow .s { font-size:12.5px; color:var(--muted); margin-top:2px; }
/* week navigation: three buttons together, the title next to them */
.st-key-wnav [data-testid="stHorizontalBlock"] { gap:8px !important; align-items:center; flex-wrap:nowrap !important; }
.st-key-wnav [data-testid="stColumn"]:nth-child(-n+3) { flex:0 0 auto !important; width:auto !important; min-width:0 !important; }
.st-key-wnav [data-testid="stColumn"]:nth-child(4) { flex:1 1 auto !important; min-width:0 !important; padding-left:10px; }
.st-key-wnav [data-testid="stColumn"]:nth-child(5) { flex:0 0 auto !important; width:auto !important; }
.st-key-wnav .stButton button { min-height:40px; height:40px; border-radius:12px; padding:0 16px; }
.st-key-wnav [class*="_prev"] button, .st-key-wnav [class*="_next"] button { width:40px; padding:0; }
.st-key-wnav .sp-wtitle { margin:0; line-height:40px; }
/* sidebar: tighter, so everything fits; the profile stays pinned at the bottom */
section[data-testid="stSidebar"] [role="radiogroup"] label { padding:8px 14px !important; }
section[data-testid="stSidebar"] hr { margin:10px 0 !important; }
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding-bottom:0 !important; }
.st-key-side_me { position:sticky; bottom:0; z-index:5; margin-top:6px; padding:10px 0 12px;
  background:linear-gradient(180deg, rgba(8,26,58,0), #081A3A 22%); }
.st-key-side_me .sp-me { padding-right:56px; }
.st-key-side_me .st-key-sign_out { position:absolute !important; right:10px; top:50%; transform:translateY(-50%); width:38px !important; z-index:6; }
.st-key-side_me .st-key-sign_out button { width:38px; height:38px; min-height:38px; padding:0; border-radius:10px; border:none !important;
  background:transparent !important; box-shadow:none !important; }
.st-key-side_me .st-key-sign_out button:hover { background:rgba(255,255,255,.12) !important; }
.st-key-side_me .st-key-sign_out button * { color:#C9D6EE !important; }
.sp-me { min-width:0; }
.sp-me > div:last-child { min-width:0; }
.sp-me b, .sp-me span { display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sp-me b { color:#FFFFFF !important; } .sp-me span { color:#C9D6EE !important; opacity:1 !important; }
/* sidebar menu: no radio dots, full-width items */
/* the round mark: Streamlit puts it either right inside the label or inside a wrapper next to the text */
section[data-testid="stSidebar"] [role="radiogroup"] label > div:not(:has([data-testid="stMarkdownContainer"])) { display:none !important; }
section[data-testid="stSidebar"] [role="radiogroup"] label > div > div:not(:has([data-testid="stMarkdownContainer"])):not([data-testid="stMarkdownContainer"]) { display:none !important; }
section[data-testid="stSidebar"] [role="radiogroup"] label { width:100%; display:flex; }
section[data-testid="stSidebar"] [role="radiogroup"] { gap:4px; width:100%; }
section[data-testid="stSidebar"] [role="radiogroup"] label p { font-size:16px; }

/* ===== round 3: closer to the mock-up ===== */
section[data-testid="stSidebar"] { background:linear-gradient(180deg,#0D2E5E 0%,#0A2149 60%,#081A3A 100%); }
section[data-testid="stSidebar"] [role="radiogroup"] label { border-radius:14px; padding:11px 16px; font-size:16px; }
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) { background:linear-gradient(90deg,#2F6BFF,#2563EB); }
/* Fit / Compact: outlined pills, the chosen one light blue */
.stApp [data-testid="stButtonGroup"] button { border-radius:12px !important; border:1px solid var(--line) !important; background:var(--card) !important; }
.stApp [data-testid="stButtonGroup"] button[kind*="Active"], .stApp [data-testid="stBaseButton-segmented_controlActive"] {
  background:var(--blue-soft) !important; border-color:var(--blue) !important; }
.stApp [data-testid="stButtonGroup"] button[kind*="Active"] *, .stApp [data-testid="stBaseButton-segmented_controlActive"] * { color:var(--blue-ink) !important; }
/* banners */
.st-key-bn_over { background:color-mix(in srgb, var(--marker) 16%, var(--card)); border:1px solid color-mix(in srgb, #F59E0B 40%, transparent); border-left:1px solid color-mix(in srgb, #F59E0B 40%, transparent); }
.sp-bn.warn .ic { background:none; }
.st-key-bn_over .st-key-fix_over button { border-color:#F59E0B !important; background:color-mix(in srgb, var(--marker) 30%, var(--card)) !important; }
.st-key-bn_over .st-key-fix_over button * { color:var(--warn-ink) !important; }
.st-key-bn_change .st-key-chg_show button { background:#1D4ED8 !important; border-color:#1D4ED8 !important; }
.st-key-bn_change .st-key-chg_ok button, .st-key-bn_over .st-key-over_x button { border:none !important; background:transparent !important; box-shadow:none !important; }
/* summary bar */
.sp-wbar { border-radius:18px; box-shadow:0 2px 10px var(--shadow); }
.sp-wbar .seg { gap:14px; padding:12px 22px; }
.sp-wbar .seg .sp-ic { color:var(--ink); }
.sp-wbar .seg + .seg { border-left:none; position:relative; }
.sp-wbar .seg + .seg:before { content:""; position:absolute; left:0; top:22%; bottom:22%; border-left:1px solid var(--line); }
.sp-wbar .lb { display:block; font-size:12.5px; color:var(--muted); }
.sp-wbar .vl { display:block; font-size:16px; color:var(--ink); }
.sp-wbar .vl b { font-size:19px; font-weight:800; }
.sp-wbar .vl small { font-size:14px; color:var(--muted); }
/* calendar */
.sp-calcard { border-radius:20px; box-shadow:0 2px 10px var(--shadow); }
.sp-blk:not(.free) { box-shadow:0 1px 3px rgba(11,45,91,.10); }
.sp-chip:not(.more) { background:color-mix(in srgb, var(--marker) 55%, #FFFFFF); border:1px solid color-mix(in srgb, #F59E0B 45%, transparent);
  color:var(--marker-ink); font-size:11.5px; }
.sp-chip:not(.more):before { background:#D97706; }
.sp-chip.est:before, .sp-chip.maybe:before { background:#D97706; opacity:.6; }
.sp-legend { align-items:center; gap:22px; margin-top:12px; }
.sp-legend i { width:14px; height:14px; border-radius:4px; }
.sp-legend .dlk, .sp-legend .hint { display:inline-flex; align-items:center; gap:6px; }
.sp-legend .hint { cursor:help; }
/* Today rows: full color, compact; Next row warm */
.sp-ag { padding:6px 12px; min-height:0; border-radius:10px; }
.sp-ag.past, .sp-ag.past .t { opacity:1; }
.sp-ag.class { background:color-mix(in srgb, var(--c) 12%, var(--card)); }
.sp-ag.next { background:color-mix(in srgb, #F59E0B 14%, var(--card)); border:1px solid color-mix(in srgb, #F59E0B 45%, transparent); border-left:4px solid #F59E0B; }
.sp-ag .pill.next { background:var(--blue-soft); color:var(--blue-ink); }
.st-key-panel_today, .sp-mini { border-radius:20px; box-shadow:0 2px 10px var(--shadow); }
.st-key-panel_today [data-testid="stVerticalBlock"] { gap:4px; }
/* deadlines + this week */
.sp-mini h4 { font-family:var(--display); font-size:19px; }
.sp-mini .dl { margin-bottom:6px; padding:2px 0 2px 10px; }
.sp-mini .dn svg { width:140px; height:140px; }
.sp-mini .lg { font-size:14px; margin-bottom:8px; }
.sp-mini .lg b { font-size:14.5px; }
.sp-cal .sp-blk.class b { font-weight:800; }
.sp-cal .sp-blk.class .tm { font-weight:600; }
.sp-cal .sp-blk.study { box-shadow:0 1px 2px rgba(11,45,91,.06) !important; }
.sp-cal .sp-blk.study:not(.nowblk) b:before { content:"✎ "; opacity:.7; font-weight:600; }
.sp-cal .sp-blk:not(.one) b { -webkit-line-clamp:1 !important; }
.sp-cal .sp-blk:not(.one) .sub { -webkit-line-clamp:1 !important; }
.sp-cal .sp-blk.tall .sub { -webkit-line-clamp:2 !important; }
.sp-blk.past, .sp-cal .chips.past { opacity:.92; filter:none; }

/* ===== round 2: calendar text, calmer yellow, every page in the same style ===== */
.sp-blk:not(.one) b { white-space:normal; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; line-height:1.2; }
.sp-blk:not(.one) .sub { white-space:normal; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; font-size:12px; line-height:1.25; }
.sp-blk .tm { font-size:11.5px; }
.sp-blk.exam b.ex, .sp-blk.mid b { -webkit-line-clamp:1; }
/* today's column: a calm blue tint, yellow stays for exams, deadlines-now and the block happening now */
.sp-cal .hd.today { background:#2563EB; color:#fff; }
.sp-cal .hd.today span { color:#fff; opacity:.9; }
/* busy week: a card with an orange edge, not a yellow box */
.st-key-bn_over { background:var(--card); border:1px solid var(--line); border-left:5px solid #F59E0B; }
.sp-bn.warn { color:var(--ink); }
.sp-bn.warn b { color:var(--warn-ink); }
.sp-bn.warn .ic { background:var(--warn-bg); }
/* page headers with an icon tile */
.sp-page { display:flex; align-items:center; gap:14px; margin:2px 0 8px; }
.sp-page .ptile { width:44px; height:44px; border-radius:14px; display:grid; place-items:center; flex:none;
  background:var(--blue-soft); color:var(--blue); }
.sp-page h1 { font-family:var(--display); font-size:26px; letter-spacing:-.02em; }
/* tabs as a segmented pill bar */
.stApp [data-baseweb="tab-list"] { gap:4px; background:var(--grid); padding:4px; border-radius:999px; width:fit-content; max-width:100%; }
.stApp [data-baseweb="tab-list"] button { border-radius:999px; padding:6px 16px; height:auto; font-weight:600; }
.stApp [data-baseweb="tab-list"] button p { font-weight:600; }
.stApp [data-baseweb="tab-list"] button[aria-selected="true"] { background:var(--card); box-shadow:0 1px 4px var(--shadow); }
.stApp [data-baseweb="tab-highlight"], .stApp [data-baseweb="tab-border"] { display:none; }
/* any keyed panel or bordered box looks like the dashboard cards */
.stApp [data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) { border-radius:16px; }
.stApp [data-testid="stExpander"] details { border-radius:14px; }
.st-key-wp_side { background:var(--card); border:1px solid var(--line); border-radius:18px; padding:14px; }
.sp-card { border-radius:18px; box-shadow:0 1px 3px var(--shadow); }
"""



# ---------------------------------------------------------------------------
# Dashboard pieces
# ---------------------------------------------------------------------------

def page_header(title: str, subtitle: str = "", icon_name: str | None = None) -> str:
    tile = f'<span class="ptile">{oicon(icon_name, 22)}</span>' if icon_name else ""
    return _clean(f'<div class="sp-page">{tile}<div><h1>{escape(title)}</h1>'
                  + (f"<p>{escape(subtitle)}</p>" if subtitle else "") + "</div></div>")


def greeting(name: str, hour: int, subtitle: str) -> str:
    """subtitle may contain <b> for the one fact that matters (already escaped by the caller)."""
    part = "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"
    return _clean(f'<div class="sp-hello"><h1>Good {part}, {escape(name)}</h1><p>{subtitle}</p></div>')



# ---------------------------------------------------------------------------
# Outline icons (inline SVG, drawn in the text color)
# ---------------------------------------------------------------------------

_ICON_PATHS = {
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.5 2.5L16 9.5"/>',
    "calendar": '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 9.5h17M8 3v4M16 3v4"/>',
    "bolt": '<path d="M13 3L5 13.5h6L10 21l8-10.5h-6z"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    "warn": '<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17h.01"/>',
    "flag": '<path d="M5 21V4M5 4h11l-2 4 2 4H5"/>',
    "bars": '<path d="M6 20v-6M12 20V8M18 20v-10"/>',
    "home": '<path d="M4 11l8-7 8 7"/><path d="M6 10v10h12V10"/>',
    "week": '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 9.5h17M8 3v4M16 3v4M8 13h2M12 13h2M16 13h1M8 16.5h2M12 16.5h2"/>',
    "book": '<path d="M5 4.5A1.5 1.5 0 0 1 6.5 3H19v15H6.5A1.5 1.5 0 0 0 5 19.5z"/><path d="M5 19.5A1.5 1.5 0 0 0 6.5 21H19"/>',
    "plus": '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
    "tag": '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8" r="1.3"/>',
    "wrench": '<path d="M14.5 6.5a4 4 0 0 0 5 5L12 19a2.1 2.1 0 0 1-3-3l7.5-7.5"/><path d="M14.5 6.5a4 4 0 0 1 5-2.5l-2.5 2.5 .5 2 2 .5 2.5-2.5a4 4 0 0 1-2.5 5"/>',
    "flask": '<path d="M9 3h6M10 3v6L4.5 18.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3"/><path d="M7 15h10"/>',
    "gauge": '<path d="M4 17a8 8 0 1 1 16 0"/><path d="M12 17l4-5"/>',
    "gear": '<circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>',
}


def oicon(name: str, size: int = 18, color: str = "currentColor") -> str:
    return (f'<svg class="sp-ic" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_ICON_PATHS[name]}</svg>')


def countdown(due_iso: str, now: datetime) -> str:
    """'in 2d 7h', 'in 5 h', 'in 40 min', 'now'."""
    due = datetime.fromisoformat(due_iso)
    mins = int((due - now).total_seconds() // 60)
    if mins <= 0:
        return "now" if mins > -60 else "past"
    d, rest = divmod(mins, 24 * 60)
    h, m = divmod(rest, 60)
    if d:
        return f"in {d}d {h}h"
    return f"in {h} h {m} min" if h else f"in {m} min"


def week_bar(w: dict, now: datetime) -> str:
    """The week in four parts: planned study, completion, deadlines, next deadline (label above, value below)."""
    done, planned = w["done"], w["study_hours"]
    comp = (f'<b>{done:.0%} done</b> <small>({done * planned:.1f} / {planned:g} h)</small>'
            if done is not None and w["status"] != "future" else "<b>—</b>")
    nxt = w.get("next")
    if nxt:
        when = countdown(nxt["due"], now).capitalize() if nxt.get("exact") else "Date not set yet"
        nx = f'<b>{escape(when)}</b> <small>({escape(nxt["title"])})</small>'
    else:
        nx = "<b>None</b>"
    seg = lambda ic, label, val, cls="": (f'<div class="seg {cls}">{ic}<div><span class="lb">{label}</span>'
                                          f'<span class="vl">{val}</span></div></div>')
    return _clean('<div class="sp-wbar">'
                  + seg(oicon("clock", 26), "Planned study", f"<b>{planned:g} h</b>")
                  + seg(oicon("check", 26, "#22C55E"), "Completion", comp)
                  + seg(oicon("calendar", 26), "Deadlines left" if w["status"] == "current" else "Deadlines", f'<b>{w["due"]}</b>')
                  + seg(oicon("bolt", 26, "#F59E0B"), "Next deadline", nx, "nx") + "</div>")


def fake_check(done: bool) -> str:
    return _clean(f'<div class="sp-fchk{" on" if done else ""}">{"✓" if done else ""}</div>')


def ring(done: int, total: int) -> str:
    share = done / total if total else 0
    c = 2 * 3.14159 * 8
    return (f'<svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><circle cx="11" cy="11" r="8" fill="none" '
            f'stroke="var(--line)" stroke-width="3"/><circle cx="11" cy="11" r="8" fill="none" stroke="var(--blue)" stroke-width="3" '
            f'stroke-dasharray="{c * share:.1f} {c:.1f}" transform="rotate(-90 11 11)" stroke-linecap="round"/></svg>')


def deadline_cards(items: list[dict], now: datetime, title: str = "Upcoming deadlines") -> str:
    def row(d):
        cd = countdown(d["due"], now) if d["exact"] else d["when"]
        when = datetime.fromisoformat(d["due"]).strftime("%a %b %d") if d["exact"] else "sometime " + d["when"]
        tag = " · estimated" if d.get("estimated") else ""
        return (f'<div class="dl" style="border-left-color:{d["color"]}"><div><b title="{escape(d["title"])}">{escape(d["title"])}</b>'
                f'<span class="wh">{escape(d["code"])} · {escape(when)}{tag}</span></div>'
                f'<em class="{"urgent" if d["urgent"] else ""}">{escape(cd).replace(" ", "&nbsp;")}</em></div>')
    rows = "".join(row(d) for d in items) or '<div class="dl none">Nothing coming up.</div>'
    return f'<div class="sp-mini"><h4>{oicon("flag", 18, "#E5484D")}{escape(title)}</h4>{rows}</div>'


def week_donut(stats: dict, title: str = "This week") -> str:
    parts = [("Classes", stats["class_hours"], "#60A5FA"), ("Study / Project", stats["study_hours"], "#A78BFA"),
             ("Personal", stats["personal_hours"], "#F9A8D4"),
             ("Free time", stats["free_hours"], "var(--donut-free)")]
    parts = [p for p in parts if p[1] > 0 or p[0] == "Free time"]
    total = sum(p[1] for p in parts) or 1
    r, c = 40, 2 * 3.14159 * 40
    off, arcs = 0.0, []
    for _, hrs, col in parts:
        ln = c * hrs / total
        arcs.append(f'<circle r="{r}" cx="55" cy="55" fill="none" style="stroke:{col}" stroke-width="16" '
                    f'stroke-dasharray="{ln:.1f} {c - ln:.1f}" stroke-dashoffset="{-off:.1f}" transform="rotate(-90 55 55)"/>')
        off += ln
    busy = total - next((p[1] for p in parts if p[0] == "Free time"), 0)
    leg = "".join(f'<div class="lg"><i style="background:{col}"></i><span>{n}</span><b>{h:g} h</b><small>({h / total:.0%})</small></div>'
                  for n, h, col in parts)
    return (f'<div class="sp-mini"><h4>{oicon("bars", 18)}{escape(title)}</h4><div class="dnw"><div class="dn">'
            f'<svg width="110" height="110" viewBox="0 0 110 110" role="img" aria-label="Week time split">{"".join(arcs)}'
            f'<text x="55" y="55" text-anchor="middle" font-size="17" font-weight="800" style="fill:var(--ink)">{busy:.1f} h</text>'
            f'<text x="55" y="71" text-anchor="middle" font-size="10" style="fill:var(--muted)">busy</text></svg></div>'
            f'<div class="lgs">{leg}</div></div></div>')


def side_pair(items: list[dict], stats: dict, now: datetime, title: str = "Upcoming deadlines") -> str:
    return _clean(f'<div class="sp-pair">{deadline_cards(items, now, title)}{week_donut(stats)}</div>')


def profile_chip(name: str, where: str) -> str:
    initials = "".join(w[0] for w in name.split()[:2]).upper() or "?"
    return _clean(f'<div class="sp-me"><div class="av">{escape(initials)}<i></i></div><div><b>{escape(name)}</b>'
                  f'<span title="Saved {escape(where)}">{"Saved online" if "online" in where else "Saved on this computer"}</span></div></div>')



def week_line(w: dict) -> str:
    """The week in one readable line instead of four number cards."""
    lead = {"current": "This week", "future": "That week", "past": "That week"}[w["status"]]
    parts = [f'<b>{w["study_hours"]:g} h</b> of study planned']
    if w["done"] is not None and w["status"] != "future":
        parts.append(f'<b>{w["done"]:.0%}</b> done so far')
    parts.append(f'<b>{w["due"]}</b> deadline{"s" if w["due"] != 1 else ""}')
    nxt = ""
    n = w.get("next")
    if n:
        when = ("date not set yet" if not n.get("exact") else "today" if n["days_left"] == 0
                else "tomorrow" if n["days_left"] == 1 else f'in {n["days_left"]} days')
        nxt = (f'<span class="nx"><i style="background:{n["color"]}"></i>Next: <b>{escape(n["code"])} {escape(n["title"])}</b>'
               f' · {escape(n["when"])} ({when})</span>')
    return _clean(f'<div class="sp-line"><span class="lead">{lead}</span>{" · ".join(parts)}{nxt}</div>')


def agenda_head(a: dict, day: date) -> str:
    due = "".join(f'<span class="due" style="border-left-color:{d["color"]}">Due today: {escape(d["code"])} {escape(d["title"])}</span>'
                  for d in a["due"])
    prog = (f'<span class="cnt">{ring(a["study_done"], a["study_total"])}{a["study_done"]}/{a["study_total"]} done</span>'
            if a["study_total"] else "")
    return _clean(f'<div class="sp-ag-h">{oicon("calendar", 26)}<div><b>Today</b>'
                  f'<span>{day:%a}, {day:%b} {day.day:02d}, {day:%Y}</span></div>{prog}</div>{due}')


def _dur(start: str, end: str) -> str:
    m = (_hours(end) - _hours(start)) * 60
    h, mm = divmod(int(round(m)), 60)
    return f"{h} h {mm} min" if h and mm else (f"{h} h" if h else f"{mm} min")


def agenda_row(it: dict) -> str:
    """One card of today's timeline. The check box sits to its left and Start to its right (Streamlit)."""
    col = it["color"] or "var(--personal-line)"
    st_ = it["status"]
    lead = ""                                   # the Now / Next pill on the right says it
    kind = {"study": "Study: ", "exam": ""}.get(it["kind"], "")
    if it["title"].startswith("Study"):
        kind = ""
    badge = {"now": '<span class="pill now">Now</span>', "next": '<span class="pill next">Next</span>',
             "done": '<span class="pill done">Done</span>'}.get(st_, "")
    cd = ""
    if it.get("starts_in") and it["starts_in"] > 0 and (st_ == "next" or it["kind"] == "exam"):
        h, m = divmod(it["starts_in"], 60)
        cd = f'<span class="cd">in {f"{h} h " if h else ""}{m} min</span>' if h < 12 else ""
    title = escape(it["title"]) + (" (Class)" if it["kind"] == "class" else "")
    when = clock.span(it["start"], it["end"]) + (f' ({_dur(it["start"], it["end"])})' if it["kind"] == "study" else "")
    sub = f' · {escape(it["sub"])}' if it["sub"] and it["kind"] in ("class", "personal") else ""
    extra = f'<div class="s">{escape(it["sub"])}</div>' if it["sub"] and it["kind"] in ("study", "exam") else ""
    bar = (f'<div class="pgw"><div class="pg"><i style="width:{it["progress"] * 100:.0f}%"></i></div>'
           f'<span>{it["progress"]:.0%}</span></div>' if st_ == "now" else "")
    return _clean(f'<div class="sp-ag {it["kind"]} {st_}" style="--c:{col}">'
                  f'<div class="body"><div class="t">{lead}{kind}{title}<span class="r">{badge}{cd}</span></div>'
                  f'<div class="w">{when}{sub}</div>{extra}{bar}</div></div>')


def agenda_empty() -> str:
    return _clean('<div class="sp-ag-empty">Nothing else planned today. Enjoy the free time, or start the next study session early.</div>')


def stat_cards(stats: dict) -> str:
    """The week in four numbers, one strip (not four separate cards)."""
    delta = ""
    if stats["study_change"] is not None:
        up = stats["study_change"] >= 0
        delta = f'<small>{"↑" if up else "↓"} {abs(stats["study_change"])}% vs last week</small>'
    comp = stats["completion_last_week"]

    def cell(num, label, dot, extra=""):
        return (f'<div class="cell"><div class="num">{num}{extra}</div>'
                f'<div class="lab"><i style="background:{dot}"></i>{label}</div></div>')

    status = stats.get("week_status", "current")
    free_label = {"current": "Free time left this week", "future": "Free this week", "past": "Free time left (week is over)"}[status]
    due_label = {"current": "Still due this week", "future": "Due this week", "past": "Were due this week"}[status]
    return _clean('<div class="sp-card sp-strip">'
                  + cell(f'{stats["free_hours"]:g}<small>h</small>', free_label, "#22C55E")
                  + cell(f'{stats["study_hours"]:g}<small>h</small>', "Study planned", "var(--blue)", delta)
                  + cell(stats.get("deadlines_this_week", stats["deadlines_next_2_weeks"]), due_label, "var(--marker)")
                  + cell("—" if comp is None else f"{comp:.0%}", "Of last week's plan done", "#8B5CF6")
                  + "</div>")


def _deadline_rows(items: list[dict]) -> str:
    rows = []
    for it in items:
        d = it["days_left"]
        urgent = it.get("urgent", 0 <= d <= 3)
        badge = ("~" if it.get("estimated") else "") + (
            "today" if d == 0 else f"{d} day{'s' if d != 1 else ''}" if d > 0 else f"{-d} day{'s' if d != -1 else ''} ago")
        when = it["when"] + (" (estimated)" if it.get("estimated") else "" if it["exact"] else " (date TBA)")
        title = f'{it["code"]} – {it["title"]}'
        covers = ""
        if it.get("covers"):
            names = ", ".join(t.split(":")[0].split(" - ")[-1] for t in it["covers"])
            label = "Probably covers" if it.get("covers_predicted") else "Covers"
            covers = f'<div class="s one" title="{escape(label + ": " + names)}">{label}: {escape(names)}</div>'
        rows.append(f'<div class="sp-row"><span class="sp-dot" style="background:{it["color"]}"></span>'
                    f'<div><div class="t one" title="{escape(title)}">{escape(title)}</div>'
                    f'<div class="s one">{escape(when)}</div>'
                    f'{covers}</div>'
                    f'<span class="r sp-pill{" hot" if urgent else ""}" style="white-space:nowrap;background:var(--blue-soft);'
                    f'color:var(--blue-ink)">{badge}</span></div>')
    return "".join(rows)


def deadlines_list(items: list[dict], title: str = "Upcoming deadlines") -> str:
    if not items:
        return _clean(f'<div class="sp-card sp-dl"><h3>{escape(title)}</h3><p>Nothing due. Enjoy it.</p></div>')
    return _clean(f'<div class="sp-card sp-dl"><h3>{escape(title)}</h3><div class="list">{_deadline_rows(items)}</div></div>')


def progress_donut(stats: dict, size: int = 140, title: str = "Weekly progress") -> str:
    parts = [("Classes", stats["class_hours"], "#3B82F6"), ("Study", stats["study_hours"], "#22C55E"),
             ("Personal", stats["personal_hours"], "#8B5CF6"),
             ("Free left" if stats.get("week_status") == "current" else "Free", stats["free_hours"], "var(--donut-free)")]
    total = sum(p[1] for p in parts) or 1
    r, c = 52, 2 * 3.14159 * 52
    offset, arcs = 0.0, []
    for _, hours, color in parts:
        length = c * hours / total
        arcs.append(f'<circle r="{r}" cx="70" cy="70" fill="none" style="stroke:{color}" stroke-width="16" '
                    f'stroke-dasharray="{length:.1f} {c - length:.1f}" stroke-dashoffset="{-offset:.1f}" '
                    f'transform="rotate(-90 70 70)"/>')
        offset += length
    comp = stats["completion_this_week"]
    center = "—" if comp is None else f"{comp:.0%}"
    legend = "".join(f'<div class="sp-row" style="padding:4px 0;border:none"><span class="sp-dot" '
                     f'style="background:{col};border-radius:3px"></span><span>{name}</span>'
                     f'<span class="r"><b>{hrs:g} h</b></span></div>' for name, hrs, col in parts)
    return _clean(f'<div class="sp-card sp-prog"><h3>{escape(title)}</h3><div style="display:flex;gap:16px;align-items:center">'
                  f'<svg width="{size}" height="{size}" viewBox="0 0 140 140" role="img" aria-label="Week time split" style="flex:none">'
                  f'{"".join(arcs)}<text x="70" y="68" text-anchor="middle" font-size="22" font-weight="800" '
                  f'style="fill:var(--ink)">{center}</text><text x="70" y="88" text-anchor="middle" font-size="11" '
                  f'style="fill:var(--muted)">study done</text></svg><div style="flex:1;font-size:14px">{legend}</div></div></div>')


def side_panel(items: list[dict], stats: dict, size: str = "fit", reserved_px: int = 320,
               title: str = "Upcoming deadlines", days: list[date] | None = None) -> str:
    """Dashboard right column: deadlines (scrolling inside) above the progress of the week shown,
    as tall as the window."""
    height = f"max(420px, calc(100vh - {reserved_px}px))" if size == "fit" else "auto"
    prog = "This week" if stats.get("week_status") == "current" else (
        f"Week of {days[0]:%b %d}" if days else "Weekly progress")
    return _clean(f'<div class="sp-side" style="height:{height}">{deadlines_list(items, title)}'
                  f'{progress_donut(stats, 104, prog)}</div>')


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------

CALENDAR_SIZES = {"fit": "Fit to screen", "compact": "Compact"}


def _hours(t: str) -> float:
    h, m = map(int, t.split(":"))
    return h + m / 60


def day_range(blocks: dict, default: tuple[int, int] = (8, 20)) -> tuple[int, int]:
    """First and last hour to draw: just around what is on the calendar this week."""
    times = [(_hours(b["start"]), _hours(b["end"])) for day in blocks.values() for b in day if b["kind"] != "free"]
    if not times:
        return default
    first = int(min(t[0] for t in times))
    last = int(-(-max(t[1] for t in times) // 1))          # round up
    first, last = max(0, min(first, default[0])), min(24, max(last, first + 8))
    return first, last


def _block_card(b: dict, exams: list, col: str, pos: str, flip: bool) -> str:
    """Details shown when a calendar block is clicked (it follows the block in the HTML)."""
    kind = {"class": "Class", "study": "Study session", "personal": b.get("subtitle") or "Personal",
            "exam": "Exam"}.get(b["kind"], "")
    if exams:
        kind = ("Probably: " if all(x["estimated"] for x in exams) else "") + " + ".join(x["title"] for x in exams)
        kind += " · in class" if b["kind"] == "class" else ""
    if b["kind"] == "study":
        kind = ("Project work" if b["title"].startswith("Project") else "Study session") + (" · done ✓" if b.get("done") else "")
    rows = [f'<b>{escape(b["title"])}</b>', f'<span>{escape(kind)}</span>', f'<span>{clock.span(b["start"], b["end"])}</span>']
    if b["kind"] == "study" and b.get("subtitle"):
        rows.insert(2, f'<span>For: {escape(b["subtitle"])}</span>')
    if b.get("estimated"):
        rows.append('<span class="mut">Short until the quiz is announced</span>')
    top = pos.split(";")[0]
    return (f'<div class="sp-pop{" flip" if flip else ""}" style="{top};border-left-color:{col}">'
            f'{"".join(rows)}</div>')


def calendar(days: list[date], blocks: dict, deadlines: dict, colors: dict, today: date,
             size: str = "fit", reserved_px: int = 420, now: datetime | None = None,
             fresh: set[str] | frozenset = frozenset(), hour_range: tuple[int, int] | None = None) -> str:
    """Week calendar. size: fit (the day fills the window height that is left) or compact.
    reserved_px = window height NOT available to the calendar card (space above it plus a bottom margin).
    now: the current time; draws a "now" line on today and fades what has already happened."""
    start, end = hour_range or day_range(blocks)
    hours = end - start
    # fit: the whole CARD is as tall as the window space left; chips, hours and legend share it
    card_style = "" if size == "compact" else f"min-height:max(420px, calc(100vh - {reserved_px}px))"
    cal_vars = f"--cal-h:{hours * 44}px;" if size == "compact" else ""
    pct = lambda t: (_hours(t) - start) / hours * 100

    heads = ['<div></div>'] + [
        f'<div class="hd{" today" if d == today else ""}">{d:%a}<span>{d:%b %d}</span></div>' for d in days]
    chips = ['<div></div>']
    for d in days:
        cs = []
        day_dl = sorted([x for x in deadlines[d.isoformat()]
                         if x["exact"] or not x.get("first") or d == max(date.fromisoformat(x["first"]), days[0])],
                        key=lambda x: (not x["exact"], bool(x.get("estimated"))))
        shown, hidden = day_dl[:2] if len(day_dl) > 3 else day_dl, day_dl[2:] if len(day_dl) > 3 else []
        for dl in shown:
            span = ""
            if not dl["exact"] and dl.get("first"):
                first, last = date.fromisoformat(dl["first"]), date.fromisoformat(dl["last"])
                if d != max(first, days[0]):
                    continue                                    # already shown on its first day this week
                span = f" · {first:%a}–{last:%a}" if first != last else ""
            label = escape(f'{dl["title"]} · {dl["code"].split()[-1]}{span}') + ('<span class="sp-q">?</span>' if dl.get("estimated") else "") + (
                '<span class="sp-q warn">!</span>' if dl.get("unsure") else "")
            cls = " est" if dl.get("estimated") else ("" if dl["exact"] else " maybe")
            cls += " sp-fresh" if dl.get("id") in fresh else ""
            tip = dl["code"] + " " + dl["title"] + (" (estimated from the syllabus, not announced yet)" if dl.get("estimated") else "") + (
                " (double-check: Syllentra was unsure how it read this announcement)" if dl.get("unsure") else "")
            cs.append(f'<div class="sp-chip{cls}" title="{escape(tip)}">{label}</div>')
        if hidden:
            tip = "; ".join(f'{x["code"]} {x["title"]}' for x in hidden)
            cs.append(f'<div class="sp-chip more" title="{escape(tip)}">+{len(hidden)} more</div>')
        chips.append(f'<div class="chips{" past" if now is not None and d < today else ""}{" today" if d == today else ""}">{"".join(cs)}</div>')

    step = 1 if hours <= 10 else 2
    axis = "".join(f'<div style="top:{(h - start) / hours * 100:.3f}%">{clock.hour(h)}</div>'
                   for h in range(start + 1, end, step))
    cols = [f'<div class="axis">{axis}</div>']
    for d in days:
        items = []
        now_h = (now.hour + now.minute / 60) if now and d == today else None
        next_study = None
        if d == today and now_h is not None:
            next_study = next((b for b in sorted(blocks[d.isoformat()], key=lambda b: b["start"])
                               if b["kind"] == "study" and not b.get("done") and _hours(b["start"]) > now_h), None)
        for b in sorted(blocks[d.isoformat()], key=lambda b: (b["kind"] != "free", b["start"])):
            if _hours(b["end"]) <= start or _hours(b["start"]) >= end:
                continue
            past = now is not None and (d < today or (now_h is not None and _hours(b["end"]) <= now_h))
            if past and b["kind"] == "free":
                continue                                    # free time that is already gone
            top = max(pct(b["start"]), 0)
            h = min(pct(b["end"]), 100) - top
            pos = f"top:{top:.3f}%;height:max({h:.3f}%,14px);"
            if b["kind"] == "free":
                items.append(f'<div class="sp-blk free" style="{pos}"></div>')
                continue
            exams = b.get("exams") or []
            col = colors.get(b["course"], "#64748B")
            if b["kind"] == "personal":
                style, cls = "", "personal"
            elif exams:
                style = f"border-left-color:{col};"
                cls = "exam" + (" est" if all(x["estimated"] for x in exams) else "") + (
                    " sp-fresh" if any(x["id"] in fresh for x in exams) else "")
            else:
                # classes: filled with the course color; study: a white card with the course color on its edge
                # classes: solid course color, like a fixed appointment
                # study: a light card with a thick colored left edge, like time you plan yourself
                style = (f"background:linear-gradient(90deg,{tint(col, '22')},{tint(col, '0C')}),var(--card);"
                         f"border:1px solid {tint(col, '66')};border-left:6px solid {col};"
                         if b["kind"] == "study" else f"background:{tint(col, '5A')};border:1px solid {tint(col, 'CC')};")
                cls = ("study" + (" done" if b.get("done") else "") + (" est" if b.get("estimated") else "")
                       if b["kind"] == "study" else "class")
            dur = _hours(b["end"]) - _hours(b["start"])
            short = dur < 1.0 or (dur <= 1.3 and bool(exams))
            m = re.match(r"([A-Z]{2,6}) (\S+)(.*)$", b["title"])     # "CMPSC 460 · PL": the prefix hides on phones
            ttl = f'<span class="pre">{m.group(1)} </span>{escape(m.group(2) + m.group(3))}' if m else escape(b["title"])
            if exams:
                what = " + ".join(x["title"] for x in exams) + (" (estimated)" if cls.startswith("exam est") else "")
                where = "in class" if b["kind"] == "class" else "exam time"
                tip = f'{what} · {b["title"]} · {where} · {clock.span(b["start"], b["end"])}'
                flag = escape(" + ".join(x["title"] for x in exams)) + ('<span class="sp-q">?</span>' if "est" in cls else "")
                body = (f'<b class="ex">{flag}</b> <span class="tm">{clock.t(b["start"])}</span>' if dur < 1.0 else
                        f'<b class="ex">{flag}</b><span class="tm">{ttl} · {clock.t(b["start"])}</span>' if short else
                        f'<b class="ex">{flag}</b><span class="sub">{ttl} · {where}</span>'
                        f'<span class="tm">{clock.span_short(b["start"], b["end"])}</span>')
            else:
                tip = f'{b["title"]} · {b["subtitle"]} · {clock.span(b["start"], b["end"])}' + (
                    " · short until the quiz is announced" if b.get("estimated") else "")
                body = (f'<b>{ttl}</b> <span class="tm">{clock.t(b["start"])}</span>' if short else
                        f'<b>{ttl}</b><span class="tm">{clock.span_short(b["start"], b["end"])}</span>' if dur <= 1.3 else
                        f'<b>{ttl}</b><span class="tm">{clock.span_short(b["start"], b["end"])}</span><span class="sub">{escape(b["subtitle"])}</span>')
            mark = ""
            if d == today and now_h is not None and b["kind"] != "free":
                if _hours(b["start"]) <= now_h < _hours(b["end"]):
                    mark = " nowblk"
                    prog = (now_h - _hours(b["start"])) / max(_hours(b["end"]) - _hours(b["start"]), 0.01)
                    body += f'<div class="pg"><i style="width:{prog * 100:.0f}%"></i></div><span class="pct">{prog:.0%}</span>'
                elif b["kind"] == "study" and not b.get("done") and b is next_study:
                    mark = " nextblk"
            items.append(f'<div class="sp-blk {cls}{mark}{" one" if short else " mid" if dur <= 1.3 else " tall" if dur >= 1.9 else ""}{" past" if past else ""}" style="{pos}{style}" '
                         f'tabindex="0" title="{escape(tip)}">{body}</div>')
            items.append(_block_card(b, exams, col, pos, days.index(d) >= len(days) - 2))
        if now_h is not None and start <= now_h <= end:
            items.append(f'<div class="sp-now" style="top:{(now_h - start) / hours * 100:.3f}%" '
                         f'title="Now"><span>{clock.t(now)}</span></div>')
        cols.append(f'<div class="col{" today" if d == today else ""}">{"".join(items)}</div>')

    more = ("Personal: work, practice and other commitments. Dashed chip: a deadline sometime in that range. "
            "Striped with ?: an estimated quiz, not announced yet. Blue outline: happening now. Dashed outline: your next study session.")
    legend = ('<div class="sp-legend"><span><i style="background:#22C55E5A;border:1px solid #22C55ECC"></i>Class</span>'
              '<span><i style="background:linear-gradient(90deg,#3B82F622,#3B82F60C),#fff;border:1px solid #3B82F666;'
              'border-left:4px solid #3B82F6"></i>Study / Project</span>'
              '<span><i style="background:var(--exam-bg);border:1px solid var(--exam-line)"></i>Quiz or exam</span>'
              '<span><i style="background:var(--personal-bg);border:1px solid var(--personal-line)"></i>Personal</span>'
              f'<span class="dlk">{oicon("calendar", 15)}Deadline</span>'
              f'<span class="hint" title="{escape(more)}">{oicon("info", 15)}Click a block for details</span></div>')
    has_today = " has-today" if today in days else ""
    return _clean(f'<div class="sp-card sp-calcard {size}" style="{card_style}"><div class="sp-cal{has_today}" style="{cal_vars}--cal-hours:{hours};'
                  f'grid-template-columns:52px repeat({len(days)},minmax(var(--colmin,84px),1fr))">'
                  f'{"".join(heads)}{"".join(chips)}{"".join(cols)}</div>{legend}</div>')


# ---------------------------------------------------------------------------
# Courses and announcements
# ---------------------------------------------------------------------------

def course_cards(cards: list[dict]) -> str:
    items = "".join(f'<div class="sp-course" style="border-top:4px solid {c["color"]}"><div class="code">{escape(c["code"])}</div>'
                    f'<div class="tt">{escape(c["title"])}</div><div class="tt" style="margin-top:8px">{escape(c["meets"])}</div>'
                    f'<div style="margin-top:8px"><span class="sp-pill" style="background:{tint(c["color"], "1F")};'
                    f'color:{c["color"]}">{c["events"]} events</span></div></div>' for c in cards)
    return _clean(f'<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:12px">{items}</div>')


INTENT_LABELS = {"add": "Add new item", "move": "Move (change date)", "cancel": "Cancel", "update": "Update details"}


def change_card(sentence: str, ok: bool, color: str | None, topics: list[str], note: str = "") -> str:
    """One readable line per change: what will happen, and whether it looks right."""
    badge = ('<span class="ok">✓ Looks right</span>' if ok else '<span class="chk">Please check</span>')
    tp = ("<div class='tp'>Covers: " + escape("; ".join(topics)) + "</div>") if topics else ""
    nt = f"<div class='nt'>{escape(note)}</div>" if note else ""
    return _clean(f'<div class="sp-change" style="border-left-color:{color or "var(--blue)"}">'
                  f'<div class="hd">{badge}</div><div class="what">{escape(sentence)}</div>{tp}{nt}</div>')


def change_banner(c: dict) -> str:
    """After a post is confirmed: what changed in the plan."""
    parts = [f'{n} {k}' for k, n in c["counts"].items()]
    if c["sessions_moved"]:
        parts.append(f'{c["sessions_moved"]} study session{"s" if c["sessions_moved"] != 1 else ""} re-planned')
    return _clean(f'<div class="sp-bn"><span class="ic">{oicon("info", 18)}</span><span><b>Your plan changed</b> · '
                  f'{escape(", ".join(parts) or "no changes")}</span></div>')


def overload_note(o: dict) -> str:
    bits = []
    if o["full_days"]:
        days = ", ".join(f'{date.fromisoformat(d):%a %b} {date.fromisoformat(d).day} ({o["hours"][d]:g} h)' for d in o["full_days"])
        bits.append(f"{days} {'is' if len(o['full_days']) == 1 else 'are'} at your daily study limit")
    if o["unplaced_hours"]:
        bits.append(f'{o["unplaced_hours"]:g} h of study didn\'t fit before its deadline ({", ".join(o["unplaced"][:3])})')
    return _clean(f'<div class="sp-bn warn"><span class="ic">{oicon("warn", 18)}</span><span><b>Busy week ahead.</b> '
                  f'{escape("; ".join(bits))}. Starting these earlier spreads the work out.</span></div>')


def interpretation(r: dict, code: str | None, event_title: str | None, color: str | None = None) -> str:
    def pill(text, bg="var(--blue-soft)", fg="var(--blue-ink)"):
        return f'<span class="sp-pill" style="background:{bg};color:{fg}">{escape(text)}</span>'

    conf = r["confidence"]
    level = "High" if conf >= 0.85 else "Medium" if conf >= 0.6 else "Low"
    lc = {"High": ("var(--good-bg)", "var(--good-ink)"), "Medium": ("var(--warn-bg)", "var(--warn-ink)"), "Low": ("var(--urgent-bg)", "var(--urgent-ink)")}[level]
    when = date.fromisoformat(r["date"]).strftime("%A, %b %d, %Y") if r["date"] else "—"
    rows = [("Intent", pill(INTENT_LABELS.get(r["intent"], "?"))),
            ("Course", (pill(code, tint(color, "26"), "var(--ink)") if color else pill(code)) if code
             else pill("Not found", "var(--urgent-bg)", "var(--urgent-ink)")),
            ("Event type", pill((r["event_type"] or "?").replace("_", " ").capitalize(), "var(--warn-bg)", "var(--warn-ink)")),
            ("Refers to", pill(event_title) if event_title else '<span style="color:var(--muted)">New item</span>'),
            ("New date", pill(when, "var(--good-bg)", "var(--good-ink)") if r["date"] else "—")]
    if r["old_date"]:
        rows.insert(4, ("Old date", pill(date.fromisoformat(r["old_date"]).strftime("%a, %b %d"), "var(--slate-bg)", "var(--slate-ink)")))
    if r["time"]:
        end = (r.get("details") or {}).get("end_time")
        rows.append(("Time", pill(f'{r["time"]}–{end}' if end else r["time"], "var(--slate-bg)", "var(--slate-ink)")))
    if r["topics"]:
        rows.append(("Topics", " ".join(pill(t, "var(--purple-bg)", "var(--purple-ink)") for t in r["topics"])))
    det = r.get("details") or {}
    facts = []
    if det.get("questions"):
        facts.append(f'{det["questions"]} questions')
    if det.get("duration_min"):
        facts.append(f'{det["duration_min"]} minutes')
    if det.get("in_person"):
        facts.append("in person")
    if facts:
        rows.append(("Format", escape(", ".join(facts))))
    if det.get("allowed"):
        rows.append(("Allowed", escape(det["allowed"])))
    body = "".join(f'<div class="k">{k}</div><div>{v}</div>' for k, v in rows)
    edge = f' style="border-left:6px solid {color}"' if color else ""
    return _clean(f'<div class="sp-card"{edge}><div style="display:flex;align-items:center;margin-bottom:12px">'
                  f'<h3 style="margin:0">Parsed interpretation</h3><span class="sp-pill" style="margin-left:auto;'
                  f'background:{lc[0]};color:{lc[1]}">{level} confidence · {conf:.2f}</span></div>'
                  f'<div class="sp-kv">{body}</div></div>')


def history_item(h: dict, color: str | None = None) -> str:
    """One entry of the change history (the Undo button is a Streamlit button next to it)."""
    when = h.get("on", "")
    try:
        w = datetime.fromisoformat(when)
        when = f"{w:%b} {w.day}, {clock.t(w)}"
    except ValueError:
        pass
    flag = '<span class="sp-check" title="Syllentra was unsure how it read this. Open the deadline to check it.">Double-check</span>' \
        if h.get("unsure") else ""
    edge = f' style="border-left:4px solid {color};padding-left:10px"' if color else ""
    return _clean(f'<div class="sp-hist"{edge}><div class="when">{escape(when)}</div>'
                  f'<div class="what">{escape(h.get("summary", h["action"]))}{flag}</div>'
                  f'<div class="quote">“{escape(h["text"][:160])}”</div></div>')


def history_list(items: list[dict]) -> str:
    if not items:
        return _clean('<div class="sp-card"><h3>Change history</h3><p style="color:var(--muted)">'
                      'No changes yet. Type an announcement to update your plan.</p></div>')
    rows = []
    for h in items:
        when = h.get("on", "")
        try:
            when = datetime.fromisoformat(when).strftime("%b %d, %I:%M %p")
        except ValueError:
            pass
        rows.append(f'<div class="sp-hist"><div class="when">{escape(when)}</div>'
                    f'<div class="what">{escape(h.get("summary", h["action"]))}</div>'
                    f'<div class="quote">“{escape(h["text"])}”</div></div>')
    return _clean('<div class="sp-card"><h3>Change history</h3>' + "".join(rows) + "</div>")


# ---------------------------------------------------------------------------
# Announcement posts
# ---------------------------------------------------------------------------

def post_header(author: str | None, posted: str | None, course_code: str | None, reason: str | None,
                n_items: int) -> str:
    parts = []
    if author:
        parts.append(f"From <b>{escape(author)}</b>")
    if posted:
        parts.append(f"posted <b>{datetime.fromisoformat(posted):%a %b %d, %I:%M %p}</b>")
    if course_code:
        parts.append(f"course <b>{escape(course_code)}</b>" + (f" ({escape(reason)})" if reason else ""))
    parts.append(f"<b>{n_items}</b> item{'s' if n_items != 1 else ''} found")
    return _clean(f'<div class="sp-card sp-post">{"<span>·</span>".join(f"<span>{p}</span>" for p in parts)}</div>')


def class_change_card(summary: str, evidence: str) -> str:
    return _clean(f'<div class="sp-card"><div style="display:flex;align-items:center;margin-bottom:8px">'
                  f'<h3 style="margin:0">Class change</h3><span class="sp-pill" style="margin-left:auto;'
                  f'background:var(--warn-bg);color:var(--warn-ink)">Schedule</span></div><div class="sp-kv">'
                  f'<div class="k">Change</div><div>{escape(summary)}</div></div>'
                  f'<div class="sp-detail">“{escape(evidence[:220])}”</div></div>')


def evidence_note(lines: list[str]) -> str:
    text = " … ".join(l[:160] for l in lines[:2])
    return _clean(f'<div class="sp-detail">From the post: “{escape(text)}”</div>')


TAG_COLORS = {"COURSE": ("#DBEAFE", "#1D4ED8"), "TYPE": ("#FEF3C7", "#B45309"), "DATE": ("#DCFCE7", "#15803D"),
              "TIME": ("#E0F2FE", "#0369A1"), "TOPIC": ("#F3E8FF", "#7C3AED")}


def tagged_text(words: list[str], tags: list[str], title: str = "How the AI read it") -> str:
    """Highlight each tagged phrase with its tag name."""
    parts, i = [], 0
    while i < len(words):
        tag = tags[i]
        j = i
        while j + 1 < len(words) and tags[j + 1] == tag:
            j += 1
        phrase = escape(" ".join(words[i:j + 1]))
        if tag == "O":
            parts.append(phrase)
        else:
            bg, fg = TAG_COLORS[tag]
            parts.append(f'<span class="w" style="background:{bg};color:{fg}">{phrase}<small>{tag}</small></span>')
        i = j + 1
    legend = " ".join(f'<span class="sp-pill" style="background:{bg};color:{fg};font-size:11px">{t}</span>'
                      for t, (bg, fg) in TAG_COLORS.items())
    return _clean(f'<div class="sp-card"><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;'
                  f'margin-bottom:6px"><h3 style="margin:0">{escape(title)}</h3><span style="margin-left:auto">'
                  f'{legend}</span></div><div class="sp-tagged">{" ".join(parts)}</div></div>')


# ---------------------------------------------------------------------------
# Change preview, deadline details, semester heatmap
# ---------------------------------------------------------------------------

CHANGE_DOTS = {"deadline": "var(--marker)", "study": "var(--blue)", "topics": "#8B5CF6", "estimate": "var(--est-line)",
               "class": "#F59E0B"}


def change_preview(p: dict, colors: dict, title: str = "Your week if you confirm") -> str:
    """The week the change lands in: what goes away (dashed, crossed out) and what is new (highlighted)."""
    cols = []
    for d in p["days"]:
        day = date.fromisoformat(d["date"])
        rows = []
        for it in d["items"]:
            col = colors.get(it.get("course"), "#64748B")
            cls = f'sp-pv {it["kind"]} {it["state"]}' + (" est" if it.get("estimated") else "")
            style = ""
            if it["state"] == "same":
                style = (f"border-left-color:{col}" if it["kind"] == "deadline" else
                         f"background:{tint(col, '1F')};border-color:{tint(col, '66')}")
            note = it.get("note") or (it.get("time") if it["kind"] == "study" else "")
            if it["state"] == "gone" and it.get("note"):
                note = f"moved {it['note']}"
            q = '<span class="sp-q">?</span>' if it.get("estimated") else ""
            rows.append(f'<div class="{cls}" style="{style}" title="{escape(it["label"])}"><b>{escape(it["label"])}</b>{q}'
                        + (f'<span class="n">{escape(note)}</span>' if note else "") + "</div>")
        cols.append(f'<div class="sp-pv-day"><div class="hd">{day:%a}<span>{day:%b} {day.day}</span></div>{"".join(rows)}</div>')
    n = len(p["changes"])
    changes = "".join(f'<div class="sp-chg"><i style="background:{CHANGE_DOTS.get(c["kind"], "var(--muted)")}"></i>'
                      f'<span>{escape(c["text"])}</span></div>' for c in p["changes"]) or \
        '<div class="sp-chg" style="color:var(--muted)">Nothing in your plan changes.</div>'
    week = f' · week {p["week"]}' if p.get("week") else ""
    return _clean(f'<div class="sp-card"><div style="display:flex;align-items:baseline;gap:10px;flex-wrap:wrap">'
                  f'<h3 style="margin:0">{escape(title)}</h3><span style="margin-left:auto;font-size:12.5px;color:var(--muted)">'
                  f'{escape(p["range"])}{week}</span></div>'
                  f'<div class="sp-pv-week" style="grid-template-columns:repeat({len(p["days"])},minmax(0,1fr))">{"".join(cols)}</div>'
                  f'<div style="border-top:1px solid var(--line);margin-top:12px;padding-top:10px">'
                  f'<div style="font-weight:600;font-size:14px;margin-bottom:4px">{n} change{"s" if n != 1 else ""} to your plan</div>'
                  f'{changes}</div></div>')


def event_details(d: dict, color: str) -> str:
    """Where a deadline came from, what changed, what it covers and how sure the reader was."""
    tl = []
    for t in d["timeline"]:
        dot = (f"border:1.5px dashed {color}" if t["kind"] == "estimate" else
               f"background:{color}" if t["kind"] == "change" else "background:var(--muted)")
        tl.append(f'<div class="sp-tl"><i style="{dot}"></i><div><b>{escape(t["label"])}</b>'
                  f'{" · " + escape(t["text"]) if t["text"] else ""}</div></div>')
    covers = ""
    if d["covers"]:
        pills = "".join(f'<span class="sp-pill" style="background:var(--purple-bg);color:var(--purple-ink);font-size:12px;'
                        f'margin:0 4px 4px 0">{escape(t)}</span>' for t in d["covers"][:6])
        covers = (f'<div class="sp-sub">{"Probably covers (from the syllabus)" if d["covers_predicted"] else "Covers"}</div>'
                  f'<div>{pills}</div>')
    quote = f'<div class="sp-sub">From the post</div><blockquote class="sp-quote">“{escape(d["quote"])}”</blockquote>' if d["quote"] else ""
    sure = ""
    if d["confidence"] is not None:
        c = d["confidence"]
        level = "High" if c >= 0.85 else "Medium" if c >= 0.6 else "Low"
        sure = (f'<div style="display:flex;justify-content:space-between;font-size:13px;margin-top:14px">'
                f'<span style="color:var(--muted)">How sure Syllentra was</span><b>{level}, {c:.2f}</b></div>'
                f'<div class="sp-bar"><div style="width:{c * 100:.0f}%"></div></div>')
    elif d["estimated"]:
        sure = ('<div style="font-size:13px;color:var(--muted);margin-top:14px">A guess from the syllabus rule. '
                'Its study time stays short until the professor announces it.</div>')
    facts = " · ".join([d["when"]] + d["facts"] + ([f'{d["weight"]:g}% of the grade'] if d["weight"] else []))
    est = '<span class="sp-q" style="width:16px;height:16px;font-size:11px">?</span>' if d["estimated"] else ""
    if d.get("unsure"):
        sure += ('<div class="sp-chg" style="margin-top:10px"><span class="sp-check" style="margin:0">Double-check</span>'
                 '<span>Syllentra was unsure how it read the post. Compare with the quote above.</span></div>')
    return _clean(f'<div class="sp-card" style="border-top:4px solid {color}"><h3 style="margin:0">{escape(d["title"])}, '
                  f'{escape(d["code"])}{est}</h3><div style="font-size:14px;margin-top:4px">{escape(facts)}</div>'
                  f'<div style="font-size:12.5px;color:var(--muted);margin-top:2px">{escape(d["status"])}</div>'
                  f'<div class="sp-sub">History</div>{"".join(tl) or "<div class=sp-tl>No changes yet.</div>"}'
                  f'{covers}{quote}{sure}</div>')


def semester_heatmap(h: dict) -> str:
    """Weeks x courses grid. Darker = more of the grade (or more deadlines / study hours) that week."""
    metric = h["metric"]
    unit = {"weight": "%", "count": "", "study": " h"}[metric]
    peak = max([c["value"] for row in h["courses"] for c in row["cells"]] + [1])
    n = len(h["weeks"])
    out = ['<div></div>']
    for w in h["weeks"]:
        now = w["number"] == h["current"]
        out.append(f'<div class="wk{" now" if now else ""}"><b>W{w["number"]}</b><small>{"this week" if now else w["label"]}</small></div>')
    for row in h["courses"]:
        out.append(f'<div class="crs"><i style="background:{row["color"]}"></i>{escape(row["code"])}</div>')
        for w, c in zip(h["weeks"], row["cells"]):
            now = " now" if w["number"] == h["current"] else ""
            tip = f'{row["code"]}, week {w["number"]}: ' + (", ".join(c["titles"]) or "nothing due")
            if c["weight"]:
                tip += f' ({c["weight"]:g}% of the grade)'
            if c["value"]:
                share = 12 + 88 * min(c["value"] / peak, 1)
                fg = "#FFFFFF" if share > 55 else "var(--ink)"
                out.append(f'<div class="cell{now}" title="{escape(tip)}" style="background:color-mix(in srgb, var(--blue) '
                           f'{share:.0f}%, var(--card));color:{fg}">{c["value"]:g}{unit}</div>')
            elif c["count"]:
                out.append(f'<div class="cell{now}" title="{escape(tip)}"><span class="dot"></span></div>')
            else:
                out.append(f'<div class="cell{now}" title="{escape(tip)}"></div>')
    out.append('<div class="crs tot" style="font-weight:700">Week total</div>')
    for t in h["totals"]:
        cls = "zero" if not t else "hot" if h["crunch"] and t >= h["crunch"] else ""
        out.append(f'<div class="tot"><div class="{cls}">{f"{t:g}{unit}" if t else "–"}</div></div>')
    dot_legend = ('<span><span class="dot" style="display:inline-block;width:6px;height:6px;border-radius:50%;'
                  'background:var(--muted);margin-right:6px"></span>Deadline with no grade weight</span>') if metric == "weight" else ""
    crunch = (f'<span><i style="width:22px;border-radius:999px;background:var(--marker)"></i>Crunch week ({h["crunch"]}% or more)</span>'
              if h["crunch"] else "")
    legend = ('<div class="sp-legend" style="margin-top:12px"><span>Less <i style="margin:0 2px 0 6px;background:color-mix(in srgb, var(--blue) 15%, var(--card))"></i>'
              '<i style="margin:0 2px;background:color-mix(in srgb, var(--blue) 45%, var(--card))"></i>'
              '<i style="margin:0 2px;background:color-mix(in srgb, var(--blue) 75%, var(--card))"></i>'
              '<i style="margin:0 6px 0 2px;background:var(--blue)"></i>More</span>'
              f'{dot_legend}{crunch}<span><i style="box-shadow:inset 0 0 0 2px var(--ink)"></i>This week</span></div>')
    return _clean(f'<div class="sp-card"><div class="sp-heat" style="grid-template-columns:118px repeat({n},minmax(34px,1fr))">'
                  f'{"".join(out)}</div>{legend}</div>')


def heat_picks(picks: list[dict], extra: list[dict] | None = None) -> str:
    cards = [f'<div class="sp-pick {p["kind"]}"><div class="l">{escape(p["label"])}</div><div class="t">{escape(p["title"])}</div>'
             f'<div class="x" title="{escape(p["text"])}">{escape(p["text"])}</div></div>' for p in picks + (extra or [])]
    return _clean(f'<div class="sp-picks">{"".join(cards)}</div>')


def now_card(n: dict, color: str | None = None) -> str:
    """The next step, in two short lines: what to study (and when), then what it covers."""
    s = n.get("session")
    if not s:
        return _clean(f'<div class="sp-card sp-now-card"><div class="top"><div class="big">Nothing to study right now</div>'
                      f'<div class="eyebrow">{escape(n["headline"])}</div></div><div class="meta">{escape(n["sub"])}</div></div>')
    est = '<span class="sp-q" title="Estimated quiz">?</span>' if s.get("estimated") else ""
    lead = "Use it to study for" if n["state"] == "free" else "Next up: study for"
    what = s["title"].replace("Study for ", "")
    when = "start now" if s["when"] == "now" else s["when"]
    eyebrow = n["headline"] + (f' · {n["sub"]}' if n["sub"] and n["state"] == "free" else "")
    meta = f'{escape(s["length"])} session, {escape(when)} · due <b>{escape(s["due"])}</b>'
    tip = ""
    if n.get("covers"):
        names = ", ".join(n["covers"])
        tip = names
        meta += " · " + ("probably covers " if n.get("covers_predicted") else "covers ") + f"<b>{escape(names)}</b>"
    edge = f' style="border-left-color:{color}"' if color else ""
    return _clean(f'<div class="sp-card sp-now-card"{edge}><div class="top"><div class="big" title="{escape(s["title"])}">{lead} {escape(what)}{est}</div>'
                  f'<div class="eyebrow">{escape(eyebrow)}</div></div>'
                  f'<div class="meta" title="{escape(tip)}">{meta}</div></div>')


def study_now(n: dict, color: str | None = None) -> str:
    """Top of the Today panel: free right now, and the session that fits (Start is the Streamlit button beside it)."""
    s = n["session"]
    what = s["title"].replace("Study for ", "")
    est = '<span class="sp-q" title="Estimated quiz">?</span>' if s.get("estimated") else ""
    cov = (" · " + ("probably covers " if n.get("covers_predicted") else "covers ") + ", ".join(n["covers"][:2])) if n.get("covers") else ""
    return _clean(f'<div class="sp-snow" style="--c:{color or "var(--blue)"}"><div class="h">{escape(n["headline"])}</div>'
                  f'<div class="t">Study now: {escape(what)}{est}</div>'
                  f'<div class="s">{escape(s["length"])} · due {escape(s["due"])}{escape(cov)}</div></div>')


def timer_card(t: dict, color: str | None = None) -> str:
    shown = t["elapsed"] - t["goal"] if t["over"] else t["left"]
    mm, ss = divmod(shown, 60)
    clock = f'{"+" if t["over"] else ""}{mm:d}:{ss:02d}'
    note = "Planned time reached. Keep going or finish." if t["over"] else "left"
    return _clean(f'<div class="sp-card sp-timer"><div class="lab"><b>{escape(t["label"])}</b>Studying · {t["minutes"]} min planned</div>'
                  f'<div class="bar"><div style="width:{t["share"] * 100:.1f}%{";background:" + color if color else ""}"></div></div>'
                  f'<div style="text-align:right"><div class="clock{" over" if t["over"] else ""}">{clock}</div>'
                  f'<div class="lab">{note}</div></div></div>')


DEMO_STEPS = ["Read the post", "Check the preview", "Confirm", "See the plan"]


def demo_banner(step: int, now: datetime, part: int = 1, parts: int = 1, what: str = "") -> str:
    steps = "".join(f'<span class="step{" on" if i == step else " done" if i < step else ""}">{i + 1}. {s}</span>'
                    for i, s in enumerate(DEMO_STEPS))
    when = f"{now:%a %b} {now.day}, {clock.t(f'{now:%H:%M}')}"
    return _clean(f'<div class="sp-demo"><span><b>Demo {part}/{parts}</b> · {when} · {escape(what)} · '
                  f'your real data is safe and unchanged</span>{steps}</div>')


def settings_head(icon_name: str, title: str, sub: str, yellow: bool = False) -> str:
    return _clean(f'<div class="sp-set-h"><span class="ic{" y" if yellow else ""}">{icon(icon_name, 18)}</span>'
                  f'<div><b>{escape(title)}</b><span>{escape(sub)}</span></div></div>')


def week_window(rows: list[dict], day_start: str, day_end: str) -> str:
    """Mon-Fri, 6 AM to midnight: the study window (green outline), busy blocks, and the free study time left."""
    lo, hi = 6, 24
    pos = lambda t: (max(min(_hours(t), hi), lo) - lo) / (hi - lo) * 100
    out = []
    for r in rows:
        d = date.fromisoformat(r["day"])
        bars = [f'<i class="w" style="left:{pos(day_start):.2f}%;width:{pos(day_end) - pos(day_start):.2f}%"></i>']
        bars += [f'<i class="f" style="left:{pos(f["start"]):.2f}%;width:{pos(f["end"]) - pos(f["start"]):.2f}%"></i>' for f in r["free"]]
        bars += [f'<i class="b" title="{escape(b["label"])} {b["start"]}–{b["end"]}" style="left:{pos(b["start"]):.2f}%;'
                 f'width:{pos(b["end"]) - pos(b["start"]):.2f}%;background:{b["color"] or "var(--personal-line)"}"></i>' for b in r["busy"]]
        h = r["free_minutes"] / 60
        if r.get("off"):
            bars = [b for b in bars if 'class="w"' not in b]
        out.append(f'<span>{d:%a}</span><div class="bar"{" style=opacity:.55" if r.get("off") else ""}>{"".join(bars)}</div>'
                   f'<b>{"day off" if r.get("off") else f"{h:.1f} h"}</b>')
    ticks = "".join(f'<span style="left:{(h - lo) / (hi - lo) * 100:.2f}%">{clock.hour_short(h)}</span>'
                    for h in (6, 9, 12, 15, 18, 21, 24))
    return _clean(f'<div class="sp-win">{"".join(out)}<span></span><div class="ax">{ticks}</div><span></span></div>'
                  '<div class="sp-legend" style="margin-top:6px"><span><i style="border:1.5px solid #22C55E;background:transparent"></i>Study window</span>'
                  '<span><i style="background:repeating-linear-gradient(45deg,#22C55E99 0 3px,transparent 3px 6px)"></i>Free to study</span>'
                  '<span><i style="background:var(--personal-line)"></i>Classes and commitments</span></div>')


def course_card(c: dict) -> str:
    n = c["next"]
    if n:
        when = "today" if n["days"] == 0 else "tomorrow" if n["days"] == 1 else f"in {n['days']} days"
        nx = (f'<div class="nx{" hot" if n.get("urgent", n["days"] <= 3) else ""}"><b title="{escape(n["title"])}">{escape(n["title"])}'
              f'{"<span class=sp-q>?</span>" if n["estimated"] else ""}</b>{escape(n["when"])} · {when}</div>')
    else:
        nx = '<div class="nx">Nothing left this term</div>'
    total = sum(g["weight"] for g in c["grading"]) or 1
    shades = [1.0, .75, .55, .4, .3, .22, .16, .12]
    bars = "".join(f'<i title="{escape(g["label"])}: {g["weight"]:g}%" style="flex:{g["weight"] / total:.3f};'
                   f'opacity:{shades[min(i, len(shades) - 1)]}"></i>' for i, g in enumerate(sorted(c["grading"], key=lambda g: -g["weight"])))
    k = c["counts"]
    chips = []
    if k["confirmed"]:
        chips.append(f'<span>{k["confirmed"]} set</span>')
    if k["week"] + k["tba"]:
        chips.append(f'<span>{k["week"] + k["tba"]} not dated</span>')
    if k["estimated"]:
        chips.append(f'<span class="est">{k["estimated"]} estimated</span>')
    if k["past"]:
        chips.append(f'<span>{k["past"]} done</span>')
    top = max(c["grading"], key=lambda g: g["weight"]) if c["grading"] else None
    weights = (f'<div class="tt one">Biggest part: {escape(top["label"])} ({top["weight"]:g}%)</div>' if top else "")
    return _clean(f'<div class="sp-cc" style="--c:{c["color"]}"><div><div class="code">{escape(c["code"])}</div>'
                  f'<div class="tt one" title="{escape(c["title"])}">{escape(c["title"])}</div><div class="tt one">{escape(c["meets"])}</div></div>'
                  f'{nx}<div class="sp-gw">{bars}</div>{weights}<div class="cnt">{"".join(chips)}</div></div>')


def course_timeline(rows: list[dict], color: str) -> str:
    out = []
    for r in rows:
        cls = " past" if r["status"] in ("past", "cancelled") else " now" if r["is_today"] else ""
        st = f'<span class="sp-st {r["status"]}">{escape({"confirmed": "Date set", "estimated": "Estimated", "week": "Week known", "tba": "Date TBA", "past": "Done", "cancelled": "Cancelled"}[r["status"]])}</span>'
        extra = f'<small>{r["type"]}' + (f' · {r["weight"]:g}%' if r["weight"] else "") + "</small>"
        flag = '<span class="sp-check">Double-check</span>' if r["unsure"] else ""
        cov = ""
        if r["covers"]:
            cov = (f'<div class="cv">{"Probably covers" if r["predicted"] else "Covers"}: '
                   f'{escape("; ".join(r["covers"][:4]))}{" …" if len(r["covers"]) > 4 else ""}</div>')
        out.append(f'<div class="sp-tlr{cls}"><div class="w">{escape(r["when"])}</div>'
                   f'<div class="t">{escape(r["title"])}{extra}{flag}</div>{st}{cov}</div>')
    return _clean(f'<div style="border-left:4px solid {color};padding-left:14px">{"".join(out) or "<p>No tracked items.</p>"}</div>')


def grade_weights(grading: list[dict], color: str) -> str:
    rows = "".join(f'<div class="sp-row" style="padding:6px 0"><span style="flex:1;min-width:0;font-size:13.5px">{escape(g["label"])}</span>'
                   f'<div style="width:90px;height:8px;border-radius:999px;background:var(--grid);overflow:hidden">'
                   f'<div style="width:{min(g["weight"], 100):.0f}%;height:100%;background:{color}"></div></div>'
                   f'<b style="width:46px;text-align:right;font-size:13.5px">{g["weight"]:g}%</b></div>'
                   for g in sorted(grading, key=lambda g: -g["weight"]))
    return _clean(f'<div>{rows}</div>')


def schedule_grid(week: list[dict], clashes: set[int] | None = None, first: int = 7, last: int = 23) -> str:
    """Mon-Sun: your commitments (solid) over classes from the syllabi (dashed, for reference)."""
    clashes = clashes or set()
    hours = last - first
    pct = lambda t: (min(max(_hours(t), first), last) - first) / hours * 100
    heads = ['<div class="hd"></div>'] + [f'<div class="hd">{date.fromisoformat(d["day"]):%a}</div>' for d in week]
    axis = "".join(f'<div style="top:{(h - first) / hours * 100:.2f}%">{clock.hour_short(h)}</div>'
                   for h in range(first + 1, last, 2))
    cols = [f'<div class="ax">{axis}</div>']
    for d in week:
        items = []
        for c in d["classes"]:
            top, h = pct(c["start"]), pct(c["end"]) - pct(c["start"])
            items.append(f'<div class="b cls" style="top:{top:.2f}%;height:{h:.2f}%" title="{escape(c["label"])} (class)">{escape(c["label"].split()[-1])}</div>')
        for m in d["mine"]:
            top, h = pct(m["start"]), pct(m["end"]) - pct(m["start"])
            items.append(f'<div class="b mine {escape(m["type"])}{" clash" if m["index"] in clashes else ""}" '
                         f'style="top:{top:.2f}%;height:max({h:.2f}%,16px)" title="{escape(m["label"])} {m["start"]}–{m["end"]}">'
                         f'{escape(m["label"])}<small>{clock.span(m["start"], m["end"])}</small></div>')
        cols.append(f'<div class="col">{"".join(items)}</div>')
    legend = ('<div class="sp-legend"><span><i style="border:1px dashed var(--line);background:var(--grid)"></i>Class (from your syllabi)</span>'
              '<span><i style="background:color-mix(in srgb,#F5B544 24%,var(--card));border:1px solid #F5B544"></i>Work</span>'
              '<span><i style="background:color-mix(in srgb,#4CC07A 24%,var(--card));border:1px solid #4CC07A"></i>Sport</span>'
              '<span><i style="background:color-mix(in srgb,#8AA9CC 24%,var(--card));border:1px solid #8AA9CC"></i>Commute</span>'
              '<span><i style="background:var(--personal-bg);border:1px solid var(--personal-line)"></i>Personal</span></div>')
    return _clean(f'<div class="sp-card"><div class="sp-wk" style="--h:calc(100vh - 330px);--hours:{hours}">{"".join(heads)}{"".join(cols)}</div>{legend}</div>')


def getting_started(ob: dict) -> str:
    nxt = next((s for s in ob["steps"] if not s["done"]), None)
    steps = []
    for s in ob["steps"]:
        cls = "done" if s["done"] else "next" if s is nxt else ""
        mark = "✓" if s["done"] else ""
        steps.append(f'<span class="s {cls}" title="{escape(s["hint"])}"><i>{mark}</i>{escape(s["label"])}</span>')
    return _clean(f'<div class="sp-card sp-start"><span class="ttl">Getting started<small>{ob["done"]} of {len(ob["steps"])}</small></span>'
                  f'{"".join(steps)}</div>')


def auth_header(where: str) -> str:
    return _clean(f'<div class="sp-auth">{logo(72)}{wordmark()}<p class="tag">From Syllabus to Study Plan.</p>'
                  f'<p style="font-size:12.5px;margin-top:6px">Profiles are saved {escape(where)}.</p></div>')


# ---------------------------------------------------------------------------
# Brand
# ---------------------------------------------------------------------------

_LOGO_SVG = None


def logo(size: int = 36) -> str:
    """The Syllentra mark (calendar + syllabus page), inline SVG from assets/syllentra-icon.svg."""
    global _LOGO_SVG
    if _LOGO_SVG is None:
        from pathlib import Path
        raw = (Path(__file__).parent / "assets" / "syllentra-icon.svg").read_text(encoding="utf-8")
        _LOGO_SVG = " ".join(line.strip() for line in raw.splitlines() if line.strip())
    return _LOGO_SVG.replace("<svg ", f'<svg width="{size}" height="{size}" ', 1)


def wordmark() -> str:
    return '<span class="sp-wordmark"><span class="a">Syll</span><span class="b">entra</span></span>'


def brand() -> str:
    """Sidebar header: logo, wordmark and tagline."""
    return _clean(f'<div class="sp-brand"><span class="tile">{logo(34)}</span><div>{wordmark()}<div class="sp-tagline">From Syllabus to Study Plan.</div></div></div>')


# ---------------------------------------------------------------------------
# Plan repair
# ---------------------------------------------------------------------------

def repair_banner(n: int, hours: float) -> str:
    return _clean(f'<div class="sp-bn warn"><span class="ic">{oicon("wrench", 18)}</span><span><b>Study plan needs attention.</b> '
                  f'You missed {n} study session{"s" if n != 1 else ""} today ({hours:g} h). '
                  f'Syllentra can move {"them" if n != 1 else "it"} to your free time.</span></div>')


def repair_pin_note(name: str, made: str, moved: int) -> str:
    return _clean(f'<div class="sp-bn"><span class="ic">{oicon("wrench", 18)}</span><span><b>Using your repaired plan</b> · '
                  f'{escape(name)}, made {escape(made)} · {moved} session{"s" if moved != 1 else ""} moved. '
                  f'It stays until a post or a setting changes the plan.</span></div>')


def repair_card(name: str, desc: str, method: str, opt: dict, gone: list[str], added: list[str],
                suggested: bool, chosen: bool) -> str:
    """One recovery option: the numbers, then what leaves the plan and where it goes."""
    def lst(items, cls):
        more = f'<li class="more">and {len(items) - 5} more</li>' if len(items) > 5 else ""
        return "".join(f'<li class="{cls}">{escape(x)}</li>' for x in items[:5]) + more or '<li class="none">nothing</li>'
    tag = '<span class="sug">Suggested</span>' if suggested else ""
    warn = (f'<div class="unp">{opt["unplaced_hours"]:g} h can’t fit before its deadline</div>' if opt["unplaced_hours"]
            else '<div class="ok">Everything fits · no conflicts with classes or commitments</div>' if not opt["problems"]
            else f'<div class="unp">{len(opt["problems"])} rule problem(s)</div>')
    return _clean(f'<div class="sp-rep{" on" if chosen else ""}"><div class="hd"><b>{escape(name)}</b>{tag}</div>'
                  f'<p>{escape(desc)}</p><div class="nums"><div><b>{opt["moved"]}</b><span>moved</span></div>'
                  f'<div><b>{opt["kept"]}</b><span>kept</span></div><div><b>{opt["cost"]:g}</b><span>plan cost</span></div></div>'
                  f'{warn}' + (f'<div class="note">{opt["dropped"]} session{"s" if opt["dropped"] != 1 else ""} no longer needed: '
                               f'you already did that study</div>' if opt.get("dropped") else "") + f'<div class="cols"><div><h5>Original</h5><ul>{lst(gone, "gone")}</ul></div>'
                  f'<div><h5>Proposed</h5><ul>{lst(added, "add")}</ul></div></div>'
                  f'<div class="how">{escape(method)} · {opt["ms"]} ms</div></div>')


REPAIR_CSS = """
.sp-rep { background:var(--card); border:1.5px solid var(--line); border-radius:18px; padding:16px; color:var(--ink); height:100%;
  box-shadow:0 2px 10px var(--shadow); }
.sp-rep.on { border-color:var(--blue); box-shadow:0 0 0 3px var(--blue-soft); }
.sp-rep .hd { display:flex; align-items:center; gap:8px; }
.sp-rep .hd b { font-family:var(--display); font-size:18px; }
.sp-rep .sug { font-size:11px; font-weight:800; background:var(--good-bg); color:var(--good-ink); padding:2px 9px; border-radius:999px; }
.sp-rep p { margin:4px 0 10px; font-size:13.5px; color:var(--muted); }
.sp-rep .nums { display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin-bottom:10px; }
.sp-rep .nums div { background:var(--grid); border-radius:12px; padding:8px; text-align:center; }
.sp-rep .nums b { display:block; font-size:20px; font-weight:800; }
.sp-rep .nums span { font-size:12px; color:var(--muted); }
.sp-rep .ok, .sp-rep .unp { font-size:12.5px; font-weight:600; padding:6px 10px; border-radius:10px; margin-bottom:10px; }
.sp-rep .ok { background:var(--good-bg); color:var(--good-ink); }
.sp-rep .unp { background:var(--urgent-bg); color:var(--urgent-ink); }
.sp-rep .cols { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
.sp-rep h5 { margin:0 0 4px; font-size:12px; text-transform:uppercase; letter-spacing:.05em; color:var(--muted); }
.sp-rep ul { list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:4px; }
.sp-rep li { font-size:12.5px; line-height:1.3; padding:4px 8px; border-radius:8px; }
.sp-rep li.gone { background:var(--urgent-bg); color:var(--urgent-ink); text-decoration:line-through; text-decoration-thickness:1px; }
.sp-rep li.add { background:var(--good-bg); color:var(--good-ink); }
.sp-rep li.more, .sp-rep li.none { color:var(--muted); background:none; }
.sp-rep .note { font-size:12px; color:var(--muted); margin:-4px 0 10px; }
.sp-rep .how { margin-top:10px; font-size:11.5px; color:var(--muted); }
.st-key-bn_repair { background:color-mix(in srgb, var(--marker) 16%, var(--card)); border:1px solid color-mix(in srgb, #F59E0B 40%, transparent);
  border-radius:14px; padding:8px 12px 8px 14px; }
.st-key-bn_pin { background:var(--blue-soft); border:1px solid color-mix(in srgb, var(--blue) 45%, transparent); border-radius:14px; padding:8px 12px 8px 14px; }
.st-key-rp_what, .st-key-wi_box { background:var(--card); border:1px solid var(--line); border-radius:18px; padding:16px; box-shadow:0 2px 10px var(--shadow); }
"""


# ---------------------------------------------------------------------------
# What-if
# ---------------------------------------------------------------------------

def whatif_result(r: dict, names: dict) -> str:
    b, a = r["before"], r["after"]
    def tile(label, bv, av, fmt, worse_if_higher=True):
        delta = (av - bv) if isinstance(av, (int, float)) and isinstance(bv, (int, float)) else 0
        cls = "same" if not delta else ("bad" if (delta > 0) == worse_if_higher else "good")
        arrow = "" if not delta else ("▲" if delta > 0 else "▼")
        return (f'<div class="wt {cls}"><span>{label}</span><div><small>{fmt(bv)}</small><i>→</i>'
                f'<b>{fmt(av)}</b><em>{arrow}</em></div></div>')
    h = lambda x: f"{x:g} h"
    tiles = (tile("Study that fits", b["placed_h"], a["placed_h"], h, worse_if_higher=False)
             + tile("Can’t fit", b["unplaced_h"], a["unplaced_h"], h)
             + tile("Busiest day", b["busiest_h"], a["busiest_h"], h)
             + tile("Night-before sessions", b["nights"], a["nights"], lambda x: f"{x}")
             + tile("Next 2 weeks filled", b["load"] or 0, a["load"] or 0, lambda x: f"{x}%"))
    days = list(a["per_day"])
    top = max([1.0] + list(b["per_day"].values()) + list(a["per_day"].values()))
    bars = "".join(
        f'<div class="dcol"><div class="bars"><i class="b0" style="height:{b["per_day"][d] / top * 100:.0f}%" title="Now: {b["per_day"][d]:g} h"></i>'
        f'<i class="b1" style="height:{a["per_day"][d] / top * 100:.0f}%" title="What-if: {a["per_day"][d]:g} h"></i></div>'
        f'<span>{date.fromisoformat(d):%a}<br>{date.fromisoformat(d):%d}</span></div>' for d in days)
    miss = "".join(f'<li><b>{escape(names.get(u["course"], u["course"]))}</b> {escape(u["title"])} · {u["minutes"] / 60:g} h · '
                   f'due {date.fromisoformat(u["deadline"]):%a %b %d}</li>' for u in a["unplaced"])
    v = r["verdict"]
    return _clean(f'<div class="sp-wi"><div class="verdict {v["level"]}">{escape(v["text"])}</div><div class="tiles">{tiles}</div>'
                  f'<h5>Study hours per day <span class="k0">now</span><span class="k1">what-if</span></h5><div class="days">{bars}</div>'
                  + (f'<h5>Won’t fit before the deadline</h5><ul>{miss}</ul>' if miss else "")
                  + f'<div class="how">Same CSP scheduler both times · backtracking + MRV/LCV + forward checking · '
                    f'{b["ms"] + a["ms"]} ms · nothing was saved</div></div>')


WHATIF_CSS = """
.sp-wi { color:var(--ink); }
.sp-wi .verdict { padding:12px 16px; border-radius:14px; font-weight:700; font-size:15px; margin-bottom:12px; }
.sp-wi .verdict.good { background:var(--good-bg); color:var(--good-ink); }
.sp-wi .verdict.warn { background:var(--warn-bg); color:var(--warn-ink); }
.sp-wi .verdict.bad { background:var(--urgent-bg); color:var(--urgent-ink); }
.sp-wi .tiles { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin-bottom:14px; }
.sp-wi .wt { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:10px 12px; }
.sp-wi .wt span { font-size:12.5px; color:var(--muted); }
.sp-wi .wt div { display:flex; align-items:baseline; gap:6px; margin-top:2px; }
.sp-wi .wt small { font-size:14px; color:var(--muted); }
.sp-wi .wt i { font-style:normal; color:var(--muted); }
.sp-wi .wt b { font-size:20px; font-weight:800; }
.sp-wi .wt em { font-style:normal; font-size:12px; }
.sp-wi .wt.bad em, .sp-wi .wt.bad b { color:var(--urgent-ink); }
.sp-wi .wt.good em, .sp-wi .wt.good b { color:var(--good-ink); }
.sp-wi h5 { margin:6px 0 8px; font-size:14px; display:flex; gap:12px; align-items:center; }
.sp-wi h5 span { font-size:12px; font-weight:600; color:var(--muted); display:inline-flex; align-items:center; gap:5px; }
.sp-wi h5 span:before { content:""; width:10px; height:10px; border-radius:3px; }
.sp-wi .k0:before { background:var(--line); } .sp-wi .k1:before { background:var(--blue); }
.sp-wi .days { display:flex; gap:4px; background:var(--card); border:1px solid var(--line); border-radius:14px; padding:12px 10px 8px; }
.sp-wi .dcol { flex:1; display:flex; flex-direction:column; align-items:center; gap:4px; }
.sp-wi .bars { height:110px; width:100%; display:flex; gap:2px; align-items:flex-end; justify-content:center; }
.sp-wi .bars i { width:40%; max-width:14px; border-radius:4px 4px 0 0; min-height:2px; }
.sp-wi .b0 { background:var(--line); } .sp-wi .b1 { background:var(--blue); }
.sp-wi .dcol span { font-size:11px; color:var(--muted); text-align:center; line-height:1.2; }
.sp-wi ul { margin:0; padding-left:18px; font-size:13.5px; }
.sp-wi .how { margin-top:12px; font-size:12px; color:var(--muted); }
"""


# ---------------------------------------------------------------------------
# Course readiness
# ---------------------------------------------------------------------------

def readiness_head(r: dict) -> str:
    good = not r["low"]
    sub = ("Every course is keeping up with its next deadlines." if good else
           "Needs a look: " + ", ".join(r["low"]) + ". Click a course to see why.")
    return _clean(f'<div class="sp-rdh"><span class="ic {"good" if good else "warn"}">{oicon("gauge", 22)}</span><div>'
                  f'<b>Course readiness · {escape(r["headline"])}</b><span>{escape(sub)}</span></div></div>')


def readiness_card(c: dict, colors: dict, state_: str = "") -> str:
    """One course's readiness card. state_: "sel" (clicked), "dim" (another one is clicked) or ""."""
    col = colors.get(c["course"], "#94A3B8")
    if c["score"] is None:
        return _clean(f'<div class="sp-rd"><div class="rc none {state_}" style="--c:{col}"><b>{escape(c["label"])}</b><div class="pc">—</div>'
                      f'<span class="st">Nothing due in 2 weeks</span></div></div>')
    cls = "good" if c["score"] >= 80 else "warn" if c["score"] >= 60 else "bad"
    n = c["next"]
    hint = "Showing details" if state_ == "sel" else "Click for details"
    return _clean(f'<div class="sp-rd"><div class="rc {cls} {state_}" style="--c:{col}"><b>{escape(c["label"])}</b>'
                  f'<div class="pc">{c["score"]}%</div><div class="bar"><i style="width:{c["score"]}%"></i></div>'
                  f'<span class="st">{escape(c["status"])}</span>'
                  f'<span class="nx">Next: {escape(n["title"])} · {date.fromisoformat(n["due"]):%a %b %d}</span>'
                  f'<span class="ck">{hint} {"▴" if state_ == "sel" else "▾"}</span></div></div>')


def readiness_note() -> str:
    return _clean('<div class="sp-rdn">Readiness is about keeping up with your plan, not a grade prediction. '
                  'Pace 60% · study fits 25% · date known 15%.</div>')


def readiness_panel(c: dict) -> str:
    rows = "".join(readiness_detail(e) for e in c["events"])
    return _clean(f'<div class="sp-rdp" style="--c:var(--blue)"><div class="hd"><b>Why {escape(c["label"])} is at {c["score"]}%</b>'
                  f'<span>{escape(c["status"])} · {len(c["events"])} deadline{"s" if len(c["events"]) != 1 else ""} in the next 2 weeks</span></div>'
                  f'{rows}</div>')


def readiness_detail(e: dict) -> str:
    parts = [("Pace", e["pace"], "60%"), ("Fits", e["fit"], "25%"), ("Date", e["cert"], "15%")]
    bars = "".join(f'<div class="pt"><span>{n} <small>({w})</small></span><div class="bar"><i style="width:{v * 100:.0f}%"></i></div>'
                   f'<b>{v:.0%}</b></div>' for n, v, w in parts)
    why = "".join(f"<li>{escape(w)}</li>" for w in e["why"])
    todo = "".join(f"<li>{escape(t)}</li>" for t in e["todo"]) or "<li>Nothing to do: keep following the plan.</li>"
    return _clean(f'<div class="sp-rdd"><div class="t"><b>{escape(e["title"])}</b> · due {date.fromisoformat(e["due"]):%a %b %d}'
                  f'<span>{e["score"]}%</span></div><div class="pts">{bars}</div><div class="two"><div><h5>Why</h5><ul>{why}</ul></div>'
                  f'<div><h5>What would raise it</h5><ul>{todo}</ul></div></div></div>')


READY_CSS = """
.sp-rdh { display:flex; gap:12px; align-items:center; margin:4px 0 10px; color:var(--ink); }
.sp-rdh .ic { width:42px; height:42px; border-radius:14px; display:grid; place-items:center; flex:none; }
.sp-rdh .ic.good { background:var(--good-bg); color:var(--good-ink); } .sp-rdh .ic.warn { background:var(--warn-bg); color:var(--warn-ink); }
.sp-rdh b { display:block; font-family:var(--display); font-size:19px; }
.sp-rdh span { font-size:13.5px; color:var(--muted); }
.sp-rd { display:block; }
.sp-rd .rc { min-height:178px; transition:opacity .15s, filter .15s, box-shadow .15s, transform .15s; }
.sp-rd .rc.dim { opacity:.45; filter:grayscale(.85); box-shadow:none; }
.sp-rd .rc.sel { box-shadow:0 0 0 3px color-mix(in srgb, var(--c) 55%, transparent), 0 6px 18px var(--shadow); transform:translateY(-2px); }
.sp-rd .ck { margin-top:auto; padding-top:4px; font-size:12px; font-weight:700; color:var(--blue); }
[class*="st-key-rdc_"] { position:relative; }
[class*="st-key-rdc_"]:hover .rc:not(.sel) { opacity:1; filter:none; box-shadow:0 4px 14px var(--shadow); }
[class*="st-key-rdb_"] { position:absolute !important; inset:0; z-index:3; margin:0 !important; }
[class*="st-key-rdb_"] .stButton, [class*="st-key-rdb_"] button { width:100% !important; height:100% !important; }
[class*="st-key-rdb_"] button { opacity:0; cursor:pointer; }
.sp-rdp { background:var(--card); border:1px solid var(--line); border-radius:18px; padding:16px 18px; box-shadow:0 2px 10px var(--shadow);
  color:var(--ink); margin-top:4px; }
.sp-rdp .hd { margin-bottom:10px; } .sp-rdp .hd b { display:block; font-family:var(--display); font-size:19px; }
.sp-rdp .hd span { font-size:13px; color:var(--muted); }
.sp-rdpick { font-size:13.5px; color:var(--muted); text-align:center; padding:14px; border:1.5px dashed var(--line); border-radius:14px; }
.sp-rd .rc { background:var(--card); border:1px solid var(--line); border-top:4px solid var(--c); border-radius:16px; padding:12px 14px;
  color:var(--ink); display:flex; flex-direction:column; gap:4px; box-shadow:0 2px 10px var(--shadow); }
.sp-rd .rc b { font-size:14px; }
.sp-rd .pc { font-size:30px; font-weight:800; font-family:var(--display); line-height:1.1; }
.sp-rd .rc.good .pc { color:var(--good-ink); } .sp-rd .rc.warn .pc { color:var(--warn-ink); } .sp-rd .rc.bad .pc { color:var(--urgent-ink); }
.sp-rd .bar, .sp-rdd .bar { height:7px; border-radius:999px; background:var(--grid); overflow:hidden; }
.sp-rd .bar i, .sp-rdd .bar i { display:block; height:100%; border-radius:999px; background:var(--c, var(--blue)); }
.sp-rd .st { font-size:12.5px; font-weight:700; }
.sp-rd .nx { font-size:12px; color:var(--muted); }
.sp-rd .none .pc { color:var(--muted); }
.sp-rdn { font-size:12px; color:var(--muted); margin:8px 0 6px; }
.sp-rdd { color:var(--ink); padding:4px 0 8px; border-bottom:1px solid var(--line); margin-bottom:8px; }
.sp-rdd:last-child { border-bottom:none; }
.sp-rdd .t { display:flex; gap:6px; align-items:baseline; font-size:14.5px; }
.sp-rdd .t span { margin-left:auto; font-weight:800; font-size:16px; }
.sp-rdd .pts { display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin:8px 0; }
.sp-rdd .pt { display:grid; grid-template-columns:1fr auto; gap:4px; align-items:center; font-size:12.5px; }
.sp-rdd .pt .bar { grid-column:1 / -1; --c:var(--blue); }
.sp-rdd .two { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
.sp-rdd h5 { margin:0 0 4px; font-size:12px; text-transform:uppercase; letter-spacing:.05em; color:var(--muted); }
.sp-rdd ul { margin:0; padding-left:18px; font-size:13px; line-height:1.45; }
"""


# ---------------------------------------------------------------------------
# Adding courses
# ---------------------------------------------------------------------------

def no_courses(compact: bool = False) -> str:
    if compact:
        return _clean(f'<div class="sp-bn"><span class="ic">{oicon("book", 18)}</span><span><b>No courses yet.</b> '
                      'Upload your syllabi and Syllentra builds your classes, deadlines and study plan from them.</span></div>')
    steps = "".join(f'<div class="stp"><i>{n}</i><b>{t}</b><span>{d}</span></div>' for n, t, d in (
        (1, "Upload your syllabi", "PDF, Word or text, one per course; drop them all at once."),
        (2, "Check what was read", "Class times, grading and every quiz, exam and project."),
        (3, "Get your plan", "Study sessions are placed around your classes and commitments.")))
    return _clean(f'<div class="sp-empty"><span class="big">{oicon("book", 30)}</span><h3>Add your courses</h3>'
                  f'<p>Start with your syllabi. Everything else (the calendar, deadlines and study plan) comes from them.</p>'
                  f'<div class="stps">{steps}</div></div>')


def add_course_head(n: int) -> str:
    return _clean(f'<div class="sp-addc"><span class="ic">{oicon("plus", 22)}</span><div><b>Add a course</b>'
                  f'<span>Drop a syllabus (PDF, Word or text) to add its classes, deadlines and study plan. '
                  f'You have {n} course{"s" if n != 1 else ""} now.</span></div></div>')


def syllabus_found(file: str, sm: dict, note: str, duplicate: bool) -> str:
    facts = " · ".join(x for x in (f'{sm["meetings"]} class meeting{"s" if sm["meetings"] != 1 else ""} a week',
                                   f'{sm["events"]} deadlines' + (f' ({sm["kinds"]})' if sm["kinds"] else ""),
                                   f'{sm["grading"]} grading items') if x)
    tag = '<span class="tg dup">Already added</span>' if duplicate else '<span class="tg ok">Ready to add</span>'
    return _clean(f'<div class="sp-found"><div class="h"><b>{escape(sm["code"] or "")}</b> {escape(sm["title"])}{tag}</div>'
                  f'<div class="f">{escape(facts)}</div><div class="n">{escape(file)} · {escape(note)}</div></div>')


INTAKE_CSS = """
.sp-empty { text-align:center; background:var(--card); border:1px solid var(--line); border-radius:22px; padding:30px 24px 24px;
  box-shadow:0 2px 10px var(--shadow); color:var(--ink); margin-bottom:12px; }
.sp-empty .big { width:60px; height:60px; border-radius:18px; display:inline-grid; place-items:center; background:var(--blue-soft); color:var(--blue); }
.sp-empty h3 { font-family:var(--display); font-size:26px; margin:12px 0 4px; }
.sp-empty p { color:var(--muted); margin:0 auto 18px; max-width:560px; }
.sp-empty .stps { display:grid; grid-template-columns:repeat(3,1fr); gap:12px; text-align:left; }
.sp-empty .stp { background:var(--grid); border-radius:14px; padding:12px 14px; display:flex; flex-direction:column; gap:2px; }
.sp-empty .stp i { font-style:normal; width:24px; height:24px; border-radius:50%; background:var(--blue); color:#fff; display:grid;
  place-items:center; font-size:13px; font-weight:800; margin-bottom:4px; }
.sp-empty .stp b { font-size:14.5px; } .sp-empty .stp span { font-size:13px; color:var(--muted); }
.st-key-syl_box { background:var(--card); border:2px dashed color-mix(in srgb, var(--blue) 45%, transparent); border-radius:18px; padding:16px; }
.sp-addc { display:flex; gap:12px; align-items:center; margin-bottom:10px; color:var(--ink); }
.sp-addc .ic { width:42px; height:42px; border-radius:14px; display:grid; place-items:center; flex:none; background:var(--blue-soft); color:var(--blue); }
.sp-addc b { display:block; font-family:var(--display); font-size:19px; }
.sp-addc span { font-size:13.5px; color:var(--muted); }
.st-key-syl_box { margin-bottom:10px; }
.sp-found { background:var(--card); border:1px solid var(--line); border-left:4px solid var(--blue); border-radius:12px; padding:10px 14px; color:var(--ink); }
.sp-found .h { display:flex; gap:6px; align-items:center; font-size:15px; }
.sp-found .tg { margin-left:auto; font-size:11.5px; font-weight:800; padding:2px 10px; border-radius:999px; }
.sp-found .tg.ok { background:var(--good-bg); color:var(--good-ink); } .sp-found .tg.dup { background:var(--slate-bg); color:var(--slate-ink); }
.sp-found .f { font-size:13px; margin-top:2px; } .sp-found .n { font-size:12px; color:var(--muted); margin-top:2px; }
"""


CSS = css("light")      # kept for older callers
