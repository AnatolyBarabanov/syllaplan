# Syllentra

*From Syllabus to Study Plan.* (The repository is still called `syllaplan`; internal file names keep that name.)

AI study planner: reads syllabi, plans study time, and keeps the plan current
when professors announce changes. CMPSC 441 final project.

## Profiles and going online

Everyone signs in to their own profile (name + password). On your own computer profiles are saved in
`profiles/` (ignored by git). To use Syllentra from a laptop, PC and phone, host it on Streamlit Community
Cloud with a free Supabase database: step by step in **DEPLOY.md**.

## Run
    pip install -r requirements.txt
    streamlit run app.py

## Files
| File | What it does | Owner |
|---|---|---|
| app.py | Streamlit UI (all pages) | Anatoly |
| ui_components.py | HTML/CSS pieces matching the design mockup | Anatoly |
| services.py | Logic layer: plain data in/out (reusable by a future web backend) | Anatoly |
| store.py | Saves your changes to state.json | Anatoly |
| announcement_parser.py | NLP: short messages -> structured changes | Anatoly |
| post_parser.py | NLP: full Canvas posts -> list of detected items | Anatoly |
| estimates.py | Estimated quizzes from syllabus rules and announced patterns | Anatoly |
| course_context.py | "Next class" dates and topic matching against the syllabus schedule | Anatoly |
| evaluate_posts.py | Accuracy on real announcements | Anatoly |
| tagging.py | Word tags (COURSE/TYPE/DATE/TIME/TOPIC), tokenizer, rule-based tagger | Anatoly |
| hmm_tagger.py | HMM tagger: training, Viterbi, forward-backward confidence, Baum-Welch; baseline and second-order HMM for comparison; evaluation (`python hmm_tagger.py`, takes a few minutes) | Anatoly |
| LABELING_GUIDE.md | Rules for tagging words consistently (also shown on the Label data page) | Team |
| add_post.py | Adds a NEW announcement to the held-out test: saves it, runs the reader once, records the first-run score | Anatoly |
| other_courses.py | Course data for posts from classmates' courses (from the answer keys); never enters Anatoly's calendar | Anatoly |
| labeled_announcements.jsonl | Labeled training data for the HMM (grows from the Label data page) | Team |
| syllabus_augment.py | Training sentences generated from syllabus topics (distant supervision) | Anatoly |
| syllabi/ | The original syllabi: 5 of Anatoly's courses, Alex's CMPSC 446, Ergi's CMPSC 412, 413 and 457 | Team |
| answer_key_extra.json | Answer keys for the teammates' courses (446, 412, 413, 457), kept out of Anatoly's calendar | Alex |
| syllabi/heldout/, answer_key_heldout.json, build_heldout_key.py | Held-out test set: 17 syllabi (7 departments): Anatoly's past courses, other students' Fall 2026 courses, and repeat copies of the same course. Test only: never tune rules on these | Alex |
| seed_labels.txt, build_dataset.py | Starter labels in [words|TAG] notation and the script that builds the JSONL | Anatoly |
| changes.py | Applies / undoes changes, keeps history | Anatoly |
| loader.py | Free time, busy time, deadlines | Shared |
| interfaces.py | extract_syllabus() -> Alex, schedule() -> Ergi | Alex / Ergi |
| syllaplan_fall2026.json | Course data (also the test labels; verify by hand) | Shared |

## Plugging in
- Alex: replace the body of `extract_syllabus()` in interfaces.py. Return a course dict in the JSON format.
- Ergi: replace the body of `schedule()` in interfaces.py. The current body is a placeholder.
- The UI does not need to change for either.

## Notes
- Appearance: Light / Dark / Auto buttons in the sidebar (also in Settings), and a calendar size menu next to the week buttons (Fit to screen or Compact). Streamlit's own theme is locked to light in `.streamlit/config.toml`; the app draws both themes itself.
- New announcements: run `python add_post.py post.txt` BEFORE changing any code for them; `python evaluate_posts.py` shows the first-run score by professor.
- Held-out rule: don't open syllabi/heldout/ while writing extraction rules. Run on it once the extractor is done, and report those numbers separately from the dev set (our 9 current syllabi).
- "Reset all data" in Settings restores the original syllabus data.
- The app follows today's date. For the presentation, press **Presentation demo** in the sidebar: it opens a
  copy of the course data on Tue Oct 6, 1:30 PM with the real CMPSC 441 "Quiz in Next Class" post loaded, and walks
  through read → preview → confirm → calendar. Nothing is saved during the demo; **Exit demo** brings your own data back.
