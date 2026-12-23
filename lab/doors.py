"""Looks inside a data source before anything is built on it.   python -m lab.doors"""
import json
import urllib.request

import pandas as pd

from . import hub

WHO = hub.WHO


def ask(url, data=None, **more):
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers={**WHO, **more})
    with urllib.request.urlopen(r, timeout=90) as f:
        return f.read()


def look(name, get):
    try:
        print("LOOK OPEN  ", name, str(get())[:1500].replace("\n", " / "), flush=True)
    except Exception as e:
        print("LOOK CLOSED", name, repr(e)[:200], flush=True)


def catalogue():
    import pyarrow.parquet as pq
    fs = [f for f in hub.files("open-edgar-sec/filing-catalog") if f.startswith("filing_targets/")]
    out = []
    for f in fs[-3:]:
        d = pq.read_table(hub.grab("datasets/open-edgar-sec/filing-catalog", f, "/tmp/c.parquet"), columns=["source_cik", "form", "filing_date"]).to_pandas()
        out.append((f[-13:], len(d), d.source_cik.min(), d.source_cik.max(), d.filing_date.max()))
    for f in fs[:: max(1, len(fs) // 12)]:
        d = pq.read_table(hub.grab("datasets/open-edgar-sec/filing-catalog", f, "/tmp/c.parquet"), columns=["source_cik", "form", "filing_date"]).to_pandas()
        out.append((f[-13:], d.source_cik.min(), d.source_cik.max()))
    return len(fs), out


def hubs(q):
    return [(x["id"], x.get("lastModified", "")[:10], x.get("downloads")) for x in json.loads(ask(f"https://huggingface.co/api/datasets?search={q}&sort=downloads&direction=-1&limit=20&full=true"))]


def peek(name, only=None):
    fs = hub.files(name)
    say = [name, len(fs), fs[:12]]
    import pyarrow.parquet as pq
    for f in [x for x in fs if only is None or only in x][:3]:
        p = pq.ParquetFile(hub.grab("datasets/" + name, f, "/tmp/p.parquet"))
        d = p.read_row_group(0).to_pandas()
        say += ["ROWS", f, p.metadata.num_rows, [(c.name, str(c.type)[:20]) for c in p.schema_arrow], d.iloc[len(d) // 2].astype(str).str[:60].to_dict()]
        when = [c for c in d.columns if "date" in c.lower()]
        full = p.read(columns=when).to_pandas()
        say += [{c: (str(full[c].min())[:10], str(full[c].max())[:10]) for c in when}]
    return say


if __name__ == "__main__":
    for n in ("ZipLime/congress-trading", "austin-starks/congressional-stock-trades", "ZipLime/us-short-interest", "FinzData/finra-short-interest"):
        try:
            print("LOOK", str(peek(n))[:4500], flush=True)
        except Exception as e:
            print("LOOK CLOSED", n, repr(e)[:300])
        try:
            print("LOOK about", ask(f"https://huggingface.co/datasets/{n}/raw/main/README.md").decode()[:3500].replace("\n", " / "))
        except Exception as e:
            print("LOOK CLOSED", e)
    print("LOOK parts", [q["partitions"][0] for q in json.loads(ask("https://api.finra.org/partitions/group/otcMarket/name/consolidatedShortInterest", Accept="application/json"))["availablePartitions"]][-3:])
