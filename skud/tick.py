"""The hourly price check. How far has each name moved since the last close? The dashboard multiplies that by what each strategy holds.
Prices are 15 minutes old, which is what the free plan allows. Standard library only."""
import json
from datetime import datetime, timedelta, timezone

from .alpaca import bars, fetch, keys, sign_in
from .store import ROOT, now


def moves(data, get=fetch, when=None):
    when = when or datetime.now(timezone.utc)
    names = sorted({n for s in data["strategies"] if s.get("state") for n in s["held"]} | {"SPY"})
    host, headers = sign_in(*keys(), get)
    end, q = (when - timedelta(minutes=16)).strftime("%Y-%m-%dT%H:%M:%SZ"), {"symbols": ",".join(names), "adjustment": "all"}
    today = when.strftime("%Y-%m-%d")
    fresh, _ = bars(get, host, headers, timeframe="15Min", start=f"{today}T14:00:00Z" if when.month in (12, 1, 2) else f"{today}T13:30:00Z", end=end, **q)
    daily, _ = bars(get, host, headers, timeframe="1Day", start=(when - timedelta(days=8)).strftime("%Y-%m-%d"), end=end, **q)
    out = {}
    for n in names:
        before = [b["c"] for b in daily.get(n, []) if b["t"][:10] < today]
        if fresh.get(n) and before:
            out[n] = round(fresh[n][-1]["c"] / before[-1] - 1, 5)
    return {"at": now(), "day": today, "moves": out} if "SPY" in out else None


if __name__ == "__main__":
    got = moves(json.loads((ROOT / "site" / "data.json").read_text()))
    if got:
        (ROOT / "site" / "live.json").write_text(json.dumps(got))
    print(f"{len(got['moves'])} names moved, SPY {got['moves']['SPY']:+.2%}" if got else "Market closed")
