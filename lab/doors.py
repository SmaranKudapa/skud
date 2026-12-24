"""Knocks on possible data sources and prints what answers. Saves nothing."""
import json
import urllib.error
import urllib.request

import pyarrow.parquet as pq

from .hub import WHO, files, grab
from .insiders import CACHE


def ask(url, n=700):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=WHO), timeout=60) as r:
            return r.read(200_000).decode("utf-8", "replace")[:n]
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        return f"NO: {getattr(e, 'code', '')} {e}"


def main():
    for name in ("datasets/TrevorJS/kalshi-trades", "datasets/ZipLime/sec-fundamentals-pit", "datasets/SimpleFunctions/settled-markets"):
        print("\n==", name)
        print(ask(f"https://huggingface.co/{name}/raw/main/README.md", 7000))
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/api/{name}/tree/main?recursive=true&limit=1000", headers=WHO), timeout=60) as r:
                t = json.loads(r.read())
            print(len(t), "files", round(sum(x.get("size", 0) for x in t) / 1e9, 2), "GB")
            print([(x["path"], round(x.get("size", 0) / 1e6, 1)) for x in t if x["type"] == "file"][:60])
        except Exception as e:
            print("NO", e)
    for u in ("https://mesonet.agron.iastate.edu/api/1/mos.json?station=KNYC&model=NBS&runtime=2025-06-10T12:00Z", "https://mesonet.agron.iastate.edu/cgi-bin/request/mos.py?station=KNYC&model=NBS&sts=2025-06-10T00:00Z&ets=2025-06-11T00:00Z&format=csv",
              "https://mesonet.agron.iastate.edu/json/cli.py?station=KNYC&year=2025", "https://gamma-api.polymarket.com/markets?limit=1&closed=false&order=volume24hr&ascending=false", "https://clob.polymarket.com/",
              "https://www.tsa.gov/travel/passenger-volumes", "https://gasprices.aaa.com/", "https://www.netflix.com/tudum/top10/data/all-weeks-global.tsv", "https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_month.json",
              "https://earthquake.usgs.gov/fdsnws/event/1/count?starttime=2025-01-01&endtime=2025-02-01&minmagnitude=5", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=GASREGW", "https://api.eia.gov/v2/"):
        print("\n--", u, "\n", ask(u))


if __name__ == "__main__":
    main()
