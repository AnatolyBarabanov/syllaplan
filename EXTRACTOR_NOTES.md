# EXTRACTOR_NOTES.md

## Approach
The syllabus extractor uses a two-stage pipeline without hardcoding course IDs, filenames, or semester dates:

1. **Document Line Reader (`to_lines`)**: Reads `.txt`, `.pdf` (via `pypdf`), and `.docx` (paragraphs and table rows) into clean lines.
2. **Line-Level HMM (`LineHMMTagger` in `line_hmm.py`)**: Maps each line to a structural observation symbol (`DATE+ASSESS`, `WEEK+TOPIC`, `MEET+DAYS+TIME`, `GRADE+PCT`, `PCT`, `PTS`, `DEADLINE+DATE`, `OTHER`) and decodes hidden states (`MEETING`, `GRADING`, `SCHEDULE`, `DEADLINE`, `OTHER`) using smoothed transition/emission probabilities and Viterbi decoding.
3. **Targeted Extraction Rules (`extractor_helpers.py`, `syllabus_extractor.py`)**: Runs meeting parsing on `MEETING` lines, grading percentage/point extraction and normalization on `GRADING` lines, schedule/event parsing on `SCHEDULE` lines, and sentence deadline extraction on `DEADLINE` lines, inferring term and year from the syllabus header.

## Data split (decided Dec 7, 2026, before the last round of work)

| Set | Syllabi | Used for |
| --- | --- | --- |
| Development | our 5 courses + 4 extra (CMPSC 446, 412, 413, 457) | labels, writing rules |
| Training 2 | 8 of the former held-out syllabi: CMPSC 472 (FA26, SP26), CMPSC 487W (FA26, SP26), CMPSC 462, CAS 352, ENGL 202C, BA 243 (`answer_key_train2.json`) | labels, writing rules |
| **Test** | the other 9: CMPSC 412 (FA25), 497 (FA25), 430, 497-002, 445, 446 (canvas), AMST 106, CRIMJ 459, INART 115 (`answer_key_test.json`) | **scored once at the end; never labeled, never read while writing rules** |

Both 472 syllabi and both 487W syllabi went into training together, so no test syllabus has a twin in training.

## Line-Level HMM Results (Leave-One-Document-Out CV)

| Labeled data | Documents | Lines | HMM line accuracy | Keyword rules |
| --- | --- | --- | --- | --- |
| First version (Alex) | 2 | 382 | 40.8% | 75.9% |
| Relabel of the development syllabi | 8 | 1741 | 83.7% | 58.2% |
| **+ 8 training-2 syllabi** | **16** | **3045** | **84.4%** | 64.0% |

Per state (HMM recall / rules recall): GRADING 98% / 90%, OTHER 86% / 79%, SCHEDULE 81% / 6%,
MEETING 26% / 56%, DEADLINE 24% / 48%. MEETING and DEADLINE lines are rare (27 and 25), so the
extractor also runs the meeting parser on lines the keyword rules call MEETING.

Labeling guide used for the line labels:
- MEETING: when and where the class meets (days and times, classroom, class Zoom link). Office
  hours are OTHER.
- GRADING: grading components and their weights (a component name and its percentage or points on
  the next line are both GRADING). The letter-grade scale is OTHER.
- SCHEDULE: every line of the course schedule table (week or date, day, topic, assessment).
- DEADLINE: a course assessment's due date or timing outside the table. University calendar dates
  (add/drop, graduation) and late-penalty policies are OTHER.
- OTHER: everything else.
Labels were drafted with AI help and reviewed by the team. Test syllabi were never labeled.

## Extraction Results (`python evaluate_syllabi.py`)

**Test set: 9 syllabi, scored once** (before = the version at the start of Dec 7's last round):

| Field | Before | After |
| --- | --- | --- |
| Syllabi read | 9/9 | 9/9 |
| Course code | 7/9 | 7/9 |
| Class meetings exactly right | 5/9 (56%) | **6/9 (67%)** |
| Grading weights found | 28/40 (70%) | **34/40 (85%)** |
| Deadline dates found | 7/37 (19%) | 6/37 (16%) |
| Dates found that are not in the key | 27 | **20** |

Training and development sets (used to write the rules, so optimistic):

| Field | Training 2 (8) | Development (9) |
| --- | --- | --- |
| Class meetings | 8/8 | 7/9 |
| Grading weights | 35/39 (90%) | 35/38 (92%) |
| Deadline dates | 36/52 (69%) | 49/80 (61%) |

For comparison, Alex's first version on all 17 former held-out syllabi: 5/17 read, grading 20/79, dates 0/89.

What the rules do now:
- meetings: short day letters ("T, Th", "TR", "MW"), no Monday-Friday guess, office hours skipped,
  "9:05PM-10:20AM" read as AM, meeting parser also on lines the keyword rules call MEETING;
- grading: a percentage or "600 points" on its own line joins the component name above it; labels with
  digits or brackets are read; "100 points Technical Manual" is read; letter-grade scales, late-penalty
  lines and "Total" rows are skipped; points become weights (600/800 = 75%);
- schedule tables: a row without its own date uses the date or week number above it; "To be decided"
  stops that; "Sep 22, 24 | ..." rows become a two-day window; a row is a deadline only if it says
  something is due, submitted, presented or taken;
- weeks to dates: "Week 7" or "the 7th week" becomes the class days of that week, counted from the first
  day of classes (or the usual Penn State start: first Monday after Aug 20 / second Monday of January);
- final exam: finals week from the syllabus's calendar list, or Monday-Thursday after classes end;
- events get their share of the matching grading weight, so the scheduler plans study time by weight.

Why test dates stay low: the improvements in dates came from table layouts that the test syllabi mostly
don't use. Test syllabi put dates in Canvas ("dates will be announced"), give dates only for some
assessments, or list quizzes and their dates in separate places. Dates are the clearest next step:
more training syllabi with these layouts, and linking an assessment to a date in another column.

## Known Limits
* Scanned image-only PDFs without embedded text return empty text from `pypdf`.
* Small training sets can cause tie-breaking or state-transition bias on rare line layouts.
* Week-only or relative schedule items without explicit dates remain week-based or undated until announced.

## AI Usage
Generative AI was used to help draft, structure, and debug the line-level HMM, extraction helpers, evaluation script, and notes; all code and results were reviewed and tested.
