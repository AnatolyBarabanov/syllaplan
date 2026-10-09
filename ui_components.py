"""
SyllaPlan - UI building blocks (HTML + CSS) matching the design mockup.

Each function returns an HTML string built from plain data (the output of
services.py). Nothing here depends on Streamlit, so the same pieces can be
reused in a static preview, the report screenshots, or a future web front end.
"""

from __future__ import annotations

from datetime import date, datetime
from html import escape


ICONS = {  # simple inline SVG icons (stroke = currentColor)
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
    "light": {"page": "#F4F6FB", "card": "#FFFFFF", "line": "#E3E7F0", "grid": "#EDF0F6", "ink": "#161B33",
              "muted": "#667085", "input": "#FFFFFF", "blue": "#3047FF", "blue-soft": "#E9ECFF", "blue-ink": "#2235D6", "red": "#E5484D",
              "chip-red-bg": "#FFF5F5", "chip-maybe-bg": "#F8FAFC", "chip-maybe-line": "#C9D2E0",
              "est-bg": "#EEF2FF", "est-ink": "#4F46E5", "est-line": "#A5B4FC",
              "personal-bg": "#EFE9FB", "personal-line": "#C9B8F2", "personal-ink": "#4C3A87",
              "free-a": "#F0FBF4", "free-b": "#FAFEFB", "free-line": "#BFE8CC",
              "urgent-bg": "#FDECEC", "urgent-ink": "#B42318", "good-bg": "#E7F7EE", "good-ink": "#15803D",
              "warn-bg": "#FFF6E5", "warn-ink": "#B45309", "slate-bg": "#F1F5F9", "slate-ink": "#475569",
              "purple-bg": "#F3E8FF", "purple-ink": "#7C3AED", "donut-free": "#E2E8F0",
              "shadow": "rgba(22,27,51,.04)", "media-filter": "none", "marker": "#FFE45C", "marker-ink": "#161B33", "dot": "#D6DCE8", "today": "#F7F8FF"},
    "dark": {"page": "#0D1120", "card": "#151A2C", "line": "#252C42", "grid": "#1C2235", "ink": "#E8EBF5",
             "muted": "#94A0B8", "input": "#1A2034", "blue": "#6B7CFF", "blue-soft": "#232B57", "blue-ink": "#C7CEFF", "red": "#F87171",
             "chip-red-bg": "#3A1D24", "chip-maybe-bg": "#1B2740", "chip-maybe-line": "#3B4A66",
             "est-bg": "#232B5C", "est-ink": "#A5B4FC", "est-line": "#6366F1",
             "personal-bg": "#2C2350", "personal-line": "#5B4BA0", "personal-ink": "#D8CCFF",
             "free-a": "#14291F", "free-b": "#172E23", "free-line": "#2F6B47",
             "urgent-bg": "#3A1D24", "urgent-ink": "#FCA5A5", "good-bg": "#14332A", "good-ink": "#6EE7A8",
             "warn-bg": "#3A2C12", "warn-ink": "#FBBF24", "slate-bg": "#1E293B", "slate-ink": "#CBD5E1",
             "purple-bg": "#2E2152", "purple-ink": "#C4B5FD", "donut-free": "#334155",
             "shadow": "rgba(0,0,0,.3)", "media-filter": "invert(.9) hue-rotate(180deg)", "marker": "#F5D84A", "marker-ink": "#161B33", "dot": "#1D2438", "today": "#181F36"},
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
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500..800&family=Geist:wght@400;500;600;700&display=swap');
:root { --side:#12162B; --display:'Bricolage Grotesque', 'Geist', system-ui, sans-serif; }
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
[data-baseweb="select"] [data-baseweb="tag"], [data-baseweb="select"] [data-baseweb="tag"] * { background-color:var(--blue-soft) !important; }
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
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) { background:var(--marker); }
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) * { color:var(--marker-ink) !important; font-weight:700; }
section[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child { display:none; }
section[data-testid="stSidebar"] .stButton button { background:rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.16);
  padding:4px 0; min-height:0; font-size:12px; white-space:nowrap; }
