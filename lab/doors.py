"""Which questions about published numbers are asked often enough to test? Counts only. Saves nothing, prints no prices of bets."""
import json
import time
from collections import Counter

from . import club, heat

SKIP = {"Sports", "Crypto", "Mentions", "Entertainment", "Elections", "Politics", "Climate and Weather", "Exotics", "Financials"}


def main():
    s = json.loads(heat.get(f"{club.API}/series?include_volume=true"))["series"]
    print("LOOK all", len(s), Counter(x.get("category") for x in s).most_common(30))
    s = [x for x in s if x.get("category") not in SKIP and x.get("frequency") in ("daily", "weekly", "monthly", "hourly", "custom") and float(x.get("volume_fp") or x.get("volume") or 0) > 20000]
    print("LOOK kept", len(s))
    rows, t0 = [], time.time()
    for x in s:
        if time.time() - t0 > 3000:
            print("LOOK out of time")
            break
        ev, cur = {}, ""
        for _ in range(12):
            d = json.loads(heat.get(f"{club.API}/events?series_ticker={x['ticker']}&status=settled&limit=200&cursor={cur}"))
            ev |= {e["event_ticker"]: (e.get("strike_date") or "")[:10] for e in d["events"]}
            cur = d.get("cursor")
            time.sleep(.12)
            if not cur:
                break
        o = json.loads(heat.get(f"{club.API}/events?series_ticker={x['ticker']}&status=open&limit=20"))["events"]
        rows.append((len(ev), x["ticker"], x["category"], x["frequency"], len(o), int(float(x.get("volume_fp") or x.get("volume") or 0)), min(ev.values(), default=""), max(ev.values(), default=""), x["title"][:70], (x.get("settlement_sources") or [{}])[0].get("name", "")[:30]))
        time.sleep(.12)
    for r in sorted(rows, reverse=True):
        if r[0] >= 8 and r[4]:
            print("LOOK", *r, sep=" | ", flush=True)


if __name__ == "__main__":
    main()
