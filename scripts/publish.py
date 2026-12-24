#!/usr/bin/env python3
"""Build dashboard/board.json from the screener's CSV output.

Reads   data/consolidated_history.csv  (keeps only the newest run_date)
Opt.    data/performance.json          (if a tracker wrote one)
Writes  dashboard/board.json           (the shape the dashboard fetches)
"""
from __future__ import annotations

import csv
import datetime
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
HISTORY = ROOT / "data" / "consolidated_history.csv"
PERF = ROOT / "data" / "performance.json"
OUT = ROOT / "dashboard" / "board.json"

TEXT_FIELDS = ("timestamp", "run_date", "session_date", "ticker", "action",
               "rationale", "expectation", "headline", "sources", "flags",
               "sentiment_label")
NUM_FIELDS = ("rank_score", "price", "prev_close", "change_pct", "volume",
              "avg_volume_10d", "spike_ratio", "sentiment_score",
              "sentiment_strength", "discrepancy_pct")


def _f(v):
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return 0.0


def normalise_row(o):
    out = {k: str(o.get(k, "") or "").strip() for k in TEXT_FIELDS}
    out["ticker"] = out["ticker"].upper()
    out["action"] = out["action"].upper()
    out["sentiment_label"] = out["sentiment_label"].lower() or "neutral"
    for k in NUM_FIELDS:
        raw = o.get(k, "")
        out[k] = "" if (k == "discrepancy_pct" and str(raw).strip() == "") else _f(raw)
    return out


def load_rows():
    if not HISTORY.exists():
        sys.exit(f"error: {HISTORY} not found - run the screener first")
    with HISTORY.open(newline="", encoding="utf-8-sig") as fh:
        rows = [normalise_row(r) for r in csv.DictReader(fh)]
    dates = sorted({r["run_date"] for r in rows if r["run_date"]})
    if dates:
        latest = dates[-1]
        rows = [r for r in rows if r["run_date"] == latest]
        print(f"run_date {latest}: {len(rows)} row(s)")
    return [r for r in rows if r["ticker"]]


def empty_perf():
    return {
        "overall": {"total": 0, "evaluated": 0, "pending": 0, "hits": 0,
                    "partials": 0, "misses": 0, "hit_rate_pct": None,
                    "direction_accuracy_pct": None,
                    "avg_expected_abs_pct": None, "avg_realized_abs_pct": None,
                    "avg_realized_signed_pct": None},
        "by_action": [],
        "picks": [],
    }


def load_perf():
    perf = empty_perf()
    if PERF.exists():
        try:
            loaded = json.loads(PERF.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(f"warning: ignoring {PERF.name}: {e}", file=sys.stderr)
            return perf
        for key in perf:
            if key in loaded:
                perf[key] = loaded[key]
    return perf


def main():
    rows = load_rows()
    if not rows:
        sys.exit("error: no ticker rows in the CSV")
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    payload = {
        "rows": rows,
        "performance": load_perf(),
        "generated_at": now.isoformat().replace("+00:00", "Z"),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}  ({len(rows)} rows)")


if __name__ == "__main__":
    main()
