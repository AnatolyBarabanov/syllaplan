"""
Syllentra - Streamlit app.

Run:
    pip install -r requirements.txt
    streamlit run app.py

The look follows the team's design mockup. All logic lives in services.py
(plain data in, plain data out), so a different front end can replace this
file later without touching the AI parts.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pandas as pd
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

import accounts

import clock
import plan_repair as R
import readiness as RD
import services as S
import syllabus_intake as SI
import what_if as W
import store
import ui_components as ui

st.set_page_config(page_title="Syllentra · From Syllabus to Study Plan", layout="wide",
                   page_icon=str(Path(__file__).parent / "assets" / "syllentra-icon.png"))

DAY_CODES = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
PAGES = ["Dashboard", "Week plan", "Courses", "Add change", "Planning tools", "My schedule", "Analytics",
         "Label data", "Settings"]
PAGE_ICONS = {"Dashboard": "home", "Week plan": "calendar_month", "Courses": "menu_book", "Add change": "add_circle",
              "Planning tools": "build",
              "My schedule": "schedule", "Analytics": "bar_chart", "Label data": "label", "Settings": "settings"}
FAMILIARITY = {0.0: "New to me", 0.2: "Seen a bit", 0.4: "Some of it", 0.6: "Comfortable", 0.8: "Know it well", 1.0: "Know it all"}


FULL_SCREEN = """<style>
  html, body { margin:0; background:transparent; font-family:"Source Sans Pro", system-ui, sans-serif; }
  button { width:100%; height:40px; display:flex; align-items:center; justify-content:center; gap:8px; cursor:pointer;
    border-radius:12px; border:1px solid rgba(255,255,255,.22); background:rgba(255,255,255,.06); color:#E6ECF7;
    font-size:15px; font-weight:600; }
  button:hover { background:rgba(255,255,255,.14); border-color:rgba(255,255,255,.4); }
  svg { width:18px; height:18px; }
</style>
<button id="fs" title="Show Syllentra on the whole screen (Esc to leave)"></button>
<script>
  const top_ = window.parent.document, b = document.getElementById("fs");
  const on = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>Full screen';
  const off = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5"/></svg>Exit full screen';
  const label = () => { b.innerHTML = top_.fullscreenElement ? off : on; };
  b.onclick = () => {
    if (top_.fullscreenElement) { top_.exitFullscreen(); return; }
    top_.documentElement.requestFullscreen().catch(() => { b.textContent = "Press F11 for full screen"; });
  };
  top_.addEventListener("fullscreenchange", label);
  label();
</script>
"""


def full_screen_button() -> None:
    """Browser full screen for the whole app (the button sits in a small frame and asks the page itself)."""
    components.html(FULL_SCREEN, height=44)


def html(fragment: str) -> None:
    st.markdown(fragment, unsafe_allow_html=True)


@st.cache_resource
def get_backend():
    """Where profiles live: Supabase when hosted (secrets), files in profiles/ on your own computer."""
    return accounts.make_backend(st.secrets if _has_secrets() else None)


def _has_secrets() -> bool:
    try:
        return "supabase" in st.secrets
    except Exception:
        return False


def save() -> None:
    if st.session_state.get("demo") or "user" not in st.session_state:
        return                                  # the demo never touches your saved data
    try:
        get_backend().save_state(st.session_state.user["id"], st.session_state.state)
    except Exception as e:                      # network trouble when hosted: keep working, say so
        st.toast(f"Couldn't save just now ({type(e).__name__}). Your change is kept in this window.")


def browser_cookie(value: str | None) -> None:
    """Set (or with None, clear) the 'keep me signed in' cookie in this browser."""
    import json as _json
    age = accounts.TOKEN_DAYS * 86400 if value else 0
    js = ("const v = " + _json.dumps(value or "") + ";"
          "const c = '" + accounts.COOKIE + "=' + v + '; path=/; max-age=" + str(age) + "; SameSite=Lax' +"
          " (window.parent.location.protocol === 'https:' ? '; Secure' : '');"
          "try { window.parent.document.cookie = c; } catch (e) { document.cookie = c; }")
    components.html("<script>" + js + "</script>", height=0)


def cookie_value() -> str | None:
    try:
        return st.context.cookies.get(accounts.COOKIE)
    except Exception:
        return None


def enter(account: dict, keep: bool) -> None:
    """Signed in: load this profile's data (or start it fresh)."""
    backend = get_backend()
    state = backend.load_state(account["id"])
    if state is None or state.get("version") != store.STATE_VERSION:
        state = store.default_state(account["name"], sample_schedule=False)
        if st.session_state.pop("import_legacy", False):
            state = store.legacy_state() or state
            state["profile"]["name"] = account["name"]
        backend.save_state(account["id"], state)
    st.session_state.user = {"id": account["id"], "name": account["name"]}
    st.session_state.state = state
    st.session_state.signed_out = False
    if keep:
        st.session_state.set_cookie = accounts.new_token(backend, account["id"])


def sign_out() -> None:
    accounts.forget_token(get_backend(), cookie_value())
    for k in list(st.session_state.keys()):
        if k not in ("theme_guess",):
            del st.session_state[k]
    st.session_state.signed_out = True
    st.session_state.clear_cookie = True


def auth_page() -> None:
    """Sign in or create a profile. Shown until someone is signed in."""
    st.markdown(ui.css("auto"), unsafe_allow_html=True)
    if st.session_state.pop("clear_cookie", False):
        browser_cookie(None)
    backend = get_backend()
    _, mid, _ = st.columns([1, 1.25, 1])
    with mid:
        html(ui.auth_header(backend.where))
        tab_in, tab_new = st.tabs(["Sign in", "Create a profile"])
        with tab_in:
            tries = st.session_state.setdefault("tries", [])
            recent = [t for t in tries if (datetime.now() - t).total_seconds() < 60]
            with st.form("sign_in"):
                name = st.text_input("Name", placeholder="The name you signed up with")
                pw = st.text_input("Password", type="password")
                keep = st.checkbox("Keep me signed in on this device", value=True,
                                   help="For 30 days. Leave it off on a shared computer.")
                go = st.form_submit_button("Sign in", type="primary", use_container_width=True)
            if go:
                if len(recent) >= 5:
                    st.error("Too many tries. Wait a minute and try again.")
                else:
                    try:
                        account = accounts.sign_in(backend, name, pw)
                    except Exception as e:
                        st.error(f"Couldn't reach where profiles are saved ({type(e).__name__}).")
                        return
                    if account:
                        enter(account, keep)
                        st.rerun()
                    tries.append(datetime.now())
                    st.error("That name and password don't match.")
        with tab_new:
            legacy = isinstance(backend, accounts.LocalBackend) and backend.count() == 0 and store.legacy_state()
            with st.form("create"):
                name = st.text_input("Your name", placeholder="e.g. Anatoly")
                pw = st.text_input("Password", type="password", help="At least 8 characters, letters and numbers.")
                pw2 = st.text_input("Repeat the password", type="password")
                bring = st.checkbox("Bring in the data already on this computer (state.json)", value=True) if legacy else False
                keep = st.checkbox("Keep me signed in on this device", value=True, key="keep_new")
                go = st.form_submit_button("Create profile", type="primary", use_container_width=True)
            if go:
                if pw != pw2:
                    st.error("The two passwords don't match.")
                else:
                    try:
                        account = accounts.create(backend, name, pw)
                    except ValueError as e:
                        st.error(str(e))
                    except Exception as e:
                        st.error(f"Couldn't reach where profiles are saved ({type(e).__name__}).")
                    else:
                        st.session_state.import_legacy = bool(bring)
                        enter(account, keep)
                        st.rerun()
            st.caption("Each profile has its own courses, schedule, settings and changes. "
                       "Moving from another computer? Create your profile, then Settings → Profile & data → Restore a backup.")


# The presentation demo plays two real Canvas posts, each on the day it was posted:
#   1. Oct 6, 441 "Quiz in Next Class": one quiz moves, with topics predicted from the syllabus.
#   2. Nov 17, 441 "Final Quizzes 1 & 2": two quizzes added and the final exam cancelled in one post.
SAMPLES = Path(__file__).parent / "samples"
DEMO_PARTS = [
    {"day": date(2026, 10, 6), "time": (13, 30), "post": SAMPLES / "441_quiz3_next_class.txt",
     "what": "a quiz announced for next class"},
    {"day": date(2026, 11, 17), "time": (13, 40), "post": SAMPLES / "heldout" / "ameer-1117.txt",
     "what": "one post with three changes"},
]
DEMO_DAY = DEMO_PARTS[0]["day"]


def demo_part(part: int) -> None:
    """Move the demo to one of its posts: set the date and load the post into Add change."""
    d = DEMO_PARTS[part]
    demo = st.session_state.state
    demo["demo_today"] = d["day"].isoformat()
    S.refresh_estimates(demo)
    st.session_state.demo.update({"part": part, "started": datetime.now().isoformat(),
                                  "hist0": len(demo["data"].get("history", []))})
    st.session_state.pending = S.read_announcement(demo, d["post"].read_text(encoding="utf-8"))
    st.session_state.week_offset = 0
    st.session_state.goto = "Add change"


def start_demo() -> None:
    """Presentation demo on a fresh copy of the course data. Your own state is put aside
    and comes back untouched on Exit demo."""
    real = st.session_state.state
    demo = store.default_state(real["profile"]["name"])
    demo.update({"use_demo_date": True, "demo_today": DEMO_DAY.isoformat(), "personal": real["personal"],
                 "profile": real["profile"], "ui": real.get("ui", {}), "familiarity": real["familiarity"]})
    st.session_state.demo = {"backup": real}
    st.session_state.state = demo
    demo_part(0)


def exit_demo() -> None:
    st.session_state.state = st.session_state.demo["backup"]
    st.session_state.demo = None
    st.session_state.pending = None
    st.session_state.week_offset = 0
    st.session_state.flash = set()


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

if "user" not in st.session_state and not st.session_state.get("signed_out"):
    try:
        remembered = accounts.from_cookie(get_backend(), cookie_value())
    except Exception:
        remembered = None
    if remembered:
        enter(remembered, keep=False)
if "user" not in st.session_state:
    auth_page()
    st.stop()
