#!/usr/bin/env python3
"""Write a synthetic data/consolidated_history.csv so publish.py can run
before you have API keys or a finished screener run.

    python scripts/seed_demo_csv.py           # create if missing
    python scripts/seed_demo_csv.py --force   # overwrite

Every row carries a DEMO flag, so the dashboard shows it as flagged data.
"""
import argparse
import csv
import datetime
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "consolidated_history.csv"

FIELDS = ["timestamp", "run_date", "session_date", "ticker", "action", "rank_score",
          "price", "prev_close", "change_pct", "volume", "avg_volume_10d",
          "spike_ratio", "sentiment_label", "sentiment_score", "sentiment_strength",
          "rationale", "expectation", "headline", "sources", "discrepancy_pct", "flags"]

FLAG = "DEMO seed data - synthetic, replace with a real screener run"

# ticker, action, rank, price, prev_close, chg%, vol, avg10d, spike,
# label, score, strength, rationale, expectation, headline, sources, discrepancy, extra flag
ROWS = [
    ("NVDA", "BUY", 6.84, 142.85, 132.10, 8.14, 855000000, 250000000, 3.42,
     "bullish", 1.0, 1.0,
     "Tops estimates + raises guidance with 3.42x volume spike and +8.14% session move -> BUY (outperformance)",
     "Expected up 2-3% in next 24 h",
     "[Bloomberg] NVDA tops estimates and raises guidance as data-center demand surges",
     "Yahoo Finance=142.85; Alpha Vantage=142.90; Polygon/Massive=142.86", 0.03, ""),
    ("AMD", "BUY", 4.36, 128.40, 122.55, 4.77, 130800000, 60000000, 2.18,
     "bullish", 1.0, 1.0,
     "Record revenue + upgraded to buy with 2.18x volume spike and +4.77% session move -> BUY (outperformance)",
     "Expected up 3-4% in next 24 h",
     "[Reuters] AMD upgraded to buy as analysts cite record revenue outlook",
     "Yahoo Finance=128.40; Alpha Vantage=128.38", 0.02, ""),
    ("PLTR", "BUY", 3.12, 78.90, 76.15, 3.61, 76950000, 45000000, 1.71,
     "bullish", 0.825, 0.825,
     "Wins contract + short squeeze with 1.71x volume spike and +3.61% session move -> BUY (outperformance)",
     "Expected up 3-4% in next 24 h",
     "[Seeking Alpha] PLTR wins contract expansion with short squeeze chatter building",
     "Yahoo Finance=78.90; Alpha Vantage=78.99", 0.11, ""),
    ("TSLA", "SELL", 5.30, 412.30, 428.75, -3.84, 238500000, 90000000, 2.65,
     "bearish", -1.0, 1.0,
     "Cuts guidance + downgrade with 2.65x volume spike and -3.84% session move -> SELL (weakness)",
     "Expected down 4-5% in next 48 h",
     "[CNBC] TSLA cuts guidance and warns of weak demand; shares plunge in late trade",
     "Yahoo Finance=412.30; Alpha Vantage=405.10", 1.78,
     "price discrepancy 1.78% (Yahoo Finance 412.30, Alpha Vantage 405.10)"),
    ("INTC", "SELL", 2.45, 21.44, 21.98, -2.46, 110600000, 70000000, 1.58,
     "bearish", -0.55, 0.55,
     "Investigation + probe with 1.58x volume spike and -2.46% session move -> SELL (weakness)",
     "Expected down 2-3% in next 48 h",
     "[MarketWatch] INTC faces probe over foundry accounting as shares slide for third day",
     "Yahoo Finance=21.44; Polygon/Massive=21.46", 0.09, ""),
    ("MSFT", "", 0, 437.60, 435.90, 0.39, 24000000, 20000000, 1.20,
     "bullish", 0.20, 0.20, "", "",
     "[CNBC] MSFT to report quarterly results next week; analysts expect steady cloud growth",
     "Yahoo Finance=437.60", "", ""),
    ("RIVN", "", 0, 13.22, 13.10, 0.92, 95000000, 50000000, 1.90,
     "neutral", 0.0, 0.0, "", "",
     "[MarketWatch] RIVN sets annual meeting date",
     "Yahoo Finance=13.22", "", ""),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="overwrite an existing CSV")
    args = ap.parse_args()

    if OUT.exists() and not args.force:
        sys.exit(f"{OUT} already exists - pass --force to overwrite")

    today = datetime.date.today()
    session = today - datetime.timedelta(days=1)
    stamp = datetime.datetime.now().replace(microsecond=0).isoformat()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for (tk, action, rank, price, prev, chg, vol, avg, spike, label, score,
             strength, why, exp, head, srcs, disc, extra) in ROWS:
            w.writerow({
                "timestamp": stamp, "run_date": today.isoformat(),
                "session_date": session.isoformat(),
                "ticker": tk, "action": action, "rank_score": rank,
                "price": price, "prev_close": prev, "change_pct": chg,
                "volume": vol, "avg_volume_10d": avg, "spike_ratio": spike,
                "sentiment_label": label, "sentiment_score": score,
                "sentiment_strength": strength, "rationale": why,
                "expectation": exp, "headline": head, "sources": srcs,
                "discrepancy_pct": disc,
                "flags": FLAG + (("; " + extra) if extra else ""),
            })

    print(f"wrote {OUT}  ({len(ROWS)} rows)")


if __name__ == "__main__":
    main()