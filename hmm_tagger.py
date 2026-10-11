"""
Syllentra - Hidden Markov Model tagger for announcements.

The HMM learns, from labeled announcements, how to tag each word as
COURSE / TYPE / DATE / TIME / TOPIC / O.

    Hidden states  = the tags              (we never see them in new text)
    Observations   = the words             (what we do see)

Two tables are learned by counting in the labeled data:

    Transition  P(tag_i | tag_{i-1})   e.g. after "next"=DATE, "class" is likely DATE too
    Emission    P(word | tag)          e.g. "quiz" is almost always TYPE

To tag a new sentence, the Viterbi algorithm (dynamic programming) finds the
single most likely sequence of tags for all words at once:

    best[i][t] = max over previous tag p of  best[i-1][p] * P(t | p) * P(word_i | t)

Unknown words: a word never seen in training is replaced by its SHAPE
("<num>", "<Cap>", "<lower>", ...). During training, words that appear only
once are also counted under their shape, so the model learns what unknown
words of each shape tend to be (a capitalized unknown word is often a TOPIC).

Run:
    python hmm_tagger.py                 # cross-validated comparison: rules vs HMM vs combined
    python hmm_tagger.py "Quiz next class on CSPs"   # tag one sentence
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import tagging
from tagging import TAGS

BASE = Path(__file__).parent
DATA_FILE = BASE / "labeled_announcements.jsonl"
START, END = "<s>", "</s>"
SHAPES = ("<year>", "<ordinal>", "<num>", "<time>", "<ACRONYM>", "<Cap>", "<lower>", "<punct>")


# ---------------------------------------------------------------------------
# Word normalization
# ---------------------------------------------------------------------------

def shape(word: str) -> str:
    """Class for words the model hasn't seen."""
    if re.fullmatch(r"\d{4}", word):
        return "<year>"
    if re.fullmatch(r"\d{1,2}(st|nd|rd|th)", word, re.I):
        return "<ordinal>"
    if re.fullmatch(r"\d+", word):
        return "<num>"
    if re.fullmatch(r"\d{1,2}:\d{2}\s?(am|pm)?", word, re.I):
        return "<time>"
    if re.fullmatch(r"[A-Z]{2,}s?", word):
        return "<ACRONYM>"
    if word[:1].isupper():
        return "<Cap>"
    if word.isalpha():
        return "<lower>"
    return "<punct>"


def norm(word: str) -> str:
    """Seen-word key: lowercase; numbers and times grouped by shape."""
    s = shape(word)
    return s if s in ("<year>", "<ordinal>", "<num>", "<time>") else word.lower()


# ---------------------------------------------------------------------------
# The model
# ---------------------------------------------------------------------------

