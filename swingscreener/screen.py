"""Candidate selection: spike threshold, sentiment direction, ranking."""
from dataclasses import dataclass

SPIKE_THRESHOLD = 1.5


@dataclass
class Candidate:
    quote: object = None
    sentiment: object = None
    headline: str = ""
    action: str = ""
    rank_score: float = 0.0
    rationale: str = ""
    expectation: str = ""
    skip_reason: str = ""


def rank_score(spike_ratio, strength):
    return round(spike_ratio * (1.0 + strength), 2)


def expectation(score, strength):
    low = 1 + int(round(strength * 2))
    horizon = 24 if strength >= 0.8 else 48
    direction = "up" if score > 0 else "down"
    return f"Expected {direction} {low}-{low + 1}% in next {horizon} h"


def rationale(sent, quote, action):
    lead = " + ".join(sent.matched[:2]).capitalize() if sent.matched else sent.label.capitalize()
    tail = "outperformance" if action == "BUY" else "weakness"
    return (f"{lead} with {quote.spike_ratio:.2f}x volume spike and "
            f"{quote.change_pct:+.2f}% session move -> {action} ({tail})")


def select_candidates(entries, threshold=SPIKE_THRESHOLD, top_n=5):
    """entries: list of (Quote, Sentiment, headline) -> (buys, sells, skips)."""
    out = []
    for quote, sent, headline in entries:
        strength = round(abs(sent.score), 3)
        c = Candidate(quote=quote, sentiment=sent, headline=headline)
        if quote.spike_ratio <= threshold:
            c.skip_reason = (f"volume spike {quote.spike_ratio:.2f}x is at or below "
                             f"the {threshold}x threshold")
            out.append(c)
            continue
        if sent.label == "neutral":
            c.skip_reason = "headline sentiment scored neutral, so no directional call"
            out.append(c)
            continue
        c.action = "BUY" if sent.label == "bullish" else "SELL"
        c.rank_score = rank_score(quote.spike_ratio, strength)
        c.rationale = rationale(sent, quote, c.action)
        c.expectation = expectation(sent.score, strength)
        out.append(c)

    buys = sorted([c for c in out if c.action == "BUY"],
                  key=lambda c: c.rank_score, reverse=True)[:top_n]
    sells = sorted([c for c in out if c.action == "SELL"],
                   key=lambda c: c.rank_score, reverse=True)[:top_n]
    skips = sorted([c for c in out if not c.action],
                   key=lambda c: c.quote.spike_ratio, reverse=True)
    return buys, sells, skips


def to_row(c, timestamp, run_date, session_date):
    q = c.quote
    return {
        "timestamp": timestamp, "run_date": run_date, "session_date": session_date,
        "ticker": q.ticker, "action": c.action, "rank_score": c.rank_score,
        "price": round(q.price, 2), "prev_close": round(q.prev_close, 2),
        "change_pct": round(q.change_pct, 2), "volume": int(q.volume),
        "avg_volume_10d": int(q.avg_volume_10d), "spike_ratio": q.spike_ratio,
        "sentiment_label": c.sentiment.label,
        "sentiment_score": round(c.sentiment.score, 3),
        "sentiment_strength": round(abs(c.sentiment.score), 3),
        "rationale": c.rationale or c.skip_reason, "expectation": c.expectation,
        "headline": c.headline, "sources": q.source_string(),
        "discrepancy_pct": q.discrepancy_pct if q.sources else "",
        "flags": q.flag_string(),
    }
