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
    for name in ("datasets/ttchopper/openfundex", "datasets/ZipLime/earnings-calendar"):
        print("\n==", name)
        print(ask(f"https://huggingface.co/{name}/raw/main/README.md", 9000))
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/api/{name}/tree/main?recursive=true&limit=1000", headers=WHO), timeout=60) as r:
                t = json.loads(r.read())
            print([(x["path"], round(x.get("size", 0) / 1e6, 1)) for x in t if x["type"] == "file"][:60])
            CACHE.mkdir(exist_ok=True)
            for f in [x["path"] for x in t if x["path"].endswith(".parquet")][:3]:
                print(f, pq.read_schema(grab(name, f, CACHE / "x.parquet")))
        except Exception as e:
            print("NO", e)
    for q in ("fundamentals+sec", "balance+sheet+sec+xbrl", "companyfacts", "financial+statements+sec+edgar"):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/api/datasets?search={q}&limit=40&sort=downloads", headers=WHO), timeout=60) as r:
                print(q, [(x["id"], x.get("gated"), [t for t in x.get("tags", []) if "license" in t], x.get("lastModified", "")[:10]) for x in json.loads(r.read())])
        except Exception as e:
            print("NO", e)


if __name__ == "__main__":
    main()