class HMMTagger:
    def __init__(self, emission_k: float = 0.1, transition_k: float = 1.0):
        self.ek, self.tk = emission_k, transition_k
        self.trans: dict[str, dict[str, float]] = {}
        self.emit: dict[str, dict[str, float]] = {}
        self.vocab: set[str] = set()
        self.counts: dict[str, Counter] = {}

    # -- training: count and normalize ---------------------------------------
    def train(self, sentences: list[tuple[list[str], list[str]]],
              extra: list[tuple[list[str], list[str]]] | None = None, extra_weight: float = 1.0) -> "HMMTagger":
        """`extra` sentences (generated from the syllabus) count `extra_weight` times as much as real ones."""
        weighted = [(w, t, 1.0) for w, t in sentences] + [(w, t, extra_weight) for w, t in (extra or [])]
        sentences = [(w, t) for w, t, _ in weighted]
        word_counts = Counter(norm(w) for words, _ in sentences for w in words)
        self.vocab = {w for w, n in word_counts.items() if n > 1} | {w for w in word_counts if w.startswith("<")}
        trans = defaultdict(Counter)
        emit = defaultdict(Counter)
        for words, tags, weight in weighted:
            prev = START
            for w, t in zip(words, tags):
                trans[prev][t] += weight
                key = norm(w)
                emit[t][key if key in self.vocab else shape(w)] += weight
                prev = t
            trans[prev][END] += weight
        self.counts = {t: emit[t] for t in TAGS}
        observations = self.vocab | {shape(w) for words, _ in sentences for w in words} | set(SHAPES)
        self._labeled = (trans, emit)          # kept so Baum-Welch can add expected counts to them
        self._normalize(trans, emit, observations)
        return self

    def _normalize(self, trans: dict, emit: dict, observations: set[str]) -> None:
        """Counts (whole or fractional) -> smoothed log probabilities."""
        states = TAGS
        self.observations = observations
        for p in [START] + states:
            total = sum(trans[p].values()) + self.tk * (len(states) + 1)
            self.trans[p] = {t: math.log((trans[p][t] + self.tk) / total) for t in states + [END]}
        for t in states:
            total = sum(emit[t].values()) + self.ek * len(observations)
            self.emit[t] = {o: math.log((emit[t][o] + self.ek) / total) for o in observations}
            self.emit[t]["<other>"] = math.log(self.ek / total)

    # -- semi-supervised training: Baum-Welch (EM) ------------------------------
    def baum_welch(self, unlabeled: list[list[str]], iterations: int = 5, weight: float = 0.5) -> "HMMTagger":
        """Improve the model with UNLABELED sentences (Rabiner's third problem).

        E-step: forward-backward gives, for each unlabeled sentence, the expected number of
                times each tag emits each word (gamma) and each tag follows each tag (xi).
        M-step: new probabilities = labeled counts + weight * expected counts, re-normalized.
        Starting from the supervised model keeps the tags meaning COURSE/TYPE/... (plain EM
        from random starting points would find its own, unnamed word classes)."""
        lab_trans, lab_emit = self._labeled
        observations = set(self.observations) | {self._obs(w) for s in unlabeled for w in s}
        self.history = []
        for _ in range(iterations):
            exp_trans, exp_emit = defaultdict(Counter), defaultdict(Counter)
            loglik = 0.0
            for words in unlabeled:
                if not words:
                    continue
                obs = [self._obs(w) for w in words]
                fwd, bwd, total = self._forward_backward(obs)
                loglik += total
                n = len(obs)
                for i in range(n):
                    for t in TAGS:
                        g = math.exp(fwd[i][t] + bwd[i][t] - total)
                        exp_emit[t][obs[i]] += g
                        if i == 0:
                            exp_trans[START][t] += g
                        if i == n - 1:
                            exp_trans[t][END] += g
                    if i < n - 1:
                        for p in TAGS:
                            for t in TAGS:
                                exp_trans[p][t] += math.exp(fwd[i][p] + self.trans[p][t] + self._e(t, obs[i + 1])
                                                            + bwd[i + 1][t] - total)
            self.history.append(loglik)
            trans, emit = defaultdict(Counter), defaultdict(Counter)
            for src, w in ((lab_trans, 1.0), (exp_trans, weight)):
                for p, row in src.items():
                    for t, c in row.items():
                        trans[p][t] += w * c
            for src, w in ((lab_emit, 1.0), (exp_emit, weight)):
                for t, row in src.items():
                    for o, c in row.items():
                        emit[t][o] += w * c
            self._normalize(trans, emit, observations)
        return self

    def _forward_backward(self, obs: list[str]):
        def lse(xs):
            m = max(xs)
            return m + math.log(sum(math.exp(x - m) for x in xs))
        n = len(obs)
        fwd = [{t: self.trans[START][t] + self._e(t, obs[0]) for t in TAGS}]
        for i in range(1, n):
            fwd.append({t: lse([fwd[i - 1][p] + self.trans[p][t] for p in TAGS]) + self._e(t, obs[i]) for t in TAGS})
        bwd = [dict() for _ in range(n)]
        bwd[-1] = {t: self.trans[t][END] for t in TAGS}
        for i in range(n - 2, -1, -1):
            bwd[i] = {t: lse([self.trans[t][q] + self._e(q, obs[i + 1]) + bwd[i + 1][q] for q in TAGS]) for t in TAGS}
        total = lse([fwd[-1][t] + bwd[-1][t] for t in TAGS])
        return fwd, bwd, total

    def _obs(self, word: str) -> str:
        key = norm(word)
        return key if key in self.vocab else shape(word)

    def _e(self, tag: str, obs: str) -> float:
        return self.emit[tag].get(obs, self.emit[tag]["<other>"])

    # -- decoding: Viterbi -----------------------------------------------------
    def tag(self, words: list[str]) -> list[str]:
        if not words:
            return []
        obs = [self._obs(w) for w in words]
        best = [{t: self.trans[START][t] + self._e(t, obs[0]) for t in TAGS}]
        back = [{}]
        for i in range(1, len(words)):
            best.append({})
            back.append({})
            for t in TAGS:
                prev, score = max(((p, best[i - 1][p] + self.trans[p][t]) for p in TAGS), key=lambda x: x[1])
                best[i][t] = score + self._e(t, obs[i])
                back[i][t] = prev
        last = max(TAGS, key=lambda t: best[-1][t] + self.trans[t][END])
        path = [last]
        for i in range(len(words) - 1, 0, -1):
            path.append(back[i][path[-1]])
        return path[::-1]

    # -- confidence: forward-backward -----------------------------------------
    def posteriors(self, words: list[str]) -> list[dict[str, float]]:
        """P(tag_i = t | whole sentence) for every word: how sure the model is about each tag."""
        if not words:
            return []
        obs = [self._obs(w) for w in words]
        n = len(words)

        def lse(xs):
            m = max(xs)
            return m + math.log(sum(math.exp(x - m) for x in xs))

        fwd = [{t: self.trans[START][t] + self._e(t, obs[0]) for t in TAGS}]
        for i in range(1, n):
            fwd.append({t: lse([fwd[i - 1][p] + self.trans[p][t] for p in TAGS]) + self._e(t, obs[i]) for t in TAGS})
        bwd = [dict() for _ in range(n)]
        bwd[-1] = {t: self.trans[t][END] for t in TAGS}
        for i in range(n - 2, -1, -1):
            bwd[i] = {t: lse([self.trans[t][q] + self._e(q, obs[i + 1]) + bwd[i + 1][q] for q in TAGS]) for t in TAGS}
        total = lse([fwd[-1][t] + bwd[-1][t] for t in TAGS])
        return [{t: math.exp(fwd[i][t] + bwd[i][t] - total) for t in TAGS} for i in range(n)]

    def top_words(self, tag: str, n: int = 8) -> list[str]:
        """Most typical seen words for a tag (for the report)."""
        return [w for w, c in self.counts[tag].most_common() if not w.startswith("<") and w.isalnum()][:n]


