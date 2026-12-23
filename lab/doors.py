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
    for name in ("ZipLime/sec-8k-events", "ZipLime/earnings-calendar", "alea-institute/kl3m-data-edgar-8-k", "open-edgar-sec/filing-catalog"):
        ask = lambda path: json.loads(urllib.request.urlopen(urllib.request.Request("https://huggingface.co/api/datasets/" + name + path, headers=WHO), timeout=60).read())
        try:
            about, files = ask(""), ask("/tree/main?recursive=true&limit=1000")
            print("LOOK about", name, about.get("gated"), about.get("lastModified"), about.get("tags"), str(about.get("description"))[:2500].replace("\n", " "))
            files = [x for x in files if x["type"] == "file"]
            print("LOOK files", len(files), sum(x["size"] for x in files) // 10**6, "MB", [(x["path"], x["size"]) for x in files[:12]])
            first = next((x for x in files if x["path"].endswith(".parquet") and x["size"] < 4e8), None)
            if first:
                f = pq.ParquetFile(grab(HUB.format(name, first["path"]), "/tmp/a.parquet"))
                print("LOOK rows", f.metadata.num_rows, [(c.name, str(c.type)[:80]) for c in f.schema_arrow])
                g = f.read_row_group(f.metadata.num_row_groups // 2)
                for r in g.slice(0, 3).to_pylist():
                    print("LOOK row", json.dumps(r, default=str)[:900])
        except Exception as e:
            print("LOOK problem", name, e)
