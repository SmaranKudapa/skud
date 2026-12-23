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
    import time
    name = "alea-institute/kl3m-data-edgar-10-k"
    text = urllib.request.urlopen(HUB.format(name, "README.md"), timeout=60).read().decode()
    for line in text.splitlines()[70:]:
        print("LOOK readme", line[:700])
    t0 = time.time()
    f = pq.ParquetFile(grab(HUB.format(name, "data/train-00060-of-00092.parquet"), "/tmp/a.parquet"))
    print("LOOK took", time.time() - t0, "rows", f.metadata.num_rows, "groups", f.metadata.num_row_groups)
    m = f.read(columns=["form", "filing_date", "document_type", "n_tokens", "ciks", "sequence"]).to_pandas()
    print("LOOK forms", m.form.value_counts().to_dict(), "| types", m.document_type.value_counts().head(8).to_dict())
    print("LOOK dates", m.filing_date.min(), m.filing_date.max(), m.filing_date.head(3).tolist(), "| main", m[m.document_type == "10-K"].n_tokens.describe().to_dict())
    print("LOOK some", m[m.document_type == "10-K"].head(3).to_dict("records"))