- Dashboard: "What to do now" (free until when, and what to study in it) with a study timer; finishing the timer
  marks the session done and logs the minutes.
- Week plan → **Add to calendar** exports deadlines and study sessions as an .ics file (Google, Apple, Outlook),
  with reminders. Re-exporting updates the same events instead of doubling them.
- Courses: one card per course (next deadline, grade weights, which dates are set or still estimated) with a
  "How well do you know it?" slider (familiarity, formerly its own page), and a timeline of every quiz and exam.
- My schedule: a week grid of your commitments over your classes, presets (work shift, gym, commute, club),
  and a warning when a commitment overlaps a class. Dashboard shows a Getting started checklist until it's done or hidden.
- Settings has four tabs. Study plan: study hours, how many days before each kind of deadline to start, days off.
  Deadlines: what to track, how close counts as "soon", reminder timing for the calendar file, Double-check
  sensitivity. Calendar & display: theme, time format (12/24 h), week start, weekends, calendar hours, course colors.
  Profile & data: name, date and demo, backup/restore, reset. The scheduler receives days off and lead days through
  `loader.Preferences` (Ergi: please respect them in the real scheduler).
- Add change: each change in the history can be undone on its own. Readings the parser was unsure of
  (confidence below 0.6) carry a **Double-check** badge until you confirm them in Week plan → Deadline details.
- Parts of this code were drafted with AI assistance (disclose in the report).

## Announcements (Add change page)
- Paste a whole Canvas post (keep the "Posted ..." line) or type a one-line message.
- "Heard it in class" tab: quick form (course, type, next class or a date, topics from the syllabus).
- post_parser.py finds the course from the instructor's name, the post date, and every
  quiz/exam/presentation/class change in the post. Each item can be applied separately.
- estimates.py places ESTIMATED quizzes from syllabus rules ("every 2 weeks on Wednesday")
  and from announced quizzes; a confirmed quiz re-anchors the rest.
- Evaluate on real posts: `python evaluate_posts.py` (test set: announcement_tests.json + samples/).
  The current posts were used during development - add new posts for an honest score.

## The HMM word tagger
- Every word of an announcement gets a tag: COURSE, TYPE, DATE, TIME, TOPIC or O.
- Hidden states = tags, observations = words. Transition and emission probabilities are
  counted from labeled_announcements.jsonl (with smoothing; unseen words use their shape).
- Viterbi finds the most likely tag sequence; forward-backward gives the model's confidence
  per word. The app only lets the HMM add a span when it is >= 90% sure, and offers
  (never silently applies) topics the HMM finds that the rules missed.
- `python hmm_tagger.py` prints the comparison (rules vs HMM vs both, leave-one-source-out),
  the learning curve, and what the HMM learned. `python hmm_tagger.py "some sentence"` tags one sentence.
- Label more data on the "Label data" page; the HMM retrains when you save.
- The starter labels were drafted with AI assistance: check them before reporting results.

## Using the syllabus
- **Training sentences from the syllabus** (syllabus_augment.py): sentence patterns from real
  announcements are filled with real syllabus topics, so their labels are known for free.
  They are used for training only (weight 0.25 each) and never for testing.
  Result on real announcements (leave-one-source-out): HMM 53% -> 58% F1 overall,
  dates 43% -> 61%, topics 24% -> 32%; Rules+HMM beats rules alone on topics (91% vs 88%).
  Lesson learned: topic phrases containing "and" or a course nickname made the HMM worse,
  so they are filtered out.
- **What a quiz probably covers** (course_context.predict_coverage): the lectures taught since
  the previous quiz or exam. Checked against 3 real announcements: all exact (two of them
  assume lecture note N = schedule week N in CMPSC 463 - confirm this).
  Shown as "Probably covers" on the dashboard, in the Courses table, and in Add change.

## Working together (GitHub)
- Everyone works on their own branch and their own files, then opens a pull request:
  - Alex: `alex/extractor` (extract_syllabus in interfaces.py, plus your own new files)
  - Ergi: `ergi/scheduler` (schedule in interfaces.py, plus your own new files)
  - Anatoly: `anatoly/app` (app, announcement reader, HMM)
- Pull the main branch (`master`) before you start each day: `git pull origin master`
- Don't commit `state.json` (it holds your personal app data); it's in .gitignore.
- Labeled data (`labeled_announcements.jsonl`) is shared: pull before labeling, push right after, to avoid conflicts.