# ---------------------------------------------------------------------------
# Comparison models
# ---------------------------------------------------------------------------

class MostFrequentTag:
    """Baseline: each word gets the tag it had most often in training; an unseen word gets the
    most frequent tag of its shape. No context at all - what the HMM's transitions must beat."""

    def train(self, sentences: list[tuple[list[str], list[str]]]) -> "MostFrequentTag":
        by_word, by_shape = defaultdict(Counter), defaultdict(Counter)
        for words, tags in sentences:
            for w, t in zip(words, tags):
                by_word[norm(w)][t] += 1
                by_shape[shape(w)][t] += 1
        self.word = {w: c.most_common(1)[0][0] for w, c in by_word.items()}
        self.shape = {sh: c.most_common(1)[0][0] for sh, c in by_shape.items()}
        return self

    def tag(self, words: list[str]) -> list[str]:
        return [self.word.get(norm(w)) or self.shape.get(shape(w), "O") for w in words]


class SecondOrderHMM:
    """Trigram HMM: each tag depends on the two tags before it, P(t_i | t_{i-2}, t_{i-1}).

    With little data most tag triples are never seen, so the trigram estimate is mixed with
    the bigram and single-tag estimates (linear interpolation). The three weights are set by
    deleted interpolation, as in the TnT tagger: each training triple votes for the estimate
    that predicts it best when that triple itself is left out.
    Viterbi runs over PAIRS of tags (36 states instead of 6). Emissions are the same as the
    first-order model."""

    def train(self, sentences: list[tuple[list[str], list[str]]]) -> "SecondOrderHMM":
        self.base = HMMTagger().train(sentences)            # emissions and unknown-word handling
        uni, bi, tri = Counter(), Counter(), Counter()
        for _, tags in sentences:
            seq = [START, START] + list(tags) + [END]
            for i in range(2, len(seq)):
                uni[seq[i]] += 1
                bi[(seq[i - 1], seq[i])] += 1
                tri[(seq[i - 2], seq[i - 1], seq[i])] += 1
        ctx1 = Counter()        # counts of a tag as context
        ctx2 = Counter()        # counts of a tag pair as context
        for (a, b, c), n in tri.items():
            ctx2[(a, b)] += n
        for (a, b), n in bi.items():
            ctx1[a] += n
        total = sum(uni.values())
        lam = [0.0, 0.0, 0.0]
        for (a, b, c), n in tri.items():
            cands = [
                (uni[c] - 1) / (total - 1) if total > 1 else 0.0,
                (bi[(b, c)] - 1) / (ctx1[b] - 1) if ctx1[b] > 1 else 0.0,
                (n - 1) / (ctx2[(a, b)] - 1) if ctx2[(a, b)] > 1 else 0.0,
            ]
            lam[cands.index(max(cands))] += n
        s_ = sum(lam) or 1.0
        self.lam = [x / s_ for x in lam]
        self.uni, self.bi, self.tri, self.ctx1, self.ctx2, self.total = uni, bi, tri, ctx1, ctx2, total
        return self

    def p(self, a: str, b: str, c: str) -> float:
        p1 = (self.uni[c] + 0.1) / (self.total + 0.1 * (len(TAGS) + 1))
        p2 = self.bi[(b, c)] / self.ctx1[b] if self.ctx1[b] else 0.0
        p3 = self.tri[(a, b, c)] / self.ctx2[(a, b)] if self.ctx2[(a, b)] else 0.0
        return math.log(self.lam[0] * p1 + self.lam[1] * p2 + self.lam[2] * p3)

    def tag(self, words: list[str]) -> list[str]:
        if not words:
            return []
        e = self.base._e
        obs = [self.base._obs(w) for w in words]
        # best[(u, v)] = best score of a tag sequence whose last two tags are u, v
        best = {(START, t): self.p(START, START, t) + e(t, obs[0]) for t in TAGS}
        backs = []
        for i in range(1, len(words)):
            nxt, back = {}, {}
            for (u, v), sc in best.items():
                for t in TAGS:
                    cand = sc + self.p(u, v, t) + e(t, obs[i])
                    if cand > nxt.get((v, t), -math.inf):
                        nxt[(v, t)], back[(v, t)] = cand, u
            best = nxt
            backs.append(back)
        (u, v) = max(best, key=lambda k: best[k] + self.p(k[0], k[1], END))
        path = [v]
        for back in reversed(backs):
            u, v = back[(u, v)], u
            path.append(v)
        return path[::-1]