if st.session_state.get("set_cookie"):
    browser_cookie(st.session_state.pop("set_cookie"))
st.session_state.setdefault("week_offset", 0)
st.session_state.setdefault("pending", None)
st.session_state.setdefault("flash", set())          # events just confirmed: they flash once on the calendar
st.session_state.setdefault("demo", None)
st.session_state.setdefault("nav", "Dashboard")
if st.session_state.get("goto"):                     # a page jump asked for in the previous run
    st.session_state.nav = st.session_state.pop("goto")
if st.session_state.nav not in PAGES:                # e.g. the old Familiarity page (now on Courses)
    st.session_state.nav = "Courses"
state = st.session_state.state
state.setdefault("use_demo_date", False)
appearance = state.setdefault("ui", {"theme": "light", "calendar": "fit"})
if appearance.get("calendar") not in ui.CALENDAR_SIZES:
    appearance["calendar"] = "fit"
st.markdown(ui.css(appearance["theme"]), unsafe_allow_html=True)
clock.MODE = S.pref(state, "clock")                 # 12- or 24-hour times everywhere
today = S.today_of(state)
colors = S.course_colors(state)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    html(ui.brand())
    shown_pages = [x for x in PAGES if x != "Label data" or S.pref(state, "dev_mode") or st.session_state.nav == "Label data"]
    page = st.radio("Navigation", shown_pages, label_visibility="collapsed", key="nav",
                    format_func=lambda p: f":material/{PAGE_ICONS.get(p, 'circle')}: {p}")
    st.markdown("---")
    html('<div class="sp-side-label">Appearance</div>')
    t1, t2, t3 = st.columns(3)
    for col, key, label, ic in ((t1, "light", "Light", "light_mode"), (t2, "dark", "Dark", "dark_mode"),
                                (t3, "auto", "Auto", "desktop_windows")):
        if col.button(label, key=f"theme_{key}", use_container_width=True, icon=f":material/{ic}:",
                      type="primary" if appearance["theme"] == key else "secondary"):
            appearance["theme"] = key
            save()
            st.rerun()
    full_screen_button()
    st.markdown("---")
    if st.session_state.demo:
        if st.button("Exit demo", use_container_width=True, type="primary"):
            exit_demo()
            st.rerun()
    elif st.button("Presentation demo", use_container_width=True,
                   help="Replays Oct 6: the real CMPSC 441 post, the preview, Confirm. Your own data stays as it is."):
        start_demo()
        st.rerun()
    if state.get("timer"):
        html(f'<div class="sp-side-label">Studying: {state["timer"]["label"]}</div>')
    with st.container(key="side_me"):           # stays at the bottom of the sidebar; Sign out sits inside the card
        html(ui.profile_chip(st.session_state.user["name"], get_backend().where))
        if st.button("", key="sign_out", help="Sign out", icon=":material/logout:"):
            sign_out()
            st.rerun()


def now_dt() -> datetime:
    """The demo date (if switched on) with the real clock time; otherwise simply now.
    In the presentation demo the clock starts at 1:30 PM on Oct 6 and runs normally from there."""
    if st.session_state.demo:
        d = DEMO_PARTS[st.session_state.demo.get("part", 0)]
        ran = datetime.now() - datetime.fromisoformat(st.session_state.demo["started"])
        return datetime.combine(d["day"], datetime.min.time()).replace(hour=d["time"][0], minute=d["time"][1]) + ran
    return datetime.combine(today, datetime.now().time())


def demo_step() -> int:
    if st.session_state.pending is not None:
        return 1
    done = len(st.session_state.state["data"].get("history", [])) > st.session_state.demo.get("hist0", 0)
    return 3 if done else 0


@st.fragment(run_every=1)
def timer_panel() -> None:
    """The running study timer, redrawn every second."""
    t = S.timer_status(state, now_dt())
    if not t:
        st.rerun(scope="app")
        return
    card, b1, b2 = st.columns([5, 1, 1], vertical_alignment="center")
    card.markdown(ui.timer_card(t, colors.get(t.get("course"))), unsafe_allow_html=True)
    if b1.button("Finish", type="primary", use_container_width=True, key="timer_finish"):
        st.toast(S.stop_timer(state, now_dt(), finished=True))
        save()
        st.rerun(scope="app")
    if b2.button("Stop", use_container_width=True, key="timer_stop", help="Stop without marking the session done"):
        st.toast(S.stop_timer(state, now_dt(), finished=False))
        save()
        st.rerun(scope="app")


@st.fragment(run_every=60)
def now_panel() -> None:
    """What to do now: free until when, and the study session that fits."""
    n = S.now_card(state, now_dt())
    card, btn = st.columns([5, 1], vertical_alignment="center", gap="medium")
    card.markdown(ui.now_card(n, colors.get((n.get("session") or {}).get("course"))), unsafe_allow_html=True)
    s = n.get("session")
    if s and btn.button("Start studying", type="primary", use_container_width=True, key="now_start",
                        help=f"Starts a {s['length']} timer. Finishing it marks the session done."):
        S.start_timer(state, s, now_dt())
        save()
        st.rerun(scope="app")


def study_panel() -> None:
    if state.get("timer"):
        timer_panel()
    else:
        now_panel()


def shown_days(days: list[date]) -> list[date]:
    """The days drawn on the calendar (weekends can be hidden in Settings)."""
    return days if S.pref(state, "show_weekends") else [d for d in days if d.weekday() < 5]


def calendar_html(days: list[date], show_free: bool, reserved_px: int, now: datetime) -> str:
    days = shown_days(days)
    deadlines = S.week_deadlines(state, days)
    shown = {dl["id"] for day in deadlines.values() for dl in day}
    fresh = st.session_state.flash & shown
    st.session_state.flash -= fresh                   # flash once, not on every minute's redraw
    fixed = tuple(S.pref(state, "cal_range")) if S.pref(state, "cal_hours") == "fixed" else None
    return ui.calendar(days, S.week_blocks(state, days, show_free), deadlines, colors, today,
                       appearance["calendar"], reserved_px=reserved_px, now=now, fresh=fresh, hour_range=fixed)


@st.fragment(run_every=60)
def live_calendar(days: list[date], show_free: bool, reserved_px: int) -> None:
    """The week calendar, redrawn every minute so the "now" line moves (only this part reruns)."""
    html(calendar_html(days, show_free, reserved_px, now_dt()))


@st.fragment(run_every=60)
def dashboard_body(days: list[date]) -> None:
    """Stats, calendar, deadlines and progress for the SAME week and the SAME moment, redrawn together."""
    now = now_dt()
    stats = S.week_stats(state, days, now)
    change_panel()
    if days[0] <= now.date() <= days[-1]:
        repair_panel(now)
    over = S.overload(state, days)
    hidden = st.session_state.setdefault("hide_over", set())
    if (over["full_days"] or over["unplaced_hours"]) and days[0].isoformat() not in hidden:
        with st.container(key="bn_over"):
            w1, w2, w3 = st.columns([5, 1.3, 0.3], vertical_alignment="center")
        if w3.button("", key="over_x", icon=":material/close:", help="Hide for this week"):
            hidden.add(days[0].isoformat())
            st.rerun(scope="app")
        w1.markdown(ui.overload_note(over), unsafe_allow_html=True)
        if over["types"] and w2.button("Start these earlier", key="fix_over", use_container_width=True,
                                       help="Starts " + ", ".join(over["types"]) + " 2 days earlier (Settings → How early to start)."):
            S.start_earlier(state, over["types"])
            save()
            st.rerun(scope="app")
    html(ui.week_bar(S.week_line(state, stats, now), now))
    left, right = st.columns([2.35, 1.25])
    with left:
        html(calendar_html(days, False, 385 + (50 if st.session_state.demo else 0) + st.session_state.get("extra_top", 0), now))
    with right:
        today_panel(now)
        if stats["week_status"] == "current":
            first, title = today, "Upcoming deadlines"
        elif stats["week_status"] == "future":
            first, title = days[0], f"Deadlines from {days[0]:%b %d}"
        else:
            first, title = days[0], f"Deadlines from {days[0]:%b %d}"
        html(ui.side_pair(S.upcoming_deadlines(state, 4, first), stats, now, title))


def repair_panel(now: datetime) -> None:
    """Missed study today -> offer Plan repair. A repaired plan in use -> say so, with Undo."""
    pin = R.active(state)
    if pin:
        with st.container(key="bn_pin"):
            c1, c2, c3 = st.columns([5, 1.1, 1.3], vertical_alignment="center")
        made = datetime.fromisoformat(pin["made"])
        c1.markdown(ui.repair_pin_note(R.STRATEGIES[pin["strategy"]][0], f"{made:%a} {clock.t(f'{made:%H:%M}')}", pin["moved"]),
                    unsafe_allow_html=True)
        if c2.button("Undo", key="pin_undo", use_container_width=True):
            R.undo(state)
            save()
            st.rerun(scope="app")
        if c3.button("Normal plan", key="pin_reset", use_container_width=True, help="Let the scheduler plan as usual again"):
            R.reset(state)
            save()
            st.rerun(scope="app")
        return
    miss = R.missed(state, now)
    hidden = st.session_state.setdefault("hide_repair", set())
    if not miss or now.date().isoformat() in hidden:
        return
    with st.container(key="bn_repair"):
        c1, c2, c3 = st.columns([5, 1.3, 0.3], vertical_alignment="center")
    c1.markdown(ui.repair_banner(len(miss), round(sum(m["minutes"] for m in miss) / 60, 1)), unsafe_allow_html=True)
    if c2.button("Fix my plan", key="go_repair", use_container_width=True, type="primary", icon=":material/build:"):
        st.session_state.goto = "Planning tools"
        st.session_state.pt_tool = "Plan repair"
        st.rerun(scope="app")
    if c3.button("", key="repair_x", icon=":material/close:", help="Not today"):
        hidden.add(now.date().isoformat())
        st.rerun(scope="app")


