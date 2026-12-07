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

## Team and parts
| Part | Who | AI technique | Main files | Notes and results |
|---|---|---|---|---|
| Syllabus extractor | Alex Watson | Line-level HMM (Viterbi) + extraction rules | syllabus_extractor.py, line_hmm.py, extractor_helpers.py | EXTRACTOR_NOTES.md |
| Announcement reader | Anatoly Barabanov | Spelling step + rules + word-level HMM (Viterbi, forward-backward, Baum-Welch) | post_parser.py, announcement_parser.py, hmm_tagger.py, tagging.py, spelling.py | ANNOUNCEMENT_NOTES.md |
| Study scheduler | Ergi Demiraj | CSP: greedy, backtracking, MRV/LCV + forward checking + branch and bound, min-conflicts repair | scheduler.py, evaluate_scheduler.py | SCHEDULER_NOTES.md, SCHEDULER_RESULTS.txt |
| App | Anatoly Barabanov | Streamlit UI on top of all three | app.py, ui_components.py, services.py | this file |

## Announcement reader and app (Anatoly Barabanov)
Reads Canvas posts and short messages ("441 quiz next class") into changes the student previews and confirms,
and builds the app around all three parts.
- **Spelling step** (spelling.py): short forms and typos are fixed first ("nxt tues" -> "next Tuesday",
  "qiuz" -> "quiz", "Learing" -> "Learning") using edit distance to the words the reader needs; a correctly spelled
  English word is never changed.
- **Word tagger:** every word gets COURSE, TYPE, DATE, TIME, TOPIC or O. Rules (tagging.py) tag what they are sure
  of; a word-level HMM (hmm_tagger.py: counts with smoothing, word shapes for unknown words, Viterbi, forward-backward
  confidence, optional Baum-Welch on unlabeled sentences) only adds a span where the rules found nothing and it is
  at least 90% sure. Trained on labeled_announcements.jsonl (152 sentences from 55 sources).
- **Reading a post** (post_parser.py, announcement_parser.py): finds the author and posting date, then reads the post
  as a short message, a titled post, a list of assessments or a general scan, and turns each item into a change.
- **Course context** (course_context.py, estimates.py): "next class" and "the 7th week" become dates from the course's
  meeting days; topics are matched to the syllabus schedule; quizzes not announced yet get estimated dates; each
  item is matched to an existing quiz or exam so a moved date doesn't create a duplicate.
- **Safety:** every change is previewed and confirmed, unsure readings get a Double-check badge, and every change
  can be undone (changes.py).
