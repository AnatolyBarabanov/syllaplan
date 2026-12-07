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

| Field | First submission | + meeting-day fix | + new labels and table fixes | Our 5 courses (dev) |
| --- | --- | --- | --- | --- |
| Syllabi read (txt, pdf, docx) | 17/17 | 17/17 | 17/17 | 5/5 |
| Course code | 15/17 | 15/17 | 15/17 | 4/5 |
| Class meetings exactly right | 3/17 | 4/17 | **10/17** | 5/5 |
| Grading weights found | 34/79 | 34/79 | **45/79 (57%)** | 19/25 |
| Deadline dates found | 5/89 | 5/89 | **8/89 (9%)** | 9/56 |
| Dates found that are not in the key | 19 | 19 | **3** | 2 |

All held-out columns are on the 17 held-out syllabi. Code fixes on Dec 7 (with the old labels they
give meetings 10/17, grading 39/79, dates 5/89; the new labels add the rest):
- short day letters ("T, Th", "TR", "MW") are read, and a line with no days no longer becomes Monday-Friday;
- the meeting parser also runs on lines the keyword rules call MEETING;
- a grading percentage on its own line is joined to the component name on the line above;
- inside a schedule table, a row without its own date uses the last date above it
  (tables are often split into date / day / topic / "Quiz-1" lines).

Deadline dates are still the weakest part: most syllabi give weeks or date ranges, or list the
assessments in a separate column, which the rules don't connect to dates yet.

## Known Limits
* Scanned image-only PDFs without embedded text return empty text from `pypdf`.
* Small training sets can cause tie-breaking or state-transition bias on rare line layouts.
* Week-only or relative schedule items without explicit dates remain week-based or undated until announced.

## AI Usage
Generative AI was used to help draft, structure, and debug the line-level HMM, extraction helpers, evaluation script, and notes; all code and results were reviewed and tested.
