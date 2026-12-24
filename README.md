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
