"""Power prices and peak demand: how questions settle, and which sources answer. Saves nothing, prints no prices of bets."""
import io
import json
import urllib.request
import zipfile

import pandas as pd

from . import club, heat
from .later import pages


def door(url, n=300):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=heat.WHO), timeout=60) as r:
            b = r.read()
            print("LOOK DOOR", r.status, len(b), url[:130], b[:n] if n else "", flush=True)
            return b
    except Exception as e:
        print("LOOK DOOR", repr(e)[:160], url[:130], flush=True)


def main():
    for s in "KXERCOTNORTHW KXERCOTWESTW KXERCOTHOUW KXMISOINDW KXPJMWESTW KXPJMDOMW KXPJMAEPDAYW KXTXERCOTPEAKD".split():
        m = pages(f"historical/markets?series_ticker={s}", "markets") + pages(f"markets?status=settled&series_ticker={s}", "markets")
        m = sorted({q["ticker"]: q for q in m}.values(), key=lambda q: q["close_time"])
        if m:
            q = m[-1]
            print("LOOK", s, len(m), "answers", len({x["event_ticker"] for x in m}), "questions", m[0]["close_time"][:10], q["close_time"][:10], q["ticker"], q["open_time"][:16], q["close_time"][:16], "value", q.get("expiration_value"), "|", q["rules_primary"][:500], "|", q.get("rules_secondary", "")[:600].replace("\n", " "), flush=True)
    a = door("https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId=12331", 0)
    if a:
        d = json.loads(a)["ListDocsByRptTypeRes"]["DocumentList"]
        print("LOOK daily files", len(d), d[0]["Document"]["ConstructedName"], d[-1]["Document"]["ConstructedName"])
    a = door("https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId=13060", 0)
    if a:
        d = json.loads(a)["ListDocsByRptTypeRes"]["DocumentList"]
        print("LOOK yearly files", [(x["Document"]["FriendlyName"], x["Document"]["DocID"]) for x in d][:6])
        b = door("https://www.ercot.com/misdownload/servlets/mirDownload?doclookupId=" + d[0]["Document"]["DocID"], 0)
        if b:
            print("LOOK zip", zipfile.ZipFile(io.BytesIO(b)).namelist())
    door("https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId=13061")
    door("https://docs.misoenergy.org/marketreports/20260901_da_expost_lmp.csv")
    door("https://docs.misoenergy.org/marketreports/20260901_rt_lmp_final.csv")
    door("https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/EIA930_BALANCE_2026_Jul_Dec.csv", 400)
    door("https://www.ercot.com/files/docs/2026/02/05/Native_Load_2026.zip")
    door("https://www.ercot.com/api/1/services/read/dashboards/loadForecastVsActual.json")


if __name__ == "__main__":
    main()
