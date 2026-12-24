"""Knocks on possible data sources and prints what answers. Saves nothing."""
import json
import urllib.error
import urllib.request

import pandas as pd

from . import bets as B
from .heat import get, reports, when
from .hub import WHO
from .rain import CITY


def main():
    c = B.prepare()
    m = c.execute(f"SELECT ticker, series, title, yes_sub_title, result FROM '{B.MARKETS}' WHERE series IN ({', '.join(repr(k) for k in CITY)})").df()
    m["day"], m["least"] = m.ticker.map(when), pd.to_numeric(m.ticker.str.extract(r"-T([\d.]+)$")[0], errors="coerce")
    m = m[m.day < "2025-07-01"].dropna(subset=["day", "least"])
    raw = {}
    for s in ("KNYC", "KSEA"):
        for y in (2021, 2022, 2025):
            for r in json.loads(get(f"https://mesonet.agron.iastate.edu/json/cli.py?station={s}&year={y}"))["results"]:
                raw[s, pd.Timestamp(r["valid"])] = r["precip"]
    m["report"] = [raw.get((CITY[s], d)) for s, d in zip(m.series, m.day)]
    m["before"] = [raw.get((CITY[s], d - pd.Timedelta(days=1))) for s, d in zip(m.series, m.day)]
    m["after"] = [raw.get((CITY[s], d + pd.Timedelta(days=1))) for s, d in zip(m.series, m.day)]
    n = lambda x: pd.to_numeric(x.replace("T", .001), errors="coerce")
    print("LOOK as is, trace counts, day before, day after:")
    for s, g in m.groupby("series"):
        real = g.result == "yes"
        print("LOOK", s, len(g), {k: round(float((v == real).mean()), 3) for k, v in {"plain": n(g.report).where(g.report != "T", 0) > g.least, "trace": n(g.report) > g.least, "at least": n(g.report).where(g.report != "T", 0) >= g.least.clip(lower=.001),
              "before": n(g.before).where(g.before != "T", 0) > g.least, "after": n(g.after).where(g.after != "T", 0) > g.least}.items()}, "lines", g.least.value_counts().to_dict())
        bad = g[(n(g.report).where(g.report != "T", 0) > g.least) != real]
        print(bad.sort_values("day")[["ticker", "title", "yes_sub_title", "result", "before", "report", "after"]].iloc[::max(1, len(bad) // 14)].to_string(index=False, header=False))
    G = "https://gamma-api.polymarket.com"
    for q in ("tsa", "highest temperature", "temperature in nyc", "rain nyc", "cpi", "inflation", "netflix top"):
        try:
            d = json.loads(get(f"{G}/public-search?q={urllib.parse.quote(q)}&limit_per_type=12&events_status=active"))
            print("LOOK POLY", q, [(e.get("title"), e.get("endDate", "")[:16], round(float(e.get("volume") or 0)), len(e.get("markets") or [])) for e in d.get("events") or []][:12])
            for e in (d.get("events") or [])[:1]:
                k = (e.get("markets") or [{}])[0]
                print("   ", {x: str(k.get(x))[:500] for x in ("question", "groupItemTitle", "description", "resolutionSource", "outcomes", "outcomePrices", "bestBid", "bestAsk", "volume", "liquidity", "feesEnabled", "feeSchedule", "clobTokenIds")})
        except Exception as e:
            print("NO", q, repr(e)[:200])


if __name__ == "__main__":
    import urllib.parse
    main()
