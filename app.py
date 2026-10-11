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
import services as S
import store
import ui_components as ui

st.set_page_config(page_title="Syllentra · From Syllabus to Study Plan", layout="wide",
                   page_icon=str(Path(__file__).parent / "assets" / "syllentra-icon.png"))

DAY_CODES = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
PAGES = ["Dashboard", "Week plan", "Courses", "Add change", "My schedule", "Analytics", "Label data", "Settings"]
FAMILIARITY = {0.0: "New to me", 0.2: "Seen a bit", 0.4: "Some of it", 0.6: "Comfortable", 0.8: "Know it well", 1.0: "Know it all"}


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


DEMO_DAY, DEMO_TIME = date(2026, 10, 6), (13, 30)          # the 441 "Quiz in Next Class" post, Oct 6 1:19 PM
DEMO_POST = Path(__file__).parent / "samples" / "441_quiz3_next_class.txt"


def start_demo() -> None:
    """Presentation demo: a fresh copy of the course data on Oct 6 with the real 441 post loaded.
    Your own state is put aside and comes back untouched on Exit demo."""
    real = st.session_state.state
    demo = store.default_state(real["profile"]["name"])
    demo.update({"use_demo_date": True, "demo_today": DEMO_DAY.isoformat(), "personal": real["personal"],
                 "profile": real["profile"], "ui": real.get("ui", {}), "familiarity": real["familiarity"]})
    S.refresh_estimates(demo)
    st.session_state.demo = {"backup": real, "started": datetime.now().isoformat()}
    st.session_state.state = demo
    st.session_state.pending = S.read_announcement(demo, DEMO_POST.read_text(encoding="utf-8"))
    st.session_state.week_offset = 0
    st.session_state.goto = "Add change"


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
    page = st.radio("Navigation", PAGES, label_visibility="collapsed", key="nav")
    st.markdown("---")
    html('<div class="sp-side-label">Appearance</div>')
    t1, t2, t3 = st.columns(3)
    for col, key, label in ((t1, "light", "☀️ Light"), (t2, "dark", "🌙 Dark"), (t3, "auto", "🖥️ Auto")):
        if col.button(label, key=f"theme_{key}", use_container_width=True,
                      type="primary" if appearance["theme"] == key else "secondary"):
            appearance["theme"] = key
            save()
            st.rerun()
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
    who, out = st.columns([1.6, 1], vertical_alignment="center")
    who.caption(f"Signed in as **{st.session_state.user['name']}**")
    if out.button("Sign out", key="sign_out", use_container_width=True):
        sign_out()
        st.rerun()


def now_dt() -> datetime:
    """The demo date (if switched on) with the real clock time; otherwise simply now.
    In the presentation demo the clock starts at 1:30 PM on Oct 6 and runs normally from there."""
    if st.session_state.demo:
        ran = datetime.now() - datetime.fromisoformat(st.session_state.demo["started"])
        return datetime.combine(DEMO_DAY, datetime.min.time()).replace(hour=DEMO_TIME[0], minute=DEMO_TIME[1]) + ran
    return datetime.combine(today, datetime.now().time())


def demo_step() -> int:
    if st.session_state.pending is not None:
        return 1
    return 3 if st.session_state.state["data"].get("history") else 0


@st.fragment(run_every=1)
def timer_panel() -> None:
    """The running study timer, redrawn every second."""
    t = S.timer_status(state, now_dt())
    if not t:
        st.rerun(scope="app")
        return
    card, b1, b2 = st.columns([5, 1, 1], vertical_alignment="center")
    card.markdown(ui.timer_card(t), unsafe_allow_html=True)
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
    card.markdown(ui.now_card(n), unsafe_allow_html=True)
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
    html(ui.stat_cards(stats))
    st.write("")
    left, right = st.columns([2.6, 1])
    with left:
        html(calendar_html(days, False, 430 + (50 if st.session_state.demo else 0) + st.session_state.get("extra_top", 0), now))
    with right:
        if stats["week_status"] == "current":
            first, title = today, "Upcoming deadlines"
        elif stats["week_status"] == "future":
            first, title = days[0], f"Deadlines from {days[0]:%b %d}"
        else:
            first, title = days[0], f"Deadlines from {days[0]:%b %d}"
        html(ui.side_panel(S.upcoming_deadlines(state, 8, first), stats, appearance["calendar"],
                           reserved_px=430 + (50 if st.session_state.demo else 0) + st.session_state.get("extra_top", 0),
                           title=title, days=days))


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
    c1, c2, c3, c4, c5 = st.columns([0.6, 1, 0.6, 3.0, 2.2], vertical_alignment="center")
    if c1.button("◀", key=f"{key}_prev", help="Previous week"):
        st.session_state.week_offset -= 1
    if c2.button("Today", key=f"{key}_today"):
        st.session_state.week_offset = 0
    if c3.button("▶", key=f"{key}_next", help="Next week"):
        st.session_state.week_offset += 1
    days = display_week(today + timedelta(weeks=st.session_state.week_offset))
    week = state["data"]["semester"]["weeks"]
    number = next((w for w, s in week.items() if s["start"] in {d.isoformat() for d in days}), None)
    c4.markdown(f"**{days[0]:%b %d} – {days[6]:%b %d}, {days[6]:%Y}**" + (f" · Week {number}" if number else " · No classes"))
    sizes = list(ui.CALENDAR_SIZES)
    size = c5.radio("Calendar size", sizes, index=sizes.index(appearance.get("calendar", "fit")), horizontal=True,
                    format_func=ui.CALENDAR_SIZES.get, key=f"{key}_size", label_visibility="collapsed")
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
    html(ui.demo_banner(demo_step()))
