"""Knocks on possible data sources and prints what answers. Saves nothing."""
import json
import re
import urllib.parse

from .heat import get

G = "https://gamma-api.polymarket.com"


def main():
    seen = {}
    for page in range(1, 9):
        d = json.loads(get(f"{G}/public-search?q={urllib.parse.quote('highest temperature in')}&limit_per_type=50&page={page}&events_status=active"))
        for e in d.get("events") or []:
            seen[e["title"]] = e
        if not (d.get("pagination") or {}).get("hasMore"):
            break
    print("LOOK", len(seen), page, d.get("pagination"))
    us = {t: e for t, e in seen.items() if any("°F" in (m.get("groupItemTitle") or "") for m in e.get("markets") or [])}
    print("LOOK US", {t: re.findall(r"\((K[A-Z]{3})\)", (e["markets"][0].get("description") or "") + (e.get("description") or ""))[:1] for t, e in us.items()})
    e = next((e for t, e in us.items() if "NYC" in t and "26" in t), next(iter(us.values())))
    print("LOOK FULL", e["title"], e.get("slug"), "\n", e["markets"][0]["description"])
    print("LOOK ANSWERS", [(m.get("groupItemTitle"), m.get("bestBid"), m.get("bestAsk"), m.get("outcomePrices"), m.get("closed"), m.get("acceptingOrders")) for m in e["markets"]])
    k = json.loads(e["markets"][4]["clobTokenIds"])
    for t in k:
        b = json.loads(get(f"https://clob.polymarket.com/book?token_id={t}"))
        print("LOOK BOOK", b.get("asks", [])[-4:], b.get("bids", [])[-3:])
    x = get("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=LGA&data=tmpf&year1=2026&month1=12&day1=20&year2=2026&month2=12&day2=22&tz=America/New_York&format=onlycomma&latlon=no&missing=empty&trace=empty&report_type=3")
    print("LOOK ASOS", x[:900])
    print("LOOK EVENT BY SLUG", [(m["groupItemTitle"], m["outcomePrices"], m["closed"], m.get("umaResolutionStatus")) for v in json.loads(get(f"{G}/events?slug={re.sub('december-2[0-9]', 'december-22', e['slug'])}")) for m in v["markets"]])


if __name__ == "__main__":
    main()
