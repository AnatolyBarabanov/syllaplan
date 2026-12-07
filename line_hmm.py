"""
Line-level Hidden Markov Model (HMM) for Syllentra syllabus extraction.

Labels each syllabus line with one of five hidden states:
    MEETING, GRADING, SCHEDULE, DEADLINE, OTHER

Observations capture structural line features (dates, times, percentages, points,
week numbers, day patterns, and category keywords) combined into a compact symbol
like DATE+ASSESS, PCT, TIME+DAYS, WEEK+TOPIC, or OTHER, trained with add-k
smoothing and decoded via Viterbi.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

STATES = ["MEETING", "GRADING", "SCHEDULE", "DEADLINE", "OTHER"]
START, END = "<s>", "</s>"

DATE_RE = re.compile(
    r"\b(?:\d{1,2}/\d{1,2}(?:/\d{2,4})?|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:,?\s+\d{4})?)\b",
    re.I,
)
TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\s*(?:am|pm)?\b|\b\d{1,2}\s*(?:am|pm)\b", re.I)
PCT_RE = re.compile(r"\d+(?:\.\d+)?\s*%")
PTS_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:pts?|points?)\b", re.I)
WEEK_RE = re.compile(r"\b(?:week|wk)\s*\d{1,2}\b|^\s*\d{1,2}\s*[:\-–]", re.I)
DAY_RE = re.compile(
    r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun|mwf|m/w/f|t/th|tth|tuth|mowe|mo|tu|we|th|fr)\b",
    re.I,
)
MEETING_KW_RE = re.compile(
    r"\b(?:meeting|class\s+hours|lecture\s+hours|day/time|meets?|room|bldg|building|hall|zoom|in[\s\-]+person|online|location)\b",
    re.I,
)
GRADING_KW_RE = re.compile(
    r"\b(?:grading|grade|evaluation|weight|breakdown|components?|participation|homework|assignments?|midterm|final|late\s+penalty|points?)\b",
    re.I,
)
DEADLINE_KW_RE = re.compile(
    r"\b(?:due|deadline|submit|submission|by\s+\d|by\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)|no\s+later\s+than|cut[\s\-]?off|window|period)\b",
    re.I,
)
ASSESSMENT_KW_RE = re.compile(
    r"\b(?:quiz|quizzes|exam|exams|midterm|final|project|presentation|presentations|proposal|deliverable|peer\s+(?:review|evaluation))\b",
    re.I,
)
TOPIC_KW_RE = re.compile(
    r"\b(?:schedule|topics?|module|chapter|lecture|unit|overview|introduction|search|algorithms?|trees?|graphs?|logic|parsing|compiler|sorting|heaps?|dynamic)\b",
    re.I,
)


def line_observation(line: str) -> str:
    """Map a syllabus line to a structural observation symbol."""
    s = (line or "").strip()
    if not s:
        return "EMPTY"

    has_date = bool(DATE_RE.search(s))
    has_time = bool(TIME_RE.search(s))
    has_pct = bool(PCT_RE.search(s))
    has_pts = bool(PTS_RE.search(s))
    has_week = bool(WEEK_RE.search(s))
    has_day = bool(DAY_RE.search(s))
    has_meet = bool(MEETING_KW_RE.search(s))
    has_grade = bool(GRADING_KW_RE.search(s))
    has_due = bool(DEADLINE_KW_RE.search(s))
    has_assess = bool(ASSESSMENT_KW_RE.search(s))
    has_topic = bool(TOPIC_KW_RE.search(s))

    # High-signal composite symbols first
    if has_due and (has_date or has_time or has_assess):
        return "DEADLINE+DATE" if has_date else "DEADLINE+TIME"
    if has_meet and (has_day or has_time):
        return "MEET+DAYS+TIME" if (has_day and has_time) else "MEET+TIME"
    if has_day and has_time and not has_date:
        return "DAYS+TIME"
    if has_pct and has_grade:
        return "GRADE+PCT"
    if has_pct:
        return "PCT"
    if has_pts:
        return "PTS"
    if has_week and (has_topic or has_assess or has_date):
        return "WEEK+TOPIC"
    if has_date and (has_assess or has_topic):
        return "DATE+ASSESS" if has_assess else "DATE+TOPIC"
    if has_topic and not has_grade and not has_due:
        return "TOPIC"
    if has_grade:
        return "GRADE"
    if has_due:
        return "DUE"
    if has_assess:
        return "ASSESS"
    return "OTHER"


def keyword_line_label(line: str) -> str:
    """Simple keyword baseline for comparing against the HMM."""
    s = (line or "").strip()
    if not s:
        return "OTHER"
    has_date = bool(DATE_RE.search(s))
    has_time = bool(TIME_RE.search(s))
    has_pct = bool(PCT_RE.search(s) or PTS_RE.search(s))
    has_week = bool(WEEK_RE.search(s))
    has_day = bool(DAY_RE.search(s))
    has_meet = bool(MEETING_KW_RE.search(s))
    has_due = bool(DEADLINE_KW_RE.search(s))
    has_assess = bool(ASSESSMENT_KW_RE.search(s))
    has_grade = bool(GRADING_KW_RE.search(s))

    if has_due and (has_date or has_assess or has_time):
        return "DEADLINE"
    if (has_meet and (has_day or has_time)) or (has_day and has_time and not has_date):
        return "MEETING"
    if has_pct or (has_grade and not has_date):
        return "GRADING"
    if has_week or (has_date and (has_assess or TOPIC_KW_RE.search(s))):
        return "SCHEDULE"
    return "OTHER"


class LineHMMTagger:
    """First-order HMM over line feature observations with add-k smoothing and Viterbi."""

    def __init__(self, emission_k: float = 0.05, transition_k: float = 0.5):
        self.ek = float(emission_k)
        self.tk = float(transition_k)
        self.trans: dict[str, dict[str, float]] = {}
        self.emit: dict[str, dict[str, float]] = {}
        self.vocab: set[str] = set()

    def train(self, sequences: list[tuple[list[str], list[str]]]) -> "LineHMMTagger":
        trans_counts: dict[str, Counter] = defaultdict(Counter)
        emit_counts: dict[str, Counter] = defaultdict(Counter)
        obs_set: set[str] = {
            "OTHER", "EMPTY", "DEADLINE+DATE", "DEADLINE+TIME",
            "MEET+DAYS+TIME", "MEET+TIME", "DAYS+TIME", "GRADE+PCT",
            "PCT", "PTS", "WEEK+TOPIC", "DATE+ASSESS", "DATE+TOPIC",
            "TOPIC", "GRADE", "DUE", "ASSESS",
        }

        for obs_seq, state_seq in sequences:
            prev = START
            for o, st in zip(obs_seq, state_seq):
                trans_counts[prev][st] += 1.0
                emit_counts[st][o] += 1.0
                obs_set.add(o)
                prev = st
            trans_counts[prev][END] += 1.0

        self.vocab = obs_set
        num_next_states = len(STATES) + 1
        for p in [START] + STATES:
            denom = sum(trans_counts[p].values()) + self.tk * num_next_states
            self.trans[p] = {
                t: math.log((trans_counts[p][t] + self.tk) / denom)
                for t in STATES + [END]
            }

        vocab_list = sorted(self.vocab) + ["<UNK>"]
        for st in STATES:
            denom = sum(emit_counts[st].values()) + self.ek * len(vocab_list)
            self.emit[st] = {
                o: math.log((emit_counts[st][o] + self.ek) / denom)
                for o in vocab_list
            }
        return self

    def _e(self, state: str, obs: str) -> float:
        row = self.emit.get(state, {})
        if obs in row:
            return row[obs]
        return row.get("<UNK>", -12.0)

    def tag_obs(self, obs_seq: list[str]) -> list[str]:
        if not obs_seq:
            return []
        best: list[dict[str, float]] = [
            {st: self.trans[START][st] + self._e(st, obs_seq[0]) for st in STATES}
        ]
        back: list[dict[str, str]] = [{}]

        for i in range(1, len(obs_seq)):
            cur_best: dict[str, float] = {}
            cur_back: dict[str, str] = {}
            for st in STATES:
                prev_st, prev_score = max(
                    ((p, best[i - 1][p] + self.trans[p][st]) for p in STATES),
                    key=lambda item: item[1],
                )
                cur_best[st] = prev_score + self._e(st, obs_seq[i])
                cur_back[st] = prev_st
            best.append(cur_best)
            back.append(cur_back)

        last_state = max(STATES, key=lambda st: best[-1][st] + self.trans[st][END])
        path = [last_state]
        for i in range(len(obs_seq) - 1, 0, -1):
            path.append(back[i][path[-1]])
        path.reverse()
        return path

    def tag_lines(self, lines: list[str]) -> list[str]:
        return self.tag_obs([line_observation(line) for line in lines])

    def to_dict(self) -> dict:
        return {
            "emission_k": self.ek,
            "transition_k": self.tk,
            "vocab": sorted(self.vocab),
            "trans": self.trans,
            "emit": self.emit,
        }

    @classmethod
    def from_dict(cls, payload: dict) -> "LineHMMTagger":
        obj = cls(
            emission_k=payload.get("emission_k", 0.05),
            transition_k=payload.get("transition_k", 0.5),
        )
        obj.vocab = set(payload.get("vocab", []))
        obj.trans = payload.get("trans", {})
        obj.emit = payload.get("emit", {})
        return obj


def load_labeled_sequences(path: str | Path) -> dict[str, list[tuple[str, str, str]]]:
    """Group labeled JSONL rows by syllabus/doc id -> list of (line, obs, label)."""
    p = Path(path)
    grouped: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    if not p.exists():
        return grouped
    for raw in p.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        rec = json.loads(raw)
        doc_id = rec.get("doc_id") or rec.get("source_file") or rec.get("file") or "default"
        line = rec.get("line") or rec.get("text") or ""
        label = rec.get("label") or rec.get("state") or "OTHER"
        if label not in STATES:
            label = "OTHER"
        obs = line_observation(line)
        grouped[doc_id].append((line, obs, label))
    return grouped


def evaluate_line_hmm_cv(path: str | Path) -> dict:
    """Leave-one-syllabus-out cross-validation comparing HMM vs keyword rules."""
    grouped = load_labeled_sequences(path)
    docs = sorted(grouped.keys())
    if len(docs) < 2:
        return {"docs": len(docs), "lines": 0, "hmm_acc": 0.0, "rule_acc": 0.0, "per_state": {}}

    hmm_correct = 0
    rule_correct = 0
    total_lines = 0
    state_totals: Counter = Counter()
    hmm_state_tp: Counter = Counter()
    rule_state_tp: Counter = Counter()

    for held_doc in docs:
        train_seqs = [
            ([item[1] for item in grouped[d]], [item[2] for item in grouped[d]])
            for d in docs
            if d != held_doc
        ]
        model = LineHMMTagger().train(train_seqs)
        test_items = grouped[held_doc]
        test_lines = [x[0] for x in test_items]
        test_obs = [x[1] for x in test_items]
        gold_states = [x[2] for x in test_items]

        hmm_preds = model.tag_obs(test_obs)
        rule_preds = [keyword_line_label(ln) for ln in test_lines]

        for g, h, r in zip(gold_states, hmm_preds, rule_preds):
            total_lines += 1
            state_totals[g] += 1
            if h == g:
                hmm_correct += 1
                hmm_state_tp[g] += 1
            if r == g:
                rule_correct += 1
                rule_state_tp[g] += 1

    per_state = {
        st: {
            "count": state_totals[st],
            "hmm_recall": round(hmm_state_tp[st] / state_totals[st], 4) if state_totals[st] else 0.0,
            "rule_recall": round(rule_state_tp[st] / state_totals[st], 4) if state_totals[st] else 0.0,
        }
        for st in STATES
    }

    return {
        "docs": len(docs),
        "lines": total_lines,
        "hmm_acc": round(hmm_correct / total_lines, 4) if total_lines else 0.0,
        "rule_acc": round(rule_correct / total_lines, 4) if total_lines else 0.0,
        "per_state": per_state,
    }
