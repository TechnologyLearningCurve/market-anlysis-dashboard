#!/usr/bin/env bash
# setup_repo.sh - writes the free-hosting files into this project folder.
# Run from the project root:  bash setup_repo.sh
set -euo pipefail
cd "$(dirname "$0")"
echo "project root: $(pwd)"

mkdir -p .github/workflows scripts data dashboard logs

# ---------------------------------------------------------------- .gitignore
cat > .gitignore <<'EOF'
.venv/
.env
__pycache__/
*.pyc
logs/
*.key
data/board.json
dashboard/board.json
EOF
echo "wrote .gitignore"

# ------------------------------------------------------------ requirements.txt
if [ -f requirements.txt ]; then
  echo "requirements.txt already exists - left alone"
else
  cat > requirements.txt <<'EOF'
yfinance
requests
feedparser
EOF
  echo "wrote a starter requirements.txt - replace with your real deps if they differ"
fi

# ------------------------------------------------- .github/workflows/daily.yml
cat > .github/workflows/daily.yml <<'EOF'
name: Daily market board

on:
  schedule:
    - cron: "30 12 * * 1-5"   # 12:30 UTC, Mon-Fri
  workflow_dispatch:

permissions:
  contents: write
  pages: write
  id-token: write

concurrency:
  group: daily-board
  cancel-in-progress: false

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install deps
        if: hashFiles('requirements.txt') != ''
        run: pip install -r requirements.txt

      - name: Run screener
        env:
          ALPHAVANTAGE_KEY: ${{ secrets.ALPHAVANTAGE_KEY }}
          POLYGON_KEY: ${{ secrets.POLYGON_KEY }}
          NEWSAPI_KEY: ${{ secrets.NEWSAPI_KEY }}
        run: python -m swingscreener

      - name: Publish board.json
        run: python scripts/publish.py

      - name: Commit data back
        run: |
          git config user.name  "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add -A data dashboard/board.json
          git diff --quiet --cached || git commit -m "chore: daily board $(date -u +%F)"
          git push

      - uses: actions/configure-pages@v5
      - uses: actions/upload-pages-artifact@v3
        with:
          path: dashboard

  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - id: deployment
        uses: actions/deploy-pages@v4
EOF
echo "wrote .github/workflows/daily.yml"

# --------------------------------------------------------- scripts/publish.py
cat > scripts/publish.py <<'PY'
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
PY
chmod +x scripts/publish.py
echo "wrote scripts/publish.py"

# ------------------------------------------------------------------- README
cat > README.md <<'EOF'
# Daily Market Analysis

Weekday 07:30 screener run by GitHub Actions; results published to GitHub Pages.

- `swingscreener/` - the screening package (`python -m swingscreener`)
- `scripts/publish.py` - turns `data/consolidated_history.csv` into `dashboard/board.json`
- `dashboard/index.html` - the static dashboard (fetches `./board.json`)
- `.github/workflows/daily.yml` - cron + Pages deploy

Live site: https://technologylearningcurve.github.io/market-anlysis-dashboard/

Secrets required (Settings -> Secrets and variables -> Actions):
`ALPHAVANTAGE_KEY`, optionally `POLYGON_KEY`, `NEWSAPI_KEY`.

Heuristic analysis for personal research only. Not investment advice.
EOF
echo "wrote README.md"

# ------------------------------------------------------------------ pre-flight
fail=0
for f in dashboard/index.html swingscreener/__main__.py; do
  if [ -e "$f" ]; then echo "  ok    $f"; else echo "  MISSING  $f"; fail=1; fi
done

echo
if [ "$fail" -ne 0 ]; then
  cat <<'HINT'

Missing files:
  dashboard/index.html  -> download the canvas page into dashboard/
  swingscreener/        -> the Python package must live in this folder
Re-run this script once they are in place.
HINT
  exit 1
fi

echo "All files in place. Next:"
echo "  git add -A"
echo "  git commit -m \"feat: dashboard, daily workflow, board publisher\""
echo "  git remote add origin https://github.com/TechnologyLearningCurve/market-anlysis-dashboard.git"
echo "  git push -u origin main"