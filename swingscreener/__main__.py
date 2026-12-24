"""CLI: python -m swingscreener [--demo] [--tickers A,B] [--top 5]"""
import argparse
import datetime
import os

from . import market, news, report, screen
from .sentiment import score_ticker


def run(top_n=5, forced=None, extra_news=True, threshold=screen.SPIKE_THRESHOLD):
    items, notes = news.collect_news()
    for n in notes:
        print(f"  note: {n}")
    grouped = news.group_by_ticker(items)

    if forced:
        tickers = [t.strip().upper() for t in forced if t.strip()]
    else:
        tickers = sorted(set(grouped) | news.universe())
        if len(grouped) < 8:
            print(f"  note: general feeds matched {len(grouped)} ticker(s) - "
                  f"scanning the default universe as well")
    if not tickers:
        print("no tickers found - pass --tickers NVDA,AMD or set SCREENER_UNIVERSE")
        return 1

    # guarantee at least one headline per ticker so sentiment has something to score
    missing = [t for t in tickers if t not in grouped]
    if extra_news and missing:
        extra, extra_notes = news.collect_per_ticker(missing)
        for n in extra_notes:
            print(f"  note: {n}")
        items.extend(extra)
        grouped = news.group_by_ticker(items)
    print(f"headlines indexed for {len(grouped)} ticker(s)")

    alpha = os.environ.get("ALPHAVANTAGE_KEY", "").strip()
    massive = os.environ.get("POLYGON_KEY", "").strip()
    print(f"screening {len(tickers)} ticker(s): {', '.join(tickers)}")

    entries = []
    for tk in tickers:
        q = market.fetch_quote(tk, alpha, massive)
        if not q:
            print(f"  no price data for {tk} - skipped")
            continue
        headlines = [i.headline for i in grouped.get(tk, [])]
        entries.append((q, score_ticker(headlines), headlines[0] if headlines else ""))
    if not entries:
        print("no usable quotes - aborting")
        return 1

    buys, sells, skips = screen.select_candidates(entries, top_n=top_n)
    now = datetime.datetime.now().replace(microsecond=0)
    run_date = now.date().isoformat()
    session_date = next((c.quote.prev_date for c in buys + sells + skips
                         if getattr(c.quote, "prev_date", "")), "")
    if not session_date:
        session_date = (now.date() - datetime.timedelta(days=1)).isoformat()
    rows = [screen.to_row(c, now.isoformat(), run_date, session_date)
            for c in buys + sells + skips]
    daily, history = report.write_rows(rows, run_date)

    print(f"\nBUY {len(buys)} | SELL {len(sells)} | filtered {len(skips)}")
    for c in buys + sells:
        print(f"  {c.action:4s} {c.quote.ticker:5s} score={c.rank_score:5.2f} "
              f"spike={c.quote.spike_ratio:.2f}x | {c.expectation}")
    print(f"\nwrote {daily}")
    print(f"wrote {history}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="swingscreener")
    ap.add_argument("--demo", action="store_true", help="offline synthetic run")
    ap.add_argument("--tickers", default="", help="comma list, e.g. NVDA,AMD,TSLA")
    ap.add_argument("--top", type=int, default=5, help="slots per side")
    ap.add_argument("--threshold", type=float, default=screen.SPIKE_THRESHOLD,
                help="volume spike threshold (default 1.5)")
    args = ap.parse_args(argv)
    if args.demo:
        from .demo import run_demo
        return run_demo(args.top)
    forced = [t for t in args.tickers.split(",") if t.strip()]
    return run(args.top, forced, threshold=args.threshold)


if __name__ == "__main__":
    raise SystemExit(main())