if page in ("Courses", "My schedule", "Settings") and S.mark_seen(state, page):
    save()                                           # getting-started checklist

# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

if page == "Dashboard":
    upcoming = S.upcoming_deadlines(state, 50)
    n = sum(1 for d in upcoming if d["days_left"] <= 14)
    urgent = S.pref(state, "urgent_days")
    soon = sum(1 for d in upcoming if d["days_left"] <= urgent)
    line = (f"{n} deadline{'s' if n != 1 else ''} in the next two weeks"
            + (f", {soon} of them within {urgent} day{'s' if urgent != 1 else ''} (highlighted)." if soon else ".")
            if n else "Nothing due in the next two weeks.")
    html(ui.greeting(state["profile"]["name"], now_dt().hour, line))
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
    study_panel()
    days = week_nav("dash")              # handle ◀ Today ▶ first, so everything below shows the same week
    dashboard_body(days)

# ---------------------------------------------------------------------------
# Week plan
# ---------------------------------------------------------------------------

elif page == "Week plan":
    html(ui.page_header("Week plan", "Your classes, commitments and planned study sessions."))
    days = week_nav("week")
    left, right = st.columns([2.7, 1])
    with right:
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
            st.caption("Tick sessions you finished; this feeds plan completion. "
                       "(Placeholder scheduler until the real one is connected.)")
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
    html(ui.page_header("Courses", "What was read from your syllabi, and how well you already know each course."))
    with st.expander("Upload syllabi"):
        uploads = st.file_uploader("Upload syllabi", accept_multiple_files=True, type=["pdf", "txt", "docx"],
                                   label_visibility="collapsed")
    for f in uploads or []:
        from interfaces import extract_syllabus
        if extract_syllabus(f.name, f.getvalue()) is None:
            st.info(f"{f.name}: automatic extraction isn't connected yet, so the prepared course data is shown.")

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
    html(ui.page_header("Add a change", "Paste a Canvas announcement or email, or type what your professor said in class."))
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
                      html(ui.interpretation(S.result_dict(r), S.course_code(state, r.course) if r.course else None,
                                             titles.get(r.matched_event)))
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
                  with st.expander("Rules vs. HMM, word by word"):
                      st.dataframe(pd.DataFrame({"Word": tags["words"], "Rules": tags["rules"], "HMM": tags["hmm"],
                                                 "HMM sure": tags["confidence"], "Used": tags["combined"]}),
                                   hide_index=True, use_container_width=True)

            chosen = [it for it in reading.items if it.selected and S.item_ready(it)]
            b1, b2 = st.columns(2)
            label = "Confirm change" if len(reading.items) == 1 else f"Apply {len(chosen)} selected"
            if b1.button(label, type="primary", disabled=not chosen, use_container_width=True):
                before = len(state["data"].get("history", []))
                for it in chosen:
                    st.toast(S.apply_item(state, it, reading.title or reading.text[:120]))
                st.session_state.flash |= {h["event"] for h in state["data"].get("history", [])[before:] if h.get("event")}
                if st.session_state.demo:
                    st.session_state.goto = "Dashboard"            # demo: go see the confirmed quiz on the calendar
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
                    row.markdown(ui.history_item(h), unsafe_allow_html=True)
                    if btn.button("Undo", key=f"undo_{h['index']}", disabled=bool(h["blocked"]),
                                  help=h["blocked"] or "Undo just this change; later changes stay"):
                        st.toast(S.undo_one(state, h["index"]) or "Couldn't undo that change")
                        save()
                        st.rerun()

# ---------------------------------------------------------------------------
# My schedule
# ---------------------------------------------------------------------------

elif page == "My schedule":
    html(ui.page_header("My schedule", "Work, practice, commute: study sessions are planned around these. Classes come from your syllabi."))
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
        html(ui.page_header("Your semester at a glance", "Every week of the term, course by course. Hover a cell to see what is due."))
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
    html(ui.page_header("Label announcements", "Tag each word so the HMM can learn. Tags are pre-filled by the current model: fix the wrong ones, then save."))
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
    html(ui.page_header("Settings", "Changes save as you make them."))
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
            st.caption("The study plan is still made by the placeholder scheduler; Ergi's scheduler will use these same settings.")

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
