# EXTRACTOR_NOTES.md

## Approach
The syllabus extractor uses a two-stage pipeline without hardcoding course IDs, filenames, or semester dates:

1. **Document Line Reader (`to_lines`)**: Reads `.txt`, `.pdf` (via `pypdf`), and `.docx` (paragraphs and table rows) into clean lines.
2. **Line-Level HMM (`LineHMMTagger` in `line_hmm.py`)**: Maps each line to a structural observation symbol (`DATE+ASSESS`, `WEEK+TOPIC`, `MEET+DAYS+TIME`, `GRADE+PCT`, `PCT`, `PTS`, `DEADLINE+DATE`, `OTHER`) and decodes hidden states (`MEETING`, `GRADING`, `SCHEDULE`, `DEADLINE`, `OTHER`) using smoothed transition/emission probabilities and Viterbi decoding.
3. **Targeted Extraction Rules (`extractor_helpers.py`, `syllabus_extractor.py`)**: Runs meeting parsing on `MEETING` lines, grading percentage/point extraction and normalization on `GRADING` lines, schedule/event parsing on `SCHEDULE` lines, and sentence deadline extraction on `DEADLINE` lines, inferring term and year from the syllabus header.

## Line-Level HMM Results (Leave-One-Document-Out CV)
* Labeled documents evaluated: 2
* Total labeled lines: 382
* Line-level HMM accuracy: 40.84%
* Keyword baseline accuracy: 75.92%

Why the HMM is below the keyword baseline: it was trained on only 2 labeled syllabi (382 lines), so in
leave-one-document-out each fold learns from a single document and its transition and emission estimates
don't carry over to a different layout. More labeled syllabi are needed before the HMM can beat the rules.

## Extraction Results (`python evaluate_syllabi.py`, run Dec 7, 2026)

| Field | Held-out (17 syllabi, not tuned on) | Our 5 courses (dev) |
| --- | --- | --- |
| Syllabi read (txt, pdf, docx) | 17/17 (100%) | 5/5 (100%) |
| Course code | 15/17 (88%) | 4/5 (80%) |
| Class meetings exactly right (days + start + end) | 4/17 (24%) | 5/5 (100%) |
| Grading weights found | 34/79 (43%) | 11/25 (44%) |
| Deadline dates found | 5/89 (6%) | 3/56 (5%) |
| Dates found that are not in the key | 19 | 8 |

Earlier version for comparison (first submission, held-out): 5/17 syllabi read, grading 20/79, dates 0/89.

Fix on Dec 7: short day letters ("T, Th", "TR", "MW") are now read, and a line with no days no longer
defaults to Monday-Friday (meetings on our courses went from 3/5 to 5/5, held-out from 3/17 to 4/17).

Deadline dates are the weakest part: most syllabi give dates in schedule tables with weeks or ranges
(e.g. "Week 6", "Oct 6-10"), which the schedule rules don't turn into dates yet.

## Known Limits
* Scanned image-only PDFs without embedded text return empty text from `pypdf`.
* Small training sets can cause tie-breaking or state-transition bias on rare line layouts.
* Week-only or relative schedule items without explicit dates remain week-based or undated until announced.

## AI Usage
Generative AI was used to help draft, structure, and debug the line-level HMM, extraction helpers, evaluation script, and notes; all code and results were reviewed and tested.
