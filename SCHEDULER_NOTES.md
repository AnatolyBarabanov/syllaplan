# Study scheduler notes (Ergi)

## Files
| File | What |
|---|---|
| `scheduler.py` | CSP model, 5 methods, `plan()`, `repair()`, `check()` |
| `evaluate_scheduler.py` | Results tables (planning + change scenarios) |
| `interfaces.py` | Only the body of `schedule()` changed: it calls `scheduler.plan(...)` |

```
python scheduler.py --week 7                    # print the plan for a week
python scheduler.py --week 7 --method greedy
python evaluate_scheduler.py                    # full tables (~1 min)
python evaluate_scheduler.py --quick
```

## Study-hours formula (and why)
`minutes = base × grade weight × familiarity (× 0.5 if the quiz is only estimated)`, rounded to 30 min.

- **Quizzes and exams:** base = 20 h per 100% of the grade. That gives 3 h for a 15% midterm and 30 min for a 2.5% quiz, the example in the brief. Clamped to 30 min – 8 h.
- **Projects, presentations and homework:** base = 40 h. Doing the work takes longer than reviewing, so it gets twice the base. A 12.5% 488 sprint deliverable gets 5 h. Clamped to 1 – 12 h.
- **Missing weight** (for example, CMPSC 460 quizzes): use a default for the type (quiz 2.5%, exam 15%, final 20%, project 10%).
- **Estimated quizzes:** half the time until the quiz is announced. Then the estimate is replaced and the full time is planned.
- **Block size:** study blocks of about 60 min (30–90 min). Work blocks of about 150 min (2–3 h, because coding needs long focus). No block is longer than the daily maximum.
- **Lead window:** the number of days before a deadline when work on it may start. Uses the student's `lead_days` setting, otherwise quiz 3 days, exam 7, final 10, project 14, presentation 7.

## CSP
- **Variables:** one per block.
- **Domain:** (day, start) values on a 30-minute grid inside the free slots from `loader.free_slots`, on days in the lead window before the deadline, from today on, skipping days off.
- **Hard constraints:** no overlaps, the daily maximum, and every block before its deadline (this one is built into the domains). Blocks of the same deadline are also kept in time order. That only removes symmetric duplicates of the same plan.
- **Soft cost** (lower is better):
  - two blocks of one deadline on the same day
  - study the night before
  - study more than 4 days early
  - project work in the last 3 days
  - blocks after 21:00 or before 09:00
  - (hours per day)², so the load is even across days
  - 1000 per hour of study that could not be placed

The five methods:
- **cram:** each block as late as possible.
- **greedy:** in deadline order, each block takes the first slot that fits.
- **backtracking:** chronological backtracking.
- **heuristic:** MRV with degree tie-break, LCV combined with the soft cost, forward checking, and branch and bound.
- **minconflicts:** the heuristic plan, then min-conflicts local search to spread sessions out.

`repair()` maps the old sessions onto the new problem, keeps every one that is still legal, and runs min-conflicts with a penalty on every move.

## Results so far (full run)
- **Hard rules:** every method breaks 0 rules in every scenario.
- **Normal weeks:** all methods place 100%. The heuristic methods spread each deadline over more days (week 7: 1.43 days per deadline vs 1.00 for greedy) and cut the soft cost about 7× (week 7: 30 vs 223). Cramming puts 100% of study on the night before.
- **Daily balance** (standard deviation of study hours per day, a metric the proposal names): week 7 is 0.77 h for the heuristic plan, 1.51 for greedy and 1.24 for cram.
- **Ergi's 412/413/457 projects:** project work is spread over 3.5 days per deadline, vs 1.75 for greedy.
- **Tight week 4** (evening job, max 1.5 h/day): greedy places 91% and backtracking finds the full plan. This is the case in the milestone, "finds a plan where greedy fails".
- **Tight week 15** (max 4 h/day): greedy reaches 100% here, but the heuristic plan costs 157 vs 217 for greedy.
- **Tight week 15** (max 3 h/day): nothing fits completely. Every method returns its best partial plan (91%), and `scheduler.last_report["unplaced"]` lists what is missing.
- **Changes:** repair moves 0–1 of 17 sessions; re-planning from scratch moves 0–6. Repair takes under 1 ms, re-planning 1 s.
- **441 Quiz-3 moved later:** repair still moves 1 session, because the 3-day lead window moved with the quiz.

## Tell Anatoly
1. **The daily maximum never reaches the scheduler.** The Settings value `daily_max_hours` is dropped by `services.prefs_of()`, and `loader.Preferences` has no field for it. The scheduler reads `getattr(prefs, "daily_max_hours", 6)`, so it only needs to be passed through.
2. **`repair()` is ready to connect to the Add change page.** Call it with the sessions shown before the change and the updated data. `scheduler.last_report["unplaced"]` can drive a "this didn't fit, start earlier" warning.
3. **The parser misreads the 441 Quiz-3 post.** `announcement_parser.parse()` on `samples/441_quiz3_next_class.txt` returns Oct 6, but the post says the next class, 10-08-2026. The evaluation sets Oct 8 directly for that scenario.

## Known limits
- Finished sessions are not subtracted from what a deadline needs, because `schedule()` doesn't receive `done_sessions`. Days before today are not planned.
- Heuristic search uses up to 1 s per plan. Results are cached, so moving around the app stays fast after the first view of a week.
- Repair only places new blocks into free time. It never bumps an existing block to make room.

## AI-use disclosure
This code was drafted with Claude (Anthropic). Disclose that in the report's AI-use section, and make sure you can explain every function. The brief says the scheduler must be your own work.
