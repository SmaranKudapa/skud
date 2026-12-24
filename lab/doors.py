"""Looks inside a data source before anything is built on it.   python -m lab.doors"""
import json
import urllib.request

import pandas as pd

from skud.alpaca import bars, fetch, keys, sign_in

from . import hub


def ask(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=hub.WHO), timeout=60) as f:
        return f.read().decode()


def look(name, get):
    try:
        print("LOOK OPEN  ", name, str(get())[:1400].replace("\n", " / "), flush=True)
    except Exception as e:
        print("LOOK CLOSED", name, repr(e)[:200], flush=True)


if __name__ == "__main__":
    look("bills", lambda: (lambda d: (len(d), d[0], d[-1]))(json.loads(ask("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/avg_interest_rates?fields=record_date,avg_interest_rate_amt&filter=security_desc:eq:Treasury%20Bills&sort=record_date&page[size]=1000"))["data"]))
    for x in ("VIX", "VIX3M"):
        look(x, lambda: (lambda t: (len(t), t[:3], t[-2:]))(ask(f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{x}_History.csv").splitlines()))
    d = hub.calendar("earnings")
    print("LOOK earnings", {c: str(t)[:12] for c, t in d.dtypes.items()})
    print("LOOK row", d[d.sue.notna()].sample(1, random_state=3).astype(str).iloc[0].to_dict())
    host, h = sign_in(*keys())
    for day in ("2016-03-01", "2025-03-04"):
        got, pages = bars(fetch, host, h, symbols="SPY,QQQ", timeframe="1Min", start=day, end=day, adjustment="raw")
        print("LOOK minutes", day, pages, {s: (len(v), v[len(v) // 2]) for s, v in got.items()})