# ---------------------------------------------------------------------------
# Data and evaluation
# ---------------------------------------------------------------------------

def load_rows(path: Path = DATA_FILE) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def syllabus_sentences(data: dict | None = None) -> list[dict]:
    import syllabus_augment
    data = data or json.loads((BASE / "syllaplan_fall2026.json").read_text(encoding="utf-8"))
    return syllabus_augment.generate(data, SYLLABUS_SENTENCES)


def train_on_all(path: Path = DATA_FILE, data: dict | None = None, use_syllabus: bool = True) -> HMMTagger:
    """The model the app uses: all labeled announcements (+ syllabus sentences at low weight)."""
    rows = load_rows(path)
    extra = [(r["tokens"], r["tags"]) for r in syllabus_sentences(data)] if use_syllabus else None
    return HMMTagger().train([(r["tokens"], r["tags"]) for r in rows], extra, SYLLABUS_WEIGHT)


SYLLABUS_SENTENCES = 300   # generated from syllabus topics (syllabus_augment.py)
SYLLABUS_WEIGHT = 0.25     # each counts a quarter of a real sentence (chosen by cross-validation; see report)
BW_WEIGHT, BW_ITERATIONS = 0.1, 1   # least harmful Baum-Welch setting (see report); not used by the app
CONFIDENCE = 0.9   # the HMM must be at least this sure of every word in a span it adds