- **App** (app.py, ui_components.py, services.py): Dashboard, Week plan, Courses (syllabus upload, readiness),
  Add change, Planning tools (plan repair and what-if, built on Ergi's scheduler), My schedule, Analytics,
  Label data, Settings; light and dark themes; profiles on this computer or online (Supabase); calendar export
  (.ics); Presentation demo.
- **Results:** 10 unseen real posts, first run: 53/72 fields (74%); all 24 real posts after fixes: 26/26 items found;
  word tags with leave-one-source-out: rules + HMM 83%, HMM alone 58%; 200 generated test posts with every field
  right: 63% -> 85% (clean) and 35% -> 79% (with typos). Run `python evaluate_posts.py`, `python hmm_tagger.py`,
  `python synthetic_posts.py [--messy]`. Details in ANNOUNCEMENT_NOTES.md.
- In the final week Anatoly also extended the syllabus extractor: relabeled and added syllabus lines (3,045 in total),
  set up the training/test split, and improved the grading and schedule-table rules (see EXTRACTOR_NOTES.md).

## Study scheduler (Ergi Demiraj)
Turns deadlines and free time into study sessions. Written from scratch in plain Python (no solver libraries).
- **Study time per deadline:** `base × grade weight × familiarity` (base 20 h per 100% of the grade for quizzes
  and exams, 40 h for projects and presentations; half for a quiz that is only estimated), split into
  60–90 min study blocks or 2–3 h project blocks.
- **CSP:** each block is a variable. Its domain is every start time on a 30-minute grid inside the student's
  free time (classes, work shifts and one-off commitments removed), within the lead window before the deadline,
  skipping days off.
- **Hard constraints:** no overlaps, at most the daily study limit, every block before its deadline.
  **Soft cost:** two blocks of one deadline on the same day, study the night before, exam review too early,
  project work in the last 3 days, late or early hours, uneven days (hours² per day), and 1000 per hour
  that cannot be placed (so a partial plan is returned instead of a failure).
- **Five methods** (`scheduler.solve(problem, method)`): `cram` (as late as possible, baseline), `greedy`
  (first free slot, baseline), `backtracking`, `heuristic` (MRV with degree tie-break, LCV with the soft cost,
  forward checking, branch and bound with a 1 s budget) and `minconflicts` (local search on the heuristic plan).
- **Repair after a change:** `scheduler.repair_problem()` / `scheduler.repair()` start from the old plan and run
  min-conflicts with a penalty for every session that moves, so only what the change broke moves.
- **Plan checker:** `scheduler.check()` lists every hard rule a plan breaks (used in tests and in Plan repair).
- **Used by the app:** `interfaces.schedule()` calls `scheduler.plan()` for every week view; Plan repair
  (plan_repair.py) solves a changed week three ways with Ergi's methods (least disruption = min-conflicts repair,
  balanced = heuristic, finish soonest = greedy); What-if (what_if.py) plans a copy of the data.
- **Results** (`python evaluate_scheduler.py`, full tables in SCHEDULER_RESULTS.txt): 0 hard rules broken by
  every method in every test week; in a tight week greedy places 91% of the study and backtracking 100%;
  week-7 crunch cost 30 (heuristic) vs 223 (greedy); week 15 cost 82 (min-conflicts) vs 347 (greedy) vs 667
  (cram); after a real quiz moved, repair moved 1 of 17 sessions and re-planning 5.
- Run: `python scheduler.py --week 7 [--method greedy]`, `python evaluate_scheduler.py [--quick | --strategies]`.
- Ergi also contributed the CMPSC 412, 413 and 457 syllabi and their answer keys (answer_key_extra.json).

## Syllabus extractor (Alex Watson)
- `to_lines` reads .txt, .pdf (pypdf) and .docx; each line becomes a shape symbol (`DATE+ASSESS`, `GRADE+PCT`,
  `MEET+DAYS+TIME`, ...); a line HMM (line_hmm.py) decodes MEETING / GRADING / SCHEDULE / DEADLINE / OTHER with
  Viterbi; rules (extractor_helpers.py) read meetings, grading weights, schedule rows and deadlines.
- Data: labeled_syllabus_lines.jsonl (3,045 lines, 16 syllabi); 17 held-out syllabi from 7 departments split into
  8 training (answer_key_train2.json) and 9 test (answer_key_test.json, scored once).
- Results: line HMM 84.4% vs keyword rules 64.0% (leave one syllabus out); on the 9 test syllabi grading weights
  34/40 (85%), meetings 6/9, deadline dates 6/37. Run `python evaluate_syllabi.py` and `python line_hmm.py`.
- In the app: Courses → upload a syllabus (syllabus_intake.py). For our own 5 courses the checked data is used by
  default and the extractor's version is offered next to it.

