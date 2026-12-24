"""Multi-source price/volume verification. Yahoo primary; AV + Massive optional."""
import math
from dataclasses import dataclass, field

DISCREPANCY_LIMIT_PCT = 1.0
AV_URL = "https://www.alphavantage.co/query"
MASSIVE_URL = "https://api.massive.com/v2/aggs/ticker/{ticker}/prev"


@dataclass
class Quote:
    ticker: str
    price: float = 0.0
    prev_close: float = 0.0
    change_pct: float = 0.0
    volume: float = 0.0
    avg_volume_10d: float = 0.0
    spike_ratio: float = 0.0
    sources: dict = field(default_factory=dict)
    discrepancy_pct: float = 0.0
    flags: list = field(default_factory=list)
    prev_date: str = ""

    def source_string(self):
        return "; ".join(f"{k}={v:.2f}" for k, v in self.sources.items())

    def flag_string(self):
        return "; ".join(self.flags)


def _ok(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return False
    return math.isfinite(f) and f > 0


def _yahoo(ticker):
    try:
        import yfinance as yf
        hist = yf.Ticker(ticker).history(period="1mo", interval="1d", auto_adjust=False)
    except Exception:
        return None
    if hist is None or getattr(hist, "empty", True) or len(hist.index) < 2:
        return None
    rows, dates = [], []
    try:
        for d, c, v in zip(list(hist.index), hist["Close"].tolist(),
                           hist["Volume"].tolist()):
            if _ok(c):
                rows.append((float(c), float(v) if _ok(v) else 0.0))
                dates.append(str(d)[:10])
    except Exception:
        return None
    if len(rows) < 2:
        return None
    closes = [c for c, _ in rows]
    vols = [v for _, v in rows]
    prior = vols[:-1][-10:]
    return {"price": closes[-1], "prev_close": closes[-2], "volume": vols[-1],
            "avg_volume_10d": sum(prior) / len(prior) if prior else 0.0,
            "prev_date": dates[-2] if len(dates) >= 2 else ""}


def _alpha_vantage(ticker, key):
    if not key:
        return None
    try:
        import requests
        r = requests.get(AV_URL, timeout=15, params={
            "function": "GLOBAL_QUOTE", "symbol": ticker, "apikey": key})
        r.raise_for_status()
        q = (r.json() or {}).get("Global Quote") or {}
        price = float(q.get("05. price") or 0)
        if not _ok(price):
            return None
        return {"price": price,
                "prev_close": float(q.get("08. previous close") or 0),
                "volume": float(q.get("06. volume") or 0)}
    except Exception:
        return None


def _massive(ticker, key):
    if not key:
        return None
    try:
        import requests
        r = requests.get(MASSIVE_URL.format(ticker=ticker), timeout=15,
                         params={"adjusted": "true", "apiKey": key})
        r.raise_for_status()
        results = (r.json() or {}).get("results") or []
        if not results:
            return None
        price = float(results[0].get("c") or 0)
        if not _ok(price):
            return None
        return {"price": price, "volume": float(results[0].get("v") or 0)}
    except Exception:
        return None


def fetch_quote(ticker, alpha_key=None, massive_key=None):
    yahoo = _yahoo(ticker)
    av = _alpha_vantage(ticker, alpha_key)
    mv = _massive(ticker, massive_key)
    base = yahoo or av or mv
    if not base or not _ok(base.get("price")):
        return None

    q = Quote(ticker=ticker)
    q.price = float(base["price"])
    q.prev_close = float(base.get("prev_close") or 0)
    q.volume = float(base.get("volume") or 0)
    q.avg_volume_10d = float(base.get("avg_volume_10d") or 0)
    q.prev_date = str(base.get("prev_date") or "")

    for name, src in (("Yahoo Finance", yahoo), ("Alpha Vantage", av),
                      ("Polygon/Massive", mv)):
        if src and _ok(src.get("price")):
            q.sources[name] = float(src["price"])

    prices = list(q.sources.values())
    if len(prices) >= 2:
        lo, hi = min(prices), max(prices)
        q.discrepancy_pct = round((hi - lo) / lo * 100, 2)
        if q.discrepancy_pct > DISCREPANCY_LIMIT_PCT:
            detail = ", ".join(f"{k} {v:.2f}" for k, v in q.sources.items())
            q.flags.append(f"price discrepancy {q.discrepancy_pct:.2f}% ({detail})")

    if q.prev_close > 0:
        q.change_pct = round((q.price - q.prev_close) / q.prev_close * 100, 2)
    if q.avg_volume_10d > 0:
        q.spike_ratio = round(q.volume / q.avg_volume_10d, 2)
    return q
