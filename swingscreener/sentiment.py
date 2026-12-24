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

# ---- source tier weights (Reuters/Bloomberg/CNBC > Seeking Alpha/aggregator) ----
TIER_WEIGHTS = {"reuters": 1.2, "bloomberg": 1.2, "cnbc": 1.15, "marketwatch": 1.1,
                "seeking alpha": 0.9, "yahoo finance": 0.9, "aggregator": 0.8}


@dataclass
class Sentiment:
    score: float = 0.0
    label: str = "neutral"
    matched: list = field(default_factory=list)


def label_for(score):
    return "bullish" if score >= BAND else ("bearish" if score <= -BAND else "neutral")


def _tier_weight(source_name):
    """Return a multiplier based on the news source tier."""
    sn = (source_name or "").lower()
    for tier_key, w in TIER_WEIGHTS.items():
        if tier_key in sn:
            return w
    return 1.0  # unknown source: neutral


def _reject_title(title):
    """Return True if the headline is a non-directional query/pattern we skip."""
    t = (title or "").lower()
    # Questions: "Which stock should value investors buy?" / "X vs. Y"
    if t.endswith("?"):
        return True
    # "X vs. Y" pattern
    if re.search(r"\bvs\.", t):
        return True
    # "X price today" / "X price target" standalone (no ticker/keyword context)
    if re.search(r"\bprice \b", t) and not any(k in t for k in ["raises", "cuts", "beats", "misses"]):
        if not re.search(r"\$[A-Z]{1,5}\b", t) and not re.search(r"\b[A-Z]{2,5}\b", t):
            return True
    # "X down Y%" / "X up Y%" without sentiment verbs
    if re.search(r"\b(down|up)\b.*%\b", t) and not any(w in t for w in ["surge", "jumps", "gains", "rise"]):
        if not re.search(r"\$[A-Z]{1,5}\b", t):
            return True
    return False


def score_text(text, source="unknown"):
    words = TOKEN.findall((text or "").lower())
    if not words:
        return Sentiment()
    raw, matched = 0.0, []

    # ---- 3-gram and 2-gram phrases first ----
    for n in (3, 2):
        for i in range(len(words) - n + 1):
            phrase = " ".join(words[i:i + n])
            val = POS_PHRASES.get(phrase) or -(NEG_PHRASES.get(phrase) or 0.0)
            if val:
                raw += val * _tier_weight(source)
                matched.append(phrase)

    # ---- single words, negation applies only to the immediate following word ----
    negate = False
    for tok in words:
        if tok in NEGATORS:
            negate = True
            continue
        val = POS_WORDS.get(tok) or -NEG_WORDS.get(tok, 0.0)
        if val:
            raw += (-val if negate else val) * _tier_weight(source)
            matched.append(tok)
        negate = False

    # ---- reject titles that are pure non-directional patterns ----
    if _reject_title(text or ""):
        return Sentiment(0.0, "neutral", [])

    score = round(math.tanh(raw / 2.5), 3)
    return Sentiment(score, label_for(score), matched[:6])


def score_ticker(headlines, sources=None):
    """Score multiple headlines; return the driving headline and per-headline scores.

    *headlines*: list of text strings
    *sources*: parallel list of source names (same length), or None
    Returns Sentiment(mean_score, label, driving_headline, per_headline_info)
    """
    if not headlines:
        return Sentiment()
    scored = []
    for i, h in enumerate(headlines):
        src = sources[i] if sources and i < len(sources) else "unknown"
        s = score_text(h, src)
        if s.label != "neutral" or s.score != 0.0:
            scored.append((s.score, h, s.matched, _tier_weight(src)))
    if not scored:
        return Sentiment()
    # pick the highest-weighted headline as the driver
    scored.sort(key=lambda x: (x[0] * x[3], len(x[2])), reverse=True)
    driving_score, driving_headline, driving_matched, _ = scored[0]
    # compute mean of all non-reject headlines
    valid_scores = [x[0] for x in scored]
    mean = round(sum(valid_scores) / len(valid_scores), 3)
    # deduplicate matched phrases across all headlines
    all_matched = []
    seen = set()
    for _, _, m, _ in scored:
        for p in m:
            if p not in seen:
                seen.add(p)
                all_matched.append(p)
    return Sentiment(mean, label_for(mean), all_matched[:6])