def combine(rule_tags: list[str], hmm_tags: list[str], post: list[dict] | None = None,
            confidence: float = CONFIDENCE) -> list[str]:
    """Rules are precise when they fire; the HMM only ADDS whole spans
    * where the rules found nothing and not touching a rule span (so it can't
      stretch a rule's date or topic by a word), and
    * that it is confident about (forward-backward probability of the tag on
      every word in the span >= `confidence`)."""
    out = list(rule_tags)
    n = len(rule_tags)
    for s, e, tag in tagging.spans(hmm_tags):
        clear = all(t == "O" for t in rule_tags[s:e])
        apart = (s == 0 or rule_tags[s - 1] == "O") and (e == n or rule_tags[e] == "O")
        sure = post is None or min(post[i][tag] for i in range(s, e)) >= confidence
        if clear and apart and sure:
            out[s:e] = [tag] * (e - s)
    return out


def score(gold: list[list[str]], pred: list[list[str]]) -> dict:
    """Word accuracy on labeled words, and exact-span precision/recall/F1 per tag."""
    tp, fp, fn = Counter(), Counter(), Counter()
    right = total = 0
    for g, p in zip(gold, pred):
        for a, b in zip(g, p):
            if a != "O":
                total += 1
                right += a == b
        gs, ps = set(tagging.spans(g)), set(tagging.spans(p))
        for s in ps:
            (tp if s in gs else fp)[s[2]] += 1
        for s in gs - ps:
            fn[s[2]] += 1
    out = {"word_acc": right / max(total, 1)}
    for tag in TAGS[:-1] + ["ALL"]:
        t = sum(tp.values()) if tag == "ALL" else tp[tag]
        f_p = sum(fp.values()) if tag == "ALL" else fp[tag]
        f_n = sum(fn.values()) if tag == "ALL" else fn[tag]
        prec = t / (t + f_p) if t + f_p else 0.0
        rec = t / (t + f_n) if t + f_n else 0.0
        out[tag] = {"p": prec, "r": rec, "f1": 2 * prec * rec / (prec + rec) if prec + rec else 0.0,
                    "n": t + f_n}
    return out


UNLABELED_KEYWORDS = re.compile(
    r"\b(quiz|exam|midterm|final|test|project|presentation|due|deadline|week|class|lecture|cover|chapter|"
    r"monday|tuesday|wednesday|thursday|friday|today|tomorrow|next)\b|\d{1,2}/\d{1,2}", re.I)


ABBREV = re.compile(r"\b(?:jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|dr|prof|mr|ms|no|vs|e\.g|i\.e)\.$", re.I)


def split_sentences(text: str) -> list[str]:
    """Split on . ! ? but not after abbreviations like 'Sept.' or 'Dr.'."""
    out = []
    for piece in re.split(r"(?<=[.!?])\s+", text):
        if out and ABBREV.search(out[-1]):
            out[-1] += " " + piece
        else:
            out.append(piece)
    return out


def unlabeled_sentences(rows: list[dict] | None = None) -> list[list[str]]:
    """Text with no tags, for Baum-Welch: sentences from development announcement posts that
    nobody has labeled, plus announcement-like lines from our development syllabi (schedule
    rows, policy sentences that mention quizzes, dates or weeks). Held-out posts and held-out
    syllabi are never used."""
    rows = rows if rows is not None else load_rows()
    labeled = {r["text"].strip().lower() for r in rows}
    tests = json.loads((BASE / "announcement_tests.json").read_text(encoding="utf-8"))["tests"]
    files = [BASE / t["file"] for t in tests if "file" in t and t.get("split", "dev") == "dev"]
    files += sorted((BASE / "syllabi").glob("*.txt"))
    out, seen = [], set()
    for f in files:
        if not f.exists():
            continue
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            for sent in split_sentences(line.strip()):
                key = sent.strip().lower()
                n = len(sent.split())
                if 3 <= n <= 30 and key not in labeled and key not in seen and UNLABELED_KEYWORDS.search(sent):
                    seen.add(key)
                    out.append(tagging.words(sent))
    return out