def change_panel() -> None:
    """After a post is confirmed: what changed, with Show me / Undo / Dismiss."""
    c = st.session_state.get("changed")
    if not c:
        return
    with st.container(key="bn_change"):
        b0, b1, b2, b3 = st.columns([5, 1, 0.9, 0.3], vertical_alignment="center")
    b0.markdown(ui.change_banner(c), unsafe_allow_html=True)
    if c.get("first_date") and b1.button("Show me", key="chg_show", use_container_width=True, type="primary"):
        first = date.fromisoformat(c["first_date"])
        st.session_state.week_offset = ((first - timedelta(days=first.weekday())) - (today - timedelta(days=today.weekday()))).days // 7
        st.session_state.changed = None
        st.rerun(scope="app")
    if b2.button("Undo", key="chg_undo", use_container_width=True, help="Undo everything this post changed"):
        for i in reversed(c["entries"]):
            S.undo_one(state, i)
        st.session_state.changed = None
        save()
        st.rerun(scope="app")
    if b3.button("", key="chg_ok", icon=":material/close:", help="Dismiss"):
        st.session_state.changed = None
        st.rerun(scope="app")


def today_panel(now: datetime) -> None:
    """Today as a checklist timeline: a check box on the left, the item, and Start for what's now or next."""
    a = S.today_agenda(state, now)
    running = (state.get("timer") or {}).get("session")
    with st.container(key="panel_today"):
        html(ui.agenda_head(a, now.date()))
        if not a["items"]:
            html(ui.agenda_empty())
        # free right now: offer the session that fits (the old "Start studying" card, now inside Today)
        if not running and not any(it["kind"] == "study" and it["status"] == "now" and not it["done"] for it in a["items"]):
            n = S.now_card(state, now)
            if n["state"] == "free" and n.get("session"):
                with st.container(key="study_now"):
                    c1, c2 = st.columns([4, 1.4], vertical_alignment="center", gap="small")
                c1.markdown(ui.study_now(n, colors.get(n["session"].get("course"))), unsafe_allow_html=True)
                if c2.button("Start", key="now_start", type="primary", use_container_width=True, icon=":material/play_arrow:",
                             help=f"Starts a {n['session']['length']} timer. Finishing it marks the session done."):
                    S.start_timer(state, n["session"], now)
                    save()
                    st.rerun(scope="app")
        done = set(state["done_sessions"])
        first_study = next((i for i, it in enumerate(a["items"]) if it["kind"] == "study" and not it["done"]
                            and it["status"] not in ("past", "done")), None)
        for k, it in enumerate(a["items"]):
            can_start = k == first_study and not running
            cols = st.columns([0.3, 6, 1.3] if can_start else [0.3, 6], vertical_alignment="center", gap="small")
            cols[1].markdown(ui.agenda_row(it), unsafe_allow_html=True)
            if it["kind"] != "study":
                cols[0].markdown(ui.fake_check(it["status"] == "past"), unsafe_allow_html=True)
                continue
            checked = cols[0].checkbox("Done", value=it["done"], key=f"ag_done_{k}_{it['ids'][0]}",
                                       label_visibility="collapsed", help="Mark this study session done")
            if checked != it["done"]:
                for sid in it["ids"]:
                    (done.add if checked else done.discard)(sid)
                state["done_sessions"] = sorted(done)
                save()
                st.rerun(scope="app")
            if can_start and cols[2].button("Start", key=f"ag_go_{k}", use_container_width=True,
                                            type="primary" if it["status"] == "now" else "secondary",
                                            icon=":material/play_arrow:", help=f"Start a timer for {it['title']}"):
                first = next((s for s in S.plan_week(state, S.week_days(now.date())) if s["id"] == it["ids"][0]), None)
                if first:
                    mins = S._hm(it["end"]) - S._hm(it["start"])
                    S.start_timer(state, {**first, "minutes": mins, "title": f"{it['title']}: {it['sub']}"}, now)
                    save()
                    st.rerun(scope="app")


def display_week(anchor: date) -> list[date]:
    """The 7 days of the week containing `anchor`, starting Monday or Sunday (Settings)."""
    if S.pref(state, "week_start") == "sun":
        sunday = anchor - timedelta(days=(anchor.weekday() + 1) % 7)
        return [sunday + timedelta(days=i) for i in range(7)]
    return S.week_days(anchor)


def week_nav_days() -> list[date]:
    """The 7 days currently shown, without drawing the controls."""
    return display_week(today + timedelta(weeks=st.session_state.week_offset))


def week_nav(key: str) -> list[date]:
    """Previous / Today / Next controls. Returns the 7 days being shown."""
    with st.container(key="wnav"):
        c1, c2, c3, c4, c5 = st.columns([0.45, 0.9, 0.45, 4.2, 2.3], vertical_alignment="center", gap="small")
    if c1.button("", key=f"{key}_prev", help="Previous week", icon=":material/chevron_left:"):
        st.session_state.week_offset -= 1
    if c2.button("Today", key=f"{key}_today"):
        st.session_state.week_offset = 0
    if c3.button("", key=f"{key}_next", help="Next week", icon=":material/chevron_right:"):
        st.session_state.week_offset += 1
    days = display_week(today + timedelta(weeks=st.session_state.week_offset))
    week = state["data"]["semester"]["weeks"]
    number = next((w for w, s in week.items() if s["start"] in {d.isoformat() for d in days}), None)
    c4.markdown(f'<div class="sp-wtitle">{days[0]:%b %d} – {days[6]:%b %d}, {days[6]:%Y} '
                f'<span>· {f"Week {number}" if number else "No classes"}</span></div>', unsafe_allow_html=True)
    sizes = list(ui.CALENDAR_SIZES)
    size_icons = {"fit": ":material/fit_screen:", "compact": ":material/view_agenda:"}
    with c5:
        size = st.segmented_control("Calendar size", sizes, default=appearance.get("calendar", "fit"), key=f"{key}_size",
                                    format_func=lambda k: f"{size_icons.get(k, '')} {ui.CALENDAR_SIZES[k]}",
                                    label_visibility="collapsed") or appearance.get("calendar", "fit")
    if size != appearance.get("calendar"):
        appearance["calendar"] = size
        save()
        st.rerun()
    return days


def session_checklist(sessions: list[dict], key: str) -> None:
    """Tick off finished study sessions (feeds 'plan completion')."""
    if not sessions:
        st.caption("No study sessions planned this week.")
        return
    done = set(state["done_sessions"])
    running = (state.get("timer") or {}).get("session")
    for s in sessions:
        d = date.fromisoformat(s["day"])
        label = f"{d:%a %b} {d.day} · {clock.span(s['start'], s['end'])} · {s['code']} · {s['label']}"
        box, go = st.columns([6, 1], vertical_alignment="center")
        if s["id"] not in done and d >= today:
            if go.button("▶", key=f"{key}_go_{s['id']}", help="Start a study timer for this session",
                         disabled=bool(running)):
                S.start_timer(state, {**s, "title": f"Study for {s['code']} {s['label'].replace('Study: ', '')}"}, now_dt())
                save()
                st.session_state.goto = "Dashboard"
                st.rerun()
        checked = box.checkbox(label, value=s["id"] in done, key=f"{key}_{s['id']}")
        if checked != (s["id"] in done):
            (done.add if checked else done.discard)(s["id"])
            state["done_sessions"] = sorted(done)
            save()
            st.rerun()


if st.session_state.demo:
    part = st.session_state.demo.get("part", 0)
    html(ui.demo_banner(demo_step(), now_dt(), part + 1, len(DEMO_PARTS), DEMO_PARTS[part]["what"]))
    if demo_step() == 3 and part + 1 < len(DEMO_PARTS):
        if st.button(f"Next demo post: {DEMO_PARTS[part + 1]['what']} →", type="primary", key="demo_next"):
            demo_part(part + 1)
            st.rerun()
if page in ("Courses", "My schedule", "Settings") and S.mark_seen(state, page):
    save()                                           # getting-started checklist

# ---------------------------------------------------------------------------
# Planning tools: Plan repair and What-if share one tab; the switch picks which one shows
# ---------------------------------------------------------------------------

if page == "Planning tools":
    html(ui.page_header("Planning tools", "Fix your plan after a change, or test a change before it happens.", "wrench"))
    tools = {"Plan repair": ":material/build: Plan repair", "What-if": ":material/science: What-if"}
    if st.session_state.get("pt_tool") not in tools:
        st.session_state.pt_tool = "Plan repair"
    if hasattr(st, "segmented_control"):
        page = st.segmented_control("Tool", list(tools), format_func=tools.get, key="pt_tool",
                                    label_visibility="collapsed") or st.session_state.get("pt_last", "Plan repair")
        st.session_state.pt_last = page          # clicking the chosen button again keeps it chosen
    else:
        page = st.radio("Tool", list(tools), horizontal=True, key="pt_tool", label_visibility="collapsed")

# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

if page == "Dashboard":
    if not state["data"]["courses"] and not st.session_state.demo:
        e1, e2 = st.columns([5, 1.4], vertical_alignment="center")
        e1.markdown(ui.no_courses(compact=True), unsafe_allow_html=True)
        if e2.button("Upload syllabi", type="primary", key="dash_upload", use_container_width=True, icon=":material/upload_file:"):
            st.session_state.goto = "Courses"
            st.rerun()
    ob = S.onboarding(state)
    show_start = not ob["hidden"] and ob["done"] < len(ob["steps"]) and not st.session_state.demo
    if show_start:
        nxt = next(s for s in ob["steps"] if not s["done"])
        g1, g2, g3 = st.columns([6, 1.3, 0.6], vertical_alignment="center")
        g1.markdown(ui.getting_started(ob), unsafe_allow_html=True)
        if g2.button(f"{nxt['label']} →", key="start_next", use_container_width=True, type="primary"):
            st.session_state.goto = nxt["page"]
            st.rerun()
        if g3.button("Hide", key="start_hide", use_container_width=True, help="Hide the checklist for good"):
            state.setdefault("onboarding", {})["hidden"] = True
            save()
            st.rerun()
    st.session_state.extra_top = 58 if show_start else 0
    if state.get("timer"):
        timer_panel()
    days = week_nav("dash")              # handle ◀ Today ▶ first, so everything below shows the same week
    dashboard_body(days)

# ---------------------------------------------------------------------------
# Plan repair
# ---------------------------------------------------------------------------

