"""Deterministic lexicon sentiment. Swap score_text() for an LLM later."""
import math
import re
from dataclasses import dataclass, field

POS_PHRASES = {"tops estimates": 1.0, "beats estimates": 1.0, "raises guidance": 1.0,
               "raises outlook": 0.9, "upgraded to buy": 0.9, "record revenue": 0.8,
               "wins contract": 0.7, "short squeeze": 0.4, "price target raised": 0.8}
NEG_PHRASES = {"cuts guidance": 1.0, "misses estimates": 1.0, "lowers outlook": 0.9,
               "downgraded to sell": 0.9, "weak demand": 0.8, "warns of weak demand": 0.9,
               "faces probe": 0.6, "price target cut": 0.8, "restatement": 0.8}
POS_WORDS = {"surge": .6, "surges": .6, "jumps": .5, "soars": .7, "rallies": .5,
             "gains": .4, "outperform": .5, "upgrade": .6, "upgraded": .6, "beats": .6,
             "beat": .6, "wins": .4, "raises": .5, "raised": .5, "strong": .4,
             "growth": .3, "record": .3, "bullish": .6, "buy": .3}
NEG_WORDS = {"falls": .4, "fall": .4, "drops": .4, "drop": .4, "slides": .4, "slide": .4,
             "plunges": .7, "plunge": .7, "slumps": .6, "tumbles": .6, "weak": .5,
             "weakness": .5, "cuts": .5, "cut": .5, "downgrade": .6, "downgraded": .6,
             "loss": .4, "losses": .4, "probe": .5, "investigation": .5, "lawsuit": .4,
             "recall": .5, "layoffs": .4, "warns": .5, "warning": .5, "bearish": .6,
             "sell": .3, "misses": .6, "fraud": .7, "delay": .4}
NEGATORS = {"not", "no", "never", "without", "won't", "didn't", "doesn't", "fails",
            "failed", "hardly", "barely"}
TOKEN = re.compile(r"[a-z']+")
BAND = 0.15


@dataclass
class Sentiment:
    score: float = 0.0
    label: str = "neutral"
    matched: list = field(default_factory=list)


def label_for(score):
    return "bullish" if score >= BAND else ("bearish" if score <= -BAND else "neutral")


def score_text(text):
    words = TOKEN.findall((text or "").lower())
    if not words:
        return Sentiment()
    raw, matched = 0.0, []
    for n in (3, 2):
        for i in range(len(words) - n + 1):
            phrase = " ".join(words[i:i + n])
            val = POS_PHRASES.get(phrase) or -(NEG_PHRASES.get(phrase) or 0.0)
            if val:
                raw += val
                matched.append(phrase)
    negate = False
    for tok in words:
        if tok in NEGATORS:
            negate = True
            continue
        val = POS_WORDS.get(tok) or -NEG_WORDS.get(tok, 0.0)
        if val:
            raw += -val if negate else val
            matched.append(tok)
        negate = False
    score = round(math.tanh(raw / 2.5), 3)
    return Sentiment(score, label_for(score), matched[:6])


def score_ticker(headlines):
    scores, matched = [], []
    for h in headlines:
        s = score_text(h)
        if s.matched:
            scores.append(s.score)
            matched.extend(s.matched)
    if not scores:
        return Sentiment()
    mean = round(sum(scores) / len(scores), 3)
    return Sentiment(mean, label_for(mean), list(dict.fromkeys(matched))[:6])