def compare_models(data: dict, rows: list[dict] | None = None, unlabeled: list[list[str]] | None = None,
                   bw_weight: float = 0.5, bw_iterations: int = 5) -> dict:
    """Leave-one-source-out comparison of every model on the same folds."""
    rows = rows or load_rows()
    unlabeled = unlabeled if unlabeled is not None else unlabeled_sentences(rows)
    groups = sorted({r["group"] for r in rows})
    names = ["Baseline", "HMM", "HMM 2nd-order", "HMM + Baum-Welch", "Rules", "Rules + HMM", "Rules + HMM 2nd"]
    gold, pred = [], {n: [] for n in names}
    for g in groups:
        train = [(r["tokens"], r["tags"]) for r in rows if r["group"] != g]
        test = [r for r in rows if r["group"] == g]
        models = {"Baseline": MostFrequentTag().train(train), "HMM": HMMTagger().train(train),
                  "HMM 2nd-order": SecondOrderHMM().train(train),
                  "HMM + Baum-Welch": HMMTagger().train(train).baum_welch(unlabeled, bw_iterations, bw_weight)}
        for r in test:
            gold.append(r["tags"])
            for n in names[:4]:
                pred[n].append(models[n].tag(r["tokens"]))
            _, rt = tagging.rule_tag(r["text"], data)
            post = models["HMM"].posteriors(r["tokens"])
            pred["Rules"].append(rt)
            pred["Rules + HMM"].append(combine(rt, pred["HMM"][-1], post))
            # the 2nd-order model proposes spans; the 1st-order posteriors decide if they're safe
            pred["Rules + HMM 2nd"].append(combine(rt, pred["HMM 2nd-order"][-1], post))
    return {n: score(gold, pred[n]) for n in names} | {"unlabeled": len(unlabeled)}


def cross_validate(data: dict, rows: list[dict] | None = None, confidence: float = CONFIDENCE,
                   extra: list[dict] | None = None, extra_weight: float = 1.0) -> dict:
    """Leave-one-source-out: the HMM never sees any sentence from the post it is tested on.
    `extra` sentences (e.g. generated from the syllabus) are added to every training set
    but never tested on."""
    rows = rows or load_rows()
    groups = sorted({r["group"] for r in rows})
    extra_train = [(r["tokens"], r["tags"]) for r in (extra or [])]
    gold, rules, hmm, both = [], [], [], []
    for g in groups:
        train = [(r["tokens"], r["tags"]) for r in rows if r["group"] != g]
        model = HMMTagger().train(train, extra_train, extra_weight)
        for r in rows:
            if r["group"] != g:
                continue
            _, rt = tagging.rule_tag(r["text"], data)
            ht = model.tag(r["tokens"])
            gold.append(r["tags"])
            rules.append(rt)
            hmm.append(ht)
            both.append(combine(rt, ht, model.posteriors(r["tokens"]), confidence))
    return {"Rules": score(gold, rules), "HMM": score(gold, hmm), "Rules + HMM": score(gold, both),
            "sentences": len(rows), "sources": len(groups)}


def learning_curve(data: dict, rows: list[dict], steps=(0.25, 0.5, 0.75, 1.0)) -> list[tuple[int, float]]:
    """HMM F1 when trained on a growing share of the other sources (shows more data helps)."""
    import random
    groups = sorted({r["group"] for r in rows})
    out = []
    for frac in steps:
        gold, pred = [], []
        for g in groups:
            others = [x for x in groups if x != g]
            random.Random(0).shuffle(others)
            keep = set(others[:max(1, int(len(others) * frac))])
            model = HMMTagger().train([(r["tokens"], r["tags"]) for r in rows if r["group"] in keep])
            for r in rows:
                if r["group"] == g:
                    gold.append(r["tags"])
                    pred.append(model.tag(r["tokens"]))
        n_train = int(len(rows) * frac)
        out.append((n_train, score(gold, pred)["ALL"]["f1"]))
    return out


