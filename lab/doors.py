"""Looks inside a data source before anything is built on it.   python -m lab.doors"""
import json
import urllib.request

import pandas as pd

from . import hub

WHO = hub.WHO


def ask(url, data=None, **more):
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers={**WHO, **more})
    with urllib.request.urlopen(r, timeout=90) as f:
        return f.read()


def look(name, get):
    try:
        print("LOOK OPEN  ", name, str(get())[:1500].replace("\n", " / "), flush=True)
    except Exception as e:
        print("LOOK CLOSED", name, repr(e)[:200], flush=True)


def catalogue():
    import pyarrow.parquet as pq
    fs = [f for f in hub.files("open-edgar-sec/filing-catalog") if f.startswith("filing_targets/")]
    out = []
    for f in fs[-3:]:
        d = pq.read_table(hub.grab("datasets/open-edgar-sec/filing-catalog", f, "/tmp/c.parquet"), columns=["source_cik", "form", "filing_date"]).to_pandas()
        out.append((f[-13:], len(d), d.source_cik.min(), d.source_cik.max(), d.filing_date.max()))
    for f in fs[:: max(1, len(fs) // 12)]:
        d = pq.read_table(hub.grab("datasets/open-edgar-sec/filing-catalog", f, "/tmp/c.parquet"), columns=["source_cik", "form", "filing_date"]).to_pandas()
        out.append((f[-13:], d.source_cik.min(), d.source_cik.max()))
    return len(fs), out


def hubs(q):
    return [(x["id"], x.get("lastModified", "")[:10], x.get("downloads")) for x in json.loads(ask(f"https://huggingface.co/api/datasets?search={q}&sort=downloads&direction=-1&limit=20&full=true"))]


if __name__ == "__main__":
    look("treasury auctions", lambda: ask("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?fields=record_date,security_type,security_term,auction_date,announcemt_date,issue_date,reopening&filter=security_type:in:(Note,Bond),auction_date:gte:2026-10-01&page[size]=5").decode())
    look("storms gfz", lambda: (lambda t: (len(t), t[-600:]))(ask("https://kp.gfz.de/app/files/Kp_ap_Ap_SN_F107_since_1932.txt").decode()))
    look("storms noaa", lambda: ask("https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json").decode())
    look("finra short interest api", lambda: ask("https://api.finra.org/data/group/otcMarket/name/consolidatedShortInterest", {"limit": 3, "compareFilters": [{"compareType": "EQUAL", "fieldName": "symbolCode", "fieldValue": "GME"}]}, **{"Content-Type": "application/json", "Accept": "application/json"}).decode())
    look("finra partitions", lambda: ask("https://api.finra.org/partitions/group/otcMarket/name/consolidatedShortInterest", Accept="application/json").decode())
    for d in ("20210115", "20180115", "20260630"):
        look("finra file " + d, lambda: ask(f"https://cdn.finra.org/equity/otcmarket/biweekly/shrt{d}.csv").decode()[:300])
    for d in ("20120105", "20180105", "20261215"):
        look("finra daily " + d, lambda: ask(f"https://cdn.finra.org/equity/regsho/daily/CNMSshvol{d}.txt").decode()[:300])
    for q in ("congress", "stock-trades", "short-interest", "senate"):
        look("hub " + q, lambda: hubs(q))
    look("house watcher", lambda: ask("https://house-stock-watcher-data.s3-us-west-2.amazonaws.com/data/all_transactions.json")[:300])
    look("senate watcher", lambda: ask("https://raw.githubusercontent.com/timothycarambat/senate-stock-watcher-data/master/aggregate/all_transactions.json")[:500])
    look("fed dates", lambda: len(ask("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm")))
    look("catalogue", catalogue)
