"""
SyllaPlan - UI building blocks (HTML + CSS) matching the design mockup.

Each function returns an HTML string built from plain data (the output of
services.py). Nothing here depends on Streamlit, so the same pieces can be
reused in a static preview, the report screenshots, or a future web front end.
"""

from __future__ import annotations

from datetime import date, datetime
from html import escape

DAY_START, DAY_END, PX_PER_HOUR = 7, 23, 40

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


def _y(hhmm: str) -> float:
    h, m = map(int, hhmm.split(":"))
    return (h + m / 60 - DAY_START) * PX_PER_HOUR


def _clean(html: str) -> str:
    """Remove leading spaces so Markdown never treats HTML as a code block."""
    return "\n".join(line.strip() for line in html.splitlines() if line.strip())


# ---------------------------------------------------------------------------
# Global styles
# ---------------------------------------------------------------------------

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
:root { --navy:#1B2A4A; --navy-2:#24365E; --page:#F3F6FB; --card:#FFFFFF; --line:#E4E9F2;
        --ink:#1F2937; --muted:#6B7280; --blue:#2563EB; --blue-soft:#E8F0FE; --red:#E5484D; }
html, body, [class*="css"], .stApp { font-family:'Plus Jakarta Sans', system-ui, sans-serif; }
.stApp { background:var(--page); color:var(--ink); }
.block-container { padding-top:1.6rem; max-width:1500px; }
/* Sidebar */
section[data-testid="stSidebar"] { background:linear-gradient(180deg,var(--navy),var(--navy-2)); }
section[data-testid="stSidebar"] * { color:#E6ECF7 !important; }
section[data-testid="stSidebar"] [role="radiogroup"] label { padding:9px 12px; border-radius:10px; margin:2px 0; width:100%; }
section[data-testid="stSidebar"] [role="radiogroup"] label:hover { background:rgba(255,255,255,.08); }
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) { background:var(--blue); }
section[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child { display:none; }
section[data-testid="stSidebar"] input, section[data-testid="stSidebar"] [data-baseweb="select"] div { color:var(--ink) !important; }
/* Generic pieces */
.sp-brand { display:flex; align-items:center; gap:10px; font-size:24px; font-weight:800; margin:4px 0 18px; }
.sp-hello h1 { font-size:30px; font-weight:800; margin:0; color:var(--ink); letter-spacing:-.01em; }
.sp-hello p { color:var(--muted); margin:2px 0 0; font-size:16px; }
.sp-card { background:var(--card); border:1px solid var(--line); border-radius:16px; padding:18px 20px;
           box-shadow:0 1px 2px rgba(27,42,74,.05); }
.sp-card h3 { font-size:18px; font-weight:700; margin:0 0 12px; color:var(--ink); }
.sp-stats { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:14px; }
@media (max-width:900px) { .sp-stats { grid-template-columns:repeat(2,minmax(0,1fr)); } }
.sp-stat { display:flex; gap:14px; align-items:center; }
.sp-stat .ic { width:52px; height:52px; border-radius:50%; display:grid; place-items:center; flex:none; }
.sp-stat .num { font-size:28px; font-weight:800; line-height:1; }
.sp-stat .lab { font-size:14px; color:var(--ink); margin-top:4px; }
.sp-stat .sub { font-size:12px; color:var(--muted); }
.sp-delta { font-size:12px; font-weight:700; border-radius:999px; padding:2px 8px; margin-left:8px; }
.sp-pill { display:inline-block; border-radius:999px; padding:3px 10px; font-size:13px; font-weight:600; }
.sp-row { display:flex; align-items:center; gap:12px; padding:10px 0; border-bottom:1px solid var(--line); }
.sp-row:last-child { border-bottom:none; }
.sp-dot { width:12px; height:12px; border-radius:50%; flex:none; }
.sp-row .t { font-weight:700; font-size:15px; }
.sp-row .s { font-size:13px; color:var(--muted); }
.sp-row .r { margin-left:auto; }
/* Calendar */
.sp-cal { display:grid; grid-template-columns:48px repeat(7,minmax(92px,1fr)); overflow-x:auto; }
.sp-cal .hd { text-align:center; padding:4px 0 8px; font-weight:700; font-size:14px; border-bottom:1px solid var(--line); }
.sp-cal .hd span { display:block; font-weight:500; font-size:12px; color:var(--muted); }
.sp-cal .hd.today { color:var(--blue); }
.sp-cal .chips { min-height:30px; padding:4px 3px; display:flex; flex-direction:column; gap:3px; border-bottom:1px solid var(--line); }
.sp-chip { font-size:11px; font-weight:600; border-radius:6px; padding:2px 6px; border:1.5px dashed var(--red);
           color:var(--red); background:#FFF5F5; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sp-chip.maybe { border-color:#C9D2E0; color:var(--muted); background:#F8FAFC; }
.sp-chip.est { border-style:dotted; border-color:#A5B4FC; color:#4F46E5; background:#EEF2FF; }
.sp-post { display:flex; gap:14px; align-items:center; flex-wrap:wrap; font-size:14px; color:var(--muted); }
.sp-post b { color:var(--ink); }
.sp-detail { font-size:13px; color:var(--muted); margin-top:10px; line-height:1.5; }
.sp-tagged { font-size:16px; line-height:2.2; }
.sp-tagged span.w { padding:2px 4px; border-radius:6px; }
.sp-tagged span.w small { font-size:10px; font-weight:700; margin-left:3px; opacity:.8; }
.sp-cal .axis { position:relative; }
.sp-cal .axis div { position:absolute; right:6px; font-size:11px; color:var(--muted); transform:translateY(-7px); }
.sp-cal .col { position:relative; border-left:1px solid var(--line);
               background-image:repeating-linear-gradient(to bottom, transparent 0, transparent 39px, #EEF2F7 39px, #EEF2F7 40px); }
.sp-blk { position:absolute; left:4px; right:4px; border-radius:8px; padding:4px 7px; overflow:hidden; font-size:12px;
          line-height:1.3; border:1px solid; }
.sp-blk b { display:block; font-size:12px; }
.sp-blk.study { border-style:solid; border-width:1px 1px 1px 4px; }
.sp-blk.done { opacity:.55; text-decoration:line-through; }
.sp-blk.free { background:repeating-linear-gradient(45deg,#F0FBF4,#F0FBF4 6px,#FAFEFB 6px,#FAFEFB 12px);
               border:1px dashed #BFE8CC; }
.sp-blk.personal { background:#EFE9FB; border-color:#C9B8F2; color:#4C3A87; }
.sp-legend { display:flex; gap:18px; flex-wrap:wrap; font-size:12px; color:var(--muted); margin-top:10px; }
.sp-legend i { display:inline-block; width:12px; height:12px; border-radius:3px; margin-right:6px; vertical-align:-2px; }
/* Parsed interpretation */
.sp-kv { display:grid; grid-template-columns:120px 1fr; row-gap:10px; align-items:center; font-size:14px; }
.sp-kv .k { color:var(--muted); font-weight:600; }
.sp-hist { border-left:2px solid var(--line); padding:0 0 14px 14px; position:relative; }
.sp-hist:before { content:""; position:absolute; left:-6px; top:3px; width:10px; height:10px; border-radius:50%; background:var(--blue); }
.sp-hist .when { font-size:12px; color:var(--muted); }
.sp-hist .what { font-size:14px; font-weight:600; }
.sp-hist .quote { font-size:13px; color:var(--muted); }
.sp-course { border-radius:14px; padding:14px; border:1px solid var(--line); background:#fff; }
.sp-course .code { font-weight:800; font-size:15px; }
.sp-course .tt { font-size:13px; color:var(--muted); }
</style>
"""


# ---------------------------------------------------------------------------
# Dashboard pieces
# ---------------------------------------------------------------------------

def greeting(name: str, hour: int, subtitle: str) -> str:
    part = "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"
    return _clean(f'<div class="sp-hello"><h1>Good {part}, {escape(name)}!</h1><p>{escape(subtitle)}</p></div>')


def stat_cards(stats: dict) -> str:
    def card(ic, color, num, label, sub, extra=""):
        return (f'<div class="sp-card sp-stat"><div class="ic" style="background:{tint(color, "22")};color:{color}">'
                f'{icon(ic)}</div><div><div class="num">{num}{extra}</div><div class="lab">{label}</div>'
                f'<div class="sub">{sub}</div></div></div>')

    delta = ""
    if stats["study_change"] is not None:
        up = stats["study_change"] >= 0
        delta = (f'<span class="sp-delta" style="background:{"#E7F7EE" if up else "#FDECEC"};'
                 f'color:{"#15803D" if up else "#B42318"}">{"↑" if up else "↓"} {abs(stats["study_change"])}%</span>')
    comp = stats["completion_last_week"]
    return _clean('<div class="sp-stats">'
                  + card("book", "#22C55E", f'{stats["free_hours"]:g}', "Free hours", "This week")
                  + card("chart", "#3B82F6", f'{stats["study_hours"]:g}', "Planned study hours", "vs last week", delta)
                  + card("calendar", "#EF4444", stats["deadlines_next_2_weeks"], "Upcoming deadlines", "Next 2 weeks")
                  + card("check", "#7C3AED", "—" if comp is None else f"{comp:.0%}", "Plan completion", "Last week")
                  + "</div>")


def deadlines_list(items: list[dict]) -> str:
    if not items:
        return _clean('<div class="sp-card"><h3>Upcoming deadlines</h3><p>Nothing due. Enjoy it.</p></div>')
    rows = []
    for it in items:
        d = it["days_left"]
        urgent = d <= 3
        badge = ("~" if it.get("estimated") else "") + ("today" if d == 0 else f"{d} day{'s' if d != 1 else ''}")
        when = it["when"] + (" (estimated)" if it.get("estimated") else "" if it["exact"] else " (date TBA)")
        rows.append(f'<div class="sp-row"><span class="sp-dot" style="background:{it["color"]}"></span>'
                    f'<div><div class="t">{escape(it["code"])} – {escape(it["title"])}</div>'
                    f'<div class="s" style="color:{"var(--red)" if urgent else "var(--muted)"}">{escape(when)}</div>'
                    + (f'<div class="s">{"Probably covers" if it.get("covers_predicted") else "Covers"}: '
                       f'{escape(", ".join(t.split(":")[0].split(" - ")[-1] for t in it["covers"][:3]))}'
                       f'{"…" if len(it["covers"]) > 3 else ""}</div>' if it.get("covers") else "")
                    + '</div>'
                    f'<span class="r sp-pill" style="background:{"#FDECEC" if urgent else "var(--blue-soft)"};'
                    f'color:{"#B42318" if urgent else "var(--blue)"}">{badge}</span></div>')
    return _clean('<div class="sp-card"><h3>Upcoming deadlines</h3>' + "".join(rows) + "</div>")


def progress_donut(stats: dict) -> str:
    parts = [("Classes", stats["class_hours"], "#3B82F6"), ("Study", stats["study_hours"], "#22C55E"),
             ("Personal", stats["personal_hours"], "#8B5CF6"), ("Free", stats["free_hours"], "#E2E8F0")]
    total = sum(p[1] for p in parts) or 1
    r, c = 52, 2 * 3.14159 * 52
    offset, arcs = 0.0, []
    for _, hours, color in parts:
        length = c * hours / total
        arcs.append(f'<circle r="{r}" cx="70" cy="70" fill="none" stroke="{color}" stroke-width="16" '
                    f'stroke-dasharray="{length:.1f} {c - length:.1f}" stroke-dashoffset="{-offset:.1f}" '
                    f'transform="rotate(-90 70 70)"/>')
        offset += length
    comp = stats["completion_this_week"]
    center = "—" if comp is None else f"{comp:.0%}"
    legend = "".join(f'<div class="sp-row" style="padding:6px 0;border:none"><span class="sp-dot" '
                     f'style="background:{col};border-radius:3px"></span><span>{name}</span>'
                     f'<span class="r"><b>{hrs:g} h</b></span></div>' for name, hrs, col in parts)
    return _clean(f'<div class="sp-card"><h3>Weekly progress</h3><div style="display:flex;gap:18px;align-items:center">'
                  f'<svg width="140" height="140" viewBox="0 0 140 140" role="img" aria-label="Week time split">'
                  f'{"".join(arcs)}<text x="70" y="68" text-anchor="middle" font-size="22" font-weight="800" '
                  f'fill="#1F2937">{center}</text><text x="70" y="88" text-anchor="middle" font-size="11" '
                  f'fill="#6B7280">study done</text></svg><div style="flex:1">{legend}</div></div></div>')


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------

def calendar(days: list[date], blocks: dict, deadlines: dict, colors: dict, today: date) -> str:
    height = (DAY_END - DAY_START) * PX_PER_HOUR
    heads = ['<div></div>'] + [
        f'<div class="hd{" today" if d == today else ""}">{d:%a}<span>{d:%b %d}</span></div>' for d in days]
    chips = ['<div></div>']
    for d in days:
        cs = []
        for dl in deadlines[d.isoformat()]:
            label = f'{dl["title"]} · {dl["code"].split()[-1]}' + (" ?" if dl.get("estimated") else "")
            cls = " est" if dl.get("estimated") else ("" if dl["exact"] else " maybe")
            tip = dl["code"] + " " + dl["title"] + (" (estimated, not announced yet)" if dl.get("estimated") else "")
            cs.append(f'<div class="sp-chip{cls}" title="{escape(tip)}">'
                      f'{escape(label)}</div>')
        chips.append(f'<div class="chips">{"".join(cs)}</div>')

    axis = "".join(f'<div style="top:{(h - DAY_START) * PX_PER_HOUR}px">{h % 12 or 12} {"AM" if h < 12 else "PM"}</div>'
                   for h in range(DAY_START + 1, DAY_END, 2))
    cols = [f'<div class="axis" style="height:{height}px">{axis}</div>']
    for d in days:
        items = []
        for b in sorted(blocks[d.isoformat()], key=lambda b: (b["kind"] != "free", b["start"])):
            top, h = _y(b["start"]), max(_y(b["end"]) - _y(b["start"]), 16)
            if b["kind"] == "free":
                items.append(f'<div class="sp-blk free" style="top:{top}px;height:{h}px"></div>')
                continue
            if b["kind"] == "personal":
                style, cls = "", "personal"
            else:
                col = colors.get(b["course"], "#64748B")
                style = f"background:{tint(col)};border-color:{col};color:#1F2937;"
                cls = "study" + (" done" if b.get("done") else "") if b["kind"] == "study" else "class"
            items.append(f'<div class="sp-blk {cls}" style="top:{top}px;height:{h}px;{style}" '
                         f'title="{escape(b["title"] + " " + b["subtitle"])}"><b>{escape(b["title"])}</b>'
                         f'{escape(b["subtitle"])}<br>{b["start"]}–{b["end"]}</div>')
        cols.append(f'<div class="col" style="height:{height}px">{"".join(items)}</div>')

    legend = ('<div class="sp-legend"><span><i style="background:#3B82F655;border:1px solid #3B82F6"></i>Class</span>'
              '<span><i style="background:#22C55E33;border-left:4px solid #22C55E"></i>Study session</span>'
              '<span><i style="background:#EFE9FB;border:1px solid #C9B8F2"></i>Personal</span>'
              '<span><i style="border:1.5px dashed #E5484D"></i>Deadline</span>'
              '<span><i style="border:1.5px dashed #C9D2E0"></i>Deadline sometime this week</span>'
              '<span><i style="border:1.5px dotted #A5B4FC;background:#EEF2FF"></i>Estimated quiz (?)</span></div>')
    return _clean(f'<div class="sp-card"><div class="sp-cal">{"".join(heads)}{"".join(chips)}{"".join(cols)}</div>'
                  f'{legend}</div>')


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
    def pill(text, bg="#E8F0FE", fg="#2563EB"):
        return f'<span class="sp-pill" style="background:{bg};color:{fg}">{escape(text)}</span>'

    conf = r["confidence"]
    level = "High" if conf >= 0.85 else "Medium" if conf >= 0.6 else "Low"
    lc = {"High": ("#E7F7EE", "#15803D"), "Medium": ("#FFF6E5", "#B45309"), "Low": ("#FDECEC", "#B42318")}[level]
    when = date.fromisoformat(r["date"]).strftime("%A, %b %d, %Y") if r["date"] else "—"
    rows = [("Intent", pill(INTENT_LABELS.get(r["intent"], "?"))),
            ("Course", pill(code) if code else pill("Not found", "#FDECEC", "#B42318")),
            ("Event type", pill((r["event_type"] or "?").replace("_", " ").capitalize(), "#FFF6E5", "#B45309")),
            ("Refers to", pill(event_title) if event_title else '<span style="color:#6B7280">New item</span>'),
            ("New date", pill(when, "#E7F7EE", "#15803D") if r["date"] else "—")]
    if r["old_date"]:
        rows.insert(4, ("Old date", pill(date.fromisoformat(r["old_date"]).strftime("%a, %b %d"), "#F1F5F9", "#475569")))
    if r["time"]:
        end = (r.get("details") or {}).get("end_time")
        rows.append(("Time", pill(f'{r["time"]}–{end}' if end else r["time"], "#F1F5F9", "#475569")))
    if r["topics"]:
        rows.append(("Topics", " ".join(pill(t, "#F3E8FF", "#7C3AED") for t in r["topics"])))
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
        return _clean('<div class="sp-card"><h3>Change history</h3><p style="color:#6B7280">'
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
                  f'background:#FFF6E5;color:#B45309">Schedule</span></div><div class="sp-kv">'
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
