# How to label announcement sentences

Every word gets one tag. Consistency matters more than any single choice: if two people
label the same phrase differently, the HMM learns noise. When unsure, follow the examples here.

| Tag | What it marks | Examples (tagged words in brackets) |
|---|---|---|
| COURSE | Course code or course name | [CMPSC 441], [Algorithms] quiz, [AI] midterm |
| TYPE | Kind of assessment | [Quiz]-4, [midterm exam], [final project presentation], [Quiz] 3 |
| DATE | When it happens, including relative words | [next Tuesday (10-13-2026)], [next class], [on Oct. 14 (Wednesday)], [Week 7] |
| TIME | Clock time | [11:15am - 12:05pm], at [2 pm] |
| TOPIC | What it covers | [Lecture note-6 and Lecture note-7], [Constraint Satisfaction Problems], [hash tables] |
| O | Everything else | rules, greetings, "Good luck!", materials allowed, room numbers |

## Rules for tricky cases

1. **Numbers belong to their word.** "Quiz-4", "Quiz 3": the number is part of TYPE.
   "Lecture note-6": the number is part of TOPIC.
2. **Dates include their brackets and weekday.** "next Tuesday (10-13-2026)" is one DATE span.
   "on" before a date stays O.
3. **Ranges with no topic names are O.** "everything up to today", "lectures since the last quiz"
   describe a range, not a topic: tag them O. (The parser handles them with rules.)
4. **Durations are O.** "15 minutes", "50 minutes": O. Only clock times are TIME.
5. **Posting dates are O.** "Posted Oct 8 3:14pm" and author names are O: they say when the post
   was written, not when the assessment is.
6. **Mentions of an assessment in rules are still TYPE.** "during the quiz": [quiz] is TYPE.
7. **Policy sentences are all O.** "You may not use your mobile phone": use "Nothing to tag".

## Workflow

- Use the Label data page. Tags are pre-filled by the current model: fix only what is wrong.
- One source name per post (the page fills it in for queued sentences).
- Labels are saved to `labeled_announcements.jsonl` with your name; the HMM retrains on save.
- Goal: 200 labeled sentences. Run `python hmm_tagger.py` afterwards to see the effect.