def report(data: dict) -> None:
    rows = load_rows()
    unlabeled = unlabeled_sentences(rows)
    cmp_ = compare_models(data, rows, unlabeled, BW_WEIGHT, BW_ITERATIONS)
    syl = cross_validate(data, rows, extra=syllabus_sentences(data), extra_weight=SYLLABUS_WEIGHT)
    cols = {"Baseline": cmp_["Baseline"], "HMM": cmp_["HMM"], "HMM-2nd": cmp_["HMM 2nd-order"],
            "HMM+BW": cmp_["HMM + Baum-Welch"], "HMM+syll.": syl["HMM"], "Rules": cmp_["Rules"],
            "Rules+HMM": syl["Rules + HMM"]}
    print(f"Leave-one-source-out cross-validation: {syl['sentences']} real sentences from {syl['sources']} sources")
    print("  Baseline  = most frequent tag per word (no context)")
    print("  HMM-2nd   = second-order (trigram) HMM, deleted interpolation")
    print(f"  HMM+BW    = HMM + Baum-Welch on {len(unlabeled)} unlabeled sentences "
          f"(weight {BW_WEIGHT}, {BW_ITERATIONS} round)")
    print(f"  HMM+syll. = HMM + {SYLLABUS_SENTENCES} sentences generated from syllabus topics (weight {SYLLABUS_WEIGHT})")
    print("  Rules+HMM = rules, plus confident HMM+syll. spans (the app's tagger)\n")
    print(f"{'':<12}" + "".join(f"{n:>11}" for n in cols))
    print(f"{'Word acc.':<12}" + "".join(f"{c['word_acc']:>11.0%}" for c in cols.values()))
    for tag in TAGS[:-1] + ["ALL"]:
        print(f"{tag + ' F1':<12}" + "".join(f"{c[tag]['f1']:>11.0%}" for c in cols.values())
              + f"   ({cmp_['Rules'][tag]['n']} spans)")
    print("\nBaum-Welch: weight of unlabeled sentences x rounds of EM (HMM+BW, ALL F1; plain HMM "
          f"{cmp_['HMM']['ALL']['f1']:.0%})")
    for w, it in ((0.1, 1), (0.1, 5), (0.5, 5), (1.0, 5)):
        r = compare_models(data, rows, unlabeled, w, it)
        print(f"   weight {w:<4} rounds {it}:  {r['HMM + Baum-Welch']['ALL']['f1']:.0%}")
    m = HMMTagger().train([(r["tokens"], r["tags"]) for r in rows]).baum_welch(unlabeled, 5, 0.5)
    print("   log-likelihood of the unlabeled text per round (must rise): "
          + ", ".join(f"{x:.0f}" for x in m.history))
    print("\nHow much should a syllabus sentence count? (HMM+syllabus, ALL F1)")
    for w in (0.1, 0.25, 0.5, 1.0):
        r = cross_validate(data, rows, extra=syllabus_sentences(data), extra_weight=w)
        print(f"   weight {w:<4}  {r['HMM']['ALL']['f1']:.0%}")
    print("\nHow sure must the HMM be before it may add a span? (Rules + HMM, ALL F1)")
    for c in (0.0, 0.5, 0.7, 0.9, 0.95):
        r = cross_validate(data, rows, c)
        print(f"   confidence >= {c:.2f}:  {r['Rules + HMM']['ALL']['f1']:.0%}")
    print("\nHMM learning curve (span F1 vs. training size):")
    for n, f1 in learning_curve(data, rows):
        print(f"   ~{n:>3} sentences  {f1:.0%}")
    model = train_on_all()
    print("\nWhat the HMM learned (most typical words per tag):")
    for tag in TAGS[:-1]:
        print(f"   {tag:<7} {', '.join(model.top_words(tag))}")
    print("\nNotes: labels are drafts (verify them). The rules were written while looking at these")
    print("sentences, so the Rules column is optimistic; the HMM never saw its test source.")


def main() -> None:
    data = json.loads((BASE / "syllaplan_fall2026.json").read_text(encoding="utf-8"))
    if len(sys.argv) > 1:
        text = " ".join(sys.argv[1:])
        words, rt = tagging.rule_tag(text, data)
        model = train_on_all()
        ht = model.tag(words)
        print("Rules:      ", tagging.to_brackets(words, rt))
        print("HMM:        ", tagging.to_brackets(words, ht))
        print("Rules + HMM:", tagging.to_brackets(words, combine(rt, ht, model.posteriors(words))))
        return
    report(data)


if __name__ == "__main__":
    main()
