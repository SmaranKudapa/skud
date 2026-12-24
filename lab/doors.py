"""Counts how often every kind of question outside sports and crypto was asked since the archive ended. Saves nothing, prints no prices."""
import json
import time
from concurrent.futures import ThreadPoolExecutor

from . import club, heat


def pages(path, key, cap=6):
    out, cur = [], ""
    for _ in range(cap):
        d = json.loads(heat.get(f"{club.API}/{path}&limit=1000&cursor={cur}"))
        out, cur = out + d[key], d.get("cursor")
        time.sleep(.25)
        if not cur:
            break
    return out


def flu():
    for q in ("flu hospitalization", "influenza hospitalization rate", "measles cases", "flu"):
        for closed in ("", "&events_status=closed"):
            try:
                d = json.loads(heat.get("https://gamma-api.polymarket.com/public-search?limit_per_type=40&q=" + q.replace(" ", "%20") + closed))
                for e in d.get("events") or []:
                    print("FLU", q, closed[-6:], "|", e.get("title"), "|", e.get("slug"), "|", str(e.get("startDate"))[:10], str(e.get("endDate"))[:10], "closed", e.get("closed"), "volume", int(float(e.get("volume") or 0)), "answers", len(e.get("markets") or []), flush=True)
            except Exception as x:
                print("FLU", q, repr(x)[:200], flush=True)
    for u in ("https://api.github.com/repos/cdcepi/FluSight-forecast-hub/contents/model-output/FluSight-ensemble", "https://api.github.com/repos/cdcepi/FluSight-forecast-hub/contents/target-data"):
        try:
            print("FLU", [x["name"] for x in json.loads(heat.get(u))][-14:], flush=True)
        except Exception as x:
            print("FLU", repr(x)[:200])


def one(x):
    t = x["ticker"]
    try:
        m = {}
        for p in ("historical/markets?", "markets?status=settled&", "markets?status=open&"):
            for q in pages(f"{p}series_ticker={t}", "markets"):
                if q["close_time"] >= "2026-01-29":
                    m[q["ticker"]] = q
        done = [q for q in m.values() if q.get("result") in ("yes", "no")]
        return x, done, [q for q in m.values() if q["status"] in ("active", "open")]
    except Exception as e:
        return x, [], [type(e).__name__]


def main():
    flu()
    s = json.loads(heat.get(f"{club.API}/series"))["series"]
    print("LOOK all", len(s), {c: sum(x.get("category") == c for x in s) for c in {x.get("category") for x in s}})
    s = [x for x in s if x.get("category") not in ("Sports", "Crypto", "Mentions", "Financials", "Exotics") and "MENTION" not in x["ticker"] and x["ticker"].startswith("KX")
         and (x["frequency"] in ("daily", "weekly", "monthly") or x.get("category") == "Health") and not x["ticker"].startswith(("KXAAAGAS", "KXRAIN", "KXHIGH", "KXLOW"))]
    print("LOOK looking at", len(s), flush=True)
    out = []
    with ThreadPoolExecutor(5) as pool:
        for x, done, now in pool.map(one, s):
            e = {}
            for q in done:
                e[q["event_ticker"]] = e.get(q["event_ticker"], 0) + float(q["volume_fp"])
            if (len(e) >= 15 or x.get("category") == "Health") and (e or now):
                v = sorted(e.values())
                o = (len(e), x["ticker"], x["title"][:60], x["category"], x["frequency"], len(done), int(v[len(v) // 2]) if v else 0, len(now), ", ".join((y.get("name") or "")[:28] for y in (x.get("settlement_sources") or [])[:2]))
                print("LOOK", *o, sep=" | ", flush=True)


if __name__ == "__main__":
    main()
