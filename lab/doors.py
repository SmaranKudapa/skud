"""Looks inside a public data source before anything is built on it.   python -m lab.doors"""
import json
import re
import urllib.request

import pandas as pd

from . import hub
from .attention import patient

if __name__ == "__main__":
    for page in ("List_of_S%26P_500_companies", "List_of_S%26P_400_companies", "List_of_S%26P_600_companies", "Nasdaq-100"):
        d = patient(f"https://en.wikipedia.org/w/api.php?action=parse&page={page}&prop=wikitext&format=json&formatversion=2&redirects=1")
        t = d["parse"]["wikitext"]
        heads = [(m.start(), m.group(0)) for m in re.finditer(r"^==+.*?==+\s*$", t, re.M)]
        print("LOOK page", page, len(t), [h for _, h in heads])
        k = next((i for i, h in heads if "hange" in h), None)
        if k:
            part = t[k:]
            rows = part.split("\n|-")
            dates = re.findall(r"(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, (\d{4})", re.sub(r"<ref.*?(/>|</ref>)", "", part, flags=re.S))
            print("LOOK rows", len(rows), pd.Series(dates).value_counts().sort_index().to_dict())
            for r in rows[:7]:
                print("LOOK row", json.dumps(r[:500]))
    name = "alea-institute/kl3m-index-edgar-filings"
    fs = hub.files(name)
    print("LOOK files", fs)
    d = pd.concat([pd.read_parquet(hub.grab("datasets/" + name, f, "/tmp/i.parquet")).pipe(lambda x: x[x["form"].astype(str).str.startswith("10-12B")]) for f in fs])
    print("LOOK index", list(d.columns), len(d), d.form.value_counts().to_dict())
    print("LOOK some", d.tail(3).astype(str).to_dict("records"))
