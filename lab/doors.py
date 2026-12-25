"""One-off: do the news keys work? Never shows a key or any text."""
import json, os, urllib.error, urllib.parse, urllib.request
i, s = ((os.environ.get(k) or "").strip() for k in ("ALPACA_NEWS_ID", "ALPACA_NEWS_SECRET"))
print("DOOR id there:", bool(i), "| secret there:", bool(s), "| same thing twice:", i == s and bool(i), "| swapped:", s.startswith(("PK", "AK")))
def ask(n, u):
    try: d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"APCA-API-KEY-ID": i, "APCA-API-SECRET-KEY": s}), timeout=60)); print("DOOR", n, "works |", {k: len(v) for k, v in d.items() if hasattr(v, "__len__") and not isinstance(v, str)}); return d
    except urllib.error.HTTPError as e: print("DOOR", n, "refused", e.code)
if i and s:
    for y in ("2015-06-01", "2018-06-01", "2022-06-01", "2026-12-22"):
        ask("news " + y, f"https://data.alpaca.markets/v1beta1/news?start={y}T12:00:00Z&limit=50&sort=asc")
    ask("prices", "https://data.alpaca.markets/v2/stocks/bars?symbols=SPY&timeframe=1Day&start=2020-01-02&end=2020-01-10")