elif page == "Plan repair":
    st.caption("Missed a session or something came up? Get a new plan in one click.")
    now = now_dt()

    def when(d: str, a: str, b: str) -> str:
        return f"{date.fromisoformat(d):%a %b %d} {clock.span_short(a, b)}"

    def course_of(cid: str) -> str:
        return S.course_label(state, cid)

    pin = R.active(state)
    if pin:
        with st.container(key="bn_pin"):
            c1, c2, c3 = st.columns([5, 1.1, 1.3], vertical_alignment="center")
        made = datetime.fromisoformat(pin["made"])
        c1.markdown(ui.repair_pin_note(R.STRATEGIES[pin["strategy"]][0], f"{made:%a} {clock.t(f'{made:%H:%M}')}", pin["moved"]),
                    unsafe_allow_html=True)
        if c2.button("Undo", key="rp_undo", use_container_width=True):
            R.undo(state)
            save()
            st.rerun()
        if c3.button("Normal plan", key="rp_reset", use_container_width=True):
            R.reset(state)
            save()
            st.rerun()

    with st.container(key="rp_what"):
        st.markdown("#### What happened?")
        kinds = {"missed": "I missed sessions today", "came_up": "Something came up", "skip": "I can't do a session"}
        miss = R.missed(state, now)
        kind = st.radio("What happened", list(kinds), format_func=kinds.get, horizontal=True, label_visibility="collapsed",
                        index=0 if miss else 1, key="rp_kind")
        came_up, skip, did = None, [], []
        if kind == "missed":
            if not miss:
                st.info("No missed sessions today: everything that already ended is ticked done.")
            else:
                st.caption("Untick any session you actually did; it will be marked done instead of moved.")
                for m in miss:
                    if not st.checkbox(f"{clock.span_short(m['start'], m['end'])} · {m['code']} · {m['label']}", value=True,
                                       key=f"rp_m_{m['id']}"):
                        did.append(m["id"])
        elif kind == "came_up":
            c1, c2, c3, c4 = st.columns([1.3, 1, 1, 1.6])
            d = c1.date_input("Day", value=now.date(), min_value=now.date(), max_value=R.horizon(now.date())[-1], key="rp_day")
            t1 = c2.time_input("From", value=datetime.strptime("14:00", "%H:%M").time(), step=900, key="rp_t1")
            t2 = c3.time_input("To", value=datetime.strptime("18:00", "%H:%M").time(), step=900, key="rp_t2")
            label = c4.text_input("What", value="Extra work shift", key="rp_lbl")
            if t2 <= t1:
                st.warning("The end time must be after the start time.")
            else:
                came_up = {"date": d.isoformat(), "start": f"{t1:%H:%M}", "end": f"{t2:%H:%M}", "label": label or "Busy"}
        else:
            ups = R.upcoming(state, now)
            names = {u["id"]: f"{when(u['day'], u['start'], u['end'])} · {u['code']} · {u['label']}" for u in ups}
            skip = st.multiselect("Sessions you can't do", list(names), format_func=names.get, key="rp_skip",
                                  placeholder="Pick one or more upcoming sessions")
        ready = (kind == "missed" and miss and len(did) < len(miss)) or came_up is not None or bool(skip)
        if st.button("Find a new plan", type="primary", disabled=not ready, icon=":material/auto_fix_high:", key="rp_go"):
            if did:
                state["done_sessions"] = sorted(set(state["done_sessions"]) | set(did))
                save()
            with st.spinner("Solving the changed schedule three ways…"):
                st.session_state.repair = R.propose(state, now, came_up, skip)
            st.session_state.repair_pick = st.session_state.repair["suggest"]

    prop = st.session_state.get("repair")
    if prop:
        st.markdown("#### Choose a recovery plan")
        st.caption("Each option is the same changed problem solved by a different search method. Nothing changes until you confirm.")
        cols = st.columns(3)
        for col, key in zip(cols, R.STRATEGIES):
            name, desc, method = R.STRATEGIES[key]
            opt = prop["options"][key]
            gone = [f"{when(g['day'], g['start'], g['end'])} · {g['code']}" for g in opt["gone"]]
            added = [f"{when(a['day'], a['start'], a['end'])} · {course_of(a['course'])}" for a in opt["added"]]
            with col:
                html(ui.repair_card(name, desc, method, opt, gone, added, key == prop["suggest"],
                                    key == st.session_state.get("repair_pick")))
                if st.button("Choose" if key != st.session_state.get("repair_pick") else "Chosen ✓", key=f"rp_pick_{key}",
                             use_container_width=True, type="secondary" if key != st.session_state.get("repair_pick") else "primary"):
                    st.session_state.repair_pick = key
                    st.rerun()
        a1, a2, _ = st.columns([1.4, 1, 4])
        pick = st.session_state.get("repair_pick", prop["suggest"])
        if a1.button(f"Use “{R.STRATEGIES[pick][0]}”", type="primary", key="rp_apply", use_container_width=True,
                     icon=":material/check:"):
            R.apply(state, prop, pick)
            save()
            st.session_state.repair = None
            st.session_state.goto = "Dashboard"
            st.toast("Plan repaired. Undo is on the dashboard.")
            st.rerun()
        if a2.button("Cancel", key="rp_cancel", use_container_width=True):
            st.session_state.repair = None
            st.rerun()

# ---------------------------------------------------------------------------
# What-if
# ---------------------------------------------------------------------------

elif page == "What-if":
    st.caption("Try a change and see what it does to your study plan. Nothing is saved.")
    now = now_dt()
    first, last = W.horizon(now.date())
    span = [first + timedelta(days=i) for i in range((last - first).days + 1)]
    day_name = lambda d: f"{d:%a %b %d}"
    left, right = st.columns([1, 1.7], gap="large")
    with left, st.container(key="wi_box"):
        st.markdown("#### What if…")
        extra = st.slider("I work extra hours", 0, 20, 0, step=1, format="%d h", key="wi_extra")
        work_days = []
        if extra:
            work_days = st.multiselect("On these days", span, default=[d for d in span if d.weekday() in (4, 5)][:2],
                                       format_func=day_name, key="wi_wdays")
        off = st.multiselect("I take these days off", span, format_func=day_name, key="wi_off")
        cur = float(state["prefs"].get("daily_max_hours", 6))
        dmax = st.slider("Most study in one day", 2.0, 10.0, cur, step=0.5, format="%.1f h", key="wi_max")
        earlier = st.select_slider("Start every deadline earlier", [0, 1, 2, 3, 5, 7], value=0,
                                   format_func=lambda x: "no change" if not x else f"+{x} day{'s' if x > 1 else ''}", key="wi_early")
        evs = W.movable_events(state, now.date())
        names = {e["id"]: f"{S.course_code(state, e['course'])} {e['title']} ({date.fromisoformat(e['date']):%a %b %d})" for e in evs}
        mv = st.selectbox("A deadline moves", [""] + list(names), format_func=lambda k: names.get(k, "no change"), key="wi_ev")
        move = None
        if mv:
            new_day = st.date_input("…to", value=date.fromisoformat(next(e["date"] for e in evs if e["id"] == mv)) - timedelta(days=2),
                                    min_value=now.date() + timedelta(days=1), key="wi_new")
            move = (mv, new_day)
        go = st.button("Run what-if", type="primary", icon=":material/science:", use_container_width=True, key="wi_go")
    with right:
        if go:
            with st.spinner("Planning your next two weeks twice…"):
                st.session_state.whatif = W.run(state, now, extra, work_days, off, dmax if dmax != cur else None, earlier, move)
        r = st.session_state.get("whatif")
        if r:
            html(ui.whatif_result(r, {c["id"]: S.course_label(state, c["id"]) for c in state["data"]["courses"]}))
            if r.get("moved"):
                st.caption(f"Simulated: {r['moved']['title']} moved to {date.fromisoformat(r['moved']['to']):%a %b %d}.")
        else:
            st.info("Pick a change on the left and press **Run what-if**. Ideas: work 8 more hours this weekend, "
                    "take Friday off, cap study at 4 h a day, or move an exam two days earlier.")

# ---------------------------------------------------------------------------
# Week plan
# ---------------------------------------------------------------------------

elif page == "Week plan":
    html(ui.page_header("Week plan", "Your classes, commitments and planned study sessions.", "week"))
    days = week_nav("week")
    stats = S.week_stats(state, days, now_dt())
    html(ui.week_bar(S.week_line(state, stats, now_dt()), now_dt()))
    left, right = st.columns([2.5, 1.15])
    with right, st.container(key="wp_side"):
        f1, f2 = st.columns([1, 1], vertical_alignment="center")
        show_free = f1.toggle("Show free time", value=True)
        with f2.popover("Add to calendar", use_container_width=True):
            st.markdown("**Export to your calendar**")
            with_study = st.toggle("Include study sessions", value=True, key="ics_study")
            st.download_button("Download .ics file", data=S.export_ics(state, study=with_study),
                               file_name="syllaplan.ics", mime="text/calendar", type="primary", use_container_width=True)
            st.caption("Everything from today to finals, with a reminder the day before each deadline. "
                       "Google Calendar: Settings → Import & export → Import. Apple Calendar: open the file. "
                       "Export again after a change: the same items are updated, not doubled.")
        tab_sessions, tab_details = st.tabs(["Study sessions", "Deadline details"])
        with tab_sessions:
            st.caption("Tick sessions you finished; this feeds plan completion.")
            with st.container(key="panel_week_sessions"):
                session_checklist(S.plan_week(state, days), "week")
        with tab_details:
            options = S.week_event_options(state, days)
            if not options:
                st.caption("Nothing is due this week.")
            else:
                labels = {o["id"]: o["label"] for o in options}
                eid = st.selectbox("Deadline", list(labels), format_func=labels.get, key="detail_pick",
                                   label_visibility="collapsed")
                d = S.event_details(state, eid)
                with st.container(key="panel_week_details"):
                    html(ui.event_details(d, colors[d["course"]]))
                    if d["unsure"] and st.button("It's right, remove Double-check", key=f"ok_{eid}"):
                        S.looks_right(state, eid)
                        save()
                        st.rerun()
    with left:
        live_calendar(days, show_free, 250)

# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------

