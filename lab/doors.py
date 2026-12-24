"""How are the monthly rain questions laid out? Saves nothing, prints no prices."""
import json
import re

from . import club, heat
from .later import pages


def main():
    s = [x["ticker"] for x in json.loads(heat.get(f"{club.API}/series"))["series"] if re.match(r"KXRAIN[A-Z]{2,5}M$", x["ticker"])]
    n = 0
    for t in s:
        m = pages(f"historical/markets?series_ticker={t}", "markets") + pages(f"markets?status=settled&series_ticker={t}", "markets")
        if m:
            e = sorted({q["event_ticker"] for q in m}); n += len(e)
            q = m[0]
            print("LOOK", t, len(e), e[:2], e[-1:], q["ticker"], q["open_time"][:10], q["close_time"][:10], q.get("floor_strike"), q.get("strike_type"), q.get("expiration_value"), "|", q["rules_primary"][:260], "|", q.get("rules_secondary", "")[-330:].replace("\n", " ") if n < 60 else "", flush=True)
    print("LOOK city months", n)
    c = {}
    for q in pages("historical/markets?series_ticker=KXRAIN", "markets") + pages("markets?status=settled&series_ticker=KXRAIN", "markets"):
        k = club.place(q); c[k] = c.get(k, 0) + 1
    print("LOOK rain cities", {k: v for k, v in c.items() if k not in club.CITY})
    d = json.loads(heat.get(f"{heat.IEM}/json/cli.py?station=KAUS&year=2008"))["results"]
    print("LOOK oldest reports", len(d), d[100].get("precip") if len(d) > 100 else None)


if __name__ == "__main__":
    main()
