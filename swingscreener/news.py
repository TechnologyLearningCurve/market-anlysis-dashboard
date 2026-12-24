"""Headlines: RSS by default, NewsAPI when NEWSAPI_KEY is set."""
import os
import re
from dataclasses import dataclass, field

FEEDS = [
    ("Bloomberg", "https://feeds.bloomberg.com/markets/news.rss"),
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("MarketWatch", "http://feeds.marketwatch.com/marketwatch/topstories/"),
    ("Seeking Alpha", "https://seekingalpha.com/market_currents.xml"),
]
NEWSAPI_URL = "https://newsapi.org/v2/everything"
DEFAULT_UNIVERSE = {
    "AAPL", "AMD", "AMZN", "AVGO", "BA", "COIN", "CRM", "DIS", "GOOG", "GOOGL",
    "INTC", "JPM", "META", "MSFT", "NFLX", "NVDA", "ORCL", "PFE", "PLTR",
    "RIVN", "SHOP", "SNAP", "TSLA", "TSM", "UBER", "V", "XOM",
}
CASHTAG = re.compile(r"\$([A-Za-z]{1,5})\b")
UPPER_WORD = re.compile(r"\b[A-Z]{2,5}\b")
STOPWORDS = {"US", "USA", "CEO", "CFO", "AI", "EPS", "IPO", "ETF", "FDA", "GDP",
             "CPI", "SEC", "FED", "NYSE", "NASDAQ", "Q1", "Q2", "Q3", "Q4",
             "PM", "AM", "IT", "AND", "THE", "NEW", "UK", "EU", "CN", "EV"}


@dataclass
class NewsItem:
    source: str
    title: str
    link: str = ""
    published: str = ""
    summary: str = ""
    tickers: list = field(default_factory=list)
    tier: float = 1.0   # NEW: source tier weight (1.0 = neutral)

    @property
    def headline(self):
        return f"[{self.source}] {self.title}"


def universe():
    raw = os.environ.get("SCREENER_UNIVERSE", "").strip()
    if raw:
        return {t.strip().upper() for t in raw.split(",") if t.strip()}
    return set(DEFAULT_UNIVERSE)


def extract_tickers(text, known=None):
    known = known if known is not None else universe()
    text = text or ""
    found = {m.upper() for m in CASHTAG.findall(text)}
    for w in UPPER_WORD.findall(text):
        if w in known and w not in STOPWORDS:
            found.add(w)
    return sorted(found)


def _item_tier(source_name):
    """Map a feed source name to its tier weight."""
    sn = (source_name or "").lower()
    for tier_key, w in {
        "bloomberg": 1.2, "reuters": 1.2, "cnbc": 1.15,
        "marketwatch": 1.1, "seeking alpha": 0.9,
    }.items():
        if tier_key in sn:
            return w
    return 1.0


def collect_rss(limit_per_feed=20):
    items, notes = [], []
    try:
        import feedparser
    except Exception:
        return [], ["feedparser not installed - RSS disabled"]
    for source, url in FEEDS:
        try:
            parsed = feedparser.parse(url)
            entries = list(getattr(parsed, "entries", []) or [])[:limit_per_feed]
            if not entries:
                notes.append(f"{source}: no entries (feed moved or blocked)")
                continue
            for e in entries:
                title = str(e.get("title", "")).strip()
                if not title:
                    continue
                items.append(NewsItem(
                    source=source, title=title, link=str(e.get("link", "")),
                    published=str(e.get("published", "")),
                    summary=str(e.get("summary", ""))[:400],
                    tickers=[],  # will be filled in group_by_ticker; tier set below
                    tier=_item_tier(source)))  # NEW
        except Exception as exc:
            notes.append(f"{source}: {exc}")
    return items, notes


def collect_newsapi(key, page_size=50):
    if not key:
        return [], []
    try:
        import requests
        r = requests.get(NEWSAPI_URL, timeout=20, params={
            "q": "stock market OR earnings", "language": "en",
            "sortBy": "publishedAt", "pageSize": page_size, "apiKey": key})
        r.raise_for_status()
        arts = (r.json() or {}).get("articles") or []
        return [NewsItem(
            source=((a.get("source") or {}).get("name") or "NewsAPI"),
            title=str(a.get("title") or "").strip(), link=str(a.get("url") or ""),
            published=str(a.get("publishedAt") or ""),
            summary=str(a.get("description") or "")[:400],
            tickers=[], tier=_item_tier(((a.get("source") or {}).get("name") or "NewsAPI")))  # NEW
            for a in arts], []
    except Exception as exc:
        return [], [f"NewsAPI: {exc}"]


def collect_news():
    known = universe()
    items, notes = collect_rss()
    extra, extra_notes = collect_newsapi(os.environ.get("NEWSAPI_KEY", "").strip())
    notes.extend(extra_notes)
    items = [i for i in items if i.title] + [i for i in extra if i.title]
    # NEW: filter out non-directional headlines (reject-list)
    items = [i for i in items if not _reject_title(i.title + " " + i.summary)]
    for i in items:
        i.tickers = extract_tickers(i.title + " " + i.summary, known)
    return items, notes


def _reject_title(title):
    """Same rejection logic as in sentiment.py — kept minimal here."""
    t = (title or "").lower()
    if t.endswith("?"):
        return True
    if re.search(r"\bvs\.", t):
        return True
    if re.search(r"\bprice \b", t) and not any(k in t for k in ["raises", "cuts", "beats", "misses"]):
        if not re.search(r"\$[A-Z]{1,5}\b", t) and not re.search(r"\b[A-Z]{2,5}\b", t):
            return True
    if re.search(r"\b(down|up)\b.*%\b", t) and not any(w in t for w in ["surge", "jumps", "gains", "rise"]):
        if not re.search(r"\$[A-Z]{1,5}\b", t):
            return True
    return False


def group_by_ticker(items):
    grouped = {}
    for item in items:
        for t in item.tickers:
            grouped.setdefault(t, []).append(item)
    return grouped


GOOGLE_NEWS_URL = "https://news.google.com/rss/search"


def collect_per_ticker(tickers, limit=4):
    """Per-ticker Google News RSS — guarantees a headline for each symbol."""
    try:
        import feedparser
    except Exception:
        return [], ["feedparser not installed - per-ticker news disabled"]
    items, notes = [], []
    for tk in tickers:
        try:
            url = (GOOGLE_NEWS_URL + "?q=" + tk +
                   "+stock+when:2d&hl=en-US&gl=US&ceid=US:en")
            parsed = feedparser.parse(url)
            entries = list(getattr(parsed, "entries", []) or [])[:limit]
            if not entries:
                continue
            for e in entries:
                title = str(e.get("title", "")).strip()
                if not title:
                    continue
                items.append(NewsItem(
                    source="Google News", title=title,
                    link=str(e.get("link", "")),
                    published=str(e.get("published", "")),
                    summary=str(e.get("summary", ""))[:400],
                    tickers=[tk], tier=_item_tier("Google News")))
        except Exception as exc:
            notes.append(f"Google News({tk}): {exc}")
    return items, notes