elif page == "Courses":
    html(ui.page_header("Courses", "What was read from your syllabi, and how well you already know each course.", "book"))
    def upload_box() -> None:
        files = st.file_uploader("Upload syllabi", accept_multiple_files=True, type=["pdf", "docx", "txt"],
                                 label_visibility="collapsed", key=f"syl_up_{st.session_state.get('syl_round', 0)}")
        reads = st.session_state.setdefault("syl_reads", {})
        for f in files or []:
            k = f"{f.name}:{f.size}"
            if k not in reads:
                with st.spinner(f"Reading {f.name}…"):
                    reads[k] = {"file": f.name, **SI.read_upload(state, f.name, f.getvalue())}
        shown = [reads[f"{f.name}:{f.size}"] for f in files or []]
        ready = [r for r in shown if r["status"] == "ready"]
        for k, r in enumerate(shown):
            if r["status"] == "failed":
                st.warning(f"**{r['file']}**: {r['note']}")
                continue
            sm = SI.summary(r["course"])
            c1, c2 = st.columns([5, 1.3], vertical_alignment="center")
            c1.markdown(ui.syllabus_found(r["file"], sm, r["note"], r["status"] == "duplicate"), unsafe_allow_html=True)
            if r["status"] == "ready":
                if c2.button(f"Add {sm['code']}", key=f"syl_add_{k}", type="primary", use_container_width=True,
                             icon=":material/add:"):
                    SI.add_course(state, r["course"])
                    save()
                    r["status"] = "duplicate"
                    st.rerun()
                if r.get("alt") and c2.button("Extractor's version", key=f"syl_alt_{k}", use_container_width=True,
                                              help="Add what the syllabus extractor read instead of the checked data"):
                    SI.add_course(state, r["alt"])
                    save()
                    r["status"] = "duplicate"
                    st.rerun()
        if len(ready) > 1 and st.button(f"Add all {len(ready)} courses", type="primary", key="syl_add_all",
                                        icon=":material/playlist_add:"):
            for r in ready:
                SI.add_course(state, r["course"])
                r["status"] = "duplicate"
            save()
            st.rerun()

    if not state["data"]["courses"]:
        html(ui.no_courses())
        with st.container(key="syl_box"):
            upload_box()
        st.stop()
    with st.container(key="syl_box"):
        html(ui.add_course_head(len(state["data"]["courses"])))
        upload_box()

    rd = RD.course_readiness(state, now_dt())
    html(ui.readiness_head(rd))
    colors = S.course_colors(state)
    sel = st.session_state.get("rd_sel")
    if sel not in {c["course"] for c in rd["courses"] if c["events"]}:
        sel = None
    per_row = 5
    for r0 in range(0, len(rd["courses"]), per_row):
        row = rd["courses"][r0:r0 + per_row]
        for col, c in zip(st.columns(per_row), row):
            look = "" if sel is None else ("sel" if c["course"] == sel else "dim")
            with col, st.container(key=f"rdc_{c['course']}"):
                html(ui.readiness_card(c, colors, look))
                if c["events"] and st.button("Details", key=f"rdb_{c['course']}",
                                             help=f"Why {c['label']} is at {c['score']}%"):
                    st.session_state.rd_sel = None if sel == c["course"] else c["course"]
                    st.rerun()
    html(ui.readiness_note())
    if sel:
        html(ui.readiness_panel(next(c for c in rd["courses"] if c["course"] == sel)))
    elif any(c["events"] for c in rd["courses"]):
        html('<div class="sp-rdpick">Click a course to see why it has that score and what would raise it.</div>')

    overview = S.course_overview(state)
    levels = list(FAMILIARITY)
    changed = False
    for col, c in zip(st.columns(len(overview)), overview):
        with col:
            html(ui.course_card(c))
            now_level = min(levels, key=lambda v: abs(v - c["familiarity"]))
            level = st.select_slider("How well do you know it?", levels, value=now_level, format_func=FAMILIARITY.get,
                                     key=f"fam_{c['id']}", help="Familiar courses get less study time.")
            changed |= S.set_familiarity(state, c["id"], level)
            st.caption(f"Study time ×{S.familiarity_multipliers(state)[c['id']]}")
            nick = st.text_input("Nickname (optional)", value=S.nickname(state, c["id"]), key=f"nick_{c['id']}", max_chars=12,
                                 placeholder="e.g. AI",
                                 help="Added after the course name everywhere, e.g. “CMPSC 441 · AI”. Leave empty to show just the course name.")
            if nick.strip() != S.nickname(state, c["id"]):
                names = dict(S.pref(state, "nicknames"))
                names[c["id"]] = nick.strip()
                state["prefs"]["nicknames"] = names
                changed = True
            with st.popover("Remove course", icon=":material/delete:", use_container_width=True):
                st.caption(f"Removes {c['code']} and its deadlines and study sessions. Posts you applied to it are lost too.")
                if st.button(f"Remove {c['code']}", key=f"rm_{c['id']}", type="primary"):
                    SI.remove_course(state, c["id"])
                    save()
                    st.rerun()
    if changed:
        save()

    courses = state["data"]["courses"]
    names = {c["id"]: c["code"] for c in courses}
    if hasattr(st, "segmented_control"):
        cid = st.segmented_control("Course details", list(names), format_func=names.get, default=list(names)[0],
                                   key="course_pick", label_visibility="collapsed") or list(names)[0]
    else:
        cid = st.radio("Course details", list(names), format_func=names.get, horizontal=True, key="course_pick",
                       label_visibility="collapsed")
    course = next(c for c in courses if c["id"] == cid)
    card = next(c for c in overview if c["id"] == cid)
    tl_col, info_col = st.columns([1.6, 1], gap="large")
    with tl_col:
        with st.container(key="panel_course_tl"):
            html(ui.course_timeline(S.course_timeline(state, cid), colors[cid]))
    with info_col:
        t_w, t_t, t_all = st.tabs(["Grade weights", "Topic schedule", "Everything extracted"])
        with t_w:
            with st.container(key="panel_course_info"):
                html(ui.grade_weights(card["grading"], colors[cid]))
                if course.get("instructor"):
                    st.caption(f"Instructor: {course['instructor']}")
        with t_t:
            rows = [{"When": t.get("date") or (f"Week {t['week']}" if t.get("week") else f"#{t.get('order', '')}"),
                     "Topic": t["topic"]} for t in course["schedule"]]
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, height=300)
        with t_all:
            df = pd.DataFrame(S.events_table(state, cid))
            st.dataframe(df, hide_index=True, use_container_width=True, height=300,
                         column_config={"Source": st.column_config.TextColumn(width="large")})
            st.caption("“Needs confirmation” = the syllabus gives only a week or no date. Confirm it in Add change.")

# ---------------------------------------------------------------------------
# Add change
# ---------------------------------------------------------------------------

