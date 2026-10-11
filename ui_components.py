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
              "shadow": "rgba(11,45,91,.05)", "media-filter": "none", "marker": "#FFE45C", "marker-ink": "#0B2D5B", "dot": "#D3DDEE", "today": "#F2F7FF"},
    "dark": {"page": "#071327", "card": "#0E1E3A", "line": "#1E3257", "grid": "#132748", "ink": "#E6EEFB",
             "muted": "#93A4C3", "input": "#10223F", "blue": "#60A5FA", "blue-soft": "#16305C", "blue-ink": "#BFDBFE", "red": "#F87171",
             "chip-red-bg": "#3A1D24", "chip-maybe-bg": "#1B2740", "chip-maybe-line": "#3B4A66",
             "est-bg": "#232B5C", "est-ink": "#A5B4FC", "est-line": "#6366F1",
             "personal-bg": "#2C2350", "personal-line": "#5B4BA0", "personal-ink": "#D8CCFF",
             "free-a": "#14291F", "free-b": "#172E23", "free-line": "#2F6B47",
             "urgent-bg": "#3A1D24", "urgent-ink": "#FCA5A5", "good-bg": "#14332A", "good-ink": "#6EE7A8",
             "warn-bg": "#3A2C12", "warn-ink": "#FBBF24", "slate-bg": "#1E293B", "slate-ink": "#CBD5E1",
             "purple-bg": "#2E2152", "purple-ink": "#C4B5FD", "donut-free": "#334155",
             "shadow": "rgba(0,0,0,.3)", "media-filter": "invert(.9) hue-rotate(180deg)", "marker": "#F5D84A", "marker-ink": "#0B2D5B", "dot": "#142744", "today": "#0F2443"},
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
    return "<style>\n" + root + "\n" + _CSS_RULES + "</style>"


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
.sp-cal .hd { text-align:center; padding:2px 0 6px; font-weight:700; font-size:14px; border-bottom:1px solid var(--line); color:var(--ink); }
.sp-cal .hd span { display:block; font-weight:500; font-size:12px; color:var(--muted); }
.sp-cal .hd.today span { display:table; margin:2px auto 0; background:var(--marker); color:var(--marker-ink); font-weight:700;
  border-radius:6px; padding:0 6px; transform:rotate(-2deg); }