section[data-testid="stSidebar"] .stButton button:hover { background:rgba(255,255,255,.14); }
section[data-testid="stSidebar"] .stButton button[kind="primary"],
section[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] { background:rgba(255,255,255,.92) !important; border-color:transparent !important; }
section[data-testid="stSidebar"] .stButton button[kind="primary"] *, section[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] * { color:#12162B !important; }
.sp-side-label { font-size:13px; opacity:.65; margin:6px 0 4px; }
/* Generic pieces */
.sp-brand { display:flex; align-items:center; gap:10px; font-family:var(--display); font-size:25px; font-weight:800; letter-spacing:-.03em; margin:4px 0 18px; }
section[data-testid="stSidebar"] .sp-brand .mono, .sp-brand .mono { color:#12162B !important; }
.sp-brand .mono { width:32px; height:32px; border-radius:10px; background:var(--marker); color:#12162B !important; display:grid; place-items:center;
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
.st-key-panel_schedule_list { max-height:calc(100vh - 230px); }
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
.sp-chip.est { border:1px dotted var(--est-line); color:var(--est-ink); background:var(--est-bg); border-radius:8px; }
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
                  + cell(f'{stats["study_hours"]:g}<small>h</small>', "Study planned", "#3047FF", delta)
                  + cell(stats.get("deadlines_this_week", stats["deadlines_next_2_weeks"]), due_label, "var(--marker)")
                  + cell("—" if comp is None else f"{comp:.0%}", "Of last week's plan done", "#8B5CF6")
                  + "</div>")


def _deadline_rows(items: list[dict]) -> str:
    rows = []
    for it in items:
        d = it["days_left"]
        urgent = 0 <= d <= 3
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
             size: str = "fit", reserved_px: int = 420, now: datetime | None = None) -> str:
    """Week calendar. size: fit (the day fills the window height that is left) or compact.
    reserved_px = window height NOT available to the calendar card (space above it plus a bottom margin).
    now: the current time; draws a "now" line on today and fades what has already happened."""
    start, end = day_range(blocks)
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
            label = f'{dl["title"]} · {dl["code"].split()[-1]}' + (" ?" if dl.get("estimated") else "")
            cls = " est" if dl.get("estimated") else ("" if dl["exact"] else " maybe")
            tip = dl["code"] + " " + dl["title"] + (" (estimated, not announced yet)" if dl.get("estimated") else "")
            cs.append(f'<div class="sp-chip{cls}" title="{escape(tip)}">{escape(label)}</div>')
        if hidden:
            tip = "; ".join(f'{x["code"]} {x["title"]}' for x in hidden)
            cs.append(f'<div class="sp-chip more" title="{escape(tip)}">+{len(hidden)} more</div>')
        chips.append(f'<div class="chips{" past" if now is not None and d < today else ""}">{"".join(cs)}</div>')

    step = 1 if hours <= 10 else 2
    axis = "".join(f'<div style="top:{(h - start) / hours * 100:.3f}%">{h % 12 or 12} {"AM" if h < 12 or h == 24 else "PM"}</div>'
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
                cls = "study" + (" done" if b.get("done") else "") if b["kind"] == "study" else "class"
            short = _hours(b["end"]) - _hours(b["start"]) <= 1.3
            tip = f'{b["title"]} · {b["subtitle"]} · {b["start"]}–{b["end"]}'
            body = (f'<b>{escape(b["title"])}</b> <span class="tm">{b["start"]}</span>' if short else
                    f'<b>{escape(b["title"])}</b>{escape(b["subtitle"])}<br><span class="tm">{b["start"]}–{b["end"]}</span>')
            items.append(f'<div class="sp-blk {cls}{" one" if short else ""}{" past" if past else ""}" style="{pos}{style}" '
                         f'title="{escape(tip)}">{body}</div>')
        if now_h is not None and start <= now_h <= end:
            items.append(f'<div class="sp-now" style="top:{(now_h - start) / hours * 100:.3f}%" '
                         f'title="Now"><span>{now.hour % 12 or 12}:{now:%M} {"AM" if now.hour < 12 else "PM"}</span></div>')
        cols.append(f'<div class="col{" today" if d == today else ""}">{"".join(items)}</div>')

    legend = ('<div class="sp-legend"><span><i style="background:#3B82F655;border:1px solid #3B82F6"></i>Class</span>'
              '<span><i style="background:#22C55E33;border-left:4px solid #22C55E"></i>Study session</span>'
              '<span><i style="background:var(--personal-bg);border:1px solid var(--personal-line)"></i>Personal</span>'
              '<span><i style="background:var(--marker)"></i>Deadline</span>'
              '<span><i style="border:1.5px dashed var(--chip-maybe-line)"></i>Deadline sometime this week</span>'
              '<span><i style="border:1.5px dotted var(--est-line);background:var(--est-bg)"></i>Estimated quiz (?)</span></div>')
    return _clean(f'<div class="sp-card sp-calcard {size}" style="{card_style}"><div class="sp-cal" style="{cal_vars}--cal-hours:{hours}">'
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
