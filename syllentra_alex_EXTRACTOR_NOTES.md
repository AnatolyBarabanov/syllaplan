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

| Field | Precision | Recall | F1 |
| --- | --- | --- | --- |
| Syllabi read | - | - | - |
| Course code | - | - | - |
| Meeting times | - | - | - |
| Grading weights | - | - | - |
| Deadline type | - | - | - |
| Deadline date | - | - | - |

*(Replace the held-out evaluation cells above after running a single un-tuned pass of `evaluate_syllabi.py` on the held-out set.)*

## Known Limits
* Scanned image-only PDFs without embedded text return empty text from `pypdf`.
* Small training sets can cause tie-breaking or state-transition bias on rare line layouts.
* Week-only or relative schedule items without explicit dates remain week-based or undated until announced.

## AI Usage
Generative AI was used to help draft, structure, and debug the line-level HMM, extraction helpers, evaluation script, and notes; all code and results were reviewed and tested.
