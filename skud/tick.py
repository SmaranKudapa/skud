"""The hourly price check. How far has each name moved since the last close? The dashboard multiplies that by what each strategy holds.
Prices are 15 minutes old, which is what the free plan allows. Standard library only."""
import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .alpaca import bars, fetch, keys, sign_in
from .store import ROOT, now


def moves(data, get=fetch, when=None):
    when = when or datetime.now(timezone.utc)
    here = when.astimezone(ZoneInfo("America/New_York"))                    # late in the evening it is already tomorrow in UTC
    opened, until = here.replace(hour=9, minute=30, second=0, microsecond=0), here - timedelta(minutes=16)
    if until <= opened or here.weekday() > 4:
        return None
    names = sorted({n for s in data["strategies"] if s.get("state") for n in s["held"]} | {"SPY"})
    host, headers = sign_in(*keys(), get)
    stamp = lambda t: t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    end, q = stamp(until), {"symbols": ",".join(names), "adjustment": "all"}
    today = here.strftime("%Y-%m-%d")
    fresh, _ = bars(get, host, headers, timeframe="15Min", start=stamp(opened), end=end, **q)
    daily, _ = bars(get, host, headers, timeframe="1Day", start=(when - timedelta(days=8)).strftime("%Y-%m-%d"), end=end, **q)
    lost = [n for n in names if n not in daily]                            # renamed since the year's list of companies was made: asked for by who had the ticker then, as big.py does
    if lost:
        q = {**q, "symbols": ",".join(lost), "asof": f"{here.year - 1}-12-31"}
        fresh |= bars(get, host, headers, timeframe="15Min", start=stamp(opened), end=end, **q)[0]
        daily |= bars(get, host, headers, timeframe="1Day", start=(when - timedelta(days=8)).strftime("%Y-%m-%d"), end=end, **q)[0]
    out = {}
    for n in names:
        before = [b["c"] for b in daily.get(n, []) if b["t"][:10] < today]
        if fresh.get(n) and before:
            out[n] = round(fresh[n][-1]["c"] / before[-1] - 1, 5)
    return {"at": now(), "day": today, "moves": out} if "SPY" in out else None


if __name__ == "__main__":
    data, crowd = json.loads((ROOT / "site" / "data.json").read_text()), ROOT / "site" / "crowd.json"
    if crowd.exists():
        data["strategies"] += json.loads(crowd.read_text())["rows"]
    got = moves(data)
    if got:
        (ROOT / "site" / "live.json").write_text(json.dumps(got))
    print(f"{len(got['moves'])} names moved, SPY {got['moves']['SPY']:+.2%}" if got else "Market closed")
