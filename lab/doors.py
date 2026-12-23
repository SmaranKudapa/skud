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
    ask = lambda path: json.loads(urllib.request.urlopen(urllib.request.Request("https://huggingface.co/api/datasets" + path, headers=WHO), timeout=60).read())
    for x in ask("?author=alea-institute&search=edgar&limit=100"):
        print("LOOK has", x["id"], x.get("lastModified"))
    for name in ("alea-institute/kl3m-data-edgar-10-k", "alea-institute/kl3m-index-edgar-filings-10-k"):
        try:
            files = [x for x in ask(f"/{name}/tree/main?recursive=true&limit=1000") if x["type"] == "file"]
            print("LOOK files", name, len(files), sum(x["size"] for x in files) // 10**6, "MB", [(x["path"], x["size"]) for x in files[:5]])
        except Exception as e:
            print("LOOK problem", name, e)
    name = "ZipLime/earnings-calendar"
    text = urllib.request.urlopen(HUB.format(name, "README.md"), timeout=60).read().decode()
    for line in text.splitlines()[60:230]:
        print("LOOK readme", line[:600])
    for part in ("earnings", "announcements"):
        f = pq.ParquetFile(grab(HUB.format(name, f"data/{part}/part-00000.parquet"), "/tmp/a.parquet"))
        print("LOOK rows", part, f.metadata.num_rows, [(c.name, str(c.type)[:80]) for c in f.schema_arrow])
        t = f.read_row_group(f.metadata.num_row_groups // 2)
        for r in t.slice(5000, 3).to_pylist():
            print("LOOK row", json.dumps(r, default=str)[:1800])
