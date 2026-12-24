"""Offline synthetic run: prints a board, writes nothing."""
from .market import Quote
from .screen import select_candidates
from .sentiment import score_text

DEMO = [
    ("NVDA", 142.85, 132.10, 855000000, 250000000,
     "Tops estimates and raises guidance as data-center demand surges"),
    ("AMD", 128.40, 122.55, 130800000, 60000000,
     "Record revenue and upgraded to buy as analysts raise targets"),
    ("PLTR", 78.90, 76.15, 76950000, 45000000,
     "Wins contract expansion with short squeeze chatter building"),
    ("TSLA", 412.30, 428.75, 238500000, 90000000,
     "Cuts guidance and warns of weak demand; shares plunge in late trade"),
    ("INTC", 21.44, 21.98, 110600000, 70000000,
     "Faces probe over foundry accounting as shares slide for third day"),
    ("MSFT", 437.60, 435.90, 24000000, 20000000,
     "To report quarterly results next week; analysts expect steady cloud growth"),
    ("RIVN", 13.22, 13.10, 95000000, 50000000, "Sets annual meeting date"),
]


def _quote(tk, price, prev, vol, avg):
    q = Quote(ticker=tk, price=price, prev_close=prev, volume=vol, avg_volume_10d=avg)
    q.change_pct = round((price - prev) / prev * 100, 2) if prev else 0.0
    q.spike_ratio = round(vol / avg, 2) if avg else 0.0
    return q


def run_demo(top_n=5):
    entries = [(_quote(tk, p, pc, v, a), score_text(h), h)
               for tk, p, pc, v, a, h in DEMO]
    buys, sells, skips = select_candidates(entries, top_n=top_n)
    print("DEMO RUN - synthetic prices, nothing written to disk\n")
    for title, group in (("BUY", buys), ("SELL", sells)):
        print(f"-- {title} candidates --")
        if not group:
            print("   (none)")
        for c in group:
            q = c.quote
            print(f"   {q.ticker:5s} score={c.rank_score:5.2f} "
                  f"spike={q.spike_ratio:.2f}x move={q.change_pct:+.2f}% "
                  f"| {c.expectation}")
        print()
    if skips:
        print("-- filtered out --")
        for c in skips:
            print(f"   {c.quote.ticker:5s} {c.skip_reason}")
    return 0
