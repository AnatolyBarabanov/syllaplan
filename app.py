"""
SyllaPlan - Streamlit app.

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

import services as S
import store
import ui_components as ui

st.set_page_config(page_title="SyllaPlan", page_icon="🎓", layout="wide")

DAY_CODES = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
PAGES = ["Dashboard", "Week plan", "Courses", "Add change", "My schedule", "Familiarity", "Analytics",
         "Label data", "Settings"]


def html(fragment: str) -> None:
    st.markdown(fragment, unsafe_allow_html=True)


def save() -> None:
    store.save_state(st.session_state.state)


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

if "state" not in st.session_state:
    st.session_state.state = store.load_state()
st.session_state.setdefault("week_offset", 0)
st.session_state.setdefault("pending", None)
state = st.session_state.state
state.setdefault("use_demo_date", False)
appearance = state.setdefault("ui", {"theme": "light", "calendar": "fit"})
if appearance.get("calendar") not in ui.CALENDAR_SIZES:
    appearance["calendar"] = "fit"
st.markdown(ui.css(appearance["theme"]), unsafe_allow_html=True)
today = S.today_of(state)
colors = S.course_colors(state)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    html('<div class="sp-brand"><span class="mono">S</span>SyllaPlan</div>')
    page = st.radio("Navigation", PAGES, label_visibility="collapsed")
    st.markdown("---")
    html('<div class="sp-side-label">Appearance</div>')
    t1, t2, t3 = st.columns(3)
    for col, key, label in ((t1, "light", "☀️ Light"), (t2, "dark", "🌙 Dark"), (t3, "auto", "🖥️ Auto")):
        if col.button(label, key=f"theme_{key}", use_container_width=True,
                      type="primary" if appearance["theme"] == key else "secondary"):
            appearance["theme"] = key
            save()
            st.rerun()
    st.caption(f"{state['profile']['name']} · {state['profile']['role']}")


def now_dt() -> datetime:
    """The demo date (if switched on) with the real clock time; otherwise simply now."""
    return datetime.combine(today, datetime.now().time())


def calendar_html(days: list[date], show_free: bool, reserved_px: int, now: datetime) -> str:
    return ui.calendar(days, S.week_blocks(state, days, show_free), S.week_deadlines(state, days), colors, today,
                       appearance["calendar"], reserved_px=reserved_px, now=now)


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
        html(calendar_html(days, False, 320, now))
    with right:
        if stats["week_status"] == "current":
            first, title = today, "Upcoming deadlines"
        elif stats["week_status"] == "future":
            first, title = days[0], f"Deadlines from {days[0]:%b %d}"
        else:
            first, title = days[0], f"Deadlines from {days[0]:%b %d}"
        html(ui.side_panel(S.upcoming_deadlines(state, 8, first), stats, appearance["calendar"], reserved_px=320,
                           title=title, days=days))


def week_nav_days() -> list[date]:
    """The 7 days currently shown, without drawing the controls."""
    return S.week_days(today + timedelta(weeks=st.session_state.week_offset))


def week_nav(key: str) -> list[date]:
    """Previous / Today / Next controls. Returns the 7 days being shown."""
    c1, c2, c3, c4, c5 = st.columns([0.6, 1, 0.6, 3.0, 2.2], vertical_alignment="center")
    if c1.button("◀", key=f"{key}_prev", help="Previous week"):
        st.session_state.week_offset -= 1
    if c2.button("Today", key=f"{key}_today"):
        st.session_state.week_offset = 0
    if c3.button("▶", key=f"{key}_next", help="Next week"):
        st.session_state.week_offset += 1
    days = S.week_days(today + timedelta(weeks=st.session_state.week_offset))
    week = state["data"]["semester"]["weeks"]
    number = next((w for w, s in week.items() if s["start"] == days[0].isoformat()), None)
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
    for s in sessions:
        d = date.fromisoformat(s["day"])
        label = f"{d:%a %b %d} · {s['start']}–{s['end']} · {s['code']} · {s['label']}"
        checked = st.checkbox(label, value=s["id"] in done, key=f"{key}_{s['id']}")
        if checked != (s["id"] in done):
            (done.add if checked else done.discard)(s["id"])
            state["done_sessions"] = sorted(done)
            save()
            st.rerun()


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

if page == "Dashboard":
    upcoming = S.upcoming_deadlines(state, 50)
    n = sum(1 for d in upcoming if d["days_left"] <= 14)
    soon = sum(1 for d in upcoming if d["days_left"] <= 3)
    line = (f"{n} deadline{'s' if n != 1 else ''} in the next two weeks"
            + (f", {soon} of them within 3 days (highlighted)." if soon else ".")
            if n else "Nothing due in the next two weeks.")
    html(ui.greeting(state["profile"]["name"], datetime.now().hour, line))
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
        show_free = st.toggle("Show free time", value=True)
        st.markdown("**Study sessions**")
        st.caption("Tick sessions you finished; this feeds plan completion. "
                   "(Placeholder scheduler until the real one is connected.)")
        with st.container(key="panel_week_sessions"):
            session_checklist(S.plan_week(state, days), "week")
    with left:
        live_calendar(days, show_free, 250)

# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------

elif page == "Courses":
    html(ui.page_header("Courses & syllabus extraction", "Upload your syllabi and review what was extracted."))
    with st.expander("Upload syllabi"):
        uploads = st.file_uploader("Upload syllabi", accept_multiple_files=True, type=["pdf", "txt", "docx"],
                                   label_visibility="collapsed")
    for f in uploads or []:
        from interfaces import extract_syllabus
        if extract_syllabus(f.name, f.getvalue()) is None:
            st.info(f"{f.name}: automatic extraction isn't connected yet, so the prepared course data is shown.")

    tab_all, tab_events, tab_weights, tab_topics = st.tabs(["All courses", "Extracted events", "Grade weights", "Topic schedule"])
    courses = state["data"]["courses"]
    names = {c["id"]: f"{c['code']} · {c['title']}" for c in courses}

    with tab_all:
        html(ui.course_cards(S.course_cards(state)))
    with tab_events:
        cid = st.selectbox("Course", list(names), format_func=names.get, key="ev_course")
        df = pd.DataFrame(S.events_table(state, cid))
        st.dataframe(df, hide_index=True, use_container_width=True, height=380,
                     column_config={"Source": st.column_config.TextColumn(width="large")})
        st.caption("“Needs confirmation” = the syllabus gives only a week or no date. Confirm it in Add change.")
    with tab_weights:
        rows = [{"Course": c["code"], "Component": g["label"], "Weight": f"{g['weight'] * 100:.0f}%"}
                for c in courses for g in c["grading"]]
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, height=420)
    with tab_topics:
        cid = st.selectbox("Course", list(names), format_func=names.get, key="topic_course")
        c = next(c for c in courses if c["id"] == cid)
        rows = [{"When": t.get("date") or (f"Week {t['week']}" if t.get("week") else f"#{t.get('order', '')}"),
                 "Topic": t["topic"]} for t in c["schedule"]]
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, height=380)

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
                for it in chosen:
                    st.toast(S.apply_item(state, it, reading.title or reading.text[:120]))
                st.session_state.pending = None
                save()
                st.rerun()
            if b2.button("Discard", use_container_width=True):
                st.session_state.pending = None
                st.rerun()

    with side:
        with st.container(key="panel_history"):
            html(ui.history_list(S.history(state)[:12]))
        if state["data"].get("history") and st.button("Undo last change"):
            st.toast(S.undo(state) or "Nothing to undo")
            save()
            st.rerun()

# ---------------------------------------------------------------------------
# My schedule
# ---------------------------------------------------------------------------

elif page == "My schedule":
    html(ui.page_header("My schedule", "Add your work shifts, practice and other commitments. Study sessions are planned around them."))
    personal = state["personal"]
    editing = st.session_state.get("editing")
    list_col, form_col = st.columns([1.5, 1], gap="large")
    list_box = list_col.container(key="panel_schedule_list")

    head = list_box.columns([3, 2, 2, 2, 1, 1])
    for col, name in zip(head, ["Event", "Days", "Time", "Type", "", ""]):
        col.markdown(f"**{name}**")
    for i, p in enumerate(personal):
        c = list_box.columns([3, 2, 2, 2, 1, 1])
        c[0].write(p["label"])
        c[1].write(", ".join(p["days"]))
        c[2].write(f"{p['start']}–{p['end']}")
        c[3].write(p.get("type", "Personal"))
        if c[4].button("✏️", key=f"edit_{i}", help="Edit"):
            st.session_state.editing = i
            st.rerun()
        if c[5].button("🗑️", key=f"del_{i}", help="Delete"):
            personal.pop(i)
            st.session_state.editing = None
            save()
            st.rerun()

    current = personal[editing] if editing is not None and editing < len(personal) else None
    with form_col.form("commitment", clear_on_submit=True):
        st.markdown("**Edit commitment**" if current else "**Add commitment**")
        label = st.text_input("What", value=current["label"] if current else "")
        days_sel = st.multiselect("Days", DAY_CODES, default=current["days"] if current else [])
        c1, c2, c3 = st.columns(3)
        start = c1.time_input("From", value=datetime.strptime(current["start"] if current else "17:00", "%H:%M").time())
        end = c2.time_input("To", value=datetime.strptime(current["end"] if current else "18:00", "%H:%M").time())
        kind = c3.selectbox("Type", ["Work", "Personal", "Sport", "Commute"],
                            index=["Work", "Personal", "Sport", "Commute"].index(current.get("type", "Personal")) if current else 1)
        if st.form_submit_button("Save" if current else "Add", type="primary"):
            if not label or not days_sel or start >= end:
                st.error("Add a name, at least one day, and an end time after the start time.")
            else:
                item = {"label": label, "days": days_sel, "start": f"{start:%H:%M}", "end": f"{end:%H:%M}", "type": kind}
                if current:
                    personal[editing] = item
                else:
                    personal.append(item)
                st.session_state.editing = None
                save()
                st.rerun()

# ---------------------------------------------------------------------------
# Familiarity
# ---------------------------------------------------------------------------

elif page == "Familiarity":
    html(ui.page_header("Course familiarity", "How familiar are you with each course's material? Familiar courses get less study time."))
    changed = False
    for c in state["data"]["courses"]:
        col_dot, col_slider = st.columns([1.4, 4])
        col_dot.markdown(f'<span style="color:{colors[c["id"]]}">●</span> **{c["code"]}**<br>'
                         f'<span style="color:var(--muted);font-size:13px">{c["title"]}</span>', unsafe_allow_html=True)
        value = col_slider.slider("New to me → Know it well", 0.0, 1.0, float(state["familiarity"][c["id"]]), 0.1,
                                  key=f"fam_{c['id']}", label_visibility="collapsed")
        if value != state["familiarity"][c["id"]]:
            state["familiarity"][c["id"]] = value
            changed = True
    if changed:
        save()
    mult = S.familiarity_multipliers(state)
    st.caption("Study-time multiplier: " + ", ".join(f"{S.course_code(state, k)} ×{v}" for k, v in mult.items()))

# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

elif page == "Analytics":
    html(ui.page_header("Analytics", "Where your grade is due and where your study time goes."))
    a_left, a_right = st.columns([1.6, 1], gap="large")
    with a_left:
        st.markdown("**Workload by week**")
        st.caption("Share of your total grade due each teaching week. Tall bars are crunch weeks: start studying earlier.")
        wl = pd.DataFrame(S.workload_by_week(state)).set_index("label")
        st.bar_chart(wl["weight"], y_label="% of grade due", color="#3B82F6", height=360)
    with a_right:
        st.markdown("**Study sessions this semester**")
        sem = state["data"]["semester"]
        start = date.fromisoformat(sem["start"])
        rows = []
        for w in range(0, 17):
            days = S.week_days(start + timedelta(weeks=w))
            for s_ in S.plan_week(state, days):
                rows.append({"Course": s_["code"], "Hours": s_["minutes"] / 60, "Done": s_["done"]})
        if rows:
            df = pd.DataFrame(rows)
            st.metric("Sessions marked done", f"{int(df['Done'].sum())} of {len(df)}")
            st.bar_chart(df.groupby("Course")["Hours"].sum(), y_label="Planned hours", color="#22C55E", height=280)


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
    html(ui.page_header("Settings"))
    p = state["prefs"]
    set_left, set_right = st.columns([1.3, 1], gap="large")
    with set_left.form("settings"):
        st.subheader("Profile")
        name = st.text_input("Your name", value=state["profile"]["name"])
        st.subheader("Study planning")
        c1, c2 = st.columns(2)
        day_start = c1.time_input("Earliest study time", value=datetime.strptime(p["day_start"], "%H:%M").time())
        day_end = c2.time_input("Latest study time", value=datetime.strptime(p["day_end"], "%H:%M").time())
        min_slot = c1.slider("Shortest useful slot (minutes)", 15, 90, p["min_slot_minutes"], 15)
        buffer = c2.slider("Break around classes (minutes)", 0, 30, p["buffer_minutes"], 5)
        daily_max = c1.slider("Daily maximum study hours", 1, 12, p["daily_max_hours"])
        st.subheader("Date")
        use_demo = st.toggle("Use a fixed date (for the presentation demo)", value=bool(state.get("use_demo_date")),
                             help="Off: the app follows today's real date.")
        demo_today = st.date_input("Fixed date", value=date.fromisoformat(state.get("demo_today") or today.isoformat()),
                                   disabled=False)
        if st.form_submit_button("Save settings", type="primary"):
            state["profile"]["name"] = name
            state["prefs"].update({"day_start": f"{day_start:%H:%M}", "day_end": f"{day_end:%H:%M}",
                                   "min_slot_minutes": min_slot, "buffer_minutes": buffer, "daily_max_hours": daily_max})
            if state.get("demo_today") != demo_today.isoformat() or bool(state.get("use_demo_date")) != use_demo:
                state["demo_today"], state["use_demo_date"] = demo_today.isoformat(), use_demo
                S.refresh_estimates(state)
                st.session_state.week_offset = 0
            save()
            st.toast("Settings saved")
            st.rerun()

    set_right.subheader("Appearance")
    a1, a2 = set_right.container(), set_right.container()
    themes = list(ui.THEME_NAMES)
    theme = a1.radio("Theme", themes, index=themes.index(appearance["theme"]), format_func=ui.THEME_NAMES.get,
                     horizontal=True)
    sizes = list(ui.CALENDAR_SIZES)
    size = a2.radio("Calendar size", sizes, index=sizes.index(appearance.get("calendar", "fit")),
                    format_func=ui.CALENDAR_SIZES.get, horizontal=True,
                    help="Fit to screen: the whole day fits the window. Compact: a fixed, small height per hour.")
    if theme != appearance["theme"] or size != appearance.get("calendar"):
        appearance.update({"theme": theme, "calendar": size})
        save()
        st.rerun()

    set_right.subheader("Data")
    if set_right.button("Reset all data to the original syllabi"):
        st.session_state.state = store.reset_state()
        st.session_state.state["ui"] = appearance          # keep the look; reset only the data
        save()
        st.session_state.pending = None
        st.toast("Reset to the original syllabus data")
        st.rerun()
