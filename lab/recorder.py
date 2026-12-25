"""Writes down, once a day, public numbers whose past nobody gives away. python -m lab.recorder

Good outside data mostly fails for one reason: only today's version can be had, and a test needs to know what could be seen THEN. So the recording starts now, and in a few months these can be tested honestly.

  jobs     open positions at public companies, in all and in sales and engineering, from their own job boards (Greenhouse, Lever)
  apps     the 100 most downloaded free and paid iPhone apps in the US, in order (Apple's marketing feed)
  ships    ships through eight narrow passages and container ships in all ports, as counted by satellite, as published today (IMF PortWatch). Later counts change
  flyers   airport passengers by day, as published today (TSA)

One line a day in data/record-YYYY-MM.jsonl.gz on the data branch. A source that fails is left out that day and never filled in later. Standard library only."""
import gzip
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WHO = {"User-Agent": "Skud Research/1.0 (https://github.com/SmaranKudapa/skud)", "Accept": "application/json"}
GREENHOUSE = {"NET": "cloudflare", "DDOG": "datadog", "MDB": "mongodb", "ESTC": "elastic", "OKTA": "okta", "ZS": "zscaler", "COIN": "coinbase", "HOOD": "robinhood", "ABNB": "airbnb", "PINS": "pinterest", "RDDT": "reddit",
              "DBX": "dropbox", "LYFT": "lyft", "RBLX": "roblox", "TWLO": "twilio", "DUOL": "duolingo", "AFRM": "affirm", "TOST": "toast", "CART": "instacart", "IOT": "samsara", "KVYO": "klaviyo", "HUBS": "hubspotjobs", "ASAN": "asana",
              "GTLB": "gitlab", "CVNA": "carvana", "SOFI": "sofi", "RBRK": "rubrik", "FIG": "figma", "TRIP": "tripadvisor", "XYZ": "block", "CHYM": "chime", "PTON": "peloton", "UPST": "upstart", "BRZE": "braze", "FSLY": "fastly",
              "PD": "pagerduty", "NTNX": "nutanix", "SNAP": "snapchat", "RKLB": "rocketlab", "PL": "planetlabs", "FLYW": "flywire", "LMND": "lemonade", "ROOT": "root", "MQ": "marqeta", "YEXT": "yext", "SMAR": "smartsheet"}
LEVER = {"PLTR": "palantir", "SPOT": "spotify", "OUST": "ouster", "QS": "quantumscape", "MTCH": "matchgroup", "VEEV": "veeva"}
PORTWATCH = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/{}/FeatureServer/0/query?"
SALES, BUILD = re.compile(r"sales|account (exec|manag)|business dev|customer success", re.I), re.compile(r"engineer|developer|scientist|research|machine learning", re.I)


def get(url, text=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers=WHO), timeout=60) as r:
        x = r.read()
    return x.decode("utf-8", "replace") if text else json.loads(x)


def count(titles):
    return [len(titles), sum(bool(SALES.search(t)) for t in titles), sum(bool(BUILD.search(t)) for t in titles)]


def jobs(get=get, wait=time.sleep):
    out = {}
    for t, b in {**GREENHOUSE, **LEVER}.items():
        try:
            out[t] = count([j["title"] for j in get(f"https://boards-api.greenhouse.io/v1/boards/{b}/jobs")["jobs"]] if t in GREENHOUSE else [j["text"] for j in get(f"https://api.lever.co/v0/postings/{b}?mode=json")])
        except Exception as e:                                         # a company that moved to another job board is simply missing
            print("jobs", t, type(e).__name__)
        wait(.3)
    if not out:
        raise RuntimeError("no job board answered")
    return out


def apps(get=get):
    return {k: [[a["id"], a["name"][:40]] for a in get(f"https://rss.marketingtools.apple.com/api/v2/us/apps/{k}/100/apps.json")["feed"]["results"]] for k in ("top-free", "top-paid")}


def ships(get=get):
    ask = lambda table, **q: [f["attributes"] for f in get(PORTWATCH.format(table) + urllib.parse.urlencode({"f": "json", **q}))["features"]]
    straits = ask("Daily_Chokepoints_Data", where="1=1", outFields="date,portname,n_total,n_container,n_tanker", orderByFields="date DESC", resultRecordCount=400)
    total = json.dumps([{"statisticType": "sum", "onStatisticField": k, "outStatisticFieldName": k} for k in ("portcalls_container", "portcalls_tanker", "import_container", "export_container")])
    ports = ask("Daily_Ports_Data", where="1=1", groupByFieldsForStatistics="date", outStatistics=total, orderByFields="date DESC", resultRecordCount=21)
    return {"straits": [[x["date"], x["portname"], x["n_total"], x["n_container"], x["n_tanker"]] for x in straits], "ports": ports}


def flyers(get=get):
    page = get("https://www.tsa.gov/travel/passenger-volumes", True)
    rows = re.findall(r"(\d{1,2}/\d{1,2}/\d{4})\s*</td>\s*<td[^>]*>\s*([\d,]+)", page)[:14]
    if not rows:
        raise RuntimeError("page changed")
    return [[d, int(n.replace(",", ""))] for d, n in rows]


def main(sources=(jobs, apps, ships, flyers), folder=ROOT / "data", now=None):
    now = now or datetime.now(timezone.utc)
    f = folder / f"record-{now:%Y-%m}.jsonl.gz"
    lines = gzip.decompress(f.read_bytes()).decode().splitlines() if f.exists() else []
    if any(json.loads(x)["at"][:10] == f"{now:%Y-%m-%d}" for x in lines):
        return print("Already written down today")
    row = {"at": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
    for s in sources:
        try:
            row[s.__name__] = s()
            print(s.__name__, "ok")
        except Exception as e:
            print(s.__name__, "missing today:", type(e).__name__, str(e)[:100])
    if len(row) == 1:
        raise SystemExit("Nothing answered")
    folder.mkdir(exist_ok=True)
    f.write_bytes(gzip.compress(("\n".join([*lines, json.dumps(row, separators=(",", ":"))]) + "\n").encode(), mtime=0))
    print(len(lines) + 1, "days this month,", f.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