elif page == "Add change":
    html(ui.page_header("Add a change", "Paste a Canvas announcement or email, or type what your professor said in class.", "plus"))
    if not state["data"]["courses"]:
        html(ui.no_courses(compact=True))
        if st.button("Upload syllabi", type="primary", key="ac_upload", icon=":material/upload_file:"):
            st.session_state.goto = "Courses"
            st.rerun()
        st.stop()
    main, side = st.columns([1.8, 1])

    with main:
        tab_text, tab_quick = st.tabs(["Paste or type", "Heard it in class"])
        with tab_text:
            with st.form("announce", clear_on_submit=False):
                text = st.text_area("Announcement", height=110,
                                    placeholder="Quiz next class on genetic algorithms and CSPs\n\n"
                                                "…or paste the whole Canvas post, including the “Posted …” line")
                if st.form_submit_button("Read announcement", type="primary") and text.strip():
                    st.session_state.pending = S.read_announcement(state, text)
        with tab_quick:
            st.caption("For quizzes announced out loud. Pick what you heard; topics come from the syllabus schedule.")
            courses = state["data"]["courses"]
            q1, q2 = st.columns(2)
            q_course = q1.selectbox("Course", [c["id"] for c in courses], format_func=lambda x: S.course_code(state, x),
                                    key="q_course")
            q_type = q2.selectbox("What", ["quiz", "exam", "final_exam", "presentation", "project_deliverable"],
                                  format_func=lambda x: S.TYPE_LABELS.get(x, x), key="q_type")
            nxt = S.next_class(state, q_course)
            when_choice = st.radio("When", ["Next class", "Pick a date"], horizontal=True, key="q_when",
                                   captions=[f"{nxt:%a %b %d}" if nxt else "no upcoming class", ""])
            q_date = nxt if when_choice == "Next class" else st.date_input("Date", value=nxt or today, key="q_date")
            q_topics = st.multiselect("Topics (from the syllabus)", S.course_topics(state, q_course), key="q_topics")
            q_note = st.text_input("Anything else? (optional)", key="q_note")
            if st.button("Preview change", key="q_go", disabled=q_date is None):
                st.session_state.pending = S.quick_item(state, q_course, q_type, q_date, q_topics, q_note)

        reading = st.session_state.pending
        result_panel = st.container(key="panel_add_result")
        if reading is not None:
            with result_panel:
              titles = {e["id"]: e["title"] for c in state["data"]["courses"] for e in c["events"]}
              if reading.mode not in ("short", "quick"):
                  html(ui.post_header(reading.author, reading.posted,
                                      S.course_code(state, reading.course) if reading.course else None,
                                      reading.course_reason, len(reading.items)))
              for w in reading.warnings:
                  st.info(w)

              # Course unknown: ask once for the whole post.
              if not reading.course:
                  cid = st.selectbox("Which course is this for?", [""] + [c["id"] for c in state["data"]["courses"]],
                                     format_func=lambda x: "Choose a course" if not x else S.course_code(state, x))
                  if cid:
                      st.session_state.pending = S.read_announcement(state, reading.text, cid)
                      st.rerun()

              for i, item in enumerate(reading.items):
                  st.write("")
                  if item.kind == "class_change":
                      html(ui.class_change_card(item.summary(state["data"]), item.evidence[0]))
                  else:
                      r = item.result
                      sentence = r.confirmation(state["data"]).rstrip("?").strip()
                      ok = r.confidence >= S.pref(state, "unsure_below") and not r.questions
                      html(ui.change_card(sentence, ok, colors.get(r.course), [] if "topics:" in sentence else r.topics,
                                          "" if ok else "Syllentra wasn't sure how it read this. Check the date and course."))
                      with st.expander("How it was read"):
                          html(ui.interpretation(S.result_dict(r), S.course_code(state, r.course) if r.course else None,
                                                 titles.get(r.matched_event), colors.get(r.course)))
                          if reading.mode not in ("short", "quick"):
                              html(ui.evidence_note(item.evidence))
                      # "Which one do you mean?" answered with a dropdown instead of retyping.
                      if r.course and r.event_type and not r.matched_event and r.intent in ("move", "cancel"):
                          options = S.link_candidates(state, r)
                          if options:
                              pick = st.selectbox(f"Which {r.event_type.replace('_', ' ')} do you mean?",
                                                  [""] + [o["id"] for o in options], key=f"pick_{i}",
                                                  format_func=lambda x, o=options: "Choose one" if not x else
                                                  next(v["label"] for v in o if v["id"] == x))
                              if pick:
                                  S.choose_event(state, r, pick)
                                  st.rerun()
                      # No topics announced: offer the syllabus prediction.
                      if not r.topics and r.course and r.date and r.event_type in ("quiz", "exam", "final_exam"):
                          pred = S.predicted_topics_for(state, r.course, date.fromisoformat(r.date), r.event_type,
                                                        r.matched_event)
                          if pred:
                              st.info(f"Probably covers ({pred['basis']}): " + "; ".join(pred["topics"]))
                              if st.button("Use these topics", key=f"pred_{i}"):
                                  r.topics.extend(pred["topics"])
                                  r.details["topics_predicted"] = True
                                  st.rerun()
                      for q in r.questions:
                          if not q.startswith(("Which course", "I couldn't find")):
                              st.warning(q)
                      for w in r.warnings:
                          st.info(w)
                  ready = S.item_ready(item)
                  item.selected = st.checkbox("Include this change" if ready else "Needs an answer above first",
                                              value=item.selected and ready, disabled=not ready, key=f"sel_{i}")

              # What the language model saw: every word tagged (rules + HMM).
              if reading.mode != "quick":
                  tags = S.tag_text(state, reading.text)
                  if reading.mode == "short":
                      with st.expander("How the AI read it (word tags)"):
                          html(ui.tagged_text(tags["words"], tags["combined"]))
                      item = reading.items[0]
                      if item.kind == "assessment" and not item.result.topics:
                          for phrase in S.hmm_topic_suggestions(state, reading.text, item.result.topics):
                              if st.button(f"The HMM thinks “{phrase}” is a topic. Add it?", key=f"sugg_{phrase}"):
                                  item.result.topics.append(phrase)
                                  st.rerun()
                  else:
                      with st.expander("How the AI read the post (word tags)"):
                          html(ui.tagged_text(tags["words"], tags["combined"]))
                  if S.pref(state, "dev_mode"):
                    with st.expander("Rules vs. HMM, word by word"):
                        st.dataframe(pd.DataFrame({"Word": tags["words"], "Rules": tags["rules"], "HMM": tags["hmm"],
                                                   "HMM sure": tags["confidence"], "Used": tags["combined"]}),
                                     hide_index=True, use_container_width=True)

            chosen = [it for it in reading.items if it.selected and S.item_ready(it)]
            b1, b2 = st.columns(2)
            label = "Confirm change" if len(reading.items) == 1 else f"Apply {len(chosen)} selected"
            if b1.button(label, type="primary", disabled=not chosen, use_container_width=True):
                before = len(state["data"].get("history", []))
                plan_before = S.plan_snapshot(state)
                for it in chosen:
                    st.toast(S.apply_item(state, it, reading.title or reading.text[:120]))
                st.session_state.flash |= {h["event"] for h in state["data"].get("history", [])[before:] if h.get("event")}
                st.session_state.changed = S.change_summary(state, before, plan_before)
                if not st.session_state.demo:
                    st.session_state.goto = "Dashboard"
                if st.session_state.demo:
                    st.session_state.goto = "Dashboard"            # demo: go see the change on the calendar
                    new = [h for h in state["data"].get("history", [])[before:] if h.get("event")]
                    ev = next((e for c in state["data"]["courses"] for e in c["events"]
                               if new and e["id"] == new[0]["event"] and e.get("date")), None)
                    if ev:
                        first = date.fromisoformat(ev["date"])
                        st.session_state.week_offset = ((first - timedelta(days=first.weekday()))
                                                        - (today - timedelta(days=today.weekday()))).days // 7
                st.session_state.pending = None
                save()
                st.rerun()
            if b2.button("Discard", use_container_width=True):
                st.session_state.pending = None
                st.rerun()

    with side:
        reading = st.session_state.pending
        ready = [it for it in reading.items if it.selected and S.item_ready(it)] if reading is not None else []
        if ready:
            with st.container(key="panel_preview"):
                html(ui.change_preview(S.preview_items(state, ready), colors))
            history_box = st.expander("Change history")
        elif reading is not None:
            st.info("Answer the questions on the left and your week will show here before anything changes.")
            history_box = st.expander("Change history")
        else:
            history_box = st.container(key="panel_history")
        with history_box:
            entries = S.history(state)[:12]
            if not entries:
                html(ui.history_list([]))
            else:
                html('<div class="sp-card" style="padding-bottom:4px"><h3>Change history</h3></div>')
                for h in entries:
                    row, btn = st.columns([5, 1], vertical_alignment="center")
                    row.markdown(ui.history_item(h, next((colors[c] for c in colors if (h.get("event") or "").startswith(c)), None)), unsafe_allow_html=True)
                    if btn.button("Undo", key=f"undo_{h['index']}", disabled=bool(h["blocked"]),
                                  help=h["blocked"] or "Undo just this change; later changes stay"):
                        st.toast(S.undo_one(state, h["index"]) or "Couldn't undo that change")
                        save()
                        st.rerun()

# ---------------------------------------------------------------------------
# My schedule
# ---------------------------------------------------------------------------

elif page == "My schedule":
    html(ui.page_header("My schedule", "Work, practice, commute: study sessions are planned around these. Classes come from your syllabi.", "clock"))
    personal = state["personal"]
    TYPES = ["Work", "Personal", "Sport", "Commute"]
    ss = st.session_state
    ss.setdefault("c_label", ""); ss.setdefault("c_days", []); ss.setdefault("c_type", "Personal")
    ss.setdefault("c_start", datetime.strptime("17:00", "%H:%M").time())
    ss.setdefault("c_end", datetime.strptime("18:00", "%H:%M").time())
    ss.setdefault("editing", None)

    def fill(item: dict, index: int | None = None) -> None:
        ss.c_label, ss.c_days, ss.c_type = item["label"], list(item["days"]), item.get("type", "Personal")
        ss.c_start = datetime.strptime(item["start"], "%H:%M").time()
        ss.c_end = datetime.strptime(item["end"], "%H:%M").time()
        ss.editing = index

    def clear() -> None:
        fill({"label": "", "days": [], "type": "Personal", "start": "17:00", "end": "18:00"})

    def save_item() -> None:
        if not ss.c_label.strip() or not ss.c_days or ss.c_start >= ss.c_end:
            ss.sched_msg = "Add a name, at least one day, and an end time after the start time."
            return
        item = {"label": ss.c_label.strip(), "days": [d for d in DAY_CODES if d in ss.c_days],
                "start": f"{ss.c_start:%H:%M}", "end": f"{ss.c_end:%H:%M}", "type": ss.c_type}
        if ss.editing is not None and ss.editing < len(personal):
            personal[ss.editing] = item
        else:
            personal.append(item)
        save()
        ss.sched_msg = None
        clear()

    def delete(i: int) -> None:
        personal.pop(i)
        save()
        clear()

    clashes = {i for i, p in enumerate(personal) if S.schedule_conflicts(state, p)}
    grid, side = st.columns([1.75, 1], gap="large")
    with grid:
        html(ui.schedule_grid(S.schedule_week(state), clashes))
    with side:
        with st.container(key="panel_schedule_side"):
            editing = ss.editing is not None and ss.editing < len(personal)
            html(f'<div class="sp-set-h"><div><b>{"Edit commitment" if editing else "Add a commitment"}</b>'
                 f'<span>{"Change it and save." if editing else "Start from a preset or type your own."}</span></div></div>')
            if not editing:
                pcols = st.columns(len(S.SCHEDULE_PRESETS))
                for pc, (name, item) in zip(pcols, S.SCHEDULE_PRESETS.items()):
                    pc.button(name, key=f"preset_{name}", on_click=fill, args=(item,), use_container_width=True)
            st.text_input("What", key="c_label", placeholder="e.g. Work shift")
            st.multiselect("Days", DAY_CODES, key="c_days",
                           format_func=lambda d: {"MO": "Mon", "TU": "Tue", "WE": "Wed", "TH": "Thu", "FR": "Fri",
                                                  "SA": "Sat", "SU": "Sun"}[d])
            t1, t2, t3 = st.columns(3)
            t1.time_input("From", key="c_start", step=900)
            t2.time_input("To", key="c_end", step=900)
            t3.selectbox("Type", TYPES, key="c_type")
            b1, b2 = st.columns(2)
            b1.button("Save changes" if editing else "Add", type="primary", on_click=save_item, use_container_width=True,
                      key="c_save")
            if editing:
                b2.button("Cancel", on_click=clear, use_container_width=True, key="c_cancel")
            if ss.get("sched_msg"):
                st.error(ss.sched_msg)

            st.markdown("**Your commitments**")
            if not personal:
                st.caption("Nothing yet. Add your work shifts, practice or commute above.")
            short = {"MO": "Mon", "TU": "Tue", "WE": "Wed", "TH": "Thu", "FR": "Fri", "SA": "Sat", "SU": "Sun"}
            for i, p in enumerate(personal):
                r1, r2, r3 = st.columns([4, 1, 1.2], vertical_alignment="center")
                r1.markdown(f"**{p['label']}** · {', '.join(short[d] for d in p['days'])} · {p['start']}–{p['end']}")
                r2.button("Edit", key=f"edit_{i}", on_click=fill, args=(p, i), use_container_width=True)
                r3.button("Delete", key=f"del_{i}", on_click=delete, args=(i,), use_container_width=True)
                for c in S.schedule_conflicts(state, p):
                    st.warning(f"Overlaps {c}.")

# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

