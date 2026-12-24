"""CSV persistence: daily file plus the consolidated history."""
import csv
import pathlib

FIELDS = ["timestamp", "run_date", "session_date", "ticker", "action", "rank_score",
          "price", "prev_close", "change_pct", "volume", "avg_volume_10d",
          "spike_ratio", "sentiment_label", "sentiment_score", "sentiment_strength",
          "rationale", "expectation", "headline", "sources", "discrepancy_pct",
          "flags"]

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def write_rows(rows, run_date):
    DATA.mkdir(parents=True, exist_ok=True)
    daily = DATA / f"analysis_{run_date}.csv"
    with daily.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})

    history = DATA / "consolidated_history.csv"
    kept = []
    if history.exists():
        with history.open(newline="", encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                if str(r.get("run_date", "")).strip() != run_date:
                    kept.append(r)
    with history.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in kept:
            w.writerow({k: r.get(k, "") for k in FIELDS})
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})
    return daily, history
