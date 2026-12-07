# Announcement reader: data, training and results (Dec 7, 2026)

## Real posts
- 24 test posts in `announcement_tests.json` (dev posts, typed examples, and 10 posts first scored unseen).
- **First run on unseen posts (the honest number, kept as recorded):** 53/72 fields (74%) on 10 posts from
  2 professors (Dr. Yang 24/24, Dr. Ameer 29/48).
- After fixes, all 24 posts: items found 26/26 (precision 100%, recall 100%); course, type, date, time and
  matched event 100%; topics 96%. The one topic miss was the professor's own typo ("Infrence");
  with the spelling step (below) it is read as "Inference" and topics are 100%.
  These posts were used while fixing, so this is not a test score.

## Labeled sentences for the word tagger (HMM)
- Before: 61 sentences from 34 sources. Now: **152 sentences from 55 sources** (1,600 words).
  Added: development posts, typed examples, announcement-like lines from development syllabi, and the
  8 posts that had been scored unseen (labeled only after their first-run score was recorded).
- Leave-one-source-out cross-validation, all-tags F1:

| Model | 61 sentences | 152 sentences |
| --- | --- | --- |
| HMM | 55% | 58% |
| HMM + syllabus sentences (weight 0.25) | 59% | 58% |
| Rules | 95% | 83% |
| Rules + HMM (the app) | 95% | 83% |

  The rules drop because the new sentences are more varied than the ones the rules were written on;
  83% is the more honest number.

## Generated announcements (`synthetic_posts.py`)
Real posts are few, so we generate announcements from patterns filled with real course names, syllabus
topics, dates and times. We know the right answer for each one. Three separate sets of patterns:

| Set | Use |
| --- | --- |
| TRAIN patterns (300 labeled sentences) | extra training sentences for the HMM |
| DEV patterns (200 posts) | find and fix the reader's mistakes |
| TEST patterns (200 posts) | written before any fix; scored once before and once after; mistakes never looked at |

Reader on the 200 generated TEST posts:

| Field | Before | After |
| --- | --- | --- |
| Item found | 200/200 | 200/200 |
| Course | 173 (86%) | **191 (96%)** |
| Type | 191 (96%) | 191 (96%) |
| Date | 193 (96%) | **198 (99%)** |
| Time | 190 (95%) | **200 (100%)** |
| Topics | 140 (70%) | **178 (89%)** |
| **All fields right** | **126 (63%)** | **170 (85%)** |

(DEV posts: 66% -> 92% all fields right.) Generated text is cleaner than real posts, so these numbers
are optimistic; the real-post first run (74%) stays the honest number.

Do generated sentences help the HMM? No: added to training they did not help on real sentences
(HMM 57.8% at weight 0.1, 44.8% at weight 1.0, vs 57.5% without). Generated sentences are too regular,
so the app keeps training only on real labeled sentences plus syllabus sentences.

## Messy posts: typos and short forms (`spelling.py`)
Real students and professors type fast ("quizz", "nxt tues", "Novmber", "mid-term", "Infrence").
`synthetic_posts.py --messy` makes the same generated posts messy: about 12% of words get a typo
(a letter swapped, dropped or doubled, never the first letter) or a short form (tues, thurs, nxt, tmrw,
lec), half the posts are all lowercase and half lose their periods. Numbers and course codes stay.

The fix is a spelling step before the reader (`spelling.fix`):
1. short forms -> full words ("tues" -> "Tuesday", "nxt" -> "next", "mid-term" -> "midterm");
2. the words the reader depends on most (quiz, exam, final, next, class, days, months) are corrected
   when one letter is off ("qiz", "eam", "nxet"), or two for long words ("modnay", "friady");
3. other words are matched to the course's syllabus topic words (similarity >= 0.84, same first letter):
   "parsre" -> "parser", "Reinforcement Learing" -> "Learning".
A word is never changed if it is a known English word: every word seen at least twice in the 16 labeled
syllabi (about 1,950 words), with endings (-s, -ed, -ing), plus common words. On the 152 real labeled
sentences the step changes only "Mid-term" -> "Midterm" and "Wed" -> "Wednesday".

| Generated set | All fields right before | After spelling step |
| --- | --- | --- |
| Clean DEV | 92% | 92% (unchanged) |
| Clean TEST | 85% | 85% (unchanged) |
| Messy DEV (debugged) | 41% | **90%** |
| Messy TEST (scored once before, once after) | 35% | **79%** |

Messy TEST after, by field: found 100%, course 93%, type 94%, date 99%, time 100%, topics 84%
(before: 94, 86, 68, 78, 94, 60). Remaining misses are mostly the same topic-wording misses as on clean posts.

## Reader fixes (all found on DEV posts)
- topics: a topic part can be split on "and" ("Search Trees and Hash Tables" -> "Search Trees");
- topics: in a long post with one assessment, topics named in the following sentences count
  ("The quiz is on Tuesday. It includes Search Trees and Hash Tables.");
- topics: a professor's numbered lecture list after "the following lectures:" / "topics including:"
  is used as written ("11.(Bayesian Networks)", "19.KnowledgeRepresentation" -> "Knowledge Representation");
- course: a long post with no course code can name the course ("a quick note about compilers",
  "for 441") when only one course is named; "AI tools" does not count;
- time: short messages read time ranges like "from 11:15am to 12:05pm".

Run: `python evaluate_posts.py`, `python synthetic_posts.py` (add `--messy`, `--dev`), `python hmm_tagger.py`.