elif page == "Analytics":
    head, pick = st.columns([3, 2], vertical_alignment="bottom")
    with head:
        html(ui.page_header("Your semester at a glance", "Every week of the term, course by course. Hover a cell to see what is due.", "bars"))
    metrics = list(S.HEAT_METRICS)
    metric = pick.radio("Show", metrics, format_func=S.HEAT_METRICS.get, horizontal=True, key="heat_metric",
                        label_visibility="collapsed")
    heat = S.semester_heatmap(state, metric)
    html(ui.semester_heatmap(heat))
    st.write("")
    sem = state["data"]["semester"]
    start = date.fromisoformat(sem["start"])
    sessions = [s_ for w in range(0, 17) for s_ in S.plan_week(state, S.week_days(start + timedelta(weeks=w)))]
    done = sum(s_["done"] for s_ in sessions)
    extra = [{"kind": "study", "label": "Study sessions done", "title": f"{done} of {len(sessions)}",
              "text": f"{sum(s_['minutes'] for s_ in sessions) / 60:.0f} h planned this semester"}] if sessions else []
    html(ui.heat_picks(heat["picks"], extra))


# ---------------------------------------------------------------------------
# Label data (training data for the HMM)
# ---------------------------------------------------------------------------

elif page == "Label data":
    html(ui.page_header("Label announcements", "Tag each word so the HMM can learn. Tags are pre-filled by the current model: fix the wrong ones, then save.", "tag"))
    rows = S.labeled_rows()
    queue = [q for q in S.unlabeled_sentences() if f"{q[0]}: {q[1]}" not in st.session_state.get("lab_skipped", set())]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Labeled sentences", len(rows))
    c2.metric("Labeled words", sum(len(r["tokens"]) for r in rows))
    c3.metric("Sources", len({r["group"] for r in rows}))
    c4.metric("Waiting in queue", len(queue))
    st.progress(min(len(rows) / S.LABEL_GOAL, 1.0), text=f"{len(rows)} of {S.LABEL_GOAL} sentences (goal)")
    with st.expander("Labeling rules (keep labels consistent)"):
        st.markdown((Path(__file__).parent / "LABELING_GUIDE.md").read_text(encoding="utf-8"))

    lab_left, lab_right = st.columns([1.3, 1], gap="large")
    lab_left = lab_left.container(key="panel_label_left")
    lab_right = lab_right.container(key="panel_label_right")
    options = ["Type my own"] + [f"{src}: {s}" for src, s in queue]
    pick = lab_left.selectbox("Sentence to label", options, index=1 if len(options) > 1 else 0, key="lab_pick")
    if pick == "Type my own":
        text = lab_left.text_input("Sentence", key="lab_text", placeholder="Quiz next class on hash tables")
        group = lab_left.text_input("Source name (one name per post or message)", value="typed", key="lab_group")
    else:
        src, text = next((s, t) for s, t in queue if f"{s}: {t}" == pick)
        group = src

    if text.strip():
        tags = S.tag_text(state, text)
        with lab_left:
            html(ui.tagged_text(tags["words"], tags["combined"], "Current guess"))
        edited = lab_right.data_editor(
            pd.DataFrame({"Word": tags["words"], "Tag": tags["combined"]}),
            column_config={"Word": st.column_config.TextColumn(disabled=True),
                           "Tag": st.column_config.SelectboxColumn(options=["O", "COURSE", "TYPE", "DATE", "TIME", "TOPIC"],
                                                                   required=True)},
            hide_index=True, use_container_width=True, key=f"lab_edit_{text}", height=360)
        who = lab_left.text_input("Labeled by", value=state["profile"]["name"], key="lab_who")
        b1, b2, b3 = lab_left.columns(3)
        if b1.button("Save label", type="primary", use_container_width=True):
            n = S.save_label(text, tags["words"], list(edited["Tag"]), group.strip() or "typed", who)
            st.session_state.pop("lab_pick", None)          # move on to the next sentence
            st.toast(f"Saved. {n} labeled sentences; the HMM was retrained.")
            st.rerun()
        if b2.button("Nothing to tag (all O)", use_container_width=True,
                     help="For policy sentences and greetings: saves every word as O."):
            n = S.save_all_o(text, tags["words"], group.strip() or "typed", who)
            st.session_state.pop("lab_pick", None)
            st.toast(f"Saved as all O. {n} labeled sentences.")
            st.rerun()
        if pick != "Type my own" and b3.button("Skip for now", use_container_width=True):
            st.session_state.setdefault("lab_skipped", set()).add(pick)
            st.session_state.pop("lab_pick", None)
            st.rerun()

    eval_box = st.expander("Compare rules and HMM (leave-one-source-out: always tested on a post it never trained on)")
    if eval_box.button("Run evaluation"):
        res = S.evaluate_taggers(state)
        table = []
        for tag in ["COURSE", "TYPE", "DATE", "TIME", "TOPIC", "ALL"]:
            table.append({"Tag": tag, **{name: f"{res[name][tag]['f1']:.0%}" for name in ("Rules", "HMM", "Rules + HMM")},
                          "Spans": res["Rules"][tag]["n"]})
        eval_box.dataframe(pd.DataFrame(table), hide_index=True, use_container_width=True)
        eval_box.caption(f"{res['sentences']} sentences from {res['sources']} sources. "
                   "The rules were written while looking at these sentences, so their score is optimistic.")


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