.sp-cal .col.today { background-color:var(--today); }
.sp-cal .chips { min-height:24px; padding:3px 3px; display:flex; flex-direction:column; gap:3px; border-bottom:1px solid var(--line); }
.sp-chip { font-size:11px; font-weight:600; border-radius:4px 8px 8px 4px; padding:1px 6px; border:none; border-left:3px solid var(--marker-ink);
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
.sp-cal .axis { position:relative; height:var(--cal-h, 100%); }
.sp-cal .axis div { position:absolute; right:6px; font-size:11px; color:var(--muted); transform:translateY(-7px); white-space:nowrap; }
.sp-cal .col { position:relative; height:var(--cal-h, 100%); border-left:1px solid var(--line);
               background-image:linear-gradient(to bottom, var(--grid) 1px, transparent 1px);
               background-size:100% calc(100% / var(--cal-hours)); }
.sp-blk { position:absolute; left:3px; right:3px; border-radius:10px; padding:2px 6px; overflow:hidden; font-size:11.5px;
          line-height:1.25; border:1px solid; color:var(--ink); }
.sp-blk b { display:block; font-size:11.5px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sp-blk .tm { color:var(--muted); font-size:10.5px; }
.sp-blk.one b { display:inline; }
.sp-blk.study { border-style:solid; border-width:1px 1px 1px 4px; }
.sp-blk.study.est { border-style:dashed; border-left-style:solid; }
.sp-blk.done { opacity:.55; text-decoration:line-through; }
.sp-blk.past, .sp-cal .chips.past { opacity:.45; filter:saturate(.6); }
/* the current time on today's column */
.sp-now { position:absolute; left:0; right:0; height:0; border-top:2px solid var(--ink); z-index:3; pointer-events:none; }
.sp-now:before { content:""; position:absolute; left:-5px; top:-6px; width:10px; height:10px; border-radius:50%; background:var(--marker);
  border:2px solid var(--ink); box-sizing:border-box; }
.sp-now span { position:absolute; right:3px; top:-17px; font-size:10px; font-weight:700; background:var(--marker); color:var(--marker-ink);
  border-radius:5px; padding:0 4px; }
.sp-blk.free { background:repeating-linear-gradient(45deg,var(--free-a),var(--free-a) 6px,var(--free-b) 6px,var(--free-b) 12px);
               border:1px dashed var(--free-line); }
.sp-blk.personal { background:var(--personal-bg); border-color:var(--personal-line); color:var(--personal-ink); }
.sp-legend { display:flex; gap:16px; flex-wrap:wrap; font-size:12px; color:var(--muted); margin-top:8px; }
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
"""

CSS = css("light")      # kept for older callers


# ---------------------------------------------------------------------------
# Dashboard pieces
# ---------------------------------------------------------------------------

def page_header(title: str, subtitle: str = "") -> str:
    return _clean(f'<div class="sp-page"><h1>{escape(title)}</h1>' + (f"<p>{escape(subtitle)}</p>" if subtitle else "") + "</div>")


def greeting(name: str, hour: int, subtitle: str) -> str:
    """subtitle may contain <b> for the one fact that matters (already escaped by the caller)."""
    part = "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"
    return _clean(f'<div class="sp-hello"><h1>Good {part}, {escape(name)}</h1><p>{subtitle}</p></div>')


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


def calendar(days: list[date], blocks: dict, deadlines: dict, colors: dict, today: date,
             size: str = "fit", reserved_px: int = 420, now: datetime | None = None,
             fresh: set[str] | frozenset = frozenset(), hour_range: tuple[int, int] | None = None) -> str:
    """Week calendar. size: fit (the day fills the window height that is left) or compact.
    reserved_px = window height NOT available to the calendar card (space above it plus a bottom margin).
    now: the current time; draws a "now" line on today and fades what has already happened."""
    start, end = hour_range or day_range(blocks)
    hours = end - start
    # fit: the whole CARD is as tall as the window space left; chips, hours and legend share it
    card_style = "" if size == "compact" else f"height:max(420px, calc(100vh - {reserved_px}px))"
    cal_vars = f"--cal-h:{hours * 26}px;" if size == "compact" else ""
    pct = lambda t: (_hours(t) - start) / hours * 100

    heads = ['<div></div>'] + [
        f'<div class="hd{" today" if d == today else ""}">{d:%a}<span>{d:%b %d}</span></div>' for d in days]
    chips = ['<div></div>']
    for d in days:
        cs = []
        day_dl = sorted(deadlines[d.isoformat()], key=lambda x: (not x["exact"], bool(x.get("estimated"))))
        shown, hidden = day_dl[:2] if len(day_dl) > 3 else day_dl, day_dl[2:] if len(day_dl) > 3 else []
        for dl in shown:
            label = escape(f'{dl["title"]} · {dl["code"].split()[-1]}') + ('<span class="sp-q">?</span>' if dl.get("estimated") else "") + (
                '<span class="sp-q warn">!</span>' if dl.get("unsure") else "")
            cls = " est" if dl.get("estimated") else ("" if dl["exact"] else " maybe")
            cls += " sp-fresh" if dl.get("id") in fresh else ""
            tip = dl["code"] + " " + dl["title"] + (" (estimated from the syllabus, not announced yet)" if dl.get("estimated") else "") + (
                " (double-check: Syllentra was unsure how it read this announcement)" if dl.get("unsure") else "")
            cs.append(f'<div class="sp-chip{cls}" title="{escape(tip)}">{label}</div>')
        if hidden:
            tip = "; ".join(f'{x["code"]} {x["title"]}' for x in hidden)
            cs.append(f'<div class="sp-chip more" title="{escape(tip)}">+{len(hidden)} more</div>')
        chips.append(f'<div class="chips{" past" if now is not None and d < today else ""}">{"".join(cs)}</div>')

    step = 1 if hours <= 10 else 2
    axis = "".join(f'<div style="top:{(h - start) / hours * 100:.3f}%">{clock.hour(h)}</div>'
                   for h in range(start + 1, end, step))
    cols = [f'<div class="axis">{axis}</div>']
    for d in days:
        items = []
        now_h = (now.hour + now.minute / 60) if now and d == today else None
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
            if b["kind"] == "personal":
                style, cls = "", "personal"
            else:
                col = colors.get(b["course"], "#64748B")
                style = f"background:{tint(col)};border-color:{col};"
                cls = ("study" + (" done" if b.get("done") else "") + (" est" if b.get("estimated") else "")
                       if b["kind"] == "study" else "class")
            short = _hours(b["end"]) - _hours(b["start"]) <= 1.3
            tip = f'{b["title"]} · {b["subtitle"]} · {clock.span(b["start"], b["end"])}' + (
                " · short until the quiz is announced" if b.get("estimated") else "")
            m = re.match(r"([A-Z]{2,6}) (\S+)$", b["title"])        # "CMPSC 460": the prefix hides on phones
            ttl = f'<span class="pre">{m.group(1)} </span>{escape(m.group(2))}' if m else escape(b["title"])
            body = (f'<b>{ttl}</b> <span class="tm">{clock.t(b["start"])}</span>' if short else
                    f'<b>{ttl}</b>{escape(b["subtitle"])}<br><span class="tm">{clock.span(b["start"], b["end"])}</span>')
            items.append(f'<div class="sp-blk {cls}{" one" if short else ""}{" past" if past else ""}" style="{pos}{style}" '
                         f'title="{escape(tip)}">{body}</div>')
        if now_h is not None and start <= now_h <= end:
            items.append(f'<div class="sp-now" style="top:{(now_h - start) / hours * 100:.3f}%" '
                         f'title="Now"><span>{clock.t(now)}</span></div>')
        cols.append(f'<div class="col{" today" if d == today else ""}">{"".join(items)}</div>')

    legend = ('<div class="sp-legend"><span><i style="background:#3B82F655;border:1px solid #3B82F6"></i>Class</span>'
              '<span><i style="background:#22C55E33;border-left:4px solid #22C55E"></i>Study session</span>'
              '<span><i style="background:var(--personal-bg);border:1px solid var(--personal-line)"></i>Personal</span>'
              '<span><i style="background:var(--marker)"></i>Deadline</span>'
              '<span><i style="border:1.5px dashed var(--chip-maybe-line)"></i>Deadline sometime this week</span>'
              '<span><i style="border:1.5px dashed var(--est-line);background:var(--est-bg)"></i>Estimated quiz (?)</span></div>')
    return _clean(f'<div class="sp-card sp-calcard {size}" style="{card_style}"><div class="sp-cal" style="{cal_vars}--cal-hours:{hours};'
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


def interpretation(r: dict, code: str | None, event_title: str | None) -> str:
    def pill(text, bg="var(--blue-soft)", fg="var(--blue-ink)"):
        return f'<span class="sp-pill" style="background:{bg};color:{fg}">{escape(text)}</span>'

    conf = r["confidence"]
    level = "High" if conf >= 0.85 else "Medium" if conf >= 0.6 else "Low"
    lc = {"High": ("var(--good-bg)", "var(--good-ink)"), "Medium": ("var(--warn-bg)", "var(--warn-ink)"), "Low": ("var(--urgent-bg)", "var(--urgent-ink)")}[level]
    when = date.fromisoformat(r["date"]).strftime("%A, %b %d, %Y") if r["date"] else "—"
    rows = [("Intent", pill(INTENT_LABELS.get(r["intent"], "?"))),
            ("Course", pill(code) if code else pill("Not found", "var(--urgent-bg)", "var(--urgent-ink)")),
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
    return _clean(f'<div class="sp-card"><div style="display:flex;align-items:center;margin-bottom:12px">'
                  f'<h3 style="margin:0">Parsed interpretation</h3><span class="sp-pill" style="margin-left:auto;'
                  f'background:{lc[0]};color:{lc[1]}">{level} confidence · {conf:.2f}</span></div>'
                  f'<div class="sp-kv">{body}</div></div>')


def history_item(h: dict) -> str:
    """One entry of the change history (the Undo button is a Streamlit button next to it)."""
    when = h.get("on", "")
    try:
        w = datetime.fromisoformat(when)
        when = f"{w:%b} {w.day}, {clock.t(w)}"
    except ValueError:
        pass
    flag = '<span class="sp-check" title="Syllentra was unsure how it read this. Open the deadline to check it.">Double-check</span>' \
        if h.get("unsure") else ""
    return _clean(f'<div class="sp-hist"><div class="when">{escape(when)}</div>'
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


def now_card(n: dict) -> str:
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
    return _clean(f'<div class="sp-card sp-now-card"><div class="top"><div class="big" title="{escape(s["title"])}">{lead} {escape(what)}{est}</div>'
                  f'<div class="eyebrow">{escape(eyebrow)}</div></div>'
                  f'<div class="meta" title="{escape(tip)}">{meta}</div></div>')


def timer_card(t: dict) -> str:
    shown = t["elapsed"] - t["goal"] if t["over"] else t["left"]
    mm, ss = divmod(shown, 60)
    clock = f'{"+" if t["over"] else ""}{mm:d}:{ss:02d}'
    note = "Planned time reached. Keep going or finish." if t["over"] else "left"
    return _clean(f'<div class="sp-card sp-timer"><div class="lab"><b>{escape(t["label"])}</b>Studying · {t["minutes"]} min planned</div>'
                  f'<div class="bar"><div style="width:{t["share"] * 100:.1f}%"></div></div>'
                  f'<div style="text-align:right"><div class="clock{" over" if t["over"] else ""}">{clock}</div>'
                  f'<div class="lab">{note}</div></div></div>')


DEMO_STEPS = ["Read the post", "Check the preview", "Confirm", "See the plan"]


def demo_banner(step: int) -> str:
    steps = "".join(f'<span class="step{" on" if i == step else " done" if i < step else ""}">{i + 1}. {s}</span>'
                    for i, s in enumerate(DEMO_STEPS))
    return _clean(f'<div class="sp-demo"><span><b>Demo</b> · Tue Oct 6, 1:30 PM · your real data is safe and unchanged</span>{steps}</div>')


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
