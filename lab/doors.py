"""Looks inside a public data source before anything is built on it.   python -m lab.doors"""
import json
import urllib.request

import pyarrow.parquet as pq

HUB = "https://huggingface.co/datasets/{}/resolve/main/{}"
WHO = {"User-Agent": "Skud Research/1.0 (https://github.com/SmaranKudapa/skud)"}


def grab(url, path):
    with urllib.request.urlopen(urllib.request.Request(url, headers=WHO), timeout=300) as r, open(path, "wb") as f:
        while b := r.read(1 << 20):
            f.write(b)
    return path


if __name__ == "__main__":
    listing = json.loads(urllib.request.urlopen("https://huggingface.co/api/datasets/open-edgar-sec/filing-catalog/tree/main/filing_targets?limit=1000", timeout=60).read())
    print("LOOK parts", len(listing), sum(x["size"] for x in listing) // 10**6, "MB")
    f = pq.ParquetFile(grab(HUB.format("open-edgar-sec/filing-catalog", "filing_targets/part-00000.parquet"), "/tmp/a.parquet"))
    print("LOOK rows", f.metadata.num_rows, "groups", f.metadata.num_row_groups)
    for c in f.schema_arrow:
        print("LOOK column", c.name, str(c.type)[:300])
    t = f.read_row_group(0)
    for r in t.slice(0, 2).to_pylist():
        print("LOOK row", json.dumps(r, default=str)[:3000])
    for y, part in ((2014, "test"), (2019, "test"), (2020, "test")):
        url = HUB.format("eloukas/edgar-corpus", f"{y}/{part}.jsonl")
        with urllib.request.urlopen(urllib.request.Request(url, headers=WHO), timeout=300) as r:
            for _ in range(3):
                d = json.loads(r.readline())
                print("LOOK report", y, {k: (v if len(str(v)) < 60 else len(v)) for k, v in d.items()})