elif page == "Settings":
    html(ui.page_header("Settings", "Changes save as you make them.", "gear"))
    p = state["prefs"]
    changed = []

    def segmented(label: str, options: list, names: dict, current, key: str, **kw):
        """Button-style choice (falls back to a radio on older Streamlit)."""
        if hasattr(st, "segmented_control"):
            pick = st.segmented_control(label, options, format_func=names.get, default=current, key=key,
                                        selection_mode="single", **kw)
            return current if pick is None else pick
        return st.radio(label, options, index=options.index(current), format_func=names.get, horizontal=True, key=key, **kw)

    def as_time(text: str):
        return datetime.strptime(text, "%H:%M").time()

    def setp(key: str, value, label: str) -> None:
        """Save one setting if it changed."""
        if S.pref(state, key) != value:
            p[key] = value
            changed.append(label)

    WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    tab_plan, tab_due, tab_look, tab_me = st.tabs(["Study plan", "Deadlines", "Calendar & display", "Profile & data"])

    # --- Study plan ---------------------------------------------------------
    with tab_plan:
        left, right = st.columns([1.25, 1], gap="large")
        with left:
            with st.container(key="setcard_study"):
                html(ui.settings_head("clock", "Study hours", "When Syllentra may put study sessions in your week."))
                c1, c2 = st.columns(2)
                day_start = c1.time_input("Earliest study time", value=as_time(p["day_start"]), step=900, key="set_day_start")
                day_end = c2.time_input("Latest study time", value=as_time(p["day_end"]), step=900, key="set_day_end")
                min_slot = c1.slider("Shortest useful slot", 15, 90, p["min_slot_minutes"], 15, format="%d min",
                                     help="Gaps shorter than this aren't used for studying.", key="set_min_slot")
                buffer = c2.slider("Break around classes", 0, 30, p["buffer_minutes"], 5, format="%d min",
                                   help="Time kept free before and after each class (walking, a snack).", key="set_buffer")
                daily_max = c1.slider("Most study in one day", 1, 12, p["daily_max_hours"], format="%d h",
                                      help="Used by the scheduler when it spreads sessions over the week.", key="set_daily_max")
                lengths = {60: "1 hour", 90: "1.5 hours", 120: "2 hours"}
                block = c2.select_slider("Study session length", list(lengths), value=int(S.pref(state, "block_minutes")),
                                         format_func=lengths.get, key="set_block_len",
                                         help="Longer sessions mean fewer, bigger blocks on your calendar.")
                setp("block_minutes", block, "Study session length")
                focus = c1.toggle("Fewer courses per day", value=S.pref(state, "focus") == "fewer", key="set_focus",
                                  help="Groups studying so each day focuses on one or two courses instead of many short switches.")
                setp("focus", "fewer" if focus else "mixed", "Fewer courses per day")
                if day_start >= day_end:
                    st.error("The latest study time has to be after the earliest.")
                else:
                    new_p = {"day_start": f"{day_start:%H:%M}", "day_end": f"{day_end:%H:%M}", "min_slot_minutes": min_slot,
                             "buffer_minutes": buffer, "daily_max_hours": daily_max}
                    if any(p.get(k) != v for k, v in new_p.items()):
                        p.update(new_p)
                        changed.append("Study hours")
                st.caption("This week with these settings: hours free to study each day")
                html(ui.week_window(S.week_window(state, S.week_days(today)), p["day_start"], p["day_end"]))
        with right:
            with st.container(key="setcard_lead"):
                html(ui.settings_head("calendar", "How early to start", "Study sessions on each of the days before a deadline."))
                lead = dict(S.pref(state, "lead_days"))
                l1, l2 = st.columns(2)
                for col, (k, name) in zip([l1, l2, l1, l2], [("quiz", "Quizzes"), ("exam", "Exams"),
                                                            ("presentation", "Presentations"),
                                                            ("project_deliverable", "Project deliverables")]):
                    lead[k] = col.slider(name, 1, 10, int(lead.get(k, 1)), format="%d days before", key=f"set_lead_{k}")
                setp("lead_days", lead, "How early to start")
            with st.container(key="setcard_off"):
                html(ui.settings_head("check", "Days off", "No study sessions are planned on these days."))
                off_names = st.multiselect("Days off", WEEKDAYS, default=[WEEKDAYS[i] for i in S.pref(state, "days_off")],
                                           key="set_days_off", label_visibility="collapsed", placeholder="No days off")
                setp("days_off", sorted(WEEKDAYS.index(n) for n in off_names), "Days off")

    # --- Deadlines ----------------------------------------------------------
    with tab_due:
        left, right = st.columns([1, 1], gap="large")
        with left:
            with st.container(key="setcard_track"):
                html(ui.settings_head("book", "What to track", "Turned-off kinds disappear from the calendar, lists and plan."))
                track = [k for k, name in S.TRACK_TYPES.items()
                         if st.toggle(name, value=k in S.pref(state, "track"), key=f"set_track_{k}")]
                if not track:
                    st.warning("Keep at least one kind turned on.")
                else:
                    setp("track", track, "What to track")
            with st.container(key="setcard_soon"):
                html(ui.settings_head("clock", "When is it “soon”?", "Deadlines this close get the yellow highlight.", yellow=True))
                setp("urgent_days", st.slider("Highlight deadlines within", 1, 7, int(S.pref(state, "urgent_days")),
                                              format="%d days", key="set_urgent"), "Highlight")
        with right:
            with st.container(key="setcard_remind"):
                html(ui.settings_head("calendar", "Reminders", "Used in the calendar file you export (.ics)."))
                setp("reminder", segmented("Remind me", ["1d", "2d", "same"],
                                           {"1d": "The day before", "2d": "2 days before", "same": "Same day"},
                                           S.pref(state, "reminder"), "set_reminder"), "Reminders")
                st.caption("Same day: 2 hours before a timed exam, 8 AM for an all-day deadline. "
                           "Export the file again after changing this.")
            with st.container(key="setcard_unsure"):
                html(ui.settings_head("check", "Double-check sensitivity",
                                      "When Syllentra asks you to check how it read a post."))
                level = st.slider("Flag readings with confidence below", 0.3, 0.9, float(S.pref(state, "unsure_below")), 0.05,
                                  key="set_unsure", help="Higher = more changes get a Double-check badge.")
                setp("unsure_below", round(level, 2), "Double-check")
                st.caption(f"Readings below {level:.2f} get a Double-check badge. "
                           "Typical clear quiz posts score 0.9–1.0; vague ones 0.4–0.6.")

    # --- Calendar & display -------------------------------------------------
    with tab_look:
        left, right = st.columns([1, 1], gap="large")
        with left:
            with st.container(key="setcard_look"):
                html(ui.settings_head("palette", "Appearance", "Also in the sidebar, for quick switching."))
                theme = segmented("Theme", list(ui.THEME_NAMES), {"light": "Light", "dark": "Dark", "auto": "Auto (device)"},
                                  appearance["theme"], "set_theme")
                size = segmented("Calendar size", list(ui.CALENDAR_SIZES), ui.CALENDAR_SIZES, appearance.get("calendar", "fit"),
                                 "set_size")
                st.caption("Fit to screen: the whole day fits the window. Compact: a small, fixed height per hour.")
                if theme != appearance["theme"] or size != appearance.get("calendar"):
                    appearance.update({"theme": theme, "calendar": size})
                    save()
                    st.rerun()
            with st.container(key="setcard_cal"):
                html(ui.settings_head("calendar", "Calendar", "How weeks and times are shown."))
                c1, c2 = st.columns(2)
                with c1:
                    setp("clock", segmented("Time format", ["12", "24"], {"12": "1:20 PM", "24": "13:20"},
                                            S.pref(state, "clock"), "set_clock"), "Time format")
                with c2:
                    setp("week_start", segmented("Week starts on", ["mon", "sun"], {"mon": "Monday", "sun": "Sunday"},
                                                 S.pref(state, "week_start"), "set_week_start"), "Week start")
                setp("show_weekends", st.toggle("Show Saturday and Sunday", value=bool(S.pref(state, "show_weekends")),
                                                key="set_weekends", help="Hide them for more room on weekdays."),
                     "Weekends")
                mode = segmented("Hours shown", ["auto", "fixed"], {"auto": "Automatic", "fixed": "Fixed range"},
                                 S.pref(state, "cal_hours"), "set_cal_hours")
                setp("cal_hours", mode, "Calendar hours")
                if mode == "fixed":
                    lo, hi = st.select_slider("From – to", options=list(range(0, 25)), value=tuple(S.pref(state, "cal_range")),
                                              format_func=clock.hour, key="set_cal_range")
                    if hi - lo >= 4:
                        setp("cal_range", [lo, hi], "Calendar hours")
                    else:
                        st.warning("Show at least 4 hours.")
                else:
                    st.caption("Automatic: from your earliest class or commitment to your latest, at least 8 hours.")
        with right:
            with st.container(key="setcard_colors"):
                html(ui.settings_head("palette", "Course colors", "Used on the calendar, cards and charts."))
                chosen = dict(S.pref(state, "colors"))
                cols = st.columns(len(state["data"]["courses"]))
                for col, c in zip(cols, state["data"]["courses"]):
                    picked = col.color_picker(c["code"], value=colors[c["id"]], key=f"set_color_{c['id']}")
                    if picked.upper() != colors[c["id"]].upper():
                        chosen[c["id"]] = picked
                setp("colors", chosen, "Course colors")
                if chosen and st.button("Back to the default colors", key="set_colors_reset"):
                    p["colors"] = {}
                    for c in state["data"]["courses"]:
                        st.session_state.pop(f"set_color_{c['id']}", None)
                    save()
                    st.rerun()

    # --- Profile & data -----------------------------------------------------
    with tab_me:
        left, right = st.columns([1, 1], gap="large")
        with left:
            with st.container(key="setcard_profile"):
                html(ui.settings_head("user", "Profile", "How Syllentra greets you."))
                name = st.text_input("Your name", value=state["profile"]["name"], key="set_name")
                if name.strip() and name.strip() != state["profile"]["name"]:
                    state["profile"]["name"] = name.strip()
                    changed.append("Name")
            with st.container(key="setcard_account"):
                html(ui.settings_head("user", "Sign-in", f"Profile “{st.session_state.user['name']}” · data saved {get_backend().where}."))
                a1, a2 = st.columns(2)
                with a1.popover("Change password", use_container_width=True):
                    with st.form("change_pw", clear_on_submit=True):
                        old = st.text_input("Current password", type="password")
                        new = st.text_input("New password", type="password")
                        new2 = st.text_input("Repeat the new password", type="password")
                        if st.form_submit_button("Change password", type="primary"):
                            if new != new2:
                                st.error("The new passwords don't match.")
                            else:
                                try:
                                    accounts.change_password(get_backend(), st.session_state.user["id"], old, new)
                                    st.success("Password changed. Other devices are signed out.")
                                except ValueError as e:
                                    st.error(str(e))
                if a2.button("Sign out on all devices", use_container_width=True, key="sign_out_all",
                             help="Forget every 'keep me signed in' device, including this one."):
                    accounts.sign_out_everywhere(get_backend(), st.session_state.user["id"])
                    sign_out()
                    st.rerun()
                with st.popover("Delete this profile", use_container_width=True):
                    st.markdown("Deletes the profile and everything saved in it. This can't be undone; "
                                "download a backup first if you might want it.")
                    confirm = st.text_input(f"Type {st.session_state.user['name']} to confirm", key="del_confirm")
                    if st.button("Delete my profile", type="primary", key="del_go",
                                 disabled=confirm.strip() != st.session_state.user["name"]):
                        get_backend().delete(st.session_state.user["id"])
                        sign_out()
                        st.rerun()
            with st.container(key="setcard_date"):
                html(ui.settings_head("play", "Date and demo", "Syllentra follows today's date unless you pick one.", yellow=True))
                use_demo = st.toggle("Use a fixed date", value=bool(state.get("use_demo_date")), key="set_use_fixed",
                                     help="For screenshots or practice. The presentation demo below doesn't need this.")
                fixed = date.fromisoformat(state.get("demo_today") or today.isoformat())
                if use_demo:
                    fixed = st.date_input("Fixed date", value=fixed, key="set_fixed_day", format="MM/DD/YYYY")
                if use_demo != bool(state.get("use_demo_date")) or (use_demo and fixed.isoformat() != state.get("demo_today")):
                    state["use_demo_date"], state["demo_today"] = use_demo, fixed.isoformat()
                    S.refresh_estimates(state)
                    st.session_state.week_offset = 0
                    save()
                    st.rerun()
                dev = st.toggle("Developer tools", value=bool(S.pref(state, "dev_mode")), key="set_dev",
                                help="Shows the Label data page and the word-by-word AI details. For the team, not for students.")
                if dev != bool(S.pref(state, "dev_mode")):
                    p["dev_mode"] = dev
                    save()
                    st.rerun()
                if not st.session_state.demo and st.button("Start the presentation demo", key="set_demo",
                                                           help="Oct 6, 1:30 PM with the real CMPSC 441 post. Your data stays as it is."):
                    start_demo()
                    st.rerun()
        with right:
            with st.container(key="setcard_data"):
                html(ui.settings_head("database", "Your data", f"Saved {get_backend().where}, only for your profile."))
                d1, d2 = st.columns(2)
                d1.download_button("Download a backup", data=S.backup_json(state), file_name="syllaplan-backup.json",
                                   mime="application/json", use_container_width=True,
                                   help="Your changes, schedule and settings in one file, e.g. to move to a new laptop.")
                d2.download_button("Calendar file (.ics)", data=S.export_ics(state), file_name="syllaplan.ics",
                                   mime="text/calendar", use_container_width=True,
                                   help="Deadlines and study sessions for Google, Apple or Outlook Calendar.")
                r1, r2 = st.columns(2)
                with r1.popover("Restore a backup", use_container_width=True):
                    up = st.file_uploader("Backup file", type=["json"], key="set_restore_file", label_visibility="collapsed")
                    if up is not None and st.button("Replace my data with this backup", type="primary", key="set_restore_go"):
                        try:
                            new_state = S.restore_backup(state, up.getvalue())
                        except ValueError as e:
                            st.error(str(e))
                        else:
                            st.session_state.state = new_state
                            st.session_state.pending = None
                            save()
                            st.toast("Backup restored")
                            st.rerun()
                with r2.popover("Reset to the syllabi", use_container_width=True):
                    st.markdown("Puts the course data back to the original syllabi: announcements you applied, your "
                                "commitments and finished study sessions are removed. Theme and calendar size stay. "
                                "Download a backup first if you might want them back.")
                    if st.button("Yes, reset everything", type="primary", key="set_reset_go"):
                        st.session_state.state = store.default_state(st.session_state.user["name"], sample_schedule=False)
                        st.session_state.state["ui"] = appearance
                        st.session_state.pending = None
                        save()
                        st.toast("Reset to the original syllabus data")
                        st.rerun()

    if changed:
        save()
        st.toast(f"Saved: {', '.join(dict.fromkeys(changed))}")
        st.rerun()
