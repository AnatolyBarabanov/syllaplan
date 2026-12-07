# EXTRACTOR_NOTES.md

## Approach
The syllabus extractor uses a two-stage pipeline without hardcoding course IDs, filenames, or semester dates:

1. **Document Line Reader (`to_lines`)**: Reads `.txt`, `.pdf` (via `pypdf`), and `.docx` (paragraphs and table rows) into clean lines.
2. **Line-Level HMM (`LineHMMTagger` in `line_hmm.py`)**: Maps each line to a structural observation symbol (`DATE+ASSESS`, `WEEK+TOPIC`, `MEET+DAYS+TIME`, `GRADE+PCT`, `PCT`, `PTS`, `DEADLINE+DATE`, `OTHER`) and decodes hidden states (`MEETING`, `GRADING`, `SCHEDULE`, `DEADLINE`, `OTHER`) using smoothed transition/emission probabilities and Viterbi decoding.
3. **Targeted Extraction Rules (`extractor_helpers.py`, `syllabus_extractor.py`)**: Runs meeting parsing on `MEETING` lines, grading percentage/point extraction and normalization on `GRADING` lines, schedule/event parsing on `SCHEDULE` lines, and sentence deadline extraction on `DEADLINE` lines, inferring term and year from the syllabus header.

## Line-Level HMM Results (Leave-One-Document-Out CV)

| Labeled data | Documents | Lines | HMM line accuracy | Keyword rules |
| --- | --- | --- | --- | --- |
| First version (Alex) | 2 | 382 | 40.8% | 75.9% |
| Dec 7 relabel (8 development syllabi) | 8 | 1741 | **83.7%** | 58.2% |

With 2 documents, each fold trained on one syllabus, so the HMM could not generalize. On Dec 7 the
labels were redone with one written guide (below) on all 8 readable development syllabi (the .doc
file for CMPSC 457 has no readable text). With 8 documents the HMM beats the keyword rules by 25
points, mostly because it learns that schedule tables continue over many short lines.

Per state (HMM recall / rules recall): SCHEDULE 95% / 4%, GRADING 100% / 89%, OTHER 81% / 75%,
MEETING 44% / 50%, DEADLINE 33% / 43%. MEETING and DEADLINE are rare (16 and 21 lines), so the
extractor also runs the meeting parser on lines the keyword rules call MEETING.

Labeling guide used for the line labels:
- MEETING: when and where the class meets (days and times, classroom, class Zoom link). Office
  hours are OTHER.
- GRADING: grading components and their weights (a component name and its percentage on the next
  line are both GRADING). The letter-grade scale is OTHER.
- SCHEDULE: every line of the course schedule table (week or date, day, topic, assessment).
- DEADLINE: a course assessment's due date or timing outside the table ("Mid-term will be on the
  7th week", "Final Project Deliverables due dates will be announced"). University calendar dates
  (add/drop, graduation) and late-penalty policies are OTHER.
- OTHER: everything else.
Held-out syllabi were never labeled.

## Extraction Results (`python evaluate_syllabi.py`, run Dec 7, 2026)

Held-out = 17 syllabi never labeled or used to write rules. Dev = our 5 courses + 4 extra syllabi.

| Field (held-out) | First submission | + new labels, table fixes | + weeks to dates, finals, grading | Dev (9 syllabi) |
| --- | --- | --- | --- | --- |
| Syllabi read (txt, pdf, docx) | 17/17 | 17/17 | 17/17 | 9/9 |
| Course code | 15/17 | 15/17 | 15/17 | 8/9 |
| Class meetings exactly right | 3/17 | 10/17 | **10/17 (59%)** | 6/9 |
| Grading weights found | 34/79 (43%) | 45/79 (57%) | **53/79 (67%)** | 33/38 (87%) |
| Deadline dates found | 5/89 (6%) | 8/89 (9%) | **20/89 (22%)** | 47/80 (59%) |
| Dates found that are not in the key | 19 | 3 | 37 | 18 |

What changed on Dec 7 (all written from the development syllabi):
- line labels redone on 8 development syllabi (see above);
- meetings: short day letters ("T, Th", "TR", "MW"), no Monday-Friday guess, meeting parser also on
  lines the keyword rules call MEETING;
- grading: a percentage on its own line joins the component name above it; labels with digits or
  brackets ("Midterm Exam (7th week) 15%") are read; letter-grade scales ("A 100% to 93%") are skipped;
- schedule tables: a row without its own date uses the date or week number above it ("7 Midterm exam
  Quiz", a line that is just "7"); "To be decided" rows stop that;
- weeks to dates: "Week 7" or "the 7th week" becomes the class days of that week, counted from the first
  day of classes ("Classes begin", "Course Duration"), or the usual Penn State start if none is given;
- final exam: the finals week from the syllabus's calendar list, or Monday-Thursday after the last day
  of classes; a final exam is added when the grading has one;
- events get their share of the matching grading weight (6 quizzes share "Quizzes 15%"), so the
  scheduler plans study time by grade weight.

Why held-out dates stay low: many held-out syllabi keep dates in a separate column from the
assessment, give "Week 6" with no start date, or say dates are announced in Canvas (nothing to find).
The extra dates (37) come mostly from schedule rows that mention a quiz or project topic on a date
that isn't the due date. Moving more held-out syllabi into training would raise these numbers, but
then they would no longer be an honest test.

## Known Limits
* Scanned image-only PDFs without embedded text return empty text from `pypdf`.
* Small training sets can cause tie-breaking or state-transition bias on rare line layouts.
* Week-only or relative schedule items without explicit dates remain week-based or undated until announced.

## AI Usage
Generative AI was used to help draft, structure, and debug the line-level HMM, extraction helpers, evaluation script, and notes; all code and results were reviewed and tested.
