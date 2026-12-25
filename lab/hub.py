"""Public datasets on Hugging Face, and which ticker each company used on a given day."""
import json
import re
import time
import urllib.error
import urllib.request

import pandas as pd

from .insiders import CACHE

WHO = {"User-Agent": "Skud Research/1.0 (https://github.com/SmaranKudapa/skud)"}
TICKER = re.compile(r"^[A-Z]{1,5}(\.[A-Z])?$")


def grab(name, path, to):
    """Downloads one file of a dataset."""
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/{name}/resolve/main/{path}", headers=WHO), timeout=300) as r, open(to, "wb") as f:
                while b := r.read(1 << 20):
                    f.write(b)
            return to
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if k == 4:
                raise
            time.sleep(15 * (k + 1))


def files(name):
    """Every parquet file of a dataset. The list comes in pages."""
    out, url = [], f"https://huggingface.co/api/datasets/{name}/tree/main?recursive=true&limit=1000"
    while url:
        with urllib.request.urlopen(urllib.request.Request(url, headers=WHO), timeout=60) as r:
            out += [x["path"] for x in json.loads(r.read()) if x["path"].endswith(".parquet")]
            more = re.search(r'<([^>]+)>; *rel="next"', r.headers.get("Link") or "")
            url = more and more[1]
    return sorted(out)


def ticker(s):
    s = str(s).upper().replace("-", ".").replace("/", ".")
    return s if TICKER.match(s) else None


def calendar(part):
    """The earnings calendar by ZipLime (Apache 2.0), built from the SEC's own filing headers."""
    CACHE.mkdir(exist_ok=True)
    d = pd.read_parquet(grab("datasets/ZipLime/earnings-calendar", f"data/{part}/part-00000.parquet", CACHE / f"{part}.parquet"))
    d["symbol"] = d.ticker.map(ticker, na_action="ignore")
    return d[(d.ticker_confidence == "as_of") & d.symbol.notna()]