## Files
| File | What it does | Owner |
|---|---|---|
| app.py | Streamlit UI (all pages) | Anatoly |
| ui_components.py | HTML/CSS pieces of the design | Anatoly |
| services.py | Logic layer: plain data in/out | Anatoly |
| store.py, accounts.py | Saving each profile (profiles/ folder or Supabase), sign-in | Anatoly |
| reset_password.py | Sets a new password for a profile saved on this computer | Anatoly |
| scheduler.py | CSP model, five solving methods, repair, plan checker | Ergi |
| evaluate_scheduler.py, SCHEDULER_RESULTS.txt | Scheduler results tables (planning, changes, plan repair strategies) | Ergi |
| SCHEDULER_NOTES.md | Study-hours formula, CSP, methods and results | Ergi |
| syllabus_extractor.py, extractor_helpers.py | Syllabus extractor: file reading and field rules | Alex (final-week fixes: Anatoly) |
| line_hmm.py | Line-level HMM for syllabus lines | Alex |
| evaluate_syllabi.py | Extractor scores against the answer keys | Alex |
| syllabi/heldout/, answer_key_heldout.json, build_heldout_key.py | Held-out syllabi (7 departments) and their keys. Test only | Alex |
| answer_key_train2.json, answer_key_test.json | The held-out set split into training (8) and test (9) | Team |
| labeled_syllabus_lines.jsonl, EXTRACTOR_NOTES.md | Line labels and extractor notes | Alex, Anatoly |
| answer_key_extra.json | Answer keys for the teammates' courses (446, 412, 413, 457) | Alex, Ergi |
| interfaces.py | extract_syllabus() -> Alex's extractor, schedule() -> Ergi's scheduler | Alex / Ergi |
| announcement_parser.py | NLP: short messages -> structured changes | Anatoly |
| post_parser.py | NLP: full Canvas posts -> list of detected items | Anatoly |
| spelling.py | Fixes typos and short forms ("qiuz", "nxt tues") before reading | Anatoly |
| tagging.py | Word tags (COURSE/TYPE/DATE/TIME/TOPIC), tokenizer, rule-based tagger | Anatoly |
| hmm_tagger.py | Word HMM: training, Viterbi, forward-backward, Baum-Welch, comparisons | Anatoly |
| course_context.py | "Next class" dates and topic matching against the syllabus | Anatoly |
| estimates.py | Estimated quiz dates from syllabus rules and announced patterns | Anatoly |
| changes.py | Applies / undoes changes, keeps history | Anatoly |
| plan_repair.py | Plan repair: three strategies on the changed week, pin, undo (uses Ergi's methods) | Anatoly |
| what_if.py | What-if planning on a copy of the data | Anatoly |
| readiness.py | Course readiness score with explanations | Anatoly |
| syllabus_intake.py | Syllabus upload: runs the extractor, adds or removes a course | Anatoly |
| evaluate_posts.py, add_post.py, announcement_tests.json, samples/ | Reader accuracy on real posts; first-run scores | Anatoly |
| synthetic_posts.py, ANNOUNCEMENT_NOTES.md | Generated test posts (clean and messy) and reader results | Anatoly |
| labeled_announcements.jsonl, seed_labels.txt, build_dataset.py, LABELING_GUIDE.md | Word labels for the HMM | Team |
| syllabus_augment.py | Training sentences generated from syllabus topics | Anatoly |
| evaluate_predictions.py | How close syllabus and estimated dates were to the announced ones | Anatoly |
| other_courses.py | Course data for classmates' courses (never enters Anatoly's calendar) | Anatoly |
| loader.py, clock.py | Free time, busy time, deadlines; time format | Shared |
| syllaplan_fall2026.json | Course data for our 5 courses (also the answer key) | Shared |
| syllabi/ | Original syllabi: Anatoly's 5 courses, Alex's CMPSC 446, Ergi's CMPSC 412, 413 and 457 | Team |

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
  per word. The app only lets the HMM add a span when it is >= 90% sure (`hmm_tagger.CONFIDENCE`), and offers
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
- Pull before you start: `git pull origin master`.
- Never commit `state.json`, `profiles/` or `.streamlit/secrets.toml` (all in .gitignore).
- Keep the repository private: it holds other students' syllabi.

## AI-use disclosure
Parts of the code, the first drafts of the labels and the notes were drafted with Claude (Anthropic) and reviewed
by the team. The app itself calls no AI service: every model is trained and run locally in this code.
